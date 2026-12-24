"""The lua-server-api 0.14.0 map-object vectors are up to date, cover their codes, and never record an effect the
page forbids: every recorded lvz effect is for one of the host's objects, for the arena or a player the host lists,
at a position in range."""

import json
import re
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))
import gen_lua_server_api_lvz as gen  # noqa: E402

REFUSALS = {"undeclared", "clash", "unknown", "quota"}
KINDS = {"lvz_show", "lvz_hide", "lvz_move"}


def effects(case):
    ok = case["expect"]["ok"]
    out = list(ok["load"].get("effects", []))
    for s in ok["steps"]:
        out += s.get("effects", [])
    return out


class LuaServerApiLvz(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.text = gen.render()
        cls.cases = json.loads(cls.text)["cases"]

    def test_up_to_date(self):
        self.assertTrue(gen.OUT.exists(), "run python3 tools/gen_lua_server_api_lvz.py")
        self.assertEqual(gen.OUT.read_text(encoding="utf-8"), self.text, "lvz.json is out of date: run python3 tools/gen_lua_server_api_lvz.py")

    def test_version_matches_page(self):
        """The vectors are written at SPEC_VERSION, and the page is at that version or a later one that keeps them."""
        page = (ROOT / "spec" / "lua-server-api.md").read_text(encoding="utf-8")
        m = re.search(r"\nversion: (\d+)\.(\d+)\.(\d+)\n", page)
        self.assertIsNotNone(m)
        self.assertGreaterEqual(tuple(int(x) for x in m.groups()),
                                tuple(int(x) for x in gen.SPEC_VERSION.split(".")))

    def test_refusals_covered(self):
        for code in REFUSALS:
            self.assertIn(f'"{code}"', self.text, f"no vector answers {code}")

    def test_ids_unique(self):
        ids = [c["id"] for c in self.cases]
        self.assertEqual(len(ids), len(set(ids)))

    def test_effects_follow_the_page(self):
        seen = 0
        for c in self.cases:
            h = c["input"]["host"]
            objects = set(h.get("objects", []))
            clashed = set(h.get("clashed", []))
            self.assertLessEqual(clashed, objects, c["id"])
            pids = {p["pid"] for p in h["players"]}
            for e in effects(c):
                kind = next(iter(e))
                if kind == "lvz_restore":
                    with self.subTest(c["id"], effect=e):
                        nums = e[kind]
                        self.assertEqual(nums, sorted(set(nums)))
                        self.assertTrue(nums)
                        self.assertLessEqual(set(nums), objects - clashed)
                    continue
                if kind not in KINDS:
                    continue
                seen += 1
                v = e[kind]
                with self.subTest(c["id"], effect=e):
                    self.assertIn(v["object"], objects - clashed)
                    self.assertTrue(v["to"] == "arena" or v["to"] in pids)
                    if kind == "lvz_move":
                        self.assertTrue(0 <= v["x"] <= 16383 and 0 <= v["y"] <= 16383)
                        self.assertEqual(set(v), {"object", "x", "y", "to"})
                    else:
                        self.assertEqual(set(v), {"object", "to"})
        self.assertGreater(seen, 100)

    def test_undeclared_numbers_are_not_objects(self):
        """Every number a case expects to be undeclared is outside the host's objects."""
        checked = 0
        for c in self.cases:
            if "undeclared" not in json.dumps(c["expect"]):
                continue
            objects = set(c["input"]["host"].get("objects", []))
            calls = re.findall(r"lvz\.(?:show|hide|move)\((\d+)", c["input"]["source"])
            undeclared = [int(n) for n in calls if int(n) not in objects]
            with self.subTest(c["id"]):
                self.assertTrue(undeclared)
                checked += 1
        self.assertGreaterEqual(checked, 4)

    def test_restores_follow_the_changes(self):
        """Replays the page's rule: a stop puts back the numbers changed since the module last started; a reload
        leaves out what its new chunk changed, which counts for the next stop; a failed reload puts back nothing
        and its chunk's changes count as the old version's; a disabling step puts back everything after its
        handler_error. No vector calls lvz from an unload handler, so a reload step's lvz effects are the new
        chunk's."""
        def nums(effs):
            return {e[k]["object"] for e in effs for k in e if k in KINDS}

        def arena_state(effs, n):
            state = {"object": n, "shown": False, "x": None, "y": None}
            for e in effs:
                for k, v in e.items():
                    if k in KINDS and v["object"] == n and v["to"] == "arena":
                        if k == "lvz_move":
                            state["x"], state["y"] = v["x"], v["y"]
                        else:
                            state["shown"] = k == "lvz_show"
            return state

        checked = {"reload": 0, "failed": 0, "disabled": 0, "resend": 0}
        for c in self.cases:
            ok = c["expect"]["ok"]
            if "error" in ok["load"]:
                continue
            h = c["input"]["host"]
            usable = set(h.get("objects", [])) - set(h.get("clashed", []))
            self.assertNotRegex(c["input"]["source"], r"module\.unload'[^\n]*lvz\.", c["id"])
            changed = nums(ok["load"]["effects"])
            for s, out in zip(c["input"].get("steps", []), ok["steps"]):
                effs = out.get("effects", [])
                got = [e for e in effs if "lvz_restore" in e]
                resent = [e["lvz_resend"] for e in effs if "lvz_resend" in e]
                stop = [i for i, e in enumerate(effs) if "lvz_restore" in e or "lvz_resend" in e]
                before = effs[:stop[0]] if stop else effs
                with self.subTest(c["id"], step=s):
                    if "reload" in s and "error" in out:
                        self.assertEqual(got, [])
                        self.assertEqual(resent, [])
                        calls = re.findall(r"lvz\.(?:show|hide|move)\((\d+)", s["reload"])
                        changed |= {int(n) for n in calls} & usable
                        checked["failed"] += 1
                    elif "reload" in s:
                        new = nums(before)
                        self.assertEqual(got, [{"lvz_restore": sorted(changed - new)}] if changed - new else [])
                        self.assertEqual(resent, [arena_state(before, n) for n in sorted(new)])
                        if got:
                            self.assertEqual(effs[effs.index(got[0]) + 1:], [{"lvz_resend": r} for r in resent])
                        changed = new
                        checked["resend"] += len(resent)
                        checked["reload"] += 1
                    elif any("handler_error" in e for e in before) and got:
                        self.assertEqual(got, [{"lvz_restore": sorted(changed | nums(before))}])
                        changed = set()
                        checked["disabled"] += 1
                    else:
                        self.assertEqual(got, [])
                        self.assertEqual(resent, [])
                        changed |= nums(effs)
        self.assertGreaterEqual(checked["reload"], 5)
        self.assertGreaterEqual(checked["failed"], 1)
        self.assertGreaterEqual(checked["disabled"], 1)
        self.assertGreaterEqual(checked["resend"], 3)

    def test_runtime_cases_are_bad_arguments(self):
        for c in self.cases:
            if c["expect"]["ok"]["load"].get("error") == "runtime":
                with self.subTest(c["id"]):
                    self.assertIn("negative", c.get("tags", []))
                    self.assertTrue(c["input"]["source"].startswith("return lvz."))


if __name__ == "__main__":
    unittest.main()
