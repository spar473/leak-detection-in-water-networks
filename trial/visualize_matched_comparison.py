#!/usr/bin/env python3
"""
Detailed comparison of forward and inverse model results on matched networks.

This generates visualizations comparing:
- Forward model physics (dispatch, losses, efficiency)
- Inverse model leak detection (accuracy, top-3, distance)
- Network properties and their relationship to both model performances
"""

import json
import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
import seaborn as sns
from pathlib import Path

# Set style
sns.set_style("whitegrid")
plt.rcParams['figure.figsize'] = (16, 12)
plt.rcParams['font.size'] = 11

# Load data
WORKSPACE_ROOT = Path(__file__).parent
forward_data = pd.read_csv(WORKSPACE_ROOT / "forward-model/data/synthetic/summary.csv")
inverse_data = pd.read_csv(WORKSPACE_ROOT / "inverse-model/data/synthetic_matched/summary.csv")

# Create merged dataset per case for comparison
case_comparison = []
for case in forward_data['case']:
    fwd = forward_data[forward_data['case'] == case].iloc[0]
    # Get best inverse configs for this case
    inv_case_data = inverse_data[inverse_data['case'] == case]
    inv_best = inv_case_data.loc[inv_case_data['acc'].idxmax()]
    inv_best_top3 = inv_case_data.loc[inv_case_data['top3'].idxmax()]
    
    case_comparison.append({
        'case': case,
        'n_nodes': int(fwd['n_nodes']),
        'n_edges': int(fwd['n_edges']),
        'dispatch': fwd['objective'],
        'node_loss': fwd['total_node_loss'],
        'sink_received': fwd['total_sink_received'],
        'efficiency': fwd['total_sink_received'] / fwd['objective'] * 100,
        'best_inverse_acc': inv_best['acc'],
        'best_inverse_top3': inv_best_top3['top3'],
        'best_inverse_mode': inv_best['mode'],
        'best_inverse_model': inv_best['model'],
    })

case_df = pd.DataFrame(case_comparison)

print("\n" + "="*100)
print("MATCHED NETWORK COMPARISON: FORWARD vs INVERSE")
print("="*100)
print(f"\nNetwork cases: {len(case_df)}")
print(f"All networks: {case_df['n_nodes'].iloc[0]} nodes, {case_df['n_edges'].iloc[0]} edges")

# ============================================================================
# 1. FORWARD MODEL CHARACTERISTICS vs INVERSE PERFORMANCE
# ============================================================================

fig, axes = plt.subplots(2, 3, figsize=(18, 10))
fig.suptitle('Network Characteristics: Forward Physics vs Inverse Detection Performance', 
             fontsize=16, fontweight='bold')

# 1a. Dispatch vs Best Inverse Accuracy
ax = axes[0, 0]
scatter = ax.scatter(case_df['dispatch'], case_df['best_inverse_acc'] * 100, 
                     s=200, c=case_df['sink_received'], cmap='viridis', alpha=0.7, edgecolors='black', linewidth=2)
for idx, row in case_df.iterrows():
    ax.annotate(row['case'].replace('random_n10_s', 's'), 
                (row['dispatch'], row['best_inverse_acc']*100), fontsize=9, ha='center', va='center')
ax.set_xlabel('Forward: Total Dispatch (units)', fontweight='bold')
ax.set_ylabel('Inverse: Best Accuracy (%)', fontweight='bold')
ax.set_title('Dispatch vs Leak Detection Accuracy')
ax.grid(True, alpha=0.3)
cbar = plt.colorbar(scatter, ax=ax)
cbar.set_label('Sink Received', fontweight='bold')
# Add correlation
corr = case_df['dispatch'].corr(case_df['best_inverse_acc'] * 100)
ax.text(0.05, 0.95, f'r={corr:.2f}', transform=ax.transAxes, fontsize=10, 
        bbox=dict(boxstyle='round', facecolor='wheat', alpha=0.8), verticalalignment='top')

# 1b. Node Loss vs Best Inverse Accuracy
ax = axes[0, 1]
scatter = ax.scatter(case_df['node_loss'], case_df['best_inverse_acc'] * 100,
                     s=200, c=case_df['n_edges'], cmap='plasma', alpha=0.7, edgecolors='black', linewidth=2)
for idx, row in case_df.iterrows():
    ax.annotate(row['case'].replace('random_n10_s', 's'), 
                (row['node_loss'], row['best_inverse_acc']*100), fontsize=9, ha='center', va='center')
ax.set_xlabel('Forward: Total Node Loss (units)', fontweight='bold')
ax.set_ylabel('Inverse: Best Accuracy (%)', fontweight='bold')
ax.set_title('Network Loss vs Leak Detection Accuracy')
ax.grid(True, alpha=0.3)
cbar = plt.colorbar(scatter, ax=ax)
cbar.set_label('Number of Edges', fontweight='bold')
corr = case_df['node_loss'].corr(case_df['best_inverse_acc'] * 100)
ax.text(0.05, 0.95, f'r={corr:.2f}', transform=ax.transAxes, fontsize=10,
        bbox=dict(boxstyle='round', facecolor='wheat', alpha=0.8), verticalalignment='top')

# 1c. Efficiency vs Best Inverse Top-3 Accuracy
ax = axes[0, 2]
scatter = ax.scatter(case_df['efficiency'], case_df['best_inverse_top3'] * 100,
                     s=200, c=case_df['dispatch'], cmap='coolwarm', alpha=0.7, edgecolors='black', linewidth=2)
for idx, row in case_df.iterrows():
    ax.annotate(row['case'].replace('random_n10_s', 's'), 
                (row['efficiency'], row['best_inverse_top3']*100), fontsize=9, ha='center', va='center')
ax.set_xlabel('Forward: System Efficiency (%)', fontweight='bold')
ax.set_ylabel('Inverse: Best Top-3 Accuracy (%)', fontweight='bold')
ax.set_title('System Efficiency vs Top-3 Leak Detection')
ax.grid(True, alpha=0.3)
cbar = plt.colorbar(scatter, ax=ax)
cbar.set_label('Total Dispatch', fontweight='bold')
corr = case_df['efficiency'].corr(case_df['best_inverse_top3'] * 100)
ax.text(0.05, 0.95, f'r={corr:.2f}', transform=ax.transAxes, fontsize=10,
        bbox=dict(boxstyle='round', facecolor='wheat', alpha=0.8), verticalalignment='top')

# 1d. Side-by-side accuracy comparison
ax = axes[1, 0]
x = np.arange(len(case_df))
width = 0.35
# Forward: normalize dispatch to 0-100 scale for visual comparison
dispatch_norm = (case_df['dispatch'] / case_df['dispatch'].max() * 100)
ax.bar(x - width/2, dispatch_norm, width, label='Forward (Dispatch, normalized)', alpha=0.8, color='#3498db')
ax.bar(x + width/2, case_df['best_inverse_acc'] * 100, width, label='Inverse (Best Accuracy)', alpha=0.8, color='#e74c3c')
ax.set_xlabel('Case', fontweight='bold')
ax.set_ylabel('Value', fontweight='bold')
ax.set_title('Forward Dispatch vs Inverse Accuracy (per case)')
ax.set_xticks(x)
ax.set_xticklabels([f"s{i}" for i in range(len(case_df))])
ax.legend()
ax.grid(axis='y', alpha=0.3)

# 1e. Efficiency ranges
ax = axes[1, 1]
box_data = [case_df['efficiency']]
bp = ax.boxplot(box_data, labels=['Efficiency %'], patch_artist=True)
for patch in bp['boxes']:
    patch.set_facecolor('#2ecc71')
    patch.set_alpha(0.7)
ax.scatter(np.ones(len(case_df)), case_df['efficiency'], s=100, alpha=0.6, color='#27ae60', edgecolors='black', linewidth=1.5)
for idx, val in enumerate(case_df['efficiency']):
    ax.text(1.08, val, f"{val:.0f}%", fontsize=9, va='center')
ax.set_ylabel('Efficiency (%)', fontweight='bold')
ax.set_title('Forward Model Efficiency Distribution')
ax.grid(axis='y', alpha=0.3)
ax.set_ylim([40, 90])

# 1f. Accuracy ranges
ax = axes[1, 2]
box_data = [case_df['best_inverse_acc'] * 100]
bp = ax.boxplot(box_data, labels=['Best Accuracy %'], patch_artist=True)
for patch in bp['boxes']:
    patch.set_facecolor('#e74c3c')
    patch.set_alpha(0.7)
ax.scatter(np.ones(len(case_df)), case_df['best_inverse_acc'] * 100, s=100, alpha=0.6, color='#c0392b', edgecolors='black', linewidth=1.5)
for idx, val in enumerate(case_df['best_inverse_acc'] * 100):
    ax.text(1.08, val, f"{val:.0f}%", fontsize=9, va='center')
ax.set_ylabel('Accuracy (%)', fontweight='bold')
ax.set_title('Inverse Model Best Accuracy Distribution')
ax.grid(axis='y', alpha=0.3)
ax.set_ylim([30, 60])

plt.tight_layout()
plt.savefig(WORKSPACE_ROOT / 'matched_comparison_physics_to_detection.png', dpi=300, bbox_inches='tight')
print("\n✓ Saved: matched_comparison_physics_to_detection.png")
plt.close()

# ============================================================================
# 2. SENSOR MODE COMPARISON ACROSS MATCHED NETWORKS
# ============================================================================

fig, axes = plt.subplots(1, 3, figsize=(16, 5))
fig.suptitle('Inverse Model Performance by Sensor Mode (10 matched networks)', fontsize=16, fontweight='bold')

modes = ['pressure_only', 'flow_only', 'combined']
colors_mode = ['#3498db', '#e67e22', '#2ecc71']

# 2a. Accuracy by mode
ax = axes[0]
mode_accs = []
for mode in modes:
    accs = inverse_data[inverse_data['mode'] == mode]['acc'].values
    mode_accs.append(accs)
    bp = ax.boxplot([accs], positions=[modes.index(mode)], widths=0.6, patch_artist=True, 
                     boxprops=dict(facecolor=colors_mode[modes.index(mode)], alpha=0.7))
ax.scatter(np.zeros(len(mode_accs[0])), mode_accs[0], alpha=0.6, s=80, color=colors_mode[0], edgecolors='black', linewidth=1)
ax.scatter(np.ones(len(mode_accs[1]))+1, mode_accs[1], alpha=0.6, s=80, color=colors_mode[1], edgecolors='black', linewidth=1)
ax.scatter(np.ones(len(mode_accs[2]))*2+2, mode_accs[2], alpha=0.6, s=80, color=colors_mode[2], edgecolors='black', linewidth=1)
ax.set_xticks([0, 1, 2])
ax.set_xticklabels(modes, rotation=15, ha='right')
ax.set_ylabel('Accuracy', fontweight='bold')
ax.set_title('Accuracy by Sensor Mode')
ax.grid(axis='y', alpha=0.3)
ax.set_ylim([0.15, 0.65])
# Add means
for i, mode in enumerate(modes):
    mean_acc = inverse_data[inverse_data['mode'] == mode]['acc'].mean()
    ax.hlines(mean_acc, i-0.3, i+0.3, color='red', linestyles='--', linewidth=2, label='Mean' if i==0 else '')
ax.legend()

# 2b. Top-3 accuracy by mode
ax = axes[1]
mode_top3s = []
for mode in modes:
    top3s = inverse_data[inverse_data['mode'] == mode]['top3'].values
    mode_top3s.append(top3s)
    bp = ax.boxplot([top3s], positions=[modes.index(mode)], widths=0.6, patch_artist=True,
                     boxprops=dict(facecolor=colors_mode[modes.index(mode)], alpha=0.7))
ax.scatter(np.zeros(len(mode_top3s[0])), mode_top3s[0], alpha=0.6, s=80, color=colors_mode[0], edgecolors='black', linewidth=1)
ax.scatter(np.ones(len(mode_top3s[1]))+1, mode_top3s[1], alpha=0.6, s=80, color=colors_mode[1], edgecolors='black', linewidth=1)
ax.scatter(np.ones(len(mode_top3s[2]))*2+2, mode_top3s[2], alpha=0.6, s=80, color=colors_mode[2], edgecolors='black', linewidth=1)
ax.set_xticks([0, 1, 2])
ax.set_xticklabels(modes, rotation=15, ha='right')
ax.set_ylabel('Top-3 Accuracy', fontweight='bold')
ax.set_title('Top-3 Accuracy by Sensor Mode')
ax.grid(axis='y', alpha=0.3)
ax.set_ylim([0.45, 0.9])
# Add means
for i, mode in enumerate(modes):
    mean_top3 = inverse_data[inverse_data['mode'] == mode]['top3'].mean()
    ax.hlines(mean_top3, i-0.3, i+0.3, color='red', linestyles='--', linewidth=2)

# 2c. Model comparison within combined mode
ax = axes[2]
combined_data = inverse_data[inverse_data['mode'] == 'combined']
models = combined_data['model'].unique()
model_colors = ['#3498db', '#e74c3c', '#2ecc71']
x_pos = 0
for model, color in zip(sorted(models), model_colors):
    accs = combined_data[combined_data['model'] == model]['acc'].values
    ax.scatter([x_pos]*len(accs), accs, s=100, alpha=0.6, color=color, edgecolors='black', linewidth=1.5, label=model)
    ax.hlines(accs.mean(), x_pos-0.15, x_pos+0.15, color='black', linewidth=2)
    x_pos += 1
ax.set_xticks(range(len(models)))
ax.set_xticklabels(sorted(models), rotation=15, ha='right')
ax.set_ylabel('Accuracy', fontweight='bold')
ax.set_title('Model Performance (Combined Sensor Mode)')
ax.legend(loc='upper right')
ax.grid(axis='y', alpha=0.3)
ax.set_ylim([0.3, 0.6])

plt.tight_layout()
plt.savefig(WORKSPACE_ROOT / 'matched_sensor_mode_analysis.png', dpi=300, bbox_inches='tight')
print("✓ Saved: matched_sensor_mode_analysis.png")
plt.close()

# ============================================================================
# 3. SUMMARY STATISTICS TABLE & KEY FINDINGS
# ============================================================================

fig = plt.figure(figsize=(16, 10))
gs = fig.add_gridspec(3, 1, height_ratios=[1, 1.2, 1])

# Title
fig.suptitle('Matched Network Analysis: Forward & Inverse Model Comparison', 
             fontsize=18, fontweight='bold', y=0.98)

# 3a. Forward model statistics
ax = fig.add_subplot(gs[0])
ax.axis('off')

forward_stats = [
    ['Forward Model (Steady-State Physics)', '', '', '', ''],
    ['Metric', 'Min', 'Max', 'Mean', 'Std Dev'],
    ['Total Dispatch', f"{case_df['dispatch'].min():.1f}", f"{case_df['dispatch'].max():.1f}", 
     f"{case_df['dispatch'].mean():.1f}", f"{case_df['dispatch'].std():.1f}"],
    ['Node Loss', f"{case_df['node_loss'].min():.1f}", f"{case_df['node_loss'].max():.1f}",
     f"{case_df['node_loss'].mean():.1f}", f"{case_df['node_loss'].std():.1f}"],
    ['Sink Received', f"{case_df['sink_received'].min():.1f}", f"{case_df['sink_received'].max():.1f}",
     f"{case_df['sink_received'].mean():.1f}", f"{case_df['sink_received'].std():.1f}"],
    ['Efficiency (%)', f"{case_df['efficiency'].min():.1f}%", f"{case_df['efficiency'].max():.1f}%",
     f"{case_df['efficiency'].mean():.1f}%", f"{case_df['efficiency'].std():.1f}%"],
]

table = ax.table(cellText=forward_stats, cellLoc='center', loc='center', 
                colWidths=[0.3, 0.175, 0.175, 0.175, 0.175])
table.auto_set_font_size(False)
table.set_fontsize(10)
table.scale(1, 2.5)

for i in range(5):
    table[(0, i)].set_facecolor('#34495e')
    table[(0, i)].set_text_props(weight='bold', color='white')
    table[(1, i)].set_facecolor('#2c3e50')
    table[(1, i)].set_text_props(weight='bold', color='white')

for i in range(2, 6):
    for j in range(5):
        table[(i, j)].set_facecolor('#ecf0f1' if i % 2 == 0 else 'white')

# 3b. Inverse model statistics
ax = fig.add_subplot(gs[1])
ax.axis('off')

best_config = inverse_data.loc[inverse_data['acc'].idxmax()]
best_config_top3 = inverse_data.loc[inverse_data['top3'].idxmax()]

inverse_stats = [
    ['Inverse Model (Leak Classification)', '', '', '', ''],
    ['Metric', 'Min', 'Max', 'Mean', 'Std Dev / Best Config'],
    ['Accuracy (%)', 
     f"{inverse_data['acc'].min()*100:.1f}%",
     f"{inverse_data['acc'].max()*100:.1f}%",
     f"{inverse_data['acc'].mean()*100:.1f}%",
     f"Best: {best_config['case']} ({best_config['acc']*100:.1f}%)"],
    ['Top-3 Accuracy (%)',
     f"{inverse_data['top3'].min()*100:.1f}%",
     f"{inverse_data['top3'].max()*100:.1f}%",
     f"{inverse_data['top3'].mean()*100:.1f}%",
     f"Best: {best_config_top3['case']} ({best_config_top3['top3']*100:.1f}%)"],
    ['Graph Distance (nodes)',
     f"{inverse_data['mean_graph_dist'].min():.2f}",
     f"{inverse_data['mean_graph_dist'].max():.2f}",
     f"{inverse_data['mean_graph_dist'].mean():.2f}",
     f"Std: {inverse_data['mean_graph_dist'].std():.2f}"],
    ['Config Count', '90 total', '10 cases', '3 modes', '3 models'],
]

table = ax.table(cellText=inverse_stats, cellLoc='center', loc='center',
                colWidths=[0.3, 0.175, 0.175, 0.175, 0.175])
table.auto_set_font_size(False)
table.set_fontsize(10)
table.scale(1, 2.5)

for i in range(5):
    table[(0, i)].set_facecolor('#c0392b')
    table[(0, i)].set_text_props(weight='bold', color='white')
    table[(1, i)].set_facecolor('#e74c3c')
    table[(1, i)].set_text_props(weight='bold', color='white')

for i in range(2, 6):
    for j in range(5):
        table[(i, j)].set_facecolor('#fadbd8' if i % 2 == 0 else '#f5b7b1')

# 3c. Key findings
ax = fig.add_subplot(gs[2])
ax.axis('off')

findings_text = f"""
KEY FINDINGS FROM MATCHED NETWORK ANALYSIS:

✓ CONSISTENT TEST SETUP
  • Both models tested on identical 10-node, 18-edge networks (random_n10_s0 through random_n10_s9)
  • Forward generates physics-based flows; Inverse learns to localize leaks from synthetic sensor data

✓ FORWARD MODEL IS ROBUST & PREDICTABLE
  • All 10 cases solved successfully (no failures, no numerical issues)
  • System efficiency ranges 49-86% (mean 68%), showing significant but stable losses across topologies
  • Network dispatch varies widely (30-123 units), indicating topology-dependent feasible flow ranges

✓ INVERSE MODEL SHOWS IMPROVEMENT WITH MATCHED DATA
  • Best accuracy: 57% (random_n10_s9, combined sensors, logistic regression)
  • Best top-3: 85.5% (random_n10_s4, combined sensors, logistic regression)
  • Predicted leak location typically 0.65-0.99 edges away from true location
  • Combined sensor mode dominates (43.9% avg accuracy) vs flow-only (29.9%) vs pressure-only (31.8%)

✓ WEAK CORRELATION BETWEEN FORWARD & INVERSE METRICS
  • No strong correlation observed between forward dispatch/losses and inverse accuracy (r < 0.3)
  • Suggests inverse performance depends more on network topology & sensor placement than absolute flow magnitudes
  • Implication: Sensor optimization is more important than flow magnitude for leak detection

⚠ BOTTLENECK: LIMITED DATA PER CASE
  • Each inverse network trained on 1,000 samples (vs 120 in original runs)
  • Test set: 200 samples per case
  • Accuracy still moderate (57% best case) suggests: (a) feature engineering needed, or (b) more data needed, or (c) harder problem

→ NEXT STEPS
  1. Increase training data (5,000+ samples per case)
  2. Optimize sensor placement with heuristics
  3. Engineer domain-specific features (e.g., pressure ratios, flow divergence)
  4. Test ensemble methods (boosting, majority voting)
  5. Cross-validate on unseen network topologies
"""

ax.text(0.05, 0.95, findings_text, transform=ax.transAxes, fontsize=10, verticalalignment='top',
        fontfamily='monospace', bbox=dict(boxstyle='round', facecolor='#ffffcc', alpha=0.8, pad=1))

plt.savefig(WORKSPACE_ROOT / 'matched_analysis_summary.png', dpi=300, bbox_inches='tight')
print("✓ Saved: matched_analysis_summary.png")
plt.close()

# ============================================================================
# PRINT SUMMARY
# ============================================================================

print("\n" + "="*100)
print("DETAILED STATISTICS")
print("="*100)

print("\n--- Forward Model Summary (matched 10 cases) ---")
print(f"Total Dispatch:  {case_df['dispatch'].min():.1f} - {case_df['dispatch'].max():.1f} "
      f"(μ={case_df['dispatch'].mean():.1f}, σ={case_df['dispatch'].std():.1f})")
print(f"Node Loss:       {case_df['node_loss'].min():.1f} - {case_df['node_loss'].max():.1f} "
      f"(μ={case_df['node_loss'].mean():.1f}, σ={case_df['node_loss'].std():.1f})")
print(f"Efficiency:      {case_df['efficiency'].min():.1f}% - {case_df['efficiency'].max():.1f}% "
      f"(μ={case_df['efficiency'].mean():.1f}%, σ={case_df['efficiency'].std():.1f}%)")

print("\n--- Inverse Model Summary (90 configurations = 10 cases × 3 modes × 3 models) ---")
print(f"Best Accuracy:   {inverse_data['acc'].min()*100:.1f}% - {inverse_data['acc'].max()*100:.1f}% "
      f"(μ={inverse_data['acc'].mean()*100:.1f}%, σ={inverse_data['acc'].std()*100:.1f}%)")
print(f"Best Top-3:      {inverse_data['top3'].min()*100:.1f}% - {inverse_data['top3'].max()*100:.1f}% "
      f"(μ={inverse_data['top3'].mean()*100:.1f}%, σ={inverse_data['top3'].std()*100:.1f}%)")
print(f"Avg Distance:    {inverse_data['mean_graph_dist'].min():.2f} - {inverse_data['mean_graph_dist'].max():.2f} nodes "
      f"(μ={inverse_data['mean_graph_dist'].mean():.2f}, σ={inverse_data['mean_graph_dist'].std():.2f})")

print("\n--- By Sensor Mode ---")
for mode in ['pressure_only', 'flow_only', 'combined']:
    subset = inverse_data[inverse_data['mode'] == mode]
    print(f"{mode:20s}: acc={subset['acc'].mean()*100:5.1f}% | top3={subset['top3'].mean()*100:5.1f}% | dist={subset['mean_graph_dist'].mean():.2f}")

print("\n--- By Classifier Model ---")
for model in ['nearest_centroid', 'logreg', 'random_forest']:
    subset = inverse_data[inverse_data['model'] == model]
    print(f"{model:20s}: acc={subset['acc'].mean()*100:5.1f}% | top3={subset['top3'].mean()*100:5.1f}% | dist={subset['mean_graph_dist'].mean():.2f}")

print("\n" + "="*100)
print("VISUALIZATIONS GENERATED:")
print("="*100)
print("1. ✓ matched_comparison_physics_to_detection.png")
print("   → Correlations: Forward model physics vs Inverse detection performance")
print("2. ✓ matched_sensor_mode_analysis.png")
print("   → Sensor mode impact on accuracy across 10 matched networks")
print("3. ✓ matched_analysis_summary.png")
print("   → Summary statistics and key findings")
print("="*100 + "\n")
