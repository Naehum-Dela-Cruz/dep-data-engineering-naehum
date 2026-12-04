# Demo Script (Week 24, Milestone 6)

About 8 minutes. Present from the [live dashboard](https://www.naehum-dela-cruz.dev/dep-data-engineering-naehum/); open the repository only in part 2. Times are targets, not limits.

The figures below match the dashboard checked on 2026-12-04. If a scheduled data refresh changes them, read the current figures from the page.

## 1. Problem and audience (1 min)

> Travelers planning for Bacolod's MassKara Festival may face rising airfare as the event approaches. Local hospitality businesses may also want to understand when interest in the festival starts to build.
>
> My question is: does Google Trends interest in "Masskara" move with, or ahead of, Manila-to-Bacolod flight and Bacolod hotel prices?
>
> This is useful to travelers deciding when to book, local businesses watching seasonal demand, and data practitioners interested in a reproducible analysis of public travel-price quotes.

## 2. Data and pipeline (1.5 min)

Open the repository README at [How To Run](README.md#how-to-run).

> The project collects daily Google Flights, Google Hotels, and Google Trends snapshots. SerpApi is the primary source, with Apify actors as fallbacks. Raw records are saved as JSONL, then cleaned and checked before analysis.
>
> The pipeline transforms the snapshots, loads the results into SQLite, calculates KPI and cohort exports, and builds the static dashboard. To rebuild from the stored data, run `python scripts/run_pipeline.py`; live API ingestion is optional and requires API keys.

One data-quality detail worth mentioning:

> Flight and hotel quotes are observations from search results, not booking transactions. The scrapers return a limited number of results, so quote counts do not measure market inventory or total demand. The pipeline also checks the collected dates, trend-score bounds, positive prices, and collection modes before writing the analytical dataset.

## 3. Key findings (1.5 min)

Return to the top of the dashboard.

> **Flights track search interest.** Google Trends and median MNL–BCD festival airfares have a same-day Spearman correlation of `0.610` (`p < 0.001`). The relationship remains statistically significant across the displayed 1–3 day lags, but the same-day association is strongest.
>
> **Hotels tell a different story.** Their same-day correlation is `0.056` (`p = 0.747`), which is not statistically significant. The median hotel festival premium is comparatively steady, around 5–10% across the lead-time cohorts.
>
> **The late booking window matters.** The surge cohort (`≤7 days`, six observations) has a median LBPI of `1.74x` and a maximum of `4.74x`. The dashboard reports a maximum observed fare of `₱9,080`, compared with the `₱1,915` advance-window baseline.

## 4. Dashboard walkthrough (3 min)

Walk down the dashboard in order. Point out the labels and use the controls to show the change in cohort.

1. **Overview KPIs.** Start with the all-period headline values. Explain that the cards summarize the fare multiplier, flight and hotel premiums, and largest daily flight-price change.
2. **Timeline.** Compare search interest with flight and hotel prices. Switch between `Weekly Sum` and `Daily Index`, then between raw price and `FPPR %`. Use `Flights` or `Hotels` to simplify the view if needed.
3. **Lead-time filter.** Choose `≤7d`. Point out that the timeline and KPI cards respond to the selected booking window; the cohort summary table shows six surge-window observations.
4. **Cohort comparison.** Compare advance (`>20d`), mid (`8–20d`), and surge (`≤7d`) windows, including the flight and hotel premium columns and the maximum LBPI.
5. **Lagged correlation.** Finish with the 0–3 day table. Flights remain significant at the displayed lags, while hotel results do not. Clarify that correlation does not establish that searches cause prices to rise.

## 5. Limitations and next steps (1 min)

> This is an observational study of one festival season and one route, using quoted prices rather than booking or inventory data. Lead time can influence both search interest and airfare, so the correlation is not causal. The surge cohort contains only six observations, so its summary should be treated cautiously.
>
> The next useful improvements are to collect multiple festival seasons and compare additional routes into Bacolod. That would help test whether these patterns repeat, without treating this single season as a reliable forecasting model.

## Likely questions

| Question | Short answer |
| --- | --- |
| Does search interest cause fares to rise? | The analysis cannot show cause. Search interest and airfare can both change as the festival date gets closer. |
| Why do hotel prices not show the same relationship? | In this sample, the same-day correlation is weak and not statistically significant; the observed median hotel premium is comparatively steady. |
| Are these prices representative of every available flight or room? | No. They are public search-result quotes, and the scraper has a result limit. They do not measure inventory, completed bookings, or total demand. |
| Can this predict next year's prices? | Not reliably from one festival season. Multi-year data and more routes are needed to see whether these patterns repeat. |
| How can someone reproduce the dashboard? | Run `python scripts/run_pipeline.py` from the repository root using the stored raw snapshots. Live ingestion is optional and requires API credentials. |
