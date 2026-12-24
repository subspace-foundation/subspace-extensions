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
        # holds the key, and no key ever has two actions.
        for cid, c in self.cases.items():
            ok = c["expect"]["ok"]
            if "error" in ok["load"]:
                continue
            bound = {}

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
                    # As for the game's own keys, nothing fires while the chat line is open.
                    chat = c["input"]["host"].get("chat_open")
                    want = [{"print": f"action {holder[0]}"}] if holder and not chat else []
                    self.assertEqual(outcome, {"values": [], "effects": want}, f"{cid}: press {step['data']}")
                elif step.get("game") == "rebind":
                    d = step["data"]
                    host = c["input"]["host"]
                    if outcome["effects"]:
                        self.assertNotIn(d["key"], set(host["reserved_keys"]) | ALWAYS_REFUSED
                                         | set(host.get("keys_taken", [])), f"{cid}: rebound to a refused key")
                        self.assertEqual(outcome["effects"],
                                         [{"print": f"rebind {d['id']}" + (f" {d['key']}" if d["key"] else "")}])
                        bound[d["id"]] = d["key"]
                    else:
                        host = c["input"]["host"]
                        self.assertTrue(d["key"] in set(host["reserved_keys"]) | set(host.get("keys_taken", []))
                                        or bound.get(d["id"]) == d["key"], cid)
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
        self.assertEqual(sum(1 for e in lim if "action" in e), 33)  # 32 declared, then a1 updated
        self.assertEqual(lim[32], {"print": "false"})

    def test_page(self):
        page = (REPO / "spec" / "lua-client-api.md").read_text(encoding="utf-8")
        self.assertIn(f"version: {gen.SPEC_VERSION}\n", page)
        self.assertIn("### Actions", page)
        for name in ("oss.action(id, opts)", "oss.remove_action(id)", "oss.action_key(id)", '"game": "press"',
                     '"game": "rebind"', "`keys_taken`", "`action_keys`"):
            self.assertIn(name, page)


if __name__ == "__main__":
    unittest.main()
