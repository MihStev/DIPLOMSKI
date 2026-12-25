# English versions of the thesis figure scripts

These are English-labeled copies of the plotting scripts from
`etf_robotics_aic/scripts/thesis/` (originals: `teza_figure.py`,
`teza_compute.py`, `teza_montaza.py`, `analiza_eval_compare.py`,
`multiseed_agg.py`). Logic, data sources, and file layout are unchanged —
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

## Why these haven't been run yet

All four figure-producing scripts read raw per-episode data that only exists
on the machine/container where the experiments ran:

- `analiza_eval_compare_en.py` and `teza_figure_en.py` need
  `outputs/eval/<run>/metrics.csv` (per-episode `closest_mm`,
  `axis_offset_mm`, `length`, `outcome`).
- `teza_compute_en.py` needs the local `wandb` run datastores
  (`outputs/<run>/wandb/latest-run/*.wandb`).
- `teza_montaza_en.py` needs the recorded third-person `.mp4` overview videos
  per episode, plus `ffmpeg`/`ffprobe`.

None of that raw data is in this repo (by design — see the original
`README.md`, it's gitignored and lives in `etf_robotics_aic/outputs/`). Only
the aggregated `analiza_eval/statistika.txt` made it into `DIPLOMSKI/`, and
it doesn't have enough resolution (no per-episode values, no off-axis
quartiles) to reconstruct the ECDF, scatter, and GPU-utilization plots
faithfully — so those weren't approximated from it.

## To finish the job

1. Copy this folder's four `*_en.py` scripts (plus `multiseed_agg.py` if you
   want the console summary too) into `etf_robotics_aic/scripts/thesis/` on
   the machine/container that still has `outputs/`.
2. Run them the same way as the originals, e.g.:
   ```bash
   docker exec -w /workspace/isaaclab isaac-lab-base ./isaaclab.sh -p \
     etf_robotics_aic/scripts/thesis/analiza_eval_compare_en.py
   ```
3. Copy the five resulting `*_en.pdf` files into `DIPLOMSKI/images/`,
   overwriting the placeholder copies currently there (identical to the
   Serbian originals, just renamed, so `main_en.tex` keeps compiling in the
   meantime).
4. Recompile `main_en.tex` — no further edits needed, it already points at
   the `_en` filenames.

## A few notes on the scripts themselves

Nothing wrong with them as one-off thesis-figure generators — no changes
beyond the translation were needed. Two things worth knowing if you revisit
them later:

- `teza_compute.py` imports `wandb`'s private/internal API
  (`wandb.sdk.internal.datastore`, `wandb_internal_pb2`) to parse the local
  run datastore directly. That's undocumented surface and can break on a
  `wandb` version bump — fine for a one-time report, but pin the `wandb`
  version if you ever need to re-run it much later.
- All five scripts locate the repo root via a fixed `parent.parent.parent`
  hop from `__file__`, so they only work from that exact directory depth.
  Not an issue as long as they stay where the originals live.
