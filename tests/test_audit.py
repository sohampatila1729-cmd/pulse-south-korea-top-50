import csv
import tempfile
import unittest
from pathlib import Path

from pulse.audit import FIELDS, SOURCE, analyse, classify, identity, validate
from pulse.report import render


def chart(date="01-02-2025"):
    return [dict(zip(FIELDS, (date, str(i), f"Song {i}", "Band", "75", "200000",
                              "album", "9", "FALSE", "https://example.org/art")))
            for i in range(1, 51)]


class AuditTests(unittest.TestCase):
    def inspect_rows(self, rows):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "fixture.csv"
            with path.open("w", newline="", encoding="utf-8") as f:
                writer = csv.DictWriter(f, fieldnames=FIELDS)
                writer.writeheader()
                writer.writerows(rows)
            return analyse(path)

    def test_normalization_preserves_versions(self):
        base = dict(song="  Like   Crazy ", artist="JIMIN")
        self.assertEqual(identity(base), ("like crazy", "jimin"))
        self.assertNotEqual(identity(base), identity(dict(base, song="Like Crazy (Remix)")))

    def test_rank_set_and_identity(self):
        rows = chart()
        self.assertEqual(classify(rows[::-1]), "usable")
        self.assertEqual(classify(rows[:-1]), "invalid_ranks")
        rows[0]["position"] = "2"
        self.assertEqual(classify(rows), "invalid_ranks")
        rows[0].update(position="1", song=" SONG  2 ")
        self.assertEqual(classify(rows), "duplicate_song")

    def test_duplicate_vs_conflict(self):
        self.assertEqual(classify(chart() * 2), "duplicate")
        second = chart()
        second[-1]["song"] = "Different"
        self.assertEqual(classify(chart() + second), "conflict")

    def test_gap_and_conflict_break_continuity(self):
        conflict = chart("04-02-2025") + chart("04-02-2025")
        conflict[-1]["song"] = "Other"
        a = self.inspect_rows(chart() + chart("03-02-2025") + conflict + chart("05-02-2025"))
        self.assertEqual([d["segment"] for d in a["calendar"]], [1, "", 2, "", 3])
        self.assertEqual(a["consecutive_pairs"], 0)
        self.assertEqual(a["usable_rows"], 150)

    def test_zero_dips_and_repeated_ranks(self):
        mid = chart("02-02-2025")
        mid[0]["popularity"] = "0"
        a = self.inspect_rows(chart() + mid + chart("03-02-2025"))
        self.assertEqual((a["isolated_zeros"], a["large_changes"]), (1, 2))
        self.assertEqual(a["repeated_rankings"], 2)
        self.assertEqual(a["calendar"][1]["same_data_except_date"], 0)

    def test_score_boundaries(self):
        row = chart()[0]
        for value in ("0", "100"):
            self.assertEqual(list(validate(dict(row, popularity=value))), [])
        for value in ("-1", "101", "unknown", ""):
            self.assertIn("popularity", validate(dict(row, popularity=value)))

    def test_invalid_date(self):
        with self.assertRaisesRegex(ValueError, "Invalid date"):
            self.inspect_rows(chart("31-02-2025"))

    @unittest.skipUnless(SOURCE.exists(), "Local source file is optional for synthetic tests")
    def test_supplied_snapshot(self):
        a = analyse(SOURCE)
        self.assertEqual((a["rows"], a["calendar_days"], a["usable_days"]), (27800, 559, 554))
        self.assertEqual(a["conflicts"]["2025-03-01"]["shared_tracks"], 48)
        self.assertEqual(a["segments"], 6)
        self.assertEqual(a["normalized_pairs"], 537)
        self.assertEqual(a["invalid"], {})
        self.assertIn("27,700", render(a))
