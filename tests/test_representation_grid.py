from representation_study.arms import Case
from representation_study.estimators import METHODS
from representation_study.grid import run_grid

from tests.public_snapshot import requires_packed_noise_package


def test_completed_case_does_not_touch_probes_or_noise():
    case = Case(195, 195, "PN0399", 0, 0.05, 0)
    completed = frozenset(("E2", case.case_id, 0.0, -1, method) for method in METHODS)
    rows = list(run_grid(None, None, [case], None, truth_candidates=None, candidates=None,
                         candidate_ids=None, matrix=None, raw_matrix=None, equivalence=None,
                         conditions=[(0.0, -1)], experiment="E2", truth_arm="exact_reduced", inversion_arm="exact_reduced",
                         hop=None, distance=None, solver_tolerance_profile="verification", completed=completed))
    assert rows == []


@requires_packed_noise_package()
def test_hydraulic_results_identical_across_worker_count_and_case_order():
    from concurrent.futures import ProcessPoolExecutor

    from representation_study.arms import cases, study_context
    from representation_study.experiments.e2_same_network import evaluate_case, initialize_worker
    from representation_study.noise import NoiseBank

    context, noise = study_context(), NoiseBank()
    selected = [c for c in cases(context) if (c.state, c.location, c.fraction) in
                {(195, "PN0399", 0.05), (114, "PN0466", 0.10)}]
    precision = {c.case_id: {"status": "scorable"} for c in selected}
    tasks = [(c, [(0.0, -1), (0.1, 0), (0.2, 0)], frozenset(), precision) for c in selected]
    serial = [evaluate_case(t, context, noise) for t in tasks]
    with ProcessPoolExecutor(max_workers=2, initializer=initialize_worker) as pool:
        parallel = list(pool.map(evaluate_case, reversed(tasks)))

    def scientific(results):
        return {(r.case_id, r.sigma_mm, r.estimator): {k: v for k, v in r.as_dict().items() if k != "runtime_seconds"}
                for rows, _ in results for r in rows}

    assert len(scientific(serial)) == 12
    assert scientific(serial) == scientific(parallel)
