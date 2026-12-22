# PULSE | South Korea Top 50 data audit

**2024-05-18 to 2025-11-27** · Source file `Atlantic_South_Korea.csv`

Use **27,700 chart positions** from **554 complete, unambiguous days**.
The calendar splits into 6 continuous periods. The raw CSV remains unchanged.

## Reconciliation

| Measure | Count |
|---|---:|
| Calendar days | 559 |
| Dates present | 555 |
| Expected rows at 50 per day | 27,950 |
| Rows lost to 4 missing dates | −200 |
| Missing positions on partial dates | 0 |
| Rows above the daily limit | +50 |
| Raw rows | **27,800** |
| Rows held out on ambiguous or invalid dates | 100 |

A usable day contains positions 1 through 50 exactly once, with 50 distinct, nonblank
song–artist pairs. A repeated date with two conflicting lists has no reliable ordering
within the day. Removing just the 16 excess identical rows would leave conflicting ranks.

| Date | Rows | Reason for review |
|---|---:|---|
| 2025-03-01 | 100 | Two charts share 48 tracks. Only 20 hold the same rank. |
| 2025-03-14 | 0 | No observation |
| 2025-03-25 | 0 | No observation |
| 2025-07-11 | 0 | No observation |
| 2025-08-13 | 0 | No observation |

## How to count a comeback

A confirmed re-entry requires a previous appearance, at least one complete chart
without the song, and a return within the same continuous period. A missing chart
cannot establish an exit. Treat appearances on a period's first day as already
present and ongoing runs on its last day as incomplete. A chart return alone
cannot identify a promotional campaign or prove fan coordination.

## Identity and content checks

- The source contains 541 exact title–credit pairs and 194 distinct artist credit strings, including collaborations.
- Unicode NFC normalization, case folding and whitespace cleanup yield 537 candidate pairs. 537 remain on usable dates. Preserve remix labels, punctuation and credit order. There is no persistent track ID.
- Raw release labels cover 17,950 single rows, 9,849 album rows and 1 compilation row. Keep compilations separate from the two-group comparison.
- Release type varies for 27 pairs, track count for 32 and duration for 6. Use the metadata recorded at each entry. Check whether results change when mixed release types are excluded.
- 2,655 rows are marked explicit. The source duration range is 0.60–9.13 minutes.
- Blank cells total 0. Field validation flags total 0. See [audit.json](audit.json) for the individual checks.

## Popularity and repeated charts

Raw scores span 0–100 with 95 zeros.
Among 26,055 consecutive track-day comparisons on usable dates,
98 move by at least 30 points in either direction. This is an exploratory review threshold.
There are 2 zero scores between two positive scores on consecutive days.
Keep zeros in the source and check the impact of excluding zero endpoints before
interpreting extreme changes. Use point changes to avoid division by zero.

On 59 dates the entire ranking matches the previous day.
On 5 of those dates every field except the date matches. Retain these
observations with flags because the source does not establish why the ranking repeated.

[Daily coverage and continuity flags](calendar.csv) · [Machine-readable audit](audit.json)

Source SHA-256 `3d131d568c37fab12e85a5e9d919b754e809ced1a855e5e0fc48089b9cf69fc4`
