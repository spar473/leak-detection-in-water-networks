"""Caption drafts and manual integration instructions; never edit the report."""
# ruff: noqa: E501

from pathlib import Path

CAPTIONS = {
    "f02_methodology_workflow": (
        "Methodology workflow",
        "Seven-step modelling and evaluation workflow, retaining the content and order of the diagram embedded in the report. "
        "Networks, candidate pools, leak sizes, noise and sensor availability are selected separately for each study; the diagram does not imply a complete factorial experiment. "
        "This is a conceptual diagram, with no trial denominator or uncertainty interval. The boxes summarise the controlled modelling, estimation and evaluation sequence.",
    ),
    "f03_networks": (
        "Controlled network representations",
        "Parent, Exact and Map representations with a shared Web Mercator coordinate reference. Parent has 770 nodes and 869 pipes; Exact has 179 nodes and 259 links; Map has 45 nodes and 61 links. "
        "The same 12 sensors, nine unique truth sites and source are protected in all three representations; four truths coincide with sensors. "
        "Parent lines follow retained pipe polylines, Exact links are schematic chords, and Map links follow retained Parent routes. This is a network inventory, with no sampling uncertainty; geometry is not evidence of field calibration.",
    ),
    "f04_signatures": (
        "Linearised signature directions and nearest-candidate similarity",
        "Post-hoc descriptive linearised signature directions at the 12 sensors, from the retained Exact-network sensitivity tensor "
        "used by the candidate-pool study (Exact-to-Exact, P=178; all 178 columns converged in each of three demand states). "
        "(a) Unit-normalised columns at tensor position 0 (demand state 195), sorted by dominant sensor and then by original column norm. "
        "The two rug rows mark 12 sensor-node candidates and nine truth sites. "
        "(b) Cumulative distributions of one minus the nearest other candidate's cosine, separately for sensor-node and non-sensor candidates. "
        "Solid, dashed and dotted curves denote demand states 195, 34 and 114 (tensor positions 0, 1 and 2). "
        "Separations are evaluated stably as half the squared distance between unit vectors; very small differences reflect computed directions, not independently resolved physical separation. "
        "(c) The truth whose nearest other candidate is most similar in tensor position 0, with the difference strip below. "
        "The cosine rounds to 1.0000 at four decimals; the unrounded value is retained in figure_values.csv, and this same displayed pair is evaluated across all three states there. "
        "Nearly collinear directions can produce leak-induced sensor changes that differ by less than the imposed noise; unit-normalised panels alone do not compare absolute head differences with a noise standard deviation. "
        "Nonlinear one-sparse recovered every noiseless trial in the newly sampled set (108/108), so near-collinearity limits recovery under noise and these descriptive directions alone do not establish a failure of unique recovery. "
        "No confidence intervals are attached to this matrix description.",
    ),
    "f05_fidelity_cost": (
        "Hydraulic fidelity and computational cost",
        "Hydraulic fidelity and workload-specific cost relative to the 770-node Parent. (a) Per-state maximum head differences at 45 comparison anchors across 336 demand states. "
        "Open endpoints span the descriptive minimum and maximum, not confidence intervals; Parent self-difference is zero and omitted from the logarithmic axis. "
        "(b) Three separate wall-time workloads: median of three matched 40-forward-solve runs; a sequential linear sweep including matrix construction, truth generation and 1,728 scored trials; "
        "and nonlinear one-sparse mean time per trial from nine clean trials per representation. Ratios are Parent divided by the reduced representation; Map inversion times were not measured. "
        "Timings are descriptive on one machine and do not establish a common end-to-end speed-up. Equivalence is conditional on the tested model, demands and protected roles.",
    ),
    "f06_discharge_error": (
        "Leak-discharge error by location correctness",
        "Post-hoc descriptive cumulative distributions of relative and absolute leak-discharge error at P=178 and noise standard deviation 0.1 mm "
        "(Parent-to-Exact; nine original truths, three selected demand states, 5/10/20 percent leaks and three noise repeats; 243 trials per estimator). "
        "Nearest signature has 72 correct and 171 wrong Top-1 locations; Nonlinear one-sparse has 87 correct and 156 wrong locations. "
        "Filled and open markers distinguish correct and wrong locations; navy circles and blue dashed squares distinguish estimators. Triangles and crosses identify retained 90th and 95th percentiles. "
        "Axes are symmetric-log: logarithmic away from zero and linear within relative error 0.001 or absolute error 0.0001 L/s. "
        "The previous zero tick represented exact zero, not a display floor; its label is now omitted while zero and small errors remain visible. "
        "No uncertainty bands are shown; the report table retains hierarchical-bootstrap intervals for median errors. Conditioning uses each estimator's own successes and is not a paired comparison.",
    ),
    "f07_candidate_pool": (
        "Accuracy against candidate-pool size",
        "Candidate-pool effects for nine fixed truths, 12 sensors and 1,296 headline trials per estimator and pool "
        "(Exact-to-Exact; three selected states, 5/10/20 percent leaks, all declared noise/repeat conditions). "
        "Solid and dashed curves show pessimistic tie endpoints for Top-1 and within-500-m accuracy when the truth plus P minus one candidates is sampled from the other 177 retained nodes; hatching extends to optimistic endpoints. "
        "Pale bands are retained hierarchical 95 percent Top-1 confidence envelopes. The grey dash-dot curve contains all nine truths plus random fill. "
        "Diamonds and bars show retained pools and 5th--95th percentiles across 50 nested candidate chains at intermediate P; these percentiles are not confidence intervals, and endpoints have one pool. "
        "The dotted curve is the chance reference 1/P. The in-panel annotations report the P=9 to 178 selected-point Top-1 contrasts and retained paired hierarchical 95 percent intervals "
        "(2,000 draws, state then case then noise/repeat). The truth population is fixed; this does not estimate network-wide accuracy.",
    ),
    "f08_truth_groups": (
        "Accuracy by truth cohort and noise",
        "Post-hoc descriptive accuracy against noise standard deviation at P=178. Columns identify estimators; rows show Top-1 and within-500-m accuracy. "
        "The original sensor-node cohort has four sites and 108 trials per positive noise level, the original non-sensor cohort five sites and 135 trials, "
        "and the newly sampled retained cohort 12 sites and 108 trials. Noiseless counts are respectively 36, 45 and 108 per estimator. "
        "The cohorts come from studies with different network and noise schedules, so the comparison is descriptive: the original cohorts use Exact-to-Exact truth, whereas newly sampled retained truths use Parent-to-Exact. "
        "The newly sampled cohort includes one sensor site. Error bars are retained hierarchical-bootstrap 95 percent confidence intervals for each cohort and condition, not a matched cohort contrast. "
        "Noiseless points sit separately beyond the dotted divider and are not joined to noisy curves.",
    ),
    "f09_snr_accuracy": (
        "Accuracy against sensor signal-to-noise ratio",
        "Accuracy against sensor SNR, defined as the RMS clean head signal over 12 sensors divided by noise standard deviation "
        "(Parent-to-Exact, P=178). Each estimator has 4,752 trials: eight leak sizes, nine truths, three states, and one noiseless plus seven noisy conditions with three repeats. "
        "(a,b) Pooled Top-1 and within-500-m accuracy in 17 noisy SNR bins. Lines show pessimistic tie endpoints, hatching extends to optimistic endpoints and pale bands are retained hierarchical 95 percent confidence envelopes. "
        "The 216 noiseless trials per estimator are shown separately at infinity and are never joined to the noisy curves. "
        "The support strips give trials per estimator and distinct truth sites; upper bounds are exclusive for the first 16 bins, while the final bin is SNR at least 1000. "
        "(c,d) Selected-point Top-1 for four sensor-node and five non-sensor truths, with retained within-bin/group hierarchical 95 percent intervals and geometric-mean SNR positions. "
        "Intervals use 2,000 retained draws, with states then cases then noise/repeat; bins share noise draws and are not independent. Pooled panels are declared descriptive and the truth-type split is post-hoc. No detection threshold is identified.",
    ),
    "f10_sensor_subsets": (
        "Accuracy by active sensor subset",
        "Post-hoc descriptive sensor-subset characterisation for Nearest signature "
        "(Parent-to-Exact, P=178, noise standard deviation 0.1 mm; nine original truths, three selected states, 5/10/20 percent leaks, three repeats). "
        "The 12-sensor reference layout has 243 trials; each smaller count pools five sampled subsets of 243 trials, giving 1,215 trials. "
        "Lines separate truths on and off the active sensors; open dots show individual subsets, and bars are retained hierarchical 95 percent intervals conditional on the sampled layouts. "
        "At 12 sensors there are 108 on-active and 135 off-active trials; at nine, six and three sensors the pooled splits are 378/837, 297/918 and 108/1107. "
        "One three-sensor subset has no on-active truth trials, so its undefined on-active rate has no dot. Sensor count and placement change together; the reference layout was not sampled by the subset process. No monotonic sensor-count law is identified.",
    ),
    "f11_coverage_burden": (
        "Shortlist coverage and inspection-burden proxy",
        "Post-hoc descriptive stored-rank Top-k coverage against the mean once-counted incident Parent-pipe-length proxy "
        "(Exact-to-Exact; nine fixed truths, 12 sensors, 1,296 headline trials per estimator: three selected states, 5/10/20 percent leaks and all declared noise conditions). "
        "Curves identify candidate-pool size P; successive points increase k from one to the smaller of P and ten. P=9 reaches full coverage at k=9 by construction. "
        "Shading for P=9 and 178 shows retained hierarchical 95 percent coverage confidence intervals (2,000 draws; states then cases then noise/repeat). "
        "Whiskers at P=20,45,90 show coverage and burden 5th--95th percentiles over 50 candidate chains, not confidence intervals. "
        "Stored-rank Top-k and selected-point Top-1 can differ for nonlinear near-ties. The burden proxy counts each incident Parent pipe once and is not a survey route, monetary cost or connected search zone; no operating k is selected.",
    ),
}

LABELS = {
    "f02_methodology_workflow": "fig:methodology-workflow",
    "f03_networks": "fig:controlled_network_representations",
    "f04_signatures": "fig:signatures",
    "f05_fidelity_cost": "fig:reduction-cost",
    "f06_discharge_error": "fig:discharge-error",
    "f07_candidate_pool": "fig:results-candidate-density",
    "f08_truth_groups": "fig:truth-groups",
    "f09_snr_accuracy": "fig:results-snr-accuracy",
    "f10_sensor_subsets": "fig:sensor-subsets",
    "f11_coverage_burden": "fig:results-coverage-burden",
}


def tex(text):
    return (
        text.replace(" percent", "\\%")
        .replace("P=", "P = ")
        .replace("95\\%", "95\\%")
        .replace("×", r"$\times$")
        .replace("→", r"$\to$")
        .replace("≥", r"$\geq$")
        .replace("∞", r"$\infty$")
        .replace("σ", r"$\sigma$")
        .replace("_", r"\_")
    )


def write(out_dir):
    out = Path(out_dir)
    captions = ["% Caption drafts; source manuscript is untouched.", ""]
    snippets = [
        "% Copy delivered PDFs into the report figures/ folder manually.",
        "% Paste each replacement at its existing figure location. Do not add a duplicate label.",
        "% The signature figure uses the retained 178-candidate Exact-network sensitivity tensor.",
        "% If replacing tab:results-sensor-count, update its existing prose references to fig:sensor-subsets.",
        "",
    ]
    for stem, (short, long) in CAPTIONS.items():
        caption = "\\caption[" + tex(short) + "]{" + tex(long) + "}"
        captions += ["% " + stem, caption, ""]
        env = [
            "\\begin{figure}[tbp]",
            "\\centering",
            f"\\includegraphics[width=144mm]{{figures/{stem}.pdf}}",
            caption,
            "\\label{" + LABELS[stem] + "}",
            "\\end{figure}",
        ]
        snippets += ["% " + stem] + env + [""]
    snippets += [
        r"% Suggested new references (manual text integration):",
        r"% Section 3.4 or 4.1:",
        r"% \cref{fig:signatures} describes the linearised signature directions and their nearest-candidate similarities in the retained 178-site pool.",
        r"% Section 4.3, beside tab:results-magnitude-error:",
        r"% \cref{fig:discharge-error} shows discharge-error distributions conditional on location correctness for each estimator.",
        r"% Section 4.4, after the truth-population discussion:",
        r"% \cref{fig:truth-groups} compares truth cohorts descriptively across their retained noise conditions.",
        r"% Section 4.5, in place of tab:results-sensor-count if that table is removed:",
        r"% \cref{fig:sensor-subsets} separates accuracy by whether the truth coincides with an active sensor and shows the sampled layouts.",
        "",
    ]
    (out / "captions_draft.tex").write_text("\n".join(captions), encoding="utf-8", newline="\n")
    (out / "integration_snippets.tex").write_text("\n".join(snippets), encoding="utf-8", newline="\n")
