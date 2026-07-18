"""True staged k=8 to k=10 nonlinear inference for a frozen adaptive policy."""

from __future__ import annotations

import itertools
import time
from dataclasses import dataclass

import numpy as np
import pandas as pd

from research_pipeline.adaptive_shortlist import ADAPTIVE_FEATURES, AdaptiveShortlistPolicy, adaptive_feature_frame
from research_pipeline.nonlinear_refinement import NonlinearCandidateFit, NonlinearRefinementResult
from research_pipeline.stacked_reranker import candidate_feature_rows


@dataclass
class StagedCaseResult:
    selected_candidate: pd.Series
    probability_two_leaks: float
    expansion_probability: float
    uncertainty_state: str
    operating_k: int
    candidate_fits: int
    runtime_s: float
    candidate_features: pd.DataFrame


def ranked_shortlist(ridge: np.ndarray, eligible_indices: list[int], k: int) -> tuple[int, ...]:
    eligible = np.asarray(sorted(set(map(int, eligible_indices))), dtype=int)
    order = np.argsort(-np.abs(np.asarray(ridge, dtype=float)[eligible]), kind="stable")
    return tuple(map(int, eligible[order[: min(k, len(eligible))]]))


def incremental_candidate_sets(
    base_shortlist: tuple[int, ...],
    expanded_shortlist: tuple[int, ...],
    *,
    max_leak_count: int = 2,
) -> list[tuple[int, ...]]:
    """Return expanded candidates not already fitted at the base shortlist."""
    if not set(base_shortlist).issubset(expanded_shortlist):
        raise ValueError("base_shortlist must be a subset of expanded_shortlist")
    base = {
        nodes
        for count in range(1, max_leak_count + 1)
        for nodes in itertools.combinations(base_shortlist, count)
    }
    return [
        nodes
        for count in range(1, max_leak_count + 1)
        for nodes in itertools.combinations(expanded_shortlist, count)
        if nodes not in base
    ]


def _combine_results(
    base: NonlinearRefinementResult,
    additional: NonlinearRefinementResult,
    source: np.ndarray,
) -> NonlinearRefinementResult:
    fits: tuple[NonlinearCandidateFit, ...] = (*base.candidate_fits, *additional.candidate_fits)
    viable = [fit for fit in fits if fit.converged]
    best = min(
        viable,
        key=lambda fit: (
            fit.selection_score,
            fit.residual_norm,
            -sum(abs(float(source[node])) for node in fit.nodes),
            fit.nodes,
        ),
    )
    prediction = np.zeros_like(base.prediction)
    prediction[list(best.nodes)] = np.asarray(best.rates, dtype=float)
    return NonlinearRefinementResult(
        prediction=prediction,
        shortlisted_nodes=additional.shortlisted_nodes,
        best_fit=best,
        candidate_fits=fits,
    )


def run_staged_case(
    *,
    policy: AdaptiveShortlistPolicy,
    refiner,
    case_id: str,
    seed: int,
    trial: int,
    noise_level: float,
    true_indices: tuple[int, ...],
    observed: np.ndarray,
    sigma: np.ndarray,
    ridge: np.ndarray,
    sensitivity: np.ndarray,
    eligible_indices: list[int],
    network,
    leak_bounds: tuple[float, float],
    max_leak_count: int = 2,
    complexity_penalty: float = 1.0,
    ridge_prior_strength: float = 0.5,
) -> StagedCaseResult:
    """Fit k=8 first and evaluate only new k=10 hypotheses when uncertainty requires it."""
    start = time.perf_counter()
    base_result = refiner.refine(
        observed,
        ridge,
        eligible_indices,
        k=policy.base_k,
        leak_count=None,
        max_leak_count=max_leak_count,
        complexity_penalty=complexity_penalty,
        ridge_prior_strength=ridge_prior_strength,
        sensitivity_A=sensitivity,
        sensor_sigma=sigma,
    )
    feature_arguments = {
        "case_id": case_id,
        "seed": seed,
        "trial": trial,
        "noise_level": noise_level,
        "true_indices": true_indices,
        "A": sensitivity,
        "observed": observed,
        "sigma": sigma,
        "ridge": ridge,
        "network": network,
        "leak_bounds": leak_bounds,
        "ridge_candidate_indices": eligible_indices,
    }
    base_features = pd.DataFrame(
        candidate_feature_rows(nonlinear_result=base_result, **feature_arguments)
    )
    expansion_features = adaptive_feature_frame(base_features, k=policy.base_k)
    expansion_probability = float(
        policy.expansion_model.predict_proba(expansion_features.loc[:, ADAPTIVE_FEATURES])[:, 1][0]
    )
    expand = expansion_probability >= policy.expansion_threshold
    requires_review = expansion_probability >= policy.review_threshold

    if expand:
        base_shortlist = ranked_shortlist(ridge, eligible_indices, policy.base_k)
        expanded_shortlist = ranked_shortlist(ridge, eligible_indices, policy.expanded_k)
        additions = incremental_candidate_sets(
            base_shortlist,
            expanded_shortlist,
            max_leak_count=max_leak_count,
        )
        additional_result = refiner.refine_candidate_sets(
            observed,
            ridge,
            shortlist=expanded_shortlist,
            candidate_sets=additions,
            complexity_penalty=complexity_penalty,
            ridge_prior_strength=ridge_prior_strength,
            sensitivity_A=sensitivity,
            sensor_sigma=sigma,
        )
        final_result = _combine_results(base_result, additional_result, ridge)
        final_features = pd.DataFrame(
            candidate_feature_rows(nonlinear_result=final_result, **feature_arguments)
        )
        selected, probability_two = policy.expanded_model.select(final_features)
        operating_k = policy.expanded_k
    else:
        final_features = base_features
        selected, probability_two = policy.base_model.select(final_features)
        operating_k = policy.base_k

    runtime = time.perf_counter() - start
    state = "highly_uncertain" if requires_review else ("uncertain" if expand else "confident")
    return StagedCaseResult(
        selected_candidate=selected,
        probability_two_leaks=probability_two,
        expansion_probability=expansion_probability,
        uncertainty_state=state,
        operating_k=operating_k,
        candidate_fits=len(final_features),
        runtime_s=runtime,
        candidate_features=final_features,
    )
