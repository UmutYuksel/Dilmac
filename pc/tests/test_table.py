"""A table on screen (an item's details in a menu, Hogwarts Legacy's wand: "Wood Type : ... Aspen") keeps its rows:
it is translated label by label and shown as a table, not flattened into one long subtitle."""
import asyncio
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import ocr as O  # noqa: E402


def piece(txt, x, w, y, h=0.022):
    return O.OcrLine(txt, x, y, w, h)


# The wand screen of Hogwarts Legacy: a title, then labels on the left and values on the right of each row.
WAND = [piece("SPIRAL - GREEN-GREY", 0.44, 0.12, 0.70)]
for i, (label, value) in enumerate([("Wood Type :", "Aspen"), ("Core Type :", "Phoenix Feather"),
                                    ("Flexibility :", "Solid"), ("Wand Length :", "Fourteen and a quarter inches")]):
    y = 0.74 + i * 0.03
    WAND += [piece(label, 0.40, 0.07, y), piece(value, 0.56 - 0.01 * len(value.split()), 0.04 + 0.02 * len(value.split()), y)]


class TableTest(unittest.TestCase):
    def test_wand_table_keeps_rows(self):
        rows = O.rows(WAND)
        self.assertIn("\t", rows[1].txt)  # label and value are two columns
        self.assertEqual(O.joined(rows), "SPIRAL - GREEN-GREY\nWood Type: Aspen\nCore Type: Phoenix Feather\n"
                                         "Flexibility: Solid\nWand Length: Fourteen and a quarter inches")
        blocks = O.split_into_blocks(rows, 0.049)
        self.assertEqual(len(blocks), 1)  # "Wood Type:" is not a speaker starting a new subtitle
        self.assertEqual(blocks[0].line_count, 5)

    def test_label_colon_without_columns(self):
        rows = [O.OcrLine("Wood Type: Aspen", 0.4, 0.7, 0.2, 0.02), O.OcrLine("Flexibility: Solid", 0.4, 0.73, 0.2, 0.02)]
        self.assertEqual(O.joined(rows), "Wood Type: Aspen\nFlexibility: Solid")

    def test_dialogue_is_not_a_table(self):
        for texts in (["Burak Cakir: Lumos!", "Burak Cakir: Protego!"],
                      ["Andrew Larson: Absolutely.", "Nerida Roberts: Likely already named them too."],
                      ["Sebastian Sallow: Of course! You're the only one who's ever bested me in a duel.",
                       "The way I see it, I'd be wise to keep an eye on you."],
                      ["Look, you can have all the best intentions in the world,",
                       "but at the end of the day it's dirty work."]):
            rows = [O.OcrLine(t, 0.3, 0.8 + 0.04 * i, 0.4, 0.03) for i, t in enumerate(texts)]
            self.assertIsNone(O.table_rows(rows), texts)
            self.assertNotIn("\n", O.joined(rows))

    def test_one_row_is_not_a_table(self):
        self.assertIsNone(O.table_rows([O.OcrLine("Wood Type: Aspen", 0.4, 0.7, 0.2, 0.02)]))

    def test_translated_label_by_label(self):
        import subtitler as A

        class FakeTranslator:
            def __init__(self):
                self.asked = []

            def translate(self, s):
                self.asked.append(s)
                return {"SPIRAL - GREEN-GREY": "SARMAL - YEŞİL-GRİ", "Wood Type": "Ahşap Türü", "Aspen": "Titrek Kavak",
                        "Flexibility": "Esneklik", "Solid": "-"}[s], "Google"

        t = FakeTranslator()
        tr, src = asyncio.run(A.translate_table(t, "SPIRAL - GREEN-GREY\nWood Type: Aspen\nFlexibility: Solid"))
        self.assertEqual(tr, "SARMAL - YEŞİL-GRİ\nAhşap Türü: Titrek Kavak\nEsneklik: Solid")  # "-": left in English
        self.assertEqual(src, "Google, tablo")
        self.assertNotIn("Wood Type: Aspen", t.asked)  # never as "Speaker: line"

    def test_word_gaps_stay_spaces(self):
        a, b = piece("Pick up", 0.40, 0.08, 0.8, 0.03), piece("Dr. Bill", 0.485, 0.07, 0.8, 0.03)
        self.assertEqual(O.rows([a, b])[0].txt, "Pick up Dr. Bill")


if __name__ == "__main__":
    unittest.main()
