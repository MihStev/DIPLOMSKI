"""M2: where do the oracle demonstrations slow down, relative to the seat?

Reads only the tabular part of the LeRobot dataset (no videos): observation.state,
action and annotation.phase. The policy state carries no port pose, so the seat is
recovered from each successful episode's last frames (success = tip held within
3 mm / 4 deg of the seat for 0.5 s, i.e. the final 15 frames are at the seat).

Input : a LeRobot dataset root (or a copy holding meta/info.json and data/**.parquet)
Output: data/m2/episodes.csv, data/m2/binned.csv, data/m2/summary.json,
        figures/m2_demo_profile.pdf
Run   : python scripts/m2_demo_phase_analysis.py --dataset <root> [--episodes 300]
"""

from __future__ import annotations

import argparse
import csv
import glob
import json
from dataclasses import asdict, dataclass
from pathlib import Path

import numpy as np
import pyarrow.parquet as pq

ROOT = Path(__file__).resolve().parent.parent
OUT_DATA = ROOT / "data" / "m2"
OUT_FIG = ROOT / "figures"

FPS = 30.0
POS_SCALE_M = 0.015
SEAT_FRAMES = 5
STATIONARY_WINDOW_S = 3.0
STATIONARY_DIST_M = 0.001
BIN_MM = 2.0
MAX_DIST_MM = 160.0

STATE_TERMS = [
    ("joint_pos", 6), ("joint_vel", 6), ("joint_torque", 6),
    ("tcp_pos_b", 3), ("tcp_quat_b", 4), ("eef_pos_b", 3), ("eef_quat_b", 4),
    ("tcp_lin_vel_b", 3), ("tcp_ang_vel_b", 3), ("eef_lin_vel_b", 3), ("eef_ang_vel_b", 3),
    ("wrist_wrench", 6), ("actions", 6),
]
PHASES = ("APPROACH", "ALIGN", "INSERT")
COLUMNS = ["episode_index", "frame_index", "observation.state", "action", "annotation.phase"]


def state_slices(info_path: Path) -> dict[str, slice]:
    names = [n for n, _ in STATE_TERMS]
    if info_path.exists():
        recorded = json.loads(info_path.read_text())["features"]["observation.state"]["names"]
        if list(recorded) != names:
            raise ValueError(f"state layout differs from the expected one: {recorded}")
    out, i = {}, 0
    for name, dim in STATE_TERMS:
        out[name] = slice(i, i + dim)
        i += dim
    assert i == 56
    return out


def list_column(table, name: str) -> np.ndarray:
    col = table.column(name).combine_chunks()
    flat = col.flatten().to_numpy()
    return flat.reshape(len(col), -1)


def load_episodes(root: Path, n_episodes: int, seed: int) -> dict[int, dict[str, np.ndarray]]:
    files = sorted(glob.glob(str(root / "data" / "**" / "*.parquet"), recursive=True))
    if not files:
        raise FileNotFoundError(f"no parquet files under {root / 'data'}")
    per_file = [pq.read_table(f, columns=["episode_index"]).column(0).to_numpy() for f in files]
    boundary = {int(e) for ep in per_file for e in (ep.min(), ep.max())}
    chosen = np.setdiff1d(np.unique(np.concatenate(per_file)), list(boundary))
    if n_episodes and len(chosen) > n_episodes:
        chosen = np.sort(np.random.default_rng(seed).choice(chosen, n_episodes, replace=False))

    rows: dict[int, list] = {e: [] for e in chosen.tolist()}
    for f, ep_file in zip(files, per_file):
        wanted = np.intersect1d(np.unique(ep_file), chosen)
        if not len(wanted):
            continue
        t = pq.read_table(f, columns=COLUMNS, filters=[("episode_index", "in", wanted.tolist())])
        ep = t.column("episode_index").to_numpy()
        frame = t.column("frame_index").to_numpy()
        state = list_column(t, "observation.state")
        action = list_column(t, "action")
        phase = list_column(t, "annotation.phase")
        for e in wanted:
            m = ep == e
            rows[int(e)].append((frame[m], state[m], action[m], phase[m]))

    episodes = {}
    for e, parts in rows.items():
        frame = np.concatenate([p[0] for p in parts])
        order = np.argsort(frame)
        if not np.array_equal(frame[order], np.arange(len(frame))):
            continue
        episodes[e] = {
            "state": np.concatenate([p[1] for p in parts])[order].astype(np.float64),
            "action": np.concatenate([p[2] for p in parts])[order].astype(np.float64),
            "phase": np.concatenate([p[3] for p in parts])[order].argmax(axis=1),
        }
    return episodes


@dataclass
class EpisodeStats:
    episode: int
    length: int
    t_align_s: float
    t_insert_s: float
    insert_len_mm: float
    d_approach_pt_mm: float
    off_approach_pt_mm: float
    d_above_entrance_mm: float
    off_above_entrance_mm: float
    dwell_align_end_s: float
    dwell_insert_start_s: float
    longest_stationary_s: float
    stationary_dist_mm: float


def geometry(p: np.ndarray, p_seat: np.ndarray, axis: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    rel = p_seat - p
    axial = rel @ axis
    off = np.linalg.norm(rel - axial[:, None] * axis, axis=1)
    return np.linalg.norm(rel, axis=1), off


def stationary_mask(p: np.ndarray) -> np.ndarray:
    """Frames t from which the tip moves < 1 mm over the next 3 s (the eval's stall test)."""
    w = int(round(STATIONARY_WINDOW_S * FPS))
    mask = np.zeros(len(p), dtype=bool)
    if len(p) <= w:
        return mask
    disp = np.linalg.norm(p[w:] - p[:-w], axis=1)
    mask[: len(disp)] = disp < STATIONARY_DIST_M
    return mask


def longest_run(mask: np.ndarray) -> tuple[int, int]:
    best_len, best_start, run, start = 0, -1, 0, 0
    for i, v in enumerate(mask):
        if v:
            if run == 0:
                start = i
            run += 1
            if run > best_len:
                best_len, best_start = run, start
        else:
            run = 0
    return best_len, best_start


def dwell(speed_mm_s: np.ndarray, centre: int, direction: int, thresh: float) -> float:
    """Seconds of contiguous sub-threshold speed walking away from ``centre``."""
    n, i = 0, centre
    while 0 <= i < len(speed_mm_s) and speed_mm_s[i] < thresh:
        n += 1
        i += direction
    return n / FPS


def analyse(e: int, ep: dict[str, np.ndarray], sl: dict[str, slice], dwell_thresh: float):
    s, phase = ep["state"], ep["phase"]
    p = s[:, sl["eef_pos_b"]]
    speed = np.linalg.norm(s[:, sl["eef_lin_vel_b"]], axis=1) * 1e3
    a_mm = np.linalg.norm(ep["action"][:, :3], axis=1) * POS_SCALE_M * 1e3

    i_align = np.flatnonzero(phase == 1)
    i_insert = np.flatnonzero(phase == 2)
    if not len(i_align) or not len(i_insert):
        return None
    ia, ii = int(i_align[0]), int(i_insert[0])

    p_seat = p[-SEAT_FRAMES:].mean(axis=0)
    seg = p_seat - p[ii]
    insert_len = float(np.linalg.norm(seg))
    axis = seg / max(insert_len, 1e-9)
    d, off = geometry(p, p_seat, axis)

    stat = stationary_mask(p)
    run_len, run_start = longest_run(stat)
    stat_dist = float(d[run_start] * 1e3) if run_start >= 0 else float("nan")

    stats = EpisodeStats(
        episode=e,
        length=len(p),
        t_align_s=ia / FPS,
        t_insert_s=ii / FPS,
        insert_len_mm=insert_len * 1e3,
        d_approach_pt_mm=float(d[ia] * 1e3),
        off_approach_pt_mm=float(off[ia] * 1e3),
        d_above_entrance_mm=float(d[ii] * 1e3),
        off_above_entrance_mm=float(off[ii] * 1e3),
        dwell_align_end_s=dwell(speed, ii - 1, -1, dwell_thresh),
        dwell_insert_start_s=dwell(speed, ii, +1, dwell_thresh),
        longest_stationary_s=run_len / FPS,
        stationary_dist_mm=stat_dist,
    )
    frames = np.column_stack([d * 1e3, off * 1e3, speed, a_mm, phase, stat])
    return stats, frames, (speed, ii)


def binned(frames: np.ndarray) -> list[dict]:
    edges = np.arange(0.0, MAX_DIST_MM + BIN_MM, BIN_MM)
    d, speed, a_mm, phase, stat = frames[:, 0], frames[:, 2], frames[:, 3], frames[:, 4], frames[:, 5]
    total = len(frames)
    out = []
    for lo, hi in zip(edges[:-1], edges[1:]):
        m = (d >= lo) & (d < hi)
        n = int(m.sum())
        row = {"d_lo_mm": lo, "d_hi_mm": hi, "frames": n, "time_share": n / total}
        if n:
            q = np.percentile(a_mm[m], [25, 50, 75])
            row.update(
                a_q1_mm=q[0], a_med_mm=q[1], a_q3_mm=q[2],
                speed_med_mm_s=float(np.median(speed[m])),
                stationary_share=float(stat[m].mean()),
                **{f"share_{name.lower()}": float((phase[m] == k).mean()) for k, name in enumerate(PHASES)},
            )
        out.append(row)
    return out


def write_csv(path: Path, rows: list[dict]) -> None:
    keys = list(dict.fromkeys(k for r in rows for k in r))
    with open(path, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=keys)
        w.writeheader()
        w.writerows(rows)


def describe(values: list[float]) -> dict:
    v = np.asarray([x for x in values if np.isfinite(x)])
    if not len(v):
        return {}
    q = np.percentile(v, [5, 25, 50, 75, 95])
    return {"n": int(len(v)), "p5": q[0], "q1": q[1], "median": q[2], "q3": q[3], "p95": q[4]}


def plot(bins: list[dict], profiles: list[tuple[np.ndarray, int]], stats: list[EpisodeStats]) -> None:
    import matplotlib

    matplotlib.use("Agg")
    matplotlib.rcParams.update({"pdf.fonttype": 42, "ps.fonttype": 42, "font.size": 8})
    import matplotlib.pyplot as plt

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(7.0, 2.4), constrained_layout=True)

    full = [b for b in bins if b["frames"]]
    centre = np.array([(b["d_lo_mm"] + b["d_hi_mm"]) / 2 for b in full])
    ax1.bar(centre, [100 * b["time_share"] for b in full], width=BIN_MM, color="0.8", label="time share")
    ax1.set_xlabel("tip-to-seat distance [mm]")
    ax1.set_ylabel("share of demo frames [%]")
    tw = ax1.twinx()
    tw.plot(centre, [b["a_med_mm"] for b in full], color="C0", lw=1.2, label="median |a| (trans.)")
    tw.fill_between(centre, [b["a_q1_mm"] for b in full], [b["a_q3_mm"] for b in full], color="C0", alpha=0.2)
    tw.set_ylabel("commanded step [mm]")
    wp = np.median([s.d_above_entrance_mm for s in stats])
    ax1.axvline(wp, color="C3", ls="--", lw=1)
    ax1.text(wp, ax1.get_ylim()[1] * 0.95, " above-entrance\n waypoint", color="C3", va="top", fontsize=7)
    ax1.set_xlim(0, MAX_DIST_MM)

    window = int(4 * FPS)
    t = np.arange(-window, window) / FPS
    aligned = []
    for speed, ii in profiles:
        seg = np.full(2 * window, np.nan)
        lo, hi = max(0, ii - window), min(len(speed), ii + window)
        seg[lo - (ii - window): hi - (ii - window)] = speed[lo:hi]
        aligned.append(seg)
    aligned = np.array(aligned)
    q = np.nanpercentile(aligned, [25, 50, 75], axis=0)
    ax2.plot(t, q[1], color="C0", lw=1.2)
    ax2.fill_between(t, q[0], q[2], color="C0", alpha=0.2)
    ax2.axhline(1e3 * STATIONARY_DIST_M / STATIONARY_WINDOW_S, color="C3", ls=":", lw=1)
    ax2.axvline(0, color="0.4", lw=0.8)
    ax2.set_yscale("log")
    ax2.set_xlabel("time from ALIGN$\\to$INSERT switch [s]")
    ax2.set_ylabel("tip speed [mm/s]")

    OUT_FIG.mkdir(exist_ok=True)
    fig.savefig(OUT_FIG / "m2_demo_profile.pdf")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--dataset", type=Path, required=True)
    ap.add_argument("--episodes", type=int, default=300, help="random sample size; 0 = all")
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--dwell-speed", type=float, default=1.0, help="mm/s threshold for dwell time")
    ap.add_argument("--no-plot", action="store_true")
    args = ap.parse_args()

    sl = state_slices(args.dataset / "meta" / "info.json")
    episodes = load_episodes(args.dataset, args.episodes, args.seed)

    stats, frames, profiles, skipped = [], [], [], 0
    for e, ep in episodes.items():
        res = analyse(e, ep, sl, args.dwell_speed)
        if res is None:
            skipped += 1
            continue
        stats.append(res[0])
        frames.append(res[1])
        profiles.append(res[2])
    if not stats:
        raise RuntimeError("no episode contained all three phases")
    frames = np.concatenate(frames)
    bins = binned(frames)

    OUT_DATA.mkdir(parents=True, exist_ok=True)
    write_csv(OUT_DATA / "episodes.csv", [asdict(s) for s in stats])
    write_csv(OUT_DATA / "binned.csv", bins)
    fields = [f for f in EpisodeStats.__dataclass_fields__ if f != "episode"]
    summary = {
        "dataset": str(args.dataset),
        "episodes": len(stats),
        "skipped": skipped,
        "frames": int(len(frames)),
        "stationary_frame_share": float(frames[:, 5].mean()),
        **{f: describe([getattr(s, f) for s in stats]) for f in fields},
    }
    (OUT_DATA / "summary.json").write_text(json.dumps(summary, indent=2))

    for f in ("insert_len_mm", "d_approach_pt_mm", "off_approach_pt_mm", "d_above_entrance_mm",
              "dwell_align_end_s", "dwell_insert_start_s", "longest_stationary_s", "stationary_dist_mm"):
        d = summary[f]
        if d:
            print(f"{f:24} median {d['median']:7.2f}  IQR [{d['q1']:.2f}, {d['q3']:.2f}]  p5-p95 [{d['p5']:.2f}, {d['p95']:.2f}]")
    print(f"episodes {len(stats)} (skipped {skipped}), frames {len(frames)}, "
          f"stationary-frame share {100 * summary['stationary_frame_share']:.1f}%")

    if not args.no_plot:
        plot(bins, profiles, stats)


if __name__ == "__main__":
    main()
