import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import textutil as M  # noqa: E402

LEXICON = M.Lexicon(["Lucia", "Jason", "Vice City", "Leonida"])


class KeyTest(unittest.TestCase):
    def test_turkish_letters_kept(self):
        self.assertEqual(M.text_key("Güç Tasarrufu Görünümü"), "güçtasarrufugörünümü")

    def test_punctuation_and_quotes(self):
        self.assertEqual(M.text_key("I’m here!"), M.text_key("I'm here"))

    def test_ocr_similarity(self):
        self.assertGreaterEqual(M.similarity("Well, take care of yourself.", "Well, take care of yourse1f."), 0.9)
        self.assertLess(M.similarity("Well, take care of yourself.", "Hmm, who's this?"), 0.5)


class LexiconTest(unittest.TestCase):
    def test_turkish_menu(self):
        self.assertTrue(LEXICON.is_turkish("Güç Tasarrufu Görünümü"))
        self.assertTrue(LEXICON.is_turkish("Guq Tasarrufu Gorunum"))  # as English OCR reads it
        self.assertTrue(LEXICON.is_turkish("Diger Baglantllar"))
        self.assertFalse(LEXICON.is_turkish("Can you please back up out my grill? Damn."))
        self.assertFalse(LEXICON.is_turkish("Lucia, get in the car."))
        self.assertTrue(LEXICON.is_turkish("Lutfen bekleyin"))
        self.assertTrue(LEXICON.is_turkish("Arkadas Etkinligi Ana Ekran"))
        self.assertTrue(LEXICON.is_turkish("Iptal"))
        self.assertTrue(LEXICON.is_turkish("Arkadas Etkinlioi Grand Theft Auto VI Konsol Depolama Alant BEACH"))
        self.assertFalse(LEXICON.is_turkish("Tell Mendoza Ramirez to call me."))
        self.assertFalse(LEXICON.is_turkish("Shit, neiurcanii you evrl think about how much noise we can make then"))
        # Garbled English must not count as Turkish
        self.assertFalse(LEXICON.is_turkish("Hrnrn, whds this?"))
        self.assertFalse(LEXICON.is_turkish("000 wee, J sure waft if}} we hgye our bunker ready."))

    def test_garbled(self):
        self.assertTrue(LEXICON.is_garbled("Ooo wee, I sure can't wait till veghayectaervffeoacgv"))
        self.assertTrue(LEXICON.is_garbled("06 wei sure canlt bunker ragy"))
        self.assertTrue(LEXICON.is_garbled("f fe & ie want it."))
        self.assertFalse(LEXICON.is_garbled("Ooo wee, I sure can't wait till we have our bunker ready."))
        self.assertFalse(LEXICON.is_garbled("I ain't even bout to play with you."))

    def test_clean(self):
        self.assertTrue(LEXICON.is_clean("Hmm, who's this?"))
        self.assertTrue(LEXICON.is_clean("Jason, we gotta go."))
        self.assertFalse(LEXICON.is_clean("Hmm, whos1s this?"))

    def test_score_picks_better_reading(self):
        self.assertGreater(LEXICON.score("Well, take care of yourself."), LEXICON.score("Well, akecare ofelf."))


class SpeakerTest(unittest.TestCase):
    def test_uppercase_name(self):
        self.assertEqual(M.split_speaker("JASON: Let's go."), ("Jason", "Let's go."))

    # GTA VI writes the name in color; OCR puts accents on it and reads junk around it.
    KNOWN = ["Lucia", "Jason", "Dre'Quan"]

    def test_colored_name_misread(self):
        self.assertEqual(M.split_speaker("Jåson: Oh, goddammit...", self.KNOWN), ("Jason", "Oh, goddammit..."))
        self.assertEqual(M.split_speaker("Låcia: Ma?", self.KNOWN), ("Lucia", "Ma?"))
        self.assertEqual(M.split_speaker("I ucia: Yeah, yeah.", self.KNOWN), ("Lucia", "Yeah, yeah."))
        self.assertEqual(M.split_speaker("lucia: Gary.", self.KNOWN), ("Lucia", "Gary."))
        self.assertEqual(M.split_speaker("Dr. Mérle: Hmm..."), ("Dr. Merle", "Hmm..."))
        self.assertEqual(M.split_speaker("Dr:Merle: Hmm..."), ("Dr. Merle", "Hmm..."))

    def test_junk_around_name(self):
        self.assertEqual(M.split_speaker("•Mia: Okay."), ("Mia", "Okay."))
        self.assertEqual(M.split_speaker("'Tyrone: Later."), ("Tyrone", "Later."))
        self.assertEqual(M.split_speaker("Lucia:Neah, mm-hmm.", self.KNOWN), ("Lucia", "Neah, mm-hmm."))
        self.assertEqual(M.split_speaker("Mia:-No more lies."), ("Mia", "No more lies."))

    def test_role_and_language(self):
        self.assertEqual(M.split_speaker("Security guard: Stop!"), ("Security guard", "Stop!"))
        self.assertEqual(M.split_speaker("In Spanish: Fuck you!"), ("In Spanish", "Fuck you!"))
        self.assertEqual(M.language_tag("In Spanish"), "İspanyolca")
        self.assertIsNone(M.language_tag("Lucia"))
        self.assertEqual(M.speaker_label("Ståff Member"), "pedestrian")
        self.assertEqual(M.speaker_label("Security guard"), "pedestrian")
        self.assertEqual(M.speaker_label("Police Officer"), "police")
        self.assertEqual(M.speaker_label("Dr. Merle"), "Dr. Merle")

    def test_hostile_pool_line(self):
        """Pool lines come from anyone: a crafted line must neither recurse nor take long."""
        self.assertIsNone(M.split_speaker("Dr:" * 5000 + " x")[0])
        self.assertEqual(M.split_speaker("Dr:Dr:Merle: Hmm..."), (None, "Dr:Dr:Merle: Hmm..."))
        for t in ["A'" * 10000, "Ab:" + " ." * 10000, "•" * 20000 + "Ab: x", "Ab " * 7000 + ":"]:
            M.split_speaker(t, ["Lucia"] * 300)

    def test_sentence_with_colon_is_not_a_name(self):
        for t in ["Here's the thing: we go.", "Listen up: we go.", "Look: there.", "I think: no.",
                  "book: S'goin' on, man?", "Ow! Okay, okay: Ugh..."]:
            self.assertIsNone(M.split_speaker(t, self.KNOWN)[0], t)

    def test_name_read_without_colon(self):
        """The colored name's colon is often read as a mark or a glued letter, or lost."""
        for t, want in [("Jason• Hey, no! Look at me.", ("Jason", "Hey, no! Look at me.")),
                        ("Jas,on• Okay, thanks.", ("Jason", "Okay, thanks.")),
                        ("Lucia; Yla, really?", ("Lucia", "Yla, really?")),
                        ('Lucia"Ay, fine, okay.', ("Lucia", "Ay, fine, okay.")),
                        ("Yago•. Agh, shit!", ("Yago", "Agh, shit!")),
                        ("auson• Just, uh, don't.", ("Jason", "Just, uh, don't.")),
                        ("Jasonf You ready?", ("Jason", "You ready?")),
                        ("'Jasoni Relax... We just wanna see.", ("Jason", "Relax... We just wanna see.")),
                        ("Jasom Hi there.", ("Jason", "Hi there.")),
                        ("lucia Mm-hmm. That was a two-night.", ("Lucia", "Mm-hmm. That was a two-night.")),
                        ("Jason Yeah, alright.", ("Jason", "Yeah, alright."))]:
            self.assertEqual(M.split_speaker(t, self.KNOWN + ["Yago"]), want, t)

    def test_name_without_colon_needs_a_sign(self):
        known = self.KNOWN + ["Dunk", "Evelyn", "Linda", "Donnie", "Cal"]
        for t in ["Lucia. Nice.", "Lucia, come on!", "Dunk! Let's go!", "Lucia? Are you okay?", "Done, I'll take it.",
                  "Lucia Caminos is here.", "Even Brian's guy is full of shit.", "Kinda Hard to miss.",
                  "Calm the fuck down.", "Jason's car is here.", "We need to talk."]:
            self.assertIsNone(M.split_speaker(t, known)[0], t)
        # Without a mark and a sentence start, only the caller (with the pack) can tell.
        self.assertEqual(M.loose_speaker("Jason Charles is here.", known), ("Jason", "Charles is here.", False))
        self.assertIsNone(M.split_speaker("Jason• Hey.")[0])  # no known names: nothing loose

    def test_two_word_name_and_more_marks(self):
        """From the GTA VI pool: a two-word name with a glued letter, a dash or a paren read for the colon."""
        known = self.KNOWN + ["Harvey", "Harvey Fletcher", "Teagan Wright", "Hollow Earther"]
        for t, want in [("Teagan Wrights That's gonna hurt in the mornin'.",
                         ("Teagan Wright", "That's gonna hurt in the mornin'.")),
                        ("Harvey- That thing's a beast.", ("Harvey", "That thing's a beast.")),
                        ("Hollow Earther( That's your future.", ("Hollow Earther", "That's your future."))]:
            self.assertEqual(M.split_speaker(t, known), want, t)
        self.assertEqual(M.split_speaker("Harvey Fletcher: Shut up!", known), ("Harvey Fletcher", "Shut up!"))

    def test_role_read_without_colon(self):
        for t, want in [("Locali Hey, where you going?", ("Local", "Hey, where you going?")),
                        ("Localk We're stuck!", ("Local", "We're stuck!")),
                        ("Locals. You fuckin' pussy!", ("Locals", "You fuckin' pussy!")),
                        ("Local I said, it's not our problem.", ("Local", "I said, it's not our problem.")),
                        ("Ståff Member• That's right.", ("Staff Member", "That's right.")),
                        ("Staff Member. Yeah, sure.", ("Staff Member", "Yeah, sure.")),
                        ("St,aft Menober: Do you need something?", ("Staff Member", "Do you need something?")),
                        ("Stranger. Wait!", ("Stranger", "Wait!"))]:
            self.assertEqual(M.split_speaker(t, self.KNOWN), want, t)
        self.assertEqual(M.speaker_label("Locals"), "pedestrian")
        for t in ["Old man. Get up.", "Stranger! Help me!", "Locals hate tourists.", "Stranger Danger is real.",
                  "Local, come here."]:
            self.assertEqual(M.split_speaker(t, self.KNOWN), (None, t), t)

    def test_unreadable_name_is_dropped(self):
        """A name OCR could not read is junk before the line: the line is translated without it."""
        for t, body in [("Xas•.n: Like strength and conditioning,", "Like strength and conditioning,"),
                        ("1.1 Inia: Ehr occupational hazard.", "Ehr occupational hazard."),
                        ("ian: Yöü know, stop it.", "Yöü know, stop it."),
                        ("a: ian: Help him, he'll help you.", "Help him, he'll help you."),
                        ("I-larvt•»,': We got vehicles.", "We got vehicles."),
                        (".011?.11: Rather you than me, brother.", "Rather you than me, brother."),
                        ("1 1-1 : I : It's been like two seconds.", "It's been like two seconds.")]:
            self.assertEqual(M.split_speaker(t, self.KNOWN), (None, body), t)
        # A known name behind the junk is kept.
        known = self.KNOWN + ["Marta", "Harvey Fletcher"]
        for t, want in [("4 Jason: Not gonna fucking happen!", ("Jason", "Not gonna fucking happen!")),
                        ("1 Harvey Fletcher: Shut up!", ("Harvey Fletcher", "Shut up!")),
                        ("4Åarvey Fletcher: 'Bout to rock!", ("Harvey Fletcher", "'Bout to rock!")),
                        ("•••••••Mar,ta: As long as you got the money.", ("Marta", "As long as you got the money.")),
                        ('Matta "Bebé\': You whooping me?', ("Marta", "You whooping me?"))]:
            self.assertEqual(M.split_speaker(t, known), want, t)
        self.assertEqual(M.split_speaker("in Spanish: Like you said."), ("in Spanish", "Like you said."))
        for t in ["Ow! Okay, okay: Ugh...", "Here's the thing: We go.", "Listen to me, this is it: we go now.",
                  "12:30 At the docks.", "I wanna see what:s going on."]:
            self.assertEqual(M.split_speaker(t, self.KNOWN), (None, t), t)

    def test_nickname_and_comma_before_colon(self):
        self.assertEqual(M.split_speaker('Marta "Bebé": Bitch, shut up!', ["Marta"]), ("Marta", "Bitch, shut up!"))
        self.assertEqual(M.split_speaker('Benicio "BB": Drive!'), ("Benicio", "Drive!"))
        self.assertEqual(M.split_speaker("Halifåx,: I heard all that.", ["Halifax"]), ("Halifax", "I heard all that."))
        self.assertIsNone(M.split_speaker('He said "stop": then left.')[0])

    def test_two_word_name(self):
        self.assertEqual(M.split_speaker("Cal Hampton: Hey."), ("Cal Hampton", "Hey."))

    def test_no_name(self):
        self.assertEqual(M.split_speaker("We need to talk."), (None, "We need to talk."))
        self.assertEqual(M.split_speaker("12:30 at the docks."), (None, "12:30 at the docks."))
        self.assertEqual(M.split_speaker("Listen to me, this is it: we go now."),
                         (None, "Listen to me, this is it: we go now."))


class SentenceTest(unittest.TestCase):
    def test_split(self):
        self.assertEqual(M.split_sentences("Look, it's my fault! I'm sorry. Okay?"),
                         ["Look, it's my fault!", "I'm sorry.", "Okay?"])

    def test_abbreviation(self):
        self.assertEqual(M.split_sentences("Talk to Mr. Hampton first."), ["Talk to Mr. Hampton first."])

    def test_ellipsis_lowercase(self):
        self.assertEqual(M.split_sentences("I was gonna... you know what, forget it."),
                         ["I was gonna... you know what, forget it."])

    def test_dialogue_dash(self):
        self.assertEqual(M.split_sentences("- Where are you? - Home."), ["- Where are you?", "- Home."])

    def test_punctuation(self):
        self.assertTrue(M.ends_with_punct('He said "go."'))
        self.assertFalse(M.ends_with_punct("and then we"))


class ChunkTest(unittest.TestCase):
    def test_short_sentences_merge(self):
        self.assertEqual(M.chunk_sentences(M.split_sentences("Girl. Stop. Rent is coming.")), ["Girl. Stop. Rent is coming."])

    def test_long_sentences_stay_separate(self):
        c = ["You don't wanna do this!", "I'm likable and shit!", "I don't know...",
             "Feel like you got more somewhere."]
        self.assertEqual(M.chunk_sentences(c), c)
        self.assertEqual(M.chunk_sentences(["Hey.", "It's me.", "Let's see what these new folks are up to..."]),
                         ["Hey. It's me.", "Let's see what these new folks are up to..."])

    def test_short_tail_joins_previous(self):
        self.assertEqual(M.chunk_sentences(["Get on the floor, right now!", "Now!"]), ["Get on the floor, right now! Now!"])

    def test_empty(self):
        self.assertEqual(M.chunk_sentences([]), [])


class NewPartTest(unittest.TestCase):
    def test_appended_below(self):
        self.assertEqual(M.new_part("Hey. It's me.", "Hey. It's me. Let's see what these new folks are up to..."),
                         "Let's see what these new folks are up to...")

    def test_top_line_shifts(self):
        # The game dropped the oldest, moved the previous line up and added a new one below.
        self.assertEqual(M.new_part("Shit. Act natural.", "Act natural. I am acting natural."),
                         "I am acting natural.")

    def test_ocr_difference_tolerated(self):
        self.assertEqual(M.new_part("Whoa, dude!", "Wh0a, dude! And don't get cute."), "And don't get cute.")

    def test_none_without_overlap(self):
        self.assertIsNone(M.new_part("Where's the doctor?", "You first. Where's the stuff?"))
        self.assertIsNone(M.new_part("A lot of guys here.", "A lot of guys here."))


if __name__ == "__main__":
    unittest.main()
