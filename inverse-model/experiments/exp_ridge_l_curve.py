#!/usr/bin/env python3
"""Project-native Ridge L-curve experiment."""

from __future__ import annotations

import argparse
import csv
import json
import sys
from pathlib import Path

import numpy as np


ROOT = Path(__file__).resolve().parents[2]
FORWARD_MODEL_DIR = ROOT / "forward-model-refined"
INVERSE_MODEL_DIR = ROOT / "inverse-model"

for path in (FORWARD_MODEL_DIR, INVERSE_MODEL_DIR):
    path_str = str(path)
    if path_str not in sys.path:
        sys.path.insert(0, path_str)

from core.sensitivity import SensitivityAnalyzer  # noqa: E402
from core.solver import HydraulicSolver  # noqa: E402
from solvers import RidgeSolver  # noqa: E402
from utils.loaders import load_network_from_json  # noqa: E402


DEFAULT_NETWORK = ROOT / "data" / "real_life_like" / "network.json"
DEFAULT_NETWORK_DIR = ROOT / "data" / "real_life_like" / "networks"
DEFAULT_OUTPUT_DIR = ROOT / "results" / "ridge_l_curve"


def newest_network(networks_dir: Path) -> Path:
    """Return the newest generated network JSON."""
    files = sorted(networks_dir.glob("*.json"), key=lambda path: path.stat().st_mtime, reverse=True)
    if not files:
        raise FileNotFoundError(f"No network JSON files found in {networks_dir}")
    return files[0]


def synthetic_leak(num_nodes: int, max_leaks: int, seed: int) -> np.ndarray:
    """Create one sparse synthetic leak vector."""
    rng = np.random.RandomState(seed)
    x = np.zeros(num_nodes, dtype=float)
    active_count = min(max_leaks, num_nodes)
    active_nodes = rng.choice(num_nodes, size=active_count, replace=False)
    x[active_nodes] = rng.uniform(0.001, 0.05, size=active_count)
    return x


def build_measurement(
    A: np.ndarray,
    max_leaks: int,
    noise_level: float,
    seed: int,
) -> tuple[np.ndarray, np.ndarray]:
    """Generate x_true and y = A @ x_true + noise."""
    x_true = synthetic_leak(A.shape[1], max_leaks=max_leaks, seed=seed)
    y_clean = A @ x_true

    rng = np.random.RandomState(seed + 1)
    noise_scale = noise_level * np.maximum(np.abs(y_clean), 1e-10)
    y = y_clean + rng.normal(0.0, noise_scale, size=y_clean.shape)

    return x_true, y


def ridge_solution(A: np.ndarray, y: np.ndarray, lambda_: float) -> np.ndarray:
    """Solve Ridge using the project Ridge solver."""
    solver = RidgeSolver(use_closed_form=True, verbose=0)
    return solver.solve_with_lambda(A, y, lambda_)


def l_curve_points(
    A: np.ndarray,
    y: np.ndarray,
    lambda_min: float,
    lambda_max: float,
    n_lambdas: int,
) -> list[dict[str, float]]:
    """Compute residual and solution norms for a Ridge lambda sweep."""
    lambdas = np.logspace(np.log10(lambda_min), np.log10(lambda_max), n_lambdas)
    rows = []

    for lambda_ in lambdas:
        x_hat = ridge_solution(A, y, float(lambda_))
        residual = A @ x_hat - y
        residual_norm = float(np.linalg.norm(residual, ord=2))
        solution_norm = float(np.linalg.norm(x_hat, ord=2))
        data_loss = residual_norm**2
        reg_loss = solution_norm**2
        weighted_reg = float(lambda_) * reg_loss
        rows.append(
            {
                "lambda": float(lambda_),
                "residual_norm": residual_norm,
                "solution_norm": solution_norm,
                "data_loss": data_loss,
                "reg_loss": reg_loss,
                "weighted_reg": weighted_reg,
                "objective": data_loss + weighted_reg,
                "zero_count": int(np.sum(np.isclose(x_hat, 0.0))),
                "x_min": float(np.min(x_hat)),
                "x_max": float(np.max(x_hat)),
            }
        )

    return rows


def add_l_curve_curvature(rows: list[dict[str, float]], elbow_count: int = 2) -> list[dict[str, float]]:
    """Add log-log L-curve curvature values and return selected elbow rows."""
    if len(rows) < 5:
        raise ValueError("At least 5 lambda samples are required for curvature selection.")

    lambdas = np.array([row["lambda"] for row in rows], dtype=float)
    residuals = np.array([row["residual_norm"] for row in rows], dtype=float)
    solutions = np.array([row["solution_norm"] for row in rows], dtype=float)

    t = np.log(lambdas)
    u = np.log(np.maximum(residuals, 1e-300))
    v = np.log(np.maximum(solutions, 1e-300))

    du = np.gradient(u, t)
    dv = np.gradient(v, t)
    d2u = np.gradient(du, t)
    d2v = np.gradient(dv, t)

    denominator = np.power(du**2 + dv**2, 1.5)
    curvature = np.divide(
        np.abs(du * d2v - dv * d2u),
        denominator,
        out=np.zeros_like(denominator),
        where=denominator > 0,
    )

    # Edge finite differences are less reliable, so select from interior points.
    curvature[:2] = 0.0
    curvature[-2:] = 0.0
    local_maxima = [
        idx
        for idx in range(2, len(curvature) - 2)
        if curvature[idx] > 0
        and curvature[idx] >= curvature[idx - 1]
        and curvature[idx] >= curvature[idx + 1]
    ]
    if not local_maxima:
        local_maxima = list(range(2, len(curvature) - 2))

    min_separation = max(5, len(rows) // 20)
    selected_indices: list[int] = []
    for idx in sorted(local_maxima, key=lambda item: curvature[item], reverse=True):
        if all(abs(idx - selected) >= min_separation for selected in selected_indices):
            selected_indices.append(idx)
        if len(selected_indices) == elbow_count:
            break

    if not selected_indices:
        selected_indices = [int(np.argmax(curvature))]

    for idx, row in enumerate(rows):
        row["curvature"] = float(curvature[idx])
        row["is_l_curve_elbow"] = int(idx in selected_indices)
        row["elbow_rank"] = selected_indices.index(idx) + 1 if idx in selected_indices else 0

    return [rows[idx] for idx in selected_indices]


def write_csv(rows: list[dict[str, float]], output_file: Path) -> None:
    """Write L-curve points to CSV."""
    with open(output_file, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)


def write_interactive_html(rows: list[dict[str, float]], output_file: Path) -> None:
    """Write a small interactive HTML plot with lambda hover tooltips."""
    payload = json.dumps(rows)
    html = f"""<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Ridge L-Curve</title>
  <style>
    body {{ font-family: Arial, sans-serif; margin: 24px; background: #f7f7f5; color: #17202a; }}
    #wrap {{ max-width: 1050px; position: relative; background: white; border: 1px solid #d8dee6; padding: 16px; }}
    #hint {{ max-width: 1050px; color: #4b5563; font-size: 13px; margin: 8px 0 0; }}
    svg {{ width: 100%; height: auto; display: block; }}
    .axis {{ stroke: #263238; stroke-width: 1.4; }}
    .grid {{ stroke: #e3e8ef; stroke-width: 1; }}
    .curve {{ fill: none; stroke: #2e86ab; stroke-width: 2; }}
    .point {{ stroke: white; stroke-width: 1; cursor: crosshair; }}
    .elbow {{ stroke: #111827; stroke-width: 2.5; }}
    #tooltip {{
      position: absolute; opacity: 0; pointer-events: none; background: rgba(17,24,39,.94);
      color: white; border-radius: 4px; padding: 8px 10px; font-size: 13px; line-height: 1.45;
      transform: translate(12px, -12px); white-space: nowrap;
    }}
  </style>
</head>
<body>
  <h1>Ridge L-Curve</h1>
  <div id="wrap">
    <svg id="plot" viewBox="0 0 960 640"></svg>
    <div id="tooltip"></div>
  </div>
  <div id="hint">Mouse wheel: zoom. Drag: pan. Double-click: reset.</div>
  <script>
    const points = {payload};
    const svg = document.getElementById("plot");
    const wrap = document.getElementById("wrap");
    const tooltip = document.getElementById("tooltip");
    const width = 960, height = 640;
    const margin = {{ left: 92, right: 36, top: 34, bottom: 78 }};
    const plotW = width - margin.left - margin.right;
    const plotH = height - margin.top - margin.bottom;

    const xValue = p => Math.log10(Math.max(p.residual_norm, 1e-300));
    const yValue = p => Math.log10(Math.max(p.solution_norm, 1e-300));
    const xs = points.map(xValue);
    const ys = points.map(yValue);
    const fullDomain = {{
      xMin: Math.min(...xs),
      xMax: Math.max(...xs),
      yMin: Math.min(...ys),
      yMax: Math.max(...ys),
    }};
    if (fullDomain.xMin === fullDomain.xMax) {{ fullDomain.xMin -= 1; fullDomain.xMax += 1; }}
    if (fullDomain.yMin === fullDomain.yMax) {{ fullDomain.yMin -= 1; fullDomain.yMax += 1; }}
    let domain = {{ ...fullDomain }};

    const sx = x => margin.left + ((x - domain.xMin) / (domain.xMax - domain.xMin)) * plotW;
    const sy = y => margin.top + ((domain.yMax - y) / (domain.yMax - domain.yMin)) * plotH;
    const xFromPx = px => domain.xMin + ((px - margin.left) / plotW) * (domain.xMax - domain.xMin);
    const yFromPx = py => domain.yMax - ((py - margin.top) / plotH) * (domain.yMax - domain.yMin);
    const fmt = v => Number(v).toExponential(4);
    const colorFor = i => `hsl(${{220 - (i / Math.max(points.length - 1, 1)) * 190}}, 72%, 44%)`;

    function el(name, attrs = {{}}, text = "") {{
      const node = document.createElementNS("http://www.w3.org/2000/svg", name);
      for (const [key, value] of Object.entries(attrs)) node.setAttribute(key, value);
      if (text) node.textContent = text;
      svg.appendChild(node);
      return node;
    }}

    function render() {{
      svg.replaceChildren();

      for (let i = 0; i <= 5; i++) {{
        const xt = domain.xMin + (i / 5) * (domain.xMax - domain.xMin);
        const yt = domain.yMin + (i / 5) * (domain.yMax - domain.yMin);
        el("line", {{ x1: sx(xt), y1: margin.top, x2: sx(xt), y2: height - margin.bottom, class: "grid" }});
        el("line", {{ x1: margin.left, y1: sy(yt), x2: width - margin.right, y2: sy(yt), class: "grid" }});
        el("text", {{ x: sx(xt), y: height - margin.bottom + 24, "text-anchor": "middle", "font-size": "12" }}, xt.toFixed(2));
        el("text", {{ x: margin.left - 10, y: sy(yt) + 4, "text-anchor": "end", "font-size": "12" }}, yt.toFixed(2));
      }}

      el("line", {{ x1: margin.left, y1: height - margin.bottom, x2: width - margin.right, y2: height - margin.bottom, class: "axis" }});
      el("line", {{ x1: margin.left, y1: margin.top, x2: margin.left, y2: height - margin.bottom, class: "axis" }});
      el("text", {{ x: width / 2, y: height - 25, "text-anchor": "middle", "font-size": "15" }}, "log10 residual norm ||Ax - y||2");
      const ylabel = el("text", {{ x: 22, y: height / 2, "text-anchor": "middle", "font-size": "15" }}, "log10 solution norm ||x||2");
      ylabel.setAttribute("transform", `rotate(-90 22 ${{height / 2}})`);

      const polyline = points.map(p => `${{sx(xValue(p))}},${{sy(yValue(p))}}`).join(" ");
      el("polyline", {{ points: polyline, class: "curve" }});

      points.forEach((p, i) => {{
        const c = el("circle", {{
          cx: sx(xValue(p)),
          cy: sy(yValue(p)),
          r: p.is_l_curve_elbow ? (p.elbow_rank === 1 ? 7 : 6) : 3,
          fill: p.elbow_rank === 1 ? "#ef4444" : (p.elbow_rank === 2 ? "#f59e0b" : colorFor(i)),
          class: p.is_l_curve_elbow ? "point elbow" : "point"
        }});
        c.addEventListener("mousemove", event => {{
          tooltip.innerHTML = `${{p.is_l_curve_elbow ? `L-curve elbow ${{p.elbow_rank}}<br>` : ""}}lambda: ${{fmt(p.lambda)}}<br>residual: ${{fmt(p.residual_norm)}}<br>solution: ${{fmt(p.solution_norm)}}<br>curvature: ${{fmt(p.curvature)}}`;
          const rect = wrap.getBoundingClientRect();
          tooltip.style.left = `${{event.clientX - rect.left}}px`;
          tooltip.style.top = `${{event.clientY - rect.top}}px`;
          tooltip.style.opacity = 1;
        }});
        c.addEventListener("mouseleave", () => tooltip.style.opacity = 0);
      }});
    }}

    function clientToSvg(event) {{
      const rect = svg.getBoundingClientRect();
      return {{
        x: (event.clientX - rect.left) * width / rect.width,
        y: (event.clientY - rect.top) * height / rect.height,
      }};
    }}

    function clampDomain() {{
      const minSpanX = (fullDomain.xMax - fullDomain.xMin) / 200;
      const minSpanY = (fullDomain.yMax - fullDomain.yMin) / 200;
      if (domain.xMax - domain.xMin < minSpanX) {{
        const mid = (domain.xMin + domain.xMax) / 2;
        domain.xMin = mid - minSpanX / 2;
        domain.xMax = mid + minSpanX / 2;
      }}
      if (domain.yMax - domain.yMin < minSpanY) {{
        const mid = (domain.yMin + domain.yMax) / 2;
        domain.yMin = mid - minSpanY / 2;
        domain.yMax = mid + minSpanY / 2;
      }}
    }}

    svg.addEventListener("wheel", event => {{
      event.preventDefault();
      const pos = clientToSvg(event);
      if (pos.x < margin.left || pos.x > width - margin.right || pos.y < margin.top || pos.y > height - margin.bottom) return;

      const focusX = xFromPx(pos.x);
      const focusY = yFromPx(pos.y);
      const factor = event.deltaY < 0 ? 0.82 : 1.22;
      domain = {{
        xMin: focusX - (focusX - domain.xMin) * factor,
        xMax: focusX + (domain.xMax - focusX) * factor,
        yMin: focusY - (focusY - domain.yMin) * factor,
        yMax: focusY + (domain.yMax - focusY) * factor,
      }};
      clampDomain();
      render();
    }}, {{ passive: false }});

    let dragStart = null;
    svg.addEventListener("mousedown", event => {{
      const pos = clientToSvg(event);
      dragStart = {{ pos, domain: {{ ...domain }} }};
    }});
    window.addEventListener("mousemove", event => {{
      if (!dragStart) return;
      const pos = clientToSvg(event);
      const dx = (pos.x - dragStart.pos.x) / plotW * (dragStart.domain.xMax - dragStart.domain.xMin);
      const dy = (pos.y - dragStart.pos.y) / plotH * (dragStart.domain.yMax - dragStart.domain.yMin);
      domain = {{
        xMin: dragStart.domain.xMin - dx,
        xMax: dragStart.domain.xMax - dx,
        yMin: dragStart.domain.yMin + dy,
        yMax: dragStart.domain.yMax + dy,
      }};
      render();
    }});
    window.addEventListener("mouseup", () => {{ dragStart = null; }});
    svg.addEventListener("dblclick", () => {{
      domain = {{ ...fullDomain }};
      render();
    }});

    render();
  </script>
</body>
</html>
"""
    output_file.write_text(html, encoding="utf-8")


def run(args: argparse.Namespace) -> None:
    network_path = Path(args.network) if args.network else DEFAULT_NETWORK
    if not network_path.exists():
        network_path = newest_network(Path(args.networks_dir))
    output_dir = Path(args.output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    network = load_network_from_json(str(network_path))
    solver = HydraulicSolver(network, tolerance=1e-3)
    analyzer = SensitivityAnalyzer(solver, epsilon=args.epsilon)
    A = analyzer.compute_A(network.demands, sensor_nodes=list(range(network.num_nodes)))["A"]

    _, y = build_measurement(A, max_leaks=args.max_leaks, noise_level=args.noise_level, seed=args.seed)
    rows = l_curve_points(A, y, args.lambda_min, args.lambda_max, args.n_lambdas)
    elbows = add_l_curve_curvature(rows, elbow_count=2)

    stem = network_path.stem
    csv_path = output_dir / f"{stem}_ridge_l_curve.csv"
    html_path = output_dir / f"{stem}_ridge_l_curve.html"

    write_csv(rows, csv_path)
    write_interactive_html(rows, html_path)

    print(f"Network: {network_path}")
    print(f"A shape: {A.shape}")
    print(f"Lambdas: {args.n_lambdas} from {args.lambda_min:.1e} to {args.lambda_max:.1e}")
    print(f"CSV: {csv_path}")
    print(f"HTML: {html_path}")
    print("\nL-curve elbows by log-log curvature:")
    for elbow in elbows:
        print(
            f"  rank={int(elbow['elbow_rank'])} "
            f"lambda={elbow['lambda']:.6e} "
            f"residual_norm={elbow['residual_norm']:.6e} "
            f"solution_norm={elbow['solution_norm']:.6e} "
            f"curvature={elbow['curvature']:.6e}"
        )

    sample_indices = sorted(set(np.linspace(0, len(rows) - 1, min(8, len(rows)), dtype=int).tolist()))
    print("\nDiagnostics:")
    for idx in sample_indices:
        row = rows[idx]
        print(
            "  "
            f"lambda={row['lambda']:.3e} "
            f"data={row['data_loss']:.3e} "
            f"reg={row['reg_loss']:.3e} "
            f"lambda*reg={row['weighted_reg']:.3e} "
            f"||x||={row['solution_norm']:.3e} "
            f"zeros={int(row['zero_count'])} "
            f"x_min={row['x_min']:.3e} "
            f"x_max={row['x_max']:.3e}"
        )


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Run project-native Ridge L-curve sweep")
    parser.add_argument("--network", type=str, default=None, help="Network JSON. Defaults to data/real_life_like/network.json.")
    parser.add_argument("--networks-dir", type=str, default=str(DEFAULT_NETWORK_DIR))
    parser.add_argument("--output-dir", type=str, default=str(DEFAULT_OUTPUT_DIR))
    parser.add_argument("--lambda-min", type=float, default=1e-8)
    parser.add_argument("--lambda-max", type=float, default=1e-1)
    parser.add_argument("--n-lambdas", type=int, default=100)
    parser.add_argument("--max-leaks", type=int, default=3)
    parser.add_argument("--noise-level", type=float, default=0.02)
    parser.add_argument("--epsilon", type=float, default=1e-4)
    parser.add_argument("--seed", type=int, default=42)
    return parser.parse_args()


if __name__ == "__main__":
    run(parse_args())
