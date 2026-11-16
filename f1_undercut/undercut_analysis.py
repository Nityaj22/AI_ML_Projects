"""Deliverable 3: label undercuts across seasons, chart them and model success.

    python undercut_analysis.py                  # train/evaluate on 2024-2025
    python undercut_analysis.py --holdout 2026   # also score the model on 2026

Needs data/processed/laps.csv.gz (run build_dataset.py first).
"""

import argparse
from pathlib import Path

from src.data_loader import read_processed
from src.features import find_battles
from src import models, plots

REPORTS = Path("reports")


def summarise(battles) -> dict:
    out = {"races": int(battles.groupby(["Season", "Round"]).ngroups)}
    for kind, g in battles.groupby("type"):
        out[kind] = {
            "attempts": int(len(g)),
            "successes": int(g["success"].sum()),
            "success_rate": float(g["success"].mean()),
            "median_swing_s": float(g["swing_s"].median()),
        }
    return out


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--seasons", type=int, nargs="+", default=[2024, 2025])
    parser.add_argument("--holdout", type=int, help="season to score the final model on")
    args = parser.parse_args()

    battles = find_battles(read_processed(args.seasons))
    battles.to_csv(REPORTS / "battles.csv", index=False, encoding="utf-8")
    summary = summarise(battles)
    under = battles[battles["type"] == "undercut"].reset_index(drop=True)
    print(f"Seasons {args.seasons}: {summary['races']} races with battles")
    for kind in ("undercut", "overcut"):
        s = summary[kind]
        print(f"  {kind}: {s['successes']}/{s['attempts']} successful ({s['success_rate']:.1%})")

    plots.plot_success_by_gap(battles, REPORTS / "undercut_success_by_gap.png")
    plots.plot_undercut_vs_overcut(battles, REPORTS / "undercut_vs_overcut.png")
    plots.plot_success_by_response(battles, REPORTS / "undercut_success_by_response.png")
    plots.plot_swing_distribution(battles, REPORTS / "undercut_time_gained.png")
    plots.plot_success_by_circuit(battles, REPORTS / "undercut_success_by_circuit.png")

    metrics, oof, importance = models.cross_validate(under)
    plots.plot_calibration(under["success"], oof, REPORTS / "model_calibration.png")
    plots.plot_feature_importance(importance, REPORTS / "model_feature_importance.png")
    print("\nCross-validated by race (undercuts only):")
    for name, m in metrics.items():
        print(f"  {name:<20} ROC AUC {m['roc_auc']:.3f}  Brier {m['brier']:.3f}  accuracy {m['accuracy']:.1%}")

    report = {"seasons": args.seasons, "summary": summary, "cross_validation": metrics}

    if args.holdout:
        hold = find_battles(read_processed([args.holdout]))
        hold.to_csv(REPORTS / f"battles_{args.holdout}.csv", index=False, encoding="utf-8")
        hold_under = hold[hold["type"] == "undercut"]
        report["holdout"] = {"season": args.holdout, "summary": summarise(hold), "models": {}}
        print(f"\nHold-out {args.holdout}: {len(hold_under)} undercuts, "
              f"{hold_under['success'].mean():.1%} successful")
        for name in ("logistic_gap_only", "logistic", "gradient_boosting"):
            model, cols = models.fit_final(under, name)
            m = models.evaluate_holdout(model, cols, hold_under)
            report["holdout"]["models"][name] = m
            auc = "n/a" if m["roc_auc"] is None else f"{m['roc_auc']:.3f}"
            print(f"  {name:<20} ROC AUC {auc}  Brier {m['brier']:.3f}  accuracy {m['accuracy']:.1%}")

    models.save_json(report, REPORTS / "undercut_model_metrics.json")
    print(f"\nCharts and metrics saved to {REPORTS}/")


if __name__ == "__main__":
    main()
