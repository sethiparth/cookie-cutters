"""Build real_size.html: every cookie at TRUE physical size on your screen.

Browsers cannot know a screen's physical pixel density, so the page has a one-time
calibration: hold a real credit card to the screen and drag the slider until the
on-screen card matches. The value is remembered (localStorage).
"""
from __future__ import annotations

import html
import subprocess
from pathlib import Path

from .core import polys


def guess_px_per_mm():
    """Built-in Retina MacBook (~254 ppi, 2x scaling) -> ~5.0 CSS px/mm, else CSS reference 3.78."""
    try:
        out = subprocess.run(["system_profiler", "SPDisplaysDataType"], capture_output=True, text=True, timeout=20).stdout
        if "Built-In" in out or "Built-in" in out or "Liquid Retina" in out:
            return 5.0
    except Exception:
        pass
    return 3.78


def path_d(geom):
    parts = []
    for p in polys(geom):
        for ring in [p.exterior, *p.interiors]:
            pts = [f"{x:.2f},{-y:.2f}" for x, y in ring.coords]
            parts.append("M" + " L".join(pts) + " Z")
    return " ".join(parts)


def cookie_svg(n: str, sh: dict) -> str:
    cookie, ridge = sh["cookie"], sh["ridge"]
    minx, miny, maxx, maxy = cookie.bounds
    w, h = maxx - minx, maxy - miny
    return (
        f'<figure><svg viewBox="{minx:.2f} {-maxy:.2f} {w:.2f} {h:.2f}" '
        f'style="width:calc(var(--s) * {w:.2f}px);height:calc(var(--s) * {h:.2f}px)">'
        f'<path d="{path_d(cookie)}" fill="#e2b270" fill-rule="evenodd"/>'
        f'<path d="{path_d(ridge)}" fill="#8f5f2c" fill-rule="evenodd"/></svg>'
        f"<figcaption>{html.escape(n)}: {w:.0f} x {h:.0f} mm</figcaption></figure>"
    )


HTML = """<!doctype html><meta charset="utf-8"><title>Cookies at real size</title>
<style>
 :root {{ --s: {guess}; }}
 body {{ font-family: -apple-system, Helvetica, sans-serif; margin: 0; background: #fff; color: #222; }}
 .bar {{ position: sticky; top: 0; background: #fffbe8; border-bottom: 1px solid #ccc; padding: 10px 16px; z-index: 5; }}
 .bar input {{ width: 320px; vertical-align: middle; }}
 .refs {{ display: flex; gap: 40px; align-items: flex-end; padding: 20px 16px; flex-wrap: wrap; }}
 .card {{ width: calc(var(--s) * 85.6px); height: calc(var(--s) * 53.98px); background: #3b5ba0; color: #fff;
          border-radius: calc(var(--s) * 3.2px); display: flex; align-items: flex-end; padding: 8px; box-sizing: border-box; font-size: 13px; }}
 .coin {{ width: calc(var(--s) * 24.26px); height: calc(var(--s) * 24.26px); background: #c4c4c9; border: 2px solid #888;
          border-radius: 50%; box-sizing: border-box; }}
 .ruler {{ width: calc(var(--s) * 100px); height: calc(var(--s) * 14px); background: #f8f0c8; border: 1px solid #666;
           background-image: repeating-linear-gradient(90deg, #000 0 1px, transparent 1px calc(var(--s) * 10px)); box-sizing: border-box; }}
 .grid {{ display: flex; flex-wrap: wrap; gap: 28px; padding: 16px; }}
 figure {{ margin: 0; }} figcaption {{ font-size: 13px; color: #555; margin-top: 4px; }}
 small {{ color: #666; }}
</style>
<div class="bar">
 <b>Calibrate once:</b> hold a real credit card to the screen and drag until the blue card below is exactly its size.
 <input id="sl" type="range" min="2.5" max="9" step="0.01" value="{guess}">
 <span id="val"></span> <small>(the setting is remembered)</small>
</div>
<div class="refs">
 <div><div class="card">credit card 85.6 x 54 mm</div></div>
 <div><div class="coin"></div><small>US quarter 24 mm</small></div>
 <div><div class="ruler"></div><small>10 cm (each tick = 1 cm)</small></div>
</div>
<div class="grid">{cookies}</div>
<script>
 const sl = document.getElementById('sl'), val = document.getElementById('val');
 function apply(v) {{ document.documentElement.style.setProperty('--s', v); val.textContent = v + ' px/mm'; }}
 const saved = localStorage.getItem('pxPerMm'); if (saved) sl.value = saved;
 apply(sl.value);
 sl.addEventListener('input', () => {{ apply(sl.value); localStorage.setItem('pxPerMm', sl.value); }});
</script>
"""


def write_real_size_page(out: Path, items: list) -> None:
    """items: [(name, shapes_dict)]"""
    body = "".join(cookie_svg(n, sh) for n, sh in items)
    out.write_text(HTML.format(guess=guess_px_per_mm(), cookies=body), encoding="utf-8")
