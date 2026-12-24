"""Tests for tools/banner_kit.py.

Every banners conformance vector is run through the kit, which is the reference for the
page's operations. Then the file helpers (PNG, BMP palette, GIF) and the commands are tested on
files built here. Colours come from an invented test palette, never the game's.

    python -m unittest discover -s tools/tests -v
"""

from __future__ import annotations

import contextlib
import io
import json
import struct
import sys
import tempfile
import unittest
import zlib
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "tools"))

import banner_kit as kit  # noqa: E402

VECTORS = REPO / "conformance" / "vectors" / "banners"

# An invented palette: a few colours, then greys.
PALETTE = [[0, 0, 0], [255, 255, 255], [20, 20, 20], [255, 240, 0], [200, 120, 40]] + [
    [i, i, i] for i in range(5, 256)
]


def run_case(case):
    op, inp = case["op"], case["input"]
    try:
        if op == "decode":
            return {"ok": kit.decode(inp["msg"], bytes.fromhex(inp["body_hex"]))}
        if op == "encode":
            return {"ok": {"body_hex": kit.encode(inp["message"]).hex()}}
        if op == "assemble":
            return {"ok": kit.assemble([bytes.fromhex(b) for b in inp["bodies"]])}
        if op == "frame_at":
            return {"ok": {"frame": kit.frame_at(inp["hold"], inp["count"], inp["t_ms"])}}
        if op == "check_banner_pack":
            return {"ok": kit.check_banner_pack(inp["cosmetic"], inp["banners"], inp["images"], inp["palette"])}
    except kit.BannerError as e:
        return {"error": e.code}
    raise AssertionError(f"unknown op {op}")


class Vectors(unittest.TestCase):
    def test_every_vector(self):
        files = sorted(VECTORS.glob("*.json"))
        self.assertTrue(files)
        count = 0
        for f in files:
            for case in json.loads(f.read_text(encoding="utf-8"))["cases"]:
                with self.subTest(case=f"banners/{f.stem}/{case['id']}"):
                    self.assertEqual(run_case(case), case["expect"])
                count += 1
        self.assertGreater(count, 50)

    def test_encode_then_decode_gives_the_same_message(self):
        for f in sorted(VECTORS.glob("*.json")):
            for case in json.loads(f.read_text(encoding="utf-8"))["cases"]:
                if case["op"] == "decode" and "ok" in case["expect"]:
                    body = bytes.fromhex(case["input"]["body_hex"])
                    m = kit.decode(case["input"]["msg"], body)
                    with self.subTest(case=case["id"]):
                        self.assertEqual(kit.decode(case["input"]["msg"], kit.encode(m)), m)


def frame(fill=0, dots=()):
    b = bytearray([fill] * kit.FRAME_BYTES)
    for x, y, i in dots:
        b[y * kit.W + x] = i
    return bytes(b)


def rgba_png(w, h, pixels):
    raw = b"".join(b"\x00" + b"".join(bytes(p) for p in pixels[y * w:(y + 1) * w]) for y in range(h))
    return (b"\x89PNG\r\n\x1a\n" + kit._chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 6, 0, 0, 0))
            + kit._chunk(b"IDAT", zlib.compress(raw)) + kit._chunk(b"IEND", b""))


def bmp_palette_file(palette):
    pal = b"".join(bytes([b, g, r, 0]) for r, g, b in palette)
    w = h = 4
    pixels = bytes(w * h)
    info = struct.pack("<IiiHHIIiiII", 40, w, h, 1, 8, 0, len(pixels), 2835, 2835, 256, 0)
    off = 14 + 40 + 1024
    return b"BM" + struct.pack("<IHHI", off + len(pixels), 0, 0, off) + info + pal + pixels


class Files(unittest.TestCase):
    def test_indexed_png_round_trip_and_grey_ramp(self):
        idx = bytes(range(24)) * 8
        png = kit.write_indexed_png(24, 8, idx)
        back = kit.read_png(png)
        self.assertTrue(back["indexed"])
        self.assertEqual(back["pixels"], idx)
        self.assertEqual(back["palette"][200], (200, 200, 200), "the colour table is a grey ramp")

    def test_png_filters(self):
        # Rows written with each PNG filter decode to the same pixels.
        w, h, rows = 4, 5, [bytes([(x * 7 + y * 3) % 256 for x in range(4)]) for y in range(5)]
        raw = bytearray()
        prev = bytes(w)
        for y, row in enumerate(rows):
            f = y  # filters 0 to 4
            enc = bytearray()
            for x in range(w):
                a = row[x - 1] if x else 0
                b = prev[x]
                c = prev[x - 1] if x else 0
                pred = [0, a, b, (a + b) // 2][f] if f < 4 else (
                    lambda p: a if abs(p - a) <= abs(p - b) and abs(p - a) <= abs(p - c) else b if abs(p - b) <= abs(p - c) else c)(a + b - c)
                enc.append((row[x] - pred) % 256)
            raw += bytes([f]) + enc
            prev = row
        png = (b"\x89PNG\r\n\x1a\n" + kit._chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 3, 0, 0, 0))
               + kit._chunk(b"PLTE", bytes(768)) + kit._chunk(b"IDAT", zlib.compress(bytes(raw))) + kit._chunk(b"IEND", b""))
        self.assertEqual(kit.read_png(png)["pixels"], b"".join(rows))

    def test_png_decompression_is_bounded(self):
        # A 12x8 indexed PNG whose data inflates to 16 MiB is refused without inflating it all.
        bomb = (b"\x89PNG\r\n\x1a\n" + kit._chunk(b"IHDR", struct.pack(">IIBBBBB", 12, 8, 8, 3, 0, 0, 0))
                + kit._chunk(b"PLTE", bytes(768)) + kit._chunk(b"IDAT", zlib.compress(bytes(16 << 20), 9))
                + kit._chunk(b"IEND", b""))
        self.assertLess(len(bomb), 64 * 1024)
        with self.assertRaisesRegex(ValueError, "doesn't match"):
            kit.read_png(bomb)

    def test_png_short_data_refused(self):
        png = (b"\x89PNG\r\n\x1a\n" + kit._chunk(b"IHDR", struct.pack(">IIBBBBB", 12, 8, 8, 3, 0, 0, 0))
               + kit._chunk(b"PLTE", bytes(768)) + kit._chunk(b"IDAT", zlib.compress(bytes(13 * 7)))
               + kit._chunk(b"IEND", b""))
        with self.assertRaisesRegex(ValueError, "doesn't match"):
            kit.read_png(png)

    def test_png_data_must_end_with_the_zlib_stream(self):
        def png(idat: bytes) -> bytes:
            return (b"\x89PNG\r\n\x1a\n" + kit._chunk(b"IHDR", struct.pack(">IIBBBBB", 12, 8, 8, 3, 0, 0, 0))
                    + kit._chunk(b"PLTE", bytes(768)) + kit._chunk(b"IDAT", idat) + kit._chunk(b"IEND", b""))
        stream = zlib.compress(bytes(13 * 8))
        self.assertEqual(kit.read_png(png(stream))["pixels"], bytes(96))
        # Junk after the end of the zlib stream, inside IDAT.
        with self.assertRaisesRegex(ValueError, "doesn't match"):
            kit.read_png(png(stream + b"junk"))
        # A second stream after the first.
        with self.assertRaisesRegex(ValueError, "doesn't match"):
            kit.read_png(png(stream + stream))
        # A stream cut before its end (the Adler-32 check is missing).
        with self.assertRaisesRegex(ValueError, "doesn't match"):
            kit.read_png(png(stream[:-4]))

    def test_png_too_large_refused(self):
        png = (b"\x89PNG\r\n\x1a\n" + kit._chunk(b"IHDR", struct.pack(">IIBBBBB", 4096, 8, 8, 3, 0, 0, 0))
               + kit._chunk(b"IEND", b""))
        with self.assertRaisesRegex(ValueError, "outside"):
            kit.read_png(png)

    def test_bmp_palette(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "pal.bmp"
            p.write_bytes(bmp_palette_file(PALETTE))
            self.assertEqual(kit.read_palette(p), PALETTE)

    def test_nearest_skips_index_0(self):
        self.assertEqual(kit.nearest(PALETTE, (0, 0, 0)), 5, "black maps to the darkest grey, not see-through")
        self.assertEqual(kit.nearest(PALETTE, (250, 235, 10)), 3)

    def test_gif_header_and_frames(self):
        gif = kit.write_gif(12, 8, [frame(1), frame(2)], PALETTE, 12)
        self.assertTrue(gif.startswith(b"GIF89a"))
        self.assertEqual(gif.count(b"\x21\xf9\x04"), 2)
        self.assertTrue(gif.endswith(b"\x3b"))

    def test_lzw_long_run_resets_table(self):
        data = bytes((i * 31) % 251 for i in range(20000))
        self.assertTrue(kit._lzw(data).endswith(b"\x00"))


class Commands(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.root = Path(self.dir.name)
        self.pal = self.root / "pal.bmp"
        self.pal.write_bytes(bmp_palette_file(PALETTE))

    def tearDown(self):
        self.dir.cleanup()

    def run_kit(self, *args):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = kit.main([*args, "--palette", str(self.pal)])
        return code, out.getvalue()

    def make_pack(self, hold=30, cosmetic="true"):
        pack = self.root / "pack"
        (pack / "assets" / "banners").mkdir(parents=True)
        frames = []
        for k in range(3):
            px = [(0, 0, 0, 0)] * kit.FRAME_BYTES
            px[3 * kit.W + 4 + k] = (200, 120, 40, 255)
            frames.append(self.root / f"f{k}.png")
            frames[-1].write_bytes(rgba_png(kit.W, kit.H, px))
        code, out = self.run_kit("strip", *map(str, frames), "-o", str(pack / "assets/banners/dot.png"))
        self.assertEqual(code, 0, out)
        (pack / "manifest.toml").write_text(
            f'pack_id = "example.test"\nversion = "1.0.0"\napi_version = 2\nname = "T"\n'
            f'description = "T"\ncosmetic = {cosmetic}\n\n[[banner]]\nid = 1\nkey = "dot"\n'
            f'name = "Dot"\nframes = "assets/banners/dot.png"\nhold = {hold}\n', encoding="utf-8")
        return pack

    def test_strip_maps_to_nearest_and_keeps_see_through(self):
        pack = self.make_pack()
        png = kit.read_png((pack / "assets/banners/dot.png").read_bytes())
        self.assertEqual((png["width"], png["height"]), (36, 8))
        self.assertEqual(sorted(set(png["pixels"])), [0, 4])

    def test_check_ok_and_preview(self):
        pack = self.make_pack()
        code, out = self.run_kit("check", str(pack))
        self.assertEqual(code, 0, out)
        self.assertIn("ok      banner 1 (dot): 3 frames, 300 ms each", out)
        code, out = self.run_kit("preview", str(pack), "-o", str(self.root / "p.gif"))
        self.assertEqual(code, 0, out)
        self.assertTrue((self.root / "p.gif").read_bytes().startswith(b"GIF89a"))

    def test_check_explains_problems(self):
        pack = self.make_pack(hold=5)
        code, out = self.run_kit("check", str(pack))
        self.assertEqual(code, 1)
        self.assertIn("hold (10-255)", out)

    def test_check_not_cosmetic(self):
        pack = self.make_pack(cosmetic="false")
        code, out = self.run_kit("check", str(pack))
        self.assertEqual(code, 1)
        self.assertIn("cosmetic = true", out)

    def test_strip_refuses_wrong_size(self):
        bad = self.root / "big.png"
        bad.write_bytes(rgba_png(13, 8, [(0, 0, 0, 0)] * 104))
        code, out = self.run_kit("strip", str(bad), "-o", str(self.root / "x.png"))
        self.assertEqual(code, 1)
        self.assertIn("12x8", out)

    def test_template_pack_checks(self):
        code, out = self.run_kit("check", str(REPO / "templates" / "banner-pack" / "pack"))
        self.assertEqual(code, 0, out)


if __name__ == "__main__":
    unittest.main()
