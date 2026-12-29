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
import struct
import sys
import zlib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import gen_feature_bundle_graphics as fb  # noqa: E402
import genargs  # noqa: E402

VEC = ROOT / "conformance" / "vectors"
FIX = ROOT / "conformance" / "fixtures" / "zone-link"
OUT = VEC / "zone-link" / "graphics.json"
SPEC_VERSION = "0.47.2"

TEST_KEY = ROOT / "conformance" / "test-keys" / "test-fixtures-look.key"
TEST_PUB = "b35975e6bf4132db218df12e1f400b0fc4a522f281876a26b0ace680051da6be"
SIGS = {
    "c59e07211c7b22d1bf476098fe1f0374836cf3329777dc42d3b098e0ffa7cf50":
        "a9eadb8d6d64c33b7da4c09d7ceb7255dff7083602e758cbd41a685740f81eb4f647cc3e96208188e29de106330e27b3ba08d9dfa95940798dc635c6cfa6450c",
    "4d0c084b45db81460d6bb4dec4c2f87f7b770f3730a8faf1a0f27c0b9dc1d3fb":
        "69065b40a8f77e4491594a3349bd9387d07a2d4897b1146fe6a52ac3338ace94ee0da8bf053464983fe3d18cdae1f0ff1bfb810a1ecdb2f95ca955838074290d",
    "765ac06e78a86eb22dd46b48ecee4a30225b67b33d7dfb838842e92d8ccc2241":
        "4d2a89c8338211c8a556e4d573d763da70457816f59560f16b2ba0ba295f47981ac46f945cb891727579a8f445e1065997865b354e09a3a696994c98ce40ee0d",
    "b5ac22e83f5334d1e89e2246af2ec1b989418ca35c9e67d25813e202e3956175":
        "64256ff58b2e93320d4cae3a522f695023e79c8f011aec466172644099389a48fd1afaadaaf56200682f8eec67c3cbb194d08a41330085bfb3a2c81b9f693400",
    "de39555937779993423ca2ae40710c7fadee6a7be52d6c1af0cfcaa054f99eb6":
        "bf0c8097f152acad4ffd58e9a4bf51527b1eae3e902366bc25149427abd138c338dc911607f79466daf47fb0359719490928c0cce64183dedeb9b0b95ef9dc07",
}

HUNT, RELAY, SIGNAL = "example.beacon-hunt", "example.relay-race", "example.signal-fire"
LAMPS, POST = "example.lamp-row", "example.lamp-post"
SITE = "https://subspacefoundation.com"


def hunt_zip(version="1.0.0", most=96):
    """Version 1.1.0 narrows the beacon slot to 64x64, so a bigger pick does not survive the update."""
    toml = (f'id = "example.beacon-hunt"\nversion = "{version}"\nname = "Beacon hunt"\n'
            'summary = "Find the beacon and carry it home."\nlicense = "MIT"\nmodule = "server/"\n\n'
            '[requires]\nserver_api = ">=0.4"\n\n[uses]\nscope = ["arena"]\n\n[owner]\nsettings = {}\n'
            '\n[[graphics_slot]]\nid = "flag"\nlabel = "Flag"\nsheet = "flag"\nstock = "graphics/flag.png"\n'
            f'\n[[graphics_slot]]\nid = "beacon"\nlabel = "Beacon"\nobject = 7000\nmax_width = {most}\n'
            f'max_height = {most}\nstock = "graphics/beacon.bmp"\n')
    module = f'id = "beacon_hunt"\nname = "Beacon hunt"\nversion = "{version}"\napi = "0.4.0"\n'
    return fb.build_zip({"feature.toml": toml, "server/module.toml": module, "server/main.lua": "-- hunt\n",
                         "graphics/flag.png": fb.png(160, 32), "graphics/beacon.bmp": fb.bmp(most, most)})


def signal_zip():
    toml = ('id = "example.signal-fire"\nversion = "1.0.0"\nname = "Signal fire"\n'
            'summary = "Light the fires along the ridge."\nlicense = "MIT"\nmodule = "server/"\n\n'
            '[requires]\nserver_api = ">=0.4"\n\n[uses]\nscope = ["arena"]\n\n[owner]\nsettings = {}\n'
            '\n[[graphics_slot]]\nid = "banner"\nlabel = "Banner"\nsheet = "flag"\n')
    module = 'id = "signal_fire"\nname = "Signal fire"\nversion = "1.0.0"\napi = "0.4.0"\n'
    return fb.build_zip({"feature.toml": toml, "server/module.toml": module, "server/main.lua": "-- signal\n"})


def relay_zip():
    toml = ('id = "example.relay-race"\nversion = "1.0.0"\nname = "Relay race"\n'
            'summary = "Pass the baton round the course."\nlicense = "MIT"\nmodule = "server/"\n\n'
            '[requires]\nserver_api = ">=0.4"\n\n[uses]\nscope = ["arena"]\n\n[owner]\nsettings = {}\n'
            '\n[[graphics_slot]]\nid = "baton"\nlabel = "Baton"\nobject = 7000\nmax_width = 64\nmax_height = 64\n')
    module = 'id = "relay_race"\nname = "Relay race"\nversion = "1.0.0"\napi = "0.4.0"\n'
    return fb.build_zip({"feature.toml": toml, "server/module.toml": module, "server/main.lua": "-- relay\n"})


def lamps_zip():
    """Eight object slots and no stock pictures: enough slots for picks that add up to more than 7 MiB."""
    slots = "".join(f'\n[[graphics_slot]]\nid = "lamp{i}"\nlabel = "Lamp {i}"\nobject = {7100 + i}\n'
                    'max_width = 96\nmax_height = 96\n' for i in range(1, 9))
    toml = ('id = "example.lamp-row"\nversion = "1.0.0"\nname = "Lamp row"\n'
            'summary = "Light the lamps in order."\nlicense = "MIT"\nmodule = "server/"\n\n'
            '[requires]\nserver_api = ">=0.4"\n\n[uses]\nscope = ["arena"]\n\n[owner]\nsettings = {}\n' + slots)
    module = 'id = "lamp_row"\nname = "Lamp row"\nversion = "1.0.0"\napi = "0.4.0"\n'
    return fb.build_zip({"feature.toml": toml, "server/module.toml": module, "server/main.lua": "-- lamps\n"})


def _prefixed_zero_deflate(prefix, n):
    """A raw deflate stream of `prefix` then n zero bytes, in one fixed-code block: each byte of the prefix and
    one zero as literals, then copies of 258 at distance 1, then literal zeros. Written here, as
    gen_feature_bundle_graphics.py writes its zero streams, so that the fixture is the same with every zlib."""
    bits = []

    def code(value, length):
        bits.extend((value >> (length - 1 - i)) & 1 for i in range(length))

    def literal(v):
        if v < 144:
            code(0x30 + v, 8)
        else:
            code(0x190 + v - 144, 9)

    bits.extend([1, 1, 0])
    for v in prefix:
        literal(v)
    literal(0)
    left = n - 1
    while left >= 258:
        code(0b11000101, 8)
        code(0, 5)
        left -= 258
    for _ in range(left):
        literal(0)
    code(0, 7)
    while len(bits) % 8:
        bits.append(0)
    out = bytes(sum(bits[i + k] << k for k in range(8)) for i in range(0, len(bits), 8))
    assert zlib.decompress(out, -15) == prefix + b"\x00" * n
    return out


def black_bmp(w, h):
    """A 24-bit BMP of w by h whose pixels are all 0: its header, as fb.bmp writes it, and zeros."""
    head = fb.bmp(w, h)[:54]
    return head, len(fb.bmp(w, h)) - 54


def deflated_zip(files):
    """fb.build_zip's layout, with an entry given as (prefix, zeros) deflated by _prefixed_zero_deflate."""
    local, central = bytearray(), bytearray()
    for name, data in files.items():
        if isinstance(data, str):
            data = data.encode()
        if isinstance(data, tuple):
            prefix, zeros = data
            raw = prefix + b"\x00" * zeros
            body, method = _prefixed_zero_deflate(prefix, zeros), 8
        else:
            raw, body, method = data, data, 0
        crc, nb, at = zlib.crc32(raw), name.encode(), len(local)
        local += struct.pack("<IHHHHHIIIHH", 0x04034B50, 20, 0, method, 0, 0x21, crc, len(body), len(raw),
                             len(nb), 0) + nb + body
        central += struct.pack("<IHHHHHHIIIHHHHHII", 0x02014B50, 0x0314, 20, 0, method, 0, 0x21, crc, len(body),
                               len(raw), len(nb), 0, 0, 0, 0, 0o100644 << 16, at) + nb
    end = struct.pack("<IHHHHIIH", 0x06054B50, 0, 0, len(files), len(files), len(central), len(local), 0)
    return bytes(local + central + end)


def big_lamps_zip():
    """Lamp row 1.1.0: the same eight slots, now up to 600x600, each with a stock picture: seven black BMPs of
    590x590 (1 045 534 bytes) and one of 85x85 (21 814), 7 340 552 bytes together, just over 7 MiB. Their pixels
    are zeros, deflated, so the archive is small."""
    sizes = [(590, 590)] * 7 + [(85, 85)]
    slots = "".join(f'\n[[graphics_slot]]\nid = "lamp{i}"\nlabel = "Lamp {i}"\nobject = {7100 + i}\n'
                    f'max_width = 600\nmax_height = 600\nstock = "graphics/lamp{i}.bmp"\n' for i in range(1, 9))
    toml = ('id = "example.lamp-row"\nversion = "1.1.0"\nname = "Lamp row"\n'
            'summary = "Light the lamps in order."\nlicense = "MIT"\nmodule = "server/"\n\n'
            '[requires]\nserver_api = ">=0.4"\n\n[uses]\nscope = ["arena"]\n\n[owner]\nsettings = {}\n' + slots)
    module = 'id = "lamp_row"\nname = "Lamp row"\nversion = "1.1.0"\napi = "0.4.0"\n'
    files = {"feature.toml": toml, "server/module.toml": module, "server/main.lua": "-- lamps\n"}
    for i, (w, h) in enumerate(sizes, 1):
        files[f"graphics/lamp{i}.bmp"] = black_bmp(w, h)
    return deflated_zip(files)


BIG_LAMPS_STOCK = sum(54 + n for _, n in [black_bmp(590, 590)] * 7 + [black_bmp(85, 85)])
assert BIG_LAMPS_STOCK == 7340552


def post_zip():
    """An owner feature with one object slot, no stock picture, whose object number is the lamp row's first."""
    toml = ('id = "example.lamp-post"\nversion = "1.0.0"\nname = "Lamp post"\n'
            'summary = "A post to hang a lamp on."\nlicense = "MIT"\nmodule = "server/"\n\n'
            '[requires]\nserver_api = ">=0.4"\n\n[uses]\nscope = ["arena"]\n\n[owner]\nsettings = {}\n'
            '\n[[graphics_slot]]\nid = "post"\nlabel = "Post"\nobject = 7101\nmax_width = 64\nmax_height = 64\n')
    module = 'id = "lamp_post"\nname = "Lamp post"\nversion = "1.0.0"\napi = "0.4.0"\n'
    return fb.build_zip({"feature.toml": toml, "server/module.toml": module, "server/main.lua": "-- post\n"})


# Two invented features whose graphics files have the same entry name (0.47.0): the SHA-256 of each id begins
# 6d67c75ac2, so both names begin zlgfx-6d67c75ac2, the 16 bytes an entry listing gives.
TWIN_A, TWIN_B = "example.twin-97424", "example.twin-796915"


def twin_zip(fid, slot, obj):
    """An owner feature with one object slot and no stock picture."""
    module_id = fid.split(".")[1].replace("-", "_")
    toml = (f'id = "{fid}"\nversion = "1.0.0"\nname = "Twin {slot}"\n'
            'summary = "A twin of another feature, by name."\nlicense = "MIT"\nmodule = "server/"\n\n'
            '[requires]\nserver_api = ">=0.4"\n\n[uses]\nscope = ["arena"]\n\n[owner]\nsettings = {}\n'
            f'\n[[graphics_slot]]\nid = "{slot}"\nlabel = "{slot.title()}"\nobject = {obj}\nmax_width = 64\n'
            'max_height = 64\n')
    module = f'id = "{module_id}"\nname = "Twin {slot}"\nversion = "1.0.0"\napi = "0.4.0"\n'
    return fb.build_zip({"feature.toml": toml, "server/module.toml": module, "server/main.lua": "-- twin\n"})


ZIPS = {"gfx-lamps-1.0.0.feature.zip": lamps_zip(), "gfx-lamps-1.1.0.feature.zip": big_lamps_zip(),
        "gfx-hunt-1.0.0.feature.zip": hunt_zip(), "gfx-relay-1.0.0.feature.zip": relay_zip(),
        "gfx-signal-1.0.0.feature.zip": signal_zip(), "gfx-hunt-1.1.0.feature.zip": hunt_zip("1.1.0", 64),
        "gfx-post-1.0.0.feature.zip": post_zip(), "gfx-twin-a-1.0.0.feature.zip": twin_zip(TWIN_A, "knot", 7201),
        "gfx-twin-b-1.0.0.feature.zip": twin_zip(TWIN_B, "loop", 7202)}
SHA = {n: hashlib.sha256(d).hexdigest() for n, d in ZIPS.items()}
HUNT_SHA, RELAY_SHA = SHA["gfx-hunt-1.0.0.feature.zip"], SHA["gfx-relay-1.0.0.feature.zip"]
SIGNAL_SHA, HUNT11_SHA = SHA["gfx-signal-1.0.0.feature.zip"], SHA["gfx-hunt-1.1.0.feature.zip"]
LAMPS_SHA, LAMPS11_SHA = SHA["gfx-lamps-1.0.0.feature.zip"], SHA["gfx-lamps-1.1.0.feature.zip"]
POST_SHA = SHA["gfx-post-1.0.0.feature.zip"]
TWIN_A_SHA, TWIN_B_SHA = SHA["gfx-twin-a-1.0.0.feature.zip"], SHA["gfx-twin-b-1.0.0.feature.zip"]
assert len({hashlib.sha256(f.encode()).hexdigest()[:10] for f in (TWIN_A, TWIN_B)}) == 1, "the same entry name"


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
    cases = json.loads((VEC / "zone-link" / "owner-features.json").read_text(encoding="utf-8"))["cases"]
    inp = copy.deepcopy(next(c for c in cases if c["id"] == "set")["input"])
    inp["keys"] = inp["keys"] + [TEST_PUB]
    inp["owner_list"] = [HUNT, RELAY]
    inp["fetch"] = {}
    inp["installed"] = [{"bundle_file": "zone-link/gfx-hunt-1.0.0.feature.zip", "scope": "arena", "arenas": ["duel"],
                         "settings": {"duel": {}}, "pack_required": False, "owner_arenas": ["duel"]}]
    duel(inp)["level_files"] = [{"name": "duel.lvz", "data_hex": ZONE_LVZ}]
    return inp


def duel(inp):
    return next(a for a in inp["zone"]["arenas"] if a["name"] == "duel")


def _lvz(name):
    cases = json.loads((VEC / "zone-link" / "arenas-owner-may.json").read_text(encoding="utf-8"))["cases"]
    c = next(c for c in cases if c["id"] == "ow-file-remove-zone")
    a = next(a for a in c["input"]["zone"]["arenas"] if a["name"] == "skyhall")
    return next(f for f in a["level_files"] + a["owner_files"] if f["name"] == name)["data_hex"]


ZONE_LVZ, OWNER_LVZ = _lvz("zone.lvz"), _lvz("owner.lvz")


RELAY_STAFF = {"bundle_file": "zone-link/gfx-relay-1.0.0.feature.zip", "scope": "arena", "arenas": ["duel"],
               "settings": {"duel": {}}, "pack_required": False}
SIGNAL_STAFF = dict(RELAY_STAFF, bundle_file="zone-link/gfx-signal-1.0.0.feature.zip")


def pick_of(data, kind):
    return {"sha256": hashlib.sha256(data).hexdigest(), "size": len(data), "type": kind}


def hunt_entry(picks=None, version="1.0.0", sha=HUNT_SHA, built=True):
    picks = picks or {}
    return {"id": HUNT, "version": version, "sha256": sha, "name": "Beacon hunt", "module": "beacon_hunt",
            "pack": None, "settings": {}, "state": "running", "error": None,
            "graphics": {"flag": picks.get("flag"), "beacon": picks.get("beacon")},
            "graphics_name": gfx_name(HUNT) if built else None}


def listed(fid, sha, name, module, version="1.0.0"):
    return {"id": fid, "version": version, "sha256": sha, "name": name, "module": module, "pack": None,
            "scope": "arena", "arenas": ["duel"], "uses": {"ledger": None, "store": "none", "scope": ["arena"]},
            "settings": {"duel": {}}, "status": [{"arena": "duel", "state": "running", "error": None}]}


HUNT_LISTED = listed(HUNT, HUNT_SHA, "Beacon hunt", "beacon_hunt")
RELAY_LISTED = listed(RELAY, RELAY_SHA, "Relay race", "relay_race")
SIGNAL_LISTED = listed(SIGNAL, SIGNAL_SHA, "Signal fire", "signal_fire")
LAMPS_LISTED = listed(LAMPS, LAMPS_SHA, "Lamp row", "lamp_row")
LAMPS_OWNER = {"bundle_file": "zone-link/gfx-lamps-1.0.0.feature.zip", "scope": "arena", "arenas": ["duel"],
               "settings": {"duel": {}}, "pack_required": False, "owner_arenas": ["duel"]}


def twin_owner(which):
    return {"bundle_file": f"zone-link/gfx-twin-{which}-1.0.0.feature.zip", "scope": "arena", "arenas": ["duel"],
            "settings": {"duel": {}}, "pack_required": False, "owner_arenas": ["duel"]}


def twin_listed(fid, sha):
    return listed(fid, sha, "Twin " + ("knot" if fid == TWIN_A else "loop"), fid.split(".")[1].replace("-", "_"))


def twin_entry(fid, sha, pick=None, built=False):
    slot = "knot" if fid == TWIN_A else "loop"
    return {"id": fid, "version": "1.0.0", "sha256": sha, "name": "Twin " + slot,
            "module": fid.split(".")[1].replace("-", "_"), "pack": None, "settings": {}, "state": "running",
            "error": None, "graphics": {slot: pick}, "graphics_name": gfx_name(fid) if built else None}


def twins_clashing():
    """0.47.1: both twins in duel for its owner, each with a picture, as a sysop's op could leave them: only the
    first-listed twin's graphics file is built."""
    inp = base()
    a, b = twin_owner("a"), twin_owner("b")
    a["graphics"] = {"duel": {"knot": {"data_hex": KNOT.hex(), "type": "png"}}}
    b["graphics"] = {"duel": {"loop": {"data_hex": LOOP.hex(), "type": "png"}}}
    inp["installed"] += [a, b]
    inp["owner_list"] = inp["owner_list"] + [TWIN_A, TWIN_B]
    return inp


KNOT, LOOP = fb.png(16, 16), fb.png(24, 24)


def lamps_entry():
    return {"id": LAMPS, "version": "1.0.0", "sha256": LAMPS_SHA, "name": "Lamp row", "module": "lamp_row",
            "pack": None, "settings": {}, "state": "running", "error": None,
            "graphics": {f"lamp{i}": None for i in range(1, 9)}, "graphics_name": None}


def lamps_input(count):
    """The lamp row installed in duel for its owner too, and a request picking `count` lamps, each declared at
    1 MiB. Nothing is fetchable: the pictures are never fetched in these cases."""
    inp = base()
    inp["installed"].append(LAMPS_OWNER)
    inp["owner_list"] = inp["owner_list"] + [LAMPS]
    picks = {f"lamp{i}": {"url": f"{SITE}/uploads/lamp{i}.png", "sha256": hashlib.sha256(f"lamp {i}".encode())
                          .hexdigest(), "size": 1048576, "type": "png"} for i in range(1, count + 1)}
    return req(inp, "b_owner", {"name": "duel", "id": LAMPS, "picks": picks})


def content(features):
    return {"arena": "duel", "settings": [], "map": None, "pending_map": None, "files": [], "pack": None,
            "npc_pack": None, "features": features}


def sorted_records(inp):
    return sorted(inp["records"], key=lambda r: r["name"])


def duel_record(inp):
    return next(r for r in inp["records"] if r["name"] == "duel")


CASES = []


def case(cid, description, inp, frames, after, tags=None, section="set_arena_feature_graphics"):
    # list_features lists the features sorted by id, in byte order.
    if after.get("features"):
        after["features"] = sorted(after["features"], key=lambda f: f["id"].encode())
    c = {"id": cid, "description": description, "section": section, "op": "answer", "input": inp,
         "expect": {"ok": {"frames": frames, "after": after}}}
    if tags:
        c["tags"] = tags
    CASES.append(c)


# The staff feature ops, in scope `features` (Who may change features): a zone that runs them lists it.
FEATURE_OPS = ("install_feature", "update_feature")


def req(inp, binding, args, op="set_arena_feature_graphics"):
    inp["request"] = {"type": "req", "id": "r1", "op": op, "binding": binding, "args": args}
    if op in FEATURE_OPS and "features" not in inp["scopes"]:
        inp["scopes"] = ["read", "features", "arenas"]
    return inp


def err(code, stage=None, **members):
    e = {"code": code, "message": "", "stage": stage, "rolled_back": False}
    e.update(members)
    return [{"type": "res", "id": "r1", "error": e}]


def unchanged(inp, features, entries, audit=None, content_null=False):
    return {"records": sorted_records(inp), "events": [], "features": features, "blocked": False,
            "audit": audit or [], "content": None if content_null else content(entries)}


def audit(binding, name, result, op="set_arena_feature_graphics", frm="1.0.0", sha=None, fid=None, to="1.0.0"):
    fid = fid or (HUNT if op != "install_arena_feature" else RELAY)
    return [{"binding": binding, "name": name, "op": op, "id": fid, "from": frm, "to": to,
             "sha256": sha or HUNT_SHA, "result": result}]


def ok_case(cid, description, inp, binding, player, picks_arg, entry_picks, tags=None):
    req(inp, binding, {"name": "duel", "id": HUNT, "picks": picks_arg})
    entry = hunt_entry(entry_picks)
    event = {"seq": 12, "at": inp["now"], "arena": "duel", "kind": "changed", "owner": "duel owner", "by": player,
             "reason": None, "change": {"what": "feature_graphics", "id": HUNT,
                                        "picks": {k: (v["sha256"] if v else None) for k, v in picks_arg.items()}}}
    frames = [{"type": "res", "id": "r1", "ok": {"arena": "duel", "feature": entry}},
              {"type": "arena_event", "event": event, "record": duel_record(inp)}]
    after = {"records": sorted_records(inp), "events": [event], "features": [HUNT_LISTED], "blocked": False,
             "audit": audit(binding, player, "done"), "content": content([entry]),
             "level_files": {"duel": ["duel.lvz", gfx_name(HUNT)]}}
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

    inp = lamps_input(8)
    case("gfx-file-too-large", "Since 0.45.0. Eight lamp pictures declared at 1 MiB each would make the arena's "
         "graphics file hold 8 MiB of pictures, more than 7 MiB: file_too_large, with the arena, before anything "
         "is fetched.", inp, err("file_too_large", arena="duel"),
         unchanged(inp, [HUNT_LISTED, LAMPS_LISTED], [hunt_entry(), lamps_entry()]), ["negative", "security"])
    inp = lamps_input(7)
    case("gfx-file-at-limit", "Since 0.45.0. Seven lamp pictures at 1 MiB each add up to exactly 7 MiB, which "
         "is allowed: the op goes on to fetch them, and fails there, since none can be fetched.", inp,
         err("fetch_failed", "fetching", slot="lamp1"),
         unchanged(inp, [HUNT_LISTED, LAMPS_LISTED], [hunt_entry(), lamps_entry()],
                   audit("b_owner", "duel owner", "fetch_failed", fid=LAMPS, sha=LAMPS_SHA)), ["negative"])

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
    case("gfx-clash-sheet-ok", "With the same clash, a picture for the flag sheet slot is not refused: the other "
         "feature declares no slot for that sheet, and an object number clashes only with object slots.", ok_inp,
         [{"type": "res", "id": "r1", "ok": {"arena": "duel", "feature": entry}},
          {"type": "arena_event", "event": event, "record": duel_record(ok_inp)}],
         {"records": sorted_records(ok_inp), "events": [event], "features": [HUNT_LISTED, RELAY_LISTED],
          "blocked": False, "audit": audit("b_owner", "duel owner", "done"), "content": content([entry]),
          "level_files": {"duel": ["duel.lvz", gfx_name(HUNT)]}})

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

    # --- clashes by sheet ---
    inp = base()
    inp["installed"].append(SIGNAL_STAFF)
    req(inp, "b_owner", {"name": "duel", "id": HUNT, "picks": {"flag": picture(inp, "f.png", fb.png(160, 32))}})
    case("gfx-clash-sheet", "A sysop installed a second feature whose banner slot is for the flag sheet too: a "
         "picture for the flag slot is refused, so the sheet's picture is never left to chance.", inp,
         err("slot_clash", slot="flag", sheet="flag", **{"with": SIGNAL}),
         unchanged(inp, [HUNT_LISTED, SIGNAL_LISTED], [hunt_entry()]), ["negative"])
    inp = base()
    url = f"{SITE}/features/signal-fire-1.0.0.feature.zip"
    inp["fetch"][url] = {"archive_file": "zone-link/gfx-signal-1.0.0.feature.zip"}
    inp["owner_list"].append(SIGNAL)
    req(inp, "b_owner", {"name": "duel", "id": SIGNAL, "version": "1.0.0", "url": url, "sha256": SIGNAL_SHA,
                         "signature": signature(SIGNAL_SHA)}, op="install_arena_feature")
    case("gfx-clash-install-sheet", "Installing a feature with a slot for a sheet that an owner feature already "
         "in the arena declares is refused at checking.", inp,
         [{"type": "progress", "id": "r1", "stage": "fetching"}, {"type": "progress", "id": "r1", "stage": "checking"},
          err("slot_clash", "checking", slot="banner", sheet="flag", **{"with": HUNT})[0]],
         unchanged(inp, [HUNT_LISTED], [hunt_entry()],
                   audit("b_owner", "duel owner", "slot_clash", op="install_arena_feature", frm=None, sha=SIGNAL_SHA,
                         fid=SIGNAL)),
         ["negative"], section="install_arena_feature")

    # --- an older owner file with the graphics file's name ---
    inp = base()
    duel(inp)["owner_files"] = [{"name": gfx_name(HUNT), "data_hex": OWNER_LVZ}]
    old = bytes.fromhex(OWNER_LVZ)
    req(inp, "b_owner", {"name": "duel", "id": HUNT, "picks": {"beacon": picture(inp, "b.png", fb.png(8, 8))}})
    after = unchanged(inp, [HUNT_LISTED], [hunt_entry(built=False)])
    after["content"]["files"] = [{"name": gfx_name(HUNT), "size": len(old), "sha256": hashlib.sha256(old).hexdigest()}]
    after["level_files"] = {"duel": ["duel.lvz", gfx_name(HUNT)]}
    case("gfx-old-owner-file", "An owner file given the graphics file's name before 0.29.0 stays an owner file: the "
         "zone builds no graphics file over it (graphics_name is null) and refuses picks, before any fetch.", inp,
         err("name_taken"), after, ["negative"])

    inp = base()
    inp["installed"].append(RELAY_STAFF)
    duel(inp)["owner_files"] = [{"name": gfx_name(HUNT), "data_hex": OWNER_LVZ}]
    req(inp, "b_owner", {"name": "duel", "id": HUNT, "picks": {"beacon": picture(inp, "b.png", fb.png(8, 8))}})
    after = unchanged(inp, [HUNT_LISTED, RELAY_LISTED], [hunt_entry(built=False)])
    after["content"]["files"] = [{"name": gfx_name(HUNT), "size": len(old), "sha256": hashlib.sha256(old).hexdigest()}]
    case("gfx-clash-before-name", "A pick that both clashes and meets an older owner file with the graphics file's "
         "name: step 5, slot_clash, comes before step 6, name_taken.", inp,
         err("slot_clash", slot="beacon", object=7000, **{"with": RELAY}), after, ["negative"])

    inp = base()
    inp["installed"] = []
    duel(inp)["owner_files"] = [{"name": gfx_name(RELAY), "data_hex": OWNER_LVZ}]
    url = f"{SITE}/features/relay-race-1.0.0.feature.zip"
    inp["fetch"][url] = {"archive_file": "zone-link/gfx-relay-1.0.0.feature.zip"}
    req(inp, "b_owner", {"name": "duel", "id": RELAY, "version": "1.0.0", "url": url, "sha256": RELAY_SHA,
                         "signature": signature(RELAY_SHA)}, op="install_arena_feature")
    after = unchanged(inp, [], [], audit("b_owner", "duel owner", "name_taken", op="install_arena_feature", frm=None,
                                         sha=RELAY_SHA))
    after["content"]["files"] = [{"name": gfx_name(RELAY), "size": len(old), "sha256": hashlib.sha256(old).hexdigest()}]
    case("gfx-install-name-taken", "Installing a feature in an arena where an older owner file has its graphics "
         "file's name is refused at checking, after the clash check.", inp,
         [{"type": "progress", "id": "r1", "stage": "fetching"}, {"type": "progress", "id": "r1", "stage": "checking"},
          err("name_taken", "checking")[0]], after, ["negative"], section="install_arena_feature")

    # --- 0.47.0: two graphics files with the same entry name ---
    inp = base()
    inp["installed"] += [twin_owner("a"), twin_owner("b")]
    inp["owner_list"] = inp["owner_list"] + [TWIN_A, TWIN_B]
    req(inp, "b_owner", {"name": "duel", "id": TWIN_B, "picks": {"loop": picture(inp, "l.png", fb.png(8, 8))}})
    after = unchanged(inp, [HUNT_LISTED, twin_listed(TWIN_A, TWIN_A_SHA), twin_listed(TWIN_B, TWIN_B_SHA)],
                      [hunt_entry(), twin_entry(TWIN_A, TWIN_A_SHA), twin_entry(TWIN_B, TWIN_B_SHA)])
    case("gfx-entry-name-taken", "A picture for a feature whose graphics file would have the same entry name (its "
         "first 16 bytes, zlgfx-6d67c75ac2) as another feature's in the arena that declares graphics slots: "
         "step 6, name_taken, before any fetch.", inp, err("name_taken"), after, ["negative"])

    inp = base()
    inp["installed"].append(twin_owner("a"))
    inp["owner_list"] = inp["owner_list"] + [TWIN_A, TWIN_B]
    url = f"{SITE}/features/twin-796915-1.0.0.feature.zip"
    inp["fetch"][url] = {"archive_file": "zone-link/gfx-twin-b-1.0.0.feature.zip"}
    req(inp, "b_owner", {"name": "duel", "id": TWIN_B, "version": "1.0.0", "url": url, "sha256": TWIN_B_SHA,
                         "signature": signature(TWIN_B_SHA)}, op="install_arena_feature")
    after = unchanged(inp, [HUNT_LISTED, twin_listed(TWIN_A, TWIN_A_SHA)],
                      [hunt_entry(), twin_entry(TWIN_A, TWIN_A_SHA)],
                      audit("b_owner", "duel owner", "name_taken", op="install_arena_feature", frm=None,
                            sha=TWIN_B_SHA, fid=TWIN_B))
    case("gfx-install-entry-name-taken", "Installing a feature whose graphics file would have the same entry name as "
         "another feature's in the arena that declares graphics slots is refused at checking, though neither has "
         "a picture yet.", inp,
         [{"type": "progress", "id": "r1", "stage": "fetching"}, {"type": "progress", "id": "r1", "stage": "checking"},
          err("name_taken", "checking")[0]], after, ["negative"], section="install_arena_feature")

    # --- 0.47.1: after a clash a sysop's op made ---
    A_BUILT = twin_entry(TWIN_A, TWIN_A_SHA, pick_of(KNOT, "png"), built=True)
    B_LEFT_OUT = twin_entry(TWIN_B, TWIN_B_SHA, pick_of(LOOP, "png"))

    def removed(fid, sha, rest, entries, level_files):
        event = {"seq": 12, "at": inp["now"], "arena": "duel", "kind": "changed", "owner": "duel owner",
                 "by": "duel owner", "reason": None, "change": {"what": "feature_removed", "id": fid}}
        return ([{"type": "res", "id": "r1", "ok": {"arena": "duel", "removed": fid}},
                 {"type": "arena_event", "event": event, "record": duel_record(inp)}],
                {"records": sorted_records(inp), "events": [event], "features": rest, "blocked": False,
                 "audit": audit("b_owner", "duel owner", "done", op="remove_arena_feature", to=None, fid=fid, sha=sha),
                 "content": content(entries), "level_files": {"duel": level_files}})

    inp = twins_clashing()
    req(inp, "b_owner", {"name": "duel", "id": HUNT}, op="remove_arena_feature")
    frames, after = removed(HUNT, HUNT_SHA, [twin_listed(TWIN_A, TWIN_A_SHA), twin_listed(TWIN_B, TWIN_B_SHA)],
                            [A_BUILT, B_LEFT_OUT], ["duel.lvz", gfx_name(TWIN_A)])
    case("gfx-entry-name-first-listed", "Since 0.47.1. A sysop's op left two features in duel whose graphics files "
         "have the same entry name, each with a picture: the zone builds only the file of the one listed first "
         "(twin knot), and the other's graphics_name is null. Removing a third feature changes neither.",
         inp, frames, after, section="feature-graphics")

    inp = twins_clashing()
    req(inp, "b_owner", {"name": "duel", "id": TWIN_A}, op="remove_arena_feature")
    frames, after = removed(TWIN_A, TWIN_A_SHA, [HUNT_LISTED, twin_listed(TWIN_B, TWIN_B_SHA)],
                            [hunt_entry(), twin_entry(TWIN_B, TWIN_B_SHA, pick_of(LOOP, "png"), built=True)],
                            ["duel.lvz", gfx_name(HUNT), gfx_name(TWIN_B)])
    case("gfx-entry-name-gone-rebuilds", "Since 0.47.1. When the first-listed of two features with the same entry "
         "name goes, the transaction that removes it builds the other's graphics file.", inp, frames, after,
         section="feature-graphics")

    inp = twins_clashing()
    req(inp, "b_owner", {"name": "duel", "id": TWIN_B, "picks": {"loop": None}})
    entry = twin_entry(TWIN_B, TWIN_B_SHA)
    event = {"seq": 12, "at": inp["now"], "arena": "duel", "kind": "changed", "owner": "duel owner",
             "by": "duel owner", "reason": None,
             "change": {"what": "feature_graphics", "id": TWIN_B, "picks": {"loop": None}}}
    case("gfx-entry-name-take-back", "Since 0.47.1. While two features with the same entry name are in duel, a "
         "request whose picks are all null adds no new picture: it passes step 6, and the twin left out has no "
         "picture and no file. The other features' files stay as they were.", inp,
         [{"type": "res", "id": "r1", "ok": {"arena": "duel", "feature": entry}},
          {"type": "arena_event", "event": event, "record": duel_record(inp)}],
         {"records": sorted_records(inp), "events": [event],
          "features": [HUNT_LISTED, twin_listed(TWIN_A, TWIN_A_SHA), twin_listed(TWIN_B, TWIN_B_SHA)],
          "blocked": False, "audit": audit("b_owner", "duel owner", "done", fid=TWIN_B, sha=TWIN_B_SHA),
          "content": content([hunt_entry(), A_BUILT, entry]),
          "level_files": {"duel": ["duel.lvz", gfx_name(HUNT), gfx_name(TWIN_A)]}})

    inp = twins_clashing()
    req(inp, "b_owner", {"name": "duel", "id": TWIN_A, "picks": {"knot": None}})
    entry = twin_entry(TWIN_A, TWIN_A_SHA)
    event = {"seq": 12, "at": inp["now"], "arena": "duel", "kind": "changed", "owner": "duel owner",
             "by": "duel owner", "reason": None,
             "change": {"what": "feature_graphics", "id": TWIN_A, "picks": {"knot": None}}}
    case("gfx-entry-name-take-back-first", "Since 0.47.1. The first-listed twin takes its picture back: it passes "
         "step 6 and has no file now, but the clash stands while both are in duel, so the other twin's file is "
         "still not built.", inp,
         [{"type": "res", "id": "r1", "ok": {"arena": "duel", "feature": entry}},
          {"type": "arena_event", "event": event, "record": duel_record(inp)}],
         {"records": sorted_records(inp), "events": [event],
          "features": [HUNT_LISTED, twin_listed(TWIN_A, TWIN_A_SHA), twin_listed(TWIN_B, TWIN_B_SHA)],
          "blocked": False, "audit": audit("b_owner", "duel owner", "done", fid=TWIN_A, sha=TWIN_A_SHA),
          "content": content([hunt_entry(), entry, B_LEFT_OUT]),
          "level_files": {"duel": ["duel.lvz", gfx_name(HUNT)]}})

    inp = twins_clashing()
    req(inp, "b_owner", {"name": "duel", "id": TWIN_A, "picks": {"knot": picture(inp, "k.png", fb.png(8, 8))}})
    case("gfx-entry-name-keep", "Since 0.47.1. A new picture for the first-listed twin, while the other is in "
         "duel, would keep the clash: step 6, name_taken, and nothing changes.", inp, err("name_taken"),
         unchanged(inp, [HUNT_LISTED, twin_listed(TWIN_A, TWIN_A_SHA), twin_listed(TWIN_B, TWIN_B_SHA)],
                   [hunt_entry(), A_BUILT, B_LEFT_OUT]), ["negative"])

    # --- the last picture goes: no file ---
    inp = base()
    relay = dict(RELAY_STAFF, owner_arenas=["duel"], graphics={"duel": {"baton": {"data_hex": fb.png(32, 32).hex(),
                                                                                   "type": "png"}}})
    inp["installed"] = [relay]
    req(inp, "b_owner", {"name": "duel", "id": RELAY, "picks": {"baton": None}})
    entry = {"id": RELAY, "version": "1.0.0", "sha256": RELAY_SHA, "name": "Relay race", "module": "relay_race",
             "pack": None, "settings": {}, "state": "running", "error": None, "graphics": {"baton": None},
             "graphics_name": None}
    event = {"seq": 12, "at": inp["now"], "arena": "duel", "kind": "changed", "owner": "duel owner",
             "by": "duel owner", "reason": None,
             "change": {"what": "feature_graphics", "id": RELAY, "picks": {"baton": None}}}
    case("gfx-null-name", "The baton slot has no stock picture: taking its pick back leaves the feature no "
         "pictures, so the zone removes its graphics file and graphics_name is null.", inp,
         [{"type": "res", "id": "r1", "ok": {"arena": "duel", "feature": entry}},
          {"type": "arena_event", "event": event, "record": duel_record(inp)}],
         {"records": sorted_records(inp), "events": [event], "features": [RELAY_LISTED], "blocked": False,
          "audit": audit("b_owner", "duel owner", "done", fid=RELAY, sha=RELAY_SHA), "content": content([entry]),
          "level_files": {"duel": ["duel.lvz"]}})

    # --- removal takes the picks and the file ---
    inp = base()
    inp["installed"][0]["graphics"] = {"duel": {"beacon": {"data_hex": fb.bmp(80, 80).hex(), "type": "bmp"}}}
    req(inp, "b_owner", {"name": "duel", "id": HUNT}, op="remove_arena_feature")
    event = {"seq": 12, "at": inp["now"], "arena": "duel", "kind": "changed", "owner": "duel owner",
             "by": "duel owner", "reason": None, "change": {"what": "feature_removed", "id": HUNT}}
    case("gfx-remove", "Removing the feature takes its picks and its graphics file out of the arena in the same "
         "transaction.", inp,
         [{"type": "res", "id": "r1", "ok": {"arena": "duel", "removed": HUNT}},
          {"type": "arena_event", "event": event, "record": duel_record(inp)}],
         {"records": sorted_records(inp), "events": [event], "features": [], "blocked": False,
          "audit": audit("b_owner", "duel owner", "done", op="remove_arena_feature", to=None),
          "content": content([]), "level_files": {"duel": ["duel.lvz"]}},
         section="feature-graphics")

    # --- since 0.46.0: a removal is never refused with file_too_large ---
    inp = base()
    inp["owner_list"] = inp["owner_list"] + [POST]
    inp["installed"] += [{"bundle_file": "zone-link/gfx-post-1.0.0.feature.zip", "scope": "arena",
                          "arenas": ["duel"], "settings": {"duel": {}}, "pack_required": False,
                          "owner_arenas": ["duel"]},
                         dict(RELAY_STAFF, bundle_file="zone-link/gfx-lamps-1.1.0.feature.zip")]
    req(inp, "b_owner", {"name": "duel", "id": POST}, op="remove_arena_feature")
    event = {"seq": 12, "at": inp["now"], "arena": "duel", "kind": "changed", "owner": "duel owner",
             "by": "duel owner", "reason": None, "change": {"what": "feature_removed", "id": POST}}
    case("gfx-remove-over-limit", "Since 0.46.0. A sysop installed lamp row 1.1.0 in duel, whose first lamp "
         "has the object number of the lamp post's slot, an owner feature there: the clash left both out, and "
         "the lamp row's file holds the other seven stock pictures, 6 295 018 bytes. Removing the lamp post ends "
         "the clash and brings the first lamp back, 7 340 552 bytes, more than 7 MiB. The removal is not "
         "refused: the lamp post goes, and the lamp row's file is not built, its operator told, as for a build "
         "outside any op.", inp,
         [{"type": "res", "id": "r1", "ok": {"arena": "duel", "removed": POST}},
          {"type": "arena_event", "event": event, "record": duel_record(inp)}],
         {"records": sorted_records(inp), "events": [event],
          "features": [HUNT_LISTED, listed(LAMPS, LAMPS11_SHA, "Lamp row", "lamp_row", "1.1.0")],
          "blocked": False,
          "audit": audit("b_owner", "duel owner", "done", op="remove_arena_feature", to=None, fid=POST,
                         sha=POST_SHA),
          "content": content([hunt_entry()]), "level_files": {"duel": ["duel.lvz", gfx_name(HUNT)]}},
         section="feature-graphics")

    # --- an update keeps the picks that still fit ---
    inp = base()
    flag = fb.png(160, 32)
    inp["installed"][0]["graphics"] = {"duel": {"flag": {"data_hex": flag.hex(), "type": "png"},
                                                "beacon": {"data_hex": fb.bmp(80, 80).hex(), "type": "bmp"}}}
    url = f"{SITE}/features/beacon-hunt-1.1.0.feature.zip"
    inp["fetch"][url] = {"archive_file": "zone-link/gfx-hunt-1.1.0.feature.zip"}
    inp["content_arena"] = "duel"
    req(inp, "b_sys", {"id": HUNT, "version": "1.1.0", "url": url, "sha256": HUNT11_SHA,
                       "signature": signature(HUNT11_SHA)}, op="update_feature")
    new = listed(HUNT, HUNT11_SHA, "Beacon hunt", "beacon_hunt", "1.1.0")
    case("gfx-update", "An update keeps a pick for a slot of the same id and kind that it still fits (the flag) and "
         "drops one it no longer fits (an 80x80 beacon, now at most 64x64), and rebuilds the file.", inp,
         [{"type": "progress", "id": "r1", "stage": s} for s in ("fetching", "checking", "installing", "starting")]
         + [{"type": "res", "id": "r1", "ok": {"feature": new}}],
         {"features": [new], "blocked": False,
          "audit": audit("b_sys", "zone sysop", "done", op="update_feature", sha=HUNT11_SHA, to="1.1.0"),
          "content": content([hunt_entry({"flag": pick_of(flag, "png")}, "1.1.0", HUNT11_SHA)]),
          "level_files": {"duel": ["duel.lvz", gfx_name(HUNT)]}},
         section="feature-graphics")

    # --- since 0.45.0: install_feature and update_feature refuse a file over 7 MiB of pictures ---
    url = f"{SITE}/features/lamp-row-1.1.0.feature.zip"
    inp = base()
    inp["fetch"][url] = {"archive_file": "zone-link/gfx-lamps-1.1.0.feature.zip"}
    inp["content_arena"] = "duel"
    req(inp, "b_sys", {"id": LAMPS, "version": "1.1.0", "url": url, "sha256": LAMPS11_SHA,
                       "signature": signature(LAMPS11_SHA), "scope": "arena", "arenas": ["duel"]},
        op="install_feature")
    case("gfx-install-file-too-large", "Since 0.45.0. A sysop installs a feature into duel whose eight stock "
         "pictures add up to 7 340 552 bytes, more than 7 MiB: install_feature is refused at checking, after its "
         "other checks, with file_too_large and the arena.", inp,
         [{"type": "progress", "id": "r1", "stage": "fetching"}, {"type": "progress", "id": "r1", "stage": "checking"},
          err("file_too_large", "checking", arena="duel")[0]],
         unchanged(inp, [HUNT_LISTED], [hunt_entry()],
                   audit("b_sys", "zone sysop", "file_too_large", op="install_feature", frm=None, sha=LAMPS11_SHA,
                         fid=LAMPS, to="1.1.0")),
         ["negative"], section="feature-graphics")

    inp = base()
    inp["installed"].append(LAMPS_OWNER)
    inp["fetch"][url] = {"archive_file": "zone-link/gfx-lamps-1.1.0.feature.zip"}
    inp["content_arena"] = "duel"
    req(inp, "b_sys", {"id": LAMPS, "version": "1.1.0", "url": url, "sha256": LAMPS11_SHA,
                       "signature": signature(LAMPS11_SHA)}, op="update_feature")
    case("gfx-update-file-too-large", "Since 0.45.0. An update whose new version gives each of the eight slots "
         "a stock picture, 7 340 552 bytes together with no pick kept, would make duel's graphics file hold more "
         "than 7 MiB: update_feature is refused at checking, with file_too_large and the arena, and nothing "
         "changes.", inp,
         [{"type": "progress", "id": "r1", "stage": "fetching"}, {"type": "progress", "id": "r1", "stage": "checking"},
          err("file_too_large", "checking", arena="duel")[0]],
         unchanged(inp, [HUNT_LISTED, LAMPS_LISTED], [hunt_entry(), lamps_entry()],
                   audit("b_sys", "zone sysop", "file_too_large", op="update_feature", sha=LAMPS11_SHA, fid=LAMPS,
                         to="1.1.0")),
         ["negative"], section="feature-graphics")

    # --- the check again at installing ---
    inp = base()
    big = fb.bmp(80, 80)
    req(inp, "b_owner", {"name": "duel", "id": HUNT, "picks": {"beacon": picture(inp, "beacon.bmp", big)}})
    inp["installed_at_turn"] = [dict(inp["installed"][0], bundle_file="zone-link/gfx-hunt-1.1.0.feature.zip")]
    new = listed(HUNT, HUNT11_SHA, "Beacon hunt", "beacon_hunt", "1.1.0")
    case("gfx-recheck-narrowed", "The 80x80 beacon fits the 96x96 slot when it is checked, but a sysop's update "
         "narrows the slot to 64x64 before the op's turn: at installing the picture is checked again against the "
         "bundle installed then, and refused.", inp,
         err("invalid_file", "installing", slot="beacon",
             check={"code": "graphics_size", "where": "graphics/beacon.bmp",
                    "message": 'graphics/beacon.bmp is 80×80; graphics_slot "beacon" takes at most 64×64.'}),
         {"records": sorted_records(inp), "events": [], "features": [new], "blocked": False,
          "audit": audit("b_owner", "duel owner", "invalid_file", frm="1.1.0", to="1.1.0", sha=HUNT11_SHA),
          "content": content([hunt_entry(version="1.1.0", sha=HUNT11_SHA)]),
          "level_files": {"duel": ["duel.lvz", gfx_name(HUNT)]}},
         ["negative", "security"])

    # --- the reserved name ---
    cases = json.loads((VEC / "zone-link" / "arenas-owner-may.json").read_text(encoding="utf-8"))["cases"]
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
           "description": "Feature graphics (0.29.0): set_arena_feature_graphics, object-number clashes, the "
                          "zone's own graphics file, and (0.47.0) its entry name.", "cases": CASES}
    return json.dumps(doc, indent=2, ensure_ascii=False) + "\n", dict(ZIPS)



def outputs():
    text, zips = render()
    return {OUT: text, **{FIX / n: d for n, d in zips.items()}}


if __name__ == "__main__":
    sys.exit(genargs.run(outputs, "gen_zone_link_graphics.py"))
