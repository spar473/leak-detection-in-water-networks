#!/usr/bin/env python3
"""Print the command map for reproducing the current research baseline.

This script is intentionally dry-run by default. The current baseline lives in
`data/current/` and `results/current/`, so blindly executing every command can
overwrite research artifacts. Use the printed commands as the dependency order
for a deliberate refresh into new named output folders.
"""

from __future__ import annotations

import argparse
import subprocess
from dataclasses import dataclass
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


@dataclass(frozen=True)
class Step:
    name: str
    purpose: str
    command: str
    writes_current_baseline: bool = False


STEPS: tuple[Step, ...] = (
    Step(
        name="install-dependencies",
        purpose="Install the flexible project dependency set.",
        command="python -m pip install -r requirements.txt",
    ),
    Step(
        name="generate-network",
        purpose="Generate the canonical 45-node, 12-sensor map-backed network.",
        command=(
            "python scripts/generate_realistic_map_network.py "
            "--target-nodes 45 "
            "--sensor-count 12 "
            "--seed 20260606 "
            "--population 270 "
            "--output-dir data/current/titahi_bay_gloaming_hill_n45_sensors12 "
            "--make-html"
        ),
        writes_current_baseline=True,
    ),
    Step(
        name="generate-scenario",
        purpose="Generate the canonical residual 2-leak scenario for that network.",
        command=(
            "python data/real_life_like/generate_scenario_from_real.py "
            "--real-folder data/current/titahi_bay_gloaming_hill_n45_sensors12 "
            "--out-dir data/current/titahi_bay_gloaming_hill_n45_sensors12/scenario_2leaks "
            "--train-samples 150 "
            "--test-samples 25 "
            "--leak-count 2 "
            "--noise-scale 0.001 "
            "--sensor-placement network "
            "--leak-source candidates "
            "--exclude-source "
            "--measurement-type residual "
            "--epsilon 1e-5 "
            "--seed 20260606"
        ),
        writes_current_baseline=True,
    ),
    Step(
        name="run-full-experiment",
        purpose="Run the full physics-based experiment pipeline for n45_sensors12.",
        command=(
            "python scripts/run_full_experiment.py "
            "--network data/current/titahi_bay_gloaming_hill_n45_sensors12/network.json "
            "--n_trials 10 "
            "--sensor_counts 12 "
            "--noise_levels 0.0 0.01 "
            "--leak_counts 1 2 "
            "--seed 42 "
            "--results_dir results/current/titahi_bay_gloaming_hill_n45_sensors12/full_experiment/tables "
            "--figures_dir results/current/titahi_bay_gloaming_hill_n45_sensors12/full_experiment/figures "
            "--html_dir results/current/titahi_bay_gloaming_hill_n45_sensors12/full_experiment/html "
            "--cache_dir results/current/titahi_bay_gloaming_hill_n45_sensors12/full_experiment/cache"
        ),
        writes_current_baseline=True,
    ),
    Step(
        name="run-research-analysis",
        purpose="Run the scenario-file analysis suite for n45_sensors12.",
        command=(
            "python scripts/run_research_analysis_suite.py "
            "--network data/current/titahi_bay_gloaming_hill_n45_sensors12/network.json "
            "--scenario-dir data/current/titahi_bay_gloaming_hill_n45_sensors12/scenario_2leaks "
            "--output-dir results/current/titahi_bay_gloaming_hill_n45_sensors12/research_analysis "
            "--seed 42"
        ),
        writes_current_baseline=True,
    ),
    Step(
        name="evaluate-generated-scenario",
        purpose="Run the generated-scenario evaluator for n45_sensors12.",
        command=(
            "python scripts/evaluate_generated_scenarios.py "
            "--network data/current/titahi_bay_gloaming_hill_n45_sensors12/network.json "
            "--scenario-dir data/current/titahi_bay_gloaming_hill_n45_sensors12/scenario_2leaks "
            "--output-dir results/current/titahi_bay_gloaming_hill_n45_sensors12/model_run "
            "--seed 20260521"
        ),
        writes_current_baseline=True,
    ),
    Step(
        name="run-inverse-diagnostics",
        purpose="Run inverse diagnostics across the three current baseline datasets.",
        command=(
            "python scripts/run_inverse_diagnostics.py "
            "--data-root data/current "
            "--results-root results/current "
            "--datasets titahi_bay_gloaming_hill_n45_sensors8,"
            "titahi_bay_gloaming_hill_n45_sensors12,"
            "titahi_bay_gloaming_hill_n60_sensors12 "
            "--seed 42 "
            "--make-plots"
        ),
        writes_current_baseline=True,
    ),
    Step(
        name="run-sensitivity-stability",
        purpose="Validate finite-difference sensitivity stability across epsilon values.",
        command=(
            "python scripts/diagnostics/analyze_sensitivity_epsilon_stability.py "
            "--datasets "
            "data/current/titahi_bay_gloaming_hill_n45_sensors12 "
            "data/current/titahi_bay_gloaming_hill_n60_sensors12 "
            "--output-dir results/current/sensitivity_epsilon_stability"
        ),
        writes_current_baseline=True,
    ),
    Step(
        name="run-robustness",
        purpose="Run measurement-noise and demand-perturbation robustness checks.",
        command=(
            "python scripts/run_robustness_experiment.py "
            "--network data/current/titahi_bay_gloaming_hill_n45_sensors12/network.json "
            "--scenario-dir data/current/titahi_bay_gloaming_hill_n45_sensors12/scenario_2leaks "
            "--output-dir results/current/robustness/n45_sensors12 "
            "--seed 42"
        ),
        writes_current_baseline=True,
    ),
    Step(
        name="run-regional-refinement-validation",
        purpose="Validate before/after regional refinement behaviour on the n60 stress case.",
        command=(
            "python scripts/validate_regional_refinement.py "
            "--network data/current/titahi_bay_gloaming_hill_n60_sensors12/network.json "
            "--scenario-dir data/current/titahi_bay_gloaming_hill_n60_sensors12/scenario_2leaks "
            "--output-dir results/current/regional_refinement_validation/n60_sensors12_smoke_max5 "
            "--max-samples 5 "
            "--seed 42 "
            "--make-plots "
            "--overwrite"
        ),
        writes_current_baseline=True,
    ),
    Step(
        name="run-sensor-density-grid",
        purpose="Run the full cross-network sensor-density scenario grid.",
        command=(
            "python scripts/benchmarks/run_sensor_density_full_scenario_grid.py "
            "--version sensor_density_full_scenario_grid_v1 "
            "--seed 20260606"
        ),
        writes_current_baseline=True,
    ),
    Step(
        name="create-engineering-visual-summary",
        purpose="Create the three-baseline engineering metric visual summary.",
        command=(
            "python scripts/visual_reports/create_engineering_metric_visual_summary.py "
            "--results-root results/current "
            "--output-dir results/current/engineering_metric_visual_summary"
        ),
        writes_current_baseline=True,
    ),
    Step(
        name="create-grid-visual-summary",
        purpose="Create the sensor-density scenario-grid visual summary.",
        command=(
            "python scripts/benchmarks/create_sensor_density_full_scenario_grid_visuals.py "
            "--results-root results/current/sensor_density_full_scenario_grid_v1 "
            "--output-dir results/current/sensor_density_full_scenario_grid_v1_visual_summary"
        ),
        writes_current_baseline=True,
    ),
    Step(
        name="create-grid-engineering-visual-summary",
        purpose="Create engineering-metric visuals for the sensor-density grid.",
        command=(
            "python scripts/visual_reports/create_sensor_density_engineering_metric_visuals.py "
            "--results-root results/current/sensor_density_full_scenario_grid_v1 "
            "--output-dir results/current/sensor_density_full_scenario_grid_v1_engineering_metric_visual_summary"
        ),
        writes_current_baseline=True,
    ),
    Step(
        name="create-inverse-diagnostics-presentation-plots",
        purpose="Create presentation-oriented inverse diagnostics plots.",
        command="python scripts/create_inverse_diagnostics_presentation_plots.py",
        writes_current_baseline=True,
    ),
    Step(
        name="run-tests",
        purpose="Run unit and smoke tests after refreshing code or results.",
        command='python -m unittest discover -s tests -p "test_*.py"',
    ),
)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--names",
        action="store_true",
        help="Print only step names in dependency order.",
    )
    parser.add_argument(
        "--shell",
        action="store_true",
        help="Print only shell commands, one per line.",
    )
    parser.add_argument(
        "--run-step",
        choices=[step.name for step in STEPS],
        help=(
            "Run exactly one step. Refuses baseline-writing steps unless "
            "--allow-current-overwrite is also provided."
        ),
    )
    parser.add_argument(
        "--allow-current-overwrite",
        action="store_true",
        help="Allow --run-step for commands that write under data/current or results/current.",
    )
    return parser.parse_args()


def print_steps(*, names_only: bool = False, shell_only: bool = False) -> None:
    for index, step in enumerate(STEPS, start=1):
        if names_only:
            print(step.name)
            continue
        if shell_only:
            print(step.command)
            continue

        warning = " [writes current baseline]" if step.writes_current_baseline else ""
        print(f"{index}. {step.name}{warning}")
        print(f"   Purpose: {step.purpose}")
        print(f"   Command: {step.command}")


def run_step(step_name: str, *, allow_current_overwrite: bool) -> int:
    selected = next(step for step in STEPS if step.name == step_name)
    if selected.writes_current_baseline and not allow_current_overwrite:
        raise SystemExit(
            f"Refusing to run '{selected.name}' because it writes to current baseline paths. "
            "Rerun with --allow-current-overwrite only after confirming the output paths."
        )

    print(selected.command)
    completed = subprocess.run(selected.command, cwd=ROOT, shell=True, check=False)
    return completed.returncode


def main() -> int:
    args = parse_args()
    if args.run_step:
        return run_step(args.run_step, allow_current_overwrite=args.allow_current_overwrite)

    print_steps(names_only=args.names, shell_only=args.shell)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
