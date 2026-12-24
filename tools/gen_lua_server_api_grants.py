"""Vectors for lua-server-api 0.11.1 and 0.15.0: the grants global, and a change the store could not write.

The expectations are written by hand from the page, as the page's other vectors are; this file only keeps
them in one place and writes conformance/vectors/lua-server-api/grants.json and grants-failed.json. Every name and number is invented.

    python3 tools/gen_lua_server_api_grants.py [--check]
"""

import json
import sys
from pathlib import Path
import genargs  # noqa: E402

OUT = Path(__file__).resolve().parents[1] / "conformance" / "vectors" / "lua-server-api" / "grants.json"
OUT_FAILED = OUT.with_name("grants-failed.json")

PLAYERS = [{"pid": 1, "name": "Pilot One", "ship": 0, "freq": 0},
           {"pid": 2, "name": "Pilot Two", "ship": 3, "freq": 1},
           {"pid": 7, "name": "Practice Bot", "ship": 1, "freq": 2, "bot": True}]

LANTERN = "example.banners/lanternkeeper"
EMBER = "example.banners/ember"
EMBER_TOO = "example.more-banners/ember"
ITEMS = {
    "banner": [LANTERN, EMBER, EMBER_TOO, "example.more-banners/tidewatch"],
    "skin": ["example.looks/rust-warbird"],
    "title": ["example.titles/cartographer"],
}


def host(script_kinds=("banner",), held=None, write_fails=False):
    g = {"items": ITEMS, "script_kinds": list(script_kinds)}
    if held is not None:
        g["held"] = held
    if write_fails:
        g["write_fails"] = True
    return {"players": PLAYERS, "store": {}, "grants": g}


def give_fx(pid, kind, item, reason=None):
    return {"grant_give": {"pid": pid, "kind": kind, "item": item, "reason": reason}}


def take_fx(pid, kind, item, reason=None):
    return {"grant_take": {"pid": pid, "kind": kind, "item": item, "reason": reason}}


def ok(load_values, load_effects=None, steps=None):
    return {"ok": {"load": {"values": load_values, "effects": load_effects or []}, "steps": steps or []}}


def st(values=None, effects=None):
    return {"values": values or [], "effects": effects or []}


RUNTIME = {"ok": {"load": {"error": "runtime"}, "steps": []}}

CASES = []


def case(cid, description, section, inp, expect, tags=None):
    c = {"id": cid, "description": description, "section": section, "op": "run",
         "input": dict({"profile": "server"}, **inp), "expect": expect}
    if tags:
        c["tags"] = tags
    CASES.append(c)


def build():
    G = "grants"
    case("grants-table", "grants is a table of give, take and has.", G,
         {"host": host(), "source": "return type(grants), type(grants.give), type(grants.take), type(grants.has)"},
         ok(["table", "function", "function", "function"]))
    case("grants-table-without-kinds", "With [Grants] ScriptKinds empty, grants is still a table, and every call "
         "is not allowed.", G,
         {"host": host(script_kinds=()), "source": f"local a, b = grants.give(1, 'banner', '{LANTERN}')\n"
                                                   f"local c, d = grants.has(1, 'banner', '{LANTERN}')\n"
                                                   "return type(grants), a, b, c, d"},
         ok(["table", None, "not_allowed", None, "not_allowed"]), ["negative"])
    case("give-then-has", "give grants the item and is recorded with its reason; has then reads it; giving it "
         "again changes nothing and answers false.", G,
         {"host": host(), "source": f"local a = grants.has(1, 'banner', '{LANTERN}')\n"
                                    f"local b = grants.give(1, 'banner', '{LANTERN}', 'shop')\n"
                                    f"local c = grants.has(1, 'banner', '{LANTERN}')\n"
                                    f"local d = grants.give(1, 'banner', '{LANTERN}')\n"
                                    "return a, b, c, d"},
         ok([False, True, True, False], [give_fx(1, "banner", LANTERN, "shop")]))
    case("take-held", "take removes a held item and is recorded; taking it again answers false and records "
         "nothing.", G,
         {"host": host(held={"1": [f"banner:{LANTERN}"]}),
          "source": f"local a = grants.take(1, 'banner', '{LANTERN}', 'refund')\n"
                    f"local b = grants.has(1, 'banner', '{LANTERN}')\n"
                    f"local c = grants.take(1, 'banner', '{LANTERN}')\n"
                    "return a, b, c"},
         ok([True, False, False], [take_fx(1, "banner", LANTERN, "refund")]))
    case("held-per-player", "What one player holds says nothing about another.", G,
         {"host": host(held={"1": [f"banner:{LANTERN}"]}),
          "source": f"return grants.has(1, 'banner', '{LANTERN}'), grants.has(2, 'banner', '{LANTERN}')"},
         ok([True, False]))
    case("bare-key", "A bare key stands for the one banner with that key; the effect names the full ref.", G,
         {"host": host(), "source": "return grants.give(2, 'banner', 'lanternkeeper')"},
         ok([True], [give_fx(2, "banner", LANTERN)]))
    case("bare-key-ambiguous", "A bare key two banner packs have is unknown.", G,
         {"host": host(), "source": "return grants.give(2, 'banner', 'ember')"},
         ok([None, "unknown"]), ["negative"])
    case("unknown-item", "An item the zone doesn't have, of a kind scripts may use, is unknown.", G,
         {"host": host(), "source": "local a, b = grants.give(1, 'banner', 'example.banners/nope')\n"
                                    "local c, d = grants.has(1, 'banner', 'nope')\nreturn a, b, c, d"},
         ok([None, "unknown", None, "unknown"]), ["negative"])
    case("unknown-player", "A pid not in the arena is unknown.", G,
         {"host": host(), "source": f"return grants.give(42, 'banner', '{LANTERN}')"},
         ok([None, "unknown"]), ["negative"])
    case("kind-not-listed", "A kind [Grants] ScriptKinds doesn't list is not allowed, for reads too, whether or "
         "not the zone has the item.", G,
         {"host": host(), "source": "local a, b = grants.give(1, 'skin', 'example.looks/rust-warbird')\n"
                                    "local c, d = grants.has(1, 'title', 'example.titles/cartographer')\n"
                                    "local e, f = grants.take(1, 'pet', 'example.pets/none')\n"
                                    "return a, b, c, d, e, f"},
         ok([None, "not_allowed", None, "not_allowed", None, "not_allowed"]), ["negative"])
    case("several-kinds", "ScriptKinds may list several kinds.", G,
         {"host": host(script_kinds=("banner", "skin")),
          "source": "return grants.give(1, 'skin', 'example.looks/rust-warbird')"},
         ok([True], [give_fx(1, "skin", "example.looks/rust-warbird")]))
    case("bot", "A bot is never granted anything; has answers false for it.", G,
         {"host": host(), "source": f"local a, b = grants.give(7, 'banner', '{LANTERN}')\n"
                                    f"return a, b, grants.has(7, 'banner', '{LANTERN}')"},
         ok([None, "bot", False]), ["negative"])
    case("bad-args", "A pid that isn't an integer, a kind or item that isn't a string, or a reason over 64 bytes "
         "is a runtime error.", G,
         {"host": host(), "source": "function a() return grants.give('one', 'banner', 'lanternkeeper') end\n"
                                    "function b() return grants.has(1, 'banner', 5) end\n"
                                    "function c() return grants.take(1, 'banner', 'lanternkeeper', "
                                    "string.rep('x', 65)) end\n"
                                    "function d() return grants.give(1, 'banner', 'lanternkeeper', "
                                    "string.rep('x', 64)) end",
          "steps": [{"call": "a"}, {"call": "b"}, {"call": "c"}, {"call": "d"}]},
         ok([], [], [{"error": "runtime"}, {"error": "runtime"}, {"error": "runtime"},
                     st([True], [give_fx(1, "banner", LANTERN, "x" * 64)])]), ["negative"])

    Q = "action-quota"
    src = ("local n = 0\nfor i = 1, 100 do\n"
           f"  local done\n  if i % 2 == 1 then done = grants.give(1, 'banner', '{LANTERN}') "
           f"else done = grants.take(1, 'banner', '{LANTERN}') end\n"
           "  if done then n = n + 1 end\nend\n"
           f"local a, b = grants.give(2, 'banner', '{EMBER}')\n"
           f"local c = grants.has(2, 'banner', '{EMBER}')\n"
           f"function later() return grants.give(2, 'banner', '{EMBER}') end\n"
           "return n, a, b, c")
    case("grants-quota", "give and take count against the action quota, has does not: after 100 changes in one "
         "second the next is quota, and the next second it goes through.", Q,
         {"host": host(), "source": src, "steps": [{"at_ms": 1000, "call": "later"}]},
         ok([100, None, "quota", False],
            [give_fx(1, "banner", LANTERN) if i % 2 == 1 else take_fx(1, "banner", LANTERN) for i in range(1, 101)],
            [st([True], [give_fx(2, "banner", EMBER)])]))
    case("grants-quota-shared", "The quota is shared with the other actions: 99 score changes leave room for "
         "one give.", Q,
         {"host": host(), "source": "for i = 1, 99 do score.add(1, 1) end\n"
                                    f"local a = grants.give(1, 'banner', '{LANTERN}')\n"
                                    f"local b, c = grants.give(2, 'banner', '{LANTERN}')\n"
                                    "return a, b, c"},
         ok([True, None, "quota"],
            [{"score": {"pid": 1, "points": 1}} for _ in range(99)] + [give_fx(1, "banner", LANTERN)]))
    case("grants-quota-refused-costs", "A give refused as unknown, or as bot, still costs its unit: after 99 score "
         "changes and that refusal, the next give is quota.", Q,
         {"host": host(), "source": "function fill() for i = 1, 99 do score.add(1, 1) end end\n"
                                    "function unknown_then_give()\n"
                                    "  local a, b = grants.give(1, 'banner', 'example.banners/nope')\n"
                                    f"  local c, d = grants.give(1, 'banner', '{LANTERN}')\n"
                                    "  return a, b, c, d\nend\n"
                                    "function bot_then_give()\n"
                                    f"  local a, b = grants.give(7, 'banner', '{LANTERN}')\n"
                                    f"  local c, d = grants.give(1, 'banner', '{LANTERN}')\n"
                                    "  return a, b, c, d\nend",
          "steps": [{"call": "fill"}, {"call": "unknown_then_give"},
                    {"at_ms": 1000, "call": "fill"}, {"at_ms": 1000, "call": "bot_then_give"}]},
         ok([], [], [st([], [{"score": {"pid": 1, "points": 1}} for _ in range(99)]),
                     st([None, "unknown", None, "quota"]),
                     st([], [{"score": {"pid": 1, "points": 1}} for _ in range(99)]),
                     st([None, "bot", None, "quota"])]), ["negative"])
    case("grants-quota-false-costs", "A give that answers false, the item already held, still costs its unit.", Q,
         {"host": host(held={"1": [f"banner:{LANTERN}"]}),
          "source": "for i = 1, 99 do score.add(1, 1) end\n"
                    f"local a = grants.give(1, 'banner', '{LANTERN}')\n"
                    f"local b, c = grants.give(2, 'banner', '{LANTERN}')\n"
                    "return a, b, c"},
         ok([False, None, "quota"], [{"score": {"pid": 1, "points": 1}} for _ in range(99)]), ["negative"])
    case("grants-order-not-allowed-before-quota", "The kind is checked before the quota: with the quota used up, "
         "a kind ScriptKinds doesn't list is not_allowed, a listed one quota, and neither costs or records "
         "anything.", Q,
         {"host": host(), "source": "for i = 1, 100 do score.add(1, 1) end\n"
                                    "local a, b = grants.give(1, 'skin', 'example.looks/rust-warbird')\n"
                                    f"local c, d = grants.take(1, 'banner', '{LANTERN}')\n"
                                    "return a, b, c, d"},
         ok([None, "not_allowed", None, "quota"], [{"score": {"pid": 1, "points": 1}} for _ in range(100)]),
         ["negative"])


def build_failed():
    G = "grants"
    held = {"1": [f"banner:{LANTERN}"]}
    case("failed-give", "The store cannot write: a give that would change something answers nil, failed, and "
         "changes nothing: has still answers false, and no grant_give is recorded.", G,
         {"host": host(write_fails=True),
          "source": f"local a, b = grants.give(1, 'banner', '{LANTERN}')\n"
                    f"return a, b, grants.has(1, 'banner', '{LANTERN}')"},
         ok([None, "failed", False]), ["negative"])
    case("failed-take", "The store cannot write: a take of a held item answers nil, failed, and the player still "
         "holds it.", G,
         {"host": host(held=held, write_fails=True),
          "source": f"local a, b = grants.take(1, 'banner', '{LANTERN}')\n"
                    f"return a, b, grants.has(1, 'banner', '{LANTERN}')"},
         ok([None, "failed", True]), ["negative"])
    case("failed-false-needs-no-write", "A give of an item already held, and a take of one not held, change "
         "nothing, so they answer false even when the store cannot write.", G,
         {"host": host(held=held, write_fails=True),
          "source": f"return grants.give(1, 'banner', '{LANTERN}'), grants.take(1, 'banner', '{EMBER}')"},
         ok([False, False]))
    case("failed-after-unknown-and-bot", "unknown and bot are checked before the write: with a store that cannot "
         "write they answer as usual.", G,
         {"host": host(write_fails=True),
          "source": "local a, b = grants.give(1, 'banner', 'example.banners/nightjar')\n"
                    f"local c, d = grants.give(7, 'banner', '{LANTERN}')\n"
                    "return a, b, c, d"},
         ok([None, "unknown", None, "bot"]), ["negative"])
    case("failed-not-allowed-first", "The kind is checked before the write: a kind ScriptKinds doesn't list is "
         "not_allowed, not failed.", G,
         {"host": host(write_fails=True),
          "source": "return grants.give(1, 'skin', 'example.looks/rust-warbird')"},
         ok([None, "not_allowed"]), ["negative"])
    case("failed-costs-quota", "A give that fails still costs its unit: after 99 score changes and the failed give, "
         "the next give is quota, not failed.", "action-quota",
         {"host": host(write_fails=True),
          "source": "for i = 1, 99 do score.add(1, 1) end\n"
                    f"local a, b = grants.give(1, 'banner', '{LANTERN}')\n"
                    f"local c, d = grants.give(2, 'banner', '{LANTERN}')\n"
                    "return a, b, c, d"},
         ok([None, "failed", None, "quota"], [{"score": {"pid": 1, "points": 1}} for _ in range(99)]),
         ["negative"])


def render_failed():
    CASES.clear()
    build_failed()
    doc = {"$schema": "../../schema/vectors.schema.json", "spec": "lua-server-api", "spec_version": "0.15.0",
           "description": "Grants (0.15.0): failed, a give or take that would change something when the test "
                          "host's grant store cannot write (grants.write_fails).",
           "cases": CASES}
    return json.dumps(doc, indent=2, ensure_ascii=False) + "\n"


def render():
    CASES.clear()
    build()
    doc = {"$schema": "../../schema/vectors.schema.json", "spec": "lua-server-api", "spec_version": "0.11.1",
           "description": "Grants (0.11.1): grants.give, take and has, limited to [Grants] ScriptKinds, against the "
                          "test host's grants member.",
           "cases": CASES}
    return json.dumps(doc, indent=2, ensure_ascii=False) + "\n"



def outputs():
    return {OUT: render(), OUT_FAILED: render_failed()}


if __name__ == "__main__":
    sys.exit(genargs.run(outputs, "gen_lua_server_api_grants.py"))
