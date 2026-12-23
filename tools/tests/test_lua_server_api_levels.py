"""The lua-server-api 0.12.0 staff-level vectors are up to date, and their answers match a table written by hand."""

import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import gen_lua_server_api_levels as gen  # noqa: E402

# player.level for every test player, read off the page's Staff levels section.
EXPECTED_LEVEL = {
    1: "default", 2: "mod", 3: "smod", 4: "sysop", 5: "smod", 6: "smod", 7: "mod", 8: "smod", 9: "sysop",
    10: "sysop", 11: "smod", 12: "mod", 13: "default", 14: "default", 15: "default", 99: None,
}

# player.has: (pid, capability) -> answer, with the vectors' group definitions.
EXPECTED_HAS = {
    (1, "arena_settings"): False, (2, "arena_settings"): True, (3, "arena_settings"): True,
    (4, "arena_settings"): True,
    (1, "arena_scripts"): False, (2, "arena_scripts"): False, (3, "arena_scripts"): True,
    (4, "arena_scripts"): True,
    (2, "zonelink_arenas"): False, (3, "zonelink_arenas"): False, (4, "zonelink_arenas"): True,
    (5, "arena_scripts"): True, (12, "referee_call"): True, (12, "arena_settings"): False,
    (8, "arena_scripts"): True, (11, "cmd_warn"): True, (11, "arena_upload"): True, (9, "arena_scripts"): True,
    (13, "zonelink_arenas"): False, (13, "zonelink_zone"): False, (6, "zonelink_features"): False,
    (10, "zonelink_features"): True, (7, "arena_scripts"): False, (7, "arena_controls"): True,
    (4, "cmd_nosuchthing"): False, (15, "arena_settings"): False, (99, "arena_settings"): None,
}

# The same, with no arenaowner or arenacomod definitions: the record grant alone.
EXPECTED_GRANT_ONLY = {
    (6, "arena_upload"): True, (6, "arena_scripts"): True, (6, "arena_settings"): True,
    (7, "arena_controls"): True, (7, "arena_scripts"): False, (7, "arena_upload"): False,
}


class LuaServerApiLevels(unittest.TestCase):
    def test_up_to_date(self):
        self.assertTrue(gen.OUT.exists(), "run python3 tools/gen_lua_server_api_levels.py")
        self.assertEqual(gen.OUT.read_text(), gen.render(),
                         "staff-levels.json is out of date: run python3 tools/gen_lua_server_api_levels.py")

    def test_levels(self):
        for pid, want in EXPECTED_LEVEL.items():
            self.assertEqual(gen.level(pid), want, pid)

    def test_has(self):
        for (pid, cap), want in EXPECTED_HAS.items():
            self.assertEqual(gen.has(pid, cap), want, (pid, cap))
        groups = {k: v for k, v in gen.GROUPS.items() if k not in ("arenaowner", "arenacomod")}
        for (pid, cap), want in EXPECTED_GRANT_ONLY.items():
            self.assertEqual(gen.has(pid, cap, groups), want, (pid, cap))

    def test_covers_issue(self):
        # Each level, an arena-scoped group, higher-wins, an unknown pid, a bad capability, command.add with and
        # without a level.
        ids = {c["id"] for c in json.loads(gen.render())["cases"]}
        for want in ("level-each", "level-arena-group", "level-higher-wins", "level-unknown-pid", "has-bad-cap",
                     "command-without-level", "command-level-mod", "command-level-bad"):
            self.assertIn(want, ids)
        self.assertEqual(len(ids), len(json.loads(gen.render())["cases"]))

    def test_built_in_groups_have_no_level(self):
        # The page: a vector that gives a built-in group a level is invalid.
        for name in gen.FIXED_RANK:
            self.assertNotIn("level", gen.GROUPS.get(name, {}), name)

    def test_version(self):
        doc = json.loads(gen.render())
        self.assertEqual(doc["spec_version"], "0.12.0")
        page = (Path(gen.__file__).resolve().parents[1] / "spec" / "lua-server-api.md").read_text()
        self.assertIn("\nversion: 0.12.0\n", page)


if __name__ == "__main__":
    unittest.main()
