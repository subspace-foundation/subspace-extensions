"""The tools read and write text the same way on every platform, and a checkout keeps the spec and vectors LF.

    python -m unittest discover -s tools/tests -v
"""

import ast
import shutil
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
TOOLS = ROOT / "tools"


def text_mode(call, pos):
    mode = None
    if len(call.args) > pos and isinstance(call.args[pos], ast.Constant):
        mode = call.args[pos].value
    for k in call.keywords:
        if k.arg == "mode" and isinstance(k.value, ast.Constant):
            mode = k.value.value
    return mode is None or "b" not in str(mode)


MODE_CHARS = set("rwaxbt+")


def names_encoding(call):
    """Whether the call gives an encoding other than None."""
    return any(k.arg == "encoding" and not (isinstance(k.value, ast.Constant) and k.value.value is None)
               for k in call.keywords)


def unencoded(source):
    """Line numbers of read_text, write_text and text-mode open calls that name no encoding (or encoding=None)."""
    out = []
    for n in ast.walk(ast.parse(source)):
        if not isinstance(n, ast.Call) or names_encoding(n):
            continue
        f = n.func
        if isinstance(f, ast.Attribute) and f.attr in ("read_text", "write_text"):
            out.append(n.lineno)
        elif isinstance(f, ast.Name) and f.id == "open" and text_mode(n, 1):
            out.append(n.lineno)
        elif isinstance(f, ast.Attribute) and f.attr == "open" and isinstance(f.value, ast.Name) and f.value.id == "io":
            if text_mode(n, 1):
                out.append(n.lineno)  # io.open, as the builtin
        elif isinstance(f, ast.Attribute) and f.attr == "open":
            # Path.open(mode, ...): text unless the mode has "b". A first argument that is not a mode, as in
            # ZipFile.open("name"), is some other open and is left alone.
            first = n.args[0] if n.args else None
            if first is None:
                if text_mode(n, 0):
                    out.append(n.lineno)
            elif (isinstance(first, ast.Constant) and isinstance(first.value, str) and first.value
                  and set(first.value) <= MODE_CHARS and "b" not in first.value):
                out.append(n.lineno)
    return out


class EncodingsTest(unittest.TestCase):
    def test_every_text_read_and_write_names_an_encoding(self):
        bad = [f"{p.relative_to(ROOT)}:{line}" for p in sorted(TOOLS.rglob("*.py"))
               for line in unencoded(p.read_text(encoding="utf-8"))]
        self.assertEqual(bad, [], "name encoding=\"utf-8\": the platform's default is not UTF-8 everywhere")

    def test_finder(self):
        source = "\n".join([
            'p.read_text()',                       # 1: flagged
            'open("x")',                           # 2: flagged
            'open("x", "rb")',
            'p.open()',                            # 4: flagged
            'z.open("n")',                         # a zip member, not a mode
            'p.write_text(t, encoding="utf-8")',
            'open("x", "w", encoding="utf-8")',
            'p.open("w")',                         # 8: flagged
            'p.open("rb")',
            'io.open("x")',                        # 10: flagged
            'io.open("x", "wb")',
            'p.open("r", encoding="utf-8")',
            'p.read_text(encoding=None)',          # 13: flagged
            'p.open(mode="a")',                    # 14: flagged
        ])
        self.assertEqual(sorted(unencoded(source)), [1, 2, 4, 8, 10, 13, 14])


@unittest.skipUnless(shutil.which("git") and (ROOT / ".git").exists(), "not a git checkout")
class LineEndingsTest(unittest.TestCase):
    def attrs(self, path):
        out = subprocess.run(["git", "check-attr", "text", "eol", "--", path], cwd=ROOT, capture_output=True,
                             text=True, check=True).stdout
        return {line.split(": ")[1]: line.split(": ")[2] for line in out.splitlines()}

    def test_spec_and_vectors_are_lf(self):
        for path in ("spec/npc.md", "conformance/vectors/npc/run-quests.json", "conformance/README.md"):
            self.assertEqual(self.attrs(path), {"text": "auto", "eol": "lf"}, path)

    def test_fixtures_are_never_converted(self):
        for path in ("conformance/fixtures/zone-link/trail-run-1.0.0.feature.zip",
                     "conformance/fixtures/any/file.toml"):
            self.assertEqual(self.attrs(path)["text"], "unset", path)


if __name__ == "__main__":
    unittest.main()
