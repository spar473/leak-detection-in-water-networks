import pandas as pd
import pulp
import networkx as nx
import matplotlib.pyplot as plt


# ----------------------------
# 1. LOAD DATA
# ----------------------------
def load_data(edge_file, demand_file=None):
    edges_df = pd.read_csv(edge_file)

    edges = list(edges_df.itertuples(index=False, name=None))

    if demand_file:
        demand_df = pd.read_csv(demand_file)
        demands = dict(zip(demand_df.node, demand_df.demand))
    else:
        demands = {}

    return edges, demands


# ----------------------------
# 2. BUILD GRAPH
# ----------------------------
def build_graph(edges):
    G = nx.DiGraph()
    for u, v, cap in edges:
        G.add_edge(u, v, capacity=cap)
    return G


# ----------------------------
# 3. BUILD OPTIMIZATION MODEL
# ----------------------------
def build_model(edges, demands):
    prob = pulp.LpProblem("Network_Flow", pulp.LpMaximize)

    # Variables
    edge_vars = {
        (u, v): pulp.LpVariable(f"{u}_{v}", lowBound=0)
        for u, v, _ in edges
    }

    # Objective (only if source exists)
    sources = [n for n, d in demands.items() if d < 0]
    if sources:
        prob += pulp.lpSum(
            edge_vars[u, v] for (u, v) in edge_vars if u in sources
        )

    # Capacity constraints
    for u, v, cap in edges:
        prob += edge_vars[(u, v)] <= cap

    # Flow conservation
    nodes = set([u for u, _, _ in edges] + [v for _, v, _ in edges])

    for node in nodes:
        incoming = pulp.lpSum(edge_vars[u, v] for (u, v) in edge_vars if v == node)
        outgoing = pulp.lpSum(edge_vars[u, v] for (u, v) in edge_vars if u == node)

        prob += incoming - outgoing == demands.get(node, 0)

    return prob, edge_vars


# ----------------------------
# 4. SOLVE
# ----------------------------
def solve_model(prob):
    prob.solve()
    return pulp.value(prob.objective)


# ----------------------------
# 5. EXTRACT RESULTS
# ----------------------------
def get_flows(edge_vars):
    return {
        (u, v): pulp.value(var)
        for (u, v), var in edge_vars.items()
        if pulp.value(var) > 0
    }


# ----------------------------
# 6. VISUALIZE
# ----------------------------
def plot_graph(G, flows):
    pos = nx.spring_layout(G)

    nx.draw(G, pos, with_labels=True, node_size=1500)

    labels = {(u, v): f"{flows.get((u, v), 0):.1f}" for u, v in G.edges()}
    nx.draw_networkx_edge_labels(G, pos, edge_labels=labels)

    plt.show()


# ----------------------------
# 7. MAIN PIPELINE
# ----------------------------
def run(edge_file, demand_file=None):
    edges, demands = load_data(edge_file, demand_file)

    G = build_graph(edges)

    prob, edge_vars = build_model(edges, demands)

    obj = solve_model(prob)

    flows = get_flows(edge_vars)

    print("Objective:", obj)
    for (u, v), f in flows.items():
        print(f"{u} -> {v}: {f}")

    plot_graph(G, flows)


# ----------------------------
# RUN
# ----------------------------
run("edges.csv", "demands.csv")
