"""Predict undercut success from what is known before the first stop.

All scores come from cross-validation grouped by race, so a model is never
tested on battles from a race it was trained on.
"""

import json
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.dummy import DummyClassifier
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.impute import SimpleImputer
from sklearn.inspection import permutation_importance
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    accuracy_score, average_precision_score, brier_score_loss, roc_auc_score,
)
from sklearn.model_selection import GroupKFold
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from src.features import model_matrix

SEED = 42


def _logistic():
    return make_pipeline(
        SimpleImputer(strategy="median"), StandardScaler(),
        LogisticRegression(max_iter=1000),
    )


def make_models() -> dict:
    """Candidate models, simplest first."""
    return {
        "base_rate": DummyClassifier(strategy="prior"),
        "logistic_gap_only": _logistic(),
        "logistic": _logistic(),
        "gradient_boosting": HistGradientBoostingClassifier(
            max_depth=3, learning_rate=0.05, max_iter=150,
            min_samples_leaf=10, random_state=SEED,
        ),
    }


def _columns(name: str, X: pd.DataFrame) -> list[str]:
    return ["gap_before_s"] if name == "logistic_gap_only" else list(X.columns)


def score(y, proba) -> dict:
    """Metrics for one set of predicted probabilities."""
    y = np.asarray(y)
    both = len(np.unique(y)) > 1
    return {
        "n": int(len(y)),
        "success_rate": float(y.mean()),
        "roc_auc": float(roc_auc_score(y, proba)) if both else None,
        "pr_auc": float(average_precision_score(y, proba)) if both else None,
        "brier": float(brier_score_loss(y, proba)),
        "accuracy": float(accuracy_score(y, proba >= 0.5)),
    }


def cross_validate(battles: pd.DataFrame, n_splits: int = 5):
    """Out-of-fold predictions and metrics for every candidate model.

    Returns (metrics, oof, importance): metrics per model, a DataFrame of
    out-of-fold probabilities, and permutation importance (drop in ROC AUC on
    held-out folds) for the logistic and gradient-boosting models.
    """
    X, y, groups = model_matrix(battles)
    folds = list(GroupKFold(n_splits=min(n_splits, groups.nunique())).split(X, y, groups))
    oof = pd.DataFrame(index=battles.index)
    importance = {}

    for name, model in make_models().items():
        cols = _columns(name, X)
        proba = np.zeros(len(y))
        imps = []
        for train, test in folds:
            model.fit(X.iloc[train][cols], y.iloc[train])
            proba[test] = model.predict_proba(X.iloc[test][cols])[:, 1]
            if name in ("logistic", "gradient_boosting") and y.iloc[test].nunique() > 1:
                result = permutation_importance(
                    model, X.iloc[test][cols], y.iloc[test],
                    scoring="roc_auc", n_repeats=20, random_state=SEED,
                )
                imps.append(result.importances_mean)
        oof[name] = proba
        if imps:
            importance[name] = pd.Series(np.mean(imps, axis=0), index=cols)

    metrics = {name: score(y, oof[name]) for name in oof.columns}
    # A constant prediction cannot rank battles, so its ROC AUC is 0.5 by
    # definition (fold-to-fold differences in the prior would otherwise leak in).
    metrics["base_rate"]["roc_auc"] = 0.5
    metrics["base_rate"]["pr_auc"] = float(y.mean())
    metrics["base_rate"]["accuracy"] = float(max(y.mean(), 1 - y.mean()))
    return metrics, oof, pd.DataFrame(importance)


def fit_final(battles: pd.DataFrame, name: str):
    """Fit one model on all battles. Returns (model, feature columns)."""
    X, y, _ = model_matrix(battles)
    cols = _columns(name, X)
    model = make_models()[name].fit(X[cols], y)
    return model, cols


def evaluate_holdout(model, cols: list[str], battles: pd.DataFrame) -> dict:
    """Score a fitted model on battles it has never seen (e.g. a later season)."""
    X, y, _ = model_matrix(battles, columns=cols)
    return score(y, model.predict_proba(X[cols])[:, 1])


def save_json(obj: dict, path) -> None:
    Path(path).write_text(json.dumps(obj, indent=2), encoding="utf-8")
