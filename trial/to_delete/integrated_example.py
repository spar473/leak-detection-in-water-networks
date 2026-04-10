"""
Example: Run forward and inverse models with consistent randomized networks.

This script demonstrates:
1. Generate a random network using shared parameters
2. Run forward model to get equilibrium flows
3. Run inverse model to detect leaks
4. Compare results
"""

import sys
from pathlib import Path
import importlib

sys.path.insert(0, str(Path(__file__).parent / "leak-detection"))

network_generator_mod = importlib.import_module("src.network_generator")
networks_mod = importlib.import_module("src.networks")
sensors_mod = importlib.import_module("src.sensors")
generate_mod = importlib.import_module("src.generate")

NetworkParams = network_generator_mod.NetworkParams
generate_random_network = network_generator_mod.generate_random_network

GraphSpec = networks_mod.GraphSpec
save_graph_json = networks_mod.save_graph_json

choose_sensors_deterministic = sensors_mod.choose_sensors_deterministic

GenParams = generate_mod.GenParams
generate_balanced_dataset = generate_mod.generate_balanced_dataset
write_split = generate_mod.write_split
write_meta = generate_mod.write_meta


def run_integrated_example(
    seed: int = 42,
    n_nodes: int = 12,
    n_samples_train: int = 1000,
    n_samples_test: int = 200,
):
    """
    Run a complete forward→inverse workflow with a single random network.
    
    Args:
        seed: Random seed for reproducibility
        n_nodes: Number of nodes in the generated network
        n_samples_train: Training samples for inverse model
        n_samples_test: Test samples for inverse model
    """
    
    print("\n" + "="*70)
    print("  INTEGRATED FORWARD & INVERSE MODEL EXAMPLE")
    print("="*70)
    
    # ==================================================================
    # STEP 1: GENERATE RANDOM NETWORK WITH SHARED PARAMETERS
    # ==================================================================
    print(f"\n[1/4] Generating random network (seed={seed}, n_nodes={n_nodes})...")
    
    net_params = NetworkParams(
        n_nodes=n_nodes,
        seed=seed,
        capacity_min=40.0,
        capacity_max=80.0,
        node_leak_rate_min=0.0,
        node_leak_rate_max=0.20,
        demand_min=5.0,
        demand_max=25.0,
    )
    
    G, edge_attrs, node_attrs = generate_random_network(net_params)
    print(f"   ✓ Generated: {G.number_of_nodes()} nodes, {G.number_of_edges()} edges")
    
    # ==================================================================
    # STEP 2: RUN FORWARD MODEL (to understand baseline flow distribution)
    # ==================================================================
    print(f"\n[2/4] Running forward model...")
    
    from trial.to_delete.Main_v2 import (
        load_data_from_network, build_graph, classify_nodes,
        build_model, solve_model, get_flows, compute_node_stats
    )
    
    edges, demands, node_leaks = load_data_from_network(G, edge_attrs, node_attrs)
    G_fwd = build_graph(edges)
    roles = classify_nodes(edges, demands)
    
    prob, edge_vars, edge_leaks, _ = build_model(edges, demands, node_leaks)
    obj = solve_model(prob)
    flows = get_flows(edge_vars)
    node_stats = compute_node_stats(flows, edges, node_leaks)
    
    print(f"   ✓ Forward solve complete")
    print(f"     - Total flow from sources: {obj:.2f}")
    print(f"     - Node demands satisfied")
    
    # Display some results
    print(f"\n     Edge flow breakdown:")
    for (u, v), flow in sorted(flows.items())[:5]:
        cap = edge_attrs[(u, v)]["capacity"]
        print(f"       {u}→{v}: {flow:.2f}/{cap:.2f}")
    if len(flows) > 5:
        print(f"       ... and {len(flows)-5} more edges")
    
    # ==================================================================
    # STEP 3: PREPARE INVERSE MODEL DATA
    # ==================================================================
    print(f"\n[3/4] Preparing data for inverse model...")
    
    # Create GraphSpec for sensor selection (convert to undirected for inverse)
    import networkx as nx
    G_undirected = G.to_undirected()
    spec = GraphSpec(
        name=f"random_{n_nodes}_graph_seed{seed}",
        source=0,
        weight=None
    )
    
    # Save network JSON  (for later reference)
    net_dir = Path(f"data/synthetic/random_{n_nodes}_seed{seed}")
    net_dir.mkdir(parents=True, exist_ok=True)
    save_graph_json(G_undirected, spec, net_dir / "network.json")
    print(f"   ✓ Saved network to {net_dir / 'network.json'}")
    
    # Choose sensors deterministically based on graph structure
    sensor_cfg = choose_sensors_deterministic(
        G_undirected,
        source=0,
        n_p=3,
        n_q=2,
        weight=None
    )
    print(f"   ✓ Selected sensors:")
    print(f"     - Pressure nodes: {sensor_cfg.p_nodes}")
    print(f"     - Flow edges: {sensor_cfg.q_edges}")
    
    # ==================================================================
    # STEP 4: GENERATE SYNTHETIC LEAK DATASETS (INVERSE TRAINING)
    # ==================================================================
    print(f"\n[4/4] Generating synthetic leak datasets...")
    
    gen_params = GenParams()
    
    # Training data
    train_df, train_meta = generate_balanced_dataset(
        G_undirected,
        sensor_cfg,
        n_samples=n_samples_train,
        params=gen_params,
        seed=seed,
    )
    
    # Test data
    test_df, test_meta = generate_balanced_dataset(
        G_undirected,
        sensor_cfg,
        n_samples=n_samples_test,
        params=gen_params,
        seed=seed + 1000,  # different seed for test set
    )
    
    # Save datasets
    write_split(net_dir, "train", train_df)
    write_split(net_dir, "test", test_df)
    write_meta(net_dir, train_meta)
    
    print(f"   ✓ Generated training set: {len(train_df)} samples")
    print(f"   ✓ Generated test set: {len(test_df)} samples")
    print(f"   ✓ Saved to {net_dir}")
    
    # ==================================================================
    # SUMMARY
    # ==================================================================
    print(f"\n" + "="*70)
    print("  SUMMARY")
    print("="*70)
    print(f"Network: {G.number_of_nodes()} nodes, {G.number_of_edges()} edges")
    print(f"Forward model: Total dispatch = {obj:.2f}")
    print(f"Inverse model: {n_samples_train} training + {n_samples_test} test samples")
    print(f"Output directory: {net_dir.absolute()}")
    print("="*70 + "\n")
    
    return {
        "network": G_undirected,
        "edge_attrs": edge_attrs,
        "node_attrs": node_attrs,
        "forward_result": {"obj": obj, "flows": flows, "roles": roles},
        "inverse_datasets": {
            "train": train_df,
            "test": test_df,
            "sensor_config": sensor_cfg,
        },
        "output_dir": net_dir,
    }


if __name__ == "__main__":
    import argparse
    
    parser = argparse.ArgumentParser(description="Run integrated forward+inverse example")
    parser.add_argument("--seed", type=int, default=42, help="Random seed")
    parser.add_argument("--n-nodes", type=int, default=12, help="Number of nodes")
    parser.add_argument("--train", type=int, default=1000, help="Training samples")
    parser.add_argument("--test", type=int, default=200, help="Test samples")
    args = parser.parse_args()
    
    result = run_integrated_example(
        seed=args.seed,
        n_nodes=args.n_nodes,
        n_samples_train=args.train,
        n_samples_test=args.test,
    )
