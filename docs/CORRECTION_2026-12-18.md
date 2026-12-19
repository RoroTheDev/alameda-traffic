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
