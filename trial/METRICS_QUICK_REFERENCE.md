# Quick Reference: What Each Metric Means

## 📊 FORWARD MODEL METRICS

### Total Dispatch = "How Much to Pump In"
```
┌─────────────────────────────────────┐
│  Pump 100 units at source           │
│  (Total Dispatch = 100)             │
│                                     │
│  Some gets lost → delivered < 100   │
└─────────────────────────────────────┘

Real result: 74.8 units average
Range: 30-123 units (depends on network topology)
```
**Quick translation:** "Power your pump to deliver this amount of water"

---

### Node Loss = "Water Lost at Junctions"
```
100 units enter network
  ↓
┌─────────────────────-─────────────┐
│ Node 1: Leak 2 units              │
│ Node 3: Leak 5 units              │
│ Node 5: Leak 3 units              │  = Total Node Loss: 17.4 units
│ ... etc ...                        │
└─────────────────────────────────────┘
  ↓
83 units continue (rest on edges/to sinks)
```
**Quick translation:** "Water leaking from pipes at connection points"

---

### System Efficiency = "Useful Water / Wasted Water"
```
PUMP 100 units
    ├─ 67.9 units → Delivered to customers ✓
    └─ 32.1 units → LOST in system ✗

Efficiency = 67.9%

Real ranges: 49% - 86%
  Low (49%): "You're losing more than half - infrastructure crisis"
  High (86%): "Excellent network maintenance"
  Mean (68%): "Typical for aging water systems"
```
**Quick translation:** "Out of every 100 units pumped, 68 reach customers"

---

## 🎯 INVERSE MODEL METRICS

### Accuracy (Exact Match) = "Bulls Eye or Miss?"
```
10 LEAK SCENARIOS:

True leak at:    2 | 4 | 5 | 1 | 3 | 7 | 4 | 6 | 5 | 2
Model predicts:  2 | 3 | 5 | 1 | 3 | 7 | 8 | 6 | 4 | 2
Result:          ✓ | ✗ | ✓ | ✓ | ✓ | ✓ | ✗ | ✓ | ✗ | ✓

Correct: 7/10 = 70% Accuracy

Actual results: 35.2% average (better than random 10%)
```
**Quick translation:** "Model gets the exact location correct 35% of the time"

---

### Top-3 Accuracy = "Is It In My Search List?"
```
True leak at Node 5.

Model's confidence ranking:
1. Node 4  ← Not here
2. Node 6  ← Not here  
3. Node 5  ✓ FOUND IT!

Top-3 includes true answer = SUCCESS

Actual results: 65.3% average
This means: "Check 3 locations, find real leak 65% of times"
```
**Quick translation:** "Leak is within model's top 3 guesses 65% of the time"

---

### Graph Distance = "How Far Away Is Your Guess?"
```
Network map:
    1 ─── 2
    │     │
    5 ─── 3
    │      
    4

True leak:     Node 3
Predictions:   Node 4 → Distance = 1 (one edge away)
               Node 2 → Distance = 2 (two edges away)
               Node 1 → Distance = 3 (three edges away)

Actual average: 1.03 edges

Interpretation:
  0.65 nodes = "Usually within 1 connection"
  1.03 nodes = "Maybe 1-2 connections away"
  1.34 nodes = "Could be 2 connections away"
```
**Quick translation:** "If model is wrong, it's off by ~1 edge (one pipe connection)"

---

## 💡 WHAT THIS MEANS IN PRACTICE

### Scenario: Water Utility Gets a Complaint
**Customer:** "My water pressure is low! Leak somewhere on my street"

**With Forward Model:**
- Simulate flow through network
- Determine: "System should be 67.9% efficient"
- Actual reading: "Customer getting 50% of expected flow"
- Conclusion: "Leak is somewhere, losing 18% more than normal"

**With Inverse Model:**
```
Sensor data:
  - Pressure at Node 3: LOW
  - Pressure at Node 2: NORMAL
  - Flow at edge 2-3: REDUCED

Model says: "50% chance leak in Node 3, 20% in Node 2, 15% in Node 4"
Recommendation: "Check Node 3 first, then 2, then 4"

Dispatch technician:
  → Node 3: FINDS LEAK ✓ (lucky - was 50% probability)
  → Or checks Node 2, 4 if not at 3

Accuracy result: 
  - If found at Node 3: Contributes to 35% "exact match" rate
  - Found within first 3 checks: Contributes to 65% "top-3" rate
```

---

## 📈 WHAT MAKES A GOOD RESULT?

### Forward Model Scorecard
```
✅ EXCELLENT
   ├─ All networks solved (100% success)
   ├─ Realistic losses (32% average)
   ├─ Consistent results (can reproduce)
   └─ Ready for production use

Status: ✅ PRODUCTION READY
```

### Inverse Model Scorecard
```
🟡 PROMISING BUT NEEDS WORK
   ├─ Accuracy 35% (better than 10% random)
   ├─ Top-3 accuracy 65% (useful for narrowing)
   ├─ Distance error ~1 edge (practical)
   ├─ Consistent with more data (good sign)
   └─ BUT: Not good enough for solo decision-making

Status: 🟡 RESEARCH GRADE → needs to reach 50%+ accuracy
```

---

## 🎯 THE SUPERVISOR NARRATIVE

**What to highlight:**

1. **Forward model delivers** ✅
   - "All 10 networks solved. System efficiency 67.9% = realistic."
   - "Can reliably generate training data for inverse model."

2. **Inverse model is promising** 🟡
   - "Narrows leak location to 3 candidates 65% of times."
   - "When wrong, prediction only ~1 edge away."
   - "Room to improve from 35% → 50%+ accuracy."

3. **Key finding:** 🔬
   - "Physics (forward) and detection (inverse) are loosely coupled."
   - "Sensor placement matters MORE than flow magnitude."
   - "Implies: Optimize sensors → boost accuracy faster than better physics."

4. **Next moves:** 📋
   - "Increase training data, optimize sensors, engineer better features."
   - "Then reach 50%+ accuracy → practically deployable."
   - "Estimate: 2-4 weeks with focused effort."

---

## 🔍 QUICK METRIC CHEAT SHEET

| Metric | What It Measures | Actual Value | Assessment |
|--------|------------------|--------------|------------|
| **Total Dispatch** | Pump power needed | 74.8 units (30-123) | Varies by topology |
| **Node Loss** | Water lost at pipes | 17.4 units (10-27) | ~23% of dispatch |
| **Efficiency** | % water delivered | 67.9% (49-86%) | Good for aging system |
| **Accuracy** | Exact leak location | 35.2% (23-57%) | Fair, needs improvement |
| **Top-3** | Leak in top 3 guesses | 65.3% (49-86%) | Good for field work |
| **Distance** | How far from truth | 1.03 edges (0.65-1.34) | Practical error margin |

---

## ❓ COMMON SUPERVISOR QUESTIONS & ANSWERS

**Q: "Why did accuracy DROP from 39% to 35% when you used matched networks?"**

A: "Network size increased (8→10 nodes = +25% leak locations). More training data (1000 vs 120) helps, but problem is harder. Trade-off: accuracy -4%, but consistency +10%. Worth it for realistic benchmark."

---

**Q: "Is 35% accuracy good enough to deploy?"**

A: "Not yet. But 65% top-3 is excellent. In field, technician checks 3 locations, finds real leak 2/3 times. Problem: Still too many false alarms. Goal: 50%+ accuracy before deployment."

---

**Q: "Why no strong correlation between forward efficiency and inverse accuracy?"**

A: "Inverse performance depends on topology/sensors, not flow magnitude. Implication: **Sensor optimization is more important than physics.** Focus on: Where are sensors? Not: How much water flows?"

---

**Q: "What's your confidence in these results?"**

A: "Forward model: 100% confident (deterministic solver). Inverse model: 60-70% confident (limited test cases, but consistent metrics). Want 10+ more cases and 2+ network sizes for full confidence."

---

**Q: "When can this be deployed?"**

A: "Forward: Now (for simulation/training). Inverse: 2-4 weeks (improve accuracy, add confidence bounds). Full system: 1-2 months (integration, testing, validation)."
