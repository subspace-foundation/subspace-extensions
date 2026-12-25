#!/usr/bin/env python3
"""Vectors for bots 0.5.0: filling teams.

Writes conformance/vectors/bots/fill.json, the `fill` operation: from an arena's match sizes, pilots, the bots
players added and the zone's fill bots now, and the limits, which bots play and wait, how many fill bots each team
has, and which the zone takes away and adds. It also holds the reference LIST codec that
tools/tests/test_bots_fill.py checks every LIST case of messages.json against. Every name is invented.

    python3 tools/gen_bots_fill.py [--check]
"""

from __future__ import annotations

import json
import struct
import sys
from pathlib import Path

import genargs  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "conformance" / "vectors" / "bots" / "fill.json"
SPEC_VERSION = "0.5.0"

BEHAVIOURS = ["idle", "roam", "chase", "patrol", "guard"]
STATES = ["joining", "playing", "leaving", "waiting"]
SKILLS = ["default", "easy", "normal", "hard", "expert"]


# ------------------------------------------------------------------------------------------------ the placement

def who_plays(matches: dict, pilots: dict, bots: list) -> dict:
    """Making room for pilots: per team, by priority (highest first) then add order, as many as there is room."""
    play = set()
    for team in {b["team"] for b in bots}:
        mine = [(i, b) for i, b in enumerate(bots) if b["team"] == team]
        mine.sort(key=lambda ib: (-ib[1]["priority"], ib[0]))
        size = matches.get(str(team))
        room = len(mine) if size is None else max(0, size - pilots.get(str(team), 0))
        play |= {b["name"] for _, b in mine[:room]}
    return {"play": [b["name"] for b in bots if b["name"] in play],
            "wait": [b["name"] for b in bots if b["name"] not in play]}


def fill(inp: dict) -> dict:
    """Filling teams, as the page says. A fill bot in any state counts against the limits and as its team's."""
    placed = who_plays(inp["matches"], inp["pilots"], inp["bots"])
    playing = set(placed["play"])
    anyone = sum(inp["pilots"].values()) > 0
    wants = {}
    for team, size in sorted(inp["matches"].items(), key=lambda kv: int(kv[0])):
        if not inp["fill_teams"] or not anyone:
            continue
        mine = sum(1 for b in inp["bots"] if str(b["team"]) == team and b["name"] in playing)
        w = max(0, size - inp["pilots"].get(team, 0) - mine)
        if w:
            wants[team] = w
    added = len(inp["bots"])
    room = max(0, min(inp["arena_limit"] - added, inp["zone_limit"] - inp["zone_other"] - added))
    target, left = {}, room
    for team, w in wants.items():
        n = min(w, left)
        left -= n
        if n:
            target[team] = n
    fbs = inp["fill_bots"]
    # 1. more fill bots than the room: taken out at once, leaving ones first, each the one added last first
    over = max(0, len(fbs) - room)
    order = [f for f in reversed(fbs) if f["state"] == "leaving"] + \
            [f for f in reversed(fbs) if f["state"] != "leaving"]
    gone = {f["name"] for f in order[:over]}
    # 2. each team keeps its earliest active fill bots up to its target; a leaving one wanted again goes back
    leave, back, fields = set(), set(), {}
    for team in sorted({str(f["team"]) for f in fbs}, key=int):
        mine = [f for f in fbs if str(f["team"]) == team and f["name"] not in gone]
        active = [f for f in mine if f["state"] != "leaving"]
        aside = [f for f in mine if f["state"] == "leaving"]
        t = target.get(team, 0)
        for f in active[t:]:
            (gone if f["state"] == "joining" else leave).add(f["name"])
        back |= {f["name"] for f in aside[:max(0, t - len(active))]}
        fields[team] = min(t, len(active)) + min(max(0, t - len(active)), len(aside))
    # 3. the rest of each target, as far as the room left by every fill bot still there allows
    free = room - sum(1 for f in fbs if f["name"] not in gone)
    add, fill_ = {}, {}
    for team, t in target.items():
        n = min(t - fields.get(team, 0), free)
        free -= n
        if n:
            add[team] = n
        if fields.get(team, 0) + n:
            fill_[team] = fields.get(team, 0) + n
    names = [f["name"] for f in fbs]
    return {"play": placed["play"], "wait": placed["wait"], "fill": fill_,
            "leave": [n for n in names if n in leave], "back": [n for n in names if n in back],
            "remove": [n for n in names if n in gone], "add": add}


def room(inp: dict) -> dict:
    """The limits for one ADD_REQ: fill bots give way, so neither max nor the refusal counts them."""
    af, zf = inp.get("arena_fill", 0), inp.get("zone_fill", 0)
    left = max(0, inp["zone_limit"] - (inp["zone_bots"] - zf))
    mx = min(inp["arena_limit"], inp["arena_bots"] - af + left)
    if inp["zone_limit"] == 0:
        add = 7
    elif inp["arena_bots"] - af >= inp["arena_limit"] or inp["zone_bots"] - zf >= inp["zone_limit"]:
        add = 3
    elif inp["player_limit"] is not None and inp["player_bots"] >= inp["player_limit"]:
        add = 11
    else:
        add = 0
    return {"max": mx, "add": add}


# ------------------------------------------------------------------------------------------- the LIST codec

class Bad(Exception):
    pass


def decode_list(data: bytes) -> dict:
    """LIST, as the page reads it, field by field."""
    pos = 0

    def take(n):
        nonlocal pos
        if pos + n > len(data):
            raise Bad("truncated")
        v = data[pos:pos + n]
        pos += n
        return v

    if take(1)[0] != 0x10:
        raise Bad("unknown_msg")
    flags = take(1)[0]
    mx = take(1)[0]
    if mx > 16:
        raise Bad("malformed")
    count = take(1)[0]
    if count > 16:
        raise Bad("too_many")
    bots = []
    for _ in range(count):
        state, ship, beh = take(1)[0], take(1)[0], take(1)[0]
        if not 1 <= state <= 4 or not 1 <= ship <= 8 or not 1 <= beh <= 5:
            raise Bad("malformed")
        team = struct.unpack("<H", take(2))[0]
        prio, ln = take(1)[0], take(1)[0]
        if team > 9999 or not 1 <= prio <= 9 or not 1 <= ln <= 20:
            raise Bad("malformed")
        name = take(ln)
        if any(not 0x20 <= c <= 0x7E for c in name):
            raise Bad("malformed")
        bots.append({"state": STATES[state - 1], "ship": ship, "behaviour": BEHAVIOURS[beh - 1], "team": team,
                     "priority": prio, "name": name.decode()})
    nm = take(1)[0]
    if nm > 8:
        raise Bad("too_many")
    matches, last = [], -1
    for _ in range(nm):
        team = struct.unpack("<H", take(2))[0]
        size = take(1)[0]
        if team > 9999 or not 1 <= size <= 16 or team <= last:
            raise Bad("malformed")
        last = team
        matches.append({"team": team, "size": size})
    if count and pos < len(data):
        sk = take((count + 1) // 2)
        for i, b in enumerate(bots):
            v = (sk[i // 2] >> (4 * (i % 2))) & 0xF
            if v > 4:
                raise Bad("malformed")
            b["skill"] = SKILLS[v]
        if pos < len(data):
            bits = struct.unpack("<H", take(2))[0]
            for i, b in enumerate(bots):
                b["senses"] = "machine" if bits >> i & 1 else "human"
            if pos < len(data):
                n = take(1)[0]
                if n > count:
                    raise Bad("malformed")
                for i, b in enumerate(bots):
                    b["fill"] = i >= count - n
    return {"msg": "list", "manage": bool(flags & 1), "max": mx,
            "senses": {"default": "machine" if flags & 2 else "human", "machine": not flags & 4},
            "fill_teams": bool(flags & 8), "bots": bots, "matches": matches}


def encode_list(m: dict) -> bytes:
    """LIST from the shape decode gives, refusing what decoding would call malformed or too_many."""
    bots, matches = m["bots"], m["matches"]
    if len(bots) > 16 or len(matches) > 8:
        raise Bad("too_many")
    if not 0 <= m["max"] <= 16:
        raise Bad("malformed")
    sen = m.get("senses", {"default": "human", "machine": True})
    if sen["default"] not in ("human", "machine") or (sen["default"] == "machine" and not sen["machine"]):
        raise Bad("malformed")
    flags = (1 if m["manage"] else 0) | (2 if sen["default"] == "machine" else 0) | (0 if sen["machine"] else 4)
    flags |= 8 if m.get("fill_teams") else 0
    out = bytes([0x10, flags, m["max"], len(bots)])
    for b in bots:
        name = b["name"].encode()
        if not 1 <= b["ship"] <= 8 or b["behaviour"] not in BEHAVIOURS or not 0 <= b["team"] <= 9999 \
                or not 1 <= b["priority"] <= 9 or not 1 <= len(name) <= 20 or b["state"] not in STATES:
            raise Bad("malformed")
        out += bytes([STATES.index(b["state"]) + 1, b["ship"], BEHAVIOURS.index(b["behaviour"]) + 1])
        out += struct.pack("<H", b["team"]) + bytes([b["priority"], len(name)]) + name
    out += bytes([len(matches)])
    last = -1
    for x in matches:
        if not 0 <= x["team"] <= 9999 or not 1 <= x["size"] <= 16 or x["team"] <= last:
            raise Bad("malformed")
        last = x["team"]
        out += struct.pack("<H", x["team"]) + bytes([x["size"]])
    has = [{k: k in b for k in ("skill", "senses", "fill")} for b in bots]
    for k in ("skill", "senses", "fill"):
        if len({h[k] for h in has}) > 1:
            raise Bad("malformed")
    if not bots:
        return out
    h = has[0]
    if (h["senses"] and not h["skill"]) or (h["fill"] and not h["senses"]):
        raise Bad("malformed")
    if h["skill"]:
        sk = bytearray((len(bots) + 1) // 2)
        for i, b in enumerate(bots):
            if b["skill"] not in SKILLS:
                raise Bad("malformed")
            sk[i // 2] |= SKILLS.index(b["skill"]) << (4 * (i % 2))
        out += bytes(sk)
    if h["senses"]:
        bits = 0
        for i, b in enumerate(bots):
            if b["senses"] not in ("human", "machine"):
                raise Bad("malformed")
            bits |= (b["senses"] == "machine") << i
        out += struct.pack("<H", bits)
    if h["fill"]:
        flags_ = [b["fill"] for b in bots]
        n = sum(flags_)
        if flags_ != [False] * (len(bots) - n) + [True] * n:
            raise Bad("malformed")
        out += bytes([n])
    return out


# -------------------------------------------------------------------------------------------------- the cases

def bot(name, team, priority=5):
    return {"name": name, "team": team, "priority": priority}


def fb(name, team, state="playing"):
    return {"name": name, "team": team, "state": state}


BASE = {"fill_teams": True, "arena_limit": 16, "zone_limit": 64, "zone_other": 0}


def cases() -> list[dict]:
    rows = [
        ("fill-below-size", "Team 1 fields 4 with one pilot and one bot a player added: the zone adds two fill bots.",
         {"matches": {"1": 4}, "pilots": {"1": 1}, "bots": [bot("Kestrel", 1)], "fill_bots": []}),
        ("fill-pilot-joins", "A second pilot joins team 1: one fill bot is surplus, and the one added last steps "
         "aside.",
         {"matches": {"1": 4}, "pilots": {"1": 2}, "bots": [bot("Kestrel", 1)],
          "fill_bots": [fb("Bot1", 1), fb("Bot2", 1)]}),
        ("fill-before-added", "Pilots fill team 1 but for one place: the fill bot steps aside, and the bot a player added "
         "keeps playing, though its priority is the lowest.",
         {"matches": {"1": 3}, "pilots": {"1": 2}, "bots": [bot("Kestrel", 1, 1)], "fill_bots": [fb("Bot1", 1)]}),
        ("fill-lower-size", "Team 1's size goes from 4 to 2: both fill bots step aside, and the added bots keep "
         "playing.",
         {"matches": {"1": 2}, "pilots": {"1": 0}, "bots": [bot("Kestrel", 1), bot("Wren", 1)],
          "fill_bots": [fb("Bot1", 1), fb("Bot2", 1)], "pilots_other": True}),
        ("fill-size-removed", "Team 1's match size is removed: it wants no fill bots, and both its fill bots "
         "step aside, to be removed once they have left.",
         {"matches": {}, "pilots": {"1": 1}, "bots": [], "fill_bots": [fb("Bot1", 1), fb("Bot2", 1)]}),
        ("fill-turned-off", "Bots:FillTeams is no: a match size only caps the team, and a fill bot left over "
         "steps aside.",
         {"fill_teams": False, "matches": {"1": 4}, "pilots": {"1": 1}, "bots": [bot("Kestrel", 1)],
          "fill_bots": [fb("Bot1", 1)]}),
        ("fill-no-pilot", "The arena has no pilot in any team: it wants no fill bots, and its one steps aside.",
         {"matches": {"1": 4}, "pilots": {}, "bots": [bot("Kestrel", 1)], "fill_bots": [fb("Bot1", 1)]}),
        ("fill-pilot-elsewhere", "A pilot on team 2 is enough: team 1, with nobody, is filled to its size.",
         {"matches": {"1": 2}, "pilots": {"2": 1}, "bots": [], "fill_bots": []}),
        ("fill-two-teams", "Two teams fill in increasing order of team, each to its own size.",
         {"matches": {"2": 3, "1": 2}, "pilots": {"1": 1, "2": 1}, "bots": [], "fill_bots": []}),
        ("fill-arena-limit", "An arena limit of 4 with one added bot leaves room for three fill bots: team 1 takes "
         "two, team 2 the last one, though it wants two.",
         {"matches": {"1": 3, "2": 3}, "pilots": {"1": 1}, "bots": [bot("Kestrel", 2)], "fill_bots": [],
          "arena_limit": 4}),
        ("fill-zone-limit", "Other arenas hold 61 of the zone's 64 bots: with one added bot here, two fill bots fit.",
         {"matches": {"1": 4}, "pilots": {"1": 1}, "bots": [bot("Kestrel", 3)], "fill_bots": [],
          "zone_other": 61}),
        ("fill-zone-full", "Other arenas hold every bot the zone takes: no fill bot fits, and the one here is "
         "taken out at once.",
         {"matches": {"1": 4}, "pilots": {"1": 1}, "bots": [], "fill_bots": [fb("Bot1", 1)], "zone_other": 64}),
        ("fill-added-takes-room", "A player adds a bot to team 2 of a full arena: the fill bot the zone added last "
         "is taken out at once to make room, though it is on team 1.",
         {"matches": {"1": 3}, "pilots": {"1": 1}, "bots": [bot("Kestrel", 2), bot("Wren", 2)],
          "fill_bots": [fb("Bot1", 1), fb("Bot2", 1)], "arena_limit": 3}),
        ("fill-waiting-added", "An added bot that waits leaves room on its team, which a fill bot never takes: the "
         "team is full of pilots and playing bots.",
         {"matches": {"1": 2}, "pilots": {"1": 1}, "bots": [bot("Kestrel", 1, 9), bot("Wren", 1, 1)],
          "fill_bots": []}),
        ("fill-keeps-earliest", "A team with three fill bots that wants two keeps the two the zone added first; "
         "the third steps aside.",
         {"matches": {"1": 3}, "pilots": {"1": 1}, "bots": [], "fill_bots": [fb("Bot1", 1), fb("Bot2", 1),
                                                                          fb("Bot3", 1)]}),
        ("fill-not-moved", "A fill bot on team 2, which no longer wants it, steps aside, and team 1 gets a new "
         "one: fill bots never change team.",
         {"matches": {"1": 2}, "pilots": {"1": 1}, "bots": [], "fill_bots": [fb("Bot1", 2)]}),
        ("fill-leaving-counted", "Team 1's size was removed and its eight fill bots are leaving; team 2, size 16 "
         "with one pilot, wants 15. The leaving ones still count against the arena limit of 16: team 2 gets "
         "eight now, and the rest only as the leaving ones are removed.",
         {"matches": {"2": 16}, "pilots": {"2": 1}, "bots": [],
          "fill_bots": [fb(f"Bot{k}", 1, "leaving") for k in range(1, 9)]}),
        ("fill-leaving-back", "A pilot leaves team 1 while one of its fill bots is leaving: that one is wanted "
         "again and goes back at once, and no new one is added.",
         {"matches": {"1": 3}, "pilots": {"1": 1}, "bots": [], "fill_bots": [fb("Bot1", 1), fb("Bot2", 1, "leaving")]}),
        ("fill-leaving-back-earliest", "Team 1 wants one more and has two leaving fill bots: the one the zone added "
         "first goes back, and the other goes on leaving.",
         {"matches": {"1": 3}, "pilots": {"1": 1}, "bots": [],
          "fill_bots": [fb("Bot1", 1), fb("Bot2", 1, "leaving"), fb("Bot3", 1, "leaving")]}),
        ("fill-joining-counted", "A fill bot whose join is still pending counts as its team's: team 1 wants two, "
         "has one joining and one playing, and gets no more.",
         {"matches": {"1": 3}, "pilots": {"1": 1}, "bots": [], "fill_bots": [fb("Bot1", 1), fb("Bot2", 1, "joining")]}),
        ("fill-joining-dropped", "A second pilot joins team 1 before its newest fill bot's join comes due: that "
         "one never logs in and is removed at once.",
         {"matches": {"1": 3}, "pilots": {"1": 2}, "bots": [], "fill_bots": [fb("Bot1", 1), fb("Bot2", 1, "joining")]}),
        ("fill-added-takes-leaving", "A player adds a bot to a full arena that has a leaving fill bot: that one is "
         "taken out at once, though another was added later, and the playing one stays.",
         {"matches": {"1": 3}, "pilots": {"1": 1}, "bots": [bot("Kestrel", 2), bot("Wren", 2)],
          "fill_bots": [fb("Bot1", 1, "leaving"), fb("Bot2", 1)], "arena_limit": 3}),
        ("fill-limit-lowered", "The arena limit was lowered to 4 with six bots players added: they all stay, as "
         "lowering a limit never removes them, and with no room left the fill bots are taken out at once.",
         {"matches": {"1": 4}, "pilots": {"1": 1}, "bots": [bot(n, 2) for n in ("Kestrel", "Wren", "Heron", "Finch",
                                                                                 "Plover", "Swift")],
          "fill_bots": [fb("Bot1", 1), fb("Bot2", 1, "leaving")], "arena_limit": 4}),
        ("fill-none-needed", "Pilots and added bots already fill the team: no fill bot.",
         {"matches": {"1": 2}, "pilots": {"1": 1}, "bots": [bot("Kestrel", 1)], "fill_bots": []}),
    ]
    out = []
    for cid, desc, extra in rows:
        inp = dict(BASE)
        extra = dict(extra)
        if extra.pop("pilots_other", False):
            extra["pilots"] = dict(extra["pilots"], **{"0": 1})
        inp.update(extra)
        inp = {k: inp[k] for k in ("fill_teams", "matches", "pilots", "bots", "fill_bots", "arena_limit",
                                   "zone_limit", "zone_other")}
        out.append({"id": cid, "description": desc, "section": "filling-teams", "op": "fill", "input": inp,
                    "expect": {"ok": fill(inp)}})
    return out


def document() -> dict:
    return {
        "$schema": "../../schema/vectors.schema.json",
        "spec": "bots",
        "spec_version": SPEC_VERSION,
        "description": "Filling teams (0.5.0): the fill bots an arena has, and which the zone takes away and adds.",
        "cases": cases(),
    }


def outputs() -> dict[Path, str]:
    return {OUT: json.dumps(document(), indent=2, ensure_ascii=False) + "\n"}


if __name__ == "__main__":
    sys.exit(genargs.run(outputs, "gen_bots_fill.py"))
