"""Swearing kept at its strength for OPUS-MT and Google Translate (slang.py)."""
import sys
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import opus_mt  # noqa: E402
import slang  # noqa: E402
import translation as T  # noqa: E402


class Ready(unittest.TestCase):
    def test_punctuation_and_dialogue_dash_come_from_the_english(self):
        self.assertEqual(slang.ready("WHAT THE FUCK?!"), "Ne oluyor amına koyayım?!")
        self.assertEqual(slang.ready("- Fuck you!"), "- Siktir git!")
        self.assertEqual(slang.ready("Get the fuck outta here"), "Siktir git buradan")
        self.assertIsNone(slang.ready("Fuck you and your car."))

    def test_ready_wins_even_without_fuck_or_shit(self):
        self.assertEqual(slang.fix_sentence("Asshole!", "Pislik!"), "Göt herif!")
        self.assertEqual(slang.fix_sentence("You son of a bitch.", "Seni aşağılık."), "Seni orospu çocuğu.")


class Rules(unittest.TestCase):
    def test_softened_words(self):
        cases = [
            ("Fuck you, man!", "Canın cehenneme, adamım!", "Siktir git, adamım!"),
            ("Fuck, I'm late.", "Lanet olsun, geciktim.", "Siktir, geciktim."),
            ("Shit, they saw us.", "Kahretsin, bizi gördüler.", "Siktir, bizi gördüler."),
            ("Fucking cops!", "Lanet olası polisler!", "Sikik polisler!"),
            ("You motherfucker, run!", "Seni aşağılık herif, kaç!", "Seni orospu çocuğu, kaç!"),
            ("I really don't give a shit.", "Gerçekten umurumda değil.", "Gerçekten sikimde değil."),
            ("Get the fuck out of my house!", "Defol git evimden!", "Siktir git evimden!"),
        ]
        for en, tr, want in cases:
            with self.subTest(en=en):
                self.assertEqual(slang.fix_sentence(en, tr), want)

    def test_dropped_intensifier_comes_back_as_lan(self):
        self.assertEqual(slang.fix_sentence("Don't fucking move!", "Sakın kıpırdama!"), "Sakın kıpırdama lan!")
        self.assertEqual(slang.fix_sentence("What the fuck are you doing?", "Ne yapıyorsun?"), "Ne yapıyorsun lan?")
        self.assertEqual(slang.fix_sentence("Fucking move", "Hareket et"), "Hareket et lan")
        self.assertEqual(slang.fix_sentence("Fuckin' move!", '"Yürü!"'), '"Yürü lan!"')

    def test_no_second_swear_when_one_is_there(self):
        self.assertEqual(slang.fix_sentence("Where the fuck is he?", "Nerede lan bu?"), "Nerede lan bu?")
        self.assertEqual(slang.fix_sentence("This fucking job sucks.", "Bu boktan iş berbat."), "Bu boktan iş berbat.")

    def test_turkish_words_that_only_look_like_swearing(self):
        # "götür" (take), "boks" (boxing), "eksik" (missing) are not swearing: the intensifier still comes back
        self.assertEqual(slang.fix_sentence("Take him to the fucking car.", "Onu arabaya götür."),
                         "Onu arabaya götür lan.")
        self.assertEqual(slang.fix_sentence("Fucking boxing, man.", "Boks işte."), "Boks işte lan.")
        self.assertEqual(slang.fix_sentence("The fucking money is short.", "Para eksik."), "Para eksik lan.")
        self.assertEqual(slang.fix_sentence("The fucking cat jumped.", "Kedi sıçradı."), "Kedi sıçradı lan.")
        self.assertEqual(slang.fix_sentence("Fucking rats.", "Sıçanlar."), "Sıçanlar lan.")

    def test_other_strong_words_count(self):
        for en, tr in [("Oh, you fucked up!", "Ooo, sıçtın sen!"), ("I'm just fuckin' with you.", "Taşak geçiyorum."),
                       ("Fucker, what do you want?", "Puşt, ne istiyorsun?"), ("Fucking suck a dick!", "Git sik yala!"),
                       ("She was a fucking dick.", "Yavşağın tekiydi."), ("Fucking bitch!", "Kaltağa bak!")]:
            with self.subTest(en=en):
                self.assertEqual(slang.fix_sentence(en, tr), tr)

    def test_lines_without_swearing_are_left_alone(self):
        for en, tr in [("Damn it!", "Lanet olsun!"), ("Goddamn it, Jason.", "Lanet olsun Jason."),
                       ("Look at you.", "Kendine bir bak."), ("What the hell?", "Bu da ne?"),
                       ("There's shit in the back, okay?", "Arkada bir şeyler var, tamam mı?")]:
            with self.subTest(en=en):
                self.assertEqual(slang.fix_sentence(en, tr), tr)


class WholeSubtitle(unittest.TestCase):
    def test_sentence_by_sentence_when_they_line_up(self):
        self.assertEqual(slang.fix("Oh, shit. Look at you.", "Kahretsin. Kendine bir bak."),
                         "Hassiktir. Kendine bir bak.")

    def test_only_words_when_they_do_not(self):
        self.assertEqual(slang.fix("Oh shit, run! Go!", "Kahretsin, kaç, git!"), "Siktir, kaç, git!")

    def test_nothing_to_fix_keeps_the_text_as_it_was(self):
        self.assertEqual(slang.fix("Hey. Police!", "Hey.  Polis!"), "Hey.  Polis!")


class FakeModel:
    def translate(self, sentences):
        table = {"Don't fucking move!": "Sakın kıpırdama!", "Hands up.": "Eller yukarı.", "Shit.": "Kahretsin."}
        return [table.get(s, s) for s in sentences]


class Engines(unittest.TestCase):
    def test_opus_output_is_fixed_sentence_by_sentence(self):
        tr = T.Translator({"engine": "opus"}, None, log=lambda *a: None, cache_data=None)
        with mock.patch.object(opus_mt, "model", return_value=FakeModel()):
            self.assertEqual(tr.translate("Don't fucking move! Hands up."),
                             ("Sakın kıpırdama lan! Eller yukarı.", "Bilgisayar"))
            self.assertEqual(tr.translate("Shit.")[0], "Siktir.")

    def test_google_output_is_fixed(self):
        tr = T.Translator({"engine": "google"}, None, log=lambda *a: None, cache_data=None)

        class Resp:
            status = 200

            @staticmethod
            def read():
                return '[[["Kıpırdama!","Don\'t fucking move!"]]]'.encode("utf-8")

        class Conn:
            def request(self, *a, **k):
                pass

            def getresponse(self):
                return Resp()

            def close(self):
                pass

        tr.local.gconn = Conn()
        self.assertEqual(tr._google("Don't fucking move!"), "Kıpırdama lan!")


if __name__ == "__main__":
    unittest.main()
