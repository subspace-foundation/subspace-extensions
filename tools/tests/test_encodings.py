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


def unencoded(source):
    """Line numbers of read_text, write_text and text-mode open calls that name no encoding."""
    out = []
    for n in ast.walk(ast.parse(source)):
        if not isinstance(n, ast.Call) or any(k.arg == "encoding" for k in n.keywords):
            continue
        f = n.func
        if isinstance(f, ast.Attribute) and f.attr in ("read_text", "write_text"):
            out.append(n.lineno)
        elif isinstance(f, ast.Name) and f.id == "open" and text_mode(n, 1):
            out.append(n.lineno)
        elif isinstance(f, ast.Attribute) and f.attr == "open" and text_mode(n, 0) and not n.args:
            out.append(n.lineno)  # Path.open() with no mode
    return out


class EncodingsTest(unittest.TestCase):
    def test_every_text_read_and_write_names_an_encoding(self):
        bad = [f"{p.relative_to(ROOT)}:{line}" for p in sorted(TOOLS.rglob("*.py"))
               for line in unencoded(p.read_text(encoding="utf-8"))]
        self.assertEqual(bad, [], "name encoding=\"utf-8\": the platform's default is not UTF-8 everywhere")

    def test_finder(self):
        self.assertEqual(unencoded('p.read_text()\nopen("x")\nopen("x", "rb")\np.open()\nz.open("n")\n'
                                   'p.write_text(t, encoding="utf-8")\nopen("x", "w", encoding="utf-8")\n'),
                         [1, 2, 4])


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
