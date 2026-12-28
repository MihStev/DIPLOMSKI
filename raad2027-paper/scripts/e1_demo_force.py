"""E1.3: wrist force-torque profile of the oracle demonstrations versus distance to the seat.

The wrist wrench is the joint-reaction wrench of ati_tool_link in that body's own frame.
The gripper holds the connector rigidly and the oracle keeps the orientation fixed, so
cable weight and gripper gravity appear as a per-episode constant offset. The offset is
taken as the median wrench while the tip travels in free space between the
above-entrance waypoint and the entrance, and subtracted (dF). The insertion axis is
expressed in the TCP frame to find which local force component is axial.

Input : the same dataset copy as m2 (meta/info.json + data/**.parquet)
Output: data/e1_demo/{binned.csv, episodes.csv, summary.json}, figures/e1_demo_force.pdf
Run   : python scripts/e1_demo_force.py --dataset data/m2_subset [--episodes 0]
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from m2_demo_phase_analysis import (  # noqa: E402
    FPS, ROOT, SEAT_FRAMES, describe, load_episodes, state_slices, write_csv,
)

OUT_DATA = ROOT / "data" / "e1_demo"
OUT_FIG = ROOT / "figures"
BIN_MM = 1.0
MAX_DIST_MM = 120.0
FREE_BAND_MM = (55.0, 85.0)
ENTRANCE_BAND_MM = (43.0, 47.0)


def quat_to_matrix(q: np.ndarray) -> np.ndarray:
    """(w, x, y, z) quaternions, shape (N, 4) -> rotation matrices (N, 3, 3)."""
    q = q / np.linalg.norm(q, axis=1, keepdims=True)
    w, x, y, z = q.T
    return np.stack([
        np.stack([1 - 2 * (y * y + z * z), 2 * (x * y - w * z), 2 * (x * z + w * y)], -1),
        np.stack([2 * (x * y + w * z), 1 - 2 * (x * x + z * z), 2 * (y * z - w * x)], -1),
        np.stack([2 * (x * z - w * y), 2 * (y * z + w * x), 1 - 2 * (x * x + y * y)], -1),
    ], 1)


def analyse(e: int, ep: dict, sl: dict):
    s, phase = ep["state"], ep["phase"]
    i_insert = np.flatnonzero(phase == 2)
    if not len(i_insert):
        return None
    p = s[:, sl["eef_pos_b"]]
    wrench = s[:, sl["wrist_wrench"]]
    p_seat = p[-SEAT_FRAMES:].mean(axis=0)
    seg = p_seat - p[int(i_insert[0])]
    axis_b = seg / max(np.linalg.norm(seg), 1e-9)
    rel = p_seat - p
    d_mm = 1e3 * (rel @ axis_b)

    free = (d_mm >= FREE_BAND_MM[0]) & (d_mm <= FREE_BAND_MM[1])
    if free.sum() < 5:
        return None
    dw = wrench - np.median(wrench[free], axis=0)

    r_tcp = quat_to_matrix(s[:, sl["tcp_quat_b"]])
    axis_tcp = np.einsum("nji,j->ni", r_tcp, axis_b)

    frames = np.column_stack([d_mm, dw, np.linalg.norm(dw[:, :3], axis=1), axis_tcp])
    ent = (d_mm >= ENTRANCE_BAND_MM[0]) & (d_mm <= ENTRANCE_BAND_MM[1])
    peak = np.linalg.norm(dw[:, :3], axis=1)
    row = {
        "episode": e,
        "free_noise_N": float(np.std(peak[free])),
        "entrance_peak_dF_N": float(peak[ent].max()) if ent.any() else float("nan"),
        "entrance_dF_med_N": float(np.median(peak[ent])) if ent.any() else float("nan"),
        "seated_dF_N": float(np.median(peak[-SEAT_FRAMES:])),
        "d_at_peak_mm": float(d_mm[(d_mm > 0) & (d_mm < 100)][np.argmax(peak[(d_mm > 0) & (d_mm < 100)])])
        if ((d_mm > 0) & (d_mm < 100)).any() else float("nan"),
        **{f"axis_tcp_{c}": float(v) for c, v in zip("xyz", axis_tcp[-1])},
    }
    return row, frames


def binned(frames: np.ndarray) -> list[dict]:
    edges = np.arange(0.0, MAX_DIST_MM + BIN_MM, BIN_MM)
    d = frames[:, 0]
    out = []
    for lo, hi in zip(edges[:-1], edges[1:]):
        m = (d >= lo) & (d < hi)
        row = {"d_lo_mm": lo, "d_hi_mm": hi, "frames": int(m.sum())}
        if m.any():
            q = np.percentile(frames[m, 7], [25, 50, 75])
            row.update(dF_q1_N=q[0], dF_med_N=q[1], dF_q3_N=q[2])
            for k, name in enumerate(("Fx", "Fy", "Fz", "Mx", "My", "Mz")):
                row[f"d{name}_med"] = float(np.median(frames[m, 1 + k]))
        out.append(row)
    return out


def plot(bins: list[dict], entrance_mm: float) -> None:
    import matplotlib

    matplotlib.use("Agg")
    matplotlib.rcParams.update({"pdf.fonttype": 42, "ps.fonttype": 42, "font.size": 8})
    import matplotlib.pyplot as plt

    full = [b for b in bins if b["frames"]]
    c = np.array([(b["d_lo_mm"] + b["d_hi_mm"]) / 2 for b in full])
    fig, ax = plt.subplots(figsize=(3.4, 2.0), constrained_layout=True)
    ax.plot(c, [b["dF_med_N"] for b in full], color="C0", lw=1.2, label=r"$|\Delta F|$ median")
    ax.fill_between(c, [b["dF_q1_N"] for b in full], [b["dF_q3_N"] for b in full], color="C0", alpha=0.2)
    for name, col in (("dFx_med", "C1"), ("dFy_med", "C2"), ("dFz_med", "C4")):
        ax.plot(c, [b[name] for b in full], color=col, lw=0.8, ls="--", label=name[1:3])
    ax.axvline(entrance_mm, color="C3", ls="--", lw=1)
    ax.axvspan(*FREE_BAND_MM, color="0.9", zorder=0)
    ax.set_xlabel("tip-to-seat distance along axis [mm]")
    ax.set_ylabel("wrist force change [N]")
    ax.set_xlim(0, MAX_DIST_MM)
    ax.legend(fontsize=6, frameon=False, loc="upper right")
    OUT_FIG.mkdir(exist_ok=True)
    fig.savefig(OUT_FIG / "e1_demo_force.pdf")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--dataset", type=Path, required=True)
    ap.add_argument("--episodes", type=int, default=300, help="random sample size; 0 = all")
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--no-plot", action="store_true")
    args = ap.parse_args()

    sl = state_slices(args.dataset / "meta" / "info.json")
    episodes = load_episodes(args.dataset, args.episodes, args.seed)

    rows, frames, skipped = [], [], 0
    for e, ep in episodes.items():
        res = analyse(e, ep, sl)
        if res is None:
            skipped += 1
            continue
        rows.append(res[0])
        frames.append(res[1])
    frames = np.concatenate(frames)
    bins = binned(frames)

    OUT_DATA.mkdir(parents=True, exist_ok=True)
    write_csv(OUT_DATA / "episodes.csv", rows)
    write_csv(OUT_DATA / "binned.csv", bins)
    keys = [k for k in rows[0] if k != "episode"]
    summary = {"episodes": len(rows), "skipped": skipped, **{k: describe([r[k] for r in rows]) for k in keys}}
    (OUT_DATA / "summary.json").write_text(json.dumps(summary, indent=2))

    for k in keys:
        d = summary[k]
        if d:
            print(f"{k:22} median {d['median']:8.3f}  IQR [{d['q1']:.3f}, {d['q3']:.3f}]  p5-p95 [{d['p5']:.3f}, {d['p95']:.3f}]")
    print(f"episodes {len(rows)} (skipped {skipped})")
    if not args.no_plot:
        m2 = json.loads((ROOT / "data" / "m2" / "summary.json").read_text())
        plot(bins, m2["d_above_entrance_mm"]["median"] - 50.0)


if __name__ == "__main__":
    main()
