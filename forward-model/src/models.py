from __future__ import annotations

"""Steady-state forward LP model (no transient dynamics)."""

import networkx as nx
import pulp


def classify_nodes(G: nx.DiGraph) -> dict[int, str]:
    roles: dict[int, str] = {}
    for n in G.nodes():
        d = float(G.nodes[n].get("demand", 0.0))
        if d < 0:
            roles[n] = "source"
        elif G.out_degree(n) == 0:
            roles[n] = "sink"
        else:
            roles[n] = "transit"
    return roles


def build_model(G: nx.DiGraph) -> tuple[pulp.LpProblem, dict[tuple[int, int], pulp.LpVariable], dict[int, str]]:
    """Build a steady-state LP for maximum source dispatch under leaks and capacities."""
    prob = pulp.LpProblem("Forward_Steady_State", pulp.LpMaximize)

    edge_vars: dict[tuple[int, int], pulp.LpVariable] = {
        (u, v): pulp.LpVariable(f"flow_{u}_{v}", lowBound=0)
        for u, v in G.edges()
    }

    roles = classify_nodes(G)
    source_nodes = [n for n, r in roles.items() if r == "source"]

    prob += pulp.lpSum(
        edge_vars[(u, v)]
        for (u, v) in edge_vars
        if u in source_nodes
    )

    for u, v in G.edges():
        cap = float(G[u][v].get("capacity", 0.0))
        prob += edge_vars[(u, v)] <= cap, f"cap_{u}_{v}"

    for n in G.nodes():
        if roles[n] == "sink":
            continue

        incoming_after_pipe = pulp.lpSum(
            edge_vars[(u, v)] * (1.0 - float(G[u][v].get("leak_rate", 0.0)))
            for (u, v) in edge_vars if v == n
        )
        node_leak = float(G.nodes[n].get("leak_rate", 0.0))
        effective_in = incoming_after_pipe * (1.0 - node_leak)

        outgoing = pulp.lpSum(
            edge_vars[(u, v)]
            for (u, v) in edge_vars if u == n
        )

        demand = float(G.nodes[n].get("demand", 0.0))
        prob += effective_in - outgoing == demand, f"cons_{n}"

    return prob, edge_vars, roles


def solve_model(prob: pulp.LpProblem, msg: int = 0) -> float:
    """Solve steady-state LP and return objective value."""
    prob.solve(pulp.PULP_CBC_CMD(msg=msg))
    status = pulp.LpStatus[prob.status]
    if status != "Optimal":
        raise RuntimeError(f"Steady-state solve failed: {status}")
    return float(pulp.value(prob.objective))
