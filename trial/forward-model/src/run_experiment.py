from __future__ import annotations

"""CLI for steady-state forward experiments on random inputs."""

import argparse
import json
import sys
from pathlib import Path

import pandas as pd

if __package__ is None or __package__ == "":
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from eval import edge_flows, node_stats, sink_received
    from generate import GenParams, generate_random_cases
    from models import build_model, solve_model
    from networks import save_graph_json
    from viz import plot_graph
else:
    from .eval import edge_flows, node_stats, sink_received
    from .generate import GenParams, generate_random_cases
    from .models import build_model, solve_model
    from .networks import save_graph_json
    from .viz import plot_graph


def _write_case_outputs(out_dir: Path, flows: dict[tuple[int, int], float], stats: dict[int, dict[str, float]]) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)

    flow_df = pd.DataFrame(
        [{"u": u, "v": v, "flow": f} for (u, v), f in sorted(flows.items())]
    )
    flow_df.to_csv(out_dir / "flows.csv", index=False)

    stats_df = pd.DataFrame(
        [{"node": n, **s} for n, s in sorted(stats.items())]
    )
    stats_df.to_csv(out_dir / "node_stats.csv", index=False)


def main() -> None:
    parser = argparse.ArgumentParser(description="Steady-state forward modelling runner")
    parser.add_argument("--out", type=str, default="forward-model/data/synthetic")
    parser.add_argument("--seed", type=int, default=0)
    parser.add_argument("--cases", type=int, default=10, help="Number of random input cases")
    parser.add_argument("--n-nodes", type=int, default=10, help="Nodes per random graph")
    parser.add_argument("--n-edges", type=int, default=None, help="Edges per random graph")
    parser.add_argument("--plot", action="store_true", help="Plot each solved graph")
    args = parser.parse_args()

    params = GenParams(n_nodes=args.n_nodes, n_edges=args.n_edges)
    cases = generate_random_cases(seed=args.seed, n_cases=args.cases, params=params)

    summary_rows: list[dict[str, float | int | str]] = []

    for G, spec in cases:
        prob, edge_vars, roles = build_model(G)
        objective = solve_model(prob)
        flows = edge_flows(edge_vars)
        stats = node_stats(G, flows)

        total_node_loss = sum(v["lost_at_node"] for v in stats.values())
        total_received = sink_received(G, stats, roles)

        net_dir = Path("forward-model/networks")
        save_graph_json(G, spec, net_dir / f"{spec.name}.json")

        case_out = Path(args.out) / spec.name
        _write_case_outputs(case_out, flows, stats)

        meta = {
            "name": spec.name,
            "seed": int(args.seed),
            "objective": float(objective),
            "total_node_loss": float(total_node_loss),
            "total_sink_received": float(total_received),
            "n_nodes": int(G.number_of_nodes()),
            "n_edges": int(G.number_of_edges()),
            "model_type": "steady_state",
            "transient": False,
        }
        (case_out / "meta.json").write_text(json.dumps(meta, indent=2))

        summary_rows.append(
            {
                "case": spec.name,
                "objective": float(objective),
                "total_node_loss": float(total_node_loss),
                "total_sink_received": float(total_received),
                "n_nodes": int(G.number_of_nodes()),
                "n_edges": int(G.number_of_edges()),
            }
        )

        print(f"\n=== {spec.name} ===")
        print(f"nodes={G.number_of_nodes()} edges={G.number_of_edges()} objective={objective:.2f}")
        print(f"node_loss={total_node_loss:.2f} sink_received={total_received:.2f}")

        if args.plot:
            plot_graph(G, flows, roles, title=f"Steady-State Forward | {spec.name}")

    summary_df = pd.DataFrame(summary_rows)
    summary_path = Path(args.out) / "summary.csv"
    summary_path.parent.mkdir(parents=True, exist_ok=True)
    summary_df.to_csv(summary_path, index=False)

    print(f"\nCompleted {len(summary_rows)} steady-state forward cases.")
    print(f"Summary: {summary_path}")


if __name__ == "__main__":
    main()
