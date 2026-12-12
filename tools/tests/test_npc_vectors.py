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
    def test_vectors_are_up_to_date(self):
        for name, text in gen_npc_vectors.render().items():
            path = gen_npc_vectors.OUT / name
            self.assertTrue(path.exists(), f"{name} is missing: run python3 tools/gen_npc_vectors.py")
            self.assertEqual(path.read_text(), text, f"{name} is out of date: run python3 tools/gen_npc_vectors.py")

    def test_examples_are_clean(self):
        gen_npc_vectors.render()
        cases = gen_npc_vectors.FILES["examples"]
        for case in cases:
            self.assertEqual(case["expect"]["ok"]["problems"], [], case["id"])


if __name__ == "__main__":
    unittest.main()
