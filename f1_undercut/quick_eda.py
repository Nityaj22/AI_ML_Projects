"""Deliverables 1 and 2: single-race EDA and tyre degradation.

    python quick_eda.py --season 2025 --gp "Sao Paulo"

Reads the race from data/processed/laps.csv.gz when it is there, otherwise
downloads it with FastF1.
"""

import argparse
import unicodedata
from pathlib import Path

from src.data_loader import PROCESSED_LAPS, clean_laps, load_race, read_processed
from src.features import degradation_fit
from src import plots

REPORTS = Path("reports")


def _plain(text: str) -> str:
    """Lower-case and strip accents so 'Sao Paulo' matches 'São Paulo'."""
    return unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode().lower()


def get_race(season: int, gp: str):
    if PROCESSED_LAPS.exists():
        laps = read_processed([season])
        match = laps[laps["EventName"].map(_plain).str.contains(_plain(gp), regex=False)]
        if len(match):
            return match[match["Round"] == match["Round"].iloc[0]].reset_index(drop=True)
    return load_race(season, gp)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--season", type=int, default=2025)
    parser.add_argument("--gp", default="Sao Paulo")
    args = parser.parse_args()

    laps = get_race(args.season, args.gp)
    clean = clean_laps(laps)
    print(f"{args.season} {laps['EventName'].iloc[0]}: {len(laps)} laps, {len(clean)} clean")

    plots.plot_lap_time_distribution(clean, REPORTS / "lap_time_distribution.png")
    plots.plot_race_trace(laps, REPORTS / "race_trace.png")
    plots.plot_strategy(laps, REPORTS / "tyre_strategy.png")

    corrected, slopes = degradation_fit(clean)
    plots.plot_stint_degradation(corrected, slopes, REPORTS / "stint_degradation.png")
    slopes.round(3).to_csv(REPORTS / "degradation_slopes.csv", index=False)
    print(f"Race-lap effect: {slopes.attrs['lap_effect_s_per_lap']:+.3f} s/lap")
    print(slopes.round(3).to_string(index=False))


if __name__ == "__main__":
    main()
