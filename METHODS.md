# PULSE | Reproducible KPI definitions

## Observation rules

The analysis follows song and artist credit pairs, not people or verified recording IDs.
Normalize both strings with Unicode NFC, case folding and whitespace cleanup, preserving
version names, features and punctuation. Use the most frequent original spelling for display.
A stable ID identifies the pair. The same recording with different credits can split into two IDs.
Source record numbers are one-based and exclude the header. Durations are in minutes and milliseconds.

A chart needs all ranks 1–50, each once, and 50 distinct pairs. Set conflicting or incomplete
dates aside. Start a new segment after every unusable day. Leave the source file intact.
Retain unchanged charts with flags. A repeated snapshot can make a run appear longer.
Keep popularity zeros visible. Flag changes of at least 30 points either way and pairs containing
a zero for review. Large nonzero changes are retained. The 30-point cutoff is a diagnostic choice.

Each uninterrupted sequence of appearances is one run. Assign release type, track count,
duration and explicit flag from its first observed row. Build runs on full history before
filtering by date. Partial views should select events by entry date and retain their follow-up.

| Event label | Interpretation |
|---|---|
| boundary | Present on the first day of a segment. True start unknown. |
| first_observed | First record for this pair, preceded by a complete chart without it. |
| history_gap | Seen in an earlier segment, absent at this segment's start, now observed again. |
| reentry | Earlier appearance and at least one confirmed day out in this same segment. |

Only first_observed and reentry enter the main comparison. A gap can hide genuine returns.
This conservative definition trades some coverage for fewer false positives.

## Six KPIs

1. **Re-entry frequency.** Count confirmed returns per pair. The exit date is the first
   complete absent day. Gap days equal the return date minus that exit date. Time since
   the preceding return measures a separate interval within one segment. An alternate
   count requires at least two absent days. Report exposure alongside counts.
2. **Momentum spike score.** Use the entry date and up to six following days in that run.
   If the song exits earlier, its window ends there. If coverage ends while the song is
   present before day seven, leave the score blank. Define B(x,c) as x divided by c and
   clipped to the interval [0,1]. Let P be the best rank, G the entry rank minus P, V the
   recovery speed, and U the largest positive daily popularity change between nonzero
   scores. Assign no rise credit when no increase is observed. Keep the raw rise missing
   when no valid pair exists. The score is
   **35 B(G,10) + 25 B(U,3) + 25 (50 − P)/49 + 15 B(V,3)**.
   A one-day run earns only peak-rank credit. This score measures observed evidence,
   so longer runs have more chances to score. Its caps and weights are design choices,
   not fitted probabilities. A second version includes zero endpoints.
3. **Post-comeback retention.** Include the return day as day one. Runs still present at
   the last valid day of a segment are right-censored. Their observed duration is a lower
   bound. For each day d, multiply survival through the start of d by
   (1 − exits after d / runs at risk on d) to estimate survival to d+1. Remove runs
   censored at d after accounting for exits. Median duration is the earliest d when
   survival to d+1 is at most one half. This Kaplan–Meier estimate assumes the end of
   observation is unrelated to a track's remaining duration.
4. **Rank recovery speed.** Divide G by days to the earliest best rank in the same
   seven-day window. Set speed to zero if the best rank occurred at entry. Positive
   values mean places gained per day. Separately, rank_jump compares the last observed
   rank before absence with the return rank. A positive jump means improvement.
   No rank is imputed while outside the Top 50.
5. **Album comeback advantage index.** Divide mean scored album-return momentum by
   mean scored single-return momentum and multiply by 100. An index of 100 is parity.
   Exclude compilations. Leave undefined ratios blank. Compare with equal weighting
   of track means within type, two-day gaps and tracks with fixed release type.
6. **Fandom intensity proxy.** For n confirmed returns, add 40 n/(n+3) to 20 times
   each of three averages over scored returns. These averages are B(U,3), B(V,3)
   and min(observed days,7)/7. A track needs one score for a proxy and three scored
   returns to appear in the main ranking. The frequency term reaches half credit at
   three returns. These thresholds are exploratory and frequent movement around rank
   50 can inflate the result. No listener, campaign or streaming-volume data is available.
   The score cannot distinguish fandom, organic interest or promotion.

## Files and additional metrics

| Output in data/processed | Grain and use |
|---|---|
| daily.csv | One usable chart position. Join to events by event_id and tracks by track_id. |
| excluded.csv | All rows from unusable dates with the reason. Dates here retain the source format. |
| events.csv | One run, full-run peaks, entry and exit timing, scores and censoring flags. |
| tracks.csv | One normalized song and artist credit, component scores and return counts. |
| cohorts.csv | Sample sizes and summary KPIs by entry, gap and content group. |
| retention.csv | Daily risk sets, exits, censoring and estimated retention by cohort. |

Full-run peak and volatility use observed days only. Rank SD is the population standard
deviation. Mean absolute movement averages consecutive absolute rank changes.
Decay is the loss in rank from the first full-run peak to the last observed rank divided by
elapsed days. Popularity rates use endpoint differences in points per calendar day.
The gap rate compares last pre-exit and return scores. It does not describe unseen daily
changes. Rates with zero popularity endpoints or no elapsed time are missing.
Blank values indicate unknown or inapplicable measures. Cohort means omit blanks.
Matched comparisons give each eligible track one vote by averaging its return scores first.
Recurrent events are correlated within tracks. Results describe this playlist and period only.
