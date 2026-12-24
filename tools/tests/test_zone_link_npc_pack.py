"""Every arena_content answer in a zone-link vector file written at 0.19.0 or later has npc_pack.

Since zone-link 0.19.0 arena_content always has npc_pack, and the harness lets a content without it compare
as one with npc_pack null only for results written before 0.19.0. An answer is recognised by arena, settings
and pending_map (zone_link_content.CONTENT_SIGNATURE), so one that lacks some other member is still found.

    python -m unittest discover -s tools/tests -v
"""

from __future__ import annotations

import json
import sys
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "tools"))
from zone_link_content import CONTENT_KEYS, missing_npc_pack, with_npc_pack  # noqa: E402

VECTORS = REPO / "conformance" / "vectors" / "zone-link"


def version(doc):
    return tuple(int(p) for p in doc["spec_version"].split("."))


class NpcPackTest(unittest.TestCase):
    def test_answers_since_0_19_have_npc_pack(self):
        checked = 0
        for p in sorted(VECTORS.glob("*.json")):
            doc = json.loads(p.read_text(encoding="utf-8"))
            if version(doc) < (0, 19, 0):
                continue
            for c in doc["cases"]:
                with self.subTest(file=p.name, case=c["id"]):
                    self.assertEqual(missing_npc_pack(c.get("expect")), [])
                checked += 1
        self.assertGreater(checked, 0)

    def test_finds_an_answer_without_npc_pack(self):
        content = {k: None for k in CONTENT_KEYS}
        expect = {"ok": {"frames": [{"ok": dict(content)}], "after": {"content": dict(content, npc_pack=None)}}}
        self.assertEqual(missing_npc_pack(expect), ["/ok/frames/0/ok"])

    def test_finds_an_answer_missing_another_member_too(self):
        partial = {k: None for k in CONTENT_KEYS if k != "features"}
        self.assertEqual(missing_npc_pack({"ok": partial}), ["/ok"])

    def test_other_results_are_not_answers(self):
        for other in ({"arena": "a", "settings": []}, {"arena": "a", "map": None, "pending": None},
                      {"arena": "a", "files": []}, {"arena": "a", "timers": []}):
            with self.subTest(other=sorted(other)):
                self.assertEqual(missing_npc_pack({"ok": other}), [])

    def test_with_npc_pack_fills_after_pack(self):
        x = [{"ok": {k: None for k in ("arena", "settings", "map", "pending_map", "files", "pack", "features")}}]
        with_npc_pack(x)
        keys = list(x[0]["ok"])
        self.assertEqual(keys[keys.index("pack") + 1], "npc_pack")
        self.assertIsNone(x[0]["ok"]["npc_pack"])
        self.assertEqual(missing_npc_pack(x), [])


if __name__ == "__main__":
    unittest.main()
