# Provenance

This branch was curated as an orphan from the implementation at immutable
source commit `4ec64efd448cf2cda3203860982beb83da7de139` on the P4P `Regression`
line. The earlier conceptual checkpoint is `f5b5a59`, but its older code and
generated artifacts were not used as the implementation source.

## Source ledger

| Baseline module | Original path | Original Git blob |
| --- | --- | --- |
| `p4p.forward` exports | `forward-model-refined/core/__init__.py` | `079a6a191635dc9fc6a2f8531556b3c1633992c7` |
| Hydraulic equations | `forward-model-refined/core/hydraulics.py` | `775047a4c4c74208b672e9d6dcd51938997e8a19` |
| Network model | `forward-model-refined/core/network.py` | `e19e13a8a0b827c335bb7d375a2d02263d6e80d0` |
| Hydraulic solver | `forward-model-refined/core/solver.py` | `1c1c4f2620612211e671158da55a86944f5db31a` |
| Sensitivity analysis | `forward-model-refined/core/sensitivity.py` | `5af77cd51c58d87a3e0c9997cf10e75f31a78a02` |
| Measurement helper | `forward-model-refined/simulation/measurement.py` | `04d8df81f759cbb031369758d3b17567354f7b40` |
| Inverse interface | `inverse-model/solvers/base.py` | `ce68dbca25f97ba9d69709f31aa5fe071fbf8f16` |
| LASSO | `inverse-model/solvers/lasso.py` | `a6c4b64aee5e717ed98bf8c83b738bed938d0a8c` |
| Ridge | `inverse-model/solvers/ridge.py` | `bfdbcf0e978f22b20468ccc978cb0f00453e30cc` |

## Curating transformations

- Relocated the implementation into the conventional `src/p4p/` package.
- Adapted imports and package exports without changing the retained numerical
  algorithms.
- Removed the JSON compatibility method because its loader and dataset surface
  are deliberately excluded.
- Trimmed inverse exports to `InverseSolver`, `LassoSolver`, and `RidgeSolver`.
- Added baseline-specific packaging, documentation, CI, direct inverse tests,
  and a deterministic in-memory example.
- Migrated no dataset, result, report, frozen protocol, or scientific claim.

The original branches remain the evidence authorities. This branch is a code
baseline and must not be cited as independent reproduction of their findings.

## Localisation-extension additions

The `localisation-extensions` branch adds original implementation code,
not migrated research evidence:

- Implicit automatic differentiation of the existing hydraulic residual
  equations using Autograd.
- Exhaustive single-leak nonlinear inversion using SciPy's bounded scalar
  optimiser.
- Point, node-distance, top-k calibration, and bootstrap uncertainty helpers.
- A compact in-code rendering of the Regression-branch case
  `data/current/sensor_density_full_scenario_grid_v1/`
  `titahi_bay_gloaming_hill_n45_sensors12`, generated with seed `20260606`.
  It retains the 45-node topology, 61 pipe attributes, demands, 12 sensor
  indices needed by the integration test. Leak localisation is evaluated at
  every non-source node rather than retaining the source dataset's candidate
  shortlist; geometries and the surrounding dataset/result package are not
  copied.

These additions are deterministic methodology code. Literature discussed while
scoping the work informed the questions and terminology; no third-party source
code or retained result packages were copied into the branch. The compact
Titahi Bay constants come from the repository source identified above and do
not constitute field-validation evidence.

## Literature inspiration ledger

When an external source materially influences a design, experiment, metric, or
interpretation, record it here at the time of use. Each entry must identify the
source, briefly state the specific inspiration, and distinguish inspiration
from copied code, reproduced evidence, or independent validation.

| Source | Inspiration used here | Boundary |
| --- | --- | --- |
| [Pudar and Liggett (1992), *Leaks in Pipe Networks*](https://doi.org/10.1061/(ASCE)0733-9429(1992)118:7(1031)) | Supports nonlinear pressure/flow residual minimisation as a classical inverse formulation and motivates evaluating measurement quantity, placement, and pipe-parameter error. | Validates the problem class, not this implementation or a unique solution in an underdetermined network. |
| [Pérez et al. (2011), *Methodology for leakage isolation using pressure sensitivity analysis*](https://doi.org/10.1016/j.conengprac.2011.06.004) | Motivates choosing sensor positions for leak-signature distinguishability rather than treating a fixed placement as universally informative. | Their sensitivity/signature and placement method has not been implemented here. |
| [Soldevila et al. (2017), *Leak localization in water distribution networks using Bayesian classifiers*](https://doi.org/10.1016/j.jprocont.2017.03.015) | Motivates learning scenario likelihoods under leak-size, demand, and sensor uncertainty and combining evidence over a time horizon. | No Bayesian classifier or temporal inference has been implemented here. |
| [Wu, Sage, and Turtle (2010), *Pressure-Dependent Leak Detection Model and Its Application to a District Water System*](https://doi.org/10.1061/(ASCE)0733-9496(2010)136:1(116)) | Motivates replacing a fixed extra demand with a pressure-dependent emitter coefficient when moving toward field-realistic leakage. | The present experiment still uses fixed leak flow, so its magnitude result is synthetic-model-specific. |
| [Blocher, Pecci, and Stoianov (2021), *Prior Assumptions for Leak Localisation in Water Distribution Networks with Uncertainties*](https://doi.org/10.1007/s11269-021-02988-z) | Motivates explicit prior assumptions, search-area outputs, multi-time-step analysis, and separating perfect-model performance from uncertainty performance. | Does not justify treating the present top-ranked node as uniquely identified or the bootstrap set as calibrated. |
| [Vrachimis et al. (2021), *Leakage detection and localization in water distribution systems: A model invalidation approach*](https://doi.org/10.1016/j.conengprac.2021.104755) | Motivates a no-leak/model-residual stage, multiple time steps, and retaining every location consistent with uncertainty. The L-Town workflow uses an earlier residual as a compact bias reference; this is an engineering simplification inspired by the model-residual framing. | Reference differencing is not their interval model-invalidation algorithm, and interval hydraulics have not been implemented here. |
| [Marzola, Alvisi, and Franchini (2022), *A Comparison of Model-Based Methods for Leakage Localization in Water Distribution Systems*](https://doi.org/10.1007/s11269-022-03329-4) | Motivates testing stacked time windows and independently perturbing demands, roughness, measurements, and sensor counts before claiming accuracy. | Their reported comparative accuracy is case-specific and is not transferred to Titahi Bay. |
| [BRANZ (2022), *Residential water use in New Zealand*](https://www.branz.co.nz/design-build/publications/sr469-residential-water-use-in-new-zealand) | Provides an accessible NZ basis for aggregate daily and temporal household-demand proxies from 66 monitored homes. | The public report is not per-house Titahi Bay data; its underlying 10-second household traces are not published as an open dataset on the report page. |
| [Tiaki Wai, *Water meters*](https://www.tiakiwai.co.nz/water-networks/topic/drinking-water/water-conservation/water-meters) | Establishes the current input-accessibility boundary: most metropolitan Wellington homes are unmetered and region-wide smart metering remains a future programme. | Do not represent hourly demand for each Titahi Bay house as observed data. Any published profile must be labelled as an aggregate proxy. |
| [NZ Office of the Privacy Commissioner, *Does the use of smart meters raise privacy issues?*](https://www.privacy.org.nz/resources-and-learning/knowledge-base/view/169/) | Motivates using consented household data or aggregated demand profiles rather than assuming fine-grained household usage is public. | Household-linked high-frequency consumption can reveal occupancy routines and must not be treated as open data. |
| [Tiaki Wai, *DMA Water Zones*](https://gis.wellingtonwater.co.nz/server1/rest/services/Councils/DMA_Water_Zones/FeatureServer) | Supports utility-facing multi-time-step experiments based on metered district inflows: Tiaki Wai describes DMAs as metered zones whose boundary flows are analysed for leakage. | DMA flow constrains aggregate zone demand; it does not reveal the hourly demand of each unmetered property. |
| [Metropolitan Wellington Water Services Delivery Plan (2025)](https://www.tiakiwai.co.nz/assets/Resource-Files/Metro-Wellington-WSDP-29082025.pdf) | Supports treating SCADA/telemetry as a realistic water-company input for operational pressure, flow, level, and boundary-condition histories. | Availability, sampling interval, QA status, and access rights must be confirmed for the particular Titahi Bay sites before implementation claims are made. |
| [US EPA, *EPANET 2.2*](https://www.epa.gov/water-research/epanet) | Establishes base nodal demand multiplied by time-varying patterns as a standard extended-period formulation, and the pressure-dependent emitter relation `q = C p^gamma` as a standard way to represent an orifice-like leak. | Demand patterns and emitter coefficients are model inputs; they must be estimated from operating data, pressure, or a physical opening rather than treated as measured Titahi Bay values. |
| [Cheng and He (2011), *Calibration of Nodal Demand in Water Distribution Systems*](https://doi.org/10.1061/(ASCE)WR.1943-5452.0000093) | Provides precedent for calibrating nodal demands against pressure and flow measurements, including a real system using 15-minute SCADA observations. | Demand calibration is another inverse problem and can absorb an unmodelled leak if fitted on the suspected-leak window without constraints. |
| [Hossain et al. (2022), *Smooth optimisation of demand patterns in water distribution system hydraulic model*](https://doi.org/10.21139/wej.2022.029) | Motivates estimating hourly/sub-hourly demand multipliers from SCADA while imposing smooth temporal structure to avoid unrealistic over-calibrated peaks. | The South Australian case study does not supply transferable demand values; only the modelling and calibration principle is relevant. |
| [BattLeDIM L-Town dataset (Vrachimis et al., 2020)](https://doi.org/10.5281/zenodo.4017659) | Provides the EPANET model, five-minute SCADA, AMR/customer demands, tank level, and labelled events used by the hourly loader, demand-conditioned Ridge baseline, 2018 calibration/2019 detection split, and controlled all-junction hydraulic test. Its public five-minute residential pattern supplies the first-day shape used by the Titahi Bay snapshot experiment. The accompanying problem description provides a public uncertainty anchor: actual versus nominal consumer-type demand and nominal model-parameter differences were designed to remain generally below 10%, while pressure observations are five-minute averages. | L-Town is a virtual benchmark, not field evidence for Titahi Bay. Its absolute leak flows, demand uncertainty, sensor precision, network scale, and transferred demand pattern must not be presented as Titahi Bay measurements. The published locations identify pipes, so nodal localisation still uses declared synthetic junction truth. No dataset files or third-party implementation code are committed here. |
| [Vrachimis et al. (2022), *Battle of the Leakage Detection and Isolation Methods*](https://doi.org/10.1061/(ASCE)WR.1943-5452.0001601) | Defines the event-level detection framing used here: detection time, false detections, and missed detections. | Its pipe-location and 300 m competition criteria are not used for the node-only localisation experiment. The economic parameters are also competition assumptions rather than universal utility costs. |
| [Mazaev et al. (2023), field leak-localisation study and data](https://doi.org/10.2166/ws.2022.416) | Provides open operational-DMA field experiments with fixed sensors: intended hydrant leaks of 10 m3/h, a stated background-leak boundary below 0.5 m3/h, one-minute pressure logging aligned to five-minute model inputs, and a pressure-transmitter accuracy specification of 0.25% full scale. This motivates separating small background leaks from readily detectable induced leaks and separating instrument accuracy from short-term random noise. The associated data are archived at [Zenodo](https://doi.org/10.5281/zenodo.7255403). | The Belgian DMA, hydrant experiments, sensor model, and leak-size threshold are not transferable Titahi Bay values. Instrument accuracy is a bound including calibration effects, not a zero-mean noise standard deviation. |
| [HWM MultiLog LX2 datasheet](https://www.hwmglobal.com/uploads/datasheets/%20Expanded%20Specifications/Multilog%20LX2%20Brochure.pdf) | Provides a current utility pressure-logger example with 0.1% repeatability, configurable one-second-to-24-hour logging, and interval average/minimum/maximum/standard-deviation recording. This motivates obtaining the actual installed logger model and estimating per-sensor random noise from raw stable-period readings. | This is one vendor specification, not evidence that Titahi Bay uses this logger. Repeatability, accuracy, resolution, drift, telemetry rounding, and real hydraulic variation are different quantities and must not be collapsed into one Gaussian noise value. |
| [Soldevila et al. (2019), *Data-Driven Approach for Leak Localization*](https://doi.org/10.3390/w11071500) | Provides simulation-test precedents of 10% demand uncertainty, 0.1 m pressure-head white noise, leak magnitudes of 25–75 L/s on the much larger Hanoi network, and hourly averaging of ten-minute observations. | These are deliberately selected simulation conditions, not empirical universal error distributions or transferable absolute leak flows. |
| [Ares-Milián et al. (2021), *A Leak Zone Location Approach in Water Distribution Networks Combining Data-Driven and Model-Based Methods*](https://doi.org/10.3390/w13202924) | Supplies the Titahi Bay robustness test's Gaussian 10% nodal-demand uncertainty and additive uniform pressure-noise interval of `[-0.025, 0.025]` m. The implementation preserves total DMA demand to isolate uncertainty in its nodal allocation. | Their Modena simulations do not validate these values for Titahi Bay. Fixed-total renormalisation is an explicit experiment choice enabled by assuming DMA inflow is known, not a step copied from the paper. |
| [DAIAD smart-water-meter Trial A](https://github.com/DAIAD/data) | Provides open hourly household water-consumption series that can be aggregated to construct plausible residential demand-pattern ensembles instead of assigning one identical deterministic profile to every node. | Alicante household behaviour is only a variability/profile-shape proxy; it is not evidence of New Zealand per-property demand or Titahi Bay demand magnitude. |
| [LINZ national elevation data](https://www.linz.govt.nz/products-services/data/types-linz-data/elevation-data/access-elevation-data) | Provides open 1 m DEM and LiDAR products suitable for assigning realistic ground elevations to network nodes and converting relative hydraulic heads into pressure. | Surface elevation does not identify pipe invert elevation, reservoir head, valve state, or pressure-zone controls; these require asset or utility records. |
| [Wellington regional water-pipe GIS layer](https://gis.wellingtonwater.co.nz/server1/rest/services/Councils/Regional_Water_Pipes/MapServer/0) | Provides a public, queryable geometry source for checking Titahi Bay pipe routing and available asset attributes against the compact in-code topology. | Public GIS completeness, hydraulic connectivity, status, diameter, roughness, and control settings must be verified before treating it as an operational hydraulic model. |
