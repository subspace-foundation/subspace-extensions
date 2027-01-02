"""PACK_LOCATION and pack_http: extension-packet 0.21.0.

The generator is the source of pack-location.json; these tests check it and the hand-written decode and
encode cases against the page from the other side: the worked examples, the decoder over every case that
names the message, and the page's front matter and tables.
"""

import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import gen_extension_packet_pack_location as pl  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
EP = ROOT / "spec" / "extension-packet.md"
PF = ROOT / "spec" / "pack-format.md"
DECODE = ROOT / "conformance" / "vectors" / "extension-packet" / "decode.json"
ENCODE = ROOT / "conformance" / "vectors" / "extension-packet" / "encode.json"


def example_bytes(page: str, start_marker: str) -> bytes:
    """The hex of a worked example, from its header line to the closing fence: on each line, the groups of
    hex words between double spaces, up to the first group that is not hex (the comment)."""
    start = page.index(start_marker)
    block = page[start:page.index("```", start)]
    words = []
    for line in block.splitlines():
        for part in line.split("  "):
            ws = part.split()
            if not ws or not all(w == "×" or all(ch in "0123456789abcdef" for ch in w) for w in ws):
                break
            words += ws
    out = bytearray()
    i = 0
    while i < len(words):
        w = words[i]
        if i + 2 < len(words) and words[i + 1] == "×":
            out += bytes.fromhex(w) * int(words[i + 2])  # "11 × 32"
            i += 3
            continue
        out += bytes.fromhex(w)
        i += 1
    return bytes(out)


class PackLocation(unittest.TestCase):
    def test_up_to_date(self):
        for path, text in pl.outputs().items():
            self.assertTrue(path.exists(), "run python3 tools/gen_extension_packet_pack_location.py")
            self.assertEqual(path.read_text(encoding="utf-8"), text,
                             f"{path.name} is out of date: run python3 tools/gen_extension_packet_pack_location.py")

    def test_worked_examples(self):
        page = EP.read_text(encoding="utf-8")
        data = example_bytes(page, "40 01 22 00 ff ff 48 00")
        self.assertEqual(data, pl.location(bytes([0x11]) * 32, 6, pl.URL))
        self.assertEqual(pl.decode(data), (pl.MSG, {"sha256_hex": "11" * 32, "size": 6, "url": pl.URL}))
        data = example_bytes(page, "40 01 03 00 ff ff 21 00")
        self.assertEqual(pl.decode(data)[1], {"sha256_hex": "11" * 32, "no_location": True})

    def test_decode_cases(self):
        """Every decode case for PACK_LOCATION or PACK_WANT agrees with the decoder here."""
        doc = json.loads(DECODE.read_text(encoding="utf-8"))
        seen = 0
        for c in doc["cases"]:
            data = bytes.fromhex(c["input"]["bytes_hex"])
            if len(data) < 3 or data[2] not in (pl.MSG, pl.PACK_WANT) or c["input"]["via"] != "datagram":
                continue
            with self.subTest(c["id"]):
                seen += 1
                try:
                    _, body = pl.decode(data, c["input"].get("max_frame", 480))
                except pl.Bad as e:
                    self.assertEqual(c["expect"], {"error": e.error})
                    continue
                self.assertEqual(c["expect"]["ok"]["body"], body)
        self.assertGreaterEqual(seen, 28)

    def test_encode_cases(self):
        doc = json.loads(ENCODE.read_text(encoding="utf-8"))
        seen = 0
        for c in doc["cases"]:
            fr = c["input"]["frame"]
            if fr["msg"] not in ("pack_location", "pack_want"):
                continue
            with self.subTest(c["id"]):
                seen += 1
                b = fr["body"]
                sha = bytes.fromhex(b["sha256_hex"])
                if fr["msg"] == "pack_want":
                    want = pl.want(sha, 1 if b.get("no_location") else None)
                    self.assertEqual(c["expect"], {"ok": {"bytes_hex": want.hex()}})
                elif pl.url_ok(b["url"].encode("latin-1")) and 1 <= b["size"] <= pl.MAX_SIZE:
                    self.assertEqual(c["expect"], {"ok": {"bytes_hex": pl.location(sha, b["size"], b["url"]).hex()}})
                else:
                    self.assertEqual(c["expect"], {"error": "malformed"})
        self.assertEqual(seen, 4)

    def test_url_rules(self):
        ok = ["https://a.b", "https://mirror.example.org:1/x", "https://mirror.example.org:65535?q=1",
              "https://" + "a" * 253 + "/"]
        bad = ["https://", "http://mirror.example.org/", "https://u@mirror.example.org/",
               "https://mirror.example.org/#f", "https://mirror.example.org:65536/", "https://mirror.example.org:01/",
               "https://mirror.example.org:/", "https://:443/", "https://" + "a" * 254 + "/",
               "https://mirror.example.org/\x7f", "https://mirror.example.org/ x"]
        for u in ok:
            self.assertTrue(pl.url_ok(u.encode("latin-1"), 2048), u)
        for u in bad:
            self.assertFalse(pl.url_ok(u.encode("latin-1"), 2048), u)
        self.assertFalse(pl.url_ok(("https://a.b/" + "c" * 389).encode()))  # 401 bytes
        self.assertTrue(pl.url_ok(("https://a.b/" + "c" * 388).encode()))  # 400 bytes

    def test_largest_frame_fits(self):
        """The page's limits keep the largest PACK_LOCATION within the 480-byte frame limit."""
        self.assertLessEqual(len(pl.location(bytes(32), pl.MAX_SIZE, "https://a.b/" + "c" * 388)), 480)

    def test_pages(self):
        ep = EP.read_text(encoding="utf-8")
        ops = ep.split("\n", 6)[5]
        self.assertTrue(ops.startswith("ops: ["))
        self.assertIn("pack_location", ops[len("ops: ["):-1].split(", "))
        self.assertIn("version: 0.21.0", ep.split("\n", 6)[3])
        self.assertIn("| `0x14` | `pack_http` | none |", ep)
        self.assertIn("| `0x22` | `PACK_LOCATION` | S2C | yes |", ep)
        self.assertIn("#### Mirror URLs", ep)
        self.assertIn("version: 0.19.0", PF.read_text(encoding="utf-8").split("\n", 6)[3])
        self.assertEqual(json.loads(pl.OUT.read_text(encoding="utf-8"))["spec_version"], "0.21.0")


if __name__ == "__main__":
    unittest.main()
