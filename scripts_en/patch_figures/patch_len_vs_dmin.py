import fitz
from patchlib import IMAGES, TNR, TNR_I, draw_runs, white_out, convert_remaining_text

src = IMAGES / "rez_len_vs_dmin.pdf"
dst = IMAGES / "rez_len_vs_dmin_en.pdf"
doc = fitz.open(str(src))
page = doc[0]
AXES_RECTS = [(58.8, 11.9, 448.9, 257.9)]
skip_regions = []

cx, cy = 253.85, 134.9

# xlabel
r = (58, 277, 449, 300)
white_out(page, r); skip_regions.append(r)
draw_runs(page, cx, 293.0, [{"text": "Episode length [steps]", "size": 11.0, "font": TNR}],
          rotate=0, align="center")

# ylabel (rotated)
r = (2, 10, 30, 260)
white_out(page, r); skip_regions.append(r)
ylabel_runs = [
    {"text": "Closest approach ", "size": 11.0, "font": TNR},
    {"text": "d", "size": 11.0, "font": TNR_I},
    {"text": "min", "size": 7.7, "font": TNR, "shift": 4.2},
    {"text": " [mm]", "size": 11.0, "font": TNR},
]
draw_runs(page, 9.8, cy, ylabel_runs, rotate=90, align="center")

convert_remaining_text(page, skip_regions, AXES_RECTS)

doc.save(str(dst))
print("wrote", dst)
