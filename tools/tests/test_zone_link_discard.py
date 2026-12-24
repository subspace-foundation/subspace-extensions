"""zone-link 0.40.0's discard vectors: arena-discard.json matches its generator, and each case says what it should.

    python -m unittest discover -s tools/tests -v
"""

import json
import sys
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "tools"))

import gen_zone_link_discard as gen  # noqa: E402


def outcome(case):
    res = case["expect"]["ok"]["frames"][0]
    return res["error"]["code"] if "error" in res else res["ok"]["arena"]["state"]


class Discard(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = gen.build()
        cls.cases = {c["id"]: c for c in cls.doc["cases"]}

    def test_file_is_current(self):
        written = json.loads(gen.OUT.read_text(encoding="utf-8"))
        self.assertEqual(written, json.loads(json.dumps(self.doc)))

    def test_ids_unique(self):
        self.assertEqual(len(self.cases), len(self.doc["cases"]))

    def test_outcomes(self):
        want = {
            "discard-owner": "archived",
            "discard-owner-among-controls": "archived",
            "discard-not-allowed": "forbidden",
            "discard-not-allowed-empty": "forbidden",
            "discard-staff-without-switch": "archived",
            "discard-other-player": "forbidden",
            "discard-comod": "forbidden",
            "discard-occupied": "occupied",
            "discard-occupied-false": "occupied",
            "discard-move-players": "archived",
            "archive-move-players-staff": "archived",
            "discard-move-players-not-boolean": "bad_request",
            "discard-move-players-null": "bad_request",
            "discard-suspended": "wrong_state",
            "discard-archived": "wrong_state",
        }
        self.assertEqual({k: outcome(self.cases[k]) for k in want}, want)

    def test_owner_discard_is_by_the_owner(self):
        ok = self.cases["discard-owner"]["expect"]["ok"]
        self.assertEqual(ok["frames"][1]["event"]["by"], "nova pilot")
        self.assertEqual([e["by"] for e in ok["after"]["events"]], ["nova pilot"])
        sky = [r for r in ok["after"]["records"] if r["name"] == "skyhall"]
        self.assertEqual(sky[0]["state"], "archived")

    def test_moved_cases_are_occupied(self):
        for cid in ("discard-move-players", "archive-move-players-staff", "discard-occupied"):
            arenas = {a["name"]: a for a in self.cases[cid]["input"]["zone"]["arenas"]}
            self.assertGreater(arenas["skyhall"]["players"], 0, cid)
        zone = self.cases["discard-move-players"]["input"]["zone"]
        self.assertEqual(zone, gen.base("archive-occupied")["input"]["zone"])

    def test_refusals_change_nothing(self):
        for case in self.doc["cases"]:
            if case["section"] == "archive_arena" and "error" in case["expect"]["ok"]["frames"][0]:
                after = case["expect"]["ok"]["after"]
                self.assertEqual(after["events"], [], case["id"])
                self.assertEqual(after["records"], sorted(case["input"]["records"], key=lambda r: r["name"]), case["id"])
                self.assertEqual(len(case["expect"]["ok"]["frames"]), 1, case["id"])

    def test_comod_case_has_the_comod(self):
        recs = {r["name"]: r for r in self.cases["discard-comod"]["input"]["records"]}
        self.assertEqual(recs["skyhall"]["comods"], ["gale runner"])

    def test_zone_info_lists_discard_last(self):
        info = self.cases["discard-zone-info"]["expect"]["ok"]["ok"]
        self.assertEqual(info["arenas"]["owner_controls"], ["privacy", "discard"])


if __name__ == "__main__":
    unittest.main()
