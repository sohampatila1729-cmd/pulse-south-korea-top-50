import unittest
from collections import Counter, defaultdict
from datetime import date

from pulse.audit import SOURCE, DAY
from pulse.events import build_events, profile, spike
from pulse.kpis import album_index, leaderboard, survival, summarize
from pulse.prepare import prepare


BASE = date(2025, 1, 1)


def obs(day, rank=40, pop=80, track="A", segment=1):
    return dict(track_id=track, song=track, artist="Group", album_type="single",
                is_explicit=False, total_tracks=1, duration_min=3.0,
                date=BASE + day * DAY, position=rank, popularity=pop, segment=segment)


class AnalyticsTests(unittest.TestCase):
    def test_entry_exit_gap_and_rank_signs(self):
        rows = [obs(0, track="B"), obs(1, 32, 70), obs(2, track="B"), obs(3, 26, 74),
                obs(4, 20, 75), obs(5, track="B"), obs(6, 50), obs(7, track="B")]
        a, b, c = [e for e in build_events(rows) if e["track_id"] == "A"]
        self.assertEqual(a["kind"], "first_observed")
        self.assertEqual(a["exit_date"], BASE + 2 * DAY)
        self.assertEqual((b["gap_days"], b["rank_jump"], b["gap_pop_rate"]), (1, 6, 2))
        self.assertEqual((b["recovery_speed"], b["retention_days"]), (6, 2))
        self.assertEqual((c["rank_jump"], c["days_since_reentry"]), (-30, 3))
        self.assertIsNone(c["rank_sd"])
        self.assertEqual(c["recovery_speed"], 0)

    def test_no_bridge_across_missing_snapshot(self):
        events = build_events([obs(0), obs(2, track="B", segment=2), obs(3, segment=2)])
        self.assertEqual([e["kind"] for e in events], ["boundary", "boundary", "history_gap"])
        self.assertTrue(all(e["momentum"] is None for e in events))
        self.assertIsNone(events[0]["exit_date"])

    def test_censoring_and_peak_window(self):
        rows = [obs(i, 42 - i) for i in range(8)]
        part = profile(rows[:6], rows[5]["date"])
        self.assertIsNone(part["momentum"])
        full = profile(rows, rows[7]["date"])
        self.assertEqual((full["peak_rank_7d"], full["peak_rank"]), (36, 35))
        self.assertIsNotNone(full["momentum"])
        self.assertIsNone(full["retention_days"])

    def test_zero_endpoints_and_decay(self):
        e = profile([obs(1, 30, 0), obs(2, 20, 80), obs(3, 26, 80)], BASE + DAY*4)
        self.assertEqual((e["post_peak_decay"], e["max_pop_rise_7d"]), (6, 0))
        self.assertIsNone(e["pop_rate_per_day"])
        self.assertAlmostEqual(e["momentum_with_zeros"] - e["momentum"], 25)

    def test_scale_and_album_denominator(self):
        self.assertEqual(spike(0, 0, 50, 0), 0)
        self.assertEqual(spike(30, 50, 1, 10), 100)
        a = dict(track_id="A", album_type="album", momentum=30)
        b = dict(track_id="B", album_type="album", momentum=0)
        s = dict(track_id="S", album_type="single", momentum=10)
        self.assertIsNone(album_index([a, b]))
        self.assertEqual(album_index([a, a, b, s]), 200)
        self.assertEqual(album_index([a, a, b, s], by_track=True), 150)

    def test_survival_with_censoring(self):
        data = [dict(observed_days=n, right_censored=flag)
                for n, flag in [(1, True), (1, False), (2, False), (3, False)]]
        curve = survival(data)
        self.assertEqual([x["retained"] for x in curve], [1, .75, .375])
        self.assertEqual(curve[-1]["survival_after_day"], 0)


@unittest.skipUnless(SOURCE.exists(), "Original source is optional for synthetic tests")
class SourceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows, cls.rejected, cls.audit = prepare(SOURCE)
        cls.events = build_events(cls.rows)
        cls.tracks = leaderboard(cls.events)
        cls.stats, _ = summarize(cls.events, cls.tracks, cls.rows)

    def test_lineage_and_coverage(self):
        self.assertEqual(len(self.rows), 27700)
        self.assertEqual(len(self.rejected), 100)
        self.assertEqual({r["source_record"] for r in self.rows + self.rejected}, set(range(1, 27801)))
        self.assertTrue(all(abs(r["duration_min"] * 60000 - r["duration_ms"]) < .031 for r in self.rows))
        counts = Counter(r["event_id"] for r in self.rows)
        self.assertEqual(counts, {e["event_id"]: e["observed_days"] for e in self.events})

    def test_independent_daily_set_reconstruction(self):
        # Reconstruct returns by daily set subtraction, independently of the spell algorithm.
        days = defaultdict(set)
        for row in self.rows:
            days[row["date"]].add(row["track_id"])
        seen, previous, expected = set(), set(), set()
        for day in sorted(days):
            if day - DAY not in days:
                seen.clear()
                previous = set()
            today = days[day]
            expected.update((day, tid) for tid in (today - previous) & seen)
            previous = today
            seen |= today
        actual = {(e["entry_date"], e["track_id"]) for e in self.events if e["kind"] == "reentry"}
        self.assertEqual(expected, actual)
        self.assertEqual(len(actual), 822)

    def test_scoring_and_counts(self):
        self.assertEqual(len(self.tracks), 537)
        self.assertEqual(sum(t["reentries"] for t in self.tracks), 822)
        self.assertEqual(self.stats["multiple_returns"], 131)
        self.assertAlmostEqual(self.stats["album_index"], 105.73, places=2)
        self.assertEqual(self.stats["cohorts"]["reentry"]["scored"], 800)
        self.assertEqual(self.stats["cohorts"]["reentry"]["median_retention"], 2)
        for table, field in [(self.tracks, "fandom_proxy"), (self.events, "momentum")]:
            self.assertTrue(all(x[field] is None or 0 <= x[field] <= 100 for x in table))
