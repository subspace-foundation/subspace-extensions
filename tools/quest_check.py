"""Reference checker for quest and world event files (npc 0.3.0): server/quests/<id>.quest.toml.

check_pack in npc_check.py calls check_quest_file for each quest file, after the spawners.
"""

import re

from npc_check import (AREA_KINDS, CondError, CondParser, STANDING_ARG_RE, COORD, raw_point, c_packpath, FN_RE, ID_RE, NUM_RE, NUMBER_TEXT_RE, OPS, PACK_ID_RE, POINT_KINDS, QUEST_STATES, TOK_RE, F,
                       File, array_of, c_bool, c_enum, c_fn, c_id, c_int, c_list, c_num, c_text, c_unique_ids,
                       conflict, is_int, item_ref, join, keyed, needs_hooks, needs_one, place_name, ref,
                       resolve_place, run_file, table, walk, c_ref)

REF_RE = re.compile(r"^@[a-z0-9_-]{1,32}\Z")
SIZE_RE = re.compile(r"^party([ \t]*([+*-])[ \t]*([0-9]+))?\Z")

# ---------------------------------------------------------------- conditions

QUEST_NUMERIC = ("level", "ship", "hits_taken", "deaths", "elapsed", "carried", "party", "hour")
QUEST_PREFIX_NUMERIC = ("items", "standing", "team_count", "npc_hp")
QUEST_BOOL = ("alive",)
QUEST_PREFIX_BOOL = ("flag", "title", "world", "in")


class QuestCondParser(CondParser):
    def atom(self):
        t = self.name_token()
        name, colon, arg = t.partition(":")
        if name == "script":
            if not FN_RE.match(arg):
                raise CondError(f'"{arg}" is not a function name')
            self.refs.append(("script", arg))
            return
        if not colon and name in QUEST_NUMERIC:
            self.op_number(name)
            return
        if not colon and name in QUEST_BOOL:
            return
        if name == "npc_hp" and REF_RE.match(arg):
            self.op_number(t)
            self.refs.append(("npc_ref", arg))
            return
        if name == "team_count" and (arg == "arena" or ID_RE.match(arg) or REF_RE.match(arg)):
            self.op_number(t)
            self.refs.append(("region", arg))
            return
        if name == "standing" and STANDING_ARG_RE.match(arg):
            self.op_number(t)
            return
        if name == "items" and ID_RE.match(arg):
            self.op_number(t)
            self.refs.append((name, arg))
            return
        if name == "in" and (ID_RE.match(arg) or REF_RE.match(arg)):
            self.refs.append(("region", arg))
            return
        if name in ("flag", "title", "world") and ID_RE.match(arg):
            self.refs.append((name, arg))
            return
        if name == "chance":
            if arg.isdigit() and 1 <= int(arg) <= 99 and str(int(arg)) == arg:
                return
            raise CondError(f'"{t}" is not a chance: use chance: and a whole number from 1 to 99')
        if name == "quest" and ID_RE.match(arg):
            self.quest_state(t)
            return
        if name in QUEST_PREFIX_NUMERIC + QUEST_PREFIX_BOOL + ("quest",) and colon:
            raise CondError(f'"{arg}" is not a valid name after {name}:')
        raise CondError(f'"{t}" is not something a quest condition can read')


def quest_condition_problem(text):
    """(refs, None) for a quest condition, or (None, why)."""
    if not isinstance(text, str):
        return None, "it is not text"
    try:
        return QuestCondParser(text).parse(), None
    except CondError as e:
        return None, str(e)


def parse_quest_condition(text):
    """The atoms of a quest condition as (kind, arg), or None if it is not one."""
    return quest_condition_problem(text)[0]


# ---------------------------------------------------------------- the quest's own names

class Q:
    """What one quest file defines, for its references."""

    def __init__(self):
        self.bound = set()  # @names bound so far in the walk, for duplicates
        self.npc_refs = set()   # @names bound by spawn actions
        self.ball_refs = set()  # by spawn_ball / spawn_flag
        self.region_refs = set()  # by a start's pick_region
        self.stages = set()
        self.goals = {}  # stage index -> goal ids


def at_ref(q, kind):
    """A name that is an @ref of the given kind, checked after the walk."""
    def check(fl, v, f):
        if not isinstance(v, str):
            fl.err("wrong_type", f=f, t="text")
        if not REF_RE.match(v):
            fl.err("bad_id", f=f, v=v)
        pool = {"NPC ref": q.npc_refs, "ball ref": q.ball_refs, "region ref": q.region_refs}[kind]
        fl.later(lambda: None if v in pool else fl.err("unknown_ref", f=f, v=v, k=kind))
        return v
    return check


def c_npc(q):
    """An NPC: an id of the pack's NPCs, or an @ref a spawn action binds."""
    def check(fl, v, f):
        if isinstance(v, str) and v.startswith("@"):
            return at_ref(q, "NPC ref")(fl, v, f)
        return c_ref("NPC", fl.pack.npcs)(fl, v, f)
    return check


def c_region(q):
    """An area: a place name, a map region, or a region @ref."""
    def check(fl, v, f):
        if isinstance(v, str) and v.startswith("@"):
            return at_ref(q, "region ref")(fl, v, f)
        if not isinstance(v, str):
            fl.err("wrong_type", f=f, t="a place name")
        return place_name(fl, v, f, AREA_KINDS, "an area")
    return check


def c_spot(q):
    """A point or an area, a point [x, y], or a region @ref."""
    def check(fl, v, f):
        if isinstance(v, str) and v.startswith("@"):
            return at_ref(q, "region ref")(fl, v, f)
        if isinstance(v, list):
            return raw_point(fl, v, f, *COORD, "a point [x, y]")
        if not isinstance(v, str):
            fl.err("wrong_type", f=f, t="a place name or a point [x, y]")
        return place_name(fl, v, f, POINT_KINDS, "a point or an area")
    return check


def c_qcondition(q):
    def check(fl, v, f):
        if not isinstance(v, str):
            fl.err("wrong_type", f=f, t="text")
        refs, why = quest_condition_problem(v)
        if refs is None:
            fl.err("bad_condition", f=f, v=v, why=why)
        for kind, arg in refs:
            if kind == "script":
                needs_hooks(fl, f)
            elif kind == "items":
                item_ref(fl, arg, f)
            elif kind == "npc_ref":
                fl.later(lambda a=arg: None if a in q.npc_refs else fl.err("unknown_ref", f=f, v=a, k="NPC ref"))
            elif kind == "region" and arg.startswith("@"):
                fl.later(lambda a=arg: None if a in q.region_refs else fl.err("unknown_ref", f=f, v=a,
                                                                                  k="region ref"))
            elif kind == "region" and arg != "arena":
                resolve_place(fl, arg, f, AREA_KINDS, "an area")
        return v
    return check


def c_size(fl, v, f):
    if is_int(v):
        if not 1 <= v <= 16:
            fl.err("out_of_range", f=f, lo=1, hi=16)
        return v
    if not isinstance(v, str):
        fl.err("wrong_type", f=f, t='a whole number or a size such as "party + 1"')
    m = SIZE_RE.match(v.strip(" \t"))
    # the length check first: int() of a very long digit string is slow, and refused past 4300 digits
    d = (m.group(3).lstrip("0") or "0") if m and m.group(3) else None
    if not m or (d and (len(d) > 2 or int(d) > 16)):
        fl.err("bad_size", f=f, v=v)
    return v


def c_def_ref(pool, kind, q=None):
    """Binds an @ref (spawn's ref = "barge" binds @barge). The refs of a file share one namespace and each is
    bound once."""
    def check(fl, v, f):
        c_id(fl, v, f)
        if q is not None:
            if "@" + v in q.bound:
                fl.err("duplicate_id", f=f, v=v)
            q.bound.add("@" + v)
        pool.add("@" + v)
        return v
    return check


# ---------------------------------------------------------------- triggers

TRIGGERS = ["enter", "leave", "gate", "near", "hold", "ball_carry", "ball_goal", "ball_drop", "flag_pickup",
            "flag_drop",
            "prize", "attach", "npc_arrive", "npc_hp", "npc_death", "npc_phase", "npc_state", "talk", "choice",
            "hit_taken", "death", "kill", "ship_change", "timer", "elapsed", "world", "signal"]
STATEFUL = ("gate", "hold", "near", "elapsed", "timer")
START_TRIGGERS = [t for t in TRIGGERS if t not in STATEFUL]
PRIZES = ["recharge", "energy", "rotation", "stealth", "cloak", "xradar", "warp", "guns", "bombs", "bounce",
          "thrust", "speed", "full_charge", "shutdown", "multifire", "proximity", "super", "shields", "shrapnel",
          "antiwarp", "repel", "burst", "decoy", "thor", "multiprize", "brick", "rocket", "portal"]


def node_of(fl, npc, node, f):
    """A dialogue node of a valid NPC file of the pack."""
    def resolve():
        d = fl.pack.npc_data.get(npc)
        if d is None or not isinstance(node, str):
            return
        nodes = [n["id"] for n in (d["dialogue"] or {}).get("node", [])] if d["dialogue"] else []
        if node not in nodes:
            fl.err("unknown_ref", f=f, v=node, k=f'node in "{npc}"')
    fl.later(resolve)


def trigger_fields(q, on):
    region, spot, npc = c_region(q), c_spot(q), c_npc(q)
    return {
        "enter": [F("region", region, True)],
        "leave": [F("region", region, True)],
        "gate": [F("gates", c_list(region, 1, 32), True)],
        "near": [F("at", spot), F("npc", npc), F("radius", c_int(1, 4096, ref=False), default=200)],
        "hold": [F("region", region, True), F("seconds", c_int(1, 3600, ref=False), True),
                 F("total", c_bool, default=False)],
        "ball_carry": [F("ball", at_ref(q, "ball ref")), F("to", region)],
        # since 0.18.0: ball_goal's at, and ball_drop
        "ball_goal": [F("ball", at_ref(q, "ball ref")), F("at", region)],
        "ball_drop": [F("ball", at_ref(q, "ball ref")), F("at", region)],
        "flag_pickup": [F("flag", at_ref(q, "ball ref")), F("at", region)],
        "flag_drop": [F("flag", at_ref(q, "ball ref")), F("at", region)],
        "prize": [F("kind", c_enum(PRIZES))],
        "attach": [],
        "npc_arrive": [F("npc", npc, True), F("at", spot, True)],
        "npc_hp": [F("npc", npc, True), F("below", c_num(0, 1, ref=False)), F("above", c_num(0, 1, ref=False))],
        "npc_death": [F("npc", npc, True)],
        "npc_phase": [F("npc", npc, True), F("phase", c_id, True)],
        "npc_state": [F("npc", npc, True), F("state", c_id, True)],
        "talk": [F("npc", c_ref("NPC", lambda: q_pack_npcs(q)), True), F("node", c_id, True)],
        "choice": [F("npc", c_ref("NPC", lambda: q_pack_npcs(q)), True), F("node", c_id, True),
                   F("option", c_int(0, 5, ref=False), True)],
        "hit_taken": [],
        "death": [],
        "kill": [F("npc", npc)],
        "ship_change": [F("ship", c_int(1, 8, ref=False))],
        "timer": [F("name", c_id, True)],
        "elapsed": [F("seconds", c_int(1, 86400, ref=False), True)],
        "world": [F("flag", c_id, True), F("set", c_bool, default=True)],
        "signal": [F("name", c_id, True)],
        "schedule": [F("every_s", c_int(60, 604800, ref=False), True),
                     F("jitter_s", c_int(0, 604800, ref=False), default=0),
                     F("pick_region", c_list(lambda fl, v, f: c_region(q)(fl, v, f), 1, 16)),
                     F("ref", c_def_ref(q.region_refs, "region ref", q))],
    }[on]


def q_pack_npcs(q):
    return q.pack_npcs


def trigger_rule(fl, v, out, f, on):
    if on == "near":
        needs_one(fl, v, f, ["at", "npc"])
        conflict(fl, v, f, "at", "npc")
    if on == "npc_hp":
        needs_one(fl, v, f, ["below", "above"])
        conflict(fl, v, f, "below", "above")
    if on in ("talk", "choice"):
        node_of(fl, out["npc"], out["node"], join(f, "node"))


# ---------------------------------------------------------------- actions

TELL_TO = ["participants", "arena"]
ATTITUDES = ["hostile", "neutral", "friendly"]
BANNER_STYLES = ["info", "quest", "boss"]


def c_number(lo, hi):
    """Since 0.14.0: an LVZ object or sound number, written as decimal text with no sign or leading zero."""
    def check(fl, v, f):
        if not isinstance(v, str):
            fl.err("wrong_type", f=f, t="text")
        # the length check first: int() of a very long digit string is slow, and refused past 4300 digits
        if not NUMBER_TEXT_RE.match(v) or len(v) > len(str(hi)) or not lo <= int(v) <= hi:
            fl.err("bad_number", f=f, v=v, lo=lo, hi=hi)
        return v
    return check


LVZ = c_number(0, 32767)
SOUND = c_number(1, 255)


def path_place(fl, v, f):
    if not isinstance(v, str):
        fl.err("wrong_type", f=f, t="a place name")
    return place_name(fl, v, f, ("path",), "a path")


def action_fields(q, do):
    region, spot, npc = c_region(q), c_spot(q), c_npc(q)
    item = lambda fl, v, f: (c_id(fl, v, f), item_ref(fl, v, f))[0]  # noqa: E731
    return {
        # the dialogue actions
        "set_flag": [F("flag", c_id, True)],
        "clear_flag": [F("flag", c_id, True)],
        "give_xp": [F("amount", c_int(1, 1000000, ref=False), True), F("once_per_day", c_bool, default=False)],
        "give_credits": [F("amount", c_int(1, 1000000, ref=False), True)],
        "give_item": [F("item", item, True), F("count", c_int(1, 100, ref=False), default=1)],
        "take_item": [F("item", item, True), F("count", c_int(1, 100, ref=False), default=1)],
        "signal": [F("name", c_id, True)],
        # NPCs
        "spawn": [F("npc", c_ref("NPC", lambda: q.pack_npcs), True), F("at", spot, True),
                  F("ref", c_def_ref(q.npc_refs, "NPC ref", q))],
        "spawn_group": [F("npc", c_ref("NPC", lambda: q.pack_npcs), True), F("at", spot, True),
                        F("size", c_size, default=1)],
        "despawn": [F("npc", npc, True)],
        "npc_path": [F("npc", npc, True), F("path", path_place, True)],
        "npc_state": [F("npc", npc, True), F("state", c_id, True)],
        "npc_attitude": [F("npc", npc), F("faction", c_id), F("attitude", c_enum(ATTITUDES), True),
                         F("to", c_enum(["player", "team", "everyone"]), default="player"),
                         F("for", c_int(1, 86400, ref=False))],
        "bark": [F("npc", npc, True), F("text", c_text(1, 200, tokens=True), True)],
        # the world
        "bricks": [F("id", path_place, True)],
        "clear_bricks": [F("id", path_place, True)],
        "lvz": [F("show", LVZ), F("hide", LVZ), F("at", spot), F("to", c_enum(TELL_TO), default="participants")],
        "world_flag": [F("flag", c_id, True), F("set", c_bool, default=True), F("for", c_int(1, 604800, ref=False)),
                       F("until", c_enum(["next_event"]))],
        "spawn_ball": [F("at", spot, True), F("ref", c_def_ref(q.ball_refs, "ball ref", q)), F("lvz", LVZ)],
        "spawn_flag": [F("at", spot, True), F("ref", c_def_ref(q.ball_refs, "ball ref", q))],
        "prize": [F("kind", c_enum(PRIZES), True)],
        "warp": [F("to", region, True)],
        # flow
        "stage": [F("to", lambda fl, v, f: (c_id(fl, v, f), fl.later(
            lambda: None if v in q.stages else fl.err("unknown_ref", f=f, v=v, k="stage")))[0], True)],
        "timer": [F("name", c_id, True), F("s", c_int(1, 86400, ref=False)), F("repeat", c_bool, default=False),
                  F("stop", c_bool, default=False)],
        "start": [F("quest", c_ref("quest", lambda: q.pack_quests), True)],
        "complete": [],
        "fail": [F("text", c_text(0, 200, tokens=True), default=""), F("silent", c_bool, default=False)],
        # telling players
        "banner": [F("text", c_text(1, 64, tokens=True), True), F("style", c_enum(BANNER_STYLES), default="quest"),
                   F("to", c_enum(TELL_TO), default="participants")],
        "message": [F("text", c_text(1, 200, tokens=True), True), F("to", c_enum(TELL_TO), default="participants")],
        "sound": [F("id", SOUND, True), F("to", c_enum(TELL_TO), default="participants")],
        "music": [F("id", c_id, True), F("to", c_enum(TELL_TO), default="participants")],
        # lasting results
        "standing": [F("faction", c_id, True), F("amount", c_int(-1000, 1000, ref=False), True)],
        "title": [F("id", grant_ref(q, "title"), True), F("banner", banner_ref)],
        "look": [F("id", grant_ref(q, "look"), True)],
        "grant_banner": [F("banner", banner_ref, True)],
        "unlock": [F("flag", c_id, True)],
        "loot": [F("table", c_ref("loot table", lambda: q.pack_loot), True)],
        "record": [F("board", c_id, True), F("value", c_enum(["elapsed"]), default="elapsed")],
        "script": [F("fn", lambda fl, v, f: (c_fn(fl, v, f), needs_hooks(fl, f))[0], True)],
    }[do]


ACTIONS = ["set_flag", "clear_flag", "give_xp", "give_credits", "give_item", "take_item", "signal", "spawn",
           "spawn_group", "despawn", "npc_path", "npc_state", "npc_attitude", "bark", "bricks", "clear_bricks",
           "lvz", "world_flag", "spawn_ball", "spawn_flag", "prize", "warp", "stage", "timer", "start", "complete",
           "fail", "banner", "message", "sound", "music", "standing", "title", "look", "grant_banner", "unlock",
           "loot", "record", "script"]
FLOW = ("stage", "complete", "fail")


def action_rule(fl, v, out, f, do):
    if do == "npc_attitude":
        needs_one(fl, v, f, ["npc", "faction"])
        conflict(fl, v, f, "npc", "faction")
    if do == "lvz":
        needs_one(fl, v, f, ["show", "hide"])
        conflict(fl, v, f, "show", "hide")
    if do == "world_flag":
        conflict(fl, v, f, "for", "until")
    if do == "timer" and not out["stop"] and out["s"] is None:
        fl.err("missing_field", f=join(f, "s"))


def c_action(q):
    def check(fl, v, f):
        return keyed("do", [F("do", c_enum(ACTIONS), True)], lambda do: action_fields(q, do),
                     action_rule)(fl, v, f)
    return check


def c_actions(q, lo=0):
    return c_list(c_action(q), lo, 16)


def grant_ref(q, kind):
    """A title or look of the pack's rewards.toml, checked when that file is valid."""
    def check(fl, v, f):
        c_id(fl, v, f)

        def resolve():
            pool = fl.pack.titles if kind == "title" else fl.pack.looks
            if pool is not None and v not in pool:
                fl.err("unknown_ref", f=f, v=v, k=kind)
        fl.later(resolve)
        return v
    return check


def banner_ref(fl, v, f):
    """A banner: <pack_id>/<key>, or a bare key, resolved among the banner packs the pack uses."""
    if not isinstance(v, str):
        fl.err("wrong_type", f=f, t="text")
    pack_part, slash, key = v.rpartition("/")
    if not re.fullmatch(r"[a-z0-9_-]{1,32}", key) or (slash and not PACK_ID_RE.match(pack_part)):
        fl.err("bad_banner", f=f, v=v)

    def resolve():
        uses = fl.pack.uses_banners
        if uses is None:
            return  # no valid rewards.toml: nothing to resolve against
        known = fl.pack.banner_packs  # pack id -> keys, or None
        used = ", ".join(uses) if uses else "none"
        if slash:
            if pack_part not in uses:
                fl.err("banner_pack_not_used", f=f, v=v, p=pack_part, list=used)
            if known is not None and pack_part not in known:
                fl.err("unknown_banner_pack", f=f, v=v, p=pack_part)
            if known is not None and key not in known[pack_part]:
                fl.err("unknown_banner_key", f=f, v=v, p=pack_part, k=key)
            return
        if known is None or fl.path in fl.pack.foreign:
            return  # since 0.39.0: another pack's bare key is that pack's, resolved by the host
        having = [p for p in uses if key in known.get(p, ())]
        if not having:
            searched = ", ".join(p for p in uses if p in known) or "none"
            fl.err("unknown_banner", f=f, v=v, list=searched)
        if len(having) > 1:
            fl.err("ambiguous_banner", f=f, v=v, list=", ".join(sorted(having)))
    fl.later(resolve)
    return v


# ---------------------------------------------------------------- rules, goals, stages

def c_rule(q):
    def check(fl, v, f):
        if not isinstance(v, dict):
            fl.err("wrong_type", f=f, t="a table")
        if "on" not in v:
            fl.err("missing_field", f=join(f, "on"))
        on = c_enum(TRIGGERS)(fl, v["on"], join(f, "on"))
        fields = [F("on", lambda fl, x, p: x, True)] + trigger_fields(q, on) + [
            F("if", c_qcondition(q)), F("do", c_actions(q, 1), True)]
        out = table(fl, v, f, fields)
        trigger_rule(fl, v, out, f, on)
        return out
    return check


def c_goal(q, stage_i):
    def check(fl, v, f):
        if not isinstance(v, dict):
            fl.err("wrong_type", f=f, t="a table")
        if "id" not in v:
            fl.err("missing_field", f=join(f, "id"))
        c_id(fl, v["id"], join(f, "id"))
        if "on" not in v:
            fl.err("missing_field", f=join(f, "on"))
        on = c_enum(TRIGGERS)(fl, v["on"], join(f, "on"))
        fields = [F("id", lambda fl, x, p: x, True), F("on", lambda fl, x, p: x, True)] + trigger_fields(q, on) + [
            F("if", c_qcondition(q)), F("text", c_text(0, 64, tokens=True), default=""),
            F("count", c_int(1, 1000, ref=False), default=1), F("within", c_int(1, 86400, ref=False)),
            F("together", c_bool, default=False), F("hidden", c_bool, default=False),
            F("optional", c_bool, default=False)]
        if on in ("near", "hold", "ball_carry"):
            fields.append(F("sustain", c_int(1, 86400, ref=False)))
        out = table(fl, v, f, fields)
        trigger_rule(fl, v, out, f, on)
        if on == "ball_carry" and "sustain" in v and "to" not in v:
            fl.err("missing_field", f=join(f, "to"))
        return out
    return check


def c_stages(q):
    def check(fl, v, f):
        if not isinstance(v, list):
            fl.err("wrong_type", f=f, t="a list")
        if len(v) > 16:
            fl.err("too_many", f=f, n=16)
        if len(v) < 1:
            fl.err("too_few", f=f, n=1)
        # stage ids first: actions and branches name them
        for i, s in enumerate(v):
            if isinstance(s, dict) and isinstance(s.get("id"), str) and ID_RE.match(s["id"]):
                q.stages.add(s["id"])
        out = []
        seen = set()
        for i, s in enumerate(v):
            sf = f"{f}[{i}]"

            def goal_ids(fl, x, p, i=i):
                return array_of(c_goal(q, i), 0, 8)(fl, x, p)

            st = table(fl, s, sf, [
                F("id", c_id, True), F("text", c_text(0, 200, tokens=True), default=""),
                F("on_enter", c_actions(q), default=[]), F("rules", array_of(c_rule(q), 0, 12), default=[]),
                F("goals", goal_ids, default=[]), F("need", c_enum(["all", "any"]), default="all"),
                F("next", stage_name(q)), F("branch", c_branch(q)),
            ])
            gids = [g["id"] for g in st["goals"]]
            for j, g in enumerate(gids):
                if gids.index(g) != j:
                    fl.err("duplicate_id", f=f"{sf}.goals[{j}].id", v=g)
            if st["branch"] is not None:
                conflict(fl, s, sf, "next", "branch")
                for g in sorted(st["branch"]):
                    if g not in gids:
                        fl.err("unknown_ref", f=f"{sf}.branch.{g}", v=g, k="goal of this stage")
            if st["id"] in seen:
                fl.err("duplicate_id", f=f"{sf}.id", v=st["id"])
            seen.add(st["id"])
            out.append(st)
        stage_loops(fl, out, f)
        return out
    return check


def on_enter_flow(st):
    """The flow action that ends a stage's on_enter, with its index, or None."""
    for j, a in enumerate(st["on_enter"]):
        if a["do"] in ("stage", "complete", "fail"):
            return j, a
    return None


def stage_loops(fl, stages, f):
    """A stage whose on_enter, through the on_enter of the stages it moves to, comes back to it would change
    stage for ever with no event between: stage_loop, reported at the first such stage in the file."""
    index = {st["id"]: i for i, st in enumerate(stages)}
    for i in range(len(stages)):
        path = [i]
        cur = i
        while True:
            fa = on_enter_flow(stages[cur])
            if fa is None or fa[1]["do"] != "stage" or fa[1]["to"] not in index:
                break
            cur = index[fa[1]["to"]]
            if cur == i:
                j = on_enter_flow(stages[i])[0]
                names = " -> ".join(stages[k]["id"] for k in path + [i])
                fl.err("stage_loop", f=f"{f}[{i}].on_enter[{j}]", v=stages[i]["id"], list=names)
            if cur in path:
                break
            path.append(cur)


def stage_name(q):
    def check(fl, v, f):
        c_id(fl, v, f)
        fl.later(lambda: None if v in q.stages else fl.err("unknown_ref", f=f, v=v, k="stage"))
        return v
    return check


def c_branch(q):
    def check(fl, v, f):
        if not isinstance(v, dict):
            fl.err("wrong_type", f=f, t="a table")
        out = {}
        for g in sorted(v):
            p = join(f, g)
            if not ID_RE.match(g):
                fl.err("bad_id", f=p, v=g)
            out[g] = stage_name(q)(fl, v[g], p)
        return out
    return check


def c_start(q, kind):
    def check(fl, v, f):
        if not isinstance(v, dict):
            fl.err("wrong_type", f=f, t="a table")
        if "talk" in v:
            if kind == "event":
                fl.err("bad_value", f=join(f, "talk"), v="talk", list="schedule, world")
            out = table(fl, v, f, [F("talk", c_ref("NPC", lambda: q.pack_npcs), True), F("node", c_id, True)])
            node_of(fl, out["talk"], out["node"], join(f, "node"))
            return out
        if "on" not in v:
            fl.err("needs_one", f=f, list="talk, on")
        allowed = ["schedule", "world"] if kind == "event" else START_TRIGGERS
        on = c_enum(allowed)(fl, v["on"], join(f, "on"))
        out = table(fl, v, f, [F("on", lambda fl, x, p: x, True)] + trigger_fields(q, on))
        trigger_rule(fl, v, out, f, on)
        return out
    return check


def c_rewards(q):
    def on_goal(fl, v, f):
        if not isinstance(v, dict):
            fl.err("wrong_type", f=f, t="a table")
        out = {}
        for g in sorted(v):
            p = join(f, g)
            if not ID_RE.match(g):
                fl.err("bad_id", f=p, v=g)
            out[g] = c_actions(q, 1)(fl, v[g], p)
            fl.later(lambda g=g, p=p: None if any(g in gs for gs in q.goals.values())
                     else fl.err("unknown_ref", f=p, v=g, k="goal"))
        return out
    return lambda fl, v, f: table(fl, v, f, [F("on_complete", c_actions(q), default=[]),
                                             F("on_goal", on_goal, default={})])


# ---------------------------------------------------------------- the file

def hooks_check(fl, v, f):
    c_packpath("scripts/", ".lua")(fl, v, f)
    fl.hooks = v
    fl.later(lambda: None if "server/" + v in fl.pack.files else fl.err("missing_file", f=f, v=v))
    return v


def quest_top(fl, q, stem, kind_seen):
    def format_check(fl, v, f):
        if not is_int(v):
            fl.err("wrong_type", f=f, t="a whole number")
        if v != 1:
            fl.err("unsupported_format", v=v, f=f)
        return v

    def id_check(fl, v, f):
        c_id(fl, v, f)
        if v != stem:
            fl.err("id_mismatch", v=v, s=stem, f=f)
        return v

    kind = kind_seen
    return [
        F("format", format_check, True),
        F("id", id_check, True),
        F("name", c_text(1, 64), True),
        F("kind", c_enum(["quest", "event"]), default="quest"),
        F("who", c_enum(["solo", "party", "nearby", "arena"]), default="solo" if kind == "quest" else "nearby"),
        F("party_max", c_int(1, 16, ref=False), default=4),
        F("join_range", c_int(0, 4096, ref=False), default=600),
        F("start", c_start(q, kind), True),
        F("requires", c_qcondition(q)),
        F("repeat", c_enum(["never", "daily", "always"]), default="never"),
        F("cooldown_s", c_int(0, 604800, ref=False), default=0),
        F("time_limit", c_int(0, 86400, ref=False), default=0),
        F("hooks", hooks_check),
        F("auto_join", c_bool, default=False),
        F("quiet", c_bool, default=False),
        F("stage", c_stages(q), True),
        F("rewards", c_rewards(q)),
    ]


def check_quest_file(pack, path):
    stem = path[len("server/quests/"):-len(".quest.toml")]
    fl = File(pack, path)
    q = Q()
    q.pack_npcs = pack.npcs
    q.pack_loot = pack.loot
    q.pack_quests = pack.quests

    def body(fl, data):
        if "format" in data:
            quest_top(fl, q, stem, "quest")[0].check(fl, data["format"], "format")
        kind = data.get("kind", "quest")
        if "kind" in data:
            kind = c_enum(["quest", "event"])(fl, kind, "kind")
        # the names a file binds come before the walk reads them
        prebind(q, data)
        out = walk(fl, data, quest_top(fl, q, stem, kind))
        for i, st in enumerate(out["stage"]):
            q.goals[i] = [g["id"] for g in st["goals"]]
        if kind == "quest" and out["who"] == "nearby":
            fl.err("bad_value", f="who", v="nearby", list="solo, party, arena")
        return out

    probs, out = run_file(fl, pack.files[path], body)
    if out is None:
        return probs, None
    pack.quest_data[out["id"]] = out
    return probs, {"id": out["id"], "file": path, "kind": out["kind"]}


def prebind(q, data):
    """@refs are bound by spawn, spawn_ball, spawn_flag and a schedule's ref, wherever they are in the file."""
    def visit(x):
        if isinstance(x, dict):
            do = x.get("do")
            r = x.get("ref")
            if isinstance(r, str) and ID_RE.match(r):
                if do == "spawn":
                    q.npc_refs.add("@" + r)
                elif do in ("spawn_ball", "spawn_flag"):
                    q.ball_refs.add("@" + r)
                elif x.get("on") == "schedule":
                    q.region_refs.add("@" + r)
            for v in x.values():
                visit(v)
        elif isinstance(x, list):
            for v in x:
                visit(v)
    visit(data)
