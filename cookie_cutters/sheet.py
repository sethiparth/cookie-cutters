"""True-scale (300 dpi) printable sheet of all cookies next to a credit card, a US quarter and a ruler."""
from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

from .core import polys

DPI = 300
PX = DPI / 25.4  # px per mm
COOKIE = (226, 178, 112)
IMPRINT = (150, 100, 50)
COLS = 4


def draw_geom(d, geom, ox, oy, h, fill):
    for p in polys(geom):
        xy = lambda c: [((x + ox) * PX, (h - y + oy) * PX) for x, y in c]
        d.polygon(xy(p.exterior.coords), fill=fill)
        for i in p.interiors:
            d.polygon(xy(i.coords), fill=COOKIE if fill == IMPRINT else (255, 255, 255))


def write_sheet(out_png: Path, items: list) -> None:
    """items: [(name, shapes_dict)]"""
    rows = (len(items) + COLS - 1) // COLS
    ext = [(b[2] - b[0], b[3] - b[1]) for b in (sh["cookie"].bounds for _, sh in items)]
    CELL_W = max(115.0, max(w for w, _ in ext) + 10)   # mm per grid cell, grows with --size
    CELL_H = max(122.0, max(h for _, h in ext) + 10)
    top = 55  # mm reserved for reference objects
    W, H = int(COLS * CELL_W * PX), int((rows * CELL_H + top) * PX)
    img = Image.new("RGB", (W, H), (255, 255, 255))
    d = ImageDraw.Draw(img)
    try:
        font = ImageFont.truetype("/System/Library/Fonts/Helvetica.ttc", 52)
    except OSError:
        font = ImageFont.load_default()

    # credit card 85.6 x 54 mm
    d.rounded_rectangle([10 * PX, 0.5 * PX, 95.6 * PX, 54.5 * PX], radius=3.5 * PX, fill=(60, 90, 160))
    d.text((14 * PX, 40 * PX), "credit card 85.6 mm", fill="white", font=font)
    # US quarter 24.26 mm
    r = 24.26 / 2 * PX
    cx, cy = 125 * PX, 27 * PX
    d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=(190, 190, 195), outline=(120, 120, 120), width=4)
    d.text((cx - r - 40, cy + r + 10), "US quarter 24 mm", fill=(40, 40, 40), font=font)
    # ruler 0-20 cm
    rx, ry = 160 * PX, 20 * PX
    d.rectangle([rx, ry - 12 * PX, rx + 200 * PX, ry + 8 * PX], fill=(250, 240, 200), outline=(90, 90, 90), width=3)
    for mm in range(0, 201):
        tick = 8 if mm % 10 == 0 else (5 if mm % 5 == 0 else 3)
        d.line([rx + mm * PX, ry - 12 * PX, rx + mm * PX, ry - 12 * PX + tick * PX], fill="black", width=3)
        if mm % 10 == 0:
            d.text((rx + mm * PX - 18, ry - 3 * PX), str(mm // 10), fill="black", font=font)
    d.text((rx, ry + 10 * PX), "ruler (cm)", fill=(40, 40, 40), font=font)

    for n, (name, sh) in enumerate(items):
        sil, ridge = sh["cookie"], sh["ridge"]
        minx, miny, maxx, maxy = sil.bounds
        col, row = n % COLS, n // COLS
        ox = col * CELL_W + (CELL_W - (maxx - minx)) / 2 - minx
        oy = top + row * CELL_H + (CELL_H - (maxy - miny)) / 2 - miny
        # y flip within the cell: use maxy+miny so shape stays upright
        h = maxy + miny
        draw_geom(d, sil, ox, oy, h, COOKIE)
        draw_geom(d, ridge, ox, oy, h, IMPRINT)
        d.text(((col * CELL_W + 4) * PX, (top + row * CELL_H + 2) * PX), name, fill=(40, 40, 40), font=font)

    img.save(out_png, dpi=(DPI, DPI))
