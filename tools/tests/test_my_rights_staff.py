"""The zone-link 0.34.0 my_rights staff vectors are up to date, and each entry's staff line agrees with the rest.

    python -m unittest discover -s tools/tests -v
"""

import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import gen_zone_link_my_rights_staff as gen  # noqa: E402
import gen_zone_link_staff_levels as sl  # noqa: E402


def answers(doc):
    for c in doc["cases"]:
        if c["op"] == "rights":
            yield c["id"], c["expect"]["ok"]
        elif c["op"] == "answer":
            yield c["id"], c["expect"]["ok"]["ok"]


class MyRightsStaffTest(unittest.TestCase):
    def setUp(self):
        self.doc = json.loads(gen.render())

    def test_up_to_date(self):
        self.assertEqual(gen.OUT.read_text(encoding="utf-8"), gen.render(),
                         "my-rights-staff.json is out of date: run tools/gen_zone_link_my_rights_staff.py")

    def test_every_entry_has_staff(self):
        for cid, out in answers(self.doc):
            for e in out["arenas"]:
                with self.subTest(case=cid, arena=e["arena"]):
                    self.assertIn("staff", e)
                    self.assertEqual(list(e).index("staff"), list(e).index("record") + 1)

    def test_staff_line_is_part_of_the_entry(self):
        for cid, out in answers(self.doc):
            for e in out["arenas"]:
                if e["staff"] is None:
                    continue
                with self.subTest(case=cid, arena=e["arena"]):
                    self.assertLessEqual(set(e["staff"]["capabilities"]), set(e["capabilities"]))
                    self.assertFalse(set(e["staff"]["capabilities"]) & sl.ZONE_ONLY)
                    if e["from"] == "staff":
                        self.assertEqual(e["staff"]["group"], e["group"])

    def test_copy_caps_match_may(self):
        """For each link capability, may on duel2 allows exactly what zone plus the duel entry's staff hold."""
        player, staff, _ = sl.ACTORS["duel-keeper-mod"]
        answer = gen.rights({"group_defs": sl.GROUP_DEFS, "staff": staff, "records": gen.RECORDS, "player": player})
        held = set(gen.copy_caps(answer, "duel"))
        probes = {"arena_settings": ("set_arena_settings", gen.GREET), "arena_upload": ("set_arena_map", gen.MAP)}
        for cap, (op, args) in probes.items():
            inp = {"group_defs": sl.GROUP_DEFS, "staff": staff, "records": gen.RECORDS, "player": player, "op": op,
                   "args": sl.op_args(op, args, "duel2"), "policy": sl.ALL_ON, "owner_may": "listed",
                   "owner_list": [sl.FEATURE]}
            with self.subTest(cap=cap):
                self.assertEqual(sl.may(inp) == "allowed", cap in held)

    def test_version(self):
        self.assertEqual(self.doc["spec_version"], "0.34.0")


if __name__ == "__main__":
    unittest.main()
