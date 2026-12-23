"""Every arena_content answer in a zone-link vector file written at 0.19.0 or later has npc_pack.

Since zone-link 0.19.0 arena_content always has npc_pack, and the harness lets a content without it compare
as one with npc_pack null only for results written before 0.19.0. An answer is recognised by its members:
arena, settings, map, pending_map, files, pack and features.

    python -m unittest discover -s tools/tests -v
"""

from __future__ import annotations

import json
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
VECTORS = REPO / "conformance" / "vectors" / "zone-link"
CONTENT_KEYS = {"arena", "settings", "map", "pending_map", "files", "pack", "features"}


def missing(x, path=""):
    """Paths of the arena_content answers under x that lack npc_pack."""
    out = []
    if isinstance(x, dict):
        if CONTENT_KEYS <= set(x) and "npc_pack" not in x:
            out.append(path or "/")
        for k, v in x.items():
            out += missing(v, f"{path}/{k}")
    elif isinstance(x, list):
        for i, v in enumerate(x):
            out += missing(v, f"{path}/{i}")
    return out


def version(doc):
    return tuple(int(p) for p in doc["spec_version"].split("."))


class NpcPackTest(unittest.TestCase):
    def test_answers_since_0_19_have_npc_pack(self):
        checked = 0
        for p in sorted(VECTORS.glob("*.json")):
            doc = json.loads(p.read_text())
            if version(doc) < (0, 19, 0):
                continue
            for c in doc["cases"]:
                with self.subTest(file=p.name, case=c["id"]):
                    self.assertEqual(missing(c.get("expect")), [])
                checked += 1
        self.assertGreater(checked, 0)

    def test_finds_an_answer_without_npc_pack(self):
        content = {k: None for k in CONTENT_KEYS}
        expect = {"ok": {"frames": [{"ok": dict(content)}], "after": {"content": dict(content, npc_pack=None)}}}
        self.assertEqual(missing(expect), ["/ok/frames/0/ok"])


if __name__ == "__main__":
    unittest.main()
