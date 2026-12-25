import os
from pathlib import Path

import fitz

IMAGES = Path(__file__).resolve().parents[2] / "images"
WIN_FONTS = os.environ.get("TNR_FONT_DIR", r"C:\Windows\Fonts")
TNR = WIN_FONTS + r"\times.ttf"
TNR_I = WIN_FONTS + r"\timesi.ttf"
TNR_B = WIN_FONTS + r"\timesbd.ttf"
TNR_BI = WIN_FONTS + r"\timesbi.ttf"

_font_cache = {}
def _font(fontfile):
    if fontfile not in _font_cache:
        _font_cache[fontfile] = fitz.Font(fontfile=fontfile)
    return _font_cache[fontfile]

def measure(runs):
    total = 0.0
    for r in runs:
        total += _font(r["font"]).text_length(r["text"], fontsize=r["size"])
    return total

def white_out(page, rect):
    page.draw_rect(fitz.Rect(rect), color=None, fill=(1, 1, 1), width=0)

def _ins_font(page, fontfile):
    name = "F-" + fontfile.split("\\")[-1]
    page.insert_font(fontfile=fontfile, fontname=name)
    return name

def draw_runs(page, x0, y0, runs, rotate=0, align="left"):
    total = measure(runs)
    if align == "center":
        if rotate == 0:
            x0 = x0 - total / 2.0
        else:
            y0 = y0 + total / 2.0
    elif align == "right":
        if rotate == 0:
            x0 = x0 - total
    cx = 0.0
    for r in runs:
        f = _font(r["font"])
        w = f.text_length(r["text"], fontsize=r["size"])
        shift = r.get("shift", 0.0)
        if rotate == 0:
            px, py = x0 + cx, y0 + shift
        else:
            px, py = x0 + shift, y0 - cx
        name = _ins_font(page, r["font"])
        page.insert_text((px, py), r["text"], fontsize=r["size"],
                          fontfile=r["font"], fontname=name, color=(0, 0, 0), rotate=rotate)
        cx += w
    return total


def convert_remaining_text(page, skip_regions, axes_rects, italic_map=None):
    """
    Auto-convert every remaining (non-Cyrillic-tainted) text span to Times New
    Roman, using PyMuPDF's own baseline ('origin') for each span so no manual
    calibration is needed. Numeric tick labels get re-centered/right-aligned
    around their ORIGINAL bbox center/right-edge (Times New Roman glyphs are
    narrower than DejaVu Sans, so reusing the old left-origin would drift the
    label off its tick mark). Everything else (legend words, etc.) keeps its
    original left origin.

    skip_regions: list of (x0,y0,x1,y1) already handled by custom draw_runs
                  calls (titles/xlabels/ylabels/legend edits) -- spans whose
                  bbox center falls inside one of these are left alone.
    axes_rects:   list of (x0,y0,x1,y1) plot-area rects, used to classify a
                  numeric span as an x-tick (near the bottom edge) or a
                  y-tick (near the left edge) of *some* axes rect.
    """
    d = page.get_text("dict")
    spans = []
    for block in d["blocks"]:
        if "lines" not in block:
            continue
        for line in block["lines"]:
            direction = line.get("dir", (1, 0))
            rotate = 0 if abs(direction[0]) >= abs(direction[1]) else 90
            for span in line["spans"]:
                text = span["text"]
                if not text.strip():
                    continue
                bbox = span["bbox"]
                cx, cy = (bbox[0] + bbox[2]) / 2.0, (bbox[1] + bbox[3]) / 2.0
                if any(rx0 <= cx <= rx1 and ry0 <= cy <= ry1 for (rx0, ry0, rx1, ry1) in skip_regions):
                    continue
                spans.append(dict(text=text, origin=span["origin"], size=span["size"],
                                   font=span["font"], bbox=bbox, rotate=rotate, cx=cx, cy=cy))

    def is_numeric(t):
        t = t.strip()
        return t.replace(".", "", 1).replace("-", "", 1).isdigit()

    for s in spans:
        s["align"] = "left"
        if s["rotate"] == 0 and is_numeric(s["text"]):
            for (ax0, ay0, ax1, ay1) in axes_rects:
                if ax0 - 5 <= s["cx"] <= ax1 + 5 and ay1 - 2 <= s["cy"] <= ay1 + 30:
                    s["align"] = "center"
                    break
                if ay0 - 5 <= s["cy"] <= ay1 + 5 and ax0 - 30 <= s["cx"] <= ax0 + 2:
                    s["align"] = "right"
                    break

    for s in spans:
        white_out(page, (s["bbox"][0] - 1.2, s["bbox"][1] - 1.2, s["bbox"][2] + 1.2, s["bbox"][3] + 1.2))

    for s in spans:
        italic = "Oblique" in s["font"] or "Italic" in s["font"]
        fontfile = TNR_I if italic else TNR
        name = _ins_font(page, fontfile)
        ox, oy = s["origin"]
        if s["align"] == "center":
            new_w = _font(fontfile).text_length(s["text"], fontsize=s["size"])
            ox = (s["bbox"][0] + s["bbox"][2]) / 2.0 - new_w / 2.0
        elif s["align"] == "right":
            new_w = _font(fontfile).text_length(s["text"], fontsize=s["size"])
            ox = s["bbox"][2] - new_w
        page.insert_text((ox, oy), s["text"], fontsize=s["size"], fontfile=fontfile,
                          fontname=name, color=(0, 0, 0), rotate=s["rotate"])
