"""The zone-link owner-scripts vectors are what tools/gen_zone_link_owner_scripts.py writes.

    python -m unittest discover -s tools/tests -v
"""

import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import gen_zone_link_owner_scripts as gen  # noqa: E402
from zone_link_content import missing_npc_pack  # noqa: E402


class OwnerScriptsVectorsTest(unittest.TestCase):
    def test_up_to_date(self):
        self.assertEqual(gen.OUT.read_text(encoding="utf-8"), gen.render(),
                         "owner-scripts.json is out of date: run tools/gen_zone_link_owner_scripts.py")

    def test_answers_have_npc_pack(self):
        doc = json.loads(gen.render())
        for c in doc["cases"]:
            with self.subTest(case=c["id"]):
                self.assertEqual(missing_npc_pack(c["expect"]), [])

    def test_ids_unique(self):
        ids = [c["id"] for c in gen.CASES]
        self.assertEqual(len(ids), len(set(ids)))


if __name__ == "__main__":
    unittest.main()
