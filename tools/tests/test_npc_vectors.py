"""The npc vectors are generated: check they match the reference checker.

    python -m unittest discover -s tools/tests -v
"""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "tools"))

import gen_npc_vectors  # noqa: E402


class NpcVectorsTest(unittest.TestCase):
    def test_token_trailing_newlines(self):
        # Condition tokenization and size.strip() remove trailing whitespace in packs.
        from npc_check import NUM_RE, STANDING_ARG_RE
        from quest_check import SIZE_RE

        for pattern, value in ((NUM_RE, "0.5"), (STANDING_ARG_RE, "dock"), (SIZE_RE, "party + 1")):
            with self.subTest(value=value):
                self.assertIsNotNone(pattern.match(value))
                self.assertIsNone(pattern.match(value + "\n"))

    def test_tile_region_limits(self):
        from npc_run import Places, tile_region

        self.assertEqual(tile_region({"tiles": [[0, 0, 1, 1]]})["box"], (0, 0, 15, 15))
        self.assertEqual(tile_region({"tiles": [[1023, 1023, 1, 1]] * 1024})["box"], (16368, 16368, 16383, 16383))
        bad = ([], [[0, 0, 1, 1]] * 1025, [[0, 0, 0, 1]], [[0, 0, 1, 0]], [[-1, 0, 1, 1]], [[1000, 0, 25, 1]],
               [[0, 1000, 1, 25]], [[0, 0, True, 1]], [[0, 0, 1.0, 1]], [[0, 0, 1]], [(0, 0, 1, 1)], "x")
        for tiles in bad:
            with self.subTest(tiles=str(tiles)[:40]), self.assertRaises(ValueError):
                tile_region({"tiles": tiles})
        with self.assertRaises(ValueError):
            tile_region({"tiles": [[0, 0, 1, 1]], "x": 0, "y": 0, "w": 16, "h": 16})
        # Overlapping rectangles: a tile in both is inside once; the box spans both.
        places = Places(type("P", (), {"place_geo": {}})(), {"r": {"tiles": [[0, 0, 4, 2], [2, 0, 2, 4]]}})
        self.assertEqual(places.bbox("r"), (0, 0, 63, 63))
        self.assertTrue(places.inside("r", 40, 40))
        self.assertTrue(places.inside("r", 10, 10))
        self.assertFalse(places.inside("r", 10, 40))
        self.assertEqual(places.point("r"), (32, 32))

    def test_pixel_region_limits(self):
        from npc_run import Places, pixel_region

        whole = {"x": 0, "y": 0, "w": 16384, "h": 16384}
        self.assertEqual(pixel_region(whole), whole)
        self.assertEqual(pixel_region({"x": 16383, "y": 16383, "w": 1, "h": 1})["w"], 1)
        px = {"x": 10, "y": 10, "w": 10, "h": 10}
        bad = [px | {"w": 0}, px | {"h": 0}, px | {"w": -1}, px | {"x": -1}, px | {"y": -1},
               px | {"x": 16375, "w": 10}, px | {"y": 16375, "h": 10}, px | {"w": 1.0}, px | {"x": True},
               px | {"name": "yard"}, {"x": 10, "y": 10, "w": 10}, {}]
        for r in bad:
            with self.subTest(r=r), self.assertRaises(ValueError):
                pixel_region(r)
        pack = type("P", (), {"place_geo": {}})()
        for r in ([10, 10, 10, 10], None, "yard", 5, True):
            with self.subTest(r=r), self.assertRaises(ValueError):
                Places(pack, {"yard": r})
        for regions in (["yard"], "yard", 5):
            with self.subTest(regions=regions), self.assertRaises(ValueError):
                Places(pack, regions)
        self.assertEqual(Places(pack, None).geo, {})
        from npc_check import check_npc_pack
        for regions in (5, True, 1.5, "yard"):
            with self.subTest(check_regions=regions):
                res = check_npc_pack({"files": {}, "regions": regions})
                self.assertEqual([(p["code"], p["file"], p["where"]) for p in res["problems"]],
                                 [("wrong_type", None, "regions")])
        for settings, want in ((5, [("wrong_type", "settings")]), (None, [("wrong_type", "settings")]),
                               ([5], [("wrong_type", "settings[0]")]),
                               ([{}], [("missing_field", "settings[0].key"), ("missing_field", "settings[0].type")]),
                               ([{"key": "A", "type": 1}], [("wrong_type", "settings[0].type")]),
                               ([{"key": "A", "type": "int", "min": "1", "max": None}],
                                [("wrong_type", "settings[0].min"), ("wrong_type", "settings[0].max")]),
                               ([{"key": "A", "type": "int", "min": True}], [("wrong_type", "settings[0].min")]),
                               ([{"key": "A", "type": "number", "min": 0, "max": 2.5}], []),
                               ([{"key": "A", "type": "int"}], [])):
            with self.subTest(settings=settings):
                res = check_npc_pack({"files": {}, "settings": settings})
                self.assertEqual([(p["code"], p["where"]) for p in res["problems"]], want)
                self.assertTrue(all(p["file"] is None for p in res["problems"]))
        for regions in (None, ["yard"], {"yard": 5}):
            self.assertTrue(check_npc_pack({"files": {}, "regions": regions})["valid"])
        # a pack place of the same name hides the region, which is not read
        hidden = type("P", (), {"place_geo": {"yard": ("circle", {"x": 0, "y": 0, "r": 5})}})()
        self.assertEqual(Places(hidden, {"yard": None}).geo["yard"][0], "circle")

    def test_run_input_forms(self):
        from npc_run import check_run_input

        good = {"players": [{"pid": 1, "track": [{"tick": 0, "x": 1, "y": 2}]}],
                "spawns": [{"npc": "a", "at": [1, 2]}], "script": [{"tick": 0, "do": "leave", "pid": 1}],
                "ticks": 0, "zone": {"MaxPerArena": 0}, "values": None, "scripts": {}, "world": ["w"]}
        check_run_input(good)
        check_run_input({"ticks": 3, "clock": 5, "scripts": {"f": True}}, quest=True)
        check_run_input(good | {"script": [{"tick": 0, "do": "signal", "name": "go", "npc": None}]})
        check_run_input({"ticks": 0, "script": [{"tick": 0, "ev": "world", "flag": "f"}]}, quest=True)
        bad = [[], {}, good | {"ticks": -1}, good | {"ticks": True}, good | {"values": []},
               good | {"zone": {"EmitsPerNpc": 1.5}}, good | {"world": [1]}, good | {"players": [{"pid": "1"}]},
               good | {"players": [{"pid": 1, "track": []}]}, good | {"spawns": [{"npc": "a", "at": [1]}]},
               good | {"spawns": [{"npc": "a", "at": [1, True]}]}, good | {"script": [{"tick": 0}]},
               good | {"script": [{"tick": 0, "do": "engage", "npc": "a"}]}, good | {"sample_every": "1"},
               good | {"sample_every": -1}, good | {"spawns": [{"npc": "a", "at": [1, 2.5]}]},
               good | {"script": [{"tick": 0, "do": "engage", "npc": -1}]},
               good | {"script": [{"tick": 0, "do": "hit", "pid": 1, "npc": 0}]},
               good | {"script": [{"tick": 0, "do": "leave", "pid": None}]}]
        for inp in bad:
            with self.subTest(inp=inp), self.assertRaises(ValueError):
                check_run_input(inp)
        for inp in ({"ticks": 0, "scripts": {"f": 1}}, {"ticks": 0, "clock": 1.5},
                    {"ticks": 0, "script": [{"tick": 0, "do": "talk"}]}, {"ticks": "1"}, {},
                    {"ticks": 0, "script": [{"tick": 0, "ev": "talk", "pid": 1, "npc": 0}]},
                    {"ticks": 0, "script": [{"tick": 0, "ev": "world", "flag": "f", "set": 1}]}):
            with self.subTest(quest=inp), self.assertRaises(ValueError):
                check_run_input(inp, quest=True)

    def test_runtime_condition_depth(self):
        from npc_check import CondError
        from npc_run import evaluate
        from quest_run import World
        from unittest.mock import Mock

        world = Mock()
        world.boolean.return_value = True
        for parse in (lambda text: evaluate(text, lambda name, arg: True),
                      lambda text: World.cond(world, text, None, None)):
            text = "not (" * 32 + "alive" + ")" * 32
            self.assertTrue(parse(text))
            for deeper in ("not " + text, "(" + text + ")"):
                with self.assertRaisesRegex(CondError, "more than 64 deep"):
                    parse(deeper)

    def test_vectors_are_up_to_date(self):
        for name, text in gen_npc_vectors.render().items():
            path = gen_npc_vectors.OUT / name
            self.assertTrue(path.exists(), f"{name} is missing: run python3 tools/gen_npc_vectors.py")
            self.assertEqual(path.read_text(encoding="utf-8"), text, f"{name} is out of date: run python3 tools/gen_npc_vectors.py")

    def test_examples_are_clean(self):
        gen_npc_vectors.render()
        cases = gen_npc_vectors.FILES["examples"]
        for case in cases:
            self.assertEqual(case["expect"]["ok"]["problems"], [], case["id"])

    def test_vectors_replay(self):
        """Every case's expectation is what its op gives on the stored input (the JSON round trip included);
        an error case's op gives just that error."""
        import json
        from npc_check import check_npc_pack
        from npc_run import run_npc
        from quest_run import run_quest
        ops = {"check_npc_pack": check_npc_pack, "run_npc": run_npc, "run_quest": run_quest}
        for path in sorted(gen_npc_vectors.OUT.glob("*.json")):
            for case in json.loads(path.read_text(encoding="utf-8"))["cases"]:
                got = ops[case["op"]](case["input"])
                if "error" in case["expect"]:
                    self.assertEqual(got, {"error": case["expect"]["error"]}, f"{path.name}: {case['id']}")
                else:
                    self.assertEqual(json.loads(json.dumps(got)), case["expect"]["ok"], f"{path.name}: {case['id']}")

    def test_quest_codes_covered(self):
        """Each problem code 0.3.0 adds is produced by some case."""
        gen_npc_vectors.render()
        seen = {p["code"] for cases in gen_npc_vectors.FILES.values() for c in cases
                if c["op"] == "check_npc_pack" for p in c["expect"]["ok"]["problems"]}
        for code in ("bad_size", "bad_banner", "unknown_banner", "ambiguous_banner", "banner_pack_not_used",
                     "unknown_banner_pack", "unknown_banner_key", "stage_loop"):
            self.assertIn(code, seen)

    def test_quest_triggers_and_actions_covered(self):
        """The every-form case uses every trigger and action the checker knows."""
        import quest_check
        from gen_quest_cases import CONTRABAND, EVERY, LANTERN_RUN, RIFT_SURGE, THE_NEEDLE
        text = EVERY + LANTERN_RUN + RIFT_SURGE + CONTRABAND + THE_NEEDLE
        for t in quest_check.TRIGGERS:
            self.assertIn(f'on = "{t}"', text, t)
        for a in quest_check.ACTIONS:
            self.assertIn(f'do = "{a}"', text, a)


if __name__ == "__main__":
    unittest.main()
