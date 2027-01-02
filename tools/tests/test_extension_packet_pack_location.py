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
        data = example_bytes(page, "40 01 23 00 ff ff 20 00")
        self.assertEqual(pl.decode(data), (pl.PACK_HAVE, {"sha256_hex": "11" * 32}))

    def test_decode_cases(self):
        """Every decode case for PACK_LOCATION, PACK_HAVE or PACK_WANT agrees with the decoder here."""
        doc = json.loads(DECODE.read_text(encoding="utf-8"))
        seen = 0
        for c in doc["cases"]:
            data = bytes.fromhex(c["input"]["bytes_hex"])
            if len(data) < 3 or data[2] not in (pl.MSG, pl.PACK_WANT, pl.PACK_HAVE) or c["input"]["via"] != "datagram":
                continue
            with self.subTest(c["id"]):
                seen += 1
                try:
                    _, body = pl.decode(data, c["input"].get("max_frame", 480))
                except pl.Bad as e:
                    self.assertEqual(c["expect"], {"error": e.error})
                    continue
                self.assertEqual(c["expect"]["ok"]["body"], body)
        self.assertGreaterEqual(seen, 33)

    def test_encode_cases(self):
        doc = json.loads(ENCODE.read_text(encoding="utf-8"))
        seen = 0
        for c in doc["cases"]:
            fr = c["input"]["frame"]
            if fr["msg"] not in ("pack_location", "pack_want", "pack_have"):
                continue
            with self.subTest(c["id"]):
                seen += 1
                b = fr["body"]
                sha = bytes.fromhex(b["sha256_hex"])
                if fr["msg"] == "pack_have":
                    self.assertEqual(c["expect"], {"ok": {"bytes_hex": pl.have(sha).hex()}})
                elif fr["msg"] == "pack_want":
                    want = pl.want(sha, 1 if b.get("no_location") else None)
                    self.assertEqual(c["expect"], {"ok": {"bytes_hex": want.hex()}})
                elif pl.url_ok(b["url"].encode("latin-1")) and 1 <= b["size"] <= pl.MAX_SIZE:
                    self.assertEqual(c["expect"], {"ok": {"bytes_hex": pl.location(sha, b["size"], b["url"]).hex()}})
                else:
                    self.assertEqual(c["expect"], {"error": "malformed"})
        self.assertEqual(seen, 5)

    def test_redirect_cases_name_their_client(self):
        """Every case with redirects says which kind of client it is for; only cases without redirects hold for
        every kind."""
        doc = json.loads(pl.OUT.read_text(encoding="utf-8"))
        kinds = set()
        for c in doc["cases"]:
            fetch = c["input"].get("fetch")
            if fetch and fetch["redirects"]:
                self.assertIn(c["input"].get("client"), ("native", "browser", "no_redirects"), c["id"])
                kinds.add(c["input"]["client"])
        self.assertEqual(kinds, {"native", "browser", "no_redirects"})

    def test_mirror_hold(self):
        """The server's side over the page's rules: PACK_HAVE counts only after PACK_LOCATION, the hold lasts
        150 seconds from the last PACK_LOCATION, and the fallback request ends it."""
        doc = json.loads(pl.HOLD_OUT.read_text(encoding="utf-8"))
        got = {c["id"]: c["expect"]["ok"] for c in doc["cases"]}
        self.assertEqual(got["mirror-hold-have"], {"held": True, "waiting": False})
        self.assertEqual(got["mirror-hold-waiting"], {"held": False, "waiting": True})
        self.assertEqual(got["mirror-hold-expired"], {"held": False, "waiting": False})
        self.assertEqual(got["mirror-hold-restarts"], {"held": False, "waiting": True})
        self.assertFalse(got["mirror-hold-location-alone"]["held"])
        self.assertFalse(got["mirror-hold-have-unasked"]["held"])
        self.assertFalse(got["mirror-hold-have-other-hash"]["held"])
        self.assertFalse(got["mirror-hold-not-granted"]["held"])
        self.assertEqual(got["mirror-hold-fallback"], {"held": False, "waiting": False})
        self.assertTrue(got["mirror-hold-fallback-blob"]["held"])

    def test_capability_vectors(self):
        """pack_http (0x14) is offered, refused with a value, granted and checked, as every capability is."""
        ids = set()
        for name in ("decode.json", "encode.json", "handshake.json"):
            doc = json.loads((DECODE.parent / name).read_text(encoding="utf-8"))
            self.assertEqual(doc["spec_version"], "0.21.0", name)
            ids |= {c["id"] for c in doc["cases"]}
        for cid in ("decode-caps-pack-http", "decode-caps-pack-http-with-value", "decode-caps-ack-pack-http",
                    "encode-caps-pack-http", "check-ack-grants-pack-http", "check-ack-pack-http-not-offered"):
            self.assertIn(cid, ids)
        cases = {}
        for name in ("decode.json", "encode.json", "handshake.json"):
            doc = json.loads((DECODE.parent / name).read_text(encoding="utf-8"))
            cases |= {c["id"]: c for c in doc["cases"]}
        # CAPS: ext_protocol 1, api_version 1, one capability, 0x14 with no value, no packs
        caps = "40010100ffff0600010101140000"
        # CAPS_ACK: ext_protocol 1, one capability, 0x14 with no value, no packs
        ack = "40010200ffff05000101140000"
        c = cases["decode-caps-pack-http"]
        self.assertEqual(c["input"]["bytes_hex"], caps)
        self.assertEqual(c["expect"]["ok"]["body"]["caps"], {"pack_http": True})
        # the same CAPS with a one-byte value for 0x14, which has none
        c = cases["decode-caps-pack-http-with-value"]
        self.assertEqual(c["input"]["bytes_hex"], "40010100ffff070001010114010000")
        self.assertEqual(c["expect"], {"error": "malformed"})
        c = cases["decode-caps-ack-pack-http"]
        self.assertEqual(c["input"]["bytes_hex"], ack)
        self.assertEqual(c["expect"]["ok"]["body"]["caps"], {"pack_http": True})
        c = cases["encode-caps-pack-http"]
        self.assertEqual(c["input"]["frame"]["body"]["caps"],
                         {"pack_http": True})
        self.assertEqual(c["expect"]["ok"]["bytes_hex"], caps)
        c = cases["check-ack-grants-pack-http"]
        self.assertEqual((c["input"]["caps_hex"], c["input"]["ack_hex"]), (caps, ack))
        self.assertEqual(c["expect"]["ok"]["caps"], {"pack_http": True})
        # a CAPS offering positions_ext (0x01) only, answered by the same CAPS_ACK
        c = cases["check-ack-pack-http-not-offered"]
        self.assertEqual((c["input"]["caps_hex"], c["input"]["ack_hex"]), ("40010100ffff0600010101010000", ack))
        self.assertEqual(c["expect"], {"error": "not_offered"})

    def test_store_sends_have(self):
        doc = json.loads(pl.OUT.read_text(encoding="utf-8"))
        for c in doc["cases"]:
            ok = c["expect"]["ok"]
            if ok["action"] == "store":
                self.assertEqual(ok["have_hex"], pl.have(pl.ZSHA).hex(), c["id"])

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
        self.assertIn("mirror_hold", ops[len("ops: ["):-1].split(", "))
        self.assertIn("| `0x23` | `PACK_HAVE` | C2S | yes |", ep)
        self.assertIn("**150 seconds**", ep)
        self.assertIn("**120 seconds**", PF.read_text(encoding="utf-8"))
        self.assertEqual(json.loads(pl.HOLD_OUT.read_text(encoding="utf-8"))["spec_version"], "0.21.0")
        self.assertIn("version: 0.21.1", ep.split("\n", 6)[3])
        # the same wording as pack-format: MAY give up on a stall, gives up at 120 s
        self.assertIn("A client MAY give up on a fetch that\nhas stopped making progress", ep)
        self.assertIn("and gives up on any fetch still unfinished\n**120 seconds**", ep)
        self.assertIn("| `0x14` | `pack_http` | none |", ep)
        self.assertIn("| `0x22` | `PACK_LOCATION` | S2C | yes |", ep)
        self.assertIn("#### Mirror URLs", ep)
        self.assertIn("version: 0.19.1", PF.read_text(encoding="utf-8").split("\n", 6)[3])
        # one wording for the fetch limits: MAY give up on a stall, as the page says it gives up at 120 s
        self.assertIn("It MAY also give up on a\n     fetch that has stopped making progress", PF.read_text(encoding="utf-8"))
        self.assertEqual(json.loads(pl.OUT.read_text(encoding="utf-8"))["spec_version"], "0.21.0")


if __name__ == "__main__":
    unittest.main()
