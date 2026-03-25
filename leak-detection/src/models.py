from __future__ import annotations

"""Model training helpers for leak classification baselines."""

from dataclasses import dataclass
from typing import Any, Optional

import numpy as np
from sklearn.base import BaseEstimator
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.linear_model import LogisticRegression
from sklearn.neighbors import NearestCentroid
from sklearn.ensemble import RandomForestClassifier


@dataclass(frozen=True)
class TrainedModel:
    name: str
    model: BaseEstimator
    classes_: np.ndarray


def train_nearest_centroid(X: np.ndarray, y: np.ndarray) -> TrainedModel:
    """Fit a nearest-centroid classifier on raw features."""
    clf = NearestCentroid()
    clf.fit(X, y)
    return TrainedModel(name="nearest_centroid", model=clf, classes_=clf.classes_)


def train_logreg(X: np.ndarray, y: np.ndarray, C: float = 2.0, max_iter: int = 500) -> TrainedModel:
    """Fit a multinomial logistic regression with feature scaling."""
    pipe = Pipeline(
        steps=[
            ("scaler", StandardScaler()),
            ("clf", LogisticRegression(
                C=C,
                max_iter=max_iter,
                multi_class="multinomial",
                solver="lbfgs",
                n_jobs=None,
            )),
        ]
    )
    pipe.fit(X, y)
    # Pipeline doesn't expose classes_ directly until fitted; last step does
    classes_ = pipe.named_steps["clf"].classes_
    return TrainedModel(name="logreg", model=pipe, classes_=classes_)


def train_random_forest(X: np.ndarray, y: np.ndarray, n_estimators: int = 400, max_depth: Optional[int] = None) -> TrainedModel:
    """Fit a random forest classifier with optional depth cap."""
    clf = RandomForestClassifier(
        n_estimators=n_estimators,
        max_depth=max_depth,
        random_state=0,
        n_jobs=-1,
    )
    clf.fit(X, y)
    return TrainedModel(name="random_forest", model=clf, classes_=clf.classes_)