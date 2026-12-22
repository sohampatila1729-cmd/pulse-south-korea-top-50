# PULSE | Dashboard verification

**Scope** · Local Streamlit dashboard with the supplied historical playlist, Python 3.11, Streamlit 1.69.0, pandas 2.3.3 and Plotly 6.9.0.

## Reproducible checks

From the project root with the environment active, run both commands.

```sh
python -m unittest discover -s tests
python -m tests.check_server
```

The full suite has 26 checks, including tests that rely on the original CSV. The portable archive
contains processed data for the app. Tests that require the original CSV skip if it is missing.
The additional check runs a Streamlit session in process and reads the actual CSV responses.

## Reference results

| Check | Result with the full selection |
|---|---|
| Chart activity | 19 monthly rows from May 2024 through November 2025 |
| Usable charts | 554 days split into 6 continuous periods |
| Comparable dates | 548 dates with a usable chart on the previous day |
| Returns and first observations | 822 and 482 |
| Scored returns | 800 scored, 22 incomplete |
| Median return duration | 2 days |
| Most returns | Our Blues, Our Life by Lim Young Woong, 27 |
| Album index | 105.73 per event and 97.25 with equal track weights |

The 11 dates without an entry comparison consist of four missing charts, one conflicting chart
date and six segment starts. A blank count on these dates is different from a day with zero returns.

## Live interface review

All seven views opened in the local browser. The date field was checked for overflow,
the activity chart showed its first and last observed months, and unfinished returns showed
a dash with an explanation. Switching pages after scrolling returned the next view to the top.

| Comebacks selection | Return events | Tracks | Estimated share still charting on day 7 |
|---|---:|---:|---:|
| All | 822 | 221 | 24.4% |
| At least two days out | 499 | 187 | 21.0% |
| At least seven days out | 151 | 97 | 24.7% |

These groups overlap. The comparison changes which confirmed events are included,
without joining separate runs or changing the source history. Repeated events from the
same track are related. The figures do not establish a causal effect of time away.

## Remaining release checks

The public host, repository access and submission links must be verified separately.
The local loopback address is only for the computer running the application.
