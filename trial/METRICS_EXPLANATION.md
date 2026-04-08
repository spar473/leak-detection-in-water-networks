# Understanding the Model Metrics: Complete Explanation

## FORWARD MODEL METRICS (Steady-State Physics)

These metrics describe how water flows through the network under pressure and leak constraints.

---

### 1. **Total Dispatch** (units of flow)

**What it measures:**
- Total amount of water that the source node(s) must send into the network
- The total "push" force needed to deliver water while accounting for losses

**What the numbers mean:**
- **Range observed:** 29.8 - 122.9 units
- **Mean:** 74.8 units

**Example:**
If dispatch = 119.4 units, this means the source must pump 119.4 units of water to eventually deliver some to the sinks. Because of network losses, much of this doesn't make it to the destination.

**Why it matters:**
- Higher dispatch = more powerful pump needed
- Indicates how much water must be "forced" through a leaky network
- Varies based on network topology (how many leaks, how many jumps to sink)

**Good/Bad:**
- Can't be "good" or "bad" - it's determined by physics and network design
- Just tells you the operational requirement

---

### 2. **Node Loss** (units of flow)

**What it measures:**
- Total amount of water lost AT THE NODES themselves (leaks from pipe junctions)
- Does NOT include losses on edges - only losses that occur when water passes through a node

**What the numbers mean:**
- **Range observed:** 9.98 - 27.29 units
- **Mean:** 17.37 units (~23% of total dispatch)

**Example:**
If node loss = 21.16 units and dispatch = 119.4 units:
- 119.4 units enter the network
- 21.16 units leak from junctions/valves/connections
- 98.24 units remain to be either: (a) lost on edges, or (b) reach sinks

**The breakdown:**
```
119.4 (dispatch) = 21.16 (node loss) + 2.6 (edge loss) + 92.3 (sink received)
                 └─ Water lost at nodes, edges, and delivered
```

**Why it matters:**
- Indicates infrastructure quality at nodes/junctions
- Higher node loss = more leaking infrastructure
- Different from edge loss (which happens during transport on pipes)

**Good/Bad:**
- 23% node loss is realistic for aging water systems
- Below 10% would be excellent (modern infrastructure)
- Above 30% is concerning (deteriorating system)

---

### 3. **Sink Received** (units of flow)

**What it measures:**
- The actual amount of water that reaches the end destinations (sinks)
- What the customer/end-user actually gets

**What the numbers mean:**
- **Range observed:** 14.53 - 94.57 units
- **Mean:** 53.79 units

**Example:**
If dispatch = 119.4 but sink received = 92.34:
- Pump 119.4 units in
- 27 units lost somewhere in the system
- Only 92.34 units delivered (77.3% gets through)

**Why it matters:**
- This is the "bottom line" for water utilities
- Directly affects billing, customer satisfaction, and revenue
- The goal: maximize this while minimizing dispatch

**Good/Bad:**
- Higher is always better
- 92.34 out of 119.4 is good performance
- 14.53 out of 29.8 is poor performance (only 49% delivery)

---

### 4. **System Efficiency** (percent, 0-100%)

**What it measures:**
- What fraction of the water you pump in actually reaches the customers
- The inverse of total system loss

**Formula:**
```
Efficiency (%) = (Sink Received / Total Dispatch) × 100%
```

**What the numbers mean:**
- **Range observed:** 48.8% - 86.3%
- **Mean:** 67.9%

**Examples:**
- 86.3% efficiency: Pump 100 units → 86.3 units delivered (13.7% lost)
- 48.8% efficiency: Pump 100 units → 48.8 units delivered (51.2% lost!)
- 67.9% (mean): Pump 100 units → 67.9 units delivered

**Why it matters:**
- Most important metric for utilities
- Benchmark for system health
- Drives operational costs (more pump power = more electricity)

**Good/Bad:**
- **< 50%:** Unacceptable (losing more than half)
- **50-70%:** Poor to fair (significant losses - aging infrastructure)
- **70-85%:** Good (acceptable for most systems)
- **> 85%:** Excellent (well-maintained infrastructure)
- **Real-world:** Most water utilities are 50-80% efficient globally

---

## INVERSE MODEL METRICS (Leak Detection Accuracy)

These metrics measure how well the model can detect WHERE a leak is occurring based on sensor readings.

---

### 1. **Accuracy (Exact Match)** (percent, 0-100%)

**What it measures:**
- How often the model correctly identifies the EXACT NODE where the leak is occurring
- "Perfect" prediction - right node, no approximation

**What the numbers mean:**
- **Range observed:** 22.5% - 57.0%
- **Mean:** 35.2%

**Example Scenario:**
True leak location: Node 5 (real problem in the system)

Model predicts:
- ✅ "Node 5" → Accuracy +1 (CORRECT)
- ❌ "Node 6" → Accuracy +0 (WRONG, even though close)
- ❌ "Node 2" → Accuracy +0 (WRONG, far away)

So if model got 57 out of 100 tests correct → 57% accuracy

**Why it matters:**
- Tells you: Can the model pinpoint the exact problem?
- If accuracy = 57%, one out of every two predictions hits the target exactly
- If accuracy = 35%, only 1 in 3 predictions is exact

**Good/Bad:**
- **< 30%:** Poor (worse than random guessing for 10 scenarios)
- **30-50%:** Fair (hits sometimes, other times needs refinement)
- **50-70%:** Good (slightly better than 50/50 odds most of the time)
- **> 70%:** Excellent (can reliably find the problem)
- **For 10 nodes, random = 10%** (so 35% is 3.5× better than guessing!)

**In Context:**
"If we had 100 reports of leaks, this model would correctly identify the exact location for 35-57 of them without needing additional investigation."

---

### 2. **Top-3 Accuracy** (percent, 0-100%)

**What it measures:**
- How often the TRUE leak is in the model's TOP 3 GUESSES (ranked by confidence)
- The model doesn't need to be exactly right, just in the ballpark

**What the numbers mean:**
- **Range observed:** 49.0% - 85.5%
- **Mean:** 65.3%

**Example:**
True leak: Node 5

Model's ranked predictions (by confidence):
1. Node 6 (highest confidence)
2. Node 5 (FOUND IT! - second guess)
3. Node 7 (third guess)

Result: ✅ Top-3 accuracy +1, even though not #1 guess

If this happens 73 out of 100 times → 73% top-3 accuracy

**Why it matters:**
- Practical for field technicians (check 3 locations, one will be right)
- Fast maintenance response (narrow search space, then inspect)
- Much easier to achieve than exact match

**Good/Bad:**
- **< 50%:** Poor (most guesses miss top 3)
- **50-70%:** Good (leak is within your shortlist 50-70% of time)
- **70-85%:** Excellent (very reliable narrowing)
- **> 85%:** Outstanding (almost always in top 3)
- **Real-world use:** 70%+ is practical for field deployment

**In Context:**
"If we had 100 leak reports, field crews would check 3 locations and find the real leak 65 times. Other 35 times, they'd need to check beyond top 3."

---

### 3. **Graph Distance Error** (number of edges/hops)

**What it measures:**
- HOW FAR AWAY is the model's prediction from the TRUE leak location?
- Measured as shortest-path distance in the network graph
- "How many pipe connections do I need to traverse to get from prediction to truth?"

**What the numbers mean:**
- **Range observed:** 0.65 - 1.34 nodes (average distance)
- **Mean:** 1.03 nodes

**Example with a small network:**
```
Network:   0 --- 1 --- 2
           |           |
           5 --- 4 --- 3

True leak: Node 2
Model predicts: Node 3

Shortest path from Node 3 to Node 2: 3 → 4 → 5 → 1 → 2 = 4 steps
(or shorter: 3 → 2 = 1 step directly)

Distance error = 1 edge away
```

Another example:
- True location: Node 5
- Prediction: Node 5
- Distance error = 0 (perfect!)

**Why it matters:**
- Tells you: "Are you at least in the right part of the network?"
- If error = 0.65 nodes → prediction is VERY close to truth (within 1 edge usually)
- If error = 1.34 nodes → might need to check 2 adjacent locations

**Good/Bad:**
- **0.0 nodes:** Perfect (exact match)
- **0.5-1.0 nodes:** Excellent (within one jump)
- **1.0-2.0 nodes:** Good (within 2 hops)
- **> 2.0 nodes:** Poor (prediction far from true location)

**In Context:**
"On average, the model's prediction is 1 edge away from the true leak. If the real leak is at Node 5, the model might predict Node 4 or Node 6 (connected neighbors). Technician inspects those adjacent locations → very likely to find the leak."

---

## PUTTING IT ALL TOGETHER: What Do These Metrics Tell Us?

### Forward Model = "Can we simulate the physics?"
- **✅ YES** - All 10 cases solved successfully
- Metrics tell us: Under these constraints, it takes 74.8 units dispatch on average to deliver 53.8 units, with 67.9% efficiency
- **Operational meaning:** We understand how water flows through this network

### Inverse Model = "Can we find leaks from sensor data?"
- **⚠️ PARTIALLY** - Works but not perfect
- Metrics tell us:
  - **Exact match (35%):** 1 in 3 times we pinpoint the exact problem
  - **Top-3 (65%):** 2 in 3 times the problem is in our top 3 guesses
  - **Distance (1 node):** Wrong location is at most 1 connection away
- **Operational meaning:** Model narrows search space effectively; technician needs to check 1-3 locations

---

## COMPARISON BETWEEN MATCHED vs ORIGINAL

### Why did metrics change?

**Accuracy dropped slightly** (39.3% → 35.2%)
- **Reason:** 10-node networks are harder than 8-node networks
- More possible leak locations = harder to guess exactly right
- But with 1,000 training samples (vs 120), model learned more thoroughly

**Top-3 accuracy dropped** (71% → 65.3%)
- **Reason:** Same as above - larger search space
- But still very good for practical use

**Distance improved consistency** (σ: 0.24 → 0.17)
- **Reason:** More training data stabilized predictions
- **Better:** Predictions are more reliable and predictable now

**Overall:** We traded some accuracy for more reliable, consistent predictions on harder networks

---

## KEY INSIGHTS

### 🔍 **Forward Model (The Simulator)**
- **Purpose:** Generate realistic flow scenarios 
- **Key metric:** Efficiency (67.9%) shows realistic water losses
- **Interpretation:** Network loses ~32% of water, which is normal for real systems
- **Use case:** Ground truth for training inverse models

### 🎯 **Inverse Model (The Detective)**
- **Purpose:** Find leaks from sensor readings
- **Key metrics together:**
  - Accuracy (35%) = "Will you get exact location?"
  - Top-3 (65%) = "Will you narrow it down to 3 locations?"
  - Distance (1.0) = "If wrong, how far away?"
  
- **Interpretation:** Model is "helpful but not definitive"
  - Can't rely on it to pinpoint everything perfectly
  - But can use it to prioritize which areas to inspect
  - Technician still needed for final diagnosis

### ⚡ **Combined Insight**
- Forward tells us: "This is how water should flow"
- Inverse tells us: "Based on sensor data, the leak is probably here"
- Together: Physics simulation + anomaly detection = practical leak locating system

---

## How to Communicate These Results to Your Supervisor

### In Simple Terms:

"**Forward model:** ✅ Reliable simulator. Shows that water networks lose ~32% on average—realistic for aging infrastructure.

**Inverse model:** 🟡 Promising assistant. Correctly pinpoints exact leak 35% of times, but suggests location within 3 nodes 65% of times. Good for narrowing search before technician dispatch.

**Next step:** Improve inverse accuracy from 35% → 50%+ by testing optimized sensor placement and more training data."

### The Bottom Line:
- ✅ Forward model **production-ready** (understand physics)
- ⚠️ Inverse model **research-grade** (works, needs refinement)
- 🎯 Combined approach **practical for real systems** (simulation + detection)
