import fitz
from patchlib import IMAGES, TNR, draw_runs, white_out, convert_remaining_text

src = IMAGES / "rez_compute.pdf"
dst = IMAGES / "rez_compute_en.pdf"
doc = fitz.open(str(src))
page = doc[0]
AXES_RECTS = [(54.5, 11.9, 481.7, 199.5)]
skip_regions = []

cx, cy = 268.1, 105.7

# xlabel
r = (54, 211, 482, 240)
white_out(page, r); skip_regions.append(r)
draw_runs(page, cx, 233.5, [{"text": "Training progress [%]", "size": 11.0, "font": TNR}],
          rotate=0, align="center")

# ylabel (rotated)
r = (0, 8, 26, 200)
white_out(page, r); skip_regions.append(r)
draw_runs(page, 6.6, cy, [{"text": "GPU utilization [%]", "size": 11.0, "font": TNR}],
          rotate=90, align="center")

# legend text
r = (217, 158, 345, 196)
white_out(page, r); skip_regions.append(r)
page.insert_font(fontfile=TNR, fontname="F-leg")
page.insert_text((219.7, 178.4), "DP (no augmentation)", fontsize=9.3,
                  fontfile=TNR, fontname="F-leg", color=(0, 0, 0))
page.insert_text((219.7, 193.0), "ACT (with augmentation)", fontsize=9.3,
                  fontfile=TNR, fontname="F-leg", color=(0, 0, 0))

convert_remaining_text(page, skip_regions, AXES_RECTS)

doc.save(str(dst))
print("wrote", dst)
