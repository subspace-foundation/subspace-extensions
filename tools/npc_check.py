"""Reference checker for NPC packs: the `check_npc_pack` operation of spec/npc.md.

This is the model the npc conformance vectors are generated from
(tools/gen_npc_vectors.py). It follows the page section by section; where the
two disagree, the page is right and this file has a bug.

    from npc_check import check_npc_pack
    result = check_npc_pack({"files": {...}, "settings": [...]})
"""

from __future__ import annotations

import re
import tomllib

# ---------------------------------------------------------------- constants

ID_RE = re.compile(r"^[a-z0-9_-]{1,32}\Z")
PARAM_RE = re.compile(r"^\$[a-z0-9_]{1,32}\Z")
FN_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]{0,63}\Z")
PACK_ID_RE = re.compile(r"^[a-z0-9._-]{1,64}\Z")
PATH_COMPONENT_RE = re.compile(r"^[a-z0-9._-]+\Z")
NUM_RE = re.compile(r"^-?[0-9]+(\.[0-9]+)?\Z")
NUMBER_TEXT_RE = re.compile(r"(0|[1-9][0-9]*)\Z")  # since 0.14.0: lvz and sound numbers
TOKEN_RE = re.compile(r"\$[a-z_]+")
TEXT_TOKENS = ("$player", "$level", "$name", "$greeting")

COORD = (0, 16383)
SPEED = (0, 5000)
SELECTORS = ["top_threat", "second_threat", "nearest", "farthest", "random", "all", "charge", "self"]
WEAPONS = ["bullet", "bomb", "mine", "thor", "burst", "repel"]
PATTERNS = ["aimed", "spread", "ring", "spiral", "sweep", "rain", "mines", "bomb", "thor", "repel"]
ARMOR = ["bullet", "bomb", "shrapnel", "burst", "thor"]

STANDARD_SETTINGS = [
    {"key": "Difficulty", "type": "choice", "default": "normal",
     "choices": ["story", "normal", "hard", "heroic"]},
    {"key": "HpScale", "type": "number", "default": 1, "min": 0.1, "max": 10},
    {"key": "PlayerScaling", "type": "bool", "default": True},
    {"key": "RespawnScale", "type": "number", "default": 1, "min": 0, "max": 10},
    {"key": "LootTable", "type": "choice", "default": "normal",
     "choices": ["normal", "generous", "off"]},
    {"key": "LootScale", "type": "number", "default": 1, "min": 0, "max": 5},
    {"key": "XpScale", "type": "number", "default": 1, "min": 0, "max": 5},
    {"key": "LateJoin", "type": "choice", "default": "locked", "choices": ["locked", "open"]},
]

MESSAGES = {
    "toml_syntax": "{p} is not valid TOML.",
    "missing_field": "{f} is required.",
    "wrong_type": "{f} must be {t}.",
    "out_of_range": "{f} must be from {lo} to {hi}.",
    "bad_length": "{f} must be {lo} to {hi} bytes long.",
    "too_many": "{f} may have at most {n} entries.",
    "too_few": "{f} has too few entries: it needs at least {n}.",
    "bad_id": '{f} "{v}" is not a valid id: use 1 to 32 lowercase letters, digits, "_" or "-".',
    "bad_value": '{f} "{v}" is not one of: {list}.',
    "duplicate_id": '{f} "{v}" is used more than once.',
    "unsupported_format": "format {v} is not supported: this checker reads format 1.",
    "id_mismatch": 'id "{v}" does not match the file name "{s}".',
    "bad_name": 'name "{v}" must be 1 to 20 printable ASCII characters, without a space at either end.',
    "bad_path": '{f} "{v}" is not a valid pack path for this field.',
    "bad_pack_id": '{f} "{v}" is not a valid pack id.',
    "bad_param": '{f} "{v}" is not a valid parameter: use "$" and 1 to 32 lowercase letters, digits or "_".',
    "bad_fn": '{f} "{v}" is not a valid script function name.',
    "conflict": "{f} and {g} cannot both be set.",
    "needs_one": "{f} needs one of: {list}.",
    "min_over_max": "{f} is above {g}.",
    "not_below": "{f} must be below {g}.",
    "unknown_ref": '{f} names "{v}", but there is no {k} with that id.',
    "not_emitter": '{f} names "{v}", which is a part without emitter = true.',
    "missing_file": '{f} names "{v}", but the pack has no file server/{v}.',
    "bad_condition": '{f} "{v}" is not a valid condition: {why}.',
    "bad_event": '{f} "{v}" is not a valid event.',
    "place_kind": '{f} names "{v}", which is a {k}, but it must be {w}.',
    "setting_type": '{f} refers to the {t} setting "{v}", but it must be {w}.',
    "setting_clash": 'The pack setting "{v}" has the name of a standard NPC setting.',
    "needs_hooks": "{f} uses a script function, but its file names no hooks file.",
    "bad_weapon": '{f} "{v}" cannot be used with the pattern "{s}".',
    "missing_param": '{f} spawns "{v}" without its parameter "{s}".',
    "phase_no_end": "{f} needs until_hp, until_parts or until_ms: only the last phase may run to the end.",
    "bad_number": '{f} "{v}" must be a whole number from {lo} to {hi}, written as text.',
    "bad_size": '{f} "{v}" is not a size: use a whole number, or "party" with +, - or * and a whole number.',
    "bad_banner": '{f} "{v}" is not a banner id: use <pack_id>/<key> or a bare key.',
    "unknown_banner": '{f} "{v}" is a key in none of the banner packs the pack uses that the zone has ({list}).',
    "banner_pack_not_used": '{f} "{v}" names the banner pack {p}, which uses_banners does not list ({list}).',
    "unknown_banner_pack": '{f} "{v}" names the banner pack {p}, which the zone does not have.',
    "unknown_banner_key": '{f} "{v}": the banner pack {p} has no key "{k}".',
    "stage_loop": '{f} enters stage "{v}" again with no event between: {list}.',
    "ambiguous_banner": '{f} "{v}" is a key in more than one banner pack the pack uses ({list}): write <pack_id>/<key>.',
    # warnings
    "unknown_key": "{f} is not a key this format defines.",
    "unknown_setting": '{f} refers to the setting "{v}", which the pack does not declare.',
    "unknown_place": '{f} names "{v}", which is neither a place of the pack nor a region of the map.',
    "unknown_item": '{f} names the item "{v}", which rewards.toml does not list.',
    "unknown_token": '{f} has the token "{v}", which is not one of $player, $level, $name and $greeting.',
    "unfair_skill": "{f} can hit less than 300 ms after it starts with no telegraph before it.",
    "emit_budget": "{f} can fire {n} projectiles in one second, above the NPC budget of {m}.",
    "ship_not_reserved": "stats.ship {v} is not one of the arena's reserved ship types.",
    "hostile_talk": "dialogue has nodes, but a hostile NPC talks only through barks.",
    "stat_item": "{f} is not cosmetic: a zone gives it only where its operator allows items with effects.",
}

WARNINGS = {"unknown_key", "unknown_setting", "unknown_place", "unknown_item", "unknown_token",
            "unfair_skill", "emit_budget", "ship_not_reserved", "hostile_talk", "stat_item"}


def fmt(x) -> str:
    """Numbers as the page writes them: integers plainly, others as the shortest decimal."""
    if isinstance(x, bool):
        return "true" if x else "false"
    if isinstance(x, int):
        return str(x)
    if isinstance(x, float):
        if x.is_integer():
            return str(int(x))
        return repr(x)
    return str(x)


class Stop(Exception):
    pass


# ---------------------------------------------------------------- the context

class Pack:
    """What the files of one pack can refer to."""

    def __init__(self, inp):
        self.files = inp.get("files", {})
        self.settings = {s["key"].lower(): s for s in inp.get("settings", [])}
        self.regions = inp.get("regions")
        self.reserved = inp.get("reserved_ships", [])
        self.budget = inp.get("npc_emit_budget", 60)
        self.places = None  # name -> kind, when places.toml is valid
        self.items = None  # item ids, when rewards.toml is valid
        self.titles = None  # title ids, when rewards.toml is valid
        self.looks = None  # look ids, when rewards.toml is valid
        self.uses_banners = None  # banner pack ids, when rewards.toml is valid
        # since 0.39.0, run_quest only: quest files of another pack than pack_id, by file_packs, whose bare banner
        # keys are not resolved against this (merged) pack's uses_banners
        self.foreign = frozenset()
        bp = inp.get("banner_packs")
        self.banner_packs = None if bp is None else {k: set(v) for k, v in bp.items()}
        self.quests = sorted(
            p[len("server/quests/"):-len(".quest.toml")] for p in self.files
            if p.startswith("server/quests/") and p.endswith(".quest.toml") and p.count("/") == 2)
        self.quest_data = {}
        self.npcs = sorted(
            p[len("server/npcs/"):-len(".npc.toml")] for p in self.files
            if p.startswith("server/npcs/") and p.endswith(".npc.toml") and p.count("/") == 2)
        self.loot = sorted(
            p[len("server/loot/"):-len(".toml")] for p in self.files
            if p.startswith("server/loot/") and p.endswith(".toml") and p.count("/") == 2)
        self.npc_params = {}  # id -> sorted params, for valid NPC files
        # for run_npc: arena values for settings, and what the valid files hold
        self.values = {k.lower(): v for k, v in (inp.get("values") or {}).items()}
        self.npc_data = {}
        self.loot_data = {}
        self.place_geo = {}
        self.spawner_data = []


class File:
    def __init__(self, pack: Pack, path: str):
        self.pack = pack
        self.path = path
        self.warnings = []
        self.deferred = []
        self.params = set()
        self.setting_refs = set()
        self.hooks = None
        self.ids = {}  # namespace -> {id: entry}

    def problem(self, code, **kw):
        msg = MESSAGES[code].format(**{k: (fmt(v) if not isinstance(v, str) else v) for k, v in kw.items()})
        return {
            "code": code,
            "severity": "warning" if code in WARNINGS else "error",
            "file": self.path,
            "where": kw.get("f"),
            "message": msg,
        }

    def err(self, code, **kw):
        raise Stop(self.problem(code, **kw))

    def warn(self, code, **kw):
        self.warnings.append(self.problem(code, **kw))

    def later(self, fn):
        self.deferred.append(fn)


def join(path, key):
    return key if not path else f"{path}.{key}"


# ---------------------------------------------------------------- value checks

def is_int(v):
    return isinstance(v, int) and not isinstance(v, bool)


def is_num(v):
    return (isinstance(v, (int, float))) and not isinstance(v, bool)


def check_unknown(fl: File, table: dict, known, path):
    for k in sorted(table):
        if k not in known:
            fl.warn("unknown_key", f=join(path, k))


def setting_ref(fl: File, v, f, kind, lo=None, hi=None, need_default=True):
    """A `{ setting = "Key", default = ... }` table. kind: int, number, region, point, path."""
    known = ("setting", "default") if need_default else ("setting",)
    check_unknown(fl, v, known, f)
    key = v.get("setting")
    if not isinstance(key, str):
        if key is None:
            fl.err("missing_field", f=join(f, "setting"))
        fl.err("wrong_type", f=join(f, "setting"), t="text")
    default = None
    if need_default:
        if "default" not in v:
            fl.err("missing_field", f=join(f, "default"))
        default = v["default"]
        df = join(f, "default")
        if kind == "int":
            if not is_int(default):
                fl.err("wrong_type", f=df, t="a whole number")
        elif not is_num(default):
            fl.err("wrong_type", f=df, t="a number")
        if not lo <= default <= hi:
            fl.err("out_of_range", f=df, lo=lo, hi=hi)
    fl.setting_refs.add(key)
    if need_default:
        default = arena_value(fl.pack, key, kind, lo, hi, default)

    def resolve():
        s = fl.pack.settings.get(key.lower())
        if s is None:
            fl.warn("unknown_setting", f=f, v=key)
            return
        ok = {"int": ("int",), "number": ("int", "number"), "region": ("region",),
              "point": ("point",), "path": ("path",)}[kind]
        if s["type"] not in ok:
            w = {"int": "an int setting", "number": "an int or number setting",
                 "region": "a region setting", "point": "a point setting",
                 "path": "a path setting"}[kind]
            fl.err("setting_type", f=f, t=s["type"], v=key, w=w)

    fl.later(resolve)
    if not need_default:
        return {"setting": key}
    return default


def arena_value(pack, key, kind, lo, hi, default):
    """run_npc: the arena's value for a declared setting, if valid for it and for the field."""
    s = pack.settings.get(key.lower())
    v = pack.values.get(key.lower())
    if s is None or v is None or s["type"] not in ("int", "number"):
        return default
    if kind == "int" and (not is_int(v) or s["type"] != "int"):
        return default
    if not is_num(v):
        return default
    if not (s.get("min", -1e18) <= v <= s.get("max", 1e18)) or not lo <= v <= hi:
        return default
    return v


def c_int(lo, hi, ref=True):
    def check(fl, v, f):
        if isinstance(v, dict) and ref:
            return setting_ref(fl, v, f, "int", lo, hi)
        if not is_int(v):
            fl.err("wrong_type", f=f, t="a whole number or a setting reference" if ref else "a whole number")
        if not lo <= v <= hi:
            fl.err("out_of_range", f=f, lo=lo, hi=hi)
        return v
    return check


def c_num(lo, hi, ref=True):
    def check(fl, v, f):
        if isinstance(v, dict) and ref:
            return setting_ref(fl, v, f, "number", lo, hi)
        if not is_num(v):
            fl.err("wrong_type", f=f, t="a number or a setting reference" if ref else "a number")
        if not lo <= v <= hi:
            fl.err("out_of_range", f=f, lo=lo, hi=hi)
        return v
    return check


def c_bool(fl, v, f):
    if not isinstance(v, bool):
        fl.err("wrong_type", f=f, t="true or false")
    return v


def check_tokens(fl, v, f):
    for tok in TOKEN_RE.findall(v):
        if tok not in TEXT_TOKENS:
            fl.warn("unknown_token", f=f, v=tok)


def c_text(lo, hi, tokens=False):
    def check(fl, v, f):
        if not isinstance(v, str):
            fl.err("wrong_type", f=f, t="text")
        n = len(v.encode())
        if not lo <= n <= hi:
            fl.err("bad_length", f=f, lo=lo, hi=hi)
        if tokens:
            check_tokens(fl, v, f)
        return v
    return check


def c_id(fl, v, f):
    if not isinstance(v, str):
        fl.err("wrong_type", f=f, t="text")
    if not ID_RE.match(v):
        fl.err("bad_id", f=f, v=v)
    return v


def c_enum(values):
    def check(fl, v, f):
        if not isinstance(v, str):
            fl.err("wrong_type", f=f, t="text")
        if v not in values:
            fl.err("bad_value", f=f, v=v, list=", ".join(values))
        return v
    return check


def c_fn(fl, v, f):
    if not isinstance(v, str):
        fl.err("wrong_type", f=f, t="text")
    if not FN_RE.match(v):
        fl.err("bad_fn", f=f, v=v)
    return v


def c_pair(lo, hi):
    def check(fl, v, f):
        if not (isinstance(v, list) and len(v) == 2):
            fl.err("wrong_type", f=f, t="a pair [low, high]")
        out = [c_int(lo, hi)(fl, x, f"{f}[{i}]") for i, x in enumerate(v)]
        if out[0] > out[1]:
            fl.err("min_over_max", f=f"{f}[0]", g=f"{f}[1]")
        return out
    return check


def raw_point(fl, v, f, lo, hi, word):
    if not (isinstance(v, list) and len(v) == 2 and all(is_int(x) for x in v)):
        fl.err("wrong_type", f=f, t=word)
    for i, x in enumerate(v):
        if not lo <= x <= hi:
            fl.err("out_of_range", f=f"{f}[{i}]", lo=lo, hi=hi)
    return v


def c_offset(fl, v, f):
    return raw_point(fl, v, f, -1024, 1024, "an offset [x, y]")


def c_packpath(prefix, suffix):
    def check(fl, v, f):
        if not isinstance(v, str):
            fl.err("wrong_type", f=f, t="text")
        parts = v.split("/")
        ok = (len(v.encode()) <= 128 and all(PATH_COMPONENT_RE.match(p) and p not in (".", "..") for p in parts)
              and v.startswith(prefix) and v.endswith(suffix) and len(v) > len(prefix) + len(suffix))
        if not ok:
            fl.err("bad_path", f=f, v=v)
        return v
    return check


def c_list(item, lo, hi):
    def check(fl, v, f):
        if not isinstance(v, list):
            fl.err("wrong_type", f=f, t="a list")
        if len(v) > hi:
            fl.err("too_many", f=f, n=hi)
        if len(v) < lo:
            fl.err("too_few", f=f, n=lo)
        return [item(fl, x, f"{f}[{i}]") for i, x in enumerate(v)]
    return check


def c_unique_ids(item, lo, hi):
    """A list of ids without repeats."""
    def check(fl, v, f):
        out = c_list(item, lo, hi)(fl, v, f)
        seen = set()
        for i, x in enumerate(out):
            if x in seen:
                fl.err("duplicate_id", f=f"{f}[{i}]", v=x)
            seen.add(x)
        return out
    return check


# ---------------------------------------------------------------- places

AREA_KINDS = ("circle", "rect", "polygon", "region")
POINT_KINDS = ("point", "circle", "rect", "polygon", "region")
PATH_KINDS = ("path",)
KIND_WORD = {"point": "point place", "circle": "circle place", "rect": "rect place",
             "polygon": "polygon place", "path": "path place", "region": "map region"}


def resolve_place(fl, name, f, kinds, want):
    def resolve():
        pk = fl.pack.places
        if pk is not None and name in pk:
            kind = pk[name]
        elif fl.pack.regions is not None and name in fl.pack.regions:
            kind = "region"
        else:
            if fl.pack.regions is not None:
                fl.warn("unknown_place", f=f, v=name)
            return
        if kind not in kinds:
            fl.err("place_kind", f=f, v=name, k=KIND_WORD[kind], w=want)
    fl.later(resolve)


def param(fl, v, f):
    if not PARAM_RE.match(v):
        fl.err("bad_param", f=f, v=v)
    fl.params.add(v[1:])
    return v


def place_name(fl, v, f, kinds, want):
    if v.startswith("$"):
        return param(fl, v, f)
    if not ID_RE.match(v):
        fl.err("bad_id", f=f, v=v)
    resolve_place(fl, v, f, kinds, want)
    return v


def c_area(fl, v, f):
    if isinstance(v, dict):
        return setting_ref(fl, v, f, "region", need_default=False)
    if not isinstance(v, str):
        fl.err("wrong_type", f=f, t="a place name or a setting reference")
    return place_name(fl, v, f, AREA_KINDS, "an area")


def c_point(words=()):
    def check(fl, v, f):
        if isinstance(v, dict):
            return setting_ref(fl, v, f, "point", need_default=False)
        if isinstance(v, list):
            return raw_point(fl, v, f, *COORD, "a point [x, y]")
        if not isinstance(v, str):
            fl.err("wrong_type", f=f, t="a place name, a point [x, y] or a setting reference")
        if v in words:
            return v
        return place_name(fl, v, f, POINT_KINDS, "a point or an area")
    return check


def c_path(fl, v, f):
    if isinstance(v, dict):
        return setting_ref(fl, v, f, "path", need_default=False)
    if isinstance(v, list):
        if not (2 <= len(v) <= 64):
            fl.err("too_many" if len(v) > 64 else "too_few", f=f, n=64 if len(v) > 64 else 2)
        return [raw_point(fl, p, f"{f}[{i}]", *COORD, "a point [x, y]") for i, p in enumerate(v)]
    if not isinstance(v, str):
        fl.err("wrong_type", f=f, t="a place name, a list of points or a setting reference")
    return place_name(fl, v, f, PATH_KINDS, "a path")


def c_who(fl, v, f):
    if not isinstance(v, str):
        fl.err("wrong_type", f=f, t="text")
    if v.startswith("$"):
        return param(fl, v, f)
    if v == "leader":
        return v
    if not ID_RE.match(v):
        fl.err("bad_id", f=f, v=v)
    ref(fl, v, f, "NPC", fl.pack.npcs)
    return v


def ref(fl, v, f, kind, pool_fn):
    """A reference to an id; pool_fn is a collection or a function returning one, read later."""
    def resolve():
        pool = pool_fn() if callable(pool_fn) else pool_fn
        if v not in pool:
            fl.err("unknown_ref", f=f, v=v, k=kind)
    fl.later(resolve)


def c_ref(kind, pool_fn):
    def check(fl, v, f):
        c_id(fl, v, f)
        ref(fl, v, f, kind, pool_fn)
        return v
    return check


# ---------------------------------------------------------------- conditions and events

TOK_RE = re.compile(r"\(|\)|<=|>=|!=|<|>|=|[^\s()<>=!]+")
OPS = ("<", "<=", ">", ">=", "=", "!=")
NPC_NUMERIC = ("hp", "phase", "players", "elapsed")
NPC_BOOL = ("shielded", "enraged")
NPC_PREFIX_BOOL = ("part",)
PLAYER_NUMERIC = ("level", "ship")
PLAYER_PREFIX_NUMERIC = ("items", "standing")
PLAYER_PREFIX_BOOL = ("flag", "title", "world")
QUEST_STATES = ("none", "active", "done", "failed")
COND_MAX_DEPTH = 64


class CondError(ValueError):
    """Why a text is not a condition; the message completes "is not a valid condition: ..."."""


STANDING_ARG_RE = re.compile(r"^(?:[a-z0-9]+(?:[.-][a-z0-9]+)*/)?[a-z0-9_-]{1,32}\Z")
CONTEXT_NAMES = {"npc": "an NPC condition", "player": "a dialogue condition", "quest": "a quest condition"}


def cond_tokens(text):
    toks = TOK_RE.findall(text)
    if "".join(toks) != re.sub(r"\s+", "", text):
        bad = next(c for c in text if not c.isspace() and c not in "".join(toks))
        raise CondError(f'"{bad}" is not a name, a number, a comparison or a parenthesis')
    if not toks:
        raise CondError("it is empty")
    return toks


class CondParser:
    """The grammar both condition kinds share; atom() is the kind's own."""

    def __init__(self, text):
        self.toks = cond_tokens(text)
        self.pos = 0
        self.refs = []
        self.depth = 0

    def peek(self):
        return self.toks[self.pos] if self.pos < len(self.toks) else None

    def take(self):
        t = self.peek()
        if t is None:
            raise CondError("it ends too early")
        self.pos += 1
        return t

    def op_number(self, name):
        if self.peek() not in OPS:
            raise CondError(f'"{name}" needs a comparison and a number, such as {name} >= 1')
        self.take()
        t = self.peek()
        if t is None:
            raise CondError(f'it ends where a number should follow "{name}"')
        if not NUM_RE.match(t):
            raise CondError(f'"{t}" should be a number')
        self.take()

    def quest_state(self, t):
        if self.peek() not in ("=", "!="):
            raise CondError(f'"{t}" takes = or != and a state ({", ".join(QUEST_STATES)})')
        self.take()
        x = self.peek()
        if x not in QUEST_STATES:
            raise CondError(f'"{x}" is not a quest state: use {", ".join(QUEST_STATES)}')
        self.take()

    def name_token(self):
        t = self.peek()
        if t is None:
            raise CondError("it ends where a name should be")
        if t in ("and", "or", "not", ")", "(") or t in OPS:
            raise CondError(f'"{t}" is where a name should be')
        return self.take()

    def nest(self):
        self.depth += 1
        if self.depth > COND_MAX_DEPTH:
            raise CondError(f"it nests not and ( more than {COND_MAX_DEPTH} deep")

    def factor(self):
        t = self.peek()
        if t is None:
            raise CondError("it ends where a name should be")
        if t == "not":
            self.take()
            self.nest()
            self.factor()
            self.depth -= 1
        elif t == "(":
            self.take()
            self.nest()
            self.expr()
            if self.peek() != ")":
                raise CondError('a "(" is not closed')
            self.take()
            self.depth -= 1
        else:
            self.atom()

    def term(self):
        self.factor()
        while self.peek() == "and":
            self.take()
            self.factor()

    def expr(self):
        self.term()
        while self.peek() == "or":
            self.take()
            self.term()

    def parse(self):
        self.expr()
        if self.pos != len(self.toks):
            t = self.toks[self.pos]
            if t == ")":
                raise CondError('a ")" has no "(" before it')
            raise CondError(f'"{t}" follows a complete condition: join them with and or or')
        return self.refs


class NpcCondParser(CondParser):
    def __init__(self, text, context):
        super().__init__(text)
        self.context = context

    def unknown(self, t):
        return CondError(f'"{t}" is not something {CONTEXT_NAMES[self.context]} can read')

    def atom(self):
        t = self.name_token()
        name, colon, arg = t.partition(":")
        if name == "script":
            if not FN_RE.match(arg):
                raise CondError(f'"{arg}" is not a function name')
            self.refs.append(("script", arg))
            return
        if self.context == "npc":
            if not colon and name in NPC_NUMERIC:
                self.op_number(name)
                return
            if not colon and name in NPC_BOOL:
                return
            if name in NPC_PREFIX_BOOL and ID_RE.match(arg):
                self.refs.append((name, arg))
                return
            raise self.unknown(t)
        if not colon and name in PLAYER_NUMERIC:
            self.op_number(name)
            return
        if name == "standing" and STANDING_ARG_RE.match(arg):
            self.op_number(t)
            return
        if name in PLAYER_PREFIX_NUMERIC and ID_RE.match(arg):
            self.op_number(t)
            self.refs.append((name, arg))
            return
        if name in PLAYER_PREFIX_BOOL and ID_RE.match(arg):
            self.refs.append((name, arg))
            return
        if name == "quest" and ID_RE.match(arg):
            self.quest_state(t)
            self.refs.append((name, arg))
            return
        raise self.unknown(t)


def condition_problem(text, context):
    """(refs, None) for a condition, or (None, why)."""
    try:
        return NpcCondParser(text, context).parse(), None
    except CondError as e:
        return None, str(e)


def parse_condition(text, context):
    """Returns the atoms with references, or None if the text is not a condition."""
    return condition_problem(text, context)[0]


EVENT_WORDS = ("aggro", "hit", "attacked", "no_target", "leash", "home_reached", "ally_attacked")


def valid_event(text):
    if not isinstance(text, str):
        return False
    parts = text.split()
    if len(parts) == 1 and parts[0] in EVENT_WORDS:
        return True
    if len(parts) == 3 and parts[0] == "hp" and parts[1] in ("<", "<=", ">", ">=") and NUM_RE.match(parts[2]):
        return 0 <= float(parts[2]) <= 1
    if len(parts) == 2:
        word, arg = parts
        if word in ("player_near", "player_far") and arg.isdigit():
            return 1 <= int(arg) <= 4096
        if word == "timer" and arg.isdigit():
            return 1 <= int(arg) <= 3600000
        if word == "phase" and arg.isdigit():
            return 1 <= int(arg) <= 8
        if word == "signal":
            return bool(ID_RE.match(arg))
    return False


def c_event(fl, v, f):
    if not isinstance(v, str):
        fl.err("wrong_type", f=f, t="text")
    if not valid_event(v):
        fl.err("bad_event", f=f, v=v)
    return v


def c_condition(context):
    def check(fl, v, f):
        if not isinstance(v, str):
            fl.err("wrong_type", f=f, t="text")
        refs, why = condition_problem(v, context)
        if refs is None:
            fl.err("bad_condition", f=f, v=v, why=why)
        for kind, arg in refs:
            if kind == "script":
                needs_hooks(fl, f)
            elif kind == "part":
                ref(fl, arg, f, "part", lambda: fl.ids.get("part", {}))
            elif kind == "items":
                item_ref(fl, arg, f)
        return v
    return check


def needs_hooks(fl, f):
    def resolve():
        if fl.hooks is None:
            fl.err("needs_hooks", f=f)
    fl.later(resolve)


def item_ref(fl, v, f):
    def resolve():
        if fl.pack.items is not None and v not in fl.pack.items:
            fl.warn("unknown_item", f=f, v=v)
    fl.later(resolve)


# ---------------------------------------------------------------- tables

class F:
    """One field of a table: key, check, required, default."""

    def __init__(self, key, check, required=False, default=None):
        self.key, self.check, self.required, self.default = key, check, required, default


def table(fl, v, f, fields, extra_known=()):
    if not isinstance(v, dict):
        fl.err("wrong_type", f=f, t="a table")
    check_unknown(fl, v, [x.key for x in fields] + list(extra_known), f)
    out = {}
    for fd in fields:
        p = join(f, fd.key)
        if fd.key not in v:
            if fd.required:
                fl.err("missing_field", f=p)
            out[fd.key] = fd.default
            continue
        out[fd.key] = fd.check(fl, v[fd.key], p)
    return out


def c_table(fields, rule=None):
    def check(fl, v, f):
        out = table(fl, v, f, fields)
        if rule:
            rule(fl, v, out, f)
        return out
    return check


def array_of(entry, lo, hi, idspace=None):
    """An array of tables; idspace records ids and refuses repeats."""
    def check(fl, v, f):
        if not isinstance(v, list):
            fl.err("wrong_type", f=f, t="a list")
        if len(v) > hi:
            fl.err("too_many", f=f, n=hi)
        if len(v) < lo:
            fl.err("too_few", f=f, n=lo)
        out = []
        for i, x in enumerate(v):
            e = entry(fl, x, f"{f}[{i}]")
            out.append(e)
        if idspace:
            space = fl.ids.setdefault(idspace, {})
            for i, e in enumerate(out):
                if e["id"] in space:
                    fl.err("duplicate_id", f=f"{f}[{i}].id", v=e["id"])
                space[e["id"]] = e
        return out
    return check


def keyed(kind_key, common, kinds, rule=None, extra=None):
    """A table whose fields depend on one discriminating field."""
    def check(fl, v, f):
        if not isinstance(v, dict):
            fl.err("wrong_type", f=f, t="a table")
        lead = [fd for fd in common if fd.key == kind_key][0]
        kp = join(f, kind_key)
        if kind_key not in v:
            fl.err("missing_field", f=kp)
        kind = lead.check(fl, v[kind_key], kp)
        specific = kinds(kind) if callable(kinds) else kinds[kind]
        fields = common + specific
        out = table(fl, v, f, fields)
        if rule:
            rule(fl, v, out, f, kind)
        return out
    return check


def conflict(fl, v, f, a, b):
    if a in v and b in v:
        fl.err("conflict", f=join(f, a), g=join(f, b))


def needs_one(fl, v, f, keys):
    if not any(k in v for k in keys):
        fl.err("needs_one", f=f, list=", ".join(keys))


# ---------------------------------------------------------------- steps

def emit_fields(pattern):
    common = [
        F("weapon", c_enum(WEAPONS)),
        F("level", c_int(1, 4), default=1),
        F("bounce", c_int(0, 15), default=0),
        F("inherit_velocity", c_bool, default=False),
        F("shots", c_int(1, 1000), default=1),
        F("every_ms", c_int(10, 60000), default=100),
        F("target", c_enum(SELECTORS)),
        F("angle_deg", c_int(0, 359)),
        F("lead", c_bool, default=False),
        F("aim", c_enum(["direct", "lead"])),
        F("aim_arc_deg", c_int(0, 180), default=10),
    ]
    specific = {
        "aimed": [],
        "spread": [F("count", c_int(2, 40), True), F("arc_deg", c_int(1, 360), True)],
        "ring": [F("count", c_int(1, 40))],
        "spiral": [F("arms", c_int(1, 8), default=1), F("start_deg", c_int(0, 359), default=0),
                   F("step_deg", c_int(-180, 180), True)],
        "sweep": [F("from_deg", c_int(-720, 720), True), F("to_deg", c_int(-720, 720), True),
                  F("step_deg", c_int(1, 180), True)],
        "rain": [F("at", c_area, True), F("columns", c_int(2, 64), True), F("gaps", c_int(0, 63), default=0)],
        "mines": [F("count", c_int(1, 16), default=1), F("layout", c_enum(["around", "trail", "at"]), default="around"),
                  F("spacing", c_int(16, 1024), default=100)],
        "bomb": [F("shrapnel", c_int(0, 31), default=0)],
        "thor": [],
        "repel": [],
        "script": [],
    }[pattern]
    return common + specific


WEAPON_DEFAULT = {"mines": "mine", "bomb": "bomb", "thor": "thor", "repel": "repel"}
WEAPON_OK = {
    "mines": ["mine"], "bomb": ["bomb"], "thor": ["thor"], "repel": ["repel"],
    "ring": ["bullet", "bomb", "thor", "burst"], "script": WEAPONS,
}


def pattern_of(v):
    p = v.get("pattern")
    return "script" if isinstance(p, str) and p.startswith("script:") else p


def c_pattern(fl, v, f):
    if not isinstance(v, str):
        fl.err("wrong_type", f=f, t="text")
    if v.startswith("script:"):
        c_fn(fl, v[len("script:"):], f)
        needs_hooks(fl, f)
        return v
    if v not in PATTERNS:
        fl.err("bad_value", f=f, v=v, list=", ".join(PATTERNS + ["script:<function>"]))
    return v


def emit_rule(fl, v, out, f):
    pattern = pattern_of(v)
    if out["weapon"] is None:
        out["weapon"] = WEAPON_DEFAULT.get(pattern, "bullet")
    ok = WEAPON_OK.get(pattern, ["bullet", "bomb", "thor"])
    if out["weapon"] not in ok:
        fl.err("bad_weapon", f=join(f, "weapon"), v=out["weapon"], s=pattern)
    conflict(fl, v, f, "target", "angle_deg")
    if pattern == "ring" and out["count"] is None:
        out["count"] = 1 if out["weapon"] == "burst" else 8
    if pattern == "rain" and not out["gaps"] < out["columns"]:
        fl.err("out_of_range", f=join(f, "gaps"), lo=0, hi=out["columns"] - 1)
    if pattern == "sweep":
        out["shots"] = abs(out["to_deg"] - out["from_deg"]) // out["step_deg"] + 1


def move_fields(kind):
    return {
        "to": [F("to", c_point(("target", "telegraph", "home")), True), F("speed", c_int(*SPEED))],
        "dash": [F("to", c_point(("target", "telegraph", "home")), True), F("speed", c_int(*SPEED)),
                 F("overshoot", c_int(0, 1024), default=0)],
        "warp": [F("to", c_point(("target", "home")), True)],
        "orbit": [F("center", c_point(), True), F("radius", c_int(1, 4096), True), F("speed", c_int(*SPEED)),
                  F("dir", c_enum(["cw", "ccw"]), default="cw")],
        "hold": [F("at", c_point()), F("face", c_enum(["none", "spin", "target"]), default="none"),
                 F("spin_dps", c_int(0, 3600), default=0)],
        "path": [F("path", c_path, True), F("speed", c_int(*SPEED))],
    }[kind]


MOVE_KINDS = ["to", "dash", "warp", "orbit", "hold", "path"]
c_move = keyed("kind", [F("kind", c_enum(MOVE_KINDS), True)], move_fields)


def part_ref(fl, v, f):
    c_id(fl, v, f)
    ref(fl, v, f, "part", lambda: fl.ids.get("part", {}))
    return v


def c_params(fl, v, f):
    if not isinstance(v, dict):
        fl.err("wrong_type", f=f, t="a table")
    for k in sorted(v):
        if not re.fullmatch(r"[a-z0-9_]{1,32}", k):
            fl.err("bad_param", f=join(f, k), v=k)
        c_text(1, 64)(fl, v[k], join(f, k))
    return v


def step_fields(do):
    tele = [
        F("shape", c_enum(["line", "cone", "circle", "ring", "lane"]), True),
        F("target", c_enum(SELECTORS)), F("at", c_point()), F("angle_deg", c_int(0, 359)),
        F("size", c_int(1, 4096), True), F("size2", lambda fl, v, f: v), F("ms", c_int(1, 10000), True),
        F("hold_ms", c_int(0, 10000), default=0), F("safe", c_bool, default=False),
        F("tell", c_enum(["none", "face"]), default="none"), F("count", c_int(1, 4), default=1),
        F("arms", c_int(1, 8), default=1),
    ]
    return {
        "telegraph": tele,
        "emit": [F("pattern", c_pattern, True)],  # the rest come from the pattern
        "move": [F("kind", c_enum(MOVE_KINDS), True)],
        "open": [F("part", part_ref, True)],
        "close": [F("part", part_ref, True)],
        "shield": [F("ms", c_int(1, 60000), True)],
        "unshield": [],
        "bricks": [F("at", c_path, True), F("ms", c_int(1, 60000), True)],
        "summon": [F("npc", c_ref("NPC", lambda: None), True), F("count", c_int(1, 16), default=1),
                   F("at", c_point()), F("params", c_params)],
        "say": [F("text", c_text(1, 200), True), F("to", c_enum(["local", "arena", "banner"]), default="local")],
        "signal": [F("name", c_id, True)],
        "heal": [F("amount", c_int(1, 10000000)), F("fraction", c_num(0, 1))],
        "restore": [F("parts", c_list(part_ref, 1, 8), True)],
        "script": [F("fn", c_fn, True)],
    }[do]


DOS = ["telegraph", "emit", "move", "open", "close", "shield", "unshield", "bricks", "summon", "say",
       "signal", "heal", "restore", "script"]


def c_step(fl, v, f):
    if not isinstance(v, dict):
        fl.err("wrong_type", f=f, t="a table")
    head = [F("at_ms", c_int(0, 600000), default=0), F("do", c_enum(DOS), True)]
    # at_ms and do come first, then the fields of the step kind
    out = {}
    for fd in head:
        p = join(f, fd.key)
        if fd.key not in v:
            if fd.required:
                fl.err("missing_field", f=p)
            out[fd.key] = fd.default
        else:
            out[fd.key] = fd.check(fl, v[fd.key], p)
    do = out["do"]
    rest = dict(v)
    rest.pop("at_ms", None)
    rest.pop("do", None)
    if do == "emit":
        if "pattern" not in v:
            fl.err("missing_field", f=join(f, "pattern"))
        c_pattern(fl, v["pattern"], join(f, "pattern"))
        fields = [F("pattern", lambda fl, x, p: x, True)] + emit_fields(pattern_of(v))
        out.update(table(fl, rest, f, fields, extra_known=("at_ms", "do")))
        emit_rule(fl, v, out, f)
    elif do == "move":
        if "kind" not in v:
            fl.err("missing_field", f=join(f, "kind"))
        kind = c_enum(MOVE_KINDS)(fl, v["kind"], join(f, "kind"))
        fields = [F("kind", lambda fl, x, p: x, True)] + move_fields(kind)
        out.update(table(fl, rest, f, fields, extra_known=("at_ms", "do")))
    else:
        fields = step_fields(do)
        if do == "summon":
            fields[0] = F("npc", c_ref("NPC", fl.pack.npcs), True)
        out.update(table(fl, rest, f, fields, extra_known=("at_ms", "do")))
        if do == "script":
            needs_hooks(fl, join(f, "fn"))
        if do == "heal":
            needs_one(fl, v, f, ["amount", "fraction"])
            conflict(fl, v, f, "amount", "fraction")
        if do == "telegraph":
            conflict(fl, v, f, "target", "at")
            telegraph_rule(fl, v, out, f)
    return out


def telegraph_rule(fl, v, out, f):
    shape, size = out["shape"], out["size"]
    if shape == "ring" and size < 2:
        fl.err("out_of_range", f=join(f, "size"), lo=2, hi=4096)
    lo, hi, default = {
        "line": (1, 1024, 16), "lane": (1, 1024, 16), "cone": (1, 360, None),
        "circle": (0, 0, 0), "ring": (1, size - 1, size // 2),
    }[shape]
    p = join(f, "size2")
    if "size2" not in v:
        if default is None:
            fl.err("missing_field", f=p)
        out["size2"] = default
        return
    out["size2"] = c_int(lo, hi)(fl, v["size2"], p)


c_steps = lambda lo, hi: array_of(c_step, lo, hi)  # noqa: E731


# ---------------------------------------------------------------- the NPC file

def state_fields(kind):
    face = F("face", c_enum(["none", "spin", "target"]), default="none")
    spin = F("spin_dps", c_int(0, 3600), default=0)
    speed = F("speed", c_int(*SPEED))
    return {
        "idle": [face, spin],
        "patrol": [F("path", c_path, True), speed, F("loop", c_enum(["loop", "pingpong", "once"]), default="loop"),
                   F("wait_ms", c_int(0, 60000), default=0)],
        "wander": [F("region", c_area, True), speed, F("pause_ms", c_int(0, 60000), default=0)],
        "guard": [F("at", c_point(), True), F("radius", c_int(0, 4096), default=100)],
        "chase": [F("target", c_enum(SELECTORS), default="top_threat"), F("keep", c_pair(0, 4096), default=[0, 300]),
                  speed, F("strafe", c_enum(["none", "cw", "ccw"]), default="none")],
        "flee": [F("from", c_enum(SELECTORS), default="top_threat"), F("to", c_point(("group",))), speed],
        "follow": [F("who", c_who, True), F("offset", c_offset, default=[0, 0]), speed],
        "escort": [F("who", c_who, True), F("path", c_path), F("mode", c_enum(["defend", "assault"]), default="defend"),
                   F("defend_radius", c_int(0, 4096), default=300), speed],
        "hold": [F("at", c_point()), face, spin],
        "orbit": [F("center", c_point(), True), F("radius", c_int(1, 4096), True), speed,
                  F("dir", c_enum(["cw", "ccw"]), default="cw")],
        "dash": [F("to", c_point(("target",)), True), speed, F("overshoot", c_int(0, 1024), default=0)],
        "warp": [F("to", c_point(), True)],
        "return": [speed, F("heal", c_bool, default=False)],
        "script": [F("fn", c_fn, True)],
    }[kind]


STATE_KINDS = ["idle", "patrol", "wander", "guard", "chase", "flee", "follow", "escort", "hold", "orbit", "dash",
               "warp", "return", "script"]


def state_rule(fl, v, out, f, kind):
    if kind == "script":
        needs_hooks(fl, join(f, "fn"))


c_state = keyed("kind", [F("id", c_id, True), F("kind", c_enum(STATE_KINDS), True),
                         F("flight", c_enum(["ship", "drone"])),
                         F("hit", c_enum(["turn", "evade", "flinch", "none"])),
                         F("evade", c_enum(["away", "jink"]), default="away")], state_fields, state_rule)


def c_state_entry(fl, v, f):
    # id is checked before kind
    if not isinstance(v, dict):
        fl.err("wrong_type", f=f, t="a table")
    if "id" not in v:
        fl.err("missing_field", f=join(f, "id"))
    c_id(fl, v["id"], join(f, "id"))
    return c_state(fl, v, f)


def state_ref(fl, v, f, star=False):
    if not isinstance(v, str):
        fl.err("wrong_type", f=f, t="text")
    if star and v == "*":
        return v
    c_id(fl, v, f)
    ref(fl, v, f, "state", lambda: fl.ids.get("state", {}))
    return v


def leash_rule(fl, v, out, f):
    needs_one(fl, v, f, ["region", "radius"])


BEHAVIOUR = [
    F("initial", lambda fl, v, f: state_ref(fl, v, f), True),
    F("aggro_radius", c_int(0, 4096), default=0),
    F("social", c_table([F("group", c_id, True), F("radius", c_int(0, 4096), default=400)])),
    F("leash", c_table([F("region", c_area), F("radius", c_int(0, 16384))], leash_rule)),
    F("states", array_of(c_state_entry, 1, 16, "state"), True),
    F("on", array_of(c_table([
        F("from", lambda fl, v, f: state_ref(fl, v, f, star=True), True),
        F("when", c_event, True),
        F("to", lambda fl, v, f: state_ref(fl, v, f), True),
    ]), 0, 64), default=[]),
]


def look_fields():
    return [F("sheet", c_packpath("", ".png"), True), F("sprite", c_id, True), F("radius", c_int(1, 1024), True)]


def scale_rule(fl, v, out, f):
    if out["min_players"] > out["max_players"]:
        fl.err("min_over_max", f=join(f, "min_players"), g=join(f, "max_players"))


STATS = [
    F("hp", c_int(1, 10000000), True),
    F("armor", c_table([F(k, c_num(0, 10), default=1) for k in ARMOR])),
    F("radius", c_int(1, 1024), default=14),
    F("speed", c_int(*SPEED), default=200),
    F("turn", c_int(0, 3600), default=360),
    F("ship", c_int(1, 8), True),
    F("freq", c_int(0, 9999), default=9999),
    F("clip", c_bool, default=True),
    F("invulnerable", c_bool, default=False),
    F("position_hz", c_int(1, 100), default=10),
]

SCALE = [
    F("hp_per_player", c_num(0, 10), default=0),
    F("rate_per_player", c_num(0, 1), default=0),
    F("max_players", c_int(1, 255), default=40),
    F("min_players", c_int(1, 255), default=1),
    F("on", c_enum(["encounter", "engaged"]), default="encounter"),
]


def part_entry(fl, v, f):
    return table(fl, v, f, [
        F("id", c_id, True), F("offset", c_offset, default=[0, 0]), F("radius", c_int(1, 1024), True),
        F("mult", c_num(0, 10), default=1), F("active", c_bool, default=True), F("hp", c_int(1, 10000000)),
        F("emitter", c_bool, default=False), F("ship", c_int(1, 8)), F("on_destroy", c_steps(0, 16), default=[]),
    ])


def emitter_entry(fl, v, f):
    return table(fl, v, f, [F("id", c_id, True), F("ship", c_int(1, 8), True), F("at", c_point(), True)])


def emitter_ref(fl, v, f):
    c_id(fl, v, f)

    def resolve():
        parts = fl.ids.get("part", {})
        if v in parts:
            if not parts[v]["emitter"]:
                fl.err("not_emitter", f=f, v=v)
            return
        if v not in fl.ids.get("emitter", {}):
            fl.err("unknown_ref", f=f, v=v, k="emitter")
    fl.later(resolve)
    return v


def skill_entry(fl, v, f):
    return table(fl, v, f, [
        F("id", c_id, True), F("range", c_pair(0, 16384), default=[0, 16384]),
        F("cooldown_ms", c_int(0, 600000), default=0), F("weight", c_int(1, 100), default=1),
        F("when", c_condition("npc")), F("emitters", c_unique_ids(emitter_ref, 1, 8)),
        F("repeat", c_int(1, 20), default=1), F("repeat_gap_ms", c_int(0, 60000), default=0),
        F("unfair_ok", c_bool, default=False), F("steps", c_steps(1, 32), True),
    ])


def skill_ref(fl, v, f):
    c_id(fl, v, f)
    ref(fl, v, f, "skill", lambda: fl.ids.get("skill", {}))
    return v


def phase_entry(fl, v, f):
    return table(fl, v, f, [
        F("id", c_id, True), F("banner", c_text(0, 64), default=""),
        F("until_hp", c_num(0, 1)), F("until_parts", c_unique_ids(part_ref, 1, 8)),
        F("until_ms", c_int(1, 3600000)),
        F("state", lambda fl, x, p: state_ref(fl, x, p)), F("move", c_move),
        F("skills", c_unique_ids(skill_ref, 0, 16), default=[]),
        F("order", c_enum(["weight", "cycle", "random"]), default="weight"),
        F("gap_ms", c_int(0, 60000), default=0), F("background", c_unique_ids(skill_ref, 0, 4), default=[]),
        F("damage_mult", c_num(0, 10), default=1),
        F("on_enter", c_steps(0, 16), default=[]), F("on_exit", c_steps(0, 16), default=[]),
    ])


def phases_check(fl, v, f):
    out = array_of(phase_entry, 0, 8, "phase")(fl, v, f)
    for i, ph in enumerate(out[:-1]):
        if ph["until_hp"] is None and ph["until_parts"] is None and ph["until_ms"] is None:
            fl.err("phase_no_end", f=f"{f}[{i}]")
    last = None
    for i, ph in enumerate(out):
        if ph["until_hp"] is not None:
            if last is not None and not ph["until_hp"] < out[last]["until_hp"]:
                fl.err("not_below", f=f"{f}[{i}].until_hp", g=f"{f}[{last}].until_hp")
            last = i
    return out


def enrage_rule(fl, v, out, f):
    if out["soft_at"] is not None and out["hard_at"] is not None and not out["soft_at"] < out["hard_at"]:
        fl.err("not_below", f=join(f, "soft_at"), g=join(f, "hard_at"))


ENRAGE = [F("soft_at", c_int(1, 86400)), F("soft_rate", c_num(1, 10), default=1.5), F("hard_at", c_int(1, 86400)),
          F("hard_skill", skill_ref)]


def c_trigger(fl, v, f):
    if v == "command":
        return v
    return c_area(fl, v, f)


ENCOUNTER = [
    F("trigger", c_trigger, True), F("lock", c_list(c_area, 0, 8), default=[]), F("exit_spawn", c_point()),
    F("reset_after", c_int(1, 600), default=10), F("respawn", c_int(0, 86400), default=600), F("home", c_point()),
    F("late_join", c_enum(["locked", "open", "setting"]), default="setting"),
    F("announce", c_table([F(k, c_text(0, 200), default="") for k in ("engage", "reset", "defeat")])),
]

MUSIC = [F("engage", c_id), F("phase", c_list(c_id, 0, 8), default=[]), F("enrage", c_id), F("victory", c_id)]

OPTION_DOS = ["end", "shop", "set_flag", "clear_flag", "give_item", "take_item", "give_xp", "give_credits",
              "signal", "start_quest", "standing", "script"]
ARG_DOS = {"set_flag", "clear_flag", "give_item", "take_item", "signal", "start_quest", "standing", "script"}
AMOUNT_RANGE = {"give_xp": (1, 1000000), "give_credits": (1, 1000000), "standing": (-1000, 1000)}


def node_ref(fl, v, f):
    c_id(fl, v, f)
    ref(fl, v, f, "node", lambda: fl.ids.get("node", {}))
    return v


def option_entry(fl, v, f):
    out = table(fl, v, f, [
        F("text", c_text(1, 64, tokens=True), True), F("go", node_ref), F("do", c_enum(OPTION_DOS)),
        F("arg", c_text(1, 64)), F("amount", lambda fl, x, p: x), F("count", c_int(1, 100), default=1),
        F("if", c_condition("player")), F("else_text", c_text(0, 32), default=""),
    ])
    needs_one(fl, v, f, ["go", "do"])
    do = out["do"]
    if do in ARG_DOS and out["arg"] is None:
        fl.err("missing_field", f=join(f, "arg"))
    if do in AMOUNT_RANGE:
        p = join(f, "amount")
        if "amount" not in v:
            fl.err("missing_field", f=p)
        out["amount"] = c_int(*AMOUNT_RANGE[do], ref=False)(fl, v["amount"], p)
    if do in ("set_flag", "clear_flag", "signal", "standing", "start_quest"):
        c_id(fl, out["arg"], join(f, "arg"))
    if do in ("give_item", "take_item"):
        c_id(fl, out["arg"], join(f, "arg"))
        item_ref(fl, out["arg"], join(f, "arg"))
    if do == "script":
        c_fn(fl, out["arg"], join(f, "arg"))
        needs_hooks(fl, join(f, "arg"))
    return out


def node_entry(fl, v, f):
    return table(fl, v, f, [
        F("id", c_id, True), F("text", c_text(1, 400, tokens=True), True),
        F("options", array_of(option_entry, 0, 6), default=[]),
    ])


def dialogue_rule(fl, v, out, f):
    if out["node"] and out["start"] is None:
        fl.err("missing_field", f=join(f, "start"))


DIALOGUE = [
    F("talk_range", c_int(0, 4096), default=180), F("greeting", c_text(0, 400, tokens=True), default=""),
    F("start", node_ref),
    F("barks", array_of(c_table([
        F("when", c_event, True), F("lines", c_list(c_text(1, 200, tokens=True), 1, 8), True),
        F("every_s", c_int(20, 3600), default=20),
    ]), 0, 16), default=[]),
    F("node", array_of(node_entry, 0, 64, "node"), default=[]),
]


def item_id(fl, v, f):
    c_id(fl, v, f)
    item_ref(fl, v, f)
    return v


def drop_entry(fl, v, f, refs=False):
    ci = (lambda lo, hi: c_int(lo, hi)) if refs else (lambda lo, hi: c_int(lo, hi, ref=False))
    cn = (lambda lo, hi: c_num(lo, hi)) if refs else (lambda lo, hi: c_num(lo, hi, ref=False))
    out = table(fl, v, f, [
        F("points", ci(1, 1000000)), F("credits", ci(1, 1000000)), F("item", item_id),
        F("count", ci(1, 100), default=1), F("split", c_enum(["each", "share"]), default="each"),
        F("chance", cn(0, 1), default=1), F("min_share", cn(0, 1), default=0),
    ])
    needs_one(fl, v, f, ["points", "credits", "item"])
    kinds = [k for k in ("points", "credits", "item") if k in v]
    if len(kinds) > 1:
        fl.err("conflict", f=join(f, kinds[0]), g=join(f, kinds[1]))
    return out


def rewards_rule(fl, v, out, f):
    conflict(fl, v, f, "loot", "drops")


REWARDS = [
    F("xp", c_int(0, 100000)), F("loot", c_ref("loot table", lambda: None)),
    F("drops", array_of(lambda fl, v, f: drop_entry(fl, v, f, refs=True), 1, 16)),
]


def npc_top(fl: File, stem):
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

    def name_check(fl, v, f):
        if not isinstance(v, str):
            fl.err("wrong_type", f=f, t="text")
        if not (1 <= len(v) <= 20 and all(0x20 <= ord(c) <= 0x7E for c in v) and v == v.strip()):
            fl.err("bad_name", v=v, f=f)
        return v

    def hooks_check(fl, v, f):
        c_packpath("scripts/", ".lua")(fl, v, f)
        fl.hooks = v

        def resolve():
            if "server/" + v not in fl.pack.files:
                fl.err("missing_file", f=f, v=v)
        fl.later(resolve)
        return v

    rewards_fields = list(REWARDS)
    rewards_fields[1] = F("loot", c_ref("loot table", fl.pack.loot))

    return [
        F("format", format_check, True),
        F("id", id_check, True),
        F("name", name_check, True),
        F("title", c_text(0, 32), default=""),
        F("level", c_int(1, 99), default=1),
        F("attitude", c_enum(["hostile", "neutral", "friendly"]), default="hostile"),
        F("flight", c_enum(["ship", "drone"]), default="ship"),
        F("faction", lambda fl, v, f: v if v == "" else c_id(fl, v, f), default=""),
        F("prominence", c_int(0, 4, ref=False), default=0),
        F("marker", c_enum(["none", "offer", "turn_in", "shop"]), default="none"),
        F("elite", c_bool, default=False),
        F("classic_hp_bounty", c_bool, default=False),
        F("look", c_table(look_fields())),
        F("hooks", hooks_check),
        F("stats", c_table(STATS), True),
        F("scale", c_table(SCALE, scale_rule)),
        F("behaviour", c_table(BEHAVIOUR), True),
        F("part", array_of(part_entry, 0, 16, "part"), default=[]),
        F("emitter", emitters_check, default=[]),
        F("skill", array_of(skill_entry, 0, 32, "skill"), default=[]),
        F("phase", phases_check, default=[]),
        F("enrage", c_table(ENRAGE, enrage_rule)),
        F("encounter", c_table(ENCOUNTER)),
        F("music", c_table(MUSIC)),
        F("dialogue", c_table(DIALOGUE, dialogue_rule)),
        F("rewards", c_table(rewards_fields, rewards_rule)),
    ]


def emitters_check(fl, v, f):
    if not isinstance(v, list):
        fl.err("wrong_type", f=f, t="a list")
    out = [emitter_entry(fl, x, f"{f}[{i}]") for i, x in enumerate(v)]
    parts = fl.ids.get("part", {})
    space = fl.ids.setdefault("emitter", {})
    for i, e in enumerate(out):
        if e["id"] in parts or e["id"] in space:
            fl.err("duplicate_id", f=f"{f}[{i}].id", v=e["id"])
        space[e["id"]] = e
    if len(out) + sum(1 for p in parts.values() if p["emitter"]) > 7:
        fl.err("too_many", f="emitters", n=7)
    return out


# ---------------------------------------------------------------- budgets and fairness

def volley_size(step):
    p = step["pattern"]
    p = "script" if p.startswith("script:") else p
    return {
        "aimed": 1, "spread": step.get("count"), "ring": step.get("count"), "spiral": step.get("arms"),
        "sweep": 1, "rain": (step.get("columns") or 0) - (step.get("gaps") or 0), "mines": step.get("count"),
        "bomb": 1, "thor": 1, "repel": 0, "script": 0,
    }[p]


def skill_peak(skill):
    """Most projectiles the skill fires in any 1000 ms window."""
    steps = skill["steps"]

    def end(s):
        if s["do"] == "emit":
            return s["at_ms"] + (s["shots"] - 1) * s["every_ms"]
        if s["do"] == "telegraph":
            return s["at_ms"] + s["ms"]
        return s["at_ms"]

    length = max(end(s) for s in steps)
    shots = []
    for k in range(skill["repeat"]):
        base = k * (length + skill["repeat_gap_ms"])
        for s in steps:
            if s["do"] != "emit":
                continue
            n = volley_size(s)
            for i in range(s["shots"]):
                shots.append((base + s["at_ms"] + i * s["every_ms"], n))
    best = 0
    for t, _ in shots:
        best = max(best, sum(n for u, n in shots if t <= u < t + 1000))
    return best


def skill_unfair(skill):
    if skill["unfair_ok"]:
        return False
    aimed = [s["at_ms"] for s in skill["steps"] if s["do"] == "emit" and s.get("target") not in (None, "self")]
    if not aimed:
        return False
    first = min(aimed)
    if first >= 300:
        return False
    return not any(s["do"] == "telegraph" and s["at_ms"] <= first for s in skill["steps"])


# ---------------------------------------------------------------- files

def walk(fl: File, data: dict, fields):
    check_unknown(fl, data, [x.key for x in fields], "")
    out = {}
    for fd in fields:
        if fd.key not in data:
            if fd.required:
                fl.err("missing_field", f=fd.key)
            out[fd.key] = fd.default
            continue
        out[fd.key] = fd.check(fl, data[fd.key], fd.key)
    return out


def run_file(fl: File, text: str, body):
    """Parse, walk, resolve references, then the file's own warnings. Returns (problems, value or None)."""
    try:
        data = tomllib.loads(text)
    except tomllib.TOMLDecodeError:
        return [fl.problem("toml_syntax", p=fl.path)], None
    try:
        out = body(fl, data)
        for fn in fl.deferred:
            fn()
        return fl.warnings, out
    except Stop as stop:
        return [stop.args[0]], None


def check_npc_file(pack: Pack, path: str):
    stem = path[len("server/npcs/"):-len(".npc.toml")]
    fl = File(pack, path)

    def body(fl, data):
        # format first: a later format may change everything else
        if "format" in data:
            npc_top(fl, stem)[0].check(fl, data["format"], "format")
        out = walk(fl, data, npc_top(fl, stem))
        return out

    probs, out = run_file(fl, pack.files[path], body)
    if out is None:
        return probs, None
    # the file's own warnings, after its references
    if pack.reserved and out["stats"]["ship"] not in pack.reserved:
        probs.append(fl.problem("ship_not_reserved", v=out["stats"]["ship"], f="stats.ship"))
    for i, sk in enumerate(out["skill"]):
        if skill_unfair(sk):
            probs.append(fl.problem("unfair_skill", f=f"skill[{i}]"))
        peak = skill_peak(sk)
        if peak > pack.budget:
            probs.append(fl.problem("emit_budget", f=f"skill[{i}]", n=peak, m=pack.budget))
    if out["attitude"] == "hostile" and out["dialogue"] and out["dialogue"]["node"]:
        probs.append(fl.problem("hostile_talk", f="dialogue"))
    pack.npc_data[out["id"]] = out
    summary = {"id": out["id"], "file": path, "prominence": out["prominence"],
               "params": sorted(fl.params), "settings": sorted(fl.setting_refs)}
    return probs, summary


PLACE_KINDS = ["circle", "rect", "polygon", "point", "path", "gates"]


def check_places(pack: Pack, path: str):
    fl = File(pack, path)
    names = {}

    def body(fl, data):
        check_unknown(fl, data, PLACE_KINDS, "")
        total = 0
        for kind in PLACE_KINDS:
            if kind not in data:
                continue
            group = data[kind]
            if not isinstance(group, dict):
                fl.err("wrong_type", f=kind, t="a table")
            for name in sorted(group):
                f = join(kind, name)
                if not ID_RE.match(name):
                    fl.err("bad_id", f=f, v=name)
                v = group[name]
                if kind == "circle":
                    table(fl, v, f, [F("x", c_int(*COORD, ref=False), True), F("y", c_int(*COORD, ref=False), True),
                                     F("r", c_int(1, 8192, ref=False), True)])
                elif kind == "rect":
                    table(fl, v, f, [F("x", c_int(*COORD, ref=False), True), F("y", c_int(*COORD, ref=False), True),
                                     F("w", c_int(1, 16384, ref=False), True),
                                     F("h", c_int(1, 16384, ref=False), True)])
                elif kind == "point":
                    raw_point(fl, v, f, *COORD, "a point [x, y]")
                elif kind in ("polygon", "path"):
                    lo, hi = (3, 32) if kind == "polygon" else (2, 64)
                    c_list(lambda fl, p, pf: raw_point(fl, p, pf, *COORD, "a point [x, y]"), lo, hi)(fl, v, f)
                else:
                    def gate(fl, g, gf):
                        if not isinstance(g, str):
                            fl.err("wrong_type", f=gf, t="text")
                        if not ID_RE.match(g):
                            fl.err("bad_id", f=gf, v=g)
                        resolve_place(fl, g, gf, AREA_KINDS, "an area")
                        return g
                    c_list(gate, 2, 32)(fl, v, f)
                if name in names:
                    fl.err("duplicate_id", f=f, v=name)
                names[name] = kind
                pack.place_geo[name] = (kind, v)
                total += 1
                if total > 256:
                    fl.err("too_many", f="places", n=256)
        # gates resolve against this file's own places
        pack.places = dict(names)
        return names

    probs, out = run_file(fl, pack.files[path], body)
    if out is None:
        pack.places = None
        pack.place_geo = {}
    return probs


def check_rewards(pack: Pack, path: str):
    fl = File(pack, path)

    def body(fl, data):
        return walk(fl, data, [
            F("titles", array_of(c_table([F("id", c_id, True), F("text", c_text(1, 32), True)]), 0, 64, "title"),
              default=[]),
            F("looks", array_of(c_table([
                F("id", c_id, True), F("name", c_text(1, 32), True), F("sheet", c_packpath("", ".png"), True),
                F("ships", c_unique_ids(c_int(1, 8, ref=False), 1, 8), True),
            ]), 0, 64, "look"), default=[]),
            F("items", array_of(c_table([
                F("id", c_id, True), F("name", c_text(1, 32), True), F("text", c_text(0, 200), default=""),
                F("stack", c_int(1, 1000, ref=False), default=1), F("cosmetic", c_bool, default=True),
            ]), 0, 128, "item"), default=[]),
            F("uses_banners", c_unique_ids(pack_id, 0, 16), default=[]),
        ])

    probs, out = run_file(fl, pack.files[path], body)
    if out is None:
        return probs
    pack.items = {it["id"] for it in out["items"]}
    pack.titles = {x["id"] for x in out["titles"]}
    pack.looks = {x["id"] for x in out["looks"]}
    pack.uses_banners = list(out["uses_banners"])
    for i, it in enumerate(out["items"]):
        if not it["cosmetic"]:
            probs.append(fl.problem("stat_item", f=f"items[{i}]"))
    return probs


def pack_id(fl, v, f):
    if not isinstance(v, str):
        fl.err("wrong_type", f=f, t="text")
    if not PACK_ID_RE.match(v):
        fl.err("bad_pack_id", f=f, v=v)
    return v


def check_loot(pack: Pack, path: str):
    fl = File(pack, path)

    def body(fl, data):
        return walk(fl, data, [
            F("drops", array_of(drop_entry, 1, 16), True),
            F("variants", c_table([F("generous", c_table([
                F(k, c_num(0, 10, ref=False), default=1) for k in ("chance_scale", "points_scale", "credits_scale")
            ]))])),
        ])

    probs, out = run_file(fl, pack.files[path], body)
    if out is not None:
        pack.loot_data[path[len("server/loot/"):-len(".toml")]] = out
    return probs


def check_spawners(pack: Pack, path: str):
    fl = File(pack, path)
    spawns = []

    def spawner(fl, v, f):
        out = table(fl, v, f, [
            F("npc", c_ref("NPC", pack.npcs), True), F("region", c_area, True),
            F("group_size", c_int(1, 16), default=1), F("max_alive", c_int(1, 64)),
            F("respawn_s", c_int(0, 86400), default=30), F("params", c_params, default={}),
        ])
        spawns.append((f, out))

        def resolve():
            for p in pack.npc_params.get(out["npc"], []):
                if p not in out["params"]:
                    fl.err("missing_param", f=f, v=out["npc"], s="$" + p)
        fl.later(resolve)
        return out

    def body(fl, data):
        return walk(fl, data, [F("spawner", array_of(spawner, 0, 32), default=[])])

    probs, out = run_file(fl, pack.files[path], body)
    if out is not None:
        pack.spawner_data = out["spawner"]
    return probs


def check_npc_pack(inp: dict) -> dict:
    return check_pack(inp)[0]


def input_problem(code, where, **kw):
    """A problem with the check's input rather than a file: file null."""
    return {"code": code, "severity": "error", "file": None, "where": where,
            "message": MESSAGES[code].format(f=where, **kw)}


def check_settings(settings):
    """Since 0.9.0: the problems with the input's settings, and the entries
    that are well formed (an object with text key and type, and min and max
    numbers when given), in order. Every entry's form comes before any
    setting_clash, and within an entry key, type, min, max, each reported."""
    if not isinstance(settings, list):
        return [input_problem("wrong_type", "settings", t="a list")], []
    problems, good = [], []
    for i, s in enumerate(settings):
        w = f"settings[{i}]"
        if not isinstance(s, dict):
            problems.append(input_problem("wrong_type", w, t="an object"))
            continue
        ok = True
        for m in ("key", "type"):
            if m not in s:
                problems.append(input_problem("missing_field", f"{w}.{m}"))
                ok = False
            elif not isinstance(s[m], str):
                problems.append(input_problem("wrong_type", f"{w}.{m}", t="text"))
                ok = False
        for m in ("min", "max"):
            if m in s and not is_num(s[m]):
                problems.append(input_problem("wrong_type", f"{w}.{m}", t="a number"))
                ok = False
        if ok:
            good.append(s)
    return problems, good


def check_pack_inputs(inp):
    """Since 0.9.0: the problems with the check's other inputs, and the
    values the check goes on with (a bad one is left out, as if absent)."""
    problems, use = [], {}
    files = inp.get("files", {})
    if not isinstance(files, dict):
        problems.append(input_problem("wrong_type", "files", t="an object"))
        files = {}
    good = {}
    for path, text in sorted(files.items()):  # byte order of path
        if isinstance(text, str):
            good[path] = text
        else:
            problems.append({"code": "wrong_type", "severity": "error", "file": path, "where": None,
                             "message": MESSAGES["wrong_type"].format(f=path, t="text")})
    use["files"] = good
    ships = inp.get("reserved_ships", [])
    if not isinstance(ships, list):
        problems.append(input_problem("wrong_type", "reserved_ships", t="a list"))
        ships = []
    for i, v in enumerate(ships):
        if not is_int(v):
            problems.append(input_problem("wrong_type", f"reserved_ships[{i}]", t="a whole number"))
    use["reserved_ships"] = [v for v in ships if is_int(v)]
    budget = inp.get("npc_emit_budget", 60)
    if not is_int(budget):
        problems.append(input_problem("wrong_type", "npc_emit_budget", t="a whole number"))
        budget = 60
    use["npc_emit_budget"] = budget
    bp = inp.get("banner_packs")
    if bp is not None and not isinstance(bp, dict):
        problems.append(input_problem("wrong_type", "banner_packs", t="an object"))
        bp = None
    if bp is not None:
        clean = {}
        for pid, keys in sorted(bp.items()):  # byte order of pack id
            if not isinstance(keys, list):
                problems.append(input_problem("wrong_type", f"banner_packs.{pid}", t="a list"))
                continue
            for i, k in enumerate(keys):
                if not isinstance(k, str):
                    problems.append(input_problem("wrong_type", f"banner_packs.{pid}[{i}]", t="text"))
            clean[pid] = [k for k in keys if isinstance(k, str)]
        bp = clean
    use["banner_packs"] = bp
    return problems, use


def check_pack(inp: dict, foreign=frozenset()):
    """The check's result, and the Pack with the valid files' contents. `foreign` (run_quest, since 0.39.0): the
    quest files of another pack than pack_id, whose bare banner keys have only their form checked."""
    problems, settings = check_settings(inp.get("settings", []))
    more, use = check_pack_inputs(inp)
    pack = Pack(inp | use | {"settings": settings})
    pack.foreign = frozenset(foreign)
    standard = {s["key"].lower() for s in STANDARD_SETTINGS}
    for s in settings:
        k = s["key"].lower()
        if k in standard or k.startswith("prominence.") or k.startswith("enabled."):
            problems.append({"code": "setting_clash", "severity": "error", "file": None, "where": "settings",
                             "message": MESSAGES["setting_clash"].format(v=s["key"])})
    if pack.regions is not None and not isinstance(pack.regions, (list, dict)):
        # since 0.9.0: reported, and the check goes on as if it had no map
        problems.append(input_problem("wrong_type", "regions", t="a list of names or an object"))
        pack.regions = None
    problems += more
    files = pack.files
    if "server/places.toml" in files:
        problems += check_places(pack, "server/places.toml")
    if "server/rewards.toml" in files:
        problems += check_rewards(pack, "server/rewards.toml")
    for stem in pack.loot:
        problems += check_loot(pack, f"server/loot/{stem}.toml")
    npcs = []
    for stem in pack.npcs:
        probs, summary = check_npc_file(pack, f"server/npcs/{stem}.npc.toml")
        problems += probs
        if summary:
            npcs.append(summary)
            pack.npc_params[summary["id"]] = summary["params"]
    if "server/spawners.toml" in files:
        problems += check_spawners(pack, "server/spawners.toml")
    from quest_check import check_quest_file
    quests = []
    for stem in pack.quests:
        probs, summary = check_quest_file(pack, f"server/quests/{stem}.quest.toml")
        problems += probs
        if summary:
            quests.append(summary)
    settings = [dict(s) for s in STANDARD_SETTINGS]
    for n in npcs:
        settings.append({"key": f"Prominence.{n['id']}", "type": "int", "default": n["prominence"],
                         "min": 0, "max": 4})
    for n in npcs:
        settings.append({"key": f"Enabled.{n['id']}", "type": "bool", "default": True})
    return {
        "valid": not any(p["severity"] == "error" for p in problems),
        "problems": problems,
        "npcs": npcs,
        "quests": quests,
        "settings": settings,
    }, pack
