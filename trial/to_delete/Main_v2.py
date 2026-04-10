"""
Forward model: Network flow optimization with leaks.

This model solves a multi-commodity flow problem on a water network
with both pipe leaks (on edges) and node leaks (at junctions).
It can use either:
  - Random networks generated via network_generator.py
  - Custom CSVs as before
"""

import sys
from io import StringIO
from pathlib import Path
from dataclasses import asdict

import pandas as pd
import pulp
import networkx as nx
import matplotlib.pyplot as plt
import matplotlib.patches as mpatches

# Import the shared network generator
sys.path.insert(0, str(Path(__file__).parent / "leak-detection" / "src"))
from trial.to_delete.network_generator import NetworkParams, generate_random_network


# ----------------------------
# 1. LOAD DATA
# ----------------------------
def load_data_from_csv(edges_csv, demands_csv):
    """Load from CSV strings."""
    edges_df = pd.read_csv(StringIO(edges_csv))
    demands_df = pd.read_csv(StringIO(demands_csv))

    edges = list(edges_df.itertuples(index=False, name=None))
    demands = dict(zip(demands_df.node, demands_df.demand))
    node_leaks = dict(zip(demands_df.node, demands_df.leak_rate))

    return edges, demands, node_leaks


def load_data_from_network(G, edge_attrs, node_attrs):
    """Load from NetworkX graph + attribute dicts."""
    edges = [
        (u, v, attrs["capacity"], attrs["leak_rate"])
        for (u, v), attrs in edge_attrs.items()
    ]
    demands = {node: attrs["demand"] for node, attrs in node_attrs.items()}
    node_leaks = {node: attrs["leak_rate"] for node, attrs in node_attrs.items()}
    return edges, demands, node_leaks


# ----------------------------
# 2. BUILD GRAPH
# ----------------------------
def build_graph(edges):
    G = nx.DiGraph()
    for u, v, cap, leak_rate in edges:
        G.add_edge(u, v, capacity=cap, leak_rate=leak_rate)
    return G


# ----------------------------
# 3. IDENTIFY NODE ROLES
# ----------------------------
def classify_nodes(edges, demands):
    all_nodes = set([u for u, _, _, _ in edges] + [v for _, v, _, _ in edges])
    has_outgoing = set(u for u, _, _, _ in edges)

    roles = {}
    for node in all_nodes:
        if demands.get(node, 0) < 0:
            roles[node] = "source"
        elif node not in has_outgoing:
            roles[node] = "sink"
        else:
            roles[node] = "transit"
    return roles


# ----------------------------
# 4. BUILD OPTIMISATION MODEL
# ----------------------------
def build_model(edges, demands, node_leaks):
    prob = pulp.LpProblem("Network_Flow_Node_Leaks", pulp.LpMaximize)

    edge_vars = {
        (u, v): pulp.LpVariable(f"flow_{u}_{v}", lowBound=0)
        for u, v, _, _ in edges
    }

    edge_leaks = {(u, v): lr for u, v, _, lr in edges}
    roles = classify_nodes(edges, demands)

    # Objective: maximise flow out of sources
    sources = [n for n, r in roles.items() if r == "source"]
    prob += pulp.lpSum(
        edge_vars[u, v] for (u, v) in edge_vars if u in sources
    )

    # Capacity constraints
    for u, v, cap, _ in edges:
        prob += edge_vars[(u, v)] <= cap, f"cap_{u}_{v}"

    # Flow conservation — sinks skipped, they freely absorb
    all_nodes = set([u for u, _, _, _ in edges] + [v for _, v, _, _ in edges])
    for node in all_nodes:
        if roles[node] == "sink":
            continue

        incoming_after_pipe_leaks = pulp.lpSum(
            edge_vars[u, v] * (1 - edge_leaks.get((u, v), 0.0))
            for (u, v) in edge_vars if v == node
        )
        node_loss = node_leaks.get(node, 0.0)
        effective_incoming = incoming_after_pipe_leaks * (1 - node_loss)

        outgoing = pulp.lpSum(
            edge_vars[u, v] for (u, v) in edge_vars if u == node
        )

        prob += effective_incoming - outgoing == demands.get(node, 0), f"conservation_{node}"

    return prob, edge_vars, edge_leaks, roles


# ----------------------------
# 5. SOLVE
# ----------------------------
def solve_model(prob):
    prob.solve(pulp.PULP_CBC_CMD(msg=0))
    status = pulp.LpStatus[prob.status]
    if status != "Optimal":
        raise RuntimeError(f"Solver status: {status}. Check your network data.")
    return pulp.value(prob.objective)


# ----------------------------
# 6. EXTRACT RESULTS
# ----------------------------
def get_flows(edge_vars):
    return {
        (u, v): round(pulp.value(var), 4)
        for (u, v), var in edge_vars.items()
    }


def compute_node_stats(flows, edges, node_leaks):
    edge_leaks = {(u, v): lr for u, v, _, lr in edges}
    nodes = set([u for u, _, _, _ in edges] + [v for _, v, _, _ in edges])
    stats = {}
    for node in nodes:
        arrived = sum(
            flows.get((u, v), 0) * (1 - edge_leaks.get((u, v), 0.0))
            for (u, v) in flows if v == node
        )
        lost_at_node = arrived * node_leaks.get(node, 0.0)
        forwarded = sum(flows.get((u, v), 0) for (u, v) in flows if u == node)
        stats[node] = {
            "arrived":      round(arrived, 4),
            "lost_at_node": round(lost_at_node, 4),
            "forwarded":    round(forwarded, 4),
        }
    return stats


# ----------------------------
# 7. PRINT RESULTS
# ----------------------------
def print_results(obj, flows, edges, node_leaks, demands, roles):
    edge_leaks = {(u, v): lr for u, v, _, lr in edges}
    edge_caps  = {(u, v): cap for u, v, cap, _ in edges}

    print("\n" + "=" * 60)
    print("  NETWORK FLOW RESULTS  (node leaks only)")
    print("=" * 60)
    print(f"  Total flow dispatched from sources: {obj:.2f}")
    print("=" * 60)

    print("\n  EDGE FLOWS")
    print(f"  {'Edge':<12} {'Flow':>8} {'Capacity':>10} {'Util%':>7}")
    print("  " + "-" * 42)
    for (u, v) in sorted(flows):
        flow = flows[u, v]
        cap  = edge_caps.get((u, v), 0)
        util = (flow / cap * 100) if cap > 0 else 0
        print(f"  {u}->{v:<8} {flow:>8.2f} {cap:>10.1f} {util:>6.1f}%")

    node_stats = compute_node_stats(flows, edges, node_leaks)

    print("\n  NODE SUMMARY")
    print(f"  {'Node':<8} {'Role':<10} {'Arrived':>9} {'Node Leak':>10} {'Forwarded':>10} {'Leak%':>7}")
    print("  " + "-" * 60)
    for node in sorted(node_stats):
        s  = node_stats[node]
        nl = node_leaks.get(node, 0.0)
        print(f"  {node:<8} {roles[node]:<10} {s['arrived']:>9.2f} "
              f"{s['lost_at_node']:>10.2f} {s['forwarded']:>10.2f} {nl*100:>6.1f}%")

    total_sent      = obj
    total_node_loss = sum(s["lost_at_node"] for s in node_stats.values())
    total_received  = sum(
        s["arrived"] - s["lost_at_node"]
        for node, s in node_stats.items()
        if roles.get(node) == "sink"
    )

    print(f"\n  LOSS SUMMARY")
    print(f"  {'Total dispatched:':<35} {total_sent:.2f}")
    print(f"  {'Lost at junctions (node leaks):':<35} {total_node_loss:.2f}  "
          f"({total_node_loss/total_sent*100:.1f}%)")
    print(f"  {'Received at sinks:':<35} {total_received:.2f}  "
          f"({total_received/total_sent*100:.1f}%)")
    print("=" * 60 + "\n")


# ----------------------------
# 8. VISUALISE
# ----------------------------
def plot_graph(G, flows, edges, node_leaks, demands, roles):
    fig, ax = plt.subplots(figsize=(11, 6))
    ax.set_facecolor("#f8f9fa")
    fig.patch.set_facecolor("#f8f9fa")

    pos = nx.spring_layout(G, seed=42, k=2)

    edge_caps = {(u, v): cap for u, v, cap, _ in edges}

    # Node colours
    colour_map = {"source": "#2ecc71", "sink": "#e74c3c", "transit": "#3498db"}
    node_colours = []
    for node in G.nodes():
        if node_leaks.get(node, 0.0) > 0 and roles.get(node) == "transit":
            node_colours.append("#f39c12")   # leaky transit: orange
        else:
            node_colours.append(colour_map.get(roles.get(node, "transit"), "#3498db"))

    # Edge colours / widths — no pipe leaks so just utilisation
    edge_colours, edge_widths = [], []
    for u, v in G.edges():
        flow = flows.get((u, v), 0)
        cap  = edge_caps.get((u, v), 1)
        util = flow / cap if cap > 0 else 0
        if util > 0.8:
            edge_colours.append("#c0392b")
        elif util > 0:
            edge_colours.append("#2980b9")
        else:
            edge_colours.append("#bdc3c7")
        edge_widths.append(1 + 4 * util)

    nx.draw_networkx_nodes(G, pos, node_color=node_colours, node_size=1800, ax=ax, alpha=0.95)
    nx.draw_networkx_labels(G, pos, font_size=11, font_weight="bold", font_color="white", ax=ax)
    nx.draw_networkx_edges(
        G, pos,
        edge_color=edge_colours, width=edge_widths,
        arrows=True, arrowsize=20,
        connectionstyle="arc3,rad=0.1", ax=ax
    )

    # Edge labels: flow / capacity only (no pipe leaks to show)
    edge_labels = {
        (u, v): f"{flows.get((u,v),0):.1f}/{edge_caps.get((u,v),'?')}"
        for u, v in G.edges()
    }
    nx.draw_networkx_edge_labels(
        G, pos, edge_labels=edge_labels, font_size=9,
        bbox=dict(boxstyle="round,pad=0.2", fc="white", alpha=0.8), ax=ax
    )

    # Node leak annotations
    for node, nl in node_leaks.items():
        if nl > 0 and node in pos:
            x, y = pos[node]
            ax.annotate(
                f"node leak\n{nl*100:.0f}%",
                xy=(x, y), xytext=(x + 0.13, y + 0.13),
                fontsize=8, color="#e67e22", ha="center",
                bbox=dict(boxstyle="round,pad=0.2", fc="white", alpha=0.7)
            )

    legend_handles = [
        mpatches.Patch(color="#2ecc71", label="Source"),
        mpatches.Patch(color="#e74c3c", label="Sink"),
        mpatches.Patch(color="#f39c12", label="Leaky transit node"),
        mpatches.Patch(color="#3498db", label="Clean transit node"),
        mpatches.Patch(color="#c0392b", label="Pipe >80% utilised"),
        mpatches.Patch(color="#2980b9", label="Flowing pipe"),
        mpatches.Patch(color="#bdc3c7", label="Idle pipe"),
    ]
    ax.legend(handles=legend_handles, loc="upper left", fontsize=8, framealpha=0.9)
    ax.set_title(
        "Network Flow — Node Leaks Only\n"
        "Edge labels: flow / capacity  |  node leak % shown in orange",
        fontsize=13, pad=15
    )
    plt.tight_layout()
    plt.show()


# ----------------------------
# 9. MAIN PIPELINE
# ----------------------------
def run(use_random: bool = True, random_seed: int = 42, network_params: NetworkParams | None = None):
    """
    Run the forward model.
    
    Args:
        use_random: If True, generate a random network. If False, use default CSV.
        random_seed: Random seed for reproducibility.
        network_params: NetworkParams to customize random generation.
    """
    
    if use_random:
        print(f"\n{'='*60}")
        print("  GENERATING RANDOM NETWORK")
        print(f"{'='*60}")
        
        if network_params is None:
            network_params = NetworkParams(seed=random_seed)
        
        print(f"  Parameters: {asdict(network_params)}")
        
        G, edge_attrs, node_attrs = generate_random_network(network_params)
        edges, demands, node_leaks = load_data_from_network(G, edge_attrs, node_attrs)
        
        print(f"  Generated network: {G.number_of_nodes()} nodes, {G.number_of_edges()} edges\n")
    
    else:
        print("Loading data from default CSV...")
        # Default hardcoded network (from original Main.py)
        EDGES_CSV = """
u,v,capacity,leak_rate
S,A,60,0.0
S,B,60,0.0
A,T,50,0.0
B,T,50,0.0
""".strip()

        DEMANDS_CSV = """
node,demand,leak_rate
S,-100,0.0
A,0,0.15
B,0,0.25
T,0,0.0
""".strip()
        
        edges, demands, node_leaks = load_data_from_csv(EDGES_CSV, DEMANDS_CSV)

    print("Building graph...")
    G = build_graph(edges)

    print("Classifying nodes...")
    roles = classify_nodes(edges, demands)
    print("  " + ", ".join(f"{n}: {r}" for n, r in sorted(roles.items())))

    print("Building optimisation model...")
    prob, edge_vars, edge_leaks, roles = build_model(edges, demands, node_leaks)

    print("Solving...")
    obj = solve_model(prob)

    flows = get_flows(edge_vars)
    print_results(obj, flows, edges, node_leaks, demands, roles)

    print("Plotting...")
    plot_graph(G, flows, edges, node_leaks, demands, roles)


if __name__ == "__main__":
    import argparse
    
    parser = argparse.ArgumentParser(description="Run forward network flow model")
    parser.add_argument("--random", action="store_true", help="Use random network generation")
    parser.add_argument("--seed", type=int, default=42, help="Random seed")
    parser.add_argument("--n-nodes", type=int, default=15, help="Number of nodes for random network")
    parser.add_argument("--n-edges", type=int, default=None, help="Number of edges (if None, computed from n_nodes)")
    args = parser.parse_args()
    
    if args.random:
        params = NetworkParams(
            n_nodes=args.n_nodes,
            n_edges=args.n_edges,
            seed=args.seed,
        )
        run(use_random=True, random_seed=args.seed, network_params=params)
    else:
        run(use_random=False)
