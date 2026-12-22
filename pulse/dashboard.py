"""Filter existing runs without recomputing event boundaries from a cropped calendar."""
from pathlib import Path
import json
import pandas as pd

from .kpis import album_index, describe, leaderboard, survival

ROOT = Path(__file__).resolve().parents[1]
TABLES = ROOT / "data/processed"
SOURCE_FILES = [TABLES / "events.csv", TABLES / "daily.csv", ROOT / "reports/audit.json"]


def load_data():
    opts = dict(keep_default_na=False, na_values=[""])
    ev = pd.read_csv(SOURCE_FILES[0], parse_dates=["entry_date", "exit_date", "peak_date",
                                                  "previous_exit", "last_seen"], **opts)
    day = pd.read_csv(SOURCE_FILES[1], parse_dates=["date"], **opts)
    audit = json.loads(SOURCE_FILES[2].read_text(encoding="utf8"))
    if len(day) != audit["usable_rows"] or day.event_id.nunique() != len(ev) or (
            set(day.event_id) != set(ev.event_id)):
        raise ValueError("The audit and processed tables are out of sync. Rebuild both.")
    return ev, day, audit


def records(frame):
    # The analytical engine uses None to mark missing scores, not IEEE NaN.
    return frame.astype(object).where(frame.notna(), None).to_dict("records")


def select(ev, day, start, stop, artists=(), tracks=(), release="All", content="All", minimum=0):
    candidates = ev.loc[(ev.last_seen >= pd.Timestamp(start)) & (ev.entry_date <= pd.Timestamp(stop))]
    if artists:
        candidates = candidates[candidates.artist.isin(artists)]
    if tracks:
        candidates = candidates[candidates.track_id.isin(tracks)]
    if release != "All":
        candidates = candidates[candidates.album_type == release.lower()]
    if content != "All":
        candidates = candidates[candidates.is_explicit == (content == "Explicit")]
    starts = candidates[candidates.entry_date >= pd.Timestamp(start)]
    if minimum:
        counts = starts.loc[starts.kind == "reentry", "track_id"].value_counts()
        ids = counts[counts >= minimum].index
        starts = starts[starts.track_id.isin(ids)]
        candidates = candidates[candidates.track_id.isin(ids)]
    visible = day.loc[day.date.between(pd.Timestamp(start), pd.Timestamp(stop)) &
                      day.event_id.isin(candidates.event_id)]
    return starts, visible


class Selection:
    def __init__(self, starts, visible):
        self.starts, self.visible = starts, visible
        self.returns = starts[starts.kind == "reentry"]
        self.first = starts[starts.kind == "first_observed"]
        self.r, self.f = records(self.returns), records(self.first)
        self.rc, self.fc = describe(self.r), describe(self.f)
        self.index = album_index(self.r)
        self.songs = pd.DataFrame(leaderboard(self.r)) if self.r else pd.DataFrame()
        self.covers = visible.drop_duplicates("track_id", keep="last").set_index("track_id").album_cover_url.to_dict()

    def curves(self):
        return [(name, pd.DataFrame(survival(data))) for name, data in
                [("Re-entry", self.r), ("First observation", self.f)] if data]


def activity(selection, start, stop, unit, calendar=None):
    freq = {"Daily": "D", "Weekly": "W-SUN", "Monthly": "M"}[unit]
    periods = pd.period_range(start, stop, freq=freq)
    def count(df):
        return df.entry_date.dt.to_period(freq).value_counts().reindex(periods, fill_value=0)
    table = pd.DataFrame({"Re-entries": count(selection.returns), "First observations": count(selection.first)})
    if calendar is not None:
        # A count requires both today and yesterday's reliable chart.
        transitions = pd.DatetimeIndex([d["date"] for d in calendar
                                        if d["same_ranks_as_yesterday"] != ""])
        transitions = transitions[(transitions >= pd.Timestamp(start)) & (transitions <= pd.Timestamp(stop))]
        coverage = transitions.to_period(freq).value_counts().reindex(periods, fill_value=0)
        if (coverage == 0).any():
            table.loc[coverage == 0, :] = float("nan")
        table["Comparable days"] = coverage
    table.index = table.index.start_time.where(table.index.start_time >= pd.Timestamp(start), pd.Timestamp(start))
    table.index.name = "Period"
    return table
