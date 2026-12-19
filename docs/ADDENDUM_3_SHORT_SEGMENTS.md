# Addendum 3 (2026-12-18): do very short segments drive the results at the top?

**Status: exploratory robustness check, written and committed before it is run.** It is the last analysis before the freeze.
Known before writing this: segments under 100 m are 32.7% of segments, 6.5% of length and 2.1% of 2016-22 KSI; they are 15% of the
segments in the top 1% of length by raw KSI history and 4% of road-diet-eligible segments. No outcome after 2022 was looked at by length.

## Why
Raw history is ranked by crashes per mile, and a road diet is priced per mile. One crash on a very short segment therefore looks like a very
high rate and a very cheap fix. Part of "raw history over-promises" could come from how streets were cut, not from regression to the mean.

## Design (`analysis/a3_short_segments.py`; 2022 split, 7 years of history, 2,000 street-resampled draws, seed 0)
1. **Screening:** share of 2023-25 KSI on the top 5% of length, EB (GLM + city) against raw KSI history, with
   (a) history ranked per mile (as in the paper), (b) history ranked by crash count, (c) per mile, segments under 100 m left out of both rankings.
   Ties broken by the same measure (rate or count) of all injury crashes.
2. **Plans:** promised against delivered (trend-netted, as Addendum 2 T1) at $1M, $5M, $15M, $50M for raw history and EB, with segments
   under 100 m not eligible for any treatment; and the EB / raw-history ratio of delivered KSI avoided.

**Prediction:** small changes. Raw-history plans still deliver less than 75% of what they promise at every budget, EB plans above 80%, and EB still
beats raw history at the top 5% under (b) and (c). If not, the main text says so and the claim is cut back.
