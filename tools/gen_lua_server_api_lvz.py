"""Vectors for lua-server-api 0.14.0: lvz.show, lvz.hide and lvz.move for a mode's declared map objects.

The expectations are written by hand from the page, as the page's other vectors are; this file only keeps
them in one place and writes conformance/vectors/lua-server-api/lvz.json. Every name and number is invented.

    python3 tools/gen_lua_server_api_lvz.py [--check]
"""

import json
import sys
from pathlib import Path

OUT = Path(__file__).resolve().parents[1] / "conformance" / "vectors" / "lua-server-api" / "lvz.json"
SPEC_VERSION = "0.14.0"

PLAYERS = [{"pid": 1, "name": "Pilot One", "ship": 0, "freq": 0},
           {"pid": 2, "name": "Pilot Two", "ship": 3, "freq": 1},
           {"pid": 7, "name": "Practice Bot", "ship": 1, "freq": 2, "bot": True}]
OBJECTS = [7000, 7001]


def host(objects=OBJECTS, clashed=None):
    h = {"players": PLAYERS, "store": {}}
    if objects is not None:
        h["objects"] = list(objects)
    if clashed is not None:
        h["clashed"] = list(clashed)
    return h


def restore(*objects):
    return {"lvz_restore": sorted(objects)}


def resend(obj, shown=False, x=None, y=None):
    return {"lvz_resend": {"object": obj, "shown": shown, "x": x, "y": y}}


def show(obj, to="arena"):
    return {"lvz_show": {"object": obj, "to": to}}


def hide(obj, to="arena"):
    return {"lvz_hide": {"object": obj, "to": to}}


def move(obj, x, y, to="arena"):
    return {"lvz_move": {"object": obj, "x": x, "y": y, "to": to}}


def ok(load_values, load_effects=None, steps=None):
    return {"ok": {"load": {"values": load_values, "effects": load_effects or []}, "steps": steps or []}}


def st(values=None, effects=None):
    return {"values": values or [], "effects": effects or []}


RUNTIME = {"ok": {"load": {"error": "runtime"}, "steps": []}}
SCORE = {"score": {"pid": 1, "points": 1}}
FREQ_PLAYER = {"pid": 1, "name": "Pilot One", "ship": 0, "freq": 0}
CASES = []


def case(cid, description, section, inp, expect, tags=None):
    c = {"id": cid, "description": description, "section": section, "op": "run",
         "input": dict({"profile": "server"}, **inp), "expect": expect}
    if tags:
        c["tags"] = tags
    CASES.append(c)


def build():
    M, Q, H = "map-objects", "action-quota", "operations-since-0140"
    case("lvz-table", "lvz is a table of show, hide and move.", M,
         {"host": host(), "source": "return type(lvz), type(lvz.show), type(lvz.hide), type(lvz.move)"},
         ok(["table", "function", "function", "function"]))
    case("lvz-arena", "Without a pid each call is for the whole arena: show, move and hide a declared object.", M,
         {"host": host(), "source": "return lvz.show(7000), lvz.move(7000, 512, 1040), lvz.hide(7000)"},
         ok([True, True, True], [show(7000), move(7000, 512, 1040), hide(7000)]))
    case("lvz-one-player", "With a pid a call is for that player only.", M,
         {"host": host(), "source": "return lvz.show(7001, 2), lvz.move(7001, 0, 16383, 2), lvz.hide(7001, 1)"},
         ok([True, True, True], [show(7001, 2), move(7001, 0, 16383, 2), hide(7001, 1)]))
    case("lvz-nil-pid", "A pid of nil is the same as none: the whole arena.", M,
         {"host": host(), "source": "return lvz.show(7000, nil), lvz.move(7000, 16, 16, nil)"},
         ok([True, True], [show(7000), move(7000, 16, 16)]))
    case("lvz-move-hidden", "A hidden object moves too: move before show is recorded as asked.", M,
         {"host": host(), "source": "return lvz.move(7001, 8000, 8000), lvz.show(7001)"},
         ok([True, True], [move(7001, 8000, 8000), show(7001)]))
    case("lvz-ranges", "The ends of the ranges: objects 0 and 32767, positions 0 and 16383.", M,
         {"host": host([0, 32767]),
          "source": "return lvz.move(0, 0, 0), lvz.move(32767, 16383, 16383), lvz.show(32767)"},
         ok([True, True, True], [move(0, 0, 0), move(32767, 16383, 16383), show(32767)]))
    case("lvz-bot", "A bot is a player in the arena: a call for it answers true.", M,
         {"host": host(), "source": "return lvz.show(7000, 7)"},
         ok([True], [show(7000, 7)]))

    # --- refusals ---
    case("lvz-undeclared", "A number the module's bundle does not declare is refused, not ignored, and nothing is "
         "recorded.", M,
         {"host": host(), "source": "local a, b = lvz.show(7002)\nlocal c, d = lvz.move(6999, 10, 10, 1)\n"
                                    "local e, f = lvz.hide(0)\nreturn a, b, c, d, e, f"},
         ok([None, "undeclared", None, "undeclared", None, "undeclared"]), ["negative", "security"])
    case("lvz-no-objects", "A module whose bundle declares no object slot has no objects: every call is "
         "undeclared.", M,
         {"host": host(None), "source": "local a, b = lvz.show(7000)\nlocal c, d = lvz.hide(7000, 1)\n"
                                        "return a, b, c, d"},
         ok([None, "undeclared", None, "undeclared"]), ["negative", "security"])
    case("lvz-unknown-pid", "A pid not in the arena is unknown, and nothing is recorded.", M,
         {"host": host(), "source": "local a, b = lvz.show(7000, 9)\nlocal c, d = lvz.move(7000, 1, 1, 65534)\n"
                                    "return a, b, c, d"},
         ok([None, "unknown", None, "unknown"]), ["negative"])
    case("lvz-undeclared-before-pid", "The number is checked before the player: an undeclared number for a pid "
         "not in the arena is undeclared.", M,
         {"host": host(), "source": "return lvz.show(7002, 9)"},
         ok([None, "undeclared"]), ["negative"])
    case("lvz-clash", "A number another feature in the arena declares too was left out of both graphics files: "
         "calls for it answer clash and nothing is sent; the module's other objects are not affected.", M,
         {"host": host(clashed=[7001]), "source": "local a, b = lvz.show(7001)\nlocal c, d = lvz.move(7001, 9, 9, 1)\n"
                                                 "local e = lvz.show(7000)\nreturn a, b, c, d, e"},
         ok([None, "clash", None, "clash", True], [show(7000)]), ["negative", "security"])
    case("lvz-undeclared-before-clash", "The number is checked against the module's objects before the clashes: "
         "with every object clashed, an undeclared number still answers undeclared.", M,
         {"host": host(clashed=OBJECTS), "source": "local a, b = lvz.show(6000)\nlocal c, d = lvz.show(7000)\n"
                                                   "return a, b, c, d"},
         ok([None, "undeclared", None, "clash"]), ["negative"])
    for cid, src, why in (
            ("lvz-object-negative", "lvz.show(-1)", "an object number below 0"),
            ("lvz-object-high", "lvz.show(32768)", "an object number above 32767"),
            ("lvz-object-float", "lvz.hide(7000.5)", "an object number that is not an integer"),
            ("lvz-object-string", "lvz.show('7000')", "an object number given as a string"),
            ("lvz-object-missing", "lvz.show()", "no object number"),
            ("lvz-x-high", "lvz.move(7000, 16384, 0)", "an x above 16383"),
            ("lvz-y-negative", "lvz.move(7000, 0, -1)", "a y below 0"),
            ("lvz-move-no-y", "lvz.move(7000, 10)", "a move without y"),
            ("lvz-pid-string", "lvz.show(7000, '1')", "a pid that is not an integer"),
            ("lvz-pid-float", "lvz.hide(7000, 1.5)", "a pid that is not an integer"),
            ("lvz-undeclared-bad-x", "lvz.move(7002, 99999, 0)", "a bad x with an undeclared number: arguments "
                                                                  "come first")):
        case(cid, f"Arguments are checked first: {why} is a runtime error.", M,
             {"host": host(), "source": f"return {src}"}, RUNTIME, ["negative"])

    # --- the action quota ---
    case("lvz-quota", "Each call costs 1: after 100 in one second the next is quota and records nothing, and the "
         "next second it goes through.", Q,
         {"host": host(), "source": "local n = 0\nfor i = 1, 100 do\n"
                                    "  local done\n"
                                    "  if i % 2 == 1 then done = lvz.show(7000) else done = lvz.hide(7000) end\n"
                                    "  if done then n = n + 1 end\nend\n"
                                    "local a, b = lvz.move(7000, 5, 5)\n"
                                    "function later() return lvz.move(7000, 5, 5) end\n"
                                    "return n, a, b",
          "steps": [{"at_ms": 1000, "call": "later"}]},
         ok([100, None, "quota"], [show(7000) if i % 2 == 1 else hide(7000) for i in range(1, 101)],
            [st([True], [move(7000, 5, 5)])]), ["negative"])
    case("lvz-quota-shared", "The quota is shared with the other actions: 99 score changes leave room for one "
         "call.", Q,
         {"host": host(), "source": "for i = 1, 99 do score.add(1, 1) end\n"
                                    "local a = lvz.show(7000)\nlocal b, c = lvz.show(7001)\nreturn a, b, c"},
         ok([True, None, "quota"], [SCORE] * 99 + [show(7000)]), ["negative"])
    case("lvz-undeclared-free", "A call refused as undeclared is stopped before the quota and costs nothing: with "
         "the quota used up it still answers undeclared.", Q,
         {"host": host(), "source": "for i = 1, 100 do score.add(1, 1) end\n"
                                    "local a, b = lvz.show(7002)\nlocal c, d = lvz.show(7000)\nreturn a, b, c, d"},
         ok([None, "undeclared", None, "quota"], [SCORE] * 100), ["negative"])
    case("lvz-clash-free", "A call refused as clash is stopped before the quota and costs nothing: with the quota "
         "used up it still answers clash.", Q,
         {"host": host(clashed=[7001]), "source": "for i = 1, 100 do score.add(1, 1) end\n"
                                                 "local a, b = lvz.show(7001)\nreturn a, b"},
         ok([None, "clash"], [SCORE] * 100), ["negative"])
    case("lvz-quota-before-pid", "The quota is checked before the player: with the quota used up, a pid not in the "
         "arena answers quota.", Q,
         {"host": host(), "source": "for i = 1, 100 do score.add(1, 1) end\n"
                                    "local a, b = lvz.show(7000, 9)\nreturn a, b"},
         ok([None, "quota"], [SCORE] * 100), ["negative"])
    case("lvz-unknown-costs", "A call refused as unknown still costs its unit: after 99 score changes and that "
         "refusal, the next call is quota.", Q,
         {"host": host(), "source": "for i = 1, 99 do score.add(1, 1) end\n"
                                    "local a, b = lvz.show(7000, 9)\nlocal c, d = lvz.show(7000)\n"
                                    "return a, b, c, d"},
         ok([None, "unknown", None, "quota"], [SCORE] * 99), ["negative"])

    # --- the module stops ---
    R = "map-objects"
    case("lvz-restore", "A reload puts back what the old version changed, each object once and in order, after its "
         "unload handlers; refused calls change nothing to put back.", R,
         {"host": host(clashed=[7001]),
          "source": "function changes()\n  lvz.move(7000, 40, 40)\n  lvz.hide(0)\n  lvz.show(7001)\n"
                    "  lvz.show(7000, 9)\n  lvz.show(7000)\nend",
          "steps": [{"call": "changes"}, {"reload": "return 'again'"}]},
         ok([], [], [st([], [move(7000, 40, 40), show(7000)]), st(["again"], [restore(7000)])]))
    case("lvz-restore-per-player", "A change made for one player is put back too.", R,
         {"host": host(), "source": "function changes() lvz.move(7001, 1, 2, 2) lvz.show(7000, 1) end",
          "steps": [{"call": "changes"}, {"reload": "return 'again'"}]},
         ok([], [], [st([], [move(7001, 1, 2, 2), show(7000, 1)]), st(["again"], [restore(7000, 7001)])]))
    case("lvz-restore-none", "A reload after no change records nothing to put back, and the new version starts "
         "afresh: a second reload puts back only what it changed.", R,
         {"host": host(), "source": "return 1",
          "steps": [{"reload": "function changes() lvz.hide(7001) end"}, {"call": "changes"},
                    {"reload": "return 2"}]},
         ok([1], [], [st([], []), st([], [hide(7001)]), st([2], [restore(7001)])]))
    case("lvz-restore-new-chunk", "A reload's new chunk runs before the old version's unload handlers, so what it "
         "changes is left out of the putting back and keeps the new chunk's state; it is the new version's, put back "
         "at the next stop.", R,
         {"host": host(), "source": "lvz.show(7000)\nlvz.move(7001, 5, 5)\n"
                                    "on('module.unload', function() print('bye') end)",
          "steps": [{"reload": "lvz.hide(7000)\nreturn 'new'"}, {"reload": "return 'third'"}]},
         ok([], [show(7000), move(7001, 5, 5)],
            [st(["new"], [hide(7000), {"print": "bye"}, restore(7001), resend(7000)]),
             st(["third"], [restore(7000)])]),
         ["security"])
    case("lvz-restore-new-chunk-moves", "The old version showed 7000 and the new chunk only moves it: everyone is "
         "sent the level files' state as the new chunk's arena-wide calls changed it, hidden where the new chunk put "
         "it. A change the new chunk made for one player is sent on top, and the arena's state is recorded.", R,
         {"host": host(), "source": "lvz.show(7000)",
          "steps": [{"reload": "lvz.move(7000, 300, 400)\nlvz.show(7001, 2)\nlvz.show(7001)\nlvz.hide(7001)\n"
                               "return 'new'"}]},
         ok([], [show(7000)],
            [st(["new"], [move(7000, 300, 400), show(7001, 2), show(7001), hide(7001),
                          resend(7000, False, 300, 400), resend(7001, False)])]),
         ["security"])
    case("lvz-restore-failed-reload", "A reload whose new chunk fails puts nothing back: the old version keeps its "
         "changes, and what the failed chunk changed before failing counts as the old version's.", R,
         {"host": host(), "source": "lvz.show(7000)",
          "steps": [{"reload": "lvz.hide(7001)\nerror('x')"}, {"reload": "return 'next'"}]},
         ok([], [show(7000)], [{"error": "runtime"}, st(["next"], [restore(7000, 7001)])]), ["negative"])
    case("lvz-restore-disabled", "A module disabled by its third overrun puts back what it changed, the disabling "
         "step's own call included (7001, changed by nothing else), after the handler_error that disabled it.", R,
         {"host": host(), "source": "lvz.move(7000, 3, 3)\nlocal n = 0\n"
                                    "on('freq_change.request', function()\n  n = n + 1\n"
                                    "  if n == 3 then lvz.hide(7001, 2) end\n  while true do end\nend)\n"
                                    "function ping() return 'ok' end",
          "steps": [{"event": "freq_change.request", "args": [FREQ_PLAYER, 1], "at_ms": 1000},
                    {"event": "freq_change.request", "args": [FREQ_PLAYER, 1], "at_ms": 2000},
                    {"event": "freq_change.request", "args": [FREQ_PLAYER, 1], "at_ms": 3000},
                    {"call": "ping", "args": [], "at_ms": 4000}]},
         ok([], [move(7000, 3, 3)],
            [st([True], [{"handler_error": "budget"}]),
             st([True], [{"handler_error": "budget"}]),
             st([True], [hide(7001, 2), {"handler_error": "budget"}, restore(7000, 7001)]),
             {"error": "disabled"}]))

    # --- the test host ---
    case("lvz-no-state", "The test host keeps no object state: showing an object twice records two effects.", H,
         {"host": host(), "source": "return lvz.show(7000), lvz.show(7000)"},
         ok([True, True], [show(7000), show(7000)]))


def render():
    CASES.clear()
    build()
    doc = {"$schema": "../../schema/vectors.schema.json", "spec": "lua-server-api", "spec_version": SPEC_VERSION,
           "description": "Map objects (0.14.0): lvz.show, lvz.hide and lvz.move for the object numbers a mode's "
                          "bundle declares.", "cases": CASES}
    return json.dumps(doc, indent=2, ensure_ascii=False) + "\n"


if __name__ == "__main__":
    text = render()
    if "--check" in sys.argv:
        if not OUT.exists() or OUT.read_text() != text:
            sys.exit("lvz.json is out of date: run python3 tools/gen_lua_server_api_lvz.py")
        print("ok")
    else:
        OUT.write_text(text)
        print(f"wrote {OUT.name}, {len(CASES)} cases")
