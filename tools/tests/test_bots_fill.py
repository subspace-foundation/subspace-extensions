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
        self.assertIn("\nversion: 0.5.1\n", page)
        self.assertIn(", fill]", page.split("\n", 6)[5])
        self.assertEqual(json.loads((VEC / "room.json").read_text(encoding="utf-8"))["spec_version"], "0.5.1")
        for name in ("fill.json", "messages.json"):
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
        """Each fill case, from the page's side: the added bots are placed as who_plays places them; every fill
        bot still there, in any state, and every one added fits the limits with added bots first; no team fields
        more than it wants; an arena with filling off or no pilot adds or takes back none; only playing ones step
        aside, only leaving ones go back; a playing one is taken out at once only when every leaving one is too;
        a team keeps its earliest; a team adds none while it has a leaving one left; none changes team."""
        for c in cases("fill.json"):
            i, r = c["input"], c["expect"]["ok"]
            with self.subTest(c["id"]):
                self.assertEqual({"play": r["play"], "wait": r["wait"]},
                                 g.who_plays(i["matches"], i["pilots"], i["bots"]))
                fbs = i["fill_bots"]
                names = [f["name"] for f in fbs]
                state = {f["name"]: f["state"] for f in fbs}
                for key in ("leave", "back", "remove"):
                    self.assertEqual(r[key], [n for n in names if n in r[key]], f"{key} in the order added")
                self.assertFalse(set(r["leave"]) & set(r["back"]) or set(r["leave"]) & set(r["remove"])
                                 or set(r["back"]) & set(r["remove"]))
                self.assertTrue(all(state[n] == "playing" for n in r["leave"]))
                self.assertTrue(all(state[n] == "leaving" for n in r["back"]))
                if any(state[n] == "playing" for n in r["remove"]):
                    self.assertTrue(all(n in r["remove"] for n in names if state[n] == "leaving"),
                                    "leaving ones are taken out first")
                held = len(fbs) - len(r["remove"]) + sum(r["add"].values())
                bots = len(i["bots"])
                if r["add"]:
                    self.assertLessEqual(bots + held, i["arena_limit"])
                    self.assertLessEqual(i["zone_other"] + bots + held, i["zone_limit"])
                if r["remove"]:
                    self.assertLessEqual(bots + held, max(bots, i["arena_limit"]))
                if not i["fill_teams"] or not sum(i["pilots"].values()):
                    self.assertEqual((r["fill"], r["add"], r["back"]), ({}, {}, []))
                for team, n in r["fill"].items():
                    playing = sum(1 for b in i["bots"] if str(b["team"]) == team and b["name"] in r["play"])
                    self.assertLessEqual(n, i["matches"][team] - i["pilots"].get(team, 0) - playing)
                fields = {}
                for team in {str(f["team"]) for f in fbs} | set(r["add"]):
                    mine = [f["name"] for f in fbs if str(f["team"]) == team]
                    active = [n for n in mine if state[n] != "leaving"]
                    kept = [n for n in active if n not in r["leave"] and n not in r["remove"]]
                    dropped = [n for n in active if n not in kept]
                    if kept and dropped:
                        self.assertLess(names.index(kept[-1]), names.index(dropped[0]), "the latest goes first")
                    if r["add"].get(team):
                        self.assertTrue(all(n in r["back"] or n in r["remove"] for n in mine
                                            if state[n] == "leaving"), "a leaving one goes back first")
                    n = len(kept) + sum(1 for x in mine if x in r["back"]) + r["add"].get(team, 0)
                    if n:
                        fields[team] = n
                self.assertEqual(fields, r["fill"], "fill bots never change team")


if __name__ == "__main__":
    unittest.main()
