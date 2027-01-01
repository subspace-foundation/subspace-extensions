"""Reference model of the NPC engine: the `run_npc` operation of spec/npc.md.

It runs checked NPC files against a scripted arena (players moving along
keyframes, hits, deaths, dialogue picks, signals) for N ticks of 10 ms and
returns an event log. Everything is integer arithmetic, so every
implementation gets the same log. Where this file and the page disagree, the
page is right.
"""

from __future__ import annotations

import re

from decimal import ROUND_HALF_UP, Decimal  # noqa: E402
from npc_check import COND_MAX_DEPTH, CondError
from npc_check import (PACK_ID_RE, FN_RE, ID_RE, NUM_RE, OPS, QUEST_STATES, STANDARD_SETTINGS, TOK_RE, check_pack)

MASK = (1 << 64) - 1
ROT = [(0, -1000), (156, -988), (309, -951), (454, -891), (588, -809), (707, -707), (809, -588), (891, -454),
       (951, -309), (988, -156), (1000, 0), (988, 156), (951, 309), (891, 454), (809, 588), (707, 707), (588, 809),
       (454, 891), (309, 951), (156, 988), (0, 1000), (-156, 988), (-309, 951), (-454, 891), (-588, 809),
       (-707, 707), (-809, 588), (-891, 454), (-951, 309), (-988, 156), (-1000, 0), (-988, -156), (-951, -309),
       (-891, -454), (-809, -588), (-707, -707), (-588, -809), (-454, -891), (-309, -951), (-156, -988)]
DIFFICULTY = {"story": (600000, 800000), "normal": (1000000, 1000000), "hard": (1400000, 1150000),
              "heroic": (2000000, 1300000)}
BARK_RANGE = 1024
# since 0.16.0: a ship's flight settings, and the values the model uses for one not given
SHIP_KEYS = ("InitialRotation", "MaximumRotation", "InitialThrust", "MaximumThrust", "InitialSpeed", "MaximumSpeed")
SHIP_DEFAULTS = {"InitialRotation": 400, "MaximumRotation": 400, "InitialThrust": 16, "MaximumThrust": 16, "InitialSpeed": 2000,
                 "MaximumSpeed": 2000}
REACTION_TICKS = 100  # how many updates a hit reaction lasts (one second)
NEAR_THREAT_RANGE = 1024
PPM = 1000000


# ---------------------------------------------------------------- numbers

def ppm(x) -> int:
    """A fraction or multiplier as a whole number of millionths, rounded half away from zero, worked exactly
    from the number's decimal text (repr gives back the shortest text that reads as the same float, which is
    the text as written for up to 15 significant digits)."""
    if isinstance(x, bool):
        raise TypeError(x)
    if isinstance(x, int):
        return x * PPM
    d = Decimal(x if isinstance(x, str) else repr(x)) * PPM
    return int(d.quantize(Decimal(1), rounding=ROUND_HALF_UP))


def isqrt(n: int) -> int:
    if n <= 0:
        return 0
    x = n
    y = (x + 1) // 2
    while y < x:
        x = y
        y = (x + n // x) // 2
    return x


def tdiv(a: int, b: int) -> int:
    """Integer division rounded toward zero."""
    q = abs(a) // abs(b)
    return q if (a >= 0) == (b > 0) else -q


def rot_toward(dx: int, dy: int, default: int) -> int:
    if dx == 0 and dy == 0:
        return default
    best, bk = None, 0
    for k, (vx, vy) in enumerate(ROT):
        d = dx * vx + dy * vy
        if best is None or d > best:
            best, bk = d, k
    return bk


def rot_of_mdeg(a: int) -> int:
    return ((a + 4500) // 9000) % 40


def fnv1a64(text: str) -> int:
    h = 0xCBF29CE484222325
    for b in text.encode():
        h ^= b
        h = (h * 0x100000001B3) & MASK
    return h


def map_point(v):
    """A point value [x, y], two whole numbers in the map's pixels (0 to 16383), in milli-pixels; anything else is
    no point (npc 0.32.2)."""
    if (isinstance(v, list) and len(v) == 2
            and all(isinstance(c, int) and not isinstance(c, bool) and 0 <= c <= 16383 for c in v)):
        return v[0] * 1000, v[1] * 1000
    return None


class Rng:
    """SplitMix64 streams, one per name."""

    def __init__(self, seed: int):
        self.seed = seed & MASK
        self.streams = {}

    def next(self, name: str) -> int:
        s = self.streams.get(name, self.seed ^ fnv1a64(name))
        s = (s + 0x9E3779B97F4A7C15) & MASK
        self.streams[name] = s
        z = s
        z = ((z ^ (z >> 30)) * 0xBF58476D1CE4E5B9) & MASK
        z = ((z ^ (z >> 27)) * 0x94D049BB133111EB) & MASK
        return z ^ (z >> 31)

    def below(self, name: str, n: int) -> int:
        return self.next(name) % n


# ---------------------------------------------------------------- places

def tile_region(r):
    """A map region in the tile form: a union of tile rectangles, kept as the
    rectangles and the inclusive pixel box around their tiles."""
    if set(r) != {"tiles"}:
        raise ValueError("a region in the tile form has no members but tiles")
    rects = r["tiles"]
    if not isinstance(rects, list) or not 1 <= len(rects) <= MAX_TILE_RECTS:
        raise ValueError(f"a region's tiles must list 1 to {MAX_TILE_RECTS} rectangles")
    for t in rects:
        if (not isinstance(t, list) or len(t) != 4
                or not all(isinstance(v, int) and not isinstance(v, bool) for v in t)):
            raise ValueError("a region's tile rectangle must be [tx, ty, tw, th] in whole tiles")
        tx, ty, tw, th = t
        if tx < 0 or ty < 0 or tw < 1 or th < 1 or tx + tw > MAP_TILES or ty + th > MAP_TILES:
            raise ValueError("a region's tile rectangle must lie on the map and be at least one tile")
    x0 = TILE * min(t[0] for t in rects)
    y0 = TILE * min(t[1] for t in rects)
    x1 = TILE * max(t[0] + t[2] for t in rects) - 1
    y1 = TILE * max(t[1] + t[3] for t in rects) - 1
    return {"rects": [tuple(t) for t in rects], "box": (x0, y0, x1, y1)}


def pixel_region(r):
    """A map region in the pixel form (since 0.9.0, with limits): one
    rectangle { x, y, w, h } of whole pixels, at least 1 x 1, on the map."""
    if set(r) != {"x", "y", "w", "h"}:
        raise ValueError("a region in the pixel form has the members x, y, w and h and no others")
    if not all(isinstance(r[k], int) and not isinstance(r[k], bool) for k in "xywh"):
        raise ValueError("a region's x, y, w and h must be whole numbers")
    if (r["x"] < 0 or r["y"] < 0 or r["w"] < 1 or r["h"] < 1
            or r["x"] + r["w"] > MAP_PX or r["y"] + r["h"] > MAP_PX):
        raise ValueError("a region's pixel rectangle must lie on the map and be at least one pixel")
    return r


TILE = 16
MAP_TILES = 1024
MAX_TILE_RECTS = 1024


def check_regions_object(regions):
    """A run's regions is null or an object, name to region (since 0.9.0).
    Checked before the pack, whose checker only looks names up in it."""
    if regions is not None and not isinstance(regions, dict):
        raise ValueError("regions must be an object, name to region")


# since 0.9.0: the members each script entry needs, by its do (run_npc) or ev (run_quest), as the spec lists them
SCRIPT_NEEDS = {
    "hit": ("pid", "npc", "damage"), "death": ("pid",), "respawn": ("pid",), "leave": ("pid",),
    "enter": ("pid",), "signal": ("name",), "engage": ("npc",), "open": ("pid", "npc"),
    "pick": ("pid", "npc", "node", "option"), "close": ("pid", "npc", "node"), "heal": ("npc", "amount"),
    "reset": ("npc",),
    # since 0.29.0: the host calls a server module makes through a handle
    "set_state": ("npc", "state"), "say": ("npc", "text"), "set_encounter_open": ("npc", "open"),
    # since 0.30.0; use_skill's pid is optional
    "use_skill": ("npc", "skill"), "move_to": ("npc", "x", "y"),
    # since 0.31.0: a module's spawners; group_size and params are optional
    "spawner_add": ("number", "id", "region", "max_alive", "respawn_s"), "spawner_stop": ("number",),
    # since 0.35.0: a player changes ship, 9 into spectator mode
    "ship_change": ("pid", "ship"),
    # since 0.37.0: a host's damage (its pid optional) and a host loot roll
    "damage": ("npc", "amount"), "roll_loot": ("table", "pid")}
QUEST_SCRIPT_NEEDS = {
    "talk": ("pid", "npc", "node"), "choice": ("pid", "npc", "node", "option"), "start_quest": ("pid", "quest"),
    "prize": ("pid", "kind"), "attach": ("pid",), "hit_taken": ("pid",), "death": ("pid",), "respawn": ("pid",),
    "leave_arena": ("pid",), "enter_arena": ("pid",), "kill": ("pid", "npc"), "ship_change": ("pid", "ship"),
    "freq_change": ("pid", "freq"), "ball_carry": ("pid",), "ball_drop": ("pid",), "ball_goal": (),
    "ball_lost": ("pid",),
    "flag_pickup": ("pid",), "flag_drop": ("pid",), "flag_lost": ("pid",), "npc_arrive": ("npc", "at"),
    "npc_hp": ("npc", "hp"), "npc_death": ("npc",), "npc_phase": ("npc", "phase"), "npc_state": ("npc", "state"),
    "npc_move": ("npc", "x", "y"), "npc_gone": ("npc",), "signal": ("name",), "world": ("flag",)}


# since 0.10.0: the most ticks a run covers, one day at 100 Hz
MAX_RUN_TICKS = 8_640_000


def _text(v):
    return isinstance(v, str)


def _whole(v):
    return isinstance(v, int) and not isinstance(v, bool)


def _count(v):
    return _whole(v) and v >= 0


# since 0.32.0: a parameter's value as a point, x,y in pixels
POINT_PARAM_RE = re.compile(r"(-?[0-9]+),(-?[0-9]+)")
# since 0.32.0: the largest module spawner number
MAX_SPAWNER_NUMBER = 2147483647


def _texts(v):
    return isinstance(v, list) and all(isinstance(x, str) for x in v)


def _object_of(test):
    return lambda v: isinstance(v, dict) and all(test(x) for x in v.values())


# since 0.10.0: the forms of a player's members, when given
PLAYER_FORMS = {
    "name": _text, "level": lambda v: _whole(v) and v >= 1, "ship": lambda v: _whole(v) and 1 <= v <= 8,
    "freq": _whole, "flags": _texts, "items": _object_of(_whole), "standing": _object_of(_whole),
    "titles": _texts, "quests": _object_of(_text)}
QUEST_PLAYER_FORMS = PLAYER_FORMS | {
    "xp": _count, "credits": _count, "looks": _texts, "banners": _texts, "wearing": _text}
# since 0.10.0: the forms of a script entry's members, when given (not null), by member
SCRIPT_FORMS = {
    "part": _text, "weapon": _text, "damage": _whole, "amount": _whole, "name": _text, "node": _count,
    "option": _count,
    # since 0.29.0
    "state": _text, "text": lambda v: _text(v) and 1 <= len(v.encode("utf-8")) <= 200,
    "open": lambda v: isinstance(v, bool),
    # since 0.30.0
    "skill": _text, "x": _whole, "y": _whole,
    # since 0.31.0, with a pack spawner's ranges
    "number": lambda v: _count(v) and v <= MAX_SPAWNER_NUMBER, "id": _text, "region": _text,
    "max_alive": lambda v: _whole(v) and 1 <= v <= 64, "respawn_s": lambda v: _whole(v) and 0 <= v <= 86400,
    "group_size": lambda v: _whole(v) and 1 <= v <= 16,
    # since 0.35.0: a ship_change's ship, 9 the spectator ship
    "ship": lambda v: _whole(v) and 1 <= v <= 9,
    "params": lambda v: _object_of(_text)(v) and all(1 <= len(s.encode("utf-8")) <= 64 for s in v.values()),
    # since 0.37.0: a roll_loot's loot table
    "table": _text}
QUEST_SCRIPT_FORMS = {
    "npc": lambda v: _count(v) or _text(v), "node": _text, "option": _count, "quest": _text, "kind": _text,
    # since 0.27.0: a ship_change may be to 9, the spectator ship
    "ship": lambda v: _whole(v) and 1 <= v <= 9, "freq": lambda v: _whole(v) and 0 <= v <= 9999, "ball": _count,
    "at": _text,
    "hp": lambda v: isinstance(v, (int, float)) and not isinstance(v, bool) and 0 <= v <= 1, "phase": _text, "state": _text,
    "x": _whole, "y": _whole, "name": _text,
    # since 0.19.0: one of the arena's own balls, by its id
    "arena_ball": lambda v: _whole(v) and 0 <= v <= 255,
    # since 0.25.0: one of the arena's own flags, by its id
    "arena_flag": lambda v: _whole(v) and 0 <= v <= 255,
    # since 0.20.0: one of several NPCs of one id, by the host's number for it
    "instance": lambda v: _whole(v) and 0 <= v <= 2147483647}
# since 0.19.0: entries that name a ball by its spawn's index or by arena_ball, exactly one
QUEST_BALL_ENTRIES = ("ball_carry", "ball_drop", "ball_goal", "ball_lost")  # ball_lost since 0.27.0
# since 0.25.0: entries that name a flag by its spawn's index or by arena_flag, exactly one
QUEST_FLAG_ENTRIES = ("flag_pickup", "flag_drop", "flag_lost")  # flag_lost since 0.26.0


def check_run_input(inp, quest=False):
    """Since 0.9.0: the run inputs' types and shapes, checked before the pack.
    A wrong one is a ValueError, so the run answers bad_input. The pack's own
    inputs (files, settings, reserved_ships, npc_emit_budget, banner_packs)
    are reported by the check, which then does not check valid."""
    def bad(what):
        raise ValueError(what)

    def whole(v):
        return isinstance(v, int) and not isinstance(v, bool)

    def num(v):
        return isinstance(v, (int, float)) and not isinstance(v, bool)

    def list_of(k, test):
        v = inp.get(k, [])
        if not isinstance(v, list) or not all(test(e) for e in v):
            bad(f"{k} has the wrong form")
        return v

    if not isinstance(inp, dict):
        bad("the input must be an object")
    check_regions_object(inp.get("regions"))
    if inp.get("values") is not None and not isinstance(inp["values"], dict):
        bad("values must be an object")
    scripts = inp.get("scripts", {})
    if not isinstance(scripts, dict):
        bad("scripts must be an object")
    if quest and not all(isinstance(v, bool) for v in scripts.values()):
        bad("a run_quest script answer must be true or false")
    list_of("world", lambda f: isinstance(f, str))
    pids = set()
    forms = QUEST_PLAYER_FORMS if quest else PLAYER_FORMS
    for p in list_of("players", lambda p: isinstance(p, dict)):
        if not whole(p.get("pid")):
            bad("a player needs a whole-number pid")
        if p["pid"] in pids:
            bad("a pid is given to one player only")
        pids.add(p["pid"])
        for m, test in forms.items():
            if m in p and not test(p[m]):
                bad(f"a player's {m} has the wrong form")
        if "track" in p:
            tr = p["track"]
            if not isinstance(tr, list) or not tr or not all(
                    isinstance(k, dict) and all(whole(k.get(m)) for m in ("tick", "x", "y")) for k in tr):
                bad("a track is a non-empty list of { tick, x, y } whole numbers")
    needs = QUEST_SCRIPT_NEEDS if quest else SCRIPT_NEEDS
    for e in list_of("script", lambda e: isinstance(e, dict)):
        kind = e.get("ev" if quest else "do")
        if not whole(e.get("tick")) or not isinstance(kind, str):
            bad("a script entry needs a whole-number tick and its " + ("ev" if quest else "do"))
        if any(e.get(m) is None for m in needs.get(kind, ())):
            bad(f"a {kind} entry needs " + ", ".join(needs[kind]))
        if quest and kind in QUEST_BALL_ENTRIES and (e.get("ball") is None) == (e.get("arena_ball") is None):
            bad(f"a {kind} entry gives ball or arena_ball, exactly one")
        if quest and kind in QUEST_FLAG_ENTRIES and (e.get("flag") is None) == (e.get("arena_flag") is None):
            bad(f"a {kind} entry gives flag or arena_flag, exactly one")
        if quest and e.get("instance") is not None and (
                kind not in ("npc_move", "npc_hp", "kill", "npc_death", "npc_gone")
                or not isinstance(e.get("npc"), str)):
            bad("instance is only on an npc_move, npc_hp, kill, npc_death or npc_gone entry naming an NPC id")
        # an optional member given as null is as if absent
        if e.get("pid") is not None and not whole(e["pid"]):
            bad("a script entry's pid is a whole number")
        if not quest and e.get("npc") is not None and not (whole(e["npc"]) and e["npc"] >= 0):
            bad("a run_npc script entry's npc is an index, a whole number, 0 or more")
        if quest and kind == "world" and (not isinstance(e["flag"], str)
                                          or (e.get("set") is not None and not isinstance(e["set"], bool))):
            bad("a world entry's flag is text and its set, default true, true or false")
        # since 0.10.0: every member the entry's list names has a form; a flag
        # is text in a world entry and a ball's index in a flag entry
        mforms = QUEST_SCRIPT_FORMS | {"flag": _text if kind == "world" else _count} if quest else SCRIPT_FORMS
        for m, test in mforms.items():
            if e.get(m) is not None and not test(e[m]):
                bad(f"a {kind} entry's {m} has the wrong form")
        # since 0.10.0: a pid names one of the run's players
        if e.get("pid") is not None and e["pid"] not in pids:
            bad("a script entry's pid names no player")
        # since 0.37.0: a host damage deals at least 1
        if not quest and kind == "damage" and whole(e["amount"]) and e["amount"] < 1:
            bad("a damage entry's amount is 1 or more")
    ticks = inp.get("ticks")
    if not whole(ticks) or not 0 <= ticks <= MAX_RUN_TICKS:
        bad(f"ticks must be a whole number from 0 to {MAX_RUN_TICKS}")
    if quest:
        if not whole(inp.get("clock", 0)):
            bad("clock must be a whole number")
        # since 0.17.0: the arena's spectator frequency
        spec = inp.get("spec_freq", 8025)
        if not whole(spec) or not 0 <= spec <= 9999:
            bad("spec_freq must be a whole number from 0 to 9999")
        return
    for s in list_of("spawns", lambda s: isinstance(s, dict)):
        at = s.get("at")
        # since 0.33.0: at on the map, each 0 to 16383
        if (not isinstance(s.get("npc"), str) or not isinstance(at, list) or len(at) != 2
                or not all(whole(c) and 0 <= c <= 16383 for c in at) or not whole(s.get("tick", 0))):
            bad("a spawn needs an npc id, an at [x, y] of whole numbers from 0 to 16383 and a whole-number tick")
        # since 0.10.0: params, when given, an object; group, when given, text
        if ("params" in s and not _object_of(_text)(s["params"])) or ("group" in s and not _text(s["group"])):
            bad("a spawn's params is an object of text and its group text")
        # since 0.32.0: calls, when given and not null, the host calls made with the spawn, on its NPC
        calls = s.get("calls")
        if calls is not None:
            if not isinstance(calls, list) or not all(isinstance(c, dict) for c in calls):
                bad("a spawn's calls is a list of objects")
            for c in calls:
                kind = c.get("do")
                if kind not in HOST_CALLS:
                    bad("a spawn's call is a host call naming an NPC")
                if c.get("npc") is not None or c.get("tick") is not None:
                    bad("a spawn's call names no npc and no tick: it is the spawn's")
                if any(c.get(m) is None for m in SCRIPT_NEEDS[kind] if m != "npc"):
                    bad(f"a {kind} call needs its members")
                for m, test in SCRIPT_FORMS.items():
                    if c.get(m) is not None and not test(c[m]):
                        bad(f"a {kind} call's {m} has the wrong form")
                if c.get("pid") is not None and not whole(c["pid"]):
                    bad("a call's pid is a whole number")
                if c.get("pid") is not None and c["pid"] not in pids:
                    bad("a call's pid names no player")
                if kind == "damage" and c["amount"] < 1:
                    bad("a damage call's amount is 1 or more")
    sample = inp.get("sample_every", 0)
    if not whole(sample) or sample < 0:
        bad("sample_every must be a whole number, 0 or more")
    zone = inp.get("zone")
    if zone is not None and (not isinstance(zone, dict) or not all(
            whole(zone[m]) and zone[m] >= 0
            for m in ("MaxPerArena", "MaxPerZone", "EmitsPerArena", "EmitsPerNpc") if m in zone)):
        bad("zone must be an object of whole numbers, 0 or more")
    # since 0.16.0: ship_settings, keyed by ship number as text, of the flight settings
    ships = inp.get("ship_settings")
    if ships is not None:
        if not isinstance(ships, dict):
            bad("ship_settings must be an object")
        for k, row in ships.items():
            if k not in [str(i) for i in range(1, 9)] or not isinstance(row, dict):
                bad("ship_settings is keyed 1 to 8, each an object")
            for m, v in row.items():
                if m not in SHIP_KEYS or not whole(v) or not 0 <= v <= 65535:
                    bad("a ship's settings are the six flight settings, whole numbers 0-65535")


class Places:
    def __init__(self, pack, regions):
        self.geo = dict(pack.place_geo)
        check_regions_object(regions)
        for name, r in (regions or {}).items():
            if name not in self.geo:
                if not isinstance(r, dict):
                    raise ValueError("a region must be an object, in the tile or the pixel form")
                if "tiles" in r:
                    self.geo[name] = ("tiles", tile_region(r))
                else:
                    self.geo[name] = ("region", pixel_region(r))

    def point(self, name):
        kind, v = self.geo[name]
        if kind == "point":
            return v[0], v[1]
        if kind == "circle":
            return v["x"], v["y"]
        if kind in ("rect", "region"):
            return v["x"] + v["w"] // 2, v["y"] + v["h"] // 2
        if kind == "tiles":
            x0, y0, x1, y1 = v["box"]
            return x0 + (x1 - x0 + 1) // 2, y0 + (y1 - y0 + 1) // 2
        if kind == "polygon":
            return sum(p[0] for p in v) // len(v), sum(p[1] for p in v) // len(v)
        raise KeyError(name)

    def path(self, name):
        kind, v = self.geo[name]
        if kind != "path":
            raise KeyError(name)
        return [tuple(p) for p in v]

    def bbox(self, name):
        kind, v = self.geo[name]
        if kind == "circle":
            return v["x"] - v["r"], v["y"] - v["r"], v["x"] + v["r"], v["y"] + v["r"]
        if kind in ("rect", "region"):
            return v["x"], v["y"], v["x"] + v["w"] - 1, v["y"] + v["h"] - 1
        if kind == "tiles":
            return v["box"]
        xs, ys = [p[0] for p in v], [p[1] for p in v]
        return min(xs), min(ys), max(xs), max(ys)

    def inside(self, name, x, y):
        kind, v = self.geo[name]
        if kind == "circle":
            return (x - v["x"]) ** 2 + (y - v["y"]) ** 2 <= v["r"] ** 2
        if kind in ("rect", "region"):
            return v["x"] <= x < v["x"] + v["w"] and v["y"] <= y < v["y"] + v["h"]
        if kind == "tiles":
            tx, ty = x // TILE, y // TILE
            return any(rx <= tx < rx + rw and ry <= ty < ry + rh for rx, ry, rw, rh in v["rects"])
        if kind == "polygon":
            inside = False
            n = len(v)
            for i in range(n):
                xi, yi = v[i]
                xj, yj = v[(i + 1) % n]
                if (yi > y) != (yj > y):
                    lhs = (x - xi) * (yj - yi)
                    rhs = (y - yi) * (xj - xi)
                    if (lhs < rhs) if yj > yi else (lhs > rhs):
                        inside = not inside
            return inside
        return False

    def random_point(self, rng, stream, name):
        x0, y0, x1, y1 = self.bbox(name)
        for _ in range(64):
            x = x0 + rng.below(stream, x1 - x0 + 1)
            y = y0 + rng.below(stream, y1 - y0 + 1)
            if self.inside(name, x, y):
                return x, y
        return self.point(name)


# ---------------------------------------------------------------- conditions

def evaluate(text, ctx):
    toks = TOK_RE.findall(text)
    pos = 0

    def peek():
        return toks[pos] if pos < len(toks) else None

    def take():
        nonlocal pos
        pos += 1
        return toks[pos - 1]

    def compare(a, op, b):
        return {"<": a < b, "<=": a <= b, ">": a > b, ">=": a >= b, "=": a == b, "!=": a != b}[op]

    def atom():
        t = take()
        name, _, arg = t.partition(":")
        if peek() in OPS:
            op = take()
            rhs = take()
            if name == "quest":
                return compare(ctx("quest", arg), op, rhs)
            lhs = ctx(name, arg) if name == "hp" else ctx(name, arg) * PPM
            return compare(lhs, op, num(rhs))
        return bool(ctx(name, arg))

    def factor(depth):
        if depth == COND_MAX_DEPTH and peek() in ("not", "("):
            raise CondError(f"it nests not and ( more than {COND_MAX_DEPTH} deep")
        if peek() == "not":
            take()
            return not factor(depth + 1)
        if peek() == "(":
            take()
            v = expr(depth + 1)
            take()
            return v
        return atom()

    def term(depth):
        v = factor(depth)
        while peek() == "and":
            take()
            v = factor(depth) and v
        return v

    def expr(depth):
        v = term(depth)
        while peek() == "or":
            take()
            v = term(depth) or v
        return v

    return expr(0)


def num(text):
    """A number written in a condition or event, in millionths."""
    return ppm(text) if "." in text else int(text) * PPM


def hp_event(text):
    parts = text.split()
    if len(parts) == 3 and parts[0] == "hp":
        return parts[1], num(parts[2])
    return None


# ---------------------------------------------------------------- the world

class Player:
    def __init__(self, d):
        self.pid = d["pid"]
        self.name = d.get("name", f"pilot{self.pid}")
        self.level = d.get("level", 1)
        self.ship = d.get("ship", 1)
        self.freq = d.get("freq", 0)
        self.flags = set(d.get("flags", []))
        self.items = dict(d.get("items", {}))
        self.standing = dict(d.get("standing", {}))
        self.titles = set(d.get("titles", []))
        self.quests = dict(d.get("quests", {}))
        self.track = sorted(({"tick": k["tick"], "x": on_map(k["x"]), "y": on_map(k["y"])}
                             for k in d.get("track", [{"tick": 0, "x": 0, "y": 0}])), key=lambda k: k["tick"])
        self._alive = True  # death and respawn change it
        self.present = True  # leave and enter change it
        # since 0.35.0, run_npc: spectating from a ship_change to 9 until one to a ship (1-8)
        self.spectating = False

    @property
    def alive(self):
        """Living: not dead, and (run_npc, since 0.35.0) not spectating, so a spectator is as a dead player."""
        return self._alive and not self.spectating

    @alive.setter
    def alive(self, v):
        self._alive = v

    def pos(self, t):
        tr = self.track
        if t <= tr[0]["tick"]:
            return tr[0]["x"], tr[0]["y"]
        for a, b in zip(tr, tr[1:]):
            if a["tick"] <= t <= b["tick"]:
                span = b["tick"] - a["tick"]
                if span == 0:
                    return b["x"], b["y"]
                return (a["x"] + (b["x"] - a["x"]) * (t - a["tick"]) // span,
                        a["y"] + (b["y"] - a["y"]) * (t - a["tick"]) // span)
        return tr[-1]["x"], tr[-1]["y"]


class Npc:
    pass


class World:
    def npc_pack(self, n):
        """Since 0.41.0: the pack of the NPC's file, from file_packs, else pack_id."""
        return self.file_packs.get(f"server/npcs/{n.id}.npc.toml", self.pack_id)

    def flag_key(self, pack, flag):
        """Since 0.41.0: a flag of pack: bare for pack_id's own, else <pack>/<flag>."""
        return flag if pack == self.pack_id else f"{pack}/{flag}"

    def title_key(self, pack, title):
        """Since 0.41.0: a title of pack: bare for pack_id's own, else <pack>:<id>."""
        return title if pack == self.pack_id else f"{pack}:{title}"

    def __init__(self, inp):
        check_run_input(inp)
        # since 0.41.0: file_packs, for a pack that is several packs merged, as for run_quest
        self.file_packs = inp.get("file_packs", {})
        if not isinstance(self.file_packs, dict) or not all(
                isinstance(v, str) and PACK_ID_RE.match(v) for v in self.file_packs.values()):
            raise ValueError("file_packs must be an object of pack ids")
        result, pack = check_pack(inp)
        if not result["valid"]:
            raise ValueError("invalid pack")
        self.pack = pack
        self.places = Places(pack, inp.get("regions"))
        seed = inp.get("seed", 0)
        if not isinstance(seed, int) or isinstance(seed, bool) or not 0 <= seed < 1 << 64:
            raise ValueError("seed must be an integer from 0 to 2^64 - 1")
        self.rng = Rng(seed)
        self.pack_id = inp.get("pack_id", "example.pack")
        if not isinstance(self.pack_id, str) or not PACK_ID_RE.match(self.pack_id):
            raise ValueError("pack_id must be a pack id")
        zone = inp.get("zone") or {}
        self.max_npcs = min(min(zone.get("MaxPerArena", 24), 64), min(zone.get("MaxPerZone", 64), 256))
        self.emits_npc = zone.get("EmitsPerNpc", 60)
        self.emits_arena = zone.get("EmitsPerArena", 160)
        self.emit_second = -1
        self.emit_counts = {}
        self.script_calls = {}
        self.values = {k.lower(): v for k, v in (inp.get("values") or {}).items()}
        self.world_flags = set(inp.get("world", []))
        self.scripts = dict(inp.get("scripts", {}))
        self.players = {p["pid"]: Player(p) for p in inp.get("players", [])}
        # since 0.10.0: a spawn names an NPC of the pack
        if any(s["npc"] not in pack.npc_data for s in inp.get("spawns", [])):
            raise ValueError("a spawn names an NPC the pack does not have")
        self.npcs = []
        self.events = []
        self.t = 0
        self.signals_next = []
        self.spawns = sorted(enumerate(inp.get("spawns", [])), key=lambda e: (e[1].get("tick", 0), e[0]))
        self.script = sorted(enumerate(inp.get("script", [])), key=lambda e: (e[1]["tick"], e[0]))
        self.sample = inp.get("sample_every", 0)
        self.spawners = []
        for i, sp in enumerate(pack.spawner_data):
            self.spawners.append({"i": i, "d": sp, "alive": [], "next": 0, "refused": False,
                                  "stream": f"spawn:{i}", "group": f"spawner{i}"})
        # since 0.31.0: a module's spawners by number, in the order added; they run after the pack's
        self.mspawners = {}
        self.groups = {}
        self.ship_settings = inp.get("ship_settings") or {}

    # ---- settings

    def std(self, key):
        default = [s for s in STANDARD_SETTINGS if s["key"] == key][0]
        v = self.values.get(key.lower())
        if v is None:
            return default["default"]
        if default["type"] == "choice":
            return v if v in default["choices"] else default["default"]
        if default["type"] == "bool":
            return v if isinstance(v, bool) else default["default"]
        if isinstance(v, bool) or not isinstance(v, (int, float)) or not default["min"] <= v <= default["max"]:
            return default["default"]
        return v

    def npc_setting(self, kind, nid):
        key = f"{kind}.{nid}"
        v = self.values.get(key.lower())
        if kind == "Enabled":
            return v if isinstance(v, bool) else True
        if isinstance(v, int) and not isinstance(v, bool) and 0 <= v <= 4:
            return v
        return None

    def budget(self, n, count):
        """How many of count projectiles this NPC may fire now: EmitsPerNpc for it and EmitsPerArena for all
        NPCs, counted in whole seconds of the run (ticks t // 100)."""
        sec = self.t // 100
        if sec != self.emit_second:
            self.emit_second = sec
            self.emit_counts = {}
        mine = self.emit_counts.get(n.index, 0)
        arena = self.emit_counts.get("arena", 0)
        ok = max(0, min(count, self.emits_npc - mine, self.emits_arena - arena))
        self.emit_counts[n.index] = mine + ok
        self.emit_counts["arena"] = arena + ok
        return ok

    def emit(self, ev, **kw):
        e = {"tick": self.t, "ev": ev}
        e.update(kw)
        self.events.append(e)

    # ---- resolving places for one NPC

    def resolve_point(self, n, v, words=()):
        if v is None:
            return None
        if isinstance(v, list):
            return map_point(v)
        if isinstance(v, dict):
            val = self.values.get(v["setting"].lower())
            if isinstance(val, list):
                return map_point(val)
            if isinstance(val, str) and val in self.places.geo:
                x, y = self.places.point(val)
                return x * 1000, y * 1000
            return None
        if v in words:
            if v == "target":
                p = self.target_pos(n)
                return p
            if v == "telegraph":
                return n.last_telegraph
            if v == "home":
                return n.home
            if v == "group":
                return self.group_point(n)
        if v.startswith("$"):
            v = n.params.get(v[1:])
            if v is None:
                return None
            # since 0.32.0: x,y is exactly two whole numbers; any other value with a comma names no point.
            # Since 0.33.0 the point must also be on the map.
            m = POINT_PARAM_RE.fullmatch(v)
            if m:
                return map_point([int(m.group(1)), int(m.group(2))])
            if "," in v:
                return None
        if v in self.places.geo:
            x, y = self.places.point(v)
            return x * 1000, y * 1000
        return None

    def resolve_path(self, n, v):
        if v is None:
            return None
        if isinstance(v, dict):
            val = self.values.get(v["setting"].lower())
            v = val
        if isinstance(v, str) and v.startswith("$"):
            v = n.params.get(v[1:])
        if isinstance(v, list):
            # a path with any item that isn't a map point is no path
            pts = [map_point(p) for p in v]
            return None if None in pts else pts
        if isinstance(v, str) and v in self.places.geo and self.places.geo[v][0] == "path":
            return [(x * 1000, y * 1000) for x, y in self.places.path(v)]
        return None

    def resolve_area(self, n, v):
        if v is None:
            return None
        if isinstance(v, dict):
            v = self.values.get(v["setting"].lower())
        if isinstance(v, str) and v.startswith("$"):
            v = n.params.get(v[1:])
        if isinstance(v, str) and v in self.places.geo and self.places.geo[v][0] in ("circle", "rect", "polygon",
                                                                                      "region", "tiles"):
            return v
        return None

    # ---- spawning

    def spawn(self, nid, at, params=None, group=None, by=None, spawner=None):
        d = self.pack.npc_data[nid]
        if not self.npc_setting("Enabled", nid):
            return None
        if sum(1 for m in self.npcs if m.alive) >= self.max_npcs:
            # a spawner logs a refusal once, until one of its spawns succeeds
            sp = spawner
            if sp is None or not sp["refused"]:
                self.emit("spawn_refused", id=nid, why="limit")
            if sp is not None:
                sp["refused"] = True
            return None
        if spawner is not None:
            spawner["refused"] = False
        n = Npc()
        n.index = len(self.npcs)
        n.id = nid
        n.d = d
        n.params = dict(params or {})
        n.group = group
        n.spawner = spawner
        enc = d["encounter"]
        home = self.resolve_point(n, enc["home"]) if enc and enc["home"] is not None else None
        n.home = home or at
        n.x, n.y = n.home if enc and home else at
        n.facing = 20
        n.alive = True
        n.born = self.t
        self.reset_npc(n)
        self.npcs.append(n)
        prom = self.npc_setting("Prominence", nid)
        n.prominence = d["prominence"] if prom is None else prom
        kw = {"npc": n.index, "id": nid, "x": n.x // 1000, "y": n.y // 1000, "hp": n.hp}
        if by is not None:
            kw["by"] = by
        self.emit("spawn", **kw)
        script_behaviour(self, n)
        if enc:
            n.encounter = "idle"
        return n

    def reset_npc(self, n):
        d = n.d
        n.base_hp = d["stats"]["hp"]
        diff = self.std("Difficulty")
        n.diff_hp, n.diff_rate = DIFFICULTY[diff]
        n.scale_n = 1
        n.hp_max = self.scaled_hp(n)
        n.hp = n.hp_max
        n.state = d["behaviour"]["initial"]
        n.state_tick = self.t
        n.threat = {}
        n.damage = {}
        n.target = None
        n.target_switch = -10 ** 9
        n.had_target = False
        n.run = None
        n.bg_runs = {}
        n.cooldown = {}
        n.gap_until = self.t
        n.phase = 0
        n.phase_start = self.t
        n.seq = None
        n.shield_until = None
        # since 0.29.0: a host's set_encounter_open, until the encounter resets or is defeated
        n.late_open = None
        # since 0.30.0: a host's use_skill waiting for the main slot, and its move_to
        n.forced = None
        n.host_move = None
        n.run_pid = None
        n.freed_at = -1
        n.parts = {p["id"]: {"hp": p["hp"], "active": p["active"], "destroyed": False} for p in d["part"]}
        n.enrage = None
        n.engaged = False
        n.engage_tick = None
        n.engaged_set = set()
        n.events_next = []
        n.last_bark = -10 ** 9
        n.bark_last = {}
        n.near = {}
        n.move = None
        n.last_telegraph = None
        n.patrol = {"i": 0, "dir": 1, "wait_until": None, "done": False}
        n.wander_goal = None
        n.wander_wait = None
        n.orbit_k = None
        n.cycle_i = 0
        n.wipe_since = None
        n.encounter = "idle" if d["encounter"] else None
        n.hp_prev = n.hp
        n.respawn_at = None
        n.dash_done = False
        n.state_move = None
        # since 0.16.0: flight
        n.facing = 20
        n.heading = 180000
        n.vx = n.vy = 0
        row = dict(SHIP_DEFAULTS, **self.ship_settings.get(str(d["stats"]["ship"]), {}))
        n.turn_cap = min(9 * min(row["InitialRotation"], row["MaximumRotation"]), 10 * d["stats"]["turn"])
        n.accel = min(row["InitialThrust"], row["MaximumThrust"])
        n.top = min(row["InitialSpeed"], row["MaximumSpeed"], 10 * d["stats"]["speed"])
        n.react = None
        n.hit_from = None
        n.tell_face = None
        n.aim_goal = None

    def scaled_hp(self, n):
        sc = n.d["scale"]
        hp = n.base_hp
        mult = n.diff_hp * ppm(self.std("HpScale")) // PPM
        if sc and self.std("PlayerScaling") and n.scale_n > 1:
            mult = mult * (PPM + ppm(sc["hp_per_player"]) * (n.scale_n - 1)) // PPM
        return max(1, hp * mult // PPM)

    def rate(self, n):
        r = n.diff_rate
        sc = n.d["scale"]
        if sc and self.std("PlayerScaling") and n.scale_n > 1:
            r = r * (PPM + ppm(sc["rate_per_player"]) * (n.scale_n - 1)) // PPM
        if n.enrage == "soft":
            r = r * ppm(n.d["enrage"]["soft_rate"]) // PPM
        return r

    def rescale(self, n, count):
        sc = n.d["scale"]
        if not sc or not self.std("PlayerScaling"):
            return
        new = max(sc["min_players"], min(sc["max_players"], count))
        if new <= n.scale_n:
            return
        n.scale_n = new
        old = n.hp_max
        n.hp_max = self.scaled_hp(n)
        n.hp = n.hp * n.hp_max // old
        self.emit("scale", npc=n.index, players=new, hp=n.hp, hp_max=n.hp_max)

    # ---- helpers

    def living(self):
        return [p for p in self.players.values() if p.alive and p.present]

    def ppos(self, p):
        x, y = p.pos(self.t)
        return x * 1000, y * 1000

    def dist2(self, ax, ay, bx, by):
        return (ax - bx) ** 2 + (ay - by) ** 2

    def target_pos(self, n):
        # since 0.30.0: a host use_skill's pid is its run's target
        if n.run_pid is not None:
            p = self.players[n.run_pid]
            return self.ppos(p) if p.alive and p.present else None
        if n.target is None or n.target not in self.players:
            return None
        return self.ppos(self.players[n.target])

    def group_point(self, n):
        best = None
        for m in self.npcs:
            if m is n or not m.alive or m.d["behaviour"]["social"] is None or n.d["behaviour"]["social"] is None:
                continue
            if m.d["behaviour"]["social"]["group"] != n.d["behaviour"]["social"]["group"]:
                continue
            d = self.dist2(n.x, n.y, m.x, m.y)
            if best is None or d < best[0]:
                best = (d, (m.x, m.y))
        return best[1] if best else None

    def candidates(self, n):
        return sorted((pid for pid in n.threat if self.players[pid].alive and self.players[pid].present))

    def select(self, n, sel):
        """A selector's players, as a list of pids (or the NPC itself as None)."""
        if sel is None or sel == "self":
            return [None]
        if sel == "charge":
            return ["charge"]
        # since 0.30.0: a host use_skill's pid is its run's target, in place of the selector's choice
        if n.run_pid is not None:
            p = self.players[n.run_pid]
            return [n.run_pid] if p.alive and p.present else []
        cands = self.candidates(n)
        if not cands:
            return []
        if sel == "top_threat":
            return [n.target] if n.target in cands else [self.ranked(n)[0]]
        if sel == "second_threat":
            r = self.ranked(n)
            return [r[1] if len(r) > 1 else r[0]]
        if sel == "all":
            return cands
        if sel == "random":
            return [cands[self.rng.below(f"target:{n.index}", len(cands))]]
        key = [(self.dist2(n.x, n.y, *self.ppos(self.players[p])), p) for p in cands]
        if sel == "nearest":
            return [min(key)[1]]
        return [max(key, key=lambda k: (k[0], -k[1]))[1]]

    def ranked(self, n):
        return [pid for pid, _ in sorted(((p, -v) for p, v in n.threat.items()
                                          if self.players[p].alive and self.players[p].present),
                                         key=lambda e: (e[1], e[0]))]

    def charge_pos(self, n):
        who = self.state_def(n).get("who") if self.state_def(n) else None
        if who is None:
            for s in n.d["behaviour"]["states"]:
                if s["kind"] in ("escort", "follow"):
                    who = s["who"]
                    break
        m = self.find_who(n, who)
        return (m.x, m.y) if m else None

    def find_who(self, n, who):
        if who is None:
            return None
        if who.startswith("$"):
            who = n.params.get(who[1:])
        if who == "leader":
            g = [m for m in self.npcs if m.alive and m.group is not None and m.group == n.group]
            return g[0] if g and g[0] is not n else None
        for m in self.npcs:
            if m.alive and m.id == who and m is not n:
                return m
        return None

    def aim_pos(self, n, who):
        if who is None:
            return None
        if who == "charge":
            return self.charge_pos(n)
        p = self.players.get(who)
        return self.ppos(p) if p else None

    def state_def(self, n):
        for s in n.d["behaviour"]["states"]:
            if s["id"] == n.state:
                return s
        return None

    def speed(self, n, v):
        return n.d["stats"]["speed"] if v is None else v

    # ---- flight (since 0.16.0)

    def flight(self, n):
        """ship or drone: the state's flight, else the NPC's."""
        return (self.state_def(n) or {}).get("flight") or n.d["flight"]

    def step_toward(self, n, tx, ty, speed, brake=True):
        """Flies one tick toward (tx, ty) in milli-pixels; True on arrival. A ship brakes to stop there
        unless brake is false (a point it passes through)."""
        return self.fly(n, ("point", tx, ty, brake), speed)

    def step_away(self, n, fx, fy, speed):
        dx, dy = n.x - fx, n.y - fy
        if dx == 0 and dy == 0:
            dx, dy = ROT[n.facing]
        self.fly(n, ("dir", dx, dy), speed)

    def step_rot(self, n, k, speed):
        """Flies one tick along rotation k (a strafe or an evade)."""
        self.fly(n, ("dir", *ROT[k]), speed)

    def heading_goal(self, n, travel):
        """The heading to turn toward, in millidegrees, and whether it is only the direction of travel."""
        if n.react and n.react["kind"] == "turn":
            fx, fy = n.react["from"]
            return rot_toward(fx - n.x, fy - n.y, n.facing) * 9000, False
        for g in (n.aim_goal, n.tell_face, n.want_face):
            if g is not None:
                return g * 9000, False
        if n.want_spin:
            return n.heading + n.want_spin, False
        if travel is not None:
            return travel * 9000, True
        return None, False

    def fly(self, n, req, speed):
        """One tick of flight. req is None (stop), ("point", x, y, brake) or ("dir", dx, dy)."""
        n.moved = True
        vec = None
        travel = None
        if req is not None:
            vec = (req[1] - n.x, req[2] - n.y) if req[0] == "point" else (req[1], req[2])
            if vec != (0, 0):
                travel = rot_toward(*vec, n.facing)
        drone = self.flight(n) == "drone"
        # a ship within a pixel of its point is there: it neither turns toward it nor thrusts
        there = not drone and req is not None and req[0] == "point" and vec[0] ** 2 + vec[1] ** 2 <= 1000 * 1000
        if there:
            travel = None
        goal, by_travel = self.heading_goal(n, travel)
        budget = speed * 10
        if drone:
            n.vx = n.vy = 0
            arrived = False
            if req is not None:
                dist = isqrt(vec[0] * vec[0] + vec[1] * vec[1])
                if req[0] == "point" and dist <= budget:
                    n.x, n.y = req[1], req[2]
                    arrived = True
                elif dist:
                    n.x = max(0, min(16383999, n.x + tdiv(vec[0] * budget, dist)))
                    n.y = max(0, min(16383999, n.y + tdiv(vec[1] * budget, dist)))
            # as before 0.16.0, a drone faces its move only while still moving, not on the arrival tick
            if goal is not None and not (arrived and by_travel):
                n.heading = goal % 360000
            n.facing = rot_of_mdeg(n.heading)
            self.after_turn(n)
            return arrived
        # a ship: turn at most turn_cap, the shorter way (clockwise on a tie), without passing the goal
        if goal is not None:
            diff = (goal - n.heading) % 360000
            if diff and diff <= 180000:
                n.heading = (n.heading + min(diff, n.turn_cap)) % 360000
            elif diff:
                n.heading = (n.heading - min(360000 - diff, n.turn_cap)) % 360000
        n.facing = rot_of_mdeg(n.heading)
        self.after_turn(n)
        want = (0, 0)
        if req is not None and not there:
            cap = min(n.top, budget)
            if req[0] == "point" and req[3]:
                cap = min(cap, isqrt(2 * n.accel * isqrt(vec[0] * vec[0] + vec[1] * vec[1])))
            d = abs(n.facing - travel) % 40 if travel is not None else 0
            if not (by_travel and min(d, 40 - d) > 1):
                want = limit(vec, cap)
        dx, dy = limit((want[0] - n.vx, want[1] - n.vy), n.accel)
        n.vx, n.vy = limit((n.vx + dx, n.vy + dy), n.top)
        ox, oy = n.x, n.y
        n.x, n.y = n.x + n.vx, n.y + n.vy
        if not 0 <= n.x <= 16383999:
            n.x, n.vx = max(0, min(16383999, n.x)), 0
        if not 0 <= n.y <= 16383999:
            n.y, n.vy = max(0, min(16383999, n.y)), 0
        if req is None or req[0] != "point":
            return False
        tx, ty = req[1], req[2]
        if (tx - n.x) ** 2 + (ty - n.y) ** 2 <= 1000 * 1000:
            return True
        return (tx - ox) * (tx - n.x) + (ty - oy) * (ty - n.y) <= 0

    def after_turn(self, n):
        if n.tell_face is not None and n.facing == n.tell_face:
            n.tell_face = None


def limit(v, b):
    """v, scaled down to length b (toward zero, by the ceiling of its length) when it is longer."""
    vx, vy = v
    l2 = vx * vx + vy * vy
    if b <= 0:
        return 0, 0
    if l2 <= b * b:
        return vx, vy
    ln = isqrt(l2)
    if ln * ln != l2:
        ln += 1
    return tdiv(vx * b, ln), tdiv(vy * b, ln)


# ---------------------------------------------------------------- the engine

MAP_PX = 16384  # positions are clamped to 0..MAP_PX - 1, in pixels
MAX_HIT_DAMAGE = 1_000_000  # the most one hit may do, or one heal restore
MAX_SHOT_OFFSET = 4096  # how far a script pattern's shot may be from its emitter


def on_map(v):
    return max(0, min(MAP_PX - 1, v))


def script_failure(answer):
    """The error of an answer that makes a script call fail, or None."""
    if isinstance(answer, dict) and answer.get("error") in ("failed", "timeout"):
        return answer["error"]
    return None


def script_error(w, n, name, error):
    w.emit("script_error", npc=n.index if n is not None else None, name=name, error=error)


def script_condition(w, n, name):
    """A script: condition; false when the call fails."""
    answer = w.scripts.get(name, False)
    error = script_failure(answer)
    if error:
        script_error(w, n, name, error)
        return False
    return bool(answer)


def run_npc(inp):
    try:
        w = World(inp)
    except ValueError:
        return {"error": "bad_input"}
    ticks = inp["ticks"]
    for t in range(ticks + 1):
        w.t = t
        tick(w)
    final = []
    for n in w.npcs:
        final.append({"npc": n.index, "id": n.id, "alive": n.alive, "x": n.x // 1000, "y": n.y // 1000,
                      "hp": n.hp, "hp_max": n.hp_max, "state": n.state, "phase": n.phase,
                      "target": n.target})
    return {"events": w.events, "npcs": final}


def tick(w: World):
    signals = w.signals_next
    w.signals_next = []
    # 1. the script
    for _, s in [e for e in w.script if e[1]["tick"] == w.t]:
        script_entry(w, s)
    # 2. spawns
    for _, s in [e for e in w.spawns if e[1].get("tick", 0) == w.t]:
        m = w.spawn(s["npc"], (s["at"][0] * 1000, s["at"][1] * 1000), s.get("params"), s.get("group"))
        # since 0.32.0: the spawn's host calls, in order, right after its NPC is made and before it first
        # updates; a spawn not made drops them, unreported
        if m is not None:
            for c in s.get("calls") or []:
                host_call(w, m, c)
    spawners(w)
    respawns(w)
    # 3. each NPC in spawn order
    for n in list(w.npcs):
        if n.alive:
            update(w, n, signals)
    if w.sample and w.t % w.sample == 0:
        for n in w.npcs:
            if n.alive:
                w.emit("pos", npc=n.index, x=n.x // 1000, y=n.y // 1000, hp=n.hp, state=n.state, rot=n.facing,
                       vx=n.vx, vy=n.vy)


def spawners(w):
    """Each spawner fills up at once when the run starts; after that, respawn_s × RespawnScale after it first
    has fewer than max_alive, it spawns up to group_size more."""
    rs = ppm(w.std("RespawnScale"))
    for sp in w.spawners + list(w.mspawners.values()):
        d = sp["d"]
        sp["alive"] = [m for m in sp["alive"] if m.alive]
        cap = d["max_alive"] if d["max_alive"] is not None else d["group_size"]
        if len(sp["alive"]) >= cap:
            sp["short_since"] = None
            continue
        if sp.get("started"):
            if rs == 0:
                continue
            if sp.get("short_since") is None:
                sp["short_since"] = w.t
            if w.t < sp["short_since"] + d["respawn_s"] * 100 * rs // PPM:
                continue
        while len(sp["alive"]) < cap:
            before = len(sp["alive"])
            count = min(d["group_size"], cap - len(sp["alive"]))
            group = f"{sp['group']}:{w.t}:{len(sp['alive'])}"
            for _ in range(count):
                if d["region"] not in w.places.geo:
                    break
                x, y = w.places.random_point(w.rng, sp["stream"], d["region"])
                m = w.spawn(d["npc"], (x * 1000, y * 1000), d["params"], group, spawner=sp)
                if m:
                    sp["alive"].append(m)
            if sp.get("started") or len(sp["alive"]) == before:
                break
        sp["started"] = True
        sp["short_since"] = None


def respawns(w):
    for n in w.npcs:
        if not n.alive and n.respawn_at is not None and w.t >= n.respawn_at:
            n.respawn_at = None
            n.alive = True
            w.reset_npc(n)
            n.x, n.y = n.home
            w.emit("spawn", npc=n.index, id=n.id, x=n.x // 1000, y=n.y // 1000, hp=n.hp, respawn=True)


# since 0.29.0: the host calls a server module makes through a handle, each answered by its event or by
# call_refused (do, npc, why): dead for an NPC not alive, unknown for a state it does not have or an encounter
# it has not got
HOST_CALLS = ("set_state", "say", "set_encounter_open", "use_skill", "move_to", "damage")


def host_call(w, n, s):
    do = s["do"]

    def refuse(why):
        w.emit("call_refused", do=do, npc=n.index, why=why)

    if not n.alive:
        return refuse("dead")
    if do == "set_state":
        if s["state"] not in {x["id"] for x in n.d["behaviour"]["states"]}:
            return refuse("unknown")
        # exactly a taken transition; its own state is no change, as on never enters its own state
        if s["state"] != n.state:
            enter_state(w, n, s["state"], "host")
    elif do == "say":
        w.emit("say", npc=n.index, text=s["text"], to="local")
    elif do == "set_encounter_open":
        if n.encounter is None:
            return refuse("unknown")
        n.late_open = s["open"]
        w.emit("encounter", npc=n.index, state=n.encounter, late_join="open" if s["open"] else "locked")
    elif do == "use_skill":
        # a skill a phase runs in the background is not one for the main slot
        background = {sid for ph in n.d["phase"] for sid in ph["background"]}
        if s["skill"] not in {x["id"] for x in n.d["skill"]} or s["skill"] in background:
            return refuse("unknown")
        pid = s.get("pid")
        if pid is not None and not (w.players[pid].alive and w.players[pid].present):
            return refuse("unknown")
        if forced_blocked(w, n):
            return refuse("busy")
        # a second use_skill before the first starts replaces it, with no refusal for the first
        n.forced = {"skill": s["skill"], "pid": pid}
    elif do == "move_to":
        if (w.state_def(n) or {}).get("kind") == "return":
            return refuse("busy")
        n.host_move = {"to": (on_map(s["x"]) * 1000, on_map(s["y"]) * 1000), "arrived": False}
    elif do == "damage":
        pid = s.get("pid")
        if pid is not None and not (w.players[pid].alive and w.players[pid].present):
            return refuse("unknown")
        host_damage(w, n, pid, min(s["amount"], MAX_HIT_DAMAGE))


def host_damage(w, n, pid, amount):
    """since 0.37.0: a host's damage: the amount as given (no armour, part or phase multiplier) to the body. Blocked
    as a hit is by invulnerability, a shield or a friendly attitude, and, with a pid, by an encounter locked against
    that player. With a pid it counts as that player's hit (threat, share, attacked and hit, social aggro, and the
    kill); without one it gives no threat or share, raises nothing, and a kill is credited to no one."""
    d = n.d
    blocked = d["stats"]["invulnerable"] or n.shield_until is not None or d["attitude"] == "friendly"
    if pid is not None and n.encounter == "engaged" and not lateopen(w, n) and pid not in n.engaged_set:
        blocked = True
    if blocked:
        w.emit("hit", npc=n.index, pid=pid, part=None, amount=0, kind="blocked", by="host")
        return
    if pid is not None:
        n.threat[pid] = n.threat.get(pid, 0) + amount * 1000
        n.damage[pid] = n.damage.get(pid, 0) + amount
        n.events_next.append("attacked")
        if "hit" not in n.events_next:
            n.events_next.append("hit")
        n.hit_from = w.ppos(w.players[pid])
    n.hp = max(0, n.hp - amount)
    if n.hp == 0:
        w.emit("hit", npc=n.index, pid=pid, part=None, amount=amount, kind="kill", by="host")
        die(w, n, pid)
        return
    w.emit("hit", npc=n.index, pid=pid, part=None, amount=amount, kind="hit", by="host")
    if pid is not None:
        social(w, n, pid)


def roll_loot(w, s):
    """since 0.37.0: a host loot roll: the pack's loot table for the player with the whole share, as a death rolls
    it, from the stream loot:host. A table the pack does not have is refused as unknown, with table in place of
    npc."""
    tid = s["table"]
    if tid not in w.pack.loot_data:
        w.emit("call_refused", do="roll_loot", table=tid, why="unknown")
        return
    lt = w.std("LootTable")
    if lt == "off":
        return
    table = w.pack.loot_data[tid]
    variant = (table["variants"] or {}).get("generous") if lt == "generous" else None
    loot_rows(w, s["pid"], PPM, table["drops"] or [], variant, "loot:host", {"table": tid})


def forced_blocked(w, n):
    """since 0.30.0: a host use_skill is refused, or dropped while it waits, in return or flee or after a hard
    enrage."""
    return (w.state_def(n) or {}).get("kind") in ("return", "flee") or n.enrage == "hard"


def forced_skill(w, n):
    """since 0.30.0: a host use_skill takes the main slot on the first tick it is free and its skill's cooldown
    is over, with a target (its pid, or the NPC's), ignoring when, range, the gap and the phase's list. True when
    it started, or when it is ready and holds the slot freed this tick: no ordinary main skill starts then."""
    f = n.forced
    if w.t < n.cooldown.get(f["skill"], 0):
        return False
    if f["pid"] is None and n.target is None:
        return False
    # it starts on the tick after the slot frees, whether a main run, a sequence or a phase change freed it;
    # on that tick no ordinary main skill takes the slot ahead of it
    if w.t <= n.freed_at:
        return True
    n.forced = None
    start_skill(w, n, skill_def(n, f["skill"]), pid=f["pid"])
    return True


# since 0.31.0: a run's module spawners are limited to this many at once
MAX_MODULE_SPAWNERS = 32


def spawner_call(w, s):
    """since 0.31.0: a module's spawner_add and spawner_stop. A refusal is a call_refused with the number in place
    of an npc."""
    do, num = s["do"], s["number"]

    def refuse(why):
        w.emit("call_refused", do=do, number=num, why=why)

    if do == "spawner_stop":
        if num not in w.mspawners:
            return refuse("unknown")
        # it spawns no more; its NPCs stay
        del w.mspawners[num]
        return
    nid, region = s["id"], s["region"]
    params = s.get("params") or {}
    geo = w.places.geo.get(region)
    # an area is one of the kinds resolve_area takes: a point, a path or gates is not one
    if nid not in w.pack.npc_data or geo is None or geo[0] not in ("circle", "rect", "polygon", "region", "tiles") \
            or any(p not in params for p in w.pack.npc_params.get(nid, [])):
        return refuse("unknown")
    if num in w.mspawners:
        return refuse("busy")
    if len(w.mspawners) >= MAX_MODULE_SPAWNERS:
        return refuse("limit")
    # an optional member given as null is as if absent
    gs = s.get("group_size")
    gs = 1 if gs is None else gs
    w.mspawners[num] = {"d": {"npc": nid, "region": region, "group_size": gs, "max_alive": s["max_alive"],
                              "respawn_s": s["respawn_s"], "params": dict(params)},
                        "alive": [], "refused": False, "stream": f"spawn:m{num}", "group": f"spawnerm{num}"}


def script_entry(w, s):
    do = s["do"]
    if do in ("spawner_add", "spawner_stop"):
        return spawner_call(w, s)
    if do == "roll_loot":
        return roll_loot(w, s)
    # since 0.10.0: an entry whose do lists npc, naming an index the run has not made yet, does nothing
    if "npc" in SCRIPT_NEEDS.get(do, ()) and s["npc"] >= len(w.npcs):
        return
    if do == "hit":
        n = w.npcs[s["npc"]]
        # negative damage is refused; more than the most one hit may do is clamped
        if n.alive and s["damage"] >= 0:
            hit(w, n, s["pid"], s.get("part"), "bullet" if s.get("weapon") is None else s["weapon"], min(s["damage"], MAX_HIT_DAMAGE))
    elif do == "heal":
        n = w.npcs[s["npc"]]
        if n.alive:
            before = n.hp
            n.hp = max(before, min(n.hp_max, n.hp + max(0, min(s["amount"], MAX_HIT_DAMAGE))))
            w.emit("heal", npc=n.index, amount=n.hp - before)
    elif do in HOST_CALLS:
        host_call(w, w.npcs[s["npc"]], s)
    elif do == "reset":
        n = w.npcs[s["npc"]]
        if not n.alive:
            return
        if n.encounter is not None:
            reset_encounter(w, n)
        else:
            w.reset_npc(n)
            n.x, n.y = n.home
            w.emit("reset", npc=n.index, x=n.x // 1000, y=n.y // 1000, hp=n.hp)
    elif do == "death":
        p = w.players[s["pid"]]
        p.alive = False
        for n in w.npcs:
            n.threat.pop(p.pid, None)
    elif do == "respawn":
        w.players[s["pid"]].alive = True
    elif do == "ship_change":
        # since 0.35.0: ship 9 is spectator mode, in which the player is not living (as after a death) until a
        # change to a ship; like a death it drops them from every NPC's threat at once, before any NPC's aggro
        # or encounter trigger reads it this tick
        p = w.players[s["pid"]]
        p.ship = s["ship"]
        p.spectating = s["ship"] == 9
        if p.spectating:
            for n in w.npcs:
                n.threat.pop(p.pid, None)
    elif do == "leave":
        p = w.players[s["pid"]]
        p.present = False
        for n in w.npcs:
            n.threat.pop(p.pid, None)
    elif do == "enter":
        w.players[s["pid"]].present = True
    elif do == "signal":
        w.signals_next.append((s.get("npc"), s["name"]))
    elif do == "engage":
        n = w.npcs[s["npc"]]
        if n.alive and n.encounter == "idle":
            engage(w, n)
    elif do == "open":
        dialog_open(w, w.npcs[s["npc"]], w.players[s["pid"]])
    elif do == "pick":
        dialog_pick(w, w.npcs[s["npc"]], w.players[s["pid"]], s["node"], s["option"])
    elif do == "close":
        n = w.npcs[s["npc"]]
        held = n.__dict__.setdefault("dialog", {})
        if held.get(s["pid"]) is not None and held[s["pid"]] == s.get("node", held[s["pid"]]):
            held[s["pid"]] = None


# ---- damage

def hit(w, n, pid, part, weapon, damage):
    p = w.players[pid]
    if not p.alive:
        return
    d = n.d
    kind = "hit"
    amount = damage
    mult = PPM
    target_part = None
    if part is not None:
        target_part = next((x for x in d["part"] if x["id"] == part), None)
    blocked = d["stats"]["invulnerable"] or n.shield_until is not None or n.state == "__never__"
    if n.encounter == "engaged" and not lateopen(w, n) and pid not in n.engaged_set:
        blocked = True
    if target_part is not None:
        st = n.parts[target_part["id"]]
        if not st["active"] or st["destroyed"]:
            blocked = True
        mult = ppm(target_part["mult"])
    if d["attitude"] == "friendly":
        blocked = True
    armor = d["stats"]["armor"]
    arm = ppm(armor[weapon]) if armor and weapon in armor else PPM
    ph = current_phase(n)
    dm = ppm(ph["damage_mult"]) if ph else PPM
    if blocked:
        w.emit("hit", npc=n.index, pid=pid, part=part, amount=0, kind="blocked")
        return
    amount = damage * arm // PPM * mult // PPM * dm // PPM
    if mult > PPM:
        kind = "weak_point"
    n.threat[pid] = n.threat.get(pid, 0) + amount * 1000
    n.damage[pid] = n.damage.get(pid, 0) + amount
    n.events_next.append("attacked")
    if amount > 0:
        # since 0.16.0: hit, with the attacker's position for the reaction; the last one wins
        if "hit" not in n.events_next:
            n.events_next.append("hit")
        n.hit_from = w.ppos(p)
    if target_part is not None and target_part["hp"] is not None:
        st = n.parts[target_part["id"]]
        st["hp"] = max(0, st["hp"] - amount)
        w.emit("hit", npc=n.index, pid=pid, part=part, amount=amount, kind=kind)
        if st["hp"] == 0:
            st["destroyed"] = True
            st["active"] = False
            w.emit("part", npc=n.index, part=part, state="destroyed")
            if target_part["on_destroy"]:
                start_sequence(w, n, target_part["on_destroy"], "part")
        social(w, n, pid)
        return
    n.hp = max(0, n.hp - amount)
    if n.hp == 0:
        w.emit("hit", npc=n.index, pid=pid, part=part, amount=amount, kind="kill")
        die(w, n, pid)
        return
    w.emit("hit", npc=n.index, pid=pid, part=part, amount=amount, kind=kind)
    social(w, n, pid)


def lateopen(w, n):
    # since 0.29.0: a host's set_encounter_open overrides late_join
    if n.late_open is not None:
        return n.late_open
    lj = n.d["encounter"]["late_join"]
    if lj == "setting":
        return w.std("LateJoin") == "open"
    return lj == "open"


def social(w, n, pid):
    so = n.d["behaviour"]["social"]
    if not so:
        return
    for m in w.npcs:
        if m is n or not m.alive or m.d["behaviour"]["social"] is None:
            continue
        if m.d["behaviour"]["social"]["group"] != so["group"]:
            continue
        if w.dist2(n.x, n.y, m.x, m.y) > (so["radius"] * 1000) ** 2:
            continue
        if pid not in m.threat:
            m.threat[pid] = 1000
            m.events_next.append("ally_attacked")


def die(w, n, killer):
    n.alive = False
    contributors = sorted(n.damage)
    w.emit("death", npc=n.index, killer=killer, contributors=contributors)
    if n.encounter:
        n.encounter = "defeated"
        enc = n.d["encounter"]
        w.emit("encounter", npc=n.index, state="defeated", announce=enc["announce"]["defeat"] if enc["announce"] else "")
        rs = ppm(w.std("RespawnScale"))
        if enc["respawn"] > 0 and rs > 0:
            n.respawn_at = w.t + enc["respawn"] * 100 * rs // PPM
    rewards(w, n)


def rewards(w, n):
    total = sum(n.damage.values())
    if total == 0:
        return
    pids = sorted(n.damage)
    count = len(pids)
    bonus = PPM + 100000 * min(count - 1, 3)
    r = n.d["rewards"]
    xs = ppm(w.std("XpScale"))
    for pid in pids:
        p = w.players[pid]
        share = n.damage[pid] * PPM // total
        if r and r["xp"] is not None:
            base = r["xp"]
            f = PPM
        else:
            base = 10 * n.d["level"]
            delta = p.level - n.d["level"]
            f = PPM if delta <= 0 else max(100000, PPM - 90000 * delta)
        xp = base * f // PPM * share // PPM * bonus // PPM * xs // PPM
        if xp > 0:
            w.emit("xp", pid=pid, npc=n.index, amount=xp, reason="kill")
    loot(w, n, pids, total)


def loot(w, n, pids, total):
    r = n.d["rewards"]
    if not r:
        return
    lt = w.std("LootTable")
    if lt == "off":
        return
    if r["loot"] is not None:
        table = w.pack.loot_data[r["loot"]]
        drops = table["drops"]
        variant = (table["variants"] or {}).get("generous") if lt == "generous" else None
    else:
        drops = r["drops"] or []
        variant = None
    if not drops:
        return
    for pid in pids:
        loot_rows(w, pid, n.damage[pid] * PPM // total, drops, variant, f"loot:{n.index}", {"npc": n.index})


def loot_rows(w, pid, share, drops, variant, stream, by):
    """One player's rolls of drops with share (millionths), from stream; each row names its source by (npc, or
    since 0.37.0 a host roll's table)."""
    cs = ppm(variant["chance_scale"]) if variant else PPM
    ps = ppm(variant["points_scale"]) if variant else PPM
    crs = ppm(variant["credits_scale"]) if variant else PPM
    ls = ppm(w.std("LootScale"))
    for d in drops:
        if share < ppm(d["min_share"]):
            continue
        chance = min(PPM, ppm(d["chance"]) * ls // PPM * cs // PPM)
        need = chance * 100 // PPM
        roll = w.rng.below(stream, 100) + 1
        won = roll <= need
        row = {"pid": pid, **by, "roll": roll, "need": need, "won": won}
        if d["points"] is not None:
            amt = d["points"] * ps // PPM
            if d["split"] == "share":
                amt = amt * share // PPM
            row.update(kind="points", amount=amt)
        elif d["credits"] is not None:
            row.update(kind="credits", amount=d["credits"] * crs // PPM)
        else:
            row.update(kind="item", item=d["item"], amount=d["count"])
        w.emit("loot", **row)


# ---- the per-NPC update

def update(w, n, signals):
    events = n.events_next
    n.events_next = []
    for target, name in signals:
        if target is None or target == n.index:
            events.append(f"signal {name}")
    t = w.t
    beh = n.d["behaviour"]
    # threat upkeep, once a second of the NPC's life
    if (t - n.born) > 0 and (t - n.born) % 100 == 0:
        for pid in list(n.threat):
            p = w.players[pid]
            if p.alive and p.present and w.dist2(n.x, n.y, *w.ppos(p)) <= (NEAR_THREAT_RANGE * 1000) ** 2:
                n.threat[pid] += 1000
            n.threat[pid] = n.threat[pid] * 98 // 100
    if n.shield_until is not None and t >= n.shield_until:
        n.shield_until = None
        w.emit("shield", npc=n.index, on=False, ms=0)
    in_return = (w.state_def(n) or {}).get("kind") == "return"
    # aggro
    if n.d["attitude"] == "hostile" and beh["aggro_radius"] > 0 and not n.threat and not in_return:
        best = None
        for p in w.living():
            if p.freq == n.d["stats"]["freq"]:
                continue
            d2 = w.dist2(n.x, n.y, *w.ppos(p))
            if d2 <= (beh["aggro_radius"] * 1000) ** 2 and (best is None or (d2, p.pid) < best):
                best = (d2, p.pid)
        if best:
            n.threat[best[1]] = 1000
            social(w, n, best[1])
    # encounter trigger
    enc = n.d["encounter"]
    if enc and n.encounter == "idle":
        area = w.resolve_area(n, enc["trigger"]) if enc["trigger"] != "command" else None
        inside = [p.pid for p in w.living() if area and w.places.inside(area, *[c // 1000 for c in w.ppos(p)])]
        if inside or n.threat:
            engage(w, n)
    # target
    live = {pid: v for pid, v in n.threat.items() if w.players[pid].alive and w.players[pid].present}
    n.threat = live
    if n.threat:
        top = w.ranked(n)[0]
        if n.target is None:
            n.target = top
            n.target_switch = t
            events.append("aggro")
            w.emit("aggro", npc=n.index, pid=top)
            if not n.engaged and not enc:
                n.engaged = True
                n.engage_tick = t
                w.rescale(n, len(n.threat))
                if n.d["phase"] and n.phase == 0:
                    enter_phase(w, n, 1)
        elif top != n.target and (n.target not in n.threat or t - n.target_switch >= 100):
            if n.threat.get(top, 0) > n.threat.get(n.target, -1):
                n.target = top
                n.target_switch = t
                w.emit("target", npc=n.index, pid=top)
        if n.d["scale"] and n.d["scale"]["on"] == "engaged" or (n.engaged and not enc):
            w.rescale(n, len(n.threat))
    elif n.target is not None:
        n.target = None
        events.append("no_target")
        w.emit("target", npc=n.index, pid=None)
    # encounter wipe
    if enc and n.encounter == "engaged":
        area = w.resolve_area(n, enc["trigger"]) if enc["trigger"] != "command" else None
        alive_in = [pid for pid in n.engaged_set if w.players[pid].alive and w.players[pid].present
                    and (area is None or w.places.inside(area, *[c // 1000 for c in w.ppos(w.players[pid])]))]
        if not alive_in:
            if n.wipe_since is None:
                n.wipe_since = t
            if t - n.wipe_since >= enc["reset_after"] * 100:
                reset_encounter(w, n)
                return
        else:
            n.wipe_since = None
    # hp crossings
    if n.hp != n.hp_prev:
        for tr in beh["on"] + [{"when": b["when"]} for b in (n.d["dialogue"] or {}).get("barks", [])]:
            he = hp_event(tr["when"])
            if he and crossed(n.hp_prev, n.hp, n.hp_max, *he) and tr["when"] not in events:
                events.append(tr["when"])
        n.hp_prev = n.hp
    # player_near / player_far
    for tr in beh["on"] + [{"when": b["when"]} for b in (n.d["dialogue"] or {}).get("barks", [])]:
        parts = tr["when"].split()
        if parts[0] in ("player_near", "player_far"):
            r = int(parts[1])
            count = sum(1 for p in w.living() if w.dist2(n.x, n.y, *w.ppos(p)) <= (r * 1000) ** 2)
            was = n.near.get(r, 0)
            if was == 0 and count > 0 and f"player_near {r}" not in events:
                events.append(f"player_near {r}")
            if was > 0 and count == 0 and f"player_far {r}" not in events:
                events.append(f"player_far {r}")
    for tr in beh["on"] + [{"when": b["when"]} for b in (n.d["dialogue"] or {}).get("barks", [])]:
        parts = tr["when"].split()
        if parts[0] in ("player_near", "player_far"):
            r = int(parts[1])
            n.near[r] = sum(1 for p in w.living() if w.dist2(n.x, n.y, *w.ppos(p)) <= (r * 1000) ** 2)
    # leash
    lsh = beh["leash"]
    if lsh and not in_return:
        out = False
        if lsh["radius"] is not None and w.dist2(n.x, n.y, *n.home) > (lsh["radius"] * 1000) ** 2:
            out = True
        area = w.resolve_area(n, lsh["region"])
        if area and not w.places.inside(area, n.x // 1000, n.y // 1000):
            out = True
        if out:
            events.append("leash")
            w.emit("leash", npc=n.index)
    # phases and enrage
    check_phase(w, n, events)
    check_enrage(w, n)
    # timers
    for tr in beh["on"]:
        parts = tr["when"].split()
        if parts[0] == "timer" and (tr["from"] == n.state or tr["from"] == "*") \
                and t - n.state_tick == int(parts[1]) // 10:
            events.append(tr["when"])
    # transitions: the first entry, in order, whose event happened
    for tr in beh["on"]:
        if (tr["from"] == n.state or tr["from"] == "*") and tr["when"] in events and tr["to"] != n.state:
            enter_state(w, n, tr["to"], tr["when"])
            break
    else:
        if "hit" in events and n.hit_from is not None:
            start_reaction(w, n)
    barks(w, n, events)
    if not n.alive:
        return
    skills(w, n)
    if n.alive:
        movement(w, n, events)


def crossed(prev, now, full, op, frac):
    a, b = prev * PPM, now * PPM
    lim = frac * full
    f = {"<": lambda v: v < lim, "<=": lambda v: v <= lim, ">": lambda v: v > lim, ">=": lambda v: v >= lim}[op]
    return f(b) and not f(a)


def script_behaviour(w, n):
    st = w.state_def(n) or {}
    if st.get("kind") == "script":
        w.emit("script", npc=n.index, fn=st["fn"], call="behaviour")


def enter_state(w, n, to, why):
    w.emit("state", npc=n.index, **{"from": n.state, "to": to, "why": why})
    n.state = to
    n.state_tick = w.t
    n.patrol = {"i": 0, "dir": 1, "wait_until": None, "done": False}
    n.wander_goal = None
    n.orbit_k = None
    n.dash_done = False
    n.state_move = None
    n.react = None
    n.hit_from = None
    # since 0.30.0: a taken transition ends a host move_to's move or hold
    n.host_move = None
    script_behaviour(w, n)
    if (w.state_def(n) or {}).get("kind") == "return":
        n.threat = {}
        n.target = None
        n.run = None
        n.bg_runs = {}


def engage(w, n):
    enc = n.d["encounter"]
    n.encounter = "engaged"
    n.engaged = True
    n.engage_tick = w.t
    area = w.resolve_area(n, enc["trigger"]) if enc["trigger"] != "command" else None
    n.engaged_set = {p.pid for p in w.living() if area is None or
                     w.places.inside(area, *[c // 1000 for c in w.ppos(p)])} | set(n.threat)
    for pid in sorted(n.engaged_set):
        n.threat.setdefault(pid, 1000)
    w.emit("encounter", npc=n.index, state="engaged", players=sorted(n.engaged_set), lock=enc["lock"],
           announce=enc["announce"]["engage"] if enc["announce"] else "")
    w.rescale(n, len(n.engaged_set))
    if n.d["phase"] and n.phase == 0:
        enter_phase(w, n, 1)


def reset_encounter(w, n):
    enc = n.d["encounter"]
    w.emit("encounter", npc=n.index, state="resetting", announce=enc["announce"]["reset"] if enc["announce"] else "")
    w.reset_npc(n)
    n.x, n.y = n.home
    n.encounter = "idle"
    w.emit("encounter", npc=n.index, state="idle", hp=n.hp)


# ---- phases

def current_phase(n):
    return n.d["phase"][n.phase - 1] if n.phase else None


def enter_phase(w, n, k):
    ph = n.d["phase"][k - 1]
    old = current_phase(n)
    n.phase = k
    n.phase_start = w.t
    w.emit("phase", npc=n.index, phase=k, id=ph["id"], banner=ph["banner"])
    steps = list(old["on_exit"]) if old else []
    length = max([s["at_ms"] for s in steps] + [0]) + 10 if steps else 0
    steps += [dict(s, at_ms=s["at_ms"] + length) for s in ph["on_enter"]]
    if n.run:
        n.freed_at = w.t
    n.run = None
    n.cycle_i = 0
    if ph["state"] is not None and ph["state"] != n.state:
        enter_state(w, n, ph["state"], f"phase {k}")
    if steps:
        start_sequence(w, n, steps, "phase")
    n.move = None
    if f"phase {k}" not in n.events_next:
        n.events_next.append(f"phase {k}")


def check_phase(w, n, events):
    ph = current_phase(n)
    if not ph or n.phase >= len(n.d["phase"]):
        return
    done = False
    if ph["until_hp"] is not None and n.hp * PPM <= ppm(ph["until_hp"]) * n.hp_max:
        done = True
    if ph["until_ms"] is not None and (w.t - n.phase_start) * 10 >= ph["until_ms"]:
        done = True
    if ph["until_parts"] is not None and all(n.parts[p]["destroyed"] for p in ph["until_parts"]):
        done = True
    if done:
        enter_phase(w, n, n.phase + 1)


def check_enrage(w, n):
    en = n.d["enrage"]
    if not en or not n.engaged or n.engage_tick is None:
        return
    el = (w.t - n.engage_tick) // 100
    if en["hard_at"] is not None and el >= en["hard_at"] and n.enrage != "hard":
        n.enrage = "hard"
        n.run = None
        w.emit("enrage", npc=n.index, stage="hard")
    elif en["soft_at"] is not None and el >= en["soft_at"] and n.enrage is None:
        n.enrage = "soft"
        w.emit("enrage", npc=n.index, stage="soft")


# ---- barks

def barks(w, n, events):
    dlg = n.d["dialogue"]
    if not dlg:
        return
    for i, b in enumerate(dlg["barks"]):
        if b["when"] not in events:
            continue
        if w.t - n.last_bark < 2000 or w.t - n.bark_last.get(i, -10 ** 9) < b["every_s"] * 100:
            continue
        line = b["lines"][w.rng.below(f"bark:{n.index}", len(b["lines"]))]
        to = sorted(p.pid for p in w.living() if w.dist2(n.x, n.y, *w.ppos(p)) <= (BARK_RANGE * 1000) ** 2)
        n.last_bark = w.t
        n.bark_last[i] = w.t
        w.emit("bark", npc=n.index, text=line, to=to)
        break


# ---- skills

def skill_def(n, sid):
    return next(s for s in n.d["skill"] if s["id"] == sid)


def schedule(steps, repeat=1, gap_ms=0):
    """(ms, step, volley) items in time order, and the total length in ms."""
    def end(s):
        if s["do"] == "emit":
            return s["at_ms"] + (s["shots"] - 1) * s["every_ms"]
        if s["do"] == "telegraph":
            return s["at_ms"] + s["ms"]
        return s["at_ms"]
    length = max(end(s) for s in steps) if steps else 0
    items = []
    for r in range(repeat):
        base = r * (length + gap_ms)
        for i, s in enumerate(steps):
            if s["do"] == "emit":
                for v in range(s["shots"]):
                    items.append((base + s["at_ms"] + v * s["every_ms"], i, s, v))
            else:
                items.append((base + s["at_ms"], i, s, 0))
    items.sort(key=lambda e: (e[0], e[1]))
    total = repeat * length + (repeat - 1) * gap_ms
    return items, total


def start_sequence(w, n, steps, kind):
    items, total = schedule(steps)
    n.seq = {"start": w.t, "items": items, "next": 0, "end": w.t + total // 10, "skill": None, "kind": kind}


def start_skill(w, n, sk, background=False, pid=None):
    items, total = schedule(sk["steps"], sk["repeat"], sk["repeat_gap_ms"])
    run = {"start": w.t, "items": items, "next": 0, "end": w.t + total // 10, "skill": sk["id"], "pid": pid}
    rate = w.rate(n)
    n.cooldown[sk["id"]] = w.t + sk["cooldown_ms"] * PPM // rate // 10
    w.emit("skill", npc=n.index, skill=sk["id"])
    if background:
        n.bg_runs[sk["id"]] = run
    else:
        n.run = run
    advance(w, n, run)
    if not background:
        finish_main(w, n)


def finish_main(w, n):
    """A main run is over once its last item has run and its end time has come; the next skill may start on the
    following tick at the earliest, after the gap."""
    run = n.run
    if run and run["next"] >= len(run["items"]) and w.t >= run["end"]:
        ph = current_phase(n)
        gap = ph["gap_ms"] if ph else 0
        n.gap_until = w.t + 1 + gap * PPM // w.rate(n) // 10
        n.run = None
        n.freed_at = w.t


def advance(w, n, run):
    # since 0.30.0: a host use_skill's pid is the target while its run's steps run
    n.run_pid = run.get("pid")
    try:
        advance_run(w, n, run)
    finally:
        n.run_pid = None


def advance_run(w, n, run):
    while run["next"] < len(run["items"]):
        ms, _, step, volley = run["items"][run["next"]]
        if run["start"] + ms // 10 > w.t:
            break
        if step["do"] == "emit" and emit(w, n, step, volley, run.get("skill"), run) == "hold":
            # since 0.16.0: an aimed volley waits for the nose; the rest of the run waits with it
            run["start"] += 1
            run["end"] += 1
            break
        run["next"] += 1
        run.pop("held", None)
        if step["do"] != "emit":
            do_step(w, n, step, volley, run.get("skill"))
        if not n.alive:
            return


def ready(w, n, sk):
    if w.t < n.cooldown.get(sk["id"], 0):
        return False
    tp = w.target_pos(n)
    if tp is None:
        return False
    d = isqrt(w.dist2(n.x, n.y, *tp)) // 1000
    if not sk["range"][0] <= d <= sk["range"][1]:
        return False
    if sk["when"] is not None and not evaluate(sk["when"], npc_ctx(w, n)):
        return False
    return True


def npc_ctx(w, n):
    def ctx(name, arg):
        if name == "hp":
            return n.hp * PPM // n.hp_max
        if name == "phase":
            return n.phase
        if name == "players":
            return len(n.threat)
        if name == "elapsed":
            return (w.t - n.engage_tick) // 100 if n.engage_tick is not None else 0
        if name == "part":
            return not n.parts[arg]["destroyed"]
        if name == "shielded":
            return n.shield_until is not None
        if name == "enraged":
            return n.enrage is not None
        if name == "script":
            return script_condition(w, n, arg)
        return False
    return ctx


def skills(w, n):
    t = w.t
    n.aim_goal = None
    # since 0.30.0: a host use_skill still waiting is dropped when the NPC enters return or flee or hard enrages
    # since 0.30.0: one waiting whose pid has died or left is dropped, unreported, as on a reset; this comes
    # before the busy drop, so a pid gone in the update the NPC enters a blocking state is not reported
    if n.forced and n.forced["pid"] is not None:
        p = w.players[n.forced["pid"]]
        if not (p.alive and p.present):
            n.forced = None
    # since 0.30.0: a host use_skill still waiting is dropped when the NPC enters return or flee or hard enrages
    if n.forced and forced_blocked(w, n):
        n.forced = None
        w.emit("call_refused", do="use_skill", npc=n.index, why="busy")
    # a running sequence (phase change, part destroyed) goes first
    if n.seq:
        advance(w, n, n.seq)
        if n.seq and n.seq["next"] >= len(n.seq["items"]) and t >= n.seq["end"]:
            n.seq = None
            n.gap_until = t + 1
            n.freed_at = t
        if n.seq:
            return
    for sid, run in list(n.bg_runs.items()):
        advance(w, n, run)
        if run["next"] >= len(run["items"]) and t >= run["end"]:
            del n.bg_runs[sid]
    if n.run:
        advance(w, n, n.run)
        finish_main(w, n)
        return
    free = n.target is not None and (w.state_def(n) or {}).get("kind") not in ("return", "flee")
    ph = current_phase(n)
    hard_on = n.enrage == "hard" and n.d["enrage"]["hard_skill"]
    if free and ph and not hard_on:
        for sid in ph["background"]:
            sk = skill_def(n, sid)
            if sid not in n.bg_runs and ready(w, n, sk):
                start_skill(w, n, sk, background=True)
    # since 0.30.0: a host use_skill, after the background starts; with a pid it needs no target of the NPC's own
    if n.forced and forced_skill(w, n):
        return
    if not free:
        return
    if hard_on:
        sk = skill_def(n, n.d["enrage"]["hard_skill"])
        if w.t >= n.gap_until:
            start_skill(w, n, sk)
        return
    if t < n.gap_until:
        return
    hard = (n.d["enrage"] or {}).get("hard_skill")
    ids = ph["skills"] if ph else [s["id"] for s in n.d["skill"] if s["id"] != hard]
    order = ph["order"] if ph else "weight"
    if not ids:
        return
    if order == "cycle":
        sk = skill_def(n, ids[n.cycle_i % len(ids)])
        if ready(w, n, sk):
            n.cycle_i += 1
            start_skill(w, n, sk)
        return
    choices = [skill_def(n, s) for s in ids if ready(w, n, skill_def(n, s))]
    if not choices:
        return
    if order == "random":
        sk = choices[w.rng.below(f"skill:{n.index}", len(choices))]
    else:
        total = sum(s["weight"] for s in choices)
        r = w.rng.below(f"skill:{n.index}", total)
        for s in choices:
            if r < s["weight"]:
                sk = s
                break
            r -= s["weight"]
    start_skill(w, n, sk)


def origin(w, n, skill):
    return n.x, n.y


def do_step(w, n, s, volley, skill):
    do = s["do"]
    if do == "telegraph":
        targets = w.select(n, s["target"]) if s["target"] else [None]
        targets = targets[:s["count"]]
        if s["at"] is not None:
            centres = [w.resolve_point(n, s["at"])]
        else:
            centres = [(n.x, n.y)]
        for who in targets:
            aim = w.aim_pos(n, who) if who is not None else None
            if s["angle_deg"] is not None:
                rot = rot_of_mdeg(n.facing * 9000 + s["angle_deg"] * 1000)
            elif aim is not None:
                rot = rot_toward(aim[0] - n.x, aim[1] - n.y, n.facing)
            else:
                rot = n.facing
            if s["tell"] == "face":
                n.tell_face = rot
            cx, cy = centres[0] if centres[0] else (n.x, n.y)
            if s["shape"] == "circle" and aim is not None and s["at"] is None:
                cx, cy = aim
            n.last_telegraph = aim if aim is not None else (cx, cy)
            w.emit("telegraph", npc=n.index, skill=skill, shape=s["shape"], x=cx // 1000, y=cy // 1000,
                   rot=[(rot + a * 40 // s["arms"]) % 40 for a in range(s["arms"])], size=s["size"],
                   size2=s["size2"], ms=s["ms"], hold_ms=s["hold_ms"], safe=s["safe"])
    elif do == "move":
        # since 0.30.0: a host use_skill's pid stays the target while its move step resolves
        n.move = {"s": s, "start": w.t, "k": None, "overshoot": None, "pid": n.run_pid}
    elif do in ("open", "close"):
        n.parts[s["part"]]["active"] = do == "open"
        w.emit("part", npc=n.index, part=s["part"], state="open" if do == "open" else "closed")
    elif do == "shield":
        n.shield_until = w.t + s["ms"] // 10
        w.emit("shield", npc=n.index, on=True, ms=s["ms"])
    elif do == "unshield":
        n.shield_until = None
        w.emit("shield", npc=n.index, on=False, ms=0)
    elif do == "bricks":
        path = w.resolve_path(n, s["at"]) or []
        w.emit("bricks", npc=n.index, path=[[x // 1000, y // 1000] for x, y in path], ms=s["ms"])
    elif do == "summon":
        at = w.resolve_point(n, s["at"]) if s["at"] is not None else (n.x, n.y)
        for _ in range(s["count"]):
            w.spawn(s["npc"], at or (n.x, n.y), s["params"], group=f"summon{n.index}", by=n.index)
    elif do == "say":
        w.emit("say", npc=n.index, text=s["text"], to=s["to"])
    elif do == "signal":
        w.signals_next.append((None, s["name"]))
        w.emit("signal", npc=n.index, name=s["name"])
    elif do == "heal":
        amt = s["amount"] if s["amount"] is not None else ppm(s["fraction"]) * n.hp_max // PPM
        before = n.hp
        n.hp = min(n.hp_max, n.hp + amt)
        w.emit("heal", npc=n.index, amount=n.hp - before)
    elif do == "restore":
        for pid in s["parts"]:
            p = next(x for x in n.d["part"] if x["id"] == pid)
            n.parts[pid] = {"hp": p["hp"], "active": p["active"], "destroyed": False}
            w.emit("part", npc=n.index, part=pid, state="restored")
    elif do == "script":
        w.emit("script", npc=n.index, fn=s["fn"])


def arc_rot(a, b):
    """How many rotations apart two rotations are, the shorter way."""
    d = abs(a - b) % 40
    return min(d, 40 - d)


def lead_point(w, who, tp):
    """Since 0.16.0: where a player will be in 10 ticks at its speed over the last tick."""
    p = w.players.get(who)
    if p is None or w.t == 0:
        return tp
    x0, y0 = p.pos(w.t - 1)
    x1, y1 = p.pos(w.t)
    return on_map(x1 + 10 * (x1 - x0)) * 1000, on_map(y1 + 10 * (y1 - y0)) * 1000


def emit(w, n, s, volley, skill, run):
    """One volley (since 0.16.0): it leaves the nose along the facing, once the facing is within aim_arc_deg of
    its aim; until then it is held ("hold") and asks to turn. Answers "hold" or "done"."""
    pat = "script" if s["pattern"].startswith("script:") else s["pattern"]
    sk = next((x for x in n.d["skill"] if x["id"] == skill), None) if skill else None
    sources = sk["emitters"] if sk and sk["emitters"] else [None]
    if pat in ("mines", "repel"):
        for src in sources:
            fire(w, n, s, volley, skill, src, None, False)
        return "done"
    who_list = w.select(n, s["target"]) if s["target"] else [None]
    if not who_list:
        return "done"
    who = None if s["target"] == "self" else who_list[0]
    aim = s["aim"] or ("lead" if s["lead"] else "direct")
    if who is not None:
        tp = w.aim_pos(n, who)
        if tp is None:
            return "done"
        if aim == "lead":
            tp = lead_point(w, who, tp)
        goal = rot_toward(tp[0] - n.x, tp[1] - n.y, n.facing)
    elif "held" in run:
        goal = run["held"]
    else:
        off = (s["angle_deg"] or 0) * 1000
        if pat == "spiral":
            off += (s["start_deg"] + volley * s["step_deg"]) * 1000
        elif pat == "sweep":
            sign = 1 if s["to_deg"] >= s["from_deg"] else -1
            off += (s["from_deg"] + sign * volley * s["step_deg"]) * 1000
        goal = rot_of_mdeg(n.facing * 9000 + off)
        run["held"] = goal
    if 9 * arc_rot(goal, n.facing) > s["aim_arc_deg"]:
        if n.aim_goal is None:
            n.aim_goal = goal
        return "hold"
    for src in sources:
        fire(w, n, s, volley, skill, src, who, who is not None and aim == "lead")
    return "done"


def fire(w, n, s, volley, skill, src, who, lead):
    pattern = s["pattern"]
    pat = "script" if pattern.startswith("script:") else pattern
    k = n.facing
    r = n.d["stats"]["radius"]
    nx = max(0, min(16383999, n.x + r * ROT[k][0])) // 1000
    ny = max(0, min(16383999, n.y + r * ROT[k][1])) // 1000
    kw = {"npc": n.index, "skill": skill, "pattern": pattern, "weapon": s["weapon"], "level": s["level"],
          "x": nx, "y": ny}
    if src is not None:
        kw["from"] = src
    if pat in ("aimed", "bomb", "thor", "sweep"):
        count = 1
    elif pat in ("spread", "ring"):
        count = s["count"]
    elif pat == "spiral":
        count = s["arms"]
    elif pat == "rain":
        gaps = set()
        while len(gaps) < s["gaps"]:
            gaps.add(w.rng.below(f"gaps:{n.index}", s["columns"]))
        count = s["columns"] - len(gaps)
        kw["at"] = [[nx, ny]] * count
        kw.pop("x")
        kw.pop("y")
    elif pat == "script":
        fn = pattern[len("script:"):]
        key = (n.index, fn)
        c = w.script_calls.get(key, 0)
        w.script_calls[key] = c + 1
        answers = w.scripts.get(fn)
        shots = answers[c] if isinstance(answers, list) and c < len(answers) else []
        error = script_failure(shots)
        if error:
            # a failed call fires nothing and reports no emit
            script_error(w, n, fn, error)
            return
        count = len(shots)
        kw["at"] = [[nx, ny]] * count
        kw["call"] = c
    elif pat == "mines":
        c, sp = s["count"], s["spacing"]
        if s["layout"] == "around":
            kw["at"] = [[n.x // 1000 + ROT[40 * i // c][0] * sp // 1000,
                         n.y // 1000 + ROT[40 * i // c][1] * sp // 1000] for i in range(c)] if c > 1 \
                else [[n.x // 1000, n.y // 1000]]
        elif s["layout"] == "trail":
            bx, by = ROT[(n.facing + 20) % 40]
            kw["at"] = [[n.x // 1000 + bx * sp * i // 1000, n.y // 1000 + by * sp * i // 1000] for i in range(c)]
        else:
            sel = w.select(n, s["target"]) if s["target"] else []
            tp = (w.aim_pos(n, sel[0]) if sel else None) or (n.x, n.y)
            kw["at"] = [[tp[0] // 1000, tp[1] // 1000] for _ in range(c)]
        count = c
    else:
        count = 0
    kw["rot"] = [] if pat in ("mines", "repel") else [k] * count
    if lead:
        kw["lead"] = True
    # the budget: count the projectiles, and keep the first ones it allows
    ok = w.budget(n, count)
    if ok < count:
        if "at" in kw:
            kw["at"] = kw["at"][:ok]
        kw["rot"] = kw["rot"][:ok]
        kw["dropped"] = count - ok
    w.emit("emit", **kw)


# ---- movement

def movement(w, n, events):
    """Step 3.11: the behaviour asks for a heading and a move, and the NPC flies them (since 0.16.0); with no
    move asked for it stops (a ship brakes)."""
    n.moved = False
    n.want_face = None
    n.want_spin = 0
    plan(w, n, events)
    if not n.moved:
        w.fly(n, None, 0)
    if n.react:
        n.react["i"] += 1
        if n.react["i"] >= REACTION_TICKS:
            n.react = None


def face_target(w, n):
    tp = w.target_pos(n)
    if tp:
        n.want_face = rot_toward(tp[0] - n.x, tp[1] - n.y, n.facing)


def start_reaction(w, n):
    """A hit no transition answered: the state's reaction, for REACTION_TICKS updates."""
    st = w.state_def(n) or {}
    kind = st.get("hit") or {"chase": "turn", "guard": "turn", "wander": "evade", "patrol": "evade"}.get(
        st.get("kind"), "none")
    fx, fy = n.hit_from
    n.hit_from = None
    if kind == "none":
        return
    n.react = {"kind": kind, "i": 0, "from": (fx, fy), "k": rot_toward(n.x - fx, n.y - fy, n.facing),
               "jink": st.get("evade") == "jink"}


def plan(w, n, events):
    t = w.t
    if n.move:
        n.run_pid = n.move.get("pid")
        try:
            if move_step(w, n, n.move):
                n.move = None
        finally:
            n.run_pid = None
        return
    # since 0.30.0: a host move_to replaces the movement, as a move step does, and holds at its point
    if n.host_move:
        hm = n.host_move
        there = w.step_toward(n, *hm["to"], w.speed(n, None))
        if there and not hm["arrived"]:
            hm["arrived"] = True
            w.emit("arrive", npc=n.index, x=hm["to"][0] // 1000, y=hm["to"][1] // 1000)
        return
    r = n.react
    if r and r["kind"] in ("flinch", "evade"):
        # replaces movement and pauses its progress, waits included
        if n.patrol["wait_until"] is not None:
            n.patrol["wait_until"] += 1
        if n.wander_wait is not None:
            n.wander_wait += 1
        if r["kind"] == "evade":
            k = r["k"]
            if r["jink"]:
                k = (k + (5 if r["i"] < REACTION_TICKS // 2 else -5)) % 40
            w.step_rot(n, k, w.speed(n, (w.state_def(n) or {}).get("speed")))
        return
    ph = current_phase(n)
    st = w.state_def(n)
    if ph and ph["move"] and (st or {}).get("kind") != "return":
        move_kind(w, n, ph["move"], persistent=True)
        return
    if not st:
        return
    k = st["kind"]
    sp = w.speed(n, st.get("speed"))
    if k == "patrol":
        path = w.resolve_path(n, st["path"])
        if not path or n.patrol["done"]:
            return
        pt = n.patrol
        if pt["wait_until"] is not None:
            if t < pt["wait_until"]:
                return
            pt["wait_until"] = None
        nxt = pt["i"] + pt["dir"]
        brake = bool(st["wait_ms"]) or (not 0 <= nxt < len(path) and st["loop"] != "loop")
        if w.step_toward(n, *path[pt["i"]], sp, brake):
            if st["wait_ms"]:
                pt["wait_until"] = t + st["wait_ms"] // 10
            nxt = pt["i"] + pt["dir"]
            if 0 <= nxt < len(path):
                pt["i"] = nxt
            elif st["loop"] == "loop":
                pt["i"] = 0
            elif st["loop"] == "pingpong":
                pt["dir"] = -pt["dir"]
                pt["i"] += pt["dir"]
            else:
                pt["done"] = True
                n.events_next.append("arrived")
    elif k == "wander":
        area = w.resolve_area(n, st["region"])
        if area is None:
            return
        if n.wander_wait is not None and t < n.wander_wait:
            return
        if n.wander_goal is None:
            x, y = w.places.random_point(w.rng, f"wander:{n.index}", area)
            n.wander_goal = (x * 1000, y * 1000)
        if w.step_toward(n, *n.wander_goal, sp):
            n.wander_goal = None
            n.wander_wait = t + st["pause_ms"] // 10
    elif k == "guard":
        face_target(w, n)
        at = w.resolve_point(n, st["at"])
        if at and w.dist2(n.x, n.y, *at) > (st["radius"] * 1000) ** 2:
            w.step_toward(n, *at, sp)
    elif k == "chase":
        tp = w.aim_pos(n, w.select(n, st["target"])[0]) if w.select(n, st["target"]) else None
        if tp is None:
            return
        n.want_face = rot_toward(tp[0] - n.x, tp[1] - n.y, n.facing)
        d = isqrt(w.dist2(n.x, n.y, *tp))
        lo, hi = st["keep"][0] * 1000, st["keep"][1] * 1000
        if d > hi:
            w.step_toward(n, *tp, sp)
        elif d < lo:
            w.step_away(n, *tp, sp)
        elif st["strafe"] != "none":
            # since 0.16.0: circle the target inside the band
            out = rot_toward(n.x - tp[0], n.y - tp[1], n.facing)
            w.step_rot(n, (out + (10 if st["strafe"] == "cw" else -10)) % 40, sp)
    elif k == "flee":
        if st["to"] is not None:
            to = w.resolve_point(n, st["to"], ("group",))
            if to:
                w.step_toward(n, *to, sp)
                return
        sel = w.select(n, st["from"])
        fp = w.aim_pos(n, sel[0]) if sel else None
        if fp:
            w.step_away(n, *fp, sp)
    elif k == "follow":
        m = w.find_who(n, st["who"])
        if m:
            w.step_toward(n, m.x + st["offset"][0] * 1000, m.y + st["offset"][1] * 1000, sp)
    elif k == "escort":
        path = w.resolve_path(n, st["path"]) if st["path"] is not None else None
        if path and not n.patrol["done"]:
            if w.step_toward(n, *path[n.patrol["i"]], sp, n.patrol["i"] + 1 >= len(path)):
                if n.patrol["i"] + 1 < len(path):
                    n.patrol["i"] += 1
                else:
                    n.patrol["done"] = True
        else:
            m = w.find_who(n, st["who"])
            if m:
                w.step_toward(n, m.x, m.y, sp)
    elif k in ("dash", "warp"):
        # once per entry into the state, toward a target fixed when it starts
        if not n.dash_done:
            if n.state_move is None:
                n.state_move = {"s": dict(st, speed=st.get("speed")), "fixed": None}
            if move_step(w, n, n.state_move):
                n.dash_done = True
    elif k in ("hold", "orbit"):
        move_kind(w, n, st, persistent=True)
    elif k == "script":
        moves = w.scripts.get(st["fn"])
        el = t - n.state_tick
        cur = None
        for mv in moves if isinstance(moves, list) else []:
            if mv["tick"] <= el:
                cur = mv
        error = script_failure(cur)
        if error:
            # a failed call leaves the NPC where it is
            script_error(w, n, st["fn"], error)
        elif cur is not None:
            w.step_toward(n, on_map(cur["to"][0]) * 1000, on_map(cur["to"][1]) * 1000, w.speed(n, cur.get("speed")))
    elif k == "return":
        if w.step_toward(n, *n.home, sp):
            if st["heal"] and n.hp < n.hp_max:
                n.hp = n.hp_max
                n.hp_prev = n.hp
                w.emit("heal", npc=n.index, amount=0, full=True)
            if "home_reached" not in n.events_next:
                n.events_next.append("home_reached")
                w.emit("home", npc=n.index)


def move_kind(w, n, m, persistent):
    k = m["kind"]
    sp = w.speed(n, m.get("speed"))
    if k == "hold":
        face = m.get("face", "none")
        if face == "target":
            face_target(w, n)
        elif face == "spin" and m.get("spin_dps"):
            n.want_spin = m["spin_dps"] * 10
        at = w.resolve_point(n, m.get("at"))
        if at:
            w.step_toward(n, *at, sp)
        return False
    if k == "orbit":
        c = w.resolve_point(n, m["center"])
        if not c:
            return False
        r = m["radius"]
        if n.orbit_k is None:
            n.orbit_k = rot_toward(n.x - c[0], n.y - c[1], 0)
        tx, ty = c[0] + ROT[n.orbit_k][0] * r, c[1] + ROT[n.orbit_k][1] * r
        if w.step_toward(n, tx, ty, sp, False):
            n.orbit_k = (n.orbit_k + (1 if m.get("dir", "cw") == "cw" else -1)) % 40
        return False
    if k in ("to", "dash"):
        to = w.resolve_point(n, m["to"], ("target", "telegraph", "home"))
        if not to:
            return True
        if k == "dash" and m.get("overshoot"):
            dx, dy = to[0] - n.x, to[1] - n.y
            dist = isqrt(dx * dx + dy * dy)
            if dist:
                to = (to[0] + tdiv(dx * m["overshoot"] * 1000, dist), to[1] + tdiv(dy * m["overshoot"] * 1000, dist))
        return w.step_toward(n, *to, sp)
    if k == "warp":
        to = w.resolve_point(n, m["to"], ("target", "home"))
        if to:
            n.x, n.y = to
            n.vx = n.vy = 0
            w.emit("warp", npc=n.index, x=n.x // 1000, y=n.y // 1000)
        return True
    if k == "path":
        path = w.resolve_path(n, m["path"]) or []
        i = getattr(n, "move_path_i", 0)
        if i >= len(path):
            n.move_path_i = 0
            return True
        if w.step_toward(n, *path[i], sp):
            n.move_path_i = i + 1
            if n.move_path_i >= len(path):
                n.move_path_i = 0
                return True
        return False
    return True


def move_step(w, n, mv):
    s = mv["s"]
    if mv.get("fixed") is None and s["kind"] in ("to", "dash"):
        to = w.resolve_point(n, s["to"], ("target", "telegraph", "home"))
        if to is None:
            return True
        if s["kind"] == "dash" and s.get("overshoot"):
            dx, dy = to[0] - n.x, to[1] - n.y
            dist = isqrt(dx * dx + dy * dy)
            if dist:
                to = (to[0] + tdiv(dx * s["overshoot"] * 1000, dist), to[1] + tdiv(dy * s["overshoot"] * 1000, dist))
        mv["fixed"] = to
    if s["kind"] in ("to", "dash"):
        return w.step_toward(n, *mv["fixed"], w.speed(n, s.get("speed")))
    return move_kind(w, n, s, persistent=False)


# ---- dialogue

def player_ctx(w, n, p):
    """A dialogue condition's values for player p, keyed by NPC n's pack (since 0.41.0)."""
    pack = w.npc_pack(n)

    def ctx(name, arg):
        if name == "level":
            return p.level
        if name == "ship":
            return p.ship
        if name == "items":
            return p.items.get(arg, 0)
        if name == "standing":
            return p.standing.get(arg if "/" in arg else f"{pack}/{arg}", 0)
        if name == "flag":
            return w.flag_key(pack, arg) in p.flags
        if name == "title":
            return w.title_key(pack, arg) in p.titles
        if name == "world":
            return arg in w.world_flags
        if name == "quest":
            return p.quests.get(arg, "none")
        if name == "script":
            return script_condition(w, None, arg)
        return False
    return ctx


def subst(w, n, p, text):
    dlg = n.d["dialogue"]
    text = text.replace("$greeting", dlg["greeting"])
    return text.replace("$player", p.name).replace("$level", str(p.level)).replace("$name", n.d["name"])


def send_node(w, n, p, node_id):
    dlg = n.d["dialogue"]
    idx = next(i for i, nd in enumerate(dlg["node"]) if nd["id"] == node_id)
    nd = dlg["node"][idx]
    opts = []
    for o in nd["options"]:
        ok = o["if"] is None or evaluate(o["if"], player_ctx(w, n, p))
        opts.append({"text": subst(w, n, p, o["text"]), "enabled": ok, "reason": "" if ok else o["else_text"]})
    n.__dict__.setdefault("dialog", {})[p.pid] = idx
    n.__dict__.setdefault("dialog_opts", {})[p.pid] = opts
    w.emit("dialog", npc=n.index, pid=p.pid, node=idx, text=subst(w, n, p, nd["text"]), options=opts)


def dialog_open(w, n, p):
    dlg = n.d["dialogue"]
    if not n.alive or not dlg or not dlg["node"] or n.d["attitude"] == "hostile" or not p.alive:
        return
    if w.dist2(n.x, n.y, *w.ppos(p)) > (dlg["talk_range"] * 1000) ** 2 or p.pid in n.threat:
        return
    send_node(w, n, p, dlg["start"])


def dialog_pick(w, n, p, node, option):
    held = n.__dict__.setdefault("dialog", {})
    if not n.alive or held.get(p.pid) is None or held[p.pid] != node:
        return
    if option == 255:
        held[p.pid] = None
        return
    opts = n.dialog_opts[p.pid]
    nd = n.d["dialogue"]["node"][node]
    if not (0 <= option < len(opts)) or not opts[option]["enabled"]:
        return
    o = nd["options"][option]
    held[p.pid] = None
    if o["do"] is not None:
        act = {"npc": n.index, "pid": p.pid, "do": o["do"]}
        if o["arg"] is not None:
            act["arg"] = o["arg"]
        if o["amount"] is not None:
            act["amount"] = o["amount"]
        if o["do"] in ("give_item", "take_item"):
            act["count"] = o["count"]
        w.emit("action", **act)
        if o["do"] == "set_flag":
            p.flags.add(w.flag_key(w.npc_pack(n), o["arg"]))
        elif o["do"] == "clear_flag":
            p.flags.discard(w.flag_key(w.npc_pack(n), o["arg"]))
        elif o["do"] == "give_item":
            p.items[o["arg"]] = p.items.get(o["arg"], 0) + o["count"]
        elif o["do"] == "take_item":
            p.items[o["arg"]] = max(0, p.items.get(o["arg"], 0) - o["count"])
        elif o["do"] == "give_xp":
            w.emit("xp", pid=p.pid, npc=n.index, amount=o["amount"] * ppm(w.std("XpScale")) // PPM,
                   reason="dialogue")
        elif o["do"] == "standing":
            key = f"{w.npc_pack(n)}/{o['arg']}"
            p.standing[key] = max(-1000, min(1000, p.standing.get(key, 0) + o["amount"]))
        elif o["do"] == "start_quest":
            p.quests[o["arg"]] = "active"
        elif o["do"] == "signal":
            w.signals_next.append((n.index, o["arg"]))
    if o["go"] is not None:
        send_node(w, n, p, o["go"])
    elif o["do"] == "end" or o["go"] is None:
        w.emit("dialog_close", npc=n.index, pid=p.pid)
