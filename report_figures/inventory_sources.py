"""One-time inventory capture; never run automatically to refresh locked hashes."""
# ruff: noqa: E501

import hashlib
import json
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
HERE = Path(__file__).resolve().parent
A4 = "results/final_report_figures_20261010_a4"
FINAL = "results/final_report_figures_20261011_stage2_final_v1"
PASS = "results/final/report_figures_pass02_20261013/release"
BASE = "data/network_design/titahi_bay_gloaming_hill"
SUP = "results/report_support_20260928"
FIGURES = {
    "f02_methodology_workflow": ("build_methodology_workflow.py: build/add_box/add_arrow", ["workflow"]),
    "f03_networks": (
        "build_pass02a.py: main, network-map block",
        ["nodes", "pipes", "exact_nodes", "exact_pipes", "map_nodes", "map_paths", "sensors", "truths"],
    ),
    "f04_signatures": (
        "build_pass02a.py: main, reference-signature block; STOP P=10 records / 9 sites",
        ["matrix", "columns", "sensor_rows", "states"],
    ),
    "f05_fidelity_cost": ("refine_report_figures_pilot.py: fidelity/f2_b", ["fidelity"]),
    "f06_discharge_error": ("build_figures.py: fig07", ["discharge", "magnitude"]),
    "f07_candidate_pool": ("refine_report_figures_pilot.py: density; refine_section4_figures.py: f5_final", ["pool", "contrast"]),
    "f08_truth_groups": ("build_figures.py: fig04/sigma_axis", ["groups"]),
    "f09_snr_accuracy": (
        "refine_section4_figures.py: f8_refined; finalize_section4_figures.py: targeted refinements",
        ["snr", "support", "attractor"],
    ),
    "f10_sensor_subsets": ("build_figures.py: fig09", ["subsets", "sensor_mechanism", "sensor_summary", "sensor_claims"]),
    "f11_coverage_burden": ("refine_section4_figures.py: f6_refined; finalize_section4_figures.py: targeted refinements", ["coverage"]),
}
PATHS = {
    "workflow": "results/final_report_figures_20261011_pilot_v1/staging_asset_repair/generator/build_methodology_workflow.py",
    "nodes": f"{BASE}/parent/parent_nodes.csv",
    "pipes": f"{BASE}/parent/parent_pipes.csv",
    "exact_nodes": f"{BASE}/exact_reduced/exact_reduced_nodes.csv",
    "exact_pipes": f"{BASE}/exact_reduced/exact_reduced_pipes.csv",
    "map_nodes": f"{BASE}/map_reduced/map_reduced_node_parent_crosswalk.csv",
    "map_paths": f"{BASE}/map_reduced/map_reduced_edge_parent_paths.csv",
    "sensors": f"{BASE}/exact_reduced/sensor_nodes.csv",
    "truths": f"{BASE}/exact_reduced/leak_candidate_records.csv",
    "matrix": f"{BASE}/sensitivity_validation/A_parent_reference_state.csv",
    "columns": f"{BASE}/sensitivity_validation/candidate_columns.csv",
    "sensor_rows": f"{BASE}/sensitivity_validation/sensor_rows.csv",
    "states": f"{BASE}/sensitivity_validation/state_index.csv",
    "fidelity": f"{FINAL}/source/fig02_exactness_and_cost.csv",
    "discharge": f"{A4}/source/fig07_magnitude_error.csv",
    "magnitude": f"{SUP}/tables/magnitude_tables.csv",
    "groups": f"{A4}/source/fig04_accuracy_by_truth_group.csv",
    "pool": f"{FINAL}/source/fig05_candidate_density.csv",
    "contrast": "results/candidate_density/candidate_density_20260921/06_tables/primary_claim.json",
    "snr": f"{FINAL}/source/fig08_snr_accuracy.csv",
    "support": f"{FINAL}/source/snr_support.csv",
    "attractor": f"{SUP}/tables/sensor_attractor.csv",
    "subsets": f"{A4}/source/fig09_sensor_count.csv",
    "sensor_mechanism": f"{SUP}/tables/sensor_count_mechanism.csv",
    "sensor_summary": "results/candidate_density/sensor_count_20260926/summary.csv",
    "sensor_claims": "results/candidate_density/candidate_density_wrapup_20260926_completion/proposed_claim_rows.csv",
    "coverage": f"{FINAL}/source/fig06_coverage_burden.csv",
    **{f"font_{n}": f"{FINAL}/integration/approved_adjusted/fonts/{n}.ttf" for n in ["times", "timesbd", "timesbi", "timesi"]},
}


def digest(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def main():
    if (HERE / "input_lock.json").exists():
        raise FileExistsError("Refusing to refresh an existing input lock")
    expected = {}

    def collect(obj, authority, base=""):
        if isinstance(obj, dict):
            if "path" in obj and "sha256" in obj:
                expected.setdefault(obj["path"].replace("\\", "/"), []).append((obj["sha256"], authority))
            for k, v in obj.items():
                if isinstance(v, str) and len(v) == 64 and all(c in "0123456789abcdefABCDEF" for c in v):
                    expected.setdefault((base + k).replace("\\", "/"), []).append((v, authority))
                else:
                    collect(v, authority, base)
        elif isinstance(obj, list):
            for v in obj:
                collect(v, authority, base)

    authorities = [f"{A4}/generator/build_manifest.json", f"{FINAL}/manifest.json", f"{PASS}/source_manifest.json", f"{SUP}/manifest.json"]
    for name in authorities:
        data = json.loads((ROOT / name).read_text(encoding="utf-8"))
        collect(data, name)
        if name.startswith(SUP):
            for k, v in data["outputs_sha256"].items():
                expected.setdefault(f"{SUP}/{k}", []).append((v, name))
        if name.startswith(FINAL):
            for k, v in data["outputs"].items():
                expected.setdefault(f"{FINAL}/{k}".replace("\\", "/"), []).append((v, name))
        if name.startswith(PASS):
            for k, v in data["files"].items():
                expected.setdefault(k, []).append((v["sha256"], name))
    for folder in ["parent", "exact_reduced", "map_reduced", "sensitivity_validation"]:
        name = f"{BASE}/{folder}/MANIFEST.json"
        authorities.append(name)
        for k, v in json.loads((ROOT / name).read_text())["files"].items():
            expected.setdefault(f"{BASE}/{folder}/{k}", []).append((v["sha256"], name))
    lock = {}
    for key, name in PATHS.items():
        p = ROOT / name
        actual = digest(p)
        checks = expected.get(name, [])
        # Absolute and old relative output names in retained registers resolve explicitly.
        if not checks:
            checks = [(h, a) for n, vals in expected.items() if n.endswith("/" + name) for h, a in vals]
        status = "MATCH" if checks and all(h.lower() == actual for h, _ in checks) else "CAPTURED" if not checks else "MISMATCH"
        lock[key] = dict(path=name, sha256=actual, register_status=status, register_checks=checks)
    for i, name in enumerate(authorities):
        lock[f"authority_{i}"] = dict(path=name, sha256=digest(ROOT / name), register_status="CAPTURED")
    archive = Path("C:/Users/User/Downloads/ENGSCI700-Final-Report-ESB.zip")
    with zipfile.ZipFile(archive) as z:
        report = z.read("main.tex")
    (HERE / "reference").mkdir(exist_ok=True)
    (HERE / "reference/report_main.tex").write_bytes(report)
    lock["report"] = dict(
        path="report_figures/reference/report_main.tex",
        sha256=hashlib.sha256(report).hexdigest(),
        register_status="CAPTURED",
        origin=str(archive),
        archive_sha256=digest(archive),
        member="main.tex",
    )
    (HERE / "input_lock.json").write_text(json.dumps(lock, indent=2), encoding="utf-8", newline="\n")
    lines = [
        "# Figure input inventory",
        "",
        "Only retained CSV/JSON values and existing workflow drawing logic are used. No solver, estimator, scoring or bootstrap execution is permitted.",
        "",
        "The explicitly named ESB ZIP was found in Downloads. Its main.tex is copied byte-for-byte into reference/report_main.tex for read-only checks. The requested extracted report directory is absent.",
        "",
        "## Figure mapping",
        "",
    ]
    for stem, (function, keys) in FIGURES.items():
        lines += [f"### {stem}", "", f"Port: `{function}`.", ""]
        for key in keys:
            item = lock[key]
            lines += [f"- `{item['path']}` — `{item['sha256']}` — {item['register_status']}"]
        lines += [""]
    lines += [
        "## Integrity",
        "",
        "Register comparisons are retained in input_lock.json. CAPTURED means no previous hash was found for that resource, not a previous-register match. Every runtime read verifies the pinned hash. Any MISMATCH blocks all figures depending on that input.",
        "",
        "## Stopped figure",
        "",
        "f04_signatures: supplied reference matrix is 12 × 10 candidate records, with nine unique physical sites. It is not the requested 12 × 178 matrix. Final STOP CONDITIONS take precedence over the earlier instruction to plot a differing P honestly. No replacement matrix, statistics or figure is fabricated.",
        "",
        "## Source dependencies",
        "",
        "The pass02 release is untracked at task start. Network plotting reads its original manifest-verified network CSV/JSON inputs directly, so those untracked release tables are not runtime dependencies.",
        "",
        "Times New Roman font paths and hashes, manuscript snapshot, authority-register paths/hashes, and every numerical input are in input_lock.json.",
    ]
    (HERE / "INVENTORY.md").write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
    print(json.dumps({k: v["register_status"] for k, v in lock.items()}, indent=2))


if __name__ == "__main__":
    main()
