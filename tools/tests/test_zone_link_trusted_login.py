"""zone-link's trusted_login: the user login a zone sends its biller for a token login, and its vectors.

    python -m unittest discover -s tools/tests -v
"""

import sys
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "tools"))

import gen_zone_link_trusted_login as gen  # noqa: E402


class TrustedLogin(unittest.TestCase):
    def test_layout(self):
        raw = gen.login()
        self.assertEqual(len(raw), 86)
        self.assertEqual(raw[38:48], b"lantern-42")
        self.assertEqual(raw[78:82], bytes.fromhex("d4feffff"))  # -300 and its sign bits

    def test_passed(self):
        raw = gen.login(extra=b"\x01\x02")
        sent = gen.trusted_login(raw, True)
        self.assertEqual(sent[1], 0)
        self.assertEqual(sent[38:70], bytes(32))
        self.assertEqual(sent[80:82], b"\x54\x5a")
        self.assertEqual(sent[78:80], raw[78:80])
        keep = [i for i in range(len(raw)) if i != 1 and not 38 <= i < 70 and i not in (80, 81)]
        self.assertEqual([sent[i] for i in keep], [raw[i] for i in keep])

    def test_not_passed_never_carries_the_marker(self):
        self.assertEqual(gen.trusted_login(gen.login(), False), gen.login())
        self.assertEqual(gen.trusted_login(gen.login(high=0x5A54), False)[80:82], b"\xff\xff")
        self.assertEqual(gen.trusted_login(gen.login(tz=60, high=0x5A54), False)[80:82], b"\x00\x00")

    def test_malformed(self):
        self.assertIsNone(gen.trusted_login(gen.login()[:85], True))
        self.assertIsNone(gen.trusted_login(gen.login(type_byte=5), False))

    def test_cases_cover_each_rule(self):
        ids = {c["id"] for c in gen.cases()}
        for cid in ("trusted-passed", "trusted-passed-positive-timezone", "trusted-not-passed",
                    "trusted-not-passed-marker", "trusted-short", "trusted-wrong-type"):
            self.assertIn(cid, ids)


class UpToDate(unittest.TestCase):
    def test_vectors_match_the_generator(self):
        for path, text in gen.outputs().items():
            self.assertEqual(path.read_text(encoding="utf-8"), text,
                             f"{path.name} is out of date: run python3 tools/gen_zone_link_trusted_login.py")


if __name__ == "__main__":
    unittest.main()
