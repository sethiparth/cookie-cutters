"""Command line: cookie-cutter -i INPUT_DIR -o OUTPUT_DIR"""
from __future__ import annotations

import argparse
import re
import sys
from dataclasses import replace
from pathlib import Path

from . import __version__
from .core import DEFAULT, IMAGE_EXTS, Params, build
from .fit import check_fit
from .realsize import write_real_size_page
from .sheet import write_sheet
from .viewer import write_fit_html


def natural_key(path: Path) -> list:
    return [int(t) if t.isdigit() else t.lower() for t in re.split(r"(\d+)", path.name)]


def find_images(src: Path) -> list[Path]:
    if src.is_file():
        return [src]
    return sorted((f for f in src.iterdir() if f.suffix.lower() in IMAGE_EXTS and not f.name.startswith(".")),
                  key=natural_key)


def slug(stem: str) -> str:
    return re.sub(r"[^A-Za-z0-9._-]+", "_", stem).strip("_") or "image"


def parse_args(argv: list[str] | None) -> argparse.Namespace:
    d = DEFAULT
    ap = argparse.ArgumentParser(
        prog="cookie-cutter",
        description="Turn line-art images into 3D-printable cookie cutters (+ detail stamps) as STL files.")
    ap.add_argument("-i", "--input", type=Path, default=Path("input"),
                    help="folder of images (or a single image). Default: ./input")
    ap.add_argument("-o", "--output", type=Path, default=Path("output"),
                    help="output folder; created if missing. Default: ./output")
    ap.add_argument("--size", type=float, default=d.size, help=f"longest side of the drawing in mm (default {d.size})")
    ap.add_argument("--margin", type=float, default=d.margin, help=f"dough border around the drawing, mm (default {d.margin})")
    ap.add_argument("--clearance", type=float, default=d.clearance,
                    help=f"gap between stamp and cutter wall, mm. Raise if your stamp fits too tight (default {d.clearance})")
    ap.add_argument("--ridge-height", type=float, default=d.ridge_h, help=f"imprint depth, mm (default {d.ridge_h})")
    ap.add_argument("--dough", type=float, default=5.0, help="dough thickness used for the fit animation, mm (default 5)")
    ap.add_argument("--no-fit", action="store_true", help="skip the stamp-into-cutter collision test and fit.html")
    ap.add_argument("--no-reports", action="store_true", help="skip true_scale_sheet.png and real_size.html")
    ap.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    return ap.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    if not args.input.exists():
        print(f"error: input '{args.input}' does not exist", file=sys.stderr)
        return 2
    images = find_images(args.input)
    if not images:
        print(f"error: no images ({', '.join(sorted(IMAGE_EXTS))}) found in '{args.input}'", file=sys.stderr)
        return 2
    if args.size <= 0 or args.clearance < 0 or args.margin <= args.clearance:
        print("error: need size > 0, clearance >= 0 and margin > clearance", file=sys.stderr)
        return 2

    params: Params = replace(DEFAULT, size=args.size, margin=args.margin,
                             clearance=args.clearance, ridge_h=args.ridge_height)
    args.output.mkdir(parents=True, exist_ok=True)

    items, failed, seen, fit_bad = [], [], set(), 0
    for img in images:
        name = slug(img.stem)
        while name in seen:
            name += "_"
        seen.add(name)
        try:
            stats = build(img, args.output / name, params)
            items.append((name, stats.pop("shapes")))
        except Exception as exc:  # keep going; report at the end
            failed.append((img.name, exc))
            print(f"FAILED  {img.name}: {exc}", file=sys.stderr)
            continue
        ok = all(stats["watertight"])
        fit_msg = ""
        if not args.no_fit:
            res, cutter_use, stamp_use = check_fit(args.output / name / "cutter.stl", args.output / name / "stamp.stl",
                                                   params, dough=args.dough)
            write_fit_html(args.output / name / "fit.html", name, res, cutter_use, stamp_use)
            fit_msg = f" | fit: {res.summary}"
            ok = ok and res.ok
            fit_bad += not res.ok
        print(f"{'ok    ' if ok else 'WARN  '} {name}: cookie {stats['cookie_mm'][0]} x {stats['cookie_mm'][1]} mm"
              f"{'' if all(stats['watertight']) else '  (mesh not watertight - check in slicer)'}{fit_msg}")

    if items and not args.no_reports:
        write_sheet(args.output / "true_scale_sheet.png", items)
        write_real_size_page(args.output / "real_size.html", items)

    print(f"\n{len(items)}/{len(images)} done -> {args.output.resolve()}")
    if fit_bad:
        print(f"WARNING: {fit_bad} stamp(s) do not slide freely into their cutter; see fit.html and raise --clearance")
    return 1 if failed or fit_bad else 0
