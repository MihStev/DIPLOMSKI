import fitz
from patchlib import IMAGES, TNR, TNR_I, draw_runs, white_out, convert_remaining_text

src = IMAGES / "rez_serija_a.pdf"
dst = IMAGES / "rez_serija_a_en.pdf"
doc = fitz.open(str(src))
page = doc[0]

AX = [dict(cx=170.65, cy=123.25, left=50.2), dict(cx=466.0, cy=123.25, left=345.6)]
AXES_RECTS = [(50.2, 27.6, 291.1, 218.9), (345.6, 27.6, 586.4, 218.9)]
YLBL_DX = 39.2

titles = ["(a) Approach to the socket", "(b) Alignment with the axis"]
ylbl_b_texts = [None, "Median lateral offset [mm]"]

skip_regions = []

for i, ax in enumerate(AX):
    cx, cy, left = ax["cx"], ax["cy"], ax["left"]

    white_out(page, (cx - 135, 0, cx + 135, 27))
    skip_regions.append((cx - 135, 0, cx + 135, 27))
    draw_runs(page, cx, 19, [{"text": titles[i], "size": 12.6, "font": TNR}],
              rotate=0, align="center")

    white_out(page, (cx - 135, 240, cx + 135, 260))
    skip_regions.append((cx - 135, 240, cx + 135, 260))
    xlabel_runs = [
        {"text": "Number of demonstrations ", "size": 10.5, "font": TNR},
        {"text": "N", "size": 10.5, "font": TNR_I},
        {"text": "demo", "size": 7.35, "font": TNR, "shift": 4.0},
    ]
    draw_runs(page, cx, 252.5, xlabel_runs, rotate=0, align="center")

    ylx = left - YLBL_DX
    white_out(page, (ylx - 12, 15, ylx + 17, 228))
    skip_regions.append((ylx - 12, 15, ylx + 17, 228))
    if i == 0:
        ylabel_runs = [
            {"text": "Median ", "size": 10.5, "font": TNR},
            {"text": "d", "size": 10.5, "font": TNR_I},
            {"text": "min", "size": 7.35, "font": TNR, "shift": 4.0},
            {"text": " tip-to-socket [mm]", "size": 10.5, "font": TNR},
        ]
    else:
        ylabel_runs = [{"text": ylbl_b_texts[i], "size": 10.5, "font": TNR}]
    draw_runs(page, ylx, cy, ylabel_runs, rotate=90, align="center")

convert_remaining_text(page, skip_regions, AXES_RECTS)

doc.save(str(dst))
print("wrote", dst)
