"""Render the source audit in a form a reviewer can read without running Python."""


def render(a):
    days = a["calendar"]
    missing = sum(d["status"] == "missing" for d in days)
    expected = a["calendar_days"] * 50
    extra = sum(max(d["rows"] - 50, 0) for d in days)
    partial = sum(50 - d["rows"] for d in days if 0 < d["rows"] < 50)
    exact = sum(d["same_data_except_date"] == 1 for d in days)
    issues = []
    for d in days:
        if d["status"] == "usable":
            continue
        detail = "No observation" if d["status"] == "missing" else d["status"].replace("_", " ")
        if d["date"] in a["conflicts"]:
            c = a["conflicts"][d["date"]]
            detail = (f"Two charts share {c['shared_tracks']} tracks. "
                      f"Only {c['same_rank']} hold the same rank.")
        issues.append(f"| {d['date']} | {d['rows']} | {detail} |")
    issue_table = "\n".join(issues) or "| — | — | No exceptions |"
    low, high = a["ranges"]["duration_ms"]
    duration = f"{low / 60000:.2f}–{high / 60000:.2f} minutes" if low else "unavailable"
    types = a["album_types"]
    meta = a["varying_metadata"]
    return f"""# PULSE | South Korea Top 50 data audit

**{a['first']} to {a['last']}** · Source file `{a['file']}`

Use **{a['usable_rows']:,} chart positions** from **{a['usable_days']} complete, unambiguous days**.
The calendar splits into {a['segments']} continuous periods. The raw CSV remains unchanged.

## Reconciliation

| Measure | Count |
|---|---:|
| Calendar days | {a['calendar_days']:,} |
| Dates present | {a['observed_days']:,} |
| Expected rows at 50 per day | {expected:,} |
| Rows lost to {missing} missing dates | −{missing * 50:,} |
| Missing positions on partial dates | {partial:,} |
| Rows above the daily limit | +{extra:,} |
| Raw rows | **{a['rows']:,}** |
| Rows held out on ambiguous or invalid dates | {a['rows'] - a['usable_rows']:,} |

A usable day contains positions 1 through 50 exactly once, with 50 distinct, nonblank
song–artist pairs. A repeated date with two conflicting lists has no reliable ordering
within the day. Removing just the {a['exact_duplicate_excess']} excess identical rows would leave conflicting ranks.

| Date | Rows | Reason for review |
|---|---:|---|
{issue_table}

## How to count a comeback

A confirmed re-entry requires a previous appearance, at least one complete chart
without the song, and a return within the same continuous period. A missing chart
cannot establish an exit. Treat appearances on a period's first day as already
present and ongoing runs on its last day as incomplete. A chart return alone
cannot identify a promotional campaign or prove fan coordination.

## Identity and content checks

- The source contains {a['raw_pairs']} exact title–credit pairs and {a['artist_credits']} distinct artist credit strings, including collaborations.
- Unicode NFC normalization, case folding and whitespace cleanup yield {a['normalized_pairs']} candidate pairs. {a['usable_pairs']} remain on usable dates. Preserve remix labels, punctuation and credit order. There is no persistent track ID.
- Raw release labels cover {types.get('single', 0):,} single rows, {types.get('album', 0):,} album rows and {types.get('compilation', 0):,} compilation row{"" if types.get("compilation") == 1 else "s"}. Keep compilations separate from the two-group comparison.
- Release type varies for {meta['album_type']} pairs, track count for {meta['total_tracks']} and duration for {meta['duration_ms']}. Use the metadata recorded at each entry. Check whether results change when mixed release types are excluded.
- {a['explicit'].get('TRUE', 0):,} rows are marked explicit. The source duration range is {duration}.
- Blank cells total {sum(a['blanks'].values())}. Field validation flags total {sum(a['invalid'].values())}. See [audit.json](audit.json) for the individual checks.

## Popularity and repeated charts

Raw scores span {a['ranges']['popularity'][0]}–{a['ranges']['popularity'][1]} with {a['zero_scores']} zeros.
Among {a['consecutive_pairs']:,} consecutive track-day comparisons on usable dates,
{a['large_changes']} move by at least 30 points in either direction. This is an exploratory review threshold.
There are {a['isolated_zeros']} zero scores between two positive scores on consecutive days.
Keep zeros in the source and check the impact of excluding zero endpoints before
interpreting extreme changes. Use point changes to avoid division by zero.

On {a['repeated_rankings']} dates the entire ranking matches the previous day.
On {exact} of those dates every field except the date matches. Retain these
observations with flags because the source does not establish why the ranking repeated.

[Daily coverage and continuity flags](calendar.csv) · [Machine-readable audit](audit.json)

Source SHA-256 `{a['sha256']}`
"""
