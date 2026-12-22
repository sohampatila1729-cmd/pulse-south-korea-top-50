"""Rebuild the Phase 2 and 3 outputs with python -m pulse.pipeline."""
import argparse
import csv
import json
from pathlib import Path

from .audit import ROOT, SOURCE, FIELDS
from .prepare import prepare
from .events import build_events
from .kpis import leaderboard, summarize


def write_table(path, rows, fields=None):
    with path.open("w", newline="", encoding="utf-8-sig") as f:
        writer = csv.DictWriter(f, fieldnames=fields or list(rows[0]))
        writer.writeheader()
        for row in rows:
            writer.writerow({k: round(x, 6) if isinstance(x, float) else x for k, x in row.items()})


def render(stats, tracks, events):
    c = stats["cohorts"]
    def fmt(x, percent=False):
        if x is None:
            return "n/a"
        return f"{x:.1%}" if percent else f"{x:.2f}"
    names = {"first_observed": "First observation", "reentry": "Confirmed return",
             "gap_2plus": "Return after 2+ days out", "single": "Single", "album": "Album",
             "explicit": "Explicit", "clean": "Clean",
             "duration_under_3": "Under 3 min", "duration_3_to_under_4": "3 to under 4 min",
             "duration_4plus": "4+ min", "tracks_1": "1 track", "tracks_2_to_6": "2-6 tracks",
             "tracks_7plus": "7+ tracks"}
    comparisons = []
    for key, name in names.items():
        r = c[key]
        comparisons.append(f"| {name} | {r['events']} | {r['tracks']} | {r['scored']} | "
                           f"{fmt(r['mean_momentum'])} | {fmt(r['mean_recovery'])} | "
                           f"{r['median_retention'] or 'n/a'} | {fmt(r['retained_day7'], True)} |")
    eligible = [t for t in tracks if t["evidence"] == "repeat"]
    leaders = [f"| {t['song']} | {t['artist']} | {t['reentries']} | {t['multi_day_gap_returns']} | "
               f"{fmt(t['fandom_proxy'])} |" for t in eligible[:5]]
    by_count = sorted(tracks, key=lambda t: -t["reentries"])
    most = by_count[0]
    re = c["reentry"]
    counts = stats["event_counts"]
    message = "The index depends on the event definition and weighting. Review each estimate before drawing conclusions."
    if ((stats['album_index'] or 0) > 100 and
            all(stats[k] is not None and stats[k] < 100 for k in ('index_equal_tracks', 'index_gap_2plus'))):
        message = "The apparent album advantage reverses when weighting tracks equally or requiring longer gaps."
    return f"""# PULSE | What happens after a chart return?

**{stats['start']} to {stats['end']}** · South Korea Top 50 · {stats['usable_rows']:,} chart positions

**{re['tracks']} of {stats['tracks']} tracks returned at least once.** Together they made {re['events']} confirmed returns.
{stats['multiple_returns']} tracks returned multiple times. The largest count was {most['reentries']} for
**{most['song']}** by {most['artist']}. Of all returns, {re['events'] - c['gap_2plus']['events']} followed only one day out.

## How long does the lift last?

The estimated median run after a return was **{re['median_retention']} days**, counting the return day.
An estimated **{fmt(re['retained_day7'], True)}** remained in the chart on day seven.
A practical test for a label is to review a returning track after 48 hours, then check whether
the lift persists to day seven before extending a campaign. This dataset cannot measure promotion effects.

| Group | Runs | Tracks | Scored | Momentum / 100 | Places/day | Median days | On day 7 |
|---|---:|---:|---:|---:|---:|---:|---:|
{chr(10).join(comparisons)}

All rows after the first two are subsets of returns. Groups overlap. Momentum and recovery speed
use completed seven-day windows or earlier observed exits. Retention uses all runs and accounts
for {re['censored']} unfinished returns. {re['events'] - re['scored']} returns have too little follow-up for a score.
Small groups, especially explicit tracks, should be treated as exploratory.

Across the {stats['matched_tracks']} tracks with both types of score, mean first-observed momentum
was {fmt(stats['matched_first'])} versus {fmt(stats['matched_return'])} for the same tracks' mean comeback scores.
A first observed entry is not necessarily a debut or organic discovery.

## Does release type matter?

| Album momentum relative to singles | Index, singles = 100 |
|---|---:|
| Each return has equal weight | {fmt(stats['album_index'])} |
| Each track has equal weight within release type | {fmt(stats['index_equal_tracks'])} |
| Require two or more days out | {fmt(stats['index_gap_2plus'])} |
| Exclude tracks that change release type | {fmt(stats['index_fixed_type'])} |
| Include zero popularity endpoints | {fmt(stats['index_with_zeros'])} |

{message}
Compare similar release campaigns before reallocating promotion budgets.
Including zero endpoints changed {stats['zero_sensitive']} comeback scores.

## Fandom intensity proxy

The following tracks have at least three scored returns. Compare the two gap columns before
interpreting rank changes as durable interest. This chart-based score cannot verify fan actions.

| Track | Artist credit | Returns | After 2+ days out | Proxy / 100 |
|---|---|---:|---:|---:|
{chr(10).join(leaders)}

## Coverage

{len(events)} observed runs include {counts.get('boundary', 0)} present on the first day of a period and
{counts.get('history_gap', 0)} later appearances with earlier history across an observation gap.
Both groups are excluded from the first-entry and comeback comparisons.
See [Methods](../METHODS.md) for formulas, assumptions and definitions.
"""


def run(source=SOURCE, out=ROOT / "data/processed", reports=ROOT / "reports"):
    rows, rejected, audit = prepare(source)
    events = build_events(rows)
    tracks = leaderboard(events)
    stats, curves = summarize(events, tracks, rows)
    stats.update(source_sha256=audit["sha256"], start=audit["first"], end=audit["last"],
                 usable_rows=len(rows), excluded_rows=len(rejected))
    if len(rows) + len(rejected) != audit["rows"] or sum(e["observed_days"] for e in events) != len(rows):
        raise ValueError("Row reconciliation failed")
    if len({e["event_id"] for e in events}) != len(events):
        raise ValueError("Overlapping event identifiers")
    out.mkdir(parents=True, exist_ok=True)
    reports.mkdir(parents=True, exist_ok=True)
    write_table(out / "daily.csv", rows)
    write_table(out / "excluded.csv", rejected, ["source_record", "reason", *FIELDS])
    write_table(out / "events.csv", events)
    write_table(out / "tracks.csv", tracks)
    write_table(out / "retention.csv", curves, ["cohort", "day", "at_risk", "retained", "exits", "censored", "survival_after_day"])
    write_table(out / "cohorts.csv", [dict(cohort=k, **v) for k, v in stats["cohorts"].items()])
    (reports / "metrics.json").write_text(json.dumps(stats, indent=2, allow_nan=False) + "\n", encoding="utf8")
    (reports / "findings.md").write_text(render(stats, tracks, events), encoding="utf8")
    print(f"{len(rows):,} positions | {len(events):,} runs | {len(tracks)} tracks | "
          f"{stats['cohorts']['reentry']['events']} confirmed returns")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, default=SOURCE)
    parser.add_argument("--out", type=Path, default=ROOT / "data/processed")
    parser.add_argument("--reports", type=Path, default=ROOT / "reports")
    args = parser.parse_args()
    run(args.input, args.out, args.reports)
