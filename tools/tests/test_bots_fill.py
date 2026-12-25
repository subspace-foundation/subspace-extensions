"""bots 0.5.0, filling teams: fill.json is up to date, and the reference model and LIST codec in
tools/gen_bots_fill.py agree with every LIST, room and who_plays case already in the vectors and with the
page's LIST example. The fill cases are also checked against the page's rules from the other side."""

import json
import re
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import gen_bots_fill as g  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
VEC = ROOT / "conformance" / "vectors" / "bots"
PAGE = ROOT / "spec" / "bots.md"


def cases(name):
    return json.loads((VEC / name).read_text(encoding="utf-8"))["cases"]


class BotsFill(unittest.TestCase):
    def test_up_to_date(self):
        for path, text in g.outputs().items():
            self.assertEqual(path.read_text(encoding="utf-8"), text, "run python3 tools/gen_bots_fill.py")

    def test_versions(self):
        page = PAGE.read_text(encoding="utf-8")
        self.assertIn("\nversion: 0.5.0\n", page)
        self.assertIn(", fill]", page.split("\n", 6)[5])
        for name in ("fill.json", "messages.json", "room.json"):
            self.assertEqual(json.loads((VEC / name).read_text(encoding="utf-8"))["spec_version"], "0.5.0")

    def test_list_cases(self):
        """Every LIST decode and encode case agrees with the reference codec."""
        checked = 0
        for c in cases("messages.json"):
            if c["section"] != "list-s2c-0x10" or c["id"].startswith(("decode-list-req", "encode-list-req")):
                continue
            with self.subTest(c["id"]):
                try:
                    if c["op"] == "decode":
                        got = {"ok": g.decode_list(bytes.fromhex(c["input"]["payload_hex"]))}
                    else:
                        got = {"ok": {"payload_hex": g.encode_list(c["input"]["message"]).hex()}}
                except g.Bad as e:
                    got = {"error": str(e)}
                self.assertEqual(got, c["expect"])
                checked += 1
        self.assertGreater(checked, 50)

    def test_page_example(self):
        """The page's LIST example with a fill bot decodes as it says."""
        page = PAGE.read_text(encoding="utf-8")
        start = page.index("10 09 08 02")
        lines = page[start:].splitlines()[:2]
        hexs = "".join(w for line in lines for w in line.split() if re.fullmatch(r"[0-9a-f]{2}", w))
        data = bytes.fromhex(hexs)
        got = g.decode_list(data)
        self.assertTrue(got["fill_teams"] and got["manage"])
        self.assertEqual([(b["name"], b["fill"]) for b in got["bots"]], [("Sparrow", False), ("Bot1", True)])
        self.assertEqual(got["matches"], [{"team": 1, "size": 2}])
        self.assertEqual(len(data), len(hexs) // 2)

    def test_largest_list_fits(self):
        """The largest LIST is 472 bytes: with the 8-byte frame header, exactly the 480-byte frame limit."""
        full = next(c for c in cases("messages.json") if c["id"] == "decode-list-full-fill")
        self.assertEqual(len(bytes.fromhex(full["input"]["payload_hex"])) + 8, 480)

    def test_room_and_who_plays(self):
        for c in cases("room.json"):
            with self.subTest(c["id"]):
                self.assertEqual({"ok": g.room(c["input"])}, c["expect"])
        for c in cases("who-plays.json"):
            with self.subTest(c["id"]):
                i = c["input"]
                self.assertEqual({"ok": g.who_plays(i["matches"], i["pilots"], i["bots"])}, c["expect"])

    def test_fill_rules(self):
        """Each fill case, from the page's side: the limits hold with added bots first; no team has more than it
        wants; only existing fill bots are removed, the latest of a team first; none changes team; an arena
        with filling off or no pilot has none; and the added bots are placed as who_plays places them."""
        for c in cases("fill.json"):
            i, r = c["input"], c["expect"]["ok"]
            with self.subTest(c["id"]):
                self.assertEqual({"play": r["play"], "wait": r["wait"]},
                                 g.who_plays(i["matches"], i["pilots"], i["bots"]))
                total = sum(r["fill"].values())
                self.assertLessEqual(len(i["bots"]) + total, max(len(i["bots"]), i["arena_limit"]))
                self.assertLessEqual(i["zone_other"] + len(i["bots"]) + total,
                                     max(i["zone_other"] + len(i["bots"]), i["zone_limit"]))
                if not i["fill_teams"] or not sum(i["pilots"].values()):
                    self.assertEqual(r["fill"], {})
                for team, n in r["fill"].items():
                    size = i["matches"][team]
                    playing = sum(1 for b in i["bots"] if str(b["team"]) == team and b["name"] in r["play"])
                    self.assertLessEqual(n, size - i["pilots"].get(team, 0) - playing)
                names = [f["name"] for f in i["fill_bots"]]
                self.assertTrue(set(r["remove"]) <= set(names))
                self.assertEqual(r["remove"], [n for n in names if n in r["remove"]])
                for f in i["fill_bots"]:
                    team = str(f["team"])
                    kept = [x["name"] for x in i["fill_bots"] if str(x["team"]) == team and x["name"] not in r["remove"]]
                    gone = [x["name"] for x in i["fill_bots"] if str(x["team"]) == team and x["name"] in r["remove"]]
                    if kept and gone:
                        self.assertLess(names.index(kept[-1]), names.index(gone[0]), "the latest goes first")
                after = {}
                for f in i["fill_bots"]:
                    if f["name"] not in r["remove"]:
                        after[str(f["team"])] = after.get(str(f["team"]), 0) + 1
                for team, n in r["add"].items():
                    after[team] = after.get(team, 0) + n
                self.assertEqual(after, r["fill"], "fill bots never change team")


if __name__ == "__main__":
    unittest.main()
