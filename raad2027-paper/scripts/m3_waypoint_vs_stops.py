"""M3: do the policies stall where the oracle's waypoints are?

Compares each failed rollout's closest approach (closest_mm, axis_offset_mm from the
eval CSVs) with the demo waypoint geometry measured by M2 (data/m2/episodes.csv).
A rollout's closest approach is split into an axial part (along the insertion axis,
measured back from the seat) and the lateral off-axis part:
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
from scipy import stats as st

sys.path.insert(0, str(Path(__file__).resolve().parent))
from make_tables import RUNS, load  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
M2_EPISODES = ROOT / "data" / "m2" / "episodes.csv"
OUT_DATA = ROOT / "data" / "m3"
OUT_FIG = ROOT / "figures"
OUT_TAB = ROOT / "tables"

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


def disk_cdf(r: np.ndarray) -> np.ndarray:
    return np.clip(r / JITTER_R_MM, 0.0, 1.0) ** 2


def compare(group: list[dict], wp_axial: np.ndarray, band: tuple[float, float]) -> dict:
    axial = np.array([s["axial_mm"] for s in group])
    off = np.array([s["off_mm"] for s in group])
    closest = np.array([s["closest_mm"] for s in group])
    ks_axial = st.ks_2samp(axial, wp_axial)
    ks_off = st.kstest(off, disk_cdf)
    return {
        "n": int(len(group)),
        "closest_med_mm": float(np.median(closest)),
        "axial_med_mm": float(np.median(axial)),
        "axial_iqr_mm": [float(x) for x in np.percentile(axial, [25, 75])],
        "off_med_mm": float(np.median(off)),
        "in_band_share": float(((axial >= band[0]) & (axial <= band[1])).mean()),
        "inside_jitter_disk_share": float((off <= JITTER_R_MM).mean()),
        "ks_axial_vs_waypoint": {"stat": float(ks_axial.statistic), "p": float(ks_axial.pvalue)},
        "ks_off_vs_jitter_disk": {"stat": float(ks_off.statistic), "p": float(ks_off.pvalue)},
    }


def write_table(rows: list[tuple[str, int, dict]], band: tuple[float, float], wp_med: float) -> None:
    lines = [
        r"\begin{tabular}{l r r c c r r}",
        r"\toprule",
        r"Policy & $N_\mathrm{demo}$ & Failures & Axial stop med. (IQR) [mm] & "
        rf"In waypoint band [\%] & Off-axis med. [mm] & $\le{JITTER_R_MM:.0f}$\,mm [\%] \\",
        r"\midrule",
    ]
    for arch, n_demo, c in rows:
        lines.append(
            f"{arch} & {n_demo:,} & {c['n']} & {c['axial_med_mm']:.1f} "
            f"({c['axial_iqr_mm'][0]:.1f}--{c['axial_iqr_mm'][1]:.1f}) & "
            f"{100 * c['in_band_share']:.0f} & {c['off_med_mm']:.1f} & "
            f"{100 * c['inside_jitter_disk_share']:.0f} \\\\".replace(",", "\\,")
        )
    lines += [
        r"\midrule",
        rf"\multicolumn{{7}}{{l}}{{Demo above-entrance waypoint: median {wp_med:.1f}\,mm from the seat; "
        rf"band {band[0]:.1f}--{band[1]:.1f}\,mm.}} \\",
        r"\bottomrule",
        r"\end{tabular}",
    ]
    OUT_TAB.mkdir(exist_ok=True)
    (OUT_TAB / "m3_waypoint.tex").write_text("\n".join(lines) + "\n", encoding="utf-8")


def plot(stops: list[dict], demo: list[dict]) -> None:
    import matplotlib

    matplotlib.use("Agg")
    matplotlib.rcParams.update({"pdf.fonttype": 42, "ps.fonttype": 42, "font.size": 8})
    import matplotlib.pyplot as plt

    fig, ax = plt.subplots(figsize=(3.5, 2.6), constrained_layout=True)
    ap_axial = np.array([float(r["d_approach_pt_mm"]) ** 2 - float(r["off_approach_pt_mm"]) ** 2 for r in demo])
    ax.scatter(np.sqrt(np.clip(ap_axial, 0, None)), [float(r["off_approach_pt_mm"]) for r in demo],
               s=4, color="0.7", label="demo approach point", zorder=1)
    wp = [float(r["d_above_entrance_mm"]) for r in demo]
    ax.axvspan(np.percentile(wp, 5), np.percentile(wp, 95), color="C3", alpha=0.12, lw=0,
               label="demo above-entrance (p5-p95)")
    for (arch, marker) in (("ACT", "o"), ("DP", "^")):
        g = [s for s in stops if s["arch"] == arch]
        ax.scatter([s["axial_mm"] for s in g], [s["off_mm"] for s in g], s=9, marker=marker,
                   facecolors="none", edgecolors="C0" if arch == "ACT" else "C1", lw=0.7,
                   label=f"{arch} closest approach", zorder=2)
    ax.axhline(JITTER_R_MM, color="0.4", ls=":", lw=0.8)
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
    wp_axial = np.array([float(r["d_above_entrance_mm"]) for r in demo])
    band = (float(np.percentile(wp_axial, 5)) - BAND_MARGIN_MM,
            float(np.percentile(wp_axial, 95)) + BAND_MARGIN_MM)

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
            rows.append((arch, n_demo, compare(group, wp_axial, band)))

    summary = {
        "waypoint_axial_mm": {"median": float(np.median(wp_axial)),
                              "p5": float(np.percentile(wp_axial, 5)),
                              "p95": float(np.percentile(wp_axial, 95))},
        "band_mm": band,
        "policies": {f"{a}_{n}": c for a, n, c in rows},
    }
    (OUT_DATA / "summary.json").write_text(json.dumps(summary, indent=2))
    write_table(rows, band, summary["waypoint_axial_mm"]["median"])

    print(f"waypoint axial median {summary['waypoint_axial_mm']['median']:.1f} mm, band {band[0]:.1f}-{band[1]:.1f} mm")
    for a, n, c in rows:
        print(f"{a:3} {n:>6}  n={c['n']:3}  axial {c['axial_med_mm']:5.1f}  in-band {100 * c['in_band_share']:3.0f}%  "
              f"off {c['off_med_mm']:5.1f}  in-disk {100 * c['inside_jitter_disk_share']:3.0f}%  "
              f"KS axial p={c['ks_axial_vs_waypoint']['p']:.2g}")

    if not args.no_plot:
        plot(stops, demo)


if __name__ == "__main__":
    main()
