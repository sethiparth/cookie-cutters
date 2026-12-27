# cookie-cutters

Drop line-art images into a folder, get **3D-printable cookie cutters** out. Every image becomes two STL files:

| File | What it is |
|------|------------|
| `cutter.stl` | Thin-walled outline cutter (open ring, no floor). Cuts the cookie shape. |
| `stamp.stl` | Thin detail stamp with a grip in the middle. Presses the drawing (eyes, mouth, inner lines) into the dough *inside* the cutter. |
| `preview.png` | Top-down picture of the result (grey = rim, red = wall, tan = dough, brown = imprint, blue circle = grip). |

Plus, for the whole batch: `true_scale_sheet.png` (print it at 100% to see real sizes) and `real_size.html` (open in a browser, calibrate once against a real credit card).

## Quick start

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt        # or: pip install -e .   (adds the `cookie-cutter` command)

# put your images in ./input, then:
python -m cookie_cutters               # reads ./input, writes ./output
```

Choose your own folders. The output folder is created if it does not exist:

```bash
python -m cookie_cutters -i ~/Pictures/my-drawings -o ~/Desktop/cutters
cookie-cutter -i one_image.png -o out/    # after `pip install -e .`; a single file works too
```

### Options

| Flag | Default | Meaning |
|------|---------|---------|
| `-i, --input` | `input` | Folder of images (`.png .jpg .jpeg .webp .bmp`) or one image |
| `-o, --output` | `output` | Output folder (created if missing) |
| `--size` | `100` | Longest side of the drawing in mm (cookie is about 4 mm larger) |
| `--margin` | `2.2` | Flat dough border around the stamped drawing, mm |
| `--clearance` | `0.8` | Gap between stamp and cutter wall, mm. **Raise to 1.0 if your stamp fits too tight, lower to 0.6 if sloppy** |
| `--ridge-height` | `2.5` | Imprint depth, mm |
| `--no-reports` | off | Skip the sheet and HTML |

Output layout, one folder per input image (named after the file):

```
output/
  pose_01/cutter.stl  stamp.stl  preview.png
  pose_02/...
  true_scale_sheet.png
  real_size.html
```

## What makes a good input image

- Dark lines (near-black) on a white or light background, one subject per image.
- The outer outline should be a closed shape. Light fill inside is fine and is ignored for the imprint; only dark strokes are stamped.
- Lines thinner than about 1.5 mm at the final size will not survive baking, so keep strokes bold.
- Bad images are skipped with a message and the rest still run; the exit code is 1 if any failed.

## How it is made (and how to use it)

1. The image is traced to a clean outline; the dark strokes become the stamp ridges.
2. The cookie boundary is the drawing grown by `--margin`, so the full drawing, outline stroke included, fits on the stamp.
3. **Cutter:** a 0.8 mm cutting edge (two print loops) on a 1.6 mm stiffer lower wall, 16.4 mm tall, with a 4 mm rim you press on. Print rim-down, cutting edge up, no supports.
4. **Stamp:** 2.4 mm plate, 2.5 mm raised drawing, 0.8 mm smaller than the cutter opening, grip puck printed as part of the same piece. Print grip-down with build-plate-only supports under the plate back.
5. To bake: roll dough 4 to 7 mm, press the cutter in (sharp end down), leave it in place, drop the stamp in through the rim and press until the plate face meets the dough. Lift the stamp, then the cutter.

The cutter's inner wall is straight, so the stamp slides in freely. The `--clearance` fit is checked per image by construction, and measured at 0.80 mm on the bundled examples. Print one pair first before running a whole batch.

## Development

```bash
pip install -e ".[dev]"
pytest
```

Layout: `cookie_cutters/core.py` (geometry and STL), `sheet.py` / `realsize.py` (scale reports), `cli.py` (command line). All dimensions live in the frozen `Params` dataclass in `core.py`.

`output/` is committed with the example result of the 10 bundled input images.
