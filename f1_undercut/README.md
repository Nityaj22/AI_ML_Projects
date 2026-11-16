# F1 Undercut Analysis

When two F1 cars are running nose-to-tail, does pitting first actually get the car behind ahead? This project labels every such pit-stop battle in the 2024 and 2025 seasons from lap timing data, measures how often the undercut works and what drives it, and tests how well the outcome can be predicted before the stop.

**Stack:** Python, FastF1, pandas, scikit-learn, matplotlib.

## Results (2024–2025, 48 races)

| | Attempts | Successful | Rate |
|---|---|---|---|
| Undercut (car behind pits first) | 128 | 66 | 51.6% |
| Overcut (car behind stays out) | 122 | 20 | 16.4% |

- **Pitting first is worth about 1.9 seconds.** The median undercut gains 1.86s on the defender across the pit sequence, and 70% of undercuts gain time.
- **The gap decides it.** Within 1.0s of the car ahead, 78% of undercuts work (29 of 37). Beyond 1.0s, 41% do (37 of 91).
- **Covering immediately is the defence.** When the defender pits on the very next lap the undercut works 33% of the time (22 of 66). If the defender waits two or more laps it works 71% of the time (44 of 62).
- **A simple model is as good as a complex one.** A logistic regression on the gap alone reaches a cross-validated ROC AUC of 0.70 (64% accuracy against a 52% majority baseline). Adding tyre age, pace, position and circuit features does not improve it, and gradient boosting overfits (0.59).

![Undercut success by gap](reports/undercut_success_by_gap.png)
![Undercut success by defender response](reports/undercut_success_by_response.png)

Full write-ups: [EDA](reports/deliverable1_eda.md) · [Tyre degradation](reports/deliverable2_degradation.md) · [Undercut analysis and model](reports/deliverable3_undercut.md)

## Method

A **battle** is two cars that:

1. are within 3.0s of each other at the end of the last full lap before the first stop,
2. both pit within 5 laps of each other, on different laps,
3. run the whole sequence under green-flag conditions on dry tyres.

The **attacker** is the car that was behind. It is an **undercut** if the attacker pits first and an **overcut** if the defender does. The attempt **succeeds** if the attacker is ahead at the end of the second stopper's out-lap, once both stops are complete.

Gaps come from the difference in lap-end times, so no telemetry is needed. The model only uses information available before the first stop, and is cross-validated with whole races held out.

## Run it

```bash
pip install -r requirements.txt
python -m fastf1 auth f1tv --authenticate   # F1 TV account, see note below
python build_dataset.py                     # downloads lap timing for 2024-2026
python quick_eda.py --season 2025 --gp "Sao Paulo"
python undercut_analysis.py --holdout 2026
python -m pytest tests
```

**Data access.** Since October 2026 the F1 timing archive requires a signed-in F1 TV subscription, which FastF1 3.9+ supports. F1's terms do not allow re-hosting the timing data, so `data/` is not in this repository; `build_dataset.py` rebuilds it.

## Layout

```
build_dataset.py       download races into data/processed/laps.csv.gz
quick_eda.py           single-race EDA and tyre degradation (Deliverables 1-2)
undercut_analysis.py   label battles, charts, model, hold-out check (Deliverable 3)
src/data_loader.py     FastF1 session -> tidy laps table with gaps
src/features.py        pit stops, battle labelling, model features, degradation fit
src/models.py          models and race-grouped cross-validation
src/plots.py           all charts
tests/                 labelling logic on synthetic races
reports/               charts, metrics and write-ups
```

## Limitations

- 128 undercuts is a small sample. Per-circuit rates in particular have wide confidence intervals.
- Success is judged on track order, so an on-track pass during the pit sequence, or a slow stop for either car, counts toward the result.
- Only directly adjacent cars are paired, and the 3.0s and 5-lap thresholds are choices, not estimates.
- Traffic on the out-lap is not modelled.
- The 2026 check covers 8 of the 20 races run so far.
