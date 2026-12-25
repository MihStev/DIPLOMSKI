# English versions of the thesis figure scripts

These are English-labeled copies of the plotting scripts from
`etf_robotics_aic/scripts/thesis/` (originals: `teza_figure.py`,
`teza_compute.py`, `teza_montaza.py`, `analiza_eval_compare.py`,
`multiseed_agg.py`). Logic, data sources, and file layout are unchanged;
only axis labels, legends, titles, and console/report output were translated
to English. Output filenames get an `_en` suffix so they don't overwrite the
original Serbian-labeled figures used by `main.tex`.

| Script | Writes |
|---|---|
| `analiza_eval_compare_en.py` | `images/rez_serija_a_en.pdf`, `analiza_eval/statistika_en.txt` |
| `teza_figure_en.py` | `images/rez_ecdf_dmin_en.pdf`, `images/rez_len_vs_dmin_en.pdf` |
| `teza_compute_en.py` | `images/rez_compute_en.pdf` |
| `teza_montaza_en.py` | `images/rez_montaza_otkaza_en.pdf` |
| `multiseed_agg.py` | console output only (already English, copied unchanged) |

## Current state of the figures

The five `images/rez_*_en.pdf` files used by `main_en.tex` are final. They were
**not** produced by these scripts. The raw data the scripts need is no longer
available, so each figure was derived from its Serbian original
(`images/rez_*.pdf`) by editing the vector PDF in place:

- Serbian labels were removed and replaced with English text at the same
  positions (titles, axis labels, legend entries, montage headers and row
  labels).
- All remaining text, including tick numbers, was redrawn in Times New Roman so
  the figures match the body font of the thesis. Tick labels were re-centered
  (x axis) or right-aligned (y axis) to their tick marks, since Times New Roman
  glyphs are narrower than the original DejaVu Sans.
- Plot geometry, curves, markers, and the montage photos are untouched, so the
  data content is identical to the Serbian figures.

The code that produced them is in `patch_figures/`:

| Script | Writes |
|---|---|
| `patch_serija_a.py` | `images/rez_serija_a_en.pdf` |
| `patch_ecdf.py` | `images/rez_ecdf_dmin_en.pdf` |
| `patch_len_vs_dmin.py` | `images/rez_len_vs_dmin_en.pdf` |
| `patch_compute.py` | `images/rez_compute_en.pdf` |
| `patch_montaza.py` | `images/rez_montaza_otkaza_en.pdf` |

`patchlib.py` holds the shared helpers (white-out, text runs with subscripts,
automatic Times New Roman conversion of the remaining text). Each script reads
the Serbian original from `images/` and writes the `_en` file next to it. They
need `pymupdf` (`pip install pymupdf`) and the Times New Roman font files
(`C:\Windows\Fonts` by default, override with the `TNR_FONT_DIR` environment
variable). Run from anywhere, for example:

```bash
python scripts_en/patch_figures/patch_ecdf.py
```

The coordinates in the scripts are measured for the exact Serbian PDFs in
`images/`, so they only apply to those files.

The `*_en.py` scripts in this folder are kept so the figures can be
regenerated from scratch if the raw data is ever recovered. If you do that,
note that matplotlib's default font is DejaVu Sans; to keep the current
Times New Roman look, set `plt.rcParams["font.family"] = "Times New Roman"`
(and `"mathtext.fontset": "stix"`) before plotting.

## Regenerating from raw data

All four figure-producing scripts read raw per-episode data that only exists
on the machine/container where the experiments ran:

- `analiza_eval_compare_en.py` and `teza_figure_en.py` need
  `outputs/eval/<run>/metrics.csv` (per-episode `closest_mm`,
  `axis_offset_mm`, `length`, `outcome`).
- `teza_compute_en.py` needs the local `wandb` run datastores
  (`outputs/<run>/wandb/latest-run/*.wandb`).
- `teza_montaza_en.py` needs the recorded third-person `.mp4` overview videos
  per episode, plus `ffmpeg`/`ffprobe`.

None of that raw data is in this repo (it is gitignored and lives in
`etf_robotics_aic/outputs/`). Only the aggregated `analiza_eval/statistika.txt`
is here, and it lacks the per-episode values needed to rebuild the ECDF,
scatter, and GPU-utilization plots.

If the data is recovered:

1. Copy the four `*_en.py` scripts (plus `multiseed_agg.py` for the console
   summary) into `etf_robotics_aic/scripts/thesis/`.
2. Run them the same way as the originals, e.g.:
   ```bash
   docker exec -w /workspace/isaaclab isaac-lab-base ./isaaclab.sh -p \
     etf_robotics_aic/scripts/thesis/analiza_eval_compare_en.py
   ```
3. Copy the resulting `*_en.pdf` files into `DIPLOMSKI/images/`, overwriting
   the current ones.
4. Recompile `main_en.tex`; it already points at the `_en` filenames.

## Notes on the scripts

- `teza_compute.py` imports `wandb`'s private API
  (`wandb.sdk.internal.datastore`, `wandb_internal_pb2`) to parse the local
  run datastore directly. That surface is undocumented and can break on a
  `wandb` version bump, so pin the `wandb` version if you re-run it much later.
- All five scripts locate the repo root via a fixed `parent.parent.parent`
  hop from `__file__`, so they only work from that exact directory depth.
