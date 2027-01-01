"""Quest and world event cases for the npc vectors (npc 0.5.0): check_npc_pack on quest files, and run_quest.

gen_npc_vectors.py calls build_quests(case, run_case_fn, bad_run_case_fn) after its other cases. Every name, number and line
of text here is invented for the vectors.
"""

import json

from quest_run import run_quest

LANTERN_RUN = '''format = 1
id = "lantern-run"
name = "The Lantern Run"
kind = "quest"
who = "party"
party_max = 4
join_range = 600
start = { talk = "ilse", node = "thanks" }
requires = "level >= 5"
repeat = "daily"
time_limit = 420

[[stage]]
id = "escort"
text = "Escort the lantern barge to the halfway buoy."
on_enter = [
  { do = "spawn", npc = "lantern-barge", at = "dock_slip", ref = "barge" },
  { do = "npc_path", npc = "@barge", path = "lantern_route" },
  { do = "banner", text = "The Lantern Run", style = "quest" },
]
rules = [
  { on = "npc_arrive", npc = "@barge", at = "wp1", do = [{ do = "spawn_group", npc = "raider", at = "wp1", size = "party + 1" }] },
  { on = "npc_hp", npc = "@barge", below = 0.5, do = [{ do = "bark", npc = "@barge", text = "Hull breach! Keep them off me!" }] },
  { on = "npc_death", npc = "@barge", do = [{ do = "fail", text = "The lantern is lost." }] },
]
goals = [ { id = "half", on = "npc_arrive", npc = "@barge", at = "halfway", text = "Reach the halfway buoy" } ]
next = "restart"

[[stage]]
id = "restart"
text = "The barge has stalled. Hold the buoy while it restarts."
on_enter = [
  { do = "npc_state", npc = "@barge", state = "hold" },
  { do = "spawn_group", npc = "raider", at = "halfway", size = "party * 2" },
]
rules = [ { on = "npc_death", npc = "@barge", do = [{ do = "fail", text = "The lantern is lost." }] } ]
goals = [ { id = "hold", on = "hold", region = "halfway", seconds = 30, text = "Hold the buoy 30 s" } ]
next = "home"

[[stage]]
id = "home"
text = "Bring the barge to the Rift beacon."
on_enter = [ { do = "npc_path", npc = "@barge", path = "lantern_route_2" } ]
rules = [
  { on = "npc_arrive", npc = "@barge", at = "wp3", do = [{ do = "spawn_group", npc = "raider", at = "wp3", size = "party + 2" }] },
  { on = "npc_death", npc = "@barge", do = [{ do = "fail", text = "The lantern is lost." }] },
]
goals = [
  { id = "arrive", on = "npc_arrive", npc = "@barge", at = "rift_beacon", text = "Reach the beacon" },
  { id = "unscathed", on = "npc_arrive", npc = "@barge", at = "rift_beacon", if = "npc_hp:@barge >= 0.5", optional = true, text = "Bonus: barge above half health" },
]

[rewards]
on_complete = [
  { do = "give_xp", amount = 450 },
  { do = "standing", faction = "dock", amount = 10 },
  { do = "title", id = "lanternkeeper", banner = "lanternkeeper" },
]
on_goal.unscathed = [ { do = "give_credits", amount = 150 } ]
'''

THE_NEEDLE = '''format = 1
id = "the-needle"
name = "The Needle"
kind = "quest"
who = "solo"
start = { on = "enter", region = "needle_start" }
repeat = "always"
cooldown_s = 20

[[stage]]
id = "run"
text = "Thread all eight gates in order."
on_enter = [ { do = "sound", id = "2" } ]
rules = [
  { on = "death", do = [{ do = "fail", text = "Crashed out." }] },
  { on = "elapsed", seconds = 60, do = [{ do = "fail", text = "Too slow. Try again." }] },
]
goals = [
  { id = "gates", on = "gate", gates = ["n1", "n2", "n3", "n4", "n5", "n6", "n7", "n8"], text = "Gates" },
  { id = "silver", on = "gate", gates = ["n8"], if = "elapsed < 45", optional = true, text = "Under 45 s" },
  { id = "gold", on = "gate", gates = ["n8"], if = "elapsed < 38", optional = true, hidden = true, text = "Under 38 s" },
]

[rewards]
on_complete = [ { do = "give_xp", amount = 60, once_per_day = true }, { do = "record", board = "needle" } ]
on_goal.silver = [ { do = "look", id = "needle" } ]
on_goal.gold = [ { do = "title", id = "threader" } ]
'''

DANCE = '''format = 1
id = "dance-with-the-warden"
name = "Dance with the Warden"
kind = "quest"
who = "solo"
start = { on = "npc_phase", npc = "vesper", phase = "lantern" }
auto_join = true
quiet = true
repeat = "always"

[[stage]]
id = "lantern"
rules = [ { on = "hit_taken", do = [{ do = "fail", silent = true }] } ]
goals = [ { id = "clean", on = "npc_phase", npc = "vesper", phase = "frenzy", if = "alive", hidden = true, text = "Survive the Lantern phase untouched" } ]

[rewards]
on_complete = [ { do = "title", id = "untouched" }, { do = "message", to = "arena", text = "$player danced through the Lantern untouched." } ]
'''

CONTRABAND = '''format = 1
id = "contraband"
name = "Contraband"
kind = "quest"
who = "solo"
start = { talk = "smuggler", node = "job" }
requires = "not flag:contraband_done"
repeat = "never"

[[stage]]
id = "pickup"
text = "Take the sealed crate from the wreck."
on_enter = [ { do = "spawn_ball", at = "wreck_hold", ref = "crate", lvz = "400" } ]
goals = [ { id = "got", on = "ball_carry", ball = "@crate", text = "Pick up the crate" } ]
next = "run"

[[stage]]
id = "run"
text = "Carry the crate to the buyer at the north buoy. Patrols will try to stop you."
on_enter = [ { do = "npc_attitude", faction = "patrol", attitude = "hostile", to = "player", for = 300 } ]
rules = [
  { on = "talk", npc = "harbourmaster", node = "crate_offer", if = "carried > 0", do = [{ do = "stage", to = "choice" }] },
  { on = "ball_goal", ball = "@crate", do = [{ do = "fail", text = "The crate went into a goal. Your buyer won't be pleased." }] },
]
goals = [ { id = "delivered", on = "ball_carry", ball = "@crate", to = "fence", text = "Deliver to the buyer" } ]
next = "smugglers"

[[stage]]
id = "choice"
text = "The harbourmaster wants the crate. Who gets it?"
goals = [
  { id = "to_dock", on = "choice", npc = "harbourmaster", node = "crate_offer", option = 0, text = "Hand it over" },
  { id = "to_fence", on = "ball_carry", ball = "@crate", to = "fence", text = "Deliver to the buyer" },
]
need = "any"
branch = { to_dock = "dock", to_fence = "smugglers" }

[[stage]]
id = "dock"
on_enter = [
  { do = "standing", faction = "dock", amount = 20 },
  { do = "standing", faction = "smugglers", amount = -40 },
  { do = "unlock", flag = "dock_discount" },
  { do = "complete" },
]

[[stage]]
id = "smugglers"
on_enter = [
  { do = "standing", faction = "smugglers", amount = 20 },
  { do = "standing", faction = "dock", amount = -40 },
  { do = "unlock", flag = "hideout_door" },
  { do = "complete" },
]

[rewards]
on_complete = [ { do = "give_xp", amount = 300 }, { do = "set_flag", flag = "contraband_done" } ]
'''

RIFT_SURGE = '''format = 1
id = "rift-surge"
name = "Rift Surge"
kind = "event"
who = "nearby"
join_range = 900
start = { on = "schedule", every_s = 1500, jitter_s = 900, pick_region = ["surge_a", "surge_b", "surge_c"], ref = "zone" }
requires = "team_count:arena >= 4"

[[stage]]
id = "surge"
text = "The rift is open. Hold it shut together."
on_enter = [
  { do = "banner", text = "RIFT SURGE", style = "boss", to = "arena" },
  { do = "sound", id = "7", to = "arena" },
  { do = "lvz", show = "512", at = "@zone", to = "arena" },
  { do = "timer", name = "wave", s = 20, repeat = true },
]
rules = [
  { on = "timer", name = "wave", do = [{ do = "spawn_group", npc = "rift-spawn", at = "@zone", size = "party + 2" }] },
  { on = "elapsed", seconds = 240, do = [{ do = "stage", to = "spread" }] },
]
goals = [ { id = "held", on = "hold", region = "@zone", seconds = 90, total = true, text = "Hold the rift 90 s" } ]
next = "sealed"

[[stage]]
id = "sealed"
on_enter = [
  { do = "lvz", hide = "512", at = "@zone", to = "arena" },
  { do = "clear_bricks", id = "vault_door" },
  { do = "world_flag", flag = "vault_open", for = 600 },
  { do = "spawn", npc = "rift-sentinel", at = "vault", ref = "keeper" },
  { do = "message", to = "arena", text = "The rift is sealed. The vault stands open for 10 minutes." },
  { do = "complete" },
]

[[stage]]
id = "spread"
on_enter = [
  { do = "world_flag", flag = "rift_spread", until = "next_event" },
  { do = "spawn_group", npc = "rift-turret", at = "@zone", size = 3 },
  { do = "message", to = "arena", text = "The rift spreads. Its region is hostile until the next surge." },
  { do = "fail", silent = true },
]

[rewards]
on_complete = [ { do = "give_xp", amount = 250 }, { do = "loot", table = "surge" } ]
'''


def mini_npc(nid, name, friendly=False, nodes=""):
    att = "friendly" if friendly else "hostile"
    return (f'format = 1\nid = "{nid}"\nname = "{name}"\nattitude = "{att}"\n[stats]\nhp = 1000\nship = 3\n'
            f'[behaviour]\ninitial = "w"\nstates = [ {{ id = "w", kind = "idle" }} ]\n{nodes}')


SMUGGLER_TALK = '''[dialogue]
start = "job"
node = [
  { id = "job", text = "Quiet, pilot. A crate needs moving, and nobody asks what is in it.", options = [ { text = "I'll carry it.", do = "start_quest", arg = "contraband" }, { text = "Not my business.", do = "end" } ] },
]
'''
HARBOURMASTER_TALK = '''[dialogue]
start = "root"
node = [
  { id = "root", text = "The harbour never sleeps.", options = [ { text = "About that crate.", go = "crate_offer" }, { text = "Goodbye.", do = "end" } ] },
  { id = "crate_offer", text = "Hand that crate to me and the dock will remember it.", options = [ { text = "It's yours.", do = "end" }, { text = "No deal.", do = "end" } ] },
]
'''

QUEST_PLACES = '''[circle]
wreck_hold = { x = 2000, y = 2000, r = 80 }
fence = { x = 2000, y = 600, r = 120 }
surge_a = { x = 9000, y = 3000, r = 300 }
surge_b = { x = 10000, y = 4000, r = 300 }
surge_c = { x = 11000, y = 3000, r = 300 }
vault = { x = 10000, y = 2000, r = 100 }
n1 = { x = 5100, y = 5000, r = 60 }
n2 = { x = 5300, y = 5000, r = 60 }
n3 = { x = 5500, y = 5000, r = 60 }
n4 = { x = 5700, y = 5000, r = 60 }
n5 = { x = 5900, y = 5000, r = 60 }
n6 = { x = 6100, y = 5000, r = 60 }
n7 = { x = 6300, y = 5000, r = 60 }
n8 = { x = 6500, y = 5000, r = 60 }

[path]
loop = [[9800, 2000], [10200, 2000], [10000, 2300]]
vault_door = [[9900, 1880], [10100, 1880]]

[rect]
needle_start = { x = 4800, y = 4900, w = 150, h = 200 }
'''

QUEST_REWARDS = '''titles = [
  { id = "untouched", text = "Untouched" },
  { id = "threader", text = "Threader" },
]
looks = [
  { id = "needle", name = "Needle", sheet = "sheets/needle.png", ships = [1, 2, 3] },
]
items = [
  { id = "gem", name = "Rift Gem" },
]
'''

QUEST_FILES = {
    "server/places.toml": QUEST_PLACES,
    "server/rewards.toml": QUEST_REWARDS,
    "server/loot/surge.toml": 'drops = [ { points = 200 }, { credits = 50, chance = 0.5 } ]\n',
    "server/npcs/smuggler.npc.toml": mini_npc("smuggler", "Wreck Smuggler", True, SMUGGLER_TALK),
    "server/npcs/harbourmaster.npc.toml": mini_npc("harbourmaster", "Harbourmaster", True, HARBOURMASTER_TALK),
    "server/npcs/vesper.npc.toml": mini_npc("vesper", "Vesper"),
    "server/npcs/rift-sentinel.npc.toml": mini_npc("rift-sentinel", "Rift Sentinel"),
    "server/npcs/rift-spawn.npc.toml": mini_npc("rift-spawn", "Rift Spawn"),
    "server/npcs/rift-turret.npc.toml": mini_npc("rift-turret", "Rift Turret"),
    "server/quests/contraband.quest.toml": CONTRABAND,
    "server/quests/dance-with-the-warden.quest.toml": DANCE,
    "server/quests/rift-surge.quest.toml": RIFT_SURGE,
    "server/quests/the-needle.quest.toml": THE_NEEDLE,
}

BANNER_PACKS = {"example.banners-dock": ["lanternkeeper", "lantern", "anchor"],
                "example.banners-sea": ["anchor", "gull"]}


def evs(out, ev, **kw):
    return [e for e in out["events"] if e["ev"] == ev and all(e.get(k) == v for k, v in kw.items())]


def pl(pid, x, y, **kw):
    d = {"pid": pid, "name": f"Pilot{pid}", "track": [{"tick": 0, "x": x, "y": y}]}
    d.update(kw)
    return d


def track(pid, points, **kw):
    d = {"pid": pid, "name": f"Pilot{pid}", "track": [{"tick": t, "x": x, "y": y} for t, x, y in points]}
    d.update(kw)
    return d


def quest_only(text, extra=None, path="server/quests/q.quest.toml"):
    files = dict(QUEST_FILES)
    for k in [k for k in files if k.startswith("server/quests/")]:
        del files[k]
    files[path] = text
    files.update(extra or {})
    return files


# since 0.19.0: the ways a carrier loses a ball without dropping it, each with what brings them back at tick 6
LOSSES = (
    ("death", "dies", [{"ev": "death", "pid": 1}, {"ev": "respawn", "pid": 1}]),
    ("ship-change", "changes ship", [{"ev": "ship_change", "pid": 1, "ship": 2}]),
    ("freq-change", "changes team", [{"ev": "freq_change", "pid": 1, "freq": 1}]),
    ("leave", "leaves the arena", [{"ev": "leave_arena", "pid": 1}, {"ev": "enter_arena", "pid": 1}]))

MINIQ = '''format = 1
id = "q"
name = "A Test"
start = { on = "enter", region = "needle_start" }
[[stage]]
id = "one"
goals = [ { id = "g", on = "enter", region = "fence" } ]
'''


CORNER = '''format = 1
id = "corner"
name = "Round the Corner"
start = { on = "enter", region = "ell" }
[[stage]]
id = "out"
next = "back"
goals = [ { id = "left", on = "leave", region = "ell" } ]
[[stage]]
id = "back"
goals = [ { id = "back", on = "enter", region = "ell" } ]
'''


HUNT = '''format = 1
id = "hunt"
name = "The Hunt"
start = { on = "kill" }
[[stage]]
id = "one"
goals = [ { id = "wait", on = "elapsed", seconds = 60 } ]
'''


# since 0.11.0: a quest NPC outlives its attempt while it is alive
ESCORT = '''format = 1
id = "escort"
name = "The Escort"
start = { on = "attach" }
[[stage]]
id = "one"
on_enter = [ { do = "spawn", npc = "rift-spawn", at = "vault", ref = "raider" } ]
goals = [ { id = "wait", on = "elapsed", seconds = 1 } ]
'''

CULL = '''format = 1
id = "cull"
name = "The Cull"
start = { on = "attach" }
[[stage]]
id = "one"
goals = [ { id = "g", GOAL } ]
'''


# since 0.12.0: a plain-id near centres on the host's npc_move reports for that id
MEET = '''format = 1
id = "meet"
name = "The Meeting"
start = { on = "attach" }
[[stage]]
id = "one"
SPAWN
goals = [ { id = "g", GOAL } ]
'''


def build_quests(case, run_case, dock_files, bad_run_case):
    """case(file, id, description, section, input, codes) and run_case(file, id, description, section, input,
    check) add one case each."""
    dock = dict(dock_files)
    dock["server/quests/lantern-run.quest.toml"] = LANTERN_RUN
    ex = "examples"
    case(ex, "example-quests", "The example quest pack: The Needle, Dance with the Warden, Contraband and Rift Surge, "
         "with the NPCs, places and rewards they use, checks clean.", "quest-files",
         {"files": QUEST_FILES}, [])
    case(ex, "example-lantern-run", "The dock pack with The Lantern Run, whose reward grants the title "
         "Lanternkeeper with the banner of the same key, checks clean against the zone's banner packs.",
         "quest-files", {"files": dock, "banner_packs": BANNER_PACKS}, [])

    E = "errors"
    bad = [
        ("quest-id-mismatch", "The id differs from the file name.", MINIQ.replace('id = "q"', 'id = "other"'),
         ["id_mismatch"], "quest-files"),
        ("quest-no-stage", "A quest needs at least one stage.", MINIQ.split("[[stage]]")[0] + "stage = []\n",
         ["too_few"], "quest-files"),
        ("quest-sustain-kill", "A kill cannot be sustained.",
         MINIQ.replace('on = "enter", region = "fence"', 'on = "kill", sustain = 1'), ["unknown_key"], "stages"),
        ("quest-sustain-carry", "A sustained ball carry needs a destination.",
         MINIQ.replace('on = "enter", region = "fence"', 'on = "ball_carry", sustain = 1'),
         ["missing_field"], "stages"),
        ("quest-bad-trigger", "on must be a trigger.", MINIQ.replace('on = "enter", region = "fence"',
                                                                      'on = "teleport"'), ["bad_value"], "triggers"),
        ("quest-event-talk-start", "An event starts on a schedule or a world flag, never from dialogue.",
         MINIQ.replace('start = { on = "enter", region = "needle_start" }',
                       'kind = "event"\nstart = { talk = "smuggler", node = "job" }'), ["bad_value"], "starting"),
        ("quest-nearby", "who = \"nearby\" is for events.", MINIQ.replace('name = "A Test"',
                                                                         'name = "A Test"\nwho = "nearby"'),
         ["bad_value"], "who-takes-part"),
        ("quest-bad-condition", "A quest condition uses the quest atoms.",
         MINIQ.replace('region = "fence" }', 'region = "fence", if = "hp < 0.5" }'), ["bad_condition"], "conditions-in-quests"),
        ("quest-condition-depth-65", "A quest condition nests 65 levels deep.",
         MINIQ.replace('region = "fence" }', 'region = "fence", if = "' + "(" * 65 + "alive" + ")" * 65 + '" }'),
         ["bad_condition"], "conditions-in-quests"),
        ("quest-ref-trailing-newline", "An NPC reference ends in a newline.",
         MINIQ.replace('on = "enter", region = "fence"', 'on = "npc_death", npc = "@barge\\n"'),
         ["bad_id"], "references-in-quests"),
        ("quest-condition-paren", "bad_condition names what is wrong: a parenthesis left open.",
         MINIQ.replace('region = "fence" }', 'region = "fence", if = "(level > 2 and alive" }'), ["bad_condition"],
         "conditions-in-quests"),
        ("quest-condition-chance", "bad_condition: chance takes 1 to 99.",
         MINIQ.replace('region = "fence" }', 'region = "fence", if = "chance:100" }'), ["bad_condition"],
         "conditions-in-quests"),
        ("quest-condition-trailing", "bad_condition: two conditions with nothing joining them.",
         MINIQ.replace('region = "fence" }', 'region = "fence", if = "alive level > 2" }'), ["bad_condition"],
         "conditions-in-quests"),
        ("quest-condition-standing-form", "bad_condition: a faction id after standing: that is not one.",
         MINIQ.replace('region = "fence" }', 'region = "fence", if = "standing:Dock > 2" }'), ["bad_condition"],
         "conditions-in-quests"),
        ("quest-unknown-npc-ref", "@barge is not bound by any spawn in the file.",
         MINIQ.replace('goals = [ { id = "g", on = "enter", region = "fence" } ]',
                       'goals = [ { id = "g", on = "npc_death", npc = "@barge" } ]'), ["unknown_ref"], "references-in-quests"),
        ("quest-unknown-stage", "next names no stage of the file.", MINIQ + 'next = "two"\n', ["unknown_ref"],
         "stages"),
        ("quest-branch-goal", "A branch key must be a goal of its stage.",
         MINIQ + 'branch = { h = "one" }\n', ["unknown_ref"], "stages"),
        ("quest-next-and-branch", "next and branch cannot both be set.",
         MINIQ + 'next = "one"\nbranch = { g = "one" }\n', ["conflict"], "stages"),
        ("quest-bad-size", "A size is a whole number or party with an operator.",
         MINIQ.replace('id = "one"', 'id = "one"\non_enter = [ { do = "spawn_group", npc = "rift-spawn", '
                                     'at = "vault", size = "party / 2" } ]'), ["bad_size"], "actions"),
        ("quest-unknown-title", "A title must be in rewards.toml.",
         MINIQ + '[rewards]\non_complete = [ { do = "title", id = "champion" } ]\n', ["unknown_ref"],
         "lasting-results"),
        ("quest-unknown-goal-reward", "on_goal names a goal no stage has.",
         MINIQ + '[rewards]\non_goal.nope = [ { do = "give_xp", amount = 5 } ]\n', ["unknown_ref"], "rewards-of-a-quest"),
        ("quest-too-many-goals", "A stage may have at most 8 goals.",
         MINIQ.replace('goals = [ { id = "g", on = "enter", region = "fence" } ]', "goals = [ " + ", ".join(
             f'{{ id = "g{i}", on = "enter", region = "fence" }}' for i in range(9)) + " ]"), ["too_many"], "limits-of-quests"),
        ("quest-duplicate-ref", "Two spawns bind the same ref.",
         MINIQ.replace('id = "one"', 'id = "one"\non_enter = [ { do = "spawn", npc = "vesper", at = "vault", ref = "boss" }, '
                                     '{ do = "spawn", npc = "rift-spawn", at = "vault", ref = "boss" } ]'),
         ["duplicate_id"], "references-in-quests"),
        ("quest-stage-self-loop", "A stage whose on_enter moves to itself.",
         MINIQ.replace('id = "one"', 'id = "one"\non_enter = [ { do = "stage", to = "one" } ]'), ["stage_loop"],
         "stages"),
        ("quest-stage-loop", "Two stages whose on_enter move to each other.",
         MINIQ.replace('id = "one"', 'id = "one"\non_enter = [ { do = "give_xp", amount = 5 }, { do = "stage", to = "two" } ]')
         + '\n[[stage]]\nid = "two"\non_enter = [ { do = "stage", to = "one" } ]\n', ["stage_loop"], "stages"),
        ("quest-timer-needs-s", "A timer that is not stopped needs s.",
         MINIQ.replace('id = "one"', 'id = "one"\non_enter = [ { do = "timer", name = "t" } ]'), ["missing_field"],
         "actions"),
    ]

    def act(action):
        return MINIQ.replace('id = "one"', 'id = "one"\non_enter = [ ' + action + ' ]')
    # since 0.14.0: LVZ object and sound numbers are decimal text; bricks name a path place
    bad += [
        ("quest-size-long", "A size whose number is thousands of digits long is bad_size, not a failure of the "
         "checker.", act('{ do = "spawn_group", npc = "rift-spawn", at = "vault", size = "party + 1' + "0" * 5000
                         + '" }'), ["bad_size"], "actions"),
        ("quest-lvz-name", "An LVZ object is a number written as text, not a name.",
         act('{ do = "lvz", show = "rift_tear" }'), ["bad_number"], "actions"),
        ("quest-lvz-over", "An LVZ object number is at most 32767.",
         act('{ do = "lvz", show = "32768" }'), ["bad_number"], "actions"),
        ("quest-lvz-sign", "An LVZ object number has no sign.",
         act('{ do = "lvz", hide = "-1" }'), ["bad_number"], "actions"),
        ("quest-lvz-leading-zero", "An LVZ object number has no leading zero.",
         act('{ do = "lvz", show = "012" }'), ["bad_number"], "actions"),
        ("quest-lvz-integer", "An LVZ object number is text, not a TOML integer.",
         act('{ do = "lvz", show = 12 }'), ["wrong_type"], "actions"),
        ("quest-ball-lvz-name", "spawn_ball's lvz is an LVZ object number, as the lvz action's is.",
         act('{ do = "spawn_ball", at = "wreck_hold", ref = "b", lvz = "crate_skin" }'), ["bad_number"], "actions"),
        ("quest-sound-name", "A sound is a number written as text, not a name.",
         act('{ do = "sound", id = "start_horn" }'), ["bad_number"], "actions"),
        ("quest-sound-zero", "A sound number is at least 1.",
         act('{ do = "sound", id = "0" }'), ["bad_number"], "actions"),
        ("quest-sound-over", "A sound number is at most 255.",
         act('{ do = "sound", id = "256" }'), ["bad_number"], "actions"),
        ("quest-lvz-plus", "An LVZ object number has no plus sign.",
         act('{ do = "lvz", show = "+5" }'), ["bad_number"], "actions"),
        ("quest-lvz-space", "An LVZ object number has no space around it.",
         act('{ do = "lvz", show = " 5" }'), ["bad_number"], "actions"),
        ("quest-lvz-non-ascii", "An LVZ object number uses the ASCII digits 0 to 9 only.",
         act('{ do = "lvz", show = "\uff15" }'), ["bad_number"], "actions"),
        ("quest-lvz-long", "A number thousands of digits long is bad_number, not a failure of the checker.",
         act('{ do = "lvz", show = "1' + "0" * 5000 + '" }'), ["bad_number"], "actions"),
        ("quest-sound-newline", "A sound number has no trailing newline.",
         act('{ do = "sound", id = "5\\n" }'), ["bad_number"], "actions"),
        ("quest-sound-empty", "An empty sound number is bad_number.",
         act('{ do = "sound", id = "" }'), ["bad_number"], "actions"),
        ("quest-bricks-circle", "bricks names a path place, not a circle.",
         act('{ do = "bricks", id = "fence" }'), ["place_kind"], "actions"),
        ("quest-clear-bricks-circle", "clear_bricks names a path place, not a circle.",
         act('{ do = "clear_bricks", id = "wreck_hold" }'), ["place_kind"], "actions"),
    ]
    # since 0.15.0: the whitespace around the size operator is ASCII space and tab only
    bad += [
        ("quest-size-non-ascii-whitespace", "The whitespace around the size operator is ASCII space and tab only.",
         act('{ do = "spawn_group", npc = "rift-spawn", at = "vault", size = "party\u00a0+ 1" }'),
         ["bad_size"], "actions"),
    ]
    # since 0.18.0: ball_drop, and ball_goal's at
    def ball_goal(trigger):
        return MINIQ.replace('goals =', 'on_enter = [{ do = "spawn_ball", at = "needle_start", ref = "b" }]\ngoals =') \
            .replace('on = "enter", region = "fence"', trigger)
    bad += [
        ("quest-ball-drop-at-unknown-ref", "A ball_drop's at that is an @ref naming no picked region (since 0.18.0).",
         ball_goal('on = "ball_drop", ball = "@b", at = "@nope"'), ["unknown_ref"], "triggers"),
        ("quest-ball-drop-at-number", "A ball_drop's at is an area, not a number (since 0.18.0).",
         ball_goal('on = "ball_drop", at = 5'), ["wrong_type"], "triggers"),
        ("quest-ball-goal-at-unknown-ref", "A ball_goal's at that is an @ref naming no picked region (since 0.18.0).",
         ball_goal('on = "ball_goal", ball = "@b", at = "@nope"'), ["unknown_ref"], "triggers"),
    ]
    for cid, desc, text, codes, sec in bad:
        case(E, cid, desc, sec, {"files": quest_only(text)}, codes)
    for cid, desc, trigger in (
            ("quest-ball-drop", "A ball_drop goal with only its ball checks clean (since 0.18.0).",
             'on = "ball_drop", ball = "@b"'),
            ("quest-ball-drop-at", "A ball_drop goal with its ball and an at area checks clean (since 0.18.0).",
             'on = "ball_drop", ball = "@b", at = "fence"'),
            ("quest-ball-goal-at", "A ball_goal goal with an at area checks clean (since 0.18.0).",
             'on = "ball_goal", ball = "@b", at = "fence"')):
        case(ex, cid, desc, "triggers", {"files": quest_only(ball_goal(trigger))}, [])
    case(ex, "quest-ball-drop-start", "A quest may start on a ball_drop in an area (since 0.18.0).", "starting",
         {"files": quest_only(MINIQ.replace('start = { on = "enter", region = "needle_start" }',
                                            'start = { on = "ball_drop", at = "fence" }'))}, [])

    def talk_files(option):
        files = dict(QUEST_FILES)
        files["server/npcs/smuggler.npc.toml"] = mini_npc("smuggler", "Wreck Smuggler", True, SMUGGLER_TALK.replace(
            '{ text = "Not my business.", do = "end" }', option))
        return {"files": files}
    case(E, "dialogue-standing-full-id", "A dialogue option's standing names a faction of its own pack: a full "
         "<pack_id>/<faction> there is not an id.", "dialogue",
         talk_files('{ text = "Not my business.", do = "standing", arg = "example.npc-harbour/dock", amount = 5 }'),
         ["bad_id"])
    case(E, "dialogue-start-quest-bad-id", "start_quest's arg is a quest id.", "dialogue",
         talk_files('{ text = "Not my business.", do = "start_quest", arg = "Contraband!" }'), ["bad_id"])

    # banners
    def banner_pack(reward, uses, packs=BANNER_PACKS):
        files = quest_only(MINIQ + f'[rewards]\non_complete = [ {reward} ]\n')
        files["server/rewards.toml"] = QUEST_REWARDS + f"uses_banners = {json.dumps(uses)}\n"
        inp = {"files": files}
        if packs is not None:
            inp["banner_packs"] = packs
        return inp
    B = "errors"
    case(B, "banner-bare-ambiguous", "A bare key that two of the banner packs the pack uses both have is ambiguous.",
         "banner-references", banner_pack('{ do = "grant_banner", banner = "anchor" }',
                                          ["example.banners-dock", "example.banners-sea"]), ["ambiguous_banner"])
    case(B, "banner-bare-unknown", "A bare key that none of the used banner packs has.", "banner-references",
         banner_pack('{ do = "grant_banner", banner = "kraken" }', ["example.banners-dock"]), ["unknown_banner"])
    case(B, "banner-pack-not-used", "A full id whose pack is not in uses_banners.", "banner-references",
         banner_pack('{ do = "grant_banner", banner = "example.banners-sea/gull" }', ["example.banners-dock"]),
         ["banner_pack_not_used"])
    case(B, "banner-pack-not-in-zone", "A full id whose pack the NPC pack uses but the zone does not have.",
         "banner-references", banner_pack('{ do = "grant_banner", banner = "example.banners-sky/gull" }',
                                          ["example.banners-dock", "example.banners-sky"]), ["unknown_banner_pack"])
    case(B, "banner-key-not-in-pack", "A full id whose key the named pack does not have.", "banner-references",
         banner_pack('{ do = "title", id = "threader", banner = "example.banners-dock/gull" }',
                     ["example.banners-dock"]), ["unknown_banner_key"])
    case(B, "banner-ref-trailing-newline", "A banner key ends in a newline.", "banner-references",
         banner_pack('{ do = "grant_banner", banner = "anchor\\n" }', ["example.banners-dock"]), ["bad_banner"])
    case(B, "banner-bad-id", "A banner id with an upper-case key.", "banner-references",
         banner_pack('{ do = "grant_banner", banner = "Anchor" }', ["example.banners-dock"]), ["bad_banner"])
    V = "values"
    case(V, "banner-full-ambiguous-key", "The full form names one pack, even for a key two packs share.",
         "banner-references", banner_pack('{ do = "grant_banner", banner = "example.banners-sea/anchor" }',
                                          ["example.banners-dock", "example.banners-sea"]), [])
    case(V, "banner-bare-one-used", "A key two zone packs share is not ambiguous when the pack uses only one.",
         "banner-references", banner_pack('{ do = "grant_banner", banner = "anchor" }', ["example.banners-sea"]), [])
    case(V, "banner-no-zone-list", "Without banner_packs, bare keys are not resolved and full ids are checked "
         "only against uses_banners.", "banner-references",
         banner_pack('{ do = "grant_banner", banner = "kraken" }', ["example.banners-dock"], packs=None), [])
    case(V, "quest-every-trigger-action", "Every trigger and action form checks clean.", "quest-files",
         {"files": quest_only(EVERY, {"server/scripts/quests.lua": "-- hooks\n",
                                     "server/rewards.toml": QUEST_REWARDS + 'uses_banners = ["example.banners-dock"]\n'}),
          "banner_packs": BANNER_PACKS}, [])

    # ---- run_quest
    R = "run-quests"
    needle = {"files": QUEST_FILES, "regions": {}, "clock": 1700000000}
    gate_path = [(0, 4700, 5000), (40, 4870, 5000)] + [(100 + 300 * i, 5100 + 200 * i, 5000) for i in range(8)] \
        + [(2500, 6700, 5000)]
    run_case(R, "the-needle", "A pilot flies The Needle: the gates in order in 21 s, the silver and the hidden "
             "gold goal, the look and title, XP once a day and a best time on the board; a second run inside the "
             "cooldown is refused.", "running-quests",
             dict(needle, players=[track(1, gate_path + [(2600, 4870, 5000)])], ticks=2700),
             lambda o: evs(o, "complete") and evs(o, "grant", kind="title") and evs(o, "refused", why="cooldown"))
    run_case(R, "the-needle-too-slow", "Too slow: the elapsed rule fails the attempt at 60 s.", "running-quests",
             dict(needle, players=[track(1, [(0, 4700, 5000), (40, 4870, 5000), (100, 5100, 5000),
                                             (7000, 5100, 5000)])], ticks=6200),
             lambda o: evs(o, "fail"))
    run_case(R, "the-needle-daily-xp", "XP once a day: a run after the day turns gives XP again.", "running-quests",
             dict(needle, clock=1700006400 - 30, players=[track(1, gate_path + [(2600, 6700, 4000), (4400, 4700, 4000), (4500, 4700, 5000),
                                            (4540, 4870, 5000)] + [
                 (4600 + 300 * i, 5100 + 200 * i, 5000) for i in range(8)])], ticks=7000),
             lambda o: len(evs(o, "xp")) == 2)
    # since 0.34.0: record names its quest; a slower run keeps its time but not the best
    run_case(R, "the-needle-slower-second-run", "A second run, slower than the first, records its own time; the "
             "board's best stays the first run's. Each record names the-needle (since 0.34.0).", "running-quests",
             dict(needle, players=[track(1, gate_path + [(2600, 6700, 4000), (4400, 4700, 4000), (4500, 4700, 5000),
                                                         (4540, 4870, 5000)] + [
                 (4600 + 330 * i, 5100 + 200 * i, 5000) for i in range(8)])], ticks=7200),
             lambda o: [(e["quest"], e["board"]) for e in evs(o, "record")] == [("the-needle", "needle")] * 2
             and evs(o, "record")[1]["ms"] > evs(o, "record")[0]["ms"]
             and [e["best"] for e in evs(o, "record")] == [evs(o, "record")[0]["ms"]] * 2)
    # npc 0.7.0: an L-shaped map region in the tile form. The pilot comes in
    # along the bar, flies down into the missing quarter of its box (a leave,
    # though still inside the box) and on into the leg (an enter again).
    ell = {"tiles": [[64, 64, 40, 20], [64, 84, 20, 20]]}
    corner = {"files": quest_only(CORNER, path="server/quests/corner.quest.toml"), "regions": {"ell": ell}, "clock": 1700000000, "ticks": 400,
              "players": [track(1, [(0, 900, 1100), (50, 1100, 1100), (150, 1500, 1100), (250, 1500, 1500),
                                    (350, 1200, 1500)])]}
    run_case(R, "region-l-shape-enter-leave", "enter and leave on an L-shaped map region: flying from its bar into "
             "the missing quarter of its box is a leave, and on into its leg an enter again.", "triggers", corner,
             lambda o: [e["goal"] for e in evs(o, "goal")] == ["left", "back"]
             and not evs(run_quest(dict(corner, regions={"ell": {"x": 1024, "y": 1024, "w": 640, "h": 640}})), "goal"))
    # 0.8.0 / 0.9.0: run_quest refuses a region outside its form's rules, as run_npc does
    for cid, description, value in (
            ("region-bad-tile-form", "A tile-form region with a pixel member as well is refused.",
             {"tiles": [[64, 64, 40, 20]], "w": 16}),
            ("region-bad-pixel-form", "A pixel-form region 0 pixels wide is refused.",
             {"x": 1024, "y": 1024, "w": 0, "h": 640}),
            ("region-not-an-object", "A region given as a string is refused.", "ell")):
        bad_run_case(R, cid, description, "errors", dict(corner, regions={"ell": value}))
    bad_run_case(R, "regions-a-number", "regions given as a number is refused, though the quest names a region "
                 "in it.", "errors", dict(corner, regions=7))
    # 0.9.0: each run_quest input of the wrong type or shape is refused (the sweep), one change to corner each
    assert "error" not in run_quest(corner)
    bad_player = dict(corner["players"][0])
    for cid, what, change in (
            ("input-files-not-an-object", "files given as a list", {"files": []}),
            ("input-values-not-an-object", "values given as a number", {"values": 5}),
            ("input-banner-packs-not-an-object", "banner_packs given as a list", {"banner_packs": []}),
            ("input-scripts-not-an-object", "scripts given as a list", {"scripts": []}),
            ("input-scripts-answer-not-a-boolean", "a script answer that is not true or false",
             {"scripts": {"lucky": 1}}),
            ("input-clock-not-a-whole-number", "clock given as text", {"clock": "noon"}),
            ("input-world-not-a-list", "world given as text", {"world": "dawn"}),
            ("input-players-not-a-list", "players given as an object", {"players": {"1": bad_player}}),
            ("input-player-not-an-object", "a player given as a number", {"players": [1]}),
            ("input-player-pid-not-a-whole-number", "a player whose pid is text",
             {"players": [bad_player | {"pid": "1"}]}),
            ("input-script-not-a-list", "script given as an object", {"script": {}}),
            ("input-script-entry-not-an-object", "a script entry given as a number", {"script": [0]}),
            ("input-script-entry-no-ev", "a script entry without ev", {"script": [{"tick": 5, "pid": 1}]}),
            ("input-script-pid-not-a-whole-number", "a script entry whose pid is a list",
             {"script": [{"tick": 5, "ev": "death", "pid": [1]}]}),
            ("input-script-member-missing", "a ship_change entry without its ship",
             {"script": [{"tick": 5, "ev": "ship_change", "pid": 1}]}),
            ("input-ticks-not-a-whole-number", "ticks given as 400.5", {"ticks": 400.5})):
        bad_run_case(R, cid, f"{what} is refused (since 0.9.0).", "errors", corner | change)
    for entry in ({"tick": 5, "ev": "death", "pid": 1}, {"tick": 5, "ev": "ship_change", "pid": 1, "ship": 2}):
        assert "error" not in run_quest(corner | {"script": [entry]}), entry
    absent = run_quest(corner | {"world": ["calm"], "script": [{"tick": 5, "ev": "world", "flag": "dusk"}]})
    assert "error" not in absent and evs(absent, "world", flag="dusk")
    run_case(R, "input-world-set-null", "A world entry with set null sets the flag, as one without set "
             "(since 0.9.0): an optional script member given as null is as if absent.", "running-quests",
             corner | {"world": ["calm"], "script": [{"tick": 5, "ev": "world", "flag": "dusk", "set": None}]},
             lambda o: o == absent)
    bad_run_case(R, "input-ticks-missing", "an input without ticks is refused (since 0.9.0).", "errors",
                 {k: v for k, v in corner.items() if k != "ticks"})
    # 0.10.0: one player per pid, pids that name players, the ticks bound, and a form for every member
    for cid, what, change in (
            ("input-players-duplicate-pid", "two players with one pid",
             {"players": [bad_player, bad_player | {"name": "Twin"}]}),
            ("input-script-pid-unknown", "a script entry whose pid names no player",
             {"script": [{"tick": 5, "ev": "death", "pid": 9}]}),
            ("input-ticks-above-bound", "ticks above 8,640,000, one day of ticks", {"ticks": 8_640_001}),
            ("input-world-set-not-a-boolean", "a world entry whose set is 1",
             {"script": [{"tick": 5, "ev": "world", "flag": "dusk", "set": 1}]})) + tuple(
            (f"input-player-{m}-wrong-form", f"a player whose {m} is {v!r}", {"players": [bad_player | {m: v}]})
            for m, v in (("level", 0), ("xp", -1), ("credits", 2.5), ("looks", "shiny"), ("banners", [1]),
                         ("wearing", 1))) + tuple(
            (f"input-script-{e['ev'].replace('_', '-')}-{m}-wrong-form", f"a {e['ev']} entry whose {m} is {e[m]!r}",
             {"script": [e]}) for m, e in (
                ("npc", {"tick": 5, "ev": "kill", "pid": 1, "npc": 1.5}),
                ("node", {"tick": 5, "ev": "talk", "pid": 1, "npc": "warden", "node": 1}),
                ("option", {"tick": 5, "ev": "choice", "pid": 1, "npc": "warden", "node": "hi", "option": -1}),
                ("quest", {"tick": 5, "ev": "start_quest", "pid": 1, "quest": 1}),
                ("kind", {"tick": 5, "ev": "prize", "pid": 1, "kind": 1}),
                ("ship", {"tick": 5, "ev": "ship_change", "pid": 1, "ship": 10}),
                ("ball", {"tick": 5, "ev": "ball_carry", "pid": 1, "ball": "0"}),
                ("flag", {"tick": 5, "ev": "flag_pickup", "pid": 1, "flag": "red"}),
                ("at", {"tick": 5, "ev": "npc_arrive", "npc": 0, "at": 1}),
                ("hp", {"tick": 5, "ev": "npc_hp", "npc": 0, "hp": "half"}),
                ("phase", {"tick": 5, "ev": "npc_phase", "npc": 0, "phase": 1}),
                ("state", {"tick": 5, "ev": "npc_state", "npc": 0, "state": 1}),
                ("x", {"tick": 5, "ev": "npc_move", "npc": 0, "x": 1.5, "y": 0}),
                ("name", {"tick": 5, "ev": "signal", "name": 1}))):
        bad_run_case(R, cid, f"{what} is refused (since 0.10.0).", "errors", corner | change)
    # since 0.17.0: freq_change needs its freq, a whole number as a player's
    bad_run_case(R, "input-script-freq-change-freq-missing", "a freq_change entry without its freq is refused "
                 "(since 0.17.0).", "errors", corner | {"script": [{"tick": 5, "ev": "freq_change", "pid": 1}]})
    for cid, freq in (("wrong-form", "1"), ("below-zero", -1), ("above-9999", 10000)):
        bad_run_case(R, f"input-script-freq-change-freq-{cid}", f"a freq_change entry whose freq is {freq!r} is "
                     "refused: a whole number from 0 to 9999 (since 0.17.0).", "errors",
                     corner | {"script": [{"tick": 5, "ev": "freq_change", "pid": 1, "freq": freq}]})
    bad_run_case(R, "input-spec-freq-above-9999", "a spec_freq of 10000 is refused: a whole number from 0 to 9999 "
                 "(since 0.17.0).", "errors", corner | {"spec_freq": 10000})
    for cid, spec in (("below-zero", -1), ("wrong-form", "8025")):
        bad_run_case(R, f"input-spec-freq-{cid}", f"a spec_freq of {spec!r} is refused: a whole number from 0 to "
                     "9999 (since 0.17.0).", "errors", corner | {"spec_freq": spec})
    # since 0.19.0: an arena ball, 0-255, in place of ball, exactly one of them
    for cid, what, entry in (
            ("input-script-ball-carry-ball-and-arena-ball", "a ball_carry entry that gives both ball and arena_ball",
             {"tick": 5, "ev": "ball_carry", "pid": 1, "ball": 0, "arena_ball": 0}),
            ("input-script-ball-drop-no-ball", "a ball_drop entry with neither ball nor arena_ball",
             {"tick": 5, "ev": "ball_drop", "pid": 1}),
            ("input-script-ball-carry-arena-ball-above-255", "a ball_carry entry whose arena_ball is 256",
             {"tick": 5, "ev": "ball_carry", "pid": 1, "arena_ball": 256}),
            ("input-script-ball-goal-arena-ball-below-zero", "a ball_goal entry whose arena_ball is -1",
             {"tick": 5, "ev": "ball_goal", "arena_ball": -1}),
            ("input-script-ball-carry-arena-ball-wrong-form", "a ball_carry entry whose arena_ball is '0'",
             {"tick": 5, "ev": "ball_carry", "pid": 1, "arena_ball": "0"})):
        bad_run_case(R, cid, f"{what} is refused (since 0.19.0).", "errors", corner | {"script": [entry]})
    # since 0.25.0: an arena flag, 0-255, in place of flag, exactly one of them
    for cid, what, entry in (
            ("input-script-flag-pickup-flag-and-arena-flag", "a flag_pickup entry that gives both flag and "
             "arena_flag", {"tick": 5, "ev": "flag_pickup", "pid": 1, "flag": 0, "arena_flag": 0}),
            ("input-script-flag-drop-no-flag", "a flag_drop entry with neither flag nor arena_flag",
             {"tick": 5, "ev": "flag_drop", "pid": 1}),
            ("input-script-flag-pickup-arena-flag-above-255", "a flag_pickup entry whose arena_flag is 256",
             {"tick": 5, "ev": "flag_pickup", "pid": 1, "arena_flag": 256}),
            ("input-script-flag-drop-arena-flag-below-zero", "a flag_drop entry whose arena_flag is -1",
             {"tick": 5, "ev": "flag_drop", "pid": 1, "arena_flag": -1}),
            ("input-script-flag-pickup-arena-flag-wrong-form", "a flag_pickup entry whose arena_flag is '0'",
             {"tick": 5, "ev": "flag_pickup", "pid": 1, "arena_flag": "0"})):
        bad_run_case(R, cid, f"{what} is refused (since 0.25.0).", "errors", corner | {"script": [entry]})
    # since 0.26.0: flag_lost takes the same members as flag_drop
    for cid, what, entry in (
            ("input-script-flag-lost-no-pid", "a flag_lost entry without pid", {"tick": 5, "ev": "flag_lost",
                                                                              "arena_flag": 0}),
            ("input-script-flag-lost-flag-and-arena-flag", "a flag_lost entry that gives both flag and arena_flag",
             {"tick": 5, "ev": "flag_lost", "pid": 1, "flag": 0, "arena_flag": 0}),
            ("input-script-flag-lost-no-flag", "a flag_lost entry with neither flag nor arena_flag",
             {"tick": 5, "ev": "flag_lost", "pid": 1}),
            ("input-script-flag-lost-arena-flag-above-255", "a flag_lost entry whose arena_flag is 256",
             {"tick": 5, "ev": "flag_lost", "pid": 1, "arena_flag": 256})):
        bad_run_case(R, cid, f"{what} is refused (since 0.26.0).", "errors", corner | {"script": [entry]})
    # said outright in 0.27.1: a member an entry does not read still has its form checked
    bad_run_case(R, "input-script-flag-drop-stray-ball-below-zero", "A flag_drop entry that also gives ball -1 is "
                 "refused: a flag entry does not read its ball, but the member's form is still checked "
                 "(said outright in 0.27.1).", "errors",
                 corner | {"script": [{"tick": 5, "ev": "flag_drop", "pid": 1, "arena_flag": 0, "ball": -1}]})
    # said outright in 0.27.1: a starting ship is never 9, the spectator ship
    bad_run_case(R, "input-player-ship-spectator", "A run_quest player whose starting ship is 9 is refused: only "
                 "a ship_change entry may give the spectator ship (said outright in 0.27.1).", "errors",
                 corner | {"players": [dict(p, ship=9) if p.get("pid") == 1 else p
                                       for p in corner.get("players", [{"pid": 1}])]})
    # since 0.27.0: ball_lost takes the same members as ball_drop
    for cid, what, entry in (
            ("input-script-ball-lost-no-pid", "a ball_lost entry without pid", {"tick": 5, "ev": "ball_lost",
                                                                              "arena_ball": 0}),
            ("input-script-ball-lost-ball-and-arena-ball", "a ball_lost entry that gives both ball and arena_ball",
             {"tick": 5, "ev": "ball_lost", "pid": 1, "ball": 0, "arena_ball": 0}),
            ("input-script-ball-lost-no-ball", "a ball_lost entry with neither ball nor arena_ball",
             {"tick": 5, "ev": "ball_lost", "pid": 1}),
            ("input-script-ball-lost-arena-ball-above-255", "a ball_lost entry whose arena_ball is 256",
             {"tick": 5, "ev": "ball_lost", "pid": 1, "arena_ball": 256})):
        bad_run_case(R, cid, f"{what} is refused (since 0.27.0).", "errors", corner | {"script": [entry]})
    bad_run_case(R, "input-script-ball-goal-x-wrong-form", "a ball_goal entry whose x is '1' is refused: an "
                 "entry's x is a whole number.", "errors",
                 corner | {"script": [{"tick": 5, "ev": "ball_goal", "ball": 0, "x": "1", "y": 2}]})
    bad_run_case(R, "input-script-npc-hp-hp-above-one", "an npc_hp entry whose hp is 1.5, above the whole of the "
                 "NPC's health, is refused (since 0.10.0).", "errors",
                 corner | {"script": [{"tick": 5, "ev": "npc_hp", "npc": 0, "hp": 1.5}]})
    # 0.11.0: escort spawns a raider and completes at tick 100; the raider lives on. A kill on it then counts
    # toward cull's goal; once it is dead and its attempt over, it is forgotten, and an npc_hp on it does nothing
    def leftover(goal):
        return {"files": quest_only(ESCORT, {"server/quests/cull.quest.toml": CULL.replace("GOAL", goal)},
                                    path="server/quests/escort.quest.toml"),
                "players": [track(1, [(0, 1000, 1000)])], "ticks": 300}
    done = lambda o, q: [e["tick"] for e in evs(o, "complete") if e["quest"] == q]
    run_case(R, "leftover-npc-kill-counts", "A raider escort spawned lives on after escort completes; a kill on it "
             "then counts toward another quest's kill goal (since 0.11.0: a quest NPC is kept while alive).",
             "running-quests", leftover('on = "kill", npc = "rift-spawn"') | {"script": [
                 {"tick": 0, "ev": "attach", "pid": 1}, {"tick": 200, "ev": "kill", "pid": 1, "npc": 0}]},
             lambda o: done(o, "escort") == [100] and done(o, "cull") == [200])
    hp_goal = leftover('on = "npc_hp", npc = "rift-spawn", below = 0.9')
    attach_hp = [{"tick": 0, "ev": "attach", "pid": 1}, {"tick": 200, "ev": "npc_hp", "npc": 0, "hp": 0.5}]
    assert done(run_quest(hp_goal | {"script": attach_hp}), "cull") == [200]
    run_case(R, "forgotten-npc-hp-does-nothing", "A raider that dies after its escort completed is forgotten at the "
             "end of that tick: a later npc_hp on it does nothing, so a goal it would meet is not met (since 0.11.0).",
             "running-quests", hp_goal | {"script": [attach_hp[0], {"tick": 150, "ev": "npc_death", "npc": 0},
                                                     attach_hp[1]]},
             lambda o: done(o, "escort") == [100] and done(o, "cull") == [])
    # a despawn naming the raider by @ref makes it gone: once escort completes, it is forgotten, and a kill
    # on it counts toward nothing
    despawning = leftover('on = "kill", npc = "rift-spawn"')
    despawning["files"] = dict(despawning["files"])
    despawning["files"]["server/quests/escort.quest.toml"] = ESCORT.replace(
        'goals = [', 'rules = [ { on = "signal", name = "gone", do = [ { do = "despawn", npc = "@raider" } ] } ]\ngoals = [')
    run_case(R, "despawned-npc-forgotten", "A raider its escort despawns by @ref is forgotten once escort completes: "
             "a later kill on it counts toward no goal (since 0.11.0).", "running-quests", despawning | {"script": [
                 {"tick": 0, "ev": "attach", "pid": 1}, {"tick": 50, "ev": "signal", "name": "gone"},
                 {"tick": 200, "ev": "kill", "pid": 1, "npc": 0}]},
             lambda o: done(o, "escort") == [100] and done(o, "cull") == []
             and [e["index"] for e in evs(o, "action") if e["do"] == "despawn"] == [0])
    # since 0.14.0: a size's number may have any number of leading zeros, and is read without them
    padded = leftover('on = "kill", npc = "rift-spawn"')
    padded["files"] = dict(padded["files"])
    padded["files"]["server/quests/escort.quest.toml"] = ESCORT.replace(
        'on_enter = [', 'on_enter = [ { do = "spawn_group", npc = "rift-spawn", at = "vault", size = "party + '
        + "0" * 5000 + '1" },')
    run_case(R, "size-leading-zeros", "A size of party + 1 written with 5000 leading zeros checks clean and spawns "
             "two raiders for one participant (since 0.14.0).", "actions", padded | {"script": [
                 {"tick": 0, "ev": "attach", "pid": 1}]},
             lambda o: [e["size"] for e in evs(o, "action") if e["do"] == "spawn_group"] == [2])
    # while escort runs, its dead raider is still known: npc_hp:@raider reads its last health
    reading = leftover('on = "kill", npc = "rift-spawn"')
    reading["files"] = dict(reading["files"])
    reading["files"]["server/quests/escort.quest.toml"] = ESCORT.replace('goals = [', 'rules = [ { on = "signal", '
        'name = "check", if = "npc_hp:@raider > 0.4 and npc_hp:@raider < 0.6", do = [ { do = "signal", name = "low" } ] } ]\ngoals = [')
    run_case(R, "dead-npc-known-while-attempt-runs", "While escort runs, the raider it spawned is still known after it "
             "dies: npc_hp:@raider reads its last health, 0.5 (since 0.11.0).", "running-quests", reading | {"script": [
                 {"tick": 0, "ev": "attach", "pid": 1}, {"tick": 40, "ev": "npc_hp", "npc": 0, "hp": 0.5},
                 {"tick": 50, "ev": "npc_death", "npc": 0}, {"tick": 80, "ev": "signal", "name": "check"}]},
             lambda o: [e["tick"] for e in evs(o, "action") if e.get("name") == "low"] == [80])
    # forgetting comes at the end of the tick: an npc_hp in the tick of the kill still applies
    run_case(R, "forgotten-at-end-of-tick", "A kill on the leftover raider and an npc_hp on it in the same tick: the "
             "raider is forgotten only at the end of that tick, so the npc_hp still meets cull's goal (since 0.11.0).",
             "running-quests", hp_goal | {"script": [attach_hp[0], {"tick": 200, "ev": "kill", "pid": 1, "npc": 0},
                                                     attach_hp[1]]},
             lambda o: done(o, "cull") == [200])
    # a second death of a raider already dead, while escort still runs, does nothing: no event, no count
    twice = leftover('on = "kill", npc = "rift-spawn", count = 2')
    run_case(R, "second-death-does-nothing", "While escort runs, its raider is killed twice: the second kill does "
             "nothing, so a goal of two kills is not met: the goal records one kill, at tick 40 (since 0.11.0).",
             "running-quests", twice | {"script": [
                 {"tick": 0, "ev": "attach", "pid": 1}, {"tick": 40, "ev": "kill", "pid": 1, "npc": 0},
                 {"tick": 60, "ev": "kill", "pid": 1, "npc": 0}, {"tick": 70, "ev": "npc_death", "npc": 0}]},
             lambda o: done(o, "cull") == []
             and [(e["tick"], e["count"]) for e in evs(o, "goal") if e["goal"] == "g"] == [(40, 1)])
    # 0.12.0: near and npc_hp by a plain NPC id follow the host's reports for that id
    def meet(goal, script, spawn="", at=(1000, 1000)):
        return {"files": quest_only(MEET.replace("GOAL", goal).replace("SPAWN", spawn),
                                    path="server/quests/meet.quest.toml"),
                "players": [track(1, [(0, *at)])], "ticks": 200,
                "script": [{"tick": 0, "ev": "attach", "pid": 1}] + script}
    near = 'on = "near", npc = "smuggler", radius = 100'
    met = lambda o: [e["tick"] for e in evs(o, "goal") if e["goal"] == "g"]
    run_case(R, "near-by-id-no-report", "A near on the smuggler, whose position the host never reports: there "
             "is no centre, so it never fires (since 0.12.0).", "running-quests", meet(near, []),
             lambda o: met(o) == [])
    run_case(R, "near-by-id-after-report", "The host reports the smuggler beside the player at tick 50: the near "
             "on it fires that tick (since 0.12.0).", "running-quests",
             meet(near, [{"tick": 50, "ev": "npc_move", "npc": "smuggler", "x": 1000, "y": 1050}]),
             lambda o: met(o) == [50])
    run_case(R, "near-by-id-re-centres", "The smuggler is reported far away, then beside the player at tick 80: "
             "the near follows the latest report and fires at 80 (since 0.12.0).", "running-quests",
             meet(near, [{"tick": 10, "ev": "npc_move", "npc": "smuggler", "x": 5000, "y": 5000},
                         {"tick": 80, "ev": "npc_move", "npc": "smuggler", "x": 1050, "y": 1000}]),
             lambda o: met(o) == [80])
    run_case(R, "near-by-id-not-a-quest-spawn", "The quest spawns a smuggler on the player and moves it there: a "
             "near naming the id smuggler does not match the spawn, which only @ref names (since 0.12.0).",
             "running-quests",
             meet(near, [{"tick": 50, "ev": "npc_move", "npc": 0, "x": 1000, "y": 1000}],
                  'on_enter = [ { do = "spawn", npc = "smuggler", at = [1000, 1000], ref = "s" } ]'),
             lambda o: met(o) == [] and [e["index"] for e in evs(o, "action")] == [0])
    run_case(R, "near-by-id-hp-gives-no-position", "The host reports only the smuggler's health, with the "
             "player at 0,0: an npc_hp gives no position, so the near on it never fires (since 0.12.0).",
             "running-quests", meet(near, [{"tick": 50, "ev": "npc_hp", "npc": "smuggler", "hp": 0.5}], at=(0, 0)),
             lambda o: met(o) == [])
    run_case(R, "near-by-id-after-death", "The smuggler is reported far away, then dies by id, then the player "
             "is moved next to the last report: a death by id leaves the position, so the near fires (since 0.12.0).",
             "running-quests",
             {**meet(near, [{"tick": 10, "ev": "npc_move", "npc": "smuggler", "x": 3000, "y": 3000},
                            {"tick": 20, "ev": "npc_death", "npc": "smuggler"},
                            {"tick": 30, "ev": "kill", "pid": 1, "npc": "smuggler"}]),
              "players": [track(1, [(0, 1000, 1000), (89, 1000, 1000), (90, 3000, 3050)])]},
             lambda o: met(o) == [90])
    run_case(R, "npc-hp-by-id-crosses-below", "The host reports the smuggler's health by id, 0.6 then 0.4: the "
             "second crosses an npc_hp below 0.5 on the smuggler (since 0.12.0).", "running-quests",
             meet('on = "npc_hp", npc = "smuggler", below = 0.5',
                  [{"tick": 50, "ev": "npc_hp", "npc": "smuggler", "hp": 0.6},
                   {"tick": 60, "ev": "npc_hp", "npc": "smuggler", "hp": 0.4}]),
             lambda o: met(o) == [60])
    run_case(R, "npc-hp-by-id-is-kept", "The smuggler's health by id is reported as 0.4, then 0.3, against an "
             "npc_hp below 0.5 counted twice: health starts at 1 and is kept, so only the first report crosses "
             "(since 0.12.0).", "running-quests",
             meet('on = "npc_hp", npc = "smuggler", below = 0.5, count = 2',
                  [{"tick": 50, "ev": "npc_hp", "npc": "smuggler", "hp": 0.4},
                   {"tick": 60, "ev": "npc_hp", "npc": "smuggler", "hp": 0.3}]),
             lambda o: [(e["tick"], e["count"]) for e in evs(o, "goal") if e["goal"] == "g"] == [(50, 1)])
    above = 'on = "npc_hp", npc = "smuggler", above = 0.25'
    run_case(R, "npc-hp-by-id-kept-through-death", "The smuggler's health by id is reported as 0.4, then it dies "
             "by id, then 0.3: a death by id leaves the kept 0.4, so nothing rises above 0.25 (since 0.12.0).",
             "running-quests",
             meet(above, [{"tick": 50, "ev": "npc_hp", "npc": "smuggler", "hp": 0.4},
                          {"tick": 55, "ev": "npc_death", "npc": "smuggler"},
                          {"tick": 60, "ev": "npc_hp", "npc": "smuggler", "hp": 0.3}]),
             lambda o: met(o) == [])
    run_case(R, "npc-hp-by-id-not-reset-by-death", "The smuggler's health by id is reported as 0.2, then it dies "
             "by id, then 0.1, against an npc_hp below 0.25 counted twice: a death by id does not reset the kept "
             "0.2 to 1, so only the first report crosses (since 0.12.0).", "running-quests",
             meet('on = "npc_hp", npc = "smuggler", below = 0.25, count = 2',
                  [{"tick": 50, "ev": "npc_hp", "npc": "smuggler", "hp": 0.2},
                   {"tick": 55, "ev": "npc_death", "npc": "smuggler"},
                   {"tick": 60, "ev": "npc_hp", "npc": "smuggler", "hp": 0.1}]),
             lambda o: [(e["tick"], e["count"]) for e in evs(o, "goal") if e["goal"] == "g"] == [(50, 1)])
    run_case(R, "npc-hp-by-id-apart-from-a-spawn", "A quest's smuggler spawn drops to 0.1, then the smuggler's "
             "health by id is reported as 0.4: the id's kept health is apart from the spawn's, 1 before, so "
             "nothing rises above 0.25 (since 0.12.0).", "running-quests",
             meet(above, [{"tick": 50, "ev": "npc_hp", "npc": 0, "hp": 0.1},
                          {"tick": 60, "ev": "npc_hp", "npc": "smuggler", "hp": 0.4}],
                  'on_enter = [ { do = "spawn", npc = "smuggler", at = [3000, 3000], ref = "s" } ]'),
             lambda o: met(o) == [] and [e["index"] for e in evs(o, "action")] == [0])
    # 0.12.0: a kill is also the NPC's death, in the same tick
    boss = ('on_enter = [ { do = "spawn", npc = "smuggler", at = [3000, 3000], ref = "b" } ]\n'
            'rules = [ { on = "npc_death", npc = "@b", do = [ { do = "signal", name = "fell" } ] } ]')
    both = 'on = "kill", npc = "@b" }, { id = "h", on = "signal", name = "fell"'
    trail = lambda o: [(e["tick"], e["goal"], e["pid"]) for e in evs(o, "goal")]
    run_case(R, "kill-is-also-a-death", "A player kills the quest's spawn: the kill credits them toward the kill "
             "goal, and is the spawn's death in the same tick, so the npc_death rule signals too (since 0.12.0).",
             "running-quests", meet(both, [{"tick": 40, "ev": "kill", "pid": 1, "npc": 0}], boss),
             lambda o: trail(o) == [(40, "g", 1), (41, "h", None)] and [e["tick"] for e in evs(o, "complete")] == [41])
    run_case(R, "kill-then-death-is-one-death", "A kill, then an npc_death on the same spawn: the kill was its death, "
             "so the npc_death does nothing and the rule signals once; a goal of two kills keeps the attempt "
             "running (since 0.12.0).", "running-quests",
             meet('on = "kill", npc = "@b", count = 2',
                  [{"tick": 40, "ev": "kill", "pid": 1, "npc": 0}, {"tick": 50, "ev": "npc_death", "npc": 0}], boss),
             lambda o: [e["tick"] for e in evs(o, "action") if e["do"] == "signal"] == [40])
    run_case(R, "kill-ending-a-stage-still-fires-death-rule", "A kill that meets the stage's only goal: the "
             "entry is one event, and rules see it before goals, so the npc_death rule signals before the kill "
             "goal ends the stage (since 0.12.0).", "running-quests",
             meet('on = "kill", npc = "@b"', [{"tick": 40, "ev": "kill", "pid": 1, "npc": 0}], boss),
             lambda o: [e["tick"] for e in evs(o, "action") if e["do"] == "signal"] == [40]
             and trail(o) == [(40, "g", 1)] and [e["tick"] for e in evs(o, "complete")] == [40])
    run_case(R, "death-goal-ending-a-stage-still-credits-the-kill", "A kill on the spawn meets the npc_death goal "
             "that ends the stage: the entry is one event, so the kill rule's XP and the kill goal still credit the "
             "killer, and the death credits no one (since 0.12.0).", "running-quests",
             meet('on = "npc_death", npc = "@b" }, { id = "k", on = "kill", npc = "@b"',
                  [{"tick": 40, "ev": "kill", "pid": 1, "npc": 0}],
                  'need = "any"\n'
                  'on_enter = [ { do = "spawn", npc = "smuggler", at = [3000, 3000], ref = "b" } ]\n'
                  'rules = [ { on = "kill", npc = "@b", do = [ { do = "give_xp", amount = 50 } ] } ]'),
             lambda o: trail(o) == [(40, "g", None), (40, "k", 1)] and [e["tick"] for e in evs(o, "complete")] == [40]
             and [p["xp"] for p in o["players"]] == [50])
    goto = MEET.replace("SPAWN", 'on_enter = [ { do = "spawn", npc = "smuggler", at = [3000, 3000], ref = "b" } ]\n'
                        'rules = [ { on = "npc_death", npc = "@b", do = [ { do = "stage", to = "two" } ] } ]'
                        ).replace("GOAL", 'on = "kill", npc = "@b"') + '''
[[stage]]
id = "two"
goals = [ { id = "t", on = "signal", name = "never" } ]
'''
    run_case(R, "death-rule-stage-change-skips-the-kill-goal", "A kill on the spawn meets a rule on its death that "
             "changes the stage: the rule comes before the goals, so the kill goal in that stage never sees the "
             "event and is not met (since 0.12.0).", "running-quests",
             meet("", [{"tick": 40, "ev": "kill", "pid": 1, "npc": 0}]) | {
                 "files": quest_only(goto, path="server/quests/meet.quest.toml")},
             lambda o: trail(o) == [] and [(e["tick"], e["stage"]) for e in evs(o, "stage")] == [(0, "one"), (40, "two")])
    order = MEET.replace("SPAWN", 'on_enter = [ { do = "spawn", npc = "smuggler", at = [3000, 3000], ref = "b" } ]\n'
                         'rules = [ { on = "kill", npc = "@b", do = [ { do = "stage", to = "two" } ] }, '
                         '{ on = "npc_death", npc = "@b", do = [ { do = "give_xp", amount = 50 } ] } ]'
                         ).replace("GOAL", 'on = "signal", name = "never"') + '''
[[stage]]
id = "two"
goals = [ { id = "t", on = "signal", name = "never" } ]
'''
    run_case(R, "kill-rule-stage-change-skips-a-later-death-rule", "A kill on the spawn: the stage's first rule, "
             "on the kill, changes the stage, so the second, on the death, never sees the one event and gives no "
             "XP (since 0.12.0).", "running-quests",
             meet("", [{"tick": 40, "ev": "kill", "pid": 1, "npc": 0}]) | {
                 "files": quest_only(order, path="server/quests/meet.quest.toml")},
             lambda o: [(e["tick"], e["stage"]) for e in evs(o, "stage")] == [(0, "one"), (40, "two")]
             and [p["xp"] for p in o["players"]] == [0])
    hunt = '''format = 1
id = "hunt"
name = "The Hunt"
auto_join = true
start = { on = "npc_death", npc = "smuggler" }
[[stage]]
id = "one"
goals = [ { id = "t", on = "signal", name = "never" } ]
'''
    run_case(R, "kill-starts-a-death-quest-for-everyone", "Player 1 kills the smuggler by id: as a death, it has "
             "no player, so an auto_join quest started by the smuggler's death starts for both present players "
             "(since 0.12.0).", "running-quests",
             {"files": quest_only(hunt, path="server/quests/hunt.quest.toml"),
              "players": [track(1, [(0, 1000, 1000)]), track(2, [(0, 2000, 2000)])], "ticks": 100,
              "script": [{"tick": 40, "ev": "kill", "pid": 1, "npc": "smuggler"}]},
             lambda o: sorted(e["pids"][0] for e in evs(o, "start")) == [1, 2])
    run_case(R, "death-then-kill-gives-no-credit", "The spawn dies with no killer, then a kill names it: the death "
             "signals, and the later kill is a second death and credits no one (as since 0.11.0).", "running-quests",
             meet(both, [{"tick": 40, "ev": "npc_death", "npc": 0}, {"tick": 50, "ev": "kill", "pid": 1, "npc": 0}],
                  boss),
             lambda o: trail(o) == [(41, "h", None)] and evs(o, "complete") == [])
    # 0.13.0: an NPC id is dead after a death, and a second one does nothing until a report brings it back
    fell = 'rules = [ { on = "npc_death", npc = "smuggler", do = [ { do = "signal", name = "fell" } ] } ]'
    deaths = lambda o: [e["tick"] for e in evs(o, "action") if e["do"] == "signal"]
    never = 'on = "signal", name = "never"'
    run_case(R, "id-kill-then-death-is-one-death", "A kill on the smuggler by id, then an npc_death for it: the "
             "kill was its death, so the npc_death does nothing and the death rule signals once (since 0.13.0).",
             "running-quests", meet(never, [{"tick": 40, "ev": "kill", "pid": 1, "npc": "smuggler"},
                                            {"tick": 50, "ev": "npc_death", "npc": "smuggler"}], fell),
             lambda o: deaths(o) == [40])
    run_case(R, "id-hp-0-does-not-bring-it-back", "A kill on the smuggler by id, an npc_hp of 0 for it and an "
             "npc_death, in one tick: health 0 leaves it dead, so the npc_death does nothing (since 0.13.0).",
             "running-quests", meet(never, [{"tick": 40, "ev": "kill", "pid": 1, "npc": "smuggler"},
                                            {"tick": 40, "ev": "npc_hp", "npc": "smuggler", "hp": 0},
                                            {"tick": 40, "ev": "npc_death", "npc": "smuggler"}], fell),
             lambda o: deaths(o) == [40])
    run_case(R, "id-move-brings-it-back", "The smuggler dies by id, the host moves it, then a player kills it: the "
             "move brought it back, so the kill is a second death (since 0.13.0).", "running-quests",
             meet(never, [{"tick": 40, "ev": "npc_death", "npc": "smuggler"},
                          {"tick": 50, "ev": "npc_move", "npc": "smuggler", "x": 0, "y": 0},
                          {"tick": 60, "ev": "kill", "pid": 1, "npc": "smuggler"}], fell),
             lambda o: deaths(o) == [40, 60])
    run_case(R, "id-hp-brings-it-back", "The smuggler dies by id, the host reports its health as 0.5, then a "
             "player kills it: health above 0 brought it back, so the kill is a second death (since 0.13.0).",
             "running-quests",
             meet(never, [{"tick": 40, "ev": "npc_death", "npc": "smuggler"},
                          {"tick": 50, "ev": "npc_hp", "npc": "smuggler", "hp": 0.5},
                          {"tick": 60, "ev": "kill", "pid": 1, "npc": "smuggler"}], fell),
             lambda o: deaths(o) == [40, 60])
    run_case(R, "id-revival-then-kill-in-one-tick", "The smuggler dies by id; later, in one tick, the host "
             "reports its health as 0.5 and a player kills it: entries apply in input order, so the report brings "
             "it back and the kill is a second death (since 0.13.0).", "running-quests",
             meet(never, [{"tick": 40, "ev": "npc_death", "npc": "smuggler"},
                          {"tick": 50, "ev": "npc_hp", "npc": "smuggler", "hp": 0.5},
                          {"tick": 50, "ev": "kill", "pid": 1, "npc": "smuggler"}], fell),
             lambda o: deaths(o) == [40, 50])
    run_case(R, "id-death-then-revival-in-one-tick", "In one tick a player kills the smuggler by id and the host "
             "then reports its health as 0.5: entries apply in input order, so it ends the tick alive and a later "
             "npc_death is a second death (since 0.13.0).", "running-quests",
             meet(never, [{"tick": 40, "ev": "kill", "pid": 1, "npc": "smuggler"},
                          {"tick": 40, "ev": "npc_hp", "npc": "smuggler", "hp": 0.5},
                          {"tick": 50, "ev": "npc_death", "npc": "smuggler"}], fell),
             lambda o: deaths(o) == [40, 50])
    run_case(R, "id-hp-0-is-not-a-death", "The host reports the smuggler's health as 0 by id, with no report "
             "before, then an npc_death: health 0 is not a death, so the npc_death is its first and the death "
             "rule signals (since 0.13.0).", "running-quests",
             meet(never, [{"tick": 40, "ev": "npc_hp", "npc": "smuggler", "hp": 0},
                          {"tick": 50, "ev": "npc_death", "npc": "smuggler"}], fell),
             lambda o: deaths(o) == [50])
    run_case(R, "other-id-death-is-never-a-second-death", "Two kills name an NPC id the pack does not have: the "
             "run keeps no state for it, so the second kill still counts toward a kill goal of two (since 0.13.0).",
             "running-quests",
             meet('on = "kill", count = 2', [{"tick": 40, "ev": "kill", "pid": 1, "npc": "ghost"},
                                             {"tick": 50, "ev": "kill", "pid": 1, "npc": "ghost"}]),
             lambda o: [(e["tick"], e["count"]) for e in evs(o, "goal") if e["goal"] == "g"] == [(40, 1), (50, 2)])
    run_case(R, "id-kill-leaves-the-position", "The smuggler is reported far away, then a player kills it by id, "
             "then the player is moved next to the report: a kill, its first death, leaves the position, so the "
             "near fires (since 0.13.0).", "running-quests",
             {**meet(near, [{"tick": 10, "ev": "npc_move", "npc": "smuggler", "x": 3000, "y": 3000},
                            {"tick": 20, "ev": "kill", "pid": 1, "npc": "smuggler"}]),
              "players": [track(1, [(0, 1000, 1000), (89, 1000, 1000), (90, 3000, 3050)])]},
             lambda o: met(o) == [90])
    run_case(R, "only-a-kill-is-a-death", "An attach entry carrying npc and a _death member: only a kill is also "
             "a death, whatever members an entry carries, so the death rule does not signal (since 0.13.0).",
             "running-quests",
             meet(never, [{"tick": 40, "ev": "attach", "pid": 1, "npc": "smuggler", "_death": True}], fell),
             lambda o: deaths(o) == [])
    # 0.20.0: several NPCs of one id, told apart by instance
    def ins(tick, ev, n, **kw):
        return {"tick": tick, "ev": ev, "npc": "smuggler", "instance": n, **kw}
    goals = lambda o: [(e["tick"], e["count"]) for e in evs(o, "goal") if e["goal"] == "g"]
    below2 = 'on = "npc_hp", npc = "smuggler", below = 0.5, count = 2'
    run_case(R, "instance-hp-lowest-living", "Two smugglers by instance: 1 at 0.9, 2 at 0.4, 1 at 0.8, then 1 at "
             "0.3. The id's health is the lowest of its living instances, 0.9, 0.4, 0.4 and 0.3, so the npc_hp "
             "below 0.5 crosses once, at 50; without instance the reports would cross it twice, and the highest "
             "would cross only at 70 (since 0.20.0).", "running-quests",
             meet(below2, [ins(40, "npc_hp", 1, hp=0.9), ins(50, "npc_hp", 2, hp=0.4), ins(60, "npc_hp", 1, hp=0.8),
                           ins(70, "npc_hp", 1, hp=0.3)]),
             lambda o: goals(o) == [(50, 1)])
    run_case(R, "instance-hp-after-a-death", "Smuggler 1 is reported at 0.4, then dies, then smuggler 2 at 0.45: "
             "with 1 dead and 2 not yet reported the id reads 1, so 2's report crosses below 0.5 again "
             "(since 0.20.0).", "running-quests",
             meet(below2, [ins(50, "npc_hp", 1, hp=0.4), ins(55, "npc_death", 1), ins(60, "npc_hp", 2, hp=0.45)]),
             lambda o: goals(o) == [(50, 1), (60, 2)])
    run_case(R, "instance-near-any", "Smuggler 1 is reported far away and smuggler 2 beside the player at tick "
             "50: a near on the id is near any of its living instances, so it fires at 50 (since 0.20.0).",
             "running-quests",
             meet(near, [ins(10, "npc_move", 1, x=5000, y=5000), ins(50, "npc_move", 2, x=1000, y=1050)]),
             lambda o: met(o) == [50])
    run_case(R, "instance-near-not-a-dead-one", "Smuggler 1 is reported at 3000,3000, then dies, then the player "
             "is moved there: a dead instance is no centre, so the near never fires; without instance it would "
             "(since 0.20.0).", "running-quests",
             {**meet(near, [ins(10, "npc_move", 1, x=3000, y=3000), ins(20, "npc_death", 1)]),
              "players": [track(1, [(0, 1000, 1000), (89, 1000, 1000), (90, 3000, 3050)])]},
             lambda o: met(o) == [])
    run_case(R, "instance-deaths-each-count", "Smuggler 1 dies, smuggler 2 is killed, 1 dies again with no report "
             "between (nothing), then 1 is moved and killed: each instance's death counts once, so the death rule "
             "signals at 40, 50 and 80 (since 0.20.0).", "running-quests",
             meet(never, [ins(40, "npc_death", 1), ins(50, "kill", 2, pid=1), ins(60, "npc_death", 1),
                          ins(70, "npc_move", 1, x=0, y=0), ins(80, "kill", 1, pid=1)], fell),
             lambda o: deaths(o) == [40, 50, 80])
    run_case(R, "instance-mixed-plain-after-does-nothing", "An npc_death for the smuggler without instance, then "
             "one with instance 1, then a move and an npc_death without: the first entry with instance ends the "
             "reading of the id as one NPC, so the later entries without it do nothing (since 0.20.0).",
             "running-quests",
             meet(never, [{"tick": 30, "ev": "npc_death", "npc": "smuggler"}, ins(40, "npc_death", 1),
                          {"tick": 50, "ev": "npc_move", "npc": "smuggler", "x": 0, "y": 0},
                          {"tick": 60, "ev": "npc_death", "npc": "smuggler"}], fell),
             lambda o: deaths(o) == [30, 40])
    run_case(R, "no-instance-move-before-each-death", "Two smugglers without instance, as the page advises a "
             "host: each death follows a move with that NPC's position, which brings the id back, so both deaths "
             "count (since 0.20.0).", "running-quests",
             meet(never, [{"tick": 39, "ev": "npc_move", "npc": "smuggler", "x": 10, "y": 10},
                          {"tick": 40, "ev": "npc_death", "npc": "smuggler"},
                          {"tick": 49, "ev": "npc_move", "npc": "smuggler", "x": 20, "y": 20},
                          {"tick": 50, "ev": "npc_death", "npc": "smuggler"}], fell),
             lambda o: deaths(o) == [40, 50])
    run_case(R, "instance-revived-by-move-starts-fresh", "Smuggler 1 is reported at 0.4, dies, is moved back, "
             "then reported at 0.45: brought back by the move it starts at full health, so the id goes from 1 to "
             "0.45 and crosses below 0.5 a second time (since 0.20.0).", "running-quests",
             meet(below2, [ins(40, "npc_hp", 1, hp=0.4), ins(45, "npc_death", 1), ins(50, "npc_move", 1, x=0, y=0),
                           ins(60, "npc_hp", 1, hp=0.45)]),
             lambda o: goals(o) == [(40, 1), (60, 2)])
    run_case(R, "instance-revived-by-hp-has-no-position", "Smuggler 1 is reported at 3000,3000, dies, and is "
             "brought back by an npc_hp of 0.5; then the player is moved there: brought back it starts with no "
             "position, so the near never fires (since 0.20.0).", "running-quests",
             {**meet(near, [ins(10, "npc_move", 1, x=3000, y=3000), ins(20, "npc_death", 1),
                            ins(30, "npc_hp", 1, hp=0.5)]),
              "players": [track(1, [(0, 1000, 1000), (89, 1000, 1000), (90, 3000, 3050)])]},
             lambda o: met(o) == [])
    run_case(R, "instance-one-death-three-entries", "In one tick a player kills smuggler 1, the host reports its "
             "health as 0, then an npc_death for it: one death, so the death rule signals once (since 0.20.0).",
             "running-quests",
             meet(never, [ins(40, "kill", 1, pid=1), ins(40, "npc_hp", 1, hp=0), ins(40, "npc_death", 1)], fell),
             lambda o: deaths(o) == [40])
    run_case(R, "instance-lowest-dies-no-crossing", "Smuggler 1 at 0.4 and 2 at 0.8; 1 dies, and the id's health "
             "rises to 0.8 with no npc_hp crossing; then 2 at 0.6: no crossing either way (since 0.20.0).",
             "running-quests",
             meet('on = "npc_hp", npc = "smuggler", above = 0.5',
                  [ins(40, "npc_hp", 1, hp=0.4), ins(45, "npc_hp", 2, hp=0.8), ins(50, "npc_death", 1),
                   ins(60, "npc_hp", 2, hp=0.6)]),
             lambda o: met(o) == [])
    run_case(R, "instance-mixed-drops-plain-position", "The smuggler is moved without instance to 3000,3000, then "
             "smuggler 1 is reported at 0.9; then the player is moved there: the position reported without "
             "instance is no longer read, so the near never fires (since 0.20.0).", "running-quests",
             {**meet(near, [{"tick": 10, "ev": "npc_move", "npc": "smuggler", "x": 3000, "y": 3000},
                            ins(20, "npc_hp", 1, hp=0.9)]),
              "players": [track(1, [(0, 1000, 1000), (89, 1000, 1000), (90, 3000, 3050)])]},
             lambda o: met(o) == [])
    run_case(R, "instance-mixed-drops-plain-health", "The smuggler's health without instance is 0.3, then "
             "smuggler 1 is reported at 0.4: the health without instance is no longer read, so the id goes from "
             "1 to 0.4 and crosses below 0.5 again (since 0.20.0).", "running-quests",
             meet(below2, [{"tick": 10, "ev": "npc_hp", "npc": "smuggler", "hp": 0.3}, ins(20, "npc_hp", 1, hp=0.4)]),
             lambda o: goals(o) == [(10, 1), (20, 2)])
    run_case(R, "instance-mixed-phase-still-works", "Once the smuggler is read by instance, an npc_phase entry "
             "naming it, which takes no instance, still fires an npc_phase trigger on it (since 0.20.0).",
             "running-quests",
             meet('on = "npc_phase", npc = "smuggler", phase = "two"',
                  [ins(20, "npc_hp", 1, hp=0.9), {"tick": 30, "ev": "npc_phase", "npc": "smuggler", "phase": "two"}]),
             lambda o: met(o) == [30])
    # 0.24.0: npc_gone, an NPC removed without dying
    def gone(tick, n=None):
        e = {"tick": tick, "ev": "npc_gone", "npc": "smuggler"}
        return e if n is None else dict(e, instance=n)
    far = [track(1, [(0, 1000, 1000), (89, 1000, 1000), (90, 3000, 3050)])]
    run_case(R, "gone-instance-hp-reads-the-others", "Smuggler 1 at 0.4 and 2 at 0.8; 1 is gone (despawned), and "
             "the id's health rises to 0.8, the lowest of the others, crossing nothing; then 2 at 0.45 crosses "
             "below 0.5 a second time. Without the npc_gone, 1's 0.4 would still pin the id (since 0.24.0).",
             "triggers",
             meet(below2, [ins(40, "npc_hp", 1, hp=0.4), ins(45, "npc_hp", 2, hp=0.8), gone(50, 1),
                           ins(60, "npc_hp", 2, hp=0.45)]),
             lambda o: goals(o) == [(40, 1), (60, 2)])
    run_case(R, "gone-instance-hp-reads-1", "Smuggler 1 at 0.4, then gone: with no other living instance the id "
             "reads 1, so smuggler 2 at 0.45 crosses below 0.5 again (since 0.24.0).", "triggers",
             meet(below2, [ins(40, "npc_hp", 1, hp=0.4), gone(50, 1), ins(60, "npc_hp", 2, hp=0.45)]),
             lambda o: goals(o) == [(40, 1), (60, 2)])
    run_case(R, "gone-instance-no-centre", "Smuggler 1 is reported at 3000,3000, then gone; then the player is "
             "moved there: a gone instance is no centre, so the near never fires (since 0.24.0).", "triggers",
             {**meet(near, [ins(10, "npc_move", 1, x=3000, y=3000), gone(20, 1)]), "players": far},
             lambda o: met(o) == [])
    run_case(R, "gone-instance-others-still-centres", "Smuggler 1 at 3000,3000 and 2 at 5000,5000; 2 is gone; "
             "then the player is moved beside 1: the near fires at 90, on the living instance (since 0.24.0).",
             "triggers",
             {**meet(near, [ins(10, "npc_move", 1, x=3000, y=3000), ins(15, "npc_move", 2, x=5000, y=5000),
                            gone(20, 2)]), "players": far},
             lambda o: met(o) == [90])
    run_case(R, "gone-instance-counts-no-death", "Smuggler 1 is gone, then an npc_death for it, then it is moved "
             "back and dies: npc_gone counts no death, the npc_death after it does nothing, as for a dead "
             "instance, and the death after the move counts, so the death rule signals only at 70 (since 0.24.0).",
             "triggers",
             meet(never, [gone(40, 1), ins(50, "npc_death", 1), ins(60, "npc_move", 1, x=0, y=0),
                          ins(70, "npc_death", 1)], fell),
             lambda o: deaths(o) == [70])
    run_case(R, "gone-meets-no-kill-goal", "A kill goal on the smuggler, and only npc_gone entries, one with "
             "instance and one without: neither is a kill, so the goal is not met (since 0.24.0).", "triggers",
             meet('on = "kill", npc = "smuggler"', [gone(40, 1), {"tick": 50, "ev": "npc_gone", "npc": "rift-spawn"}]),
             lambda o: met(o) == [])
    run_case(R, "gone-instance-back-afresh", "Smuggler 1 at 0.4, gone, moved back, then at 0.45: brought back by "
             "the move it starts afresh at 1, so the id goes from 1 to 0.45 and crosses below 0.5 a second time "
             "(since 0.24.0).", "triggers",
             meet(below2, [ins(40, "npc_hp", 1, hp=0.4), gone(45, 1), ins(50, "npc_move", 1, x=0, y=0),
                           ins(60, "npc_hp", 1, hp=0.45)]),
             lambda o: goals(o) == [(40, 1), (60, 2)])
    run_case(R, "gone-plain-no-centre", "The smuggler, read as one NPC, is reported at 3000,3000, then gone; then "
             "the player is moved there: its position is no longer read, so the near never fires; a kill keeps "
             "the position, npc_gone does not (since 0.24.0).", "triggers",
             {**meet(near, [{"tick": 10, "ev": "npc_move", "npc": "smuggler", "x": 3000, "y": 3000}, gone(20)]),
              "players": far},
             lambda o: met(o) == [])
    run_case(R, "gone-plain-health-back-to-1", "The smuggler's health is 0.3, then it is gone, then 0.4: its "
             "health went back to 1, so 0.4 crosses below 0.5 a second time; without the npc_gone 0.3 to 0.4 "
             "crosses nothing (since 0.24.0).", "triggers",
             meet(below2, [{"tick": 10, "ev": "npc_hp", "npc": "smuggler", "hp": 0.3}, gone(20),
                           {"tick": 30, "ev": "npc_hp", "npc": "smuggler", "hp": 0.4}]),
             lambda o: goals(o) == [(10, 1), (30, 2)])
    run_case(R, "gone-plain-counts-no-death", "The smuggler, read as one NPC, is gone, then an npc_death for it, "
             "then a move and an npc_death: npc_gone counts no death and leaves it dead, so the first npc_death "
             "does nothing and the death rule signals only at 70 (since 0.24.0).", "triggers",
             meet(never, [gone(40), {"tick": 50, "ev": "npc_death", "npc": "smuggler"},
                          {"tick": 60, "ev": "npc_move", "npc": "smuggler", "x": 0, "y": 0},
                          {"tick": 70, "ev": "npc_death", "npc": "smuggler"}], fell),
             lambda o: deaths(o) == [70])
    run_case(R, "gone-plain-after-instances-does-nothing", "Smuggler 1 at 0.4, then an npc_gone for the smuggler "
             "without instance: the id is read by instances, so it does nothing, and 1 at 0.45 crosses nothing "
             "(since 0.24.0).", "triggers",
             meet(below2, [ins(40, "npc_hp", 1, hp=0.4), gone(50), ins(60, "npc_hp", 1, hp=0.45)]),
             lambda o: goals(o) == [(40, 1)])
    # 0.24.1: more npc_gone cases
    run_case(R, "gone-unknown-id-does-nothing", "The smuggler is reported at 3000,3000; then an npc_gone naming "
             "an id the pack does not have, and one with instance naming it; then the player is moved there. "
             "Neither is bad_input and both do nothing, so the smuggler's position is still read and the near "
             "fires at 90 (since 0.24.0; reordered in 0.26.0 so that the position comes first).", "triggers",
             {**meet(near, [{"tick": 10, "ev": "npc_move", "npc": "smuggler", "x": 3000, "y": 3000},
                            {"tick": 20, "ev": "npc_gone", "npc": "ghost"},
                            {"tick": 30, "ev": "npc_gone", "npc": "ghost", "instance": 3}]), "players": far},
             lambda o: met(o) == [90], tags=["negative"])
    run_case(R, "gone-instance-back-by-hp", "Smuggler 1 is reported at 3000,3000 and 0.4, then gone, then "
             "brought back by an npc_hp of 0.45; then the player is moved to 3000,3000: brought back it starts "
             "afresh, with no position, so the near never fires, and its 0.45 crosses below 0.5 a second time, "
             "from 1 (since 0.24.0).", "triggers",
             {**meet('on = "near", npc = "smuggler", radius = 100', [
                 ins(10, "npc_move", 1, x=3000, y=3000), ins(15, "npc_hp", 1, hp=0.4), gone(20, 1),
                 ins(30, "npc_hp", 1, hp=0.45)],
                 'rules = [ { on = "npc_hp", npc = "smuggler", below = 0.5, do = [ { do = "signal", '
                 'name = "fell" } ] } ]'), "players": far},
             lambda o: met(o) == [] and deaths(o) == [15, 30])
    run_case(R, "gone-plain-back-by-hp", "The smuggler, read as one NPC, is gone, then reported at 0.4, then "
             "dies: the npc_hp above 0 brings it back, so the npc_death counts and the death rule signals at 50 "
             "(since 0.24.0).", "triggers",
             meet(never, [gone(30), {"tick": 40, "ev": "npc_hp", "npc": "smuggler", "hp": 0.4},
                          {"tick": 50, "ev": "npc_death", "npc": "smuggler"}], fell),
             lambda o: deaths(o) == [50])
    run_case(R, "gone-instance-kill-does-nothing", "Smuggler 1 is gone, then a player kills it: a gone instance "
             "is not alive, so the kill does nothing and a kill goal on the smuggler is not met; smuggler 2's kill "
             "then meets it (since 0.24.0).", "triggers",
             meet('on = "kill", npc = "smuggler"', [ins(10, "npc_move", 1, x=0, y=0), gone(20, 1),
                                                    ins(30, "kill", 1, pid=1), ins(40, "kill", 2, pid=1)]),
             lambda o: met(o) == [40])
    run_case(R, "gone-plain-kill-does-nothing", "The smuggler, read as one NPC, is moved, gone, then killed: the "
             "gone id is dead, so the kill does nothing and a kill goal on it is not met (since 0.24.0).",
             "triggers",
             meet('on = "kill", npc = "smuggler"', [{"tick": 10, "ev": "npc_move", "npc": "smuggler", "x": 0, "y": 0},
                                                    gone(20), {"tick": 30, "ev": "kill", "pid": 1,
                                                               "npc": "smuggler"}]),
             lambda o: met(o) == [])
    run_case(R, "gone-spawn-index-does-nothing", "The raider escort spawned (index 0) lives on after escort "
             "completes; an npc_gone naming index 0 does nothing, the quest's despawn takes spawns away, so a "
             "later kill on it still counts toward cull's kill goal (since 0.24.0).", "triggers",
             leftover('on = "kill", npc = "rift-spawn"') | {"script": [
                 {"tick": 0, "ev": "attach", "pid": 1}, {"tick": 150, "ev": "npc_gone", "npc": 0},
                 {"tick": 160, "ev": "npc_gone", "npc": 7}, {"tick": 200, "ev": "kill", "pid": 1, "npc": 0}]},
             lambda o: done(o, "cull") == [200])
    for cid, entry, what in (
            ("instance-on-a-talk", {"tick": 5, "ev": "talk", "pid": 1, "npc": "smuggler", "node": "n",
                                    "instance": 1}, "instance on a talk entry"),
            ("instance-with-an-index", {"tick": 5, "ev": "npc_death", "npc": 0, "instance": 1},
             "instance on an entry naming a spawn's index"),
            ("instance-negative", ins(5, "npc_death", -1), "an instance below 0"),
            ("instance-too-big", ins(5, "npc_death", 2147483648), "an instance above 2147483647"),
            ("instance-text", ins(5, "npc_death", "1"), "an instance given as text")):
        bad_run_case(R, cid, f"{what} is refused (since 0.20.0).", "errors", meet(never, [entry], fell))
    for cid, entry, what in (
            ("gone-instance-with-an-index", {"tick": 5, "ev": "npc_gone", "npc": 0, "instance": 1},
             "instance on an npc_gone entry naming a spawn's index"),
            ("gone-without-npc", {"tick": 5, "ev": "npc_gone"}, "an npc_gone entry without npc")):
        bad_run_case(R, cid, f"{what} is refused (since 0.24.0).", "errors", meet(never, [entry], fell))
    # npc_gone with instance at its ends runs (an id the pack lacks: gone-unknown-id-does-nothing)
    assert "error" not in run_quest(meet(never, [ins(5, "npc_gone", 0), ins(6, "npc_gone", 2147483647)], fell))
    # instance at its ends, 0 and 2147483647, runs
    assert "error" not in run_quest(meet(never, [ins(5, "npc_death", 0), ins(6, "kill", 2147483647, pid=1)], fell))
    # the same members, each of the right form, run
    assert "error" not in run_quest(corner | {"players": [bad_player | {
        "level": 2, "xp": 0, "credits": 5, "looks": ["shiny"], "banners": [], "wearing": "still"}], "script": [
        {"tick": 5, "ev": "kill", "pid": 1, "npc": "warden"}, {"tick": 5, "ev": "ship_change", "pid": 1, "ship": 8},
        {"tick": 5, "ev": "npc_hp", "npc": 0, "hp": 0.5}, {"tick": 5, "ev": "flag_pickup", "pid": 1, "flag": 0}]})
    # 0.10.0: an entry naming an NPC index the run has not made does nothing, though a rule with no npc
    # filter would take it; the same kill naming an NPC by its id starts the quest
    hunt = {"files": quest_only(HUNT, path="server/quests/hunt.quest.toml"), "ticks": 20,
            "players": [track(1, [(0, 900, 1100)])]}
    assert evs(run_quest(hunt | {"script": [{"tick": 5, "ev": "kill", "pid": 1, "npc": "drone"}]}), "start")
    run_case(R, "input-script-npc-never-made", "A kill naming an NPC index the run has not made does nothing, "
             "though the quest starts on any kill: the run is as without it (since 0.10.0).", "running-quests",
             hunt | {"script": [{"tick": 5, "ev": "kill", "pid": 1, "npc": 7}]},
             lambda o, a=run_quest(hunt | {"script": []}): o == a)
    # an entry whose ev does not list npc runs whatever its npc; a kill naming an id the pack does not have
    # matches a trigger with no npc filter
    ghost = [{"tick": 5, "ev": "kill", "pid": 1, "npc": "ghost"}, {"tick": 8, "ev": "leave_arena", "pid": 1}]
    run_case(R, "input-script-npc-not-listed", "A kill naming an NPC id the pack does not have starts a quest "
             "that starts on any kill; a leave_arena with an npc member its ev does not list drops the player as "
             "one without it (since 0.10.0).", "running-quests",
             hunt | {"script": [ghost[0], ghost[1] | {"npc": 7}]},
             lambda o, a=run_quest(hunt | {"script": ghost}): o == a and evs(o, "start") and evs(o, "leave", why="left"))
    dance = {"files": QUEST_FILES, "clock": 0}
    run_case(R, "dance-with-the-warden", "Vesper enters its Lantern phase: every pilot present is enrolled; one is "
             "hit and fails silently, the other reaches the Frenzy phase untouched and earns the title.",
             "running-quests", dict(dance, players=[pl(1, 100, 100), pl(2, 200, 100)], script=[
                 {"tick": 10, "ev": "npc_phase", "npc": "vesper", "phase": "lantern"},
                 {"tick": 50, "ev": "hit_taken", "pid": 1},
                 {"tick": 90, "ev": "npc_phase", "npc": "vesper", "phase": "frenzy"}], ticks=100),
             lambda o: len(evs(o, "start")) == 2 and evs(o, "fail", pids=[1]) and evs(o, "grant", pid=2))
    contraband = {"files": QUEST_FILES, "clock": 0}
    run_case(R, "contraband-to-the-buyer", "The crate carried to the buyer: the smugglers' side.", "running-quests",
             dict(contraband, players=[track(1, [(0, 2000, 2100), (100, 2000, 2000), (300, 2000, 600)])], script=[
                 {"tick": 5, "ev": "talk", "pid": 1, "npc": "smuggler", "node": "job"},
                 {"tick": 100, "ev": "ball_carry", "pid": 1, "ball": 0}], ticks=320),
             lambda o: [e["stage"] for e in evs(o, "stage")] == ["pickup", "run", "smugglers"])
    run_case(R, "contraband-to-the-dock", "The crate handed to the harbourmaster: a branch to the dock's side, "
             "and a second start is refused because it repeats never.", "running-quests",
             dict(contraband, players=[track(1, [(0, 2000, 2100), (100, 2000, 2000), (200, 2000, 1500)])], script=[
                 {"tick": 5, "ev": "talk", "pid": 1, "npc": "smuggler", "node": "job"},
                 {"tick": 100, "ev": "ball_carry", "pid": 1, "ball": 0},
                 {"tick": 150, "ev": "talk", "pid": 1, "npc": "harbourmaster", "node": "crate_offer"},
                 {"tick": 160, "ev": "choice", "pid": 1, "npc": "harbourmaster", "node": "crate_offer", "option": 0},
                 {"tick": 200, "ev": "talk", "pid": 1, "npc": "smuggler", "node": "job"}], ticks=220),
             lambda o: [e["stage"] for e in evs(o, "stage")] == ["pickup", "run", "choice", "dock"]
             and evs(o, "refused", why="repeat"))
    surge = {"files": QUEST_FILES, "clock": 0, "seed": 4}
    four = [pl(1, 9000, 3000), pl(2, 10000, 4000), pl(3, 11000, 3000), pl(4, 400, 400)]
    from quest_run import World
    t0 = World(dict(surge, players=four, ticks=0)).schedule["rift-surge"]
    run_case(R, "rift-surge-sealed", "The surge starts on its schedule in a region drawn from the seed, nearby "
             "pilots join, waves come every 20 s, and 90 s of holding seal it: the vault flag is set for 10 "
             "minutes, then clears.", "running-quests",
             dict(surge, players=four, ticks=t0 + 9000 + 60000 + 200),
             lambda o: evs(o, "complete") and evs(o, "world", flag="vault_open", set=False))
    run_case(R, "rift-surge-spread", "Nobody is near the rift: the event runs with no participants, and at 240 s "
             "it spreads and fails silently; the spread flag stays set.",
             "running-quests",
             dict(surge, players=[pl(1, 400, 400), pl(2, 500, 400), pl(3, 600, 400), pl(4, 700, 400)],
                  ticks=t0 + 24000 + 10),
             lambda o: evs(o, "fail") and "rift_spread" in o["world"])
    run_case(R, "rift-surge-too-few", "At its scheduled time only 3 pilots are present: requires fails, nothing "
             "starts, and the next time is drawn.", "running-quests",
             dict(surge, players=four[:3], ticks=t0 + 1),
             lambda o: evs(o, "refused", why="requires") and not evs(o, "start"))
    lantern = {"files": dock, "banner_packs": BANNER_PACKS, "clock": 0}
    party = [pl(1, 8200, 8650, level=8), pl(2, 8250, 8650, level=6), pl(3, 9500, 8650, level=9),
             pl(4, 8300, 8650, level=7, freq=1)]
    run_case(R, "lantern-run", "The Lantern Run with a party of two: the barge spawns, raiders come at the "
             "waypoints, the buoy is held 30 s, the barge reaches the beacon above half health for the bonus; the "
             "title and its banner are granted, the banner worn at once.", "running-quests",
             dict(lantern, players=[dict(party[0], track=[{"tick": 0, "x": 8200, "y": 8650},
                                                           {"tick": 200, "x": 6400, "y": 7200}]),
                                    dict(party[1], track=[{"tick": 0, "x": 8250, "y": 8650},
                                                          {"tick": 200, "x": 6450, "y": 7200}]),
                                    party[2], party[3]],
                  script=[{"tick": 5, "ev": "talk", "pid": 1, "npc": "ilse", "node": "thanks"},
                          {"tick": 100, "ev": "npc_arrive", "npc": 0, "at": "wp1"},
                          {"tick": 150, "ev": "npc_hp", "npc": 0, "hp": 0.6},
                          {"tick": 300, "ev": "npc_arrive", "npc": 0, "at": "halfway"},
                          {"tick": 3400, "ev": "npc_arrive", "npc": 0, "at": "wp3"},
                          {"tick": 3600, "ev": "npc_arrive", "npc": 0, "at": "rift_beacon"},
                          {"tick": 3700, "ev": "talk", "pid": 1, "npc": "ilse", "node": "thanks"}], ticks=3710),
             lambda o: evs(o, "complete") and evs(o, "grant", kind="banner", worn=True)
             and evs(o, "refused", why="repeat"))
    run_case(R, "lantern-run-next-day", "repeat = daily: refused the same day, started again after midnight "
             "(clock is the Unix time at tick 0).", "running-quests",
             dict(lantern, clock=1700006400 - 40, players=[dict(party[0], track=[
                 {"tick": 0, "x": 8200, "y": 8650}, {"tick": 8, "x": 6400, "y": 7200}])], script=[
                 {"tick": 5, "ev": "talk", "pid": 1, "npc": "ilse", "node": "thanks"},
                 {"tick": 10, "ev": "npc_arrive", "npc": 0, "at": "halfway"},
                 {"tick": 20, "ev": "npc_arrive", "npc": 0, "at": "rift_beacon"},
                 {"tick": 3100, "ev": "npc_arrive", "npc": 0, "at": "rift_beacon"},
                 {"tick": 3200, "ev": "talk", "pid": 1, "npc": "ilse", "node": "thanks"},
                 {"tick": 4100, "ev": "talk", "pid": 1, "npc": "ilse", "node": "thanks"}], ticks=4110),
             lambda o: evs(o, "complete") and evs(o, "refused", why="repeat") and len(evs(o, "start")) == 2)
    run_case(R, "lantern-run-lost", "The barge falls below half health, then is destroyed: the bark, then the "
             "attempt fails for both pilots.", "running-quests",
             dict(lantern, players=party[:2], script=[
                 {"tick": 5, "ev": "talk", "pid": 1, "npc": "ilse", "node": "thanks"},
                 {"tick": 100, "ev": "npc_hp", "npc": 0, "hp": 0.4},
                 {"tick": 120, "ev": "npc_death", "npc": 0}], ticks=130),
             lambda o: evs(o, "fail") and evs(o, "action", do="bark"))
    run_case(R, "lantern-run-requires", "A pilot below level 5 cannot start it.", "running-quests",
             dict(lantern, players=[pl(1, 8200, 8650, level=3)], script=[
                 {"tick": 5, "ev": "talk", "pid": 1, "npc": "ilse", "node": "thanks"}], ticks=10),
             lambda o: evs(o, "refused", why="requires"))
    run_case(R, "lantern-run-time-limit", "The time limit of 420 s fails the attempt.", "running-quests",
             dict(lantern, players=party[:1], script=[
                 {"tick": 5, "ev": "talk", "pid": 1, "npc": "ilse", "node": "thanks"}], ticks=42010),
             lambda o: evs(o, "fail", why="time"))
    # since 0.17.0: party reads the frequency a player has now
    # since 0.18.0: ball_drop, and ball_goal's at
    ball_q = MINIQ.replace('goals =', 'on_enter = [{ do = "spawn_ball", at = "needle_start", ref = "b" }]\ngoals =')
    to_fence = [(0, 4700, 5000), (1, 4875, 5000), (10, 2000, 600)]
    carried = {"tick": 3, "ev": "ball_carry", "pid": 1, "ball": 0}

    def ball_run(trigger, entry, ticks=30):
        return {"files": quest_only(ball_q.replace('on = "enter", region = "fence"', trigger)),
                "players": [track(1, to_fence)], "script": [carried, entry], "ticks": ticks}
    drop_at = 'on = "ball_drop", ball = "@b", at = "fence"'
    run_case(R, "ball-drop-in-at", "A ball_drop goal with at is met when the dropper is inside it (since 0.18.0).",
             "running-quests", ball_run(drop_at, {"tick": 20, "ev": "ball_drop", "pid": 1, "ball": 0}),
             lambda o: evs(o, "complete", tick=20))
    run_case(R, "ball-drop-outside-at", "Dropped before reaching the area: the goal is not met (since 0.18.0).",
             "running-quests", ball_run(drop_at, {"tick": 5, "ev": "ball_drop", "pid": 1, "ball": 0}),
             lambda o: evs(o, "start") and not evs(o, "complete"))
    run_case(R, "ball-drop-any", "A ball_drop goal without at is met wherever it is dropped (since 0.18.0).",
             "running-quests", ball_run('on = "ball_drop", ball = "@b"',
                                        {"tick": 5, "ev": "ball_drop", "pid": 1, "ball": 0}),
             lambda o: evs(o, "complete", tick=5))
    goal_at = 'on = "ball_goal", ball = "@b", at = "fence"'
    run_case(R, "ball-goal-in-at", "A ball_goal goal with at is met when it scores inside it, where the entry's x "
             "and y say (since 0.18.0).", "running-quests",
             ball_run(goal_at, {"tick": 5, "ev": "ball_goal", "ball": 0, "x": 2000, "y": 650}),
             lambda o: evs(o, "complete", tick=5))
    run_case(R, "ball-goal-outside-at", "A ball scoring outside the area does not meet it, wherever its carrier is "
             "(since 0.18.0).", "running-quests",
             ball_run(goal_at, {"tick": 20, "ev": "ball_goal", "ball": 0, "x": 4875, "y": 5000}),
             lambda o: evs(o, "start") and not evs(o, "complete"))
    run_case(R, "ball-goal-no-position", "A ball_goal entry with no x and y never meets a goal with at (since "
             "0.18.0).", "running-quests", ball_run(goal_at, {"tick": 20, "ev": "ball_goal", "ball": 0}),
             lambda o: evs(o, "start") and not evs(o, "complete"))
    run_case(R, "ball-goal-one-coordinate", "A ball_goal entry with x but no y never meets a goal with at "
             "(since 0.18.1).", "running-quests",
             ball_run(goal_at, {"tick": 5, "ev": "ball_goal", "ball": 0, "x": 2000}),
             lambda o: evs(o, "start") and not evs(o, "complete"))
    # said outright in 0.20.2: a spawned flag's carrier counts for ball_carry with to and no ball
    flag_q = MINIQ.replace('goals =', 'on_enter = [{ do = "spawn_flag", at = "needle_start", ref = "f" }]\ngoals =')
    picked = {"tick": 3, "ev": "flag_pickup", "pid": 1, "flag": 0}

    def flag_run(trigger, script, ticks=30):
        return {"files": quest_only(flag_q.replace('on = "enter", region = "fence"', trigger)),
                "players": [track(1, to_fence)], "script": script, "ticks": ticks}
    run_case(R, "flag-carry-to", "A flag the quest spawned, carried into to, meets a ball_carry goal with no ball "
             "(said outright in 0.20.2).", "running-quests",
             flag_run('on = "ball_carry", to = "fence"', [picked]),
             lambda o: evs(o, "complete", tick=10))
    run_case(R, "flag-carry-to-by-ref", "A ball_carry goal with to whose ball is the flag's ref (spawn_ball and "
             "spawn_flag refs are one set of names) is met when that flag is carried into to (said outright in "
             "0.20.2).", "running-quests",
             flag_run('on = "ball_carry", ball = "@f", to = "fence"', [picked]),
             lambda o: evs(o, "complete", tick=10))
    run_case(R, "flag-carry-to-sustain", "A sustained ball_carry with to counts a flag's carrier: carried into to "
             "and held there 1 second, it is met (said outright in 0.20.2).", "running-quests",
             flag_run('on = "ball_carry", to = "fence", sustain = 1', [picked], ticks=140),
             lambda o: evs(o, "complete", tick=109))
    run_case(R, "flag-pickup-not-ball-carry-by-ref", "Picking up a flag does not meet a ball_carry goal without to, "
             "even one whose ball is the flag's ref (said outright in 0.20.2).", "running-quests",
             flag_run('on = "ball_carry", ball = "@f"', [picked]),
             lambda o: evs(o, "start") and not evs(o, "complete"))
    # since 0.21.0: a ball entry naming a spawned flag's index does nothing
    run_case(R, "ball-carry-entry-names-flag", "A ball_carry entry whose ball is a spawned flag's index does "
             "nothing: it meets no ball_carry goal (since 0.21.0).", "running-quests",
             flag_run('on = "ball_carry"', [{"tick": 3, "ev": "ball_carry", "pid": 1, "ball": 0}]),
             lambda o: evs(o, "start") and not evs(o, "complete"))
    run_case(R, "ball-carry-entry-names-flag-no-carry", "A ball_carry entry whose ball is a spawned flag's index "
             "starts no carry, so a ball_carry goal with to is not met when the player then enters it (since "
             "0.21.0).", "running-quests",
             flag_run('on = "ball_carry", to = "fence"', [{"tick": 3, "ev": "ball_carry", "pid": 1, "ball": 0}]),
             lambda o: evs(o, "start") and not evs(o, "complete"))
    run_case(R, "ball-drop-entry-names-flag", "A ball_drop entry whose ball is a spawned flag's index does nothing: "
             "it meets no ball_drop goal (since 0.21.0).", "running-quests",
             flag_run('on = "ball_drop"', [picked, {"tick": 5, "ev": "ball_drop", "pid": 1, "ball": 0}]),
             lambda o: evs(o, "start") and not evs(o, "complete"))
    run_case(R, "ball-drop-entry-names-flag-keeps-carry", "A ball_drop entry whose ball is a spawned flag's index "
             "ends no carry: the flag's carrier still meets a ball_carry goal with to (since 0.21.0).",
             "running-quests",
             flag_run('on = "ball_carry", to = "fence"', [picked, {"tick": 5, "ev": "ball_drop", "pid": 1, "ball": 0}]),
             lambda o: evs(o, "complete", tick=10))
    run_case(R, "ball-goal-entry-names-flag", "A ball_goal entry whose ball is a spawned flag's index does nothing: "
             "it meets no ball_goal goal (since 0.21.0).", "running-quests",
             flag_run('on = "ball_goal"', [picked, {"tick": 5, "ev": "ball_goal", "ball": 0, "x": 2000, "y": 650}]),
             lambda o: evs(o, "start") and not evs(o, "complete"))
    run_case(R, "ball-goal-entry-names-flag-keeps-carry", "A ball_goal entry whose ball is a spawned flag's index "
             "ends no carry: the flag's carrier still meets a ball_carry goal with to (since 0.21.0).",
             "running-quests",
             flag_run('on = "ball_carry", to = "fence"', [picked, {"tick": 5, "ev": "ball_goal", "ball": 0}]),
             lambda o: evs(o, "complete", tick=10))
    # since 0.22.0: a ball entry naming an index no spawn has reported does nothing
    def unspawned_run(trigger, script, quest=MINIQ):
        return {"files": quest_only(quest.replace('on = "enter", region = "fence"', trigger)),
                "players": [track(1, to_fence)], "script": script, "ticks": 30}
    run_case(R, "ball-carry-entry-unspawned", "A ball_carry entry whose ball is an index no spawn has reported does "
             "nothing: it meets no ball_carry goal (since 0.22.0).", "running-quests",
             unspawned_run('on = "ball_carry"', [{"tick": 3, "ev": "ball_carry", "pid": 1, "ball": 0}]),
             lambda o: evs(o, "start") and not evs(o, "complete"))
    run_case(R, "ball-drop-entry-unspawned", "A ball_drop entry whose ball is an index no spawn has reported does "
             "nothing: it meets no ball_drop goal (since 0.22.0).", "running-quests",
             unspawned_run('on = "ball_drop"', [{"tick": 3, "ev": "ball_drop", "pid": 1, "ball": 0}]),
             lambda o: evs(o, "start") and not evs(o, "complete"))
    run_case(R, "ball-goal-entry-unspawned", "A ball_goal entry whose ball is an index no spawn has reported does "
             "nothing: it meets no ball_goal goal (since 0.22.0).", "running-quests",
             unspawned_run('on = "ball_goal"', [{"tick": 3, "ev": "ball_goal", "ball": 0}]),
             lambda o: evs(o, "start") and not evs(o, "complete"))
    run_case(R, "ball-carry-entry-past-the-spawns", "The quest spawned ball 0; a ball_carry entry naming ball 1 "
             "does nothing, while one naming ball 0 meets the goal (since 0.22.0).", "running-quests",
             unspawned_run('on = "ball_carry"', [{"tick": 3, "ev": "ball_carry", "pid": 1, "ball": 1},
                                                 {"tick": 6, "ev": "ball_carry", "pid": 1, "ball": 0}], quest=ball_q),
             lambda o: evs(o, "complete", tick=6))
    # said in 0.22.1: ball and flag indices are one sequence for the whole run
    ball_flag_q = MINIQ.replace('goals =', 'on_enter = [{ do = "spawn_ball", at = "needle_start", ref = "b" }, '
                                '{ do = "spawn_flag", at = "needle_start", ref = "f" }]\ngoals =')
    run_case(R, "ball-then-flag-index", "Ball and flag indices are one sequence for the run: a quest that spawns a "
             "ball and then a flag gets index 0 for the ball and 1 for the flag, so a flag_pickup goal naming the "
             "flag by ref is met by flag 1, not flag 0 (said in 0.22.1).", "running-quests",
             unspawned_run('on = "flag_pickup", flag = "@f"', [{"tick": 3, "ev": "flag_pickup", "pid": 1, "flag": 0},
                                                              {"tick": 6, "ev": "flag_pickup", "pid": 1, "flag": 1}],
                           quest=ball_flag_q),
             lambda o: evs(o, "action", do="spawn_ball", index=0) and evs(o, "action", do="spawn_flag", index=1)
             and [e["tick"] for e in evs(o, "complete")] == [6])
    # since 0.23.0: a flag entry naming a spawned ball's index, or an index no spawn has reported, does nothing
    carried = {"tick": 3, "ev": "ball_carry", "pid": 1, "ball": 0}
    run_case(R, "flag-pickup-entry-names-ball", "A flag_pickup entry whose flag is a spawned ball's index does "
             "nothing: it meets no flag_pickup goal (since 0.23.0).", "running-quests",
             unspawned_run('on = "flag_pickup"', [{"tick": 3, "ev": "flag_pickup", "pid": 1, "flag": 0}],
                           quest=ball_q),
             lambda o: evs(o, "start") and not evs(o, "complete"))
    run_case(R, "flag-pickup-entry-names-ball-no-carry", "A flag_pickup entry whose flag is a spawned ball's index "
             "starts no carry, so a ball_carry goal with to is not met when the player then enters it (since "
             "0.23.0).", "running-quests",
             unspawned_run('on = "ball_carry", to = "fence"', [{"tick": 3, "ev": "flag_pickup", "pid": 1, "flag": 0}],
                           quest=ball_q),
             lambda o: evs(o, "start") and not evs(o, "complete"))
    run_case(R, "flag-drop-entry-names-ball", "A flag_drop entry whose flag is a spawned ball's index does "
             "nothing: it meets no flag_drop goal (since 0.23.0).", "running-quests",
             unspawned_run('on = "flag_drop"', [carried, {"tick": 5, "ev": "flag_drop", "pid": 1, "flag": 0}],
                           quest=ball_q),
             lambda o: evs(o, "start") and not evs(o, "complete"))
    run_case(R, "flag-drop-entry-names-ball-keeps-carry", "A flag_drop entry whose flag is a spawned ball's index "
             "ends no ball carry: the ball's carrier still meets a ball_carry goal with to (since 0.23.0).",
             "running-quests",
             unspawned_run('on = "ball_carry", to = "fence"',
                           [carried, {"tick": 5, "ev": "flag_drop", "pid": 1, "flag": 0}], quest=ball_q),
             lambda o: evs(o, "complete", tick=10))
    run_case(R, "flag-pickup-entry-unspawned", "A flag_pickup entry whose flag is an index no spawn has reported "
             "does nothing: it meets no flag_pickup goal (since 0.23.0).", "running-quests",
             unspawned_run('on = "flag_pickup"', [{"tick": 3, "ev": "flag_pickup", "pid": 1, "flag": 0}]),
             lambda o: evs(o, "start") and not evs(o, "complete"))
    run_case(R, "flag-drop-entry-unspawned", "A flag_drop entry whose flag is an index no spawn has reported does "
             "nothing: it meets no flag_drop goal (since 0.23.0).", "running-quests",
             unspawned_run('on = "flag_drop"', [{"tick": 3, "ev": "flag_drop", "pid": 1, "flag": 0}]),
             lambda o: evs(o, "start") and not evs(o, "complete"))
    run_case(R, "flag-dropped-before-to", "A flag dropped before the area no longer counts there (said outright in "
             "0.20.2).", "running-quests",
             flag_run('on = "ball_carry", to = "fence"', [picked, {"tick": 5, "ev": "flag_drop", "pid": 1, "flag": 0}]),
             lambda o: evs(o, "start") and not evs(o, "complete"))
    run_case(R, "flag-pickup-not-ball-carry", "Picking up a flag does not meet a ball_carry goal without to (said "
             "outright in 0.20.2).", "running-quests", flag_run('on = "ball_carry"', [picked]),
             lambda o: evs(o, "start") and not evs(o, "complete"))
    run_case(R, "flag-drop-not-ball-drop", "Dropping a flag does not meet a ball_drop goal without ball (said "
             "outright in 0.20.2).", "running-quests",
             flag_run('on = "ball_drop"', [picked, {"tick": 5, "ev": "flag_drop", "pid": 1, "flag": 0}]),
             lambda o: evs(o, "start") and not evs(o, "complete"))
    # since 0.19.0: the arena's own balls
    arena_carry = {"tick": 3, "ev": "ball_carry", "pid": 1, "arena_ball": 3}

    def arena_run(trigger, script, quest=MINIQ, ticks=30):
        return {"files": quest_only(quest.replace('on = "enter", region = "fence"', trigger)),
                "players": [track(1, to_fence)], "script": script, "ticks": ticks}
    run_case(R, "arena-ball-carry-to", "One of the arena's own balls carried into to meets a ball_carry goal "
             "(since 0.19.0).", "running-quests",
             arena_run('on = "ball_carry", to = "fence"', [arena_carry]),
             lambda o: evs(o, "complete", tick=10))
    run_case(R, "arena-ball-carry", "Picking up an arena ball meets a ball_carry goal without to (since 0.19.0).",
             "running-quests", arena_run('on = "ball_carry"', [arena_carry]),
             lambda o: evs(o, "complete", tick=3))
    run_case(R, "arena-ball-dropped-before-to", "An arena ball dropped before the area no longer counts there "
             "(since 0.19.0).", "running-quests",
             arena_run('on = "ball_carry", to = "fence"',
                       [arena_carry, {"tick": 5, "ev": "ball_drop", "pid": 1, "arena_ball": 3}]),
             lambda o: evs(o, "start") and not evs(o, "complete"))
    run_case(R, "arena-ball-not-a-ref", "A ball_carry goal on @b is not met by the arena ball 0, although the "
             "spawned @b is ball 0 too (since 0.19.0).", "running-quests",
             arena_run('on = "ball_carry", ball = "@b", to = "fence"',
                       [{"tick": 3, "ev": "ball_carry", "pid": 1, "arena_ball": 0}], quest=ball_q),
             lambda o: evs(o, "start") and not evs(o, "complete"))
    run_case(R, "arena-ball-drop-not-a-ref", "A ball_drop goal on @b is not met by dropping the arena ball 0, and is "
             "by dropping the spawned @b, ball 0 too (since 0.19.0).", "running-quests",
             arena_run('on = "ball_drop", ball = "@b"',
                       [{"tick": 3, "ev": "ball_carry", "pid": 1, "arena_ball": 0},
                        {"tick": 5, "ev": "ball_drop", "pid": 1, "arena_ball": 0},
                        {"tick": 6, "ev": "ball_carry", "pid": 1, "ball": 0},
                        {"tick": 8, "ev": "ball_drop", "pid": 1, "ball": 0}], quest=ball_q),
             lambda o: [e["tick"] for e in evs(o, "complete")] == [8])
    # since 0.25.0: the arena's own flags, mirroring its balls
    arena_pick = {"tick": 3, "ev": "flag_pickup", "pid": 1, "arena_flag": 2}
    run_case(R, "arena-flag-pickup", "Picking up one of the arena's own flags meets a flag_pickup goal with no flag "
             "(since 0.25.0).", "running-quests", arena_run('on = "flag_pickup"', [arena_pick]),
             lambda o: evs(o, "complete", tick=3))
    run_case(R, "arena-flag-drop-at", "Dropping an arena flag meets a flag_drop goal with at only inside it: the "
             "drop at 5, before the area, does not; the drop at 12, in it, does (since 0.25.0).", "running-quests",
             arena_run('on = "flag_drop", at = "fence"',
                       [arena_pick, {"tick": 5, "ev": "flag_drop", "pid": 1, "arena_flag": 2},
                        {"tick": 11, "ev": "flag_pickup", "pid": 1, "arena_flag": 2},
                        {"tick": 12, "ev": "flag_drop", "pid": 1, "arena_flag": 2}]),
             lambda o: [e["tick"] for e in evs(o, "complete")] == [12])
    run_case(R, "arena-flag-beside-a-ball", "An arena flag is always valid: with the quest's ball spawned as index "
             "0 and no flag spawned, picking up the arena flag 0 meets a flag_pickup goal with no flag (since "
             "0.25.0).", "running-quests",
             arena_run('on = "flag_pickup"', [{"tick": 3, "ev": "flag_pickup", "pid": 1, "arena_flag": 0}],
                       quest=ball_q),
             lambda o: evs(o, "action", do="spawn_ball", index=0) and evs(o, "complete", tick=3))
    run_case(R, "arena-flag-not-a-ref", "A flag_pickup goal on @f is not met by the arena flag 0, although the "
             "spawned @f is flag 0 too, and is by the spawned flag (since 0.25.0).", "running-quests",
             arena_run('on = "flag_pickup", flag = "@f"',
                       [{"tick": 3, "ev": "flag_pickup", "pid": 1, "arena_flag": 0},
                        {"tick": 6, "ev": "flag_pickup", "pid": 1, "flag": 0}], quest=flag_q),
             lambda o: [e["tick"] for e in evs(o, "complete")] == [6])
    run_case(R, "arena-flag-carry-to", "An arena flag carried into to meets a ball_carry goal with no ball, as a "
             "spawned flag does (since 0.25.0).", "running-quests",
             arena_run('on = "ball_carry", to = "fence"', [arena_pick]),
             lambda o: evs(o, "complete", tick=10))
    run_case(R, "arena-flag-dropped-before-to", "An arena flag dropped before the area no longer counts there "
             "(since 0.25.0).", "running-quests",
             arena_run('on = "ball_carry", to = "fence"',
                       [arena_pick, {"tick": 5, "ev": "flag_drop", "pid": 1, "arena_flag": 2}]),
             lambda o: evs(o, "start") and not evs(o, "complete"))
    run_case(R, "arena-flag-carry-ends-on-death", "An arena flag's carrier who dies carries it no more: a "
             "ball_carry goal with to is not met when they then reach the area (since 0.25.0).", "running-quests",
             arena_run('on = "ball_carry", to = "fence"',
                       [arena_pick, {"tick": 5, "ev": "death", "pid": 1}, {"tick": 6, "ev": "respawn", "pid": 1}]),
             lambda o: evs(o, "start") and not evs(o, "complete"))
    run_case(R, "arena-flag-pickup-not-ball-carry", "Picking up an arena flag does not meet a ball_carry goal "
             "without to (since 0.25.0).", "running-quests",
             arena_run('on = "ball_carry"', [{"tick": 3, "ev": "flag_pickup", "pid": 1, "arena_flag": 3}]),
             lambda o: evs(o, "start") and not evs(o, "complete"))
    # since 0.26.0: an arena ball and an arena flag of one id are apart
    run_case(R, "arena-flag-drop-keeps-arena-ball", "A pilot carries the arena ball 2; then a flag_drop of the "
             "arena flag 2 is reported: an arena flag is never the arena ball of the same id, so the ball's carry "
             "goes on and a ball_carry goal with to is met at the area (since 0.25.0; vector since 0.26.0).",
             "running-quests",
             arena_run('on = "ball_carry", to = "fence"', [{"tick": 3, "ev": "ball_carry", "pid": 1, "arena_ball": 2},
                                                          {"tick": 5, "ev": "flag_drop", "pid": 1, "arena_flag": 2}]),
             lambda o: evs(o, "complete", tick=10))
    # since 0.26.0: flag_lost ends a flag's carry without a drop and fires no trigger
    lost_arena = {"tick": 5, "ev": "flag_lost", "pid": 1, "arena_flag": 2}
    lost_spawned = {"tick": 5, "ev": "flag_lost", "pid": 1, "flag": 0}
    run_case(R, "flag-lost-arena-no-flag-drop", "An arena flag picked up, then lost (flag_lost): the loss is no "
             "drop, so a flag_drop goal is not met (since 0.26.0).", "running-quests",
             arena_run('on = "flag_drop"', [arena_pick, lost_arena]),
             lambda o: evs(o, "start") and not evs(o, "complete"))
    run_case(R, "flag-lost-spawned-no-flag-drop", "A flag the quest spawned, picked up, then lost (flag_lost): a "
             "flag_drop goal on it is not met (since 0.26.0).", "running-quests",
             flag_run('on = "flag_drop", flag = "@f"', [picked, lost_spawned]),
             lambda o: evs(o, "start") and not evs(o, "complete"))
    run_case(R, "flag-lost-arena-ends-carry", "An arena flag picked up and lost before the area: its carry ended, "
             "so a ball_carry goal with to is not met at the area (since 0.26.0).", "running-quests",
             arena_run('on = "ball_carry", to = "fence"', [arena_pick, lost_arena]),
             lambda o: evs(o, "start") and not evs(o, "complete"))
    run_case(R, "flag-lost-spawned-ends-carry", "A spawned flag picked up and lost before the area: a ball_carry "
             "goal with to is not met at the area (since 0.26.0).", "running-quests",
             flag_run('on = "ball_carry", to = "fence"', [picked, lost_spawned]),
             lambda o: evs(o, "start") and not evs(o, "complete"))
    for kind, pick, lost in (("arena", arena_pick, lost_arena), ("spawned", picked, lost_spawned)):
        run_case(R, f"flag-lost-{kind}-other-pid-ends-carry", f"Pilot 1 picks up {'an arena' if kind == 'arena' else 'the spawned'} "
                 "flag; a flag_lost for it names pilot 2, who never carried it: it ends the flag's carry whoever "
                 "carries it, so pilot 1 meets no ball_carry goal with to at the area (since 0.26.0).",
                 "running-quests",
                 dict((arena_run if kind == "arena" else flag_run)('on = "ball_carry", to = "fence"', [pick, dict(lost, pid=2)]),
                      players=[track(1, to_fence), track(2, [(0, 2000, 600)])]),
                 lambda o: evs(o, "start") and not evs(o, "complete"))
    run_case(R, "flag-lost-inside-at-no-flag-drop", "An arena flag picked up at 11 and lost at 12 inside the area: "
             "the loss is no drop, so a flag_drop goal with at is not met there (since 0.26.0).", "running-quests",
             arena_run('on = "flag_drop", at = "fence"',
                       [{"tick": 11, "ev": "flag_pickup", "pid": 1, "arena_flag": 2},
                        dict(lost_arena, tick=12)]),
             lambda o: evs(o, "start") and not evs(o, "complete"))
    run_case(R, "flag-lost-keeps-arena-ball", "A pilot carries the arena ball 2; a flag_lost of the arena flag 2 "
             "ends no ball's carry, so a ball_carry goal with to is met at the area (since 0.26.0).",
             "running-quests",
             arena_run('on = "ball_carry", to = "fence"',
                       [{"tick": 3, "ev": "ball_carry", "pid": 1, "arena_ball": 2}, lost_arena]),
             lambda o: evs(o, "complete", tick=10))
    run_case(R, "flag-lost-names-a-ball-does-nothing", "The quest's ball, index 0, carried; then a flag_lost "
             "naming flag 0, a ball's index, and one naming flag 9, an index no spawn has reported: both do "
             "nothing, so the ball's carry goes on and a ball_carry goal with to is met at the area (since "
             "0.26.0).", "running-quests",
             arena_run('on = "ball_carry", to = "fence"',
                       [{"tick": 3, "ev": "ball_carry", "pid": 1, "ball": 0}, lost_spawned,
                        dict(lost_spawned, tick=6, flag=9)], quest=ball_q),
             lambda o: evs(o, "complete", tick=10), tags=["negative"])
    # since 0.27.0: ball_lost ends a ball's carry without a drop and fires no trigger
    lost_ball_arena = {"tick": 5, "ev": "ball_lost", "pid": 1, "arena_ball": 3}
    lost_ball_spawned = {"tick": 5, "ev": "ball_lost", "pid": 1, "ball": 0}
    spawned_carry = {"tick": 3, "ev": "ball_carry", "pid": 1, "ball": 0}
    for kind, carry, lost, quest in (("arena", arena_carry, lost_ball_arena, MINIQ),
                                     ("spawned", spawned_carry, lost_ball_spawned, ball_q)):
        a = "an arena" if kind == "arena" else "the spawned"
        run_case(R, f"ball-lost-{kind}-no-ball-drop", f"{a.capitalize()} ball carried, then lost (ball_lost): the "
                 "loss is no drop, so a ball_drop goal is not met (since 0.27.0).", "running-quests",
                 arena_run('on = "ball_drop"', [carry, lost], quest=quest),
                 lambda o: evs(o, "start") and not evs(o, "complete"))
        run_case(R, f"ball-lost-{kind}-no-ball-goal", f"{a.capitalize()} ball carried, then lost (ball_lost): the "
                 "loss is no goal scored, so a ball_goal goal is not met (since 0.27.0).", "running-quests",
                 arena_run('on = "ball_goal"', [carry, lost], quest=quest),
                 lambda o: evs(o, "start") and not evs(o, "complete"))
        run_case(R, f"ball-lost-{kind}-ends-carry", f"{a.capitalize()} ball carried and lost before the area: its "
                 "carry ended, so a ball_carry goal with to is not met at the area (since 0.27.0).",
                 "running-quests", arena_run('on = "ball_carry", to = "fence"', [carry, lost], quest=quest),
                 lambda o: evs(o, "start") and not evs(o, "complete"))
        run_case(R, f"ball-lost-{kind}-other-pid-ends-carry", f"Pilot 1 carries {a} ball; a ball_lost for it "
                 "names pilot 2, who never carried it: it ends the ball's carry whoever carries it, so pilot 1 "
                 "meets no ball_carry goal with to at the area (since 0.27.0).", "running-quests",
                 dict(arena_run('on = "ball_carry", to = "fence"', [carry, dict(lost, pid=2)], quest=quest),
                      players=[track(1, to_fence), track(2, [(0, 2000, 600)])]),
                 lambda o: evs(o, "start") and not evs(o, "complete"))
    run_case(R, "ball-lost-inside-at-no-ball-drop", "An arena ball carried at 11 and lost at 12 inside the area: "
             "the loss is no drop, so a ball_drop goal with at is not met there (since 0.27.0).", "running-quests",
             arena_run('on = "ball_drop", at = "fence"',
                       [dict(arena_carry, tick=11), dict(lost_ball_arena, tick=12)]),
             lambda o: evs(o, "start") and not evs(o, "complete"))
    run_case(R, "ball-lost-keeps-arena-flag", "A pilot carries the arena flag 3; a ball_lost of the arena ball 3 "
             "ends no flag's carry, so a ball_carry goal with to is met at the area (since 0.27.0).",
             "running-quests",
             arena_run('on = "ball_carry", to = "fence"',
                       [{"tick": 3, "ev": "flag_pickup", "pid": 1, "arena_flag": 3}, lost_ball_arena]),
             lambda o: evs(o, "complete", tick=10))
    run_case(R, "ball-lost-names-a-flag-does-nothing", "The quest's flag, index 0, carried; then a ball_lost "
             "naming ball 0, a flag's index, and one naming ball 9, an index no spawn has reported: both do "
             "nothing, so the flag's carry goes on and a ball_carry goal with to is met at the area (since "
             "0.27.0).", "running-quests",
             flag_run('on = "ball_carry", to = "fence"',
                      [picked, lost_ball_spawned, dict(lost_ball_spawned, tick=6, ball=9)]),
             lambda o: evs(o, "complete", tick=10), tags=["negative"])
    # since 0.27.0: a ball entry reads only ball (or arena_ball), a flag entry only flag (or arena_flag)
    run_case(R, "flag-entry-ignores-ball", "The quest's flag, index 0, picked up by an entry that also gives "
             "ball 5: a flag entry reads only its flag, so the flag is carried and a ball_carry goal with to is "
             "met at the area (since 0.27.0; before, the entry moved ball 5's carry and the flag's stayed "
             "empty).", "running-quests",
             flag_run('on = "ball_carry", to = "fence"', [dict(picked, ball=5)]),
             lambda o: evs(o, "complete", tick=10))
    run_case(R, "flag-drop-ignores-ball", "The quest's flag and ball both carried by pilot 1; a flag_drop of the "
             "flag that also gives ball 1, the ball's index, ends only the flag's carry: the ball is still "
             "carried, so a ball_carry goal on @b with to is met at the area (since 0.27.0).", "running-quests",
             {"files": quest_only(MINIQ.replace(
                 'goals =', 'on_enter = [{ do = "spawn_flag", at = "needle_start", ref = "f" }, '
                            '{ do = "spawn_ball", at = "needle_start", ref = "b" }]\ngoals =').replace(
                 'on = "enter", region = "fence"', 'on = "ball_carry", ball = "@b", to = "fence"')),
              "players": [track(1, to_fence)],
              "script": [picked, {"tick": 3, "ev": "ball_carry", "pid": 1, "ball": 1},
                         {"tick": 5, "ev": "flag_drop", "pid": 1, "flag": 0, "ball": 1}], "ticks": 30},
             lambda o: evs(o, "complete", tick=10))
    # said outright in 0.27.1: the mirrors of flag-drop-ignores-ball
    both_q = MINIQ.replace(
        'goals =', 'on_enter = [{ do = "spawn_flag", at = "needle_start", ref = "f" }, '
                   '{ do = "spawn_ball", at = "needle_start", ref = "b" }]\ngoals =')
    run_case(R, "flag-lost-ignores-ball", "The quest's flag and ball both carried by pilot 1; a flag_lost of the "
             "flag that also gives ball 1, the ball's index, ends only the flag's carry: the ball is still "
             "carried, so a ball_carry goal on @b with to is met at the area (since 0.27.0; said outright in "
             "0.27.1).", "running-quests",
             {"files": quest_only(both_q.replace('on = "enter", region = "fence"',
                                                 'on = "ball_carry", ball = "@b", to = "fence"')),
              "players": [track(1, to_fence)],
              "script": [picked, {"tick": 3, "ev": "ball_carry", "pid": 1, "ball": 1},
                         {"tick": 5, "ev": "flag_lost", "pid": 1, "flag": 0, "ball": 1}], "ticks": 30},
             lambda o: evs(o, "complete", tick=10))
    run_case(R, "ball-lost-ignores-flag", "The quest's flag and ball both carried by pilot 1; a ball_lost of the "
             "ball that also gives flag 0, the flag's index, ends only the ball's carry: the flag is still "
             "carried, so a ball_carry goal on @f with to is met at the area (since 0.27.0; said outright in "
             "0.27.1).", "running-quests",
             {"files": quest_only(both_q.replace('on = "enter", region = "fence"',
                                                 'on = "ball_carry", ball = "@f", to = "fence"')),
              "players": [track(1, to_fence)],
              "script": [picked, {"tick": 3, "ev": "ball_carry", "pid": 1, "ball": 1},
                         {"tick": 5, "ev": "ball_lost", "pid": 1, "ball": 1, "flag": 0}], "ticks": 30},
             lambda o: evs(o, "complete", tick=10))
    run_case(R, "ship-change-goal-on-spectator", "A ship_change goal that names no ship is met by a ship_change "
             "to 9, the spectator ship (since 0.27.0; said outright in 0.27.1).", "running-quests",
             arena_run('on = "ship_change"', [{"tick": 3, "ev": "ship_change", "pid": 1, "ship": 9}]),
             lambda o: evs(o, "complete", tick=3))
    # since 0.27.0: going into spectator mode is a ship_change to 9, the spectator ship
    run_case(R, "ship-change-to-spectator-ends-carry", "A pilot carries an arena ball and goes into spectator "
             "mode, which a host reports as a ship_change to 9, the spectator ship: the carry ends, so a "
             "ball_carry goal with to is not met at the area (since 0.27.0).", "running-quests",
             arena_run('on = "ball_carry", to = "fence"',
                       [arena_carry, {"tick": 5, "ev": "ship_change", "pid": 1, "ship": 9}]),
             lambda o: evs(o, "start") and not evs(o, "complete"))
    run_case(R, "ship-change-to-spectator-ship-atom", "After a ship_change to 9, the spectator ship, the player's "
             "ship atom reads 9: a goal needing ship >= 9 is met on entering the area (since 0.27.0).",
             "running-quests",
             arena_run('on = "enter", region = "fence", if = "ship >= 9"',
                       [{"tick": 3, "ev": "ship_change", "pid": 1, "ship": 9}]),
             lambda o: evs(o, "complete", tick=10))
    # since 0.19.0, said outright: only a deliberate drop is a ball_drop, for either kind of ball
    for cid, what, lost in LOSSES:
        run_case(R, f"ball-drop-not-on-{cid}", f"A carrier who {what} loses the ball without dropping it: a "
                 "ball_drop goal is not met (since 0.19.0).", "running-quests",
                 ball_run('on = "ball_drop", ball = "@b"', dict(lost[0], tick=5)),
                 lambda o: evs(o, "start") and not evs(o, "complete"))
        run_case(R, f"arena-ball-drop-not-on-{cid}", f"A carrier of an arena ball who {what} loses it without "
                 "dropping it: a ball_drop goal is not met (since 0.19.0).", "running-quests",
                 arena_run('on = "ball_drop"', [arena_carry, dict(lost[0], tick=5)]),
                 lambda o: evs(o, "start") and not evs(o, "complete"))
    # since 0.19.0: a ref not yet bound names no ball
    later_b = MINIQ.replace('goals =', 'rules = [ { on = "elapsed", seconds = 1, do = [{ do = "spawn_ball", '
                            'at = "needle_start", ref = "b" }] } ]\ngoals =')
    run_case(R, "arena-ball-before-ref-spawns", "An arena ball carried into to before @b spawns does not meet a "
             "ball_carry goal on @b: an unbound ref names no ball (since 0.19.0).", "running-quests",
             arena_run('on = "ball_carry", ball = "@b", to = "fence"', [arena_carry], quest=later_b),
             lambda o: evs(o, "start") and not evs(o, "complete"))
    # since 0.18.1: the ball filter, and a picked region as at
    two_balls = ball_q.replace('ref = "b" }]', 'ref = "a" }, { do = "spawn_ball", at = "needle_start", ref = "b" }]')
    run_case(R, "ball-drop-other-ball", "A ball_drop goal naming @b is not met by a drop of the other ball, @a, "
             "and is by @b's (since 0.18.1).", "running-quests",
             {"files": quest_only(two_balls.replace('on = "enter", region = "fence"', 'on = "ball_drop", ball = "@b"')),
              "players": [track(1, to_fence)],
              "script": [{"tick": 3, "ev": "ball_carry", "pid": 1, "ball": 0},
                         {"tick": 5, "ev": "ball_drop", "pid": 1, "ball": 0},
                         {"tick": 6, "ev": "ball_carry", "pid": 1, "ball": 1},
                         {"tick": 8, "ev": "ball_drop", "pid": 1, "ball": 1}], "ticks": 12},
             lambda o: [e["tick"] for e in evs(o, "complete")] == [8])

    def picked(region):
        return f'''format = 1
id = "drop-zone"
name = "Drop Zone"
kind = "event"
join_range = 900
start = {{ on = "schedule", every_s = 600, pick_region = ["{region}"], ref = "spot" }}
[[stage]]
id = "drop"
on_enter = [ {{ do = "spawn_ball", at = "@spot", ref = "b" }} ]
goals = [ {{ id = "dropped", on = "ball_drop", ball = "@b", at = "@spot" }} ]
'''
    for cid, region, met in (("in", "fence", True), ("outside", "wreck_hold", False)):
        inp = {"files": quest_only(picked(region), path="server/quests/drop-zone.quest.toml"), "clock": 0,
               "players": [pl(1, 2000, 600)]}
        t0 = World(dict(inp, ticks=0)).schedule["drop-zone"]
        if not met:
            # joins at the wreck when it starts, then drops at the fence
            inp["players"] = [track(1, [(0, 2000, 2000), (t0 + 1, 2000, 2000), (t0 + 7, 2000, 600)])]
        run_case(R, f"ball-drop-picked-region-{cid}", f"An event's ball_drop goal whose at is its picked region "
                 f"@spot ({region}): a participant's drop at the fence {'meets' if met else 'does not meet'} it "
                 "(since 0.18.1).", "running-quests",
                 dict(inp, script=[{"tick": t0 + 5, "ev": "ball_carry", "pid": 1, "ball": 0},
                                   {"tick": t0 + 10, "ev": "ball_drop", "pid": 1, "ball": 0}], ticks=t0 + 20),
                 lambda o, met=met: [e["pids"] for e in evs(o, "start")] == [[1]]
                 and bool(evs(o, "complete")) == met)
    drop_start = MINIQ.replace('start = { on = "enter", region = "needle_start" }',
                               'start = { on = "ball_drop", at = "fence" }')
    run_case(R, "ball-drop-start", "A quest starts on a ball_drop in its area: the drop at the start of the run "
             "is outside it, the one at the fence starts it (since 0.18.0).", "running-quests",
             {"files": quest_only(drop_start), "players": [track(1, to_fence)],
              "script": [{"tick": 2, "ev": "ball_drop", "pid": 1, "arena_ball": 0},
                         {"tick": 15, "ev": "ball_drop", "pid": 1, "arena_ball": 0}], "ticks": 20},
             lambda o: [e["tick"] for e in evs(o, "start")] == [15])
    run_case(R, "party-after-freq-change-left", "Pilot2 leaves the starter's frequency before the start: the "
             "party is the starter alone, though Pilot2 entered on it (since 0.17.0).", "running-quests",
             dict(lantern, players=[party[0], party[1], party[3]], script=[
                 {"tick": 2, "ev": "freq_change", "pid": 2, "freq": 1},
                 {"tick": 5, "ev": "talk", "pid": 1, "npc": "ilse", "node": "thanks"}], ticks=10),
             lambda o: [e["pids"] for e in evs(o, "start")] == [[1]])
    run_case(R, "party-after-freq-change-joined", "Pilot4 comes onto the starter's frequency before the start: "
             "the party picks them, in pid order (since 0.17.0).", "running-quests",
             dict(lantern, players=[party[0], party[1], party[3]], script=[
                 {"tick": 2, "ev": "freq_change", "pid": 4, "freq": 0},
                 {"tick": 5, "ev": "talk", "pid": 1, "npc": "ilse", "node": "thanks"}], ticks=10),
             lambda o: [e["pids"] for e in evs(o, "start")] == [[1, 2, 4]])
    run_case(R, "party-freq-change-mid-attempt", "The party is chosen at the start: Pilot2 and then the starter "
             "change frequency mid-attempt, both stay to the end, and Pilot4, now on the starter's frequency, is "
             "not added (since 0.17.0).", "running-quests",
             dict(lantern, players=[party[0], party[1], party[3]], script=[
                 {"tick": 5, "ev": "talk", "pid": 1, "npc": "ilse", "node": "thanks"},
                 {"tick": 10, "ev": "freq_change", "pid": 2, "freq": 2},
                 {"tick": 11, "ev": "freq_change", "pid": 1, "freq": 1},
                 {"tick": 100, "ev": "npc_hp", "npc": 0, "hp": 0.4},
                 {"tick": 120, "ev": "npc_death", "npc": 0}], ticks=130),
             lambda o: [e["pids"] for e in evs(o, "start")] == [[1, 2]] and not evs(o, "join")
             and not evs(o, "leave") and evs(o, "fail")
             and [p["quests"].get("lantern-run") for p in o["players"]] == ["failed", "failed", None])
    spectators = [dict(party[0], freq=8025), dict(party[1], freq=8025)]
    run_case(R, "party-spectating-starter", "A starter on the spectator frequency (8025 by default) has no party: "
             "Pilot2, spectating beside them, is not picked (since 0.17.0).", "running-quests",
             dict(lantern, players=spectators, script=[
                 {"tick": 5, "ev": "talk", "pid": 1, "npc": "ilse", "node": "thanks"}], ticks=10),
             lambda o: [e["pids"] for e in evs(o, "start")] == [[1]])
    run_case(R, "party-spectating-given-spec-freq", "The spectator frequency is the host's spec_freq: with 7, a "
             "starter on 7 has no party (since 0.17.0).", "running-quests",
             dict(lantern, spec_freq=7, players=[dict(p, freq=7) for p in spectators], script=[
                 {"tick": 5, "ev": "talk", "pid": 1, "npc": "ilse", "node": "thanks"}], ticks=10),
             lambda o: [e["pids"] for e in evs(o, "start")] == [[1]])
    run_case(R, "party-8025-a-team-when-not-spectating", "With a spec_freq of 7, players on 8025 are a team like "
             "any other: the starter's mate is picked (since 0.17.0).", "running-quests",
             dict(lantern, spec_freq=7, players=spectators, script=[
                 {"tick": 5, "ev": "talk", "pid": 1, "npc": "ilse", "node": "thanks"}], ticks=10),
             lambda o: [e["pids"] for e in evs(o, "start")] == [[1, 2]])

    # zone-wide results
    Z = "run-quest-zone"
    standing_q = (MINIQ.replace('start = { on = "enter", region = "needle_start" }',
                                'start = { talk = "smuggler", node = "job" }\nrepeat = "always"')
                  .replace('goals = [ { id = "g", on = "enter", region = "fence" } ]',
                           'on_enter = [ { do = "standing", faction = "dock", amount = 10 } ]\n'
                           'rules = [ { on = "signal", name = "check", if = "standing:example.npc-harbour/dock >= 50 '
                           'and standing:dock >= 10", do = [{ do = "complete" }] } ]'))
    run_case(Z, "standing-by-pack", "Standing is kept under <pack_id>/<faction>: this pack's dock is "
             "example.npc-dock/dock, apart from another pack's dock, which a condition may read by its full id.",
             "lasting-results",
             {"files": quest_only(standing_q), "pack_id": "example.npc-dock",
              "players": [pl(1, 100, 100, standing={"example.npc-harbour/dock": 50})],
              "script": [{"tick": 5, "ev": "talk", "pid": 1, "npc": "smuggler", "node": "job"},
                         {"tick": 10, "ev": "signal", "name": "check"}], "ticks": 20},
             lambda o: o["players"][0]["standing"] == {"example.npc-dock/dock": 10, "example.npc-harbour/dock": 50}
             and evs(o, "complete"))
    # since 0.28.0: flags and quest states are per pack too
    flags_q = (MINIQ.replace('start = { on = "enter", region = "needle_start" }',
                             'start = { talk = "smuggler", node = "job" }')
               .replace('goals = [ { id = "g", on = "enter", region = "fence" } ]',
                        'on_enter = [ { do = "set_flag", flag = "met_ilse" }, { do = "clear_flag", flag = "trusted" } ]\n'
                        'rules = [ { on = "signal", name = "check", if = "flag:met_ilse and not flag:trusted", '
                        'do = [{ do = "complete" }] } ]'))
    run_case(Z, "flags-by-pack", "Flags are kept per pack (since 0.28.0): another pack's trusted and met_ilse, given "
             "as example.npc-harbour/..., pass no bare flag: condition, and set_flag and clear_flag change only this "
             "pack's.", "lasting-results",
             {"files": quest_only(flags_q), "pack_id": "example.npc-dock",
              "players": [pl(1, 100, 100, flags=["example.npc-harbour/met_ilse", "example.npc-harbour/trusted"])],
              "script": [{"tick": 5, "ev": "talk", "pid": 1, "npc": "smuggler", "node": "job"},
                         {"tick": 10, "ev": "signal", "name": "check"}], "ticks": 20},
             lambda o: o["players"][0]["flags"] == ["example.npc-harbour/met_ilse", "example.npc-harbour/trusted",
                                                    "met_ilse"] and evs(o, "complete"))
    quests_q = MINIQ.replace('start = { on = "enter", region = "needle_start" }',
                             'start = { talk = "smuggler", node = "job" }\nrequires = "quest:q = none"').replace(
        'goals = [ { id = "g", on = "enter", region = "fence" } ]', 'on_enter = [ { do = "complete" } ]')
    run_case(Z, "quests-by-pack", "Quest states are kept per pack (since 0.28.0): another pack's quest q, done, "
             "is not this pack's q: requires quest:q = none passes, q starts although it never repeats, and ends "
             "done beside it.", "lasting-results",
             {"files": quest_only(quests_q), "pack_id": "example.npc-dock",
              "players": [pl(1, 100, 100, quests={"example.npc-harbour/q": "done"})],
              "script": [{"tick": 5, "ev": "talk", "pid": 1, "npc": "smuggler", "node": "job"}], "ticks": 10},
             lambda o: evs(o, "start") and evs(o, "complete")
             and o["players"][0]["quests"] == {"example.npc-harbour/q": "done", "q": "done"})
    # since 0.36.0: file_packs, for a pack that is several packs merged: a quest keys its flags, standing,
    # npc_attitude factions, titles and looks by its file's pack, bare for pack_id's own
    HARBOUR = "example.npc-harbour"
    by_pack = {"server/quests/other.quest.toml": HARBOUR}

    def other_quest(on_enter, rule_if):
        return (MINIQ.replace('id = "q"', 'id = "other"')
                .replace('start = { on = "enter", region = "needle_start" }',
                         'start = { talk = "harbourmaster", node = "root" }')
                .replace('goals = [ { id = "g", on = "enter", region = "fence" } ]',
                         f'on_enter = [ {on_enter} ]\n'
                         f'rules = [ {{ on = "signal", name = "check", if = "{rule_if}", do = [{{ do = "complete" }}] }} ]'))

    def own_quest(on_enter):
        return (MINIQ.replace('start = { on = "enter", region = "needle_start" }',
                              'start = { talk = "smuggler", node = "job" }')
                .replace('goals = [ { id = "g", on = "enter", region = "fence" } ]', f'on_enter = [ {on_enter} ]'))

    talks = [{"tick": 5, "ev": "talk", "pid": 1, "npc": "smuggler", "node": "job"},
             {"tick": 6, "ev": "talk", "pid": 1, "npc": "harbourmaster", "node": "root"},
             {"tick": 10, "ev": "signal", "name": "check"}]
    grant_files = quest_only(
        own_quest('{ do = "title", id = "untouched" }, { do = "complete" }'),
        {"server/quests/other.quest.toml": other_quest(
            '{ do = "title", id = "threader" }, { do = "look", id = "needle" }, '
            '{ do = "grant_banner", banner = "lantern" }, { do = "grant_banner", banner = "example.banners-sea/gull" }',
            "title:threader"),
         "server/rewards.toml": QUEST_REWARDS + 'uses_banners = ["example.banners-dock", "example.banners-sea"]\n'})
    run_case(R, "grant-by-pack", "A quest of another pack than pack_id, by file_packs, names its titles and looks "
             "as <pack>:<id> in its grant rows and in the player's titles and looks, and its title: condition reads "
             "them so; the pack_id's own quest's title stays bare. A full banner id is passed as it is, and a bare "
             "banner key is <pack>:<key> too (since 0.36.0; the bare key since 0.38.0).", "lasting-results",
             {"files": grant_files, "pack_id": "example.npc-dock", "file_packs": by_pack,
              "banner_packs": BANNER_PACKS, "players": [pl(1, 100, 100)], "script": talks, "ticks": 20},
             lambda o: [(e["kind"], e["item"]) for e in evs(o, "grant")] == [
                 ("title", "untouched"), ("title", HARBOUR + ":threader"), ("skin", HARBOUR + ":needle"),
                 ("banner", HARBOUR + ":lantern"), ("banner", "example.banners-sea/gull")]
             and o["players"][0]["titles"] == [HARBOUR + ":threader", "untouched"]
             and o["players"][0]["looks"] == [HARBOUR + ":needle"]
             and [e["quest"] for e in evs(o, "complete")] == ["q", "other"])
    # since 0.38.0: a bare banner key in another pack's quest is <pack>:<key>, never resolved among the merged
    # pack's uses_banners, which are those of whichever pack holds its one rewards.toml; pack_id's own quest still
    # resolves it
    bare_files = quest_only(
        own_quest('{ do = "grant_banner", banner = "lantern" }, { do = "complete" }'),
        {"server/quests/other.quest.toml": other_quest(
            '{ do = "title", id = "threader", banner = "lantern" }, { do = "grant_banner", banner = "lanternkeeper" }',
            "party > 0"),
         "server/rewards.toml": QUEST_REWARDS + 'uses_banners = ["example.banners-dock", "example.banners-sea"]\n'})
    run_case(R, "grant-banner-bare-key-by-pack", "A bare banner key resolves among uses_banners in pack_id's own "
             "quest, to example.banners-dock/lantern, but in another pack's quest, by file_packs, the same key, "
             "whether a title's banner or grant_banner's, is <pack>:<key> in the grant row and the player's "
             "banners, for the host to resolve among that pack's uses_banners; it is a new banner, so it is "
             "granted beside the first (since 0.38.0).", "lasting-results",
             {"files": bare_files, "pack_id": "example.npc-dock", "file_packs": by_pack,
              "banner_packs": BANNER_PACKS, "players": [pl(1, 100, 100)], "script": talks[:2], "ticks": 20},
             lambda o: [(e["kind"], e["item"], e.get("worn")) for e in evs(o, "grant")] == [
                 ("banner", "example.banners-dock/lantern", True), ("title", HARBOUR + ":threader", None),
                 ("banner", HARBOUR + ":lantern", None), ("banner", HARBOUR + ":lanternkeeper", None)]
             and o["players"][0]["banners"] == ["example.banners-dock/lantern", HARBOUR + ":lantern",
                                                HARBOUR + ":lanternkeeper"]
             and o["players"][0]["wearing"] == "example.banners-dock/lantern")
    run_case(R, "grant-banner-bare-key-by-pack-unresolved", "With no banner_packs a bare banner key resolves to "
             "nothing: pack_id's own quest passes it bare, and another pack's quest, by file_packs, passes it as "
             "<pack>:<key>, so the host knows whose it is; a player already holding that is granted nothing "
             "(since 0.38.0).", "lasting-results",
             {"files": bare_files, "pack_id": "example.npc-dock", "file_packs": by_pack,
              "players": [pl(1, 100, 100, banners=[HARBOUR + ":lanternkeeper"])], "script": talks[:2],
              "ticks": 20},
             lambda o: [(e["kind"], e["item"]) for e in evs(o, "grant")] == [
                 ("banner", "lantern"), ("title", HARBOUR + ":threader"), ("banner", HARBOUR + ":lantern")]
             and o["players"][0]["banners"] == [HARBOUR + ":lantern", HARBOUR + ":lanternkeeper", "lantern"])
    # since 0.39.0: run_quest's check leaves another pack's bare banner keys unresolved, as the engine does; a key
    # no merged banner pack has, or several have, is refused only in pack_id's own quest
    rewards_both = QUEST_REWARDS + 'uses_banners = ["example.banners-dock", "example.banners-sea"]\n'

    def banner_files(own_key, other_keys):
        return quest_only(
            own_quest(f'{{ do = "grant_banner", banner = "{own_key}" }}, {{ do = "complete" }}'),
            {"server/quests/other.quest.toml": other_quest(
                ", ".join(f'{{ do = "grant_banner", banner = "{k}" }}' for k in other_keys), "party > 0"),
             "server/rewards.toml": rewards_both})
    run_case(R, "grant-banner-key-other-pack-not-checked", "run_quest's check resolves no bare banner key of "
             "another pack's quest, by file_packs, against the merged pack's uses_banners: beacon, which no banner "
             "pack has, and anchor, which two have, would be refused in pack_id's own quest, but here the run goes "
             "on and grants them as <pack>:<key>, for the host to resolve among that pack's uses_banners "
             "(since 0.39.0).", "lasting-results",
             {"files": banner_files("lantern", ["beacon", "anchor"]), "pack_id": "example.npc-dock",
              "file_packs": by_pack, "banner_packs": BANNER_PACKS, "players": [pl(1, 100, 100)],
              "script": talks[:2], "ticks": 20},
             lambda o: [(e["kind"], e["item"]) for e in evs(o, "grant")] == [
                 ("banner", "example.banners-dock/lantern"), ("banner", HARBOUR + ":beacon"),
                 ("banner", HARBOUR + ":anchor")]
             and o["players"][0]["banners"] == ["example.banners-dock/lantern", HARBOUR + ":anchor",
                                                HARBOUR + ":beacon"])
    for cid, what, own, fp in (
            ("grant-banner-key-own-pack-unknown", "beacon, which no banner pack the pack uses has, in pack_id's own "
             "quest (unknown_banner)", "beacon", by_pack),
            ("grant-banner-key-own-pack-ambiguous", "anchor, which two banner packs the pack uses have, in "
             "pack_id's own quest (ambiguous_banner)", "anchor", by_pack),
            ("grant-banner-key-other-pack-without-file-packs", "beacon in the other quest when no file_packs "
             "makes it another pack's (unknown_banner)", "lantern", None)):
        inp = {"files": banner_files(own, ["beacon"] if fp is None else ["gull"]), "pack_id": "example.npc-dock",
               "banner_packs": BANNER_PACKS, "players": [pl(1, 100, 100)], "script": talks[:2], "ticks": 20}
        if fp is not None:
            inp["file_packs"] = fp
        bad_run_case(R, cid, f"run_quest refuses a pack that does not check valid: a bare banner key {what} "
                     "(since 0.39.0).", "lasting-results", inp)
    # since 0.39.1: more of 0.39.0's rule. Another pack's banner still has its form checked, and a full id is
    # checked as before; a file file_packs maps to pack_id itself is pack_id's own
    for cid, what, key, fp in (
            ("grant-banner-key-other-pack-malformed", "a bare banner key that is not a key (Bad Key) in another "
             "pack's quest, by file_packs: its form is still checked (bad_banner)", "Bad Key", by_pack),
            ("grant-banner-full-id-other-pack-not-used", "a full banner id in another pack's quest, by file_packs, "
             "whose banner pack the merged uses_banners does not list: a full id is checked as before "
             "(banner_pack_not_used; the zone has example.banners-reef with coral, so it is that rule that "
             "refuses it)", "example.banners-reef/coral", by_pack),
            ("grant-banner-key-file-packs-own-pack", "beacon, which no banner pack the pack uses has, in a quest "
             "file that file_packs maps to pack_id itself, so it is pack_id's own quest (unknown_banner)", "beacon",
             {"server/quests/other.quest.toml": "example.npc-dock"})):
        bad_run_case(R, cid, f"run_quest refuses a pack that does not check valid: {what} (since 0.39.1).",
                     "lasting-results",
                     {"files": banner_files("lantern", [key]), "pack_id": "example.npc-dock", "file_packs": fp,
                      "banner_packs": BANNER_PACKS | ({"example.banners-reef": ["coral"]} if "reef" in key else {}),
                      "players": [pl(1, 100, 100)], "script": talks[:2], "ticks": 20})
    run_case(R, "grant-banner-key-other-pack-title", "A title action's banner in another pack's quest, by "
             "file_packs, is not resolved by the check either: beacon, which no banner pack has, runs and is "
             "granted as <pack>:<key> beside the title, and worn, as the player wore only the still banner "
             "(since 0.39.1).", "lasting-results",
             {"files": quest_only(
                 own_quest('{ do = "complete" }'),
                 {"server/quests/other.quest.toml": other_quest(
                     '{ do = "title", id = "threader", banner = "beacon" }', "party > 0"),
                  "server/rewards.toml": rewards_both}),
              "pack_id": "example.npc-dock", "file_packs": by_pack, "banner_packs": BANNER_PACKS,
              "players": [pl(1, 100, 100)], "script": talks[:2], "ticks": 20},
             lambda o: [(e["kind"], e["item"], e.get("worn")) for e in evs(o, "grant")] == [
                 ("title", HARBOUR + ":threader", None), ("banner", HARBOUR + ":beacon", True)]
             and o["players"][0]["wearing"] == HARBOUR + ":beacon")
    run_case(Z, "file-packs-flags", "A quest of another pack, by file_packs, sets and clears and reads its own "
             "pack's flags, kept as <pack>/<flag>; the bare trusted, pack_id's own, is not touched (since 0.36.0).",
             "lasting-results",
             {"files": quest_only(MINIQ, {"server/quests/other.quest.toml": other_quest(
                 '{ do = "set_flag", flag = "met_ilse" }, { do = "clear_flag", flag = "trusted" }',
                 "flag:met_ilse and not flag:trusted")}),
              "pack_id": "example.npc-dock", "file_packs": by_pack,
              "players": [pl(1, 100, 100, flags=["trusted", HARBOUR + "/trusted"])], "script": talks, "ticks": 20},
             lambda o: [(e["flag"], e["set"]) for e in evs(o, "flag")] == [(HARBOUR + "/met_ilse", True),
                                                                            (HARBOUR + "/trusted", False)]
             and o["players"][0]["flags"] == [HARBOUR + "/met_ilse", "trusted"] and evs(o, "complete", quest="other"))
    run_case(Z, "file-packs-standing", "A quest of another pack, by file_packs, keeps a bare faction under its own "
             "pack, <pack>/<faction>, and reads it so; pack_id's dock is read by its full id (since 0.36.0).",
             "lasting-results",
             {"files": quest_only(MINIQ, {"server/quests/other.quest.toml": other_quest(
                 '{ do = "standing", faction = "dock", amount = 10 }',
                 "standing:dock >= 10 and standing:example.npc-dock/dock >= 50")}),
              "pack_id": "example.npc-dock", "file_packs": by_pack,
              "players": [pl(1, 100, 100, standing={"example.npc-dock/dock": 50})], "script": talks, "ticks": 20},
             lambda o: o["players"][0]["standing"] == {"example.npc-dock/dock": 50, HARBOUR + "/dock": 10}
             and evs(o, "standing", faction=HARBOUR + "/dock") and evs(o, "complete", quest="other"))
    attitude = '{ do = "npc_attitude", faction = "patrol", attitude = "hostile", to = "player", for = 300 }'
    run_case(Z, "file-packs-npc-attitude", "The faction an npc_attitude action names is keyed as a flag is: bare "
             "in pack_id's own quest, <pack>/<faction> in another pack's, by file_packs, so the host turns only "
             "that pack's NPCs (since 0.36.0).", "lasting-results",
             {"files": quest_only(own_quest(attitude), {"server/quests/other.quest.toml": other_quest(
                 attitude, "party > 0")}),
              "pack_id": "example.npc-dock", "file_packs": by_pack,
              "players": [pl(1, 100, 100)], "script": talks, "ticks": 20},
             lambda o: [e.get("faction") for e in evs(o, "action", do="npc_attitude")] == ["patrol",
                                                                                         HARBOUR + "/patrol"])
    for cid, fp in (("file-packs-bad-pack-id", {"server/quests/other.quest.toml": "Not A Pack"}),
                    ("file-packs-not-object", ["example.npc-harbour"])):
        bad_run_case(Z, cid, "file_packs is an object of pack path to pack id (since 0.36.0).", "lasting-results",
                     {"files": quest_only(MINIQ), "file_packs": fp, "players": [pl(1, 100, 100)], "ticks": 1})
    xp_a = (MINIQ.replace('id = "q"', 'id = "first"')
            .replace('start = { on = "enter", region = "needle_start" }', 'start = { talk = "smuggler", node = "job" }\nwho = "arena"')
            .replace('goals = [ { id = "g", on = "enter", region = "fence" } ]',
                     'on_enter = [ { do = "give_xp", amount = 250 }, { do = "give_credits", amount = 40 }, { do = "complete" } ]'))
    xp_b = xp_a.replace('id = "first"', 'id = "second"').replace("250", "125")
    files = quest_only(xp_a, path="server/quests/first.quest.toml")
    files["server/quests/second.quest.toml"] = xp_b
    run_case(Z, "one-xp-total", "give_xp adds to the player's one zone-wide XP total, which every pack and the "
             "zone share, and give_credits to their credits; levels come from the zone and carry no perks: two "
             "pilots of levels 1 and 60 get the same, and neither level changes.", "lasting-results",
             {"files": files, "players": [pl(1, 100, 100, level=1, xp=1000, credits=5),
                                          pl(2, 200, 100, level=60, xp=90000)],
              "script": [{"tick": 5, "ev": "talk", "pid": 1, "npc": "smuggler", "node": "job"}], "ticks": 10},
             lambda o: [p["xp"] for p in o["players"]] == [1375, 90375]
             and [p["level"] for p in o["players"]] == [1, 60] and o["players"][0]["credits"] == 85)
    loot_q = (MINIQ.replace('start = { on = "enter", region = "needle_start" }', 'start = { talk = "smuggler", node = "job" }')
              .replace('goals = [ { id = "g", on = "enter", region = "fence" } ]',
                       'on_enter = [ { do = "loot", table = "cache" }, { do = "take_item", item = "gem", count = 1 } ]'))
    run_case(Z, "personal-loot", "A quest's loot is personal: the table is rolled for each participant, and what "
             "they win goes to the zone's ledger like give_item, so a later take_item finds it.", "lasting-results",
             {"files": quest_only(loot_q, {"server/loot/cache.toml":
                                           'drops = [ { points = 100 }, { credits = 30, chance = 0.5 }, '
                                           '{ item = "gem", count = 2, chance = 0.5 } ]\n'}),
              "seed": 14, "players": [pl(1, 100, 100)],
              "script": [{"tick": 5, "ev": "talk", "pid": 1, "npc": "smuggler", "node": "job"}], "ticks": 10},
             lambda o: o["players"][0]["items"] == {"gem": 1} and o["players"][0]["credits"] == 30)
    chain = 'format = 1\nid = "q"\nname = "Chain"\nstart = { talk = "smuggler", node = "job" }\n' + "".join(
        f'\n[[stage]]\nid = "s{i}"\non_enter = [ {{ do = "stage", to = "s{i + 1}" }} ]\n' for i in range(10)) \
        + '\n[[stage]]\nid = "s10"\non_enter = [ { do = "complete" } ]\n'
    run_case(Z, "stage-cap", "At most 8 stages are entered in one tick for one attempt: an on_enter chain of 11 "
             "stages enters 8 on the start tick and the rest on the next.", "running-quests",
             {"files": quest_only(chain), "players": [pl(1, 100, 100)],
              "script": [{"tick": 5, "ev": "talk", "pid": 1, "npc": "smuggler", "node": "job"}], "ticks": 10},
             lambda o: [e["tick"] for e in evs(o, "stage")] == [5] * 8 + [6] * 3 and evs(o, "complete"))
    chain2 = 'format = 1\nid = "q"\nname = "Chain"\nstart = { talk = "smuggler", node = "job" }\n' + "".join(
        f'\n[[stage]]\nid = "s{i}"\non_enter = [ {{ do = "stage", to = "s{i + 1}" }} ]\n' for i in range(7)) \
        + ('\n[[stage]]\nid = "s7"\nrules = [ { on = "talk", npc = "smuggler", node = "job", '
           'do = [{ do = "stage", to = "s8" }] }, { on = "talk", npc = "smuggler", node = "job", '
           'do = [{ do = "set_flag", flag = "late" }] } ]\n'
           '\n[[stage]]\nid = "s8"\non_enter = [ { do = "complete" } ]\n')
    run_case(Z, "stage-cap-ends-tick", "A stage change carried over by the cap ends the attempt's tick as any stage "
             "change does: s7's second rule on the same event does not run, and s8 is entered on the next tick.",
             "running-quests",
             {"files": quest_only(chain2), "players": [pl(1, 100, 100)],
              "script": [{"tick": 5, "ev": "talk", "pid": 1, "npc": "smuggler", "node": "job"}], "ticks": 10},
             lambda o: not evs(o, "flag") and [e["tick"] for e in evs(o, "stage")] == [5] * 8 + [6]
             and evs(o, "complete"))

    # the parts, one at a time
    P = "run-quest-parts"
    def sustain_goal(fields):
        return quest_only(MINIQ.replace('on = "enter", region = "fence"', fields))

    near = 'on = "near", at = "needle_start", radius = 100, sustain = 1'
    sustained = sustain_goal(near)
    approach = [(0, 4700, 5000), (1, 4875, 5000)]
    run_case(P, "sustain-near", "A full second in range meets the goal.", "running-quests",
             {"files": sustained, "players": [track(1, approach)], "ticks": 110},
             lambda o: evs(o, "complete", tick=100))
    restart = approach + [(50, 4875, 5000), (51, 4700, 5000), (52, 4875, 5000)]
    run_case(P, "sustain-restart", "One tick out of range resets the full second.", "running-quests",
             {"files": sustained, "players": [track(1, restart)], "ticks": 160},
             lambda o: evs(o, "complete", tick=151))
    run_case(P, "sustain-hold", "The hold threshold tick starts the five-second streak.", "running-quests",
             {"files": sustain_goal('on = "hold", region = "needle_start", seconds = 10, sustain = 5'),
              "players": [track(1, approach)], "ticks": 1499},
             lambda o: evs(o, "complete", tick=1499))
    carry = MINIQ.replace('goals =', 'on_enter = [{ do = "spawn_ball", at = "needle_start", ref = "b" }]\ngoals =')
    carry = carry.replace('on = "enter", region = "fence"',
                          'on = "ball_carry", ball = "@b", to = "fence", sustain = 1')
    run_case(P, "sustain-carry", "Only time carrying inside the destination counts.", "running-quests",
             {"files": quest_only(carry), "players": [track(1, approach + [(9, 4875, 5000), (10, 2000, 600)])],
              "script": [{"tick": 5, "ev": "ball_carry", "pid": 1, "ball": 0}], "ticks": 110},
             lambda o: evs(o, "complete", tick=109))
    arena_sustain = MINIQ.replace('on = "enter", region = "fence"', 'on = "ball_carry", to = "fence", sustain = 1')
    run_case(P, "sustain-carry-arena-ball", "A sustained carry counts an arena ball's carrier, as a spawned ball's "
             "(since 0.19.0).", "running-quests",
             {"files": quest_only(arena_sustain),
              "players": [track(1, approach + [(9, 4875, 5000), (10, 2000, 600)])],
              "script": [{"tick": 5, "ev": "ball_carry", "pid": 1, "arena_ball": 7}], "ticks": 110},
             lambda o: evs(o, "complete", tick=109))
    carried_goal = quest_only(MINIQ.replace('on = "enter", region = "fence"',
                                            'on = "enter", region = "fence", if = "carried > 0"'))
    for cid, script, met in (("carried", [{"tick": 3, "ev": "ball_carry", "pid": 1, "arena_ball": 7}], True),
                             ("not-carried", [], False)):
        run_case(P, f"{cid}-arena-ball", "carried counts time with an arena ball: entering the fence after "
                 f"{'carrying one' if met else 'carrying none'} {'meets' if met else 'does not meet'} a goal "
                 "that needs it (since 0.19.0).", "running-quests",
                 {"files": carried_goal, "players": [track(1, [(0, 4700, 5000), (1, 4875, 5000), (10, 2000, 600)])],
                  "script": script, "ticks": 30},
                 lambda o, met=met: evs(o, "start") and bool(evs(o, "complete")) == met)
    # since 0.19.0: a death, a ship or team change and leaving end the carry, of either kind of ball. The
    # quest repeats, and the pilot leaves needle_start and comes back at tick 7, so one who left starts again
    # and would be counted if they were still the carrier.
    again = MINIQ.replace('start =', 'repeat = "always"\nstart =')
    kinds = (("spawned", again.replace('goals =', 'on_enter = [{ do = "spawn_ball", at = "needle_start", ref = "b" }]'
                                                  '\ngoals ='), {"ball": 0}),
             ("arena", again, {"arena_ball": 3}))
    back = [(0, 4700, 5000), (1, 4875, 5000), (6, 4700, 5000), (7, 4875, 5000), (16, 2000, 600)]
    measures = (("to", "ball_carry with to", 'on = "ball_carry", to = "fence"', 30),
                ("sustain", "a sustained ball_carry", 'on = "ball_carry", to = "fence", sustain = 1', 200),
                ("carried", "carried", 'on = "enter", region = "fence", if = "carried > 0.05"', 30))
    for kind, quest, ball in kinds:
        # since 0.27.0: and ball_lost
        ball_losses = LOSSES + (("ball-lost", "loses the ball (ball_lost)", [{"ev": "ball_lost", "pid": 1} | ball]),)
        for cid, what, lost in ball_losses:
            script = [{"tick": 3, "ev": "ball_carry", "pid": 1} | ball, dict(lost[0], tick=5)] + [
                dict(e, tick=6) for e in lost[1:]]
            for mid, mwhat, goal in [m[:3] for m in measures]:
                ticks = {m[0]: m[3] for m in measures}[mid]
                run_case(P, f"carry-ends-on-{cid}-{kind}-{mid}", f"A carrier of a{'n' if kind == 'arena' else ''} "
                         f"{kind} ball who {what} carries it no more: {mwhat} does not count them after "
                         f"(since {'0.27.0' if cid == 'ball-lost' else '0.19.0'}).", "running-quests",
                         {"files": quest_only(quest.replace('on = "enter", region = "fence"', goal)),
                          "players": [track(1, back)], "script": script, "ticks": ticks},
                         lambda o: evs(o, "start") and not evs(o, "complete"))
    # the same for a flag's carry, which carried counts
    flag_q = again.replace('goals =', 'on_enter = [{ do = "spawn_flag", at = "needle_start", ref = "f" }]\ngoals =')
    for cid, what, lost in LOSSES:
        script = [{"tick": 3, "ev": "flag_pickup", "pid": 1, "flag": 0}, dict(lost[0], tick=5)] + [
            dict(e, tick=6) for e in lost[1:]]
        run_case(P, f"carry-ends-on-{cid}-flag-carried", f"A flag carrier who {what} carries it no more: carried "
                 "does not count them after (since 0.19.0).", "running-quests",
                 {"files": quest_only(flag_q.replace('on = "enter", region = "fence"', measures[2][2])),
                  "players": [track(1, back)], "script": script, "ticks": 30},
                 lambda o: evs(o, "start") and not evs(o, "complete"))
    # since 0.26.0: an arena flag's carry, under the same measures and losses, and flag_lost ending it
    flag_losses = LOSSES + (("flag-lost", "loses the flag (flag_lost)",
                             [{"ev": "flag_lost", "pid": 1, "arena_flag": 3}]),)
    for cid, what, lost in flag_losses:
        script = [{"tick": 3, "ev": "flag_pickup", "pid": 1, "arena_flag": 3}, dict(lost[0], tick=5)] + [
            dict(e, tick=6) for e in lost[1:]]
        for mid, mwhat, goal, ticks in measures:
            run_case(P, f"carry-ends-on-{cid}-arena-flag-{mid}", f"A carrier of an arena flag who {what} carries "
                     f"it no more: {mwhat} does not count them after (since 0.25.0; vector since 0.26.0).",
                     "running-quests",
                     {"files": quest_only(again.replace('on = "enter", region = "fence"', goal)),
                      "players": [track(1, back)], "script": script, "ticks": ticks},
                     lambda o: evs(o, "start") and not evs(o, "complete"))
    run_case(P, "sustain-carry-arena-flag", "A sustained carry counts an arena flag's carrier, as an arena ball's "
             "(since 0.25.0; vector since 0.26.0).", "running-quests",
             {"files": quest_only(arena_sustain),
              "players": [track(1, approach + [(9, 4875, 5000), (10, 2000, 600)])],
              "script": [{"tick": 5, "ev": "flag_pickup", "pid": 1, "arena_flag": 7}], "ticks": 110},
             lambda o: evs(o, "complete", tick=109))
    for cid, script, met in (("carried", [{"tick": 3, "ev": "flag_pickup", "pid": 1, "arena_flag": 7}], True),
                             ("not-carried", [], False)):
        run_case(P, f"{cid}-arena-flag", "carried counts time with an arena flag: entering the fence after "
                 f"{'carrying one' if met else 'carrying none'} {'meets' if met else 'does not meet'} a goal "
                 "that needs it (since 0.25.0; vector since 0.26.0).", "running-quests",
                 {"files": carried_goal, "players": [track(1, [(0, 4700, 5000), (1, 4875, 5000), (10, 2000, 600)])],
                  "script": script, "ticks": 30},
                 lambda o, met=met: evs(o, "start") and bool(evs(o, "complete")) == met)
    two_flags = [{"tick": 3, "ev": "flag_pickup", "pid": 1, "arena_flag": 1},
                 {"tick": 3, "ev": "flag_pickup", "pid": 1, "arena_flag": 2}]
    for cid, bound, met in (("over-time", "0.1", False), ("within-time", "0.05", True)):
        run_case(P, f"carried-two-flags-{cid}", "A pilot carries two arena flags from tick 3 and enters the fence "
                 f"at tick 10: carried counts the seconds they carried anything, about 0.08, not 0.16 for two "
                 f"flags, so a goal needing carried > {bound} is {'met' if met else 'not met'} (since 0.26.0).",
                 "running-quests",
                 {"files": quest_only(MINIQ.replace('on = "enter", region = "fence"',
                                                    f'on = "enter", region = "fence", if = "carried > {bound}"')),
                  "players": [track(1, [(0, 4700, 5000), (1, 4875, 5000), (10, 2000, 600)])],
                  "script": two_flags, "ticks": 30},
                 lambda o, met=met: evs(o, "start") and bool(evs(o, "complete")) == met)
    run_case(P, "sustain-if", "One tick with a false if resets the streak in range.", "running-quests",
             {"files": sustain_goal(near + ', if = "world:calm"'), "players": [track(1, approach)],
              "world": ["calm"], "script": [{"tick": 51, "ev": "world", "flag": "calm", "set": False},
                                             {"tick": 52, "ev": "world", "flag": "calm"}], "ticks": 160},
             lambda o: evs(o, "complete", tick=151))
    run_case(P, "sustain-count", "Each full second in range counts once.", "running-quests",
             {"files": sustain_goal(near + ', count = 2'), "players": [track(1, approach)], "ticks": 210},
             lambda o: [e["tick"] for e in evs(o, "goal")] == [100, 200] and evs(o, "complete", tick=200))
    parts = quest_only(PARTS)
    run_case(P, "parts", "Triggers and actions one by one: count, within, together, world flags with for, "
             "signals delivered on the next tick, a repeating timer, standing and items; taking more items than "
             "a pilot has takes what they have.", "running-quests",
             {"files": parts, "players": [track(1, [(0, 2000, 900), (50, 2000, 600)]),
                                          track(2, [(0, 2100, 900), (100, 2000, 610)])],
              "world": ["calm"], "script": [
                  {"tick": 1, "ev": "talk", "pid": 1, "npc": "smuggler", "node": "job"},
                  {"tick": 10, "ev": "prize", "pid": 1, "kind": "thor"},
                  {"tick": 20, "ev": "prize", "pid": 1, "kind": "thor"},
                  {"tick": 30, "ev": "kill", "pid": 1, "npc": "rift-spawn"},
                  {"tick": 40, "ev": "signal", "name": "go"},
                  {"tick": 300, "ev": "world", "flag": "calm", "set": False}], "ticks": 900},
             lambda o: evs(o, "complete") and evs(o, "goal", goal="at_fence", met=True))


EVERY = '''format = 1
id = "q"
name = "Every Form"
kind = "quest"
hooks = "scripts/quests.lua"
who = "party"
start = { on = "npc_death", npc = "vesper" }
requires = "level >= 1 and not flag:x or quest:contraband = done or items:gem > 0 and standing:dock >= -5"

[[stage]]
id = "one"
text = "Everything at once, $player."
on_enter = [
  { do = "spawn", npc = "vesper", at = "vault", ref = "boss" },
  { do = "spawn_ball", at = "wreck_hold", ref = "ball" },
  { do = "spawn_flag", at = "fence", ref = "flag" },
  { do = "spawn_group", npc = "rift-spawn", at = [10000, 2000], size = "party * 2" },
  { do = "set_flag", flag = "a" }, { do = "clear_flag", flag = "a" }, { do = "give_xp", amount = 1 },
  { do = "give_credits", amount = 1 }, { do = "give_item", item = "gem", count = 2 },
  { do = "take_item", item = "gem" }, { do = "signal", name = "s" }, { do = "despawn", npc = "@boss" },
  { do = "npc_path", npc = "@boss", path = "loop" }, { do = "npc_state", npc = "@boss", state = "w" },
  { do = "npc_attitude", npc = "@boss", attitude = "friendly", to = "team", for = 60 },
  { do = "bark", npc = "@boss", text = "Hello." },
]
rules = [
  { on = "enter", region = "fence", do = [{ do = "bricks", id = "vault_door" }, { do = "clear_bricks", id = "vault_door" }] },
  { on = "leave", region = "fence", do = [{ do = "lvz", show = "0", at = "vault" }, { do = "lvz", hide = "32767" }] },
  { on = "near", at = "vault", radius = 100, do = [{ do = "world_flag", flag = "w", for = 5 }] },
  { on = "near", npc = "@boss", do = [{ do = "world_flag", flag = "w", set = false }] },
  { on = "hold", region = "vault", seconds = 5, total = true, do = [{ do = "world_flag", flag = "v", until = "next_event" }] },
  { on = "ball_carry", ball = "@ball", to = "fence", do = [{ do = "prize", kind = "thor" }] },
  { on = "ball_goal", ball = "@ball", do = [{ do = "warp", to = "vault" }] },
  { on = "flag_pickup", flag = "@flag", at = "fence", do = [{ do = "timer", name = "t", s = 5, repeat = true }] },
  { on = "flag_drop", do = [{ do = "timer", name = "t", stop = true }] },
  { on = "prize", kind = "burst", do = [{ do = "start", quest = "q" }] },
  { on = "attach", do = [{ do = "banner", text = "Hi", style = "info", to = "arena" }] },
  { on = "npc_arrive", npc = "@boss", at = "vault", do = [{ do = "message", text = "Arrived." }] },
]
goals = [
  { id = "a", on = "npc_death", npc = "vesper", count = 2, within = 60 },
  { id = "b", on = "npc_phase", npc = "@boss", phase = "two", together = true },
  { id = "c", on = "npc_state", npc = "vesper", state = "w", hidden = true },
  { id = "d", on = "talk", npc = "harbourmaster", node = "root", optional = true },
  { id = "e", on = "choice", npc = "harbourmaster", node = "crate_offer", option = 1 },
  { id = "f", on = "hit_taken", if = "hits_taken > 2 and deaths < 1 and elapsed < 30.5 and carried >= 0" },
  { id = "g", on = "death", if = "party >= 1 and alive and in:vault and team_count:vault >= 1 and hour < 24" },
  { id = "h", on = "kill", npc = "rift-spawn", if = "chance:50 and world:w and title:threader and ship = 1" },
]
next = "two"

[[stage]]
id = "two"
rules = [
  { on = "ship_change", ship = 2, do = [{ do = "music", id = "m" }] },
  { on = "ball_drop", ball = "@ball", at = "fence", do = [{ do = "prize", kind = "burst" }] },
  { on = "npc_hp", npc = "@boss", above = 0.9, if = "npc_hp:@boss > 0.9", do = [{ do = "sound", id = "255" }] },
  { on = "timer", name = "t", do = [{ do = "standing", faction = "dock", amount = 5 }] },
  { on = "elapsed", seconds = 10, do = [{ do = "title", id = "threader" }, { do = "look", id = "needle" },
                                         { do = "grant_banner", banner = "example.banners-dock/anchor" }] },
  { on = "world", flag = "w", set = false, do = [{ do = "unlock", flag = "u" }, { do = "loot", table = "surge" }] },
  { on = "signal", name = "s", do = [{ do = "record", board = "b" }, { do = "script", fn = "on_signal" }] },
  { on = "kill", do = [{ do = "fail", text = "No." }] },
]
branch = { z = "one" }
goals = [ { id = "z", on = "elapsed", seconds = 20 } ]

[rewards]
on_complete = [ { do = "complete" } ]
on_goal.z = [ { do = "give_xp", amount = 2 } ]
'''

PARTS = '''format = 1
id = "q"
name = "Parts"
who = "party"
join_range = 500
start = { talk = "smuggler", node = "job" }

[[stage]]
id = "one"
text = "Counts and windows."
on_enter = [ { do = "timer", name = "tick", s = 1, repeat = true } ]
rules = [
  { on = "timer", name = "tick", if = "world:calm", do = [{ do = "give_credits", amount = 1 }] },
  { on = "signal", name = "go", do = [{ do = "world_flag", flag = "gate_open", for = 2 }, { do = "signal", name = "echo" }] },
  { on = "signal", name = "echo", do = [{ do = "standing", faction = "dock", amount = 7 }, { do = "give_item", item = "gem", count = 3 }] },
  { on = "world", flag = "gate_open", set = false, do = [{ do = "message", text = "The gate closes, $player." }] },
]
goals = [
  { id = "two_thors", on = "prize", kind = "thor", count = 2 },
  { id = "quick_kill", on = "kill", npc = "rift-spawn", within = 1 },
  { id = "at_fence", on = "enter", region = "fence", together = true },
  { id = "calm_ends", on = "world", flag = "calm", set = false },
]
next = "two"

[[stage]]
id = "two"
on_enter = [ { do = "timer", name = "tick", stop = true }, { do = "take_item", item = "gem", count = 5 }, { do = "complete" } ]
'''
