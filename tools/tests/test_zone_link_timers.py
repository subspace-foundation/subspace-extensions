"""zone-link's zone_info vectors: arenas.timers_max reports the case's policy TimersMax.

    python -m unittest discover -s tools/tests -v
"""

import json
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
VECTORS = REPO / "conformance/vectors/zone-link"
DEFAULT = 8  # TimersMax's default (zone-link, owner policy)


def zone_info_cases():
    for path in sorted(VECTORS.glob("*.json")):
        for case in json.loads(path.read_text(encoding="utf-8"))["cases"]:
            request = case["input"].get("request")
            if not isinstance(request, dict) or request.get("op") != "zone_info":
                continue
            ok = case["expect"].get("ok")
            answer = ok.get("ok") if isinstance(ok, dict) else None
            arenas = answer.get("arenas") if isinstance(answer, dict) else None
            if isinstance(arenas, dict) and "timers_max" in arenas:
                yield path.name, case, arenas["timers_max"]


class ZoneInfoTimersMax(unittest.TestCase):
    def test_reports_the_policy(self):
        # "A zone_info case may have policy's timers_max", and timers_max is TimersMax as in the owner policy.
        seen = given = 0
        for name, case, reported in zone_info_cases():
            policy = case["input"].get("policy") or {}
            with self.subTest(file=name, case=case["id"]):
                self.assertEqual(reported, policy.get("timers_max", DEFAULT))
            seen += 1
            given += "timers_max" in policy
        self.assertGreaterEqual(given, 1)
        self.assertGreaterEqual(seen - given, 1)  # the default of 8 is checked too


if __name__ == "__main__":
    unittest.main()
