"""The lua-server-api 0.13.0 staff-level vectors are up to date, and their answers match a table written by hand."""

import json
import re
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


# Every command game step in the vectors, (case id, pid in turn) -> whether fn ran or the player was denied, read
# off the page by hand: the command's level against player.level, or for an owner script against the record only.
R, D = "ran", "denied"
EXPECTED_COMMANDS = {
    "command-without-level": [(1, R), (15, R)],
    "command-level-default": [(1, R)],
    "command-level-mod": [(1, D), (2, R), (7, R), (12, R), (99, D)],
    "command-level-smod": [(7, D), (6, R), (5, R), (4, R)],
    "command-level-sysop": [(3, D), (9, R)],
    "command-level-replaced": [(2, D), (2, R), (1, D)],
    "command-level-cleared": [(1, D), (1, R)],
    "owner-script-command-mod": [(7, R), (6, R), (10, R), (4, D), (5, D), (2, D), (1, D)],
    "owner-script-command-smod": [(6, R), (11, R), (7, D), (3, D)],
    "owner-script-command-sysop": [(10, D), (4, D)],
    "owner-script-record-copy": [(6, R), (7, D)],
}


class LuaServerApiLevels(unittest.TestCase):
    def test_command_steps(self):
        seen = {}
        for c in json.loads(gen.render())["cases"]:
            got = []
            for step, out in zip(c["input"].get("steps", []), c["expect"]["ok"]["steps"]):
                if step.get("game") != "command":
                    continue
                pid = step["data"]["from"]["pid"]
                kinds = [next(iter(e)) for e in out["effects"]]
                self.assertIn(kinds, (["message"], ["command_denied"]), (c["id"], pid))
                if kinds == ["command_denied"]:
                    self.assertEqual(out["effects"][0]["command_denied"], {"to": pid, "name": step["data"]["name"]})
                got.append((pid, D if kinds == ["command_denied"] else R))
            if got:
                seen[c["id"]] = got
        self.assertEqual(seen, EXPECTED_COMMANDS)

    def test_staff_list_by_arena_name(self):
        # Written by hand from the page: a copy takes its base name's entry, never its own; a public arena (all
        # digits) takes (public).
        want = {
            "staff-numbered-copy": ["smod", "mod", "default", "default"],
            "staff-base-arena": ["smod", "mod", "default", "default"],
            "staff-public-arena": ["default", "default", "default", "mod", True],
        }
        cases = {c["id"]: c for c in json.loads(gen.render())["cases"]}
        for cid, values in want.items():
            self.assertEqual(cases[cid]["expect"]["ok"]["load"]["values"], values, cid)
        self.assertEqual(cases["staff-numbered-copy"]["input"]["host"]["arena"], "duel2")
        self.assertEqual(cases["staff-public-arena"]["input"]["host"]["arena"], "1")

    def test_record_covers_copies(self):
        # Written by hand from the page (0.13.0): a record covers its arena's numbered copies, never another arena.
        cases = {c["id"]: c for c in json.loads(gen.render())["cases"]}
        copy, other = cases["record-numbered-copy"], cases["record-other-arena"]
        self.assertEqual((copy["input"]["host"]["arena"], copy["input"]["host"]["record_arena"]), ("duel2", "duel"))
        self.assertEqual(copy["expect"]["ok"]["load"]["values"], ["smod", "mod", True, True])
        self.assertEqual(other["input"]["host"]["record_arena"], "meadow")
        self.assertEqual(other["expect"]["ok"]["load"]["values"], ["default", "default", False, False])
        grant = cases["record-grant-copy"]
        self.assertEqual(grant["input"]["host"]["groups"]["arenaowner"], {"caps": []})
        self.assertEqual(grant["input"]["host"]["groups"]["arenacomod"], {"caps": []})
        self.assertEqual((grant["input"]["host"]["arena"], grant["input"]["host"]["record_arena"]), ("duel2", "duel"))
        self.assertEqual(grant["expect"]["ok"]["load"]["values"], [True, True, False, False])
        self.assertIn("record_arena", json.loads(gen.render())["description"])
        self.assertIn("staff", json.loads(gen.render())["description"])

    def test_owner_script_has_no_calls(self):
        [c] = [c for c in json.loads(gen.render())["cases"] if c["id"] == "owner-script-no-calls"]
        self.assertTrue(c["input"]["host"]["owner_script"])
        self.assertEqual(c["expect"]["ok"]["load"]["values"], ["nil", "nil"])

    def test_up_to_date(self):
        self.assertTrue(gen.OUT.exists(), "run python3 tools/gen_lua_server_api_levels.py")
        self.assertEqual(gen.OUT.read_text(encoding="utf-8"), gen.render(),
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
                     "command-without-level", "command-level-mod", "command-level-bad", "command-level-cleared",
                     "owner-script-command-mod"):
            self.assertIn(want, ids)
        self.assertEqual(len(ids), len(json.loads(gen.render())["cases"]))

    def test_built_in_groups_have_no_level(self):
        # The page: a vector that gives a built-in group a level is invalid.
        for name in gen.FIXED_RANK:
            self.assertNotIn("level", gen.GROUPS.get(name, {}), name)

    def test_version(self):
        """The vectors are written at 0.13.0, and the page is at that version or a later one that keeps them."""
        doc = json.loads(gen.render())
        self.assertEqual(doc["spec_version"], "0.13.0")
        page = (Path(gen.__file__).resolve().parents[1] / "spec" / "lua-server-api.md").read_text(encoding="utf-8")
        m = re.search(r"\nversion: (\d+)\.(\d+)\.(\d+)\n", page)
        self.assertIsNotNone(m)
        self.assertGreaterEqual(tuple(int(x) for x in m.groups()), (0, 13, 0))


if __name__ == "__main__":
    unittest.main()
