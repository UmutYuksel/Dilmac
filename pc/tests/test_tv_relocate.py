"""The saved TV found again when the router gives it a new address, and the Android TV app started when the TV is on
but the app is not (2026-12-09: an Android TV was "not found" on every start until the TV step searched again)."""
import subprocess
import sys
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import checks as B  # noqa: E402

ARP = """
Interface: 192.168.1.30 --- 0x7
  Internet Address      Physical Address      Type
  192.168.1.1           a0-b1-c2-d3-e4-f5     dynamic
  192.168.1.44          10-20-30-40-50-60     dynamic
  192.168.1.52          AA:BB:CC:DD:EE:01     dynamic
  192.168.1.255         ff-ff-ff-ff-ff-ff     static
  224.0.0.22            01-00-5e-00-00-16     static
"""


def tv(ip, kind="android"):
    return {"ip": ip, "kind": kind}


class ArpTest(unittest.TestCase):
    def test_reads_unicast_entries(self):
        done = subprocess.CompletedProcess([], 0, stdout=ARP, stderr="")
        with mock.patch.object(B.subprocess, "run", return_value=done):
            macs = B.arp_macs()
        self.assertEqual(macs, {"192.168.1.1": "a0-b1-c2-d3-e4-f5", "192.168.1.44": "10-20-30-40-50-60",
                                "192.168.1.52": "aa-bb-cc-dd-ee-01"})

    def test_no_arp(self):
        with mock.patch.object(B.subprocess, "run", side_effect=OSError):
            self.assertEqual(B.arp_macs(), {})


class RelocateTest(unittest.TestCase):
    def run_with(self, cfg, rows, macs=None):
        with mock.patch.object(B, "scan_tvs", return_value=rows), \
                mock.patch.object(B, "arp_macs", return_value=macs or {}):
            return B.relocate_tv(cfg)

    def test_same_mac_at_new_address(self):
        cfg = {"tv_ip": "192.168.1.20", "tv_type": "android", "tv_mac": "10-20-30-40-50-60"}
        found = self.run_with(cfg, [tv("192.168.1.44"), tv("192.168.1.52")],
                              {"192.168.1.44": "10-20-30-40-50-60", "192.168.1.52": "aa-bb-cc-dd-ee-01"})
        self.assertEqual(found["ip"], "192.168.1.44")

    def test_other_tv_with_another_mac_is_not_taken(self):
        cfg = {"tv_ip": "192.168.1.20", "tv_type": "android", "tv_mac": "10-20-30-40-50-60"}
        self.assertIsNone(self.run_with(cfg, [tv("192.168.1.52")], {"192.168.1.52": "aa-bb-cc-dd-ee-01"}))

    def test_without_mac_only_a_single_tv_of_the_kind(self):
        cfg = {"tv_ip": "192.168.1.20", "tv_type": "android"}
        self.assertEqual(self.run_with(cfg, [tv("192.168.1.44"), tv("192.168.1.60", "lg")])["ip"], "192.168.1.44")
        self.assertIsNone(self.run_with(cfg, [tv("192.168.1.44"), tv("192.168.1.45")]))

    def test_same_address_is_not_a_move(self):
        cfg = {"tv_ip": "192.168.1.44", "tv_type": "android"}
        self.assertIsNone(self.run_with(cfg, [tv("192.168.1.44")]))


class WakeTest(unittest.TestCase):
    def fake_run(self, state):
        calls = []

        def run(args, **kw):
            calls.append(args[1:])
            out = state if args[1:3] == ["-s", "192.168.1.44:5555"] and args[3] == "get-state" else ""
            return subprocess.CompletedProcess(args, 0, stdout=out, stderr="")
        return run, calls

    def test_starts_the_service(self):
        run, calls = self.fake_run("device")
        with mock.patch.object(B, "adb_path", return_value=Path("adb.exe")), mock.patch.object(B, "own_adb", return_value=False):
            self.assertTrue(B.wake_tv_app("192.168.1.44", run=run))
        self.assertIn(["-s", "192.168.1.44:5555", "shell", "am", "start-foreground-service", "-n",
                       "com.dilmac.tv/.OverlayService"], calls)

    def test_quiet_when_debugging_is_not_allowed(self):
        run, calls = self.fake_run("unauthorized")
        with mock.patch.object(B, "adb_path", return_value=Path("adb.exe")), mock.patch.object(B, "own_adb", return_value=False):
            self.assertFalse(B.wake_tv_app("192.168.1.44", run=run))
        self.assertFalse(any("shell" in c for c in calls))


if __name__ == "__main__":
    unittest.main()
