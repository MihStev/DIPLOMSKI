"""Build the central results table of the RAAD paper from the per-episode eval CSVs.

Input : data/eval_repo/eval/**/metrics.csv  (downloaded from HF Mihajlo04/aic-port-insertion-eval)
Output: tables/results.tex, tables/results_full.tex, tables/results.csv
Run   : python scripts/make_tables.py   (from the raad2027-paper folder)
"""

import csv
import glob
import math
import statistics
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
EVAL = ROOT / "data" / "eval_repo" / "eval"
TABLES = ROOT / "tables"

RUNS = [
    ("ACT", 1000, ["ACT_1000"]),
    ("ACT", 10000, ["ACT_10000"]),
    ("ACT", 30290, ["ACT_full", "multiseed/ms_act_s1", "multiseed/ms_act_s2"]),
    ("DP", 1000, ["DP_1000ep"]),
    ("DP", 10000, ["DP_10000"]),
    ("DP", 30290, ["DP_full", "multiseed/ms_dp_s1", "multiseed/ms_dp_s2"]),
]


def wilson(k: int, n: int, z: float = 1.959964) -> tuple[float, float]:
    p = k / n
    d = 1 + z * z / n
    c = p + z * z / (2 * n)
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return max(0.0, (c - h) / d), min(1.0, (c + h) / d)


def load(folder: str) -> list[dict]:
    files = sorted(glob.glob(str(EVAL / folder / "**" / "metrics.csv"), recursive=True))
    if len(files) != 1:
        raise RuntimeError(f"{folder}: expected one metrics.csv, found {len(files)}")
    with open(files[0], newline="") as f:
        return list(csv.DictReader(f))


def quartiles(xs: list[float]) -> tuple[float, float, float]:
    q = statistics.quantiles(xs, n=4, method="inclusive")
    return q[0], q[1], q[2]


def summarize(rows: list[dict]) -> dict:
    n = len(rows)
    k = sum(r["outcome"] == "success" for r in rows)
    dmin = [float(r["closest_mm"]) for r in rows if r["closest_mm"]]
    off = [float(r["axis_offset_mm"]) for r in rows if r["axis_offset_mm"]]
    lo, hi = wilson(k, n)
    q1, med, q3 = quartiles(dmin)
    return {
        "n": n,
        "k": k,
        "sr": k / n,
        "ci_lo": lo,
        "ci_hi": hi,
        "dmin_q1": q1,
        "dmin_med": med,
        "dmin_q3": q3,
        "off_med": statistics.median(off),
        "stationary": sum(r["outcome"] == "failed_stationary" for r in rows) / n,
        "timeout": sum(r["outcome"] == "time_out" for r in rows) / n,
        "missing_metrics": n - len(dmin),
    }


def pct(x: float) -> str:
    return f"{100 * x:.1f}"


def main() -> None:
    TABLES.mkdir(exist_ok=True)
    results, per_seed = [], []
    for arch, n_demo, folders in RUNS:
        seeds = [load(f) for f in folders]
        pooled = [r for s in seeds for r in s]
        results.append((arch, n_demo, summarize(pooled)))
        if len(seeds) > 1:
            for i, s in enumerate(seeds):
                per_seed.append((arch, i, summarize(s)))

    with open(TABLES / "results.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["arch", "n_demo", *results[0][2].keys()])
        for arch, n_demo, s in results:
            w.writerow([arch, n_demo, *s.values()])

    lines = [
        r"\begin{tabular}{l r r r c c r}",
        r"\toprule",
        r"Policy & $N_\mathrm{demo}$ & Episodes & Success & 95\,\% CI [\%] & "
        r"$d_{\min}$ median (IQR) [mm] & Off-axis med. [mm] \\",
        r"\midrule",
    ]
    for arch, n_demo, s in results:
        lines.append(
            f"{arch} & {n_demo:,} & {s['n']} & {s['k']}/{s['n']} & "
            f"{pct(s['ci_lo'])}--{pct(s['ci_hi'])} & "
            f"{s['dmin_med']:.1f} ({s['dmin_q1']:.1f}--{s['dmin_q3']:.1f}) & "
            f"{s['off_med']:.1f} \\\\".replace(",", "\\,")
        )
    lines += [r"\bottomrule", r"\end{tabular}"]
    (TABLES / "results.tex").write_text("\n".join(lines) + "\n", encoding="utf-8")

    seed_lines = [
        r"\begin{tabular}{l c r c c}",
        r"\toprule",
        r"Policy & Eval seed & Success & $d_{\min}$ median [mm] & Stationary [\%] \\",
        r"\midrule",
    ]
    for arch, seed, s in per_seed:
        seed_lines.append(
            f"{arch} & {seed} & {s['k']}/{s['n']} & {s['dmin_med']:.1f} & {pct(s['stationary'])} \\\\"
        )
    seed_lines += [r"\bottomrule", r"\end{tabular}"]
    (TABLES / "results_full.tex").write_text("\n".join(seed_lines) + "\n", encoding="utf-8")

    for arch, n_demo, s in results:
        print(
            f"{arch:3} {n_demo:>6}  {s['k']}/{s['n']:<3}  CI {pct(s['ci_lo'])}-{pct(s['ci_hi'])}%  "
            f"dmin {s['dmin_med']:.1f} [{s['dmin_q1']:.1f}, {s['dmin_q3']:.1f}]  off {s['off_med']:.1f}  "
            f"stat {pct(s['stationary'])}%  tout {pct(s['timeout'])}%  missing {s['missing_metrics']}"
        )
    for arch, seed, s in per_seed:
        print(f"  {arch} seed {seed}: {s['k']}/{s['n']}  dmin {s['dmin_med']:.1f}")


if __name__ == "__main__":
    main()
