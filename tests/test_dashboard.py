"""Run with python -m unittest discover -s tests -v after installing requirements."""
from datetime import date
import importlib.util
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]
READY = all(importlib.util.find_spec(n) for n in ("streamlit","pandas","plotly")) and (
    ROOT / "data/processed/events.csv").is_file()


@unittest.skipUnless(READY, "Dashboard packages and processed data required")
class DashboardTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from pulse.dashboard import load_data
        cls.events, cls.daily, cls.audit = load_data()

    def test_reconciles(self):
        from pulse.dashboard import Selection, activity
        s = Selection(self.events,self.daily)
        self.assertEqual(s.rc["events"],822)
        self.assertEqual(s.rc["tracks"],221)
        self.assertAlmostEqual(s.rc["mean_momentum"],17.309875,places=5)
        self.assertAlmostEqual(s.index,105.73,places=2)
        self.assertEqual(s.rc["scored"],800)
        for unit in ["Weekly","Daily","Monthly"]:
            result = activity(s,self.daily.date.min(),self.daily.date.max(),unit)
            self.assertEqual(result["Re-entries"].sum(),822)
            self.assertEqual(result["First observations"].sum(),482)

    def test_one_day_no_invented_start(self):
        from pulse.dashboard import select
        day = date(2024,5,19)
        starts, shown = select(self.events,self.daily,day,day,artists=["Jimin"])
        self.assertIn("Like Crazy", shown.song.tolist())
        self.assertNotIn("Like Crazy", starts.song.tolist())

    def test_track_and_type(self):
        from pulse.dashboard import select
        start,end = date(2024,5,18), date(2025,11,27)
        tid = self.events.loc[self.events.song=="Armageddon","track_id"].iloc[0]
        starts, shown = select(self.events,self.daily,start,end,["aespa"],[tid],"Album","Clean",3)
        self.assertEqual(len(starts[starts.kind=="reentry"]),3)
        self.assertEqual(set(shown.track_id),{tid})
        for extra in [{"release":"Single"},{"minimum":4},{"content":"Explicit"}]:
            _, positions = select(self.events,self.daily,start,end,tracks=[tid],**extra)
            self.assertTrue(positions.empty)

    def app(self):
        from streamlit.testing.v1 import AppTest
        return AppTest.from_file(str(ROOT/"app.py"),default_timeout=30).run()

    def test_pages_and_downloads(self):
        a = self.app()
        for name in ["Overview","Chart explorer","Comebacks","Momentum","Content","Fandom","Data & methods"]:
            a.radio[0].set_value(name).run()
            self.assertFalse(a.exception, name)
            self.assertTrue(a.get("download_button"),name)
            if name!="Data & methods":
                self.assertTrue(a.get("plotly_chart"),name)
            if name=="Content":
                for option in ["Album size","Duration","Explicit content"]:
                    a.selectbox(key="attr").set_value(option).run()
                    self.assertFalse(a.exception,option)

    def test_filters_and_empty_reset(self):
        a = self.app()
        a.multiselect(key="artists").select("aespa").run()
        a.button(key="go_track").click().run()
        self.assertEqual(a.radio[0].value,"Chart explorer")
        a.slider(key="minimum").set_value(27).run()
        self.assertTrue(a.info)
        a.button[0].click().run()
        self.assertFalse(a.exception)
        self.assertEqual(a.slider(key="minimum").value,0)
        self.assertFalse(a.multiselect(key="artists").value)
        a.date_input(key="dates").set_value((date(2025,3,14),date(2025,3,14))).run()
        self.assertTrue(a.info)
        self.assertFalse(a.exception)

    def test_small_selection(self):
        a = self.app()
        a.date_input(key="dates").set_value((date(2025,10,7),date(2025,10,7))).run()
        a.multiselect(key="artists").select("aespa").run()
        for page in ["Overview","Chart explorer","Content","Fandom","Momentum","Comebacks"]:
            a.radio[0].set_value(page).run()
            self.assertFalse(a.exception,page)

    def test_coverage_and_partial_periods(self):
        from pulse.dashboard import Selection, activity
        s = Selection(self.events, self.daily)
        for unit in ["Monthly", "Weekly", "Daily"]:
            t = activity(s, date(2024,5,18), date(2025,11,27), unit, self.audit["calendar"])
            self.assertEqual(t.index[0].date(), date(2024,5,18))
            self.assertEqual(t["Comparable days"].sum(), 548)
            self.assertEqual(t["Re-entries"].sum(), 822)
            self.assertEqual(t["First observations"].sum(), 482)
        self.assertEqual(t["Re-entries"].isna().sum(), 11)
        self.assertTrue(t.loc["2025-03-14":"2025-03-15", "Re-entries"].isna().all())
        self.assertTrue((t["Re-entries"]==0).any())

    def test_gap_comparison(self):
        a = self.app()
        a.radio[0].set_value("Comebacks").run()
        for days in [1,2,7]:
            a.button_group(key="gap_limit").set_value(days).run()
            self.assertFalse(a.exception)
            expected = self.events[self.events.gap_days >= days]
            self.assertEqual(len(a.dataframe[0].value),len(expected))
            self.assertEqual(len(a.dataframe[1].value),expected.track_id.nunique())

        a.button[0].click().run()
        self.assertEqual(a.button_group(key="gap_limit").value, 1)
        self.assertEqual(len(a.dataframe[0].value), 822)

    def test_overview_missing_values(self):
        a = self.app()
        self.assertEqual(a.dataframe[0].value["Momentum"].isna().sum(),22)
        self.assertTrue(any("22 of 822" in element.value for element in a.markdown))
        self.assertEqual(a.dataframe[0].value.Entry.dtype.kind, "M")
