"""M3: where along the insertion axis do the policies stop?

Compares each failed rollout's closest approach (closest_mm, axis_offset_mm from the
eval CSVs) with the demo geometry measured by M2 (data/m2/episodes.csv): the oracle's
above-entrance waypoint and the port entrance, which lies the planner standoff
(50 mm) closer to the seat. A rollout's closest approach is split into an axial part
(along the insertion axis, measured back from the seat) and the lateral off-axis part:
axial = sqrt(closest^2 - off^2).

Input : data/eval_repo/eval/**/metrics.csv, data/m2/episodes.csv
Output: data/m3/stops.csv, data/m3/summary.json, tables/m3_waypoint.tex,
        figures/m3_stops_vs_waypoints.pdf
Run   : python scripts/m3_waypoint_vs_stops.py   (after M2)
"""

from __future__ import annotations

import argparse
import csv
import json
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from make_tables import RUNS, load  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
M2_EPISODES = ROOT / "data" / "m2" / "episodes.csv"
OUT_DATA = ROOT / "data" / "m3"
OUT_FIG = ROOT / "figures"
OUT_TAB = ROOT / "tables"

STANDOFF_MM = 50.0
JITTER_R_MM = 20.0
BAND_MARGIN_MM = 5.0


def read_csv(path: Path) -> list[dict]:
    with open(path, newline="") as f:
        return list(csv.DictReader(f))


def policy_stops() -> list[dict]:
    out = []
    for arch, n_demo, folders in RUNS:
        for folder in folders:
            for r in load(folder):
                if r["outcome"] == "success" or not r["closest_mm"] or not r["axis_offset_mm"]:
                    continue
                d, off = float(r["closest_mm"]), float(r["axis_offset_mm"])
                out.append({
                    "arch": arch, "n_demo": n_demo, "run": folder, "outcome": r["outcome"],
                    "closest_mm": d, "off_mm": off,
                    "axial_mm": float(np.sqrt(max(d * d - off * off, 0.0))),
                })
    return out


def band(values: np.ndarray) -> tuple[float, float]:
    return float(np.percentile(values, 5)) - BAND_MARGIN_MM, float(np.percentile(values, 95)) + BAND_MARGIN_MM


def share_in(x: np.ndarray, b: tuple[float, float]) -> float:
    return float(((x >= b[0]) & (x <= b[1])).mean())


def compare(group: list[dict], entrance_band, waypoint_band, entrance_med: float) -> dict:
    axial = np.array([s["axial_mm"] for s in group])
    off = np.array([s["off_mm"] for s in group])
    closest = np.array([s["closest_mm"] for s in group])
    return {
        "n": int(len(group)),
        "closest_med_mm": float(np.median(closest)),
        "axial_med_mm": float(np.median(axial)),
        "axial_iqr_mm": [float(x) for x in np.percentile(axial, [25, 75])],
        "axial_minus_entrance_med_mm": float(np.median(axial - entrance_med)),
        "off_med_mm": float(np.median(off)),
        "at_entrance_share": share_in(axial, entrance_band),
        "past_entrance_share": float((axial < entrance_band[0]).mean()),
        "at_waypoint_share": share_in(axial, waypoint_band),
        "inside_jitter_disk_share": float((off <= JITTER_R_MM).mean()),
    }


def write_table(rows: list[tuple[str, int, dict]], entrance_med: float, eb: tuple[float, float]) -> None:
    lines = [
        r"\begin{tabular}{l r r c r r r}",
        r"\toprule",
        r"Policy & $N_\mathrm{demo}$ & Failures & Axial stop med. (IQR) [mm] & "
        r"At entrance [\%] & Past entrance [\%] & Off-axis med. [mm] \\",
        r"\midrule",
    ]
    for arch, n_demo, c in rows:
        lines.append(
            f"{arch} & {n_demo:,} & {c['n']} & {c['axial_med_mm']:.1f} "
            f"({c['axial_iqr_mm'][0]:.1f}--{c['axial_iqr_mm'][1]:.1f}) & "
            f"{100 * c['at_entrance_share']:.0f} & {100 * c['past_entrance_share']:.0f} & "
            f"{c['off_med_mm']:.1f} \\\\".replace(",", "\\,")
        )
    lines += [
        r"\midrule",
        rf"\multicolumn{{7}}{{l}}{{Port entrance (from demos): median {entrance_med:.1f}\,mm from the seat; "
        rf"band {eb[0]:.1f}--{eb[1]:.1f}\,mm.}} \\",
        r"\bottomrule",
        r"\end{tabular}",
    ]
    OUT_TAB.mkdir(exist_ok=True)
    (OUT_TAB / "m3_waypoint.tex").write_text("\n".join(lines) + "\n", encoding="utf-8")


def plot(stops: list[dict], demo: list[dict], entrance: np.ndarray, waypoint: np.ndarray) -> None:
    import matplotlib

    matplotlib.use("Agg")
    matplotlib.rcParams.update({"pdf.fonttype": 42, "ps.fonttype": 42, "font.size": 8})
    import matplotlib.pyplot as plt

    fig, ax = plt.subplots(figsize=(3.5, 2.6), constrained_layout=True)
    for values, colour, label in ((entrance, "C2", "port entrance"), (waypoint, "C3", "above-entrance waypoint")):
        ax.axvspan(np.percentile(values, 5), np.percentile(values, 95), color=colour, alpha=0.18, lw=0, label=label)
    for arch, marker, colour in (("ACT", "o", "C0"), ("DP", "^", "C1")):
        g = [s for s in stops if s["arch"] == arch]
        ax.scatter([s["axial_mm"] for s in g], [s["off_mm"] for s in g], s=9, marker=marker,
                   facecolors="none", edgecolors=colour, lw=0.7, label=f"{arch} closest approach", zorder=2)
    ax.set_xlim(0, max(110.0, float(np.percentile(waypoint, 95)) + 10))
    ax.set_xlabel("axial distance from seat [mm]")
    ax.set_ylabel("off-axis distance [mm]")
    ax.legend(fontsize=6, loc="upper right", frameon=True, framealpha=0.9)
    OUT_FIG.mkdir(exist_ok=True)
    fig.savefig(OUT_FIG / "m3_stops_vs_waypoints.pdf")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--m2", type=Path, default=M2_EPISODES)
    ap.add_argument("--no-plot", action="store_true")
    args = ap.parse_args()

    demo = read_csv(args.m2)
    waypoint = np.array([float(r["d_above_entrance_mm"]) for r in demo])
    entrance = waypoint - STANDOFF_MM
    eb, wb = band(entrance), band(waypoint)
    entrance_med = float(np.median(entrance))

    stops = policy_stops()
    OUT_DATA.mkdir(parents=True, exist_ok=True)
    with open(OUT_DATA / "stops.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(stops[0]))
        w.writeheader()
        w.writerows(stops)

    rows = []
    for arch, n_demo, _ in RUNS:
        group = [s for s in stops if s["arch"] == arch and s["n_demo"] == n_demo]
        if group:
            rows.append((arch, n_demo, compare(group, eb, wb, entrance_med)))

    summary = {
        "entrance_axial_mm": {"median": entrance_med, "band": eb},
        "waypoint_axial_mm": {"median": float(np.median(waypoint)), "band": wb},
        "policies": {f"{a}_{n}": c for a, n, c in rows},
    }
    (OUT_DATA / "summary.json").write_text(json.dumps(summary, indent=2))
    write_table(rows, entrance_med, eb)

    print(f"entrance {entrance_med:.1f} mm (band {eb[0]:.1f}-{eb[1]:.1f}); "
          f"waypoint {np.median(waypoint):.1f} mm (band {wb[0]:.1f}-{wb[1]:.1f})")
    for a, n, c in rows:
        print(f"{a:3} {n:>6}  n={c['n']:3}  axial {c['axial_med_mm']:5.1f} [{c['axial_iqr_mm'][0]:.1f}, {c['axial_iqr_mm'][1]:.1f}]"
              f"  at-entrance {100 * c['at_entrance_share']:3.0f}%  past {100 * c['past_entrance_share']:3.0f}%"
              f"  at-waypoint {100 * c['at_waypoint_share']:3.0f}%  off {c['off_med_mm']:5.1f}")

    if not args.no_plot:
        plot(stops, demo, entrance, waypoint)


if __name__ == "__main__":
    main()
