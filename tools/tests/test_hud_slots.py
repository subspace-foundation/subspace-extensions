"""The hud_slots reference resolver, against hand-worked numbers, and its vectors.

    python -m unittest discover -s tools/tests -v
"""

from __future__ import annotations

import copy
import json
import sys
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "tools"))

import gen_hud_slots_vectors as gen  # noqa: E402
from hud_slots import SLOTS, Rect, resolve  # noqa: E402


def run(**state) -> dict:
    """One state on the generator's 1280 x 800 classic HUD."""
    full = {"pack_slots": None, "packs_on": True, "pins": {}, "claims": [], "panels": []}
    full.update(state)
    inp = {"screen": gen.SCREEN, "classic": gen.CLASSIC, "refs": gen.REFS, "states": [full]}
    return resolve(copy.deepcopy(inp))["results"][0]


def rect(slot: dict) -> tuple[int, int, int, int]:
    return slot["x"], slot["y"], slot["w"], slot["h"]


class Owners(unittest.TestCase):
    def test_owner_order(self):
        A, S, Z = "example.a", "example.style", "example.zone"
        r = run(claims=[gen.take(A, "chat", "pack"), gen.take(S, "chat", "style"), gen.take(Z, "chat", "required")])
        self.assertEqual(r["slots"]["chat"]["pack"], Z)
        self.assertEqual([c.get("why") for c in r["claims"]], ["zone_pack", "zone_pack", None])
        r = run(claims=[gen.take(A, "chat", "pack"), gen.take(S, "chat", "style")])
        self.assertEqual([c.get("why") for c in r["claims"]], ["style", None])
        r = run(pins={"chat": {}}, claims=[gen.take(Z, "chat", "required")])
        self.assertEqual(r["slots"]["chat"]["by"], "player")
        self.assertEqual(r["claims"][0]["why"], "player")

    def test_player_off_and_panels(self):
        Z = "example.zone"
        r = run(packs_on=False, pack_slots=0, claims=[gen.take(Z, "radar", "required")],
                panels=[gen.panel(Z, "p", 100, 40, gen.at("tl", 0, 140))])
        self.assertEqual(r["claims"][0], {"pack": Z, "name": "radar", "got": False, "why": "player_off"})
        self.assertEqual(r["slots"]["radar"]["by"], "classic")
        self.assertEqual(r["slots"][f"{Z}:p"]["by"], "pack")  # a panel is outside both
        self.assertTrue(r["slots"][f"{Z}:p"]["shown"])

    def test_pin_before_player_off(self):
        r = run(packs_on=False, pins={"radar": {}}, claims=[gen.take("example.a", "radar"), gen.take("example.a", "chat")])
        self.assertEqual([c["why"] for c in r["claims"]], ["player", "player_off"])

    def test_zone_rule_bits_are_table_order(self):
        for bit, name in enumerate(SLOTS):
            r = run(pack_slots=0x03FF & ~(1 << bit), claims=[gen.take("example.a", n) for n in SLOTS])
            lost = [c["name"] for c in r["claims"] if not c["got"]]
            self.assertEqual(lost, [name])


class Geometry(unittest.TestCase):
    def test_anchors(self):
        # effects is 104 x 80 on a 1280 x 800 screen.
        want = {
            "tl": (0, 0), "tc": (588, 0), "tr": (1176, 0),
            "ml": (0, 360), "mc": (588, 360), "mr": (1176, 360),
            "bl": (0, 720), "bc": (588, 720), "br": (1176, 720),
        }
        for a, (x, y) in want.items():
            r = run(claims=[gen.take("example.a", "effects", place=gen.at(a, 3, -2))])
            got = r["slots"]["effects"]
            self.assertEqual((got["x"], got["y"]), (min(max(x + 3, 0), 1176), min(max(y - 2, 0), 720)), a)

    def test_resize_keeps_home(self):
        r = run(claims=[gen.take("example.a", "energy_bar", size={"half": 120})])
        self.assertEqual(rect(r["slots"]["energy_bar"]), (520, 0, 240, 28))
        r = run(pins={"radar": {"size": {"side": 300}}})
        self.assertEqual(rect(r["slots"]["radar"]), (974, 494, 300, 300))  # bottom right stays at 1274, 794
        r = run(pins={"chat": {"size": {"lines": 3, "width": 400}}})
        self.assertEqual(rect(r["slots"]["chat"]), (0, 764, 400, 36))
        r = run(pins={"items": {"row": True}})
        self.assertEqual(rect(r["slots"]["items"]), (0, 411, 175, 26))  # centred on 424, its classic middle

    def test_scale(self):
        # 96 x 36 at 2 is 192 x 72, its top right staying at 1276, 26.
        r = run(pins={"status": {"size": {"scale": 2}}})
        self.assertEqual(rect(r["slots"]["status"]), (1084, 26, 192, 72))
        # Kept within 1-4: 184 x 12 at 4 is 736 x 48, centred on 640, 358.
        r = run(pins={"centre_note": {"size": {"scale": 9}}})
        self.assertEqual(rect(r["slots"]["centre_note"]), (272, 334, 736, 48))
        r = run(pins={"centre_note": {"size": {"scale": -3}}})
        self.assertEqual(rect(r["slots"]["centre_note"]), (548, 352, 184, 12))
        # The turned item column, 175 x 26, fits 1280 x 800 at 4 (700 x 104);
        # the column, 26 x 175, only at 4 too (104 x 700).
        r = run(pins={"items": {"row": True, "size": {"scale": 4}}})
        self.assertEqual(rect(r["slots"]["items"]), (0, 372, 700, 104))  # centred on 424
        # On a 600 x 800 HUD the turned row fits only at 3 (525 x 78).
        inp = {"screen": {"w": 600, "h": 800}, "classic": gen.CLASSIC, "states": [
            {"pack_slots": None, "packs_on": True, "pins": {"items": {"row": True, "size": {"scale": 4}}}, "claims": [], "panels": []}]}
        r = resolve(copy.deepcopy(inp))["results"][0]
        self.assertEqual(rect(r["slots"]["items"]), (0, 385, 525, 78))
        # The energy bar has a size field of its own: scale is ignored.
        r = run(pins={"energy_bar": {"size": {"scale": 2}}})
        self.assertEqual(rect(r["slots"]["energy_bar"]), (400, 0, 480, 28))

    def test_refs_follow(self):
        r = run(claims=[gen.take("example.a", "radar", place=gen.at("tr", 0, 30))])
        self.assertEqual(r["refs"]["radar"], [1068, 30])
        self.assertEqual(r["refs"]["radar_text"], [1168, 14])  # still 112 left of and 16 above the top right
        self.assertEqual(r["refs"]["center"], [640, 400])

    def test_requested_places_are_not_moved(self):
        r = run(claims=[gen.take("example.a", "effects", place=gen.at("tc"))])
        self.assertEqual(rect(r["slots"]["effects"]), (588, 0, 104, 80))  # over the energy bar, as asked


class Events(unittest.TestCase):
    def test_sequence(self):
        A, B, Z = "example.a", "example.b", "example.zone"
        states = [
            {"claims": [gen.take(A, "status"), gen.take(B, "status")]},
            {"claims": [gen.take(A, "status"), gen.take(B, "status"), gen.take(Z, "status", "required")]},
            {"pins": {"status": {}}, "claims": [gen.take(A, "status"), gen.take(B, "status"), gen.take(Z, "status", "required")]},
            {"claims": [gen.take(B, "status")]},
        ]
        full = [{"pack_slots": None, "packs_on": True, "pins": {}, "claims": [], "panels": [], **st} for st in states]
        res = resolve(copy.deepcopy({"screen": gen.SCREEN, "classic": gen.CLASSIC, "states": full}))["results"]
        self.assertNotIn("events", res[0])
        self.assertEqual(res[1]["events"], [{"pack": A, "name": "status", "kind": "lost", "why": "zone_pack"}])
        # B stays lost (earlier, then zone_pack, then player): no event for it.
        self.assertEqual(res[2]["events"], [{"pack": Z, "name": "status", "kind": "lost", "why": "player"}])
        self.assertEqual(res[2]["claims"][1], {"pack": B, "name": "status", "got": False, "why": "player"})
        # A and Z went away; B now gets it.
        self.assertEqual(res[3]["events"], [{"pack": B, "name": "status", "kind": "got"}])


class Panels(unittest.TestCase):
    def test_slide_tie_goes_left(self):
        # 200 wide at the top centre starts at 540, over the bar (400-880): 884 and 196
        # are both 344 away, and the lower one wins.
        r = run(panels=[gen.panel("example.a", "p", 200, 40, gen.at("tc"))])
        self.assertEqual(rect(r["slots"]["example.a:p"]), (196, 0, 200, 40))

    def test_corner_slides_down_with_gap(self):
        r = run(panels=[gen.panel("example.a", "p", 120, 40, gen.at("tr"))])
        self.assertEqual(rect(r["slots"]["example.a:p"]), (1160, 148, 120, 40))  # effects end at 144, plus 4

    def test_corner_stack(self):
        r = run(panels=[gen.panel("example.a", "p", 1280, 30, gen.at("tc")), gen.panel("example.b", "p", 1280, 30, gen.at("tc"))])
        self.assertEqual(rect(r["slots"]["example.a:p"]), (0, 0, 1280, 30))
        self.assertEqual(rect(r["slots"]["example.b:p"]), (0, 34, 1280, 30))

    def test_stack_sides(self):
        # 200 x 800 at tl covers the whole height: no place along y, and along x the
        # only gap (880-1062) is 182 wide, so it stacks at the top left.
        r = run(panels=[gen.panel("example.a", "p", 200, 800, gen.at("tl", 50, 0))])
        self.assertEqual(rect(r["slots"]["example.a:p"]), (0, 0, 200, 800))
        # At mr, 500 tall always meets the effects (64-144) or the radar (582-794):
        # it stacks top right, and the next 200-tall one 4 past it, at 504.
        r = run(pins={"weapons": {"hidden": True}}, panels=[
            gen.panel("example.a", "p", 120, 500, gen.at("mr")),
            gen.panel("example.b", "p", 120, 200, gen.at("mr"))])
        self.assertEqual(rect(r["slots"]["example.a:p"]), (1160, 0, 120, 500))
        self.assertEqual(rect(r["slots"]["example.b:p"]), (1160, 504, 120, 200))

    def test_corner_falls_back_to_x(self):
        # 300 x 560 at bl always meets the items column (337-512) along y; along x
        # it clears the chat (to 640) at 644, but that meets the centre note
        # (548-732), so 736.
        r = run(panels=[gen.panel("example.a", "p", 300, 560, gen.at("bl"))])
        self.assertEqual(rect(r["slots"]["example.a:p"]), (736, 240, 300, 560))

    def test_odd_centre(self):
        r = run(pins={"energy_bar": {"hidden": True}}, panels=[gen.panel("example.a", "p", 201, 31, gen.at("tc"))])
        self.assertEqual(rect(r["slots"]["example.a:p"]), (539, 0, 201, 31))
        r = run(pins={"chat": {"size": {"width": 401, "lines": 5}}, "energy_bar": {"size": {"half": 101}}})
        self.assertEqual(rect(r["slots"]["chat"]), (0, 740, 401, 60))
        self.assertEqual(rect(r["slots"]["energy_bar"]), (539, 0, 202, 28))  # centre 640 - 101
        self.assertEqual(r["refs"]["energy_below"], [640, 28])

    def test_pin_without_place_is_not_moved(self):
        r = run(pins={"example.a:p": {"size": {"w": 200, "h": 40}}},
                panels=[gen.panel("example.a", "p", 120, 40, gen.at("tc"), hi=(240, 80))])
        self.assertEqual(rect(r["slots"]["example.a:p"]), (540, 0, 200, 40))  # over the bar, as pinned

    def test_pin_is_never_moved(self):
        pin = {"place": gen.at("tc")}
        r = run(pins={"example.a:p": pin}, panels=[gen.panel("example.a", "p", 120, 40, gen.at("tl", 0, 140))])
        self.assertEqual(rect(r["slots"]["example.a:p"]), (580, 0, 120, 40))
        self.assertEqual(r["slots"]["example.a:p"]["by"], "player")


# The cases whose panels find no free place and go to a corner stack.
STACKED = ("panel-corner-stack", "panel-bottom-stack", "panel-bigger-than-screen", "panel-stack-left", "panel-stack-right")


class Invariants(unittest.TestCase):
    """What every vector's result must satisfy."""

    def test_every_result(self):
        for case in gen.cases():
            inp = case["input"]
            sw, sh = inp["screen"]["w"], inp["screen"]["h"]
            for i, (state, res) in enumerate(zip(inp["states"], case["expect"]["ok"]["results"])):
                with self.subTest(case=case["id"], state=i):
                    slots = res["slots"]
                    self.assertEqual([n for n in slots if ":" not in n], list(SLOTS))
                    for s in slots.values():
                        self.assertTrue(0 <= s["x"] and s["x"] + s["w"] <= sw and 0 <= s["y"] and s["y"] + s["h"] <= sh)
                    # A panel the pack placed overlaps nothing shown, unless every edge
                    # place was taken and it went to a corner stack.
                    shown = [(n, Rect(*rect(s))) for n, s in slots.items() if s["shown"]]
                    for n, s in slots.items():
                        if ":" not in n or s["by"] != "pack":
                            continue
                        mine = Rect(*rect(s))
                        hits = [m for m, o in shown if m != n and mine.overlaps(o)]
                        if hits:
                            self.assertIn(case["id"], STACKED, f"{n} overlaps {hits}")
                            self.assertIn(s["x"], (0, sw - s["w"]), f"{n} is stacked off its corner")
                    # The members each slot carries, as the hud_slots result table says.
                    for n, s in slots.items():
                        if ":" in n:
                            self.assertIn("pack", s, n)  # a panel always names its pack
                            self.assertNotIn("draw", s, n)
                        elif s["by"] == "pack":
                            self.assertIn("pack", s, n)
                            self.assertIn("draw", s, n)
                        else:
                            self.assertNotIn("pack", s, n)
                            self.assertNotIn("draw", s, n)
                    # Each claim appears once, in order, with a why exactly when it lost.
                    self.assertEqual([(c["pack"], c["name"]) for c in res["claims"]], [(c["pack"], c["name"]) for c in state["claims"]])
                    for c in res["claims"]:
                        self.assertEqual("why" in c, not c["got"])

    def test_case_count_and_ids(self):
        ids = [c["id"] for c in gen.cases()]
        self.assertGreaterEqual(len(ids), 30)
        self.assertEqual(len(ids), len(set(ids)))

    def test_vectors_are_up_to_date(self):
        for name, text in gen.render().items():
            path = gen.OUT / name
            self.assertTrue(path.exists(), f"{name} is missing: run python3 tools/gen_hud_slots_vectors.py")
            self.assertEqual(path.read_text(encoding="utf-8"), text, f"{name} is out of date: run python3 tools/gen_hud_slots_vectors.py")
            json.loads(text)


if __name__ == "__main__":
    unittest.main()
