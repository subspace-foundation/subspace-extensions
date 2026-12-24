"""The lua-server-api 0.10.0 and feature-bundle 0.9.0 NPC vectors are up to date and cover their codes."""

import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import gen_feature_bundle_npc  # noqa: E402
import gen_lua_server_api_npc  # noqa: E402
import gen_zone_link_npc  # noqa: E402

LUA_REFUSALS = {"not_allowed", "unknown", "missing_param", "full", "dead", "bot", "quota"}
BUNDLE_CODES = {"bad_kind", "npc_not_required", "npc_files_undeclared", "npc_pack_scripts", "arena_in_npc_pack",
                "npc_kind_mismatch", "npcs_not_required", "npc_pack_invalid", "banners_not_used", "too_many_maps",
                "arena_file_invalid"}


class LuaServerApiNpc(unittest.TestCase):
    def test_up_to_date(self):
        out = gen_lua_server_api_npc.OUT
        self.assertTrue(out.exists(), "run python3 tools/gen_lua_server_api_npc.py")
        self.assertEqual(out.read_text(encoding="utf-8"), gen_lua_server_api_npc.render(),
                         "npc.json is out of date: run python3 tools/gen_lua_server_api_npc.py")

    def test_refusals_covered(self):
        text = gen_lua_server_api_npc.render()
        for code in LUA_REFUSALS:
            self.assertIn(f'"{code}"', text, f"no vector answers {code}")

    def test_ids_unique(self):
        ids = [c["id"] for c in json.loads(gen_lua_server_api_npc.render())["cases"]]
        self.assertEqual(len(ids), len(set(ids)))


class FeatureBundleNpc(unittest.TestCase):
    def test_up_to_date(self):
        text, zips = gen_feature_bundle_npc.render()
        self.assertEqual(gen_feature_bundle_npc.OUT.read_text(encoding="utf-8"), text,
                         "npc.json is out of date: run python3 tools/gen_feature_bundle_npc.py")
        for name, data in zips.items():
            path = gen_feature_bundle_npc.FIX / name
            self.assertTrue(path.exists(), f"{name} is missing: run python3 tools/gen_feature_bundle_npc.py")
            self.assertEqual(path.read_bytes(), data, f"{name} is out of date")

    def test_codes_covered(self):
        text, _ = gen_feature_bundle_npc.render()
        seen = {c["expect"]["ok"].get("code") for c in json.loads(text)["cases"]}
        self.assertEqual(BUNDLE_CODES - seen, set())

    def test_codes_in_page(self):
        page = (gen_feature_bundle_npc.ROOT / "spec" / "feature-bundle.md").read_text(encoding="utf-8")
        for code in BUNDLE_CODES:
            self.assertIn(f"| `{code}` |", page, f"{code} has no row on the page")


class ZoneLinkNpc(unittest.TestCase):
    def test_up_to_date(self):
        self.assertEqual(gen_zone_link_npc.OUT.read_text(encoding="utf-8"), gen_zone_link_npc.render(),
                         "npc-packs.json is out of date: run python3 tools/gen_zone_link_npc.py")

    def test_refusals_covered(self):
        frames = [c["expect"]["ok"]["frames"][0] for c in json.loads(gen_zone_link_npc.render())["cases"]]
        seen = {f["error"]["code"] for f in frames if "error" in f}
        self.assertEqual({"forbidden", "invalid_npc_pack", "not_data_only", "has_pack", "unmet",
                          "pack_conflict", "fetch_failed", "hash_mismatch", "source_denied"} - seen, set())


if __name__ == "__main__":
    unittest.main()
