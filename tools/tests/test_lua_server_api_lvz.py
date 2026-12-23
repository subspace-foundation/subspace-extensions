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
        self.assertEqual(gen.OUT.read_text(), self.text, "lvz.json is out of date: run python3 tools/gen_lua_server_api_lvz.py")

    def test_version_matches_page(self):
        page = (ROOT / "spec" / "lua-server-api.md").read_text()
        self.assertIn(f"\nversion: {gen.SPEC_VERSION}\n", page)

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
        """Each reload step puts back exactly the numbers that recorded an effect since the module last started."""
        checked = 0
        for c in self.cases:
            steps = c["input"].get("steps", [])
            if not any("reload" in s for s in steps):
                continue
            ok = c["expect"]["ok"]
            changed = {next(iter(e.values()))["object"] for e in ok["load"]["effects"]
                       if next(iter(e)) in KINDS}
            for s, out in zip(steps, ok["steps"]):
                if "reload" in s:
                    want = [restore for restore in out["effects"] if "lvz_restore" in restore]
                    with self.subTest(c["id"]):
                        self.assertEqual(want, [{"lvz_restore": sorted(changed)}] if changed else [])
                    changed = set()
                    checked += 1
                changed |= {next(iter(e.values()))["object"] for e in out["effects"] if next(iter(e)) in KINDS}
        self.assertGreaterEqual(checked, 4)

    def test_runtime_cases_are_bad_arguments(self):
        for c in self.cases:
            if c["expect"]["ok"]["load"].get("error") == "runtime":
                with self.subTest(c["id"]):
                    self.assertIn("negative", c.get("tags", []))
                    self.assertTrue(c["input"]["source"].startswith("return lvz."))


if __name__ == "__main__":
    unittest.main()
