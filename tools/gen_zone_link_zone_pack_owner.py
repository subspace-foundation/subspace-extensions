#!/usr/bin/env python3
"""Vectors for zone-link 0.41.0: arena owners set a zone pack's look for their own arenas.

Writes conformance/vectors/zone-link/zone-packs-owner.json. Each case is built from zone-packs.json's
zone-packs-configure-arena case: the same zone, packs, archives and kept values, with the owner context of the
arena ops added (records, policy, the log and the time) and the request changed to arena_zone_packs or
set_arena_zone_pack. Its expectations are those of the configure case where the two ops write the same values,
and are otherwise written here by hand from the page. Every name and number is invented.

    python3 tools/gen_zone_link_zone_pack_owner.py [--check]
"""

from __future__ import annotations

import copy
import json
import sys
from pathlib import Path

import genargs  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
VEC = ROOT / "conformance" / "vectors" / "zone-link"
OUT = VEC / "zone-packs-owner.json"
TEMPLATE = VEC / "zone-packs.json"
SPEC_VERSION = "0.41.0"
NOW = 1766000000
HUD = "example.zone-hud"

RECORDS = [
    {"name": "cove", "owner": "cove owner", "state": "suspended", "template": "default", "pitch": "A quiet bay.",
     "reason": "Pitch broke the zone rules."},
    {"name": "duel", "owner": "duel owner", "state": "active", "template": "default", "pitch": "Two ships, one lane.",
     "reason": None, "comods": ["duel comod"]},
    {"name": "race", "owner": "race owner", "state": "active", "template": "default",
     "pitch": "Laps around the rocks.", "reason": None},
]
BINDINGS = {"b_owner": "Duel Owner", "b_comod": "Duel Comod", "b_race": "Race Owner", "b_cove": "Cove Owner",
            "b_mod": "Zone Mod", "b_sys": "Zone Sysop", "b_none": "Some Player"}
GROUPS = {"zone mod": {"global": ["zonelink_arenas"], "arenas": {}},
          "zone sysop": {"global": ["zonelink_zone", "zonelink_features"], "arenas": {}}}
NEW_ARENAS = [
    {"name": "cove", "live": False, "players": 0, "regions": [], "settings": [], "map": None, "level_files": []},
    {"name": "race", "live": True, "players": 0, "regions": [], "settings": [], "map": None, "level_files": []},
]


def _template():
    cases = {c["id"]: c for c in json.loads(TEMPLATE.read_text(encoding="utf-8"))["cases"]}
    return cases["zone-packs-configure-arena"], cases["zone-packs-forbidden-owner"]


CONFIGURE, UNCHANGED = _template()


def _stores(stores):
    """The template's stores, with the arenas added here holding the zone's values as pub does."""
    out = copy.deepcopy(stores)
    for a in NEW_ARENAS:
        out[a["name"]] = copy.deepcopy(stores["pub"])
    return dict(sorted(out.items()))


STORES_BEFORE = _stores(UNCHANGED["expect"]["ok"]["after"]["stores"])
STORES_AFTER = _stores(CONFIGURE["expect"]["ok"]["after"]["stores"])
PACKS_BEFORE = UNCHANGED["expect"]["ok"]["after"]["zone_packs"]
PACKS_AFTER = CONFIGURE["expect"]["ok"]["after"]["zone_packs"]
CONFIGURE_ARGS = CONFIGURE["input"]["request"]["args"]
CHANGES = CONFIGURE["expect"]["ok"]["frames"][0]["ok"]["changes"]


def _hud(packs):
    return next(p for p in packs if p["pack_id"] == HUD)


def entry(packs, arena="duel", feature=False):
    """A pack's entry as arena_zone_packs gives it, from list_zone_packs' entry."""
    p = _hud(packs)
    return {"pack_id": p["pack_id"], "version": p["version"], "sha256": p["sha256"], "required": p["required"],
            "zone": p["settings"].get("zone", {}), "arena": p["settings"].get(arena, {}), "feature": feature,
            "look": p["look"]}


def base(op, binding, args, policy=None, records=None, **extra):
    inp = copy.deepcopy(CONFIGURE["input"])
    inp["zone"]["arenas"] = sorted(inp["zone"]["arenas"] + copy.deepcopy(NEW_ARENAS), key=lambda a: a["name"])
    inp["scopes"] = ["read", "features", "arenas"]
    inp["bindings"] = dict(BINDINGS)
    inp["groups"] = copy.deepcopy(GROUPS)
    inp["policy"] = {"owner_writes": "look"} if policy is None else policy
    inp["records"] = copy.deepcopy(RECORDS if records is None else records)
    inp["log"] = []
    inp["now"] = NOW
    inp["arena_changes"] = True
    inp.update(extra)
    inp["request"] = {"type": "req", "id": "r1", "op": op, "binding": binding, "args": args}
    return inp


def after(records=None, events=(), audit=(), blocked=False, changed=False):
    return {"records": copy.deepcopy(RECORDS if records is None else records), "events": list(events),
            "blocked": blocked, "audit": list(audit), "zone_packs": PACKS_AFTER if changed else PACKS_BEFORE,
            "stores": STORES_AFTER if changed else STORES_BEFORE}


def feature_error(code, **members):
    return dict({"code": code, "message": "", "stage": None, "rolled_back": False}, **members)


def res_error(err):
    return [{"type": "res", "id": "r1", "error": err}]


def audit(binding, result):
    p = _hud(PACKS_BEFORE)
    return {"binding": binding, "name": BINDINGS[binding].lower(), "op": "set_arena_zone_pack", "id": HUD,
            "from": p["version"], "to": p["version"], "sha256": p["sha256"], "result": result}


def record(name):
    return copy.deepcopy(next(r for r in RECORDS if r["name"] == name))


def set_ok(binding, settings):
    event = {"seq": 1, "at": NOW, "arena": "duel", "kind": "changed", "owner": "duel owner",
             "by": BINDINGS[binding].lower(), "reason": None,
             "change": {"what": "zone_pack", "pack_id": HUD, "settings": settings}}
    frames = [{"type": "res", "id": "r1", "ok": {"arena": "duel", "changes": CHANGES, "pack": entry(PACKS_AFTER)}},
              {"type": "arena_event", "event": event, "record": record("duel")}]
    return {"ok": {"frames": frames, "after": after(events=[event], audit=[audit(binding, "done")], changed=True)}}


def refused(err, audit_rows=(), **after_kw):
    return {"ok": {"frames": res_error(err), "after": after(audit=audit_rows, **after_kw)}}


def cases() -> list[dict]:
    S = "set_arena_zone_pack"
    R = "arena_zone_packs"
    settings = dict(CONFIGURE_ARGS["settings"])
    set_args = {"name": "duel", "pack_id": HUD, "settings": settings}
    read_ok = {"ok": {"frames": [{"type": "res", "id": "r1",
                                  "ok": {"arena": "duel", "packs": [entry(PACKS_BEFORE)]}}],
                      "after": after()}}
    bad = {"look.nope": "1", "look.notice_secs": "11", "look.notices": "1"}
    problems = [{"arena": None, "key": "look.nope", "problem": "unknown"},
                {"arena": "duel", "key": "look.notice_secs", "problem": "invalid"}]
    suspended = [dict(r, state="suspended", reason="Pitch broke the zone rules.") if r["name"] == "duel" else r
                 for r in RECORDS]
    rows = [
        ("zone-packs-owner-read", R, "The owner reads their arena's zone pack looks: the pack with a look, with the "
         "zone's values and the arena's own, those the pack does not read left out; the pack without a look is not "
         "listed.", base(R, "b_owner", {"name": "duel"}), read_ok, None),
        ("zone-packs-owner-read-switch-off", R, "Reading needs no OwnerWrites word: with look off the owner still "
         "reads the values.", base(R, "b_owner", {"name": "duel"}, policy={}), read_ok, None),
        ("zone-packs-owner-read-forbidden", R, "A player with no rights in the arena may not read it.",
         base(R, "b_none", {"name": "duel"}),
         {"ok": {"frames": res_error({"code": "forbidden", "message": ""}), "after": after()}}, ["negative"]),
        ("zone-packs-owner-set", S, "The owner sets their arena's own values for a zone pack: the same changes, "
         "values and stores as configure_zone_pack with the arena as target, an audit entry and a changed event.",
         base(S, "b_owner", set_args), set_ok("b_owner", settings), None),
        ("zone-packs-owner-set-comod", S, "A co-mod of an active record may set them too (arena_settings).",
         base(S, "b_comod", set_args), set_ok("b_comod", settings), None),
        ("zone-packs-owner-set-staff", S, "Staff with zonelink_arenas zone-wide may set an owned arena's values.",
         base(S, "b_mod", set_args), set_ok("b_mod", settings), None),
        ("zone-packs-owner-other-arena", S, "An owner may not set another owner's arena: forbidden.",
         base(S, "b_race", set_args), refused(feature_error("forbidden")), ["negative"]),
        ("zone-packs-owner-zone-target", "configure_zone_pack", "An owner may not set the zone's values: "
         "configure_zone_pack stays staff-only, forbidden.",
         base("configure_zone_pack", "b_owner", {"pack_id": HUD, "target": "zone", "settings": {"look.notices": "1"}}),
         {"ok": {"frames": res_error(feature_error("forbidden")),
                 "after": {"features": [], "blocked": False, "audit": [], "zone_packs": PACKS_BEFORE,
                           "stores": STORES_BEFORE}}}, ["negative"]),
        ("zone-packs-owner-switch-off", S, "Without look on OwnerWrites the write is forbidden.",
         base(S, "b_owner", set_args, policy={"owner_writes": "settings, map"}), refused(feature_error("forbidden")),
         ["negative"]),
        ("zone-packs-owner-switch-off-staff", S, "OwnerWrites binds staff too: without look, zonelink_arenas staff "
         "are forbidden as well.", base(S, "b_mod", set_args, policy={}), refused(feature_error("forbidden")),
         ["negative"]),
        ("zone-packs-owner-suspended", S, "The record must be active: the owner of a suspended record is answered "
         "wrong_state.", base(S, "b_owner", set_args, records=suspended),
         refused(feature_error("wrong_state"), records=suspended), ["negative"]),
        ("zone-packs-owner-per-minute", S, "The write counts towards WritesPerMinute: with one begun this minute and "
         "a limit of 1 it is limit_reached.",
         base(S, "b_owner", set_args, policy={"owner_writes": "look", "writes_per_minute": 1},
              begun={"duel": [NOW - 1]}),
         refused(feature_error("limit_reached", limit="per_minute")), ["negative"]),
        ("zone-packs-owner-blocked", S, "A blocked zone refuses the write.", base(S, "b_owner", set_args, blocked=True),
         refused(feature_error("blocked"), blocked=True), ["negative"]),
        ("zone-packs-owner-no-such-pack", S, "pack_id must be one of the zone's own packs: no_such_pack, before any "
         "settings check, and not in the audit log.",
         base(S, "b_owner", {"name": "duel", "pack_id": "example.nothing", "settings": {"look.notices": "1"}}),
         refused(feature_error("no_such_pack")), ["negative"]),
        ("zone-packs-owner-bad-settings", S, "Values are checked as configure_zone_pack checks an arena target: a "
         "key the pack does not have is unknown, then a value it cannot read invalid; bad_settings at checking, in "
         "the audit log.", base(S, "b_owner", {"name": "duel", "pack_id": HUD, "settings": bad}),
         refused(feature_error("bad_settings", stage="checking", settings=problems),
                 audit_rows=[audit("b_owner", "bad_settings")]), ["negative"]),
        ("zone-packs-owner-two-spellings", S, "Two keys that differ only in case are bad_request.",
         base(S, "b_owner", {"name": "duel", "pack_id": HUD, "settings": {"look.notices": "1", "look.Notices": "0"}}),
         refused(feature_error("bad_request")), ["negative"]),
        ("zone-packs-owner-look-text-off", S, "OwnerLookText off concerns text look settings only: a pack without "
         "one is set as usual.", base(S, "b_owner", set_args, owner_look_text="off"), set_ok("b_owner", settings),
         None),
        ("zone-packs-owner-dry-run", S, "A dry run checks and answers, rather than bad_settings, what it would "
         "change and what it refuses; it writes, counts, logs and appends nothing.",
         base(S, "b_owner", {"name": "duel", "pack_id": HUD, "settings": bad, "dry_run": True}),
         {"ok": {"frames": [{"type": "res", "id": "r1",
                             "ok": {"arena": "duel", "pack_id": HUD, "dry_run": True,
                                    "changes": [{"key": "look.notices", "old": "0", "new": "1"}],
                                    "refused": problems}}],
                 "after": after()}}, None),
        ("zone-packs-owner-dry-run-switch-off", S, "A dry run is authorized as the write is: without look on "
         "OwnerWrites it is forbidden.",
         base(S, "b_owner", dict(set_args, dry_run=True), policy={}), refused(feature_error("forbidden")),
         ["negative"]),
    ]
    out = []
    for cid, section, desc, inp, expect, tags in rows:
        c = {"id": cid, "description": desc, "section": section, "op": "answer", "input": inp, "expect": expect}
        if tags:
            c["tags"] = tags
        out.append(c)
    return out


def document() -> dict:
    return {
        "$schema": "../../schema/vectors.schema.json",
        "spec": "zone-link",
        "spec_version": SPEC_VERSION,
        "description": "Zone packs for owners (0.41.0): arena_zone_packs and set_arena_zone_pack, an owner's own "
                       "arena's look values for the zone's packs.",
        "cases": cases(),
    }


def outputs() -> dict[Path, str]:
    return {OUT: json.dumps(document(), indent=2, ensure_ascii=False) + "\n"}


if __name__ == "__main__":
    sys.exit(genargs.run(outputs, "gen_zone_link_zone_pack_owner.py"))
