"""Vectors for zone-link 0.29.0: feature graphics (set_arena_feature_graphics, slot clashes, the zone's graphics file).

Writes conformance/fixtures/zone-link/gfx-*.feature.zip and conformance/vectors/zone-link/graphics.json. The cases
start from owner-features.json's "set" case (its zone, records and log) and install two invented mode bundles with
graphics slots (feature-bundle 0.12.0). Every expected answer is written here from the page. Pictures are built
as tools/gen_feature_bundle_graphics.py builds them, so no zlib version changes a byte, and the bundles are signed by
the published test key: Ed25519 signatures are deterministic, so they are kept here and made with openssl only
for a new archive. Every name and number is invented.

    python3 tools/gen_zone_link_graphics.py [--check]
"""

import copy
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import gen_feature_bundle_graphics as fb  # noqa: E402

VEC = ROOT / "conformance" / "vectors"
FIX = ROOT / "conformance" / "fixtures" / "zone-link"
OUT = VEC / "zone-link" / "graphics.json"
SPEC_VERSION = "0.29.0"

TEST_KEY = ROOT / "conformance" / "test-keys" / "test-fixtures-look.key"
TEST_PUB = "b35975e6bf4132db218df12e1f400b0fc4a522f281876a26b0ace680051da6be"
SIGS = {
    "b5ac22e83f5334d1e89e2246af2ec1b989418ca35c9e67d25813e202e3956175":
        "64256ff58b2e93320d4cae3a522f695023e79c8f011aec466172644099389a48fd1afaadaaf56200682f8eec67c3cbb194d08a41330085bfb3a2c81b9f693400",
}

HUNT, RELAY = "example.beacon-hunt", "example.relay-race"
SITE = "https://subspacefoundation.com"


def hunt_zip():
    toml = ('id = "example.beacon-hunt"\nversion = "1.0.0"\nname = "Beacon hunt"\n'
            'summary = "Find the beacon and carry it home."\nlicense = "MIT"\nmodule = "server/"\n\n'
            '[requires]\nserver_api = ">=0.4"\n\n[uses]\nscope = ["arena"]\n\n[owner]\nsettings = {}\n'
            '\n[[graphics_slot]]\nid = "flag"\nlabel = "Flag"\nsheet = "flag"\nstock = "graphics/flag.png"\n'
            '\n[[graphics_slot]]\nid = "beacon"\nlabel = "Beacon"\nobject = 7000\nmax_width = 96\nmax_height = 96\n'
            'stock = "graphics/beacon.bmp"\n')
    module = 'id = "beacon_hunt"\nname = "Beacon hunt"\nversion = "1.0.0"\napi = "0.4.0"\n'
    return fb.build_zip({"feature.toml": toml, "server/module.toml": module, "server/main.lua": "-- hunt\n",
                         "graphics/flag.png": fb.png(160, 32), "graphics/beacon.bmp": fb.bmp(96, 96)})


def relay_zip():
    toml = ('id = "example.relay-race"\nversion = "1.0.0"\nname = "Relay race"\n'
            'summary = "Pass the baton round the course."\nlicense = "MIT"\nmodule = "server/"\n\n'
            '[requires]\nserver_api = ">=0.4"\n\n[uses]\nscope = ["arena"]\n\n[owner]\nsettings = {}\n'
            '\n[[graphics_slot]]\nid = "baton"\nlabel = "Baton"\nobject = 7000\nmax_width = 64\nmax_height = 64\n')
    module = 'id = "relay_race"\nname = "Relay race"\nversion = "1.0.0"\napi = "0.4.0"\n'
    return fb.build_zip({"feature.toml": toml, "server/module.toml": module, "server/main.lua": "-- relay\n"})


ZIPS = {"gfx-hunt-1.0.0.feature.zip": hunt_zip(), "gfx-relay-1.0.0.feature.zip": relay_zip()}
SHA = {n: hashlib.sha256(d).hexdigest() for n, d in ZIPS.items()}
HUNT_SHA, RELAY_SHA = SHA["gfx-hunt-1.0.0.feature.zip"], SHA["gfx-relay-1.0.0.feature.zip"]


def gfx_name(fid):
    return "zlgfx-" + hashlib.sha256(fid.encode()).hexdigest()[:16] + ".lvz"


def signature(sha):
    if sha not in SIGS:
        import subprocess
        import tempfile
        with tempfile.NamedTemporaryFile() as msg:
            msg.write(f"feature-bundle/1 sign\n{sha}\n".encode())
            msg.flush()
            SIGS[sha] = subprocess.run(["openssl", "pkeyutl", "-sign", "-rawin", "-inkey", str(TEST_KEY),
                                        "-in", msg.name], check=True, capture_output=True).stdout.hex()
        print(f"new signature for {sha}: add it to SIGS", file=sys.stderr)
    return f"feature-bundle-signature 1\nkey {TEST_PUB}\nsig {SIGS[sha]}\n"


def base():
    cases = json.loads((VEC / "zone-link" / "owner-features.json").read_text())["cases"]
    inp = copy.deepcopy(next(c for c in cases if c["id"] == "set")["input"])
    inp["keys"] = inp["keys"] + [TEST_PUB]
    inp["owner_list"] = [HUNT, RELAY]
    inp["fetch"] = {}
    inp["installed"] = [{"bundle_file": "zone-link/gfx-hunt-1.0.0.feature.zip", "scope": "arena", "arenas": ["duel"],
                         "settings": {"duel": {}}, "pack_required": False, "owner_arenas": ["duel"]}]
    return inp


RELAY_STAFF = {"bundle_file": "zone-link/gfx-relay-1.0.0.feature.zip", "scope": "arena", "arenas": ["duel"],
               "settings": {"duel": {}}, "pack_required": False}


def pick_of(data, kind):
    return {"sha256": hashlib.sha256(data).hexdigest(), "size": len(data), "type": kind}


def hunt_entry(picks=None, owner=True):
    picks = picks or {}
    return {"id": HUNT, "version": "1.0.0", "sha256": HUNT_SHA, "name": "Beacon hunt", "module": "beacon_hunt",
            "pack": None, "settings": {}, "state": "running", "error": None,
            "graphics": {"flag": picks.get("flag"), "beacon": picks.get("beacon")},
            "graphics_name": gfx_name(HUNT)}


def listed(fid, sha, name, module):
    return {"id": fid, "version": "1.0.0", "sha256": sha, "name": name, "module": module, "pack": None,
            "scope": "arena", "arenas": ["duel"], "uses": {"ledger": None, "store": "none", "scope": ["arena"]},
            "settings": {"duel": {}}, "status": [{"arena": "duel", "state": "running", "error": None}]}


HUNT_LISTED = listed(HUNT, HUNT_SHA, "Beacon hunt", "beacon_hunt")
RELAY_LISTED = listed(RELAY, RELAY_SHA, "Relay race", "relay_race")


def content(features):
    return {"arena": "duel", "settings": [], "map": None, "pending_map": None, "files": [], "pack": None,
            "npc_pack": None, "features": features}


def sorted_records(inp):
    return sorted(inp["records"], key=lambda r: r["name"])


def duel_record(inp):
    return next(r for r in inp["records"] if r["name"] == "duel")


CASES = []


def case(cid, description, inp, frames, after, tags=None, section="set_arena_feature_graphics"):
    c = {"id": cid, "description": description, "section": section, "op": "answer", "input": inp,
         "expect": {"ok": {"frames": frames, "after": after}}}
    if tags:
        c["tags"] = tags
    CASES.append(c)


def req(inp, binding, args, op="set_arena_feature_graphics"):
    inp["request"] = {"type": "req", "id": "r1", "op": op, "binding": binding, "args": args}
    return inp


def err(code, stage=None, **members):
    e = {"code": code, "message": "", "stage": stage, "rolled_back": False}
    e.update(members)
    return [{"type": "res", "id": "r1", "error": e}]


def unchanged(inp, features, entries, audit=None, content_null=False):
    return {"records": sorted_records(inp), "events": [], "features": features, "blocked": False,
            "audit": audit or [], "content": None if content_null else content(entries)}


def audit(binding, name, result, op="set_arena_feature_graphics", frm="1.0.0", sha=None):
    return [{"binding": binding, "name": name, "op": op, "id": HUNT if op != "install_arena_feature" else RELAY,
             "from": frm, "to": "1.0.0", "sha256": sha or HUNT_SHA, "result": result}]


def ok_case(cid, description, inp, binding, player, picks_arg, entry_picks, tags=None):
    req(inp, binding, {"name": "duel", "id": HUNT, "picks": picks_arg})
    entry = hunt_entry(entry_picks)
    event = {"seq": 12, "at": inp["now"], "arena": "duel", "kind": "changed", "owner": "duel owner", "by": player,
             "reason": None, "change": {"what": "feature_graphics", "id": HUNT,
                                        "picks": {k: (v["sha256"] if v else None) for k, v in picks_arg.items()}}}
    frames = [{"type": "res", "id": "r1", "ok": {"arena": "duel", "feature": entry}},
              {"type": "arena_event", "event": event, "record": duel_record(inp)}]
    after = {"records": sorted_records(inp), "events": [event], "features": [HUNT_LISTED], "blocked": False,
             "audit": audit(binding, player, "done"), "content": content([entry])}
    case(cid, description, inp, frames, after, tags)


def picture(inp, path, data):
    url = f"{SITE}/uploads/{path}"
    inp["fetch"][url] = {"data_hex": data.hex()}
    return {"url": url, "sha256": hashlib.sha256(data).hexdigest(), "size": len(data),
            "type": "png" if path.endswith(".png") else "bmp"}


def build():
    # --- done ---
    inp = base()
    beacon = fb.png(64, 48)
    arg = {"beacon": picture(inp, "beacon.png", beacon)}
    ok_case("gfx-set-object", "An owner picks a 64x48 PNG for the beacon object slot (at most 96x96): the zone "
            "fetches it from the site, checks its header and fit, and rebuilds the arena's graphics file, whose name "
            "it chooses.", inp, "b_owner", "duel owner", arg, {"beacon": pick_of(beacon, "png")})

    inp = base()
    old = fb.bmp(32, 32)
    inp["installed"][0]["graphics"] = {"duel": {"beacon": {"data_hex": old.hex(), "type": "bmp"}}}
    flag = fb.png(160, 32)
    arg = {"flag": picture(inp, "flag.png", flag), "beacon": None}
    ok_case("gfx-set-sheet-and-clear", "A picture for the flag sheet slot, exactly 160x32, and null for the beacon, "
            "which had a pick: it goes back to its stock picture.", inp, "b_owner", "duel owner", arg,
            {"flag": pick_of(flag, "png")})

    inp = base()
    beacon = fb.bmp(96, 96)
    arg = {"beacon": picture(inp, "beacon.bmp", beacon)}
    ok_case("gfx-set-staff", "A sysop with zonelink_features picks pictures in an owner's arena.", inp, "b_sys",
            "zone sysop", arg, {"beacon": pick_of(beacon, "bmp")})

    # --- authorization and state ---
    for cid, binding, why in (("gfx-other-owner", "b_race", "another arena's owner"),
                              ("gfx-player", "b_none", "a player with no rights there")):
        inp = base()
        req(inp, binding, {"name": "duel", "id": HUNT, "picks": {"beacon": picture(inp, "b.png", fb.png(8, 8))}})
        case(cid, f"Picks in an arena by {why} are forbidden.", inp, err("forbidden"),
             unchanged(inp, [HUNT_LISTED], [hunt_entry()]), ["negative"])
    inp = base()
    inp["owner_list"] = [RELAY]
    req(inp, "b_owner", {"name": "duel", "id": HUNT, "picks": {"beacon": picture(inp, "b.png", fb.png(8, 8))}})
    case("gfx-unlisted", "A feature not on OwnerList: forbidden, as for set_arena_feature_settings.", inp,
         err("forbidden"), unchanged(inp, [HUNT_LISTED], [hunt_entry()]), ["negative"])
    inp = base()
    inp["installed"][0]["owner_arenas"] = []
    req(inp, "b_owner", {"name": "duel", "id": HUNT, "picks": {"beacon": picture(inp, "b.png", fb.png(8, 8))}})
    case("gfx-not-owner-feature", "The feature runs in the arena, but staff installed it: not an owner feature.",
         inp, err("not_installed"), unchanged(inp, [HUNT_LISTED], []), ["negative"])
    inp = base()
    inp["policy"] = {"writes_per_minute": 1}
    inp["begun"] = {"duel": [inp["now"] - 1]}
    req(inp, "b_owner", {"name": "duel", "id": HUNT, "picks": {"beacon": picture(inp, "b.png", fb.png(8, 8))}})
    case("gfx-per-minute", "The op counts towards WritesPerMinute.", inp, err("limit_reached", limit="per_minute"),
         unchanged(inp, [HUNT_LISTED], [hunt_entry()]), ["negative"])

    # --- arguments ---
    good = {"url": f"{SITE}/uploads/b.png", "sha256": "0" * 64, "size": 8, "type": "png"}
    for cid, picks, why in (("gfx-empty", {}, "no picks"),
                            ("gfx-seventeen", {f"s{i}": None for i in range(17)}, "17 picks"),
                            ("gfx-type", {"beacon": dict(good, type="gif")}, "a type other than png or bmp"),
                            ("gfx-sha-case", {"beacon": dict(good, sha256="A" * 64)}, "a sha256 in capitals"),
                            ("gfx-size-zero", {"beacon": dict(good, size=0)}, "a size of 0"),
                            ("gfx-extra-member", {"beacon": dict(good, name="b.png")}, "an extra member")):
        inp = base()
        req(inp, "b_owner", {"name": "duel", "id": HUNT, "picks": picks})
        case(cid, f"picks with {why} is bad_request.", inp, err("bad_request"),
             unchanged(inp, [HUNT_LISTED], [], content_null=True), ["negative"])

    # --- the op's own checks ---
    inp = base()
    req(inp, "b_owner", {"name": "duel", "id": HUNT, "picks": {"banner": None, "beacon": None}})
    case("gfx-unknown-slot", "A key that is no slot of the bundle, checked in byte order.", inp,
         err("unknown_slot", slot="banner"), unchanged(inp, [HUNT_LISTED], [hunt_entry()]), ["negative"])
    inp = base()
    req(inp, "b_owner", {"name": "duel", "id": HUNT, "picks": {"beacon": dict(good, size=1048577)}})
    case("gfx-too-large", "A picture over 1 MiB is refused before anything is fetched.", inp,
         err("too_large", slot="beacon"), unchanged(inp, [HUNT_LISTED], [hunt_entry()]), ["negative", "security"])

    inp = base()
    inp["installed"].append(RELAY_STAFF)
    req(inp, "b_owner", {"name": "duel", "id": HUNT, "picks": {"beacon": picture(inp, "b.png", fb.png(8, 8))}})
    case("gfx-clash-pick", "A sysop installed a second feature whose baton slot has the beacon's object number, "
         "7000: a picture for the beacon is refused, before anything is fetched.", inp,
         err("slot_clash", slot="beacon", object=7000, **{"with": RELAY}),
         unchanged(inp, [HUNT_LISTED, RELAY_LISTED], [hunt_entry()]), ["negative"])
    inp = base()
    inp["installed"].append(RELAY_STAFF)
    req(inp, "b_owner", {"name": "duel", "id": HUNT, "picks": {"flag": picture(inp, "f.png", fb.png(160, 32))}})
    flag = fb.png(160, 32)
    ok_inp = inp
    entry = hunt_entry({"flag": pick_of(flag, "png")})
    event = {"seq": 12, "at": ok_inp["now"], "arena": "duel", "kind": "changed", "owner": "duel owner",
             "by": "duel owner", "reason": None,
             "change": {"what": "feature_graphics", "id": HUNT, "picks": {"flag": hashlib.sha256(flag).hexdigest()}}}
    case("gfx-clash-sheet-ok", "With the same clash, a picture for a sheet slot is not refused: only object "
         "numbers clash.", ok_inp,
         [{"type": "res", "id": "r1", "ok": {"arena": "duel", "feature": entry}},
          {"type": "arena_event", "event": event, "record": duel_record(ok_inp)}],
         {"records": sorted_records(ok_inp), "events": [event], "features": [HUNT_LISTED, RELAY_LISTED],
          "blocked": False, "audit": audit("b_owner", "duel owner", "done"), "content": content([entry])})

    inp = base()
    url = f"{SITE}/features/relay-race-1.0.0.feature.zip"
    inp["fetch"][url] = {"archive_file": "zone-link/gfx-relay-1.0.0.feature.zip"}
    req(inp, "b_owner", {"name": "duel", "id": RELAY, "version": "1.0.0", "url": url, "sha256": RELAY_SHA,
                         "signature": signature(RELAY_SHA), "settings": {}}, op="install_arena_feature")
    case("gfx-clash-install", "Installing a second feature whose object number clashes with an owner feature "
         "already in the arena is refused at checking, before any pick is made.", inp,
         [{"type": "progress", "id": "r1", "stage": "fetching"}, {"type": "progress", "id": "r1", "stage": "checking"},
          err("slot_clash", "checking", slot="baton", object=7000, **{"with": HUNT})[0]],
         unchanged(inp, [HUNT_LISTED], [hunt_entry()],
                   audit("b_owner", "duel owner", "slot_clash", op="install_arena_feature", frm=None, sha=RELAY_SHA)),
         ["negative"], section="install_arena_feature")

    # --- fetching ---
    for cid, mk, code, why in (
            ("gfx-source-denied", lambda i: dict(picture(i, "b.png", fb.png(8, 8)),
                                                 url="https://pictures.example.net/b.png"),
             "source_denied", "a url whose origin is not on [Arenas] Sources: the zone sends nothing to it"),
            ("gfx-hash-mismatch", lambda i: dict(picture(i, "b.png", fb.png(8, 8)), sha256="1" * 64),
             "hash_mismatch", "bytes whose SHA-256 is not the request's"),
            ("gfx-size-mismatch", lambda i: dict(picture(i, "b.png", fb.png(8, 8)), size=7),
             "hash_mismatch", "a response whose length is not the request's size"),
            ("gfx-fetch-failed", lambda i: dict(good, url=f"{SITE}/uploads/missing.png"),
             "fetch_failed", "a url that does not answer")):
        inp = base()
        req(inp, "b_owner", {"name": "duel", "id": HUNT, "picks": {"beacon": mk(inp)}})
        case(cid, f"A picture fetched as an owner write fetches a file: {why}.", inp,
             err(code, "fetching", slot="beacon"),
             unchanged(inp, [HUNT_LISTED], [hunt_entry()], audit("b_owner", "duel owner", code)),
             ["negative", "security"])

    # --- checking: feature-bundle step 16 ---
    for cid, slot, path, data, code, message, why in (
            ("gfx-image-zero", "beacon", "beacon.png", fb.png(0, 8), "graphics_image",
             "graphics/beacon.png is not a PNG image whose size can be read.", "a PNG 0 pixels wide"),
            ("gfx-image-type", "beacon", "beacon.bmp", fb.png(8, 8), "graphics_image",
             "graphics/beacon.bmp is not a BMP image whose size can be read.",
             "a PNG sent with type bmp, read as a BMP"),
            ("gfx-image-short", "beacon", "beacon.bmp", fb.bmp(8, 8)[:25], "graphics_image",
             "graphics/beacon.bmp is not a BMP image whose size can be read.", "a BMP cut at 25 bytes"),
            ("gfx-huge-width", "beacon", "beacon.png", fb.png_head(0xFFFFFFFF, 8), "graphics_size",
             'graphics/beacon.png is 4294967295×8; graphics_slot "beacon" takes at most 96×96.',
             "a PNG whose header says 4294967295 pixels wide, read and never decoded"),
            ("gfx-object-size", "beacon", "beacon.png", fb.png(97, 96), "graphics_size",
             'graphics/beacon.png is 97×96; graphics_slot "beacon" takes at most 96×96.', "a picture too big"),
            ("gfx-sheet-size", "flag", "flag.png", fb.png(160, 33), "graphics_size",
             'graphics/flag.png is 160×33; graphics_slot "flag" takes exactly 160×32.',
             "a sheet picture not its sheet's size")):
        inp = base()
        req(inp, "b_owner", {"name": "duel", "id": HUNT, "picks": {slot: picture(inp, path, data)}})
        case(cid, f"Each picture is checked as feature-bundle's step 16 checks a stock picture: {why}.", inp,
             err("invalid_file", "checking", slot=slot,
                 check={"code": code, "where": f"graphics/{path}", "message": message}),
             unchanged(inp, [HUNT_LISTED], [hunt_entry()], audit("b_owner", "duel owner", "invalid_file")),
             ["negative", "security"])

    # --- the reserved name ---
    cases = json.loads((VEC / "zone-link" / "arenas-owner-may.json").read_text())["cases"]
    c = copy.deepcopy(next(c for c in cases if c["id"] == "ow-file-taken"))
    name = gfx_name(HUNT)
    c["input"]["request"]["args"]["file"] = name
    c["input"]["request"]["args"]["url"] = f"{SITE}/uploads/{name}"
    c["id"] = "gfx-reserved-add"
    c["description"] = "Names beginning zlgfx- are the zone's graphics files: add_arena_file refuses one."
    c["section"] = "feature-graphics"
    c["tags"] = ["negative", "security"]
    CASES.append(c)

    c = copy.deepcopy(next(c for c in cases if c["id"] == "ow-file-remove-zone"))
    arena = next(a for a in c["input"]["zone"]["arenas"] if a["name"] == c["input"]["request"]["args"]["name"])
    arena["level_files"].append({"name": name, "data_hex": arena["level_files"][0]["data_hex"]})
    assert json.dumps(c["expect"]).count("level_files") == 0
    c["input"]["request"]["args"]["file"] = name
    c["id"] = "gfx-reserved-remove"
    c["description"] = ("An arena's graphics file is the zone's, not an owner file: remove_arena_file does not "
                        "find it.")
    c["section"] = "feature-graphics"
    c["tags"] = ["negative", "security"]
    CASES.append(c)


def render():
    CASES.clear()
    build()
    doc = {"$schema": "../../schema/vectors.schema.json", "spec": "zone-link", "spec_version": SPEC_VERSION,
           "description": "Feature graphics (0.29.0): set_arena_feature_graphics, object-number clashes, and the "
                          "zone's own graphics file.", "cases": CASES}
    return json.dumps(doc, indent=2, ensure_ascii=False) + "\n", dict(ZIPS)


if __name__ == "__main__":
    text, zips = render()
    if "--check" in sys.argv:
        stale = [n for n, d in zips.items() if not (FIX / n).exists() or (FIX / n).read_bytes() != d]
        if stale or not OUT.exists() or OUT.read_text() != text:
            sys.exit("zone-link graphics vectors are out of date: run python3 tools/gen_zone_link_graphics.py")
        print("ok")
    else:
        for n, d in zips.items():
            (FIX / n).write_bytes(d)
        OUT.write_text(text)
        print(f"wrote {OUT.name}, {len(CASES)} cases, {len(zips)} fixtures")
