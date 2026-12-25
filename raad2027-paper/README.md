# RAAD 2027 paper

Springer LNCS (`llncs`, `splncs04`), max 8 pages. Plan and priorities: [../RAAD_2027_plan.md](../RAAD_2027_plan.md).

## Build

```
latexmk -pdf main.tex
```

Red `[TODO: ...]` notes are visible on purpose. Before submission, replace the `\todo` definition in `main.tex` with `\newcommand{\todo}[1]{}` and check that none are left.

## Layout

| Path | Content |
|---|---|
| `main.tex` | title, authors, section includes, bibliography |
| `sections/` | one file per section |
| `tables/results.tex` | generated, do not edit by hand |
| `figures/` | figure PDFs (currently copies of the English thesis figures) |
| `scripts/make_tables.py` | builds `tables/` from `data/eval_repo/eval/**/metrics.csv` |
| `data/eval_repo/` | per-episode eval logs from HF `Mihajlo04/aic-port-insertion-eval` (no videos) |
| `data/policies/` | `config.json` of every checkpoint from HF `Mihajlo04/aic-port-insertion-policies` |

Regenerate tables after any data change:

```
python scripts/make_tables.py
```

## M2 / M3 (demo phase analysis, waypoint vs. stop points)

Copy a sample of the tabular dataset (no videos, ~320 MB) from dunav into `data/m2_subset/` (git-ignored):

```
New-Item -ItemType Directory -Force data/m2_subset/meta, data/m2_subset/data/chunk-000
scp dunav:~/IsaacLab/etf_robotics_aic/datasets/port_insertion/001_20260612-132535/meta/info.json data/m2_subset/meta/
scp "dunav:~/IsaacLab/etf_robotics_aic/datasets/port_insertion/001_20260612-132535/data/chunk-000/file-{000,013,027}.parquet" data/m2_subset/data/chunk-000/
```

Then:

```
python scripts/m2_demo_phase_analysis.py --dataset data/m2_subset --episodes 300
python scripts/m3_waypoint_vs_stops.py
```

M2 writes `data/m2/` and `figures/m2_demo_profile.pdf`; M3 writes `data/m3/`, `tables/m3_waypoint.tex` and `figures/m3_stops_vs_waypoints.pdf`. Episodes at the edge of a copied parquet file are skipped, since they may continue in a file that was not copied.

## Known issues

- `figures/rez_ecdf_dmin_en.pdf` embeds Type 3 fonts (matplotlib default). When figures are regenerated, set `matplotlib.rcParams["pdf.fonttype"] = 42` so the PDF passes Springer checks.
- The template class is the `llncs` shipped with MiKTeX. Compare its version with the one in Springer's current proceedings package before submission.
