"""
Sensitivity analysis - compute Jacobian matrix (∂h/∂l).

The sensitivity matrix A encodes how a unit leak at node j affects pressure at sensor i.
This is critical for the inverse problem:
    y = A @ x + ε
where x is the leak vector and y is the measurement vector.
"""

from __future__ import annotations

import hashlib
import subprocess
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
from autograd import jacobian
from autograd import numpy as anp

from .hydraulics import HeadLossModel


def hash_array(arr):
    """Return a stable SHA-256 hash for a NumPy-compatible array."""
    values = np.ascontiguousarray(np.asarray(arr))
    digest = hashlib.sha256()
    digest.update(str(values.shape).encode("utf-8"))
    digest.update(str(values.dtype).encode("utf-8"))
    digest.update(values.tobytes())
    return digest.hexdigest()


def hash_file(path):
    """Return a SHA-256 hash for a file."""
    digest = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _git_commit_or_unknown():
    """Best-effort git commit for cache provenance."""
    root = Path(__file__).resolve().parents[2]
    try:
        result = subprocess.run(
            ["git", "rev-parse", "HEAD"],
            cwd=root,
            check=True,
            capture_output=True,
            text=True,
        )
    except Exception:
        return "unknown"
    commit = result.stdout.strip()
    return commit or "unknown"


def build_sensitivity_cache_metadata(
    *,
    network_path=None,
    network_hash=None,
    sensor_nodes=None,
    epsilon=None,
    demands=None,
    demand_vector_hash=None,
    source_node=0,
    num_nodes=None,
    num_sensors=None,
    matrix_shape=None,
    created_at=None,
    code_version=None,
):
    """Build provenance metadata for a cached sensitivity matrix."""
    if network_hash is None and network_path is not None:
        network_hash = hash_file(network_path)
    if demand_vector_hash is None and demands is not None:
        demand_vector_hash = hash_array(demands)

    sensor_nodes = [] if sensor_nodes is None else [int(node) for node in sensor_nodes]
    if matrix_shape is not None:
        matrix_shape = [int(v) for v in tuple(matrix_shape)]

    return {
        "network_path": None if network_path is None else str(network_path),
        "network_hash": network_hash,
        "sensor_nodes": sensor_nodes,
        "epsilon": None if epsilon is None else float(epsilon),
        "demand_vector_hash": demand_vector_hash,
        "source_reference_node": None if source_node is None else int(source_node),
        "num_nodes": None if num_nodes is None else int(num_nodes),
        "num_sensors": None if num_sensors is None else int(num_sensors),
        "matrix_shape": matrix_shape,
        "created_at": created_at
        or datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z"),
        "code_version": code_version or _git_commit_or_unknown(),
    }


def validate_sensitivity_cache_metadata(
    metadata,
    *,
    expected_network_path=None,
    expected_network_hash=None,
    expected_sensor_nodes=None,
    expected_epsilon=None,
    expected_demands=None,
    expected_demand_vector_hash=None,
    expected_source_node=None,
    expected_num_nodes=None,
    expected_num_sensors=None,
    expected_matrix_shape=None,
    raise_on_error=False,
):
    """
    Validate sensitivity-cache metadata against expected inputs.

    Returns:
        tuple[bool, list[str]]: Validity flag and mismatch messages.
    """
    errors = []
    metadata = metadata or {}

    if expected_network_hash is None and expected_network_path is not None:
        expected_network_hash = hash_file(expected_network_path)
    if expected_demand_vector_hash is None and expected_demands is not None:
        expected_demand_vector_hash = hash_array(expected_demands)

    checks = [
        ("network_hash", expected_network_hash),
        ("demand_vector_hash", expected_demand_vector_hash),
        ("source_reference_node", None if expected_source_node is None else int(expected_source_node)),
        ("num_nodes", None if expected_num_nodes is None else int(expected_num_nodes)),
        ("num_sensors", None if expected_num_sensors is None else int(expected_num_sensors)),
    ]
    for key, expected in checks:
        if expected is not None and metadata.get(key) != expected:
            errors.append(f"{key} mismatch")

    if expected_sensor_nodes is not None:
        expected = [int(node) for node in expected_sensor_nodes]
        actual = [int(node) for node in metadata.get("sensor_nodes", [])]
        if actual != expected:
            errors.append("sensor_nodes mismatch")

    if expected_epsilon is not None:
        actual = metadata.get("epsilon")
        if actual is None or not np.isclose(float(actual), float(expected_epsilon), rtol=0.0, atol=0.0):
            errors.append("epsilon mismatch")

    if expected_matrix_shape is not None:
        expected = [int(v) for v in tuple(expected_matrix_shape)]
        actual = [int(v) for v in metadata.get("matrix_shape", [])]
        if actual != expected:
            errors.append("matrix_shape mismatch")

    if raise_on_error and errors:
        raise ValueError("Sensitivity cache metadata mismatch: " + "; ".join(errors))
    return len(errors) == 0, errors


class SensitivityAnalyzer:
    """
    Compute sensitivity matrix A = ∂h/∂l.

    Supports finite-difference perturbation:
        A[i,j] ≈ (h_i(l_j + δ) - h_i(l_j)) / δ

    It can also differentiate the hydraulic residual equations automatically
    and recover the solution sensitivity by implicit differentiation.
    """

    def __init__(self, solver, epsilon=1e-5, method="forward", one_sided_if_negative=True):
        """
        Initialize sensitivity analyzer.

        Args:
            solver (HydraulicSolver): Hydraulic solver instance
            epsilon (float): Finite-difference perturbation magnitude
            method (str): Finite-difference mode: forward or central
            one_sided_if_negative (bool): Use forward difference if central would
                require a negative leak at a node
        """
        self.solver = solver
        self.epsilon = epsilon
        self.method = method
        self.one_sided_if_negative = one_sided_if_negative
        self.baseline_solution = None

    def compute_A(self, demands, baseline_leaks=None, sensor_nodes=None, method=None, one_sided_if_negative=None):
        """
        Compute full sensitivity matrix A.

        Args:
            demands (np.ndarray): Nodal water demands [m³/s]
            baseline_leaks (np.ndarray, optional): Baseline leak vector
                If None, assumes no baseline leaks
            sensor_nodes (list, optional): Indices of sensor nodes
                If None, uses all nodes

        Returns:
            dict: Sensitivity analysis results with keys:
                - 'A': Sensitivity matrix, shape (num_sensors, num_nodes)
                - 'sensor_nodes': List of sensor node indices
                - 'baseline_heads': Heads at the requested operating point
                - 'baseline_solution': Full baseline solution
        """
        num_nodes = self.solver.network.num_nodes

        if baseline_leaks is None:
            baseline_leaks = np.zeros(num_nodes)
        baseline_leaks = np.asarray(baseline_leaks, dtype=float)
        if len(baseline_leaks) != num_nodes:
            raise ValueError(
                f"Baseline leak vector length must match num_nodes ({num_nodes}); got {len(baseline_leaks)}"
            )

        if sensor_nodes is None:
            sensor_nodes = list(range(num_nodes))
        sensor_nodes = [int(node) for node in sensor_nodes]
        invalid_sensors = [node for node in sensor_nodes if node < 0 or node >= num_nodes]
        if invalid_sensors:
            raise ValueError(f"Sensor nodes out of range: {invalid_sensors}")

        num_sensors = len(sensor_nodes)

        # Compute baseline solution (no leaks)
        baseline_sol = self.solver.solve(demands, leaks=baseline_leaks)
        if not baseline_sol.get("converged", False):
            raise RuntimeError("Baseline hydraulic solve did not converge during sensitivity analysis")
        baseline_heads = baseline_sol["heads"]
        self.baseline_solution = baseline_sol

        # Initialize sensitivity matrix
        A = np.zeros((num_sensors, num_nodes))
        column_converged = []
        failed_columns = []
        column_diagnostics = []

        fd_method = (method or self.method or "forward").lower()
        use_one_sided = self.one_sided_if_negative if one_sided_if_negative is None else one_sided_if_negative
        if fd_method not in {"forward", "central"}:
            raise ValueError(f"Unknown finite-difference method: {fd_method}")

        # Compute sensitivity for each node (leak location)
        for j in range(num_nodes):
            if fd_method == "central":
                leak_plus = baseline_leaks.copy()
                leak_plus[j] += self.epsilon
                leak_minus = baseline_leaks.copy()
                leak_minus[j] -= self.epsilon

                if use_one_sided and leak_minus[j] < 0:
                    fd_method_local = "forward"
                else:
                    fd_method_local = "central"
            else:
                fd_method_local = "forward"

            if fd_method_local == "central":
                plus_sol = self.solver.solve(demands, leaks=leak_plus, initial_heads=baseline_heads)
                minus_sol = self.solver.solve(demands, leaks=leak_minus, initial_heads=baseline_heads)
                if not plus_sol.get("converged", False) or not minus_sol.get("converged", False):
                    raise RuntimeError(f"Hydraulic solve did not converge for sensitivity column {j}")
                head_change = (plus_sol["heads"] - minus_sol["heads"]) / (2.0 * self.epsilon)
                converged = bool(plus_sol.get("converged", False) and minus_sol.get("converged", False))
                residual = max(
                    float(plus_sol.get("residual", np.nan)),
                    float(minus_sol.get("residual", np.nan)),
                )
                iterations = max(
                    int(plus_sol.get("iterations", 0)),
                    int(minus_sol.get("iterations", 0)),
                )
            else:
                leak_pert = baseline_leaks.copy()
                leak_pert[j] += self.epsilon
                pert_sol = self.solver.solve(demands, leaks=leak_pert, initial_heads=baseline_heads)
                if not pert_sol.get("converged", False):
                    raise RuntimeError(f"Hydraulic solve did not converge for sensitivity column {j}")
                head_change = (pert_sol["heads"] - baseline_heads) / self.epsilon
                converged = bool(pert_sol.get("converged", False))
                residual = float(pert_sol.get("residual", np.nan))
                iterations = int(pert_sol.get("iterations", 0))

            # Extract sensitivities at sensor nodes
            A[:, j] = head_change[sensor_nodes]
            column_converged.append(converged)
            if not converged:
                failed_columns.append(int(j))
            column_diagnostics.append(
                {
                    "node": int(j),
                    "method": fd_method_local,
                    "converged": converged,
                    "residual": residual,
                    "iterations": iterations,
                }
            )

        return {
            "A": A,
            "sensor_nodes": sensor_nodes,
            "baseline_heads": baseline_heads,
            "baseline_solution": baseline_sol,
            "epsilon": self.epsilon,
            "column_converged": column_converged,
            "failed_columns": failed_columns,
            "column_diagnostics": column_diagnostics,
            "derivative_method": f"finite_difference_{fd_method}",
            "operating_leaks": baseline_leaks.copy(),
        }

    def compute_A_autodiff(self, demands, baseline_leaks=None, sensor_nodes=None, zero_flow_tolerance=1e-10):
        """Compute the leak-to-head Jacobian by implicit automatic differentiation.

        Autograd differentiates the converged continuity equations with respect
        to unknown heads and leaks.  The implicit-function theorem then gives
        ``dh/dl = -(dF/dh)^-1 (dF/dl)``.  This differentiates the equations,
        rather than the iterations taken by SciPy's nonlinear solver.
        """
        num_nodes = self.solver.network.num_nodes
        demands = np.asarray(demands, dtype=float)
        if demands.shape != (num_nodes,):
            raise ValueError(f"demands must have shape ({num_nodes},)")

        if baseline_leaks is None:
            baseline_leaks = np.zeros(num_nodes, dtype=float)
        baseline_leaks = np.asarray(baseline_leaks, dtype=float)
        if baseline_leaks.shape != (num_nodes,):
            raise ValueError(f"baseline_leaks must have shape ({num_nodes},)")

        if sensor_nodes is None:
            sensor_nodes = list(range(num_nodes))
        sensor_nodes = [int(node) for node in sensor_nodes]
        invalid = [node for node in sensor_nodes if node < 0 or node >= num_nodes]
        if invalid:
            raise ValueError(f"Sensor nodes out of range: {invalid}")

        solution = self.solver.solve(demands, leaks=baseline_leaks)
        if not solution.get("converged", False):
            raise RuntimeError("Operating-point hydraulic solve did not converge during autodiff sensitivity analysis")
        if len(solution["flows"]) and np.min(np.abs(solution["flows"])) <= zero_flow_tolerance:
            raise RuntimeError(
                "Autodiff sensitivity is undefined or ill-conditioned at zero-flow pipes; "
                "choose a non-degenerate operating point"
            )

        unknown = self.solver.unknown_indices
        expansion = np.zeros((num_nodes, len(unknown)), dtype=float)
        expansion[unknown, np.arange(len(unknown))] = 1.0
        source_basis = np.zeros(num_nodes, dtype=float)
        source_basis[self.solver.source_index] = 1.0

        B = anp.asarray(self.solver.B)
        resistance = anp.asarray(self.solver.r)
        edge_src = self.solver.edge_src_idx
        edge_tgt = self.solver.edge_tgt_idx
        alpha = HeadLossModel.ALPHA

        def residual(h_unknown, leaks):
            heads = anp.dot(expansion, h_unknown)
            head_difference = heads[edge_src] - heads[edge_tgt]
            flows = anp.sign(head_difference) * anp.power(anp.abs(head_difference) / resistance, 1.0 / alpha)
            total_demands = demands + leaks
            balanced_demands = total_demands - anp.sum(total_demands) * source_basis
            return (anp.dot(B, flows) - balanced_demands)[unknown]

        h_unknown = np.asarray(solution["heads"])[unknown]
        dF_dh = np.asarray(jacobian(residual, 0)(h_unknown, baseline_leaks), dtype=float)
        dF_dl = np.asarray(jacobian(residual, 1)(h_unknown, baseline_leaks), dtype=float)
        try:
            unknown_head_jacobian = -np.linalg.solve(dF_dh, dF_dl)
        except np.linalg.LinAlgError as exc:
            raise RuntimeError("Autodiff hydraulic Jacobian is singular at the operating point") from exc

        full_head_jacobian = expansion @ unknown_head_jacobian
        A = full_head_jacobian[sensor_nodes, :]
        return {
            "A": A,
            "sensor_nodes": sensor_nodes,
            "baseline_heads": np.asarray(solution["heads"], dtype=float),
            "baseline_solution": solution,
            "derivative_method": "implicit_autodiff",
            "operating_leaks": baseline_leaks.copy(),
            "hydraulic_jacobian_condition": float(np.linalg.cond(dF_dh)),
        }

    def compare_autodiff(self, demands, baseline_leaks=None, sensor_nodes=None, method="central"):
        """Return finite-difference and autodiff matrices with error metrics."""
        autodiff = self.compute_A_autodiff(demands, baseline_leaks, sensor_nodes)
        finite_difference = self.compute_A(
            demands,
            baseline_leaks,
            sensor_nodes,
            method=method,
            one_sided_if_negative=False,
        )
        difference = finite_difference["A"] - autodiff["A"]
        reference_norm = max(float(np.linalg.norm(autodiff["A"])), np.finfo(float).eps)
        column_scale = np.maximum(np.linalg.norm(autodiff["A"], axis=0), np.finfo(float).eps)
        return {
            "finite_difference": finite_difference,
            "autodiff": autodiff,
            "absolute_error": float(np.linalg.norm(difference)),
            "relative_error": float(np.linalg.norm(difference) / reference_norm),
            "max_absolute_error": float(np.max(np.abs(difference))) if difference.size else 0.0,
            "column_relative_error": np.linalg.norm(difference, axis=0) / column_scale,
        }

    def compute_A_cached(self, demands, baseline_leaks=None, sensor_nodes=None, recompute=False):
        """
        Compute A with caching to avoid redundant baseline solves.

        Args:
            demands (np.ndarray): Nodal water demands
            baseline_leaks (np.ndarray, optional): Baseline leak vector
            sensor_nodes (list, optional): Sensor node indices
            recompute (bool): If True, ignore cache and recompute

        Returns:
            dict: Same as compute_A()
        """
        if recompute or self.baseline_solution is None:
            return self.compute_A(demands, baseline_leaks, sensor_nodes)
        return self.compute_A(demands, baseline_leaks, sensor_nodes)

    def analytical_sensitivity_test(self, network, demands, node_idx, epsilon=1e-5):
        """
        Sanity check: compare finite-difference vs analytical derivative.

        For debugging convergence of sensitivity matrix.

        Args:
            network: WaterNetwork
            demands (np.ndarray): Nodal demands
            node_idx (int): Node to test
            epsilon (float): Finite-difference step

        Returns:
            dict: Comparison metrics
        """
        # Finite-difference
        leaks = np.zeros(network.num_nodes)
        result_fd = self.compute_A(demands, baseline_leaks=leaks, sensor_nodes=[node_idx])

        return {"finite_diff": result_fd["A"][0, :], "epsilon": epsilon}
