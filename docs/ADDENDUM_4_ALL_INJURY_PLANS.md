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
