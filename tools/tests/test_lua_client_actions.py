"""lua-client-api 0.19.0's action vectors are up to date and agree with the page's binding rules.

There is no Lua runner here, so each case is replayed through a small model of the rules, written apart from the
generator: what a press fires follows from the bindings the effects and rebinds give.

    python -m unittest discover -s tools/tests -v
"""

import sys
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "tools"))

import gen_lua_client_actions as gen  # noqa: E402

ALWAYS_REFUSED = {"Esc", "Enter", "Tab", "Shift", "Ctrl", "Alt"}


def effects(outcome):
    return outcome.get("effects", []) if isinstance(outcome, dict) else []


class Actions(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cases = {c["id"]: c for c in gen.document()["cases"]}

    def test_up_to_date(self):
        for path, text in gen.outputs().items():
            self.assertEqual(path.read_text(encoding="utf-8"), text,
                             f"{path.name} is out of date: run python3 tools/gen_lua_client_actions.py")

    def test_never_bound_to_a_refused_or_taken_key(self):
        for cid, c in self.cases.items():
            host = c["input"]["host"]
            refused = set(host["reserved_keys"]) | ALWAYS_REFUSED
            taken = set(host.get("keys_taken", []))
            outcomes = [c["expect"]["ok"]["load"]] + c["expect"]["ok"]["steps"]
            for o in outcomes:
                for e in effects(o):
                    if "action" in e and e["action"]["key"] is not None:
                        self.assertNotIn(e["action"]["key"], refused | taken, cid)

    def test_replay(self):
        # Bindings follow the effects and the rebinds that were delivered; a press fires exactly the action that
        # holds the key, unless chat or a field has focus; and no key ever has two actions.
        for cid, c in self.cases.items():
            ok = c["expect"]["ok"]
            if "error" in ok["load"]:
                continue
            host = c["input"]["host"]
            refused = set(host["reserved_keys"]) | ALWAYS_REFUSED
            taken = set(host.get("keys_taken", []))
            bound = {}
            focus = False

            def apply(outcome):
                for e in effects(outcome):
                    if "action" in e:
                        a = e["action"]
                        if a["id"] in bound:  # declared again: an update keeps the binding, bound or not
                            self.assertEqual(a["key"], bound[a["id"]], f"{cid}: an update changed the key")
                        bound[a["id"]] = a["key"]
                    elif "remove_action" in e:
                        bound.pop(e["remove_action"]["id"])
                held = [k for k in bound.values() if k is not None]
                self.assertEqual(len(held), len(set(held)), f"{cid}: a key with two actions")

            apply(ok["load"])
            for step, outcome in zip(c["input"]["steps"], ok["steps"]):
                if step.get("game") == "press":
                    holder = [i for i, k in bound.items() if k == step["data"]["key"]]
                    # As for the game's own keys, nothing fires while the chat line is open or a field has focus.
                    blocked = host.get("chat_open") or focus
                    prints = [e for e in effects(outcome) if "print" in e and e["print"].startswith("action ")]
                    fired = bool(holder) and not blocked
                    if c["input"]["source"].startswith(gen.SHOW):  # a handler that prints each event
                        want = [{"print": f"action {holder[0]}"}] if fired else []
                        self.assertEqual(prints, want, f"{cid}: press {step['data']}")
                    if not fired:
                        self.assertEqual(outcome, {"values": [], "effects": []}, f"{cid}: press {step['data']}")
                elif step.get("game") == "rebind":
                    d = step["data"]
                    if outcome["effects"]:
                        # Never onto a refused key or one a holder other than an action has; another action
                        # that held it loses it, and is told first.
                        self.assertNotIn(d["key"], refused | taken, f"{cid}: rebound to a refused key")
                        loser = [i for i, k in bound.items() if k == d["key"] and d["key"] is not None and i != d["id"]]
                        want = [{"print": f"rebind {i}"} for i in loser]
                        want.append({"print": f"rebind {d['id']}" + (f" {d['key']}" if d["key"] else "")})
                        self.assertEqual(outcome["effects"], want, cid)
                        for i in loser:
                            bound[i] = None
                        bound[d["id"]] = d["key"]
                    else:
                        self.assertTrue(d["key"] in refused | taken or bound.get(d["id"]) == d["key"], cid)
                elif step.get("game") == "key_taken":
                    # The player wins: the action holding the key is unbound and told so.
                    key = step["data"]["key"]
                    loser = [i for i, k in bound.items() if k == key]
                    self.assertEqual(outcome["effects"], [{"print": f"rebind {i}"} for i in loser], cid)
                    for i in loser:
                        bound[i] = None
                    taken.add(key)
                elif step.get("game") == "focus":
                    focus = bool(outcome["effects"]) and step["data"]["id"] is not None
                elif "reload" in step:
                    bound.clear()  # a reloaded pack's actions are gone and their keys free
                    apply(outcome)
                else:
                    apply(outcome)

    def test_saved_binding_wins(self):
        for cid in ("action-saved-wins", "action-saved-unbound-wins"):
            c = self.cases[cid]
            saved = c["input"]["host"]["action_keys"][gen.BANK]
            first = next(e["action"] for e in c["expect"]["ok"]["load"]["effects"] if "action" in e)
            self.assertEqual(first["key"], saved, cid)
            self.assertIn("key = 'F6'", c["input"]["source"], cid)

    def test_refusals_declare_nothing(self):
        bad = self.cases["action-bad-arguments"]["expect"]["ok"]["load"]["effects"]
        self.assertTrue(all("print" in e for e in bad))
        self.assertEqual(bad[-1], {"print": "nil"})
        self.assertTrue(all(e == {"print": "false"} for e in bad[:-1]))
        lim = self.cases["action-limit"]["expect"]["ok"]["load"]["effects"]
        self.assertEqual(sum(1 for e in lim if "action" in e), 34)  # 32 declared, a1 updated, a33 after a removal
        self.assertEqual(lim[32], {"print": "false"})
        self.assertEqual(lim[-3:], [{"remove_action": {"id": "a2"}}, gen.act("a33", label="A33", group=None),
                                    {"print": "true"}])

    def test_wrong_types_are_runtime(self):
        # A wrong type is a runtime error, never false; a right-typed value out of range is false.
        for cid in ("action-wrong-type", "action-wrong-type-opts"):
            self.assertEqual(self.cases[cid]["expect"]["ok"]["load"], {"error": "runtime"}, cid)
        steps = self.cases["action-wrong-type-field"]["expect"]["ok"]["steps"]
        self.assertEqual(steps, [{"error": "runtime"}] * 5)

    def test_action_keys_are_refused_to_packs(self):
        ok = self.cases["action-key-refused-to-bind-key"]["expect"]["ok"]["load"]["effects"]
        self.assertEqual(ok[1:], [{"print": "false"}, {"print": "false"}])

    def test_press_counts_as_a_bound_key(self):
        chat = self.cases["action-press-allows-chat-input"]["expect"]["ok"]["steps"][0]
        self.assertEqual(chat, {"values": [], "effects": [{"chat_input": {"text": ":pal:"}}]})
        cap = self.cases["action-press-allows-capture"]["expect"]["ok"]["steps"][0]
        self.assertEqual(cap["effects"][0], {"capture_keys": {}})
        foc = self.cases["action-press-allows-focus"]["expect"]["ok"]["steps"]
        self.assertFalse(foc[0]["effects"][0]["ui"]["focused"])
        self.assertTrue(foc[2]["effects"][0]["ui"]["focused"])

    def test_binding_cap(self):
        # Replays the cap independently: bindings kept in order of last declaration, at most 64, never dropping one
        # whose action is declared; then the final declarations must find exactly the bindings that survived.
        effects = self.cases["action-binding-cap"]["expect"]["ok"]["load"]["effects"]
        saved, declared = {}, set()  # id -> key, in order of last declaration (dict order)
        for e in effects:
            if "action" in e:
                a = e["action"]
                if a["id"] not in declared and a["id"] in saved:
                    # A fresh declaration finds its surviving binding, unless a declared action holds that key.
                    held = {saved.get(i) for i in declared}
                    want = None if saved[a["id"]] in held else saved[a["id"]]
                    self.assertEqual(a["key"], want, f"{a['id']}: its saved binding")
                declared.add(a["id"])
                if a["key"] is not None:
                    saved.pop(a["id"], None)
                    saved[a["id"]] = a["key"]
                elif a["id"] in saved:
                    saved[a["id"]] = saved.pop(a["id"])
                while len(saved) > 64:
                    victim = next(i for i in saved if i not in declared)
                    del saved[victim]
            elif "remove_action" in e:
                declared.discard(e["remove_action"]["id"])
        self.assertLessEqual(len(saved), 64)
        prints = [e["print"] for e in effects if "print" in e]
        self.assertEqual(prints, ["a2 F2", "renewed F4", "a1 F8", "old F7", "keep F1"])
        # 'old' and 'a1' were dropped, so they take their new suggestions, not F3 and F2; 'keep', declared while
        # the cap was passed, kept its binding, so declared again suggesting F9 it comes back on F1.
        source = self.cases["action-binding-cap"]["input"]["source"]
        self.assertIn("oss.remove_action('keep'); oss.action('keep', {label = 'K', key = 'F9'})", source)
        self.assertIn("a1 = 'F8'", source)

    def test_page(self):
        page = (REPO / "spec" / "lua-client-api.md").read_text(encoding="utf-8")
        self.assertIn(f"- **{gen.SPEC_VERSION}**", page, "the vectors' version is one of the page's")
        page_version = tuple(int(n) for n in page.split("\nversion: ", 1)[1].split("\n", 1)[0].split("."))
        self.assertGreaterEqual(page_version, tuple(int(n) for n in gen.SPEC_VERSION.split(".")))
        self.assertIn("### Actions", page)
        for name in ("oss.action(id, opts)", "oss.remove_action(id)", "oss.action_key(id)", '"game": "press"',
                     '"game": "rebind"', '"game": "key_taken"', "`keys_taken`", "`action_keys`"):
            self.assertIn(name, page)


if __name__ == "__main__":
    unittest.main()
