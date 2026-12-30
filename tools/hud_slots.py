"""Reference resolver for the `hud_slots` operation (lua-client-api 0.23.0).

Given the classic places of the client's HUD parts, the player's pins, the
zone's HUD_POLICY, the packs' claims and the packs' panels, it works out where
every HUD slot is, whether it is shown, and who owns it, and whether each claim
got its slot. gen_hud_slots_vectors.py writes the vectors from it, and
tests/test_hud_slots.py checks it against hand-worked numbers.

    python tools/hud_slots.py < input.json      # prints the op's result
"""

from __future__ import annotations

import json
import sys

# The slot table, in HUD_POLICY bit order (bit 0 first).
SLOTS = (
    "energy_bar",
    "energy_number",
    "effects",
    "status",
    "items",
    "weapons",
    "radar",
    "stat_box",
    "chat",
    "centre_note",
)
ALL_SLOTS_MASK = (1 << len(SLOTS)) - 1

# Each classic slot's home: the point of its rect that stays put when it is
# resized or turned without being given a place.
HOME = {
    "energy_bar": "tc",
    "energy_number": "tr",
    "effects": "tr",
    "status": "tr",
    "items": "ml",
    "weapons": "mr",
    "radar": "br",
    "stat_box": "tl",
    "chat": "bl",
    "centre_note": "mc",
}

# ui.ref names that sit on a slot, and the corner of that slot they are on.
# radar_text keeps its classic offset from the radar's top-right corner, since
# it moves with the width of the text. The screen's own points (top_left,
# center, bottom_right) never move.
REF_CORNERS = {
    "energy_below": ("energy_bar", "bc"),
    "specials_top": ("items", "tr"),
    "specials_bottom": ("items", "br"),
    "weapons_top": ("weapons", "tl"),
    "weapons_bottom": ("weapons", "bl"),
    "radar": ("radar", "tl"),
    "radar_text": ("radar", "tr"),
    "stat_box": ("stat_box", "br"),
    "chat_top": ("chat", "tl"),
}
SCREEN_REFS = ("top_left", "center", "bottom_right")

ANCHORS = ("tl", "tc", "tr", "ml", "mc", "mr", "bl", "bc", "br")
RANKS = ("required", "style", "pack")
# What a claim that loses to a winner of each rank is told.
LOST_TO = {"required": "zone_pack", "style": "style", "pack": "earlier"}

ENERGY_HALF = (80, 240)
RADAR_MIN = 64
CHAT_LINES = (1, 16)
CHAT_WIDTH_MIN = 160
# The slots whose size is `scale`: a whole number of times their classic size.
SCALED = ("energy_number", "effects", "status", "items", "weapons", "stat_box", "centre_note")
SCALE = (1, 4)
GAP = 4  # HUD units kept between a panel that was moved and what it moved for


class Rect:
    __slots__ = ("x", "y", "w", "h")

    def __init__(self, x: int, y: int, w: int, h: int) -> None:
        self.x, self.y, self.w, self.h = x, y, w, h

    def overlaps(self, o: "Rect") -> bool:
        """True when the two share any area; touching edges do not overlap."""
        return (
            self.x < o.x + o.w
            and o.x < self.x + self.w
            and self.y < o.y + o.h
            and o.y < self.y + self.h
        )

    def corner(self, which: str) -> tuple[int, int]:
        row, col = which[0], which[1]
        x = {"l": self.x, "c": self.x + self.w // 2, "r": self.x + self.w}[col]
        y = {"t": self.y, "m": self.y + self.h // 2, "b": self.y + self.h}[row]
        return x, y

    def as_dict(self) -> dict:
        return {"x": self.x, "y": self.y, "w": self.w, "h": self.h}


def clamp(v: int, lo: int, hi: int) -> int:
    return max(lo, min(v, hi))


def place(anchor: dict, w: int, h: int, sw: int, sh: int) -> Rect:
    """A w x h box at a look anchor on an sw x sh screen, kept on screen.

    The box's own point named by the anchor sits on the screen's point of the
    same name, moved by dx and dy; then it is clamped so it is all on screen.
    """
    w, h = min(w, sw), min(h, sh)
    a = anchor["anchor"]
    row, col = a[0], a[1]
    x = {"l": 0, "c": (sw - w) // 2, "r": sw - w}[col] + anchor.get("dx", 0)
    y = {"t": 0, "m": (sh - h) // 2, "b": sh - h}[row] + anchor.get("dy", 0)
    return Rect(clamp(x, 0, sw - w), clamp(y, 0, sh - h), w, h)


def keep_on_screen(r: Rect, sw: int, sh: int) -> Rect:
    w, h = min(r.w, sw), min(r.h, sh)
    return Rect(clamp(r.x, 0, sw - w), clamp(r.y, 0, sh - h), w, h)


# ------------------------------------------------------------------ classic slots


def sized(name: str, classic: dict, how: dict, sw: int, sh: int) -> tuple[int, int, bool]:
    """The w, h and row of a classic slot after `size` and `row`."""
    c = classic[name]
    w, h = c["w"], c["h"]
    size = how.get("size") or {}
    row = False
    if name == "energy_bar" and "half" in size:
        w = 2 * clamp(size["half"], *ENERGY_HALF)
    elif name == "radar" and "side" in size:
        w = h = clamp(size["side"], RADAR_MIN, (c["w"] * 3) // 2)
    elif name == "chat":
        if "lines" in size:
            h = clamp(size["lines"], *CHAT_LINES) * c["line"]
        if "width" in size:
            w = clamp(size["width"], CHAT_WIDTH_MIN, sw)
    if name in ("items", "weapons") and how.get("row"):
        w, h, row = h, w, True
    if name in SCALED and "scale" in size:
        # The largest whole scale up to the one asked for at which the rect,
        # turned if it is, fits the HUD; never less than 1.
        k = clamp(size["scale"], *SCALE)
        while k > 1 and (w * k > sw or h * k > sh):
            k -= 1
        w, h = w * k, h * k
    return w, h, row


def classic_rect(name: str, state: dict, how: dict | None) -> tuple[Rect, bool]:
    sw, sh = state["screen"]["w"], state["screen"]["h"]
    c = state["classic"][name]
    if how is None:
        return keep_on_screen(Rect(c["x"], c["y"], c["w"], c["h"]), sw, sh), False
    w, h, row = sized(name, state["classic"], how, sw, sh)
    if "place" in how:
        return place(how["place"], w, h, sw, sh), row
    # No place: the slot keeps its classic home point.
    hx, hy = Rect(c["x"], c["y"], c["w"], c["h"]).corner(HOME[name])
    row_, col = HOME[name][0], HOME[name][1]
    x = hx - {"l": 0, "c": w // 2, "r": w}[col]
    y = hy - {"t": 0, "m": h // 2, "b": h}[row_]
    return keep_on_screen(Rect(x, y, w, h), sw, sh), row


def resolve_classic(state: dict, step: dict):
    """Owner, rect and shown of each classic slot, and each claim's outcome."""
    mask = step.get("pack_slots")
    mask = ALL_SLOTS_MASK if mask is None else mask
    packs_on = step.get("packs_on", True)
    pins = step.get("pins", {})
    slots: dict[str, dict] = {}
    outcome: dict[tuple[str, str], tuple[bool, str | None]] = {}

    by_slot: dict[str, list[tuple[int, int, dict]]] = {}
    for i, cl in enumerate(step.get("claims", [])):
        by_slot.setdefault(cl["name"], []).append((RANKS.index(cl["rank"]), i, cl))

    for bit, name in enumerate(SLOTS):
        claims = sorted(by_slot.get(name, []), key=lambda t: (t[0], t[1]))
        winner = None
        if name in pins:
            for _, _, cl in claims:
                outcome[(cl["pack"], name)] = (False, "player")
            pin = pins[name]
            how = {**pin, "draw": "hidden" if pin.get("hidden") else "classic"}
            by, pack = "player", None
        else:
            live = []
            for _, _, cl in claims:
                if not packs_on:
                    outcome[(cl["pack"], name)] = (False, "player_off")
                elif not mask >> bit & 1:
                    outcome[(cl["pack"], name)] = (False, "zone_rule")
                else:
                    live.append(cl)
            if live:
                winner = live[0]
                outcome[(winner["pack"], name)] = (True, None)
                for cl in live[1:]:
                    outcome[(cl["pack"], name)] = (False, LOST_TO[winner["rank"]])
                how, by, pack = winner["how"], "pack", winner["pack"]
            else:
                how, by, pack = None, "classic", None
        rect, row = classic_rect(name, state, how)
        draw = (how or {}).get("draw", "classic")
        slot = {**rect.as_dict(), "shown": draw != "hidden", "by": by}
        if pack is not None:
            slot["pack"] = pack
            slot["draw"] = draw
        if row:
            slot["row"] = True
        slots[name] = slot
    return slots, outcome


# ------------------------------------------------------------------ panels


def panel_size(p: dict, size: dict | None) -> tuple[int, int]:
    lo = p.get("min", p["size"])
    hi = p.get("max", p["size"])
    want = size or p["size"]
    w = clamp(want.get("w", p["size"]["w"]), lo["w"], hi["w"])
    h = clamp(want.get("h", p["size"]["h"]), lo["h"], hi["h"])
    return w, h


def slide_axes(anchor: str) -> tuple[str, ...]:
    """Which way a panel slides along its anchor's edge: x, y, or both."""
    row, col = anchor[0], anchor[1]
    if row in "tb" and col == "c":
        return ("x",)
    if col in "lr" and row == "m":
        return ("y",)
    if row == "m" and col == "c":
        return ("y",)
    return ("y", "x")  # a corner: down or up its side first, then along its edge


def free(r: Rect, taken: list[Rect]) -> bool:
    return not any(r.overlaps(t) for t in taken)


def slide(start: Rect, axis: str, taken: list[Rect], sw: int, sh: int) -> Rect | None:
    """The free place nearest `start` along one axis, or None.

    The candidates are the start itself and, for each place already taken,
    the places just past either of its edges with GAP between, kept on screen.
    The nearest free candidate wins; of two as near, the lower coordinate.
    """
    if axis == "x":
        cands = {start.x}
        for t in taken:
            cands |= {t.x + t.w + GAP, t.x - start.w - GAP}
        cands = {clamp(c, 0, sw - start.w) for c in cands}
        order = sorted(cands, key=lambda c: (abs(c - start.x), c))
        for c in order:
            r = Rect(c, start.y, start.w, start.h)
            if free(r, taken):
                return r
    else:
        cands = {start.y}
        for t in taken:
            cands |= {t.y + t.h + GAP, t.y - start.h - GAP}
        cands = {clamp(c, 0, sh - start.h) for c in cands}
        order = sorted(cands, key=lambda c: (abs(c - start.y), c))
        for c in order:
            r = Rect(start.x, c, start.w, start.h)
            if free(r, taken):
                return r
    return None


def nearest_free(start: Rect, taken: list[Rect], sw: int, sh: int) -> Rect | None:
    """The free place nearest `start` over both axes (0.23.0), or None.

    The candidate xs are start's and, for each place already taken, the
    places just past either of its edges with GAP between; the candidate ys
    likewise; each kept on screen. Every x is paired with every y. The
    nearest free pairing by |dx| + |dy| wins; of two as near, the lower y,
    then the lower x.
    """
    xs = {start.x}
    ys = {start.y}
    for t in taken:
        xs |= {t.x + t.w + GAP, t.x - start.w - GAP}
        ys |= {t.y + t.h + GAP, t.y - start.h - GAP}
    xs = {clamp(x, 0, sw - start.w) for x in xs}
    ys = {clamp(y, 0, sh - start.h) for y in ys}
    order = sorted(
        ((x, y) for x in xs for y in ys),
        key=lambda c: (abs(c[0] - start.x) + abs(c[1] - start.y), c[1], c[0]),
    )
    for x, y in order:
        r = Rect(x, y, start.w, start.h)
        if free(r, taken):
            return r
    return None


def stack_corner(anchor: str) -> str:
    """The screen corner a panel with no free candidate stacks into."""
    row, col = anchor[0], anchor[1]
    return ("b" if row == "b" else "t") + ("l" if col == "l" else "r")


def resolve_panels(state: dict, step: dict, classic: dict[str, dict]):
    sw, sh = state["screen"]["w"], state["screen"]["h"]
    pins = step.get("pins", {})
    out: dict[str, dict] = {}
    taken = [
        Rect(s["x"], s["y"], s["w"], s["h"]) for s in classic.values() if s["shown"]
    ]
    panels = [(f"{p['pack']}:{p['name']}", p) for p in step.get("panels", [])]

    # The player's pins first: they are never moved, only kept on screen.
    for slot, p in panels:
        pin = pins.get(slot)
        if pin is None:
            continue
        w, h = panel_size(p, pin.get("size"))
        rect = place(pin.get("place", p["place"]), w, h, sw, sh)
        shown = not pin.get("hidden", False)
        out[slot] = {**rect.as_dict(), "shown": shown, "by": "player", "pack": p["pack"]}
        if shown:
            taken.append(rect)

    # Then each panel at its default place, in order, kept clear of what is placed.
    stacks: dict[str, int] = {}
    for slot, p in panels:
        if slot in out:
            continue
        w, h = panel_size(p, None)
        start = place(p["place"], w, h, sw, sh)
        rect = start if free(start, taken) else None
        moved = rect is None
        for axis in slide_axes(p["place"]["anchor"]) if moved else ():
            rect = slide(start, axis, taken, sw, sh)
            if rect is not None:
                break
        if rect is None:
            rect = nearest_free(start, taken, sw, sh)
        if rect is None:
            corner = stack_corner(p["place"]["anchor"])
            depth = stacks.get(corner, 0)
            x = 0 if corner[1] == "l" else sw - start.w
            y = depth if corner[0] == "t" else sh - start.h - depth
            rect = keep_on_screen(Rect(x, y, start.w, start.h), sw, sh)
            stacks[corner] = depth + start.h + GAP
        entry = {**rect.as_dict(), "shown": True, "by": "pack", "pack": p["pack"]}
        out[slot] = entry
        taken.append(rect)
    for slot, p in panels:
        if p.get("frame", "none") != "none":
            out[slot]["frame"] = p["frame"]
    return out


# ------------------------------------------------------------------ refs


def refs_of(state: dict, slots: dict[str, dict]) -> dict[str, list[int]]:
    """Where each ui.ref name in state["refs"] is, with the slots where they are."""
    sw, sh = state["screen"]["w"], state["screen"]["h"]
    screen = {"top_left": [0, 0], "center": [sw // 2, sh // 2], "bottom_right": [sw, sh]}
    out = {}
    for name in state["refs"]:
        if name in screen:
            out[name] = screen[name]
            continue
        slot, corner = REF_CORNERS[name]
        s = slots[slot]
        x, y = Rect(s["x"], s["y"], s["w"], s["h"]).corner(corner)
        if name == "radar_text":
            dx, dy = state["classic"]["radar"]["text"]
            x, y = x + dx, y + dy
        out[name] = [x, y]
    return out


# ------------------------------------------------------------------ the op


def resolve(inp: dict) -> dict:
    results = []
    before: dict[tuple[str, str], tuple[bool, str | None]] | None = None
    for step in inp["states"]:
        classic, outcome = resolve_classic(inp, step)
        panels = resolve_panels(inp, step, classic)
        claims = []
        for cl in step.get("claims", []):
            got, why = outcome[(cl["pack"], cl["name"])]
            claims.append(
                {"pack": cl["pack"], "name": cl["name"], "got": got, **({"why": why} if why else {})}
            )
        res = {"slots": {**classic, **panels}, "claims": claims}
        if inp.get("refs"):
            res["refs"] = refs_of(inp, classic)
        if before is not None:
            events = []
            for cl in claims:
                key = (cl["pack"], cl["name"])
                if key in before and before[key][0] != cl["got"]:
                    ev = {"pack": cl["pack"], "name": cl["name"], "kind": "got" if cl["got"] else "lost"}
                    if not cl["got"]:
                        ev["why"] = cl["why"]
                    events.append(ev)
            res["events"] = events
        before = {(c["pack"], c["name"]): (c["got"], c.get("why")) for c in claims}
        results.append(res)
    return {"results": results}


if __name__ == "__main__":
    print(json.dumps(resolve(json.load(sys.stdin)), indent=2))
