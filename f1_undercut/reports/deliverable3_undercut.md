# Deliverable 3: Undercut Analysis — 2024 and 2025 seasons

Produced by `python undercut_analysis.py --holdout 2026`. Definitions are in the project README.

## Data

- 48 races loaded (24 per season); 40 had at least one qualifying battle.
- 250 battles: 128 undercuts and 122 overcuts.

## How often it works

| | Attempts | Successful | Rate |
|---|---|---|---|
| Undercut | 128 | 66 | 51.6% |
| Overcut | 122 | 20 | 16.4% |

Pitting first is the stronger move: the car behind gets ahead about half the time by undercutting and about one time in six by staying out. By season, undercuts worked 57.3% of the time in 2024 (43 of 75) and 43.4% in 2025 (23 of 53).

![Undercut vs overcut](undercut_vs_overcut.png)

## How much time it gains

The median undercut gained 1.86s on the defender across the pit sequence (interquartile range −0.31s to +5.41s), and 70% gained time. An undercut succeeds only when that gain exceeds the gap it started with.

![Time gained](undercut_time_gained.png)

## What drives success

**Gap before the stop.**

| Gap (s) | Attempts | Successful | Rate |
|---|---|---|---|
| 0–0.5 | 5 | 5 | 100% |
| 0.5–1 | 32 | 24 | 75% |
| 1–1.5 | 28 | 12 | 43% |
| 1.5–2 | 21 | 13 | 62% |
| 2–3 | 42 | 12 | 29% |

Within 1.0s, 78% of undercuts worked (29 of 37); beyond it, 41% (37 of 91).

![Success by gap](undercut_success_by_gap.png)

**How long the defender stays out.**

| Laps before defender pits | Attempts | Successful | Rate | Median gain (s) |
|---|---|---|---|---|
| 1 | 66 | 22 | 33% | 0.66 |
| 2 | 25 | 15 | 60% | 1.99 |
| 3 | 12 | 9 | 75% | 4.24 |
| 4 | 12 | 11 | 92% | 6.73 |
| 5 | 13 | 9 | 69% | 6.34 |

Covering on the next lap limits the attacker to about 0.7s of gain. Each extra lap on old tyres costs the defender more than a second.

![Success by response](undercut_success_by_response.png)

**Circuit.** Rates range from 10% in Austria (1 of 10) to 88% in Spain (7 of 8), but with 6 to 19 attempts per circuit the intervals overlap heavily.

![Success by circuit](undercut_success_by_circuit.png)

## Predicting success before the stop

Features: gap, both cars' tyre age, recent pace difference, race progress, circuit pit loss, track position, team-mates, attacker's compound. Scores are 5-fold cross-validation with whole races held out.

| Model | ROC AUC | Brier | Accuracy |
|---|---|---|---|
| Base rate | 0.50 | 0.256 | 51.6% |
| Logistic, gap only | 0.70 | 0.221 | 64.1% |
| Logistic, all features | 0.70 | 0.229 | 63.3% |
| Gradient boosting | 0.59 | 0.285 | 53.1% |

- The gap alone carries the predictable signal. The other features add nothing measurable on 128 examples, and the flexible model overfits.
- The defender's response is the other big driver but is not known when the attacker commits, so it is deliberately left out of the model.

![Calibration](model_calibration.png)
![Feature importance](model_feature_importance.png)

## Does it hold in 2026?

2026 brought new technical regulations, so it was kept out of training and used only as a check. The data covers 8 of the 20 races run so far.

| | 2024–2025 | 2026 |
|---|---|---|
| Undercut success | 51.6% (66 of 128) | 47.4% (9 of 19) |
| Overcut success | 16.4% (20 of 122) | 9.1% (2 of 22) |
| Median undercut gain | 1.86s | 1.80s |

The headline pattern holds: undercuts work about half the time, overcuts rarely, and the time gained is almost identical. With only 19 undercuts the model scores for 2026 (ROC AUC 0.53 gap-only, 0.63 all features, 0.71 gradient boosting) are too noisy to rank the models.

## Limitations

- Small sample: 128 undercuts. Treat per-circuit and per-bin rates as indicative.
- Success is judged on track order, so on-track passes and slow pit stops during the sequence count toward the result.
- Only adjacent cars are paired; the 3.0s gap and 5-lap window are choices.
- Out-lap traffic is not modelled.
