"""Tests for the undercut labelling logic on small synthetic races."""

import numpy as np
import pandas as pd

from src.data_loader import add_running_order, is_green
from src.features import find_battles, find_pit_stops

LAP = 90.0
PIT_LOSS = 20.0


def make_race(plans, n_laps=20, sc_laps=()):
    """Build tidy laps. plans: {driver: (start_offset_s, pit_lap, pace_after_stop)}."""
    rows = []
    for driver, (offset, pit_lap, pace_after) in plans.items():
        t = offset
        for lap in range(1, n_laps + 1):
            stint = 1 if pit_lap is None or lap <= pit_lap else 2
            lap_time = LAP if stint == 1 else pace_after
            pit_in = pit_out = np.nan
            if lap == pit_lap:
                lap_time += PIT_LOSS / 2
                pit_in = t + lap_time - 2
            if pit_lap is not None and lap == pit_lap + 1:
                lap_time += PIT_LOSS / 2
                pit_out = t + 20
            t += lap_time
            rows.append({
                "Season": 2025, "Round": 1, "EventName": "Test GP",
                "Driver": driver, "Team": driver, "LapNumber": lap,
                "LapTime_s": lap_time, "LapEnd_s": t,
                "PitInTime_s": pit_in, "PitOutTime_s": pit_out,
                "Stint": stint, "Compound": "MEDIUM" if stint == 1 else "HARD",
                "TyreLife": lap if stint == 1 else lap - pit_lap,
                "FreshTyre": True,
                "TrackStatus": "4" if lap in sc_laps else "1",
            })
    laps = pd.DataFrame(rows)
    laps["IsGreen"] = is_green(laps["TrackStatus"])
    return add_running_order(laps)


def test_running_order_and_gap():
    laps = make_race({"AAA": (0.0, None, LAP), "BBB": (1.5, None, LAP)})
    b = laps[(laps.Driver == "BBB") & (laps.LapNumber == 5)].iloc[0]
    assert b.Position == 2 and b.DriverAhead == "AAA"
    assert abs(b.GapAhead_s - 1.5) < 1e-9


def test_pit_stops_found():
    laps = make_race({"AAA": (0.0, 10, LAP), "BBB": (1.5, None, LAP)})
    stops = find_pit_stops(laps)
    assert len(stops) == 1
    assert stops.iloc[0].in_lap == 10 and stops.iloc[0].out_lap == 11
    assert stops.iloc[0].compound_after == "HARD"


def test_successful_undercut():
    # BBB is 1.5s behind, pits two laps earlier and is 1.5s/lap quicker on new tyres.
    laps = make_race({"AAA": (0.0, 12, LAP), "BBB": (1.5, 10, LAP - 1.5)})
    battles = find_battles(laps)
    assert len(battles) == 1
    b = battles.iloc[0]
    assert (b.type, b.attacker, b.defender) == ("undercut", "BBB", "AAA")
    assert b.success == 1 and b.response_laps == 2
    assert abs(b.gap_before_s - 1.5) < 1e-9 and b.swing_s > 1.5


def test_failed_undercut():
    # No tyre advantage: the attacker rejoins still 1.5s behind.
    laps = make_race({"AAA": (0.0, 12, LAP), "BBB": (1.5, 10, LAP)})
    b = find_battles(laps).iloc[0]
    assert b.type == "undercut" and b.success == 0
    assert abs(b.swing_s) < 1e-6


def test_overcut_labelled_from_attackers_view():
    # The leader pits first; the car behind stays out. With no pace change the
    # car behind stays behind once both have stopped.
    laps = make_race({"AAA": (0.0, 10, LAP), "BBB": (1.5, 12, LAP)})
    b = find_battles(laps).iloc[0]
    assert (b.type, b.attacker, b.defender) == ("overcut", "BBB", "AAA")
    assert b.success == 0


def test_exclusions():
    # Gap too large.
    assert find_battles(make_race({"AAA": (0.0, 12, LAP), "BBB": (5.0, 10, LAP)})).empty
    # Rival never responds within the window.
    assert find_battles(make_race({"AAA": (0.0, 18, LAP), "BBB": (1.5, 10, LAP)})).empty
    # Both stop on the same lap.
    assert find_battles(make_race({"AAA": (0.0, 10, LAP), "BBB": (1.5, 10, LAP)})).empty
    # Safety car during the pit sequence.
    laps = make_race({"AAA": (0.0, 12, LAP), "BBB": (1.5, 10, LAP - 1.5)}, sc_laps=(11,))
    assert find_battles(laps).empty
