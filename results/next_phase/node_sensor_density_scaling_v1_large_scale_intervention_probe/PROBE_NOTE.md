# Large-scale tier intervention probe (n400, seed 20260801)

**Status: diagnostic only, NOT part of the frozen `node_sensor_density_scaling_v1`
protocol.** Reuses the pilot's already-generated `n400/seed20260801` network
read-only (`results/next_phase/node_sensor_density_scaling_v1_pilot/`). Written
only to this directory; no protocol output boundary was touched.

## Why

The pilot found the large-scale tier's `flow_derived` intervention — which
fully rescues the densification grid (1,100/1,100) — converges on 0/11 cases
at n400. This probe asks whether a redesigned contract could make the tier
viable before spending compute on the deferred 528-attempt tier.

## Candidates tried, in order

All start from `flow_derived` initial heads (zero_start's n400 failures are
constant-`nfev=811` genuine fixed-point stagnations, not budget-limited, so
they were not re-probed).

1. **`higher_maxfev`** — same `hybr` backend, 5x budget (20,000 vs 4,000).
2. **`continuation_homotopy`** — 10-step ramp of the full balanced demand+leak
   vector from t=0.1 to t=1.0, warm-started step-to-step.
3. **`krylov_backend`** — `scipy.optimize.root(method="krylov")` instead of
   `hybr`, in case `hybr`'s dense-Jacobian approach conditions poorly at this
   size.
4. **`two_stage_ladder`** — `higher_maxfev` first (cheap); escalate to
   `krylov`, warm-started from stage 1's near-solution, only on failure.
5. **`three_stage_polish`** — as above, plus a third stage: a tight-tolerance
   (`tol=1e-13`) `hybr` polish from stage 2's heads, only on failure.

Convergence (`primary_converged`) is judged by the protocol's identical
5-condition definition (backend self-report + finite state + continuity/
energy/balance residual tolerances), for direct comparability with the
frozen contract's 0/11 result. A second, explicitly separate criterion,
**`residual_passed`**, was added after `three_stage_polish`'s first pass
surfaced a case that met all four independent numeric tolerances but was
still blocked by the backend's own non-success flag (MINPACK status 4,
"not making good progress," despite landing at continuity residual `3.5e-7`
— under the `1e-6` tolerance): `residual_passed` = finite state AND
continuity/energy/balance tolerances met, **regardless of backend
self-report**. This is a relaxed, separately-reported lens, not a
replacement for `primary_converged` — the densification grid's 2,200
already-recorded attempts used the strict definition and are not restated.

## Results (11 cases each)

| Method | `primary_converged` | `residual_passed` | Median final residual | Total cost (11 cases) |
| --- | ---: | ---: | ---: | ---: |
| `zero_start` (frozen contract, pilot) | 0/11 | not evaluated | ~1.1e-3 | ~4s |
| `flow_derived` (frozen contract, pilot) | 0/11 | not evaluated | ~1.3e-4 | ~17s |
| `continuation_homotopy` | 0/11 | 0/11 | ~1.1e-3 (**worse** — collapses onto the same fixed point `zero_start` finds) | ~33s |
| `higher_maxfev` (5x budget) | 0/11 | 0/11 | ~2.1e-5 | ~20s |
| `krylov_backend` | 0/11 | 0/11 | ~2.1e-5 | ~427s |
| `two_stage_ladder` | 0/11 | 0/11 | ~1.4e-5 | ~418s |
| `three_stage_polish` | 0/11 | **1/11** | ~6.5e-6 | ~441s |

## Reading

- No method reaches full strict convergence on all 11 n400 cases. Even the
  best (`three_stage_polish`) only converts 1 of 11 cases to a pass under the
  relaxed `residual_passed` criterion; the other 10 remain 1-2 orders of
  magnitude above the continuity tolerance (`1.2e-6` to `8.6e-5`), including
  several close misses that a further escalation did not close.
- `continuation_homotopy` (naive, uncorrected ramp) actively hurts — it lands
  every case on the same bad fixed point `zero_start` finds, at 2x the cost
  of `flow_derived` alone. Not a viable direction in this form.
- `higher_maxfev` alone gets most of the improvement seen across all methods
  (median residual falls ~6x) at near-`flow_derived` cost. Escalating further
  (`krylov`, then a tight-tolerance polish) buys progressively smaller
  further gains (median residual improves another ~2-3x total) at 20-30x
  the cost, and still does not close the gap for 10 of 11 cases.
- Cost grows far faster than convergence: from ~1x (`flow_derived`) to ~30x
  (`three_stage_polish`) for a net gain of one relaxed-criterion pass.
  Extrapolated to the deferred tier (528 attempts, up to n700), this cost
  growth — not raw CPU-hours — is the real obstacle to any "just try harder"
  redesign.

## Conclusion

None of the seven candidates make the large-scale tier viable as currently
scoped. The evidence points to a genuine numerical-conditioning limit at
this size for the current dense-Jacobian, finite-difference `hybr` backend,
not a budget or initialization problem alone — `higher_maxfev` already
captures most of what more compute buys, and specialized backends
(`krylov`) or a naive homotopy do not qualitatively change the picture.

A real fix would likely require either (a) an analytic or sparse Jacobian
with a proper large-scale Newton-Krylov solver and preconditioning
(materially more implementation work than this probe's scope), or (b)
revisiting the tier's size floor, or (c) leaving the tier deferred pending
dedicated follow-up work. This probe does not itself recommend one of these;
it narrows the option space and quantifies the cost of the "try harder with
the existing backend" family, which is now well-explored and not promising.

## Files

- `intervention_probe_attempts.csv` — every solve's full diagnostics (7
  methods x 11 cases = 77 rows, plus the two frozen-contract baseline rows
  carried from the pilot for reference).
- `intervention_probe_summary.csv` — per-method aggregate table.
