"""Reference model for run_quest (npc 0.3.0).

It runs the quest and world event files of a checked pack against a scripted world: players moving along
keyframe tracks, and a list of things that happen (NPC events, ball and flag events, dialogue, deaths,
signals). It reports stage changes, goals, actions, grants and the end of every attempt. Ticks are 10 ms,
as in run_npc, and all arithmetic is whole numbers.
"""

from npc_check import COND_MAX_DEPTH, CondError
from npc_check import PACK_ID_RE, OPS, TOK_RE, check_pack
import npc_run
from npc_run import PPM, QUEST_SCRIPT_NEEDS, Places, Player, Rng, check_run_input, num, ppm
from quest_check import SIZE_RE

DAY = 8640000  # ticks
STAGE_ENTRIES_PER_TICK = 8  # per attempt; a further stage change waits for the next tick
DEFAULT_PACK_ID = "example.pack"
PLAYER_DOS = {"set_flag", "clear_flag", "unlock", "give_xp", "give_credits", "give_item", "take_item", "standing",
              "title", "look", "grant_banner", "record", "loot"}


# since 0.20.0: the entries naming an NPC id that may give instance
ID_ENTRIES = ("npc_move", "npc_hp", "kill", "npc_death")


def id_health(r):
    """Since 0.20.0: an id read by its instances has the lowest health among the living ones, or 1 with none."""
    alive = [o["hp"] for o in r["insts"].values() if not o["dead"]]
    return min(alive) if alive else PPM


class QPlayer(Player):
    def __init__(self, d):
        super().__init__(d)
        self.looks = set(d.get("looks", []))
        self.banners = set(d.get("banners", []))
        self.wearing = d.get("wearing", "still")
        self.xp = d.get("xp", 0)
        self.credits = d.get("credits", 0)
        self.records = {}
        self.last_end = {}  # quest -> tick its last attempt ended
        self.done_day = {}  # quest -> day of its last completion
        self.xp_day = {}  # (quest, action index) -> day given


class Inst:
    pass


class World:
    def __init__(self, inp):
        check_run_input(inp, quest=True)
        self.pack_id = inp.get("pack_id", DEFAULT_PACK_ID)
        if not isinstance(self.pack_id, str) or not PACK_ID_RE.match(self.pack_id):
            raise ValueError("pack_id must be a pack id")
        # since 0.36.0: the pack each path belongs to, when the pack is several packs merged; a path not in it is
        # pack_id's
        self.file_packs = inp.get("file_packs", {})
        if not isinstance(self.file_packs, dict) or not all(
                isinstance(v, str) and PACK_ID_RE.match(v) for v in self.file_packs.values()):
            raise ValueError("file_packs must be an object of pack ids")
        # since 0.39.0: another pack's quest files' bare banner keys are not resolved by the check
        result, pack = check_pack(inp, {k for k, v in self.file_packs.items() if v != self.pack_id})
        if not result["valid"]:
            raise ValueError("invalid pack")
        self.pack = pack
        self.places = Places(pack, inp.get("regions"))
        seed = inp.get("seed", 0)
        if not isinstance(seed, int) or isinstance(seed, bool) or not 0 <= seed < 1 << 64:
            raise ValueError("seed must be an integer from 0 to 2^64 - 1")
        self.rng = Rng(seed)
        self.clock = inp.get("clock", 0)
        self.spec_freq = inp.get("spec_freq", 8025)  # since 0.17.0
        self.values = {k.lower(): v for k, v in (inp.get("values") or {}).items()}
        self.scripts = dict(inp.get("scripts", {}))
        self.players = {p["pid"]: QPlayer(p) for p in inp.get("players", [])}
        self.world = {f: None for f in inp.get("world", [])}  # flag -> expiry tick or None
        self.until_next = {}  # event id -> flags it clears when it next starts
        self.script = sorted(enumerate(inp.get("script", [])), key=lambda e: (e[1]["tick"], e[0]))
        self.quests = [pack.quest_data[q] for q in pack.quests if q in pack.quest_data]
        self.events = []
        self.t = 0
        self.insts = []
        # spawned by quests: {id, ref, inst, hp, x, y, gone, dead, forgotten}; since 0.11.0 one despawned or dead
        # ("gone") is forgotten at the end of a tick in which its attempt is not running
        self.npcs = []
        self.balls = []  # {ref, inst, carrier}
        # since 0.19.0: the arena's own balls a script entry named by arena_ball: {id: {carrier}}
        self.arena_balls = {}
        # since 0.25.0: the arena's own flags a script entry named by arena_flag: {id: {carrier}}
        self.arena_flags = {}
        # since 0.12.0: NPCs the host reports by id (not quest spawns), kept for the pack's NPC ids, the only
        # plain ids a trigger may name: {id: {"hp": millionths, "pos": (x, y) once an npc_move reported one}}
        self.known_ids = set(pack.npcs)
        self.reported = {}
        self.signals_next = []
        self.world_next = []  # world flag changes, seen by triggers on the next tick
        self.inside_prev = {}
        self.schedule = {}
        for q in self.quests:
            if q["start"].get("on") == "schedule":
                self.schedule[q["id"]] = self.next_schedule(q, 0)

    # ---- helpers

    def emit(self, ev, **kw):
        e = {"tick": self.t, "ev": ev}
        e.update(kw)
        self.events.append(e)

    def day(self):
        return (self.clock * 100 + self.t) // DAY

    def next_schedule(self, q, base):
        s = q["start"]
        return base + (s["every_s"] + self.rng.below(f"schedule:{q['id']}", s["jitter_s"] + 1)) * 100

    def present(self):
        return [p for pid, p in sorted(self.players.items()) if p.present]

    def area_name(self, inst, v):
        if isinstance(v, str) and v.startswith("@"):
            return inst.regions.get(v) if inst else None
        return v

    def inside(self, name, p):
        if name is None or name not in self.places.geo:
            return False
        x, y = p.pos(self.t)
        return self.places.inside(name, x, y)

    def point(self, inst, v):
        if isinstance(v, list):
            return v[0], v[1]
        name = self.area_name(inst, v)
        if name is None or name not in self.places.geo:
            return None
        return self.places.point(name)

    def npc_index(self, inst, v):
        """The quest NPC an @ref names in this attempt, or None."""
        if isinstance(v, str) and v.startswith("@"):
            return inst.npcs.get(v) if inst else None
        return None

    def npc_matches(self, inst, want, ev_npc):
        """A trigger's npc filter against an event's npc (an index of a quest NPC, or an NPC id)."""
        if want is None:
            return True
        if isinstance(want, str) and want.startswith("@"):
            return isinstance(ev_npc, int) and ev_npc == self.npc_index(inst, want)
        if isinstance(ev_npc, int):
            return 0 <= ev_npc < len(self.npcs) and self.npcs[ev_npc]["id"] == want
        return ev_npc == want

    # ---- conditions

    def cond(self, text, inst, p):
        """Every atom is evaluated, left to right: chance draws do not depend on short-circuiting."""
        if text is None:
            return True
        toks = TOK_RE.findall(text)
        pos = 0

        def peek():
            return toks[pos] if pos < len(toks) else None

        def take():
            nonlocal pos
            pos += 1
            return toks[pos - 1]

        def cmp(a, op, b):
            return {"<": a < b, "<=": a <= b, ">": a > b, ">=": a >= b, "=": a == b, "!=": a != b}[op]

        def atom():
            t = take()
            name, _, arg = t.partition(":")
            if peek() in OPS:
                op = take()
                rhs = take()
                if name == "quest":
                    return cmp(self.quest_state(p, arg), op, rhs)
                return cmp(self.number(name, arg, inst, p), op, num(rhs))
            return self.boolean(name, arg, inst, p)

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
                w = factor(depth)
                v = v and w
            return v

        def expr(depth):
            v = term(depth)
            while peek() == "or":
                take()
                w = term(depth)
                v = v or w
            return v

        return expr(0)

    def number(self, name, arg, inst, p):
        """A numeric atom in millionths."""
        if name == "level":
            return (p.level if p else 0) * PPM
        if name == "ship":
            return (p.ship if p else 0) * PPM
        if name == "items":
            return (p.items.get(arg, 0) if p else 0) * PPM
        if name == "standing":
            return (p.standing.get(self.faction(arg, inst), 0) if p else 0) * PPM
        if name == "hits_taken":
            return (inst.hits.get(p.pid, 0) if inst and p else 0) * PPM
        if name == "deaths":
            return (inst.deaths.get(p.pid, 0) if inst and p else 0) * PPM
        if name == "elapsed":
            return (self.t - inst.stage_tick) * 10000 if inst else 0
        if name == "carried":
            return (inst.carried.get(p.pid, 0) if inst and p else 0) * 10000
        if name == "party":
            return (len(inst.members) if inst else 0) * PPM
        if name == "hour":
            return ((self.clock + self.t // 100) // 3600 % 24) * PPM
        if name == "team_count":
            if arg == "arena":
                return len([q for q in self.present() if q.alive]) * PPM
            area = self.area_name(inst, arg)
            return len([q for q in self.present() if q.alive and self.inside(area, q)]) * PPM
        if name == "npc_hp":
            i = self.npc_index(inst, arg)
            return self.npcs[i]["hp"] if i is not None else 0
        raise KeyError(name)

    def boolean(self, name, arg, inst, p):
        if name == "alive":
            return bool(p and p.alive)
        if name == "flag":
            return bool(p and self.flag_key(inst, arg) in p.flags)
        if name == "title":
            return bool(p and self.item_key(inst, arg) in p.titles)
        if name == "world":
            return arg in self.world
        if name == "in":
            return bool(p and self.inside(self.area_name(inst, arg), p))
        if name == "chance":
            qid = inst.quest["id"] if inst else "none"
            return self.rng.below(f"chance:{qid}", 100) < int(arg)
        if name == "script":
            return bool(self.scripts.get(arg, False))
        raise KeyError(name)

    def quest_state(self, p, qid):
        if not p:
            return "none"
        return p.quests.get(qid, "none")

    # ---- the run

    def run(self, ticks):
        for t in range(ticks + 1):
            self.t = t
            self.tick()
        return {"events": self.events, "players": [self.player_out(p) for _, p in sorted(self.players.items())],
                "world": sorted(self.world)}

    def player_out(self, p):
        return {"pid": p.pid, "level": p.level, "xp": p.xp, "credits": p.credits, "flags": sorted(p.flags),
                "items": dict(sorted((k, v) for k, v in p.items.items() if v)),
                "standing": dict(sorted(p.standing.items())), "titles": sorted(p.titles),
                "looks": sorted(p.looks), "banners": sorted(p.banners), "wearing": p.wearing,
                "records": dict(sorted(p.records.items())), "quests": dict(sorted(p.quests.items()))}

    def tick(self):
        t = self.t
        evs = [{"on": "signal", "name": n} for n in self.signals_next] + self.world_next
        self.signals_next = []
        self.world_next = []
        # 1. the script
        for _, s in [e for e in self.script if e[1]["tick"] == t]:
            evs += self.script_entry(s)
        # 2. world flags that expire
        for f, until in sorted(self.world.items()):
            if until is not None and t >= until:
                self.clear_world(f)
        # 3. entering and leaving areas
        evs += self.area_events()
        # 4. starts
        self.starts(evs)
        # 5. running attempts, in start order
        for inst in list(self.insts):
            if not inst.done:
                self.step(inst, evs)
        self.insts = [i for i in self.insts if not i.done]
        # 6. since 0.11.0: a quest NPC despawned or dead, whose attempt is not running, is forgotten
        running = {i.i for i in self.insts}
        for n in self.npcs:
            if n["gone"] and n["inst"] not in running:
                n["forgotten"] = True

    def area_events(self):
        names = set()
        for q in self.quests:
            for trig in all_triggers(q):
                if trig["on"] in ("enter", "leave"):
                    names.add(trig["region"])
                if trig["on"] == "gate":
                    names.update(trig["gates"])
        for inst in self.insts:
            names.update(v for v in inst.regions.values())
        out = []
        for p in self.present():
            for name in sorted(n for n in names if isinstance(n, str) and not n.startswith("@")):
                now = p.alive and self.inside(name, p)
                key = (p.pid, name)
                was = self.inside_prev.get(key, False)
                if now != was:
                    out.append({"on": "enter" if now else "leave", "pid": p.pid, "region": name})
                self.inside_prev[key] = now
        return out

    def script_entry(self, s):
        do = s["ev"]
        p = self.players.get(s.get("pid"))
        # since 0.10.0: an entry whose ev lists npc, naming an index the run has not made yet, does nothing;
        # since 0.11.0 nor does one naming an index it has forgotten
        if "npc" in QUEST_SCRIPT_NEEDS.get(do, ()) and isinstance(s["npc"], int):
            if s["npc"] >= len(self.npcs) or self.npcs[s["npc"]]["forgotten"]:
                return []
            if do in ("npc_death", "kill"):
                # since 0.11.0: a second death of an NPC already dead, not yet forgotten, does nothing
                if self.npcs[s["npc"]]["dead"]:
                    return []
                self.npcs[s["npc"]]["gone"] = self.npcs[s["npc"]]["dead"] = True
        if do == "npc_gone":
            # since 0.24.0: an NPC removed without dying. It counts no death and fires no trigger; naming a quest
            # spawn's index, or an id the run does not keep, it does nothing
            i = s["npc"]
            if isinstance(i, str) and i in self.known_ids:
                r = self.reported.setdefault(i, {"hp": PPM, "pos": None, "dead": False})
                if s.get("instance") is not None:
                    # the instance leaves the living as after a death: its health is not read, it is no centre,
                    # and a death with it does nothing until an npc_move or an npc_hp above 0 brings it back
                    one = r.setdefault("insts", {}).setdefault(s["instance"], {"hp": PPM, "pos": None, "dead": False})
                    one.update(pos=None, dead=True)
                elif "insts" not in r:
                    # a plain id: health back to 1, no position, dead for the next death
                    r.update(hp=PPM, pos=None, dead=True)
            return []
        if do in ID_ENTRIES and isinstance(s.get("npc"), str) and s["npc"] in self.known_ids:
            # since 0.20.0: with instance the run keeps each NPC of the id apart; the first entry with one ends
            # the reading of the id as one NPC, and an entry without one naming it then does nothing
            r = self.reported.setdefault(s["npc"], {"hp": PPM, "pos": None, "dead": False})
            if s.get("instance") is not None:
                insts = r.setdefault("insts", {})
                one = insts.setdefault(s["instance"], {"hp": PPM, "pos": None, "dead": False})
                if do in ("npc_death", "kill"):
                    if one["dead"]:
                        return []
                    one["dead"] = True
                elif do == "npc_move":
                    if one["dead"]:
                        # since 0.20.0: brought back, it starts afresh, as a new NPC with that number
                        one.update(hp=PPM, dead=False)
                    one["pos"] = (s["x"], s["y"])
                    return []
                else:
                    old = id_health(r)
                    if one["dead"] and ppm(s["hp"]) > 0:
                        one.update(pos=None, dead=False)
                    one["hp"] = ppm(s["hp"])
                    return [dict(s, on="npc_hp", old=old, new=id_health(r))]
            elif "insts" in r:
                return []
        if do in ("npc_death", "kill") and isinstance(s.get("npc"), str) and s["npc"] in self.known_ids \
                and s.get("instance") is None:
            # since 0.13.0: an NPC id the run keeps is dead after a death, and a second one does nothing until
            # an npc_move or an npc_hp above 0 naming it brings it back
            r = self.reported.setdefault(s["npc"], {"hp": PPM, "pos": None, "dead": False})
            if r["dead"]:
                return []
            r["dead"] = True
        # since 0.19.0: a death, a ship or team change and leaving end the player's carry of a ball (spawned
        # or the arena's own) or a flag, with no ball_drop or flag_drop
        if do in ("death", "ship_change", "freq_change", "leave_arena") and p:
            for _, b in self.every_ball():
                if b["carrier"] == p.pid:
                    b["carrier"] = None
        if do == "death" and p:
            p.alive = False
        elif do == "respawn" and p:
            p.alive = True
            return []
        elif do == "leave_arena" and p:
            p.present = False
            for inst in self.insts:
                if p.pid in inst.members:
                    self.drop_member(inst, p.pid, "left")
            return []
        elif do == "enter_arena" and p:
            p.present = True
            return []
        elif do == "ship_change" and p:
            p.ship = s["ship"]
        elif do == "freq_change":
            # since 0.17.0: the frequency party reads from now on; not a trigger
            if p:
                p.freq = s["freq"]
            return []
        elif do == "npc_hp":
            i = s["npc"]
            if isinstance(i, int) and 0 <= i < len(self.npcs):
                old = self.npcs[i]["hp"]
                self.npcs[i]["hp"] = ppm(s["hp"])  # to the nearest millionth, halves away from zero (since 0.10.0)
                return [dict(s, on="npc_hp", old=old, new=self.npcs[i]["hp"])]
            if isinstance(i, str):
                # since 0.12.0: an NPC the host reports by id; an id not kept reads full health each time
                r = self.reported.setdefault(i, {"hp": PPM, "pos": None, "dead": False}) \
                    if i in self.known_ids else {"hp": PPM}
                old, r["hp"] = r["hp"], ppm(s["hp"])
                if r["hp"] > 0:
                    r["dead"] = False  # since 0.13.0: health above 0 brings a dead id back; 0 leaves it dead
                return [dict(s, on="npc_hp", old=old, new=r["hp"])]
            return []
        elif do == "npc_move":
            i = s["npc"]
            if isinstance(i, int) and 0 <= i < len(self.npcs):
                self.npcs[i]["x"], self.npcs[i]["y"] = s["x"], s["y"]
            elif isinstance(i, str) and i in self.known_ids:
                # since 0.12.0: the position a plain-id `near` centres on
                r = self.reported.setdefault(i, {"hp": PPM, "pos": None, "dead": False})
                r["pos"], r["dead"] = (s["x"], s["y"]), False  # since 0.13.0: a move brings a dead id back
            return []
        elif do in ("ball_carry", "ball_drop", "ball_goal", "ball_lost") and s.get("arena_ball") is not None:
            # since 0.19.0: one of the arena's own balls, by its id; no ball ref names it
            n = s["arena_ball"]
            self.arena_balls.setdefault(n, {})["carrier"] = s["pid"] if do == "ball_carry" else None
            if do == "ball_lost":
                return []  # since 0.27.0: the carry ends without a drop, and no trigger fires
            return [dict(s, on=do, ball=("arena", n))]
        elif do in ("flag_pickup", "flag_drop", "flag_lost") and s.get("arena_flag") is not None:
            # since 0.25.0: one of the arena's own flags, by its id; no flag ref names it, and it is always valid:
            # no spawn's index is checked, and it is never a ball
            n = s["arena_flag"]
            self.arena_flags.setdefault(n, {})["carrier"] = s["pid"] if do == "flag_pickup" else None
            if do == "flag_lost":
                return []  # since 0.26.0: the carry ends without a drop, and no trigger fires
            return [dict(s, on=do, flag=("arena_flag", n))]
        elif do in ("ball_carry", "ball_drop", "ball_goal", "ball_lost") and isinstance(s.get("ball"), int) \
                and not (0 <= s["ball"] < len(self.balls) and not self.balls[s["ball"]]["flag"]):
            # since 0.21.0: a ball entry naming a spawned flag's index does nothing; since 0.22.0 nor does one
            # naming an index no spawn has reported
            return []
        elif do in ("flag_pickup", "flag_drop", "flag_lost") and isinstance(s.get("flag"), int) \
                and not (0 <= s["flag"] < len(self.balls) and self.balls[s["flag"]]["flag"]):
            # since 0.23.0: the mirror for flags; a flag entry naming a spawned ball's index, or an index no spawn
            # has reported, does nothing
            return []
        elif do in ("ball_carry", "flag_pickup"):
            # since 0.27.0: a ball entry reads only its ball, a flag entry only its flag
            b = s.get("ball") if do in ("ball_carry", "ball_drop", "ball_goal", "ball_lost") else s.get("flag")
            if isinstance(b, int) and 0 <= b < len(self.balls):
                self.balls[b]["carrier"] = s["pid"]
        elif do in ("ball_drop", "flag_drop", "ball_goal", "flag_lost", "ball_lost"):
            b = s.get("ball") if do in ("ball_carry", "ball_drop", "ball_goal", "ball_lost") else s.get("flag")
            if isinstance(b, int) and 0 <= b < len(self.balls):
                self.balls[b]["carrier"] = None
            if do in ("flag_lost", "ball_lost"):
                return []  # since 0.26.0 (flag_lost), 0.27.0 (ball_lost): no drop, and no trigger fires
        elif do == "signal":
            pass
        elif do == "world":
            f = s["flag"]
            if s.get("set") is not False:  # set? default true; null is as if absent
                self.set_world(f, None)
            else:
                self.clear_world(f)
            return []
        return [dict(s, on=do)]

    def every_ball(self):
        """The spawned balls and flags by index, then (since 0.19.0) the arena's own balls by ("arena", id), and
        (since 0.25.0) the arena's own flags by ("arena_flag", id), in id order."""
        yield from enumerate(self.balls)
        for n in sorted(self.arena_balls):
            yield ("arena", n), self.arena_balls[n]
        for n in sorted(self.arena_flags):
            yield ("arena_flag", n), self.arena_flags[n]

    def set_world(self, f, until):
        was = f in self.world
        self.world[f] = until
        if not was:
            self.emit("world", flag=f, set=True)
            self.world_next.append({"on": "world", "flag": f, "set": True})

    def clear_world(self, f):
        if f in self.world:
            del self.world[f]
            self.emit("world", flag=f, set=False)
            self.world_next.append({"on": "world", "flag": f, "set": False})

    # ---- starting

    def starts(self, evs):
        for q in self.quests:
            s = q["start"]
            if "talk" in s:
                for e in evs:
                    if e["on"] == "talk" and e.get("npc") == s["talk"] and e.get("node") == s["node"]:
                        self.try_start(q, self.players.get(e.get("pid")), e)
                for e in evs:
                    if e["on"] == "start_quest" and e.get("quest") == q["id"]:
                        self.try_start(q, self.players.get(e.get("pid")), e)
                continue
            if s["on"] == "schedule":
                if self.t == self.schedule[q["id"]]:
                    self.schedule[q["id"]] = self.next_schedule(q, self.t)
                    self.try_start(q, None, None)
                continue
            for e in evs:
                if self.matches(None, s, e, start=True):
                    # since 0.12.0: a kill's death, like an npc_death entry, has no player
                    p = self.players.get(e.get("pid")) if s["on"] != "npc_death" else None
                    if q["auto_join"] and p is None:
                        for each in self.present():
                            if each.alive:
                                self.try_start(q, each, e)
                    else:
                        self.try_start(q, p, e)
            for e in evs:
                if e["on"] == "start_quest" and e.get("quest") == q["id"]:
                    self.try_start(q, self.players.get(e.get("pid")), e)

    def refuse(self, q, p, why):
        self.emit("refused", quest=q["id"], pid=p.pid if p else None, why=why)

    def try_start(self, q, p, e, by_action=None):
        qid = q["id"]
        running = [i for i in self.insts if i.quest["id"] == qid and not i.done]
        if q["kind"] == "event":
            if running:
                return self.refuse(q, p, "running")
        else:
            if p is None or not p.present:
                return
            if any(p.pid in i.members for i in running):
                return self.refuse(q, p, "active")
            if len(running) >= 2:
                return self.refuse(q, p, "limit")
            if q["repeat"] == "never" and p.quests.get(qid) == "done":
                return self.refuse(q, p, "repeat")
            if q["repeat"] == "daily" and p.done_day.get(qid) == self.day():
                return self.refuse(q, p, "repeat")
            last = p.last_end.get(qid)
            if last is not None and self.t < last + q["cooldown_s"] * 100:
                return self.refuse(q, p, "cooldown")
        inst = Inst()
        inst.quest = q
        inst.i = len([1 for e in self.events if e["ev"] == "start"])
        inst.npcs, inst.balls, inst.regions = {}, {}, {}
        inst.done = False
        inst.entry_t, inst.entries, inst.pending = None, 0, None
        inst.hits, inst.deaths, inst.carried = {}, {}, {}
        inst.timers = {}
        inst.start_tick = self.t
        inst.leader = p.pid if p else None
        s = q["start"]
        if s.get("on") == "schedule" and s.get("pick_region"):
            pick = s["pick_region"][self.rng.below(f"pick:{qid}", len(s["pick_region"]))]
            if s.get("ref"):
                inst.regions["@" + s["ref"]] = pick
            inst.anchor = pick
        elif s.get("on") in ("enter", "leave", "hold") and isinstance(s.get("region"), str):
            inst.anchor = s["region"]
        else:
            inst.anchor = None
        if not self.cond(q["requires"], inst, p):
            return self.refuse(q, p, "requires")
        inst.members = self.choose_members(q, inst, p)
        if q["kind"] == "quest" and not inst.members:
            return
        for f in self.until_next.pop(qid, []):
            self.clear_world(f)
        self.insts.append(inst)
        for pid in inst.members:
            self.players[pid].quests[qid] = "active"
        self.emit("start", quest=qid, inst=inst.i, pids=list(inst.members),
                  **({"region": inst.anchor} if inst.anchor and s.get("on") == "schedule" else {}))
        self.enter_stage(inst, 0)

    def choose_members(self, q, inst, p):
        who = q["who"]
        if who == "solo":
            return [p.pid] if p else []
        if who == "arena":
            return [x.pid for x in self.present()]
        if who == "party":
            # since 0.17.0: a spectator is never a party mate, and a spectating starter has none
            if p.freq == self.spec_freq:
                return [p.pid]
            ox, oy = p.pos(self.t)
            r2 = q["join_range"] ** 2
            mates = [x.pid for x in self.present() if x.pid != p.pid and x.alive and x.freq == p.freq
                     and (x.pos(self.t)[0] - ox) ** 2 + (x.pos(self.t)[1] - oy) ** 2 <= r2]
            return [p.pid] + mates[:q["party_max"] - 1]
        # nearby
        return [x.pid for x in self.present() if x.alive and self.near_anchor(q, inst, x)]

    def near_anchor(self, q, inst, x):
        if inst.anchor is None:
            return True
        if self.inside(inst.anchor, x):
            return True
        cx, cy = self.places.point(inst.anchor)
        px, py = x.pos(self.t)
        return (px - cx) ** 2 + (py - cy) ** 2 <= q["join_range"] ** 2

    def drop_member(self, inst, pid, why):
        if pid not in inst.members:
            return
        inst.members.remove(pid)
        self.emit("leave", inst=inst.i, pid=pid, why=why)
        p = self.players[pid]
        if p.quests.get(inst.quest["id"]) == "active":
            p.quests[inst.quest["id"]] = "failed"
            p.last_end[inst.quest["id"]] = self.t
        if not inst.members and inst.quest["kind"] == "quest":
            self.end(inst, False, "", True)

    # ---- stages

    def std(self, key):
        return npc_run.World.std(self, key)

    def quest_pack(self, inst):
        """Since 0.36.0: the pack of the attempt's quest file, from file_packs, else pack_id."""
        if inst is None:
            return self.pack_id
        return self.file_packs.get(f"server/quests/{inst.quest['id']}.quest.toml", self.pack_id)

    def faction(self, f, inst=None):
        """Standing is zone-wide, kept under <pack_id>/<faction>; a bare faction is the quest's pack's own."""
        return f if "/" in f else f"{self.quest_pack(inst)}/{f}"

    def flag_key(self, inst, f):
        """A flag, or an npc_attitude faction, of the quest's pack: bare for pack_id's, <pack>/<name> for another's
        (since 0.36.0)."""
        pack = self.quest_pack(inst)
        return f if pack == self.pack_id else f"{pack}/{f}"

    def item_key(self, inst, item):
        """A title or look of the quest's pack: bare for pack_id's, <pack>:<id> for another's (since 0.36.0)."""
        pack = self.quest_pack(inst)
        return item if pack == self.pack_id else f"{pack}:{item}"

    def enter_stage(self, inst, idx):
        if inst.entry_t != self.t:
            inst.entry_t, inst.entries = self.t, 0
        if inst.entries >= STAGE_ENTRIES_PER_TICK:
            inst.pending = idx  # entered first thing next tick
            return
        inst.entries += 1
        inst.pending = None
        st = inst.quest["stage"][idx]
        inst.stage = idx
        inst.stage_tick = self.t
        inst.goals = {g["id"]: {"n": 0, "per": {}, "met": False} for g in st["goals"]}
        inst.trig = {}  # per-trigger state: hold progress, gates, near, carry-to, elapsed fired
        inst.timers = {}
        self.emit("stage", inst=inst.i, stage=st["id"])
        self.run_actions(inst, st["on_enter"], None)

    def step(self, inst, evs):
        q = inst.quest
        t = self.t
        # people who come near a nearby event join it
        if q["who"] == "nearby":
            for x in self.present():
                if x.alive and x.pid not in inst.members and self.near_anchor(q, inst, x):
                    inst.members.append(x.pid)
                    x.quests[q["id"]] = "active"
                    self.emit("join", inst=inst.i, pid=x.pid)
        # carrying time, deaths and hits for this attempt
        # since 0.26.0: once a tick for a member who carries at least one ball or flag, however many
        for pid in {b["carrier"] for _, b in self.every_ball() if b["carrier"] in inst.members}:
            inst.carried[pid] = inst.carried.get(pid, 0) + 1
        for e in evs:
            if e.get("pid") in inst.members:
                if e["on"] == "hit_taken":
                    inst.hits[e["pid"]] = inst.hits.get(e["pid"], 0) + 1
                if e["on"] == "death":
                    inst.deaths[e["pid"]] = inst.deaths.get(e["pid"], 0) + 1
        if inst.pending is not None:
            # a stage change carried over from the last tick: counting above still happens, and the time
            # limit below, but no timer, event or trigger this tick
            self.enter_stage(inst, inst.pending)
            self.time_limit(inst)
            return
        # timers
        own = []
        for name, (at, every) in sorted(inst.timers.items()):
            if t == at:
                own.append({"on": "timer", "name": name})
                if every:
                    inst.timers[name] = (at + every, every)
                else:
                    del inst.timers[name]
        own.append({"on": "_tick"})
        stage = inst.stage
        for e in evs + own:
            if self.moved(inst, stage):
                break
            self.handle(inst, e)
        self.time_limit(inst)

    def time_limit(self, inst):
        q = inst.quest
        if not inst.done and q["time_limit"] and self.t - inst.start_tick >= q["time_limit"] * 100:
            self.end(inst, False, "", False, why="time")

    @staticmethod
    def moved(inst, stage):
        """The attempt has ended or left the stage, or a stage change waits for the next tick."""
        return inst.done or inst.stage != stage or inst.pending is not None

    def handle(self, inst, e):
        st = inst.quest["stage"][inst.stage]
        stage = inst.stage
        for i, r in enumerate(st["rules"]):
            if self.moved(inst, stage):
                return
            for pid in self.fires(inst, ("rule", i), r, e):
                if self.moved(inst, stage):
                    return
                p = self.players.get(pid) if pid is not None else self.leader(inst)
                if self.cond(r["if"], inst, p):
                    self.run_actions(inst, r["do"], pid)
        met_now = []
        for g in st["goals"]:
            if self.moved(inst, stage):
                return
            gs = inst.goals[g["id"]]
            if gs["met"]:
                continue
            key = ("goal", g["id"])
            sustain = g.get("sustain")
            if sustain:
                if e["on"] != "_tick":
                    continue
                previous = gs.get("ticks", {})
                gs["ticks"] = {}
            for pid in self.fires(inst, key, g, e):
                if g["within"] is not None and self.t - inst.stage_tick > g["within"] * 100:
                    break
                p = self.players.get(pid) if pid is not None else self.leader(inst)
                if not self.cond(g["if"], inst, p):
                    continue
                if sustain:
                    ticks = previous.get(pid, 0) + 1
                    if ticks < sustain * 100:
                        gs["ticks"][pid] = ticks
                        continue
                if g["together"]:
                    for who in ([pid] if pid is not None else list(inst.members)):
                        gs["per"][who] = gs["per"].get(who, 0) + 1
                    met = all(gs["per"].get(m, 0) >= g["count"] for m in inst.members)
                else:
                    gs["n"] += 1
                    met = gs["n"] >= g["count"]
                self.emit("goal", inst=inst.i, goal=g["id"], pid=pid,
                          count=gs["n"] if not g["together"] else gs["per"].get(pid, 0), met=met,
                          **({"hidden": True} if g["hidden"] else {}),
                          **({"optional": True} if g["optional"] else {}))
                if met:
                    gs["met"] = True
                    met_now.append(g["id"])
                    rw = (inst.quest["rewards"] or {}).get("on_goal", {}).get(g["id"])
                    if rw:
                        self.run_actions(inst, rw, None)
                    break
        # every goal has seen the event; then the stage may end, by the first goal met on it
        if met_now and not self.moved(inst, stage):
            self.check_stage_end(inst, met_now)

    def leader(self, inst):
        if inst.leader is not None and inst.leader in inst.members:
            return self.players[inst.leader]
        return self.players[inst.members[0]] if inst.members else None

    def check_stage_end(self, inst, met_now):
        st = inst.quest["stage"][inst.stage]
        need = [g for g in st["goals"] if not g["optional"]]
        if not need:
            return
        met = [inst.goals[g["id"]]["met"] for g in need]
        by = next((g["id"] for g in need if g["id"] in met_now), None)
        if by is not None and ((st["need"] == "all" and all(met)) or (st["need"] == "any" and any(met))):
            if st["branch"] and by in st["branch"]:
                return self.goto(inst, st["branch"][by])
            if st["next"]:
                return self.goto(inst, st["next"])
            self.end(inst, True, "", False)

    def goto(self, inst, sid):
        idx = [s["id"] for s in inst.quest["stage"]].index(sid)
        self.enter_stage(inst, idx)

    # ---- triggers

    def matches(self, inst, trig, e, start=False):
        """Whether one event fires a trigger with no state of its own; the player it is for is e's pid."""
        on = trig["on"]
        # since 0.12.0: a kill is also the NPC's death, one event that npc_death triggers match too; by its `on`
        # (0.13.0), so no member of another entry can pose as one
        if e["on"] != on and not (on == "npc_death" and e["on"] == "kill"):
            return False
        if on in ("enter", "leave"):
            return e["region"] == self.area_name(inst, trig["region"])
        if on in ("ball_carry", "ball_goal", "ball_drop"):
            want = trig.get("ball")
            if want is not None and (inst is None or e.get("ball") != inst.balls.get(want)):
                return False
            # since 0.18.0: a drop's at is where the dropper is, a goal's where the entry says it scored
            if on == "ball_drop" and trig.get("at"):
                p = self.players.get(e.get("pid"))
                return bool(p and self.inside(self.area_name(inst, trig["at"]), p))
            if on == "ball_goal" and trig.get("at"):
                name = self.area_name(inst, trig["at"])
                if e.get("x") is None or e.get("y") is None or name not in self.places.geo:
                    return False
                return self.places.inside(name, e["x"], e["y"])
            return True
        if on in ("flag_pickup", "flag_drop"):
            want = trig.get("flag")
            if want is not None and (inst is None or e.get("flag") != inst.balls.get(want)):
                return False
            if trig.get("at"):
                p = self.players.get(e.get("pid"))
                return bool(p and self.inside(self.area_name(inst, trig["at"]), p))
            return True
        if on == "prize":
            return trig.get("kind") is None or e.get("kind") == trig["kind"]
        if on in ("attach", "hit_taken", "death"):
            return True
        if on == "kill":
            return trig.get("npc") is None or self.npc_matches(inst, trig["npc"], e.get("npc"))
        if on == "ship_change":
            return trig.get("ship") is None or e.get("ship") == trig["ship"]
        if on == "npc_arrive":
            return self.npc_matches(inst, trig["npc"], e.get("npc")) and e.get("at") == self.area_name(inst, trig["at"])
        if on == "npc_hp":
            if not self.npc_matches(inst, trig["npc"], e.get("npc")):
                return False
            if trig["below"] is not None:
                x = num(str(trig["below"]))
                return e["old"] >= x > e["new"]
            x = num(str(trig["above"]))
            return e["old"] <= x < e["new"]
        if on == "npc_death":
            return self.npc_matches(inst, trig["npc"], e.get("npc"))
        if on == "npc_phase":
            return self.npc_matches(inst, trig["npc"], e.get("npc")) and e.get("phase") == trig["phase"]
        if on == "npc_state":
            return self.npc_matches(inst, trig["npc"], e.get("npc")) and e.get("state") == trig["state"]
        if on == "talk":
            return e.get("npc") == trig["npc"] and e.get("node") == trig["node"]
        if on == "choice":
            return e.get("npc") == trig["npc"] and e.get("node") == trig["node"] and e.get("option") == trig["option"]
        if on == "timer":
            return e.get("name") == trig["name"]
        if on == "world":
            return e.get("flag") == trig["flag"] and e.get("set") == trig["set"]
        if on == "signal":
            return e.get("name") == trig["name"]
        return False

    def fires(self, inst, key, trig, e):
        """The players (or None, for a trigger with none) a trigger fires for on this event."""
        on = trig["on"]
        st = inst.trig.setdefault(key, {})
        if on == "gate":
            if e["on"] != "enter" or e.get("pid") not in inst.members:
                return []
            gates = [self.area_name(inst, g) for g in trig["gates"]]
            n = st.get(e["pid"], 0)
            if n < len(gates) and e["region"] == gates[n]:
                n += 1
                st[e["pid"]] = n
                if n == len(gates):
                    st[e["pid"]] = 0
                    return [e["pid"]]
            return []
        if on == "hold":
            if e["on"] != "_tick" or st.get("fired"):
                return []
            area = self.area_name(inst, trig["region"])
            here = any(self.players[m].alive and self.inside(area, self.players[m]) for m in inst.members)
            if here:
                st["n"] = st.get("n", 0) + 1
            elif not trig["total"]:
                st["n"] = 0
            if trig.get("sustain"):
                return [None] if here and st["n"] >= trig["seconds"] * 100 else []
            if st.get("n", 0) >= trig["seconds"] * 100:
                st["fired"] = True
                return [None]
            return []
        if on == "near":
            if e["on"] != "_tick":
                return []
            if trig.get("npc") is not None:
                i = self.npc_index(inst, trig["npc"])
                if i is not None:
                    c = (self.npcs[i]["x"], self.npcs[i]["y"])
                else:
                    # since 0.12.0: a plain id centres on the host's last npc_move for it; a quest spawn is
                    # named only by @ref
                    r = self.reported.get(trig["npc"], {})
                    c = r.get("pos")
                    if "insts" in r:
                        # since 0.20.0: near any living instance whose position was reported
                        c = [o["pos"] for o in r["insts"].values() if o["pos"] is not None and not o["dead"]]
            else:
                c = self.point(inst, trig["at"])
            out = []
            for m in inst.members:
                p = self.players[m]
                px, py = p.pos(self.t)
                centres = c if isinstance(c, list) else [] if c is None else [c]
                now = p.alive and any((px - x) ** 2 + (py - y) ** 2 <= trig["radius"] ** 2 for x, y in centres)
                if now and (trig.get("sustain") or not st.get(m)):
                    out.append(m)
                st[m] = now
            return out
        if on == "elapsed":
            if e["on"] == "_tick" and self.t - inst.stage_tick == trig["seconds"] * 100:
                return [None]
            return []
        if on == "ball_carry" and trig.get("to"):
            if e["on"] != "_tick":
                return []
            want = inst.balls.get(trig["ball"]) if trig.get("ball") else None
            area = self.area_name(inst, trig.get("to"))
            out = []
            for bi, b in self.every_ball():
                # since 0.19.0: a ref not yet bound names no ball, not any
                if trig.get("ball") and bi != want:
                    continue
                c = b["carrier"]
                now = c in inst.members and self.inside(area, self.players[c])
                if trig.get("sustain"):
                    if now and c not in out:
                        out.append(c)
                    continue
                if now and not st.get(bi):
                    out.append(c)
                st[bi] = now
            return out
        if e["on"] == "_tick" or not self.matches(inst, trig, e):
            return []
        # since 0.12.0: a kill's death credits no one, like an npc_death entry
        pid = e.get("pid") if trig["on"] != "npc_death" else None
        if pid is not None:
            return [pid] if pid in inst.members else []
        return [None]

    # ---- actions

    def run_actions(self, inst, actions, pid):
        """Runs actions in order; a flow action (stage, complete, fail) ends the list."""
        for i, a in enumerate(actions):
            if inst.done:
                return
            do = a["do"]
            if do == "stage":
                self.emit("action", inst=inst.i, do="stage", to=a["to"])
                return self.goto(inst, a["to"])
            if do == "complete":
                return self.end(inst, True, "", False)
            if do == "fail":
                return self.end(inst, False, a["text"], a["silent"])
            self.action(inst, a, i, pid)

    def targets(self, inst):
        return list(inst.members)

    def action(self, inst, a, i, pid):
        do = a["do"]
        q = inst.quest
        if do in PLAYER_DOS:
            for m in self.targets(inst):
                self.player_action(inst, a, i, self.players[m])
            return
        kw = {k: v for k, v in a.items() if v is not None and k != "do"}
        if do == "spawn":
            idx = self.spawn_npc(inst, a["npc"], a["at"], a.get("ref"))
            kw["index"] = idx
        elif do == "spawn_group":
            n = self.size(inst, a["size"])
            kw["size"] = n
            kw["index"] = [self.spawn_npc(inst, a["npc"], a["at"], None) for _ in range(n)]
        elif do in ("despawn", "npc_path", "npc_state", "bark", "npc_attitude"):
            if do == "npc_attitude" and a.get("faction"):
                kw["faction"] = self.flag_key(inst, a["faction"])  # since 0.36.0: the quest's pack's faction
            if isinstance(a.get("npc"), str) and a["npc"].startswith("@"):
                kw["index"] = self.npc_index(inst, a["npc"])
                if do == "despawn" and kw["index"] is not None:
                    self.npcs[kw["index"]]["gone"] = True
        elif do in ("spawn_ball", "spawn_flag"):
            self.balls.append({"ref": a.get("ref"), "inst": inst.i, "carrier": None, "flag": do == "spawn_flag"})
            idx = len(self.balls) - 1
            if a.get("ref"):
                inst.balls["@" + a["ref"]] = idx
            kw["index"] = idx
        elif do == "world_flag":
            if a["set"]:
                self.set_world(a["flag"], self.t + a["for"] * 100 if a.get("for") else None)
                if a.get("until") == "next_event":
                    self.until_next.setdefault(q["id"], []).append(a["flag"])
            else:
                self.clear_world(a["flag"])
        elif do == "timer":
            if a["stop"]:
                inst.timers.pop(a["name"], None)
            else:
                inst.timers[a["name"]] = (self.t + a["s"] * 100, a["s"] * 100 if a["repeat"] else 0)
        elif do == "signal":
            self.signals_next.append(a["name"])
        elif do == "start":
            other = next((x for x in self.quests if x["id"] == a["quest"]), None)
            self.emit("action", inst=inst.i, do=do, **kw)
            if other:
                for m in list(inst.members):
                    self.try_start(other, self.players[m], None)
            return
        elif do in ("banner", "message", "bark"):
            kw["text"] = self.subst(kw["text"], inst)
        for key in ("at", "to"):
            if isinstance(kw.get(key), str) and kw[key].startswith("@") and kw[key] in inst.regions:
                kw[key] = inst.regions[kw[key]]
        self.emit("action", inst=inst.i, do=do, **kw)

    def subst(self, text, inst):
        names = ", ".join(self.players[m].name for m in inst.members)
        return text.replace("$player", names)

    def size(self, inst, v):
        if isinstance(v, int):
            return v
        m = SIZE_RE.match(v.strip(" \t"))
        n = len(inst.members)
        if m.group(2):
            k = int(m.group(3).lstrip("0") or "0")  # leading zeros, however many, before int()
            n = {"+": n + k, "-": n - k, "*": n * k}[m.group(2)]
        return max(1, min(16, n))

    def spawn_npc(self, inst, nid, at, ref):
        pt = self.point(inst, at) or (0, 0)
        self.npcs.append({"id": nid, "ref": ref, "inst": inst.i, "hp": PPM, "x": pt[0], "y": pt[1], "gone": False,
                          "dead": False, "forgotten": False})
        idx = len(self.npcs) - 1
        if ref:
            inst.npcs["@" + ref] = idx
        return idx

    def player_action(self, inst, a, i, p):
        do = a["do"]
        q = inst.quest
        if do in ("set_flag", "unlock"):
            flag = self.flag_key(inst, a["flag"])
            if flag not in p.flags:
                p.flags.add(flag)
                self.emit("flag", pid=p.pid, flag=flag, set=True)
        elif do == "clear_flag":
            flag = self.flag_key(inst, a["flag"])
            if flag in p.flags:
                p.flags.discard(flag)
                self.emit("flag", pid=p.pid, flag=flag, set=False)
        elif do == "give_xp":
            if a["once_per_day"]:
                key = (q["id"], i)
                if p.xp_day.get(key) == self.day():
                    return
                p.xp_day[key] = self.day()
            p.xp += a["amount"]
            self.emit("xp", pid=p.pid, amount=a["amount"], quest=q["id"], total=p.xp)
        elif do == "give_credits":
            p.credits += a["amount"]
            self.emit("credits", pid=p.pid, amount=a["amount"], quest=q["id"], total=p.credits)
        elif do in ("give_item", "take_item"):
            have = p.items.get(a["item"], 0)
            n = a["count"] if do == "give_item" else -min(have, a["count"])
            p.items[a["item"]] = have + n
            self.emit("item", pid=p.pid, item=a["item"], count=n)
        elif do == "standing":
            key = self.faction(a["faction"], inst)
            v = max(-1000, min(1000, p.standing.get(key, 0) + a["amount"]))
            p.standing[key] = v
            self.emit("standing", pid=p.pid, faction=key, amount=a["amount"], value=v)
        elif do == "loot":
            self.quest_loot(q, a["table"], p)
        elif do == "title":
            self.grant(p, "title", self.item_key(inst, a["id"]))
            if a.get("banner"):
                self.grant(p, "banner", self.banner_id(inst, a["banner"]))
        elif do == "look":
            self.grant(p, "skin", self.item_key(inst, a["id"]))
        elif do == "grant_banner":
            self.grant(p, "banner", self.banner_id(inst, a["banner"]))
        elif do == "record":
            v = (self.t - inst.start_tick) * 10
            best = p.records.get(a["board"])
            if best is None or v < best:
                p.records[a["board"]] = v
            self.emit("record", pid=p.pid, quest=q["id"], board=a["board"], ms=v, best=p.records[a["board"]])

    def quest_loot(self, q, table_id, p):
        """Personal loot: the table rolled for one participant; won credits and items go to the ledger."""
        lt = self.std("LootTable")
        if lt == "off":
            return
        table = self.pack.loot_data[table_id]
        variant = (table["variants"] or {}).get("generous") if lt == "generous" else None
        cs = ppm(variant["chance_scale"]) if variant else PPM
        ps = ppm(variant["points_scale"]) if variant else PPM
        crs = ppm(variant["credits_scale"]) if variant else PPM
        ls = ppm(self.std("LootScale"))
        for d in table["drops"]:
            chance = min(PPM, ppm(d["chance"]) * ls // PPM * cs // PPM)
            need = chance * 100 // PPM
            roll = self.rng.below(f"loot:{q['id']}", 100) + 1
            won = roll <= need
            row = {"pid": p.pid, "quest": q["id"], "table": table_id, "roll": roll, "need": need, "won": won}
            if d["points"] is not None:
                row.update(kind="points", amount=d["points"] * ps // PPM)
            elif d["credits"] is not None:
                row.update(kind="credits", amount=d["credits"] * crs // PPM)
            else:
                row.update(kind="item", item=d["item"], amount=d["count"])
            self.emit("loot", **row)
            if won and row["kind"] == "credits":
                p.credits += row["amount"]
                self.emit("credits", pid=p.pid, amount=row["amount"], quest=q["id"], total=p.credits)
            elif won and row["kind"] == "item":
                p.items[row["item"]] = p.items.get(row["item"], 0) + row["amount"]
                self.emit("item", pid=p.pid, item=row["item"], count=row["amount"])

    def banner_id(self, inst, v):
        """A full <banner pack>/<key> is passed as it is. A bare key of pack_id's own quest resolves among the
        pack's uses_banners, else stays bare; another pack's quest's bare key is <pack>:<key>, for the host to
        resolve among that pack's uses_banners (since 0.38.0)."""
        if "/" in v:
            return v
        pack = self.quest_pack(inst)
        if pack != self.pack_id:
            return f"{pack}:{v}"
        known = self.pack.banner_packs or {}
        having = [x for x in (self.pack.uses_banners or []) if v in known.get(x, ())]
        return f"{having[0]}/{v}" if len(having) == 1 else v

    def grant(self, p, kind, item):
        pool = {"title": p.titles, "skin": p.looks, "banner": p.banners}[kind]
        if item in pool:
            return
        pool.add(item)
        kw = {}
        if kind == "banner" and p.wearing == "still":
            p.wearing = item
            kw["worn"] = True
        self.emit("grant", pid=p.pid, kind=kind, item=item, **kw)

    def end(self, inst, ok, text, silent, why=None):
        if inst.done:
            return
        q = inst.quest
        if ok:
            self.emit("complete", inst=inst.i, quest=q["id"], pids=list(inst.members))
            rw = (q["rewards"] or {}).get("on_complete", [])
            inst_members = list(inst.members)
            self.run_actions(inst, [a for a in rw if a["do"] not in ("stage", "complete", "fail")], None)
            for m in inst_members:
                self.players[m].quests[q["id"]] = "done"
                self.players[m].done_day[q["id"]] = self.day()
                self.players[m].last_end[q["id"]] = self.t
        else:
            kw = {"why": why} if why else {}
            if text and not silent:
                kw["text"] = self.subst(text, inst)
            if silent:
                kw["silent"] = True
            self.emit("fail", inst=inst.i, quest=q["id"], pids=list(inst.members), **kw)
            for m in inst.members:
                self.players[m].quests[q["id"]] = "failed"
                self.players[m].last_end[q["id"]] = self.t
        inst.done = True


def all_triggers(q):
    s = q["start"]
    if "on" in s:
        yield s
    for st in q["stage"]:
        yield from st["rules"]
        yield from st["goals"]


def run_quest(inp):
    try:
        w = World(inp)
    except ValueError:
        return {"error": "bad_input"}
    return w.run(inp.get("ticks", 0))
