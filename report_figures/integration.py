"""Caption drafts and manual integration instructions; never edit the report."""
# ruff: noqa: E501

from pathlib import Path

CAPTIONS = {
    "f02_methodology_workflow": (
        "Methodology workflow",
        "Modelling and evaluation workflow. Networks, candidate pools, truth sites, leak sizes, noise and sensor availability are controlled separately for each study. The diagram summarises the method and does not imply a complete factorial experiment.",
    ),
    "f03_networks": (
        "Controlled network representations",
        "Parent (770 nodes, 869 pipes), Exact (179 nodes, 259 links) and Map (45 nodes, 61 links), with 12 sensors and nine truth sites, four at sensors. Parent and Map follow pipe routes; Exact links are schematic. The shared source and experimental roles are protected. Geometry alone does not establish field calibration.",
    ),
    "f04_signatures": (
        "Linearised signature directions",
        "Descriptive linearised signature directions at the 12 sensors (P=178; state 195; other states: 34, 114). Rugs mark sensors/truths. Cumulative curves censor separations below 10⁻¹²; overlays contrast two truths. Nearly collinear responses may differ by less than the imposed noise. Nonlinear one-sparse recovered all 108 noiseless newly sampled trials: near-collinearity limits recovery under noise, without proving structural failure.",
    ),
    "f05_fidelity_cost": (
        "Hydraulic fidelity and computational cost",
        "Head differences from Parent over 336 demand states; open endpoints show minima and maxima. Wall-times compare separate workloads: median 40-solve suites, complete linear sweeps, and mean nonlinear trials. Speed-ups are Parent ÷ reduced. Map inversion times were unavailable. These descriptive timings do not establish a common end-to-end speed-up; no sampling uncertainty is shown.",
    ),
    "f06_discharge_error": (
        "Leak-discharge error by location correctness",
        "Descriptive discharge-error distributions at P=178 and σ=0.1 mm, with 243 trials per estimator. Filled/open markers identify correct/wrong locations; triangles/crosses mark 90th/95th percentiles. Symmetric-log axes retain exact zeros and are linear within relative error 0.001 and absolute error 0.0001 L/s. Conditioning uses each estimator's own successes; no uncertainty bands are shown.",
    ),
    "f07_candidate_pool": (
        "Accuracy against candidate-pool size",
        "Exact-to-Exact, nine truths, 1,296 trials per estimator/pool. Solid/dashed curves show Top-1/within-500-m pessimistic tie endpoints; hatching extends to optimistic endpoints. Pale bands: hierarchical 95 percent confidence envelopes. Grey dash-dot: nine truths plus random fill. Diamonds/bars: pre-declared nested pools/random-pool 5th–95th percentiles. Dotted: chance 1/P. Annotations: P=9→178 contrasts with paired hierarchical 95 percent intervals.",
    ),
    "f08_truth_groups": (
        "Accuracy by truth cohort and noise",
        "Descriptive P=178 accuracy by noise, estimator and metric. Positive-noise denominators are 108 original sensor-node, 135 original non-sensor and 108 newly sampled trials; noiseless denominators are 36, 45 and 108. The cohorts come from studies with different network and noise schedules, so the comparison is descriptive. Bars: hierarchical-bootstrap 95 percent intervals. Noiseless points are separated.",
    ),
    "f09_snr_accuracy": (
        "Accuracy against sensor signal-to-noise ratio",
        "Parent-to-Exact, P=178, 4,752 trials per estimator, including 216 noiseless trials. SNR is sensor RMS signal divided by noise standard deviation. Pooled Top-1/within-500-m curves show pessimistic tie endpoints; hatching shows optimistic endpoints. Bands/bars: hierarchical 95 percent intervals. Support strips show trials/truth sites per bin. Lower panels split truth types descriptively. Infinity points are separate.",
    ),
    "f10_sensor_subsets": (
        "Accuracy by active sensor subset",
        "Descriptive Nearest signature accuracy, Parent-to-Exact, P=178, σ=0.1 mm. The 12-sensor reference has 243 trials; smaller counts pool five subsets, 1,215 trials each. Lines separate truths on/off active sensors; open circles/squares show individual subsets. Bars: hierarchical 95 percent intervals conditional on sampled layouts. Sensor count and placement change together; undefined subset rates are omitted.",
    ),
    "f11_coverage_burden": (
        "Shortlist coverage and inspection-burden proxy",
        "Descriptive Exact-to-Exact Top-k coverage against once-counted incident Parent-pipe length: nine truths, 1,296 trials per estimator/pool. Successive points increase k to min(P,10). Shading at P=9/178: hierarchical 95 percent confidence intervals. Intermediate-pool whiskers: 5th–95th percentiles over 50 random pools. The proxy describes inspection burden, without specifying a survey route or monetary cost.",
    ),
    "f12_reduction_sequence": (
        "Exact reduction sequence",
        "Exact operations reduce 770 nodes to 179: 230 dead-end prunes, 361 series contractions and 19 parallel merges. Open circles mark intermediate reduction stages. The remaining nodes comprise 45 protected nodes and 134 junctions of degree ≥3. Head differences use demand states 0 and 114; zero Parent self-difference is omitted. Reference lines show numerical precision bound and identity tolerance.",
    ),
    "f13_forward_verification": (
        "Development network forward verification",
        "Development network comparison with EPANET 2.2: 45 nodes, 61 pipes, and 12×44 sensitivity matrices. Heads use the shared source datum; sensitivity points show column normalised mean absolute errors. Annotations give baseline head error, flow-direction agreement, relative Frobenius matrix difference, minimum column cosine and all-node NNLS recovery over 44 noiseless leaks. These descriptive checks verify implemented equations, without field validation.",
    ),
    "f14_leak_size": (
        "Leak size and linearisation error",
        "Noiseless recovery at P=178 for 5/10/20 percent demand leaks: nine truths and three states, 27 cases per size/estimator. Descriptive linearisation errors compare existing Parent finite-leak responses with scaled Exact secant columns. Open dots show cases with horizontal display offsets; the line shows medians. No uncertainty intervals are shown; sensor geometry and demand states remain fixed.",
    ),
    "f15_lit_evaluation_design": (
        "Candidate pools and tested leak locations",
        "Compiled by the author from the reviewed studies; candidate units differ (nodes or pipes) and accuracies are not comparable across studies. Circles/squares identify candidate units; fill shade denotes sensor count. The dotted diagonal marks every candidate tested. Navy stars join this study's three evaluation designs. Values are descriptive, without uncertainty intervals.",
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
    "f12_reduction_sequence": "fig:reduction-sequence",
    "f13_forward_verification": "fig:forward-verification",
    "f14_leak_size": "fig:leak-size",
    "f15_lit_evaluation_design": "fig:lit-evaluation-design",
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
        .replace("⁻¹²", r"$^{-12}$")
        .replace("÷", r"$\div$")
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
    snippets += [
        r"% Section 3.6: \cref{fig:reduction-sequence} shows the exact reduction sequence and its head agreement with Parent.",
        r"% Section 4.1: \cref{fig:forward-verification} compares the development-network heads and sensitivity columns with EPANET.",
        r"% Section 4.3: \cref{fig:leak-size} describes noiseless recovery and finite-response linearisation error across leak sizes.",
        r"% Section 2.5: \cref{fig:lit-evaluation-design} compares candidate-pool and tested-location counts in the reviewed studies.",
    ]
    (out / "captions_draft.tex").write_text("\n".join(captions), encoding="utf-8", newline="\n")
    (out / "integration_snippets.tex").write_text("\n".join(snippets), encoding="utf-8", newline="\n")
