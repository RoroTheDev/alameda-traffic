# Addendum 2 (2026-11-30): tests of where crash history works and where it fails

**Status: exploratory, written down and committed before any of these tests is run.** It adds analyses; it changes nothing
in Part B or Addendum 1. The paper's frame (crash history works in the middle of a ranking, overreacts at the top and is
blind in the tail) was chosen after seeing earlier results; these tests are how that frame gets checked rather than told.
Predictions are stated so that a wrong prediction is visible. Every result is reported whatever it shows.

Common conventions: quarter-mile surface segments; KSI = TIMS severity 1-2; street-clustered bootstrap (resampling street
name + city, 2,000 draws, seed 0) for every interval; "top x%" means the top x% of road length.

## T1. Top: promised vs delivered benefits (`analysis/a2_top.py`)
Question: when a plan is chosen from crash history, how much of the benefit it promises shows up in later crashes?
- Plans: the knapsack of `allocate.py` (same treatments, CRFs, costs, eligibility), 2022 split (choose with data through 2022,
  score on 2023-25), at $1M, $5M, $15M, $50M, built from raw history and from Empirical Bayes (GLM + city, as `allocate.py`),
  with 3, 5 and 7 years of history (2020-22, 2018-22, 2016-22).
- Promised = sum over chosen options of CRF x the expected yearly crashes the plan used (raw past rate, or EB).
- Delivered = sum of CRF x crashes per year observed in 2023-25 on the same streets.
- **Trend netting:** each delivered term is divided by the countywide change in the same crash type (all-segment total per year
  in 2023-25 / all-segment total per year in the history window), so a county-wide rise or fall does not hide or fake
  regression to the mean. Raw (un-netted) ratios are reported too.
- Main quantity: netted delivered / promised. 1 = delivered as promised; below 1 = over-promised.
- Also a screening version without the optimiser: for the top 1%, 5% and 10% of length ranked by raw KSI history and by EB,
  netted later KSI / past KSI (the classic regression-to-the-mean check).
- **Prediction:** the raw-history ratio is below 1, and furthest below 1 at small budgets and with 3 years of history;
  the EB ratio is closer to 1 than the raw-history ratio at every budget.

## T2. Tail: ranking streets with no serious-crash history (`analysis/a2_tail.py`)
Question: on segments with no KSI in 2016-22, can anything rank where 2023-25 KSI will happen?
- Descriptive first: the share of 2023-25 KSI (all modes; ped+bike) that falls on segments with no KSI in 2016-22.
- Within those segments, share of their 2023-25 KSI on the top 5% and 10% of their length, ranked by: the model alone
  (GBM + city and GLM + city, trained on 2016-22 as in `model.py`), EB, raw history of ALL injury crashes (the broad signal),
  road class only, HPMS traffic volume, and the PSN (its tail length, against an equal-length model ranking).
  Random ranking = the length share.
- **Prediction:** the model and all-injury history both beat road class and volume; the PSN captures more than its length
  share but less than an equal-length model ranking.

## T3. Middle: a rebuilt HIN tested across several years (`analysis/a2_rolling_hin.py`)
Question: does an HIN-style network built from crash history hold up across rolling windows, and how does smoothing into
corridors change it?
- Build windows 2016-20, 2017-21, 2018-22; each tested on the next three years (2021-23, 2022-24, 2023-25).
- Networks of equal length (the official HIN's flagged length, 10.8%): (i) segment ranking by the HIN-style score
  (10 per ped/bike KSI, 5 per other ped/bike injury crash) on the build window; (ii) the same score smoothed into corridors
  (street name + city, ranked by score per mile, whole corridors added until the length is reached); (iii) EB ranking
  trained on the build window (ped+bike injury model, as `model.py`); (iv) the official HIN, for the 2018-22 window only.
- Outcome: share of the test window's ped+bike KSI captured; also in-sample capture on the build window, so the drop from
  in-sample to out-of-sample ("decay") is visible.
- **Prediction:** the corridor-smoothed network is close to the official HIN (within about 5 points) and below the segment
  ranking; the segment ranking decays the most from in-sample to out-of-sample.

## T4. Robustness (`analysis/a2_robustness.py`)
- **Seeds:** the GBM refit with random_state 0-9 (temporal holdout, KSI and ped+bike KSI); report mean, min and max of the
  top-5% capture for GBM + city and EB (GBM + city).
- **Consistency tests (Cheng & Washington 2008):** rank on 2016-19 and on 2020-22 separately (raw KSI history, raw all-injury
  history, EB); method consistency = overlap of the two top-5% sets; total rank difference over the top-5% set of the first period.
- Prediction: seed spread under 2 points; EB more consistent than raw KSI history.

## T5. Owed clean-ups (labelled as such)
- **Part A count check rerun** with the corrected 2024 count at Loc 62 (`counts_exposure.py`, unchanged except the
  statsmodels import); both versions reported.
- **Q3 spatial row, capped sensitivity** (`analysis/a2_speeds_capped.py`): the registered spatial row blew up numerically
  (unpenalised Poisson). Rerun only that row with an L2-penalised Poisson (scikit-learn PoissonRegressor, alpha = 1e-3,
  standardised features, exposure as weight). Labelled post hoc; the registered result stays as it was.

## T6. Replication outside the county (conditional on data)
If a published HIN with a known build window and a downloadable GIS layer exists for San Francisco (or another California
city), apply T3's design unchanged: official network vs equal-length segment and corridor history rankings built on the
HIN's own build years, scored on every later year available in TIMS (police data; note when the HIN used hospital-linked
data). Inside Alameda County, city HINs with known build years are tested the same way first. This protocol is fixed here
before any such data are downloaded or looked at.

### T6a. Oakland specifics (added 2026-11-30 after downloading the public layers, before any test is run) (`analysis/a2_city_hin.py`)
- Universe: our segments with place = Oakland. A segment is on a network if at least half of it lies within 20 m (as `network_test.py`).
- **Oakland 2024 HIN (built on 2017-21):** ped + bike layers (union) for ped+bike KSI, multimodal layer for all-mode KSI. Tested on
  2022-25 (2025 provisional; 2022-24 also reported). Equal-length baselines inside Oakland, all built on 2017-21: segment ranking by
  the HIN-style score (10 per KSI, 5 per other injury crash, same road users as the outcome), the corridor-smoothed version, and EB
  (GLM + city injury model of the same road users). In-sample (2017-21) capture also reported.
- **Oakland 2018 HIN (built on 2012-16):** our crash data start in 2016, so no baseline from its own build years exists. Reported:
  capture and lift (capture / length share) on 2017-25 and in three blocks (2017-19, 2020-22, 2023-25) to show change over time;
  secondary, an equal-length history ranking built on 2016-18 (which has more recent data than the HIN had) and the 2018 HIN, both on 2019-25.
- Descriptive: share of the 2018 HIN's length that is also on the 2024 HIN.
- **Prediction:** the 2024 HIN lands near its corridor-smoothed history baseline and below the segment ranking, as with Alameda CTC's;
  the 2018 HIN's capture falls across the three blocks.

## Data handling
Restricted HIN/PSN and AlaCC Model data stay in `data/restricted/`; only aggregate results go to `analysis/results/`.
