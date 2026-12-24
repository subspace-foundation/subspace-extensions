"""The step-3 fixture and vectors are the ones tools/gen_zone_link_step3.py builds, and their hashes agree.

    python -m unittest discover -s tools/tests -v
"""

import contextlib
import hashlib
import io
import json
import shutil
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))
import gen_zone_link_step3 as gen  # noqa: E402


class StepThreeTest(unittest.TestCase):
    def test_up_to_date(self):
        for path, data in gen.outputs().items():
            self.assertEqual((ROOT / path).read_bytes(), data, f"{path}: run python3 tools/gen_zone_link_step3.py")

    def test_hashes_agree(self):
        bundle = (ROOT / gen.BUNDLE).read_bytes()
        pack = zipfile.ZipFile(io.BytesIO(bundle)).read(gen.PACK_NAME)
        # the pack is look-hud as the look-race fixture has it, byte for byte
        self.assertEqual(pack, zipfile.ZipFile(ROOT / gen.PACK_SOURCE).read(gen.PACK_NAME))
        sha, pack_sha = hashlib.sha256(bundle).hexdigest(), hashlib.sha256(pack).hexdigest()
        self.assertIn(f'sha256 = "{pack_sha}"', zipfile.ZipFile(io.BytesIO(bundle)).read("feature.toml").decode())
        cases = json.loads((ROOT / gen.OUT).read_text(encoding="utf-8"))["cases"]
        trail = [c for c in cases if c["input"]["installed"][0]["bundle_file"] == f"zone-link/{gen.BUNDLE.name}"]
        self.assertEqual(len(trail), len(cases) - 1)
        for c in trail:
            after = c["expect"]["ok"]["after"]
            self.assertEqual(after["features"][0]["sha256"], sha, c["id"])
            self.assertEqual(after["features"][0]["pack"]["sha256"], pack_sha, c["id"])
            self.assertEqual(after["audit"][0]["sha256"], sha, c["id"])

    def test_check_and_arguments(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for p in (gen.PACK_SOURCE, gen.TEMPLATE, gen.BUNDLE, gen.OUT):
                (root / p).parent.mkdir(parents=True, exist_ok=True)
                shutil.copy(ROOT / p, root / p)
            self.assertEqual(gen.main(root, ["--check"]), 0)
            (root / gen.BUNDLE).write_bytes(b"stale")
            before = (root / gen.OUT).read_bytes()
            for argv in (["--check"], ["--chek"]):
                with contextlib.redirect_stderr(io.StringIO()):
                    self.assertEqual(gen.main(root, argv), 1, argv)
                self.assertEqual((root / gen.BUNDLE).read_bytes(), b"stale", argv)
                self.assertEqual((root / gen.OUT).read_bytes(), before, argv)
            with contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(gen.main(root, []), 0)
            self.assertEqual(gen.main(root, ["--check"]), 0)


if __name__ == "__main__":
    unittest.main()
