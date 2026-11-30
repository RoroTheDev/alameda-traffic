# Reading list (literature search 2026-11-30, first pass)

Status: first pass from web searches; not exhaustive. Details marked (checked) were read from the paper or report itself; the rest come from abstracts or snippets.

## Read first
1. **Srinivasan, Gross, Lan, Bahar (2016). *Reliability of Safety Management Methods: Network Screening*. FHWA-SA-16-037.** (checked)
   Uses Caltrans data: ranks sites by different screening measures, then counts crashes in later years and checks against sites Caltrans investigated. The closest prior work to our model-vs-history test.
   https://rosap.ntl.bts.gov/view/dot/42835/dot_42835_DS1.pdf
2. **Cheng & Washington (2005). Experimental evaluation of hotspot identification methods. *Accident Analysis & Prevention* 37.**
   Simulation in which the true risky sites are known; Empirical Bayes beats ranking by crash counts. Their 2008 follow-up proposes the site/method consistency tests.
   https://trid.trb.org/View/760269
3. **Patel (2026). Replication Failure and Trivial Baselines in Road-Level Crash Prediction. arXiv 2609.35917 (preprint, not peer-reviewed).**
   A deep model loses to "sort by past crash count" on 18/18 held-out windows; the author's own model only ties it. Supports our insistence on a crash-history baseline.
   https://arxiv.org/abs/2609.35917
4. **Elvik & Bjørnskau (2017). Safety-in-numbers: a systematic review and meta-analysis. *Safety Science*.**
   The reference point for our H1 slope (0.38). Almost all studies are cross-sectional, so causality is unclear; our site fixed-effects null fits that caveat.
   https://toi.brage.unit.no/toi-xmlui/bitstream/handle/11250/2602624/Elvik_10.1016_j.ssci.2015.07.017.pdf?sequence=2

## Background for specific sections
- Budget allocation (knapsack): mixed-integer knapsack for safety funds (*Transportation Research Part A*, 2001). Benefit = (1 − CMF) × EB expected crashes is the standard form.
  https://www.sciencedirect.com/science/article/abs/pii/S0965856401000404
- Systemic safety reliability (FHWA-SA-16-041): https://highways.dot.gov/sites/fhwa.dot.gov/files/2022-06/fhwasa16041.pdf
- HIN for vulnerable road users (SJSU/CSUTC, police + EMS data): https://rosap.ntl.bts.gov/view/dot/90151/dot_90151_DS1.pdf
- SF says its HIN "is not a prediction" of future risk: https://www.sfcta.org/sites/default/files/2022-11/SFCTA_Board_SFDPHHighInjuryNetwork_2022-11-15.pdf
- Missing traffic volume, hierarchical Bayes (Ohio; exposure exponents 0.49-0.70): arXiv 2605.27889 (preprint). Relevant to the HPMS vs AlaCC Model ablation.
  https://arxiv.org/abs/2605.27889
- Pedestrian safety in numbers at 488 Minneapolis intersections: https://experts.umn.edu/en/publications/evaluating-the-safety-in-numbers-effect-for-pedestrians-at-urban-/
- Hotspot forecasting with deep learning (Wisconsin, weekly grids; top-5% capture metric): arXiv 2607.24168 (preprint) https://arxiv.org/abs/2607.24168

## What we did NOT find (possible novelty; confirm with Google Scholar / TRID before claiming)
- A study scoring an agency's published HIN or proactive network against crashes in later years.
- A study scoring budget allocations on real later crashes. Knapsack papers report expected benefits from CMFs, not realised outcomes.
