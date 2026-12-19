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

## Result (2026-12-18, after the design above was committed in c641592)
**Check passed:** the other three plans reproduce all 36 rows of `a4_plans.csv` exactly. Every plan solved to within 0.01%.

| Prediction | Outcome |
|---|---|
| 1. Beats EB on KSI at $1M and $5M in every split | **Held** (1.16 to 1.42). The interval is above 1 at $5M in every split, and includes 1 at $1M in every split |
| 2. Within 5% of raw all-injury up to $15M, ahead at $50M | **Held in part.** Ahead at $50M in every split (1.11, 1.09, 1.04, every interval above 1). Up to $15M, 7 of 9 are within 5%; the other two are 5.9% behind ($1M, 2022 split) and 6.3% ahead ($15M, 2020 split) |
| 3. Promises closer to 1 than raw all-injury at $15M and $50M | **Held.** 0.95 to 1.03 against 0.74 to 0.86 |
| 4. Screening at the top 5% within 2 points of raw all-injury | **Held.** 41.4% against 39.9% (+1.5, 0.2 to 2.8) |

Delivered / promised for EB on all injuries over all twelve cases is 0.88 to 1.04 and **every interval includes 1**. No other plan does that.
In the tail it captures 34.3% of later KSI in the top 5% of length, level with raw all-injury history (33.2%) and above EB on KSI (25.8%).

| Delivered / promised, range over 3 splits x 4 budgets | Raw | Empirical Bayes |
|---|---|---|
| KSI crashes only | 0.36 to 0.62 | 0.78 to 0.98 |
| All injury crashes | 0.74 to 0.94 | 0.88 to 1.04 |

**Reading:** count all injuries, then shrink. Counting all injuries fixes which streets are picked, mostly at small budgets. Shrinkage fixes the promise, and adds 4% to 11% more at $50M.
The four plans were scored on the same later crashes, one after another, so the order in which they were tried is part of the record (H2a, Addendum 4, Addendum 5).

**Analysis freeze:** no new analyses after this one, apart from the correction check in `docs/CORRECTION_2026-12-18.md` (training-years share).
