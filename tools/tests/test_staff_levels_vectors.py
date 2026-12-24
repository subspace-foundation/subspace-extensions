"""The zone-link 0.28.0 staff-levels vectors are up to date, match the page's table, and agree with every
earlier who-may vector."""

import glob
import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import gen_zone_link_staff_levels as gen  # noqa: E402

# Step 7 on the active owned arena skyhall with every switch on, written out by hand from the page's
# "Who may use each op" table (A allowed, F forbidden), one column per op in gen.ARENA_OPS order:
# reads (3), arena_content, set_arena_settings, uploads (5), script reads (3), set_arena_script,
# remove_arena_script, enable, disable, wipe, install/settings/graphics/remove feature,
# arena_controls, privacy, restart, cancel, messages, list_bots, set_bots, add comod, remove comod (the co-mod removes
# themselves), revive (skyhall is active), suspend, transfer.
EXPECTED = {
    "owner":        "AAAAA" "AAAAA" "AAA" "AAAAA" "AAAA" "AAAAA" "AA" "AA" "FFF",
    "comod":        "AAAAA" "FFFFF" "AAA" "FFFFF" "FAAF" "AFAAA" "AA" "FA" "FFF",
    "zone-mod":     "AAAAA" "FFFFF" "AAA" "FFFFF" "FAAF" "AFAAA" "AA" "FF" "FFF",
    "zone-smod":    "AAAAA" "AAAAA" "AAA" "AAAAA" "AAAA" "AAAAA" "AA" "AA" "FFF",
    "zone-sysop":   "AAAAA" "AAAAA" "AAA" "AAAAA" "AAAA" "AAAAA" "AA" "AA" "AAA",
    "arena-mod":    "AAAAA" "FFFFF" "AAA" "FFFFF" "FAAF" "AFAAA" "AA" "FF" "FFF",
    "arena-smod":   "AAAAA" "AAAAA" "AAA" "AAAAA" "AAAA" "AAAAA" "AA" "AA" "FFF",
    "other-smod":   "FFFFF" "FFFFF" "FFF" "FFFFF" "FFFF" "FFFFF" "FF" "FF" "FFF",
    "plain":        "FFFFF" "FFFFF" "FFF" "FFFFF" "FFFF" "FFFFF" "FF" "FF" "FFF",
    "referee":      "FFFFF" "FFFFF" "FFF" "FFFFF" "FFFF" "FFFFF" "FF" "FF" "FFF",
    "arenastaff":   "AAAAA" "AAAAA" "AAA" "AAAAA" "FFFA" "AAAAA" "AA" "AA" "AAA",
    "featurestaff": "AAAFF" "FFFFF" "FFF" "FFFFF" "AAAA" "FFFFF" "FF" "FF" "FFF",
}


# Earlier cases refused `forbidden` because a change names a setting that is not an owner setting, after the
# who-may check passed. Listed by id so that no other forbidden case can turn allowed unnoticed.
NOT_OWNER_SETTING = {
    "arenas-owner-may.json:ow-settings-not-listed",
    "arenas-owner-may.json:ow-settings-forbidden-before-state",
    "arenas-owner-may.json:ow-settings-denied",
    "owner-scripts.json:oall-denied",
    "owner-scripts.json:oall-packs",
    "owner-scripts.json:oall-modules",
    "owner-scripts.json:oall-lua-modules",
    "owner-scripts.json:oall-lua-npc",
    "owner-scripts.json:oall-module-section",
    "owner-scripts.json:oall-module-section-second",
    "owner-scripts.json:oall-grants",
    "owner-scripts.json:oall-security",
    "owner-scripts.json:oall-policy",
    "owner-scripts.json:oall-features",
    "owner-scripts.json:oall-zonelink",
    "owner-scripts.json:oall-setting-text",
    "owner-scripts.json:oall-password",
    "owner-scripts.json:oall-secret",
    "owner-scripts.json:oall-token",
    "owner-scripts.json:oall-npc",
    "owner-scripts.json:oall-typed-locked",
    "owner-scripts.json:oall-not-first",
}


def answers(doc, actor):
    out = []
    for op, args in gen.ARENA_OPS:
        cid = gen.cid_of("may", actor, op, args, "skyhall")
        case = next(c for c in doc["cases"] if c["id"] == cid)
        out.append(case["expect"]["ok"]["answer"][0].upper())
    return "".join(out)


class StaffLevels(unittest.TestCase):
    def test_up_to_date(self):
        self.assertTrue(gen.OUT.exists(), "run python3 tools/gen_zone_link_staff_levels.py")
        self.assertEqual(gen.OUT.read_text(encoding="utf-8"), gen.render(),
                         "staff-levels.json is out of date: run python3 tools/gen_zone_link_staff_levels.py")

    def test_table(self):
        doc = json.loads(gen.render())
        for actor, want in EXPECTED.items():
            self.assertEqual(len(want), len(gen.ARENA_OPS))
            self.assertEqual(answers(doc, actor), want, actor)

    def test_earlier_vectors_agree(self):
        """Every earlier answer case that reaches step 7 gets the answer the 0.28.0 rules give, with its
        groups' capabilities as the effective groups: 0.27 zones answer as before."""
        early = {"unknown_op", "scope_denied", "unknown_binding", "bad_request", "not_found", "busy"}
        checked = 0
        for f in sorted(glob.glob(str(gen.VEC / "*.json"))):
            if f == str(gen.OUT):
                continue
            for c in json.loads(Path(f).read_text(encoding="utf-8"))["cases"]:
                if c["op"] != "answer":
                    continue
                inp, req = c["input"], c["input"]["request"]
                if req.get("type") != "req" or req["op"] not in gen.ALL_OPS or req["op"] == "my_rights":
                    continue
                ok = c["expect"].get("ok")
                frames = ok.get("frames", [ok]) if isinstance(ok, dict) else []
                res = next((x for x in frames if x.get("type") == "res"), None)
                if res is None:
                    continue
                code = res["error"]["code"] if "error" in res else None
                if code in early:
                    continue
                player = inp["bindings"][req["binding"]].lower()
                defs, staff = {}, {"global": None, "arenas": {}}
                groups = inp.get("groups", {}).get(player)
                if groups:
                    defs["zone"] = {"level": "default", "capabilities": groups["global"]}
                    staff["global"] = "zone"
                    for arena, held in groups.get("arenas", {}).items():
                        # An unranked 0.27 group is default, as the zone-wide one here: a tie at
                        # best, so the arena group's capabilities count only because every group's do.
                        defs["in " + arena] = {"level": "default", "capabilities": held}
                        staff["arenas"][arena] = "in " + arena
                got = gen.may({"group_defs": defs, "staff": staff, "records": inp.get("records", []),
                               "player": player, "op": req["op"], "args": req.get("args", {}),
                               "policy": inp.get("policy", {}), "owner_may": inp.get("owner_may", "none"),
                               "owner_list": inp.get("owner_list", [])})
                want = code if code in ("forbidden", "owner_route_removed") else "allowed"
                if f"{Path(f).name}:{c['id']}" in NOT_OWNER_SETTING:
                    want = "allowed"  # step 7 lets it through; the change is refused as not an owner setting
                self.assertEqual(got, want, f"{Path(f).name} {c['id']}")
                checked += 1
        self.assertGreater(checked, 700)

    def test_version(self):
        self.assertEqual(json.loads(gen.render())["spec_version"], "0.43.0")

    def test_base_names(self):
        # Written by hand from Scopes (0.28.1).
        self.assertEqual([gen.base_name(n) for n in ("duel", "duel2", "duel12", "0", "1", "(public)")],
                         ["duel", "duel", "duel", "(public)", "(public)", "(public)"])
        cases = {c["id"]: c for c in json.loads(gen.render())["cases"]}
        listed = [a["arena"] for a in cases["rights-staff-base-names"]["expect"]["ok"]["arenas"]]
        self.assertEqual(listed, ["(public)", "duel"])
        want = {
            "may-base-copy-keeper-get-settings-duel2": "allowed",
            "may-base-copy-keeper-set-arena-map-duel2": "allowed",
            "may-base-copy-keeper-get-settings-1": "allowed",
            "may-base-copy-keeper-set-arena-map-1": "forbidden",
            "may-base-copy-only-get-settings-duel2": "forbidden",
            "may-base-copy-only-get-settings-1": "forbidden",
        }
        for cid, answer in want.items():
            self.assertEqual(cases[cid]["expect"]["ok"]["answer"], answer, cid)


if __name__ == "__main__":
    unittest.main()
