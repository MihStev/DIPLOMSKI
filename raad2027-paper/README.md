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

## Known issues

- `figures/rez_ecdf_dmin_en.pdf` embeds Type 3 fonts (matplotlib default). When figures are regenerated, set `matplotlib.rcParams["pdf.fonttype"] = 42` so the PDF passes Springer checks.
- The template class is the `llncs` shipped with MiKTeX. Compare its version with the one in Springer's current proceedings package before submission.
