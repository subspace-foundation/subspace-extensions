"""Vectors for lua-server-api 0.13.0: player.level, player.has and command.add's level (since 0.12.0).

The answers follow the page's Staff levels section, which applies zone link's rule (0.28.0) to the module's
arena: the level is that of the highest-ranked of a player's groups there; a capability holds when any of those
groups has it or an active record's grant gives it; the zone-wide-only capabilities count only from the
zone-wide group. tools/tests/test_lua_server_api_levels.py checks the answers against a table written by hand.
Every name is invented.

    python3 tools/gen_lua_server_api_levels.py [--check]
"""

import json
import sys
from pathlib import Path

OUT = Path(__file__).resolve().parents[1] / "conformance" / "vectors" / "lua-server-api" / "staff-levels.json"
SPEC_VERSION = "0.13.0"

LEVELS = ["default", "mod", "smod", "sysop"]
FIXED_RANK = {"mod": "mod", "smod": "smod", "sysop": "sysop", "arenaowner": "smod", "arenacomod": "mod"}
ZONE_ONLY = {"zonelink_zone", "zonelink_link", "zonelink_features", "zonelink_arenas"}
MOD_CAPS = ["arena_settings", "arena_bots", "arena_controls"]
SMOD_CAPS = MOD_CAPS + ["arena_upload", "arena_features", "arena_privacy", "arena_comods", "arena_scripts"]
RECORD_GROUP = {"owner": "arenaowner", "comod": "arenacomod"}
RECORD_GRANT = {"owner": SMOD_CAPS, "comod": MOD_CAPS}

GROUPS = {
    "mod": {"caps": MOD_CAPS + ["cmd_warn"]},
    "smod": {"caps": SMOD_CAPS + ["cmd_warn"]},
    "sysop": {"caps": SMOD_CAPS + ["cmd_warn", "zonelink_arenas", "zonelink_features", "zonelink_zone",
                                   "zonelink_link"]},
    "arenaowner": {"caps": list(SMOD_CAPS)},
    "arenacomod": {"caps": list(MOD_CAPS)},
    "referee": {"level": "mod", "caps": ["arena_controls", "referee_call"]},
    "trickster": {"caps": ["zonelink_arenas", "zonelink_zone"]},
}


def p(pid, name, **kw):
    d = {"pid": pid, "name": name, "ship": pid % 8, "freq": pid % 2}
    d.update(kw)
    return d


PLAYERS = [
    p(1, "Pilot One"),
    p(2, "Pilot Two", group="mod"),
    p(3, "Pilot Three", group="smod"),
    p(4, "Pilot Four", group="sysop"),
    p(5, "Arena Smod", arena_group="smod"),
    p(6, "Arena Owner", record="owner"),
    p(7, "Arena Comod", record="comod"),
    p(8, "Zone Smod Arena Mod", group="smod", arena_group="mod"),
    p(9, "Zone Mod Arena Sysop", group="mod", arena_group="sysop"),
    p(10, "Sysop Owner", group="sysop", record="owner"),
    p(11, "Mod Owner", group="mod", record="owner"),
    p(12, "Referee", arena_group="referee"),
    p(13, "Trickster", arena_group="trickster"),
    p(14, "Visitor", group="visitor"),
    p(15, "Practice Bot", bot=True),
]
BY_PID = {pl["pid"]: pl for pl in PLAYERS}


def rank(group, groups):
    if group in FIXED_RANK:
        return FIXED_RANK[group]
    return groups.get(group, {}).get("level", "default")


def caps(group, groups):
    return set(groups.get(group, {}).get("caps", []))


def arena_groups(pl):
    """The groups that count in the module's arena, zone-wide first."""
    out = [pl.get("group", "default")]
    if "arena_group" in pl:
        out.append(pl["arena_group"])
    if "record" in pl:
        out.append(RECORD_GROUP[pl["record"]])
    return out


def level(pid, groups=GROUPS, players=BY_PID):
    pl = players.get(pid)
    if pl is None:
        return None
    return max((rank(g, groups) for g in arena_groups(pl)), key=LEVELS.index)


def has(pid, cap, groups=GROUPS, players=BY_PID):
    pl = players.get(pid)
    if pl is None:
        return None
    gs = arena_groups(pl)
    if cap in caps(gs[0], groups):
        return True
    if cap in ZONE_ONLY:
        return False
    if any(cap in caps(g, groups) for g in gs[1:]):
        return True
    return cap in RECORD_GRANT.get(pl.get("record"), [])


def command_level(pid, owner_script=False):
    """The level a command's level is checked against: an owner script counts only the arena's record."""
    pl = BY_PID.get(pid)
    if pl is None:
        return "default"
    if owner_script:
        return FIXED_RANK[RECORD_GROUP[pl["record"]]] if "record" in pl else "default"
    return level(pid)


def host(groups=GROUPS, players=PLAYERS, owner_script=False):
    h = {"players": players, "store": {}, "groups": groups}
    if owner_script:
        h["owner_script"] = True
    return h


def ok(load_values, load_effects=None, steps=None):
    return {"ok": {"load": {"values": load_values, "effects": load_effects or []}, "steps": steps or []}}


def st(values=None, effects=None):
    return {"values": values or [], "effects": effects or []}


RUNTIME = {"error": "runtime"}
CASES = []


def case(cid, description, section, inp, expect, tags=None):
    c = {"id": cid, "description": description, "section": section, "op": "run",
         "input": dict({"profile": "server"}, **inp), "expect": expect}
    if tags:
        c["tags"] = tags
    CASES.append(c)


def lua_list(items):
    return ", ".join(items)


def level_case(cid, description, pids, tags=None):
    src = "return " + lua_list(f"player.level({pid})" for pid in pids)
    case(cid, description, "staff-levels", {"host": host(), "source": src}, ok([level(pid) for pid in pids]), tags)


def has_case(cid, description, pairs, groups=GROUPS, tags=None):
    src = "return " + lua_list(f"player.has({pid}, '{cap}')" for pid, cap in pairs)
    case(cid, description, "staff-levels", {"host": host(groups), "source": src},
         ok([has(pid, cap, groups) for pid, cap in pairs]), tags)


def who(pid):
    pl = BY_PID[pid]
    return {k: pl[k] for k in ("pid", "name", "ship", "freq")}


def command_step(pid, name, args=""):
    if pid in BY_PID:
        frm = who(pid)
    else:
        frm = {"pid": pid, "name": "Passer By", "ship": 0, "freq": 0}
    return {"game": "command", "data": {"from": frm, "name": name, "args": args}}


def command_case(cid, description, add_level, pids, owner_script=False):
    """A command added with add_level (None: left out), used by each pid in turn."""
    arg = "" if add_level is None else f", '{add_level}'"
    src = ("command.add('call', 'Calls the match', function(p, args) server.message(p.pid, 'called by ' .. p.name) "
           f"end{arg})")
    lowest = add_level or "default"
    steps, outcomes = [], []
    for pid in pids:
        steps.append(command_step(pid, "call"))
        lv = command_level(pid, owner_script)
        if LEVELS.index(lv) >= LEVELS.index(lowest):
            outcomes.append(st([], [{"message": {"to": pid, "text": "called by " + BY_PID[pid]["name"]}}]))
        else:
            outcomes.append(st([], [{"command_denied": {"to": pid, "name": "call"}}]))
    case(cid, description, "staff-levels" if owner_script else "commands",
         {"host": host(owner_script=owner_script), "source": src, "steps": steps},
         ok([], [{"command_add": "call"}], outcomes), ["security"] if owner_script else None)


def build():
    S = "staff-levels"
    case("level-calls", "player.level and player.has are functions.", S,
         {"host": host(), "source": "return type(player.level), type(player.has)"}, ok(["function", "function"]))
    level_case("level-each", "A zone-wide group gives its level: default, mod, smod and sysop.", [1, 2, 3, 4])
    level_case("level-arena-group", "The staff list's group for the arena gives its level there, whatever the "
               "zone-wide group.", [5])
    level_case("level-record", "An active record's owner is at smod and a co-mod at mod.", [6, 7])
    level_case("level-higher-wins", "The highest-ranked group wins, whichever scope it comes from: a zone-wide smod "
               "listed as an arena mod is smod, a zone-wide mod listed as an arena sysop is sysop, a sysop who owns "
               "the arena is sysop, a zone-wide mod who owns it is smod.", [8, 9, 10, 11])
    level_case("level-own-groups", "A zone's own group ranks at its level; a group without a level, or not in the "
               "group definitions, ranks default.", [12, 13, 14])
    level_case("level-bot", "A bot without a group is at default.", [15])
    case("level-unknown-pid", "A pid not in the arena answers nil, from both calls.", S,
         {"host": host(), "source": "return player.level(99), player.has(99, 'arena_settings')"},
         ok([None, None]), ["negative"])
    src = ("function a() return player.level('1') end\n"
           "function b() return player.level(1.5) end\n"
           "function c() return player.has('1', 'arena_settings') end\n"
           "function d() return player.level() end\n"
           "function e() return player.level(1) end")
    case("level-bad-pid", "A pid that is not an integer is a runtime error, in either call.", S,
         {"host": host(), "source": src, "steps": [{"call": n} for n in "abcde"]},
         ok([], [], [RUNTIME, RUNTIME, RUNTIME, RUNTIME, st(["default"])]), ["negative"])

    has_case("has-each-level", "A zone-wide group's capabilities: arena_settings from mod up, arena_scripts from "
             "smod up, zonelink_arenas only for sysop.",
             [(pid, cap) for cap in ("arena_settings", "arena_scripts", "zonelink_arenas") for pid in (1, 2, 3, 4)])
    has_case("has-arena-group", "The staff list's group for the arena gives its capabilities there.",
             [(5, "arena_scripts"), (5, "cmd_warn"), (12, "referee_call"), (12, "arena_settings")])
    has_case("has-union", "Any group that counts in the arena gives a capability, whichever ranks higher: a "
             "zone-wide smod listed as an arena mod keeps arena_scripts, and an owner who is a zone-wide mod has "
             "both groups' capabilities.",
             [(8, "arena_scripts"), (8, "cmd_warn"), (11, "cmd_warn"), (11, "arena_upload"), (9, "arena_scripts")])
    no_record_groups = {k: v for k, v in GROUPS.items() if k not in ("arenaowner", "arenacomod")}
    has_case("has-record-grant", "An active record's grant holds whatever the group definitions say: here neither "
             "arenaowner nor arenacomod is defined, and the owner still has the eight arena capabilities, the "
             "co-mod the three mod ones.",
             [(6, "arena_upload"), (6, "arena_scripts"), (6, "arena_settings"), (7, "arena_controls"),
              (7, "arena_scripts"), (7, "arena_upload")], groups=no_record_groups)
    has_case("has-zone-only", "The zone-wide-only capabilities count only from the zone-wide group: an arena group "
             "that has them gives nothing, and an owner's record never gives one.",
             [(13, "zonelink_arenas"), (13, "zonelink_zone"), (4, "zonelink_arenas"), (6, "zonelink_features"),
              (10, "zonelink_features")], tags=["security"])
    has_case("has-unknown-cap", "A capability no group has, one the zone has never heard of included, is false.",
             [(4, "cmd_nosuchthing"), (1, "arena_settings"), (15, "arena_settings")])
    long_ok = "a" * 64
    src = ("function a() return player.has(4, 'Arena_Settings') end\n"
           "function b() return player.has(4, '') end\n"
           f"function c() return player.has(4, '{'a' * 65}') end\n"
           "function d() return player.has(4, 'arena.settings') end\n"
           "function e() return player.has(4, 7) end\n"
           "function f() return player.has(4) end\n"
           f"function g() return player.has(4, '{long_ok}') end")
    case("has-bad-cap", "A capability that is not a string of 1-64 bytes of lower-case letters, digits and _ is a "
         "runtime error; 64 bytes is allowed.", S,
         {"host": host(), "source": src, "steps": [{"call": n} for n in "abcdefg"]},
         ok([], [], [RUNTIME] * 6 + [st([False])]), ["negative"])

    command_case("command-without-level", "Without a level, every player may use the command.", None, [1, 15])
    command_case("command-level-default", "Level default is every player, as without one.", "default", [1])
    command_case("command-level-mod", "Level mod: a player below it is answered as for a command they may not run "
                 "and the function is not called; a zone-wide mod, an arena's co-mod and a zone's own mod-level "
                 "group may use it; a player not in the arena is at default.", "mod", [1, 2, 7, 12, 99])
    command_case("command-level-smod", "Level smod: a co-mod may not; the owner, the staff list's arena smod and a "
                 "zone-wide sysop may.", "smod", [7, 6, 5, 4])
    command_case("command-level-sysop", "Level sysop: a zone-wide smod may not, a staff list's arena sysop may.",
                 "sysop", [3, 9])
    src = ("local f = function() end\n"
           "function a() command.add('one', 'h', f, 'admin') end\n"
           "function b() command.add('two', 'h', f, 'MOD') end\n"
           "function c() command.add('three', 'h', f, 2) end\n"
           "function d() command.add('four', 'h', f, nil) end")
    case("command-level-bad", "A level that is not one of the four is a runtime error; nil is no level.",
         "commands", {"host": host(), "source": src, "steps": [{"call": n} for n in "abcd"]},
         ok([], [], [RUNTIME, RUNTIME, RUNTIME, st([], [{"command_add": "four"}])]), ["negative"])
    src = ("command.add('call', 'Calls the match', function(p) server.message(p.pid, 'called') end, 'sysop')\n"
           "function lower() command.add('call', 'Calls the match', function(p) server.message(p.pid, 'called') "
           "end, 'mod') end")
    case("command-level-replaced", "Adding the name again replaces its level.", "commands",
         {"host": host(), "source": src,
          "steps": [command_step(2, "call"), {"call": "lower"}, command_step(2, "call"), command_step(1, "call")]},
         ok([], [{"command_add": "call"}],
            [st([], [{"command_denied": {"to": 2, "name": "call"}}]), st([], [{"command_add": "call"}]),
             st([], [{"message": {"to": 2, "text": "called"}}]),
             st([], [{"command_denied": {"to": 1, "name": "call"}}])]))

    src = ("command.add('call', 'Calls the match', function(p) server.message(p.pid, 'called') end, 'mod')\n"
           "function clear() command.add('call', 'Calls the match', function(p) server.message(p.pid, 'called') "
           "end) end")
    case("command-level-cleared", "Adding the name again without a level puts it back to every player.",
         "commands",
         {"host": host(), "source": src,
          "steps": [command_step(1, "call"), {"call": "clear"}, command_step(1, "call")]},
         ok([], [{"command_add": "call"}],
            [st([], [{"command_denied": {"to": 1, "name": "call"}}]), st([], [{"command_add": "call"}]),
             st([], [{"message": {"to": 1, "text": "called"}}])]))

    case("owner-script-no-calls", "An owner script has neither player.level nor player.has.", S,
         {"host": host(owner_script=True), "source": "return type(player.level), type(player.has)"},
         ok(["nil", "nil"]), ["security"])
    command_case("owner-script-command-mod", "An owner script's mod command counts only the arena's record: the "
                 "co-mod and the owner (a zone-wide sysop among them) may use it; a zone-wide sysop with no "
                 "place in the record, the staff list's arena smod and a zone-wide mod are refused.", "mod",
                 [7, 6, 10, 4, 5, 2, 1], owner_script=True)
    command_case("owner-script-command-smod", "An owner script's smod command: the owner may, a zone-wide mod who "
                 "owns the arena included; the co-mod and a zone-wide smod may not.", "smod", [6, 11, 7, 3],
                 owner_script=True)
    staff = {"duel": {"1": "smod", "2": "mod"}, "duel2": {"3": "sysop"}, "(public)": {"14": "mod"}}
    copy_players = [p(1, "Pilot One"), p(2, "Pilot Two"), p(3, "Pilot Three"), p(14, "Visitor")]
    src = "return player.level(1), player.level(2), player.level(3), player.level(14)"
    case("staff-numbered-copy", "In a numbered copy, the staff list's entry for the base name counts, and one "
         "under the copy's own name does not.", S,
         {"host": dict(host(players=copy_players), arena="duel2", staff=staff), "source": src},
         ok(["smod", "mod", "default", "default"]))
    case("staff-base-arena", "In the base arena itself, its entry counts as well.", S,
         {"host": dict(host(players=copy_players), arena="duel", staff=staff), "source": src},
         ok(["smod", "mod", "default", "default"]))
    case("staff-public-arena", "A public arena, named by digits only, takes the entry for the public arenas.", S,
         {"host": dict(host(players=copy_players), arena="1", staff=staff),
          "source": src + ", player.has(14, 'arena_settings')"},
         ok(["default", "default", "default", "mod", True]))
    rec_players = [p(6, "Arena Owner", record="owner"), p(7, "Arena Comod", record="comod")]
    src = "return player.level(6), player.level(7), player.has(6, 'arena_scripts'), player.has(7, 'arena_controls')"
    case("record-numbered-copy", "A record covers its arena's numbered copies: in duel2, the record of duel gives "
         "its owner smod and its co-mod mod, with their grants.", S,
         {"host": dict(host(players=rec_players), arena="duel2", record_arena="duel"), "source": src},
         ok(["smod", "mod", True, True]))
    case("record-other-arena", "A record of another arena gives nothing: in duel2, the record of meadow counts "
         "for no one.", S,
         {"host": dict(host(players=rec_players), arena="duel2", record_arena="meadow"), "source": src},
         ok(["default", "default", False, False]), ["negative"])
    bare = dict(GROUPS, arenaowner={"caps": []}, arenacomod={"caps": []})
    src = ("return player.has(6, 'arena_scripts'), player.has(7, 'arena_controls'), player.has(7, 'arena_scripts'), "
           "player.has(6, 'zonelink_arenas')")
    case("record-grant-copy", "In a numbered copy the record's grant holds as well as its group: here arenaowner "
         "and arenacomod have no capabilities, and in duel2 the owner of duel's record still has arena_scripts and "
         "its co-mod arena_controls (but not arena_scripts); a grant is never a zone-wide-only capability.", S,
         {"host": dict(host(groups=bare, players=rec_players), arena="duel2", record_arena="duel"), "source": src},
         ok([True, True, False, False]))
    src = ("command.add('call', 'Calls the match', function(p) server.message(p.pid, 'called by ' .. p.name) end, "
           "'smod')")
    case("owner-script-record-copy", "An owner script's smod command in duel2 runs for the owner of duel's record, "
         "not for its co-mod.", S,
         {"host": dict(host(players=rec_players, owner_script=True), arena="duel2", record_arena="duel"),
          "source": src, "steps": [command_step(6, "call"), command_step(7, "call")]},
         ok([], [{"command_add": "call"}],
            [st([], [{"message": {"to": 6, "text": "called by Arena Owner"}}]),
             st([], [{"command_denied": {"to": 7, "name": "call"}}])]), ["security"])
    command_case("owner-script-command-sysop", "An owner script's sysop command runs for no one: a record "
                 "gives at most smod, so even a sysop who owns the arena is refused.", "sysop", [10, 4],
                 owner_script=True)


def render():
    CASES.clear()
    build()
    doc = {"$schema": "../../schema/vectors.schema.json", "spec": "lua-server-api", "spec_version": SPEC_VERSION,
           "description": "Staff levels (0.13.0): player.level, player.has and command.add's level, against the "
                          "test host's groups, staff, record_arena and owner_script, and players' group, "
                          "arena_group and record.",
           "cases": CASES}
    return json.dumps(doc, indent=2, ensure_ascii=False) + "\n"


if __name__ == "__main__":
    text = render()
    if "--check" in sys.argv:
        if not OUT.exists() or OUT.read_text() != text:
            sys.exit(f"{OUT} is out of date: run python3 tools/gen_lua_server_api_levels.py")
        print("ok")
    else:
        OUT.write_text(text)
        print(f"wrote {OUT.name}, {len(CASES)} cases")
