"""Find pit-stop battles between adjacent cars and label who came out ahead.

Definitions used throughout the project
---------------------------------------
Battle
    Two cars running nose-to-tail (within ``max_gap_s`` at the end of the last
    full lap before the first stop) that both pit within ``response_window``
    laps of each other, on different laps, entirely under green-flag running.
Attacker / defender
    The attacker is the car that was *behind* before the stops.
Undercut
    The attacker pits first. Overcut: the defender pits first and the attacker
    stays out.
Success
    The attacker is ahead on track at the end of the second stopper's out-lap,
    i.e. once both cars have completed their stops.
"""

from typing import Optional

import numpy as np
import pandas as pd

from src.data_loader import WET_COMPOUNDS, clean_laps

MAX_GAP_S = 3.0
RESPONSE_WINDOW = 5
PACE_LAPS = 3

RACE_KEYS = ["Season", "Round", "EventName"]

MODEL_FEATURES = [
    "gap_before_s", "att_tyre_age", "def_tyre_age", "pace_delta_s",
    "race_progress", "pit_loss_s", "position", "same_team",
]


def find_pit_stops(laps: pd.DataFrame) -> pd.DataFrame:
    """One row per pit stop: in-lap, out-lap, compounds and time in the pit lane."""
    laps = laps.sort_values(RACE_KEYS + ["Driver", "LapNumber"])
    nxt = laps.groupby(RACE_KEYS + ["Driver"], sort=False).shift(-1)
    stops = pd.DataFrame({
        "Season": laps["Season"], "Round": laps["Round"],
        "EventName": laps["EventName"], "Driver": laps["Driver"],
        "in_lap": laps["LapNumber"],
        "out_lap": nxt["LapNumber"],
        "compound_before": laps["Compound"],
        "compound_after": nxt["Compound"],
        "tyre_age": laps["TyreLife"],
        "pit_lane_s": nxt["PitOutTime_s"] - laps["PitInTime_s"],
        "in_lap_s": laps["LapTime_s"],
        "out_lap_s": nxt["LapTime_s"],
        "green": laps["IsGreen"] & nxt["IsGreen"].eq(True),
    })
    is_stop = (
        laps["PitInTime_s"].notna()
        & nxt["PitOutTime_s"].notna()
        & (nxt["LapNumber"] == laps["LapNumber"] + 1)
        & (laps["LapNumber"] > 1)
    )
    stops = stops[is_stop].copy()
    stops["out_lap"] = stops["out_lap"].astype(int)
    return stops.reset_index(drop=True)


def race_pit_loss(laps: pd.DataFrame, stops: pd.DataFrame) -> float:
    """Median time lost by a green-flag stop versus two normal laps, in seconds."""
    base = clean_laps(laps).groupby("Driver")["LapTime_s"].median()
    green = stops[stops["green"]]
    loss = green["in_lap_s"] + green["out_lap_s"] - 2 * green["Driver"].map(base)
    return float(loss.median()) if loss.notna().any() else np.nan


def _recent_pace(clean: pd.DataFrame, driver: str, ref_lap: int) -> float:
    """Mean of the driver's last PACE_LAPS clean laps up to ref_lap."""
    d = clean[(clean["Driver"] == driver) & (clean["LapNumber"] <= ref_lap)]
    d = d[d["LapNumber"] > ref_lap - 2 * PACE_LAPS].tail(PACE_LAPS)
    return float(d["LapTime_s"].mean()) if len(d) else np.nan


def _battles_in_race(
    laps: pd.DataFrame, max_gap_s: float, response_window: int
) -> list[dict]:
    stops = find_pit_stops(laps)
    if stops.empty:
        return []
    pit_loss = race_pit_loss(laps, stops)
    clean = clean_laps(laps)
    total_laps = int(laps["LapNumber"].max())
    lap_at = laps.set_index(["Driver", "LapNumber"]).sort_index()
    stops_by_driver = {d: g.sort_values("in_lap") for d, g in stops.groupby("Driver")}
    race = {k: laps[k].iloc[0] for k in RACE_KEYS}
    team = laps.groupby("Driver")["Team"].first()

    def row(driver, lap):
        try:
            return lap_at.loc[(driver, lap)]
        except KeyError:
            return None

    out = []
    for first in stops.itertuples(index=False):
        ref_lap = first.in_lap - 1
        if ref_lap < 2:
            continue
        ref_first = row(first.Driver, ref_lap)
        if ref_first is None or pd.isna(ref_first["LapEnd_s"]):
            continue

        # The two adjacent rivals: the car ahead (undercut) and the car behind (overcut).
        ref_all = laps[laps["LapNumber"] == ref_lap]
        behind = ref_all[ref_all["DriverAhead"] == first.Driver]
        rivals = []
        if isinstance(ref_first["DriverAhead"], str):
            rivals.append(("undercut", ref_first["DriverAhead"], ref_first["GapAhead_s"]))
        if len(behind):
            rivals.append(("overcut", behind["Driver"].iloc[0], behind["GapAhead_s"].iloc[0]))

        for kind, rival, gap in rivals:
            if pd.isna(gap) or gap > max_gap_s or rival not in stops_by_driver:
                continue
            rs = stops_by_driver[rival]
            rs = rs[rs["in_lap"] >= first.in_lap]
            if rs.empty:
                continue
            second = rs.iloc[0]
            response = int(second["in_lap"] - first.in_lap)
            if not 1 <= response <= response_window:
                continue
            end_lap = int(second["out_lap"])

            # The first stopper must not stop again before the battle is settled.
            fs = stops_by_driver[first.Driver]
            if ((fs["in_lap"] > first.in_lap) & (fs["in_lap"] <= end_lap)).any():
                continue

            window = laps[
                laps["Driver"].isin([first.Driver, rival])
                & laps["LapNumber"].between(ref_lap, end_lap)
            ]
            if len(window) != 2 * (end_lap - ref_lap + 1) or not window["IsGreen"].all():
                continue
            if window["Compound"].isin(WET_COMPOUNDS).any():
                continue

            attacker, defender = (
                (first.Driver, rival) if kind == "undercut" else (rival, first.Driver)
            )
            att_stop, def_stop = (
                (first, second) if kind == "undercut" else (second, first)
            )
            att_ref, def_ref = row(attacker, ref_lap), row(defender, ref_lap)
            att_end, def_end = row(attacker, end_lap), row(defender, end_lap)
            if pd.isna(att_end["LapEnd_s"]) or pd.isna(def_end["LapEnd_s"]):
                continue
            gap_after = att_end["LapEnd_s"] - def_end["LapEnd_s"]  # negative: attacker ahead

            def g(stop, name):
                return stop[name] if isinstance(stop, pd.Series) else getattr(stop, name)

            out.append({
                **race,
                "type": kind,
                "attacker": attacker,
                "defender": defender,
                "first_stop_lap": int(first.in_lap),
                "response_laps": response,
                "gap_before_s": float(gap),
                "gap_after_s": float(gap_after),
                "swing_s": float(gap - gap_after),
                "success": int(gap_after < 0),
                "position": int(att_ref["Position"]),
                "att_tyre_age": att_ref["TyreLife"],
                "def_tyre_age": def_ref["TyreLife"],
                "att_compound": att_ref["Compound"],
                "def_compound": def_ref["Compound"],
                "att_new_compound": g(att_stop, "compound_after"),
                "def_new_compound": g(def_stop, "compound_after"),
                "pace_delta_s": _recent_pace(clean, attacker, ref_lap)
                - _recent_pace(clean, defender, ref_lap),
                "pit_lane_delta_s": g(att_stop, "pit_lane_s") - g(def_stop, "pit_lane_s"),
                "race_progress": first.in_lap / total_laps,
                "pit_loss_s": pit_loss,
                "same_team": int(team[attacker] == team[defender]),
            })
    return out


def find_battles(
    laps: pd.DataFrame,
    max_gap_s: float = MAX_GAP_S,
    response_window: int = RESPONSE_WINDOW,
) -> pd.DataFrame:
    """Label every undercut/overcut battle in a (multi-race) tidy laps table."""
    rows = []
    for _, race_laps in laps.groupby(RACE_KEYS, sort=True):
        rows.extend(_battles_in_race(race_laps, max_gap_s, response_window))
    return pd.DataFrame(rows)


def model_matrix(
    battles: pd.DataFrame, columns: Optional[list[str]] = None
) -> tuple[pd.DataFrame, pd.Series, pd.Series]:
    """Features known before the first stop, the label, and race groups for CV.

    Returns (X, y, groups). ``columns`` re-aligns X to a previously fitted
    model's columns (used when scoring a hold-out season).
    """
    X = battles[MODEL_FEATURES].astype(float)
    compounds = pd.get_dummies(battles["att_compound"], prefix="att_on").astype(float)
    X = pd.concat([X, compounds], axis=1)
    if columns is not None:
        X = X.reindex(columns=columns, fill_value=0.0)
    y = battles["success"].astype(int)
    groups = battles["Season"].astype(str) + "-" + battles["Round"].astype(str)
    return X, y, groups


def degradation_fit(clean: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Separate tyre wear from the race-lap effect for one race.

    Fits  LapTime = driver offset + b * LapNumber + d_compound * TyreLife  by
    least squares on clean laps. ``b`` absorbs fuel burn and track evolution
    (both make every car faster as the race goes on); ``d_compound`` is the
    degradation rate in seconds per lap of tyre age.

    Returns (per-lap table with a ``Corrected_s`` column, slopes table).
    ``Corrected_s`` is lap time minus the driver offset and race-lap effect,
    centred so each compound starts at its fitted new-tyre pace.
    """
    df = clean.dropna(subset=["LapTime_s", "TyreLife", "Compound"]).copy()
    counts = df["Compound"].value_counts()
    df = df[df["Compound"].isin(counts[counts >= 60].index)]
    compounds = sorted(df["Compound"].unique())
    drivers = sorted(df["Driver"].unique())

    cols = [(df["Driver"] == d).astype(float) for d in drivers]
    cols.append(df["LapNumber"].astype(float))
    cols += [df["TyreLife"] * (df["Compound"] == c) for c in compounds]
    cols += [(df["Compound"] == c).astype(float) for c in compounds[1:]]
    A = np.column_stack(cols)
    coef, *_ = np.linalg.lstsq(A, df["LapTime_s"].to_numpy(), rcond=None)

    n = len(drivers)
    lap_effect = coef[n]
    deg = dict(zip(compounds, coef[n + 1 : n + 1 + len(compounds)]))
    offset = dict(zip(compounds, [0.0, *coef[n + 1 + len(compounds) :]]))
    driver_offset = df["Driver"].map(dict(zip(drivers, coef[:n])))
    df["Corrected_s"] = (
        df["LapTime_s"] - driver_offset - lap_effect * df["LapNumber"]
        - df["Compound"].map(offset)
    )
    base = min(offset.values())
    slopes = pd.DataFrame({
        "Compound": compounds,
        "deg_s_per_lap": [deg[c] for c in compounds],
        "new_tyre_offset_s": [offset[c] - base for c in compounds],
        "laps": [int(counts[c]) for c in compounds],
    })
    slopes.attrs["lap_effect_s_per_lap"] = float(lap_effect)
    return df, slopes
