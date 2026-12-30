"""Vectors for lua-server-api 0.10.0 to 0.18.1: the npc, rpg and quest globals.

The expectations are written by hand from the page, as the page's other vectors are; this file only keeps
them in one place and writes conformance/vectors/lua-server-api/npc.json. Every name and number is invented.

    python3 tools/gen_lua_server_api_npc.py [--check]
"""

import json
import sys
from pathlib import Path
import genargs  # noqa: E402

OUT = Path(__file__).resolve().parents[1] / "conformance" / "vectors" / "lua-server-api" / "npc.json"

PLAYERS = [{"pid": 1, "name": "Pilot One", "ship": 0, "freq": 0},
           {"pid": 2, "name": "Pilot Two", "ship": 3, "freq": 1},
           {"pid": 3, "name": "Spec Three", "ship": 8, "freq": 8025}]

RIFT = "example.npc-rift"
DOCK = "example.npc-dock"
PACKS = {
    RIFT: {
        "npcs": {
            "drone": {"name": "Scrap Drone", "params": [], "hp": 300, "initial": "patrol",
                      "states": ["patrol", "chase"], "skills": ["zap"]},
            "warden": {"name": "Warden", "params": ["path"], "hp": 20000, "initial": "idle",
                       "states": ["idle", "run"], "skills": ["burst"]},
        },
        "loot": {"cache": [{"kind": "credits", "amount": 30, "item": None, "chance": 50},
                           {"kind": "item", "amount": 2, "item": "gem", "chance": 25}]},
        "quests": {"lantern-run": None, "the-needle": "cooldown"},
        "places": {"rift_home": [4000, 4000]},
    },
    DOCK: {
        "npcs": {"barge": {"name": "Lantern Barge", "params": [], "hp": 5000, "initial": "moored",
                           "states": ["moored"], "skills": []}},
        "loot": {}, "quests": {}, "places": {},
    },
}
# since 0.17.0: the spawner cases' packs, with an area place
AREA_PACKS = {k: dict(v, places=dict(v["places"], rift_field={"area": [4200, 4200]})) if k == RIFT else v
              for k, v in PACKS.items()}


def manifest(npc=True, npcs=None, access=None, mid="riftpack"):
    text = f'id = "{mid}"\nname = "Rift pack"\nversion = "1.0.0"\napi = "0.10.0"\n'
    if npc is not None:
        text += f"npc = {'true' if npc else 'false'}\n"
    if npcs is not None:
        text += "npcs = " + json.dumps(npcs) + "\n"
    if access is not None:
        text += "npc_access = " + json.dumps(access) + "\n"
    return text


def host(man=None, npc=True, **kw):
    h = {"players": PLAYERS, "store": {}}
    if man is not False:
        h["manifest"] = man if man is not None else manifest()
    if npc:
        n = {"packs": PACKS, "own": RIFT}
        n.update(kw)
        h["npc"] = n
    return h


# since 0.17.1: the drone also has a background skill, and the keeper an encounter
CALL_PACKS = {k: dict(v, npcs=dict(
    v["npcs"],
    drone=dict(v["npcs"]["drone"], skills=["zap", "pulse"], background=["pulse"]),
    keeper={"name": "Gate Keeper", "params": [], "hp": 8000, "initial": "watch", "states": ["watch"],
            "skills": [], "encounter": True})) if k == RIFT else v
    for k, v in PACKS.items()}


def chost(**kw):
    """A host whose NPCs say which skills are background ones and which NPCs have an encounter."""
    return host(packs=CALL_PACKS, **kw)


def ahost(**kw):
    """A host whose own pack also has an area place, for the spawner cases."""
    return host(packs=AREA_PACKS, **kw)


def spawn_fx(handle, nid, x, y, params=None, group=None, pid=None, pack=RIFT, late=False):
    return {"npc_spawn": {"handle": handle, "id": f"{pack}/{nid}",
                          "pid": None if late else pid if pid is not None else 99 + handle,
                          "x": x, "y": y, "params": params or {}, "group": group}}


def ok(load_values, load_effects=None, steps=None):
    return {"ok": {"load": {"values": load_values, "effects": load_effects or []}, "steps": steps or []}}


def st(values=None, effects=None):
    return {"values": values or [], "effects": effects or []}


CASES = []


def case(cid, description, section, inp, expect, tags=None):
    c = {"id": cid, "description": description, "section": section, "op": "run",
         "input": dict({"profile": "server"}, **inp), "expect": expect}
    if tags:
        c["tags"] = tags
    CASES.append(c)


def build():
    A = "npc-access"
    case("npc-tables", "With npc = true and the NPC engine, npc, rpg and quest are tables.", A,
         {"host": host(), "source": "return type(npc), type(rpg), type(quest)"},
         ok(["table", "table", "table"]))
    case("npc-nil-without-engine", "A zone without the NPC engine gives no npc, rpg or quest.", A,
         {"host": host(npc=False), "source": "return npc, rpg, quest"}, ok([None, None, None]))
    case("npc-nil-not-admitted", "A module [Lua] NpcModules does not admit gets none of them.", A,
         {"host": host(admitted=False), "source": "return npc, rpg, quest"}, ok([None, None, None]))
    case("npc-nil-without-key", "A manifest with neither npc = true nor npcs gets none of them.", A,
         {"host": host(manifest(npc=None)), "source": "return npc, rpg, quest"}, ok([None, None, None]))
    case("npc-nil-without-manifest", "A module without a manifest gets none of them.", A,
         {"host": host(False), "source": "return npc"}, ok([None]))
    case("manifest-npc-access-unknown", "An npc_access name this version doesn't define is a bad manifest.",
         "module-manifest", {"host": host(manifest(access=["fly"])), "source": "return 'loaded'"},
         {"ok": {"load": {"error": "disabled"}, "steps": []}}, ["negative"])
    case("manifest-npcs-not-pack-ids", "npcs holds pack ids.", "module-manifest",
         {"host": host(manifest(npcs=["Not A Pack"])), "source": "return 'loaded'"},
         {"ok": {"load": {"error": "disabled"}, "steps": []}}, ["negative"])

    S = "spawning"
    case("spawn-own", "A spawn by bare id is of the own pack: the handle reads its id, pid, life, health, state "
         "and place.", S,
         {"host": host(), "source": "local h = npc.spawn('drone', { at = { 100, 200 } })\n"
                                    "return h:id(), h:pid(), h:alive(), h:hp(), h:hp_max(), h:state(), h:pos()"},
         ok([f"{RIFT}/drone", 100, True, 300, 300, "patrol", 100, 200], [spawn_fx(1, "drone", 100, 200)]))
    case("spawn-at-place", "at may name a place of the pack, and params fill the spawn parameters.", S,
         {"host": host(), "source": "local h = npc.spawn('warden', { at = 'rift_home', "
                                    "params = { path = 'lane_1' } })\nreturn h:pos()"},
         ok([4000, 4000], [spawn_fx(1, "warden", 4000, 4000, {"path": "lane_1"})]))
    case("spawn-missing-param", "Leaving out a spawn parameter is refused.", S,
         {"host": host(), "source": "return npc.spawn('warden', { at = 'rift_home' })"},
         ok([None, "missing_param"]), ["negative"])
    case("spawn-unknown", "An NPC the pack doesn't have, or an unknown place, is unknown.", S,
         {"host": host(), "source": "local a, b = npc.spawn('kraken', { at = { 1, 1 } })\n"
                                    "local c, d = npc.spawn('drone', { at = 'nowhere' })\nreturn a, b, c, d"},
         ok([None, "unknown", None, "unknown"]), ["negative"])
    case("spawn-pack-not-listed", "Another pack's NPC, not in npcs, is not allowed.", S,
         {"host": host(), "source": f"return npc.spawn('{DOCK}/barge', {{ at = {{ 1, 1 }} }})"},
         ok([None, "not_allowed"]), ["negative"])
    case("spawn-pack-listed", "A mode module names the packs it uses in npcs and spawns their NPCs by full id.",
         S, {"host": host(manifest(npc=None, npcs=[DOCK], mid="dockmode"), own="dockmode"),
             "source": f"local h = npc.spawn('{DOCK}/barge', {{ at = {{ 50, 60 }} }})\nreturn h:id()"},
         ok([f"{DOCK}/barge"], [spawn_fx(1, "barge", 50, 60, pack=DOCK)]))
    case("spawn-needs-access", "npc_access without spawn: spawning is not allowed.", S,
         {"host": host(manifest(access=["rewards"])), "source": "return npc.spawn('drone', { at = { 1, 1 } })"},
         ok([None, "not_allowed"]), ["negative"])
    case("spawn-bad-arg", "A spawn without at is a runtime error.", S,
         {"host": host(), "source": "return npc.spawn('drone', {})"},
         {"ok": {"load": {"error": "runtime"}, "steps": []}}, ["negative"])
    case("spawn-full-and-queue", "At the limit a spawn is full; with queue it is pending until the engine spawns "
         "it, which fires spawned.", S,
         {"host": host(limit=1),
          "source": "npc.on('drone', 'spawned', function(h) print('spawned ' .. h:pid()) end)\n"
                    "first = npc.spawn('drone', { at = { 10, 10 } })\n"
                    "local a, b = npc.spawn('drone', { at = { 20, 20 } })\n"
                    "queued = npc.spawn('drone', { at = { 30, 30 }, queue = true })\n"
                    "return a, b, queued:pending(), queued:alive()",
          "steps": [{"game": "npc", "data": {"event": "death", "handle": 1, "contributors": []}},
                    {"game": "npc", "data": {"event": "spawned", "handle": 2}}]},
         ok([None, "full", True, False],
            [spawn_fx(1, "drone", 10, 10), {"npc_pending": {"handle": 2, "id": f"{RIFT}/drone"}}],
            [st(), st([], [spawn_fx(2, "drone", 30, 30), {"print": "spawned 101"}])]))
    case("spawn-group", "A group spawns all of its NPCs, numbered as one group.", S,
         {"host": host(), "source": "local hs, g = npc.spawn_group('drone', { at = { 5, 5 }, count = 3 })\n"
                                    "return #hs, g, hs[3]:group()"},
         ok([3, 1, 1], [spawn_fx(i, "drone", 5, 5, group=1) for i in (1, 2, 3)]))
    case("spawn-group-never-in-part", "A group that doesn't fit spawns none.", S,
         {"host": host(limit=2), "source": "return npc.spawn_group('drone', { at = { 5, 5 }, count = 3 })"},
         ok([None, "full"]), ["negative"])
    case("group-cleared", "on_group_cleared runs when the group's last NPC dies or despawns.", S,
         {"host": host(), "source": "npc.on_group_cleared(function(g) print('cleared ' .. g) end)\n"
                                    "npc.spawn_group('drone', { at = { 5, 5 }, count = 2 })",
          "steps": [{"game": "npc", "data": {"event": "death", "handle": 1, "contributors": []}},
                    {"game": "npc", "data": {"event": "despawn", "handle": 2}}]},
         ok([], [spawn_fx(i, "drone", 5, 5, group=1) for i in (1, 2)], [st(), st([], [{"print": "cleared 1"}])]))
    case("spawner", "A spawner is recorded with its settings, and stop ends it.", S,
         {"host": ahost(), "source": "local s = npc.spawner('drone', { region = 'rift_field', max_alive = 4, "
                                    "respawn_s = 30 })\nreturn s:stop()"},
         ok([True], [{"spawner": {"number": 1, "id": f"{RIFT}/drone", "region": "rift_field", "max_alive": 4,
                                  "respawn_s": 30, "group_size": 1, "params": {}}}, {"spawner_stop": 1}]))
    case("spawner-range", "A spawner takes the ranges of a pack's spawners: max_alive up to 64, respawn_s from "
         "0; past them is a runtime error.", S,
         {"host": ahost(), "source": "npc.spawner('drone', { region = 'rift_field', max_alive = 64, respawn_s = 0 })\n"
                                    "function past() return npc.spawner('drone', { region = 'rift_field', "
                                    "max_alive = 65, respawn_s = 0 }) end",
          "steps": [{"call": "past"}]},
         ok([], [{"spawner": {"number": 1, "id": f"{RIFT}/drone", "region": "rift_field", "max_alive": 64,
                              "respawn_s": 0, "group_size": 1, "params": {}}}], [{"error": "runtime"}]), ["negative"])
    case("spawner-group-size", "Since 0.17.0: a spawner takes group_size, 1 to 16, recorded as given; 17 is a "
         "runtime error.", S,
         {"host": ahost(), "source": "npc.spawner('warden', { region = 'rift_field', max_alive = 6, respawn_s = 5, "
                                    "group_size = 3, params = { path = 'lane' } })\n"
                                    "function past() return npc.spawner('drone', { region = 'rift_field', "
                                    "max_alive = 6, respawn_s = 5, group_size = 17 }) end",
          "steps": [{"call": "past"}]},
         ok([], [{"spawner": {"number": 1, "id": f"{RIFT}/warden", "region": "rift_field", "max_alive": 6,
                              "respawn_s": 5, "group_size": 3, "params": {"path": "lane"}}}],
            [{"error": "runtime"}]), ["negative"])
    case("spawner-region-not-area", "Since 0.17.0: a spawner whose region is a point, not an area, is unknown, "
         "and starts nothing.", S,
         {"host": ahost(), "source": "return npc.spawner('drone', { region = 'rift_home', max_alive = 2, "
                                    "respawn_s = 5 })"},
         ok([None, "unknown"]), ["negative"])
    case("spawner-missing-param", "Since 0.17.0: a spawner that leaves out one of the NPC's spawn parameters is "
         "missing_param, and starts nothing.", S,
         {"host": ahost(), "source": "return npc.spawner('warden', { region = 'rift_field', max_alive = 2, "
                                    "respawn_s = 5 })"},
         ok([None, "missing_param"]), ["negative"])
    case("spawner-limit", "Since 0.17.0: past the arena's module spawners (lowered here to 1) a spawner is limit "
         "and starts nothing; once one stops, another starts.", S,
         {"host": ahost(spawner_limit=1),
          "source": "local s = npc.spawner('drone', { region = 'rift_field', max_alive = 1, respawn_s = 5 })\n"
                    "local a, b = npc.spawner('drone', { region = 'rift_field', max_alive = 1, respawn_s = 5 })\n"
                    "s:stop()\n"
                    "local t = npc.spawner('drone', { region = 'rift_field', max_alive = 1, respawn_s = 5 })\n"
                    "return a, b, t ~= nil"},
         ok([None, "limit", True],
            [{"spawner": {"number": 1, "id": f"{RIFT}/drone", "region": "rift_field", "max_alive": 1,
                          "respawn_s": 5, "group_size": 1, "params": {}}}, {"spawner_stop": 1},
             {"spawner": {"number": 2, "id": f"{RIFT}/drone", "region": "rift_field", "max_alive": 1,
                          "respawn_s": 5, "group_size": 1, "params": {}}}]), ["negative"])
    case("find", "find returns the module's NPCs that match, in spawn order.", S,
         {"host": host(), "source": "npc.spawn('drone', { at = { 1, 1 } })\nnpc.spawn('drone', { at = { 2, 2 } })\n"
                                    "npc.spawn('warden', { at = { 3, 3 }, params = { path = 'p' } })\n"
                                    "function count() local n = 0 for _, h in ipairs(npc.find({ id = 'drone', "
                                    "alive = true })) do n = n + 1 end return n end\n"
                                    "return #npc.find({ id = 'drone' }), #npc.find({}), count()",
          "steps": [{"game": "npc", "data": {"event": "death", "handle": 1, "contributors": []}},
                    {"call": "count"}]},
         ok([2, 3, 2], [spawn_fx(1, "drone", 1, 1), spawn_fx(2, "drone", 2, 2),
                        spawn_fx(3, "warden", 3, 3, {"path": "p"})], [st(), st([1])]))
    case("player-table-npc", "An NPC's player table has bot = true and npc, its id; a pilot's npc is nil.", S,
         {"host": host(), "source": "npc.spawn('drone', { at = { 1, 1 } })\nlocal p = server.player(100)\n"
                                    "return p.bot, p.npc, p.name, server.player(1).npc"},
         ok([True, f"{RIFT}/drone", "Scrap Drone", None], [spawn_fx(1, "drone", 1, 1)]))

    HA = "spawning"
    case("handle-actions", "Handle actions are recorded; an unknown state or skill is unknown.", HA,
         {"host": host(), "source": "local h = npc.spawn('drone', { at = { 1, 1 } })\n"
                                    "return h:set_state('chase'), h:say('Intruder.'), h:move_to(10, 20), "
                                    "h:use_skill('zap', 2), h:set_state('dance')"},
         ok([True, True, True, True, None, "unknown"],
            [spawn_fx(1, "drone", 1, 1),
             {"npc_action": {"handle": 1, "do": "set_state", "state": "chase"}},
             {"npc_action": {"handle": 1, "do": "say", "text": "Intruder."}},
             {"npc_action": {"handle": 1, "do": "move_to", "x": 10, "y": 20}},
             {"npc_action": {"handle": 1, "do": "use_skill", "skill": "zap", "pid": 2}}]))
    # since 0.18.0: h:damage is the engine's damage host call (npc 0.37.0)
    case("handle-damage", "Since 0.18.0: h:damage with a pid credits that player and needs rewards as well as "
         "spawn; with no pid it records pid null.", HA,
         {"host": host(manifest(access=["spawn", "rewards"])),
          "source": "local h = npc.spawn('drone', { at = { 1, 1 } })\nreturn h:damage(50, 1), h:damage(70)"},
         ok([True, True],
            [spawn_fx(1, "drone", 1, 1),
             {"npc_action": {"handle": 1, "do": "damage", "amount": 50, "pid": 1}},
             {"npc_action": {"handle": 1, "do": "damage", "amount": 70, "pid": None}}]))
    case("handle-damage-pid-needs-rewards", "Since 0.18.0: without rewards, h:damage with a pid is not allowed "
         "and records nothing; with no pid it needs only spawn.", HA,
         {"host": host(), "source": "local h = npc.spawn('drone', { at = { 1, 1 } })\n"
                                    "local a, b = h:damage(50, 1)\nreturn a, b, h:damage(70)"},
         ok([None, "not_allowed", True],
            [spawn_fx(1, "drone", 1, 1),
             {"npc_action": {"handle": 1, "do": "damage", "amount": 70, "pid": None}}]), ["negative"])
    case("handle-damage-pid-unknown", "Since 0.18.0: h:damage whose pid is not a living player in the arena, one "
         "not there or a spectator, is unknown, at call time, and records nothing.", HA,
         {"host": host(manifest(access=["spawn", "rewards"])),
          "source": "local h = npc.spawn('drone', { at = { 1, 1 } })\n"
                    "local a, b = h:damage(50, 9)\nreturn a, b, h:damage(50, 3)"},
         ok([None, "unknown", None, "unknown"], [spawn_fx(1, "drone", 1, 1)]), ["negative"])
    case("handle-damage-amount", "Since 0.18.0: h:damage's amount is an integer, 1 or more: 0 or 1.5 is a "
         "runtime error and records nothing, and one over 1,000,000 is recorded as given.", HA,
         {"host": host(), "source": "h = npc.spawn('drone', { at = { 1, 1 } })\n"
                                    "function zero() return h:damage(0) end\n"
                                    "function half() return h:damage(1.5) end\n"
                                    "function huge() return h:damage(5000000) end",
          "steps": [{"call": "zero"}, {"call": "half"}, {"call": "huge"}]},
         ok([], [spawn_fx(1, "drone", 1, 1)],
            [{"error": "runtime"}, {"error": "runtime"},
             st([True], [{"npc_action": {"handle": 1, "do": "damage", "amount": 5000000, "pid": None}}])]),
         ["negative"])
    case("handle-damage-pid-bot", "Since 0.18.0: h:damage whose pid is a bot's, an NPC's included, is bot and "
         "records nothing: a bot is never paid.", HA,
         {"host": host(manifest(access=["spawn", "rewards"])),
          "source": "local h = npc.spawn('drone', { at = { 1, 1 } })\nreturn h:damage(50, h:pid())"},
         ok([None, "bot"], [spawn_fx(1, "drone", 1, 1)]), ["negative"])
    case("handle-damage-pid-bot-spectating", "Since 0.18.1: a bot is checked before unknown, so a spectating "
         "bot's pid is bot, not unknown, and records nothing.", HA,
         {"host": dict(host(manifest(access=["spawn", "rewards"])),
                       players=PLAYERS + [{"pid": 7, "name": "Practice Bot", "ship": 8, "freq": 8025,
                                           "bot": True}]),
          "source": "local h = npc.spawn('drone', { at = { 1, 1 } })\nreturn h:damage(50, 7)"},
         ok([None, "bot"], [spawn_fx(1, "drone", 1, 1)]), ["negative"])
    case("handle-reads-late", "Since 0.16.0: where the zone makes a spawn when the run that asked for it ends, "
         "that run reads id, alive, pending and the asked point, and nil for pid, health, state and phase; once "
         "the spawn is made, the next step reads them all.", HA,
         {"host": host(late_spawn=True),
          "source": "h = npc.spawn('drone', { at = { 100, 200 } })\n"
                    "function after() return h:pid(), h:hp(), h:hp_max(), h:state(), h:phase(), "
                    "server.player(100) ~= nil end\n"
                    "return h:id(), h:alive(), h:pending(), h:pid(), h:hp(), h:hp_max(), h:state(), h:phase(), "
                    "server.player(100) ~= nil, h:pos()",
          "steps": [{"call": "after"}]},
         ok([f"{RIFT}/drone", True, False, None, None, None, None, None, False, 100, 200],
            [spawn_fx(1, "drone", 100, 200, late=True)],
            [st([100, 300, 300, "patrol", 0, True])]))
    case("handle-use-skill-pid-unknown", "Since 0.17.0: a use_skill whose pid is not a living player in the "
         "arena is unknown, at call time, and records nothing.", HA,
         {"host": host(), "source": "local h = npc.spawn('drone', { at = { 1, 1 } })\n"
                                    "return h:use_skill('zap', 9)"},
         ok([None, "unknown"], [spawn_fx(1, "drone", 1, 1)]), ["negative"])
    case("handle-use-skill-background", "Since 0.17.1: a use_skill of a skill that a phase lists in background "
         "is unknown, at call time, and records nothing; the NPC's other skill is used.", HA,
         {"host": chost(), "source": "local h = npc.spawn('drone', { at = { 1, 1 } })\n"
                                     "local a, b = h:use_skill('pulse')\nreturn a, b, h:use_skill('zap')"},
         ok([None, "unknown", True], [spawn_fx(1, "drone", 1, 1),
                                      {"npc_action": {"handle": 1, "do": "use_skill", "skill": "zap", "pid": None}}]),
         ["negative"])
    case("handle-encounter-open-no-encounter", "Since 0.17.1: set_encounter_open on an NPC with no [encounter] is "
         "unknown, at call time, and records nothing; on one with an encounter it acts.", HA,
         {"host": chost(), "source": "local d = npc.spawn('drone', { at = { 1, 1 } })\n"
                                     "local k = npc.spawn('keeper', { at = { 2, 2 } })\n"
                                     "local a, b = d:set_encounter_open(true)\n"
                                     "return a, b, k:set_encounter_open(false)"},
         ok([None, "unknown", True], [spawn_fx(1, "drone", 1, 1), spawn_fx(2, "keeper", 2, 2),
                                      {"npc_action": {"handle": 2, "do": "set_encounter_open", "open": False}}]),
         ["negative"])
    case("handle-actions-late", "Since 0.17.0: where the zone makes a spawn when the run that asked for it ends, "
         "actions in that run answer true as if the NPC had spawned, and are recorded after the spawn, in the "
         "order called.", HA,
         {"host": host(late_spawn=True),
          "source": "local h = npc.spawn('drone', { at = { 100, 200 } })\n"
                    "return h:set_state('chase'), h:move_to(300, 400), h:say('Online.')"},
         ok([True, True, True],
            [spawn_fx(1, "drone", 100, 200, late=True),
             {"npc_action": {"handle": 1, "do": "set_state", "state": "chase"}},
             {"npc_action": {"handle": 1, "do": "move_to", "x": 300, "y": 400}},
             {"npc_action": {"handle": 1, "do": "say", "text": "Online."}}]))
    case("handle-pending", "Since 0.17.0: every action on a pending handle answers pending and records nothing; "
         "once its NPC spawns, actions act.", HA,
         {"host": host(limit=1),
          "source": "npc.spawn('drone', { at = { 10, 10 } })\n"
                    "q = npc.spawn('drone', { at = { 30, 30 }, queue = true })\n"
                    "function later() return q:say('Here.') end\n"
                    "local a, b = q:say('Waiting.')\nlocal c, d = q:set_state('chase')\n"
                    "local e, f = q:despawn()\nreturn a, b, c, d, e, f",
          "steps": [{"game": "npc", "data": {"event": "death", "handle": 1, "contributors": []}},
                    {"game": "npc", "data": {"event": "spawned", "handle": 2}},
                    {"call": "later"}]},
         ok([None, "pending", None, "pending", None, "pending"],
            [spawn_fx(1, "drone", 10, 10), {"npc_pending": {"handle": 2, "id": f"{RIFT}/drone"}}],
            [st(), st([], [spawn_fx(2, "drone", 30, 30)]),
             st([True], [{"npc_action": {"handle": 2, "do": "say", "text": "Here."}}])]), ["negative"])
    case("handle-dead", "After death a handle's actions are dead and its reads nil, but id and alive answer.", HA,
         {"host": host(), "source": "h = npc.spawn('drone', { at = { 1, 1 } })\n"
                                    "function after() local a, b = h:say('x') "
                                    "return a, b, h:alive(), h:hp(), h:id() end",
          "steps": [{"game": "npc", "data": {"event": "death", "handle": 1, "contributors": []}}, {"call": "after"}]},
         ok([], [spawn_fx(1, "drone", 1, 1)], [st(), st([None, "dead", False, None, f"{RIFT}/drone"])]),
         ["negative"])

    H = "hooks"
    case("hook-death", "death gets the contributors, each with a share in millionths.", H,
         {"host": host(), "source": "npc.on('drone', 'death', function(h, c) print(#c .. ' ' .. c[1].pid .. ' ' .. "
                                    "c[1].share) end)\nnpc.spawn('drone', { at = { 1, 1 } })",
          "steps": [{"game": "npc", "data": {"event": "death", "handle": 1,
                                             "contributors": [{"pid": 1, "share": 750000},
                                                              {"pid": 2, "share": 250000}]}}]},
         ok([], [spawn_fx(1, "drone", 1, 1)], [st([], [{"print": "2 1 750000"}])]))
    case("hook-damaged-body", "damaged gets the player, the amount and nil for the body.", H,
         {"host": host(), "source": "npc.on('drone', 'damaged', function(h, pid, amount, part) "
                                    "print(pid .. ' ' .. amount .. ' ' .. tostring(part)) end)\n"
                                    "npc.spawn('drone', { at = { 1, 1 } })",
          "steps": [{"game": "npc", "data": {"event": "damaged", "handle": 1, "pid": 2, "amount": 45, "part": None}}]},
         ok([], [spawn_fx(1, "drone", 1, 1)], [st([], [{"print": "2 45 nil"}])]))
    case("hook-damaged-host", "Since 0.18.0: a host damage that names no player gets nil for the player and "
         "the body.", H,
         {"host": host(), "source": "npc.on('drone', 'damaged', function(h, pid, amount, part) "
                                    "print(tostring(pid) .. ' ' .. amount .. ' ' .. tostring(part)) end)\n"
                                    "npc.spawn('drone', { at = { 1, 1 } })",
          "steps": [{"game": "npc", "data": {"event": "damaged", "handle": 1, "pid": None, "amount": 70,
                                             "part": None}}]},
         ok([], [spawn_fx(1, "drone", 1, 1)], [st([], [{"print": "nil 70 nil"}])]))
    case("hook-talk-redirect", "talk may send another node; returning nothing keeps the node.", H,
         {"host": host(), "source": "npc.on('drone', 'talk', function(h, pid, node) if node == 'root' then "
                                    "return 'offer' end end)\nnpc.spawn('drone', { at = { 1, 1 } })",
          "steps": [{"game": "npc", "data": {"event": "talk", "handle": 1, "pid": 1, "node": "root"}},
                    {"game": "npc", "data": {"event": "talk", "handle": 1, "pid": 1, "node": "thanks"}}]},
         ok([], [spawn_fx(1, "drone", 1, 1)], [st(["offer"]), st(["thanks"])]))

    C = "script-callbacks"
    base = "npc.spawn('drone', { at = { 1, 1 } })\n"
    case("callback-condition", "A condition callback's answer is read as true or false; a missing function is "
         "false.", C,
         {"host": host(), "source": base + "function strong(h) return h:hp() > 100 end",
          "steps": [{"game": "npc_script", "data": {"point": "condition", "fn": "strong", "handle": 1}},
                    {"game": "npc_script", "data": {"point": "condition", "fn": "absent", "handle": 1}}]},
         ok([], [spawn_fx(1, "drone", 1, 1)], [st([True]), st([False])]))
    case("callback-condition-fails", "A condition that fails is false and records a handler error.", C,
         {"host": host(), "source": base + "function broken(h) error('no') end",
          "steps": [{"game": "npc_script", "data": {"point": "condition", "fn": "broken", "handle": 1}}]},
         ok([], [spawn_fx(1, "drone", 1, 1)], [st([False], [{"handler_error": "runtime"}])]), ["negative"])
    case("callback-condition-acts", "A condition may only read: an action in it is a runtime error, so it "
         "answers false and does nothing.", C,
         {"host": host(), "source": base + "function sneaky(h) h:say('x') return true end",
          "steps": [{"game": "npc_script", "data": {"point": "condition", "fn": "sneaky", "handle": 1}}]},
         ok([], [spawn_fx(1, "drone", 1, 1)], [st([False], [{"handler_error": "runtime"}])]), ["negative"])
    case("callback-quest-condition", "A quest condition gets q and the player.", C,
         {"host": host(), "source": "function two(q, pid) return q.quest == 'lantern-run' and pid == 2 end",
          "steps": [{"game": "npc_script", "data": {"point": "quest_condition", "fn": "two", "pid": 2,
                                                    "q": {"quest": "lantern-run", "inst": 0, "stage": "escort",
                                                          "pids": [2]}}}]},
         ok([], [], [st([True])]))
    case("callback-behaviour", "A behaviour's moves, in ascending tick, are read with speed null where absent; "
         "moves out of order are no answer.", C,
         {"host": host(), "source": base + "function path(h) return { { tick = 0, x = 10, y = 20 }, "
                                           "{ tick = 50, x = 30, y = 40, speed = 200 } } end\n"
                                           "function back(h) return { { tick = 50, x = 1, y = 1 }, "
                                           "{ tick = 0, x = 2, y = 2 } } end",
          "steps": [{"game": "npc_script", "data": {"point": "behaviour", "fn": "path", "handle": 1}},
                    {"game": "npc_script", "data": {"point": "behaviour", "fn": "back", "handle": 1}}]},
         ok([], [spawn_fx(1, "drone", 1, 1)],
            [st([[{"tick": 0, "x": 10, "y": 20, "speed": None}, {"tick": 50, "x": 30, "y": 40, "speed": 200}]]),
             st([None])]))
    case("callback-pattern", "A pattern gets the target and emitter; its shots are read with dx and dy 0 where "
         "absent, and a rotation past 39 makes no answer.", C,
         {"host": host(), "source": base + "function fan(h, pid, emitter) return { { rot = 0 }, "
                                           "{ rot = pid, dx = 5 } } end\n"
                                           "function bad(h) return { { rot = 40 } } end",
          "steps": [{"game": "npc_script", "data": {"point": "pattern", "fn": "fan", "handle": 1, "pid": 10,
                                                    "emitter": None}},
                    {"game": "npc_script", "data": {"point": "pattern", "fn": "bad", "handle": 1, "pid": None,
                                                    "emitter": None}}]},
         ok([], [spawn_fx(1, "drone", 1, 1)],
            [st([[{"rot": 0, "dx": 0, "dy": 0}, {"rot": 10, "dx": 5, "dy": 0}]]), st([None])]))
    case("callback-step-acts", "A step's script may act: its effects are recorded and its answer ignored.", C,
         {"host": host(), "source": base + "function taunt(h, pid, arg) h:say(arg) return 'ignored' end",
          "steps": [{"game": "npc_script", "data": {"point": "step", "fn": "taunt", "handle": 1, "pid": None,
                                                    "arg": "Burn!"}}]},
         ok([], [spawn_fx(1, "drone", 1, 1)],
            [st([], [{"npc_action": {"handle": 1, "do": "say", "text": "Burn!"}}])]))
    cond = lambda ms: {"game": "npc_script", "data": {"point": "condition", "fn": "first", "handle": 1}, "at_ms": ms}
    case("callback-condition-100ms", "A condition is called at most once every 100 ms for one NPC and function; "
         "between calls its last answer stands.", C,
         {"host": host(), "source": base + "n = 0\nfunction first(h) n = n + 1 print(n) return n == 1 end",
          "steps": [cond(0), cond(50), cond(99), cond(100)]},
         ok([], [spawn_fx(1, "drone", 1, 1)],
            [st([True], [{"print": "1"}]), st([True]), st([True]), st([False], [{"print": "2"}])]))
    step = lambda ms: {"game": "npc_script", "data": {"point": "step", "fn": "tick", "handle": 1, "pid": None,
                                                      "arg": None}, "at_ms": ms}
    case("callback-limit", "Callbacks past the arena's limit in one second are not made, until the next second "
         "(the vector lowers the limit from 400 to 2).", C,
         {"host": host(callback_limit=2), "source": base + "n = 0\nfunction tick(h) n = n + 1 print(n) end",
          "steps": [step(0), step(10), step(20), step(999), step(1000)]},
         ok([], [spawn_fx(1, "drone", 1, 1)],
            [st([], [{"print": "1"}]), st([], [{"print": "2"}]), st(), st(), st([], [{"print": "3"}])]))

    R = "rpg"
    players = {"1": {"xp": 1200, "level": 4, "flags": [f"{DOCK}/met_harbourmaster"], "quests": {},
                     "standing": {f"{DOCK}/dock": 40}}}
    case("rpg-read-and-grant", "xp and level read the zone's totals; a grant adds and answers the new total.", R,
         {"host": host(manifest(access=["rewards"]), players=players),
          "source": "local before = rpg.xp(1)\nlocal total = rpg.grant(1, 50, 'wave 3')\n"
                    "return before, rpg.level(1), total, rpg.xp(1), rpg.xp(2)"},
         ok([1200, 4, 1250, 1250, 0], [{"rpg_grant": {"pid": 1, "xp": 50, "reason": "wave 3", "total": 1250}}]))
    case("rpg-grant-bot", "XP is never granted to a bot, an NPC included.", R,
         {"host": host(manifest(access=["spawn", "rewards"])),
          "source": "npc.spawn('drone', { at = { 1, 1 } })\nreturn rpg.grant(100, 50, 'x')"},
         ok([None, "bot"], [spawn_fx(1, "drone", 1, 1)]), ["negative"])
    case("rpg-grant-unknown-player", "Since 0.16.0: a grant to a player not in the module's arena is unknown, "
         "and records nothing.", R,
         {"host": host(manifest(access=["rewards"]), players=players),
          "source": "return rpg.grant(9, 50, 'x')"},
         ok([None, "unknown"]), ["negative"])
    case("rpg-set-flag-unknown-player", "Since 0.16.0: setting a flag for a player not in the module's arena is "
         "unknown, and records nothing.", R,
         {"host": host(manifest(access=["rewards"])),
          "source": "return rpg.set_flag(9, 'met_ilse', true)"},
         ok([None, "unknown"]), ["negative"])
    case("rpg-grant-needs-access", "Without rewards in npc_access a grant is not allowed.", R,
         {"host": host(), "source": "return rpg.grant(1, 50, 'x')"}, ok([None, "not_allowed"]), ["negative"])
    case("rpg-flags", "Flags are kept per pack: the own pack's are set by name, another's read by full name but "
         "not set.", R,
         {"host": host(manifest(npcs=[DOCK], access=["rewards"]), players=players),
          "source": f"local a = rpg.set_flag(1, 'met_ilse', true)\n"
                    f"local b, c = rpg.set_flag(1, '{DOCK}/met_harbourmaster', false)\n"
                    f"return a, rpg.flag(1, 'met_ilse'), rpg.flag(1, '{DOCK}/met_harbourmaster'), b, c, "
                    f"rpg.flag(2, 'met_ilse')"},
         ok([True, True, True, None, "not_allowed", False],
            [{"rpg_flag": {"pid": 1, "name": f"{RIFT}/met_ilse", "on": True}}]))
    case("rpg-level-up", "rpg.on('level_up') gets the player and the new level.", R,
         {"host": host(), "source": "rpg.on('level_up', function(pid, level) print(pid .. ':' .. level) end)",
          "steps": [{"game": "level_up", "data": {"pid": 2, "level": 5}}]},
         ok([], [], [st([], [{"print": "2:5"}])]))
    case("rpg-on-unknown", "Any other rpg event is a runtime error.", R,
         {"host": host(), "source": "rpg.on('prestige', function() end)"},
         {"ok": {"load": {"error": "runtime"}, "steps": []}}, ["negative"])

    Q = "quests"
    case("quest-start-and-state", "quest.start starts a quest of the pack, which then reads active; a refusal "
         "answers its reason, an unknown quest unknown.", Q,
         {"host": host(manifest(access=["quests"])),
          "source": "local a = quest.start('lantern-run', 1)\nlocal b, c = quest.start('the-needle', 1)\n"
                    "local d, e = quest.start('rift-surge', 1)\n"
                    "return a, quest.state('lantern-run', 1), b, c, d, e, quest.state('the-needle', 1)"},
         ok([True, "active", None, "cooldown", None, "unknown", "none"],
            [{"quest_start": {"quest": f"{RIFT}/lantern-run", "pid": 1}}]))
    case("quest-world-signal", "World flags are set for a time and read back; fire raises a signal.", Q,
         {"host": host(manifest(access=["quests"]), world=["calm"]),
          "source": "local a = quest.world_flag('vault_open', true, 600)\nlocal b = quest.world_flag('calm', false)\n"
                    "return a, quest.world_flag('vault_open'), b, quest.world_flag('calm'), quest.fire('go')"},
         ok([True, True, True, False, True],
            [{"world_flag": {"name": "vault_open", "on": True, "secs": 600}},
             {"world_flag": {"name": "calm", "on": False, "secs": None}}, {"quest_signal": "go"}]))
    case("quest-standing", "Standing is read for any usable pack's faction and changed, clamped, for the own "
         "pack's.", Q,
         {"host": host(manifest(npcs=[DOCK], access=["rewards"]), players=players),
          "source": f"local a = quest.standing(1, 'dock', 15)\nlocal b = quest.standing(1, 'dock', 1000)\n"
                    f"return quest.standing(1, '{DOCK}/dock'), a, b, quest.standing(1, 'dock')"},
         ok([40, 15, 1000, 1000],
            [{"standing": {"pid": 1, "faction": f"{RIFT}/dock", "amount": 15, "value": 15}},
             {"standing": {"pid": 1, "faction": f"{RIFT}/dock", "amount": 1000, "value": 1000}}]))
    case("quest-standing-other-pack", "Another pack's standing is read but never changed: not_allowed, even with "
         "rewards.", Q,
         {"host": host(manifest(npcs=[DOCK], access=["rewards"]), players=players),
          "source": f"local a, b = quest.standing(1, '{DOCK}/dock', 10)\n"
                    f"return a, b, quest.standing(1, '{DOCK}/dock')"},
         ok([None, "not_allowed", 40]), ["negative"])
    case("quest-needs-access", "Without quests in npc_access, starting and firing are not allowed; reading is.",
         Q, {"host": host(), "source": "local a, b = quest.start('lantern-run', 1)\nlocal c, d = quest.fire('go')\n"
                                       "return a, b, c, d, quest.state('lantern-run', 1)"},
         ok([None, "not_allowed", None, "not_allowed", "none"]), ["negative"])
    case("quest-on", "quest.on gets the own pack's quest events.", Q,
         {"host": host(), "source": "quest.on('complete', function(q, inst, pids) print(q .. ' ' .. inst .. ' ' .. "
                                    "#pids) end)",
          "steps": [{"game": "quest", "data": {"event": "complete", "quest": "lantern-run", "inst": 0,
                                               "pids": [1, 2]}}]},
         ok([], [], [st([], [{"print": "lantern-run 0 2"}])]))

    L = "spawning"
    case("roll-loot", "roll_loot draws for each drop in order; a draw is won when it is at most the chance.", L,
         {"host": host(manifest(access=["rewards"]), rolls=[40, 26]), "source": "local rows = npc.roll_loot('cache', { pid = 1 })\n"
                                                  "return #rows, rows[1].won, rows[2].won"},
         ok([2, True, False],
            [{"loot": {"pid": 1, "table": f"{RIFT}/cache", "kind": "credits", "amount": 30, "item": None,
                       "roll": 40, "need": 50, "won": True}},
             {"loot": {"pid": 1, "table": f"{RIFT}/cache", "kind": "item", "amount": 2, "item": "gem",
                       "roll": 26, "need": 25, "won": False}}]))
    case("roll-loot-needs-rewards", "roll_loot pays the player, so it needs rewards: the default access, spawn "
         "alone, is not allowed.", L,
         {"host": host(rolls=[40, 26]), "source": "return npc.roll_loot('cache', { pid = 1 })"},
         ok([None, "not_allowed"]), ["negative"])
    case("roll-loot-unknown-player", "Since 0.18.0: roll_loot for a player not in the module's arena is unknown "
         "and draws nothing; a spectator there is paid.", L,
         {"host": host(manifest(access=["rewards"]), rolls=[40, 26]),
          "source": "local a, b = npc.roll_loot('cache', { pid = 9 })\n"
                    "local rows = npc.roll_loot('cache', { pid = 3 })\nreturn a, b, #rows"},
         ok([None, "unknown", 2],
            [{"loot": {"pid": 3, "table": f"{RIFT}/cache", "kind": "credits", "amount": 30, "item": None,
                       "roll": 40, "need": 50, "won": True}},
             {"loot": {"pid": 3, "table": f"{RIFT}/cache", "kind": "item", "amount": 2, "item": "gem",
                       "roll": 26, "need": 25, "won": False}}]), ["negative"])

    QU = "costs"
    src = "local n = 0\nfor i = 1, 101 do if quest.fire('s' .. i) then n = n + 1 end end\n" \
          "local a, b = quest.fire('late')\nfunction later() return quest.fire('next') end\nreturn n, a, b"
    case("quota", "The changing calls share the action quota: 100 fires in one second, then quota until the "
         "next second.", QU,
         {"host": host(manifest(access=["quests"])), "source": src,
          "steps": [{"at_ms": 1000, "call": "later"}]},
         ok([100, None, "quota"], [{"quest_signal": f"s{i}"} for i in range(1, 101)],
            [st([True], [{"quest_signal": "next"}])]))
    case("quota-spawn-cost", "A spawn costs 5: twenty fill the second, the next is quota.", QU,
         {"host": host(limit=64), "source": "for i = 1, 20 do npc.spawn('drone', { at = { i, i } }) end\n"
                                            "return npc.spawn('drone', { at = { 99, 99 } })"},
         ok([None, "quota"], [spawn_fx(i, "drone", i, i) for i in range(1, 21)]))


def render():
    CASES.clear()
    build()
    doc = {"$schema": "../../schema/vectors.schema.json", "spec": "lua-server-api", "spec_version": "0.18.1",
           "description": "NPCs, RPG and quests (0.10.0 to 0.18.0): access, spawning, handles, hooks, script callbacks, rpg, "
                          "quest and costs, against the test host's npc member.",
           "cases": CASES}
    return json.dumps(doc, indent=2, ensure_ascii=False) + "\n"



def outputs():
    return {OUT: render()}


if __name__ == "__main__":
    sys.exit(genargs.run(outputs, "gen_lua_server_api_npc.py"))
