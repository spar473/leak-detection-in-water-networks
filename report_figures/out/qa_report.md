# Final report figure QA

Input integrity: **PASS**.

Only retained numerical CSV/JSON and the explicitly authorised sensitivity NPY were read. No hydraulic solves, estimators, refits, scoring or bootstrap runs were executed.

## Figure status

| Figure | Status | Canvas (mm) | Finding |
|---|---|---|---|
| f02_methodology_workflow | OK | 144.0 × 55.0 | PDF/SVG text, embedded Times, width, font size and retained plotted points checked |
| f03_networks | OK | 144.0 × 70.0 | PDF/SVG text, embedded Times, width, font size and retained plotted points checked |
| f04_signatures | OK | 144.0 × 90.0 | PDF/SVG text, embedded Times, width, font size and retained plotted points checked |
| f05_fidelity_cost | OK | 144.0 × 70.0 | PDF/SVG text, embedded Times, width, font size and retained plotted points checked |
| f06_discharge_error | OK | 144.0 × 70.0 | PDF/SVG text, embedded Times, width, font size and retained plotted points checked |
| f07_candidate_pool | OK | 144.0 × 70.0 | PDF/SVG text, embedded Times, width, font size and retained plotted points checked |
| f08_truth_groups | OK | 144.0 × 118.0 | PDF/SVG text, embedded Times, width, font size and retained plotted points checked |
| f09_snr_accuracy | OK | 144.0 × 118.0 | PDF/SVG text, embedded Times, width, font size and retained plotted points checked |
| f10_sensor_subsets | OK | 144.0 × 70.0 | PDF/SVG text, embedded Times, width, font size and retained plotted points checked |
| f11_coverage_burden | OK | 144.0 × 70.0 | PDF/SVG text, embedded Times, width, font size and retained plotted points checked |

## Number checks

Source rows below are 1-based CSV lines including the header. Derived comparisons identify all contributing rows. Values remain unchanged. MISMATCH stops the affected figure. Descriptive summaries do not rescore trials or refit anything.

| Figure / check | Status | Report | Retained / plotted | Source row |
|---|---|---:|---:|---|
| f04_signatures: Candidate columns | MATCH | 178 | 178.0 | results/candidate_density/candidate_density_20260921/01_sensitivity_pool178/candidate_columns.csv : 2–179 |
| f04_signatures: median_nearest_cosine | DESCRIPTIVE |  | 0.9999936922837428 | results/candidate_density/candidate_density_20260921/01_sensitivity_pool178/A_pool178.npy : tensor[0, :, :] |
| f04_signatures: share_above_0_99 | DESCRIPTIVE |  | 0.9662921348314608 | results/candidate_density/candidate_density_20260921/01_sensitivity_pool178/A_pool178.npy : tensor[0, :, :] |
| f04_signatures: share_above_0_999 | DESCRIPTIVE |  | 0.904494382022472 | results/candidate_density/candidate_density_20260921/01_sensitivity_pool178/A_pool178.npy : tensor[0, :, :] |
| f04_signatures: share_above_0_999999 | DESCRIPTIVE |  | 0.3314606741573033 | results/candidate_density/candidate_density_20260921/01_sensitivity_pool178/A_pool178.npy : tensor[0, :, :] |
| f04_signatures: sensor_median_cosine | DESCRIPTIVE |  | 0.9953189063920056 | results/candidate_density/candidate_density_20260921/01_sensitivity_pool178/A_pool178.npy : tensor[0, :, :] |
| f04_signatures: non_sensor_median_cosine | DESCRIPTIVE |  | 0.9999955059686676 | results/candidate_density/candidate_density_20260921/01_sensitivity_pool178/A_pool178.npy : tensor[0, :, :] |
| f04_signatures: shown_pair_cosine | DESCRIPTIVE |  | 0.9999975381576538 | results/candidate_density/candidate_density_20260921/01_sensitivity_pool178/A_pool178.npy : tensor[0, :, :] |
| f04_signatures: median_nearest_cosine | DESCRIPTIVE |  | 0.9999966042295564 | results/candidate_density/candidate_density_20260921/01_sensitivity_pool178/A_pool178.npy : tensor[1, :, :] |
| f04_signatures: share_above_0_99 | DESCRIPTIVE |  | 0.9662921348314608 | results/candidate_density/candidate_density_20260921/01_sensitivity_pool178/A_pool178.npy : tensor[1, :, :] |
| f04_signatures: share_above_0_999 | DESCRIPTIVE |  | 0.9157303370786516 | results/candidate_density/candidate_density_20260921/01_sensitivity_pool178/A_pool178.npy : tensor[1, :, :] |
| f04_signatures: share_above_0_999999 | DESCRIPTIVE |  | 0.3595505617977528 | results/candidate_density/candidate_density_20260921/01_sensitivity_pool178/A_pool178.npy : tensor[1, :, :] |
| f04_signatures: sensor_median_cosine | DESCRIPTIVE |  | 0.9963291732935168 | results/candidate_density/candidate_density_20260921/01_sensitivity_pool178/A_pool178.npy : tensor[1, :, :] |
| f04_signatures: non_sensor_median_cosine | DESCRIPTIVE |  | 0.9999973027715592 | results/candidate_density/candidate_density_20260921/01_sensitivity_pool178/A_pool178.npy : tensor[1, :, :] |
| f04_signatures: shown_pair_cosine | DESCRIPTIVE |  | 0.9999980637524096 | results/candidate_density/candidate_density_20260921/01_sensitivity_pool178/A_pool178.npy : tensor[1, :, :] |
| f04_signatures: median_nearest_cosine | DESCRIPTIVE |  | 0.9999968916658336 | results/candidate_density/candidate_density_20260921/01_sensitivity_pool178/A_pool178.npy : tensor[2, :, :] |
| f04_signatures: share_above_0_99 | DESCRIPTIVE |  | 0.9662921348314608 | results/candidate_density/candidate_density_20260921/01_sensitivity_pool178/A_pool178.npy : tensor[2, :, :] |
| f04_signatures: share_above_0_999 | DESCRIPTIVE |  | 0.9157303370786516 | results/candidate_density/candidate_density_20260921/01_sensitivity_pool178/A_pool178.npy : tensor[2, :, :] |
| f04_signatures: share_above_0_999999 | DESCRIPTIVE |  | 0.3932584269662921 | results/candidate_density/candidate_density_20260921/01_sensitivity_pool178/A_pool178.npy : tensor[2, :, :] |
| f04_signatures: sensor_median_cosine | DESCRIPTIVE |  | 0.9969516684379826 | results/candidate_density/candidate_density_20260921/01_sensitivity_pool178/A_pool178.npy : tensor[2, :, :] |
| f04_signatures: non_sensor_median_cosine | DESCRIPTIVE |  | 0.9999981189635287 | results/candidate_density/candidate_density_20260921/01_sensitivity_pool178/A_pool178.npy : tensor[2, :, :] |
| f04_signatures: shown_pair_cosine | DESCRIPTIVE |  | 0.999998214206362 | results/candidate_density/candidate_density_20260921/01_sensitivity_pool178/A_pool178.npy : tensor[2, :, :] |
| f04_signatures: External approximate preview: share_above_0_99 | MATCH | 96.6 | 96.62921348314607 | results/candidate_density/candidate_density_20260921/01_sensitivity_pool178/A_pool178.npy : tensor[0, :, :] |
| f04_signatures: External approximate preview: share_above_0_999 | MATCH | 90.4 | 90.4494382022472 | results/candidate_density/candidate_density_20260921/01_sensitivity_pool178/A_pool178.npy : tensor[0, :, :] |
| f04_signatures: External approximate preview: sensor_median_cosine | MATCH | 0.995 | 0.9953189063920056 | results/candidate_density/candidate_density_20260921/01_sensitivity_pool178/A_pool178.npy : tensor[0, :, :] |
| f04_signatures: External approximate preview: non_sensor_median_cosine | MATCH | 1.0 | 0.9999955059686676 | results/candidate_density/candidate_density_20260921/01_sensitivity_pool178/A_pool178.npy : tensor[0, :, :] |
| f05_fidelity_cost: Exact maximum head difference (m) | MATCH | 2.602e-18 | 2.6020852139652106e-18 | results/final_report_figures_20261011_stage2_final_v1/source/fig02_exactness_and_cost.csv : 1330 |
| f05_fidelity_cost: Map maximum head difference (m) | MATCH | 0.382 | 0.3819234696722226 | results/final_report_figures_20261011_stage2_final_v1/source/fig02_exactness_and_cost.csv : 1677 |
| f05_fidelity_cost: forward_40_solve_suite_median Parent / 179 ratio | MATCH | 76.0 | 75.95177551250396 | results/final_report_figures_20261011_stage2_final_v1/source/fig02_exactness_and_cost.csv : 1911, 1912 |
| f05_fidelity_cost: forward_40_solve_suite_median Parent / 45 ratio | MATCH | 184.8 | 184.8398727433241 | results/final_report_figures_20261011_stage2_final_v1/source/fig02_exactness_and_cost.csv : 1911, 1913 |
| f05_fidelity_cost: linear_full_sweep Parent / 179 ratio | MATCH | 90.7 | 90.7284286831643 | results/final_report_figures_20261011_stage2_final_v1/source/fig02_exactness_and_cost.csv : 1905, 1910 |
| f05_fidelity_cost: nonlinear_per_trial Parent / 179 ratio | MATCH | 139.9 | 139.87961983052446 | results/final_report_figures_20261011_stage2_final_v1/source/fig02_exactness_and_cost.csv : 1899, 1904 |
| f07_candidate_pool: linear_nearest_signature Top-1 decrease (pp) | MATCH | 25.5 | 25.462962962962955 | results/candidate_density/candidate_density_20260921/06_tables/primary_claim.json : per_estimator.linear_nearest_signature.macro_difference |
| f07_candidate_pool: linear_nearest_signature macro_top1_p9 (%) | MATCH | 54.2 | 54.243827160493815 | results/candidate_density/candidate_density_20260921/06_tables/primary_claim.json : per_estimator.linear_nearest_signature.macro_top1_p9 |
| f07_candidate_pool: linear_nearest_signature macro_top1_p178 (%) | MATCH | 28.8 | 28.780864197530864 | results/candidate_density/candidate_density_20260921/06_tables/primary_claim.json : per_estimator.linear_nearest_signature.macro_top1_p178 |
| f07_candidate_pool: linear_nearest_signature ci_low (%) | MATCH | -37.8 | -37.808641975308646 | results/candidate_density/candidate_density_20260921/06_tables/primary_claim.json : per_estimator.linear_nearest_signature.ci_low |
| f07_candidate_pool: linear_nearest_signature ci_high (%) | MATCH | -13.3 | -13.348765432098764 | results/candidate_density/candidate_density_20260921/06_tables/primary_claim.json : per_estimator.linear_nearest_signature.ci_high |
| f07_candidate_pool: nonlinear_one_sparse Top-1 decrease (pp) | MATCH | 19.1 | 19.05864197530864 | results/candidate_density/candidate_density_20260921/06_tables/primary_claim.json : per_estimator.nonlinear_one_sparse.macro_difference |
| f07_candidate_pool: nonlinear_one_sparse macro_top1_p9 (%) | MATCH | 53.9 | 53.93518518518518 | results/candidate_density/candidate_density_20260921/06_tables/primary_claim.json : per_estimator.nonlinear_one_sparse.macro_top1_p9 |
| f07_candidate_pool: nonlinear_one_sparse macro_top1_p178 (%) | MATCH | 34.9 | 34.876543209876544 | results/candidate_density/candidate_density_20260921/06_tables/primary_claim.json : per_estimator.nonlinear_one_sparse.macro_top1_p178 |
| f07_candidate_pool: nonlinear_one_sparse ci_low (%) | MATCH | -28.7 | -28.70370370370371 | results/candidate_density/candidate_density_20260921/06_tables/primary_claim.json : per_estimator.nonlinear_one_sparse.ci_low |
| f07_candidate_pool: nonlinear_one_sparse ci_high (%) | MATCH | -10.0 | -9.953703703703706 | results/candidate_density/candidate_density_20260921/06_tables/primary_claim.json : per_estimator.nonlinear_one_sparse.ci_high |
| f06_discharge_error: linear_nearest_signature P178 all-trial median relative error | MATCH | 0.438 | 0.4378485036143902 | results/report_support_20260928/tables/magnitude_tables.csv : 43 |
| f06_discharge_error: linear_nearest_signature ECDF median agrees with retained table | MATCH | 0.4378485036143902 | 0.4378485036143902 | results/final_report_figures_20261010_a4/source/fig07_magnitude_error.csv : 2,3,4,5,6,7,8,9,10,11,12,13,14,15,16,17,18,19,20,21,22,23,24,25,26,27,28,29,30,31,32,33,34,35,36,37,38,39,40,41,42,43,44,45,46,47,48,49,50,51,52,53,54,55,56,57,58,59,60,61,62,63,64,65,66,67,68,69,70,71,72,73,76,77,78,79,80,81,82,83,84,85,86,87,88,89,90,91,92,93,94,95,96,97,98,99,100,101,102,103,104,105,106,107,108,109,110,111,112,113,114,115,116,117,118,119,120,121,122,123,124,125,126,127,128,129,130,131,132,133,134,135,136,137,138,139,140,141,142,143,144,145,146,147,148,149,150,151,152,153,154,155,156,157,158,159,160,161,162,163,164,165,166,167,168,169,170,171,172,173,174,175,176,177,178,179,180,181,182,183,184,185,186,187,188,189,190,191,192,193,194,195,196,197,198,199,200,201,202,203,204,205,206,207,208,209,210,211,212,213,214,215,216,217,218,219,220,221,222,223,224,225,226,227,228,229,230,231,232,233,234,235,236,237,238,239,240,241,242,243,244,245,246 |
| f06_discharge_error: linear_nearest_signature correct-location count | MATCH | 72 | 72.0 | results/final_report_figures_20261010_a4/source/fig07_magnitude_error.csv : 2–73 |
| f06_discharge_error: linear_nearest_signature denominator | MATCH | 243 | 243.0 | results/final_report_figures_20261010_a4/source/fig07_magnitude_error.csv : all linear_nearest_signature relative ECDF rows |
| f06_discharge_error: nonlinear_one_sparse P178 all-trial median relative error | MATCH | 0.109 | 0.1092387641709251 | results/report_support_20260928/tables/magnitude_tables.csv : 44 |
| f06_discharge_error: nonlinear_one_sparse ECDF median agrees with retained table | MATCH | 0.1092387641709251 | 0.1092387641709251 | results/final_report_figures_20261010_a4/source/fig07_magnitude_error.csv : 249,250,251,252,253,254,255,256,257,258,259,260,261,262,263,264,265,266,267,268,269,270,271,272,273,274,275,276,277,278,279,280,281,282,283,284,285,286,287,288,289,290,291,292,293,294,295,296,297,298,299,300,301,302,303,304,305,306,307,308,309,310,311,312,313,314,315,316,317,318,319,320,321,322,323,324,325,326,327,328,329,330,331,332,333,334,335,338,339,340,341,342,343,344,345,346,347,348,349,350,351,352,353,354,355,356,357,358,359,360,361,362,363,364,365,366,367,368,369,370,371,372,373,374,375,376,377,378,379,380,381,382,383,384,385,386,387,388,389,390,391,392,393,394,395,396,397,398,399,400,401,402,403,404,405,406,407,408,409,410,411,412,413,414,415,416,417,418,419,420,421,422,423,424,425,426,427,428,429,430,431,432,433,434,435,436,437,438,439,440,441,442,443,444,445,446,447,448,449,450,451,452,453,454,455,456,457,458,459,460,461,462,463,464,465,466,467,468,469,470,471,472,473,474,475,476,477,478,479,480,481,482,483,484,485,486,487,488,489,490,491,492,493 |
| f06_discharge_error: nonlinear_one_sparse correct-location count | MATCH | 87 | 87.0 | results/final_report_figures_20261010_a4/source/fig07_magnitude_error.csv : 249–335 |
| f06_discharge_error: nonlinear_one_sparse denominator | MATCH | 243 | 243.0 | results/final_report_figures_20261010_a4/source/fig07_magnitude_error.csv : all nonlinear_one_sparse relative ECDF rows |
| f06_discharge_error: linear_nearest_signature P9 median relative error; separate study | MATCH | 0.450 | 0.4495440310580303 | results/representation/execution_20260912/metrics/metrics_by_noise.csv : 31 |
| f06_discharge_error: nonlinear_one_sparse P9 median relative error; separate study | MATCH | 0.091 | 0.0910677967170661 | results/representation/execution_20260912/metrics/metrics_by_noise.csv : 43 |
| f08_truth_groups: linear_nearest_signature original_sensor_node, sigma=0.1: hits | MATCH | 63 | 63.00000000000001 | results/final_report_figures_20261010_a4/source/fig04_accuracy_by_truth_group.csv : 3 |
| f08_truth_groups: linear_nearest_signature original_sensor_node, sigma=0.1: denominator | MATCH | 108 | 108.0 | results/final_report_figures_20261010_a4/source/fig04_accuracy_by_truth_group.csv : 3 |
| f08_truth_groups: linear_nearest_signature original_non_sensor, sigma=0.1: hits | BOUND OK | 24 | 8.999999999999991 | results/final_report_figures_20261010_a4/source/fig04_accuracy_by_truth_group.csv : 9 |
| f08_truth_groups: linear_nearest_signature original_non_sensor, sigma=0.1: denominator | MATCH | 135 | 135.0 | results/final_report_figures_20261010_a4/source/fig04_accuracy_by_truth_group.csv : 9 |
| f08_truth_groups: linear_nearest_signature new_retained, sigma=0.1: hits | MATCH | 10 | 9.999999999999991 | results/final_report_figures_20261010_a4/source/fig04_accuracy_by_truth_group.csv : 15 |
| f08_truth_groups: linear_nearest_signature new_retained, sigma=0.1: denominator | MATCH | 108 | 108.0 | results/final_report_figures_20261010_a4/source/fig04_accuracy_by_truth_group.csv : 15 |
| f08_truth_groups: linear_nearest_signature new_retained, sigma=0: hits | MATCH | 56 | 56.0 | results/final_report_figures_20261010_a4/source/fig04_accuracy_by_truth_group.csv : 19 |
| f08_truth_groups: linear_nearest_signature new_retained, sigma=0: denominator | MATCH | 108 | 108.0 | results/final_report_figures_20261010_a4/source/fig04_accuracy_by_truth_group.csv : 19 |
| f08_truth_groups: nonlinear_one_sparse original_sensor_node, sigma=0.1: hits | MATCH | 63 | 63.00000000000001 | results/final_report_figures_20261010_a4/source/fig04_accuracy_by_truth_group.csv : 21 |
| f08_truth_groups: nonlinear_one_sparse original_sensor_node, sigma=0.1: denominator | MATCH | 108 | 108.0 | results/final_report_figures_20261010_a4/source/fig04_accuracy_by_truth_group.csv : 21 |
| f08_truth_groups: nonlinear_one_sparse original_non_sensor, sigma=0.1: hits | BOUND OK | 24 | 23.99999999999999 | results/final_report_figures_20261010_a4/source/fig04_accuracy_by_truth_group.csv : 27 |
| f08_truth_groups: nonlinear_one_sparse original_non_sensor, sigma=0.1: denominator | MATCH | 135 | 135.0 | results/final_report_figures_20261010_a4/source/fig04_accuracy_by_truth_group.csv : 27 |
| f08_truth_groups: nonlinear_one_sparse new_retained, sigma=0.1: hits | MATCH | 10 | 9.999999999999991 | results/final_report_figures_20261010_a4/source/fig04_accuracy_by_truth_group.csv : 33 |
| f08_truth_groups: nonlinear_one_sparse new_retained, sigma=0.1: denominator | MATCH | 108 | 108.0 | results/final_report_figures_20261010_a4/source/fig04_accuracy_by_truth_group.csv : 33 |
| f08_truth_groups: nonlinear_one_sparse new_retained, sigma=0: hits | MATCH | 108 | 108.0 | results/final_report_figures_20261010_a4/source/fig04_accuracy_by_truth_group.csv : 37 |
| f08_truth_groups: nonlinear_one_sparse new_retained, sigma=0: denominator | MATCH | 108 | 108.0 | results/final_report_figures_20261010_a4/source/fig04_accuracy_by_truth_group.csv : 37 |
| f09_snr_accuracy: linear_nearest_signature SNR<0.5 predictions on sensors (%) | MATCH | 87.9 | 87.94560823226755 | results/report_support_20260928/tables/sensor_attractor.csv : 36 |
| f09_snr_accuracy: linear_nearest_signature sensor share of candidate pool (%) | MATCH | 6.7 | 6.741573033707859 | results/report_support_20260928/tables/sensor_attractor.csv : 36 |
| f09_snr_accuracy: linear_nearest_signature SNR<0.5 sensor-truth trial share (%) | MATCH | 40.9 | 40.90407938257993 | results/report_support_20260928/tables/sensor_attractor.csv : 36 |
| f09_snr_accuracy: nonlinear_one_sparse SNR<0.5 predictions on sensors (%) | MATCH | 85.2 | 85.22601984564498 | results/report_support_20260928/tables/sensor_attractor.csv : 37 |
| f09_snr_accuracy: nonlinear_one_sparse sensor share of candidate pool (%) | MATCH | 6.7 | 6.741573033707859 | results/report_support_20260928/tables/sensor_attractor.csv : 37 |
| f09_snr_accuracy: nonlinear_one_sparse SNR<0.5 sensor-truth trial share (%) | MATCH | 40.9 | 40.90407938257993 | results/report_support_20260928/tables/sensor_attractor.csv : 37 |
| f10_sensor_subsets: 9 sensors overall Top-1 (%) | MATCH | 16.0 | 16.04938271604938 | results/candidate_density/sensor_count_20260926/summary.csv : 12 |
| f10_sensor_subsets: 9 sensors on_active_top1_seeded (%) | MATCH | 40.5 | 40.47619047619048 | results/report_support_20260928/tables/sensor_count_mechanism.csv : 8 |
| f10_sensor_subsets: 9 sensors off_active_top1_seeded (%) | MATCH | 5.0 | 5.0179211469534 | results/report_support_20260928/tables/sensor_count_mechanism.csv : 8 |
| f10_sensor_subsets: 6 sensors overall Top-1 (%) | MATCH | 17.6 | 17.61316872427983 | results/candidate_density/sensor_count_20260926/summary.csv : 7 |
| f10_sensor_subsets: 6 sensors on_active_top1_seeded (%) | MATCH | 60.9 | 60.94276094276094 | results/report_support_20260928/tables/sensor_count_mechanism.csv : 14 |
| f10_sensor_subsets: 6 sensors off_active_top1_seeded (%) | MATCH | 3.6 | 3.59477124183006 | results/report_support_20260928/tables/sensor_count_mechanism.csv : 14 |
| f11_coverage_burden: Nearest signature Top-5 coverage (%) | MATCH | 44.1 | 44.05864197530864 | results/final_report_figures_20261011_stage2_final_v1/source/fig06_coverage_burden.csv : 45 |
| f11_coverage_burden: Nearest signature Top-5 burden (m) | MATCH | 741.5 | 741.4864969135801 | results/final_report_figures_20261011_stage2_final_v1/source/fig06_coverage_burden.csv : 45 |
| f11_coverage_burden: Nearest signature Top-10 coverage (%) | MATCH | 48.8 | 48.84259259259259 | results/final_report_figures_20261011_stage2_final_v1/source/fig06_coverage_burden.csv : 50 |
| f11_coverage_burden: Nearest signature Top-10 burden (m) | MATCH | 1520.4 | 1520.385586419753 | results/final_report_figures_20261011_stage2_final_v1/source/fig06_coverage_burden.csv : 50 |
| f06_discharge_error: tab:results-magnitude-error linear_nearest_signature all n_trials | MATCH | 243 | 243.0 | results/report_support_20260928/tables/magnitude_tables.csv : 43 |
| f06_discharge_error: tab:results-magnitude-error linear_nearest_signature all rel_err_median | MATCH | 0.438 | 0.4378485036143902 | results/report_support_20260928/tables/magnitude_tables.csv : 43 |
| f06_discharge_error: tab:results-magnitude-error linear_nearest_signature all rel_err_median_ci_low | MATCH | 0.180 | 0.1801493316621302 | results/report_support_20260928/tables/magnitude_tables.csv : 43 |
| f06_discharge_error: tab:results-magnitude-error linear_nearest_signature all rel_err_median_ci_high | MATCH | 0.699 | 0.6990400222196107 | results/report_support_20260928/tables/magnitude_tables.csv : 43 |
| f06_discharge_error: tab:results-magnitude-error linear_nearest_signature all rel_err_p90 | MATCH | 1.908 | 1.9079585294397428 | results/report_support_20260928/tables/magnitude_tables.csv : 43 |
| f06_discharge_error: tab:results-magnitude-error nonlinear_one_sparse all n_trials | MATCH | 243 | 243.0 | results/report_support_20260928/tables/magnitude_tables.csv : 44 |
| f06_discharge_error: tab:results-magnitude-error nonlinear_one_sparse all rel_err_median | MATCH | 0.109 | 0.1092387641709251 | results/report_support_20260928/tables/magnitude_tables.csv : 44 |
| f06_discharge_error: tab:results-magnitude-error nonlinear_one_sparse all rel_err_median_ci_low | MATCH | 0.021 | 0.0210523823770108 | results/report_support_20260928/tables/magnitude_tables.csv : 44 |
| f06_discharge_error: tab:results-magnitude-error nonlinear_one_sparse all rel_err_median_ci_high | MATCH | 0.477 | 0.4774286204121034 | results/report_support_20260928/tables/magnitude_tables.csv : 44 |
| f06_discharge_error: tab:results-magnitude-error nonlinear_one_sparse all rel_err_p90 | MATCH | 0.857 | 0.856696972096843 | results/report_support_20260928/tables/magnitude_tables.csv : 44 |
| f06_discharge_error: tab:results-magnitude-error linear_nearest_signature correct_location n_trials | MATCH | 72 | 72.0 | results/report_support_20260928/tables/magnitude_tables.csv : 45 |
| f06_discharge_error: tab:results-magnitude-error linear_nearest_signature correct_location rel_err_median | MATCH | 0.670 | 0.6697937284136254 | results/report_support_20260928/tables/magnitude_tables.csv : 45 |
| f06_discharge_error: tab:results-magnitude-error linear_nearest_signature correct_location rel_err_median_ci_low | MATCH | 0.394 | 0.3938334588555748 | results/report_support_20260928/tables/magnitude_tables.csv : 45 |
| f06_discharge_error: tab:results-magnitude-error linear_nearest_signature correct_location rel_err_median_ci_high | MATCH | 1.339 | 1.3386154421876768 | results/report_support_20260928/tables/magnitude_tables.csv : 45 |
| f06_discharge_error: tab:results-magnitude-error linear_nearest_signature correct_location rel_err_p90 | MATCH | 2.263 | 2.2626174224941984 | results/report_support_20260928/tables/magnitude_tables.csv : 45 |
| f06_discharge_error: tab:results-magnitude-error nonlinear_one_sparse correct_location n_trials | MATCH | 87 | 87.0 | results/report_support_20260928/tables/magnitude_tables.csv : 46 |
| f06_discharge_error: tab:results-magnitude-error nonlinear_one_sparse correct_location rel_err_median | MATCH | 0.0138 | 0.0137708127514733 | results/report_support_20260928/tables/magnitude_tables.csv : 46 |
| f06_discharge_error: tab:results-magnitude-error nonlinear_one_sparse correct_location rel_err_median_ci_low | MATCH | 0.0034 | 0.0034214554252229 | results/report_support_20260928/tables/magnitude_tables.csv : 46 |
| f06_discharge_error: tab:results-magnitude-error nonlinear_one_sparse correct_location rel_err_median_ci_high | MATCH | 0.0476 | 0.0475639931064738 | results/report_support_20260928/tables/magnitude_tables.csv : 46 |
| f06_discharge_error: tab:results-magnitude-error nonlinear_one_sparse correct_location rel_err_p90 | MATCH | 0.133 | 0.1326487473418335 | results/report_support_20260928/tables/magnitude_tables.csv : 46 |
| f10_sensor_subsets: tab:results-sensor-count 12 sensors subsets | MATCH | 1 | 1.0 | results/candidate_density/candidate_density_wrapup_20260926_completion/proposed_claim_rows.csv : 29 |
| f10_sensor_subsets: tab:results-sensor-count 12 sensors trials | MATCH | 243 | 243.0 | results/candidate_density/candidate_density_wrapup_20260926_completion/proposed_claim_rows.csv : 29 |
| f10_sensor_subsets: tab:results-sensor-count 12 sensors on-sensor share | MATCH | 44.4 | 44.44444444444444 | results/report_support_20260928/tables/sensor_count_mechanism.csv : 2 |
| f10_sensor_subsets: tab:results-sensor-count 12 sensors tie low | MATCH | 29.6 | 29.629629629629623 | results/candidate_density/candidate_density_wrapup_20260926_completion/proposed_claim_rows.csv : 29 |
| f10_sensor_subsets: tab:results-sensor-count 12 sensors tie high | MATCH | 30.9 | 30.86419753086419 | results/candidate_density/candidate_density_wrapup_20260926_completion/proposed_claim_rows.csv : 29 |
| f10_sensor_subsets: tab:results-sensor-count 12 sensors CI low | MATCH | 17.7 | 17.695473251028808 | results/candidate_density/candidate_density_wrapup_20260926_completion/proposed_claim_rows.csv : 29 |
| f10_sensor_subsets: tab:results-sensor-count 12 sensors CI high | MATCH | 42.0 | 41.97530864197528 | results/candidate_density/candidate_density_wrapup_20260926_completion/proposed_claim_rows.csv : 29 |
| f10_sensor_subsets: tab:results-sensor-count 9 sensors subsets | MATCH | 5 | 5.0 | results/candidate_density/candidate_density_wrapup_20260926_completion/proposed_claim_rows.csv : 24 |
| f10_sensor_subsets: tab:results-sensor-count 9 sensors trials | MATCH | 1215 | 1215.0 | results/candidate_density/candidate_density_wrapup_20260926_completion/proposed_claim_rows.csv : 24 |
| f10_sensor_subsets: tab:results-sensor-count 9 sensors on-sensor share | MATCH | 31.1 | 31.11111111111111 | results/report_support_20260928/tables/sensor_count_mechanism.csv : 8 |
| f10_sensor_subsets: tab:results-sensor-count 9 sensors tie low | MATCH | 15.3 | 15.30864197530864 | results/candidate_density/candidate_density_wrapup_20260926_completion/proposed_claim_rows.csv : 24 |
| f10_sensor_subsets: tab:results-sensor-count 9 sensors tie high | MATCH | 19.0 | 19.01234567901234 | results/candidate_density/candidate_density_wrapup_20260926_completion/proposed_claim_rows.csv : 24 |
| f10_sensor_subsets: tab:results-sensor-count 9 sensors CI low | MATCH | 7.7 | 7.65432098765432 | results/candidate_density/candidate_density_wrapup_20260926_completion/proposed_claim_rows.csv : 24 |
| f10_sensor_subsets: tab:results-sensor-count 9 sensors CI high | MATCH | 27.6 | 27.57407407407407 | results/candidate_density/candidate_density_wrapup_20260926_completion/proposed_claim_rows.csv : 24 |
| f10_sensor_subsets: tab:results-sensor-count 6 sensors subsets | MATCH | 5 | 5.0 | results/candidate_density/candidate_density_wrapup_20260926_completion/proposed_claim_rows.csv : 19 |
| f10_sensor_subsets: tab:results-sensor-count 6 sensors trials | MATCH | 1215 | 1215.0 | results/candidate_density/candidate_density_wrapup_20260926_completion/proposed_claim_rows.csv : 19 |
| f10_sensor_subsets: tab:results-sensor-count 6 sensors on-sensor share | MATCH | 24.4 | 24.44444444444444 | results/report_support_20260928/tables/sensor_count_mechanism.csv : 14 |
| f10_sensor_subsets: tab:results-sensor-count 6 sensors tie low | MATCH | 17.0 | 17.037037037037038 | results/candidate_density/candidate_density_wrapup_20260926_completion/proposed_claim_rows.csv : 19 |
| f10_sensor_subsets: tab:results-sensor-count 6 sensors tie high | MATCH | 23.8 | 23.786008230452676 | results/candidate_density/candidate_density_wrapup_20260926_completion/proposed_claim_rows.csv : 19 |
| f10_sensor_subsets: tab:results-sensor-count 6 sensors CI low | MATCH | 10.7 | 10.69958847736625 | results/candidate_density/candidate_density_wrapup_20260926_completion/proposed_claim_rows.csv : 19 |
| f10_sensor_subsets: tab:results-sensor-count 6 sensors CI high | MATCH | 30.8 | 30.78189300411522 | results/candidate_density/candidate_density_wrapup_20260926_completion/proposed_claim_rows.csv : 19 |
| f10_sensor_subsets: tab:results-sensor-count 3 sensors subsets | MATCH | 5 | 5.0 | results/candidate_density/candidate_density_wrapup_20260926_completion/proposed_claim_rows.csv : 14 |
| f10_sensor_subsets: tab:results-sensor-count 3 sensors trials | MATCH | 1215 | 1215.0 | results/candidate_density/candidate_density_wrapup_20260926_completion/proposed_claim_rows.csv : 14 |
| f10_sensor_subsets: tab:results-sensor-count 3 sensors on-sensor share | MATCH | 8.9 | 8.888888888888879 | results/report_support_20260928/tables/sensor_count_mechanism.csv : 20 |
| f10_sensor_subsets: tab:results-sensor-count 3 sensors tie low | MATCH | 7.2 | 7.24279835390946 | results/candidate_density/candidate_density_wrapup_20260926_completion/proposed_claim_rows.csv : 14 |
| f10_sensor_subsets: tab:results-sensor-count 3 sensors tie high | MATCH | 15.5 | 15.47325102880658 | results/candidate_density/candidate_density_wrapup_20260926_completion/proposed_claim_rows.csv : 14 |
| f10_sensor_subsets: tab:results-sensor-count 3 sensors CI low | MATCH | 4.1 | 4.11522633744856 | results/candidate_density/candidate_density_wrapup_20260926_completion/proposed_claim_rows.csv : 14 |
| f10_sensor_subsets: tab:results-sensor-count 3 sensors CI high | MATCH | 19.2 | 19.179012345679 | results/candidate_density/candidate_density_wrapup_20260926_completion/proposed_claim_rows.csv : 14 |

## Grayscale and visual proof

contact_sheet.png and contact_sheet_gray.png are rasterised from the delivered PDFs. Per-figure pdf_preview.png files are also retained. Automated checks do not replace visual review.

## Integration and compile

Original main.tex is untouched. The user-attached FINAL-ENGSCI700-Report-ESB-formatted.zip is authoritative; reference/report_main.tex is its byte-preserved main.tex and matches the earlier ESB ZIP. Both requested tables are checked from that snapshot. pdfLaTeX and Biber are not on PATH; optional compilation and section-page counts are NOT AVAILABLE.

## Sensitivity-source resolution and descriptive limits

The earlier ten-column input is superseded for f04 by the user-specified top-level A_pool178.npy, shape (3,12,178), verified against g0_summary.json and its retained manifest. No attempt_01 files are used. Panel (a) and the displayed pair use tensor position 0 (demand state 195); panel (b) draws all three states. Pair cosines in all three summary rows refer to the same pair displayed in (c).
The plot uses half squared distance between unit vectors to evaluate one minus cosine without subtractive cancellation. Sub-machine-epsilon differences are numerical descriptions of retained directions, not independently resolved physical separation. The cosine label rounds to 1.0000; unrounded values remain in the CSV ledger. State 0 agrees with the rounded external preview; exact values and preview tolerances are retained without adjustment.
The former f06 zero ticks represented exact zero on symmetric-log axes, not censoring floors. Only their tick labels were removed; all observations and the linear neighbourhoods remain unchanged.

## Provenance limits

input_lock.json distinguishes previous-register MATCH from new CAPTURED hashes. The workflow generator and report snapshot were captured because no controlling previous hash was found. Source registers and fonts are runtime hash-checked.

## Additional checks

Number comparisons: 109 MATCH, 2 BOUND OK, 21 DESCRIPTIVE, 0 MISMATCH, 0 NOT AVAILABLE.
Caption/snippet jargon lint: PASS.
TeX tools currently found: pdfLaTeX=None; Biber=None.
The exact seven-box workflow generator was NOT FOUND. Its content and arrangement follow the report's manifest-verified v5 SVG, with box/arrow primitives ported from the located earlier generator.
The reviewed sensor table is verified against the explicitly authorised after-change hash; its before hash and preserved snapshot remain in input_lock.json.
Non-sensor-truth bound: Nearest signature 9/135 and Nonlinear one-sparse 24/135; both satisfy at most 24/135 and are reported as BOUND OK rather than equality matches.
PDF text operators are checked for actual glyph font size, including mathematical exponents: f05 uses 10 pt mathtext bases so superscripts remain 7 pt; the f09 bin-support text remains 8 pt. Visible figure legends were inspected against their corresponding marks and curves.
