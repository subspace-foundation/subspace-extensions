"""Vectors for zone-link 0.28.1: staff levels and scopes, a capability per who-may rule, and my_rights.

Writes conformance/vectors/zone-link/staff-levels.json:

- `rights` cases: a player's zone-wide group, the group reported in each arena (the higher level wins),
  owner and co-mod records, and the capabilities my_rights reports;
- `may` cases: step 7 of Authorizing a request for every op that names an arena, for each kind of actor
  (owner and co-mod in each record state, zone-wide mod, smod and sysop, staff-list staff for one arena,
  0.27-style holders of zonelink_arenas or zonelink_features alone, a plain player), on an owned arena and
  a zone arena, with the operator's switches on and off;
- `answer` cases: my_rights over the link, and existing staff cases replayed with a zone-wide or
  staff-list smod or mod in place of a zonelink_arenas holder, which must answer exactly the same.

The `may` rules below are the table in the page's "Who may use each op", written as data. Every name,
group and number is invented.

    python3 tools/gen_zone_link_staff_levels.py [--check]
"""

import copy
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
VEC = ROOT / "conformance" / "vectors" / "zone-link"
OUT = VEC / "staff-levels.json"

RANK = {"default": 0, "mod": 1, "smod": 2, "sysop": 3}
MOD_CAPS = ["arena_bots", "arena_controls", "arena_settings"]
SMOD_CAPS = sorted(MOD_CAPS + ["arena_comods", "arena_features", "arena_privacy", "arena_scripts", "arena_upload"])
ZONE_ONLY = {"zonelink_zone", "zonelink_link", "zonelink_features", "zonelink_arenas"}
LINK_CAPS = set(SMOD_CAPS) | ZONE_ONLY | {"zonelink_arena"}

# The zone's group definitions, as a zone following the page's advice would have them, plus a few of
# its own: a referee group with no link capability, and two 0.27-style groups that have only one
# zone-wide link capability each.
GROUP_DEFS = {
    "mod": {"level": "mod", "capabilities": MOD_CAPS + ["seeprivfreq"]},
    "smod": {"level": "smod", "capabilities": SMOD_CAPS + ["seeprivfreq", "managebots"]},
    "sysop": {"level": "sysop", "capabilities": SMOD_CAPS + ["seeprivfreq", "managebots", "insmod", "zonelink_arena",
                                                              "zonelink_arenas", "zonelink_features", "zonelink_link",
                                                              "zonelink_zone"]},
    "arenaowner": {"level": "smod", "capabilities": SMOD_CAPS},
    "arenacomod": {"level": "mod", "capabilities": MOD_CAPS},
    "referee": {"level": "mod", "capabilities": ["seeprivfreq"]},
    "arenastaff": {"level": "smod", "capabilities": ["zonelink_arenas"]},
    "featurestaff": {"level": "smod", "capabilities": ["zonelink_features", "zonelink_zone"]},
    "reader": {"level": "default", "capabilities": ["zonelink_arena"]},
}

RECORDS = [
    {"name": "frostbite", "owner": "frost byte", "state": "suspended", "template": "default",
     "pitch": "Ice map.", "reason": "Pitch broke the rules.", "comods": ["sleet"]},
    {"name": "oldyard", "owner": "old hand", "state": "archived", "template": "default",
     "pitch": "An old favourite.", "reason": None},
    {"name": "rockpit", "owner": "rock fan", "state": "requested", "template": "default",
     "pitch": "Tight tunnels.", "reason": None},
    {"name": "skyhall", "owner": "nova pilot", "state": "active", "template": "default",
     "pitch": "Open sky, long lanes.", "reason": None, "comods": ["ash vane"]},
    {"name": "swamp", "owner": "nova pilot", "state": "declined", "template": "default",
     "pitch": "Wet and slow.", "reason": "Too like another arena."},
]


# ------------------------------------------------------------------------------------------ the model


def level(defs, group):
    if group == "arenaowner":
        return "smod"
    if group == "arenacomod":
        return "mod"
    return defs.get(group, {}).get("level", "default")


def caps(defs, group):
    return set(defs.get(group, {}).get("capabilities", []))


def record(records, name):
    return next((r for r in records if r["name"] == name and r["state"] != "declined"), None)


def base_name(name):
    """The staff list's entry an arena takes (0.28.1): its name without trailing digits, (public) if none is left."""
    return name.rstrip("0123456789") or "(public)"


def staff_entries(staff):
    """The staff list's arena entries that can count: those under a base name."""
    return {k: g for k, g in staff.get("arenas", {}).items() if base_name(k) == k}


def arena_view(inp, arena):
    """((effective group, from), record, owner, co-mod, record grants, groups' capabilities) for `arena`.

    The effective group only names the group and level my_rights reports. The capabilities that hold
    are every group's: the zone-wide group's, the staff list's group for the arena and the record's
    group, less the zone-wide-only ones, plus the record grants (kept apart, as `may` needs them)."""
    defs, staff, player = inp["group_defs"], inp["staff"], inp["player"]
    zg = staff.get("global") or "default"
    rec = record(inp.get("records", []), arena)
    owner = rec is not None and rec["owner"] == player
    comod = rec is not None and player in rec.get("comods", [])
    active = rec is not None and rec["state"] == "active"
    rg = ("arenaowner", "owner") if owner and active else ("arenacomod", "comod") if comod and active else None
    entries = staff_entries(staff)
    sg = (entries[base_name(arena)], "staff") if base_name(arena) in entries else None
    ag = sg
    if rg is not None and (ag is None or RANK[level(defs, rg[0])] > RANK[level(defs, ag[0])]):
        ag = rg
    eff = (zg, "zone") if ag is None or RANK[level(defs, zg)] >= RANK[level(defs, ag[0])] else ag
    grants = set(SMOD_CAPS) if owner and active else set(MOD_CAPS) if comod and active else set()
    held = caps(defs, zg) | (caps(defs, sg[0]) if sg else set()) | (caps(defs, rg[0]) if rg else set())
    return eff, rec, owner, comod, grants, held - ZONE_ONLY


def rights(inp):
    defs, staff, player = inp["group_defs"], inp["staff"], inp["player"]
    zg = staff.get("global") or "default"
    zcaps = caps(defs, zg)
    names = set(staff_entries(staff))
    for r in inp.get("records", []):
        if r["state"] == "declined":
            continue
        if r["owner"] == player or (r["state"] == "active" and player in r.get("comods", [])):
            names.add(r["name"])
    arenas = []
    for a in sorted(names, key=lambda n: n.encode()):
        (group, src), rec, owner, comod, grants, groups_held = arena_view(inp, a)
        held = (zcaps & ZONE_ONLY) | (groups_held & LINK_CAPS) | grants
        arenas.append({"arena": a, "group": group, "level": level(defs, group), "from": src,
                       "record": rec["state"] if rec is not None and (owner or comod) else None,
                       "capabilities": sorted(held, key=str.encode)})
    return {"zone": {"group": zg, "level": level(defs, zg), "capabilities": sorted(zcaps & LINK_CAPS, key=str.encode)},
            "arenas": arenas}


def words(text):
    return [w.strip().lower() for w in (text or "").split(",") if w.strip()]


UPLOAD = {"set_arena_map": "map", "add_arena_file": "files", "remove_arena_file": "files",
          "set_arena_pack": "pack", "set_arena_npc_pack": "npcs"}
READS = ["get_settings", "get_map", "list_files"]
STAFF_OPS = ["approve_arena", "decline_arena", "suspend_arena", "archive_arena", "transfer_arena", "adopt_arena",
             "create_arena", "set_arena_limit", "list_arena_limits"]
FEATURE_OPS = ["list_features", "check_feature", "install_feature", "configure_feature", "update_feature",
               "remove_feature", "feature_log", "list_zone_packs", "configure_zone_pack"]
BINDING_ONLY = ["zone_info", "list_arenas", "request_arena", "arena_status", "list_my_arenas", "arena_log",
                "my_rights"]
CONTROL_SWITCH = {"restart_arena": "restart", "cancel_restart": "restart", "set_arena_messages": "messages",
                  "set_arena_privacy": "privacy"}

# op -> (capability, record grant only while active, also: zone-wide capabilities that allow it too)
RULES = {
    "arena_content": ("arena_settings", False, ["zonelink_arenas"]),
    "list_arena_scripts": ("arena_settings", False, ["zonelink_arenas"]),
    "get_arena_script": ("arena_settings", False, ["zonelink_arenas"]),
    "arena_script_log": ("arena_settings", False, ["zonelink_arenas"]),
    "set_arena_settings": ("arena_settings", False, ["zonelink_arenas"]),
    "set_arena_script": ("arena_scripts", False, ["zonelink_arenas"]),
    "remove_arena_script": ("arena_scripts", False, ["zonelink_arenas"]),
    "set_arena_script_enabled": ("arena_scripts", False, ["zonelink_arenas"]),
    "wipe_arena_script_data": ("arena_scripts", False, ["zonelink_arenas"]),
    "install_arena_feature": ("arena_features", False, ["zonelink_features"]),
    "set_arena_feature_settings": ("arena_settings", False, ["zonelink_features"]),
    "set_arena_feature_graphics": ("arena_settings", False, ["zonelink_features"]),
    "remove_arena_feature": ("arena_features", False, ["zonelink_arenas", "zonelink_features"]),
    "arena_controls": ("arena_controls", False, ["zonelink_arenas"]),
    "restart_arena": ("arena_controls", False, ["zonelink_arenas"]),
    "cancel_restart": ("arena_controls", False, ["zonelink_arenas"]),
    "set_arena_messages": ("arena_controls", False, ["zonelink_arenas"]),
    "set_arena_privacy": ("arena_privacy", False, ["zonelink_arenas"]),
    "list_bots": ("arena_bots", True, ["zonelink_arenas"]),
    "set_bots": ("arena_bots", True, ["zonelink_arenas"]),
    "add_arena_comod": ("arena_comods", False, ["zonelink_arenas"]),
    "remove_arena_comod": ("arena_comods", False, ["zonelink_arenas"]),
}
for _op in UPLOAD:
    RULES[_op] = ("arena_upload", False, ["zonelink_arenas"])
for _op in READS:
    RULES[_op] = ("arena_settings", True, [])
ALL_OPS = set(RULES) | set(STAFF_OPS) | set(FEATURE_OPS) | set(BINDING_ONLY) | {"revive_arena"}


def may(inp):
    op, args = inp["op"], inp.get("args", {})
    if op not in ALL_OPS:
        return None
    defs, staff, player = inp["group_defs"], inp["staff"], inp["player"]
    pol = inp.get("policy", {})
    G = caps(defs, staff.get("global") or "default")
    if op in BINDING_ONLY:
        return "allowed"
    if op in FEATURE_OPS:
        if "zonelink_features" in G or (op in ("list_features", "feature_log", "list_zone_packs")
                                        and "zonelink_zone" in G):
            return "allowed"
        if op not in ("list_zone_packs", "configure_zone_pack") and inp.get("owner_may", "none") == "listed" and any(
                r["owner"] == player and r["state"] == "active" for r in inp.get("records", [])):
            return "owner_route_removed"
        return "forbidden"
    if op in STAFF_OPS:
        return "allowed" if "zonelink_arenas" in G else "forbidden"
    arena = (args.get("arena") if op in READS else args.get("name")).lower()
    _, rec, owner, comod, grants, E = arena_view(inp, arena)
    if op == "revive_arena":
        ok = "zonelink_arenas" in G or (owner and rec["state"] == "archived")
        return "allowed" if ok else "forbidden"
    cap, active_only, also = RULES[op]
    active = rec is not None and rec["state"] == "active"
    if owner and not active and not active_only:
        grants = set(SMOD_CAPS)
    held = cap in E or cap in grants
    if op in READS:
        held = held or "zonelink_zone" in G or "zonelink_arena" in E
    held = held or any(c in G for c in also)
    if op == "remove_arena_comod" and args.get("player", "").lower() == player:
        held = True
    if not held:
        return "forbidden"
    ow, oc = words(pol.get("owner_writes")), words(pol.get("owner_controls"))
    scripts_on = pol.get("owner_scripts", "off").strip().lower() == "on" and "scripts" in ow
    listed = inp.get("owner_may", "none") == "listed" and args.get("id") in inp.get("owner_list", [])
    switch = True
    if op == "set_arena_settings":
        switch = "settings" in ow
    elif op in UPLOAD:
        switch = UPLOAD[op] in ow
    elif op == "set_arena_script" or (op == "set_arena_script_enabled" and args.get("enabled") is True):
        switch = scripts_on
    elif op in ("install_arena_feature", "set_arena_feature_settings", "set_arena_feature_graphics"):
        switch = listed
    elif op in CONTROL_SWITCH:
        switch = CONTROL_SWITCH[op] in oc
    elif op == "set_bots":
        switch = "bots" in ow or "arena_bots" in G or "zonelink_arenas" in G
    return "allowed" if switch else "forbidden"


# ------------------------------------------------------------------------------------------ cases

CASES = []


def slug(text):
    return text.replace("_", "-").replace(" ", "-")


def rights_case(cid, description, staff, player, section="my_rights", records=None, defs=None):
    inp = {"group_defs": defs or GROUP_DEFS, "staff": staff,
           "records": RECORDS if records is None else records, "player": player}
    CASES.append({"id": cid, "description": description, "section": section, "op": "rights",
                  "input": inp, "expect": {"ok": rights(inp)}})


rights_case("rights-plain", "A player with no staff entry and no record: default, no capabilities, no arenas.",
            {"global": None, "arenas": {}}, "kite flyer")
rights_case("rights-zone-mod", "A zone-wide mod: the mod arena capabilities only; other powers of the group are not listed.",
            {"global": "mod", "arenas": {}}, "zone mod", section="capabilities")
rights_case("rights-zone-smod", "A zone-wide smod: all eight arena capabilities, and no zone-wide-only one.",
            {"global": "smod", "arenas": {}}, "zone smod", section="capabilities")
rights_case("rights-zone-sysop", "A zone-wide sysop: the arena capabilities and the zone-wide-only ones.",
            {"global": "sysop", "arenas": {}}, "zone sysop", section="capabilities")
rights_case("rights-owner", "The owner of an active record is its arena-scoped smod (arenaowner); the declined record "
            "is not listed.", {"global": None, "arenas": {}}, "nova pilot", section="record-grants")
rights_case("rights-comod", "A co-mod of an active record is its arena-scoped mod (arenacomod).",
            {"global": None, "arenas": {}}, "ash vane", section="record-grants")
rights_case("rights-comod-suspended", "A co-mod of a suspended record has no arena group from it and is not listed.",
            {"global": None, "arenas": {}}, "sleet", section="record-grants")
rights_case("rights-owner-suspended", "The owner of a suspended record is listed with its state, but has only their "
            "zone-wide group there and no record grant.", {"global": None, "arenas": {}}, "frost byte",
            section="record-grants")
rights_case("rights-owner-requested", "The owner of a requested record is listed with its state and no record grant.",
            {"global": "referee", "arenas": {}}, "rock fan", section="record-grants")
rights_case("rights-sysop-owner", "A zone-wide sysop who owns an arena stays a sysop there: the higher level wins.",
            {"global": "sysop", "arenas": {}}, "nova pilot", section="scopes")
rights_case("rights-smod-owner-tie", "A zone-wide smod who owns an arena: both rank as smod, so the zone-wide group is "
            "the effective one, and the record grants still hold.", {"global": "smod", "arenas": {}}, "nova pilot",
            section="scopes")
rights_case("rights-mod-owner", "A zone-wide mod who owns an arena is its smod: arenaowner outranks mod there.",
            {"global": "mod", "arenas": {}}, "nova pilot", section="scopes")
rights_case("rights-staff-arena-smod", "A staff list smod for one arena has the smod arena capabilities there only.",
            {"global": None, "arenas": {"meadow": "smod"}}, "meadow keeper", section="scopes")
rights_case("rights-staff-mod-owner", "An owner the staff list makes a mod in their arena: arenaowner ranks higher, "
            "so it is the arena group.", {"global": None, "arenas": {"skyhall": "mod"}}, "nova pilot", section="scopes")
rights_case("rights-staff-smod-owner", "An owner the staff list makes an smod in their arena: they rank alike, so the "
            "staff list's group is the arena group; the record grants hold.",
            {"global": None, "arenas": {"skyhall": "smod"}}, "nova pilot", section="scopes")
rights_case("rights-zone-smod-staff-mod", "A zone-wide smod whom the staff list makes a mod in one arena stays an smod "
            "there.", {"global": "smod", "arenas": {"meadow": "mod"}}, "zone smod", section="scopes")
rights_case("rights-arena-sysop", "A staff list sysop for one arena is a sysop there, but the zone-wide-only "
            "capabilities never come from an arena group.", {"global": None, "arenas": {"meadow": "sysop"}},
            "meadow keeper", section="scopes")
rights_case("rights-arena-sysop-zone-features", "Zone-wide-only capabilities that the zone-wide group has are listed "
            "for every arena, whichever group wins there.",
            {"global": "featurestaff", "arenas": {"meadow": "sysop"}}, "meadow keeper", section="scopes")
rights_case("rights-unknown-group", "A group the zone does not define has level default and no capabilities.",
            {"global": "ghost", "arenas": {"meadow": "phantom"}}, "kite flyer")
rights_case("rights-reader-arena", "zonelink_arena counts in an arena group, and an arena entry is listed even "
            "when the zone-wide group is the reported one.", {"global": "mod", "arenas": {"meadow": "reader"}},
            "zone mod", section="scopes")
rights_case("rights-tie-arena-mod", "A zone-wide group of the zone's own at level mod with no link capability, and a "
            "staff list mod for one arena: the zone-wide group is reported (a tie), and the arena mod's "
            "capabilities still hold there.", {"global": "referee", "arenas": {"meadow": "mod"}}, "whistle",
            section="scopes")
rights_case("rights-tie-reader", "A plain player whom the staff list puts in an unranked group with zonelink_arena "
            "for one arena: default is reported (a tie), and zonelink_arena holds there.",
            {"global": None, "arenas": {"meadow": "reader"}}, "kite flyer", section="scopes")
rights_case("rights-arenaowner-level", "arenaowner ranks as smod whatever its definition's level says.",
            {"global": None, "arenas": {"skyhall": "mod"}}, "nova pilot", section="staff-levels-and-scopes",
            defs=dict(GROUP_DEFS, arenaowner={"level": "default", "capabilities": SMOD_CAPS}))
rights_case("rights-several", "Arenas are sorted by name: a staff list entry, an owned record and a co-mod record.",
            {"global": None, "arenas": {"meadow": "mod"}}, "nova pilot",
            records=RECORDS + [{"name": "bayou", "owner": "frost byte", "state": "active", "template": "default",
                                "pitch": "Warm water.", "reason": None, "comods": ["nova pilot"]}])

# --- may

ALL_ON = {"owner_writes": "settings, map, files, pack, bots, npcs, scripts",
          "owner_controls": "privacy, restart, messages", "owner_scripts": "on"}
FEATURE = "example.flag-duel"

ACTORS = {
    "owner": ("nova pilot", {"global": None, "arenas": {}}, "the owner"),
    "comod": ("ash vane", {"global": None, "arenas": {}}, "a co-mod"),
    "zone-mod": ("zone mod", {"global": "mod", "arenas": {}}, "a zone-wide mod"),
    "zone-smod": ("zone smod", {"global": "smod", "arenas": {}}, "a zone-wide smod"),
    "zone-sysop": ("zone sysop", {"global": "sysop", "arenas": {}}, "a zone-wide sysop"),
    "arena-mod": ("arena mod", {"global": None, "arenas": {"skyhall": "mod", "(public)": "mod"}},
                  "a staff list mod for the arena"),
    "arena-smod": ("arena smod", {"global": None, "arenas": {"skyhall": "smod", "(public)": "smod"}},
                   "a staff list smod for the arena"),
    "other-smod": ("meadow keeper", {"global": None, "arenas": {"meadow": "smod"}},
                   "a staff list smod for another arena"),
    "plain": ("kite flyer", {"global": None, "arenas": {}}, "a plain player"),
    "referee": ("whistle", {"global": "referee", "arenas": {}}, "a zone-wide group of the zone's own with no link capability"),
    "arenastaff": ("yard warden", {"global": "arenastaff", "arenas": {}}, "a group with zonelink_arenas alone"),
    "featurestaff": ("pack keeper", {"global": "featurestaff", "arenas": {}}, "a group with zonelink_features alone"),
}

ARENA_OPS = [
    ("get_settings", {"arena": "skyhall"}), ("get_map", {"arena": "skyhall"}), ("list_files", {"arena": "skyhall"}),
    ("arena_content", {}), ("set_arena_settings", {"changes": [{"section": "Misc", "key": "GreetMessage", "value": "Hi"}]}),
    ("set_arena_map", {"url": "https://subspacefoundation.com/m.lvl", "sha256": "0" * 64, "size": 4}),
    ("add_arena_file", {"file": "a.lvz", "url": "https://subspacefoundation.com/a.lvz", "sha256": "0" * 64, "size": 4}),
    ("remove_arena_file", {"file": "a.lvz"}),
    ("set_arena_pack", {"url": None}), ("set_arena_npc_pack", {"url": None}),
    ("list_arena_scripts", {}), ("get_arena_script", {"script": "game"}), ("arena_script_log", {}),
    ("set_arena_script", {"script": "game", "source": "server.arena_message(\"Hi\")\n"}),
    ("remove_arena_script", {"script": "game"}),
    ("set_arena_script_enabled", {"script": "game", "enabled": True}),
    ("set_arena_script_enabled", {"script": "game", "enabled": False}),
    ("wipe_arena_script_data", {"confirm": True}),
    ("install_arena_feature", {"id": FEATURE}), ("set_arena_feature_settings", {"id": FEATURE, "settings": {}}),
    ("set_arena_feature_graphics", {"id": FEATURE, "picks": {}}),
    ("remove_arena_feature", {"id": FEATURE}),
    ("arena_controls", {}), ("set_arena_privacy", {"privacy": "hidden"}), ("restart_arena", {"at": 0}),
    ("cancel_restart", {}), ("set_arena_messages", {"greeting": "Hi", "timed": []}),
    ("list_bots", {}), ("set_bots", {"changes": [{"do": "remove_all"}]}),
    ("add_arena_comod", {"player": "river wren"}), ("remove_arena_comod", {"player": "ash vane"}),
    ("revive_arena", {}), ("suspend_arena", {"reason": "Testing."}), ("transfer_arena", {"to": "river wren"}),
]


def op_args(op, args, arena):
    a = dict(args)
    if op in READS:
        a["arena"] = arena
    else:
        a = dict({"name": arena}, **a)
    return a


def may_case(cid, description, actor, op, args, arena, *, policy=None, owner_may="listed", section="who-may-use-each-op"):
    player, staff, _ = ACTORS[actor]
    inp = {"group_defs": GROUP_DEFS, "staff": staff, "records": RECORDS, "player": player, "op": op,
           "args": op_args(op, args, arena), "policy": ALL_ON if policy is None else policy,
           "owner_may": owner_may, "owner_list": [FEATURE]}
    answer = may(inp)
    CASES.append({"id": cid, "description": description.format(answer=answer), "section": section, "op": "may",
                  "input": inp, "expect": {"ok": {"answer": answer}}})
    return answer


def label(op, args):
    if op == "set_arena_script_enabled":
        return f"{op} {'true' if args['enabled'] else 'false'}"
    return op


def cid_of(prefix, actor, op, args, arena):
    tail = "-on" if op == "set_arena_script_enabled" and args["enabled"] else "-off" if op == "set_arena_script_enabled" else ""
    return f"{prefix}-{actor}-{slug(op)}{tail}-{slug(arena)}"


# Every actor, every op, on the active owned arena skyhall, all switches on.
for actor, (_, _, who) in ACTORS.items():
    for op, args in ARENA_OPS:
        may_case(cid_of("may", actor, op, args, "skyhall"),
                 f"{who[0].upper() + who[1:]}, {label(op, args)} on an active owned arena, switches on: {{answer}}.",
                 actor, op, args, "skyhall")

# Owners and co-mods of records that are not active.
for actor, player, arena, state in [("owner", "frost byte", "frostbite", "suspended"),
                                    ("comod", "sleet", "frostbite", "suspended"),
                                    ("owner", "old hand", "oldyard", "archived"),
                                    ("owner", "rock fan", "rockpit", "requested")]:
    ACTORS[f"{actor}-{state}"] = (player, {"global": None, "arenas": {}}, f"the {'owner' if actor == 'owner' else 'co-mod'} of a {state} record")
    for op, args in ARENA_OPS:
        may_case(cid_of("may", f"{actor}-{state}", op, args, arena),
                 f"The {'owner' if actor == 'owner' else 'co-mod'} of a {state} record, {label(op, args)}: {{answer}} "
                 f"(an owner keeps the grants only to reach the op's state check, never for the read or bot ops).",
                 f"{actor}-{state}", op, args, arena, section="record-grants")

# A zone arena (no record): only the player's groups and the "also" column count.
ZONE_ARENA_OPS = [(op, args) for op, args in ARENA_OPS
                  if op not in ("add_arena_comod", "remove_arena_comod", "revive_arena", "suspend_arena", "transfer_arena")]
for actor in ["zone-mod", "zone-smod", "arena-mod", "arena-smod", "other-smod", "plain", "arenastaff", "featurestaff"]:
    who = ACTORS[actor][2]
    for op, args in ZONE_ARENA_OPS:
        may_case(cid_of("may-za", actor, op, args, "0"),
                 f"{who[0].upper() + who[1:]}, {label(op, args)} on zone arena 0 (no record): {{answer}}.",
                 actor, op, args, "0", section="zone-arenas")

# Switches off: they bind everyone they name, staff included; set_bots binds only arena-scoped holders.
OFF = {"owner_writes": "", "owner_controls": "", "owner_scripts": "off"}
SWITCHED = [(op, args) for op, args in ARENA_OPS
            if op in ("set_arena_settings", "set_bots", "set_arena_script", "remove_arena_script",
                      "set_arena_script_enabled", "wipe_arena_script_data", "install_arena_feature",
                      "set_arena_feature_settings", "set_arena_feature_graphics", "remove_arena_feature",
                      "set_arena_privacy", "restart_arena",
                      "cancel_restart", "set_arena_messages", "arena_controls") or op in UPLOAD]
for actor in ["owner", "comod", "zone-mod", "zone-smod", "zone-sysop", "arena-smod", "arenastaff"]:
    who = ACTORS[actor][2]
    for op, args in SWITCHED:
        may_case(cid_of("may-off", actor, op, args, "skyhall"),
                 f"{who[0].upper() + who[1:]}, {label(op, args)} with OwnerWrites and OwnerControls empty, "
                 f"OwnerScripts off and OwnerMay none: {{answer}}.",
                 actor, op, args, "skyhall", policy=OFF, owner_may="none")

# Owner scripts: OwnerScripts on but scripts not on OwnerWrites is off.
for actor in ["owner", "zone-smod"]:
    who = ACTORS[actor][2]
    for op, args in [(o, a) for o, a in ARENA_OPS if o in ("set_arena_script", "set_arena_script_enabled")]:
        may_case(cid_of("may-noscripts", actor, op, args, "skyhall"),
                 f"{who[0].upper() + who[1:]}, {label(op, args)} with OwnerScripts on but scripts not on OwnerWrites: {{answer}}.",
                 actor, op, args, "skyhall", policy=dict(ALL_ON, owner_writes="settings, map"), section="script-policy")

# A feature not on OwnerList is forbidden to everyone, sysops included; remove_arena_feature is not.
for actor in ["owner", "zone-smod", "zone-sysop", "featurestaff"]:
    who = ACTORS[actor][2]
    for op in ("install_arena_feature", "set_arena_feature_settings", "set_arena_feature_graphics",
               "remove_arena_feature"):
        args = {"id": "example.other"}
        if op == "set_arena_feature_settings":
            args["settings"] = {}
        elif op == "set_arena_feature_graphics":
            args["picks"] = {}
        may_case(f"may-unlisted-{actor}-{slug(op)}",
                 f"{who[0].upper() + who[1:]}, {op} for a feature not on OwnerList: {{answer}}.",
                 actor, op, args, "skyhall", section="who-may-use-the-owner-feature-ops")

# The zone-wide feature ops: zonelink_features zone-wide, never an arena group or a record.
FEATURE_CASES = [
    ("zone-sysop", "install_feature", {"url": "https://subspacefoundation.com/f.zip", "sha256": "0" * 64,
                                       "scope": "zone"}, "listed"),
    ("featurestaff", "update_feature", {"id": FEATURE}, "listed"),
    ("zone-smod", "install_feature", {"url": "https://subspacefoundation.com/f.zip", "sha256": "0" * 64,
                                      "scope": "zone"}, "none"),
    ("arena-smod", "configure_feature", {"id": FEATURE, "settings": {}}, "none"),
    ("owner", "install_feature", {"url": "https://subspacefoundation.com/f.zip", "sha256": "0" * 64,
                                  "scope": "arena", "arena": "skyhall"}, "listed"),
    ("owner", "remove_feature", {"id": FEATURE}, "none"),
    ("owner-suspended", "remove_feature", {"id": FEATURE}, "listed"),
    ("featurestaff", "list_features", {}, "none"),
    ("zone-smod", "list_features", {}, "none"),
    ("zone-mod", "list_zone_packs", {}, "none"),
    ("owner", "configure_zone_pack", {"id": "example.zone-hud", "target": "skyhall", "settings": {}}, "listed"),
]
for actor, op, args, owner_may in FEATURE_CASES:
    player, staff, who = ACTORS[actor]
    inp = {"group_defs": GROUP_DEFS, "staff": staff, "records": RECORDS, "player": player, "op": op, "args": args,
           "policy": ALL_ON, "owner_may": owner_may, "owner_list": [FEATURE]}
    answer = may(inp)
    CASES.append({"id": f"may-feature-{actor}-{slug(op)}-{owner_may}",
                  "description": f"{who[0].upper() + who[1:]}, {op} with OwnerMay {owner_may}: {answer} (feature ops "
                                 "need zonelink_features zone-wide; an active owner under listed hears owner_route_removed).",
                  "section": "who-may-change-features", "op": "may", "input": inp, "expect": {"ok": {"answer": answer}}})

# The staff ops other than revive, and the ops that need only a binding.
for actor in ["zone-smod", "zone-sysop", "arenastaff", "arena-smod", "owner"]:
    player, staff, who = ACTORS[actor]
    for op, args in [("approve_arena", {"name": "rockpit"}), ("create_arena", {"name": "newyard", "to": "kite flyer"}),
                     ("list_arena_limits", {}), ("my_rights", {}), ("request_arena", {"name": "newyard"})]:
        inp = {"group_defs": GROUP_DEFS, "staff": staff, "records": RECORDS, "player": player, "op": op, "args": args,
               "policy": ALL_ON, "owner_may": "listed", "owner_list": [FEATURE]}
        answer = may(inp)
        CASES.append({"id": f"may-zone-{actor}-{slug(op)}",
                      "description": f"{who[0].upper() + who[1:]}, {op}: {answer} (the staff ops need zonelink_arenas "
                                     "zone-wide; request_arena and my_rights need only a binding).",
                      "section": "who-may-use-the-arena-ops", "op": "may", "input": inp,
                      "expect": {"ok": {"answer": answer}}})

# A co-mod steps down; another co-mod may not remove them.
for actor, player, desc in [("comod", "ash vane", "A co-mod removes themselves: allowed."),
                            ("arena-mod", "ash vane", "A staff list mod for the arena removes a co-mod: forbidden, "
                                                      "arena_comods is smod.")]:
    p, staff, _ = ACTORS[actor]
    inp = {"group_defs": GROUP_DEFS, "staff": staff, "records": RECORDS, "player": p, "op": "remove_arena_comod",
           "args": {"name": "skyhall", "player": player}, "policy": ALL_ON, "owner_may": "none", "owner_list": []}
    CASES.append({"id": f"may-step-down-{actor}", "description": desc, "section": "who-may-use-the-co-moderator-ops",
                  "op": "may", "input": inp, "expect": {"ok": {"answer": may(inp)}}})

# Every group's capabilities hold in an arena, whichever group is reported: a tie, and an arena group that
# ranks lower than the zone-wide one. Another arena gets none of them.
# 0.28.1: numbered copies and public arenas take the staff list's entry for their base name.
COPY_STAFF = {"global": None, "arenas": {"duel": "smod", "duel2": "sysop", "(public)": "mod"}}
rights_case("rights-staff-base-names", "my_rights names a staff list entry by the base name it covers: duel and "
            "(public) are listed; the entry duel2, under a copy's own name, never counts and is not listed.",
            COPY_STAFF, "copy keeper", section="scopes")
ACTORS["copy-keeper"] = ("copy keeper", COPY_STAFF, "a staff list smod for duel and mod for the public arenas")
ACTORS["copy-only"] = ("copy only", {"global": None, "arenas": {"duel2": "smod", "1": "mod"}},
                       "a player whose staff list entries are under a copy's own name and a public arena's number")
for actor, op, args, arena, why in [
        ("copy-keeper", "get_settings", {}, "duel2", "the entry duel covers its copy duel2"),
        ("copy-keeper", "set_arena_map", {"url": "https://subspacefoundation.com/m.lvl", "sha256": "0" * 64,
                                          "size": 4}, "duel2", "the duel entry's smod reaches duel2, not the "
                                                               "ignored duel2 entry's sysop"),
        ("copy-keeper", "get_settings", {}, "1", "public arena 1 takes the (public) entry"),
        ("copy-keeper", "set_arena_map", {"url": "https://subspacefoundation.com/m.lvl", "sha256": "0" * 64,
                                          "size": 4}, "1", "the (public) entry is mod, below arena_upload"),
        ("copy-only", "get_settings", {}, "duel2", "an entry under the copy's own name never counts"),
        ("copy-only", "get_settings", {}, "1", "an entry under a public arena's number never counts")]:
    may_case(f"may-base-{actor}-{slug(op)}-{slug(arena)}", f"{ACTORS[actor][2][0].upper() + ACTORS[actor][2][1:]}, "
             f"{op} on {arena}: {{answer}}, since {why}.", actor, op, args, arena, section="scopes")

ACTORS["tie-mod"] = ("whistle", {"global": "referee", "arenas": {"skyhall": "mod"}},
                     "a zone-wide referee (level mod, no link capability) whom the staff list makes a mod in skyhall")
ACTORS["tie-reader"] = ("kite flyer", {"global": None, "arenas": {"skyhall": "reader"}},
                        "a plain player in the unranked group reader (zonelink_arena) for skyhall")
ACTORS["referee-reader"] = ("whistle", {"global": "referee", "arenas": {"skyhall": "reader"}},
                            "a zone-wide referee (level mod, no link capability) whom the staff list puts in "
                            "reader, ranked lower, for skyhall")
ACTORS["smod-reader"] = ("zone smod", {"global": "smod", "arenas": {"skyhall": "reader"}},
                         "a zone-wide smod whom the staff list puts in reader, ranked lower, for skyhall")
GREET = {"changes": [{"section": "Misc", "key": "GreetMessage", "value": "Hi"}]}
for actor, op, args, arena in [
        ("tie-mod", "set_arena_settings", GREET, "skyhall"),
        ("tie-mod", "list_bots", {}, "skyhall"),
        ("tie-mod", "set_arena_settings", GREET, "meadow"),
        ("tie-mod", "set_arena_map", {"url": None}, "skyhall"),
        ("tie-reader", "get_settings", {}, "skyhall"),
        ("tie-reader", "get_settings", {}, "meadow"),
        ("tie-reader", "arena_content", {}, "skyhall"),
        ("smod-reader", "set_arena_map", {"url": None}, "skyhall"),
        ("referee-reader", "get_map", {}, "skyhall"),
        ("referee-reader", "get_map", {}, "meadow")]:
    who = ACTORS[actor][2]
    may_case(f"may-groups-{actor}-{slug(op)}-{arena}",
             f"{who[0].upper() + who[1:]}, {op} on {arena}: {{answer}}.", actor, op, args, arena, section="scopes")

# An op that is not of this page.
CASES.append({"id": "may-unknown-op", "description": "An op this page does not define is malformed.",
              "section": "harness-operations", "op": "may",
              "input": {"group_defs": GROUP_DEFS, "staff": {"global": "sysop", "arenas": {}}, "records": [],
                        "player": "zone sysop", "op": "fly_ship", "args": {"name": "skyhall"}},
              "expect": {"error": "malformed"}, "tags": ["negative"]})

# ------------------------------------------------------------------------------------------ answer


def load(name, cid):
    return copy.deepcopy(next(c for c in json.loads((VEC / name).read_text())["cases"] if c["id"] == cid))


def zone_info_base():
    return load("answer.json", "zone-info")


def my_rights_case(cid, description, binding, staff, *, scopes=("read",), expect_error=None):
    c = zone_info_base()
    inp = c["input"]
    inp["scopes"] = list(scopes)
    inp.pop("groups", None)
    inp["group_defs"] = GROUP_DEFS
    inp["staff"] = staff
    inp["records"] = RECORDS
    inp["bindings"] = {"b_nova": "Nova Pilot", "b_sys": "Zone Sysop", "b_none": "Kite Flyer"}
    inp["request"] = {"type": "req", "id": cid[-2:], "binding": binding, "op": "my_rights", "args": {}}
    res = {"type": "res", "id": inp["request"]["id"]}
    if expect_error:
        res["error"] = {"code": expect_error, "message": ""}
    else:
        player = inp["bindings"][binding].lower()
        res["ok"] = rights({"group_defs": GROUP_DEFS, "staff": staff, "records": RECORDS, "player": player})
    CASES.append({"id": cid, "description": description, "section": "my_rights", "op": "answer", "input": inp,
                  "expect": {"ok": res}})


my_rights_case("ans-my-rights-owner", "my_rights for an owner who is also a staff list mod in another arena.",
               "b_nova", {"global": None, "arenas": {"meadow": "mod"}})
my_rights_case("ans-my-rights-sysop", "my_rights for a zone-wide sysop: no arena entries.", "b_sys",
               {"global": "sysop", "arenas": {}})
my_rights_case("ans-my-rights-plain", "my_rights needs only a binding: a plain player gets default and no arenas.",
               "b_none", {"global": None, "arenas": {}})
my_rights_case("ans-my-rights-unbound", "my_rights with a binding the zone does not have is unknown_binding.",
               "b_gone", {"global": None, "arenas": {}}, expect_error="unknown_binding")
my_rights_case("ans-my-rights-scope", "my_rights is in scope read: a zone that allows only arenas refuses it.",
               "b_nova", {"global": None, "arenas": {}}, scopes=("arenas",), expect_error="scope_denied")
CASES[-2]["tags"] = ["negative"]
CASES[-1]["tags"] = ["negative"]


def replay(src_file, src_id, cid, description, global_caps, arena_caps=None, section="who-may-use-each-op"):
    """An existing staff case, with the binding's player's capabilities replaced: it must answer the same."""
    c = load(src_file, src_id)
    inp = c["input"]
    player = inp["bindings"][inp["request"]["binding"]].lower()
    old = inp["groups"][player]
    assert old["global"] == ["zonelink_arenas"], (src_id, old)
    inp["groups"][player] = {"global": global_caps, "arenas": arena_caps or {}}
    c["id"], c["description"], c["section"] = cid, description, section
    c.pop("tags", None)
    with_npc_pack(c["expect"])
    CASES.append(c)


CONTENT_KEYS = {"arena", "settings", "map", "pending_map", "files", "pack", "features"}


def with_npc_pack(x):
    """Give each arena_content answer npc_pack null after pack, where the case replayed was written before 0.19.0
    and had none: this file is later, where arena_content always has npc_pack."""
    if isinstance(x, dict):
        for v in x.values():
            with_npc_pack(v)
        if CONTENT_KEYS <= set(x) and "npc_pack" not in x:
            items = list(x.items())
            x.clear()
            for k, v in items:
                x[k] = v
                if k == "pack":
                    x["npc_pack"] = None
    elif isinstance(x, list):
        for v in x:
            with_npc_pack(v)


replay("zone-arenas.json", "za-staff-map-public", "ans-zone-smod-map-zone-arena",
       "A zone-wide smod (arena_upload, no zonelink_arenas) sets zone arena 0's map, as staff did.", SMOD_CAPS)
replay("zone-arenas.json", "za-staff-map-public", "ans-arena-smod-map-zone-arena",
       "A staff list smod for arena 0 sets its map: arena-scoped arena_upload.", [], {"0": SMOD_CAPS})
replay("zone-arenas.json", "za-staff-settings-public", "ans-zone-mod-settings-zone-arena",
       "A zone-wide mod (arena_settings) sets an owner setting in zone arena 0.", MOD_CAPS)
replay("owner-scripts.json", "osc-set-staff", "ans-zone-smod-set-script",
       "A zone-wide smod (arena_scripts) sets an owned arena's script.", SMOD_CAPS)
replay("comods.json", "add-by-staff", "ans-arena-smod-add-comod",
       "A staff list smod for the arena names a co-mod (arena_comods in the arena).", [], {"skyhall": SMOD_CAPS})
replay("arena-controls.json", "privacy-by-staff", "ans-arena-smod-privacy",
       "A staff list smod for the arena sets its privacy (arena_privacy in the arena).", [], {"meadow": SMOD_CAPS})
replay("bots.json", "sb-staff-unowned", "ans-zone-mod-set-bots-off",
       "A zone-wide mod adds a bot whatever OwnerWrites says: the zone-wide group has arena_bots.", MOD_CAPS)
replay("owner-features.json", "remove-staff-arenas", "ans-zone-smod-remove-feature",
       "A zone-wide smod (arena_features) takes a feature out of an owned arena.", SMOD_CAPS)


def render():
    doc = {
        "$schema": "../../schema/vectors.schema.json",
        "spec": "zone-link",
        "spec_version": "0.28.1",
        "description": "Staff levels and scopes (0.28.0): rights and my_rights, step 7 of Authorizing a request "
                       "for every op by capability, and staff cases replayed with arena capabilities.",
        "cases": CASES,
    }
    ids = [c["id"] for c in CASES]
    assert len(ids) == len(set(ids)), [i for i in ids if ids.count(i) > 1]
    return json.dumps(doc, indent=2, ensure_ascii=False) + "\n"


def main():
    text = render()
    if "--check" in sys.argv:
        if not OUT.exists() or OUT.read_text() != text:
            sys.exit(f"{OUT} is out of date: run tools/gen_zone_link_staff_levels.py")
        return
    OUT.write_text(text)
    print(f"wrote {len(CASES)} cases to {OUT.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
