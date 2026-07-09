# Public Source Review for a Titahi Bay Leak Localization Prototype

## Executive summary

Your current prototype is already grounded in the right public asset source: the official PCC/Wellington Water public `PCC_3_Waters_Underground_Services` MapServer, which the service itself describes as a public-facing, authoritative asset map built from master data and exposing water pipe, valve, hydrant, fitting, reservoir/tank, pumpstation, and pump layers. The reservoir/tank layer explicitly includes the fields that matter for a reduced hydraulic boundary model, including `Asset_ID`, `Alias`, `TWL_m`, `Capacity_m3`, `Elevation_m`, and `DMA_Zone`. Your current project build uses that public source, reduces the graph to 45 nodes and 61 pipes, and currently anchors node `0` at `PCC_PWRS261`, with the reduced graph solving cleanly in the current solver. citeturn1view0turn2view0 fileciteturn0file1 fileciteturn0file2

For a **single-source, Titahi Bay-focused pressure-zone model**, the most defensible source-node strategy is to **keep `PCC_PWRS261` Gloaming Hill as the source node** and prune the reduced graph so it stays within **one local pressure-zone/DMA context**. On your own captured public-GIS values, Gloaming Hill is associated with `Gloaming_Hill`, while Tuna Terrace is associated with `Pikarere`; because your current solver does not yet model multiple fixed-head sources, pumps, valves, or explicit PRV behavior, mixing both into one nominally single-source reduced model would overstate hydraulic realism. citeturn2view0 fileciteturn0file0 fileciteturn0file1

The most important public-data caveat is that the reviewed service pages verified the **asset-layer schema**, but I did **not** find a publicly exposed DMA boundary polygon layer in the reviewed sources, and the browser did not reliably return live per-feature query pages for the reservoir records themselves. So the exact Gloaming and Tuna feature values below should be treated as coming from **your captured extract of the official public service**, not from a fresh browser-side feature query. That is still a defensible basis for research, but it should be described honestly in the prototype documentation. citeturn1view0turn2view0 fileciteturn0file1

Public planning material also supports the broader choice of Porirua as a leakage-focused study area. Porirua City Council’s Long-term Plan consultation material said that **investment in ageing 3-waters infrastructure was the key focus** and proposed about **NZ$800 million over 30 years** to improve the pipe network, protect waterways, address flooding, maintain wastewater integrity, and continue providing drinking water. That supports your area-selection rationale, although I did **not** locate a clearly labeled, immediate, Titahi Bay-specific drinking-water main renewal program in the public sources I reviewed. citeturn27view0

## Public evidence and asset table

The official public GIS evidence base is strong at the **asset-layer** level. The PCC/Wellington Water public MapServer states that it is the full 3-waters dataset, that it is intended so staff and the public can view symbolized data, that most ownership is PCC though some private assets may appear, that heights are in **NZVD2016**, and that the data is updated from master systems and considered authoritative. The reservoir/tank layer is a **point feature layer**, which is exactly the abstraction you want for a reduced source-node model. citeturn1view0turn2view0

Because the browser could verify the service and the reservoir-layer schema but not reliably fetch live per-feature query pages for the Gloaming and Tuna features, the asset-specific values in the table below are presented as **values from your project’s captured extract of that official public service**. citeturn1view0turn2view0 fileciteturn0file1

| Public asset or evidence | What I could verify | Approximate location | Relevance to the prototype | Source |
|---|---|---|---|---|
| PCC/Wellington Water `PCC_3_Waters_Underground_Services` MapServer | Public 3-waters asset service with 24 layers; includes water hydrant, valve, reservoir/tank, pumpstation, pump, fitting, and pipe layers; described as authoritative and public-facing | Porirua citywide service extent | Primary public source for all map-backed graph generation and asset-context checks | Official service page citeturn1view0 |
| Water Reservoir or Tank layer | Point feature layer with `Asset_ID`, `Alias`, `TWL_m`, `Capacity_m3`, `Elevation_m`, `DMA_Zone`, and related fields | Region-wide layer, including Porirua | Confirms that your chosen reservoir/tank attributes are the right public fields for source-node selection | Official layer schema citeturn2view0 |
| `PCC_PWRS261` Gloaming Hill | In your captured public-GIS extract, this is the Gloaming Hill reservoir candidate, associated with `Gloaming_Hill`, with the TWL/capacity values you listed | Gloaming Hill / Titahi Bay edge | Best **single-source** candidate for a Titahi Bay- and Gloaming Hill-focused reduced graph | Official layer schema plus your captured extract provenance citeturn2view0 fileciteturn0file1 |
| `PCC_PWRS263` Tuna Terrace | In your captured public-GIS extract, this is the Tuna Terrace reservoir candidate, associated with `Pikarere`, with the TWL/capacity values you listed | Tuna Terrace / Pikarere / western Porirua | Strong **alternative-zone** candidate, but more defensible for a Pikarere-focused or multi-boundary model than for a Titahi Bay-only model | Official layer schema plus your captured extract provenance citeturn2view0 fileciteturn0file1 |
| Wellington Water “Where does it come from?” | Wellington Water’s public explainer says it supplied Porirua, Wellington, Upper Hutt, and Lower Hutt from the Hutt River, Wainuiomata/Orongorongo, and the Waiwhetu aquifer | Regional bulk supply context | Clarifies that a local reduced model should use a **distribution/storage reservoir boundary**, not try to model the entire upstream regional supply chain | Official Wellington Water page citeturn21view0 |
| Porirua LTP consultation news page | Porirua City Council states ageing infrastructure is the key focus and proposes about NZ$800 million over 30 years for water-related network improvements | Citywide strategic planning context | Supports the choice of Porirua as a leakage-focused research area, while not proving a Titahi Bay-specific immediate renewal scheme | Official PCC page citeturn27view0 |
| Regional Water Stormwater Wastewater App | Public ArcGIS web application published by Wellington Water | Region-wide public map portal | Useful as a second public map interface for manual visual checks and context screenshots | Official public ArcGIS app citeturn21view4 |

One important uncertainty remains: the reviewed public sources verified **asset layers and attributes**, but I did not find a clearly exposed public **DMA boundary polygon** for Titahi Bay, Gloaming Hill, or Pikarere. That means the exact hydraulic boundary between those names remains a modeling approximation unless you obtain a separate explicit zone-boundary dataset. citeturn1view0turn2view0

## Best source node strategy

**Verified from public source and project evidence.** Wellington Water’s public explainer makes clear that Porirua’s water is part of a wider regional treated-water system fed from bulk sources and treatment/storage, not from a single local raw-water source. That means a reduced Titahi Bay hydraulic model should use a **local service reservoir/tank as a fixed-head boundary**, not try to represent the Hutt River, Orongorongo/Wainuiomata, or Waiwhetu aquifer directly inside a 45-node local graph. Your current prototype also already implements a single source/reference node and converges in that configuration. citeturn21view0 fileciteturn0file0 fileciteturn0file2

**Recommendation.** For the current Titahi Bay-focused prototype, use **Gloaming Hill (`PCC_PWRS261`) as the source node**. The reason is not that Tuna Terrace is implausible in itself; it is that Tuna Terrace appears, in your captured public-GIS values, to belong to a different named DMA context, `Pikarere`, while Gloaming Hill is the candidate aligned to your current Gloaming/Titahi Bay framing. A single-source model should choose the boundary that best matches the named local pressure-zone context it is meant to represent. citeturn2view0 fileciteturn0file1

**Why not Tuna Terrace as the default?** Tuna Terrace becomes defensible if you deliberately re-scope the reduced graph westward so it is a **Pikarere** model, or if you upgrade the solver so the graph can represent **multiple fixed-head boundaries** or a realistic boundary-control device between adjacent zones. In the current solver, however, solving a graph that silently spans Gloaming Hill, Titahi Bay, and Pikarere with just one fixed-head node would bake an unverified boundary assumption into every sensitivity matrix and inverse-model training run. citeturn2view0 fileciteturn0file0

**Boundary implication if both reservoirs represent different DMAs or pressure zones.** Treat them as **different hydraulic scenarios**, not as two equivalent names for one source. In practice, that means one of three defensible choices:
  
The first is the best short-term option: build one **Gloaming Hill/Titahi Bay** reduced graph anchored at Gloaming Hill, and separately build a **Pikarere** reduced graph anchored at Tuna Terrace.

The second is a stronger hydraulic option for later work: allow **two source boundaries** and explicit inter-zone control logic.

The third is a compromise only if you must keep one graph: keep the neighboring-zone connection only as a **boundary/interface edge**, not as a freely mixed interior branch.

Those choices follow from the fact that the official public layer supports named `DMA_Zone` attribution on reservoir assets, while your current prototype still operates as a single-source network model. citeturn2view0 fileciteturn0file0

## Reduced network construction

Your current public-GIS-backed build starts from a much larger extracted graph and then reduces it aggressively: the metadata records a raw water graph of **4,547 nodes** and **2,710 edges**, with a largest connected component of **770 nodes** and **869 edges**, before reduction to the current **45-node / 61-pipe** research graph. That means the reduction strategy matters as much as the source-node choice. fileciteturn0file1

The right reduction principle is: **preserve hydraulic boundaries and topological decisions, collapse only hydraulically redundant chains**. In practice, that means the reduced graph should always preserve the selected reservoir/tank source node, the first few downstream trunk/distribution junctions, all major intersections where degree is not two, and any node where a meaningful pipe attribute changes, such as diameter, material, or install-year class. Because the official public service may include some **private** assets as well as council-owned infrastructure, private or ambiguous assets should normally be excluded from the public research graph unless you have a good reason to retain them. citeturn1view0 fileciteturn0file1

For this project, the most realistic reduction strategy is to **stay inside one DMA/pressure-zone context whenever the graph is single-source**. Preserve reservoir-to-main paths. Keep boundary valves or other control points only if you explicitly treat them as **interfaces**. Collapse interior degree-two chains only when the chain is homogeneous enough that collapsing it will not erase the effect you want to localize, such as a diameter step, a material break, or a likely leak hotspot. citeturn1view0turn2view0 fileciteturn0file0

I would use the following reduction rule set for a 45-node research graph:

- Keep the source reservoir node, all sensor nodes, and all candidate leak nodes.
- Keep all degree-not-two intersections and any node adjacent to a large change in diameter, material class, age class, or elevation trend.
- Keep valves or fittings that separate subgraphs or likely define zone entry behavior.
- Collapse only interior degree-two chains **within the same zone**, and exclude disconnected stubs, dead-end service-like tails, and assets that appear private or unrelated to the main pressure-zone backbone. citeturn1view0 fileciteturn0file0 fileciteturn0file1

Two subtle but important technical details follow from the public source material. First, the public service states that heights are in **NZVD2016**, so any reservoir head, DEM, or synthetic elevation field you merge into the reduced graph should stay in that datum. Second, because your metadata says some pipe attributes were imputed rather than read directly from the public source, you should avoid making boundary or leak-priority decisions that depend entirely on imputed attributes when a topological explanation would be enough. citeturn1view0 fileciteturn0file1

## Sensor and leak assumptions

### Pressure sensor assumptions

Your current reduced model uses **12 sensor nodes** across **45 nodes**, which is about **26.7%** of the graph. That is plausible as a **research-pilot or temporary logger campaign**, but it is denser than a sparse permanent operational deployment would usually be. A more conservative “plausible but not extravagant” range for a 45-node research graph is **6 to 8 sensors**, which would instrument about **13.3% to 17.8%** of nodes, while **8 to 12 sensors** is a defensible range for a prototype specifically designed to test leak localization and inverse-model identifiability. fileciteturn0file2 citeturn47calculator0turn47calculator1turn47calculator2

The best justification is not “these are real deployed sensors,” because you do not have public evidence for that. The defensible wording is: **hypothetical pressure-logger locations selected from public network topology and asset context**. The official public service confirms that valves, hydrants, fittings, and reservoirs are publicly exposed asset classes; that is enough to justify topology-aware candidate locations without claiming that any given logger really exists in the field. citeturn1view0

For the current graph, I would justify sensor placement in four groups. Place one sensor near the source or immediate downstream zone-entry section, because source-head uncertainty otherwise contaminates all residuals. Place several at major trunk/distribution forks, because those maximize localization contrast. Place one or two at hydraulic extremities or high-loss ends of the graph, where leaks often produce the strongest relative pressure perturbations. If your graph keeps any zone-boundary or interface edge, place one sensor on each side of that interface so the inverse model can distinguish a zone-boundary effect from an interior leak. Those are engineering assumptions, but they are directly consistent with the public asset-layer structure and with your prototype’s topology-aware selection approach. citeturn1view0 fileciteturn0file1 fileciteturn0file2

### Leak candidate and leak-rate assumptions

The strongest public-data justification for leak-candidate weighting is that your public-GIS-backed build already has substantial coverage of the attributes that matter. In the raw extraction, the metadata says **2,718 pipes have real diameter values**, **2,125 have real material values**, and **1,068 have real install-year values**, with the rest imputed where necessary. That is enough to support an age/material/diameter propensity model, provided you clearly distinguish real from imputed attributes in the experiment design. fileciteturn0file1

Secondary summaries that cite Water New Zealand’s National Performance Review report that the Wellington water-supply network has **20% of pipelines in poor or very poor condition** and an **average age of 43 years**, and that the wider Wellington system has long-standing asset-condition problems. Meanwhile, predictive-asset studies commonly identify **age, material, and geometry/pipe dimensions** as important predictors of pipe-failure risk. Together, those sources support using age, material, and diameter as the basis for your leak-priority weighting rather than choosing leak nodes uniformly at random. citeturn33view0turn33view1turn43academia1turn44academia7

The most defensible leak-candidate rule for this project is therefore:

Older pipes with **real** install years should rank above pipes with imputed ages. Legacy materials present in the public extract should rank above recent polymer renewals. Small-to-medium distribution diameters should usually be favored over the very largest mains for routine leak-localization experiments, because those pipes are where a localized leak experiment is more realistic and because giant-trunk failures can dominate the whole reduced network in a way that is not representative of ordinary leakage studies. That is an engineering choice, but it is a disciplined one that follows the available public attribute coverage and the wider condition context. fileciteturn0file1 citeturn43academia1turn44academia8

For leak-rate calibration, the current reduced graph’s total baseline demand is **0.000699227 m³/s**, which is about **0.699 L/s** or **60.4 m³/day**. That matters, because a local leak rate that would be modest in a citywide model becomes oversized in a 45-node prototype if it is too large relative to the graph’s total demand. fileciteturn0file2 citeturn45calculator0turn45calculator1

On that scale, I recommend three leak classes:

A **slow-leak** research class of roughly **0.002 to 0.01 L/s**.  
A **moderate leak** class of roughly **0.01 to 0.03 L/s**.  
A **stress-test or burst-like** class of roughly **0.03 to 0.08 L/s**, with anything above **0.1 L/s** treated as a burst scenario rather than normal training data.

The reason for keeping most training leaks below about **0.03 L/s** is that this is only about **4.3%** of the current graph’s baseline demand, while **0.08 L/s** is already about **11.4%**, and **0.1 L/s** is about **14.3%**. Once you get into those larger fractions, you are more likely to leave the “small perturbation” regime that makes head-sensitivity and linear inverse models behave well. Given that your current approach relies on sensitivity matrices and inverse estimators such as Ridge/LASSO, I would calibrate the main training set in the small-leak regime and reserve larger leak rates for robustness testing. fileciteturn0file0 fileciteturn0file2 citeturn46calculator0turn46calculator1turn46calculator2

## Datasets to attach and cautions

The most useful **directly verified public** datasets and documents to attach to the project are these:

- The official **PCC/Wellington Water `PCC_3_Waters_Underground_Services` MapServer** as the master public asset reference. citeturn1view0
- The **Water Reservoir or Tank** layer schema, because it verifies the fields you need for source-node selection and head assignment. citeturn2view0
- The same public service’s **Water Valve, Water Pipe, Water Hydrant, and Water Fitting** layers, because they are the core inputs for graph reduction, boundary detection, and plausible sensor-location selection. The service page explicitly lists those layers. citeturn1view0
- Wellington Water’s public explainer **“Where does it come from?”** for regional bulk-supply context. citeturn21view0
- The public **Regional Water Stormwater Wastewater App** for map cross-checking and screenshots. citeturn21view4
- Porirua City Council’s **“Porirua’s plan to address challenges facing the city”** page for city-level infrastructure-ageing and investment context. citeturn27view0

There are also several additional public documents worth obtaining that were referenced in reviewed sources but not directly fetched successfully in the browser session: Water New Zealand’s **National Performance Review** pages on pipeline condition, pipeline age, residential water efficiency, and water losses; the Porirua **Consultation Document for the proposed LTP 2021–51**; and, if you want wastewater/infrastructure context only, the Porirua wastewater consenting and WWTP consent-application documents. Those references appeared explicitly in the reviewed source material. citeturn33view0turn33view1turn33view3turn20view2

The most important caution is about **overclaiming realism**. Your own project documentation already warns that the map-backed network is a research network and that the public GIS shows expected asset locations only, not construction- or operations-grade truth. The official service is authoritative as a public asset map, but it is still a public viewing product. It should not be treated as a live operational model, and any claim that the prototype reproduces actual field valve states, PRV settings, live tank levels, or SCADA behavior would go beyond the evidence you currently have. citeturn1view0 fileciteturn0file0 fileciteturn0file1

A second caution is about **data hygiene and privacy/security**. The public reservoir layer schema includes fields such as `Tag_ID` with a SCADA-oriented alias. Even if that field is public, it adds no value to a leak-localization research paper or repository. I would strip SCADA-like identifiers, avoid publishing exact operational-control narratives, and avoid inferring normal valve states or pressure-control settings from static public asset markers alone. citeturn2view0

A third caution is about **attribute imputation**. Your metadata says the raw extraction contains imputed values for some diameters, materials, and install years. For that reason, anything you call a “high leak-propensity pipe” should either be based on real source attributes or clearly labeled as a modeled assumption. The cleanest approach is to keep two flags in the research dataset: one for **public-source verified attributes** and one for **engineering-imputed attributes**. fileciteturn0file1

Taken together, the public evidence supports a clear and defensible project position: use **Gloaming Hill as the current single source**, keep the reduced graph **inside one pressure-zone context**, treat **Tuna Terrace/Pikarere** as either a separate scenario or a future second-boundary extension, preserve boundary-relevant topology during reduction, describe sensors as **hypothetical topology-based placements**, and keep leak sizes **small relative to the current graph demand** unless you are explicitly running burst stress tests. citeturn21view0turn27view0turn1view0turn2view0 fileciteturn0file0 fileciteturn0file1 fileciteturn0file2