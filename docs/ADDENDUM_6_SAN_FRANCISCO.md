# Addendum 6: a fresh test in San Francisco

Written 2026-12-18, before any San Francisco crash record was downloaded. Code: `analysis/sf_fetch.py`, `analysis/sf_build.py`, `analysis/sf_test.py`.

## Why
The paper's main advice (choose streets on all injury crashes, shrink with Empirical Bayes before promising) comes from exploratory tests in one county, tried in sequence on the same later
crashes. San Francisco is a different city, police force and street network. If the findings hold there under rules fixed now, they are confirmed once outside the data that suggested them.
This does not reopen the Alameda analysis, which stays frozen at tag `analysis-freeze-v1`.

## What has been seen already
- The description and column names of the San Francisco datasets, and citywide crash totals by year, severity, road-user type, police code and geocoding source (seen 2026-12-18).
  2016-2025 has 30,530 injury crashes, about 270 a year fatal or severe.
- Published claims about the city's High Injury Network (about 12% of streets, 68% of severe and fatal injuries in the years it was built from).
- **Not seen:** where any crash happened, any street ranking, or any result for a San Francisco street.

## Data
| Input | Source | Used for |
|---|---|---|
| Injury crashes 2016-2025, police-reported | DataSF `ubvf-ztfx`, public domain | Outcomes and histories |
| Streets, signals, crossings, calming, bus stops | OpenStreetMap | Segments, model, eligibility |
| Traffic volume and lanes | Federal HPMS 2024 | Model, eligibility |
| 2022 High Injury Network | DataSF `8vtn-qytr`, no licence stated, not redistributed | Secondary network test |

KSI = `Fatal` or `Injury (Severe)`. Walking and biking crashes are those whose collision group names a pedestrian or a bicycle. Crashes without coordinates or a known severity are dropped and
counted. No freeway filter is applied: the city's data cover streets policed by SFPD. Anything more than 60 m from a street segment is dropped.

## Method: the Alameda code, with four changes
Segments, crash assignment, treatments, eligibility rules, the plan solver, the four plans, the three time splits, the trend adjustment and the street bootstrap (2,000 draws, seed 0) are unchanged.
1. **Smaller model.** Street features only (class, traffic, lanes, intersections, signals, crossings, calming, bus stops, sidewalk and bike-lane tags). Schools, health sites, census and jobs data are left out
   to keep the test simple and repeatable by any city.
2. **Budgets scaled to the city.** San Francisco is much smaller, so $50M could pay for nearly everything and make all plans alike. The four Alameda budgets are 0.41%, 2.03%, 6.10% and 20.35% of the cost of
   the dearest option on every eligible segment. The same shares are used here (B1 to B4). They depend on streets only, not on crashes.
3. **KSI share from training years only,** as in the correction of 2026-12-18.
4. **Ties** in the distance from a crash to two segments go to the lower segment number, so that a rerun gives the same answer.

## Confirmatory tests and verdict rules
All use the two larger budgets (B3, B4) on all three splits: six comparisons each. The splits overlap, so these are not six independent confirmations.

- **S1.** The raw all-injury plan avoids more later KSI crashes than the raw KSI plan.
- **S2.** The EB all-injury plan avoids more later KSI crashes than the raw KSI plan.
  - For S1 and S2: **holds** if all six intervals are above 1; **same direction, not confirmed** if all six ratios are above 1 but some interval is not; otherwise **does not hold**.
- **S3.** Raw KSI plans over-promise and EB all-injury plans come closer. **Holds** if the delivered/promised interval of the raw KSI plan is below 1 in all six cases and the EB all-injury ratio is nearer to 1 than the
  raw KSI ratio in all six. Otherwise **does not hold**.

## Secondary (exploratory, reported whatever they show)
- The same ratios at B1 and B2; EB on KSI against raw KSI; EB on all injuries against the raw all-injury plan and against EB on KSI.
- Share of 2023-25 KSI crashes on segments with none in 2016-22, and the share captured by each ranking in the top 5% and 10% of length.
- The 2022 High Injury Network, built from 2017-21 police and hospital records, on 2022-25 police-reported KSI crashes, beside equal-length rankings built from 2017-21 police records.

## Predictions
1. S1 and S2 hold, with smaller gains than in Alameda County (there 1.29 to 1.65 at these budgets). San Francisco has more serious crashes per mile, so KSI history is less noisy.
2. S3 holds. Raw KSI plans deliver 45% to 75% of their promise.
3. EB on all injuries stays within 10% of the raw all-injury plan.
4. Less than half of later KSI crashes fall on segments with none before (59% in Alameda County).
5. The 2022 network captures about as much as corridor-smoothed history, and less than the segment rankings.

## Known weaknesses, stated now
- Crashes are geocoded mostly to intersections, so which of the crossing streets gets a crash is partly arbitrary. The rule is the same for past and later crashes and for every plan.
- The crash source changed in 2018 (Crossroads, then the SFPD interim system), inside every training window.
- Police severity only. Hospital data in San Francisco show that police records miss and misclassify severe injuries.
- Treatment costs are the same assumptions as in Alameda County, so only comparisons at equal spending are used.
- The gains are measured on streets picked by the plans. Nothing was built.

## Order of work and stopping rules
1. Commit this file and the code, and tag them `prereg-sf-v1`. Register this file on OSF.
2. Download streets and traffic. Check the segment map, coverage and budgets. Code fixes are allowed at this stage and will be listed below.
3. Download crashes and the network. Build the panel.
4. Run `python -m analysis.sf_test` **once**. Report the verdict as printed, whatever it is.
   A run that stops before printing any result (a crash, or the computer sleeping) may be restarted, and that is noted here. If the solver reports that a plan was cut short by its time limit, only that plan
   is solved again.
5. If results are not in by 22 December 2026, the paper goes out without San Francisco and this becomes a follow-up. If they are in, they are reported in the paper whichever way they fall.

## Rehearsal on Alameda County data
Done 2026-12-18, to find code errors before the real run. These are not new results.
- **Builder.** Alameda crashes were converted to San Francisco's file format and run through `sf_build`. Street segments and every street feature matched the existing files exactly. All 42,939 crashes were assigned, and
  13 of them went to a different, equally close segment.
- **Test code, paper's model and budgets.** All 48 plans, the 36 ratios that could be compared and 14 screening figures matched `a5_plans_train_share.csv` and `a5_screening.csv` exactly.
- **Test code, San Francisco's smaller model and budget rule, on the builder's files.** S1, S2 and S3 all came out as "holds". EB on all injuries / raw KSI moved by at most 2.3% against the full model, and no ratio
  moved by more than 11%. The budget rule gave $1.0M, $5.0M, $15.0M and $50.0M.
- The computer slept during this rehearsal. Solves that had hit their time limit without a plan were restarted by the solver code, and no plan was cut short.

## Changes after the tag
None so far.
