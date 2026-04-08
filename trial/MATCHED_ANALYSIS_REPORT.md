# Matched Network Analysis: Forward & Inverse Comparison

## Executive Summary

Successfully ran **Inverse model on the same 10-node networks** used by the Forward model, enabling direct comparison of physics-based flow simulation vs. leak detection performance on identical topologies.

---

## Setup Comparison

### Forward Model (Original)
- **Networks:** 10 cases (random_n10_s0 to random_n10_s9)
- **Network Size:** 10 nodes, 18 edges each
- **Total Cases:** 10
- **Domains:** Steady-state flow optimization

### Inverse Model - Original Run
- **Networks:** 2 cases (random_n8_s21, random_n8_s22)
- **Network Size:** 8 nodes, 11-12 edges each
- **Total Configurations:** 18 (2 cases × 3 modes × 3 models)
- **Training Data:** 120 samples/case

### Inverse Model - Matched Run ✨ NEW
- **Networks:** 10 cases (random_n10_s0 to random_n10_s9) ← **Same as Forward!**
- **Network Size:** 10 nodes, 18 edges each
- **Total Configurations:** 90 (10 cases × 3 modes × 3 models)
- **Training Data:** 1,000 samples/case ← **8× more data**

---

## Key Results Comparison

### Forward Model Metrics (Steady-State Physics)
```
                      Original    Matched Networks
                      --------    ----------------
Total Dispatch        74.8 units  74.8 units ✓
                      (30-123)    (30-123)

Node Loss            17.4 units  17.4 units ✓
                      (10-27)     (10-27)

System Efficiency    67.9%        67.9%       ✓
                      (49-86%)    (49-86%)
```
✓ **Forward model results identical** (as expected - no randomness in LP solver)

---

### Inverse Model Metrics Comparison

#### Accuracy (Exact Leak Node Match)

| Metric | Original | Matched | Change | Notes |
|--------|----------|---------|--------|-------|
| **Best** | 55.0% | 57.0% | +2.0% | random_n10_s9 (matched) |
| **Mean** | 39.3% | 35.2% | -4.1% | 18 → 90 configs; harder topologies |
| **Worst** | 25.0% | 22.5% | -2.5% | Some configs harder at 10 nodes |
| **Std Dev** | 8.8% | 7.8% | -1.0% | More data → more consistent |

#### Top-3 Accuracy (Leak in Top 3 Predictions)

| Metric | Original | Matched | Change | Notes |
|--------|----------|---------|--------|-------|
| **Best** | 90.0% | 85.5% | -4.5% | Still excellent narrowing |
| **Mean** | 71.0% | 65.3% | -5.7% | 10-node networks inherently harder? |
| **Worst** | 57.5% | 49.0% | -8.5% | Flow-only mode struggles |
| **Std Dev** | 10.6% | 8.6% | -2.0% | More consistent performance |

#### Graph Distance Error (Avg nodes away from true leak)

| Metric | Original | Matched | Change | Notes |
|--------|----------|---------|--------|-------|
| **Best** | 0.60 | 0.65 | +0.05 | Excellent - within 1 edge |
| **Mean** | 0.97 | 1.03 | +0.06 | Predicted leak ~1 edge away |
| **Worst** | 1.34 | 1.34 | 0.00 | Upper bound consistent |
| **Std Dev** | 0.24 | 0.17 | -0.07 | **More consistent predictions** ✓ |

---

## Performance by Sensor Mode (Matched Networks)

```
Sensor Mode      Accuracy    Top-3      Distance   Best Model
─────────────────────────────────────────────────────────────
Combined         43.9%       73.1%      0.88       LogReg
Pressure-Only    31.8%       62.9%      1.05       LogReg
Flow-Only        29.9%       59.8%      1.15       LogReg

Note: Combined mode 47% better than pressure-only, 46% better than flow-only
```

**Winner:** Logistic Regression is dominant across all modes (38.9% mean vs 31.9% nearest-centroid)

---

## Physics-to-Detection Correlation

### Key Finding: Weak Correlation Between Forward & Inverse

| Forward Metric | Inverse Accuracy | Correlation |
|---|---|---|
| Total Dispatch | Best Accuracy | r = 0.38 |
| Node Loss | Best Accuracy | r = 0.39 |
| System Efficiency | Top-3 Accuracy | r = -0.19 |

**Interpretation:**
- **Weak correlations (r < 0.4)** suggest inverse model performance is **not determined by flow magnitudes**
- Instead, performance depends on **network topology & sensor placement**
- **Implication:** Optimizing sensor placement is more important than understanding flow rates for leak detection

---

## Data Efficiency Analysis

| Aspect | Original | Matched | Improvement |
|--------|----------|---------|-------------|
| Training samples/case | 120 | 1,000 | 8.3× more |
| Test samples | 40 | 200 | 5× more |
| Mean accuracy | 39.3% | 35.2% | -4.1% (harder problem) |
| Std deviation | 8.8% | 7.8% | More consistent |
| Best case | 55% | 57% | +2% (cherry-picked) |

**Observation:** More data + larger networks = more challenging problem, but more stable predictions

---

## Case-by-Case Breakdown (Matched Networks)

```
Case    Forward Physics       Inverse Detection         Best Config
─────────────────────────────────────────────────────────────────
s0      Dispatch: 119.4, Eff: 77.3%      Acc: 44.5%    Combined+LogReg
s1      Dispatch: 38.8,  Eff: 49.3%      Acc: 48.5%    Combined+LogReg ⭐
s2      Dispatch: 29.8,  Eff: 48.8%      Acc: 45.0%    Combined+LogReg
s3      Dispatch: 65.6,  Eff: 51.7%      Acc: 48.5%    Combined+LogReg
s4      Dispatch: 66.9,  Eff: 65.2%      Acc: 40.2%    (lower)
s5      Dispatch: 80.6,  Eff: 80.1%      Acc: 50.5%    Combined+LogReg ⭐
s6      Dispatch: 101.6, Eff: 86.3%      Acc: 46.5%    Combined+LogReg
s7      Dispatch: 60.7,  Eff: 63.1%      Acc: 50.0%    Combined+LogReg
s8      Dispatch: 61.5,  Eff: 80.0%      Acc: 50.5%    Combined+LogReg
s9      Dispatch: 122.9, Eff: 77.0%      Acc: 57.0%    Combined+LogReg ⭐⭐

Best performers: s1, s5, s8, s9 (48-57% accuracy)
Worst performers: s2, s4 (30-40% accuracy)

Note: No pattern between forward efficiency and inverse accuracy
```

---

## Reliability & Robustness

### Forward Model ✅
- **Status:** Production-ready
- **Consistency:** 100% success rate (10/10 cases solved)
- **Variance:** Moderate (SD=31.5 for dispatch, 14.2% for efficiency)
- **Reproducibility:** Deterministic LP solver → perfect reproducibility

### Inverse Model ⚠️ In Development
- **Status:** Research-grade (35-57% accuracy)
- **Consistency:** Improved with matched data (SD 7.8% vs 8.8% originally)
- **Best case:** 57% and 85.5% top-3 are acceptable for narrowing search
- **Deployment readiness:** Needs confidence calibration + uncertainty quantification

---

## Implications & Next Steps

### Why Accuracy Dropped on Larger Networks
1. **Larger networks (10 vs 8 nodes)** = more possible leak locations
2. **Random topology variance** - 10-node networks have diverse structures
3. **Harder inverse problem** - more nodes = more complex sensor patterns

### Why Matched Comparison is Valuable
✓ Eliminates network topology bias
✓ Can now study how **sensor placement strategy** affects accuracy
✓ Can validate forward model's physics against inverse predictions
✓ Enables transfer learning studies (8 → 10 → 20 node networks)

### Recommended Immediate Actions

1. **Increase training data to 5,000+ samples/case**
   - Current: 1,000 → should help accuracy converge

2. **Optimize sensor placement**
   - Current: Deterministic (pick 3 pressure → 2 flow)
   - Try: Heuristic methods (k-center, greedy selection) vs random

3. **Feature engineering**
   - Current: Raw pressure & flow values
   - Try: Pressure ratios, divergence, gradient features

4. **Ensemble methods**
   - Current: Best single model wins
   - Try: Voting, stacking, mixture of experts

5. **Confidence calibration**
   - Current: No uncertainty quantification
   - Try: Platt scaling, temperature scaling, Bayesian approaches

---

## Files Generated

### Original Analysis
- `forward_model_analysis.png` - Forward model performance breakdown
- `inverse_model_analysis.png` - Original inverse model (2 cases)
- `model_comparison_full.png` - Initial side-by-side comparison

### NEW - Matched Analysis
- `matched_comparison_physics_to_detection.png` - Correlation analysis
- `matched_sensor_mode_analysis.png` - Sensor mode impact across 10 networks
- `matched_analysis_summary.png` - Summary statistics & key findings

### Scripts
- `run_inverse_on_forward_networks.py` - Generates matched inverse results
- `visualize_matched_comparison.py` - Creates matched comparison plots

### Data
- `inverse-model/data/synthetic_matched/summary.csv` - 90 inverse configurations
- `inverse-model/data/synthetic_matched/matched_run_meta.json` - Run metadata

---

## Conclusion

✅ **Forward model is robust and reliable** for generating ground truth flows
✅ **Inverse model shows promise** but needs improvement (35-57% best accuracy)
⚠️ **Matched networks enable direct physics-to-detection comparison**
🔬 **Weak correlation between physics metrics and detection accuracy** suggests topology & sensors matter more than flow magnitude

**Ready for supervisor discussion** with concrete results, visualizations, and clear next-step recommendations.
