"""The fixture tools/gen_feature_bundle_look_fixtures.py writes is the one committed, so CI notices
when it goes stale, as it does for every other generator.

    python -m unittest discover -s tools/tests -v
"""

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))
import gen_feature_bundle_look_fixtures as gen  # noqa: E402


class LookFixturesTest(unittest.TestCase):
    def test_up_to_date(self):
        self.assertEqual((gen.FIX / gen.OUT).read_bytes(), gen.build(),
                         "run python3 tools/gen_feature_bundle_look_fixtures.py")


if __name__ == "__main__":
    unittest.main()
