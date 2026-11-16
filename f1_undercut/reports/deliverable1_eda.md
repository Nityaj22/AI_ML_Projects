# Deliverable 1: Race EDA — 2025 São Paulo Grand Prix

Produced by `python quick_eda.py --season 2025 --gp "Sao Paulo"`.

## The race in numbers

- 71 laps, 20 drivers, 1,251 timed laps.
- 1,049 clean laps after removing in-laps, out-laps, lap 1, neutralised laps and laps slower than 107% of the driver's median.
- Laps 2–5 and 7–8 were run under safety car or VSC.
- 37 pit stops, 33 of them under green. A green-flag stop cost a median of 22.9s against two normal laps.
- 13 of the 18 drivers who pitted made two stops, three made three and two made one.

## Lap times by compound

| Compound | Clean laps | Median lap (s) |
|---|---|---|
| Soft | 183 | 74.68 |
| Medium | 818 | 74.74 |
| Hard | 48 | 75.88 |

Soft and medium were within 0.1s on raw median pace, and the medium did most of the race distance. Raw medians mix tyre age and fuel load, which Deliverable 2 separates.

![Lap times by compound](lap_time_distribution.png)

## Race trace

Gap to the leader for the top ten finishers. Each pit stop shows as a step of roughly 23 seconds; the grey bands are the neutralised laps.

![Race trace](race_trace.png)

## Tyre strategy

![Tyre strategy](tyre_strategy.png)
