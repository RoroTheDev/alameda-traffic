# Addendum 1 (2026-11-27): exploratory ablation of the traffic-volume input

**Status: exploratory, not preregistered.** Written and committed before the ablation is run. It adds analyses; it changes nothing in Part B.

## Why
The segment model (`analysis/model.py`) uses HPMS AADT as its traffic volume. The Alameda CTC travel model (cited as "the AlaCC Model";
2020 average-weekday volumes, restricted data) is now matched to segments (`analysis/alacc_volumes.py`, commit d0d855a). The two sources
agree weakly (log correlation 0.39 on 4,896 segments with both), and neither is a measurement on every street. So instead of picking
one, we test which one predicts later crashes better.

## Design (fixed here)
Same model, features, years and metrics as `analysis/model.py` (train 2016-22, test 2023-25; temporal holdout and 5 km spatial blocks;
GLM and GBM, with city; Empirical Bayes). Only the volume input changes:

| Variant | Volume input |
|---|---|
| A | HPMS: log(AADT) + missing flag (the current model) |
| B | AlaCC: log(model daily volume, both directions summed) + missing flag; "missing" = status not `ok` |
| C | both A and B inputs |
| D | no volume input (how much volume matters at all) |
| B-u | as B, but also using matches marked `uncertain` (the matching sensitivity) |

Missing values are filled with the median and flagged, exactly as `model.py` does for HPMS.

**Main comparison:** B vs A, KSI crashes, temporal holdout, EB (GBM + city): share of 2023-25 KSI on the top 5% of road length.
Also reported: top 10%, Poisson deviance on 2023-25 counts (GLM/GBM, not EB), the same on arterial segments only (where the AlaCC
Model has volumes), the ped+bike KSI and injury outcomes, and the spatial evaluation.
Uncertainty: paired bootstrap resampling streets (1,000 draws, seed 0), rankings held fixed, as in `model.py`.

## Reading rule
B is "better" only if the main comparison's 95% interval excludes 0 in B's favour; otherwise "no clear difference", which is a fine
result (it would mean the cheap public HPMS input is as good). Results are reported whatever they show.

## Analysis 2: redo of H1's failed positive control (exploratory)
In the confirmatory H1 run (`partb_b1_results.csv`) the positive control failed: the coefficient on log(HPMS AADT of the nearest
segment) was 0.036 (-0.151 to 0.223), where more traffic should mean more pedestrian crashes. Count sites are intersections, so one
nearest segment is a poor measure of the traffic there. `analysis/explore_positive_control.py` refits the H1 primary model
(same sites, crashes, window, controls and clustered errors; `partb_b1.py` is imported, not changed) with the volume term built as:
1. HPMS, nearest segment (reproduces the confirmatory number);
2. AlaCC Model, nearest segment;
3. AlaCC Model, major street: the largest street volume among segments within 30 m of the site;
4. AlaCC Model, intersection total: the sum over streets within 30 m (per street: the largest two-way volume, or the two largest
   one-way volumes added, for divided roads drawn as two lines);
5. HPMS, built as in 3 and 4 (so the HPMS-vs-model difference is not just the construction).
Reported for each: the volume coefficient (positive control passes if its 95% interval is above 0) and the pedestrian slope.
This does not replace the confirmatory H1 result; it is reported beside it.

## Analysis 3 (added 2026-11-30, before running): prediction ablations (`analysis/ablation_features.py`)
Same framework as Analysis 1 (temporal holdout and spatial blocks, same metrics, paired street bootstrap 1,000 draws vs the full model).
- **Feature groups dropped one at a time:**
  - road design: lanes, intersections, signals, crossings, calming
  - road class
  - traffic volume
  - destinations: schools, hospital, nursing homes, bus stops
  - neighbourhood: density, jobs, CalEnviroScreen, equity area, commute shares, income, poverty
  - ped/bike facility tags
  - city
- **Training window:** 3, 5 or 7 years (2020-22, 2018-22, 2016-22), same 2023-25 test. 2020-21 are COVID years, which matters most for the 3-year window.
- **Shrinkage:** EB vs the same model without EB vs raw history (KSI and ped+bike KSI), from the full model.
- **For comparison with FHWA-SA-16-037:** KSI captured by the top 100 and top 500 *segments* (count-based), beside our share-of-length metric.

## Analysis 4 (added 2026-11-30, before running): allocation ablations (`analysis/ablation_allocation.py`)
2022 split as in `allocate_bootstrap.py` (choices from data through 2022, scored on 2023-25, 2,000 street-resampled draws).
Reported as the ratio of realised KSI avoided to "optimised on raw history".
- **Shrinkage:** optimised on the model without EB (no own history) vs with EB.
- **Relative treatment assumptions:** all three treatments share CRF 0.35, so scaling every CRF, or every cost, by the same factor
  cannot change which streets are chosen (it only rescales the objective or acts like another budget). The informative test is
  changing one treatment type relative to the others:
  - road-diet CRF ×0.5 / ×1.5
  - crossing CRFs ×0.5 / ×1.5
  - road-diet cost ×0.5 / ×2
- **Training window:** 3, 5 or 7 years of history for both EB and raw-history strategies.

## Data handling
Volumes from the AlaCC Model stay in `data/restricted/`. Only aggregate metrics are written to `analysis/results/`.
