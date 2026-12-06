"""The pool job's schedule (2026-11-27: every few minutes instead of once a night) and its quiet empty runs."""
import unittest
from pathlib import Path
from unittest import mock

import nightly as N


class TaskScriptTest(unittest.TestCase):
    def test_repeats_without_end_and_runs_quiet(self):
        ps = N.task_script(Path(r"C:\Py\python.exe"), Path(r"C:\Dilmac\pc\nightly.py"))
        self.assertIn(f"-RepetitionInterval (New-TimeSpan -Minutes {N.EVERY_MINUTES})", ps)
        self.assertNotIn("-RepetitionDuration", ps)  # no end date
        self.assertNotIn("-Daily", ps)
        self.assertIn("-MultipleInstances IgnoreNew", ps)  # a long run is not started twice
        self.assertIn(r"""-Argument '"C:\Dilmac\pc\nightly.py" --nightly --quiet'""", ps)
        self.assertIn(r"-WorkingDirectory 'C:\Py'", ps)
        self.assertLessEqual(N.EVERY_MINUTES, 15)

    def test_install_uses_pythonw(self):
        import tempfile

        with tempfile.TemporaryDirectory() as d:
            for name in ("python.exe", "pythonw.exe"):
                (Path(d) / name).write_bytes(b"")
            with mock.patch.object(N.subprocess, "run") as run:
                run.return_value.returncode = 0
                self.assertTrue(N.install_task(Path(d) / "python.exe"))
            ps = run.call_args[0][0][-1]
            self.assertIn(f"-Execute '{Path(d) / 'pythonw.exe'}'", ps)

    def test_frozen_exe_gets_flags_only(self):
        ps = N.task_script(Path(r"C:\Dilmac\Dilmac.exe"), None)
        self.assertIn("-Argument '--nightly --quiet'", ps)


class QuietRunTest(unittest.TestCase):
    def run_with(self, waiting, quiet):
        logs = []
        with mock.patch.object(N.S, "sync_packs", return_value={}), \
                mock.patch.object(N.S, "admin_lines", return_value=waiting), \
                mock.patch.object(N, "_wait_engine", return_value=False):
            result = N.run({}, logs.append, quiet=quiet)
        return result, logs

    def test_empty_pool_logs_nothing_when_quiet(self):
        self.assertEqual(self.run_with([], quiet=True), ({}, []))
        self.assertEqual(self.run_with([], quiet=False)[1], ["Havuzda bekleyen satır yok."])

    def test_waiting_lines_are_logged_even_when_quiet(self):
        _, logs = self.run_with([{"id": 1, "game": "gta vi", "en": "Hi there."}], quiet=True)
        self.assertEqual(logs, ["Havuzda 1 satır bekliyor; çeviri başladı."])

    def test_main_quiet_writes_nothing_for_an_empty_pool(self):
        import subtitler as A

        with mock.patch.object(A, "load_config", return_value={}), mock.patch.object(A, "log") as log, \
                mock.patch.object(N, "run", return_value={}), mock.patch.object(N, "merge_voices", return_value={}):
            N.main(["--nightly", "--quiet"])
            log.assert_not_called()
            N.main(["--nightly"])
            self.assertEqual(log.call_count, 3)  # started, finished, the voice pool


class HungModelTest(unittest.TestCase):
    """2026-12-02: Ollama listed its model but one request hung for four days; every line fell back to Google (not
    kept), Windows stopped each run after 4 hours, and a run that saved only at its end lost all of it."""

    LINES = [{"id": i, "game": "some unknown game", "en": f"Line number {i} is a real sentence."} for i in range(1, 11)]

    def run_with(self, answer, wait=(True, True, False), save_every=N.SAVE_EVERY_S):
        import tempfile

        import paths

        calls, published, marked, logs = [], [], [], []

        def translate(_self, en):
            calls.append(en)
            return answer(len(calls))

        with tempfile.TemporaryDirectory() as d, \
                mock.patch.object(paths, "SERVER_PACKS", Path(d)), \
                mock.patch.object(N.S, "sync_packs", return_value={}), \
                mock.patch.object(N.S, "admin_lines", return_value=self.LINES), \
                mock.patch.object(N.S, "publish_pack", lambda cfg, pid, data, **kw:
                                  published.append(dict(data["lines"])) or {"version": len(published)}), \
                mock.patch.object(N.S, "admin_set_state", lambda cfg, ids, state: marked.append((list(ids), state))), \
                mock.patch.object(N, "_wait_engine", side_effect=list(wait)) as w, \
                mock.patch.object(N, "SAVE_EVERY_S", save_every), \
                mock.patch.object(N.Translator, "translate", translate):
            summary = N.run({"engine": "local"}, logs.append)
        return calls, published, marked, logs, summary, w.call_count

    def test_model_not_answering_restarts_once_then_stops(self):
        calls, published, marked, logs, summary, waits = self.run_with(lambda n: ("Merhaba.", "Google"))
        self.assertEqual(len(calls), 2 * N.MAX_MISSES)  # 3 misses, a restart, 3 more, stop: not 10 x 2 minutes
        self.assertEqual(waits, 2)  # at the start and the one restart; no second restart
        self.assertEqual(published, [])  # nothing from Google goes into a pack
        self.assertEqual(marked, [])  # the lines keep waiting for the next run
        self.assertTrue(any("üst üste yanıt vermedi" in x for x in logs), logs)

    def test_recovers_after_restart(self):
        calls, published, marked, _, summary, waits = self.run_with(
            lambda n: ("Merhaba.", "Google") if n <= N.MAX_MISSES else ("Merhaba.", "Yerel"))
        self.assertEqual(waits, 2)
        self.assertEqual(summary["Some Unknown Game"]["translated"], 10 - N.MAX_MISSES)

    def test_progress_is_saved_along_the_way(self):
        _, published, marked, _, summary, _ = self.run_with(lambda n: ("Merhaba.", "Yerel"), save_every=0)
        self.assertEqual(summary["Some Unknown Game"]["translated"], 10)
        self.assertGreater(len(published), 1)  # not only at the end
        self.assertEqual(sorted(i for ids, state in marked for i in ids), list(range(1, 11)))  # each line once


class WaitEngineTest(unittest.TestCase):
    def test_listed_but_hung_model_is_restarted(self):
        import checks as B

        ok = B.Status("ok", "hazır", {})
        with mock.patch.object(B, "check_ollama", return_value=ok), \
                mock.patch.object(N, "_probe", side_effect=[False, True]) as probe, \
                mock.patch.object(N, "_restart_ollama") as restart:
            self.assertTrue(N._wait_engine({"engine": "local", "local_model": "m"}, lambda *_: None))
        restart.assert_called_once()
        self.assertEqual(probe.call_count, 2)

    def test_still_hung_after_restart(self):
        import checks as B

        ok = B.Status("ok", "hazır", {})
        logs = []
        with mock.patch.object(B, "check_ollama", return_value=ok), \
                mock.patch.object(N, "_probe", return_value=False), mock.patch.object(N, "_restart_ollama"):
            self.assertFalse(N._wait_engine({"engine": "local", "local_model": "m"}, logs.append))
        self.assertIn("yanıt vermiyor", logs[-1])


if __name__ == "__main__":
    unittest.main()
