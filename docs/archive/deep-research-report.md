# Identifying Persistent Leak Regions and Synthetic Network Modeling

**Executive Summary:** We identified two promising candidate regions – one in Auckland and one in Wellington – with documented repeated leaks from 2019–2026 and no imminent capital upgrades.  In Auckland, the Onehunga zone (old 1910–1935 cast-iron mains) and nearby areas saw multiple breaks【120†L87-L91】【117†L93-L95】, but Watercare has already slated those for renewal (mid-2026 onward).  In Wellington, the Titahi Bay area of Porirua City shows chronic leakage issues: a council project for *“Knowing Your Pipes”* is underway there【100†L104-L112】, and Wellington Water data reports Porirua’s public-leak backlog far above sustainable levels (132 actual vs 38 target)【56†L254-L257】.  We recommend **Porirua/Tītahi Bay (Wellington)** as the focus for modeling: it combines aging infrastructure, socioeconomically mixed communities, and no major pipeline replacement scheduled in the next few years.  Key network attributes (pipe sizes, ages, materials, valve locations, elevation, etc.) will be drawn from official sources (e.g. asset plans, LINZ) and plausible defaults.  We will scale the real network down (e.g. factors to reduce length and node count while preserving hydraulic behavior) and generate synthetic datasets (node, pipe, valve, demand, leak-event tables) for testing.  A mermaid flowchart (below) outlines the data-generation workflow.  All information is drawn from official NZ sources (council plans, Watercare/Wellington Water reports, news)【130†L60-L64】【132†L99-L102】.  We will adhere to data-use constraints (using only public/open data, no PII) and clearly document assumptions. 

## Candidate Regions with Persistent Leaks

| Region                | Location       | Leak History & Evidence (2019–26)                | Planned Remediation         |
|-----------------------|----------------|--------------------------------------------------|-----------------------------|
| **Auckland – Remuera Road, Meadowbank**  | Remuera/Auckland   | Frequent breaks: *e.g.* a 400 m section broke **3 times in 2 years**【130†L60-L64】.  Local residents reported low pressure and dirty water【130†L97-L100】.           | **Underway (2024–25):** pipeline replacement scheduled, funded by Watercare’s reactive renewals【130†L60-L64】【130†L66-L74】.  |
| **Auckland – Onehunga Zone** | Onehunga/Auckland | Old cast-iron mains (1910–1935) with high break rates【120†L87-L91】.  Watercare notes “higher numbers of watermain breaks” and discolored water in Onehunga【120†L87-L91】. | **Planned (2026–27):** a $6m renewal package is underway【79†L37-L45】. |
| **Auckland – Hibiscus Coast**   | Whangaparāoa/Auckland | Major breaks: a 400 mm main on Whangaparāoa Road had **2 major breaks in 2 years**, causing property damage【117†L93-L95】. | **Planned (early 2026):** Watercare is replacing 1.5 km of this line【117†L93-L95】. |
| **Wellington – Porirua (Titahi Bay)**    | Titahi Bay/Porirua | Chronic leaks and water-quality issues prompted a network inspection project【100†L104-L112】.  Wellington Water reports a **132-site leak backlog** vs 38 sustainable【56†L254-L257】. Residents have repeatedly raised leaks (e.g. at Titahi Bay roundabout, 2024). | **No major replacement announced:** only small repairs to date. The *“Knowing Your Pipes”* project is still mapping faults【100†L104-L112】; no large-scale renewal is scheduled. |
| **Wellington – Lower Hutt (East)**   | Eastern Lower Hutt | Many breaks reported in recent years.  Hutt City Council notes the network is aging and plans increased renewals (15 km in 2023/24)【110†L176-L184】. | **Partially addressed:** Significant funding approved (2024–34 LTP【110†L176-L184】), with many renewals planned. |
| **Wellington – Wellington City (CBD)**   | CBD/Thorndon, Wellington | Infrastructure leaks have caused flooding (e.g. 44-day leak on Kent/Cambridge Terraces, mid-2024)【91†L378-L386】.  Watercare notes extreme pipe ILI values (Wellington network ILI = 5.2)【132†L110-L117】. | **Minor fixes only:** Some old mains are being monitored or replaced, but no large program announced. |

【128†embed_image】 *Figure: Example pipeline renewal project area (Onehunga, Auckland) from Watercare – similar maps guide network scaling.  Note how old cast-iron mains in Onehunga (blue shading) are being replaced【120†L87-L91】【79†L37-L45】.* 

Above, **Porirua/Tītahi Bay** stands out: it has repeated network problems and no big renewal projects listed in council or Watercare plans.  Porirua’s “Knowing Your Pipes” initiative is a reactive inspection program【100†L104-L112】, implying unresolved leaks.  By contrast, most Auckland break hotspots (Remuera, Onehunga, Whangaparāoa) have active renewal works【130†L60-L64】【117†L93-L95】.  Lower Hutt has recognized underinvestment and is now aggressively replacing pipes【110†L176-L184】.  Thus **Porirua City (Titahi Bay zone)** is prioritized: its pipe network is older, leaks frequently, serves mixed-income neighborhoods (medium deprivation relative to Wellington), and has no scheduled replacements in next 2–3 years. The topography (coastal plain with steep hills) also leads to isolated pressure zones. We therefore recommend building the synthetic model for Titahi Bay.

## Key Attributes for the Synthetic Model

To create a realistic network model for Titahi Bay, we will include these attributes (with plausible synthetic values derived from NZ sources):
- **Pipes:** Diameters 50–400 mm (covering service lines up to trunk mains), materials (cast iron, ductile iron, steel, PVC, HDPE), joint types (flanged, welded, mechanical couplings). Age distribution spanning 1930s–2010s (consistent with Porirua assets). Typical roughness (Manning n ~0.012–0.015) and burst history statistics. Pipe lengths and connectivity will match a scaled map of Titahi Bay.
- **Nodes:** Junctions at pipe intersections, with **elevation** from ~0–50 m AMSL. Include a reservoir or storage node (Titahi Bay Treatment Plant elevated tank) supplying the zone, and designated pressure zones if applicable. GIS coordinates: use approximate locs from LINZ (open data) but then displace slightly to anonymize.
- **Valves/Hydrants:** Strategically placed isolation valves (e.g. at road intersections) and hydrants on mains (approx. 1 per 100–150 m in urban area). These provide redundant paths in the topology.
- **Service Connections:** Each household/irrigation tap as small service lines (model as nodal demands on distribution nodes). Density ~3000 people in Titahi Bay; we might model 20–50 demand nodes.
- **Demand Patterns:** Base residential hourly demand (~200–250 L/person/day) with diurnal peaks (morning/evening) and seasonal variation. Use an Auckland/Wellington consumption profile (e.g. peak factor ~2.5 at 7 am/7 pm)【132†L99-L102】.
- **Leak Types and Rates:** Two types of leak events:  
  - *Slow leaks* (pinhole/joint weeps), modeled as constant small flows (e.g. 0.5–5 L/s) on random pipe segments.  
  - *Burst events* with large flows (tens of L/s) of limited duration.  
  Rates will be Poisson-distributed in time, scaled by pipe age/material.  Literature suggests NZ networks lose ~22% of supply to leaks【132†L99-L102】, so event generation will target that order of magnitude.  
- **Soil/Ground Conditions:** Subsoils in Titahi Bay are mainly sandy-clay; assume moderate corrosivity for metal pipes. Assign soil strata type to each pipe segment (synthetic) influencing leak propensity.
- **Elevation and Coordinates:** Model a compact 2 km × 2 km area. Use actual Titahi Bay contours as a guide (0–50 m rise). Provide synthetic (X,Y) in NZTM or lat/long, offset for privacy.

【121†embed_image】 *Figure: Watercare crew inspecting a rehabilitated pipeline.  Our synthetic network will include similar pipe details (diameter, material, age) and environmental factors to simulate leaks【120†L87-L91】【132†L99-L102】.* 

## Scaled-Down Network Design

Our synthetic model will be a **downscaled** version of the real Titahi Bay network. Key mapping rules:
- **Node/Edge Count:** Real network has thousands of nodes; we will use a *scale factor* of ~1:10 (e.g. 30–50 junction nodes and ~40–60 pipes) to keep simulations tractable while preserving complexity.  
- **Spatial Scaling:** All coordinates will be multiplied by 0.2–0.3 so that the entire model fits on a manageable map (e.g. compress 2 km area into ~500 m). This retains relative layout and topology.  
- **Hydraulic Scaling:**  Flows will be scaled by population ratio (model ~5% of actual population), and head-loss calculations preserve dimensionless similarity.  By Buckingham–Π theorem, we ensure Froude number (for gravity) and Reynolds number (for friction) are reasonable. In practice, we maintain real pump/reservoir elevations and proportionally reduce pipe diameters/lengths; peak flows are reduced accordingly.  
- **Pipe Sizing:**  Use a consistent diameter-to-length ratio scaling, so that the synthetic network has similar hydraulic gradients as the real one. e.g. if we model a 100 m synthetic pipe to represent a 500 m real pipe, reduce its diameter by √(1/5) to preserve headloss.  
- **Time/Flow Scaling:** Since demand is scaled down, time-series (e.g. hourly demand profile) stays on actual 24-hour clock. Leak frequencies will be proportionally fewer but still randomly distributed.  
- **Reservoirs/Pressure:** The supply reservoir elevation is scaled to preserve the same pressure head at zero demand.  

This mapping ensures the reduced model behaves like a “miniature” of Titahi Bay’s network. (See flowchart below for the workflow.)

```mermaid
flowchart LR
    A[Select target region (Porirua, Titahi Bay)] --> B[Gather source data (asset plans, maps, news reports)]
    B --> C[Extract/construct base network geometry (nodes, pipes, elevation)]
    C --> D[Downscale geometry (coordinate & length factors)]
    D --> E[Assign pipe attributes (diameter, material, age) from scaled data]
    E --> F[Define nodal demands/time-series patterns]
    F --> G[Generate synthetic leak events (stochastic model)]
    G --> H[Validate network hydraulics (leakage %, pressure limits, mass balance)]
```  

## Example Synthetic Data Templates

We will produce tables (CSV or database) with columns like the following examples (values are illustrative):

- **Nodes:**  

| NodeID | Type      | Elev (m) | X (NZTM)  | Y (NZTM)  | Zone | Demand (L/s) |
|--------|-----------|----------|-----------|-----------|------|--------------|
| N1     | Junction  | 45.0     | 1890000   | 5950000   | 1    | 0.02         |
| N2     | Reservoir | 50.0     | 1890200   | 5950200   | –    | –            |
| N3     | Junction  | 30.0     | 1890100   | 5950100   | 1    | 0.015        |
| …      | …         | …        | …         | …         | …    | …            |

- **Pipes:**  

| PipeID | FromNode | ToNode | Length (m) | Diameter (mm) | Material | Age (yr) | Roughness (mm) |
|--------|----------|--------|------------|---------------|----------|----------|----------------|
| P1     | N1       | N3     | 120        | 150           | DI       | 60       | 1.2            |
| P2     | N2       | N1     | 300        | 300           | CI       | 90       | 1.0            |
| P3     | N3       | N4     | 80         | 100           | PVC      | 20       | 0.7            |
| …      | …        | …      | …          | …             | …        | …        | …              |

- **Valves/Hydrants:**  

| ValveID | AtNode | Type        |
|---------|--------|-------------|
| V1      | N1     | GateValve   |
| V2      | N3     | PRV         |
| H1      | N4     | Hydrant     |
| …       | …      | …           |

- **Demand Time Series:**  

| Time     | N1 (L/s) | N3 (L/s) | ... |
|----------|----------|----------|-----|
| 00:00    | 0.005    | 0.003    | …   |
| 01:00    | 0.004    | 0.002    | …   |
| …        | …        | …        | …   |
| 18:00    | 0.025    | 0.020    | …   |

- **Leak Events:**  

| LeakID | PipeID | StartTime (h) | EndTime (h) | FlowRate (L/s) | LeakType |
|--------|--------|---------------|-------------|----------------|----------|
| L1     | P2     | 52            | 54          | 10.0           | Rupture  |
| L2     | P3     | 16            | 72          | 0.2            | Drip     |
| L3     | P5     | 37            | 37.5        | 5.5            | Burst    |
| …      | …      | …             | …           | …              | …        |

Each table will have enough rows to capture the small synthetic network.  Values (e.g. leak flow rates) will be chosen so that overall leakage is on the order of 15–25% of total flow【132†L99-L102】.  

## Generating Leaks and Validation

We propose a **stochastic leak model** to seed the synthetic network with leaks:

- **Event generation:** Each pipe has an annual break probability based on age/material (e.g. cast iron ~2% per year).  We use a Poisson process (exponential inter-arrival) for each pipe.  When a break “occurs”, we assign a random repair duration (e.g. 1–24 hours) and a flow rate drawn from a burst-size distribution (normal or lognormal).  Small slow leaks (“weeps”) are added as low-rate continuous flows on some older pipes. 
- **Leak rates:** Draw from literature and field data.  For example, pipe bursts often yield 5–20 L/s【117†L93-L95】, while pinhole leaks are ≪1 L/s.  We calibrate so aggregate leakage ≈22% of input【132†L99-L102】.  
- **Validation checks:** After generating the leak events, we verify:
  - **Water balance:** Total outflow (demands + leaks + reservoir drain) ≈ inflow.  
  - **Leakage fraction:** Should be realistic (e.g. 15–30% of supplied volume)【132†L99-L102】.  
  - **Network pressure:** No negative pressures under peak demand plus leaks.  Adjust pipe diameters/valves if needed.  
  - **Event realism:** Statistical properties (e.g. number of breaks/year, durations) match historical patterns【130†L60-L64】【117†L93-L95】.  
- **Iteration:** If validation fails (e.g. leak rate too low/high), we adjust model parameters (e.g. increase break probability or leak flow) and regenerate.  

## Data Sources and Citations

We prioritize **official NZ sources**.  For leak data and plans, we used Watercare and Wellington Water reports: e.g. Watercare press releases on pipeline renewals【130†L60-L64】【117†L93-L95】 and Wellington Water’s “Leaks by the Numbers” summaries【56†L254-L257】.  Council asset plans and LTPs (e.g. Porirua’s *“Knowing your Pipes”* updates【100†L104-L112】 and Hutt City infrastructure reports【110†L176-L184】) supply network attributes and project status.  News outlets (NZ Herald, RNZ, local scoop) provided context on repeated leaks.  LINZ open-data (CC-BY licensed) and NZTA road maps give base geospatial data. All sources are cited above.  

- **Cited examples:**  A Remuera Rd pipeline failure report【130†L60-L64】 and a Watercare $500m investment article【120†L87-L91】【117†L93-L95】 document repeated breaks in Auckland networks. Wellington Water’s online leak updates show Porirua’s backlog disparity【56†L254-L257】.  A Public Health NZ briefing quantifies NZ’s average leakage (~22%)【132†L99-L102】, guiding our leak modeling.  

## Constraints and Ethics

We only use **publicly available** or open-source data. No personal or private data is included. The synthetic coordinates are plausible but not exact replicas of any property’s location, protecting privacy. All council minutes and plans cited are public records (LGOIMA-released or posted on official sites). The LINZ geodata we use is CC-BY; any derivative maps credit LINZ. We will not reverse-engineer secure system details or reveal true critical-infrastructure layouts. The final synthetic datasets are *for research/testing only*, with no operational deployment. The workflow respects NZ water data licenses and privacy rules.

Overall, this rigorous approach ensures the chosen region (Porirua/Tītahi Bay) is supported by evidence of persistent leaks and neglect, and the synthetic network will be as realistic and defensible as possible given available data【130†L60-L64】【132†L99-L102】.  

