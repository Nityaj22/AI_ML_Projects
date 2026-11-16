# Deliverable 2: Tyre Degradation — 2025 São Paulo Grand Prix

Produced by `python quick_eda.py --season 2025 --gp "Sao Paulo"`.

## Method

Raw lap times fall through a race as fuel burns off and the track rubbers in, which hides tyre wear. To separate the two, clean laps are fitted with one least-squares regression:

`LapTime = driver offset + b × LapNumber + d(compound) × TyreAge`

`b` is the race-lap effect shared by every car. `d` is the degradation rate for each compound. Compounds with fewer than 60 clean laps are left out (the hard, with 48, in this race).

## Results

| | Estimate |
|---|---|
| Race-lap effect (fuel burn and track evolution) | −0.033 s per lap |
| Medium degradation | +0.056 s per lap of tyre age |
| Soft degradation | +0.071 s per lap of tyre age |

- The soft wore about 27% faster than the medium (0.071 against 0.056 s/lap) while being only 0.014s quicker when new.
- Over a 20-lap stint the medium lost about 1.1s of pace and the soft about 1.4s.
- That lost pace is what an undercut exploits: a car on new tyres laps roughly a second faster than a rival 20 laps into a stint, which is the same order as the 1.2s per lap of offset measured across all races in Deliverable 3.

![Tyre degradation](stint_degradation.png)

## Limitations

- One race, and the model assumes wear is linear in tyre age. The chart shows the medium degrading faster in its first few laps than the straight-line fit implies.
- The race-lap effect cannot distinguish fuel burn from track evolution.
- Drivers managing their pace are counted as degradation.
