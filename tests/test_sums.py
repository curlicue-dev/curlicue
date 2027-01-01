"""Totals of tables: exact, and nothing at all when a number can be read in two ways."""
import unittest

import tests.helpers                                        # noqa: F401  (sets the import path)
from harness import documents, sums


class Sums(unittest.TestCase):
    def test_a_meter(self):
        said = sums.told("date,electricity kWh,water m3\n2024-01-01,10412,211\n2024-07-01,11604,239\n2025-01-01,12951,268\n")
        self.assertIn("3 rows", said)
        self.assertIn("electricity kWh: it only ever goes up, like a meter. Used from 2024-01-01 to 2025-01-01: 2539 (2024-01-01 to 2024-07-01: 1192, 2024-07-01 to 2025-01-01: 1347)", said)
        self.assertNotIn("22016", said, "the readings of a meter are never added up by year: a real model took that for the answer")

    def test_a_balance_has_no_total(self):
        said = sums.told("date,spent,balance\n2025-01-01,10,90\n2025-01-02,20,70\n2025-02-01,5,65\n")
        self.assertIn("spent: total 35", said)
        self.assertIn("balance: average 75", said)
        self.assertIn("spent for each date, by month: 2025-01 30, 2025-02 5", said)
        self.assertNotIn("balance for each", said)

    def test_groups_and_a_total_that_is_there_already(self):
        said = sums.told("Datum;Art;Betrag\n01.02.2025;Essen;12,50 €\n03.02.2025;Bahn;1.049,00 €\n05.03.2025;Essen;7,50 €\n06.03.2025;Bahn;1,00 €\nSumme;;1.070,00 €\n")
        self.assertIn("4 rows, without 1 that held a total already", said)
        self.assertIn("Betrag: total 1070,", said)
        self.assertIn("for each Art: Essen 20, Bahn 1050", said)
        self.assertIn("by month: 2025-02 1061.5, 2025-03 8.5", said)

    def test_what_is_not_clear_is_left_alone(self):
        for text in ("a;b\nx;1,234\ny;2,345\n", "a;b\nx;1.234\ny;2.345\n", "name,phone\nA,555123\nB,555124\n", "a,b\nx,1\ny,two\n", "1,2\n3,4\n5,6\n", "Just a text, with commas.\nAnd more, of it.\nAnd more, still.\n", "", "a,b\n1,2\n"):
            with self.subTest(text):
                self.assertEqual(sums.told(text), "")

    def test_ways_to_write_a_number(self):
        for cells, total in ((["1,234.50", "10"], "1244.5"), (["1.234,50", "10"], "1244.5"), (["1 000", "2 000"], "3000"), (["(5.00)", "$7"], "2"), (["0.1", "0.2"], "0.3"), (["1,234,567", "1"], "1234568"), (["1'000", ""], None)):
            with self.subTest(cells):
                found = sums._numbers(cells)
                self.assertEqual(found and sums._say(sum(v for v in found if v is not None)), total)

    def test_it_stands_above_the_table(self):
        text = documents.read("spending.csv", b"what,cost\nbread,2.50\nmilk,1.25\n")
        self.assertTrue(text.startswith("Worked out by Curlicue"))
        self.assertIn("cost: total 3.75", text)
        self.assertTrue(text.endswith("what,cost\nbread,2.50\nmilk,1.25"))
        self.assertEqual(documents.read("notes.txt", b"what,cost\nbread,2.50\nmilk,1.25\n"), "what,cost\nbread,2.50\nmilk,1.25")


if __name__ == "__main__":
    unittest.main()
