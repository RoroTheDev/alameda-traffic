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

## Result (2026-12-18, after the design above was committed in 2b5c028)
- **Plans: prediction held.** With segments under 100 m not eligible, raw-history plans deliver 0.40, 0.54, 0.56 and 0.63 of what they promise
  at $1M, $5M, $15M and $50M (all segments: 0.41, 0.53, 0.55, 0.62); EB plans 0.91, 0.98, 0.98 and 0.97. EB / raw-history delivered KSI: 1.23, 1.04,
  1.25, 1.32. The all-segments rows reproduce Addendum 2 T1.
- **Screening: prediction failed for variant (b).** EB (GLM + city) captures 34.3% of 2023-25 KSI in the top 5% of length. Raw KSI history captures 28.0%
  ranked per mile (EB +6.3 points, 2.9 to 9.8) but **35.5% ranked by count** (EB -1.1, -4.4 to +2.1). Leaving out segments under 100 m changes little (+6.5, 3.0 to 10.0).
- **What it means:** the advantage of EB over raw history in the top 5% is an advantage over a *per-mile* ranking. By count, many segments tie at one KSI
  crash and the tie is broken by all injury crashes, so the count ranking also uses the denser injury record. The earlier statement "EB catches
  7.6 points more of later KSI than raw history" is cut back to say this wherever it appears.
