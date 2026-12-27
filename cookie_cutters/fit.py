"""Insertion test: slide the stamp into the cutter along the exact exported STL meshes.

Use frame (how it sits on the counter): cutting edge DOWN at z=0, rim flange on top, the stamp enters
from the rim end ridges-first and stops when its plate face meets the dough surface (z = dough).
Both parts are rotated 180 degrees about X relative to print orientation, so they stay registered.
At every step the two meshes are tested for volume overlap (collision) and minimum gap.
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import numpy as np
import trimesh
from manifold3d import Manifold, Mesh, OpType

from .core import DEFAULT, Params

COLLISION_MM3 = 0.01    # overlap volume that counts as a hit
MIN_OK_GAP_MM = 0.2     # warn if the closest approach is tighter than this
SEARCH_MM = 5.0         # gaps beyond this are reported as "free"


@dataclass(frozen=True)
class Step:
    h: float          # height of the stamp plate face above the cutting edge, mm
    gap: float        # closest distance between the parts, mm (0 when touching/overlapping)
    overlap: float    # intersecting volume, mm^3


@dataclass(frozen=True)
class FitResult:
    steps: tuple
    dough: float
    ok: bool
    worst_gap: float
    collisions: int

    @property
    def summary(self) -> str:
        if self.collisions:
            return f"COLLISION in {self.collisions}/{len(self.steps)} steps (stamp will NOT slide in)"
        if self.worst_gap < MIN_OK_GAP_MM:
            return f"tight: closest approach {self.worst_gap:.2f} mm"
        return f"slides in freely, closest approach {self.worst_gap:.2f} mm"


def _use_frame(mesh: trimesh.Trimesh, z_flip: float) -> trimesh.Trimesh:
    """x, y, z -> x, -y, z_flip - z  (rotation by 180 deg about X, then lifted)."""
    v = np.asarray(mesh.vertices) * np.array([1.0, -1.0, -1.0]) + np.array([0.0, 0.0, z_flip])
    f = np.asarray(mesh.faces)[:, ::-1]  # keep outward normals after the (proper) rotation
    return trimesh.Trimesh(v, np.ascontiguousarray(f), process=False)


def _manifold(mesh: trimesh.Trimesh) -> Manifold:
    return Manifold(Mesh(np.asarray(mesh.vertices, dtype=np.float32), np.asarray(mesh.faces, dtype=np.uint32)))


def use_frame_meshes(cutter_stl: Path, stamp_stl: Path, p: Params = DEFAULT):
    """Cutter and stamp in use orientation. The stamp is placed with its plate face at z = 0."""
    cutter = trimesh.load(cutter_stl)
    stamp = trimesh.load(stamp_stl)
    cutter_h = p.plate_t + sum(h for _, h in p.wall_layers)
    plate_face_print_z = p.knob_h + p.stamp_t
    return _use_frame(cutter, cutter_h), _use_frame(stamp, plate_face_print_z)


def check_fit(cutter_stl: Path, stamp_stl: Path, p: Params = DEFAULT, dough: float = 5.0,
              n_steps: int = 48) -> tuple[FitResult, trimesh.Trimesh, trimesh.Trimesh]:
    cutter, stamp0 = use_frame_meshes(cutter_stl, stamp_stl, p)
    cutter_h = p.plate_t + sum(h for _, h in p.wall_layers)
    start_h = cutter_h + p.ridge_h + 6.0          # ridge tips 6 mm above the rim
    mc, ms = _manifold(cutter), _manifold(stamp0)
    steps = []
    for h in np.linspace(start_h, dough, n_steps):
        moved = ms.translate((0.0, 0.0, float(h)))
        overlap = Manifold.batch_boolean([mc, moved], OpType.Intersect).volume()
        gap = 0.0 if overlap > 0 else float(mc.min_gap(moved, SEARCH_MM))
        steps.append(Step(float(h), gap, float(overlap)))
    collisions = sum(s.overlap > COLLISION_MM3 for s in steps)
    # closest approach while the stamp is inside the wall (ignore the free-flight phase)
    inside = [s.gap for s in steps if s.h <= cutter_h + p.ridge_h]
    worst = min(inside) if inside else SEARCH_MM
    res = FitResult(tuple(steps), dough, collisions == 0 and worst >= MIN_OK_GAP_MM, worst, collisions)
    return res, cutter, stamp0
