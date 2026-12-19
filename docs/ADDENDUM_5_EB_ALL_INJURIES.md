# Addendum 5 (2026-12-18): Empirical Bayes applied to all injury crashes

**Status: exploratory, written and committed before it is run.** The last analysis before the freeze.

## Why
Addendum 4 left one cell of a simple 2 x 2 untested. Plans can believe KSI crashes only or all injury crashes, and can take the record raw or shrink it with
Empirical Bayes (EB). Raw KSI, EB on KSI and raw all-injury have been scored. EB on all injuries has not, and a reviewer will ask. It is run after seeing the other three, so it
cannot be more than exploratory.

## Design (`analysis/a5_eb_all_injuries.py`)
- Same splits, budgets, treatments, CRFs, costs, eligibility, bootstrap (2,000 street-resampled draws, seed 0) and trend netting as Addendum 4.
- **New plan:** expected KSI = EB expected injury crashes per year (GLM + city injury model, already used by `allocate.py`) x the county's KSI share of injury crashes
  in the training years. Crossing treatments use EB ped+bike injuries x one KSI share, as the existing EB plan does.
- **Reported:** KSI avoided by the new plan / each of the other three; promised against delivered for all four.
- **Screening** (2022 split, per mile): share of 2023-25 KSI on the top 5% and 10% of length for the four scores, on all segments and on the tail (no KSI in 2016-22).
- **Check:** the other three plans must reproduce `a4_plans.csv`.

## Predictions
1. Beats EB on KSI at $1M and $5M in every split (point estimate).
2. Within 5% of the raw all-injury plan at $1M, $5M and $15M, and ahead of it at $50M, in every split.
3. Delivered / promised is closer to 1 than for the raw all-injury plan at $15M and $50M in every split.
4. Screening at the top 5% is within 2 points of raw all-injury history.

If 2 and 3 hold, the advice is "count all injuries, then shrink". If 3 fails, shrinkage adds little once all injuries are counted, and the paper says so.
