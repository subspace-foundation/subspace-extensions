"""Fixture and vectors for zone-link 0.35.1: more cases for Settings step 3.

Writes conformance/fixtures/zone-link/trail-run-1.0.0.feature.zip and
conformance/vectors/zone-link/zone-value-step3.json together, so the hashes the cases give are always those of
the fixture. The zip is built byte for byte the same each run (stored entries and fixed times, as the other
fixtures). Its pack is example.look-hud-1.0.0, read as it is from look-race-1.0.0.feature.zip. Each case is the
zone-value-overridden-invalid case of zone-value-overridden.json with its feature, settings, request and expected
problems changed. Every name and number is invented.

    python3 tools/gen_zone_link_step3.py [--check]
"""

import copy
import hashlib
import io
import json
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FIX = Path("conformance/fixtures/zone-link")
VEC = Path("conformance/vectors/zone-link")
BUNDLE = FIX / "trail-run-1.0.0.feature.zip"
OUT = VEC / "zone-value-step3.json"
PACK_SOURCE = FIX / "look-race-1.0.0.feature.zip"
TEMPLATE = VEC / "zone-value-overridden.json"
PACK_NAME = "pack/example.look-hud-1.0.0.zip"
SPEC_VERSION = "0.35.1"

MODULE = '''id = "trail_run"
name = "Trail run"
version = "1.0.0"
api = "0.4.0"
pack = "example.look-hud"

[[setting]]
key = "RoundSecs"
type = "int"
label = "Round length"
unit = "seconds"
min = 60
max = 3600
default = 300

[[setting]]
key = "Laps"
type = "int"
label = "Laps"
min = 1
max = 9
default = 3

[[setting]]
key = "Route"
type = "path"
label = "Route"
min = 2
max = 6
default = [[1, 1], [2, 2], [3, 3]]

[[setting]]
key = "Halts"
type = "stops"
label = "Halts on the route"
path = "Route"
max = 2
default = []

[[setting]]
key = "Detour"
type = "path"
label = "Detour"

[[setting]]
key = "Rests"
type = "stops"
label = "Rests on the detour"
path = "Detour"
max = 2
default = []

[[setting]]
key = "Checkpoints"
type = "regions"
label = "Checkpoints"
max = 3
default = ["goal_a"]
'''
MAIN = '-- Trail run: the server half.\non("player.enter", function(p) end)\n'
FEATURE = '''id = "example.trail-run"
version = "1.0.0"
name = "Trail run"
summary = "Run the arena's trail and stop where it says."
license = "MIT"
module = "server/"
pack = {{ id = "example.look-hud", version = "1.0.0", sha256 = "{pack_sha}" }}

[requires]
server_api = ">=0.4"
client_api = ">=0.15"

[uses]
store = "module"

[pack_settings.start]
type = "point"
'''

# what every arena sets for itself, unless a case says otherwise
ARENA = {"RoundSecs": "600", "Laps": "3", "Route": "1,1;2,2;3,3", "Halts": "0", "Detour": "4,4;5,5",
         "Rests": "0", "Checkpoints": "goal_a", "start": "5,5", "look.panel_scale": "1.0"}
S3 = "step 3 reports it with arena null"


def build_zip(files):
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_STORED) as z:
        for path, data in files.items():
            if isinstance(data, str):
                data = data.encode()
            info = zipfile.ZipInfo(path, date_time=(1980, 1, 1, 0, 0, 0))
            info.compress_type = zipfile.ZIP_STORED
            info.external_attr = 0o644 << 16
            info.create_system = 3  # Unix, whatever the platform
            z.writestr(info, data)
    return buf.getvalue()


def pack_bytes(root=ROOT):
    return zipfile.ZipFile(root / PACK_SOURCE).read(PACK_NAME)


def bundle_bytes(root=ROOT):
    pack = pack_bytes(root)
    feature = FEATURE.format(pack_sha=hashlib.sha256(pack).hexdigest())
    return build_zip({"feature.toml": feature, "server/module.toml": MODULE, "server/main.lua": MAIN,
                      PACK_NAME: pack})


def vectors(root=ROOT):
    pack_sha = hashlib.sha256(pack_bytes(root)).hexdigest()
    sha = hashlib.sha256(bundle_bytes(root)).hexdigest()
    src = json.loads((root / TEMPLATE).read_text(encoding="utf-8"))
    template = next(c for c in src["cases"] if c["id"] == "zone-value-overridden-invalid")

    def trail(cid, desc, zone, args, problems, arena=ARENA):
        c = copy.deepcopy(template)
        c["id"] = f"step3-{cid}"
        c["description"] = desc + " (said outright in 0.35.1)."
        st = {"zone": dict(zone), "0": dict(arena), "duel": dict(arena), "pub": dict(arena)}
        c["input"]["installed"] = [{"bundle_file": f"zone-link/{BUNDLE.name}", "scope": "zone", "arenas": [],
                                    "pack_required": False, "settings": st, "status_errors": {}, "log": []}]
        c["input"]["request"]["args"] = {"id": "example.trail-run", "target": "zone", "settings": args}
        c["expect"]["ok"]["frames"][0]["error"]["settings"] = [
            {"arena": a, "key": k, "problem": p} for a, k, p in problems]
        after = c["expect"]["ok"]["after"]
        after["features"][0].update({
            "id": "example.trail-run", "version": "1.0.0", "sha256": sha, "name": "Trail run",
            "module": "trail_run",
            "pack": {"id": "example.look-hud", "version": "1.0.0", "sha256": pack_sha, "required": False},
            "uses": {"ledger": None, "store": "module", "scope": ["zone", "arena"]},
            "settings": st})
        after["audit"][0].update({"id": "example.trail-run", "from": "1.0.0", "to": "1.0.0", "sha256": sha})
        return c

    cases = [
        trail("order", "A trail-run feature with scope zone: a module, a point pack choice start and a pack with "
              "look settings, every arena (0, duel and pub) setting its own values except Laps. "
              "configure_feature on target zone writes, in this order, look.panel_scale 9 (above the scale's max "
              "of 1.5), start 2000,5 (a tile beyond 1023), RoundSecs 30 (below its min of 60) and Laps 0 (below "
              "its min of 1). No arena sets its own Laps, so the zone's value holds in every arena and step 2 "
              "reports it for each arena in name order; the other three hold in none, so step 3 reports them "
              "after, the module setting, then the pack choice, then the look setting, whatever order the request "
              "gives",
              {}, {"look.panel_scale": "9", "start": "2000,5", "RoundSecs": "30", "Laps": "0"},
              [("0", "Laps", "invalid"), ("duel", "Laps", "invalid"), ("pub", "Laps", "invalid"),
               (None, "RoundSecs", "invalid"), (None, "start", "invalid"), (None, "look.panel_scale", "invalid")],
              arena={k: v for k, v in ARENA.items() if k != "Laps"}),
        trail("stops-twice", "The same feature, configure_feature on target zone writing Halts 1,1: point 1 "
              "twice, not in increasing order. Every arena sets its own Halts, so " + S3 + ", with no map",
              {}, {"Halts": "1,1"}, [(None, "Halts", "invalid")]),
        trail("region-twice", "The same feature, configure_feature on target zone writing Checkpoints "
              "goal_a,goal_a: one region twice. Every arena sets its own Checkpoints, so " + S3 + ": a region "
              "named twice is checked with no map, though whether goal_a is on a map is not",
              {}, {"Checkpoints": "goal_a,goal_a"}, [(None, "Checkpoints", "invalid")]),
        trail("stops-zone-path", "The zone sets Route to four tiles; every arena sets its own Route and Halts. "
              "configure_feature on target zone writes Halts 0,3 and RoundSecs 30: Halts is checked against the "
              "path's zone value, whose points are 0 to 3, so it is valid, and only RoundSecs is reported",
              {"Route": "1,1;2,2;3,3;4,4"}, {"Halts": "0,3", "RoundSecs": "30"}, [(None, "RoundSecs", "invalid")]),
        trail("stops-path-written", "The zone sets no Route; every arena sets its own Route and Halts. "
              "configure_feature on target zone writes Route as four tiles and Halts 0,3, with RoundSecs 30: Halts "
              "is checked against the path's zone value as the op leaves it, four tiles, not the three-tile "
              "default it had before the op, so it is valid, and only RoundSecs is reported",
              {}, {"Route": "1,1;2,2;3,3;4,4", "Halts": "0,3", "RoundSecs": "30"},
              [(None, "RoundSecs", "invalid")]),
        trail("stops-path-default", "The zone sets no Route; every arena sets its own. configure_feature on "
              "target zone writes Halts 0,3: with no zone value for the path, Halts is checked against the path's "
              "default, three tiles, points 0 to 2, so point 3 is none of them and " + S3,
              {}, {"Halts": "0,3"}, [(None, "Halts", "invalid")]),
        trail("stops-path-invalid", "configure_feature on target zone writes Route banana, not a path's text "
              "form, and Halts 0,3. Every arena sets its own of both, so step 3 checks both: Route is invalid, and "
              "with no valid zone value for the path Halts is checked against its default, three tiles, so it is "
              "invalid too, after Route in manifest order",
              {}, {"Route": "banana", "Halts": "0,3"}, [(None, "Route", "invalid"), (None, "Halts", "invalid")]),
        trail("stops-no-path", "Detour is a path with no default, which every arena sets but the zone does not. "
              "configure_feature on target zone writes Rests 0,7 and RoundSecs 30: with no valid zone value and no "
              "default for its path, Rests is checked for its text form, order and count only, not against any "
              "path's points, so it is not invalid and only RoundSecs is reported",
              {}, {"Rests": "0,7", "RoundSecs": "30"}, [(None, "RoundSecs", "invalid")]),
    ]
    # runs in none: the template's beacon-run feature, in a zone with no arenas
    c = copy.deepcopy(template)
    c["id"] = "step3-runs-in-none"
    c["description"] = ("The beacon-run feature with scope zone, in a zone that has no arenas, so it runs in none. "
                        "configure_feature on target zone writes RoundSecs 30, below its min of 60: no arena reads "
                        "it, so step 2 checks nothing, and step 3 reports it with arena null (said outright in "
                        "0.35.1).")
    c["input"]["zone"]["arenas"] = []
    c["input"]["zone"]["players"] = 0
    c["input"]["installed"][0]["settings"] = {"zone": {"Goal": "goal_a"}}
    c["input"]["groups"]["duel owner"]["arenas"] = {}
    f = c["expect"]["ok"]["after"]["features"][0]
    f["settings"] = {"zone": {"Goal": "goal_a"}}
    f["status"] = []
    cases.append(c)

    out = {k: v for k, v in src.items() if k != "cases"}
    out["spec_version"] = SPEC_VERSION
    out["description"] = ("Settings step 3, more cases: its order across module settings, pack choices and look "
                          "settings; a stops or regions value naming one twice; the path a stops value is checked "
                          "against; and a feature that runs in no arena.")
    out["cases"] = cases
    return (json.dumps(out, indent=2, ensure_ascii=False) + "\n").encode("utf-8")


def outputs(root=ROOT):
    return {BUNDLE: bundle_bytes(root), OUT: vectors(root)}


def main(root=ROOT, argv=None):
    """Write the fixture and the vectors, or with --check only compare them. Returns the exit status: 0, or 1 with
    a message on stderr when they are out of date (--check) or an argument is unknown. --check never writes."""
    argv = sys.argv[1:] if argv is None else argv
    unknown = [a for a in argv if a != "--check"]
    if unknown:
        print(f"unknown argument {unknown[0]!r}: the only one is --check", file=sys.stderr)
        return 1
    files = outputs(root)
    if "--check" in argv:
        stale = [str(p) for p, data in files.items() if not (root / p).exists() or (root / p).read_bytes() != data]
        if stale:
            print(f"{', '.join(stale)} out of date: run python3 tools/gen_zone_link_step3.py", file=sys.stderr)
            return 1
        return 0
    for p, data in files.items():
        (root / p).write_bytes(data)
    print(f"wrote {BUNDLE} and {OUT}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
