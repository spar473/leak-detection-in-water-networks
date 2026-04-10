#!/usr/bin/env python3
"""
Generate random scenario files (CSV) for inverse model training/evaluation.

This script generates:
- Random demand profiles
- Random leak scenarios
- Corresponding sensor measurements via forward model
- Saves as CSV files for Phase 2 inverse model training
"""

import sys
import numpy as np
import pandas as pd
from pathlib import Path
import argparse

sys.path.insert(0, '/Users/kevinnn.park/Documents/P4P/forward-model-refined')

from core.network import WaterNetwork
from core.solver import HydraulicSolver
from core.sensitivity import SensitivityAnalyzer
from simulation.measurement import MeasurementModel
from utils.loaders import load_network_from_json


def generate_scenarios(
    network_path,
    output_dir,
    n_scenarios=200,
    n_train=150,
    n_val=25,
    n_test=25,
    n_test_leaks=3,
    max_leak_rate=0.05,
    noise_std=0.02,
    seed=42
):
    """
    Generate random scenarios for a network.
    
    Args:
        network_path (str): Path to network JSON
        output_dir (str): Output directory for CSV files
        n_scenarios (int): Total scenarios to generate
        n_train (int): Train split
        n_val (int): Validation split
        n_test (int): Test split
        n_test_leaks (int): Max number of leaks per scenario
        max_leak_rate (float): Max leak rate [m³/s]
        noise_std (float): Measurement noise std [Pa]
        seed (int): Random seed
    
    Returns:
        dict: Statistics about generated data
    """
    
    np.random.seed(seed)
    
    # Setup
    print(f"\n{'=' * 70}")
    print(f"Generating scenarios for: {Path(network_path).name}")
    print(f"{'=' * 70}")
    
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    
    # Load network
    print(f"\n[1] Loading network...")
    network = WaterNetwork.from_json(network_path)
    print(f"  Network: {network.num_nodes} nodes, {network.num_edges} edges")
    
    # Setup solver and measurement model
    solver = HydraulicSolver(network, max_iterations=200, tolerance=1e-3)
    measurement_model = MeasurementModel(noise_std=noise_std)
    
    # Generate scenarios
    print(f"\n[2] Generating {n_scenarios} scenarios...")
    
    all_data = []
    stats = {
        'total': n_scenarios,
        'train': n_train,
        'val': n_val,
        'test': n_test,
        'converged': 0,
        'failed': 0
    }
    
    for i in range(n_scenarios):
        if (i + 1) % 50 == 0:
            print(f"  Progress: {i + 1}/{n_scenarios}")
        
        try:
            # Random demand (positive at all non-source nodes, sum to -supply at source)
            demands = np.full(network.num_nodes, 0.05)  # 0.05 m³/s each
            
            # Random leaks: 0-n_test_leaks locations
            num_leaks = np.random.randint(0, n_test_leaks + 1)
            leaks = np.zeros(network.num_nodes)
            if num_leaks > 0:
                leak_locs = np.random.choice(
                    network.num_nodes,
                    size=min(num_leaks, network.num_nodes),
                    replace=False
                )
                leaks[leak_locs] = np.random.uniform(
                    0.001, max_leak_rate,
                    size=len(leak_locs)
                )
            
            # Solve forward model
            result = solver.solve(demands, leaks)
            
            if not result['converged']:
                stats['failed'] += 1
                continue
            
            stats['converged'] += 1
            
            # Measure with noise
            heads = result['heads']
            heads_noisy = measurement_model.measure(heads, seed=seed + i)
            
            # Store scenario
            scenario = {
                'demands': demands,
                'leaks': leaks,
                'heads': heads,
                'heads_noisy': heads_noisy,
                'flows': result['flows']
            }
            all_data.append(scenario)
        
        except Exception as e:
            stats['failed'] += 1
            print(f"  ⚠ Scenario {i} failed: {e}")
            continue
    
    print(f"\n  ✓ Generated {stats['converged']} scenarios ({stats['failed']} failed)")
    
    # Split into train/val/test
    print(f"\n[3] Splitting into train/val/test...")
    indices = np.arange(len(all_data))
    np.random.shuffle(indices)
    
    train_idx = indices[:n_train]
    val_idx = indices[n_train:n_train + n_val]
    test_idx = indices[n_train + n_val:n_train + n_val + n_test]
    
    splits = {
        'train': (train_idx, 'train.csv'),
        'val': (val_idx, 'val.csv'),
        'test': (test_idx, 'test.csv')
    }
    
    for split_name, (split_indices, filename) in splits.items():
        print(f"\n  [{split_name.upper()}] {len(split_indices)} scenarios")
        
        # Build CSV data
        rows = []
        for idx in split_indices:
            scenario = all_data[idx]
            row = {
                # Demands
                **{f'demand_{j}': scenario['demands'][j] for j in range(network.num_nodes)},
                # Leaks (true)
                **{f'leak_{j}': scenario['leaks'][j] for j in range(network.num_nodes)},
                # Heads (reference, clean)
                **{f'head_{j}': scenario['heads'][j] for j in range(network.num_nodes)},
                # Heads (noisy, measured)
                **{f'head_noisy_{j}': scenario['heads_noisy'][j] for j in range(network.num_nodes)},
            }
            rows.append(row)
        
        df = pd.DataFrame(rows)
        output_file = output_dir / filename
        df.to_csv(output_file, index=False)
        print(f"    Saved: {output_file.name} ({len(df)} rows)")
        
        # Print sample
        print(f"    Columns: {len(df.columns)}")
        print(f"    First row (demands): {df.iloc[0, :network.num_nodes].values}")
        print(f"    First row (leaks): {df.iloc[0, network.num_nodes:2*network.num_nodes].values}")
    
    # Summary
    print(f"\n[4] Summary")
    print(f"  Network: {network.num_nodes} nodes, {network.num_edges} edges")
    print(f"  Total scenarios: {len(all_data)}")
    print(f"  Train: {len(train_idx)}, Val: {len(val_idx)}, Test: {len(test_idx)}")
    print(f"  Output directory: {output_dir}")
    print(f"  Files created: train.csv, val.csv, test.csv")
    
    print(f"\n{'=' * 70}")
    print(f"✓ GENERATION COMPLETE")
    print(f"{'=' * 70}\n")
    
    return stats


def main():
    parser = argparse.ArgumentParser(
        description='Generate random scenarios for inverse model training'
    )
    parser.add_argument(
        '--network',
        type=str,
        default='../trial/networks/graph10.json',
        help='Path to network JSON file'
    )
    parser.add_argument(
        '--output',
        type=str,
        default='../data/synthetic/generated_scenarios/',
        help='Output directory for CSV files'
    )
    parser.add_argument(
        '--n-scenarios',
        type=int,
        default=200,
        help='Total scenarios to generate'
    )
    parser.add_argument(
        '--n-train',
        type=int,
        default=150,
        help='Training scenarios'
    )
    parser.add_argument(
        '--n-val',
        type=int,
        default=25,
        help='Validation scenarios'
    )
    parser.add_argument(
        '--n-test',
        type=int,
        default=25,
        help='Test scenarios'
    )
    parser.add_argument(
        '--max-leak',
        type=float,
        default=0.05,
        help='Max leak rate [m³/s]'
    )
    parser.add_argument(
        '--noise-std',
        type=float,
        default=0.02,
        help='Measurement noise std'
    )
    parser.add_argument(
        '--seed',
        type=int,
        default=42,
        help='Random seed'
    )
    
    args = parser.parse_args()
    
    # Expand paths
    network_path = Path(args.network)
    if not network_path.is_absolute():
        network_path = Path(__file__).parent / args.network
    
    output_dir = Path(args.output)
    if not output_dir.is_absolute():
        output_dir = Path(__file__).parent / args.output
    
    generate_scenarios(
        network_path=str(network_path),
        output_dir=str(output_dir),
        n_scenarios=args.n_scenarios,
        n_train=args.n_train,
        n_val=args.n_val,
        n_test=args.n_test,
        n_test_leaks=3,
        max_leak_rate=args.max_leak,
        noise_std=args.noise_std,
        seed=args.seed
    )


if __name__ == '__main__':
    main()
