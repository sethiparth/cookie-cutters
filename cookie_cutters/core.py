"""Line-art image -> 3D-printable cookie cutter + thin detail stamp (STL).

Design (informed by LyraMaker / Cookiecad / Cookie Cutter Architect guides):
  * Cookie boundary K = drawing silhouette grown by `margin`, so the WHOLE drawing
    (outline stroke, eyes, mouth, inner lines) fits on the stamp.
  * Cutter: open ring flange + wall built OUTWARD from K (inner face = K). Stepped
    wall: stiff lower section, 0.8 mm (two-loop) cutting edge. No floor: the stamp passes through.
  * Stamp: thin plate `clearance` smaller than K, raised ridges = the drawing.
    The plate face is the natural depth stop: press until it meets the dough surface.
  * Grip: puck printed as part of the stamp (one piece), centred on the stamp.
Everything is mirrored in X so the imprint reads correctly on the dough.
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import numpy as np
import trimesh
from contourpy import contour_generator
from manifold3d import CrossSection, Manifold, OpType
from PIL import Image, ImageDraw
from scipy import ndimage as ndi
from shapely.geometry import MultiPolygon, Polygon
from shapely.geometry.polygon import orient
from shapely.ops import polylabel, unary_union

IMAGE_EXTS = {".jpg", ".jpeg", ".png", ".webp", ".bmp"}


@dataclass(frozen=True)
class Params:
    """All dimensions in millimetres."""

    size: float = 100.0          # longest side of the DRAWING; cookie = drawing + 2*margin
    margin: float = 2.2          # flat dough border around the stamped drawing
    smooth: float = 1.5          # round concave corners of the cookie outline (dough release)
    close: float = 1.6           # close slits narrower than this in the drawing
    min_ridge_area: float = 0.8  # drop specks (mm^2)
    plate_t: float = 2.4         # cutter rim flange thickness (sits on bed)
    rim: float = 4.0             # rim width beyond the wall
    wall_layers: tuple = ((1.6, 7.7), (0.8, 6.3))  # (thickness, height): stiff base, 2-loop cutting edge
    stamp_t: float = 2.4         # stamp plate thickness (thin on purpose)
    ridge_h: float = 2.5         # imprint depth = ridge height
    clearance: float = 0.8       # gap between stamp and cutter inner face
    knob_d: float = 34.0         # max grip diameter
    knob_h: float = 14.0         # grip height


DEFAULT = Params()


def load_masks(path, p: Params = DEFAULT):
    rgb = np.asarray(Image.open(path).convert("RGB")).astype(np.int16)
    nonwhite = rgb.min(axis=2) < 235
    dark = rgb.max(axis=2) < 110
    ys, xs = np.where(nonwhite)
    if len(xs) == 0:
        raise ValueError(f"{path}: no drawing found (image is blank/white)")
    h = max(ys.max() - ys.min(), xs.max() - xs.min())
    return nonwhite, dark, p.size / h, (xs.min(), ys.max())


def largest(mask):
    lab, n = ndi.label(mask)
    if n <= 1:
        return mask
    sizes = ndi.sum(mask, lab, range(1, n + 1))
    return lab == (1 + int(np.argmax(sizes)))


def disk(r):
    r = max(1, int(round(r)))
    y, x = np.ogrid[-r:r + 1, -r:r + 1]
    return x * x + y * y <= r * r


def polys(g):
    return list(g.geoms) if isinstance(g, MultiPolygon) else ([g] if not g.is_empty else [])


def biggest(g):
    return max(polys(g), key=lambda p: p.area)


def to_polys(mask, mm_px, origin):
    """Mask -> shapely geometry in mm (x mirrored, y up)."""
    pad = np.pad(ndi.gaussian_filter(mask.astype(float), 1.2), 2)
    rings = []
    for line in contour_generator(z=pad).lines(0.5):
        pts = line[:-1] if np.allclose(line[0], line[-1]) else line
        if len(pts) < 4:
            continue
        x = (pts[:, 0] - 2 - origin[0]) * mm_px
        y = (origin[1] - (pts[:, 1] - 2)) * mm_px
        rings.append(Polygon(np.c_[-x, y]).buffer(0))
    geom = Polygon()
    for r in sorted((r for r in rings if not r.is_empty), key=lambda g: -g.area):
        geom = geom.symmetric_difference(r)  # even-odd fill
    return geom.simplify(0.04)


def shapes(path, p: Params = DEFAULT):
    """Shapely geometries (mm): cookie boundary, stamp body, ridges, knob placement."""
    nonwhite, dark, mm_px, origin = load_masks(path, p)
    sil_px = ndi.binary_closing(nonwhite, structure=disk(p.close / mm_px / 2))
    sil_px = largest(ndi.binary_fill_holes(sil_px))
    sil = unary_union(polys(to_polys(sil_px, mm_px, origin))).buffer(0)

    cookie = biggest(sil.buffer(p.margin + p.smooth).buffer(-p.smooth))   # rounded, slit-free cutting boundary
    body = biggest(cookie.buffer(-p.clearance))                      # stamp plate outline

    ridge_px = dark & ndi.binary_erosion(sil_px, structure=disk(0.2 / mm_px))
    ridge = to_polys(ridge_px, mm_px, origin).intersection(sil).intersection(body)
    ridge = unary_union([g for g in polys(ridge) if g.area >= p.min_ridge_area])

    # grip sits in the MIDDLE of the stamp (centroid) so pressure is even; fall back to the
    # widest inscribed circle if the centroid lands too close to an edge (e.g. a curved pose)
    c = body.centroid
    if not body.contains(c) or body.exterior.distance(c) < 9.0:
        c = polylabel(body, tolerance=0.2)
    diam = max(14.0, min(p.knob_d, 2 * body.exterior.distance(c) - 3.0))
    return {"sil": sil, "cookie": cookie, "body": body, "ridge": ridge,
            "knob_center": (c.x, c.y), "knob_d": diam}


def extrude(g, z0, z1):
    parts = []
    for p in polys(g):
        if p.area < 0.05:
            continue
        p = orient(p, 1.0)  # exterior CCW, holes CW (Positive fill rule)
        loops = [np.asarray(p.exterior.coords)[:-1]] + [np.asarray(i.coords)[:-1] for i in p.interiors]
        parts.append(Manifold.extrude(CrossSection(loops), z1 - z0).translate((0, 0, z0)))
    return parts


def union(parts):
    return Manifold.batch_boolean(parts, OpType.Add)


def to_trimesh(man):
    m = man.to_mesh()
    return trimesh.Trimesh(np.asarray(m.vert_properties)[:, :3], np.asarray(m.tri_verts), process=True)


def cyl(x, y, z0, h, r, r_top=None):
    return Manifold.cylinder(h, r, r if r_top is None else r_top, 48).translate((x, y, z0))


def build(path, out_dir: Path, p: Params = DEFAULT) -> dict:
    """Write cutter.stl, stamp.stl and preview.png for one image into out_dir."""
    out_dir.mkdir(parents=True, exist_ok=True)
    s = shapes(path, p)
    cookie, body, ridge = s["cookie"], s["body"], s["ridge"]

    # ---- cutter: open rim flange + wall growing outward from the cookie boundary ----
    thick = p.wall_layers[0][0]
    # first 0.8 mm of the rim opening is relieved 0.4 mm to cancel "elephant foot" bed squash,
    # so the stamp always enters freely from the rim side
    ring_out = cookie.buffer(thick + p.rim)
    pieces = extrude(ring_out.difference(cookie.buffer(0.4)), 0, 0.8)
    pieces += extrude(ring_out.difference(cookie), 0.8 - 0.01, p.plate_t)
    z = p.plate_t
    for t, h in p.wall_layers:
        pieces += extrude(cookie.buffer(t).difference(cookie), z - 0.01, z + h)
        z += h
    cutter = to_trimesh(union(pieces))

    # ---- stamp: ONE piece = grip puck (on the bed) + thin plate + raised drawing ----
    # Printed grip-down: the plate overhangs the puck, so enable supports (build plate only).
    # Supports touch only the plate BACK, never the dough-contact face with the ridges.
    kr = s["knob_d"] / 2
    cx, cy = s["knob_center"]
    puck = [cyl(cx, cy, 0, 2.0, kr - 2.0, kr), cyl(cx, cy, 2.0 - 0.01, p.knob_h - 2.0 + 0.02, kr)]
    plate = extrude(body, p.knob_h - 0.01, p.knob_h + p.stamp_t)
    ridges = extrude(ridge, p.knob_h + p.stamp_t - 0.01, p.knob_h + p.stamp_t + p.ridge_h)
    stamp = to_trimesh(union(puck + plate + ridges))

    for suffix, mesh in (("cutter", cutter), ("stamp", stamp)):
        mesh.export(out_dir / f"{suffix}.stl")

    # ---- top-down preview ----
    minx, miny, maxx, maxy = cookie.buffer(thick + p.rim).bounds
    sc = 10
    img = Image.new("RGB", (int((maxx - minx) * sc) + 20, int((maxy - miny) * sc) + 20), "white")

    def draw(g, fill):
        layer = Image.new("L", img.size, 0)
        ld = ImageDraw.Draw(layer)
        xy = lambda c: [((x - minx) * sc + 10, (maxy - y) * sc + 10) for x, y in c]
        for p in polys(g):
            ld.polygon(xy(p.exterior.coords), fill=255)
            for i in p.interiors:
                ld.polygon(xy(i.coords), fill=0)
        img.paste(fill, mask=layer)

    draw(cookie.buffer(thick + p.rim), (225, 225, 225))             # cutter rim
    draw(cookie.buffer(thick).difference(cookie), (200, 40, 40))  # wall
    draw(cookie, (232, 190, 130))                                 # dough
    draw(ridge, (110, 70, 30))                                    # imprint
    ImageDraw.Draw(img).ellipse(
        [(cx - kr - minx) * sc + 10, (maxy - (cy + kr)) * sc + 10,
         (cx + kr - minx) * sc + 10, (maxy - (cy - kr)) * sc + 10], outline=(30, 110, 220), width=3)
    img.save(out_dir / "preview.png")

    b = cookie.bounds
    return {
        "watertight": [cutter.is_watertight, stamp.is_watertight],
        "stamp_mm": [round(float(v), 1) for v in stamp.extents],
        "cookie_mm": [round(b[2] - b[0], 1), round(b[3] - b[1], 1)],
        "knob_d": round(s["knob_d"], 1),
        "ridge_mm2": round(ridge.area),
        "shapes": s,
    }
