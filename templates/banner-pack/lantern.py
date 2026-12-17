#!/usr/bin/env python3
"""The Lanternkeeper banner, drawn in code: a brass lantern swinging on its hook, with a
flickering flame inside. 8 frames of 12x8, shown 120 ms each.

    python templates/banner-pack/lantern.py --palette <tiles.bm2> -o templates/banner-pack/pack/assets/banners/lanternkeeper.png

The colours below are this example's own. Each is matched to the nearest colour of the
palette you point to, and only the resulting indices are written.
"""
import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools"))
import banner_kit as kit  # noqa: E402

COLOURS = {
    "h": (128, 120, 112),  # hook
    "d": (96, 62, 30),     # brass, dark
    "b": (164, 108, 44),   # brass
    "B": (220, 164, 76),   # brass, light
    "L": (248, 212, 136),  # brass highlight
    "g": (92, 44, 20),     # glass, lit from inside
    "G": (140, 70, 24),    # glass, brighter
    "r": (200, 70, 22),    # flame, red
    "o": (244, 136, 36),   # flame, orange
    "Y": (252, 204, 84),   # flame, yellow
    "W": (255, 246, 210),  # flame, white core
}

# The lantern is 5 wide and 8 tall; "." cells (rows 2-4) hold the flame.
BODY = [
    "  h  ",
    " BBB ",
    "L...b",
    "L...b",
    "L...b",
    "brYrb",
    "BBBBB",
    " ddd ",
]
FLAMES = {
    "tall": [".o.", ".Y.", "oWo"],
    "short": ["...", ".o.", "oWo"],
    "left": ["o..", ".Y.", "YWo"],
    "right": ["..o", ".Y.", "oWY"],
}
SEQ = ["tall", "right", "short", "tall", "tall", "left", "short", "tall"]
SWING = [0, 1, 1, 0, 0, -1, -1, 0]  # the hook stays put; the lantern swings a pixel each way
HOLD = 12                           # 120 ms a frame


def frames(index):
    out = []
    for i, shape in enumerate(SEQ):
        px = bytearray(kit.FRAME_BYTES)
        for r, row in enumerate(BODY):
            off = 0 if r == 0 else SWING[i]
            for c, ch in enumerate(row):
                if ch == ".":
                    ch = FLAMES[shape][r - 2][c - 1]
                    if ch == ".":
                        ch = "g" if r == 2 else "G"
                if ch != " ":
                    px[r * kit.W + 4 + c + off] = index[ch]
        out.append(bytes(px))
    return out


def main():
    ap = argparse.ArgumentParser(description="Draw the Lanternkeeper banner.")
    ap.add_argument("--palette", required=True)
    ap.add_argument("-o", "--output", required=True)
    a = ap.parse_args()
    palette = kit.read_palette(Path(a.palette))
    index = {k: kit.nearest(palette, rgb) for k, rgb in COLOURS.items()}
    fs = frames(index)
    n = len(fs)
    strip = bytes(fs[x // kit.W][y * kit.W + x % kit.W] for y in range(kit.H) for x in range(kit.W * n))
    Path(a.output).write_bytes(kit.write_indexed_png(kit.W * n, kit.H, strip))
    print(f"wrote {a.output}: {n} frames, hold {HOLD}")


if __name__ == "__main__":
    main()
