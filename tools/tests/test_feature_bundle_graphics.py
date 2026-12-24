"""The feature-bundle graphics-slot vectors (0.12.0, with 0.12.1's) are up to date, and every one of their hand-written answers
agrees with a reference reading of the page's rules, written here: the [[graphics_slot]] checks for each
parse_feature case; and for each check_feature case, steps 4 and 5 as graphics/ meets them (a link, the path rules,
file types, the 1 MiB limit, the count), steps 10 and 16 (missing and undeclared pictures, headers, sizes), or valid.
The zips themselves are checked to open with matching CRCs."""

import io
import json
import re
import struct
import sys
import tomllib
import unittest
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))
import gen_feature_bundle_graphics as gen  # noqa: E402

FIX = ROOT / "conformance" / "fixtures"


def stock_sheets():
    """Sheet name -> (width, height), read from pack-format's Stock sheets tables."""
    text = (ROOT / "spec" / "pack-format.md").read_text(encoding="utf-8")
    part = text[text.index("### Stock sheets"):text.index("### Compatibility gates")]
    sizes = {}
    for name, w, h in re.findall(r"`(\w+)` \| (\d+) × (\d+)", part):
        sizes[name] = (int(w), int(h))
    for lo, hi, w, h in re.findall(r"`ship(\d)` … `ship(\d)` \| (\d+) × (\d+)", part):
        for n in range(int(lo), int(hi) + 1):
            sizes[f"ship{n}"] = (int(w), int(h))
    return sizes


SHEETS = stock_sheets()
ID = re.compile(r"[a-z][a-z0-9_]{0,23}")
PATH_PART = re.compile(r"[a-z0-9._-]+")
ORDER = ["id", "label", "hint", "sheet", "object", "max_width", "max_height", "stock"]


def stock_ok(v):
    if len(v.encode()) > 128 or not v.startswith("graphics/"):
        return False
    parts = v.split("/")
    return (len(parts) == 2 and all(PATH_PART.fullmatch(p) and p not in (".", "..") for p in parts)
            and (v.endswith(".png") or v.endswith(".bmp")))


def check_slots(doc, has_module):
    """The [[graphics_slot]] check, written from the page: None, or (code, f, v)."""
    if "graphics_slot" not in doc:
        return None
    slots = doc["graphics_slot"]
    if not isinstance(slots, list):
        return ("bad_graphics_slot", "graphics_slot", "graphics_slot")
    if len(slots) > 16:
        return ("bad_graphics_slot", "graphics_slot", str(len(slots)))
    seen = {"id": set(), "sheet": set(), "object": set()}
    for n, s in enumerate(slots, 1):
        f = f"graphics_slot[{n}]"
        if not isinstance(s, dict):
            return ("bad_graphics_slot", "graphics_slot", str(n))

        def text(k, lo, hi, required):
            if k not in s:
                return k if required else None
            v = s[k]
            if not isinstance(v, str):
                return k
            if not lo <= len(v) <= hi:
                return v
            return None

        def whole(k, lo, hi):
            v = s[k]
            if isinstance(v, bool) or not isinstance(v, int):
                return k
            return None if lo <= v <= hi else str(v)

        if "id" not in s or not isinstance(s["id"], str):
            return ("bad_graphics_slot", f, "id")
        if not ID.fullmatch(s["id"]) or s["id"] in seen["id"]:
            return ("bad_graphics_slot", f, s["id"])
        seen["id"].add(s["id"])
        for k, lo, hi, req in (("label", 1, 48, True), ("hint", 1, 200, False)):
            bad = text(k, lo, hi, req)
            if bad is not None:
                return ("bad_graphics_slot", f, bad)
        if "sheet" not in s and "object" not in s:
            return ("bad_graphics_slot", f, "sheet")
        if "sheet" in s:
            v = s["sheet"]
            if not isinstance(v, str):
                return ("bad_graphics_slot", f, "sheet")
            if v not in SHEETS or v in seen["sheet"]:
                return ("bad_graphics_slot", f, v)
            seen["sheet"].add(v)
            if "object" in s:
                return ("bad_graphics_slot", f, "object")
        else:
            bad = whole("object", 0, 32767)
            if bad is not None or s["object"] in seen["object"]:
                return ("bad_graphics_slot", f, bad or str(s["object"]))
            seen["object"].add(s["object"])
            if not has_module:
                return ("bad_requires", f"{f}.object", None)
        for k in ("max_width", "max_height"):
            if "object" in s:
                if k not in s:
                    return ("bad_graphics_slot", f, k)
                bad = whole(k, 1, 2048)
                if bad is not None:
                    return ("bad_graphics_slot", f, bad)
            elif k in s:
                return ("bad_graphics_slot", f, k)
        if "stock" in s:
            v = s["stock"]
            if not isinstance(v, str):
                return ("bad_graphics_slot", f, "stock")
            if not stock_ok(v):
                return ("bad_graphics_slot", f, v)
        for k in s:
            if k not in ORDER:
                return ("bad_graphics_slot", f, k)
    return None


def picture_size(path, data):
    """(width, height) read from the header as the page says, or None."""
    if path.endswith(".png"):
        if len(data) < 24 or data[:8] != b"\x89PNG\r\n\x1a\n" or data[12:16] != b"IHDR":
            return None
        w, h = struct.unpack_from(">II", data, 16)
    else:
        if len(data) < 26 or data[:2] != b"BM" or struct.unpack_from("<I", data, 14)[0] < 40:
            return None
        w, h = struct.unpack_from("<ii", data, 18)
        if h == -2147483648:
            return None
        h = abs(h)
    return (w, h) if w >= 1 and h >= 1 else None


UNSAFE = ('{p} is not a valid bundle path: use relative paths with "/" and only lowercase letters, digits, ".", "_" '
          'and "-".')


def steps_4_and_5(z):
    """The archive checks before the manifest that graphics/ adds to, from the page and the zip rules: a link, the
    path rules, file types and the size limit in graphics/, then the count of files in graphics/. None, or
    (code, where, message)."""
    for i in z.infolist():
        p = i.filename
        if (i.external_attr >> 16) & 0xF000 == 0xA000:
            return ("symlink", p, f"{p} is a symbolic link; bundles may not contain links.")
        parts = p.split("/")
        if len(p.encode()) > 128 or not all(PATH_PART.fullmatch(q) and q not in (".", "..") for q in parts):
            return ("unsafe_path", p, UNSAFE.format(p=p))
        if parts[0] == "graphics":
            if len(parts) != 2 or not (p.endswith(".png") or p.endswith(".bmp")):
                return ("file_type", p, f"{p} has a file type bundles may not contain there.")
            if i.file_size > 1048576:
                return ("file_too_large", p, f"{p} is {i.file_size} bytes; it may be at most 1048576 bytes.")
    n = sum(1 for i in z.infolist() if i.filename.startswith("graphics/"))
    if n > 16:
        return ("too_many_files", "graphics/",
                f"The bundle has {n} files in graphics/; bundles may have at most 16 there.")
    return None


def slot_out(s):
    return {k: s.get(k) for k in ORDER}


class GraphicsVectors(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.text, cls.zips = gen.render()
        cls.cases = json.loads(cls.text)["cases"]

    def test_up_to_date(self):
        self.assertEqual(gen.OUT.read_text(encoding="utf-8"), self.text, "run python3 tools/gen_feature_bundle_graphics.py")
        for name, data in self.zips.items():
            self.assertEqual((FIX / "feature-bundle" / name).read_bytes(), data, name)

    def test_version_matches_page(self):
        page = (ROOT / "spec" / "feature-bundle.md").read_text(encoding="utf-8")
        m = re.search(r"\nversion: (\d+)\.(\d+)\.(\d+)\n", page)
        self.assertGreaterEqual(tuple(int(x) for x in m.groups()),
                                tuple(int(x) for x in gen.SPEC_VERSION.split(".")))
        self.assertEqual(json.loads(self.text)["spec_version"], "0.13.3")

    def test_sheet_table_read(self):
        self.assertEqual(SHEETS["flag"], (160, 32))
        self.assertEqual(SHEETS["icons"], (234, 144))
        self.assertEqual(SHEETS["ship5"], (360, 144))
        self.assertEqual(len(SHEETS), 43)

    def test_parse_answers_follow_the_rules(self):
        checked = 0
        for c in self.cases:
            if c["op"] != "parse_feature":
                continue
            doc = tomllib.loads(c["input"]["feature_toml"])
            got = check_slots(doc, doc.get("module") == "server/")
            exp = c["expect"]["ok"]
            with self.subTest(c["id"]):
                if exp["valid"]:
                    self.assertIsNone(got)
                    self.assertEqual(exp["feature"]["graphics_slots"],
                                     [slot_out(s) for s in doc.get("graphics_slot", [])])
                else:
                    code, f, v = got
                    self.assertEqual(exp["code"], code)
                    self.assertEqual(exp["where"], "graphics_slot")
                    if code == "bad_graphics_slot":
                        self.assertEqual(exp["message"], f'{f} "{v}" is not allowed in [[graphics_slot]].')
                    else:
                        self.assertEqual(exp["message"], f"{f} is only for a bundle with a module.")
                checked += 1
        self.assertGreaterEqual(checked, 45)

    def test_archive_answers_follow_the_rules(self):
        """For every archive: steps 4 and 5 as graphics/ meets them, then the step 10 and 16 checks, from the page."""
        checked = 0
        for c in self.cases:
            if c["op"] != "check_feature":
                continue
            exp = c["expect"]["ok"]
            name = c["input"]["archive_file"].split("/")[1]
            z = zipfile.ZipFile(io.BytesIO(self.zips[name]))
            got = steps_4_and_5(z)
            if got is not None:
                with self.subTest(c["id"]):
                    self.assertEqual((exp.get("code"), exp.get("where"), exp.get("message")), got)
                checked += 1
                continue
            files = {i.filename: z.read(i) for i in z.infolist()}
            doc = tomllib.loads(files["feature.toml"].decode())
            slots = doc.get("graphics_slot", [])
            for s in slots:
                if "stock" in s and s["stock"] not in files:
                    got = ("graphics_missing", s["stock"],
                           f'graphics_slot "{s["id"]}" names {s["stock"]}, but the bundle has no such file.')
                    break
            named = {s.get("stock") for s in slots}
            for p in files:
                if got is None and p.startswith("graphics/") and p not in named:
                    got = ("graphics_undeclared", p, f"{p} is in graphics/, but no graphics slot names it.")
            for s in slots:
                if got is not None or "stock" not in s:
                    continue
                p = s["stock"]
                size = picture_size(p, files[p])
                if size is None:
                    kind = "PNG" if p.endswith(".png") else "BMP"
                    got = ("graphics_image", p, f"{p} is not a {kind} image whose size can be read.")
                    break
                w, h = size
                if "sheet" in s:
                    W, H = SHEETS[s["sheet"]]
                    fits, d = (w, h) == (W, H), f"exactly {W}×{H}"
                else:
                    W, H = s["max_width"], s["max_height"]
                    fits, d = w <= W and h <= H, f"at most {W}×{H}"
                if not fits:
                    got = ("graphics_size", p, f'{p} is {w}×{h}; graphics_slot "{s["id"]}" takes {d}.')
                    break
            with self.subTest(c["id"]):
                if exp["valid"]:
                    self.assertIsNone(got)
                    self.assertEqual(exp["feature"]["graphics_slots"], [slot_out(s) for s in slots])
                else:
                    self.assertEqual((exp["code"], exp["where"], exp["message"]), got)
            checked += 1
        self.assertEqual(checked, sum(c["op"] == "check_feature" for c in self.cases))

    def test_zips_are_sound(self):
        """Every fixture opens, every entry's bytes match its CRC, and the oversize entry declares 1 MiB + 1."""
        for name, data in self.zips.items():
            with self.subTest(name):
                z = zipfile.ZipFile(io.BytesIO(data))
                self.assertIsNone(z.testzip())
        big = zipfile.ZipFile(io.BytesIO(self.zips["gs-file-too-large.feature.zip"]))
        self.assertEqual(big.getinfo("graphics/beacon.bmp").file_size, 1048577)
        self.assertLess(len(self.zips["gs-file-too-large.feature.zip"]), 16384)

    def test_pictures_decode(self):
        """The valid fixtures' pictures are real images: a PNG's stored stream inflates to its rows."""
        import zlib
        data = gen.png(160, 32)
        idat = data[data.index(b"IDAT") + 4:data.index(b"IEND") - 8]
        self.assertEqual(len(zlib.decompress(idat)), 161 * 32)
        self.assertEqual(picture_size("x.bmp", gen.bmp(40, -96)), (40, 96))
        self.assertEqual(picture_size("x.png", gen.png_head(0xFFFFFFFF, 8)), (4294967295, 8))
        self.assertIsNone(picture_size("x.bmp", gen.bmp_head(40, 8, -2147483648)))
        self.assertEqual(picture_size("x.bmp", gen.bmp_head(0xFFFFFFFF, 8, 8)), (8, 8))
        self.assertEqual(len(gen.bmp_head(40, 8, 8)), 26)
        self.assertEqual(len(gen.bmp(96, 96)), 54 + 96 * 96 * 3)

    def test_pinned_by_hand(self):
        """A few answers written out in full here, from the page's tables, independent of the generator."""
        by = {c["id"]: c["expect"]["ok"] for c in self.cases}
        self.assertEqual(by["parse-slots"]["feature"]["graphics_slots"], [
            {"id": "flag", "label": "Flag", "hint": "The flags on the map and on a carrier.", "sheet": "flag",
             "object": None, "max_width": None, "max_height": None, "stock": None},
            {"id": "beacon", "label": "Beacon", "hint": "The beacon the attackers push along the route.",
             "sheet": None, "object": 7000, "max_width": 96, "max_height": 96, "stock": "graphics/beacon.bmp"}])
        self.assertEqual(by["kind-both"]["message"],
                         'graphics_slot[1] "object" is not allowed in [[graphics_slot]].')
        self.assertEqual(by["too-many"]["message"], 'graphics_slot "17" is not allowed in [[graphics_slot]].')
        self.assertEqual(by["object-no-module"]["code"], "bad_requires")
        self.assertEqual(by["archive-sheet-size"]["message"],
                         'graphics/flag.png is 160×33; graphics_slot "flag" takes exactly 160×32.')
        self.assertTrue(by["archive-smaller-top-down"]["valid"])
        self.assertEqual(by["too-many-files"]["where"], "graphics/")


if __name__ == "__main__":
    unittest.main()
