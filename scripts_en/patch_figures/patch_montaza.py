import fitz
from patchlib import IMAGES, TNR, TNR_I, draw_runs, white_out

src = IMAGES / "rez_montaza_otkaza.pdf"
dst = IMAGES / "rez_montaza_otkaza_en.pdf"
doc = fitz.open(str(src))
page = doc[0]

COLS = [dict(cx=157.15, hdr="ACT (full dataset)", ep="45", dmin="47.2"),
        dict(cx=428.6, hdr="DP (full dataset)", ep="13", dmin="47.1")]

for c in COLS:
    white_out(page, (c["cx"] - 125, 0, c["cx"] + 125, 39.5))
    draw_runs(page, c["cx"], 23.5, [{"text": c["hdr"], "size": 11.0, "font": TNR}],
              rotate=0, align="center")
    line2 = [
        {"text": "ep. %s, " % c["ep"], "size": 11.0, "font": TNR},
        {"text": "d", "size": 11.0, "font": TNR_I},
        {"text": "min", "size": 7.7, "font": TNR, "shift": 4.2},
        {"text": " = %s mm" % c["dmin"], "size": 11.0, "font": TNR},
    ]
    draw_runs(page, c["cx"], 36.5, line2, rotate=0, align="center")

ROWS = [dict(cy=131.15, y0=38, y1=224, text="start (~10%)"),
        dict(cy=323.95, y0=231, y1=416, text="middle (~50%)"),
        dict(cy=516.75, y0=424, y1=609, text="end (~95%)")]

for r in ROWS:
    white_out(page, (0, r["y0"], 33, r["y1"]))
    draw_runs(page, 13.1, r["cy"], [{"text": r["text"], "size": 11.0, "font": TNR}],
              rotate=90, align="center")

doc.save(str(dst))
print("wrote", dst)
