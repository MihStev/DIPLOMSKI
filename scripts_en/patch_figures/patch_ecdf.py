import fitz
from patchlib import IMAGES, TNR, TNR_I, draw_runs, white_out, convert_remaining_text

src = IMAGES / "rez_ecdf_dmin.pdf"
dst = IMAGES / "rez_ecdf_dmin_en.pdf"
doc = fitz.open(str(src))
page = doc[0]
AXES_RECTS = [(57.2, 16.6, 430.1, 253.5)]
skip_regions = []

# xlabel
r = (57, 265, 431, 295)
white_out(page, r); skip_regions.append(r)
xlabel_runs = [
    {"text": "Minimum tip-to-socket distance ", "size": 11.0, "font": TNR},
    {"text": "d", "size": 11.0, "font": TNR_I},
    {"text": "min", "size": 7.7, "font": TNR, "shift": 4.2},
    {"text": " [mm]", "size": 11.0, "font": TNR},
]
draw_runs(page, 243.65, 290.0, xlabel_runs, rotate=0, align="center")

# ylabel (rotated)
r = (0, 10, 27, 258)
white_out(page, r); skip_regions.append(r)
ylabel_runs = [
    {"text": "Fraction of episodes ", "size": 11.0, "font": TNR},
    {"text": "\u2264 ", "size": 11.0, "font": TNR},
    {"text": "x", "size": 11.0, "font": TNR_I},
]
draw_runs(page, 10.0, 135.05, ylabel_runs, rotate=90, align="center")

# legend third entry
r = (309, 228, 445, 249)
white_out(page, r); skip_regions.append(r)
page.insert_font(fontfile=TNR, fontname="F-legend2")
page.insert_text((311.0, 246.6), "success (\u2264 3 mm)", fontsize=11.0,
                  fontfile=TNR, fontname="F-legend2", color=(0, 0, 0))

convert_remaining_text(page, skip_regions, AXES_RECTS)

doc.save(str(dst))
print("wrote", dst)
