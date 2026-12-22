# PULSE · South Korea Top 50

How long does a song stay on the chart after it comes back? PULSE follows 537 tracks across 554 complete daily playlists from 18 May 2024 to 27 November 2025.

[Research paper (PDF)](output/pdf/PULSE-Research-Paper.pdf) · [Government briefing (PDF)](output/pdf/PULSE-Executive-Summary.pdf) · [Findings](reports/findings.md) · [Methods](METHODS.md) · [Source audit](reports/audit.md)

![Estimated share still charting over 30 days. On day seven, 45.5% of first observations and 24.4% of re-entries remain.](reports/retention.svg)

## What the data show

- **221 tracks returned 822 times.** Of those returns, 323 followed a single day outside the chart. Requiring at least two days outside leaves 499 returns.
- **The median return lasted two days.** Most returns began close to the cutoff. Among runs starting at positions 41–50, both first observations and returns had a median duration of two days.
- **The release comparison depends on weighting.** With singles set to 100, the album momentum index was 105.73 per return and 97.25 when each track had equal weight within its release type.

A return means that a track appeared again after a confirmed absence within a continuous observation period. A first observation may come long after release. The fandom score summarizes chart behavior. The data contain no individual listening histories, promotional schedules or verified fandom labels.

## Try the dashboard

Use Python 3.11. The processed tables are included, and the app needs no API keys. From the repository root, activate a virtual environment and run the following commands.

```sh
python -m pip install -r requirements.txt
python -m streamlit run app.py
```

On Windows, you can also run `Install-Dashboard.cmd` once, then `Start-PULSE.cmd`. The application reads historical snapshots. Cover art loads from the supplied image URLs when available.

| Section | What to try |
| --- | --- |
| Overview | Switch chart activity between daily, weekly and monthly counts. Download the event log. |
| Chart explorer | Select Armageddon by aespa. Compare rank and popularity near October 2025. |
| Comebacks | Change the minimum time outside the chart from one to two to seven days. The counts move from 822 to 499 to 151. |
| Momentum | Compare first observations and returns, then inspect first-week scores and post-peak movement. |
| Content | Compare album tracks and singles under different weighting rules. Explore duration, release size and explicit content. |
| Fandom | Check how many scored returns support a high ranking. Compare two artist credits. |
| Data & methods | Review the five excluded dates, download the paper and policy brief, and inspect all six definitions. |

The date filter selects run starts. Each run retains its complete follow-up. Chart explorer shows daily positions within the chosen dates. The threshold in Comebacks applies only to that section.

## Verify the analysis

```sh
python -m unittest discover -s tests -v
python -m tests.check_server
python -m pulse.paper_checks
```

The server check exercises a Streamlit session and validates the two Overview downloads. The [supplementary analysis](reports/paper-checks.json) uses 5,000 track-level resamples and checks how entry rank, absence length and artist-credit matching affect the findings.

The source CSV stays outside the repository. To rebuild from an authorized copy, place `Atlantic_South_Korea.csv` in `data/raw/` and run the commands below in a separate working copy. This regenerates the processed data and reports, including extra internal audit columns. Four source-dependent tests skip when the original CSV is absent.

```sh
python -m pulse.audit
python -m pulse.pipeline
python -m pulse.paper_checks
python -m unittest discover -s tests -v
```

## Project structure

| Path | Contents |
| --- | --- |
| `app.py`, `pulse/views.py`, `pulse/ui.py` | Streamlit entry point, pages and chart components |
| `pulse/audit.py`, `pulse/prepare.py` | Calendar checks, normalization and observation periods |
| `pulse/events.py`, `pulse/kpis.py` | Chart runs, scoring and retention estimates |
| `data/processed/` | Dashboard observations and event summaries |
| `reports/`, `output/pdf/` | Reproducible estimates, methods checks and written deliverables |
| `tests/` | Unit, dashboard and server checks |

For Streamlit Community Cloud, select the `main` branch, `app.py` and Python 3.11.

**Soham Nilesh Patil** · Machine Learning Intern · Unified Mentor

Independent internship analysis of the supplied South Korea Top 50 snapshots. The paper is an unpublished research manuscript.
