# Budget allocation: a demonstration, not a finding

Reproduce: `python -m analysis.allocate` (about 22 minutes on this computer). Table: `analysis/results/allocation_results.csv`.
The 5M-dollar project list is local only (`data/processed/analysis/allocation_5M_train_only.csv`).

**Updated on 2026-12-18.** (1) Rows restricted to the HIN or PSN now use the documented 20 m flags (`docs/CORRECTION_2026-12-18.md`); two other
rows moved by 0.3% because an old plan had hit the solver's time limit, and the rest are unchanged.
(2) "Raw" here means **serious (KSI) crashes only** for road diets. A plan that counts all injury crashes does better than that at every budget and better than the
model at $1M and $5M, see `docs/ADDENDUM_4_ALL_INJURY_PLANS.md`.

## What it does
Chooses at most one treatment per quarter-mile segment to maximise expected killed-or-seriously-injured (KSI) crashes avoided
per year under a budget ($1M, $5M, $15M, $50M), an exact multiple-choice knapsack (HiGHS). Treatments and crash-reduction
factors come from Caltrans LRSM v1.8: road diet (restripe) 35%, RRFB crossing 35%, raised crossing 35%. Choices use data through
2022 only; each strategy is then scored on what actually happened in 2023-25 (CRF x observed crashes at the chosen segments).

**Two limits of the Caltrans factors.** The road-diet factor covers crashes within the new striping and mostly excludes intersection crashes; the RRFB factor covers about
250 ft around the crossing. We apply both to all target crashes on a segment, so absolute benefits are overstated. Comparisons between plans are less exposed, because every
plan is scored the same way.

## The costs are assumptions, so the dollar results are not findings
No Alameda source for treatment costs was found (Caltrans docs and Alameda CTC bikeway files have none). Planning figures from
other agencies are used: $40k per mile restripe, $50k per RRFB site, $10k per raised crossing, with x0.5 and x2 as sensitivity.
These leave out design, signal and drainage work, outreach and staff time. Consequently:
- Benefit-cost ratios in the hundreds and costs of $6k to $12k per KSI avoided are artifacts of the cheap restripe and should not
  be quoted. Doubling costs cuts crashes avoided at $5M from 20.7 to 14.5 a year; halving raises it to 29.2.
- Cheap road-diet restriping dominates every solution (424 of 525 segments at $5M).
- Benefits assume the CRFs apply in full at every location and ignore corridor continuity and any crash migration.

## What is usable: strategy comparison at equal spending (base costs, realised KSI avoided per year, 2023-25)
| Strategy | $1M | $5M | $15M | $50M |
|---|---|---|---|---|
| Optimised, model (EB) estimates | 7.8 | 20.7 | 34.5 | 50.2 |
| Optimised, raw 2016-22 crash counts | 6.4 | 19.7 | 27.4 | 38.0 |
| Worst-first by past KSI | 4.6 | 16.9 | 26.4 | 38.3 |
| Optimised, only streets on the HIN | 7.6 | 20.3 | 30.1 | 32.8 |
| Optimised, only streets on the PSN | 6.5 | 17.3 | 25.1 | 26.7 |
| Random eligible segment | 0.3 | 1.4 | 4.0 | 13.3 |

- Using the model's estimates instead of raw counts is worth about 5% to 32% more crashes avoided depending on budget (no
  intervals yet; one train/test split).
- Restricting to the HIN costs little at small budgets (20.3 vs 20.7 at $5M) because it contains plenty of cost-effective
  sites, and costs a third at $50M (32.8 vs 50.2) as the network runs out. The PSN loses more (17.3 at $5M).
- An earlier HIN-first and PSN-first comparison picked options at random within the network and so mostly measured cost-picking;
  it is kept in the table output only as "random within", and should not be compared with the optimised rows.
- Requiring half the money to go to equity-priority areas costs about 2% at $5M (20.2 vs 20.7).

## Limits
One split (train 2016-22, test 2023-25); the realised numbers have Poisson noise from few KSI per segment. Eligibility rules
(lanes, AADT, marked crossings) rest on OSM and HPMS tags. Bike lanes are not a treatment option because no sourced cost was
found. Restricted HIN and PSN lines are never written out, only these summaries.

## Uncertainty (bootstrap), base costs
Reproduce: `python -m analysis.allocate_bootstrap`. Tables: `analysis/results/allocation_bootstrap_levels.csv`, `allocation_bootstrap_ratios.csv`.
Each strategy's list is chosen once from data through 2022. The 2023-25 outcomes are then resampled by street (19,540 streets, 2,000
draws) and every strategy is rescored on the same draw, so ratios are paired. Not captured: noise in the 2016-22 training data, the choice
of split year (one split), and the assumed costs and crash reduction factors.

Realised KSI avoided per year, model-based optimisation vs others (ratio, 95% interval):

| Budget | vs raw-history optimisation | vs worst-first | vs HIN-only optimisation | vs PSN-only | with equity floor (model / floor) |
|---|---|---|---|---|---|
| $1M | 1.22 (0.94-1.65) | 1.72 (1.31-2.55) | 1.03 (0.96-1.14) | 1.20 (0.90-1.64) | 1.00 (1.00-1.00) |
| $5M | 1.05 (0.92-1.17) | 1.22 (1.05-1.44) | 1.02 (0.92-1.13) | 1.20 (1.00-1.48) | 1.02 (1.00-1.05) |
| $15M | 1.26 (1.14-1.41) | 1.31 (1.18-1.47) | 1.15 (1.05-1.27) | 1.38 (1.21-1.61) | 1.02 (0.98-1.07) |
| $50M | 1.32 (1.23-1.43) | 1.31 (1.22-1.42) | 1.53 (1.37-1.74) | 1.88 (1.65-2.21) | 1.02 (0.99-1.05) |

How to read it: the model-based advantage over raw history is clear at $15M and $50M (intervals above 1) but at $1M and $5M it is
not distinguishable from zero, so the earlier "5-32% better" holds only for the larger budgets. Restricting to the High-Injury Network costs
nothing detectable up to $5M, 15% at $15M and a third at $50M (1.53); restricting to the PSN costs 20% or more at every budget (1.20 at
$1M and $5M, 1.38 at $15M, 1.88 at $50M). The equity floor costs about 2% at every budget, never clearly more than that. Choosing among eligible
options by network membership and then at random (the "network-first" rows) is far below optimisation at every budget, as is random choice.
At $1M the equity floor does not bind (the optimal list already meets it).
Absolute levels (for example 20.7 KSI avoided a year at $5M, interval 14.6-27.5) inherit the assumed costs and are not findings.
