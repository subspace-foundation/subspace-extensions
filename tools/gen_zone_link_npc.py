"""Vectors for zone-link 0.19.0: the owner write set_arena_npc_pack.

Writes conformance/vectors/zone-link/npc-packs.json. Each case starts from the zone of owner-packs.json's first
case (its arenas, records, log and bindings), so the two files describe the same zone, and changes only what
set_arena_npc_pack needs. The fetched bundles are feature-bundle's NPC fixtures, made by
tools/gen_feature_bundle_npc.py; a bundle problem's `check` is the one feature-bundle's npc.json expects.
Every name and number is invented.

    python3 tools/gen_zone_link_npc.py [--check]
"""

import copy
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
VEC = ROOT / "conformance" / "vectors"
FIX = ROOT / "conformance" / "fixtures"
OUT = VEC / "zone-link" / "npc-packs.json"

URL = "https://subspacefoundation.com/uploads/"
WRITES = "settings, map, files, pack, npcs"
SERVER = {"server_api": "0.10.0", "capabilities": {"npc": 1}}


def base():
    cases = json.loads((VEC / "zone-link" / "owner-packs.json").read_text())["cases"]
    case = next(c for c in cases if c["id"] == "opk-no-prefix")
    return copy.deepcopy(case["input"]), copy.deepcopy(case["expect"]["ok"]["after"])


def bundle_check(case_id):
    cases = json.loads((VEC / "feature-bundle" / "npc.json").read_text())["cases"]
    ok = next(c for c in cases if c["id"] == case_id)["expect"]["ok"]
    return {"code": ok["code"], "where": ok["where"], "message": ok["message"]}


def fixture(name):
    data = (FIX / "feature-bundle" / name).read_bytes()
    return {"id": None, "version": "1.0.0", "sha256": hashlib.sha256(data).hexdigest()}


CASES = []


def case(cid, description, *, archive=None, url_null=False, writes=WRITES, server=SERVER, held=None,
         result=None, error=None, tags=None):
    inp, after = base()
    inp["policy"]["owner_writes"] = writes
    inp["server"] = server
    sky = next(a for a in inp["zone"]["arenas"] if a["name"] == "skyhall")
    sky["npc_pack"] = held
    rid = f"n{len(CASES) + 1}"
    args = {"name": "skyhall"}
    if url_null:
        args["url"] = None
        inp["fetch"] = {}
    else:
        args["url"] = URL + archive
        args["sha256"] = fixture(archive)["sha256"]
        inp["fetch"] = {URL + archive: {"archive_file": f"feature-bundle/{archive}"}}
    inp["request"] = {"type": "req", "id": rid, "binding": "b_nova", "op": "set_arena_npc_pack", "args": args}
    content = after["content"]
    content["npc_pack"] = held
    if error is not None:
        frames = [{"type": "res", "id": rid, "error": dict({"code": error[0], "message": ""}, **error[1])}]
        events = []
    else:
        record = next(r for r in inp["records"] if r["name"] == "skyhall")
        event = {"seq": inp["log"][-1]["seq"] + 1, "at": inp["now"], "arena": "skyhall", "kind": "changed",
                 "owner": "nova pilot", "by": "nova pilot", "reason": None,
                 "change": {"what": "npc_pack", "npc_pack": result}}
        frames = [{"type": "res", "id": rid, "ok": {"arena": "skyhall", "npc_pack": result}},
                  {"type": "arena_event", "event": event, "record": record}]
        events = [event]
        content["npc_pack"] = result
    after["events"] = events
    c = {"id": cid, "description": description, "section": "set_arena_npc_pack", "op": "answer", "input": inp,
         "expect": {"ok": {"frames": frames, "after": after}}}
    if tags:
        c["tags"] = tags
    CASES.append(c)


def build():
    owner = fixture("npc-data-only-owner.feature.zip")
    owner["id"] = "owner.skyhall.rift-npcs"
    case("snp-install", "The owner puts a data-only NPC pack under the arena's owner. prefix in their arena: "
         "unsigned, with players in it, at once.", archive="npc-data-only-owner.feature.zip", result=owner)
    case("snp-remove", "url null takes the owner NPC pack out of the arena.", url_null=True, held=owner,
         result=None)
    case("snp-not-allowed", "OwnerWrites without npcs: forbidden, for the owner as for staff.",
         archive="npc-data-only-owner.feature.zip", writes="settings, map, files, pack",
         error=("forbidden", {}), tags=["negative"])
    case("snp-invalid", "A bundle that fails its checks: invalid_npc_pack, with the check.",
         archive="npc-npc-pack-invalid.feature.zip",
         error=("invalid_npc_pack", {"check": bundle_check("npc-pack-invalid")}), tags=["negative"])
    case("snp-hooks", "An NPC pack with hooks has a module, so it is not data-only: it needs the signed route.",
         archive="npc-npc-pack.feature.zip", error=("not_data_only", {}), tags=["negative", "security"])
    case("snp-has-pack", "A data-only NPC pack with a pack of its own: has_pack, as art goes in the owner pack.",
         archive="npc-owner-skyhall-with-pack.feature.zip", error=("has_pack", {}), tags=["negative"])
    case("snp-unmet", "A zone without the NPC engine: the pack does not resolve in the arena.",
         archive="npc-data-only-owner.feature.zip", server={"server_api": "0.10.0", "capabilities": {}},
         error=("unmet", {"unmet": [{"kind": "capability", "name": "npc", "need": "npc>=1", "have": None}]}),
         tags=["negative"])
    case("snp-no-prefix", "An id outside the arena's owner. prefix: pack_conflict, so an owner's NPC names never "
         "take a feature's.", archive="npc-data-only.feature.zip", error=("pack_conflict", {}), tags=["negative"])


def render():
    CASES.clear()
    build()
    doc = {"$schema": "../../schema/vectors.schema.json", "spec": "zone-link", "spec_version": "0.19.0",
           "description": "set_arena_npc_pack: data-only NPC packs put in an owner's arena with the operator's "
                          "leave, and each of its refusals.", "cases": CASES}
    return json.dumps(doc, indent=2, ensure_ascii=False) + "\n"


if __name__ == "__main__":
    text = render()
    if "--check" in sys.argv:
        if not OUT.exists() or OUT.read_text() != text:
            sys.exit(f"{OUT} is out of date: run python3 tools/gen_zone_link_npc.py")
        print("ok")
    else:
        OUT.write_text(text)
        print(f"wrote {OUT.name}, {len(CASES)} cases")
