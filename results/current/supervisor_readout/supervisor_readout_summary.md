# Supervisor Readout Summary

## 1. Current System

The current system is a physics-based inverse-modelling research prototype for synthetic water-network leak localisation. It starts from a generated Titahi Bay / Gloaming Hill network, solves a simplified steady-state hydraulic baseline, builds a finite-difference sensitivity matrix `A`, generates synthetic non-negative leak vectors `x`, evaluates residual measurements `y = A @ x + noise`, runs inverse solvers, and reports graph/geographic/Top-k/inspection/ambiguity-aware metrics.

## 2. What Works

- The modelling chain is reproducible from network generation through diagnostics.
- OLS instability is well evidenced: low residual fit can still mean poor localisation.
- Engineering metrics are now broader than exact Top-1 and residual norm.
- NNLS, Ridge, LASSO, TSVD, and constrained variants are represented in the solver stack.
- Sensor-density and sensor-placement outputs label measurement modes and evidence classes.
- Regional-refinement validation keeps direct and refined rows comparable by dataset, model, sample, and measurement mode.

## 3. What Is Still Weak

- The hydraulics are simplified and steady-state.
- There is no transient modelling or full Bayesian inference.
- Sensors, leaks, and demands are synthetic.
- Public GIS geometry is not field-validated utility data.
- Clean generated-placement rows cannot be fairly compared with noisy current-reference rows.
- Diagnostic/oracle placement rows are informative but not deployable evidence.

## 4. What Changed After Recent Improvements

- Final-report docs now separate method, experiment design, results summary, limitations, and result schemas.
- Result schema checks now parse present JSON outputs and validate key current CSV columns.
- README and runbook now point readers to the reproducible workflows and final-report docs.
- CI metadata now runs the existing unittest suite only, avoiding expensive benchmark scripts.
- Supervisor-facing readout tables now live in this folder.

## 5. Recommended Next Experiments

1. Generate noise-consistent measurements for generated sensor placements so placement comparisons remain fair.
2. Extend regional-refinement validation beyond the smoke sample set.
3. Compare constrained solvers on the same dataset/model/measurement-mode rows.
4. Test a small WNTR or EPANET comparison case if time allows.
5. Convert the strongest ambiguity family into a final-report case study.

## 6. Specific Supervisor Questions

- Are graph-distance and within-hop metrics acceptable as primary engineering metrics?
- Should we prioritise EPANET/WNTR comparison or constrained solvers next?
- How much demand uncertainty is realistic for our final experiments?
- Should sensor placement be treated as a main result or an extension?
- Is a simple user interface still worth doing, or should we prioritise validation?
