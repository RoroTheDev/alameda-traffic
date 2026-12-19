# Addendum 4 (2026-12-18): does a plan built on all injury crashes do as well as Empirical Bayes?

**Status: exploratory, written and committed before it is run.** Last analysis before the freeze; it replaces Addendum 3 in that role.

## Why
Addendum 3 showed that a raw ranking that also uses all injury crashes can match EB at the top 5%. Addendum 2 T2 showed that all-injury history ranks
the tail well. Our "raw history" plans use KSI counts for road diets, so they are blind wherever KSI is zero. Agencies have a free alternative: count every
injury crash. California's benefit-cost method already puts a dollar value on other injuries too. If such a plan matches EB, the paper's
advice is "count all injuries", not "fit a model", and the registered H2a result must be read as EB against *KSI-only* history.

## Design (`analysis/a4_all_injury_plans.py`)
- Splits 2016-20 / 2021-23, 2016-21 / 2022-24, 2016-22 / 2023-25; budgets $1M, $5M, $15M, $50M; treatments, CRFs, costs, eligibility as `allocate.py`.
- **Plans:** (1) EB; (2) raw KSI history, as registered; (3) all-injury history: expected KSI = a segment's injury crashes per year x the county's KSI share of
  injury crashes in the training years; (4) raw history valued in dollars as Caltrans does (KSI x $3,276,000 + other injuries x $153,413), choosing the most dollars.
  Crossing treatments use ped+bike injuries x one KSI share in plans 1-3, as before.
- **Scored on** realised KSI avoided per year in the test years. Reported: each plan / raw KSI plan, EB / each other plan, 2,000 street-resampled draws, seed 0;
  promised against delivered (trend-netted) for plan 3.
- **Screening** (2022 split): share of later KSI on the top 5% and 10% of length for KSI history, all-injury history and EB (GLM + city), each ranked per mile and by count.
- **Check:** plans 1 and 2 must reproduce the registered ratios (1.49 and 1.63; 1.29 and 1.42; 1.26 and 1.32 at $15M and $50M). The registered script is not rerun.

**Prediction:** the all-injury plan beats the raw KSI plan at $15M and $50M in every split and comes within 10% of the EB plan there; the dollar-valued plan
lands between the raw KSI plan and the all-injury plan. Reported whatever it shows.

## Result (2026-12-18, after the design above was committed in 53cc615)
All 48 plans solved to a gap of 0.01% or less. **Check passed:** EB / raw KSI reproduces every registered ratio (1.49 and 1.63; 1.29 and 1.42; 1.26 and
1.32 at $15M and $50M), so the registered plans were true optima, which that run had not recorded.

**Predictions held.** At $15M and $50M the all-injury plan beats the raw KSI plan in every split (1.29 to 1.51, every interval above 1) and is within 10% of EB; the
dollar-valued plan lands between the two.

**Not predicted, and it matters more:**
1. **At small budgets the all-injury plan beats EB.** EB / all-injury is 0.68, 0.74, 0.79 at $1M and 0.76, 0.84, 0.90 at $5M (three splits); the interval is below 1 in
   the two splits that were new for H2a, and reaches 1.00 and 1.02 in the third. They tie at $15M (0.96 to 0.99). EB is ahead at $50M (1.09, 1.06, 1.02; the last interval includes 1).
2. **It also screens better.** All-injury history captures 39.9% of 2023-25 KSI in the top 5% of length against 34.3% for EB (+5.5 points, 2.0 to 9.0) and 56.8% against 51.1% at 10%.
3. **EB keeps its promises better, but less perfectly than the 2022 split alone suggested.** Delivered / promised over the three splits: EB 0.78 to 0.98 (one interval,
   $5M in the 2020 split, is below 1: 0.61 to 0.96); all-injury 0.74 to 0.94; raw KSI 0.36 to 0.62.
4. **Against California's own way of valuing crashes** (all injuries, in dollars) EB gains 3% to 12% at $50M (the last interval includes 1), shows
   no clear difference at $1M and $15M, and is behind at $5M in the 2020 split (0.83, 0.66 to 0.97).

## What this changes
- H2a stands as registered, but "raw history" there means **KSI-only** history. It must be described that way everywhere.
- The cheapest fix for a short KSI record is to **count all injury crashes**. EB's remaining advantages are honest promises and large budgets.
- It fits the rest: the official networks, which work, score other injuries too, and all-injury history was the best ranking of the tail (Addendum 2 T2).
- **Not tested:** EB applied to all injury crashes, the one missing cell of {KSI only, all injuries} x {raw, EB}.
