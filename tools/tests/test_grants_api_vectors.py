"""The lua-server-api grants vectors (0.11.1, and failed since 0.15.0) are up to date and cover their codes."""

import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import gen_lua_server_api_grants  # noqa: E402

REFUSALS = {"not_allowed", "unknown", "bot", "quota"}


class LuaServerApiGrants(unittest.TestCase):
    def test_up_to_date(self):
        out = gen_lua_server_api_grants.OUT
        self.assertTrue(out.exists(), "run python3 tools/gen_lua_server_api_grants.py")
        self.assertEqual(out.read_text(encoding="utf-8"), gen_lua_server_api_grants.render(),
                         "grants.json is out of date: run python3 tools/gen_lua_server_api_grants.py")

    def test_refusals_covered(self):
        text = gen_lua_server_api_grants.render()
        for code in REFUSALS:
            self.assertIn(f'"{code}"', text, f"no vector answers {code}")

    def test_ids_unique(self):
        ids = [c["id"] for c in json.loads(gen_lua_server_api_grants.render())["cases"]]
        self.assertEqual(len(ids), len(set(ids)))

    def test_invented_names_only(self):
        # Every pack id in the vectors is under example.
        doc = json.loads(gen_lua_server_api_grants.render())
        for items in gen_lua_server_api_grants.ITEMS.values():
            for item in items:
                self.assertTrue(item.startswith("example."), item)
        self.assertEqual(doc["spec_version"], "0.11.1")

    def test_failed_up_to_date(self):
        out = gen_lua_server_api_grants.OUT_FAILED
        self.assertTrue(out.exists(), "run python3 tools/gen_lua_server_api_grants.py")
        self.assertEqual(out.read_text(encoding="utf-8"), gen_lua_server_api_grants.render_failed(),
                         "grants-failed.json is out of date: run python3 tools/gen_lua_server_api_grants.py")

    def test_failed_cases(self):
        doc = json.loads(gen_lua_server_api_grants.render_failed())
        self.assertEqual(doc["spec_version"], "0.15.0")
        cases = {c["id"]: c for c in doc["cases"]}
        for c in cases.values():
            self.assertTrue(c["input"]["host"]["grants"]["write_fails"], c["id"])
            # A store that cannot write records no grant change.
            fx = json.dumps(c["expect"])
            self.assertNotIn("grant_give", fx, c["id"])
            self.assertNotIn("grant_take", fx, c["id"])
        self.assertEqual(cases["failed-give"]["expect"]["ok"]["load"]["values"], [None, "failed", False])
        self.assertEqual(cases["failed-take"]["expect"]["ok"]["load"]["values"], [None, "failed", True])
        self.assertEqual(cases["failed-false-needs-no-write"]["expect"]["ok"]["load"]["values"], [False, False])
        self.assertEqual(cases["failed-costs-quota"]["expect"]["ok"]["load"]["values"][1:], ["failed", None, "quota"])


if __name__ == "__main__":
    unittest.main()
