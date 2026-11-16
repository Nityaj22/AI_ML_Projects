"""Download every completed race of the given seasons and save one tidy laps table.

    python build_dataset.py                      # 2024, 2025 and 2026
    python build_dataset.py --seasons 2025       # one season
    python build_dataset.py --seasons 2025 --rounds 21

Only lap timing is downloaded (no telemetry), so each race is a few MB.
Re-running skips races that are already in the output file.
"""

import argparse
from datetime import datetime, timedelta
from pathlib import Path

import fastf1
import pandas as pd

from src.cache import enable_cache
from src.data_loader import PROCESSED_LAPS, load_race

DEFAULT_SEASONS = [2024, 2025, 2026]


def completed_rounds(season: int) -> pd.DataFrame:
    """Rounds of a season whose race has already been run."""
    schedule = fastf1.get_event_schedule(season, include_testing=False)
    cutoff = datetime.now() - timedelta(days=1)
    return schedule[schedule["EventDate"] < cutoff][["RoundNumber", "EventName"]]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--seasons", type=int, nargs="+", default=DEFAULT_SEASONS)
    parser.add_argument("--rounds", type=int, nargs="+", help="only these round numbers")
    parser.add_argument("--out", type=Path, default=PROCESSED_LAPS)
    parser.add_argument("--verbose", action="store_true", help="show FastF1's own log output")
    args = parser.parse_args()

    enable_cache()
    fastf1.set_log_level("INFO" if args.verbose else "ERROR")
    args.out.parent.mkdir(parents=True, exist_ok=True)

    laps = pd.read_csv(args.out) if args.out.exists() else pd.DataFrame()
    done = set(zip(laps["Season"], laps["Round"])) if len(laps) else set()
    failed = []

    for season in args.seasons:
        for rnd, name in completed_rounds(season).itertuples(index=False):
            if args.rounds and rnd not in args.rounds:
                continue
            if (season, rnd) in done:
                print(f"{season} R{rnd:02d} {name}: already saved")
                continue
            try:
                race = load_race(season, int(rnd))
            except Exception as exc:  # one bad race must not stop the whole build
                failed.append((season, rnd, name))
                print(f"{season} R{rnd:02d} {name}: FAILED ({type(exc).__name__}: {exc})")
                if len(failed) == 3 and not done and not len(laps):
                    raise SystemExit(
                        "\nThe first three races all failed, so stopping. To see why, run:\n"
                        f"  python build_dataset.py --seasons {season} --rounds {rnd} --verbose"
                    )
                continue
            laps = pd.concat([laps, race], ignore_index=True)
            laps.to_csv(args.out, index=False, encoding="utf-8")
            print(f"{season} R{rnd:02d} {name}: {len(race)} laps")

    races = laps.groupby(["Season", "Round"]).ngroups if len(laps) else 0
    print(f"\nSaved {len(laps)} laps from {races} races to {args.out}")
    if failed:
        print(f"{len(failed)} race(s) failed; re-run to retry:")
        for season, rnd, name in failed:
            print(f"  {season} R{rnd:02d} {name}")


if __name__ == "__main__":
    main()
