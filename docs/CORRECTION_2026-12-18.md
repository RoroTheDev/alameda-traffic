# Correction (2026-12-18): network flags were at 30 m, not 20 m, in some tests

**Written and committed before the reruns below.**

## What went wrong
`docs/NETWORK_TEST.md` defines a segment as "on" the High-Injury Network (HIN) or Proactive Safety Network (PSN) when at least
half of it lies within **20 m** of the network's lines, with 10 m and 30 m as sensitivity checks. `analysis/network_test.py` saved the
per-segment flags to one file whatever the tolerance. The 30 m sensitivity run was the last one (2026-10-25), so every later test that read
that file used **30 m** flags. Checked on 2026-12-18: the saved flags equal a fresh 30 m computation on every segment, and differ from
20 m on 269 HIN and 312 PSN segments of 32,462.

| | Length share | 2023-25 ped+bike KSI captured |
|---|---|---|
| HIN, 20 m (the documented definition) | 10.78% | 52.6% |
| HIN, 30 m (what the file held) | 11.10% | 53.0% |
| PSN, 20 m | 9.56% | 35.9% |
| PSN, 30 m | 9.87% | 36.3% |

## What is affected
- `analysis/psn_unseen.py` (Part A): all rows.
- `analysis/allocate.py`, `analysis/allocate_bootstrap.py` (Part A): only the rows that use the HIN or PSN.
- Addendum 2: T2's PSN rows; T3's official-HIN rows and the common length of every T3 network (written as 10.8%, run at 11.1%).
- `analysis/partb_allocation_splits.py`: only its HIN-only and PSN-only rows, which were registered as exploratory.

## What is not affected
- The registered tests: H1, H2a (model against raw history) and Q3 do not use the flags.
- `docs/NETWORK_TEST.md` (its table was computed in the 20 m run), Addendum 1, T1, T4, T5, and T6a (Oakland layers, 20 m, computed separately).

## What is done
1. Flags are now saved with the tolerance in the file name, and every script reads the 20 m file by name.
2. The affected Part A and Addendum 2 tests are rerun at 20 m and replace the old outputs (the 30 m versions stay in the git history).
   Rows that do not use the flags must come out unchanged; that is the check on the rerun.
3. The registered Part B script is **not** rerun. Its HIN-only and PSN-only rows stay as they are, labelled 30 m.
4. Separately, `allocate.solve` returned an empty plan ("fund nothing") without warning if the solver found no plan in 120 s. It now
   retries with longer limits and stops with an error. The Part A rerun shows whether that ever happened there.

**Expectation:** every change is small (about a point or less in capture) and no conclusion changes. Reported either way.

## Result of the reruns (2026-12-18)
**The expectation held: no conclusion changed.**

| Test | 30 m (before) | 20 m (now) |
|---|---|---|
| Official HIN, ped+bike KSI captured 2023-25 (T3) | 53.0% | 52.6% |
| Segment ranking / EB minus the HIN, points (T3) | +6.1 / +7.7 | +6.3 / +7.3 |
| PSN in the tail, KSI captured, against an equal-length model ranking (T2) | 28% vs 35% | 27.2% vs 34.0% |
| PSN on streets with no KSI history, primary rate ratio | 1.49 (1.15-1.92) | 1.49 (1.16-1.93) |
| EB plan / HIN-only plan at $15M, $50M | 1.15, 1.52 | 1.15, 1.53 |
| EB plan / PSN-only plan at $15M, $50M | 1.38, 1.88 | 1.38, 1.88 |

**The check on unaffected rows:** T2, T3 and the bootstrap changed only where the flags are used. In `allocation_results.csv`, 43 network rows changed and so did
**2 of the other rows**, by 0.3% in realised KSI: the $15M plan with the equity floor (33.95 to 33.83) and the $50M dollar-benefit plan at doubled costs (43.75 to 43.63).
The new equity plan promises 0.02% more than the old one, more than the 0.01% tolerance allows, so the old one had been cut off by the solver's 120 s limit, which the old code
did not report. The dollar-benefit row most likely has the same cause, but its objective was not saved. The bootstrap intervals already use the better equity plan.

**Solver fallback:** no old row was an empty plan. In the new run one of the 72 plans, at $1M, stopped at the limit within 0.12% of the optimum; the log does not say which.

# Second issue, found the same day: one constant used the test years

**Written and committed before the check below is run.**

Crossing treatments are valued as walking and biking injury crashes x the share of them that are KSI. That share (`PB_KSI_SHARE` in `analysis/allocate.py`, 0.1365) was
computed from **all ten years**, so it includes the years plans are scored on. From the training years alone it would be 0.1202 (2016-20), 0.1254 (2016-21) and 0.1274 (2016-22), so
the constant is 14%, 9% and 7% too high. It is in every budget analysis, including the registered one.

- It is one countywide number, so it says nothing about which streets get later crashes. It makes every plan value crossings slightly too much compared with road diets, and it
  is the same in every plan.
- In the trend-netted promised-against-delivered ratios the number cancels, except through which options were chosen.
- **Check:** `python -m analysis.a5_eb_all_injuries --train-share` repeats the four plans, three splits and four budgets with the training-years share. The registered run is not replaced; the
  registered comparisons are shown beside it.
- **Expectation:** no plan comparison moves by more than about 5%, and every conclusion about which plan is ahead at $15M and $50M stays.

## Result of the check (2026-12-18, `analysis/results/a5_plans_train_share.csv`)
- **The conclusions hold.** At $15M and $50M every ratio between plans moves by less than 2%. The registered comparisons (EB / raw KSI) go from 1.49, 1.63, 1.29, 1.42 to
  1.52, 1.62, 1.29, 1.43. EB on all injuries still beats the raw KSI plan in all twelve cases, with every interval above 1.
- **The 5% expectation failed at small budgets.** In the 2020 split at $1M the three better plans gain 3% to 14% over raw KSI, and EB / raw KSI at $5M goes from 1.08 to 1.14. No plan falls
  behind one it was clearly ahead of; pairs that were level stay level.
- **Two statements get softer.** (1) EB on KSI crashes delivers 0.83 to 0.98 of its promise with every interval including 1, so its one clear shortfall ($5M, 2020 split) depends on the
  constant, and EB on all injuries (0.90 to 1.12) is not the only plan without one. (2) EB on all injuries is ahead of the raw all-injury plan at $15M by 2% to 6%, and in the 2022 split the interval
  now includes 1.
- The main tables keep the registered constant, with this check reported beside them.
