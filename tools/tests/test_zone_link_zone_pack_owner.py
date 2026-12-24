"""zone-link 0.41.0's owner zone pack vectors are up to date, agree with configure_zone_pack, and cover the rules.

    python -m unittest discover -s tools/tests -v
"""

import json
import re
import sys
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "tools"))

import gen_zone_link_zone_pack_owner as gen  # noqa: E402

VEC = REPO / "conformance" / "vectors" / "zone-link"


class ZonePackOwner(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cases = {c["id"]: c for c in gen.cases()}

    def frame(self, cid):
        return self.cases[cid]["expect"]["ok"]["frames"][0]

    def test_up_to_date(self):
        for path, text in gen.outputs().items():
            self.assertEqual(path.read_text(encoding="utf-8"), text,
                             f"{path.name} is out of date: run python3 tools/gen_zone_link_zone_pack_owner.py")

    def test_write_matches_configure(self):
        # An owner's write gives the same changes, values and stores as configure_zone_pack for that arena.
        ok = self.frame("zone-packs-owner-set")["ok"]
        self.assertEqual(ok["changes"], gen.CHANGES)
        after = self.cases["zone-packs-owner-set"]["expect"]["ok"]["after"]
        self.assertEqual(after["zone_packs"], gen.CONFIGURE["expect"]["ok"]["after"]["zone_packs"])
        for arena, packs in gen.CONFIGURE["expect"]["ok"]["after"]["stores"].items():
            self.assertEqual(after["stores"][arena], packs)
        hud = next(p for p in after["zone_packs"] if p["pack_id"] == gen.HUD)
        self.assertEqual(ok["pack"]["arena"], hud["settings"]["duel"])
        self.assertEqual(ok["pack"]["zone"], hud["settings"]["zone"])

    def test_write_event_and_audit(self):
        for cid, by in (("zone-packs-owner-set", "duel owner"), ("zone-packs-owner-set-comod", "duel comod"),
                        ("zone-packs-owner-set-staff", "zone mod")):
            e = self.cases[cid]["expect"]["ok"]
            ev = e["frames"][1]["event"]
            self.assertEqual((ev["kind"], ev["by"], ev["owner"]), ("changed", by, "duel owner"), cid)
            self.assertEqual(ev["change"]["what"], "zone_pack")
            self.assertEqual(ev["change"]["settings"], self.cases[cid]["input"]["request"]["args"]["settings"])
            self.assertEqual(e["after"]["events"], [ev])
            self.assertEqual([a["result"] for a in e["after"]["audit"]], ["done"])

    def test_refusals_change_nothing(self):
        before = gen.STORES_BEFORE
        for cid, c in self.cases.items():
            e = c["expect"]["ok"]
            if "error" in e["frames"][0] or e["frames"][0]["ok"].get("dry_run") or c["section"] == "arena_zone_packs":
                self.assertEqual(e["after"]["stores"], before, cid)
                self.assertEqual(e["after"].get("events", []), [], cid)

    def test_codes(self):
        want = {"zone-packs-owner-other-arena": "forbidden", "zone-packs-owner-zone-target": "forbidden",
                "zone-packs-owner-switch-off": "forbidden", "zone-packs-owner-switch-off-staff": "forbidden",
                "zone-packs-owner-dry-run-switch-off": "forbidden", "zone-packs-owner-suspended": "wrong_state",
                "zone-packs-owner-per-minute": "limit_reached", "zone-packs-owner-blocked": "blocked",
                "zone-packs-owner-no-such-pack": "no_such_pack", "zone-packs-owner-bad-settings": "bad_settings",
                "zone-packs-owner-two-spellings": "bad_request", "zone-packs-owner-read-forbidden": "forbidden"}
        for cid, code in want.items():
            self.assertEqual(self.frame(cid)["error"]["code"], code, cid)
        # Only bad_settings reaches the audit log among the refusals.
        for cid in want:
            audit = self.cases[cid]["expect"]["ok"]["after"]["audit"]
            self.assertEqual(len(audit), 1 if cid == "zone-packs-owner-bad-settings" else 0, cid)

    def test_dry_run_lists_what_bad_settings_would(self):
        dry = self.frame("zone-packs-owner-dry-run")["ok"]
        bad = self.frame("zone-packs-owner-bad-settings")["error"]
        self.assertEqual(dry["refused"], bad["settings"])
        named = {p["key"] for p in dry["refused"]}
        self.assertTrue(all(ch["key"] not in named for ch in dry["changes"]))

    def test_read_leaves_out_packs_without_a_look(self):
        packs = self.frame("zone-packs-owner-read")["ok"]["packs"]
        self.assertEqual([p["pack_id"] for p in packs], [gen.HUD])
        self.assertFalse(packs[0]["feature"])
        self.assertEqual(self.frame("zone-packs-owner-read-switch-off"), self.frame("zone-packs-owner-read"))


class ZoneInfoOps(unittest.TestCase):
    def test_every_zone_info_list_has_the_new_ops_in_place(self):
        page = (REPO / "spec" / "zone-link.md").read_text(encoding="utf-8")
        self.assertIn("`ops` in `zone_info` is the fifty-eight ops", page)
        seen = 0
        for f in sorted(VEC.glob("*.json")):
            for m in re.finditer(r'"set_arena_feature_graphics",\s*("[a-z_]+"),\s*("[a-z_]+")',
                                 f.read_text(encoding="utf-8")):
                self.assertEqual((m.group(1), m.group(2)), ('"arena_zone_packs"', '"set_arena_zone_pack"'), f.name)
                seen += 1
        self.assertGreaterEqual(seen, 18)


if __name__ == "__main__":
    unittest.main()
