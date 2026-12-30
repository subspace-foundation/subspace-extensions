#!/usr/bin/env python3
"""Vectors for zone-link 0.41.0: arena owners set a zone pack's look for their own arenas (and 0.47.3: a zone
arena whose only record was declined).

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
SPEC_VERSION = "0.47.3"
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


# A zone arena: pub exists and has no record. Staff with zonelink_features run it.
ZA = "pub"
ZA_SETTINGS = {"look.Notice_Secs": "7", "look.Notices": "1"}
# The records with one more for pub, declined: pub is still a zone arena (0.47.3 vectors).
DECLINED = sorted(RECORDS + [{"name": ZA, "owner": "pub pilot", "state": "declined", "template": "default",
                              "pitch": "Everyone welcome.", "reason": "The zone keeps pub."}],
                  key=lambda r: r["name"])


def _with_arena_values(packs, arena, values):
    out = copy.deepcopy(packs)
    p = _hud(out)
    p["settings"] = dict(sorted(dict(p["settings"], **{arena: values}).items()))
    return out


ZA_PACKS_AFTER = _with_arena_values(PACKS_BEFORE, ZA, ZA_SETTINGS)
ZA_STORES_AFTER = copy.deepcopy(STORES_BEFORE)
ZA_STORES_AFTER[ZA][HUD] = dict(sorted(dict(ZA_STORES_AFTER[ZA][HUD], **{k.lower(): v for k, v in
                                                                         ZA_SETTINGS.items()}).items()))
ZA_CHANGES = [{"key": k, "old": None, "new": v} for k, v in sorted(ZA_SETTINGS.items())]

# A zone arena whose name ends in a digit (since 0.44.0 no install or zone pack look reaches it): duel2, which
# loads duel's configuration. Only its own case has it, so every other case's input stays as it was.
NUMBERED = {"name": "duel2", "live": False, "players": 0, "regions": [], "settings": [], "map": None,
            "level_files": []}
NUMBERED_STORES = dict(sorted(dict(STORES_BEFORE, **{NUMBERED["name"]: copy.deepcopy(STORES_BEFORE[ZA])}).items()))


def numbered_input(op, binding, args):
    inp = base(op, binding, args)
    inp["zone"]["arenas"] = sorted(inp["zone"]["arenas"] + [copy.deepcopy(NUMBERED)], key=lambda a: a["name"])
    return inp


def _look_hud_entry():
    cases = {c["id"]: c for c in json.loads(TEMPLATE.read_text(encoding="utf-8"))["cases"]}
    c = cases["zone-packs-feature-pack-arena"]
    return (next(p for p in c["expect"]["ok"]["frames"][0]["ok"]["packs"] if p["pack_id"] == LOOK),
            c["input"]["zone_pack_files"][LOOK + " 1.0.0"])


# OwnerLookText: example.look-hud, served as an optional zone pack, has the text look setting capture_text.
LOOK = "example.look-hud"
LOOK_ENTRY, LOOK_FILE = _look_hud_entry()
LOOK_ZONE = {"look.banner": "classic"}
assert LOOK_ENTRY["settings"] == {"zone": LOOK_ZONE}
assert any(s["key"] == "capture_text" and s["type"] == "text" for s in LOOK_ENTRY["look"]["settings"])
LOOK_PACKS_BEFORE = sorted(copy.deepcopy(PACKS_BEFORE) + [copy.deepcopy(LOOK_ENTRY)], key=lambda p: p["pack_id"])
LOOK_STORES_BEFORE = {a: dict(sorted(dict(s, **{LOOK: dict(LOOK_ZONE)}).items())) for a, s in STORES_BEFORE.items()}
TEXT = {"look.capture_text": "GOAL!"}


def look_input(op, binding, args, duel_kept=None, **kw):
    inp = base(op, binding, args, owner_look_text="off", **kw)
    inp["zone_packs"] = copy.deepcopy(inp["zone_packs"])
    inp["zone_packs"]["optional"] = sorted(inp["zone_packs"]["optional"] + [LOOK + " 1.0.0"])
    inp["zone_pack_files"] = dict(sorted(dict(inp["zone_pack_files"], **{LOOK + " 1.0.0": LOOK_FILE}).items()))
    look_settings = {"zone": dict(LOOK_ZONE)}
    if duel_kept:
        look_settings["duel"] = dict(duel_kept)
    inp["zone_pack_settings"] = dict(sorted(dict(inp["zone_pack_settings"], **{LOOK: look_settings}).items()))
    return inp


def look_entry(packs, arena="duel"):
    p = next(x for x in packs if x["pack_id"] == LOOK)
    return {"pack_id": p["pack_id"], "version": p["version"], "sha256": p["sha256"], "required": p["required"],
            "zone": p["settings"].get("zone", {}), "arena": p["settings"].get(arena, {}), "feature": False,
            "look": p["look"]}


def look_after(audit_rows=(), events=(), changed=False):
    packs, stores = LOOK_PACKS_BEFORE, LOOK_STORES_BEFORE
    if changed:
        packs = copy.deepcopy(LOOK_PACKS_BEFORE)
        p = next(x for x in packs if x["pack_id"] == LOOK)
        p["settings"] = dict(sorted(dict(p["settings"], duel=dict(TEXT)).items()))
        stores = copy.deepcopy(LOOK_STORES_BEFORE)
        stores["duel"][LOOK] = dict(sorted(dict(stores["duel"][LOOK], **TEXT).items()))
    return {"records": copy.deepcopy(RECORDS), "events": list(events), "blocked": False, "audit": list(audit_rows),
            "zone_packs": packs, "stores": stores}


def look_audit(binding, result):
    return {"binding": binding, "name": BINDINGS[binding].lower(), "op": "set_arena_zone_pack", "id": LOOK,
            "from": LOOK_ENTRY["version"], "to": LOOK_ENTRY["version"], "sha256": LOOK_ENTRY["sha256"],
            "result": result}


NOT_OWNER = {"arena": None, "key": "look.capture_text", "problem": "not_owner"}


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
    LOOK_EVENT = {"seq": 1, "at": NOW, "arena": "duel", "kind": "changed", "owner": "duel owner", "by": "zone mod",
                  "reason": None, "change": {"what": "zone_pack", "pack_id": LOOK, "settings": dict(TEXT)}}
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
        ("zone-packs-owner-zone-arena-read", R, "On a zone arena, an arena with no record, staff with "
         "zonelink_features read its zone pack looks.", base(R, "b_sys", {"name": ZA}),
         {"ok": {"frames": [{"type": "res", "id": "r1", "ok": {"arena": ZA, "packs": [entry(PACKS_BEFORE, ZA)]}}],
                 "after": after()}}, None),
        ("zone-packs-owner-zone-arena-read-arenas-staff", R, "On a zone arena zonelink_arenas is not enough: the "
         "read is forbidden.", base(R, "b_mod", {"name": ZA}),
         {"ok": {"frames": res_error({"code": "forbidden", "message": ""}), "after": after()}}, ["negative"]),
        ("zone-packs-owner-zone-arena-set", S, "Staff with zonelink_features set a zone arena's own values: "
         "written and audited as for an owned arena, with no record to check and no event.",
         base(S, "b_sys", {"name": ZA, "pack_id": HUD, "settings": ZA_SETTINGS}),
         {"ok": {"frames": [{"type": "res", "id": "r1",
                             "ok": {"arena": ZA, "changes": ZA_CHANGES, "pack": entry(ZA_PACKS_AFTER, ZA)}}],
                 "after": dict(after(audit=[audit("b_sys", "done")]), zone_packs=ZA_PACKS_AFTER,
                               stores=ZA_STORES_AFTER)}}, None),
        ("zone-packs-owner-zone-arena-set-arenas-staff", S, "On a zone arena zonelink_arenas is not enough: the "
         "write is forbidden.", base(S, "b_mod", {"name": ZA, "pack_id": HUD, "settings": ZA_SETTINGS}),
         refused(feature_error("forbidden")), ["negative"]),
        ("zone-packs-owner-zone-arena-declined-read", R, "Since 0.47.3 vectors (no change in behaviour): pub has "
         "only a declined record, so it is still a zone arena, and staff with zonelink_features read its zone pack "
         "looks as with no record.", base(R, "b_sys", {"name": ZA}, records=DECLINED),
         {"ok": {"frames": [{"type": "res", "id": "r1", "ok": {"arena": ZA, "packs": [entry(PACKS_BEFORE, ZA)]}}],
                 "after": after(records=DECLINED)}}, None),
        ("zone-packs-owner-zone-arena-declined-read-arenas-staff", R, "Since 0.47.3 vectors: on pub, a zone arena "
         "whose only record was declined, zonelink_arenas is not enough: the read is forbidden. A declined record "
         "is not an owner's.", base(R, "b_mod", {"name": ZA}, records=DECLINED),
         {"ok": {"frames": res_error({"code": "forbidden", "message": ""}), "after": after(records=DECLINED)}},
         ["negative"]),
        ("zone-packs-owner-zone-arena-declined-set-arenas-staff", S, "Since 0.47.3 vectors: on pub, a zone arena "
         "whose only record was declined, zonelink_arenas is not enough: the write is forbidden, nothing written "
         "or audited.", base(S, "b_mod", {"name": ZA, "pack_id": HUD, "settings": ZA_SETTINGS}, records=DECLINED),
         refused(feature_error("forbidden"), records=DECLINED), ["negative"]),
        ("zone-packs-owner-zone-arena-declined-read-owner", R, "Since 0.47.3 vectors: the owner named on pub's "
         "declined record has no rights in it: a declined record is not an owner's, so the read is forbidden.",
         base(R, "b_pub", {"name": ZA}, records=DECLINED, bindings=dict(BINDINGS, b_pub="Pub Pilot")),
         {"ok": {"frames": res_error({"code": "forbidden", "message": ""}), "after": after(records=DECLINED)}},
         ["negative"]),
        ("zone-packs-owner-zone-arena-declined-set-owner", S, "Since 0.47.3 vectors: the owner named on pub's "
         "declined record may not set its zone pack looks: forbidden, nothing written or audited.",
         base(S, "b_pub", {"name": ZA, "pack_id": HUD, "settings": ZA_SETTINGS}, records=DECLINED,
              bindings=dict(BINDINGS, b_pub="Pub Pilot")),
         refused(feature_error("forbidden"), records=DECLINED), ["negative"]),
        ("zone-packs-owner-zone-arena-set-player", S, "An arena's owner has no rights in a zone arena: forbidden.",
         base(S, "b_owner", {"name": ZA, "pack_id": HUD, "settings": ZA_SETTINGS}),
         refused(feature_error("forbidden")), ["negative"]),
        ("zone-packs-owner-numbered-arena", S, "Since 0.44.0, on duel2, a zone arena whose name ends in a digit and "
         "so loads duel's configuration, staff with zonelink_features are name_refused, before no_such_pack and "
         "not in the audit log.",
         numbered_input(S, "b_sys", {"name": NUMBERED["name"], "pack_id": "example.nothing", "settings": ZA_SETTINGS}),
         {"ok": {"frames": res_error(feature_error("name_refused")),
                 "after": dict(after(), stores=NUMBERED_STORES)}}, ["negative"]),
        ("zone-packs-owner-look-text-refused", S, "With OwnerLookText off an owner may not set a text look "
         "setting: not_owner, bad_settings at checking, in the audit log.",
         look_input(S, "b_owner", {"name": "duel", "pack_id": LOOK, "settings": TEXT}),
         {"ok": {"frames": res_error(feature_error("bad_settings", stage="checking", settings=[NOT_OWNER])),
                 "after": look_after([look_audit("b_owner", "bad_settings")])}}, ["negative"]),
        ("zone-packs-owner-look-text-order", S, "not_owner comes between unknown and invalid: a co-mod's unknown "
         "key, text setting and bad choice are listed in that order.",
         look_input(S, "b_comod", {"name": "duel", "pack_id": LOOK,
                                   "settings": {"look.nope": "1", "look.capture_text": "GOAL!",
                                                "look.mode": "sideways"}}),
         {"ok": {"frames": res_error(feature_error("bad_settings", stage="checking", settings=[
             {"arena": None, "key": "look.nope", "problem": "unknown"}, NOT_OWNER,
             {"arena": "duel", "key": "look.mode", "problem": "invalid"}])),
                 "after": look_after([look_audit("b_comod", "bad_settings")])}}, ["negative"]),
        ("zone-packs-owner-look-text-dry-run", S, "A dry run lists the text setting as not_owner in refused; its "
         "changes, like the write's, include removing a kept value the pack does not read.",
         look_input(S, "b_owner", {"name": "duel", "pack_id": LOOK, "settings": dict(TEXT, **{"look.mode": "digits"}),
                                   "dry_run": True}, duel_kept={"look.speed": "fast"}),
         {"ok": {"frames": [{"type": "res", "id": "r1",
                             "ok": {"arena": "duel", "pack_id": LOOK, "dry_run": True,
                                    "changes": [{"key": "look.mode", "old": None, "new": "digits"},
                                                {"key": "look.speed", "old": "fast", "new": None}],
                                    "refused": [NOT_OWNER]}}],
                 "after": look_after()}}, None),
        ("zone-packs-owner-look-text-staff", S, "OwnerLookText binds only players the arena alone allows: "
         "zonelink_arenas staff set the text setting.",
         look_input(S, "b_mod", {"name": "duel", "pack_id": LOOK, "settings": TEXT}),
         {"ok": {"frames": [
             {"type": "res", "id": "r1",
              "ok": {"arena": "duel", "changes": [{"key": "look.capture_text", "old": None, "new": "GOAL!"}],
                     "pack": look_entry(look_after(changed=True)["zone_packs"])}},
             {"type": "arena_event", "event": LOOK_EVENT, "record": record("duel")}],
                 "after": look_after([look_audit("b_mod", "done")], [LOOK_EVENT], changed=True)}}, None),
        ("zone-packs-owner-look-text-staff-dry-run", S, "A zonelink_features sysop's dry run refuses nothing for "
         "the text setting.",
         look_input(S, "b_sys", {"name": "duel", "pack_id": LOOK, "settings": TEXT, "dry_run": True}),
         {"ok": {"frames": [{"type": "res", "id": "r1",
                             "ok": {"arena": "duel", "pack_id": LOOK, "dry_run": True,
                                    "changes": [{"key": "look.capture_text", "old": None, "new": "GOAL!"}],
                                    "refused": []}}],
                 "after": look_after()}}, None),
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
                       "arena's look values for the zone's packs; since 0.44.0 none in an arena whose name ends "
                       "in a digit.",
        "cases": cases(),
    }


def outputs() -> dict[Path, str]:
    return {OUT: json.dumps(document(), indent=2, ensure_ascii=False) + "\n"}


if __name__ == "__main__":
    sys.exit(genargs.run(outputs, "gen_zone_link_zone_pack_owner.py"))
