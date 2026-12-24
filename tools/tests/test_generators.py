"""Every generator in tools/ takes the same command line, writes nothing unless asked, and what it writes is
committed.

    python -m unittest discover -s tools/tests -v
"""

import contextlib
import importlib
import io
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
TOOLS = ROOT / "tools"
sys.path.insert(0, str(TOOLS))
import genargs  # noqa: E402

# imported by other generators and never run itself
LIBRARIES = {"gen_quest_cases"}
GENERATORS = sorted(p.stem for p in TOOLS.glob("gen_*.py") if p.stem not in LIBRARIES)
# these two keep a main(root, argv) of their own, tested in their own test files
OWN_MAIN = {"gen_spec_index", "gen_zone_link_step3"}


def snapshot():
    """Every file under conformance/ and spec/ with its size and modification time."""
    out = {}
    for top in ("conformance", "spec"):
        for p in (ROOT / top).rglob("*"):
            if p.is_file():
                st = p.stat()
                out[p] = (st.st_size, st.st_mtime_ns)
    return out


def run_script(stem, *args):
    env = {"PATH": os.environ.get("PATH", "/usr/bin:/bin"), "HOME": os.environ.get("HOME", "/")}
    return subprocess.run([sys.executable, str(TOOLS / f"{stem}.py"), *args], capture_output=True, text=True,
                          cwd=ROOT, env=env)


class GenargsTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)
        self.a, self.b = self.dir / "a.json", self.dir / "sub" / "b.zip"

    def tearDown(self):
        self.tmp.cleanup()

    def outputs(self):
        return {self.a: "{\n  \"é\": 1\n}\n", self.b: b"PK\x00"}

    def run_quiet(self, argv, outputs=None):
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()) as err:
            code = genargs.run(outputs or self.outputs, "gen_x.py", argv)
        return code, err.getvalue()

    def test_write_is_utf8_bytes_as_given(self):
        self.assertEqual(self.run_quiet([])[0], 0)
        self.assertEqual(self.a.read_bytes(), "{\n  \"é\": 1\n}\n".encode("utf-8"))
        self.assertEqual(self.b.read_bytes(), b"PK\x00")

    def test_check(self):
        code, err = self.run_quiet(["--check"])
        self.assertEqual(code, 1)
        self.assertIn("out of date", err)
        self.assertFalse(self.a.exists() or self.b.exists())
        self.run_quiet([])
        self.assertEqual(self.run_quiet(["--check"])[0], 0)
        self.b.write_bytes(b"stale")
        self.assertEqual(self.run_quiet(["--check"])[0], 1)
        self.assertEqual(self.b.read_bytes(), b"stale")

    def test_unknown_argument_builds_and_writes_nothing(self):
        built = []

        def outputs():
            built.append(1)
            return self.outputs()
        for argv in (["--chek"], ["--check", "x"], ["-c"]):
            code, err = self.run_quiet(argv, outputs)
            self.assertEqual(code, 1, argv)
            self.assertIn("unknown argument", err)
        self.assertEqual(built, [])
        self.assertFalse(self.a.exists() or self.b.exists())


class GeneratorsTest(unittest.TestCase):
    def test_every_generator_is_a_script(self):
        for stem in GENERATORS:
            self.assertIn('if __name__ == "__main__":', (TOOLS / f"{stem}.py").read_text(encoding="utf-8"), stem)

    def test_outputs_committed(self):
        # what each generator writes, zips included, is what the repository holds
        for stem in GENERATORS:
            if stem in OWN_MAIN:
                continue
            gen = importlib.import_module(stem)
            for path, data in gen.outputs().items():
                self.assertEqual(Path(path).read_bytes(), genargs.as_bytes(data),
                                 f"{Path(path).name}: run python3 tools/{stem}.py")

    def test_import_writes_nothing(self):
        before = snapshot()
        for stem in GENERATORS:
            r = subprocess.run([sys.executable, "-c", f"import {stem}"], capture_output=True, text=True,
                               cwd=TOOLS)
            self.assertEqual(r.returncode, 0, f"{stem}: {r.stderr[-500:]}")
        self.assertEqual(snapshot(), before)

    def test_command_line(self):
        before = snapshot()
        for stem in GENERATORS:
            r = run_script(stem, "--chek")
            self.assertEqual(r.returncode, 1, stem)
            self.assertIn("unknown argument", r.stderr, stem)
            r = run_script(stem, "--check")
            self.assertEqual(r.returncode, 0, f"{stem}: {r.stderr[-500:]}")
        self.assertEqual(snapshot(), before)


if __name__ == "__main__":
    unittest.main()
