"""Vectors for zone-link 0.27.0: owner scripts, and OwnerSettings = all.

Writes conformance/vectors/zone-link/owner-scripts.json. Each answer case starts from the zone of
owner-packs.json's case `opk-no-prefix` (its arenas, records, log and bindings), as npc-packs.json does,
so the files describe the same zone, and changes only what the case needs. The zone_info case starts from
arenas.json's `zone-info-arenas-policy`. Every name, script and number is invented.

    python3 tools/gen_zone_link_owner_scripts.py [--check]
"""

import copy
import hashlib
import io
import json
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
VEC = ROOT / "conformance" / "vectors"
OUT = VEC / "zone-link" / "owner-scripts.json"
FIX = ROOT / "conformance" / "fixtures"
SKIN_FIXTURE = FIX / "zone-link" / "beacon-skin-1.2.0.feature.zip"

WRITES = "settings, map, files, pack, scripts"
STORE_MAX = 65536
SCRIPT_OPS = ["list_arena_scripts", "get_arena_script", "set_arena_script", "remove_arena_script",
              "set_arena_script_enabled", "arena_script_log", "wipe_arena_script_data"]

GAME = 'on("player.enter", function(p)\n  server.message(p.pid, "Welcome to Skyhall.")\nend)\n'
GREET = 'on("player.spawn", function(p)\n  server.message(p.pid, "Good luck.")\nend)\n'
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
        section=None, name="skyhall", mutate=None, tags=None, content=False, early=None):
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
    # An error from steps 1-5 of Authorizing a request leaves `scripts` (or `content`) null. bad_request is
    # early unless the case says it comes from the op's own checks (early=False).
    if early is None:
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
    inp, after, "set_arena_script", {"name": "skyhall", "script": "game", "source": "\u001bLua"},
    error=("bad_request", {}), early=False)

inp, after = setup()
add("osc-set-zero-byte", "A source holding a zero byte is bad_request.",
    inp, after, "set_arena_script", {"name": "skyhall", "script": "game", "source": "print(1)\u0000"},
    error=("bad_request", {}), early=False)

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
add("osc-set-comod", "A co-mod of an active record may not set a script: co-mods upload no code.",
    inp, after, "set_arena_script", {"name": "skyhall", "script": "game", "source": NEW}, binding="b_gale",
    error=("forbidden", {}))


def comod_setup(name="skyhall", **kw):
    inp, after = setup(**kw)
    record(inp, name)["comods"] = ["gale runner"]
    after = copy.deepcopy(after)
    next(r for r in after["records"] if r["name"] == name)["comods"] = ["gale runner"]
    return inp, after


inp, after = comod_setup()
add("osc-list-comod", "A co-mod of an active record may list its scripts.",
    inp, after, "list_arena_scripts", {"name": "skyhall"}, binding="b_gale", ok=lambda st: listing(st, "skyhall"))

inp, after = comod_setup()
add("osc-get-comod", "A co-mod of an active record may read a script's source.",
    inp, after, "get_arena_script", {"name": "skyhall", "script": "game"}, binding="b_gale",
    ok=lambda st: {"arena": "skyhall", "script": entry(find(st, "skyhall", "game"), st, "skyhall"), "source": GAME})

inp, after = comod_setup()
add("osc-enable-comod", "A co-mod may not enable or disable a script.",
    inp, after, "set_arena_script_enabled", {"name": "skyhall", "script": "game", "enabled": False},
    binding="b_gale", error=("forbidden", {}))

inp, after = comod_setup()
add("osc-remove-comod", "A co-mod may not remove a script.",
    inp, after, "remove_arena_script", {"name": "skyhall", "script": "game"}, binding="b_gale",
    error=("forbidden", {}))

inp, after = comod_setup()
add("osc-wipe-comod", "A co-mod may not wipe the script data.",
    inp, after, "wipe_arena_script_data", {"name": "skyhall", "confirm": "skyhall"}, binding="b_gale",
    error=("forbidden", {}))

inp, after = comod_setup(name="frostbite")
arena(inp, "frostbite")["scripts"] = [{"script": "game", "source": GAME, "enabled": True}]
add("osc-list-comod-suspended", "A co-mod of a suspended record may not even list its scripts.",
    inp, after, "list_arena_scripts", {"name": "frostbite"}, binding="b_gale", name="frostbite",
    error=("forbidden", {}))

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

inp, after = setup()
add("osc-not-found", "An arena that does not exist is not_found.",
    inp, after, "list_arena_scripts", {"name": "nowhere"}, name="nowhere", error=("not_found", {}))

inp, after = setup()
add("osc-set-not-found", "set_arena_script for an arena that does not exist is not_found.",
    inp, after, "set_arena_script", {"name": "nowhere", "script": "game", "source": NEW}, name="nowhere",
    error=("not_found", {}))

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
add("osc-remove-off", "With owner scripts off an owner may still remove a script.",
    inp, after, "remove_arena_script", {"name": "skyhall", "script": "greet"}, mutate=drop("skyhall", "greet"),
    ok=lambda st: {"arena": "skyhall", "scripts": listing(st, "skyhall")["scripts"]},
    change={"what": "script", "script": "greet", "sha256": None, "enabled": False})

inp, after = setup(writes="settings, map, files, pack")
add("osc-remove-no-word", "Without scripts on OwnerWrites an owner may still remove a script.",
    inp, after, "remove_arena_script", {"name": "skyhall", "script": "game"}, mutate=drop("skyhall", "game"),
    ok=lambda st: {"arena": "skyhall", "scripts": listing(st, "skyhall")["scripts"]},
    change={"what": "script", "script": "game", "sha256": None, "enabled": False})

inp, after = setup()
arena(inp, "frostbite")["scripts"] = [{"script": "game", "source": GAME, "enabled": True}]
add("osc-remove-suspended", "Removing a script of a suspended record: wrong_state, as for every owner write.",
    inp, after, "remove_arena_script", {"name": "frostbite", "script": "game"}, binding="b_frost",
    name="frostbite", error=("wrong_state", {}))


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
add("osc-enable-missing", "Enabling a script the arena has none of.",
    inp, after, "set_arena_script_enabled", {"name": "skyhall", "script": "gone", "enabled": True},
    error=("no_such_script", {}))

inp, after = setup(owner_scripts="off")
add("osc-enable-off", "With owner scripts off, enabling a script is forbidden.",
    inp, after, "set_arena_script_enabled", {"name": "skyhall", "script": "greet", "enabled": True},
    error=("forbidden", {}))

inp, after = setup(owner_scripts="off")
add("osc-disable-off", "With owner scripts off, disabling a script still works; its state stays \"off\".",
    inp, after, "set_arena_script_enabled", {"name": "skyhall", "script": "game", "enabled": False},
    mutate=enable("skyhall", "game", False),
    ok=lambda st: {"arena": "skyhall", "script": entry(find(st, "skyhall", "game"), st, "skyhall")},
    change={"what": "script", "script": "game", "sha256": sha(GAME), "enabled": False})

inp, after = setup()
arena(inp, "frostbite")["scripts"] = [{"script": "game", "source": GAME, "enabled": True}]
add("osc-enable-suspended", "Disabling a script of a suspended record: wrong_state.",
    inp, after, "set_arena_script_enabled", {"name": "frostbite", "script": "game", "enabled": False},
    binding="b_frost", name="frostbite", error=("wrong_state", {}))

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
    inp, after, "wipe_arena_script_data", {"name": "skyhall", "confirm": "yes"}, error=("bad_request", {}),
    early=False)

inp, after = setup()
arena(inp, "skyhall")["script_data"] = {}
add("osc-wipe-empty", "Wiping empty data succeeds but appends no event.",
    inp, after, "wipe_arena_script_data", {"name": "skyhall", "confirm": "skyhall"},
    ok={"arena": "skyhall", "store_bytes": 0})

inp, after = setup(owner_scripts="off")
add("osc-wipe-off", "With owner scripts off, wiping the data still works.",
    inp, after, "wipe_arena_script_data", {"name": "skyhall", "confirm": "skyhall"}, mutate=wipe("skyhall"),
    ok={"arena": "skyhall", "store_bytes": 0}, change={"what": "script_data"})

inp, after = setup()
arena(inp, "frostbite")["script_data"] = dict(DATA)
add("osc-wipe-suspended", "Wiping a suspended record's script data: wrong_state.",
    inp, after, "wipe_arena_script_data", {"name": "frostbite", "confirm": "frostbite"}, binding="b_frost",
    name="frostbite", error=("wrong_state", {}))


def transfer_case():
    cases = json.loads((VEC / "zone-link" / "arenas.json").read_text())["cases"]
    c = copy.deepcopy(next(c for c in cases if c["id"] == "transfer"))
    c["id"] = "osc-transfer"
    c["description"] = "transfer_arena disables every script of the arena; the data stays."
    c["section"] = "transfer_arena"
    inp = c["input"]
    inp["policy"]["owner_writes"] = WRITES
    inp["policy"]["owner_scripts"] = "on"
    sky = arena(inp, "skyhall")
    sky["scripts"] = copy.deepcopy(SKY_SCRIPTS)
    sky["script_data"] = dict(DATA)
    st = copy.deepcopy(inp)
    for s in arena(st, "skyhall")["scripts"]:
        s["enabled"] = False
    c["expect"]["ok"]["after"]["scripts"] = listing(st, "skyhall")
    return c


CASES.append(transfer_case())


def install_clears_case():
    cases = json.loads((VEC / "zone-link" / "owner-features.json").read_text())["cases"]
    c = copy.deepcopy(next(c for c in cases if c["id"] == "install"))
    c["id"] = "osc-install-clears-section"
    c["description"] = ("With OwnerSettings all, an owner had written keys into a module's section before installing "
                        "the feature; installing it clears the section, so only the settings the install writes "
                        "are left: the seeded key is gone and the seeded value replaced.")
    c["section"] = "applying"
    inp = c["input"]
    inp["policy"]["owner_settings"] = "all"
    duel = arena(inp, "duel")
    assert not duel.get("settings")
    duel["settings"] = [{"section": "flag_duel", "key": "Extra", "value": "99"},
                        {"section": "Flag_Duel", "key": "RoundSecs", "value": "9999"}]
    assert c["expect"]["ok"]["after"]["content"]["features"][0]["settings"] == {"Base": "base_a", "RoundSecs": "600"}
    return c


CASES.append(install_clears_case())

# beacon-skin 1.2.0: the pack-only beacon-skin 1.1.0 with a server module added, for an update that adds a module.
SKIN_TOML = """id = "example.beacon-skin"
version = "1.2.0"
name = "Beacon skin"
summary = "A HUD for the beacon run, now with a round timer on the server."
license = "MIT"
authors = ["Zone Team"]
module = "server/"
pack = { id = "example.beacon-hud", version = "1.1.0", sha256 = "a1556886451297f72cd37e7438f5895a01d06bfbff6c6596e3577eaccb20384e" }

[requires]
client_api = ">=0.14"
server_api = ">=0.4"
"""
SKIN_MODULE = """id = "beacon_skin"
name = "Beacon skin"
version = "1.2.0"
api = "0.4.0"
pack = "example.beacon-hud"

[[setting]]
key = "RoundSecs"
type = "int"
label = "Round length"
unit = "seconds"
min = 60
max = 3600
default = 300
"""
SKIN_MAIN = "-- Beacon skin: the server half.\non(\"player.enter\", function(p) end)\n"


def skin_zip():
    old = zipfile.ZipFile(FIX / "zone-link" / "beacon-skin-1.1.0.feature.zip")
    files = {"feature.toml": SKIN_TOML.encode(), "server/module.toml": SKIN_MODULE.encode(),
             "server/main.lua": SKIN_MAIN.encode(),
             "pack/example.beacon-hud-1.1.0.zip": old.read("pack/example.beacon-hud-1.1.0.zip")}
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_STORED) as z:
        for path, data in files.items():
            info = zipfile.ZipInfo(path, date_time=(1980, 1, 1, 0, 0, 0))
            info.compress_type = zipfile.ZIP_STORED
            info.external_attr = 0o644 << 16
            z.writestr(info, data)
    return buf.getvalue()


# Signatures by the published test key (conformance/test-keys/test-fixtures-look.key) over the archive's hash,
# as gen_zone_link_npc.py makes them. Ed25519 signatures are deterministic, so they are kept here.
TEST_KEY = ROOT / "conformance" / "test-keys" / "test-fixtures-look.key"
TEST_PUB = "b35975e6bf4132db218df12e1f400b0fc4a522f281876a26b0ace680051da6be"
SIGS = {"fea13d9bc3cc4cbc06ce00a2f58a6b2b071b19e96198c60d7b98ccacade8c6b7":
        "64fd43ddc32176b44e88a3b845de45d7fd8a3d817cd085c56f27b7aab119efee"
        "bd88a4544f955b52c8862b37faa23b88868e9ea277bb960edf119c435a91310c"}


def signature(digest):
    if digest not in SIGS:
        import subprocess
        import tempfile
        with tempfile.NamedTemporaryFile() as msg:
            msg.write(f"feature-bundle/1 sign\n{digest}\n".encode())
            msg.flush()
            SIGS[digest] = subprocess.run(["openssl", "pkeyutl", "-sign", "-rawin", "-inkey", str(TEST_KEY),
                                           "-in", msg.name], check=True, capture_output=True).stdout.hex()
        print(f"new signature for {digest}: add it to SIGS", file=sys.stderr)
    return f"feature-bundle-signature 1\nkey {TEST_PUB}\nsig {SIGS[digest]}\n"


def update_adds_module_case():
    data = skin_zip()
    if "--check" in sys.argv:
        if not SKIN_FIXTURE.exists() or SKIN_FIXTURE.read_bytes() != data:
            sys.exit(f"{SKIN_FIXTURE} is out of date: run tools/gen_zone_link_owner_scripts.py")
    else:
        SKIN_FIXTURE.write_bytes(data)
    digest = hashlib.sha256(data).hexdigest()
    cases = json.loads((VEC / "zone-link" / "features.json").read_text())["cases"]
    c = copy.deepcopy(next(c for c in cases if c["id"] == "update-pack-only"))
    c["id"] = "osc-update-adds-module-clears"
    c["description"] = ("An update takes the pack-only beacon-skin to a version with a module. While it had none, the "
                        "module's section was not locked, and the arena's own configuration holds an invalid "
                        "RoundSecs and an undeclared Extra there; the checks do not look at them and the update "
                        "clears them, so the module reads only what the update wrote.")
    c["section"] = "applying"
    inp = c["input"]
    url = "https://subspacefoundation.com/features/beacon-skin-1.2.0.feature.zip"
    inp["fetch"][url] = {"archive_file": "zone-link/beacon-skin-1.2.0.feature.zip"}
    inp["keys"] = inp["keys"] + [TEST_PUB]
    args = inp["request"]["args"]
    args.update({"version": "1.2.0", "url": url, "sha256": digest, "signature": signature(digest)})
    duel = arena(inp, "duel")
    assert not duel["settings"]
    duel["settings"] = [{"section": "beacon_skin", "key": "RoundSecs", "value": "9"},
                        {"section": "Beacon_Skin", "key": "Extra", "value": "1"}]
    ok = c["expect"]["ok"]
    res = ok["frames"][-1]["ok"]
    for entry in (res["feature"], ok["after"]["features"][0]):
        entry["version"] = "1.2.0"
        entry["sha256"] = digest
        entry["module"] = "beacon_skin"
        assert entry["settings"] == {"duel": {}}
    for a in ok["after"]["audit"]:
        a["from"], a["to"], a["sha256"] = "1.0.0", "1.2.0", digest
    return c


CASES.append(update_adds_module_case())


def settings_secret_case():
    cases = json.loads((VEC / "zone-link" / "answer.json").read_text())["cases"]
    c = copy.deepcopy(next(c for c in cases if c["id"] == "settings-owner"))
    c["id"] = "osc-get-settings-secret"
    c["description"] = "get_settings leaves out every key named for a password, a secret or a token, in any section."
    c["section"] = "get_settings"
    duel = arena(c["input"], "duel")
    duel["settings"] = duel["settings"] + [{"section": "Misc", "key": "AdminPassword", "value": "hunter-two"},
                                           {"section": "Chat", "key": "botsecret", "value": "x"},
                                           {"section": "Relay", "key": "ApiToken", "value": "y"},
                                           {"section": "Relay", "key": "Passwd", "value": "z"}]
    return c


CASES.append(settings_secret_case())

# ------------------------------------------------------------------------------------------ OwnerSettings = all

ALL = "all, Ship1:InitialSpeed int 0 5000"


def all_setup(owner_settings=ALL):
    inp, after = base()
    inp["policy"]["owner_settings"] = owner_settings
    return inp, after


DENIED = {("general", "map"), ("general", "levelfiles"), ("general", "scoregroup"), ("general", "needcap")}
LOCKED_SECTIONS = {"packs", "modules", "lua", "npc", "grants", "security", "features", "zonelink", "ownersettingtext",
                   "arenas"}


def locked(own, section, key):
    """Locked settings, by zone-link's Locked settings, for an arena whose settings are `own`."""
    s, k = section.lower(), key.lower()
    modules = set()
    for x in own:
        if x["section"].lower() == "lua" and x["key"].lower() in ("modules", "npcmodules"):
            modules |= {m.strip().lower() for m in x["value"].replace(",", " ").split() if m.strip()}
    return ((s, k) in DENIED or s in LOCKED_SECTIONS or s in modules
            or any(w in k for w in ("password", "passwd", "secret", "token")))


def typed_entries(owner_settings):
    words = [e.strip() for e in owner_settings.split(",")]
    every = bool(words) and words[0].lower() == "all"
    out = []
    for e in words[1:] if every else words:
        parts = e.split()
        if len(parts) < 2 or ":" not in parts[0]:
            continue
        sec, key = parts[0].split(":", 1)
        if parts[1] == "int":
            ty = {"type": "int", "min": int(parts[2]), "max": int(parts[3])}
        elif parts[1] == "text":
            ty = {"type": "text", "max": int(parts[2])}
        else:
            raise ValueError(e)
        out.append((sec, key, ty))
    return every, out


def content_all(st):
    sky = arena(st, "skyhall")
    own = sky["settings"]
    every, entries = typed_entries(st["policy"]["owner_settings"])
    typed = {}
    out = []
    for (sec, key, ty) in entries:
        if locked(own, sec, key):
            continue
        typed[(sec.lower(), key.lower())] = True
        v = next((x["value"] for x in own if x["section"].lower() == sec.lower() and x["key"].lower() == key.lower()), None)
        out.append({"section": sec, "key": key, "type": ty, "value": v})
    for x in own if every else []:
        k = (x["section"].lower(), x["key"].lower())
        if k in typed or locked(own, x["section"], x["key"]):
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


def add_all(cid, description, changes, *, ok=None, error=None, written=None, owner_settings=ALL, dry_run=False,
            extra=()):
    inp, after = all_setup(owner_settings)
    arena(inp, "skyhall")["settings"] += [dict(x) for x in extra]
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

LOCKED_EXTRA = [{"section": "Lua", "key": "Modules", "value": "ctf_lite, relay"},
                {"section": "ctf_lite", "key": "WinScore", "value": "5"},
                {"section": "Misc", "key": "AdminPassword", "value": "hunter-two"}]

inp, after = all_setup()
arena(inp, "skyhall")["settings"] += [dict(x) for x in LOCKED_EXTRA]
add("oall-content-locked", "With all, arena_content leaves out the locked settings: Lua, a module's section, a password.",
    inp, after, "arena_content", {"name": "skyhall"}, ok=lambda st: content_all(st),
    section="locked-settings", content=content_all)

for cid, sec, key, value, why in [
        ("oall-lua-modules", "Lua", "Modules", "ctf_lite, relay, extra_mod", "Section Lua loads modules"),
        ("oall-lua-npc", "lua", "NpcModules", "guards", "Lua NpcModules loads modules"),
        ("oall-module-section", "CTF_LITE", "WinScore", "9", "A section named for a module the arena runs"),
        ("oall-module-section-second", "relay", "Mode", "1", "The second module Lua:Modules names"),
        ("oall-grants", "Grants", "Owner", "all", "Section Grants gives rights"),
        ("oall-security", "Security", "SecurityKickoff", "0", "Section Security"),
        ("oall-policy", "Arenas", "OwnerScripts", "on", "The policy's own section"),
        ("oall-features", "Features", "Sources", "https://example.org/", "Section Features"),
        ("oall-zonelink", "ZoneLink", "Scopes", "read, arenas", "Section ZoneLink"),
        ("oall-setting-text", "OwnerSettingText", "Misc.GreetMessage.Label", "Hi", "Section OwnerSettingText"),
        ("oall-password", "Misc", "AdminPassword", "x", "A key holding password, in any section"),
        ("oall-secret", "Chat", "BotSecret", "x", "A key holding secret"),
        ("oall-token", "Misc", "ApiToken", "x", "A key holding token"),
        ("oall-npc", "Npc", "MaxPerArena", "64", "Section Npc, whose zone limits no owner may raise")]:
    add_all(cid, f"{why}: a locked setting, forbidden with all.", [{"section": sec, "key": key, "value": value}],
            error=("forbidden", {}), extra=LOCKED_EXTRA)

add_all("oall-typed-locked", "A typed entry naming a locked setting is ignored: forbidden even without all.",
        [{"section": "Lua", "key": "Modules", "value": "extra_mod"}], error=("forbidden", {}),
        owner_settings="Ship1:InitialSpeed int 0 5000, Lua:Modules text 200", extra=LOCKED_EXTRA)

add_all("oall-unnamed-module", "A section no module of the arena is named for is an ordinary setting.",
        [{"section": "other_mod", "key": "WinScore", "value": "3"}], extra=LOCKED_EXTRA,
        written=[{"section": "other_mod", "key": "WinScore", "value": "3"}])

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

# ------------------------------------------------------------------------------------------ owner_script runs

PILOT = {"pid": 5, "name": "Pilot Five", "ship": 1, "freq": 0}
OTHER = {"pid": 9, "name": "Pilot Nine", "ship": 7, "freq": 1}


def run(cid, description, source, steps, load, results, *, host=None, section="what-a-script-may-call", tags=None):
    """One owner_script case: `load` the outcome of loading, `results` each step's outcome."""
    h = {"players": [PILOT, OTHER], "store": {}}
    h.update(host or {})
    c = {"id": cid, "description": description, "section": section, "op": "owner_script",
         "input": {"profile": "server", "host": h, "source": source, "steps": steps},
         "expect": {"ok": {"load": load, "steps": results}}}
    if tags:
        c["tags"] = tags
    CASES.append(c)


def ok(values=(), effects=()):
    return {"values": list(values), "effects": list(effects)}


ABSENT = ["require", "timer", "settings", "wallet", "items", "ledger", "pstore", "mm", "npc", "rpg", "quest",
          "grants", "io", "os", "debug", "package", "load", "loadstring", "dofile", "coroutine", "getmetatable",
          "rawget", "rawset"]
run("osr-absent", "Every global an owner script does not have is nil: require, timer, the module-only APIs and "
    "what the sandbox leaves out; server.send and server.send_large too.",
    "for _, n in ipairs({" + ", ".join(f'"{n}"' for n in ABSENT) + "}) do\n"
    "  print(n .. \" \" .. type(_G[n]))\nend\n"
    "print(\"server.send \" .. type(server.send))\nprint(\"server.send_large \" .. type(server.send_large))\n",
    [], ok(effects=[{"print": f"{n} nil"} for n in ABSENT]
           + [{"print": "server.send nil"}, {"print": "server.send_large nil"}]), [])

PRESENT = ["assert", "error", "ipairs", "next", "pairs", "pcall", "print", "select", "setmetatable", "tonumber",
           "tostring", "type", "xpcall", "_G", "string", "table", "math", "on", "server", "store", "player",
           "score", "flags", "balls", "command", "config", "hud", "map"]
SERVER = ["message", "arena_message", "players", "player", "now", "arena", "prize_arena"]
run("osr-present", "The globals an owner script has, and server's members.",
    "for _, n in ipairs({" + ", ".join(f'"{n}"' for n in PRESENT) + "}) do\n"
    "  print(n .. \" \" .. type(_G[n]))\nend\n"
    "for _, n in ipairs({" + ", ".join(f'"{n}"' for n in SERVER) + "}) do\n"
    "  print(\"server.\" .. n .. \" \" .. type(server[n]))\nend\n",
    [], ok(effects=[{"print": f"{n} {'table' if n in ('_G', 'string', 'table', 'math', 'server', 'store', 'player', 'score', 'flags', 'balls', 'command', 'config', 'hud', 'map') else 'function'}"} for n in PRESENT]
           + [{"print": f"server.{n} function"} for n in SERVER]), [])

run("osr-no-ext-data", "An owner script has no pack: registering ext.data is a runtime error, and the load fails.",
    'on("ext.data", function(p, payload) end)\n', [], {"error": "runtime"}, [])

run("osr-require-call", "Calling require is calling nil: a runtime error.",
    'local m = require("helpers")\n', [], {"error": "runtime"}, [])


def chat(kind, sender, text, freq):
    return {"game": "chat", "data": {"kind": kind, "from": sender, "text": text, "freq": freq}}


run("osr-chat-public-only", "chat.message reaches an owner script for public chat only: team and frequency "
    "messages never do.",
    "on(\"chat.message\", function(p, kind, text, freq)\n  print(kind .. \" \" .. p.name .. \": \" .. text)\nend)\n",
    [chat("public", OTHER, "hello all", None), chat("team", PILOT, "on me", 0), chat("freq", OTHER, "truce?", 0),
     chat("private", OTHER, "psst", None)],
    ok(), [ok(effects=[{"print": "public Pilot Nine: hello all"}]), ok(), ok(), ok()], section="what-a-script-may-call")

run("osr-message-limit", "An arena's scripts send at most 5 messages a second: the 6th and 7th return false and "
    "send nothing; private messages count too, and the next second starts again.",
    "for i = 1, 7 do\n  print(tostring(server.arena_message(\"m\" .. i)))\nend\n"
    "function again() return server.message(5, \"hi\") end\n",
    [{"call": "again", "args": [], "at_ms": 999}, {"call": "again", "args": [], "at_ms": 1000}],
    ok(effects=sum(([{"arena_message": f"m{i}"}, {"print": "true"}] for i in range(1, 6)), [])
       + [{"print": "false"}, {"print": "false"}]),
    [ok([False]), ok([True], [{"message": {"to": 5, "text": "hi"}}])])

run("osr-sound-limit", "One sound per 10 seconds: a sounded message within 10000 ms of the last sound is sent "
    "without it and still returns true.",
    "function ping(s) return server.arena_message(\"go\", s) end\n",
    [{"call": "ping", "args": [3]}, {"call": "ping", "args": [4], "at_ms": 9999},
     {"call": "ping", "args": [5], "at_ms": 10000}],
    ok(), [ok([True], [{"arena_message": {"text": "go", "sound": 3}}]), ok([True], [{"arena_message": "go"}]),
           ok([True], [{"arena_message": {"text": "go", "sound": 5}}])])

run("osr-message-order", "A message to a player not in the arena returns false, and an over-long one is a limit "
    "error; neither counts towards the 5 a second.",
    "print(tostring(server.message(77, \"lost\")))\n"
    "print(tostring(pcall(server.arena_message, string.rep(\"a\", 201))))\n"
    "for i = 1, 6 do\n  print(tostring(server.arena_message(\"m\" .. i)))\nend\n",
    [], ok(effects=[{"print": "false"}, {"print": "false"}]
           + sum(([{"arena_message": f"m{i}"}, {"print": "true"}] for i in range(1, 6)), [])
           + [{"print": "false"}]), [], section="what-a-script-may-call")

run("osr-player-elsewhere", "A player id not in the script's arena is as a player who has left: the call returns false.",
    "function move() return player.set_freq(77, 1) end\n", [{"call": "move", "args": []}], ok(), [ok([False])])

run("osr-command-zone-first", "A command name the server or a zone module already has is command.add's runtime error.",
    "command.add(\"rank\", \"Shows a rank.\", function(p, args) end)\n", [], {"error": "runtime"}, [],
    host={"commands": ["rank"]})

CONFIG = [{"section": "Misc", "key": "GreetMessage", "value": "Welcome."},
          {"section": "Misc", "key": "Greet-Line", "value": "Hello."},
          {"section": "Team", "key": "Teams", "value": "two"},
          {"section": "Team", "key": "MaxPerTeam", "value": "12"},
          {"section": "Lua", "key": "Modules", "value": "ctf_lite"},
          {"section": "ctf_lite", "key": "WinScore", "value": "5"},
          {"section": "Misc", "key": "AdminPassword", "value": "hunter-two"},
          {"section": "General", "key": "Map", "value": "sky.lvl"}]
run("osr-config", "config.get(section, key) reads the arena's settings without regard to case; a locked setting "
    "(Lua, a module's section, a password, a denied key) reads as missing; config.int falls back to its default.",
    "print(tostring(config.get(\"misc\", \"greetmessage\")))\n"
    "print(tostring(config.int(\"Team\", \"MaxPerTeam\", 4)))\n"
    "print(tostring(config.int(\"Team\", \"Missing\", 4)))\n"
    "print(tostring(config.get(\"Lua\", \"Modules\")))\n"
    "print(tostring(config.get(\"ctf_lite\", \"WinScore\")))\n"
    "print(tostring(config.int(\"ctf_lite\", \"WinScore\", 1)))\n"
    "print(tostring(config.get(\"Misc\", \"AdminPassword\")))\n"
    "print(tostring(config.get(\"General\", \"Map\")))\n"
    "print(tostring(config.get(\"Misc\", \"Greet-Line\")))\n"
    "print(tostring(config.int(\"Team\", \"Teams\", 2)))\n"
    "function one() return config.get(\"GreetMessage\") end\n"
    "function badsec() return config.get(\"My Section\", \"Key\") end\n",
    [{"call": "one", "args": []}, {"call": "badsec", "args": []}],
    ok(effects=[{"print": v} for v in ["Welcome.", "12", "4", "nil", "nil", "1", "nil", "nil", "Hello.", "2"]]),
    [{"error": "runtime"}, {"error": "runtime"}], host={"settings": CONFIG})

run("osr-score", "score.add in an arena whose points are its own.",
    "function bonus() return score.add(5, 10) end\n", [{"call": "bonus", "args": []}],
    ok(), [ok([True], [{"score": {"pid": 5, "points": 10}}])])

run("osr-score-shared", "score.add does nothing where other arenas share the arena's points.",
    "function bonus() return score.add(5, 10) end\n", [{"call": "bonus", "args": []}],
    ok(), [ok([False])], host={"shared_score": True})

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

CONTENT_KEYS = {"arena", "settings", "map", "pending_map", "files", "pack", "features"}


def with_npc_pack(x):
    """Give each arena_content answer npc_pack null after pack, where the case it came from was written before
    0.19.0 and had none: this file is 0.28.0, where arena_content always has npc_pack."""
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


for _case in CASES:
    with_npc_pack(_case["expect"])


def main():
    doc = {
        "$schema": "../../schema/vectors.schema.json",
        "spec": "zone-link",
        "spec_version": "0.28.0",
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
