"""Charts for the EDA, degradation and undercut deliverables.

Every function draws one figure and saves it to ``save_path``.
"""

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from sklearn.calibration import calibration_curve

INK = "#1f2933"
MUTED = "#6b7280"
GRID = "#e5e7eb"
BLUE = "#2563a8"
ORANGE = "#d9730d"
GREY = "#9aa3ad"

COMPOUND_COLOURS = {
    "SOFT": "#d6282f", "MEDIUM": "#e3a008", "HARD": "#4b5563",
    "INTERMEDIATE": "#2e8b57", "WET": "#2563a8",
}
COMPOUND_ORDER = ["SOFT", "MEDIUM", "HARD", "INTERMEDIATE", "WET"]

plt.rcParams.update({
    "figure.facecolor": "white", "axes.facecolor": "white", "savefig.facecolor": "white",
    "font.size": 11, "text.color": INK, "axes.labelcolor": INK,
    "axes.edgecolor": MUTED, "xtick.color": INK, "ytick.color": INK,
    "axes.spines.top": False, "axes.spines.right": False,
    "axes.grid": True, "grid.color": GRID, "grid.linewidth": 0.8, "axes.axisbelow": True,
    "axes.titlesize": 13, "axes.titleweight": "bold", "axes.titlelocation": "left",
    "legend.frameon": False,
})


def _save(fig, save_path) -> None:
    Path(save_path).parent.mkdir(parents=True, exist_ok=True)
    fig.tight_layout()
    fig.savefig(save_path, dpi=200, transparent=False)
    plt.close(fig)


def _race_title(laps: pd.DataFrame) -> str:
    return f"{int(laps['Season'].iloc[0])} {laps['EventName'].iloc[0]}"


def wilson_interval(successes, n, z: float = 1.96):
    """95% Wilson confidence interval for a proportion."""
    successes, n = np.asarray(successes, float), np.asarray(n, float)
    p = successes / n
    centre = (p + z**2 / (2 * n)) / (1 + z**2 / n)
    half = z * np.sqrt(p * (1 - p) / n + z**2 / (4 * n**2)) / (1 + z**2 / n)
    return centre - half, centre + half


def _rate_table(battles: pd.DataFrame, by) -> pd.DataFrame:
    t = battles.groupby(by, observed=True)["success"].agg(successes="sum", n="count")
    t = t[t["n"] > 0]
    t["rate"] = t["successes"] / t["n"]
    t["lo"], t["hi"] = wilson_interval(t["successes"], t["n"])
    return t


def _rate_bars(ax, table: pd.DataFrame, colour=BLUE, horizontal: bool = False) -> None:
    """Bars of success rate with 95% intervals; sample size goes in the tick label."""
    pos = np.arange(len(table))
    err = np.vstack([table["rate"] - table["lo"], table["hi"] - table["rate"]])
    kw = dict(color=colour, error_kw=dict(ecolor=INK, lw=1, capsize=3))
    labels = [f"{i}\nn={int(n)}" for i, n in zip(table.index, table["n"])]
    if horizontal:
        ax.barh(pos, table["rate"], xerr=err, height=0.65, **kw)
        ax.set_yticks(pos, [label.replace("\n", "  (") + ")" for label in labels])
        ax.set_xlim(0, 1)
        ax.xaxis.set_major_formatter(matplotlib.ticker.PercentFormatter(1.0))
        ax.grid(axis="y", visible=False)
    else:
        ax.bar(pos, table["rate"], yerr=err, width=0.65, **kw)
        ax.set_xticks(pos, labels)
        ax.set_ylim(0, 1)
        ax.yaxis.set_major_formatter(matplotlib.ticker.PercentFormatter(1.0))
        ax.grid(axis="x", visible=False)


# ---------------------------------------------------------------- Deliverable 1

def plot_lap_time_distribution(clean: pd.DataFrame, save_path) -> None:
    """Box plot of clean lap times by compound."""
    compounds = [c for c in COMPOUND_ORDER if c in set(clean["Compound"])]
    fig, ax = plt.subplots(figsize=(8, 4.8))
    data = [clean.loc[clean["Compound"] == c, "LapTime_s"] for c in compounds]
    boxes = ax.boxplot(
        data, patch_artist=True, widths=0.55, showfliers=False,
        medianprops=dict(color="white", lw=2), whiskerprops=dict(color=MUTED),
        capprops=dict(color=MUTED),
    )
    for patch, c in zip(boxes["boxes"], compounds):
        patch.set(facecolor=COMPOUND_COLOURS[c], edgecolor="none")
    ax.set_xticks(range(1, len(compounds) + 1), [f"{c.title()}\n(n={len(d)})" for c, d in zip(compounds, data)])
    ax.set_ylabel("Lap time (s)")
    ax.grid(axis="x", visible=False)
    ax.set_title(f"{_race_title(clean)}: clean lap times by compound")
    _save(fig, save_path)


def plot_race_trace(laps: pd.DataFrame, save_path, top_n: int = 10) -> None:
    """Gap to the race leader, lap by lap, for the top finishers."""
    last = laps[laps["LapNumber"] == laps["LapNumber"].max()].sort_values("Position")
    drivers = list(last["Driver"].head(top_n))
    leader_time = laps.groupby("LapNumber")["LapEnd_s"].min()
    fig, ax = plt.subplots(figsize=(10, 5.5))
    colours = plt.get_cmap("tab10").colors
    ends = []
    for colour, driver in zip(colours, drivers):
        d = laps[laps["Driver"] == driver].sort_values("LapNumber")
        gap = d["LapEnd_s"].to_numpy() - leader_time.reindex(d["LapNumber"]).to_numpy()
        ax.plot(d["LapNumber"], gap, color=colour, lw=1.6)
        ends.append([gap[-1], d["LapNumber"].iloc[-1], driver])
    # Nudge end labels apart so close finishers stay readable.
    spacing = 0.035 * (max(e[0] for e in ends) - min(e[0] for e in ends) or 1)
    ends.sort()
    for prev, cur in zip(ends, ends[1:]):
        cur[0] = max(cur[0], prev[0] + spacing)
    for y, x, driver in ends:
        ax.text(x + 0.6, y, driver, color=INK, fontsize=9, va="center")
    neutral = laps.groupby("LapNumber")["IsGreen"].mean() < 0.5
    for lap in neutral[neutral].index:
        ax.axvspan(lap - 0.5, lap + 0.5, color=GRID, lw=0)
    ax.invert_yaxis()
    ax.set_xlabel("Lap")
    ax.set_ylabel("Gap to leader (s)")
    ax.set_title(f"{_race_title(laps)}: race trace, top {len(drivers)} (grey = SC/VSC/red flag)")
    _save(fig, save_path)


def plot_strategy(laps: pd.DataFrame, save_path) -> None:
    """Tyre stints for every driver, in finishing order."""
    order = (
        laps.sort_values("LapNumber").groupby("Driver").tail(1)
        .sort_values(["LapNumber", "Position"], ascending=[False, True])["Driver"].tolist()
    )
    stints = (
        laps.dropna(subset=["Stint"]).groupby(["Driver", "Stint"])
        .agg(start=("LapNumber", "min"), end=("LapNumber", "max"), compound=("Compound", "first"))
        .reset_index()
    )
    fig, ax = plt.subplots(figsize=(10, 0.3 * len(order) + 1.5))
    for row in stints.itertuples(index=False):
        ax.barh(
            order.index(row.Driver), row.end - row.start + 1, left=row.start - 1,
            height=0.7, color=COMPOUND_COLOURS.get(row.compound, GREY), edgecolor="white", lw=1.5,
        )
    ax.set_yticks(range(len(order)), order)
    ax.invert_yaxis()
    ax.set_xlabel("Lap")
    ax.grid(axis="y", visible=False)
    used = [c for c in COMPOUND_ORDER if c in set(stints["compound"])]
    handles = [plt.Rectangle((0, 0), 1, 1, color=COMPOUND_COLOURS[c]) for c in used]
    ax.legend(handles, [c.title() for c in used], ncol=len(used), loc="lower center",
              bbox_to_anchor=(0.5, 1.0))
    ax.set_title(f"{_race_title(laps)}: tyre strategy", pad=28)
    _save(fig, save_path)


# ---------------------------------------------------------------- Deliverable 2

def plot_stint_degradation(corrected: pd.DataFrame, slopes: pd.DataFrame, save_path) -> None:
    """Pace against tyre age per compound, after removing the race-lap effect."""
    fig, ax = plt.subplots(figsize=(9, 5.2))
    for row in slopes.itertuples(index=False):
        d = corrected[corrected["Compound"] == row.Compound]
        g = d.groupby("TyreLife")["Corrected_s"].agg(
            median="median", lo=lambda x: x.quantile(0.25), hi=lambda x: x.quantile(0.75), n="count"
        )
        g = g[g["n"] >= 5]
        base = (g["median"] - row.deg_s_per_lap * g.index).median()
        colour = COMPOUND_COLOURS.get(row.Compound, GREY)
        ax.fill_between(g.index, g["lo"] - base, g["hi"] - base, color=colour, alpha=0.15, lw=0)
        ax.plot(g.index, g["median"] - base, color=colour, lw=2,
                label=f"{row.Compound.title()}: {row.deg_s_per_lap:+.3f} s/lap")
    ax.set_xlabel("Tyre age (laps)")
    ax.set_ylabel("Lap time vs. new tyre (s)")
    ax.legend(title="Fitted degradation", loc="lower right")
    ax.set_title(f"{_race_title(corrected)}: tyre degradation (median and IQR)")
    _save(fig, save_path)


# ---------------------------------------------------------------- Deliverable 3

GAP_BINS = [0, 0.5, 1.0, 1.5, 2.0, 3.0]
GAP_LABELS = ["0-0.5", "0.5-1", "1-1.5", "1.5-2", "2-3"]


def plot_success_by_gap(battles: pd.DataFrame, save_path) -> None:
    under = battles[battles["type"] == "undercut"]
    table = _rate_table(under, pd.cut(under["gap_before_s"], GAP_BINS, labels=GAP_LABELS))
    fig, ax = plt.subplots(figsize=(8, 4.8))
    _rate_bars(ax, table)
    ax.set_xlabel("Gap to the car ahead before the stop (s)")
    ax.set_ylabel("Undercut success rate")
    ax.set_title("Undercut success rate by gap before the stop")
    _save(fig, save_path)


def plot_undercut_vs_overcut(battles: pd.DataFrame, save_path) -> None:
    table = _rate_table(battles, "type").reindex(["undercut", "overcut"]).dropna()
    table.index = ["Undercut\n(attacker pits first)", "Overcut\n(attacker stays out)"]
    table["n"] = table["n"].astype(int)
    fig, ax = plt.subplots(figsize=(6.5, 4.8))
    _rate_bars(ax, table)
    ax.set_ylabel("Attacker ahead after both stops")
    ax.set_title("Undercut vs. overcut")
    _save(fig, save_path)


def plot_success_by_response(battles: pd.DataFrame, save_path) -> None:
    under = battles[battles["type"] == "undercut"]
    table = _rate_table(under, "response_laps")
    fig, ax = plt.subplots(figsize=(8, 4.8))
    _rate_bars(ax, table)
    ax.set_xlabel("Laps the defender waited before pitting")
    ax.set_ylabel("Undercut success rate")
    ax.set_title("Undercut success rate by how long the defender stayed out")
    _save(fig, save_path)


def plot_swing_distribution(battles: pd.DataFrame, save_path) -> None:
    """Seconds gained by the car that pitted first, per lap of offset."""
    under = battles[battles["type"] == "undercut"]
    swing = under["swing_s"].clip(-15, 15)
    fig, ax = plt.subplots(figsize=(8, 4.8))
    bins = np.arange(-15, 15.5, 1)
    ax.hist(swing, bins=bins, color=BLUE, edgecolor="white", lw=1)
    ax.axvline(under["swing_s"].median(), color=INK, lw=1.5, ls="--")
    ax.text(under["swing_s"].median(), ax.get_ylim()[1] * 0.97,
            f"  median {under['swing_s'].median():+.1f}s", color=INK, va="top")
    ax.set_xlabel("Time gained on the defender across the pit sequence (s)")
    ax.set_ylabel("Undercut attempts")
    ax.grid(axis="x", visible=False)
    ax.set_title("Time gained by undercutting")
    _save(fig, save_path)


def plot_success_by_circuit(battles: pd.DataFrame, save_path, min_n: int = 6) -> None:
    under = battles[battles["type"] == "undercut"]
    table = _rate_table(under, "EventName")
    table = table[table["n"] >= min_n].sort_values("rate")
    table.index = [name.replace(" Grand Prix", "") for name in table.index]
    fig, ax = plt.subplots(figsize=(8, 0.34 * len(table) + 1.6))
    _rate_bars(ax, table, horizontal=True)
    ax.set_xlabel("Undercut success rate")
    ax.set_title(f"Undercut success by circuit (at least {min_n} attempts)")
    _save(fig, save_path)


MODEL_LABELS = {
    "logistic_gap_only": "Logistic (gap only)",
    "logistic": "Logistic (all features)",
    "gradient_boosting": "Gradient boosting",
}
MODEL_COLOURS = {"logistic_gap_only": GREY, "logistic": BLUE, "gradient_boosting": ORANGE}


def plot_calibration(y, oof: pd.DataFrame, save_path) -> None:
    fig, ax = plt.subplots(figsize=(6.5, 6))
    ax.plot([0, 1], [0, 1], color=MUTED, lw=1, ls="--", label="Perfect")
    for name, label in MODEL_LABELS.items():
        frac, pred = calibration_curve(y, oof[name], n_bins=5, strategy="quantile")
        ax.plot(pred, frac, marker="o", ms=6, lw=2, color=MODEL_COLOURS[name], label=label)
    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1)
    ax.set_xlabel("Predicted probability of success")
    ax.set_ylabel("Observed success rate")
    ax.legend(loc="upper left")
    ax.set_title("Calibration (out-of-fold predictions)")
    _save(fig, save_path)


FEATURE_LABELS = {
    "gap_before_s": "Gap before stop", "att_tyre_age": "Attacker tyre age",
    "def_tyre_age": "Defender tyre age", "pace_delta_s": "Recent pace difference",
    "race_progress": "Race progress", "pit_loss_s": "Circuit pit loss",
    "position": "Track position", "same_team": "Team-mates",
}


def plot_feature_importance(importance: pd.DataFrame, save_path, model: str = "logistic") -> None:
    imp = importance[model].sort_values()
    labels = [FEATURE_LABELS.get(i, i.replace("att_on_", "Attacker on ").capitalize()) for i in imp.index]
    fig, ax = plt.subplots(figsize=(8, 0.36 * len(imp) + 1.5))
    ax.barh(labels, imp, color=BLUE, height=0.65)
    ax.axvline(0, color=MUTED, lw=1)
    ax.set_xlabel("Drop in ROC AUC when the feature is shuffled")
    ax.grid(axis="y", visible=False)
    ax.set_title(f"Feature importance: {MODEL_LABELS[model].lower()}")
    _save(fig, save_path)
