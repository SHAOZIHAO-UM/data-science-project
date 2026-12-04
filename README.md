# Weather and Citi Bike starts: personal verification case study

**Shao Zihao — Tracker and Quality Reviewer**  
CISC7204 Data Science and Data Visualization · Class D · Team 02 · Completed team study

This companion repository documents my quality-review work on the [original Team 02 semester project](https://github.com/lizhi19930671951-code/cisc7204-Class_D-Team_02-Repository). The team owns the original model and pipeline. My role was to track milestones, reconcile the source inventory and daily table, review the handoffs between preprocessing and analysis, and check the model values, units and wording that appeared in the report, slides and demo. The portfolio script implements a reproducible cross-check of selected released artifacts for this case study; it is not a claim that I wrote the original pipeline or independently refit the model.

## Research question and interpretation

How were temperature and precipitation associated with recorded daily starts in the supplied 2023 non-JC Citi Bike release, after accounting for month and weekday? The team joined daily starts to NOAA Central Park observations. It fitted an ordinary least-squares model with a centered midpoint temperature and its square, precipitation categories, and calendar controls. The team calculated pointwise 95% HAC intervals with seven calendar-day lags.

| Adjusted comparison | Estimated difference in starts per day | Pointwise 95% interval |
| --- | ---: | ---: |
| 60 °F vs. 50 °F | +12,900 | +10,437 to +15,362 |
| 80 °F vs. 70 °F | +10,814 | +5,782 to +15,846 |
| Measurable vs. recorded-zero precipitation | −21,725 | −26,515 to −16,935 |
| Trace vs. recorded-zero precipitation | −3,142 | −6,391 to +107 |

These are conditional associations, not causal effects. Starts are observed activity, not latent demand. Weather at Central Park does not capture conditions at all origins; unmeasured factors can influence results. The monthly chart shows total starts, so unequal month lengths matter and the comparison does not isolate weather.

## Verification evidence

| Check | Result and scope |
| --- | --- |
| Inventory | 40 unique shard entries; totals matched the released audit. |
| Row accounting | 35,106,986 input rows − 324 nonpositive durations − 276 outside-year starts = 35,106,386 retained starts. The upstream audit reports zero duplicate valid IDs; this script does not re-scan the raw ride IDs. |
| Date integrity | 365 distinct, continuous 2023 dates in the released joined table, all paired with the primary station. The rider-category counts reconcile on every date, and the daily sums equal the retained aggregate. |
| Reporting integrity | Both model summaries report 365 days. Four adjusted estimates and their interval endpoints agree across the released summary, temperature contrast table and coefficient table. This checks agreement, not independent statistical re-estimation. |
| Tracked anomalies | 18,196 missing origin coordinates and 6,202 actual-start-month versus archive-month differences in the released audit. These are documented, not interpreted as proof of municipal boundaries or time-zone precision. |

![Monthly recorded Citi Bike starts in 2023](figures/monthly-starts.svg)

![Adjusted temperature and precipitation contrasts with 95 percent intervals](figures/weather-contrasts.svg)

## Data sources and use conditions

- [Citi Bike System Data](https://citibikenyc.com/system-data) supplies the ride records for the upstream study; consult the provider's [Data Use Policy](https://citibikenyc.com/data-sharing-policy) when obtaining or reusing source material. This companion repository does not redistribute raw rides, their identifiers, or the course archive.
- [NOAA NCEI Daily Summaries](https://www.ncei.noaa.gov/cdo-web/datasets/GHCND) supplies the original weather observations (primary station USW00094728, Central Park). Use the upstream repository's `data_sources.md` and [NOAA citation guidance](https://www.ncei.noaa.gov/citing-data) for provenance. The raw NOAA export is not copied here.
- `data/release.json` records hashes of the six Team 02 result inputs, the derived calendar-month totals, and selected published model numbers. The SVGs are regenerated portfolio charts, not copies of the team's graphics. No upstream code, member records, course documents or recordings are bundled.

## Reproduce the portfolio figures and checks

Use Python 3.10 or newer. There are no third-party packages. Run from this repository root:

```bash
python build_portfolio.py
```

This redraws the two SVGs using the bundled aggregate release snapshot, without network access. To verify the underlying results rather than just redraw them, download or clone the [Team 02 project](https://github.com/lizhi19930671951-code/cisc7204-Class_D-Team_02-Repository), keep the directory structure, and run:

```bash
python build_portfolio.py --team-dir PATH_TO_TEAM_REPOSITORY
```

The checker reads only `results/audit.json`, `trip_inventory.csv`, `daily_2023.csv`, `model_summary.json`, `temperature_contrasts.csv`, and `coefficients.csv` from the upstream `results` directory. It independently recomputes the aggregate and checks the snapshot and file hashes. The snapshot was built from the team-shared project copy. A different upstream revision or checkout line endings can yield different hashes; investigate a mismatch before updating the snapshot. For raw-data preparation or to rerun the model itself, follow the original team's README. No full raw-data reproduction is necessary to run this companion checker.
