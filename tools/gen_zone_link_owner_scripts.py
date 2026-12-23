"""Vectors for zone-link 0.27.0: owner scripts, and OwnerSettings = all.

Writes conformance/vectors/zone-link/owner-scripts.json. Each answer case starts from the zone of
owner-packs.json's case `opk-no-prefix` (its arenas, records, log and bindings), as npc-packs.json does,
so the files describe the same zone, and changes only what the case needs. The zone_info case starts from
arenas.json's `zone-info-arenas-policy`. Every name, script and number is invented.

    python3 tools/gen_zone_link_owner_scripts.py [--check]
"""

import copy
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
VEC = ROOT / "conformance" / "vectors"
OUT = VEC / "zone-link" / "owner-scripts.json"

WRITES = "settings, map, files, pack, scripts"
STORE_MAX = 65536
SCRIPT_OPS = ["list_arena_scripts", "get_arena_script", "set_arena_script", "remove_arena_script",
              "set_arena_script_enabled", "arena_script_log", "wipe_arena_script_data"]

GAME = 'on("player.enter", function(p)\n  server.message(p.id, "Welcome to Skyhall.")\nend)\n'
GREET = 'on("arena.start", function()\n  server.arena_message("Round on.")\nend)\n'
ROUNDS = 'local n = (tonumber(store.get("rounds")) or 0) + 1\nstore.set("rounds", tostring(n))\n'
NEW = 'on("flag.win", function(freq)\n  server.arena_message("A team took every flag.")\nend)\n'
BROKEN = "local x =\nend\n"
DATA = {"rounds": "12", "best": "Nova Pilot"}
LOG = [
    {"at": 1765290000, "script": "game", "line": "loaded"},
    {"at": 1765290100, "script": "rounds", "line": "rounds:2: attempt to call a nil value (global 'stor')"},
    {"at": 1765290200, "script": "game", "line": "Nova Pilot entered"},
]


def sha(text):
    return hashlib.sha256(text.encode()).hexdigest()


def base():
    cases = json.loads((VEC / "zone-link" / "owner-packs.json").read_text())["cases"]
    case = next(c for c in cases if c["id"] == "opk-no-prefix")
    return copy.deepcopy(case["input"]), copy.deepcopy(case["expect"]["ok"]["after"])


def arena(inp, name):
    return next(a for a in inp["zone"]["arenas"] if a["name"] == name)


def record(inp, name):
    return next((r for r in inp["records"] if r["name"] == name), None)


SKY_SCRIPTS = [
    {"script": "game", "source": GAME, "enabled": True},
    {"script": "greet", "source": GREET, "enabled": False},
    {"script": "rounds", "source": ROUNDS, "enabled": True, "failed": True},
]


def state_of(s, inp, name):
    if inp["policy"].get("owner_scripts", "off").strip().lower() != "on" or "scripts" not in [
            w.strip().lower() for w in inp["policy"].get("owner_writes", "").split(",")]:
        return "off"
    if not s.get("enabled", True):
        return "disabled"
    if s.get("failed"):
        return "failed"
    rec = record(inp, name)
    live = arena(inp, name)["live"]
    if (rec is not None and rec["state"] != "active") or not live:
        return "stopped"
    return "running"


def entry(s, inp, name):
    return {"script": s["script"], "size": len(s["source"].encode()), "sha256": sha(s["source"]),
            "enabled": s.get("enabled", True), "state": state_of(s, inp, name)}


def listing(inp, name):
    a = arena(inp, name)
    scripts = sorted(a.get("scripts", []), key=lambda s: (s["script"] != "game", s["script"].encode()))
    data = a.get("script_data", {})
    return {"arena": name, "scripts": [entry(s, inp, name) for s in scripts],
            "store_bytes": sum(len(k.encode()) + len(v.encode()) for k, v in data.items()),
            "store_max": inp["policy"].get("script_store_max_bytes", STORE_MAX)}


CASES = []


def setup(owner_scripts="on", writes=WRITES, name="skyhall"):
    inp, after = base()
    inp["policy"]["owner_writes"] = writes
    inp["policy"]["owner_scripts"] = owner_scripts
    a = arena(inp, name)
    if name == "skyhall":
        a["scripts"] = copy.deepcopy(SKY_SCRIPTS)
        a["script_data"] = dict(DATA)
        a["script_log"] = copy.deepcopy(LOG)
    return inp, after


def add(cid, description, inp, after, op, args, *, binding="b_nova", ok=None, error=None, change=None,
        section=None, name="skyhall", mutate=None, tags=None, content=False):
    """One answer case. `ok` the result on success; `change` the changed event's change (a write);
    `mutate(inp_copy)` applies the op to a copy of the input, from which `scripts` afterwards is read."""
    rid = f"s{len(CASES) + 1}"
    inp["request"] = {"type": "req", "id": rid, "binding": binding, "op": op, "args": args}
    out = {"records": after["records"], "events": []}
    if error is not None:
        frames = [{"type": "res", "id": rid, "error": dict({"code": error[0], "message": ""}, **error[1])}]
        state = inp
    else:
        state = copy.deepcopy(inp)
        if mutate:
            mutate(state)
        frames = [{"type": "res", "id": rid, "ok": ok(state) if callable(ok) else ok}]
        rec = record(inp, name)
        if change is not None and rec is not None:
            by = inp["bindings"][binding].lower()
            event = {"seq": inp["log"][-1]["seq"] + 1, "at": inp["now"], "arena": name, "kind": "changed",
                     "owner": rec["owner"], "by": by, "reason": None, "change": change}
            frames.append({"type": "arena_event", "event": event, "record": rec})
            out["events"] = [event]
    early = error is not None and error[0] in ("unknown_op", "scope_denied", "unknown_binding", "bad_request",
                                               "not_found")
    if content:
        out["content"] = None if early else content(state) if callable(content) else content
    else:
        out["scripts"] = None if early else listing(state, name)
    c = {"id": cid, "description": description, "section": section or op, "op": "answer", "input": inp,
         "expect": {"ok": {"frames": frames, "after": out}}}
    if tags:
        c["tags"] = tags
    CASES.append(c)


def put(name, script, source):
    def f(st):
        a = arena(st, name)
        a.setdefault("scripts", [])
        for s in a["scripts"]:
            if s["script"] == script:
                s["source"] = source
                s.pop("failed", None)
                return
        a["scripts"].append({"script": script, "source": source, "enabled": True})
    return f


def find(st, name, script):
    return next(s for s in arena(st, name)["scripts"] if s["script"] == script)


# ------------------------------------------------------------------------------------------ reading

inp, after = setup()
add("osc-list", "list_arena_scripts: game first, then by name; each script's state, and the shared data's size.",
    inp, after, "list_arena_scripts", {"name": "skyhall"}, ok=lambda st: listing(st, "skyhall"))

inp, after = setup(owner_scripts="off")
add("osc-list-off", "With OwnerScripts off the scripts are kept and listed, each \"off\"; reading is not forbidden.",
    inp, after, "list_arena_scripts", {"name": "skyhall"}, ok=lambda st: listing(st, "skyhall"))

inp, after = setup(owner_scripts="On ")
add("osc-list-on-case", "OwnerScripts is read without regard to case or surrounding spaces.",
    inp, after, "list_arena_scripts", {"name": "SKYHALL"}, ok=lambda st: listing(st, "skyhall"))

inp, after = setup(writes="settings, map, files, pack")
add("osc-list-no-word", "OwnerScripts on but scripts not on OwnerWrites: owner scripts are off.",
    inp, after, "list_arena_scripts", {"name": "skyhall"}, ok=lambda st: listing(st, "skyhall"))

inp, after = setup()
arena(inp, "frostbite")["scripts"] = [{"script": "game", "source": GAME, "enabled": True}]
add("osc-list-suspended", "The owner of a suspended record may list its scripts; an enabled one is \"stopped\".",
    inp, after, "list_arena_scripts", {"name": "frostbite"}, binding="b_frost", name="frostbite",
    ok=lambda st: listing(st, "frostbite"))

inp, after = setup()
add("osc-list-stranger", "A player who neither owns nor co-moderates the arena, nor is staff, is forbidden.",
    inp, after, "list_arena_scripts", {"name": "skyhall"}, binding="b_ash", error=("forbidden", {}))

inp, after = setup()
add("osc-get", "get_arena_script gives the entry and the source.",
    inp, after, "get_arena_script", {"name": "skyhall", "script": "Greet"},
    ok=lambda st: {"arena": "skyhall", "script": entry(find(st, "skyhall", "greet"), st, "skyhall"), "source": GREET})

inp, after = setup()
add("osc-get-missing", "A script name the arena has none of.",
    inp, after, "get_arena_script", {"name": "skyhall", "script": "nope"}, error=("no_such_script", {}))

inp, after = setup()
add("osc-get-bad-name", "A script name that starts with a digit is bad_request.",
    inp, after, "get_arena_script", {"name": "skyhall", "script": "1st"}, error=("bad_request", {}))

inp, after = setup()
add("osc-log", "arena_script_log: the arena's lines, oldest first.",
    inp, after, "arena_script_log", {"name": "skyhall"}, ok={"arena": "skyhall", "lines": LOG})

inp, after = setup()
add("osc-log-one", "arena_script_log with a script: only its lines.",
    inp, after, "arena_script_log", {"name": "skyhall", "script": "game"},
    ok={"arena": "skyhall", "lines": [l for l in LOG if l["script"] == "game"]})

inp, after = setup()
add("osc-log-unknown", "arena_script_log for a name the arena has no script of: no lines, not an error.",
    inp, after, "arena_script_log", {"name": "skyhall", "script": "gone"}, ok={"arena": "skyhall", "lines": []})

# ------------------------------------------------------------------------------------------ set_arena_script


def set_ok(script, source):
    return lambda st: {"arena": "skyhall", "script": entry(find(st, "skyhall", script), st, "skyhall")}


inp, after = setup()
add("osc-set-new", "A new script is kept, enabled and running; the event has its SHA-256, never the source.",
    inp, after, "set_arena_script", {"name": "skyhall", "script": "flags", "source": NEW},
    mutate=put("skyhall", "flags", NEW), ok=set_ok("flags", NEW),
    change={"what": "script", "script": "flags", "sha256": sha(NEW), "enabled": True})

inp, after = setup()
add("osc-set-keeps-disabled", "Replacing a disabled script's source keeps it disabled.",
    inp, after, "set_arena_script", {"name": "skyhall", "script": "greet", "source": NEW},
    mutate=put("skyhall", "greet", NEW), ok=set_ok("greet", NEW),
    change={"what": "script", "script": "greet", "sha256": sha(NEW), "enabled": False})

inp, after = setup()
add("osc-set-failed-again", "A new source for a failed script tries it again: it runs.",
    inp, after, "set_arena_script", {"name": "skyhall", "script": "rounds", "source": ROUNDS + "-- v2\n"},
    mutate=put("skyhall", "rounds", ROUNDS + "-- v2\n"), ok=set_ok("rounds", None),
    change={"what": "script", "script": "rounds", "sha256": sha(ROUNDS + "-- v2\n"), "enabled": True})

inp, after = setup()
add("osc-set-name-case", "A script name is written in lower case.",
    inp, after, "set_arena_script", {"name": "skyhall", "script": "GAME", "source": NEW},
    mutate=put("skyhall", "game", NEW), ok=set_ok("game", NEW),
    change={"what": "script", "script": "game", "sha256": sha(NEW), "enabled": True})

inp, after = setup()
add("osc-set-compile", "A source that does not compile is refused with the line of its first error; nothing changes.",
    inp, after, "set_arena_script", {"name": "skyhall", "script": "game", "source": BROKEN},
    error=("compile_failed", {"errors": [{"line": 2, "message": ""}]}))

inp, after = setup()
add("osc-set-too-large", "A source over 65536 bytes is too_large, before it is compiled.",
    inp, after, "set_arena_script", {"name": "skyhall", "script": "big", "source": "-" * 65537},
    error=("too_large", {}))

inp, after = setup()
fit = "--" + "x" * 65533 + "\n"
add("osc-set-largest", "A source of exactly 65536 bytes is kept.",
    inp, after, "set_arena_script", {"name": "skyhall", "script": "big", "source": fit},
    mutate=put("skyhall", "big", fit), ok=set_ok("big", fit),
    change={"what": "script", "script": "big", "sha256": sha(fit), "enabled": True})

inp, after = setup()
add("osc-set-bytecode", "A source that begins with the byte 0x1B (a compiled chunk) is bad_request.",
    inp, after, "set_arena_script", {"name": "skyhall", "script": "game", "source": "\u001bLuaT\u0000"},
    error=("bad_request", {}))

inp, after = setup()
add("osc-set-zero-byte", "A source holding a zero byte is bad_request.",
    inp, after, "set_arena_script", {"name": "skyhall", "script": "game", "source": "print(1)\u0000"},
    error=("bad_request", {}))

inp, after = setup()
arena(inp, "skyhall")["scripts"] += [{"script": f"extra{i}", "source": GREET, "enabled": False} for i in range(5)]
add("osc-set-ninth", "With 8 scripts, a new name is limit_reached \"scripts\"; replacing one is not.",
    inp, after, "set_arena_script", {"name": "skyhall", "script": "ninth", "source": NEW},
    error=("limit_reached", {"limit": "scripts"}))

inp, after = setup()
arena(inp, "skyhall")["scripts"] += [{"script": f"extra{i}", "source": GREET, "enabled": False} for i in range(5)]
add("osc-set-eighth-replace", "With 8 scripts, replacing one of them is kept.",
    inp, after, "set_arena_script", {"name": "skyhall", "script": "extra4", "source": NEW},
    mutate=put("skyhall", "extra4", NEW), ok=set_ok("extra4", NEW),
    change={"what": "script", "script": "extra4", "sha256": sha(NEW), "enabled": False})

inp, after = setup()
add("osc-set-bad-name", "A script name with a space is bad_request.",
    inp, after, "set_arena_script", {"name": "skyhall", "script": "my script", "source": NEW},
    error=("bad_request", {}))

inp, after = setup()
add("osc-set-long-name", "A script name of 33 characters is bad_request.",
    inp, after, "set_arena_script", {"name": "skyhall", "script": "a" * 33, "source": NEW},
    error=("bad_request", {}))

inp, after = setup(owner_scripts="off")
add("osc-set-off", "With OwnerScripts off, set_arena_script is forbidden.",
    inp, after, "set_arena_script", {"name": "skyhall", "script": "game", "source": NEW}, error=("forbidden", {}))

inp, after = setup(writes="settings, map, files, pack")
add("osc-set-no-word", "Without scripts on OwnerWrites, set_arena_script is forbidden.",
    inp, after, "set_arena_script", {"name": "skyhall", "script": "game", "source": NEW}, error=("forbidden", {}))

inp, after = setup(owner_scripts="maybe")
add("osc-set-unknown-value", "An OwnerScripts value other than on is off.",
    inp, after, "set_arena_script", {"name": "skyhall", "script": "game", "source": NEW}, error=("forbidden", {}))

inp, after = setup(owner_scripts="off")
add("osc-set-staff-off", "Owner scripts off binds staff too.",
    inp, after, "set_arena_script", {"name": "skyhall", "script": "game", "source": NEW}, binding="b_mod",
    error=("forbidden", {}))

inp, after = setup()
add("osc-set-staff", "Staff (zonelink_arenas) may set an owned arena's script.",
    inp, after, "set_arena_script", {"name": "skyhall", "script": "game", "source": NEW}, binding="b_mod",
    mutate=put("skyhall", "game", NEW), ok=set_ok("game", NEW),
    change={"what": "script", "script": "game", "sha256": sha(NEW), "enabled": True})

inp, after = setup()
record(inp, "skyhall")["comods"] = ["gale runner"]
after = copy.deepcopy(after)
next(r for r in after["records"] if r["name"] == "skyhall")["comods"] = ["gale runner"]
add("osc-set-comod", "A co-mod of an active record may set its scripts.",
    inp, after, "set_arena_script", {"name": "skyhall", "script": "game", "source": NEW}, binding="b_gale",
    mutate=put("skyhall", "game", NEW), ok=set_ok("game", NEW),
    change={"what": "script", "script": "game", "sha256": sha(NEW), "enabled": True})

inp, after = setup()
add("osc-set-stranger", "Anyone else is forbidden.",
    inp, after, "set_arena_script", {"name": "skyhall", "script": "game", "source": NEW}, binding="b_ash",
    error=("forbidden", {}))

inp, after = setup()
inp["begun"] = {"skyhall": [inp["now"] - i for i in range(20)]}
add("osc-set-per-minute", "Twenty writes begun in the last 60 seconds: limit_reached \"per_minute\".",
    inp, after, "set_arena_script", {"name": "skyhall", "script": "game", "source": NEW},
    error=("limit_reached", {"limit": "per_minute"}))

inp, after = setup()
add("osc-set-suspended", "A suspended record's scripts cannot change: wrong_state.",
    inp, after, "set_arena_script", {"name": "frostbite", "script": "game", "source": NEW}, binding="b_frost",
    name="frostbite", error=("wrong_state", {}))

inp, after = setup()
add("osc-set-zone-arena", "Staff set a script on a zone arena (no record): kept, and no event, as for zone arena writes.",
    inp, after, "set_arena_script", {"name": "0", "script": "game", "source": NEW}, binding="b_mod", name="0",
    mutate=put("0", "game", NEW),
    ok=lambda st: {"arena": "0", "script": entry(find(st, "0", "game"), st, "0")})

inp, after = setup()
add("osc-set-zone-arena-owner", "A player without zonelink_arenas may not touch a zone arena's scripts.",
    inp, after, "set_arena_script", {"name": "0", "script": "game", "source": NEW}, name="0",
    error=("forbidden", {}))

# ------------------------------------------------------------------------------------------ remove, enable, wipe


def drop(name, script):
    def f(st):
        arena(st, name)["scripts"] = [s for s in arena(st, name)["scripts"] if s["script"] != script]
    return f


inp, after = setup()
add("osc-remove", "remove_arena_script deletes the script and keeps the data; the event's sha256 is null.",
    inp, after, "remove_arena_script", {"name": "skyhall", "script": "greet"}, mutate=drop("skyhall", "greet"),
    ok=lambda st: {"arena": "skyhall", "scripts": listing(st, "skyhall")["scripts"]},
    change={"what": "script", "script": "greet", "sha256": None, "enabled": False})

inp, after = setup()
add("osc-remove-missing", "Removing a script the arena has none of.",
    inp, after, "remove_arena_script", {"name": "skyhall", "script": "gone"}, error=("no_such_script", {}))

inp, after = setup(owner_scripts="off")
add("osc-remove-off", "With owner scripts off, removing is forbidden too.",
    inp, after, "remove_arena_script", {"name": "skyhall", "script": "greet"}, error=("forbidden", {}))


def enable(name, script, on):
    def f(st):
        s = find(st, name, script)
        s["enabled"] = on
        if on:
            s.pop("failed", None)
    return f


inp, after = setup()
add("osc-disable", "Disabling a running script: \"disabled\"; the event has its SHA-256 and enabled false.",
    inp, after, "set_arena_script_enabled", {"name": "skyhall", "script": "game", "enabled": False},
    mutate=enable("skyhall", "game", False),
    ok=lambda st: {"arena": "skyhall", "script": entry(find(st, "skyhall", "game"), st, "skyhall")},
    change={"what": "script", "script": "game", "sha256": sha(GAME), "enabled": False})

inp, after = setup()
add("osc-enable-failed", "Enabling a failed script tries it again.",
    inp, after, "set_arena_script_enabled", {"name": "skyhall", "script": "rounds", "enabled": True},
    mutate=enable("skyhall", "rounds", True),
    ok=lambda st: {"arena": "skyhall", "script": entry(find(st, "skyhall", "rounds"), st, "skyhall")},
    change={"what": "script", "script": "rounds", "sha256": sha(ROUNDS), "enabled": True})

inp, after = setup()
add("osc-enable-same", "Setting what it already is still succeeds and appends its event.",
    inp, after, "set_arena_script_enabled", {"name": "skyhall", "script": "greet", "enabled": False},
    ok=lambda st: {"arena": "skyhall", "script": entry(find(st, "skyhall", "greet"), st, "skyhall")},
    change={"what": "script", "script": "greet", "sha256": sha(GREET), "enabled": False})

inp, after = setup()
add("osc-enable-not-boolean", "enabled must be a boolean.",
    inp, after, "set_arena_script_enabled", {"name": "skyhall", "script": "greet", "enabled": "true"},
    error=("bad_request", {}))


def wipe(name):
    def f(st):
        arena(st, name)["script_data"] = {}
    return f


inp, after = setup()
add("osc-wipe", "wipe_arena_script_data with the arena's name, in another case, empties the data.",
    inp, after, "wipe_arena_script_data", {"name": "skyhall", "confirm": "SkyHall"}, mutate=wipe("skyhall"),
    ok={"arena": "skyhall", "store_bytes": 0}, change={"what": "script_data"})

inp, after = setup()
add("osc-wipe-confirm", "A confirm that is not the arena's name is bad_request.",
    inp, after, "wipe_arena_script_data", {"name": "skyhall", "confirm": "yes"}, error=("bad_request", {}))

inp, after = setup()
arena(inp, "skyhall")["script_data"] = {}
add("osc-wipe-empty", "Wiping empty data succeeds.",
    inp, after, "wipe_arena_script_data", {"name": "skyhall", "confirm": "skyhall"},
    ok={"arena": "skyhall", "store_bytes": 0}, change={"what": "script_data"})

# ------------------------------------------------------------------------------------------ OwnerSettings = all

ALL = "all, Ship1:InitialSpeed int 0 5000"


def all_setup(owner_settings=ALL):
    inp, after = base()
    inp["policy"]["owner_settings"] = owner_settings
    return inp, after


def content_all(st):
    sky = arena(st, "skyhall")
    own = sky["settings"]
    denied = {("general", "map"), ("general", "levelfiles"), ("general", "scoregroup"), ("general", "needcap")}
    typed = {("ship1", "initialspeed"): ("Ship1", "InitialSpeed", {"type": "int", "min": 0, "max": 5000})}
    out = []
    for (sec, key, ty) in typed.values():
        v = next((x["value"] for x in own if x["section"].lower() == sec.lower() and x["key"].lower() == key.lower()), None)
        out.append({"section": sec, "key": key, "type": ty, "value": v})
    for x in own:
        k = (x["section"].lower(), x["key"].lower())
        if k in typed or k in denied or k[0] in ("modules", "packs"):
            continue
        out.append({"section": x["section"], "key": x["key"], "type": {"type": "text", "max": 1024}, "value": x["value"]})
    c = copy.deepcopy(BASE_CONTENT)
    c["settings"] = out
    return c


def set_values(changes):
    def f(st):
        own = arena(st, "skyhall")["settings"]
        for ch in changes:
            hit = next((x for x in own if x["section"].lower() == ch["section"].lower()
                        and x["key"].lower() == ch["key"].lower()), None)
            if hit is not None:
                hit["value"] = ch["value"]
            else:
                own.append({"section": ch["section"], "key": ch["key"], "value": ch["value"]})
    return f


_, _after = base()
BASE_CONTENT = _after["content"]


def add_all(cid, description, changes, *, ok=None, error=None, written=None, owner_settings=ALL, dry_run=False):
    inp, after = all_setup(owner_settings)
    args = {"name": "skyhall", "changes": changes}
    if dry_run:
        args["dry_run"] = True
    change = None if (error or dry_run) else {"what": "settings", "settings": written}
    add(cid, description, inp, after, "set_arena_settings", args, error=error,
        ok=ok if ok is not None else {"arena": "skyhall", "settings": written},
        mutate=None if (error or dry_run) else set_values(written), change=change,
        section="every-setting", content=content_all)


inp, after = all_setup()
add("oall-content", "With all, arena_content lists the typed entries, then the arena's other settings as text 1024, "
    "leaving out the denied ones.", inp, after, "arena_content", {"name": "skyhall"}, ok=lambda st: content_all(st),
    section="every-setting", content=content_all)

add_all("oall-set-untyped", "A setting no typed entry names is text 1024, written as the arena's configuration has it.",
        [{"section": "team", "key": "maxperteam", "value": "12"}],
        written=[{"section": "Team", "key": "MaxPerTeam", "value": "12"}])

add_all("oall-set-new", "A setting the arena does not have yet is added after its others, written as the change wrote it.",
        [{"section": "Misc", "key": "VictoryMusic", "value": "2"}],
        written=[{"section": "Misc", "key": "VictoryMusic", "value": "2"}])

add_all("oall-set-typed", "A typed entry keeps its type and its spelling.",
        [{"section": "SHIP1", "key": "initialspeed", "value": "3000"}],
        written=[{"section": "Ship1", "key": "InitialSpeed", "value": "3000"}])

add_all("oall-typed-narrow", "A typed entry narrows its key: a value outside its range is bad_value.",
        [{"section": "Ship1", "key": "InitialSpeed", "value": "9000"}],
        error=("bad_value", {"section": "Ship1", "key": "InitialSpeed"}))

add_all("oall-control-char", "An untyped value holding a control character is bad_value.",
        [{"section": "Misc", "key": "GreetMessage", "value": "Hi\tthere"}],
        error=("bad_value", {"section": "Misc", "key": "GreetMessage"}))

add_all("oall-denied", "A denied setting stays locked: forbidden.",
        [{"section": "General", "key": "Map", "value": "other.lvl"}], error=("forbidden", {}))

add_all("oall-packs", "Section Packs stays locked: forbidden.",
        [{"section": "Packs", "key": "Optional", "value": "example.zone-hud"}], error=("forbidden", {}))

add_all("oall-modules", "Section Modules is denied: forbidden.",
        [{"section": "Modules", "key": "AttachModules", "value": "fm_extra"}], error=("forbidden", {}))

add_all("oall-bad-key", "A section with a space breaks the owner settings alphabet: bad_request.",
        [{"section": "My Section", "key": "Key", "value": "1"}], error=("bad_request", {}))

add_all("oall-not-first", "all anywhere but first is ignored: only the typed entry is an owner setting.",
        [{"section": "Team", "key": "MaxPerTeam", "value": "12"}], error=("forbidden", {}),
        owner_settings="Ship1:InitialSpeed int 0 5000, all")

add_all("oall-dry-run", "A dry run with all: an untyped change, one to the same value left out, a denied one refused.",
        [{"section": "Misc", "key": "GreetMessage", "value": "Hi."},
         {"section": "Team", "key": "MaxPerTeam", "value": "8"},
         {"section": "General", "key": "Map", "value": "other.lvl"}],
        dry_run=True,
        ok={"arena": "skyhall", "dry_run": True,
            "changes": [{"section": "Misc", "key": "GreetMessage", "from": "Welcome to Skyhall.", "to": "Hi."}],
            "refused": [{"section": "General", "key": "Map", "code": "forbidden"}]})

# ------------------------------------------------------------------------------------------ zone_info


def zone_info_case():
    cases = json.loads((VEC / "zone-link" / "arenas.json").read_text())["cases"]
    c = copy.deepcopy(next(c for c in cases if c["id"] == "zone-info-arenas-policy"))
    c["id"] = "osc-zone-info"
    c["description"] = ("zone_info with OwnerScripts on, scripts on OwnerWrites and OwnerSettings all: "
                        "owner_scripts \"on\", owner_settings_all true, and only the typed entry listed.")
    c["section"] = "zone_info"
    pol = c["input"]["policy"]
    pol["owner_writes"] = "settings, scripts"
    pol["owner_settings"] = ALL
    pol["owner_scripts"] = "on"
    pol["script_store_max_bytes"] = 4096
    ar = c["expect"]["ok"]["ok"]["arenas"]
    ar["owner_writes"] = ["settings", "scripts"]
    ar["owner_settings"] = [{"section": "Ship1", "key": "InitialSpeed", "type": {"type": "int", "min": 0, "max": 5000}}]
    ar["owner_settings_all"] = True
    ar["owner_scripts"] = "on"
    ar["script_store_max_bytes"] = 4096
    assert all(op in c["expect"]["ok"]["ok"]["ops"] for op in SCRIPT_OPS)
    return c


CASES.append(zone_info_case())


def main():
    doc = {
        "$schema": "../../schema/vectors.schema.json",
        "spec": "zone-link",
        "spec_version": "0.27.0",
        "description": "Owner scripts (the seven script ops, OwnerScripts and ScriptStoreMaxBytes) and "
                       "OwnerSettings = all, in the answer harness.",
        "cases": CASES,
    }
    text = json.dumps(doc, indent=2, ensure_ascii=False) + "\n"
    if "--check" in sys.argv:
        if OUT.read_text() != text:
            sys.exit(f"{OUT} is out of date: run tools/gen_zone_link_owner_scripts.py")
        return
    OUT.write_text(text)
    print(f"wrote {len(CASES)} cases to {OUT.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
