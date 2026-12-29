#!/usr/bin/env python3
"""Write conformance/vectors/lua-client-api/hud-slots.json from hud_slots.py.

    python3 tools/gen_hud_slots_vectors.py [--check]

Each case's input is written here by hand; its expected result is what the
reference resolver gives. tests/test_hud_slots.py checks the resolver against
numbers worked out by hand and checks that the file is up to date.
"""

from __future__ import annotations

import copy
import json
from pathlib import Path

from hud_slots import resolve
import sys
import genargs  # noqa: E402

REPO = Path(__file__).resolve().parents[1]
OUT = REPO / "conformance" / "vectors" / "lua-client-api"
NAME = "hud-slots.json"
SPEC_VERSION = "0.21.0"

# A 1280 x 800 HUD laid out as the classic HUD lays it out (a 1920 x 1200
# window at UI scale 1.5): the energy bar 480 across at the top centre, the
# item column down the left from 337, the weapon column down the right, a
# 212-unit radar 6 from the bottom right, the player list at the top left, and
# seven chat lines of 12 at the bottom left.
SCREEN = {"w": 1280, "h": 800}
CLASSIC = {
    "energy_bar": {"x": 400, "y": 0, "w": 480, "h": 28},
    "energy_number": {"x": 1216, "y": 0, "w": 64, "h": 24},
    "effects": {"x": 1176, "y": 64, "w": 104, "h": 80},
    "status": {"x": 1180, "y": 26, "w": 96, "h": 36},
    "items": {"x": 0, "y": 337, "w": 26, "h": 175},
    "weapons": {"x": 1254, "y": 337, "w": 26, "h": 150},
    "radar": {"x": 1062, "y": 582, "w": 212, "h": 212, "text": [-112, -16]},
    "stat_box": {"x": 0, "y": 0, "w": 180, "h": 120},
    "chat": {"x": 0, "y": 716, "w": 640, "h": 84, "line": 12},
    "centre_note": {"x": 548, "y": 352, "w": 184, "h": 12},
}
REFS = [
    "top_left",
    "center",
    "bottom_right",
    "stat_box",
    "specials_top",
    "specials_bottom",
    "energy_below",
    "chat_top",
    "radar",
    "radar_text",
    "weapons_top",
    "weapons_bottom",
]
SECTION = "hud-slots-api-2"
PANELS = "pack-panels"
OP_SECTION = "the-hud_slots-operation"


def at(anchor: str, dx: int = 0, dy: int = 0) -> dict:
    return {"anchor": anchor, "dx": dx, "dy": dy}


def take(pack: str, name: str, rank: str = "pack", draw: str = "classic", **how) -> dict:
    return {"pack": pack, "rank": rank, "name": name, "how": {"draw": draw, **how}}


def panel(pack: str, name: str, w: int, h: int, where: dict, frame: str | None = None, lo=None, hi=None) -> dict:
    p = {"pack": pack, "name": name, "size": {"w": w, "h": h}, "place": where}
    if lo:
        p["min"] = {"w": lo[0], "h": lo[1]}
    if hi:
        p["max"] = {"w": hi[0], "h": hi[1]}
    if frame:
        p["frame"] = frame
    return p


def st(**kw) -> dict:
    state = {"pack_slots": None, "packs_on": True, "pins": {}, "claims": [], "panels": []}
    state.update(kw)
    return state


def case(cid: str, desc: str, states: list[dict], section: str = SECTION, refs: bool = False, screen=None, classic=None) -> dict:
    inp = {"screen": screen or SCREEN, "classic": classic or CLASSIC}
    if refs:
        inp["refs"] = REFS
    inp["states"] = states
    inp = copy.deepcopy(inp)
    return {
        "id": cid,
        "description": desc,
        "section": section,
        "op": "hud_slots",
        "input": inp,
        "expect": {"ok": resolve(inp)},
    }


A, B, C, S, Z = "example.hud-a", "example.hud-b", "example.hud-c", "example.style-1", "example.zone-hud"


def cases() -> list[dict]:
    out = [
        case("classic", "No pins, claims or panels: every slot is classic, where the client draws it, with its refs.", [st()], section=OP_SECTION, refs=True),
        case("pack-takes-slot-own", "A pack takes the radar to draw it itself: it gets it, and the slot keeps its classic rect.", [st(claims=[take(A, "radar", draw="own")])], refs=True),
        case("pack-hides-slot", "A pack hides the status lines: the slot is not shown and keeps its rect.", [st(claims=[take(A, "status", draw="hidden")])]),
        case("rank-required-beats-style", "A zone-required pack beats the picked style, whichever asked first.", [st(claims=[take(S, "status", "style", "hidden"), take(Z, "status", "required", "own")])]),
        case("rank-style-beats-pack", "The picked style beats another pack that asked first.", [st(claims=[take(A, "effects", "pack", "own"), take(S, "effects", "style", "own")])]),
        case("rank-earlier-pack-wins", "Of two packs of the same rank, the one that asked earlier (in load order) gets the slot.", [st(claims=[take(A, "chat", "pack", "hidden"), take(B, "chat", "pack", "own")])]),
        case("rank-required-earlier-wins", "Of two zone-required packs, the earlier one gets the slot; the later is told zone_pack.", [st(claims=[take(Z, "centre_note", "required", "own"), take(A, "centre_note", "required", "own")])]),
        case("player-beats-required", "The player's pin beats a zone-required pack, which is told player.", [st(pins={"status": {"place": at("tl", 200, 0)}}, claims=[take(Z, "status", "required", "own")])]),
        case("player-pin-with-packs-off", "A request for a slot the player pinned is told player, even with \"Let packs change my HUD\" off; one for an unpinned slot is told player_off.", [st(packs_on=False, pins={"radar": {}}, claims=[take(A, "radar", draw="own"), take(A, "chat", draw="own")])]),
        case("player-hides-slot", "The player hides the energy number: no pack can take it back.", [st(pins={"energy_number": {"hidden": True}}, claims=[take(S, "energy_number", "style", "own")])]),
        case("player-off", "With \"Let packs change my HUD\" off, every claim, required ones too, loses with player_off.", [st(packs_on=False, claims=[take(Z, "radar", "required", "own"), take(S, "chat", "style", "own"), take(A, "status", "pack", "hidden")])]),
        case("zone-rule", "HUD_POLICY leaves the radar out of pack_slots: a claim on it loses with zone_rule, a claim on chat gets it.", [st(pack_slots=0x03BF, claims=[take(A, "radar", draw="own"), take(A, "chat", draw="hidden")])]),
        case("zone-rule-binds-required", "pack_slots binds a zone-required pack too.", [st(pack_slots=0x0000, claims=[take(Z, "energy_bar", "required", "own")])]),
        case("zone-rule-reserved-bits", "Bits 10-15 of pack_slots are reserved: 0xFC00 allows no slot, 0xFFFF allows all.", [st(pack_slots=0xFC00, claims=[take(A, "items", draw="hidden")]), st(pack_slots=0xFFFF, claims=[take(A, "items", draw="hidden")])]),
        case("zone-rule-player-unaffected", "pack_slots never binds the player: a pin on a slot left out still applies.", [st(pack_slots=0x0000, pins={"radar": {"place": at("bl", 0, 0)}})], refs=True),
        case("clamp-right-bottom", "A place past the bottom right is clamped so the slot stays on screen.", [st(claims=[take(A, "effects", place=at("br", 500, 500))])]),
        case("clamp-left-top", "A place past the top left is clamped so the slot stays on screen.", [st(claims=[take(A, "effects", place=at("tl", -1000, -1000))])]),
        case("clamp-player-pin", "The player's pin is kept on screen too.", [st(pins={"centre_note": {"place": at("mr", 400, 0)}})]),
    ]
    for a, dx, dy in (("tl", 8, 8), ("tc", 0, 8), ("tr", -8, 8), ("ml", 8, 0), ("mc", 0, 0), ("mr", -8, 0), ("bl", 8, -8), ("bc", 0, -8), ("br", -8, -8)):
        out.append(case(f"anchor-{a}", f"The effects slot placed at anchor {a} with dx {dx}, dy {dy}.", [st(claims=[take(A, "effects", place=at(a, dx, dy))])]))
    out += [
        case("resize-energy-half", "The energy bar at half 120: 240 across, still centred on its classic place.", [st(claims=[take(A, "energy_bar", size={"half": 120})])], refs=True),
        case("resize-energy-limits", "half is kept within 80-240: 40 gives 80, 300 gives 240.", [st(claims=[take(A, "energy_bar", size={"half": 40})]), st(claims=[take(A, "energy_bar", size={"half": 300})])]),
        case("resize-radar-side", "The radar side within 64 to 1.5 times classic (318): 300 as asked, 32 gives 64, 400 gives 318; it stays in its corner.", [st(pins={"radar": {"size": {"side": 300}}}), st(pins={"radar": {"size": {"side": 32}}}), st(pins={"radar": {"size": {"side": 400}}})], refs=True),
        case("resize-chat", "Chat at 3 lines and 400 across stays at the bottom left; lines within 1-16 and width within 160 and the screen.", [st(pins={"chat": {"size": {"lines": 3, "width": 400}}}), st(pins={"chat": {"size": {"lines": 30, "width": 100}}}), st(pins={"chat": {"size": {"lines": 0, "width": 2000}}})], refs=True),
        case("resize-ignored", "Size fields the slot does not have in the table are ignored.", [st(claims=[take(A, "stat_box", size={"half": 100, "side": 100, "lines": 2})])]),
        case("resize-scale-status", "The status part at scale 2 is twice its classic size, 192 x 72, about its top-right home; scale 1 is its classic rect.", [st(pins={"status": {"size": {"scale": 2}}}), st(pins={"status": {"size": {"scale": 1}}})]),
        case("resize-scale-limits", "scale is kept within 1-4: 9 gives 4 and 0 gives 1, the kill notice staying centred on its classic middle.", [st(pins={"centre_note": {"size": {"scale": 9}}}), st(pins={"centre_note": {"size": {"scale": 0}}})]),
        case("resize-scale-fits-screen", "A long player list, 300 tall, asked for scale 4 gets 2: at 3 or 4 it would be taller than the HUD's 800.", [st(pins={"stat_box": {"size": {"scale": 4}}})], refs=True, classic={**CLASSIC, "stat_box": {"x": 0, "y": 0, "w": 180, "h": 300}}),
        case("resize-scale-fits-turned", "On a HUD 600 wide, the item column turned into a row (175 x 26) and asked for scale 4 gets 3, 525 x 78, about its middle-left home: at 4 the turned rect is 700 wide. The fit is of the turned rect and its width; the column itself, 104 x 700, would fit.", [st(pins={"items": {"row": True, "size": {"scale": 4}}})], refs=True, screen={"w": 600, "h": 800}),
        case("resize-scale-too-big", "A player list taller than the HUD (900 on 800) asked for scale 2 gets 1, and is cut to the HUD as any rect is.", [st(pins={"stat_box": {"size": {"scale": 2}}})], refs=True, classic={**CLASSIC, "stat_box": {"x": 0, "y": 0, "w": 180, "h": 900}}),
        case("resize-scale-turned", "The weapon column turned into a row and scaled 2: 300 x 52 about its middle-right home, and its refs follow.", [st(pins={"weapons": {"row": True, "size": {"scale": 2}}})], refs=True),
        case("resize-scale-pack", "A pack asks for the energy number at scale 3 and placed at the top centre: 192 x 72 where it asked.", [st(claims=[take(A, "energy_number", size={"scale": 3}, place=at("tc", 0, 40))])]),
        case("resize-scale-ignored", "scale on a slot with size fields of its own (energy bar, radar, chat) is ignored, and so is a panel pin's scale; its own fields still apply.", [st(pins={"energy_bar": {"size": {"scale": 2}}, "radar": {"size": {"scale": 3, "side": 100}}, "chat": {"size": {"scale": 2}}, f"{A}:score": {"size": {"scale": 2}}}, panels=[panel(A, "score", 80, 20, at("bc"))])]),
        case("resize-scale-reset", "A reset clears the pin: the effects slot goes from scale 3 back to its classic rect.", [st(pins={"effects": {"size": {"scale": 3}}}), st()]),
        case("row-items", "The item column turned into a row: width and height swap about its home, and its refs follow.", [st(pins={"items": {"row": True}})], refs=True),
        case("row-weapons-placed", "The weapon column as a row placed at the bottom centre.", [st(claims=[take(A, "weapons", row=True, place=at("bc", 0, -40))])], refs=True),
        case("refs-follow-moved-slots", "Refs follow moved slots: the radar to the top right, the stat box to the bottom right, the chat to the top centre.", [st(claims=[take(A, "radar", place=at("tr", 0, 30)), take(A, "stat_box", place=at("br")), take(A, "chat", place=at("tc", 0, 40))])], refs=True),
        case("own-keeps-rect", "A slot drawn own without a place keeps its classic rect, and its refs stay; with a size it is resized about its home.", [st(claims=[take(A, "energy_bar", draw="own")]), st(claims=[take(A, "energy_bar", draw="own", size={"half": 100})])], refs=True),
        case("hidden-keeps-refs", "A hidden slot keeps its rect, so its refs do not move.", [st(pins={"items": {"hidden": True}})], refs=True),
        case("request-stays-in-force", "A claim that lost stays in force: it gets the slot when the winner releases it, loses it to the player's pin, and gets it back when the pin is cleared.", [
            st(claims=[take(A, "status", draw="hidden"), take(B, "status", draw="own")]),
            st(claims=[take(B, "status", draw="own")]),
            st(pins={"status": {"hidden": True}}, claims=[take(B, "status", draw="own")]),
            st(claims=[take(B, "status", draw="own")]),
        ]),
        case("events-player-off", "Turning \"Let packs change my HUD\" off and on again: lost with player_off, then got.", [
            st(claims=[take(A, "chat", draw="own"), take(S, "radar", "style", "own")]),
            st(packs_on=False, claims=[take(A, "chat", draw="own"), take(S, "radar", "style", "own")]),
            st(claims=[take(A, "chat", draw="own"), take(S, "radar", "style", "own")]),
        ]),
        case("events-rank-arrives", "A zone-required pack that arrives later takes the slot: the holder loses it with zone_pack.", [
            st(claims=[take(A, "effects", draw="own")]),
            st(claims=[take(A, "effects", draw="own"), take(Z, "effects", "required", "hidden")]),
        ]),
        case("events-zone-rule-changes", "A new HUD_POLICY on arena entry takes a slot away from a pack, and the next gives it back.", [
            st(claims=[take(A, "weapons", draw="own")]),
            st(pack_slots=0x03DF, claims=[take(A, "weapons", draw="own")]),
            st(pack_slots=None, claims=[take(A, "weapons", draw="own")]),
        ]),
        # ---- pack panels
        case("panel-default-free", "A panel whose default place is free is placed there, with its box frame.", [st(panels=[panel(A, "flags", 120, 40, at("tl", 0, 140), "box")])], section=PANELS),
        case("panel-slides-off-classic", "A top-centre panel over the energy bar slides along the top edge to the nearest free place; of two as near, the one further left.", [st(panels=[panel(A, "score", 200, 40, at("tc"))])], section=PANELS),
        case("panel-corner-slides-down", "A top-right panel over the energy number slides down the right edge, clear of the status lines and effects.", [st(panels=[panel(A, "flags", 120, 40, at("tr"), "box")])], section=PANELS),
        case("panel-mid-left-slides", "A mid-left panel over the item column slides up or down the left edge.", [st(panels=[panel(A, "base", 100, 60, at("ml"))])], section=PANELS),
        case("panel-centre-slides", "A centred panel over the centre note slides up or down.", [st(panels=[panel(A, "progress", 300, 30, at("mc", 0, -30))])], section=PANELS),
        case("panel-two-same-place", "Two panels with the same default: the first is placed, the second slides past it with the gap.", [st(panels=[panel(A, "flags", 120, 40, at("tl", 0, 140), "box"), panel(B, "progress", 120, 40, at("tl", 0, 140), "box")])], section=PANELS),
        case("panel-escort-hold", "The CTF, Escort and Hold-the-base panels all at the top right: each takes the next free place down the edge.", [st(panels=[
            panel("example.ctf-hud", "flags", 140, 36, at("tr"), "box"),
            panel("example.escort-hud", "progress", 140, 36, at("tr"), "box"),
            panel("example.hold-hud", "bases", 140, 36, at("tr"), "box"),
        ])], section=PANELS),
        case("panel-corner-stack", "A panel as wide as the screen has no free place along the top edge: it stacks in the top-right corner, and the next below it.", [st(panels=[panel(A, "bar", 1280, 30, at("tc")), panel(B, "bar", 1280, 30, at("tc"))])], section=PANELS),
        case("panel-bottom-stack", "Bottom-centre panels as wide as the screen stack up from the bottom-right corner.", [st(panels=[panel(A, "wide", 1280, 40, at("bc")), panel(B, "wide", 1280, 40, at("bc"))])], section=PANELS),
        case("panel-pin-beats-panel", "The player's pin on a panel is never moved, even over a classic slot, and another panel's default gives way to it.", [st(pins={f"{A}:flags": {"place": at("tc")}}, panels=[panel(A, "flags", 120, 40, at("tl", 0, 140), "box"), panel(B, "score", 120, 40, at("tc"))])], section=PANELS),
        case("panel-pin-hidden", "A panel the player hides takes no room: another panel's default there stays.", [st(pins={f"{A}:flags": {"hidden": True}}, panels=[panel(A, "flags", 120, 40, at("tl", 0, 140)), panel(B, "flags", 120, 40, at("tl", 0, 140))])], section=PANELS),
        case("panel-size-clamp", "The player's size for a panel is kept within its min and max.", [
            st(pins={f"{A}:flags": {"size": {"w": 400, "h": 10}}}, panels=[panel(A, "flags", 120, 40, at("tl", 0, 140), lo=(80, 30), hi=(240, 80))]),
            st(pins={f"{A}:flags": {"size": {"w": 100, "h": 60}}}, panels=[panel(A, "flags", 120, 40, at("tl", 0, 140), lo=(80, 30), hi=(240, 80))]),
        ], section=PANELS),
        case("panel-reset", "Clearing the player's pin puts a panel back at its default place and size.", [
            st(pins={f"{A}:flags": {"place": at("bc", 0, -100), "size": {"w": 200, "h": 50}}}, panels=[panel(A, "flags", 120, 40, at("tl", 0, 140), lo=(80, 30), hi=(240, 80))]),
            st(panels=[panel(A, "flags", 120, 40, at("tl", 0, 140), lo=(80, 30), hi=(240, 80))]),
        ], section=PANELS),
        case("panel-hidden-classic-frees-room", "A classic slot the player hides takes no room: a panel's default over it stays.", [st(pins={"energy_number": {"hidden": True}, "status": {"hidden": True}}, panels=[panel(A, "flags", 100, 40, at("tr"))])], section=PANELS),
        case("panel-not-gated", "Panels are the pack's own drawing: pack_slots 0 and \"Let packs change my HUD\" off leave them alone.", [st(pack_slots=0x0000, packs_on=False, panels=[panel(A, "flags", 120, 40, at("tl", 0, 140), "box")])], section=PANELS),
        case("panel-avoids-requested", "A requested place is honoured where it is, over the energy bar; a panel's default gives way to it.", [st(claims=[take(B, "effects", place=at("tc"))], panels=[panel(A, "score", 104, 40, at("tc", 0, 30))])], section=PANELS),
        case("panel-clamped-default", "A default place off screen is first kept on screen, then cleared of other slots.", [st(panels=[panel(A, "flags", 120, 40, at("br", 300, 300))])], section=PANELS),
        case("panel-bigger-than-screen", "A panel taller than the screen is cut to its height, and with no free place it stacks at the top right.", [st(panels=[panel(A, "map", 1000, 1000, at("mc"))])], section=PANELS),
        case("panel-stack-left", "A panel as tall as the screen at the left, 50 in, finds no gap 200 wide along either edge: it stacks in the top-left corner, against the left edge.", [st(panels=[panel(A, "tall", 200, 800, at("tl", 50, 0))])], section=PANELS),
        case("panel-stack-right", "A tall panel at the middle right stacks in the top-right corner, against the right edge, and the next under it.", [st(pins={"weapons": {"hidden": True}}, panels=[panel(A, "tall", 120, 500, at("mr")), panel(B, "tall", 120, 200, at("mr"))])], section=PANELS),
        case("panel-corner-falls-back-to-x", "A bottom-left panel with no free place up the left edge slides along the bottom edge instead.", [st(panels=[panel(A, "wide", 300, 560, at("bl"))])], section=PANELS),
        case("panel-odd-centre", "An odd width at the top centre: x is (1280 - 201) // 2 = 539 before it slides off the energy bar.", [st(pins={"energy_bar": {"hidden": True}}, panels=[panel(A, "odd", 201, 31, at("tc"))]), st(panels=[panel(A, "odd", 201, 31, at("tc"))])], section=PANELS),
        case("panel-pin-size-only", "A panel pinned with a size and no place stays at its default place, over another slot, and is not moved.", [st(pins={f"{A}:flags": {"size": {"w": 200, "h": 40}}}, panels=[panel(A, "flags", 120, 40, at("tc"), hi=(240, 80))])], section=PANELS),
        case("resize-odd-chat", "Chat 401 across and 5 lines keeps its bottom-left home; an odd-width energy bar half keeps its centre.", [st(pins={"chat": {"size": {"lines": 5, "width": 401}}, "energy_bar": {"size": {"half": 101}}})], refs=True),
    ]
    return out


def render() -> dict[str, str]:
    doc = {
        "$schema": "../../schema/vectors.schema.json",
        "spec": "lua-client-api",
        "spec_version": SPEC_VERSION,
        "description": "The hud_slots operation: who owns each HUD slot and where it is, and where pack panels go.",
        "cases": cases(),
    }
    return {NAME: json.dumps(doc, indent=2, ensure_ascii=False) + "\n"}



def outputs():
    return {OUT / name: text for name, text in render().items()}


if __name__ == "__main__":
    sys.exit(genargs.run(outputs, "gen_hud_slots_vectors.py"))
