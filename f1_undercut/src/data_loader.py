"""Load race sessions from FastF1 and turn them into one tidy laps table.

Every downstream step (EDA, undercut labelling, modelling) works from the
table produced by :func:`tidy_laps`, so a race is only ever parsed once.
Telemetry is never loaded: lap timing is all this project needs.
"""

from pathlib import Path
from typing import Iterable, Optional

import fastf1
import numpy as np
import pandas as pd

from src.cache import enable_cache

PROCESSED_LAPS = Path("data/processed/laps.csv.gz")

# FastF1 TrackStatus digits: 1 clear, 2 yellow, 4 safety car, 5 red flag,
# 6 VSC deployed, 7 VSC ending. A lap can carry several digits ("124").
NEUTRALISED_CODES = ("4", "5", "6", "7")
WET_COMPOUNDS = ("INTERMEDIATE", "WET")

LAP_COLUMNS = [
    "Season", "Round", "EventName", "Driver", "Team", "LapNumber",
    "LapTime_s", "LapEnd_s", "PitInTime_s", "PitOutTime_s",
    "Stint", "Compound", "TyreLife", "FreshTyre",
    "TrackStatus", "IsGreen", "Position", "DriverAhead", "GapAhead_s",
]


def load_session(season: int, gp, session: str = "R"):
    """Load a FastF1 session with lap timing only (no telemetry)."""
    enable_cache()
    ses = fastf1.get_session(season, gp, session)
    ses.load(telemetry=False, weather=False, messages=False)
    return ses


def _seconds(col: pd.Series) -> pd.Series:
    return pd.to_timedelta(col).dt.total_seconds()


def add_running_order(laps: pd.DataFrame) -> pd.DataFrame:
    """Add Position, DriverAhead and GapAhead_s for every lap.

    The running order at the end of lap N is the order in which cars complete
    lap N, so the gap to the car ahead is the difference in lap-end times.
    """
    laps = laps.sort_values(["LapNumber", "LapEnd_s"]).copy()
    by_lap = laps.groupby("LapNumber", sort=False)
    laps["Position"] = by_lap["LapEnd_s"].rank(method="first")
    laps["DriverAhead"] = by_lap["Driver"].shift(1)
    laps["GapAhead_s"] = laps["LapEnd_s"] - by_lap["LapEnd_s"].shift(1)
    missing = laps["LapEnd_s"].isna()
    laps.loc[missing, ["Position", "DriverAhead", "GapAhead_s"]] = np.nan
    return laps.sort_values(["Driver", "LapNumber"]).reset_index(drop=True)


def tidy_laps(ses) -> pd.DataFrame:
    """Convert a loaded race session into the tidy laps table."""
    raw = ses.laps
    laps = pd.DataFrame({
        "Season": int(ses.event["EventDate"].year),
        "Round": int(ses.event["RoundNumber"]),
        "EventName": ses.event["EventName"],
        "Driver": raw["Driver"].to_numpy(),
        "Team": raw["Team"].to_numpy(),
        "LapNumber": raw["LapNumber"].astype(int).to_numpy(),
        "LapTime_s": _seconds(raw["LapTime"]).to_numpy(),
        "LapEnd_s": _seconds(raw["Time"]).to_numpy(),
        "PitInTime_s": _seconds(raw["PitInTime"]).to_numpy(),
        "PitOutTime_s": _seconds(raw["PitOutTime"]).to_numpy(),
        "Stint": raw["Stint"].to_numpy(),
        "Compound": raw["Compound"].to_numpy(),
        "TyreLife": raw["TyreLife"].to_numpy(),
        "FreshTyre": raw["FreshTyre"].to_numpy(),
        "TrackStatus": raw["TrackStatus"].astype(str).to_numpy(),
    })
    laps["IsGreen"] = is_green(laps["TrackStatus"])
    return add_running_order(laps)[LAP_COLUMNS]


def is_green(track_status: pd.Series) -> pd.Series:
    """True where a lap had no safety car, VSC or red flag."""
    status = track_status.astype(str)
    neutralised = pd.Series(False, index=status.index)
    for code in NEUTRALISED_CODES:
        neutralised |= status.str.contains(code, na=False)
    return ~neutralised


def load_race(season: int, gp) -> pd.DataFrame:
    """Tidy laps for one race, straight from FastF1."""
    return tidy_laps(load_session(season, gp, "R"))


def clean_laps(laps: pd.DataFrame) -> pd.DataFrame:
    """Representative racing laps: timed, green flag, dry tyre, no in/out laps."""
    keep = (
        laps["LapTime_s"].notna()
        & laps["IsGreen"]
        & laps["PitInTime_s"].isna()
        & laps["PitOutTime_s"].isna()
        & (laps["LapNumber"] > 1)
        & ~laps["Compound"].isin(WET_COMPOUNDS)
    )
    out = laps[keep].copy()
    # Drop traffic/mistake outliers: slower than 107% of the driver's median.
    median = out.groupby(["Season", "Round", "Driver"])["LapTime_s"].transform("median")
    return out[out["LapTime_s"] <= 1.07 * median]


def read_processed(
    seasons: Optional[Iterable[int]] = None, path: Path = PROCESSED_LAPS
) -> pd.DataFrame:
    """Read the multi-race laps table written by build_dataset.py."""
    if not Path(path).exists():
        raise FileNotFoundError(
            f"{path} not found. Run `python build_dataset.py` first."
        )
    laps = pd.read_csv(path)
    if seasons is not None:
        laps = laps[laps["Season"].isin(list(seasons))]
    return laps.reset_index(drop=True)
