"""Fixtures and vectors for feature-bundle 0.11.0: NPC packs in bundles, mode bundles and their arena/ files.

Writes conformance/fixtures/feature-bundle/npc-*.feature.zip and conformance/vectors/feature-bundle/npc.json.
The zips are built byte for byte the same each run (fixed times, stored entries, and a fixed zlib stream in the
level file, so no zlib version changes a byte), so --check can compare them. The
inner NPC pack result comes from tools/npc_check.py. Every name and number is invented.

    python3 tools/gen_feature_bundle_npc.py [--check]
"""

import hashlib
import io
import json
import struct
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
from npc_check import check_npc_pack  # noqa: E402

FIX = ROOT / "conformance" / "fixtures" / "feature-bundle"
OUT = ROOT / "conformance" / "vectors" / "feature-bundle" / "npc.json"

PACK_ID = "example.npc-rift"
MODE_ID = "example.rift-raid"

DRONE = '''format = 1
id = "drone"
name = "Scrap Drone"
attitude = "hostile"
[stats]
hp = 300
ship = 3
[behaviour]
initial = "patrol"
states = [ { id = "patrol", kind = "idle" } ]
[rewards]
loot = "cache"
'''
LOOT = 'drops = [ { credits = 30, chance = 0.5 } ]\n'
PLACES = '[circle]\nrift_home = { x = 4000, y = 4000, r = 200 }\n'
REWARDS_PLAIN = 'titles = [ { id = "riftwalker", text = "Riftwalker" } ]\n'
REWARDS_BANNERS = REWARDS_PLAIN + 'uses_banners = ["example.banners-rift"]\n'
QUEST = '''format = 1
id = "first-blood"
name = "First Blood"
start = { on = "kill", npc = "drone" }
[[stage]]
id = "one"
goals = [ { id = "three", on = "kill", npc = "drone", count = 3 } ]
[rewards]
on_complete = [ { do = "title", id = "riftwalker" } ]
'''


def feature_toml(fid=PACK_ID, kind="npcs", server=('npc>=1',), features=(), banners=None, module=True,
                 api=">=0.10", pack=None):
    t = (f'id = "{fid}"\nversion = "1.0.0"\nname = "Rift NPCs"\nsummary = "The drones of the rift."\n'
         f'license = "MIT"\n')
    if module:
        t += 'module = "server/"\n'
    if pack is not None:
        cos = ", cosmetic = true" if len(pack) > 3 and pack[3] else ""
        t += f'pack = {{ id = "{pack[0]}", version = "{pack[1]}", sha256 = "{pack[2]}"{cos} }}\n'
    if kind is not None:
        t += f'kind = "{kind}"\n'
    t += "\n[requires]\n"
    if module:
        t += f'server_api = "{api}"\n'
    if pack is not None:
        t += 'client_api = ">=0.14"\n'
    t += "server = " + json.dumps(list(server)) + "\n"
    t += "features = " + json.dumps(list(features)) + "\n"
    if banners is not None:
        t += "\n[uses]\nbanners = " + json.dumps(banners) + "\n"
    return t


def module_toml(mid="rift_npcs", npc=True, npcs=None):
    t = f'id = "{mid}"\nname = "Rift NPCs"\nversion = "1.0.0"\napi = "0.10.0"\n'
    if npc is not None:
        t += f"npc = {'true' if npc else 'false'}\n"
    if npcs:
        t += "npcs = " + json.dumps(npcs) + "\n"
    return t


def map_bytes():
    v = 1 | (2 << 12) | (5 << 24)
    return struct.pack("<I", v)


PACKED_ART = bytes.fromhex("789c2bca4c2b51482c2a01000e1a031d")  # zlib.compress(b"rift art")


def lvz_bytes(good=True):
    data = b"rift art"
    packed = PACKED_ART
    sec = b"CONT" + struct.pack("<III", len(data) if good else len(data) + 7, 0, len(packed)) + b"tear.bm2\x00" + packed
    return b"CONT" + struct.pack("<I", 1) + sec


def npc_files(rewards=REWARDS_PLAIN, drone=DRONE):
    return {"server/npcs/drone.npc.toml": drone, "server/loot/cache.toml": LOOT, "server/places.toml": PLACES,
            "server/rewards.toml": rewards, "server/quests/first-blood.quest.toml": QUEST}


def build_zip(files):
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_STORED) as z:
        for path in files:
            data = files[path]
            if isinstance(data, str):
                data = data.encode()
            info = zipfile.ZipInfo(path, date_time=(1980, 1, 1, 0, 0, 0))
            info.compress_type = zipfile.ZIP_STORED
            info.external_attr = 0o644 << 16
            z.writestr(info, data)
    return buf.getvalue()


def feature_out(fid=PACK_ID, kind="npcs", server=('npc>=1',), features=(), banners=None, module=True,
                api=">=0.10"):
    return {"id": fid, "version": "1.0.0", "name": "Rift NPCs", "summary": "The drones of the rift.",
            "license": "MIT", "authors": [], "homepage": None, "module": "server/" if module else None,
            "pack": None, "requires": {"server_api": api if module else None, "client_api": None,
                                       "server": list(server), "features": list(features)},
            "uses": {"ledger": None, "store": "none", "scope": ["zone", "arena"], "banners": banners or []},
            "migrate": {}, "owner": None, "pack_settings": {}, "kind": kind}


CASES = []
ZIPS = {}


def check_case(cid, description, section, files, expect, tags=None):
    data = build_zip(files)
    name = f"npc-{cid}.feature.zip"
    ZIPS[name] = data
    if expect.get("valid"):
        expect = dict(expect, archive_sha256_hex=hashlib.sha256(data).hexdigest())
        expect = {k: expect[k] for k in ("valid", "archive_sha256_hex", "feature", "module", "pack", "npc_pack")}
    c = {"id": cid, "description": description, "section": section, "op": "check_feature",
         "input": {"archive_file": f"feature-bundle/{name}"}, "expect": {"ok": expect}}
    if tags:
        c["tags"] = tags
    CASES.append(c)


def parse_case(cid, description, section, toml, expect, tags=None):
    c = {"id": cid, "description": description, "section": section, "op": "parse_feature",
         "input": {"feature_toml": toml}, "expect": {"ok": expect}}
    if tags:
        c["tags"] = tags
    CASES.append(c)


def bad(code, where, message):
    return {"valid": False, "code": code, "where": where, "message": message}


def npc_result(files):
    res = check_npc_pack({"files": {k: v for k, v in files.items() if k.startswith("server/")}})
    return res


def npc_out(res, hooks):
    return {"npcs": [n["id"] for n in res["npcs"]], "quests": [q["id"] for q in res["quests"]], "hooks": hooks}


def build():
    M = "manifest-fields"
    parse_case("parse-kind-npcs", "kind = \"npcs\" and [uses] banners are read; kind is null and banners [] "
               "when absent.", M, feature_toml(banners=["example.banners-rift"]),
               {"valid": True, "feature": feature_out(banners=["example.banners-rift"])})
    parse_case("parse-kind-bad", "kind has one value in this version.", M, feature_toml(kind="boss"),
               bad("bad_kind", "kind", 'kind must be "npcs".'), ["negative"])
    parse_case("parse-npc-not-required", "An NPC pack needs the zone's NPC engine: [requires] server names npc.",
               M, feature_toml(server=()),
               bad("npc_not_required", "requires.server", 'kind = "npcs" needs "npc" in [requires] server.'),
               ["negative"])
    parse_case("parse-banners-without-kind", "[uses] banners is only for an NPC pack.", M,
               feature_toml(kind=None, server=(), banners=["example.banners-rift"]),
               bad("bad_uses", "uses.banners", 'uses "banners" is not allowed in [uses].'), ["negative"])
    parse_case("parse-banners-bad-id", "[uses] banners holds pack ids.", M,
               feature_toml(banners=["Rift Banners"]),
               bad("bad_uses", "uses.banners", 'uses.banners "Rift Banners" is not allowed in [uses].'),
               ["negative"])

    L = "npc-packs"
    base = {"feature.toml": feature_toml(), "server/module.toml": module_toml(), "server/main.lua": "-- hooks\n"}
    hooked = DRONE.replace('attitude = "hostile"\n', 'attitude = "hostile"\nhooks = "scripts/rift.lua"\n')
    files = dict(base, **npc_files(drone=hooked), **{"server/scripts/rift.lua": "function strong(h) return true end\n"})
    res = npc_result(files)
    assert res["valid"], res
    check_case("npc-pack", "An NPC pack with hooks: kind = \"npcs\", a module with npc = true holding the hooks "
               "file its NPC names, and its NPC, loot, quest, places and rewards files, which check_npc_pack passes. "
               "It installs signed, as any module does.", L, files,
               {"valid": True, "feature": feature_out(), "module": {"id": "rift_npcs", "version": "1.0.0",
                                                                    "api": "0.10.0"}, "pack": None,
                "npc_pack": npc_out(res, True)})
    data = dict({"feature.toml": feature_toml(module=False)}, **npc_files())
    res = npc_result(data)
    assert res["valid"], res
    check_case("data-only", "A data-only NPC pack: no module, only NPC files. It runs no Lua, so an arena's "
               "owner may install it through set_arena_npc_pack.", L, data,
               {"valid": True, "feature": feature_out(module=False), "module": None, "pack": None,
                "npc_pack": npc_out(res, False)})
    unhooked = dict({"feature.toml": feature_toml(module=False)}, **npc_files(drone=hooked))
    res = npc_result(unhooked)
    first = next(p for p in res["problems"] if p["severity"] == "error")
    assert first["code"] == "missing_file", first
    owner = dict({"feature.toml": feature_toml(fid=OWNER_ID, module=False)}, **npc_files())
    check_case("data-only-owner", "A data-only pack under an arena's owner. prefix, as the zone link's "
               "set_arena_npc_pack takes it: valid as a bundle.", L, owner,
               {"valid": True, "feature": feature_out(fid=OWNER_ID, module=False), "module": None, "pack": None,
                "npc_pack": npc_out(npc_result(owner), False)})
    check_case("data-only-names-hooks", "A data-only pack whose NPC names a hooks file: it can hold none, so "
               "check_npc_pack refuses it.", L, unhooked,
               dict(bad("npc_pack_invalid", first["file"], f'{first["file"]} is not a valid NPC pack file: '
                                                           f'{first["message"]}'), inner=first["code"]),
               ["negative"])
    check_case("data-only-with-script", "A Lua file makes a module: without module = \"server/\" it is "
               "module_undeclared.", L,
               dict(unhooked, **{"server/scripts/rift.lua": "function strong(h) return true end\n"}),
               bad("module_undeclared", "module",
                   'The bundle has a server/ folder, but feature.toml does not set module = "server/".'),
               ["negative"])
    broken = dict(base, **npc_files(drone=DRONE.replace("hp = 300", "hp = 0")))
    res = npc_result(broken)
    first = next(p for p in res["problems"] if p["severity"] == "error")
    inner = dict(bad("npc_pack_invalid", first["file"], f'{first["file"]} is not a valid NPC pack file: '
                                                         f'{first["message"]}'), inner=first["code"])
    # A client half with a script: the pack of the archive vectors' full.feature.zip, reused as it is.
    hud = zipfile.ZipFile(FIX / "full.feature.zip").read("pack/example.beacon-hud-0.2.0.zip")
    scripted = dict(data, **{"feature.toml": feature_toml(module=False, pack=(
        "example.beacon-hud", "0.2.0", hashlib.sha256(hud).hexdigest())),
        "pack/example.beacon-hud-0.2.0.zip": hud})
    check_case("data-only-pack-scripts", "A data-only pack's pack may hold art and sounds only: one with "
               "scripts/main.lua would run client Lua unsigned.", L, scripted,
               bad("npc_pack_scripts", "pack/example.beacon-hud-0.2.0.zip",
                   "pack/example.beacon-hud-0.2.0.zip holds client scripts, which a data-only NPC pack's pack "
                   "may not have."), ["negative", "security"])
    check_case("npc-pack-invalid", "An NPC file with an error: the bundle is invalid, with the NPC checker's "
               "first error.", L, broken, inner, ["negative"])
    check_case("npc-files-undeclared", "NPC files in a bundle that is not of kind npcs.", L,
               dict(base, **{"feature.toml": feature_toml(kind=None, server=())}, **npc_files()),
               bad("npc_files_undeclared", "server/npcs/drone.npc.toml",
                   'server/npcs/drone.npc.toml is an NPC pack file, but feature.toml does not set kind = "npcs".'),
               ["negative"])
    check_case("npc-kind-mismatch", "An NPC pack whose module manifest does not set npc = true.", L,
               dict(base, **{"server/module.toml": module_toml(npc=None)}, **npc_files()),
               bad("npc_kind_mismatch", "server/module.toml",
                   'server/module.toml must set npc = true in a bundle of kind "npcs", and only there.'),
               ["negative"])
    check_case("banners-not-used", "rewards.toml uses a banner pack that [uses] banners does not list.", L,
               dict(base, **npc_files(rewards=REWARDS_BANNERS)),
               bad("banners_not_used", "server/rewards.toml",
                   'server/rewards.toml uses the banner pack "example.banners-rift", which [uses] banners does '
                   'not list.'), ["negative"])
    with_b = dict(base, **{"feature.toml": feature_toml(banners=["example.banners-rift"])},
                  **npc_files(rewards=REWARDS_BANNERS))
    res = npc_result(with_b)
    check_case("banners-used", "A banner pack named in uses_banners and [uses] banners.", L, with_b,
               {"valid": True, "feature": feature_out(banners=["example.banners-rift"]),
                "module": {"id": "rift_npcs", "version": "1.0.0", "api": "0.10.0"}, "pack": None,
                "npc_pack": npc_out(res, True)})
    check_case("arena-in-npc-pack", "An NPC pack holds no arena/ files: those belong to a mode.", L,
               dict(base, **npc_files(), **{"arena/rift.lvl": map_bytes()}),
               bad("arena_in_npc_pack", "arena/rift.lvl",
                   'arena/rift.lvl is an arena file, which a bundle of kind "npcs" may not have.'), ["negative"])

    D = "mode-bundles"
    mode = {"feature.toml": feature_toml(fid=MODE_ID, kind=None, features=(f"{PACK_ID}>=1.0",)),
            "server/module.toml": module_toml(mid="rift_raid", npc=None, npcs=[PACK_ID]),
            "server/main.lua": "npc.spawn('example.npc-rift/drone', { at = 'rift_home' })\n",
            "arena/rift.lvl": map_bytes(), "arena/rift.lvz": lvz_bytes()}
    mode_out = feature_out(fid=MODE_ID, kind=None, features=(f"{PACK_ID}>=1.0",))
    check_case("mode-with-arena", "A mode that requires an NPC pack, names it in its module's npcs, and brings a "
               "map and a level file for its arenas.", D, mode,
               {"valid": True, "feature": mode_out, "module": {"id": "rift_raid", "version": "1.0.0",
                                                               "api": "0.10.0"}, "pack": None, "npc_pack": None})
    check_case("npcs-not-required", "A module's npcs must each be a feature the bundle requires.", D,
               dict(mode, **{"feature.toml": feature_toml(fid=MODE_ID, kind=None, features=())}),
               bad("npcs_not_required", "server/module.toml",
                   f'server/module.toml uses the NPC pack "{PACK_ID}", which [requires] features does not name.'),
               ["negative"])
    check_case("mode-npc-not-required", "A module with npcs needs the zone's NPC engine too.", D,
               dict(mode, **{"feature.toml": feature_toml(fid=MODE_ID, kind=None, server=(),
                                                          features=(f"{PACK_ID}>=1.0",))}),
               bad("npc_not_required", "requires.server",
                   'A module with npcs needs "npc" in [requires] server.'), ["negative"])
    check_case("arena-two-maps", "An arena/ folder has at most one map.", D,
               dict(mode, **{"arena/second.lvl": map_bytes()}),
               bad("too_many_maps", "arena/second.lvl", "arena/second.lvl is a second map; arena/ may hold one."),
               ["negative"])
    check_case("arena-bad-level-file", "An arena file must pass the zone link's file check.", D,
               dict(mode, **{"arena/rift.lvz": lvz_bytes(good=False)}),
               bad("arena_file_invalid", "arena/rift.lvz",
                   "arena/rift.lvz does not pass the zone link's check for a level file."), ["negative"])
    check_case("arena-bad-name", "An arena file's name is a zone link file name.", D,
               dict({k: v for k, v in mode.items() if k != "arena/rift.lvz"}, **{"arena/rift.v2.lvz": lvz_bytes()}),
               bad("arena_file_invalid", "arena/rift.v2.lvz",
                   "arena/rift.v2.lvz does not pass the zone link's check for a level file."), ["negative"])

    check_case("arena-too-many-files", "The map and 16 level files exceed the arena/ limit.", "limits",
               dict(mode, **{f"arena/rift{i}.lvz": lvz_bytes() for i in range(15)}),
               bad("too_many_files", "arena/",
                   "The bundle has 17 files in arena/; bundles may have at most 16 there."), ["negative"])
    for cid, source, path, content in (
        ("npc-bad-ending", data, "server/npcs/a.toml", DRONE),
        ("npc-nested", data, "server/npcs/sub/a.npc.toml", DRONE),
        ("arena-nested", mode, "arena/sub/a.lvz", lvz_bytes()),
    ):
        check_case(cid, f"{path} fails the file type check at step 4.", "file-types",
                   dict(source, **{path: content}),
                   bad("file_type", path, f"{path} has a file type bundles may not contain there."), ["negative"])

    banners = [f"example.banners-{i}" for i in range(17)]
    check_case("banners-too-many", "[uses] banners may list at most 16 packs.", M,
               dict(data, **{"feature.toml": feature_toml(module=False, banners=banners)}),
               bad("too_many", "uses.banners", "uses.banners may list at most 16 entries."), ["negative"])

    clash = dict(base, **npc_files())
    clash["server/module.toml"] += ('\n[[setting]]\nkey = "PlayerScaling"\ntype = "bool"\n'
                                    'label = "Player scaling"\ndefault = true\n')
    res = check_npc_pack({"files": {k: v for k, v in clash.items() if k.startswith("server/")},
                          "settings": [{"key": "PlayerScaling", "type": "bool", "default": True}]})
    first = next(p for p in res["problems"] if p["severity"] == "error")
    assert first["code"] == "setting_clash" and first["file"] is None, first
    check_case("npc-setting-clash", "An NPC error without a file reports server/.", L, clash,
               dict(bad("npc_pack_invalid", "server/", f'server/ is not a valid NPC pack file: {first["message"]}'),
                    inner=first["code"]), ["negative"])

    manifest = feature_toml(fid=MODE_ID, kind=None, features=(f"{PACK_ID}>=1.0",), banners=["example.banners-rift"])
    check_case("banners-before-scope", "Without kind, banners is refused before an empty scope.", M,
               dict(mode, **{"feature.toml": manifest + "scope = []\n"}),
               bad("bad_uses", "uses.banners", 'uses "banners" is not allowed in [uses].'), ["negative"])


OWNER_ID = "owner.skyhall.rift-npcs"


def owner_zips():
    """More archives for the zone link's set_arena_npc_pack vectors (zone-link 0.19.0), which also fetch
    npc-data-only-owner.feature.zip: one under the owner. prefix with a cosmetic pack."""
    skin = (FIX.parent / "zone-link" / "example.owner-skin-1.0.0.zip").read_bytes()
    with_pack = dict({"feature.toml": feature_toml(fid=OWNER_ID, module=False, pack=(
        "example.owner-skin", "1.0.0", hashlib.sha256(skin).hexdigest(), True)),
        "pack/example.owner-skin-1.0.0.zip": skin}, **npc_files())
    return {"npc-owner-skyhall-with-pack.feature.zip": build_zip(with_pack)}


def render():
    CASES.clear()
    ZIPS.clear()
    build()
    ZIPS.update(owner_zips())
    doc = {"$schema": "../../schema/vectors.schema.json", "spec": "feature-bundle", "spec_version": "0.11.0",
           "description": "NPC packs in bundles (kind = \"npcs\"), mode bundles that require them, and arena/ "
                          "files (0.11.0).", "cases": CASES}
    return json.dumps(doc, indent=2, ensure_ascii=False) + "\n", dict(ZIPS)


if __name__ == "__main__":
    text, zips = render()
    if "--check" in sys.argv:
        stale = [n for n, d in zips.items() if not (FIX / n).exists() or (FIX / n).read_bytes() != d]
        if stale or not OUT.exists() or OUT.read_text() != text:
            sys.exit("feature-bundle npc vectors are out of date: run python3 tools/gen_feature_bundle_npc.py")
        print("ok")
    else:
        for n, d in zips.items():
            (FIX / n).write_bytes(d)
        OUT.write_text(text)
        print(f"wrote {OUT.name}, {len(CASES)} cases, {len(zips)} fixtures")
