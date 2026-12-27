from pathlib import Path

import pytest
from PIL import Image, ImageDraw

from cookie_cutters.cli import main
from cookie_cutters.core import DEFAULT, build


def make_drawing(path: Path) -> Path:
    img = Image.new("RGB", (400, 400), "white")
    d = ImageDraw.Draw(img)
    d.ellipse([60, 60, 340, 340], outline=(20, 20, 20), width=10, fill=(200, 235, 200))
    d.ellipse([140, 150, 165, 175], fill=(20, 20, 20))
    d.ellipse([235, 150, 260, 175], fill=(20, 20, 20))
    d.arc([140, 200, 260, 280], 20, 160, fill=(20, 20, 20), width=8)
    img.save(path)
    return path


def test_build_outputs_watertight_meshes(tmp_path):
    img = make_drawing(tmp_path / "face.png")
    stats = build(img, tmp_path / "out" / "face")
    assert all(stats["watertight"])
    for f in ("cutter.stl", "stamp.stl", "preview.png"):
        assert (tmp_path / "out" / "face" / f).stat().st_size > 0
    longest = max(stats["cookie_mm"])
    assert longest == pytest.approx(DEFAULT.size + 2 * DEFAULT.margin, abs=1.5)


def test_cli_creates_missing_output_dir_and_reports(tmp_path):
    src, out = tmp_path / "in", tmp_path / "new" / "nested" / "out"
    src.mkdir()
    make_drawing(src / "a.png")
    make_drawing(src / "b.png")
    assert main(["-i", str(src), "-o", str(out)]) == 0
    assert (out / "a" / "cutter.stl").exists() and (out / "b" / "stamp.stl").exists()
    assert (out / "true_scale_sheet.png").exists() and (out / "real_size.html").exists()


def test_cli_missing_or_empty_input_fails(tmp_path):
    assert main(["-i", str(tmp_path / "nope"), "-o", str(tmp_path / "o")]) == 2
    (tmp_path / "empty").mkdir()
    assert main(["-i", str(tmp_path / "empty"), "-o", str(tmp_path / "o")]) == 2


def test_blank_image_is_reported_not_crashing(tmp_path):
    src = tmp_path / "in"
    src.mkdir()
    Image.new("RGB", (100, 100), "white").save(src / "blank.png")
    assert main(["-i", str(src), "-o", str(tmp_path / "o")]) == 1


def test_fit_check_passes_by_default_and_detects_collisions(tmp_path):
    from dataclasses import replace

    from cookie_cutters.fit import check_fit

    img = make_drawing(tmp_path / "face.png")
    build(img, tmp_path / "good")
    good, _, _ = check_fit(tmp_path / "good" / "cutter.stl", tmp_path / "good" / "stamp.stl")
    assert good.ok and good.collisions == 0 and good.worst_gap == pytest.approx(DEFAULT.clearance, abs=0.05)

    # negative control: a stamp bigger than the opening MUST be flagged
    bad_p = replace(DEFAULT, clearance=-0.3)
    build(img, tmp_path / "bad", bad_p)
    bad, _, _ = check_fit(tmp_path / "bad" / "cutter.stl", tmp_path / "bad" / "stamp.stl", bad_p)
    assert not bad.ok and bad.collisions > 0
