#!/usr/bin/env python3
"""Slice one approved local PNG sheet into uniformly sized RGBA frames."""
import argparse
import json
from fractions import Fraction
from pathlib import Path

def slice_sheet(source, output, columns, rows, count, fps, start=0, stop=None):
    from PIL import Image
    stop = count if stop is None else stop
    if not (1 <= columns <= 64 and 1 <= rows <= 64
            and 0 <= start < stop <= count <= columns * rows and 0 < fps <= 1000):
        raise ValueError("Invalid grid, valid-frame count, frame range, or FPS.")
    output = Path(output)
    with Image.open(source, formats=["PNG"]) as atlas:
        width, height = atlas.size
        if width * height > 16_777_216 or columns > width or rows > height:
            raise ValueError("Sheet exceeds 16 MP or would create empty cells.")
        atlas = atlas.convert("RGBA")
        cx = [(i * width + columns // 2) // columns for i in range(columns + 1)]
        cy = [(i * height + rows // 2) // rows for i in range(rows + 1)]
        w = (width + columns - 1) // columns
        h = (height + rows - 1) // rows
        output.mkdir(exist_ok=False)
        frames = []
        for i in range(start, stop):
            r, c = divmod(i, columns)
            box = (cx[c], cy[r], cx[c + 1], cy[r + 1])
            tile = atlas.crop(box)
            cell = Image.new("RGBA", (w, h))
            cell.paste(tile, (0, 0))
            name = f"frame_{i:04d}.png"
            cell.save(output / name)
            frames.append({"file": name, "source_index": i, "source_box": box,
                           "seconds_from_source_start": str(Fraction(i) / fps)})
        manifest = {"source_name": Path(source).name, "source_size": [width, height],
                    "output_size": [w, h], "frame_count": count, "fps": str(fps),
                    "range": [start, stop], "frames": frames}
        (output / "frames.json").write_text(json.dumps(manifest, indent=2) + "\n",
                                            encoding="utf-8")
    return manifest

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("source", type=Path)
    p.add_argument("output", type=Path, help="New output directory, must not exist")
    for name in ("columns", "rows", "count"):
        p.add_argument(f"--{name}", type=int, required=True)
    p.add_argument("--fps", type=Fraction, required=True)
    p.add_argument("--start", type=int, default=0, help="First index, zero-based")
    p.add_argument("--stop", type=int, help="Exclusive end index")
    a = p.parse_args()
    try:
        result = slice_sheet(a.source, a.output, a.columns, a.rows, a.count,
                             a.fps, a.start, a.stop)
    except (ValueError, OSError, ImportError) as exc:
        p.exit(1, f"{exc}\n")
    print(f"Wrote {len(result['frames'])} numbered frames to {a.output}")

if __name__ == "__main__":
    main()
