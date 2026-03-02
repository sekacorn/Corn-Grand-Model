# Corn's Grand Model — Prediction Registry
Last updated: 2026-03-02
Model version: corn-grand-model v0.3.1
Registry opened: 2026-03-01

## Scoring Rules

- Predictions logged BEFORE outcome window opens count toward validation score
- Predictions identified in backtesting count as calibration only (not scored)
- A prediction is FALSIFIED if real-world data contradicts the specific threshold
- A prediction is CONFIRMED if real-world data meets or exceeds the threshold
- Partial matches are scored separately and explained honestly
- Current advance validation score: 0 confirmed / 0 closed (registry just opened)
- Target: >=70% hit rate on advance predictions by 2035

## S(t) Evaluation

As of v0.3.1, predictions include optional S(t) evaluation criteria. The evaluation engine
(`model/evaluation.py`) automatically assesses pending predictions against computed state data:
- **Signal:** which S(t) component to monitor (overall, shock, sun, moon, interaction, memory)
- **Threshold:** numeric value the signal must meet
- **Direction:** "above" or "below" the threshold
- **Consecutive days:** minimum consecutive days meeting the threshold to flag signal detection

Evaluate via API (`GET /predictions/evaluate`) or the "Evaluate Against S(t)" button on the Predictions UI page.

---

## ACTIVE PREDICTIONS

### PRED-001
**Filed:** 2026-03-01
**Model version:** v0.2.0
**Mechanism:** Gleissberg cycle maximum + North Node lunar alignment + Solar
Cycle 25 decline converging to produce precipitation instability in
monsoon-dependent agricultural regions.
**Signal:** S(t) elevated above +1.5 sigma threshold projected through approximately
2029 for arid and semi-arid climate zones.
**Window:** 2026-2030
**Region:** Global arid and semi-arid zones (Sahel, Middle East, Central Asia,
Horn of Africa)
**Outcome variable:** FAO Food Price Index (baseline: 2014-2016 average = 100)
**Specific threshold:** FAO FPI exceeds 130 for any consecutive 12-month period
between January 2026 and December 2030
**Falsification:** If FAO FPI remains below 115 throughout the entire 2026-2030
window, this prediction is WRONG and must be reported as such
**Confidence:** MEDIUM
**Filed by:** Sekacorn
**Status:** PENDING

---

### PRED-002
**Filed:** 2026-03-01
**Model version:** v0.2.0
**Mechanism:** Resource scarcity in water-limited regions amplified by reduced
and erratic precipitation during solar cycle transition. Climate stress
historically precedes conflict escalation by 12-36 months in arid zones.
**Signal:** Zone-specific S(t) for arid/semi-arid elevated above +1.2 sigma
**Window:** 2027-2031
**Region:** Sahel + Middle East combined (ACLED geographic definition)
**Outcome variable:** ACLED armed conflict event count (geocoded incidents)
**Specific threshold:** Combined Sahel + Middle East ACLED event count exceeds
2023 annual baseline by more than 20% in at least 2 of the 5 years 2027-2031
**Falsification:** If ACLED counts remain within +/-10% of 2023 baseline across
all 5 years, prediction is WRONG
**Confidence:** LOW-MEDIUM
**Filed by:** Sekacorn
**Status:** PENDING

---

## CLOSED PREDICTIONS

*None yet. First predictions will close after 2030.*

---

## CALIBRATION RECORD (retrospective -- not scored)

The following matches were identified in backtesting. They demonstrate model
calibration but do not count toward the advance prediction hit rate.

| Period | Signal | Historical Match | Confidence |
|--------|--------|-----------------|------------|
| 86-38 BCE | EXTREME STRESS S=+2.24 | Collapse of Roman Republic | VERY HIGH |
| 538-556 CE | EXTREME STRESS S=+1.94 | 536 volcanic winter + Justinianic Plague | VERY HIGH |
| 780-820 CE | EXTREME STRESS S=+2.07 | Carolingian Maximum -- global disruption | VERY HIGH |
| 1859-1863 CE | EXTREME STRESS S=+1.55 | Carrington Event + US Civil War + Taiping | VERY HIGH |
| 2023-2026 CE | EXTREME STRESS S=+1.69 | Current period (partially overlaps filing date) | PENDING |

Retroactive match rate across 2500-year run: 86% conservative, 93% generous.
See `corns_model_2500year_backtest.md` for full methodology.
