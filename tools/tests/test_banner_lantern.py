"""Tests for templates/banner-pack/lantern.py, the Lanternkeeper banner drawn in code.

Colours come from an invented test palette, never the game's. The committed strip in the
template pack is checked for what it must hold whatever palette built it: its shape, indices
only and a grey-ramp colour table.

    python -m unittest discover -s tools/tests -v
"""

from __future__ import annotations

import contextlib
import importlib.util
import io
import struct
import sys
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "tools"))

import banner_kit as kit  # noqa: E402

PACK = REPO / "templates" / "banner-pack" / "pack"
STRIP = PACK / "assets" / "banners" / "lanternkeeper.png"


def load_lantern():
    spec = importlib.util.spec_from_file_location("lantern", REPO / "templates" / "banner-pack" / "lantern.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


lantern = load_lantern()

# An invented palette: index 0, then a spread of warm colours, then greys.
PALETTE = [[0, 0, 0]] + [[30 + 3 * i, 15 + 2 * i, 5 + i] for i in range(60)] + [
    [i, i, i] for i in range(61, 256)
]


def bmp_palette_file(palette):
    """A minimal 8-bit BMP holding `palette` and one pixel."""
    table = b"".join(bytes((b, g, r, 0)) for r, g, b in palette)
    pixels = b"\x00\x00\x00\x00"
    off = 14 + 40 + len(table)
    head = b"BM" + struct.pack("<IHHI", off + len(pixels), 0, 0, off)
    info = struct.pack("<IiiHHIIiiII", 40, 1, 1, 1, 8, 0, len(pixels), 0, 0, 256, 0)
    return head + info + table + pixels


class Build(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.root = Path(self.dir.name)
        self.pal = self.root / "pal.bmp"
        self.pal.write_bytes(bmp_palette_file(PALETTE))
        self.out = self.root / "lanternkeeper.png"

    def tearDown(self):
        self.dir.cleanup()

    def build(self, argv, env):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            lantern.main(argv, env)
        return out.getvalue()

    def test_builds_eight_frames_of_indices_with_a_grey_ramp(self):
        said = self.build(["--palette", str(self.pal), "-o", str(self.out)], {})
        self.assertIn("8 frames, hold 12", said)
        png = kit.read_png(self.out.read_bytes())
        self.assertEqual((png["width"], png["height"], png["indexed"]), (kit.W * 8, kit.H, True))
        self.assertTrue(all(tuple(c[:3]) == (i, i, i) for i, c in enumerate(png["palette"])),
                        "the colour table is a grey ramp, never the palette")
        self.assertEqual(lantern.HOLD, 12)
        self.assertEqual(len(lantern.frames({k: 1 for k in lantern.COLOURS})), 8)

    def test_palette_from_the_environment(self):
        self.build(["-o", str(self.out)], {lantern.PALETTE_ENV: str(self.pal)})
        self.assertTrue(self.out.exists())

    def test_flag_wins_over_the_environment(self):
        self.assertEqual(lantern.palette_path("a.bm2", {lantern.PALETTE_ENV: "b.bm2"}), Path("a.bm2"))
        self.assertEqual(lantern.palette_path(None, {lantern.PALETTE_ENV: "b.bm2"}), Path("b.bm2"))

    def test_no_palette_is_an_error_not_a_guess(self):
        self.assertIsNone(lantern.palette_path(None, {}))
        err = io.StringIO()
        with contextlib.redirect_stderr(err), self.assertRaises(SystemExit) as stop:
            lantern.main(["-o", str(self.out)], {})
        self.assertEqual(stop.exception.code, 2)
        self.assertIn(lantern.PALETTE_ENV, err.getvalue())
        self.assertFalse(self.out.exists())


class CommittedStrip(unittest.TestCase):
    def test_the_template_pack_holds_the_lanternkeeper(self):
        cosmetic, banners, images = kit.load_pack(PACK)
        lk = [b for b in banners if b.get("key") == "lanternkeeper"]
        self.assertEqual(len(lk), 1)
        self.assertEqual((lk[0]["id"], lk[0]["hold"], lk[0]["frames"]), (2, 12, "assets/banners/lanternkeeper.png"))
        self.assertTrue(cosmetic)

    def test_the_committed_strip_is_indices_only(self):
        png = kit.read_png(STRIP.read_bytes())
        self.assertEqual((png["width"], png["height"], png["indexed"]), (kit.W * 8, kit.H, True))
        self.assertTrue(all(tuple(c[:3]) == (i, i, i) for i, c in enumerate(png["palette"])),
                        "a grey ramp: the game's palette is never committed")
        self.assertIn(0, png["pixels"], "see-through around the lantern")


if __name__ == "__main__":
    unittest.main()
