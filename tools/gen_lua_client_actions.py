#!/usr/bin/env python3
"""Vectors for lua-client-api 0.19.0: pack actions in the player's key map.

Writes conformance/vectors/lua-client-api/actions.json. Each case is a client run: its host is menu-keys.json's
test client with the action members added, and its expected outcomes are written by hand from the page's Actions
section. Every name and key is invented.

    python3 tools/gen_lua_client_actions.py [--check]
"""

from __future__ import annotations

import copy
import json
import sys
from pathlib import Path

import genargs  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
VEC = ROOT / "conformance" / "vectors" / "lua-client-api"
OUT = VEC / "actions.json"
SPEC_VERSION = "0.19.1"
SECTION = "actions"


def _host():
    return json.loads((VEC / "menu-keys.json").read_text(encoding="utf-8"))["cases"][0]["input"]["host"]


HOST = _host()
assert "A" in HOST["reserved_keys"] and "F6" not in HOST["reserved_keys"]

BANK = "cap.bank"
BANK_LABEL = "Use Capacitor Bank"
SHOW = ("function on_ui_event(ev) print(ev.kind .. ' ' .. ev.id .. (ev.key and (' ' .. ev.key) or '')) end\n"
        "function show(id) print(tostring(oss.action_key(id))) end\n")
DECLARE = f"oss.action('{BANK}', {{label = '{BANK_LABEL}', group = 'Abilities', key = 'F6'}})"


def act(id, label=BANK_LABEL, group="Abilities", key=None):
    return {"action": {"id": id, "label": label, "group": group, "key": key}}


def pr(text):
    return {"print": text}


def out(*effects, values=()):
    return {"values": list(values), "effects": list(effects)}


NOTHING = out()
CASES: list[dict] = []


def case(cid, description, source, load, steps=(), host=None, tags=None):
    h = copy.deepcopy(HOST)
    h.update(host or {})
    c = {"id": cid, "description": description, "section": SECTION, "op": "run",
         "input": {"profile": "client", "host": h, "source": source, "steps": [s for s, _ in steps]},
         "expect": {"ok": {"load": load, "steps": [o for _, o in steps]}}}
    if tags:
        c["tags"] = tags
    CASES.append(c)


def press(key, outcome):
    return {"game": "press", "data": {"key": key}}, outcome


def rebind(key, outcome, id=BANK):
    return {"game": "rebind", "data": {"id": id, "key": key}}, outcome


def call(name, outcome, args=()):
    return {"call": name, "args": list(args)}, outcome


def key_taken(key, outcome):
    return {"game": "key_taken", "data": {"key": key}}, outcome


UI = {"ui": {"width": 1280, "height": 800, "scale": 2}}
DUMP = "oss.action('cap.dump', {label = 'Dump Capacitor', key = 'F7'})"


def field(focused):
    return {"ui": {"op": "input", "id": "i", "x": 0, "y": 0, "w": 50, "text": "", "max": 256, "placeholder": None,
                   "focused": focused, "style": {}}}


def build():
    CASES.clear()
    case("action-declare", "A pack declares an action with a free suggested key: it is bound to it, and oss.action "
         "returns true.",
         f"function on_load() print(tostring({DECLARE})); print(tostring(oss.action_key('{BANK}'))) end",
         out(act(BANK, key="F6"), pr("true"), pr("F6")))
    case("action-fire", "Pressing the action's key calls on_ui_event with kind action; a key no action holds "
         "delivers nothing.", SHOW + f"function on_load() {DECLARE} end",
         out(act(BANK, key="F6")), [press("F6", out(pr("action cap.bank"))), press("F7", NOTHING)])
    case("action-rebind", "The player rebinds the action: on_ui_event says so, the old key no longer fires it and "
         "the new one does.", SHOW + f"function on_load() {DECLARE} end",
         out(act(BANK, key="F6")),
         [rebind("F7", out(pr("rebind cap.bank F7"))), press("F6", NOTHING), press("F7", out(pr("action cap.bank"))),
          call("show", out(pr("F7")), [BANK])])
    case("action-rebind-refused", "A key the client refuses packs cannot hold an action: the rebind delivers nothing "
         "and the action keeps its key.", SHOW + f"function on_load() {DECLARE} end",
         out(act(BANK, key="F6")),
         [rebind("Up", NOTHING), press("Up", NOTHING), press("F6", out(pr("action cap.bank")))], tags=["negative"])
    case("action-rebind-taken", "The client never gives one key to two holders: a rebind to a key another holder "
         "has delivers nothing.", SHOW + f"function on_load() {DECLARE} end", out(act(BANK, key="F6")),
         [rebind("F5", NOTHING), press("F5", NOTHING), press("F6", out(pr("action cap.bank")))],
         host={"keys_taken": ["F5"]}, tags=["negative"])
    case("action-unbind", "The player unbinds the action: on_ui_event says so with no key, and nothing fires it.",
         SHOW + f"function on_load() {DECLARE} end", out(act(BANK, key="F6")),
         [rebind(None, out(pr("rebind cap.bank"))), press("F6", NOTHING), call("show", out(pr("nil")), [BANK])])
    case("action-suggestion-taken", "A suggested key another holder has stays with it: the action is unbound.",
         SHOW + f"function on_load() {DECLARE.replace('F6', 'F5')}; show('{BANK}') end",
         out(act(BANK), pr("nil")), [press("F5", NOTHING)], host={"keys_taken": ["F5"]}, tags=["negative"])
    case("action-suggestion-refused", "A suggested key bind_key refuses, here a letter that types in chat, is never "
         "bound: the action is unbound.",
         SHOW + f"function on_load() {DECLARE.replace('F6', 'A')}; show('{BANK}') end",
         out(act(BANK), pr("nil")), tags=["negative", "security"])
    case("action-suggestion-own-key", "A key the pack holds with bind_key is taken too.",
         SHOW + f"function on_load() oss.bind_key('F6'); {DECLARE}; show('{BANK}') end",
         out(act(BANK), pr("nil")), tags=["negative"])
    case("action-suggestion-other-action", "Two actions suggesting one key: the first gets it, the second is "
         "unbound.",
         SHOW + f"function on_load() {DECLARE}; oss.action('cap.dump', {{label = 'Dump Capacitor', key = 'F6'}}) end",
         out(act(BANK, key="F6"), act("cap.dump", label="Dump Capacitor", group=None)),
         [press("F6", out(pr("action cap.bank")))])
    case("action-saved-wins", "The player's saved binding wins over the suggestion.",
         SHOW + f"function on_load() {DECLARE}; show('{BANK}') end", out(act(BANK, key="F9"), pr("F9")),
         [press("F6", NOTHING), press("F9", out(pr("action cap.bank")))], host={"action_keys": {BANK: "F9"}})
    case("action-saved-unbound-wins", "A saved unbinding wins too: the suggestion is not used.",
         SHOW + f"function on_load() {DECLARE}; show('{BANK}') end", out(act(BANK), pr("nil")),
         [press("F6", NOTHING)], host={"action_keys": {BANK: None}})
    case("action-remove", "A removed action no longer fires; removing it again returns false.",
         SHOW + f"function on_load() {DECLARE} end\n"
                f"function drop() print(tostring(oss.remove_action('{BANK}'))); print(tostring(oss.remove_action('{BANK}'))) end",
         out(act(BANK, key="F6")),
         [call("drop", out({"remove_action": {"id": BANK}}, pr("true"), pr("false"))), press("F6", NOTHING),
          call("show", out(pr("nil")), [BANK])])
    case("action-declare-again", "An action removed and declared again keeps the player's binding, not the "
         "suggestion.",
         SHOW + f"function on_load() {DECLARE} end\nfunction again() oss.remove_action('{BANK}'); {DECLARE} end",
         out(act(BANK, key="F6")),
         [rebind("F7", out(pr("rebind cap.bank F7"))),
          call("again", out({"remove_action": {"id": BANK}}, act(BANK, key="F7"))),
          press("F7", out(pr("action cap.bank")))])
    case("action-saved-key-now-taken", "A saved binding whose key another action holds now leaves the action "
         "unbound this time, and stays saved: once the key is free, declaring it again binds it there.",
         SHOW + f"function on_load() {DECLARE}; oss.remove_action('{BANK}');"
                f" oss.action('cap.dump', {{label = 'Dump Capacitor', key = 'F6'}}); {DECLARE}; show('{BANK}') end\n"
                f"function free() oss.remove_action('cap.dump'); oss.remove_action('{BANK}'); {DECLARE};"
                f" show('{BANK}') end",
         out(act(BANK, key="F6"), {"remove_action": {"id": BANK}},
             act("cap.dump", label="Dump Capacitor", group=None, key="F6"), act(BANK), pr("nil")),
         [press("F6", out(pr("action cap.dump"))),
          call("free", out({"remove_action": {"id": "cap.dump"}}, {"remove_action": {"id": BANK}},
                           act(BANK, key="F6"), pr("F6"))),
          press("F6", out(pr("action cap.bank")))], tags=["negative"])
    case("action-key-refused-to-bind-key", "bind_key and bind_menu_key return false for a key an action holds: a "
         "pack cannot take a key from an action.",
         SHOW + f"function on_load() {DECLARE}; print(tostring(oss.bind_key('F6')));"
                f" print(tostring(oss.bind_menu_key('F6'))) end",
         out(act(BANK, key="F6"), pr("false"), pr("false")), [press("F6", out(pr("action cap.bank")))],
         tags=["negative"])
    case("action-key-taken-by-player", "The player binds a game key onto the action's key: the player wins, the "
         "action is unbound and told so, and its saved binding becomes unbound.",
         SHOW + f"function on_load() {DECLARE} end\n"
                f"function again() oss.remove_action('{BANK}'); {DECLARE}; show('{BANK}') end",
         out(act(BANK, key="F6")),
         [key_taken("F6", out(pr("rebind cap.bank"))), press("F6", NOTHING), call("show", out(pr("nil")), [BANK]),
          call("again", out({"remove_action": {"id": BANK}}, act(BANK), pr("nil")))])
    case("action-rebind-onto-other-action", "The player binds the action to a key another of the pack's actions "
         "holds: the player wins, the other is unbound and told first, then the one that took the key.",
         SHOW + f"function on_load() {DECLARE}; {DUMP} end",
         out(act(BANK, key="F6"), act("cap.dump", label="Dump Capacitor", group=None, key="F7")),
         [rebind("F7", out(pr("rebind cap.dump"), pr("rebind cap.bank F7"))), press("F7", out(pr("action cap.bank"))),
          press("F6", NOTHING), call("show", out(pr("nil")), ["cap.dump"])])
    case("action-press-allows-chat-input", "An action press is delivered as a press of a bound key: the pack may "
         "call oss.chat_input during it.",
         f"function on_load() {DECLARE} end\n"
         "function on_ui_event(ev) if ev.kind == 'action' then oss.chat_input(':pal:') end end",
         out(act(BANK, key="F6")), [press("F6", out({"chat_input": {"text": ":pal:"}}))])
    case("action-press-allows-capture", "The pack may take the key capture during an action press.",
         f"function on_load() {DECLARE} end\n"
         "function on_ui_event(ev) if ev.kind == 'action' then print(tostring(oss.capture_keys())) end end",
         out(act(BANK, key="F6")), [press("F6", out({"capture_keys": {}}, pr("true")))])
    case("action-press-allows-focus", "After an action press the next on_draw_hud may give a field focus.",
         SHOW + f"function on_load() {DECLARE} end\n"
                "function on_draw_hud(ui) ui.input('i', 0, 0, 50, '', { focus = true }) end",
         out(act(BANK, key="F6")),
         [call("on_draw_hud", out(field(False)), [UI]), press("F6", out(pr("action cap.bank"))),
          call("on_draw_hud", out(field(True)), [UI])], host={"api_version": 2})
    case("action-field-focus", "No action event while a text field has focus, as for the game's own keys.",
         SHOW + f"function on_load() {DECLARE} end\nfunction on_draw_hud(ui) ui.input('i', 0, 0, 50, '') end",
         out(act(BANK, key="F6")),
         [call("on_draw_hud", out(field(False)), [UI]), ({"game": "focus", "data": {"id": "i"}}, out(pr("focus i"))),
          press("F6", NOTHING)], host={"api_version": 2}, tags=["negative"])
    case("action-reload", "A reloaded pack's actions are no longer declared and their keys are free.",
         SHOW + f"function on_load() {DECLARE} end",
         out(act(BANK, key="F6")),
         [({"reload": "function on_load() print(tostring(oss.bind_key('F6'))) end"}, out(pr("true"))),
          press("F6", NOTHING)])
    case("action-update", "Declaring an action again updates its label and group and keeps its key.",
         SHOW + f"function on_load() {DECLARE}; print(tostring(oss.action('{BANK}', {{label = 'Bank', key = 'F8'}}))) end",
         out(act(BANK, key="F6"), act(BANK, label="Bank", group=None, key="F6"), pr("true")))
    case("action-update-unbound", "Declaring an unbound action again keeps it unbound, whatever it suggests now; "
         "the new suggestion is used when it is next declared with no saved binding.",
         SHOW + f"function on_load() {DECLARE.replace('F6', 'F5')} end\n"
                f"function update() {DECLARE.replace('F6', 'F7')}; show('{BANK}') end\n"
                f"function again() oss.remove_action('{BANK}'); {DECLARE.replace('F6', 'F7')}; show('{BANK}') end",
         out(act(BANK)),
         [call("update", out(act(BANK), pr("nil"))), press("F7", NOTHING),
          call("again", out({"remove_action": {"id": BANK}}, act(BANK, key="F7"), pr("F7"))),
          press("F7", out(pr("action cap.bank")))], host={"keys_taken": ["F5"]})
    case("action-not-declared", "action_key is nil for an id never declared, and remove_action is false.",
         "function on_load() print(tostring(oss.action_key('cap.none'))); "
         "print(tostring(oss.remove_action('cap.none'))) end", out(pr("nil"), pr("false")), tags=["negative"])
    case("action-chat-open", "No action event while the chat line is open, as for the game's own keys.",
         SHOW + f"function on_load() {DECLARE} end", out(act(BANK, key="F6")), [press("F6", NOTHING)],
         host={"api_version": 2, "chat_open": True}, tags=["negative"])
    bad = [
        ("'Cap'", "{label = 'X'}"), ("''", "{label = 'X'}"), (f"'{'a' * 33}'", "{label = 'X'}"),
        ("'a b'", "{label = 'X'}"), ("'ok'", "{}"), ("'ok'", "{label = ''}"), ("'ok'", f"{{label = '{'x' * 41}'}}"),
        ("'ok'", f"{{label = 'X', group = '{'g' * 25}'}}"), ("'ok'", "{label = 'X', key = 'NotAKey'}"),
        ("'ok'", "{label = 'a\\nb'}"), ("'ok'", "{label = 'X', group = 'g\\tg'}"), ("'ok'", "{label = '\\255'}"),
    ]
    src = "function on_load()\n" + "".join(f"  print(tostring(oss.action({i}, {o})))\n" for i, o in bad) + \
          "  print(tostring(oss.action_key('ok')))\nend"
    case("action-bad-arguments", "Bad arguments return false and declare nothing: an id not of 1-32 lower-case "
         "letters, digits, _ . -; a missing, empty or 41-character label; a 25-character group; a key name not in "
         "the key table; a label or group with a control character; a label that is not UTF-8.", src,
         out(*[pr("false")] * len(bad), pr("nil")), tags=["negative"])
    case("action-wrong-type", "As in every function, a wrong argument type is a runtime error: an id that is not "
         "a string.", "function on_load() oss.action(7, {label = 'X'}) end", {"error": "runtime"}, tags=["negative"])
    case("action-wrong-type-opts", "Options that are not a table are a runtime error too.",
         "function on_load() oss.action('ok', 'X') end", {"error": "runtime"}, tags=["negative"])
    case("action-wrong-type-field", "A field of opts, or the id of remove_action or action_key, of the wrong type "
         "is a runtime error, not false.",
         "function g() oss.action('ok', {label = 'X', group = {}}) end\n"
         "function l() oss.action('ok', {label = 5}) end\n"
         "function k() oss.action('ok', {label = 'X', key = 6}) end\n"
         "function r() oss.remove_action(true) end\nfunction q() oss.action_key(7) end",
         NOTHING, [call(n, {"error": "runtime"}) for n in "glkrq"], tags=["negative"])
    case("action-limit", "A pack has at most 32 actions declared at once: the 33rd is false, and a removed one "
         "does not count.",
         "function on_load()\n  for i = 1, 32 do oss.action('a' .. i, {label = 'A' .. i}) end\n"
         "  print(tostring(oss.action('a33', {label = 'A33'})))\n"
         "  print(tostring(oss.action('a1', {label = 'One'})))\n"
         "  oss.remove_action('a2')\n"
         "  print(tostring(oss.action('a33', {label = 'A33'})))\nend",
         out(*[act(f"a{i}", label=f"A{i}", group=None) for i in range(1, 33)], pr("false"),
             act("a1", label="One", group=None), pr("true"), {"remove_action": {"id": "a2"}},
             act("a33", label="A33", group=None), pr("true")), tags=["negative"])
    case("action-binding-cap", "At most 64 saved bindings a pack in a zone (0.19.1): declaring an action, again "
         "included, counts as using its binding; a declared action's binding is never dropped; the one dropped is the "
         "undeclared action's declared longest ago.", CAP_SOURCE, CAP_LOAD)
    return CASES


# The binding cap. 'keep' stays declared throughout; 'old' and 'renewed' are saved early, and 'renewed' is
# declared again just before the cap is passed, so 'old' is the oldest binding of an undeclared action.
CAP_SOURCE = (
    "local function add(id, key) oss.action(id, {label = 'A', key = key}); oss.remove_action(id) end\n"
    "function on_load()\n"
    "  oss.action('keep', {label = 'K', key = 'F1'})\n"
    "  add('old', 'F3'); add('renewed', 'F4')\n"
    "  for i = 1, 61 do add('a' .. i, 'F2') end\n"
    "  oss.action('renewed', {label = 'A'}); oss.remove_action('renewed')\n"
    "  add('a62', 'F2'); add('a63', 'F2')\n"
    "  for _, id in ipairs({'a2', 'renewed', 'a1', 'old'}) do\n"
    "    local key = ({renewed = 'F6', a1 = 'F8'})[id] or 'F7'\n"
    "    oss.action(id, {label = 'A', key = key})\n"
    "    print(id .. ' ' .. tostring(oss.action_key(id)))\n"
    "  end\n"
    "  oss.remove_action('keep'); oss.action('keep', {label = 'K', key = 'F9'})\n"
    "  print('keep ' .. tostring(oss.action_key('keep')))\n"
    "end"
)


def _cap_load():
    def added(id, key):
        return [act(id, label="A", group=None, key=key), {"remove_action": {"id": id}}]

    effects = [act("keep", label="K", group=None, key="F1")]
    effects += added("old", "F3") + added("renewed", "F4")
    for i in range(1, 62):
        effects += added(f"a{i}", "F2")
    effects += added("renewed", "F4")  # declared again: its saved F4, and now the newest
    effects += added("a62", "F2")  # the 65th binding: 'old' is dropped ('keep' is declared, so never)
    effects += added("a63", "F2")  # and again: 'a1' is dropped
    # a2 kept F2; renewed kept F4 (F6 suggested); a1 lost F2 and takes its suggestion F8; old lost F3 and takes
    # its suggestion F7. a1 is declared before old, so no binding saved in these readings can push it out first: a
    # client whose cap is 65, or one that dropped keep instead of a1, still holds a1's F2, which a2 now has, so a1
    # reads nil. Then 'keep', removed and declared again suggesting F9, comes back on F1: its binding was never
    # dropped while it was declared; a client that ignored that gives keep F9.
    for id, key in (("a2", "F2"), ("renewed", "F4"), ("a1", "F8"), ("old", "F7")):
        effects += [act(id, label="A", group=None, key=key), pr(f"{id} {key}")]
    effects += [{"remove_action": {"id": "keep"}}, act("keep", label="K", group=None, key="F1"), pr("keep F1")]
    return out(*effects)


CAP_LOAD = _cap_load()


def document():
    return {"$schema": "../../schema/vectors.schema.json", "spec": "lua-client-api", "spec_version": SPEC_VERSION,
            "description": "Pack actions in the player's key map (0.19.0): oss.action, oss.remove_action, "
                           "oss.action_key, the action and rebind events, binding a suggested key, and the player winning a key.",
            "cases": build()}


def outputs():
    return {OUT: json.dumps(document(), indent=2, ensure_ascii=False) + "\n"}


if __name__ == "__main__":
    sys.exit(genargs.run(outputs, "gen_lua_client_actions.py"))
