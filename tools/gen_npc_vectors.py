"""Generates conformance/vectors/npc/*.json from the reference checker in npc_check.py.

    python3 tools/gen_npc_vectors.py            # writes the files
    python3 tools/gen_npc_vectors.py --check    # exits 1 if they are out of date

Every name, place and number here is invented for the tests.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from npc_check import check_npc_pack  # noqa: E402
from npc_run import ROT, run_npc  # noqa: E402
from quest_run import run_quest  # noqa: E402
from gen_quest_cases import build_quests  # noqa: E402
import genargs  # noqa: E402

REPO = Path(__file__).resolve().parents[1]
OUT = REPO / "conformance" / "vectors" / "npc"
SPEC_VERSION = "0.41.0"

# ---------------------------------------------------------------- example packs

VESPER = '''format = 1
id = "vesper"
name = "Vesper"
title = "The Rift Warden"
level = 20
attitude = "hostile"
faction = "rift"
prominence = 4
classic_hp_bounty = true
hooks = "scripts/vesper.lua"
look = { sheet = "sheets/vesper.png", sprite = "vesper", radius = 40 }

[stats]
hp = { setting = "WardenHp", default = 12000 }
ship = 8
freq = 9999
radius = 40
clip = false
position_hz = 20
armor = { bullet = 1.0, bomb = 0.6, shrapnel = 0.5, burst = 0.8, thor = 0.25 }

[scale]
hp_per_player = 0.6
rate_per_player = 0.08
max_players = 12
min_players = 1

[behaviour]
initial = "dormant"
aggro_radius = 0
leash = { region = "rift" }
states = [
  { id = "dormant", kind = "hold", at = "rift_centre", face = "spin", spin_dps = 6 },
  { id = "fight",   kind = "hold", at = "rift_centre" },
  { id = "home",    kind = "return", speed = 300, heal = true },
]
on = [
  { from = "dormant", when = "aggro", to = "fight" },
  { from = "*",       when = "leash", to = "home" },
  { from = "home",    when = "home_reached", to = "dormant" },
]

[encounter]
trigger = "rift"
lock = ["rift_gate"]
exit_spawn = "rift_exit"
reset_after = 10
respawn = 600
home = "rift_centre"
announce = { engage = "The Rift Warden wakes!", reset = "The Warden returns to its watch.", defeat = "Vesper has fallen." }

[enrage]
soft_at = 360
soft_rate = 1.5
hard_at = 480
hard_skill = "annihilate"

[music]
engage = "vesper-1"
phase = ["vesper-1", "vesper-2", "vesper-3"]
enrage = "vesper-enrage"
victory = "vesper-win"

[dialogue]
barks = [
  { when = "aggro",    lines = ["You wake the Warden."] },
  { when = "phase 2",  lines = ["The shell cracks open."] },
  { when = "phase 3",  lines = ["Vesper burns!"] },
  { when = "hp < 0.1", lines = ["The Rift remembers."] },
]

[rewards]
xp = 620
loot = "vesper"

[[part]]
id = "vent"
offset = [0, 30]
radius = 14
mult = 3.0
active = false

[[part]]
id = "wing-l"
offset = [-60, 0]
radius = 18
hp = 1500
emitter = true
ship = 7
on_destroy = [ { do = "say", text = "A wing goes dark." } ]

[[part]]
id = "wing-r"
offset = [60, 0]
radius = 18
hp = 1500
emitter = true
ship = 7
on_destroy = [ { do = "say", text = "A wing goes dark." } ]

[[emitter]]
id = "north"
ship = 7
at = "rift_north_wall"

[[phase]]
id = "sentry"
banner = "Phase I: Sentry"
until_hp = 0.66
move = { kind = "orbit", center = "rift_centre", radius = 320, speed = 90, dir = "cw" }
skills = ["triple", "fan", "ring"]
order = "cycle"
gap_ms = 700
background = ["wing-shots"]
on_exit = [
  { do = "shield", ms = 3000 },
  { do = "move", kind = "to", to = "rift_centre", speed = 240 },
]

[[phase]]
id = "lantern"
banner = "Phase II: Lantern"
until_hp = 0.33
move = { kind = "hold", at = "rift_centre", face = "spin", spin_dps = 20 }
skills = ["spiral-vent", "rain"]
order = "cycle"
gap_ms = 600
background = ["wing-shots"]
on_exit = [
  { do = "shield", ms = 3000 },
  { do = "restore", parts = ["wing-l", "wing-r"] },
  { do = "summon", npc = "scrap-drone", count = 3, at = "rift_exit" },
]

[[phase]]
id = "frenzy"
banner = "Phase III: Frenzy"
until_hp = 0.0
move = { kind = "hold", at = "rift_centre", face = "target" }
skills = ["dash", "shrapnel", "cross"]
order = "random"
gap_ms = 500
on_enter = [ { do = "open", part = "vent" } ]

[[skill]]
id = "wing-shots"
emitters = ["wing-l", "wing-r"]
cooldown_ms = 2000
steps = [
  { at_ms = 0,   do = "telegraph", shape = "line", target = "random", size = 600, ms = 300, tell = "face" },
  { at_ms = 300, do = "emit", pattern = "aimed", target = "random", weapon = "bullet" },
]

[[skill]]
id = "triple"
repeat = 3
repeat_gap_ms = 400
steps = [
  { at_ms = 0,   do = "telegraph", shape = "line", target = "top_threat", size = 900, size2 = 24, ms = 500, tell = "face" },
  { at_ms = 500, do = "emit", pattern = "aimed", target = "top_threat", lead = true, level = 2, shots = 3, every_ms = 150 },
]

[[skill]]
id = "fan"
steps = [
  { at_ms = 0,   do = "telegraph", shape = "cone", target = "nearest", size = 700, size2 = 60, ms = 600, tell = "face" },
  { at_ms = 600, do = "emit", pattern = "spread", target = "nearest", count = 7, arc_deg = 60, level = 2 },
]

[[skill]]
id = "ring"
steps = [
  { at_ms = 0,   do = "telegraph", shape = "ring", size = 260, ms = 700 },
  { at_ms = 700, do = "emit", pattern = "ring", weapon = "burst" },
]

[[skill]]
id = "spiral-vent"
steps = [
  { at_ms = 0,    do = "telegraph", shape = "circle", size = 120, ms = 500 },
  { at_ms = 500,  do = "emit", pattern = "spiral", arms = 2, start_deg = 0, step_deg = 18, every_ms = 80, shots = 62 },
  { at_ms = 5500, do = "open", part = "vent" },
  { at_ms = 5500, do = "telegraph", shape = "lane", angle_deg = 180, size = 400, size2 = 120, ms = 2000, safe = true },
  { at_ms = 7500, do = "close", part = "vent" },
]

[[skill]]
id = "rain"
emitters = ["north"]
steps = [
  { at_ms = 0,   do = "telegraph", shape = "lane", at = "rift_north_wall", angle_deg = 180, size = 900, size2 = 600, ms = 800 },
  { at_ms = 800, do = "emit", pattern = "rain", at = "rift_north_wall", columns = 12, gaps = 2, angle_deg = 180, every_ms = 250, shots = 8 },
]

[[skill]]
id = "dash"
steps = [
  { at_ms = 0,    do = "telegraph", shape = "lane", target = "top_threat", size = 1100, size2 = 90, ms = 800, tell = "face" },
  { at_ms = 800,  do = "move", kind = "dash", to = "telegraph", speed = 900, overshoot = 80 },
  { at_ms = 800,  do = "emit", pattern = "mines", layout = "trail", count = 6, spacing = 160 },
  { at_ms = 2400, do = "move", kind = "to", to = "rift_centre", speed = 300 },
]

[[skill]]
id = "shrapnel"
steps = [
  { at_ms = 0,   do = "telegraph", shape = "circle", target = "random", size = 140, ms = 700, count = 3 },
  { at_ms = 700, do = "emit", pattern = "bomb", target = "random", shots = 3, every_ms = 200, level = 3 },
]

[[skill]]
id = "cross"
steps = [
  { at_ms = 0,   do = "telegraph", shape = "cone", angle_deg = 0, size = 800, size2 = 20, ms = 600, arms = 4 },
  { at_ms = 600, do = "emit", pattern = "spiral", arms = 4, start_deg = 0, step_deg = 9, every_ms = 100, shots = 40, level = 2 },
]

[[skill]]
id = "annihilate"
unfair_ok = true
steps = [
  { at_ms = 0, do = "say", text = "The Rift collapses!", to = "banner" },
  { at_ms = 0, do = "emit", pattern = "sweep", from_deg = 0, to_deg = 360, step_deg = 9, every_ms = 50, weapon = "thor" },
  { at_ms = 0, do = "emit", pattern = "ring", weapon = "burst", every_ms = 1000, shots = 30 },
]
'''

SCRAP_DRONE = '''format = 1
id = "scrap-drone"
name = "Scrap Drone"
level = 4
attitude = "hostile"
faction = "rift"
prominence = 0
look = { sheet = "sheets/drone.png", sprite = "drone", radius = 12 }

[stats]
hp = 600
ship = 7
radius = 12
speed = 220
armor = { bullet = 1.0, bomb = 1.0 }

[behaviour]
initial = "wander"
aggro_radius = 300
social = { group = "drones", radius = 400 }
leash = { radius = 1200 }
states = [
  { id = "wander", kind = "wander", region = "drone_field", speed = 120, pause_ms = 1500 },
  { id = "fight",  kind = "chase",  keep = [160, 380], speed = 220 },
  { id = "run",    kind = "flee",   to = "group", speed = 260 },
  { id = "home",   kind = "return", speed = 300, heal = true },
]
on = [
  { from = "wander", when = "aggro",        to = "fight" },
  { from = "fight",  when = "hp < 0.2",     to = "run" },
  { from = "run",    when = "hp >= 0.5",    to = "fight" },
  { from = "fight",  when = "no_target",    to = "home" },
  { from = "*",      when = "leash",        to = "home" },
  { from = "home",   when = "home_reached", to = "wander" },
]

[[skill]]
id = "burst"
range = [0, 500]
cooldown_ms = 2500
weight = 3
steps = [
  { at_ms = 0,   do = "telegraph", shape = "line", target = "top_threat", size = 500, ms = 400, tell = "face" },
  { at_ms = 400, do = "emit", pattern = "aimed", target = "top_threat", lead = true, shots = 3, every_ms = 120 },
]

[[skill]]
id = "mine"
range = [0, 250]
cooldown_ms = 8000
steps = [ { at_ms = 0, do = "emit", pattern = "mines", layout = "around", count = 1 } ]

[rewards]
xp = 35
drops = [
  { item = "drone-core", chance = 0.6 },
  { credits = 5 },
]
'''

RIFT_SENTINEL = '''format = 1
id = "rift-sentinel"
name = "Rift Sentinel"
level = 9
attitude = "hostile"
elite = true
prominence = 2
look = { sheet = "sheets/sentinel.png", sprite = "sentinel", radius = 24 }

[stats]
hp = 4000
ship = 7
radius = 24
speed = 160
armor = { bullet = 0.8, bomb = 0.6 }

[behaviour]
initial = "guard"
aggro_radius = 450
leash = { radius = 900 }
states = [
  { id = "guard", kind = "guard", at = "rift_gate", radius = 120 },
  { id = "fight", kind = "chase", keep = [220, 420], speed = 160 },
  { id = "home",  kind = "return", speed = 260, heal = true },
]
on = [
  { from = "guard", when = "aggro",        to = "fight" },
  { from = "fight", when = "no_target",    to = "home" },
  { from = "*",     when = "leash",        to = "home" },
  { from = "home",  when = "home_reached", to = "guard" },
]

[[phase]]
id = "steady"
until_hp = 0.4
skills = ["fan", "bomb"]

[[phase]]
id = "desperate"
until_hp = 0.0
skills = ["fan", "bomb", "ring"]
on_enter = [ { do = "say", text = "Hold the gate!" } ]

[[skill]]
id = "fan"
range = [0, 600]
cooldown_ms = 3000
steps = [
  { at_ms = 0,   do = "telegraph", shape = "cone", target = "top_threat", size = 600, size2 = 40, ms = 500, tell = "face" },
  { at_ms = 500, do = "emit", pattern = "spread", target = "top_threat", count = 5, arc_deg = 40, level = 2 },
]

[[skill]]
id = "bomb"
range = [200, 800]
cooldown_ms = 5000
steps = [
  { at_ms = 0,   do = "telegraph", shape = "circle", target = "farthest", size = 120, ms = 700 },
  { at_ms = 700, do = "emit", pattern = "bomb", target = "farthest", level = 2 },
]

[[skill]]
id = "ring"
cooldown_ms = 6000
steps = [
  { at_ms = 0,   do = "telegraph", shape = "ring", size = 200, ms = 600 },
  { at_ms = 600, do = "emit", pattern = "ring", weapon = "burst" },
]

[dialogue]
barks = [ { when = "player_near 600", lines = ["Turn back, little ship."], every_s = 30 } ]

[rewards]
xp = 140
drops = [
  { credits = 40, min_share = 0.1 },
  { item = "rift-shard", chance = 0.1, min_share = 0.1 },
]
'''

VESPER_LOOT = '''drops = [
  { points = 500, split = "share" },
  { credits = 150, min_share = 0.05 },
  { item = "rift-shard",   chance = 0.35, min_share = 0.05 },
  { item = "wardens-lens", chance = 0.05, min_share = 0.10 },
]
variants.generous = { chance_scale = 2.0, credits_scale = 1.5 }
'''

RIFT_SPAWNERS = '''[[spawner]]
npc = "scrap-drone"
region = "drone_field"
group_size = 3
max_alive = 9
respawn_s = { setting = "DroneRespawn", default = 45 }
'''

RIFT_SETTINGS = [
    {"key": "WardenHp", "type": "int", "default": 12000, "min": 2000, "max": 200000},
    {"key": "DroneRespawn", "type": "int", "default": 45, "min": 5, "max": 600},
]
RIFT_REGIONS = ["drone_field", "rift", "rift_centre", "rift_exit", "rift_gate", "rift_north_wall"]

RIFT_FILES = {
    "server/npcs/vesper.npc.toml": VESPER,
    "server/npcs/scrap-drone.npc.toml": SCRAP_DRONE,
    "server/npcs/rift-sentinel.npc.toml": RIFT_SENTINEL,
    "server/loot/vesper.toml": VESPER_LOOT,
    "server/scripts/vesper.lua": "-- hooks\n",
    "server/spawners.toml": RIFT_SPAWNERS,
}

ILSE = '''format = 1
id = "ilse"
name = "Quartermaster Ilse"
level = 15
attitude = "friendly"
faction = "dock"
prominence = 1
marker = "offer"
look = { sheet = "sheets/ilse.png", sprite = "ilse", radius = 18 }

[stats]
hp = 20000
ship = 3
invulnerable = true

[behaviour]
initial = "idle"
states = [ { id = "idle", kind = "guard", at = "dock_office", radius = 40 } ]

[dialogue]
talk_range = 180
greeting = "Pilot. The Rift is stirring again and my lantern barge won't sail alone."
start = "root"
barks = [ { when = "player_near 400", lines = ["Need supplies? Come talk."], every_s = 60 } ]

[[dialogue.node]]
id = "root"
text = "$greeting"
options = [
  { text = "What's in the Rift?",   go = "rift" },
  { text = "I'll run the lantern.", go = "offer", if = "level >= 5 and not quest:lantern-run = active", else_text = "[Lv 5+]" },
  { text = "Show me your wares.",   do = "shop" },
  { text = "Goodbye.",              do = "end" },
]

[[dialogue.node]]
id = "rift"
text = "A warden called Vesper. Old, angry, and it doesn't like visitors. Bring friends."
options = [ { text = "Back.", go = "root" } ]

[[dialogue.node]]
id = "offer"
text = "My lantern barge needs an escort to the Rift beacon. Raiders love it. Bring friends, $player."
options = [
  { text = "Cast off.", do = "start_quest", arg = "lantern-run", go = "thanks" },
  { text = "Not now.", do = "end" },
]

[[dialogue.node]]
id = "thanks"
text = "She leaves the south slip now. Keep the raiders off her hull."
options = [ { text = "On it.", do = "give_item", arg = "harbour-pass" } ]
'''

LANTERN_BARGE = '''format = 1
id = "lantern-barge"
name = "Lantern Barge"
level = 10
attitude = "friendly"
faction = "dock"
prominence = 2
look = { sheet = "sheets/barge.png", sprite = "barge", radius = 28 }

[stats]
hp = 6000
ship = 5
speed = 70

[behaviour]
initial = "sail"
states = [
  { id = "sail", kind = "patrol", path = "$follow_path", speed = 70, loop = "once" },
  { id = "hold", kind = "hold" },
]
on = [ { from = "sail", when = "signal barge_stop", to = "hold" } ]

[dialogue]
barks = [ { when = "hp < 0.5", lines = ["Hull breach! Keep them off me!"], every_s = 20 } ]
'''

RAIDER = '''format = 1
id = "raider"
name = "Raider"
level = 6
attitude = "hostile"
prominence = 1

[stats]
hp = 900
ship = 7
speed = 200

[behaviour]
initial = "advance"
aggro_radius = 250
states = [
  { id = "advance", kind = "escort", path = "$path", who = "$target", mode = "assault", defend_radius = 0 },
  { id = "fight",   kind = "chase",  keep = [140, 320], speed = 220 },
]
on = [
  { from = "advance", when = "aggro",     to = "fight" },
  { from = "fight",   when = "no_target", to = "advance" },
]

[[skill]]
id = "shots"
range = [0, 450]
cooldown_ms = 1500
steps = [
  { at_ms = 0,   do = "telegraph", shape = "line", target = "nearest", size = 450, ms = 300, tell = "face" },
  { at_ms = 300, do = "emit", pattern = "aimed", target = "nearest", shots = 2, every_ms = 150 },
]

[rewards]
xp = 50
'''

DOCK_PLACES = '''[circle]
dock_office = { x = 8192, y = 8600, r = 160 }
dock_slip = { x = 7900, y = 8900, r = 120 }
halfway = { x = 6400, y = 7200, r = 260 }
rift_beacon = { x = 4800, y = 5600, r = 200 }

[rect]
south_docks = { x = 7600, y = 8800, w = 900, h = 400 }

[polygon]
reef = [[6000, 7000], [6300, 7050], [6200, 7300]]

[path]
lantern_route = [[7900, 8900], [7400, 8400], [6900, 7800], [6400, 7200]]
lantern_route_2 = [[6400, 7200], [5900, 6600], [5300, 6100], [4800, 5600]]

[point]
wp1 = [7400, 8400]
wp3 = [5900, 6600]

[gates]
harbour_run = ["dock_slip", "halfway", "rift_beacon"]
'''

DOCK_REWARDS = '''titles = [
  { id = "lanternkeeper", text = "Lanternkeeper" },
]
looks = [
  { id = "dockside-livery", name = "Dockside Livery", sheet = "sheets/livery.png", ships = [1, 4] },
]
items = [
  { id = "harbour-pass", name = "Harbour Pass", text = "Lets the dock patrol wave you through.", stack = 1 },
]
uses_banners = ["example.banners-dock"]
'''

DOCK_SPAWNERS = '''[[spawner]]
npc = "raider"
region = "south_docks"
group_size = 2
max_alive = 4
respawn_s = 60
params = { path = "lantern_route", target = "lantern-barge" }

[[spawner]]
npc = "lantern-barge"
region = "dock_slip"
max_alive = 1
respawn_s = 0
params = { follow_path = "lantern_route" }
'''

DOCK_FILES = {
    "server/npcs/ilse.npc.toml": ILSE,
    "server/npcs/lantern-barge.npc.toml": LANTERN_BARGE,
    "server/npcs/raider.npc.toml": RAIDER,
    "server/places.toml": DOCK_PLACES,
    "server/rewards.toml": DOCK_REWARDS,
    "server/spawners.toml": DOCK_SPAWNERS,
}

BEACON = '''format = 1
id = "beacon"
name = "Beacon"
level = 10
attitude = "friendly"
prominence = 3
look = { sheet = "sheets/beacon.png", sprite = "beacon", radius = 48 }

[stats]
hp = { setting = "BeaconHp", default = 5000 }
ship = 8
radius = 48
speed = 0

[behaviour]
initial = "idle"
states = [ { id = "idle", kind = "idle" } ]
'''

# ---------------------------------------------------------------- a small NPC to break

MINI = '''format = 1
id = "drone"
name = "Test Drone"

[stats]
hp = 500
ship = 3

[behaviour]
initial = "idle"
states = [ { id = "idle", kind = "idle" } ]
'''

MINI_PATH = "server/npcs/drone.npc.toml"


def mini(extra="", replace=None, top=""):
    """MINI with lines replaced, top-level keys added before [stats], and tables added at the end."""
    text = MINI
    for a, b in (replace or {}).items():
        assert a in text, a
        text = text.replace(a, b)
    if top:
        text = text.replace("\n[stats]", "\n" + top + "\n[stats]")
    return text + extra


def hooked(text, **extra):
    """The NPC with its hooks file in the pack."""
    inp = one(text, **extra)
    inp["files"]["server/scripts/drone.lua"] = "-- hooks\n"
    return inp


def one(text, **extra):
    inp = {"files": {MINI_PATH: text}}
    inp.update(extra)
    return inp


SKILL_FAIR = '''
[[skill]]
id = "zap"
steps = [
  { at_ms = 0,   do = "telegraph", shape = "line", target = "nearest", size = 400, ms = 400 },
  { at_ms = 400, do = "emit", pattern = "aimed", target = "nearest" },
]
'''

# ---------------------------------------------------------------- cases

FILES = {}


def case(file, cid, description, section, inp, codes=None, tags=None):
    """codes: the problem codes the case is written to produce, in order (checked here)."""
    res = check_npc_pack(inp)
    got = [p["code"] for p in res["problems"]]
    want = codes or []
    assert got == want, f"{cid}: wanted {want}, got {got}: {res['problems']}"
    c = {"id": cid, "description": description, "section": section, "op": "check_npc_pack",
         "input": inp, "expect": {"ok": res}}
    if tags:
        c["tags"] = tags
    FILES.setdefault(file, []).append(c)


def neg(file, cid, description, section, inp, codes):
    case(file, cid, description, section, inp, codes, ["negative"])


def build():
    # ---- the example packs
    case("examples", "rift-pack-clean", "A boss with parts, emitters, phases, enrage and an encounter, an elite "
         "guard with phases, and a swarm mob with a spawner: no problems.", "checking-a-pack",
         {"files": RIFT_FILES, "settings": RIFT_SETTINGS, "regions": RIFT_REGIONS, "reserved_ships": [7, 8]})
    case("examples", "dock-pack-clean", "A quest-giver with a dialogue tree, an escort target and a raider "
         "filled in by spawner parameters, with places and rewards: no problems.", "checking-a-pack",
         {"files": DOCK_FILES, "settings": []})
    case("examples", "beacon-pack-clean", "An NPC whose health is a pack setting: no problems, and the standard "
         "block gains its Prominence and Enabled keys.", "standard-settings",
         {"files": {"server/npcs/beacon.npc.toml": BEACON},
          "settings": [{"key": "BeaconHp", "type": "int", "default": 5000, "min": 500, "max": 50000}]})
    case("examples", "empty-pack", "A pack with no NPC files is valid and gives the standard block alone.",
         "standard-settings", {"files": {}, "settings": []})
    case("examples", "other-files-ignored", "Files outside the paths the page defines are not checked.",
         "pack-layout", {"files": {MINI_PATH: MINI, "server/npcs/notes.txt": "not toml [", "server/main.lua": "x"}})
    case("examples", "rift-pack-no-map", "Without the map's regions, names that are not places are not checked.",
         "place-references", {"files": RIFT_FILES, "settings": RIFT_SETTINGS})

    # ---- each error code
    E = "errors"
    neg(E, "toml-syntax", "A file that is not TOML.", "problems",
        one('format = 1\nid = "drone\n'), ["toml_syntax"])
    neg(E, "missing-field", "stats.hp is required.", "stats",
        one(mini(replace={"hp = 500\n": ""})), ["missing_field"])
    neg(E, "missing-field-stats", "The [stats] table is required.", "the-npc-file",
        one('format = 1\nid = "drone"\nname = "Test Drone"\n[behaviour]\ninitial = "idle"\n'
            'states = [ { id = "idle", kind = "idle" } ]\n'), ["missing_field"])
    neg(E, "wrong-type", "level must be a whole number.", "identity",
        one(mini(top='level = "5"')), ["wrong_type"])
    neg(E, "wrong-type-float-for-int", "A float is not a whole number.", "values",
        one(mini(replace={"hp = 500": "hp = 500.0"})), ["wrong_type"])
    neg(E, "out-of-range", "level above 99.", "identity",
        one(mini(top="level = 120")), ["out_of_range"])
    neg(E, "out-of-range-fraction", "A number range is written as the page gives it.", "scale",
        one(mini(extra="\n[scale]\nrate_per_player = 1.5\n")), ["out_of_range"])
    # since 0.16.0: flight, reactions, jobs and aim
    neg(E, "flight-bad-value", "flight is ship or drone.", "identity",
        one(mini(top='flight = "glider"')), ["bad_value"])
    neg(E, "state-flight-bad-value", "A state's flight is ship or drone.", "behaviours",
        one(mini(replace={'kind = "idle"': 'kind = "idle", flight = "hover"'})), ["bad_value"])
    neg(E, "state-hit-bad-value", "A state's hit reaction is turn, evade, flinch or none.", "behaviours",
        one(mini(replace={'kind = "idle"': 'kind = "idle", hit = "dodge"'})), ["bad_value"])
    neg(E, "state-evade-bad-value", "A state's evade is away or jink.", "behaviours",
        one(mini(replace={'kind = "idle"': 'kind = "idle", evade = "roll"'})), ["bad_value"])
    neg(E, "chase-strafe-bad-value", "A chase's strafe is none, cw or ccw.", "behaviours",
        one(mini(replace={'kind = "idle"': 'kind = "chase", strafe = "left"'})), ["bad_value"])
    neg(E, "aim-arc-out-of-range", "aim_arc_deg above 180.", "emits-and-telegraphs",
        one(mini(extra='\n[[skill]]\nid = "pew"\nunfair_ok = true\nsteps = [ { do = "emit", pattern = "aimed", '
                       'target = "nearest", aim_arc_deg = 181 } ]\n')), ["out_of_range"])
    neg(E, "aim-bad-value", "aim is direct or lead.", "emits-and-telegraphs",
        one(mini(extra='\n[[skill]]\nid = "pew"\nunfair_ok = true\nsteps = [ { do = "emit", pattern = "aimed", '
                       'target = "nearest", aim = "predict" } ]\n')), ["bad_value"])
    case("values", "flight-and-jobs", "Every 0.16.0 key checks clean: flight on the NPC and a state, hit and evade "
         "reactions, a strafing chase, a hit transition, and lead aim with an arc.", "behaviours",
         one(mini(top='flight = "ship"', replace={
             'states = [ { id = "idle", kind = "idle" } ]':
                 'states = [ { id = "idle", kind = "idle", flight = "drone", hit = "evade", evade = "jink" }, '
                 '{ id = "fight", kind = "chase", strafe = "ccw", hit = "flinch" } ]\n'
                 'on = [ { from = "idle", when = "hit", to = "fight" } ]'},
             extra='\n[[skill]]\nid = "pew"\nunfair_ok = true\nsteps = [ { do = "emit", pattern = "aimed", '
                   'target = "nearest", aim = "lead", aim_arc_deg = 20 } ]\n')))
    neg(E, "bad-length", "title longer than 32 bytes.", "identity",
        one(mini(top='title = "The Warden of the Long Forgotten Rift"')), ["bad_length"])
    neg(E, "too-many", "Seven dialogue options.", "dialogue",
        one(mini(top='attitude = "friendly"', extra='\n[dialogue]\nstart = "a"\n[[dialogue.node]]\nid = "a"\n'
                 'text = "Hello."\noptions = [' + ", ".join('{ text = "o", do = "end" }' for _ in range(7)) + "]\n")),
        ["too_many"])
    neg(E, "too-few", "A behaviour with no states.", "behaviour",
        one(mini(replace={'states = [ { id = "idle", kind = "idle" } ]': "states = []"})), ["too_few"])
    neg(E, "bad-id", "An id with capitals.", "values",
        one(mini(replace={'id = "drone"': 'id = "Drone"'})), ["bad_id"])
    neg(E, "bad-id-trailing-newline", "An id whose text ends in a newline is not an id.", "values",
        one(mini(replace={'id = "drone"': 'id = "drone\\n"'})), ["bad_id"])
    neg(E, "bad-value", "attitude must be one of its words.", "identity",
        one(mini(top='attitude = "angry"')), ["bad_value"])
    neg(E, "duplicate-id", "Two states with one id.", "behaviour",
        one(mini(replace={'states = [ { id = "idle", kind = "idle" } ]':
                          'states = [ { id = "idle", kind = "idle" }, { id = "idle", kind = "hold" } ]'})),
        ["duplicate_id"])
    neg(E, "unsupported-format", "format 2 is refused before anything else is read.", "the-npc-file",
        one(mini(replace={"format = 1": "format = 2", 'name = "Test Drone"': "name = 7"})), ["unsupported_format"])
    neg(E, "id-mismatch", "The id must match the file name.", "identity",
        one(mini(replace={'id = "drone"': 'id = "other"'})), ["id_mismatch"])
    neg(E, "bad-name", "A name with a space at the start.", "identity",
        one(mini(replace={'name = "Test Drone"': 'name = " Test Drone"'})), ["bad_name"])
    neg(E, "bad-name-too-long", "A name longer than the classic 20 characters.", "identity",
        one(mini(replace={'name = "Test Drone"': 'name = "The Very Long Test Drone"'})), ["bad_name"])
    neg(E, "bad-path", "hooks must be a .lua file under scripts/.", "identity",
        one(mini(top='hooks = "drone.lua"')), ["bad_path"])
    neg(E, "bad-path-component-trailing-newline", "A directory name ends in a newline.", "identity",
        one(mini(top='hooks = "scripts/sub\\n/drone.lua"')), ["bad_path"])
    neg(E, "bad-pack-id-trailing-newline", "A banner pack id ends in a newline.", "pack-rewards",
        {"files": {"server/rewards.toml": 'uses_banners = ["example.dock\\n"]\n'}}, ["bad_pack_id"])
    neg(E, "bad-param-key-trailing-newline", "A spawner parameter key ends in a newline.", "spawners",
        {"files": {"server/npcs/drone.npc.toml": mini(),
                   "server/spawners.toml": '[[spawner]]\nnpc = "drone"\nregion = "yard"\n'
                                           'params = { "path\\n" = "lane" }\n'}}, ["bad_param"])
    neg(E, "bad-fn-trailing-newline", "A script function name ends in a newline.", "script-extension-points",
        hooked(mini(top='hooks = "scripts/drone.lua"',
                    replace={'{ id = "idle", kind = "idle" }':
                             '{ id = "idle", kind = "script", fn = "think\\n" }'})), ["bad_fn"])
    neg(E, "bad-pack-id", "A banner pack id with a space.", "pack-rewards",
        {"files": {"server/rewards.toml": 'uses_banners = ["Bad Pack"]\n'}}, ["bad_pack_id"])
    neg(E, "bad-param", "A parameter name with capitals.", "spawn-parameters",
        one(mini(replace={'{ id = "idle", kind = "idle" }': '{ id = "idle", kind = "patrol", path = "$Route" }'})),
        ["bad_param"])
    neg(E, "bad-param-trailing-newline", "A parameter whose name ends in a newline is not a parameter.",
        "spawn-parameters",
        one(mini(replace={'{ id = "idle", kind = "idle" }':
                          '{ id = "idle", kind = "patrol", path = "$route\\n" }'})),
        ["bad_param"])
    neg(E, "bad-fn", "A script function name that starts with a digit.", "script-extension-points",
        hooked(mini(top='hooks = "scripts/drone.lua"',
                    replace={'{ id = "idle", kind = "idle" }': '{ id = "idle", kind = "script", fn = "1think" }'})),
        ["bad_fn"])
    neg(E, "conflict", "rewards may name a loot table or list drops, not both.", "rewards",
        {"files": {MINI_PATH: mini(extra='\n[rewards]\nloot = "drone"\ndrops = [ { credits = 5 } ]\n'),
                   "server/loot/drone.toml": "drops = [ { credits = 5 } ]\n"}}, ["conflict"])
    neg(E, "conflict-drop-kinds", "A drop gives one kind of thing.", "loot-tables",
        {"files": {"server/loot/drone.toml": 'drops = [ { credits = 5, item = "scrap" } ]\n'}}, ["conflict"])
    neg(E, "needs-one", "A leash needs a region or a radius.", "behaviour",
        one(mini(replace={'initial = "idle"': 'initial = "idle"\nleash = {}'})), ["needs_one"])
    neg(E, "needs-one-drop", "A drop with nothing to give.", "loot-tables",
        {"files": {"server/loot/drone.toml": "drops = [ { chance = 0.5 } ]\n"}}, ["needs_one"])
    neg(E, "min-over-max", "chase keep with its low value above its high value.", "behaviours",
        one(mini(replace={'{ id = "idle", kind = "idle" }': '{ id = "idle", kind = "chase", keep = [400, 100] }'})),
        ["min_over_max"])
    neg(E, "min-over-max-scale", "min_players above max_players.", "scale",
        one(mini(extra="\n[scale]\nmin_players = 8\nmax_players = 4\n")), ["min_over_max"])
    neg(E, "not-below-enrage", "enrage.soft_at must come before hard_at.", "enrage",
        one(mini(extra="\n[enrage]\nsoft_at = 300\nhard_at = 300\n")), ["not_below"])
    neg(E, "not-below-phase", "Each phase's until_hp is below the one before it.", "phases",
        one(mini(extra='\n[[phase]]\nid = "a"\nuntil_hp = 0.5\n[[phase]]\nid = "b"\nuntil_hp = 0.6\n')),
        ["not_below"])
    neg(E, "unknown-ref", "initial names a state that does not exist.", "behaviour",
        one(mini(replace={'initial = "idle"': 'initial = "sleep"'})), ["unknown_ref"])
    neg(E, "unknown-ref-npc", "A summon names an NPC the pack lacks.", "steps",
        one(mini(extra='\n[[phase]]\nid = "a"\non_enter = [ { do = "summon", npc = "ghost" } ]\n')), ["unknown_ref"])
    neg(E, "unknown-ref-loot", "rewards.loot names a table the pack lacks.", "rewards",
        one(mini(extra='\n[rewards]\nloot = "missing"\n')), ["unknown_ref"])
    neg(E, "not-emitter", "A skill's emitters names a part that is not an emitter.", "parts-and-emitters",
        one(mini(extra='\n[[part]]\nid = "nose"\nradius = 8\n\n[[skill]]\nid = "s"\nemitters = ["nose"]\n'
                 'steps = [ { do = "emit", pattern = "ring" } ]\n')), ["not_emitter"])
    neg(E, "too-many-emitters", "More than 7 emitters, counting emitting parts.", "parts-and-emitters",
        one(mini(extra="".join(f'\n[[part]]\nid = "p{i}"\nradius = 8\nemitter = true\n' for i in range(4))
                 + "".join(f'\n[[emitter]]\nid = "e{i}"\nship = 2\nat = [100, 100]\n' for i in range(4)))),
        ["too_many"])
    neg(E, "missing-file", "hooks names a file the pack lacks.", "identity",
        one(mini(top='hooks = "scripts/drone.lua"')), ["missing_file"])
    neg(E, "bad-condition", "A skill condition that does not parse.", "conditions",
        one(mini(extra=SKILL_FAIR.replace('id = "zap"', 'id = "zap"\nwhen = "hp >> 0.2"'))), ["bad_condition"])
    neg(E, "bad-condition-context", "A dialogue condition may not test the NPC's health.", "conditions",
        one(mini(top='attitude = "friendly"', extra='\n[dialogue]\nstart = "a"\n[[dialogue.node]]\nid = "a"\n'
                 'text = "Hello."\noptions = [ { text = "Bye.", do = "end", if = "hp < 0.5" } ]\n')),
        ["bad_condition"])
    neg(E, "bad-condition-quest-state", "A quest state must be none, active, done or failed.", "conditions",
        one(mini(top='attitude = "friendly"', extra='\n[dialogue]\nstart = "a"\n[[dialogue.node]]\nid = "a"\n'
                 'text = "Hello."\noptions = [ { text = "Bye.", do = "end", if = "quest:run = started" } ]\n')),
        ["bad_condition"])
    neg(E, "bad-condition-too-deep", "A skill condition nested more than 64 levels deep in ( and not.",
        "conditions",
        one(mini(extra=SKILL_FAIR.replace('id = "zap"', 'id = "zap"\nwhen = "' + "("*65 + "shielded" + ")"*65 +
                                    '"'))),
        ["bad_condition"])
    neg(E, "bad-condition-too-many-not", "Sixty-five nots is deeper than 64 levels.", "conditions",
        one(mini(extra=SKILL_FAIR.replace('id = "zap"', 'id = "zap"\nwhen = "' + "not "*65 + "shielded" + '"'))),
        ["bad_condition"])
    neg(E, "bad-event", "hp in an event is a fraction from 0 to 1.", "events",
        one(mini(replace={'states = [ { id = "idle", kind = "idle" } ]':
                          'states = [ { id = "idle", kind = "idle" } ]\non = [ { from = "idle", when = "hp < 2", '
                          'to = "idle" } ]'})), ["bad_event"])
    neg(E, "bad-event-phase", "phase n is 1 to 8.", "events",
        one(mini(extra='\n[dialogue]\nbarks = [ { when = "phase 9", lines = ["Nine."] } ]\n')), ["bad_event"])
    neg(E, "place-kind", "wander's region names a path place.", "place-references",
        {"files": {MINI_PATH: mini(replace={'{ id = "idle", kind = "idle" }':
                                            '{ id = "idle", kind = "wander", region = "route" }'}),
                   "server/places.toml": "[path]\nroute = [[100, 100], [200, 200]]\n"}}, ["place_kind"])
    neg(E, "place-kind-region-as-path", "A map region is not a path.", "place-references",
        one(mini(replace={'{ id = "idle", kind = "idle" }': '{ id = "idle", kind = "patrol", path = "yard" }'}),
            regions=["yard"]), ["place_kind"])
    neg(E, "setting-type", "A number may refer only to an int or number setting.", "setting-references",
        one(mini(replace={"hp = 500": 'hp = { setting = "Mode", default = 500 }'}),
            settings=[{"key": "Mode", "type": "choice", "default": "a", "choices": ["a", "b"]}]), ["setting_type"])
    neg(E, "setting-type-number-for-int", "A whole-number field may not refer to a number setting.",
        "setting-references",
        one(mini(replace={"hp = 500": 'hp = { setting = "Hp", default = 500 }'}),
            settings=[{"key": "Hp", "type": "number", "default": 500}]), ["setting_type"])
    neg(E, "setting-type-place", "An area may refer only to a region setting.", "setting-references",
        one(mini(replace={'{ id = "idle", kind = "idle" }':
                          '{ id = "idle", kind = "wander", region = { setting = "Route" } }'}),
            settings=[{"key": "Route", "type": "path"}]), ["setting_type"])
    neg(E, "setting-reference-default-range", "A reference's default must fit the field.", "setting-references",
        one(mini(replace={"hp = 500": 'hp = { setting = "Hp", default = 0 }'}),
            settings=[{"key": "Hp", "type": "int", "default": 500}]), ["out_of_range"])
    neg(E, "setting-reference-no-default", "A number's reference needs a default.", "setting-references",
        one(mini(replace={"hp = 500": 'hp = { setting = "Hp" }'}),
            settings=[{"key": "Hp", "type": "int", "default": 500}]), ["missing_field"])
    neg(E, "setting-clash", "A pack setting may not take a standard setting's name, in any case.",
        "standard-settings",
        {"files": {MINI_PATH: MINI}, "settings": [{"key": "difficulty", "type": "int", "default": 1}]},
        ["setting_clash"])
    for cid, description, settings, codes in (
            ("settings-not-a-list", "settings given as a number is reported (since 0.9.0).", 5, ["wrong_type"]),
            ("settings-entry-not-an-object", "A settings entry that is not an object is reported (since 0.9.0).",
             ["Hp"], ["wrong_type"]),
            ("settings-entry-missing-members", "A settings entry without key and type is reported, each member "
             "in turn (since 0.9.0).", [{"default": 1}], ["missing_field", "missing_field"]),
            ("settings-key-not-text", "A settings entry whose key is not text is reported (since 0.9.0).",
             [{"key": 7, "type": "int"}], ["wrong_type"]),
            ("settings-null", "settings given as null is not a list, and is reported (since 0.9.0).", None,
             ["wrong_type"]),
            ("settings-min-max-not-numbers", "A settings entry whose min and max are not numbers is reported, "
             "min then max (since 0.9.0).", [{"key": "Waves", "type": "int", "min": "1", "max": None}],
             ["wrong_type", "wrong_type"]),
            ("settings-form-before-clash", "Every entry's form is checked before any setting_clash: the clash "
             "in the first entry is reported after the second entry's wrong_type (since 0.9.0).",
             [{"key": "Difficulty", "type": "int"}, 5], ["wrong_type", "setting_clash"])):
        neg(E, cid, description, "operations", {"files": {MINI_PATH: MINI}, "settings": settings}, codes)
    for cid, description, change, codes in (
            ("files-not-an-object", "files given as a list is reported (since 0.9.0), and the check goes on with "
             "no files.", {"files": []}, ["wrong_type"]),
            ("file-not-text", "A file given as a number is reported, with the file's path and no where (since "
             "0.9.0), and is not checked.", {"files": {MINI_PATH: MINI, "server/places.toml": 5}}, ["wrong_type"]),
            ("reserved-ships-not-a-list", "reserved_ships given as a number is reported (since 0.9.0).",
             {"reserved_ships": 3}, ["wrong_type"]),
            ("reserved-ship-not-a-whole-number", "A reserved ship given as text is reported (since 0.9.0).",
             {"reserved_ships": [3, "2"]}, ["wrong_type"]),
            ("npc-emit-budget-not-a-whole-number", "npc_emit_budget given as text is reported, and the check "
             "uses the default (since 0.9.0).", {"npc_emit_budget": "lots"}, ["wrong_type"]),
            ("banner-packs-not-an-object", "banner_packs given as a list is reported, and the check goes on as "
             "if it were absent (since 0.9.0).", {"banner_packs": []}, ["wrong_type"]),
            ("banner-pack-keys-not-a-list", "A banner pack's keys given as text are reported (since 0.9.0).",
             {"banner_packs": {"example.dock": "anchor"}}, ["wrong_type"]),
            ("banner-pack-key-not-text", "A banner pack key given as a number is reported (since 0.9.0).",
             {"banner_packs": {"example.dock": ["anchor", 2]}}, ["wrong_type"])):
        neg(E, cid, description, "operations", {"files": {MINI_PATH: MINI}} | change, codes)
    # 0.10.0 (a vector for 0.9.0's order): every input group at once, in the order of the check's input
    mixed = {"files": {MINI_PATH: MINI, "server/places.toml": 5}, "settings": [{"key": "Difficulty", "type": "int"},
             7], "regions": 5, "reserved_ships": [3, "2"], "npc_emit_budget": None,
             "banner_packs": {"example.dock": ["anchor", 2]}}
    neg(E, "input-groups-in-order", "Problems in every input group are reported in one order: the settings' form, "
        "any setting_clash, then regions, files, reserved_ships, npc_emit_budget and banner_packs, and the pack's "
        "files after (since 0.9.0).", "operations", mixed, ["wrong_type", "setting_clash"] + ["wrong_type"] * 5)
    assert [(p["file"], p["where"]) for p in check_npc_pack(mixed)["problems"]] == [
        (None, "settings[1]"), (None, "settings"), (None, "regions"), ("server/places.toml", None),
        (None, "reserved_ships[1]"), (None, "npc_emit_budget"), (None, "banner_packs.example.dock[1]")]
    neg(E, "settings-bad-min-not-declared", "A settings entry whose min is not a number is reported and "
        "declares nothing (since 0.9.0): a reference to its key is to an unknown setting.", "operations",
        one(mini(replace={"hp = 500": 'hp = { setting = "DroneHp", default = 500 }'}),
            settings=[{"key": "DroneHp", "type": "int", "min": "1"}]), ["wrong_type", "unknown_setting"])
    neg(E, "settings-bad-entry-not-declared", "A settings entry without a type is reported and declares "
        "nothing (since 0.9.0): a reference to its key is to an unknown setting.", "operations",
        one(mini(replace={"hp = 500": 'hp = { setting = "DroneHp", default = 500 }'}),
            settings=[{"key": "DroneHp", "default": 500}]), ["missing_field", "unknown_setting"])
    neg(E, "needs-hooks", "A script condition in an NPC without hooks.", "script-extension-points",
        one(mini(extra=SKILL_FAIR.replace('id = "zap"', 'id = "zap"\nwhen = "script:ready"'))), ["needs_hooks"])
    neg(E, "bad-weapon", "The mines pattern lays mines only.", "emit-patterns",
        one(mini(extra='\n[[skill]]\nid = "m"\nsteps = [ { do = "emit", pattern = "mines", weapon = "bullet" } ]\n')),
        ["bad_weapon"])
    for cid, what, value in (("regions-a-number", "a number", 5), ("regions-a-boolean", "true", True),
                             ("regions-a-string", 'the text "yard" (once matched by substring)', "yard")):
        neg(E, cid, f"regions given as {what} is reported (since 0.9.0), and the check goes on with no map, so "
            "the wander state's region \"pen\", in no map, gets no unknown_place warning.", "operations",
            {"files": {"server/npcs/drift.npc.toml": npc("drift", '[behaviour]\ninitial = "w"\nstates = [ { '
                                                     'id = "w", kind = "wander", region = "pen", speed = 300, '
                                                     'pause_ms = 500 } ]\n')},
             "regions": value}, ["wrong_type"])
    neg(E, "missing-param", "A spawner that leaves out the NPC's parameter.", "spawners",
        {"files": {"server/npcs/raider.npc.toml": RAIDER,
                   "server/spawners.toml": '[[spawner]]\nnpc = "raider"\nregion = "yard"\n'
                                           'params = { path = "lane" }\n'}}, ["missing_param"])
    neg(E, "phase-no-end", "Only the last phase may lack an end.", "phases",
        one(mini(extra='\n[[phase]]\nid = "a"\n[[phase]]\nid = "b"\n')), ["phase_no_end"])
    neg(E, "telegraph-cone-needs-size2", "A cone's size2 is its arc and is required.", "steps",
        one(mini(extra='\n[[skill]]\nid = "c"\nsteps = [ { do = "telegraph", shape = "cone", size = 300, ms = 400 } ]\n')),
        ["missing_field"])
    neg(E, "rain-gaps", "rain needs fewer gaps than columns.", "emit-patterns",
        one(mini(extra='\n[[skill]]\nid = "r"\nsteps = [ { do = "emit", pattern = "rain", at = [800, 800], '
                 'columns = 4, gaps = 4 } ]\n'.replace("[800, 800]", '"yard"')), regions=["yard"]),
        ["out_of_range"])
    neg(E, "places-duplicate", "A name used in two kinds of place.", "places",
        {"files": {"server/places.toml": "[circle]\nyard = { x = 10, y = 10, r = 5 }\n[point]\nyard = [1, 1]\n"}},
        ["duplicate_id"])
    neg(E, "places-gate-point", "A gate list names areas, not points.", "places",
        {"files": {"server/places.toml": '[point]\np = [1, 1]\n[circle]\nc = { x = 10, y = 10, r = 5 }\n'
                                         '[gates]\nrun = ["c", "p"]\n'}}, ["place_kind"])
    neg(E, "error-stops-file", "A file reports its first error only, and its warnings are dropped; other "
        "files are still checked.", "order",
        {"files": {MINI_PATH: mini(top='colour = "red"\nlevel = 0'),
                   "server/npcs/other.npc.toml": mini(replace={'id = "drone"': 'id = "other"'}, top='colour = "red"')}},
        ["out_of_range", "unknown_key"])

    # ---- warnings
    W = "warnings"
    case(W, "unknown-key", "A key the format does not define is a warning, so later formats can add keys.",
         "warnings", one(mini(top='colour = "red"')), ["unknown_key"])
    case(W, "unknown-setting", "A reference to a setting the pack does not declare uses its default.",
         "setting-references", one(mini(replace={"hp = 500": 'hp = { setting = "DroneHp", default = 500 }'})),
         ["unknown_setting"])
    case(W, "unknown-place", "With the map's regions given, a name that is neither a place nor a region.",
         "place-references", one(mini(replace={'{ id = "idle", kind = "idle" }':
                                               '{ id = "idle", kind = "guard", at = "nowhere" }'}), regions=["yard"]),
         ["unknown_place"])
    case(W, "regions-object-form", "regions in the object form run_npc takes: its keys are the region names, so a "
         "reference to one of them is known, and one that is not warns.", "place-references",
         one(mini(replace={'initial = "idle"': 'initial = "a"',
                           '{ id = "idle", kind = "idle" }':
                               '{ id = "a", kind = "guard", at = "yard" }, '
                               '{ id = "b", kind = "guard", at = "nowhere" }'}),
             regions={"yard": {"tiles": [[64, 64, 40, 20]]}, "post": {"x": 1400, "y": 1400, "w": 200, "h": 200}}),
         ["unknown_place"])
    case(W, "unknown-item", "A drop of an item that rewards.toml does not list.", "loot-tables",
         {"files": {"server/rewards.toml": 'items = [ { id = "scrap", name = "Scrap" } ]\n',
                    "server/loot/drone.toml": 'drops = [ { item = "gear" } ]\n'}}, ["unknown_item"])
    case(W, "unknown-token", "A text token that is not one of the four.", "text-tokens",
         one(mini(top='attitude = "friendly"', extra='\n[dialogue]\ngreeting = "Hello, $pilot."\n')),
         ["unknown_token"])
    case(W, "unfair-skill", "An aimed emit at 0 ms with no telegraph.", "warnings",
         one(mini(extra='\n[[skill]]\nid = "s"\nsteps = [ { do = "emit", pattern = "aimed", target = "nearest" } ]\n')),
         ["unfair_skill"])
    case(W, "unfair-ok", "unfair_ok turns the fairness warning off.", "warnings",
         one(mini(extra='\n[[skill]]\nid = "s"\nunfair_ok = true\n'
                  'steps = [ { do = "emit", pattern = "aimed", target = "nearest" } ]\n')))
    case(W, "late-aimed-emit-is-fair", "An aimed emit 300 ms or more into the skill needs no telegraph.",
         "warnings",
         one(mini(extra='\n[[skill]]\nid = "s"\nsteps = [ { at_ms = 300, do = "emit", pattern = "aimed", '
                  'target = "nearest" } ]\n')))
    case(W, "emit-budget", "A skill that can fire 80 projectiles in one second.", "warnings",
         one(mini(extra='\n[[skill]]\nid = "s"\nsteps = [ { do = "emit", pattern = "spread", count = 40, '
                  'arc_deg = 360, shots = 2, every_ms = 100 } ]\n')), ["emit_budget"])
    case(W, "emit-budget-sweep", "A sweep's shots come from its angles: 0 to 720 by 1 every 10 ms.", "warnings",
         one(mini(extra='\n[[skill]]\nid = "s"\nsteps = [ { do = "emit", pattern = "sweep", from_deg = 0, '
                  'to_deg = 720, step_deg = 1, every_ms = 10 } ]\n')), ["emit_budget"])
    case(W, "emit-budget-repeat", "Repeats count: 2 × 31 projectiles 100 ms apart.", "warnings",
         one(mini(extra='\n[[skill]]\nid = "s"\nrepeat = 2\nrepeat_gap_ms = 100\n'
                  'steps = [ { do = "emit", pattern = "spread", count = 31, arc_deg = 90 } ]\n')), ["emit_budget"])
    case(W, "emit-budget-input", "The NPC budget is an input.", "warnings",
         one(mini(extra='\n[[skill]]\nid = "s"\nsteps = [ { do = "emit", pattern = "spread", count = 31, '
                  'arc_deg = 90 } ]\n'), npc_emit_budget=30), ["emit_budget"])
    case(W, "ship-not-reserved", "An NPC flying a ship type the arena does not reserve.", "warnings",
         one(MINI, reserved_ships=[7, 8]), ["ship_not_reserved"])
    case(W, "hostile-talk", "A hostile NPC with dialogue nodes.", "dialogue",
         one(mini(extra='\n[dialogue]\nstart = "a"\n[[dialogue.node]]\nid = "a"\ntext = "Hello."\n')),
         ["hostile_talk"])
    case(W, "stat-item", "An item that is not cosmetic.", "pack-rewards",
         {"files": {"server/rewards.toml": 'items = [ { id = "booster", name = "Booster", cosmetic = false } ]\n'}},
         ["stat_item"])
    case(W, "warnings-in-order", "Warnings come in the order the checks find them: the walk, then references, "
         "then the file's own checks.", "order",
         one(mini(top='colour = "red"', replace={"hp = 500": 'hp = { setting = "DroneHp", default = 500 }'},
                  extra='\n[[skill]]\nid = "s"\nsteps = [ { do = "emit", pattern = "aimed", target = "nearest" } ]\n'),
             reserved_ships=[7]),
         ["unknown_key", "unknown_setting", "ship_not_reserved", "unfair_skill"])

    # ---- values that check clean
    V = "values"
    case(V, "conditions-player", "A dialogue condition with parentheses, not, items, standing, flags and titles.",
         "conditions",
         one(mini(top='attitude = "friendly"', extra='\n[dialogue]\nstart = "a"\n[[dialogue.node]]\nid = "a"\n'
                  'text = "Hello, $name."\noptions = [ { text = "Bye.", do = "end", if = "(level >= 10 or '
                  'items:scrap >= 3) and not flag:met and standing:dock > -5 and title:pilot != 0 or world:storm" } ]\n'
                  .replace(" and title:pilot != 0", " and title:pilot"))))
    case(V, "conditions-npc", "A skill condition on health, phase, players and a part.", "conditions",
         one(mini(extra='\n[[part]]\nid = "core"\nradius = 10\n' +
                  SKILL_FAIR.replace('id = "zap"', 'id = "zap"\nwhen = "hp <= 0.5 and phase = 2 and players > 3 and '
                                     'part:core and not shielded"'))))
    case(V, "condition-depth-64", "A skill condition nested exactly 64 levels deep is allowed.", "conditions",
         one(mini(extra=SKILL_FAIR.replace('id = "zap"', 'id = "zap"\nwhen = "' + "("*64 + "shielded" + ")"*64 +
                                     '"'))))
    case(V, "events-all", "Every event form.", "events",
         one(mini(replace={'states = [ { id = "idle", kind = "idle" } ]':
                           'states = [ { id = "idle", kind = "idle" } ]\non = [' + ", ".join(
                               f'{{ from = "*", when = "{w}", to = "idle" }}' for w in [
                                   "aggro", "attacked", "no_target", "leash", "home_reached", "ally_attacked",
                                   "hp < 0.5", "hp >= 0.5", "player_near 300", "player_far 900", "timer 5000",
                                   "phase 2", "signal wake_up"]) + "]"})))
    case(V, "setting-reference-int", "A whole number refers to an int setting; the summary lists it.",
         "setting-references",
         one(mini(replace={"hp = 500": 'hp = { setting = "DroneHp", default = 500 }'}),
             settings=[{"key": "DroneHp", "type": "int", "default": 800, "min": 100, "max": 5000}]))
    case(V, "setting-reference-case", "A reference matches the setting's key without regard to case.",
         "setting-references",
         one(mini(replace={"hp = 500": 'hp = { setting = "dronehp", default = 500 }'}),
             settings=[{"key": "DroneHp", "type": "int", "default": 800}]))
    case(V, "setting-reference-places", "Areas, points and paths refer to region, point and path settings.",
         "setting-references",
         one(mini(replace={'states = [ { id = "idle", kind = "idle" } ]':
                           'states = [ { id = "idle", kind = "wander", region = { setting = "Field" } },\n'
                           '  { id = "post", kind = "guard", at = { setting = "Post" } },\n'
                           '  { id = "walk", kind = "patrol", path = { setting = "Route" } } ]'}),
             settings=[{"key": "Field", "type": "region"}, {"key": "Post", "type": "point"},
                       {"key": "Route", "type": "path"}]))
    case(V, "spawn-parameters", "Parameters in several fields are listed once each, in order.", "spawn-parameters",
         one(mini(replace={'states = [ { id = "idle", kind = "idle" } ]':
                           'states = [ { id = "idle", kind = "escort", who = "$charge", path = "$route" },\n'
                           '  { id = "go", kind = "patrol", path = "$route" } ]'})))
    case(V, "places-all-kinds", "Every kind of place, used by fields that accept it.", "places",
         {"files": {"server/places.toml": DOCK_PLACES,
                    MINI_PATH: mini(replace={'states = [ { id = "idle", kind = "idle" } ]':
                                             'states = [ { id = "idle", kind = "wander", region = "reef" },\n'
                                             '  { id = "a", kind = "guard", at = "wp1" },\n'
                                             '  { id = "b", kind = "guard", at = "south_docks" },\n'
                                             '  { id = "c", kind = "patrol", path = "lantern_route_2" },\n'
                                             '  { id = "d", kind = "orbit", center = [4000, 4000], radius = 100 } ]'})}})
    case(V, "inline-path", "A path written as points.", "place-references",
         one(mini(replace={'{ id = "idle", kind = "idle" }':
                           '{ id = "idle", kind = "patrol", path = [[100, 100], [400, 100], [400, 400]], '
                           'loop = "pingpong", wait_ms = 500 }'})))
    case(V, "loot-file", "A loot table with every kind of drop and a generous variant.", "loot-tables",
         {"files": {"server/loot/drone.toml": VESPER_LOOT + '\n',
                    MINI_PATH: mini(extra='\n[rewards]\nxp = 40\nloot = "drone"\n')}})
    case(V, "pack-rewards", "Titles, looks, items and banner packs.", "pack-rewards",
         {"files": {"server/rewards.toml": DOCK_REWARDS}})
    case(V, "steps-all", "Every step kind.", "steps",
         hooked(mini(top='hooks = "scripts/drone.lua"', extra='''
[[part]]
id = "shell"
radius = 20
hp = 300

[[skill]]
id = "all"
steps = [
  { at_ms = 0,    do = "telegraph", shape = "ring", size = 300, size2 = 100, ms = 500, hold_ms = 200 },
  { at_ms = 500,  do = "emit", pattern = "ring", count = 12 },
  { at_ms = 600,  do = "move", kind = "warp", to = "home" },
  { at_ms = 700,  do = "close", part = "shell" },
  { at_ms = 800,  do = "open", part = "shell" },
  { at_ms = 900,  do = "shield", ms = 1000 },
  { at_ms = 1900, do = "unshield" },
  { at_ms = 2000, do = "bricks", at = [[100, 100], [300, 100]], ms = 5000 },
  { at_ms = 2100, do = "summon", npc = "drone", count = 2, at = [500, 500] },
  { at_ms = 2200, do = "say", text = "Again!", to = "arena" },
  { at_ms = 2300, do = "signal", name = "wave_two" },
  { at_ms = 2400, do = "heal", fraction = 0.1 },
  { at_ms = 2500, do = "restore", parts = ["shell"] },
  { at_ms = 2600, do = "script", fn = "on_tick" },
  { at_ms = 2700, do = "emit", pattern = "script:fan_out" },
]
''')))
    case(V, "patterns-all", "Every built-in pattern with its fields.", "emit-patterns",
         one(mini(extra='''
[[skill]]
id = "all"
unfair_ok = true
steps = [
  { do = "emit", pattern = "aimed", target = "top_threat", lead = true, bounce = 2 },
  { do = "emit", pattern = "spread", angle_deg = 90, count = 5, arc_deg = 45, weapon = "bomb", level = 2 },
  { do = "emit", pattern = "ring", count = 16, inherit_velocity = true },
  { do = "emit", pattern = "spiral", arms = 3, start_deg = 10, step_deg = -12, shots = 5, every_ms = 50 },
  { do = "emit", pattern = "sweep", from_deg = 90, to_deg = -90, step_deg = 30, every_ms = 40 },
  { do = "emit", pattern = "rain", at = [2000, 2000], columns = 6, gaps = 1 },
  { do = "emit", pattern = "mines", count = 4, layout = "at", spacing = 64 },
  { do = "emit", pattern = "bomb", target = "farthest", shrapnel = 8 },
  { do = "emit", pattern = "thor", angle_deg = 270 },
  { do = "emit", pattern = "repel" },
]
'''.replace('at = [2000, 2000]', 'at = "yard"')), regions=["yard"]))
    case(V, "moves-all", "Every move kind, in skill steps and phase moves.", "moves",
         one(mini(extra='''
[[skill]]
id = "m"
steps = [
  { do = "move", kind = "to", to = [300, 300], speed = 400 },
  { do = "move", kind = "dash", to = "target", speed = 900, overshoot = 40 },
  { do = "move", kind = "warp", to = [900, 900] },
  { do = "move", kind = "orbit", center = [600, 600], radius = 200, dir = "ccw" },
  { do = "move", kind = "hold", face = "spin", spin_dps = 90 },
  { do = "move", kind = "path", path = [[0, 0], [100, 100]] },
]

[[phase]]
id = "p1"
until_ms = 30000
move = { kind = "orbit", center = [500, 500], radius = 150 }
skills = ["m"]

[[phase]]
id = "p2"
''')))
    case(V, "behaviours-all", "Every behaviour kind.", "behaviours",
         hooked(mini(top='hooks = "scripts/drone.lua"', replace={'states = [ { id = "idle", kind = "idle" } ]': '''states = [
  { id = "idle", kind = "idle", face = "target" },
  { id = "s1", kind = "patrol", path = [[0, 0], [50, 50]] },
  { id = "s2", kind = "wander", region = "yard" },
  { id = "s3", kind = "guard", at = [10, 10] },
  { id = "s4", kind = "chase", target = "nearest" },
  { id = "s5", kind = "flee", from = "nearest", to = [20, 20] },
  { id = "s6", kind = "follow", who = "leader", offset = [-40, 0] },
  { id = "s7", kind = "escort", who = "drone", defend_radius = 200 },
  { id = "s8", kind = "hold", at = "yard" },
  { id = "s9", kind = "orbit", center = "yard", radius = 80 },
  { id = "s10", kind = "dash", to = "target", overshoot = 30 },
  { id = "s11", kind = "warp", to = [5, 5] },
  { id = "s12", kind = "return", heal = true },
  { id = "s13", kind = "script", fn = "think" },
]'''}), regions=["yard"]))

# ---------------------------------------------------------------- run_npc

def npc(nid, body, name=None, hostile=True, hp=1000, ship=3, speed=200, top="", flight="drone"):
    """A small NPC file: identity, stats, and the rest as given. The cases written before 0.16.0 test other
    things than flight, so they fly as drones; flight=None leaves the key out (ship flight)."""
    fl = f'flight = "{flight}"\n' if flight else ""
    return (f'format = 1\nid = "{nid}"\nname = "{name or nid.title()}"\n'
            f'attitude = "{"hostile" if hostile else "friendly"}"\n{fl}{top}\n'
            f'[stats]\nhp = {hp}\nship = {ship}\nspeed = {speed}\n{body}')


def pl(pid, x, y, **kw):
    d = {"pid": pid, "name": f"Pilot{pid}", "track": [{"tick": 0, "x": x, "y": y}]}
    d.update(kw)
    return d


YARD = {"yard": {"x": 1000, "y": 1000, "w": 1000, "h": 1000}, "post": {"x": 1400, "y": 1400, "w": 200, "h": 200}}


# Tile-form map regions (npc 0.7.0): an L (a 40 x 20 tile bar over a 20 x 20
# tile leg, so the box's lower right quarter is not part of it) and a ring
# (a 40 x 40 tile square around a 16 x 16 tile hole, from four rectangles
# whose corners overlap). BOX is the pixel box
# around both, for checking that a case tells the shape from its box.
ELL = {"tiles": [[64, 64, 40, 20], [64, 84, 20, 20]]}
RING = {"tiles": [[64, 64, 40, 12], [64, 92, 40, 12], [64, 64, 12, 40], [92, 64, 12, 40]]}
BOX = {"x": 1024, "y": 1024, "w": 640, "h": 640}


def in_ell(x, y):
    return 1024 <= x < 1664 and 1024 <= y < 1344 or 1024 <= x < 1344 and 1344 <= y < 1664


def stops(o):
    """The points a run's NPC 0 rests at: two samples in a row at one place."""
    ps = [(e["x"], e["y"]) for e in o["events"] if e["ev"] == "pos"]
    return {ps[i] for i in range(1, len(ps)) if ps[i] == ps[i - 1]}


def in_hole(x, y):
    return 1216 <= x < 1472 and 1216 <= y < 1472


def run_case(file, cid, description, section, inp, check=None, tags=None):
    out = run_npc(inp)
    if check:
        assert check(out), f"{cid}: check failed: {json.dumps(out)[:3000]}"
    entry = {"id": cid, "description": description, "section": section, "op": "run_npc", "input": inp,
             "expect": {"ok": out}}
    if tags:
        entry["tags"] = tags
    FILES.setdefault(file, []).append(entry)


def bad_run_case(file, cid, description, section, inp):
    """An input the run refuses: the result is the bad_input error, and the case is negative."""
    out = run_npc(inp)
    assert out == {"error": "bad_input"}, f"{cid}: wanted bad_input, got {json.dumps(out)[:500]}"
    FILES.setdefault(file, []).append({"id": cid, "description": description, "section": section,
                                       "op": "run_npc", "input": inp, "expect": {"error": "bad_input"},
                                       "tags": ["negative"]})


def quest_run_case(file, cid, description, section, inp, check=None, tags=None):
    out = run_quest(inp)
    if check:
        assert check(out), f"{cid}: check failed: {json.dumps(out)[:4000]}"
    c = {"id": cid, "description": description, "section": section, "op": "run_quest", "input": inp,
         "expect": {"ok": out}}
    if tags:
        c["tags"] = tags
    FILES.setdefault(file, []).append(c)


def bad_quest_run_case(file, cid, description, section, inp):
    """A run_quest input the run refuses: the result is the bad_input error, and the case is negative."""
    out = run_quest(inp)
    assert out == {"error": "bad_input"}, f"{cid}: wanted bad_input, got {json.dumps(out)[:500]}"
    FILES.setdefault(file, []).append({"id": cid, "description": description, "section": section,
                                       "op": "run_quest", "input": inp, "expect": {"error": "bad_input"},
                                       "tags": ["negative"]})


def evs(out, ev, **kw):
    return [e for e in out["events"] if e["ev"] == ev and all(e.get(k) == v for k, v in kw.items())]


def build_run():
    B = "run-behaviours"
    run_case(B, "patrol-loops", "A patrol along a path of points, waiting 500 ms at each, looping.", "behaviour-kinds", {
        "files": {"server/npcs/walker.npc.toml": npc("walker", '[behaviour]\ninitial = "walk"\nstates = [ { id = "walk", '
                  'kind = "patrol", path = [[1000, 1000], [1100, 1000]], speed = 100, wait_ms = 500 } ]\n')},
        "spawns": [{"npc": "walker", "at": [1000, 1000]}], "ticks": 400, "sample_every": 50},
        lambda o: o["npcs"][0]["x"] in range(1000, 1101))
    run_case(B, "patrol-pingpong-once", "pingpong turns back at the ends; once stops at the last point.",
             "behaviour-kinds", {
        "files": {"server/npcs/a.npc.toml": npc("a", '[behaviour]\ninitial = "w"\nstates = [ { id = "w", kind = "patrol", '
                  'path = [[0, 0], [200, 0], [400, 0]], speed = 200, loop = "pingpong" } ]\n'),
                  "server/npcs/b.npc.toml": npc("b", '[behaviour]\ninitial = "w"\nstates = [ { id = "w", kind = "patrol", '
                  'path = [[0, 100], [300, 100]], speed = 200, loop = "once" } ]\n')},
        "spawns": [{"npc": "a", "at": [0, 0]}, {"npc": "b", "at": [0, 100]}], "ticks": 400, "sample_every": 100},
        lambda o: o["npcs"][1]["x"] == 300)
    run_case(B, "wander-in-region", "wander picks seeded points in its region and pauses between them.",
             "behaviour-kinds", {
        "files": {"server/npcs/drift.npc.toml": npc("drift", '[behaviour]\ninitial = "w"\nstates = [ { id = "w", '
                  'kind = "wander", region = "yard", speed = 300, pause_ms = 1000 } ]\n')},
        "regions": YARD, "seed": 11, "spawns": [{"npc": "drift", "at": [1500, 1500]}], "ticks": 600, "sample_every": 100})
    ell_wander = {
        "files": {"server/npcs/drift.npc.toml": npc("drift", '[behaviour]\ninitial = "w"\nstates = [ { id = "w", '
                  'kind = "wander", region = "ell", speed = 400, pause_ms = 2000 } ]\n')},
        "regions": {"ell": ELL}, "seed": 5, "spawns": [{"npc": "drift", "at": [1100, 1100]}], "ticks": 3000,
        "sample_every": 25}
    run_case(B, "region-l-shape-wander", "wander in an L-shaped map region (two tile rectangles): draws that land "
             "in the missing quarter of its box are drawn again, so every point it stops at is inside the L, in "
             "both of its arms.", "random-numbers", ell_wander,
             lambda o: all(in_ell(*p) for p in stops(o)) and any(x >= 1344 for x, _ in stops(o))
             and any(y >= 1344 for _, y in stops(o))
             and any(not in_ell(*p) for p in stops(run_npc(dict(ell_wander, regions={"ell": BOX})))))
    ring_leash = {
        "files": {"server/npcs/g.npc.toml": npc("g", '[behaviour]\ninitial = "guard"\naggro_radius = 600\n'
                  'leash = { region = "ring" }\nstates = [\n'
                  '  { id = "guard", kind = "idle" },\n  { id = "fight", kind = "chase", keep = [0, 20], speed = 300 },\n'
                  '  { id = "back", kind = "idle" },\n]\non = [\n'
                  '  { from = "guard", when = "aggro", to = "fight" },\n  { from = "*", when = "leash", to = "back" },\n]\n')},
        "regions": {"ring": RING}, "players": [pl(1, 1340, 1150, track=[{"tick": 0, "x": 1340, "y": 1150},
                                                                      {"tick": 300, "x": 1340, "y": 1340}])],
        "spawns": [{"npc": "g", "at": [1340, 1100]}], "ticks": 160, "sample_every": 20}
    run_case(B, "region-hole-leash", "An NPC leashed to a ring-shaped map region (four tile rectangles around a "
             "hole) chases a pilot into the hole: leash fires when it enters the hole, though it is still inside "
             "the region's box.", "aggro-threat-and-leash", ring_leash,
             lambda o: [e["why"] for e in evs(o, "state")] == ["aggro", "leash"]
             and in_hole(*next((e["x"], e["y"]) for e in evs(o, "pos") if e["tick"] >= evs(o, "leash")[0]["tick"]))
             and not evs(run_npc(dict(ring_leash, regions={"ring": BOX})), "leash"))
    run_case(B, "guard-and-chase", "A guard aggroes on a player inside its radius, chases to its band, and stops "
             "chasing when the player dies: aggro, then no_target.", "transitions", {
        "files": {"server/npcs/g.npc.toml": npc("g", '[behaviour]\ninitial = "guard"\naggro_radius = 400\nstates = [\n'
                  '  { id = "guard", kind = "guard", at = "post", radius = 50 },\n'
                  '  { id = "fight", kind = "chase", keep = [100, 200], speed = 300 },\n]\non = [\n'
                  '  { from = "guard", when = "aggro", to = "fight" },\n  { from = "fight", when = "no_target", to = "guard" },\n]\n')},
        "regions": YARD, "players": [pl(1, 1500, 1800)],
        "script": [{"tick": 300, "do": "death", "pid": 1}],
        "spawns": [{"npc": "g", "at": [1500, 1500]}], "ticks": 500, "sample_every": 100},
        lambda o: [e["why"] for e in evs(o, "state")] == ["aggro", "no_target"])
    run_case(B, "flee-on-low-hp", "hp < 0.25 sends it fleeing from the player who hurt it.", "transitions", {
        "files": {"server/npcs/f.npc.toml": npc("f", '[behaviour]\ninitial = "fight"\nstates = [\n'
                  '  { id = "fight", kind = "idle" },\n  { id = "run", kind = "flee", from = "top_threat", speed = 250 },\n]\n'
                  'on = [ { from = "fight", when = "hp < 0.25", to = "run" } ]\n')},
        "players": [pl(1, 1100, 1000)], "spawns": [{"npc": "f", "at": [1000, 1000]}],
        "script": [{"tick": 10, "do": "hit", "pid": 1, "npc": 0, "damage": 500},
                   {"tick": 20, "do": "hit", "pid": 1, "npc": 0, "damage": 300}],
        "ticks": 200, "sample_every": 100},
        lambda o: [e["why"] for e in evs(o, "state")] == ["hp < 0.25"] and o["npcs"][0]["x"] < 1000)
    run_case(B, "follow-and-escort", "A follower keeps an offset from its leader; an escort flies its path, then "
             "goes to its charge.", "behaviour-kinds", {
        "files": {"server/npcs/lead.npc.toml": npc("lead", '[behaviour]\ninitial = "w"\nstates = [ { id = "w", '
                  'kind = "patrol", path = [[0, 0], [600, 0]], speed = 200, loop = "once" } ]\n'),
                  "server/npcs/wing.npc.toml": npc("wing", '[behaviour]\ninitial = "f"\nstates = [ { id = "f", '
                  'kind = "follow", who = "leader", offset = [0, 50], speed = 300 } ]\n'),
                  "server/npcs/guard.npc.toml": npc("guard", '[behaviour]\ninitial = "e"\nstates = [ { id = "e", '
                  'kind = "escort", who = "$charge", path = [[0, 300], [100, 300]], speed = 200 } ]\n')},
        "spawns": [{"npc": "lead", "at": [0, 0], "group": "g1"}, {"npc": "wing", "at": [0, 100], "group": "g1"},
                   {"npc": "guard", "at": [0, 300], "params": {"charge": "lead"}}],
        "ticks": 400, "sample_every": 100},
        lambda o: o["npcs"][1]["x"] == 600 and o["npcs"][1]["y"] == 50)
    run_case(B, "hold-orbit-dash-warp", "The movement behaviours: hold at a point, orbit, dash with overshoot, warp.",
             "behaviour-kinds", {
        "files": {"server/npcs/h.npc.toml": npc("h", '[behaviour]\ninitial = "s"\nstates = [ { id = "s", kind = "hold", '
                  'at = [500, 500] } ]\n'),
                  "server/npcs/o.npc.toml": npc("o", '[behaviour]\ninitial = "s"\nstates = [ { id = "s", kind = "orbit", '
                  'center = [2000, 2000], radius = 200, speed = 300, dir = "ccw" } ]\n'),
                  "server/npcs/d.npc.toml": npc("d", '[behaviour]\ninitial = "s"\nstates = [ { id = "s", kind = "dash", '
                  'to = [3000, 3000], speed = 900, overshoot = 100 } ]\n'),
                  "server/npcs/w.npc.toml": npc("w", '[behaviour]\ninitial = "s"\nstates = [ { id = "s", kind = "warp", '
                  'to = [4000, 100] } ]\n')},
        "spawns": [{"npc": "h", "at": [400, 500]}, {"npc": "o", "at": [2000, 1800]}, {"npc": "d", "at": [2900, 3000]},
                   {"npc": "w", "at": [100, 100]}], "ticks": 300, "sample_every": 100},
        lambda o: o["npcs"][0]["x"] == 500 and o["npcs"][2]["x"] == 3100 and o["npcs"][3]["x"] == 4000)
    run_case(B, "leash-and-return", "Chased past its leash radius, it returns home ignoring players, heals to full, "
             "and home_reached sends it back to its post.", "aggro-threat-and-leash", {
        "files": {"server/npcs/l.npc.toml": npc("l", '[behaviour]\ninitial = "post"\naggro_radius = 300\n'
                  'leash = { radius = 400 }\nstates = [\n  { id = "post", kind = "idle" },\n'
                  '  { id = "fight", kind = "chase", keep = [0, 50], speed = 400 },\n'
                  '  { id = "home", kind = "return", speed = 600, heal = true },\n]\non = [\n'
                  '  { from = "post", when = "aggro", to = "fight" },\n  { from = "*", when = "leash", to = "home" },\n'
                  '  { from = "home", when = "home_reached", to = "post" },\n]\n')},
        "players": [{"pid": 1, "name": "Pilot1", "track": [{"tick": 0, "x": 1200, "y": 1000},
                                                          {"tick": 300, "x": 2000, "y": 1000}]}],
        "spawns": [{"npc": "l", "at": [1000, 1000]}],
        "script": [{"tick": 50, "do": "hit", "pid": 1, "npc": 0, "damage": 300}], "ticks": 400, "sample_every": 100},
        lambda o: [e["why"] for e in evs(o, "state")][:3] == ["aggro", "leash", "home_reached"])
    run_case(B, "events-timer-signal-near", "timer, signal, player_near and player_far transitions.", "transitions", {
        "files": {"server/npcs/t.npc.toml": npc("t", '[behaviour]\ninitial = "a"\nstates = [\n'
                  '  { id = "a", kind = "idle" }, { id = "b", kind = "idle" }, { id = "c", kind = "idle" },\n'
                  '  { id = "d", kind = "idle" }, { id = "e", kind = "idle" },\n]\non = [\n'
                  '  { from = "a", when = "timer 500", to = "b" },\n  { from = "b", when = "signal go", to = "c" },\n'
                  '  { from = "c", when = "player_near 300", to = "d" },\n  { from = "d", when = "player_far 300", to = "e" },\n]\n',
                  hostile=False)},
        "players": [{"pid": 1, "name": "Pilot1", "track": [{"tick": 0, "x": 2000, "y": 1000}, {"tick": 200, "x": 2000, "y": 1000},
                                                          {"tick": 300, "x": 1100, "y": 1000}, {"tick": 400, "x": 1100, "y": 1000},
                                                          {"tick": 500, "x": 2000, "y": 1000}]}],
        "spawns": [{"npc": "t", "at": [1000, 1000]}], "script": [{"tick": 100, "do": "signal", "name": "go"}],
        "ticks": 600},
        lambda o: [e["why"] for e in evs(o, "state")] == ["timer 500", "signal go", "player_near 300", "player_far 300"])

    C = "run-combat"
    drone = ('[behaviour]\ninitial = "w"\naggro_radius = 300\nsocial = { group = "pack", radius = 500 }\n'
             'states = [ { id = "w", kind = "idle" }, { id = "f", kind = "chase", keep = [0, 1000] } ]\n'
             'on = [ { from = "w", when = "aggro", to = "f" } ]\n')
    run_case(C, "threat-and-social", "Damage builds threat; the top target changes only after a 1 s hold; an attacked "
             "drone pulls in its group (ally_attacked).", "aggro-threat-and-leash", {
        "files": {"server/npcs/d1.npc.toml": npc("d1", drone), "server/npcs/d2.npc.toml": npc("d2", drone)},
        "players": [pl(1, 1000, 1500), pl(2, 1100, 1500)],
        "spawns": [{"npc": "d1", "at": [1000, 1000]}, {"npc": "d2", "at": [1300, 1000]}],
        "script": [{"tick": 10, "do": "hit", "pid": 1, "npc": 0, "damage": 50},
                   {"tick": 20, "do": "hit", "pid": 2, "npc": 0, "damage": 200},
                   {"tick": 150, "do": "hit", "pid": 2, "npc": 0, "damage": 10}], "ticks": 200},
        lambda o: evs(o, "target", npc=0) and evs(o, "aggro", npc=1))
    skills2 = ('[behaviour]\ninitial = "f"\naggro_radius = 2000\nstates = [ { id = "f", kind = "idle" } ]\n'
               '[[skill]]\nid = "big"\nweight = 3\ncooldown_ms = 3000\nunfair_ok = true\n'
               'steps = [ { do = "emit", pattern = "aimed", target = "top_threat" } ]\n'
               '[[skill]]\nid = "small"\nweight = 1\ncooldown_ms = 1000\nunfair_ok = true\n'
               'steps = [ { do = "emit", pattern = "spread", target = "top_threat", count = 3, arc_deg = 30 } ]\n')
    run_case(C, "skill-choice-cooldowns", "Ready skills are chosen by weight with the seed; a skill on cooldown is "
             "not ready.", "skill-choice", {
        "files": {"server/npcs/s.npc.toml": npc("s", skills2)}, "players": [pl(1, 1000, 1400)],
        "spawns": [{"npc": "s", "at": [1000, 1000]}], "seed": 5, "ticks": 800},
        lambda o: len(evs(o, "skill")) >= 8)
    run_case(C, "skill-choice-other-seed", "The same fight with another seed chooses differently.", "skill-choice", {
        "files": {"server/npcs/s.npc.toml": npc("s", skills2)}, "players": [pl(1, 1000, 1400)],
        "spawns": [{"npc": "s", "at": [1000, 1000]}], "seed": 6, "ticks": 800})
    pats = ('[behaviour]\ninitial = "f"\naggro_radius = 2000\nstates = [ { id = "f", kind = "idle" } ]\n'
            '[[phase]]\nid = "all"\nskills = ["p"]\norder = "cycle"\n'
            '[[skill]]\nid = "p"\nunfair_ok = true\ncooldown_ms = 60000\nsteps = [\n'
            '  { at_ms = 0, do = "telegraph", shape = "cone", target = "top_threat", size = 500, size2 = 60, ms = 300, tell = "face" },\n'
            '  { at_ms = 0, do = "telegraph", shape = "ring", size = 200, ms = 300, arms = 2 },\n'
            '  { at_ms = 300, do = "emit", pattern = "aimed", target = "top_threat", lead = true },\n'
            '  { at_ms = 300, do = "emit", pattern = "spread", target = "top_threat", count = 5, arc_deg = 40 },\n'
            '  { at_ms = 300, do = "emit", pattern = "ring", count = 8 },\n'
            '  { at_ms = 300, do = "emit", pattern = "ring", weapon = "burst" },\n'
            '  { at_ms = 300, do = "emit", pattern = "spiral", arms = 2, step_deg = 18, shots = 3, every_ms = 100 },\n'
            '  { at_ms = 300, do = "emit", pattern = "sweep", from_deg = 0, to_deg = 90, step_deg = 45, every_ms = 50 },\n'
            '  { at_ms = 300, do = "emit", pattern = "rain", at = "yard", columns = 5, gaps = 2 },\n'
            '  { at_ms = 300, do = "emit", pattern = "mines", count = 4, spacing = 100 },\n'
            '  { at_ms = 300, do = "emit", pattern = "bomb", target = "farthest", shrapnel = 4 },\n'
            '  { at_ms = 300, do = "emit", pattern = "thor", angle_deg = 90 },\n'
            '  { at_ms = 300, do = "emit", pattern = "repel" },\n]\n')
    run_case(C, "every-pattern", "Each pattern's projectile count, every one leaving the nose along the facing "
             "(since 0.16.0); untargeted angles, spirals and sweeps first turn the NPC; mines keep their positions.",
             "emits-and-telegraphs", {
        "files": {"server/npcs/p.npc.toml": npc("p", pats)}, "regions": YARD, "seed": 2,
        "players": [pl(1, 1500, 1200), pl(2, 1000, 1900)], "spawns": [{"npc": "p", "at": [1500, 1500]}], "ticks": 60},
        lambda o: len(evs(o, "emit")) == 15)
    shield = ('[behaviour]\ninitial = "f"\nstates = [ { id = "f", kind = "idle" } ]\naggro_radius = 2000\n'
              '[[part]]\nid = "core"\nradius = 10\nmult = 2.0\nactive = false\n'
              '[[phase]]\nid = "one"\nuntil_hp = 0.5\non_exit = [ { do = "shield", ms = 1000 }, { at_ms = 0, do = "open", part = "core" } ]\n'
              '[[phase]]\nid = "two"\ndamage_mult = 0.5\n')
    run_case(C, "phase-under-shield", "At half health the phase ends: a shield blocks hits for 1 s, then the second "
             "phase takes half damage and the opened weak point double.", "phases-and-enrage", {
        "files": {"server/npcs/b.npc.toml": npc("b", shield, hp=1000)}, "players": [pl(1, 1000, 1200)],
        "spawns": [{"npc": "b", "at": [1000, 1000]}],
        "script": [{"tick": 10, "do": "hit", "pid": 1, "npc": 0, "part": "core", "damage": 100},
                   {"tick": 20, "do": "hit", "pid": 1, "npc": 0, "damage": 500},
                   {"tick": 40, "do": "hit", "pid": 1, "npc": 0, "damage": 100},
                   {"tick": 150, "do": "hit", "pid": 1, "npc": 0, "damage": 100},
                   {"tick": 160, "do": "hit", "pid": 1, "npc": 0, "part": "core", "damage": 100}], "ticks": 200},
        lambda o: [e["amount"] for e in evs(o, "hit")] == [0, 500, 0, 50, 100])
    enr = ('[behaviour]\ninitial = "f"\naggro_radius = 2000\nstates = [ { id = "f", kind = "idle" } ]\n'
           '[enrage]\nsoft_at = 2\nsoft_rate = 2.0\nhard_at = 4\nhard_skill = "doom"\n'
           '[[skill]]\nid = "tap"\ncooldown_ms = 1000\nunfair_ok = true\nsteps = [ { do = "emit", pattern = "aimed", target = "top_threat" } ]\n'
           '[[skill]]\nid = "doom"\nunfair_ok = true\nsteps = [ { do = "emit", pattern = "ring", count = 4 }, { at_ms = 500, do = "say", text = "Doom." } ]\n')
    run_case(C, "enrage", "Soft enrage at 2 s halves cooldowns; hard enrage at 4 s uses the hard skill only.",
             "phases-and-enrage", {
        "files": {"server/npcs/e.npc.toml": npc("e", enr)}, "players": [pl(1, 1000, 1300)],
        "spawns": [{"npc": "e", "at": [1000, 1000]}], "ticks": 600},
        lambda o: [e["stage"] for e in evs(o, "enrage")] == ["soft", "hard"])
    sc = ('[scale]\nhp_per_player = 0.5\nmax_players = 3\n[behaviour]\ninitial = "f"\naggro_radius = 2000\n'
          'states = [ { id = "f", kind = "idle" } ]\n')
    run_case(C, "scaling-and-difficulty", "Hard difficulty and three players: health × 1.4 × 2, and it never falls "
             "when a player leaves.", "scaling", {
        "files": {"server/npcs/c.npc.toml": npc("c", sc, hp=1000)}, "values": {"Difficulty": "hard"},
        "players": [pl(1, 1000, 1300), pl(2, 1100, 1300), pl(3, 900, 1300), pl(4, 1000, 1350)],
        "spawns": [{"npc": "c", "at": [1000, 1000]}],
        "script": [{"tick": 5, "do": "hit", "pid": 2, "npc": 0, "damage": 1}, {"tick": 6, "do": "hit", "pid": 3, "npc": 0, "damage": 1},
                   {"tick": 7, "do": "hit", "pid": 4, "npc": 0, "damage": 1}, {"tick": 50, "do": "leave", "pid": 4}],
        "ticks": 100},
        lambda o: o["npcs"][0]["hp_max"] == 2800)

    D = "run-dialogue"
    run_case(D, "dialogue-walk", "A walk through the quest-giver: a disabled option, a pick of it ignored, a stale "
             "pick ignored, then the offer accepted and an item given.", "dialogue-at-run-time", {
        "files": DOCK_FILES | {"server/spawners.toml": ""}, "players": [pl(1, 8200, 8650, level=3), pl(2, 8250, 8650, level=9)],
        "spawns": [{"npc": "ilse", "at": [8192, 8600]}],
        "script": [{"tick": 1, "do": "open", "pid": 1, "npc": 0}, {"tick": 2, "do": "pick", "pid": 1, "npc": 0, "node": 0, "option": 1},
                   {"tick": 3, "do": "pick", "pid": 1, "npc": 0, "node": 0, "option": 0},
                   {"tick": 4, "do": "pick", "pid": 1, "npc": 0, "node": 0, "option": 0},
                   {"tick": 5, "do": "open", "pid": 2, "npc": 0}, {"tick": 6, "do": "pick", "pid": 2, "npc": 0, "node": 0, "option": 1},
                   {"tick": 7, "do": "pick", "pid": 2, "npc": 0, "node": 2, "option": 0},
                   {"tick": 8, "do": "pick", "pid": 2, "npc": 0, "node": 3, "option": 0}], "ticks": 10},
        lambda o: len(evs(o, "dialog", pid=1)) == 2 and evs(o, "action", pid=2, do="give_item"))
    run_case(D, "dialogue-range-and-close", "Out of talk range nothing opens; a close clears the held node, so a "
             "later pick for it is dropped.", "dialogue-at-run-time", {
        "files": DOCK_FILES | {"server/spawners.toml": ""}, "players": [pl(1, 9000, 9000, level=9), pl(2, 8200, 8650)],
        "spawns": [{"npc": "ilse", "at": [8192, 8600]}],
        "script": [{"tick": 1, "do": "open", "pid": 1, "npc": 0}, {"tick": 2, "do": "open", "pid": 2, "npc": 0},
                   {"tick": 3, "do": "close", "pid": 2, "npc": 0, "node": 0},
                   {"tick": 4, "do": "pick", "pid": 2, "npc": 0, "node": 0, "option": 0}], "ticks": 5},
        lambda o: len(evs(o, "dialog")) == 1)
    ferry = npc("ferry", '[behaviour]\ninitial = "f"\nstates = [ { id = "f", kind = "idle" } ]\n'
                '[dialogue]\ntalk_range = 200\nstart = "dock"\n\n'
                '[[dialogue.node]]\nid = "dock"\ntext = "All aboard."\noptions = [\n'
                '  { text = "Board.", go = "deck", if = "ship = 5", else_text = "[Javelins only]" },\n'
                '  { text = "Bye.", do = "end" },\n]\n\n'
                '[[dialogue.node]]\nid = "deck"\ntext = "Mind the rail."\noptions = [\n'
                '  { text = "Watch from the rail.", do = "end", if = "ship >= 9", else_text = "[Spectators]" },\n'
                '  { text = "Fly on.", do = "end" },\n]\n', hostile=False)
    run_case(D, "dialogue-ship-change", "A ship_change sets the ship a dialogue condition reads: Board is "
             "disabled on ship 1 and enabled after a change to 5; the player then goes into spectator mode (9) "
             "with the node held, and the pick still counts, as one from a dead player does, so the next node's "
             "ship >= 9 option is enabled; a spectator then opens nothing (since 0.35.0).",
             "spectators-at-run-time", {
        "files": {"server/npcs/ferry.npc.toml": ferry},
        "players": [pl(1, 1100, 1000)], "spawns": [{"npc": "ferry", "at": [1000, 1000]}],
        "script": [{"tick": 1, "do": "open", "pid": 1, "npc": 0},
                   {"tick": 2, "do": "close", "pid": 1, "npc": 0, "node": 0},
                   {"tick": 3, "do": "ship_change", "pid": 1, "ship": 5},
                   {"tick": 4, "do": "open", "pid": 1, "npc": 0},
                   {"tick": 5, "do": "ship_change", "pid": 1, "ship": 9},
                   {"tick": 6, "do": "pick", "pid": 1, "npc": 0, "node": 0, "option": 0},
                   {"tick": 7, "do": "close", "pid": 1, "npc": 0, "node": 1},
                   {"tick": 8, "do": "open", "pid": 1, "npc": 0}], "ticks": 10},
        lambda o: [(e["tick"], e["node"], [x["enabled"] for x in e["options"]]) for e in evs(o, "dialog")]
        == [(1, 0, [False, True]), (4, 0, [True, True]), (6, 1, [True, True])])
    # since 0.41.0: file_packs, for a pack that is several packs merged: an NPC's dialogue keys its flags,
    # standing and titles by its file's pack, bare for pack_id's own
    DOCKP, REEF = "example.npc-dock", "example.npc-reef"

    def reef_npc(nid, options):
        return npc(nid, '[behaviour]\ninitial = "f"\nstates = [ { id = "f", kind = "idle" } ]\n'
                   '[dialogue]\ntalk_range = 200\nstart = "a"\n\n'
                   '[[dialogue.node]]\nid = "a"\ntext = "Tide is out."\noptions = [\n' + options + ']\n',
                   hostile=False)

    def opts_of(o):
        return [[x["enabled"] for x in e["options"]] for e in evs(o, "dialog")]

    diver = reef_npc("diver", '  { text = "Dive.", do = "end", if = "flag:met", else_text = "[Strangers]" },\n'
                              '  { text = "Meet.", do = "set_flag", arg = "met", go = "a" },\n'
                              '  { text = "Forget.", do = "clear_flag", arg = "met", go = "a" },\n')
    run_case(D, "file-packs-dialogue-flags", "An NPC of another pack than pack_id, by file_packs, sets, reads and "
             "clears its own pack's flag as <pack>/<flag>: the player's bare met, pack_id's own, does not enable "
             "Dive; Meet does, and Forget takes it away again. The action events keep the bare arg (since "
             "0.41.0).", "lasting-results", {
        "files": {"server/npcs/diver.npc.toml": diver}, "pack_id": DOCKP,
        "file_packs": {"server/npcs/diver.npc.toml": REEF},
        "players": [pl(1, 1100, 1000, flags=["met"])], "spawns": [{"npc": "diver", "at": [1000, 1000]}],
        "script": [{"tick": 1, "do": "open", "pid": 1, "npc": 0},
                   {"tick": 2, "do": "pick", "pid": 1, "npc": 0, "node": 0, "option": 1},
                   {"tick": 3, "do": "pick", "pid": 1, "npc": 0, "node": 0, "option": 2}], "ticks": 5},
        lambda o: opts_of(o) == [[False, True, True], [True, True, True], [False, True, True]]
        and [(e["do"], e["arg"]) for e in evs(o, "action")] == [("set_flag", "met"), ("clear_flag", "met")])
    run_case(D, "file-packs-dialogue-flag-passed", "A player's flag of another pack, passed in as <pack>/<flag>, is "
             "the flag of that pack's NPC, by file_packs: example.npc-reef/met enables the reef NPC's Dive, and "
             "Forget clears it (since 0.41.0).", "lasting-results", {
        "files": {"server/npcs/diver.npc.toml": diver}, "pack_id": DOCKP,
        "file_packs": {"server/npcs/diver.npc.toml": REEF},
        "players": [pl(1, 1100, 1000, flags=[REEF + "/met"])], "spawns": [{"npc": "diver", "at": [1000, 1000]}],
        "script": [{"tick": 1, "do": "open", "pid": 1, "npc": 0},
                   {"tick": 2, "do": "pick", "pid": 1, "npc": 0, "node": 0, "option": 2}], "ticks": 5},
        lambda o: opts_of(o) == [[True, True, True], [False, True, True]])
    trader = reef_npc("trader", '  { text = "Trade.", do = "end", if = "standing:dock >= 10", '
                                'else_text = "[Reef friends]" },\n'
                                '  { text = "Help.", do = "standing", arg = "dock", amount = 10, go = "a" },\n'
                                '  { text = "Quay.", do = "end", if = "standing:example.npc-dock/dock >= 50", '
                                'else_text = "[Quay friends]" },\n')
    run_case(D, "file-packs-dialogue-standing", "An NPC of another pack than pack_id, by file_packs, keeps a bare "
             "faction's standing under its own pack, <pack>/<faction>, and reads it so: pack_id's dock at 50 does "
             "not enable Trade, Help's 10 does; a full faction id is read as it is (since 0.41.0).",
             "lasting-results", {
        "files": {"server/npcs/trader.npc.toml": trader}, "pack_id": DOCKP,
        "file_packs": {"server/npcs/trader.npc.toml": REEF},
        "players": [pl(1, 1100, 1000, standing={DOCKP + "/dock": 50})],
        "spawns": [{"npc": "trader", "at": [1000, 1000]}],
        "script": [{"tick": 1, "do": "open", "pid": 1, "npc": 0},
                   {"tick": 2, "do": "pick", "pid": 1, "npc": 0, "node": 0, "option": 1}], "ticks": 5},
        lambda o: opts_of(o) == [[False, True, True], [True, True, True]])
    pearl = '  { text = "Pearls.", do = "end", if = "title:pearler", else_text = "[Pearlers]" },\n'
    run_case(D, "file-packs-dialogue-titles", "An NPC of another pack than pack_id, by file_packs, reads its own "
             "pack's title as <pack>:<id>, as that pack's quest grants it: Pearls is enabled for the player holding "
             "example.npc-reef:pearler and not for the one holding the bare pearler. pack_id's own NPC, with the "
             "same option, not in file_packs and so pack_id's, reads the bare title (since 0.41.0).", "lasting-results", {
        "files": {"server/npcs/shell.npc.toml": reef_npc("shell", pearl),
                  "server/npcs/keeper.npc.toml": reef_npc("keeper", pearl)}, "pack_id": DOCKP,
        "file_packs": {"server/npcs/shell.npc.toml": REEF},
        "players": [pl(1, 1100, 1000, titles=[REEF + ":pearler"]), pl(2, 1100, 1020, titles=["pearler"])],
        "spawns": [{"npc": "shell", "at": [1000, 1000]}, {"npc": "keeper", "at": [1050, 1000]}],
        "script": [{"tick": 1, "do": "open", "pid": 1, "npc": 0}, {"tick": 2, "do": "open", "pid": 2, "npc": 0},
                   {"tick": 3, "do": "open", "pid": 1, "npc": 1}, {"tick": 4, "do": "open", "pid": 2, "npc": 1}],
        "ticks": 5},
        lambda o: [(e["npc"], e["pid"], e["options"][0]["enabled"]) for e in evs(o, "dialog")]
        == [(0, 1, True), (0, 2, False), (1, 1, False), (1, 2, True)])
    for cid, desc, fp in (
            ("file-packs-bad-pack-id", "a value that is not a pack id", {"server/npcs/diver.npc.toml": "Reef Pack"}),
            ("file-packs-not-object", "a list in place of an object", ["server/npcs/diver.npc.toml"])):
        bad_run_case(D, cid, f"A file_packs with {desc} is bad_input (since 0.41.0).", "lasting-results", {
            "files": {"server/npcs/diver.npc.toml": diver}, "pack_id": DOCKP, "file_packs": fp,
            "players": [pl(1, 1100, 1000)], "spawns": [{"npc": "diver", "at": [1000, 1000]}],
            "script": [{"tick": 1, "do": "open", "pid": 1, "npc": 0}], "ticks": 5})

    R = "run-rewards"
    lootnpc = ('[behaviour]\ninitial = "f"\nstates = [ { id = "f", kind = "idle" } ]\n'
               '[rewards]\nloot = "chest"\n')
    chest = ('drops = [\n  { points = 100, split = "share" },\n  { credits = 20, min_share = 0.3 },\n'
             '  { item = "gear", chance = 0.5 },\n]\nvariants.generous = { chance_scale = 2.0, credits_scale = 1.5 }\n')
    kill = [{"tick": 10, "do": "hit", "pid": 1, "npc": 0, "damage": 300},
            {"tick": 11, "do": "hit", "pid": 2, "npc": 0, "damage": 100},
            {"tick": 12, "do": "hit", "pid": 1, "npc": 0, "damage": 600}]
    run_case(R, "xp-split", "Kill XP by the level formula, split by damage share with a 10% bonus for the second "
             "contributor, and less for the player far above the NPC's level.", "xp-and-loot", {
        "files": {"server/npcs/m.npc.toml": npc("m", '[behaviour]\ninitial = "f"\nstates = [ { id = "f", kind = "idle" } ]\n',
                                                 top="level = 10")},
        "players": [pl(1, 1000, 1100, level=10), pl(2, 1000, 1150, level=15)],
        "spawns": [{"npc": "m", "at": [1000, 1000]}], "script": kill, "ticks": 20},
        lambda o: [e["amount"] for e in evs(o, "xp")] == [99, 5])
    run_case(R, "loot-rolls", "Personal rolls with the seed: points split by share, credits only above min_share, "
             "an item at 50%.", "xp-and-loot", {
        "files": {"server/npcs/m.npc.toml": npc("m", lootnpc), "server/loot/chest.toml": chest},
        "players": [pl(1, 1000, 1100), pl(2, 1000, 1150)], "seed": 9,
        "spawns": [{"npc": "m", "at": [1000, 1000]}], "script": kill, "ticks": 20},
        lambda o: len(evs(o, "loot")) == 5)
    run_case(R, "loot-generous-and-scale", "LootTable generous applies the variant; XpScale and LootScale multiply.",
             "xp-and-loot", {
        "files": {"server/npcs/m.npc.toml": npc("m", lootnpc + "xp = 50\n"), "server/loot/chest.toml": chest},
        "values": {"LootTable": "generous", "XpScale": 2, "LootScale": 0.5},
        "players": [pl(1, 1000, 1100), pl(2, 1000, 1150)], "seed": 9,
        "spawns": [{"npc": "m", "at": [1000, 1000]}], "script": kill, "ticks": 20})
    run_case(R, "loot-off", "LootTable off gives no loot; XP still comes.", "xp-and-loot", {
        "files": {"server/npcs/m.npc.toml": npc("m", lootnpc), "server/loot/chest.toml": chest},
        "values": {"LootTable": "off"}, "players": [pl(1, 1000, 1100)],
        "spawns": [{"npc": "m", "at": [1000, 1000]}], "script": kill[:1] + [kill[2]] + [
            {"tick": 13, "do": "hit", "pid": 1, "npc": 0, "damage": 100}], "ticks": 20},
        lambda o: not evs(o, "loot") and evs(o, "xp"))

    E = "run-encounters"
    boss = ('[behaviour]\ninitial = "wait"\nstates = [ { id = "wait", kind = "idle" }, { id = "fight", kind = "idle" } ]\n'
            'on = [ { from = "wait", when = "aggro", to = "fight" } ]\n'
            '[encounter]\ntrigger = "yard"\nreset_after = 2\nrespawn = 3\n'
            'announce = { engage = "It wakes.", reset = "It sleeps.", defeat = "It falls." }\n')
    run_case(E, "wipe-and-reset", "Players enter the trigger and engage it; when all engaged players are dead for "
             "reset_after seconds it resets to full health.", "encounters-at-run-time", {
        "files": {"server/npcs/k.npc.toml": npc("k", boss)}, "regions": YARD,
        "players": [{"pid": 1, "name": "Pilot1", "track": [{"tick": 0, "x": 500, "y": 500}, {"tick": 50, "x": 1200, "y": 1200}]}],
        "spawns": [{"npc": "k", "at": [1500, 1500]}],
        "script": [{"tick": 60, "do": "hit", "pid": 1, "npc": 0, "damage": 400}, {"tick": 100, "do": "death", "pid": 1}],
        "ticks": 400},
        lambda o: [e["state"] for e in evs(o, "encounter")] == ["engaged", "resetting", "idle"])
    run_case(E, "defeat-and-respawn", "Defeated, it respawns at home after respawn × RespawnScale seconds.",
             "encounters-at-run-time", {
        "files": {"server/npcs/k.npc.toml": npc("k", boss, hp=500)}, "regions": YARD, "values": {"RespawnScale": 0.5},
        "players": [pl(1, 1200, 1200)], "spawns": [{"npc": "k", "at": [1500, 1500]}],
        "script": [{"tick": 10, "do": "hit", "pid": 1, "npc": 0, "damage": 600}], "ticks": 200},
        lambda o: len(evs(o, "spawn")) == 2 and evs(o, "spawn")[1]["tick"] == 160)
    run_case(E, "late-join-locked", "With late join locked, a player who was not there at the engage does no damage.",
             "encounters-at-run-time", {
        "files": {"server/npcs/k.npc.toml": npc("k", boss)}, "regions": YARD,
        "players": [pl(1, 1200, 1200), {"pid": 2, "name": "Pilot2", "track": [{"tick": 0, "x": 100, "y": 100},
                                                                               {"tick": 20, "x": 1300, "y": 1300}]}],
        "spawns": [{"npc": "k", "at": [1500, 1500]}],
        "script": [{"tick": 30, "do": "hit", "pid": 2, "npc": 0, "damage": 100},
                   {"tick": 31, "do": "hit", "pid": 1, "npc": 0, "damage": 100}], "ticks": 40},
        lambda o: [e["amount"] for e in evs(o, "hit")] == [0, 100])
    run_case(E, "spawner-respawns", "A spawner keeps its NPCs up, respawning respawn_s after a death.",
             "spawners-at-run-time", {
        "files": {"server/npcs/mob.npc.toml": npc("mob", '[behaviour]\ninitial = "f"\nstates = [ { id = "f", kind = "idle" } ]\n',
                                                   hp=100),
                  "server/spawners.toml": '[[spawner]]\nnpc = "mob"\nregion = "yard"\ngroup_size = 2\nmax_alive = 2\nrespawn_s = 1\n'},
        "regions": YARD, "seed": 4, "players": [pl(1, 1500, 1500)],
        "script": [{"tick": 10, "do": "hit", "pid": 1, "npc": 0, "damage": 100}], "ticks": 150},
        lambda o: len(evs(o, "spawn")) == 3 and evs(o, "spawn")[2]["tick"] == 110)
    ring_spawn = {
        "files": {"server/npcs/mob.npc.toml": npc("mob", '[behaviour]\ninitial = "f"\nstates = [ { id = "f", kind = "idle" } ]\n'),
                  "server/spawners.toml": '[[spawner]]\nnpc = "mob"\nregion = "ring"\ngroup_size = 8\nmax_alive = 8\n'},
        "regions": {"ring": RING}, "seed": 1, "ticks": 5}
    run_case(E, "region-hole-spawner", "A spawner on a ring-shaped map region places its whole group on the ring, "
             "none in the hole.", "spawners-at-run-time", ring_spawn,
             lambda o: len(evs(o, "spawn")) == 8 and not any(in_hole(e["x"], e["y"]) for e in evs(o, "spawn"))
             and any(in_hole(e["x"], e["y"]) for e in evs(run_npc(dict(ring_spawn, regions={"ring": BOX})), "spawn")))
    run_case(E, "boss-fight", "The example boss with two players: the encounter, scaling, phases with their "
             "transitions, background skills from wing emitters, and the vent opening.", "encounters-at-run-time", {
        "files": {k: v for k, v in RIFT_FILES.items() if k != "server/spawners.toml"}, "settings": RIFT_SETTINGS,
        "regions": RIFT_MAP, "seed": 3, "ticks": 1500,
        "players": [pl(1, 3000, 3600, level=18), pl(2, 3300, 3300, level=22)],
        "spawns": [{"npc": "vesper", "at": [3000, 3000]}],
        "script": [e for t in range(100, 1400, 25) for e in (
            {"tick": t, "do": "hit", "pid": 1, "npc": 0, "weapon": "bullet", "damage": 300},
            {"tick": t + 5, "do": "hit", "pid": 2, "npc": 0, "weapon": "bomb", "damage": 400})]},
        lambda o: [e["phase"] for e in evs(o, "phase")][:2] == [1, 2])


    X = "run-extensions"
    scripted = ('[behaviour]\ninitial = "drift"\naggro_radius = 2000\nstates = [\n'
                '  { id = "drift", kind = "script", fn = "drift_path" },\n'
                '  { id = "fight", kind = "script", fn = "duel" },\n]\n'
                'on = [ { from = "drift", when = "aggro", to = "fight" } ]\n'
                '[[skill]]\nid = "fan"\ncooldown_ms = 500\nunfair_ok = true\nwhen = "script:angry"\n'
                'steps = [ { do = "emit", pattern = "script:petals", shots = 2, every_ms = 100 } ]\n')
    hooks = {"server/scripts/warden.lua": "-- hooks\n"}
    run_case(X, "script-hooks", "A script behaviour moves the NPC to the points its function's answers give, from "
             "the tick it enters the state; a script pattern fires the shots each call answers, and a call past the "
             "answers fires none; a script condition gates the skill.", "script-hooks-at-run-time", {
        "files": {"server/npcs/w.npc.toml": npc("w", scripted, top='hooks = "scripts/warden.lua"')} | hooks,
        "players": [{"pid": 1, "name": "Pilot1", "track": [{"tick": 0, "x": 4000, "y": 1000},
                                                          {"tick": 150, "x": 1300, "y": 1000}]}],
        "spawns": [{"npc": "w", "at": [1000, 1000]}],
        "scripts": {"drift_path": [{"tick": 0, "to": [1000, 1200]}, {"tick": 50, "to": [1100, 1200], "speed": 100}],
                    "duel": [{"tick": 0, "to": [1200, 900], "speed": 400}],
                    "angry": True,
                    "petals": [[{"rot": 0}, {"rot": 10, "dx": 20}], [{"rot": 20, "dy": -20}]]},
        "ticks": 200, "sample_every": 25},
        lambda o: [len(e["rot"]) for e in evs(o, "emit")][:3] == [2, 1, 0] and len(evs(o, "script")) == 2
        and o["npcs"][0]["x"] == 1200)
    run_case(X, "script-condition-false", "The same NPC whose script condition answers false never uses the skill.",
             "script-hooks-at-run-time", {
        "files": {"server/npcs/w.npc.toml": npc("w", scripted, top='hooks = "scripts/warden.lua"')} | hooks,
        "players": [pl(1, 1300, 1000)], "spawns": [{"npc": "w", "at": [1000, 1000]}],
        "scripts": {"angry": False}, "ticks": 100},
        lambda o: not evs(o, "skill"))
    burst = ('[behaviour]\ninitial = "f"\naggro_radius = 2000\nstates = [ { id = "f", kind = "idle" } ]\n'
             '[[skill]]\nid = "storm"\ncooldown_ms = 60000\nunfair_ok = true\n'
             'steps = [ { do = "emit", pattern = "script:storm", shots = 3, every_ms = 500 } ]\n')
    run_case(X, "script-over-budget", "A script pattern answering more shots than EmitsPerNpc allows in the second: "
             "the first are fired and the rest dropped; the count starts again in the next second.",
             "emit-budgets-at-run-time", {
        "files": {"server/npcs/s.npc.toml": npc("s", burst, top='hooks = "scripts/warden.lua"')} | hooks,
        "zone": {"EmitsPerNpc": 10}, "players": [pl(1, 1300, 1000)], "spawns": [{"npc": "s", "at": [1000, 1000]}],
        "scripts": {"storm": [[{"rot": k} for k in range(0, 40, 5)]] * 3}, "ticks": 120},
        lambda o: [e.get("dropped", 0) for e in evs(o, "emit")] == [0, 6, 0])
    ringer = ('[behaviour]\ninitial = "f"\naggro_radius = 2000\nstates = [ { id = "f", kind = "idle" } ]\n'
              '[[skill]]\nid = "r"\ncooldown_ms = 60000\nunfair_ok = true\n'
              'steps = [ { do = "emit", pattern = "ring", count = 8 } ]\n')
    run_case(X, "arena-budget", "Three NPCs ring at once under EmitsPerArena 20: the third keeps 4 of its 8 shots.",
             "emit-budgets-at-run-time", {
        "files": {"server/npcs/r.npc.toml": npc("r", ringer)}, "zone": {"EmitsPerArena": 20},
        "players": [pl(1, 1300, 1000)],
        "spawns": [{"npc": "r", "at": [1000, 1000]}, {"npc": "r", "at": [1000, 1100]}, {"npc": "r", "at": [1000, 1200]}],
        "ticks": 5},
        lambda o: [len(e["rot"]) for e in evs(o, "emit")] == [8, 8, 4])
    run_case(X, "npc-limit", "With MaxPerArena 2, a third spawn is refused; after a death a later one succeeds.",
             "zone-limits", {
        "files": {"server/npcs/m.npc.toml": npc("m", '[behaviour]\ninitial = "f"\nstates = [ { id = "f", kind = "idle" } ]\n',
                                                 hp=100)},
        "zone": {"MaxPerArena": 2}, "players": [pl(1, 1300, 1000)],
        "spawns": [{"npc": "m", "at": [1000, 1000]}, {"npc": "m", "at": [1100, 1000]}, {"npc": "m", "at": [1200, 1000]},
                   {"npc": "m", "at": [1300, 1000], "tick": 20}],
        "script": [{"tick": 10, "do": "hit", "pid": 1, "npc": 0, "damage": 100}], "ticks": 30},
        lambda o: len(evs(o, "spawn")) == 3 and len(evs(o, "spawn_refused")) == 1)

    N = "run-numbers"
    run_case(N, "half-up-setting", "HpScale 1.0000025 is 1000003 millionths, rounded half away from zero from its "
             "decimal text (binary floating point gives 1000002): health 1000000 becomes 1000003.", "time-and-numbers", {
        "files": {"server/npcs/m.npc.toml": npc("m", '[behaviour]\ninitial = "f"\nstates = [ { id = "f", kind = "idle" } ]\n',
                                                 hp=1000000)},
        "values": {"HpScale": 1.0000025}, "spawns": [{"npc": "m", "at": [1000, 1000]}], "ticks": 0},
        lambda o: o["npcs"][0]["hp_max"] == 1000003)
    run_case(N, "half-up-condition", "hp < 0.0001245 is 125 millionths of full health: at 124 of 1000000 health the "
             "transition fires (with 124 millionths it would not).", "time-and-numbers", {
        "files": {"server/npcs/m.npc.toml": npc("m", '[behaviour]\ninitial = "a"\nstates = [ { id = "a", kind = "idle" }, '
                                                 '{ id = "b", kind = "idle" } ]\non = [ { from = "a", when = "hp < 0.0001245", '
                                                 'to = "b" } ]\n', hp=1000000)},
        "players": [pl(1, 1300, 1000)], "spawns": [{"npc": "m", "at": [1000, 1000]}],
        "script": [{"tick": 5, "do": "hit", "pid": 1, "npc": 0, "damage": 999876}], "ticks": 10},
        lambda o: [e["why"] for e in evs(o, "state")] == ["hp < 0.0001245"])
    run_case(N, "seed-max", "The largest seed, 2^64 - 1, is used as is.", "random-numbers", {
        "files": {"server/npcs/drift.npc.toml": npc("drift", '[behaviour]\ninitial = "w"\nstates = [ { id = "w", '
                  'kind = "wander", region = "yard", speed = 300, pause_ms = 500 } ]\n')},
        "regions": YARD, "seed": (1 << 64) - 1, "spawns": [{"npc": "drift", "at": [1500, 1500]}], "ticks": 300,
        "sample_every": 100})
    run_case(N, "circle-bounds", "A circle's box is inclusive, 2r + 1 wide: wander points in a radius-1 circle.",
             "random-numbers", {
        "files": {"server/npcs/drift.npc.toml": npc("drift", '[behaviour]\ninitial = "w"\nstates = [ { id = "w", '
                  'kind = "wander", region = "dot", speed = 100, pause_ms = 0 } ]\n'),
                  "server/places.toml": '[circle]\ndot = { x = 1000, y = 1000, r = 1 }\n'},
        "seed": 1, "spawns": [{"npc": "drift", "at": [1000, 1000]}], "ticks": 12, "sample_every": 1})

    # 0.8.0: the tile form's limits are input rules; a region outside them is bad_input
    drift = {"server/npcs/drift.npc.toml": npc("drift", '[behaviour]\ninitial = "w"\nstates = [ { id = "w", '
                                                 'kind = "wander", region = "yard", speed = 300, pause_ms = 500 } ]\n')}

    def bad_region(cid, description, value):
        bad_run_case(N, cid, description, "errors", {"files": drift, "regions": {"yard": value}})

    bad_region("region-zero-rects", "A tile form with no rectangles is refused.", {"tiles": []})
    bad_region("region-too-many-rects", "A tile form with 1025 rectangles is refused: the limit is 1024.",
               {"tiles": [[0, 0, 1, 1]] * 1025})
    bad_region("region-tile-with-pixel-members", "A tile form with pixel-form members as well is refused: the form "
               "has no members but tiles.", {"tiles": [[0, 0, 1, 1]], "x": 0, "y": 0, "w": 16, "h": 16})
    bad_region("region-zero-width", "A tile rectangle 0 tiles wide is refused.", {"tiles": [[0, 0, 0, 1]]})
    bad_region("region-zero-height", "A tile rectangle 0 tiles high is refused.", {"tiles": [[0, 0, 1, 0]]})
    bad_region("region-negative-tx", "A tile rectangle at column -1 is refused.", {"tiles": [[-1, 0, 1, 1]]})
    bad_region("region-past-map-edge", "A tile rectangle reaching past the map's last tile is refused.",
               {"tiles": [[1000, 0, 25, 1]]})
    bad_region("region-non-integer", "A tile rectangle with a fractional tile count is refused.",
               {"tiles": [[0, 0, 1.5, 1]]})
    bad_region("region-boolean", "A tile rectangle with true for a width is refused: a boolean is not a count.",
               {"tiles": [[0, 0, True, 1]]})
    bad_region("region-rect-short", "A tile rectangle with three members is refused.", {"tiles": [[0, 0, 1]]})
    run_case(N, "region-max-rects", "A tile form at the limit runs: 1024 rectangles of one tile each cover the "
             "map's first row of tiles, and the NPC wanders it.", "operations", {
        "files": drift, "regions": {"yard": {"tiles": [[t, 0, 1, 1] for t in range(1024)]}},
        "spawns": [{"npc": "drift", "at": [8192, 8]}], "ticks": 120, "sample_every": 60},
        lambda o: len(evs(o, "spawn")) == 1 and o["npcs"][0]["alive"])

    # 0.9.0: the pixel form has limits too, and a region must be an object
    px = {"x": 1000, "y": 1000, "w": 1000, "h": 1000}
    bad_region("region-pixel-zero-width", "A pixel rectangle 0 pixels wide is refused.", px | {"w": 0})
    bad_region("region-pixel-zero-height", "A pixel rectangle 0 pixels high is refused.", px | {"h": 0})
    bad_region("region-pixel-negative-size", "A pixel rectangle of negative width is refused.", px | {"w": -10})
    bad_region("region-pixel-negative-x", "A pixel rectangle starting at x = -1 is refused.", px | {"x": -1})
    bad_region("region-pixel-past-map-edge", "A pixel rectangle reaching past the map's last pixel, 16383, is "
               "refused.", px | {"y": 16000, "h": 385})
    bad_region("region-pixel-missing-member", "A pixel rectangle without h is refused.",
               {k: v for k, v in px.items() if k != "h"})
    bad_region("region-pixel-extra-member", "A pixel rectangle with another member is refused.", px | {"name": "yard"})
    bad_region("region-pixel-non-integer", "A pixel rectangle with a fractional width is refused.", px | {"w": 10.5})
    bad_region("region-pixel-float-integer", "A pixel rectangle with a width written 16.0 is refused: a whole "
               "number is written as an integer.", px | {"w": 16.0})
    bad_region("region-pixel-boolean", "A pixel rectangle with true for a coordinate is refused.", px | {"x": True})
    bad_region("region-not-an-object", "A region given as a list rather than an object is refused.",
               [1000, 1000, 1000, 1000])
    bad_region("region-null", "A region given as null is refused.", None)
    bad_run_case(N, "regions-not-an-object", "regions given as a list of names, as check_npc_pack takes it, is "
                 "refused by a run: a run needs each region's shape.", "errors",
                 {"files": drift, "regions": ["yard"]})
    bad_run_case(N, "regions-a-number", "regions given as a number is refused, though the pack names a region "
                 "in it.", "errors", {"files": drift, "regions": 5})
    bad_run_case(N, "regions-a-boolean", "regions given as true is refused.", "errors",
                 {"files": drift, "regions": True})
    # 0.9.0: each run_npc input of the wrong type or shape is refused (the sweep), one change to a run that runs
    base = {"files": drift, "players": [{"pid": 1, "track": [{"tick": 0, "x": 1200, "y": 1200}]}],
            "spawns": [{"npc": "drift", "at": [1500, 1500]}], "script": [{"tick": 5, "do": "signal", "name": "go"}],
            "ticks": 20}
    assert "error" not in run_npc(base)
    p1, s1 = base["players"][0], base["spawns"][0]
    # the changed script entries below are valid with a whole number where the case puts the wrong form
    for entry in ({"tick": 5, "do": "leave", "pid": 1}, {"tick": 5, "do": "engage", "npc": 0},
                  {"tick": 5, "do": "signal", "name": "go", "npc": None}):
        assert "error" not in run_npc(base | {"script": [entry]}), entry
    for cid, what, change in (
            ("input-files-not-an-object", "files given as a list", {"files": []}),
            ("input-file-not-text", "a file given as a number", {"files": drift | {"server/places.toml": 5}}),
            ("input-reserved-ships-not-a-list", "reserved_ships given as a number", {"reserved_ships": 3}),
            ("input-npc-emit-budget-not-a-whole-number", "npc_emit_budget given as text",
             {"npc_emit_budget": "lots"}),
            ("input-banner-packs-not-an-object", "banner_packs given as a list", {"banner_packs": []}),
            ("input-values-not-an-object", "values given as a list", {"values": []}),
            ("input-scripts-not-an-object", "scripts given as a list", {"scripts": []}),
            ("input-world-not-a-list", "world given as text", {"world": "dawn"}),
            ("input-world-flag-not-text", "a world flag given as a number", {"world": [1]}),
            ("input-zone-not-an-object", "zone given as a number", {"zone": 24}),
            ("input-zone-limit-negative", "a zone limit below 0", {"zone": {"MaxPerArena": -1}}),
            ("input-players-not-a-list", "players given as an object", {"players": {"1": p1}}),
            ("input-player-not-an-object", "a player given as a number", {"players": [1]}),
            ("input-player-pid-not-a-whole-number", "a player whose pid is text", {"players": [p1 | {"pid": "1"}]}),
            ("input-player-track-empty", "a player whose track is empty", {"players": [p1 | {"track": []}]}),
            ("input-player-keyframe-not-whole", "a keyframe whose x is not a whole number",
             {"players": [p1 | {"track": [{"tick": 0, "x": "1200", "y": 1200}]}]}),
            ("input-spawns-not-a-list", "spawns given as an object", {"spawns": {}}),
            ("input-spawn-not-an-object", "a spawn given as text", {"spawns": ["drift"]}),
            ("input-spawn-npc-not-text", "a spawn whose npc is a number", {"spawns": [s1 | {"npc": 1}]}),
            ("input-spawn-at-not-a-point", "a spawn whose at is a number", {"spawns": [s1 | {"at": 1500}]}),
            ("input-spawn-tick-not-a-whole-number", "a spawn whose tick is text", {"spawns": [s1 | {"tick": "0"}]}),
            ("input-script-not-a-list", "script given as an object", {"script": {}}),
            ("input-script-entry-not-an-object", "a script entry given as a number", {"script": [0]}),
            ("input-script-tick-not-a-whole-number", "a script entry whose tick is text",
             {"script": [{"tick": "5", "do": "signal", "name": "go"}]}),
            ("input-script-no-do", "a script entry without do", {"script": [{"tick": 5, "name": "go"}]}),
            ("input-script-pid-not-a-whole-number", "a script entry whose pid is text",
             {"script": [{"tick": 5, "do": "leave", "pid": "1"}]}),
            ("input-script-npc-not-an-index", "a script entry whose npc is text",
             {"script": [{"tick": 5, "do": "engage", "npc": "drift"}]}),
            ("input-script-npc-negative", "a script entry whose npc index is below 0",
             {"script": [{"tick": 5, "do": "engage", "npc": -1}]}),
            ("input-script-member-missing", "a signal entry without its name",
             {"script": [{"tick": 5, "do": "signal"}]}),
            ("input-spawn-at-not-whole", "a spawn whose at is not whole numbers",
             {"spawns": [s1 | {"at": [1500.5, 1500]}]}),
            ("input-sample-every-negative", "sample_every below 0", {"sample_every": -5}),
            ("input-ticks-not-a-whole-number", "ticks given as text", {"ticks": "20"}),
            ("input-ticks-negative", "ticks below 0", {"ticks": -1}),
            ("input-ticks-missing", "an input without ticks", {"ticks": None}),
            ("input-sample-every-not-a-whole-number", "sample_every given as 2.5", {"sample_every": 2.5})):
        inp = {k: v for k, v in (base | change).items() if v is not None}
        bad_run_case(N, cid, f"{what} is refused (since 0.9.0).", "errors", inp)
    # an NPC that moves on the signal go, and whose armour tells a bullet from a bomb
    react = {"server/npcs/react.npc.toml": npc(
        "react", 'armor = { bullet = 0.5, bomb = 1.0 }\n[behaviour]\ninitial = "a"\nstates = [ { id = "a", '
        'kind = "idle" }, { id = "b", kind = "idle" } ]\non = [ { from = "a", when = "signal go", to = "b" } ]\n')}
    rbase = base | {"files": react, "spawns": [{"npc": "react", "at": [1500, 1500]}]}
    for cid, what, entry, member, proof in (
            ("input-optional-member-null", "a signal entry with npc null goes to every NPC, as one without npc: "
             "the NPC moves on it", {"tick": 5, "do": "signal", "name": "go"}, "npc",
             lambda o: [e["why"] for e in evs(o, "state")] == ["signal go"]),
            ("input-hit-weapon-null", "a hit with weapon null is a bullet hit, as one without weapon: the "
             "NPC's bullet armour halves it", {"tick": 5, "do": "hit", "pid": 1, "npc": 0, "damage": 40}, "weapon",
             lambda o: [e["amount"] for e in evs(o, "hit")] == [20])):
        absent = run_npc(rbase | {"script": [entry]})
        assert "error" not in absent and proof(absent), absent
        run_case(N, cid, f"An optional script member given as null is as if absent (since 0.9.0): {what}.",
                 "operations", rbase | {"script": [entry | {member: None}]}, lambda o, a=absent: o == a)
    bomb = run_npc(rbase | {"script": [{"tick": 5, "do": "hit", "pid": 1, "npc": 0, "damage": 40, "weapon": "bomb"}]})
    assert [e["amount"] for e in evs(bomb, "hit")] == [40], bomb
    # 0.10.0: references, one player per pid, the ticks bound, and a form for every member the input lists
    for cid, what, change in (
            ("input-spawn-npc-unknown", "a spawn of an NPC the pack does not have",
             {"spawns": [s1 | {"npc": "ghost"}]}),
            ("input-script-pid-unknown", "a script entry whose pid names no player",
             {"script": [{"tick": 5, "do": "leave", "pid": 2}]}),
            ("input-players-duplicate-pid", "two players with one pid", {"players": [p1, p1 | {"name": "Twin"}]}),
            ("input-ticks-above-bound", "ticks above 8,640,000, one day of ticks", {"ticks": 8_640_001}),
            ("input-zone-limit-fractional", "a zone limit that is not a whole number", {"zone": {"MaxPerArena": 2.5}}),
            ("input-spawn-params-not-an-object", "a spawn whose params is a list", {"spawns": [s1 | {"params": []}]}),
            ("input-spawn-param-not-text", "a spawn whose param is a number", {"spawns": [s1 | {"params": {"at": 5}}]}),
            ("input-spawn-group-not-text", "a spawn whose group is a number", {"spawns": [s1 | {"group": 1}]})) + tuple(
            (f"input-player-{m.replace('_', '-')}-wrong-form", f"a player whose {m} is {v!r}",
             {"players": [p1 | {m: v}]}) for m, v in (
                ("name", 5), ("level", 0), ("ship", 9), ("freq", 1.5), ("flags", "won"), ("items", {"gem": "1"}),
                ("standing", {"example.pack/rift": 1.5}), ("titles", [1]), ("quests", {"first-light": 1}))) + tuple(
            (f"input-script-{e['do'].replace('_', '-')}-{m.replace('_', '-')}-wrong-form", f"a {e['do']} entry whose {m} is {e[m]!r}", {"script": [e]})
            for m, e in (
                ("part", {"tick": 5, "do": "hit", "pid": 1, "npc": 0, "damage": 40, "part": 1}),
                ("weapon", {"tick": 5, "do": "hit", "pid": 1, "npc": 0, "damage": 40, "weapon": 1}),
                ("damage", {"tick": 5, "do": "hit", "pid": 1, "npc": 0, "damage": 40.5}),
                ("amount", {"tick": 5, "do": "heal", "npc": 0, "amount": "40"}),
                ("name", {"tick": 5, "do": "signal", "name": 1}),
                ("node", {"tick": 5, "do": "close", "pid": 1, "npc": 0, "node": -1}),
                ("option", {"tick": 5, "do": "pick", "pid": 1, "npc": 0, "node": 0, "option": "0"}),
                # since 0.29.0: the host calls' members
                ("state", {"tick": 5, "do": "set_state", "npc": 0, "state": 3}),
                ("text", {"tick": 5, "do": "say", "npc": 0, "text": ""}),
                ("open", {"tick": 5, "do": "set_encounter_open", "npc": 0, "open": "yes"}),
                # since 0.30.0
                ("skill", {"tick": 5, "do": "use_skill", "npc": 0, "skill": 7}),
                ("x", {"tick": 5, "do": "move_to", "npc": 0, "x": 1.5, "y": 0}),
                ("y", {"tick": 5, "do": "move_to", "npc": 0, "x": 0, "y": "0"}),
                # since 0.31.0
                ("number", {"tick": 5, "do": "spawner_stop", "number": -1}),
                ("max_alive", {"tick": 5, "do": "spawner_add", "number": 0, "id": "m", "region": "yard",
                               "max_alive": 65, "respawn_s": 1}),
                ("respawn_s", {"tick": 5, "do": "spawner_add", "number": 0, "id": "m", "region": "yard",
                               "max_alive": 1, "respawn_s": 86401}),
                ("group_size", {"tick": 5, "do": "spawner_add", "number": 0, "id": "m", "region": "yard",
                                "max_alive": 1, "respawn_s": 1, "group_size": 0}),
                ("params", {"tick": 5, "do": "spawner_add", "number": 0, "id": "m", "region": "yard",
                            "max_alive": 1, "respawn_s": 1, "params": {"route": ""}}))):
        since = "0.29.0" if cid.startswith(("input-script-set-state", "input-script-say",
                                            "input-script-set-encounter-open")) else \
            "0.30.0" if cid.startswith(("input-script-use-skill", "input-script-move-to")) else \
            "0.31.0" if cid.startswith("input-script-spawner") else "0.10.0"
        bad_run_case(N, cid, f"{what} is refused (since {since}).", "errors", base | change)
    # since 0.30.0 (a 0.29.0 boundary): 200 bytes of UTF-8 is the most a say's text may be
    assert "error" not in run_npc(base | {"script": [{"tick": 5, "do": "say", "npc": 0, "text": "\u00e9" * 100}]})
    run_case(N, "input-script-say-text-200-bytes", "A say entry whose text is 200 bytes of UTF-8, 100 two-byte "
             "letters, is accepted and said as given (since 0.29.0).", "operations",
             rbase | {"script": [{"tick": 5, "do": "say", "npc": 0, "text": "\u00e9" * 100}]},
             lambda o: [e["text"] for e in evs(o, "say")] == ["\u00e9" * 100])
    bad_run_case(N, "input-script-say-text-201-bytes", "A say entry whose text is 201 bytes of UTF-8, 100 "
                 "two-byte letters and one more, is refused (since 0.29.0).", "errors",
                 base | {"script": [{"tick": 5, "do": "say", "npc": 0, "text": "\u00e9" * 100 + "a"}]})
    bad_run_case(N, "input-script-spawner-stop-number-too-big", "A spawner_stop entry whose number is "
                 "2147483648, one past the largest, is refused (since 0.32.0).", "errors",
                 base | {"script": [{"tick": 5, "do": "spawner_stop", "number": 2147483648}]})
    run_case(N, "input-script-spawner-stop-number-largest", "A spawner_stop entry whose number is 2147483647, the "
             "largest, is accepted: no spawner runs with it, so it is refused as unknown (since 0.32.0).",
             "operations", rbase | {"script": [{"tick": 5, "do": "spawner_stop", "number": 2147483647}]},
             lambda o: [(e["number"], e["why"]) for e in evs(o, "call_refused")] == [(2147483647, "unknown")])
    for cid, what, calls in (
            ("input-spawn-calls-not-a-list", "a spawn whose calls is an object", {"do": "say", "text": "x"}),
            ("input-spawn-call-not-a-host-call", "a spawn's call that is a hit", [{"do": "hit", "pid": 1, "damage": 1}]),
            ("input-spawn-call-names-npc", "a spawn's call that names an npc", [{"do": "say", "npc": 0, "text": "x"}]),
            ("input-spawn-call-has-tick", "a spawn's call that has a tick", [{"do": "say", "tick": 0, "text": "x"}]),
            ("input-spawn-call-member-missing", "a spawn's say call without text", [{"do": "say"}]),
            ("input-spawn-call-wrong-form", "a spawn's move_to call whose x is text",
             [{"do": "move_to", "x": "1", "y": 1}]),
            ("input-spawn-call-pid-unknown", "a spawn's use_skill call whose pid names no player",
             [{"do": "use_skill", "skill": "zap", "pid": 7}]),
            ("input-spawn-call-pid-wrong-form-list", "a spawn's use_skill call whose pid is a list",
             [{"do": "use_skill", "skill": "zap", "pid": [1]}]),
            ("input-spawn-call-pid-wrong-form-true", "a spawn's use_skill call whose pid is true",
             [{"do": "use_skill", "skill": "zap", "pid": True}])):
        bad_run_case(N, cid, f"{what} is refused (since 0.32.0).", "errors", base | {"spawns": [s1 | {"calls": calls}]})
    assert "error" not in run_npc(base | {"spawns": [s1 | {"calls": [{"do": "say", "text": "x"}]}]})
    assert "error" not in run_npc(base | {"spawns": [s1 | {"calls": None}]})
    # the members above, each of the right form, run
    assert "error" not in run_npc(base | {"players": [p1 | {
        "name": "Ace", "level": 3, "ship": 8, "freq": -1, "flags": ["won"], "items": {"gem": 1},
        "standing": {"example.pack/rift": -5}, "titles": ["Champ"], "quests": {"first-light": "active"}}],
        "spawns": [s1 | {"params": {}, "group": "g"}]})
    # 0.10.0: an entry naming an NPC index the run never made does nothing: the run is as without it
    absent = run_npc(rbase | {"script": []})
    run_case(N, "input-script-npc-never-made", "A hit on an NPC index the run never made does nothing: the run is "
             "as without it (since 0.10.0).", "operations",
             rbase | {"script": [{"tick": 5, "do": "hit", "pid": 1, "npc": 3, "damage": 40}]},
             lambda o, a=absent: o == a)
    # 0.10.0: the script runs before the spawns in a tick, so a hit at the spawn's own tick finds no NPC yet;
    # an entry whose do does not list npc runs whatever its npc
    run_case(N, "input-script-npc-not-yet-made", "A hit at the tick an NPC spawns comes before the spawn, so it "
             "names an NPC the run has not made yet and does nothing (since 0.10.0).", "operations",
             rbase | {"script": [{"tick": 0, "do": "hit", "pid": 1, "npc": 0, "damage": 40}]},
             lambda o, a=run_npc(rbase | {"script": []}): o == a)
    run_case(N, "input-script-npc-not-listed", "A death entry with an npc member its do does not list kills the "
             "player as one without it (since 0.10.0).", "operations",
             rbase | {"script": [{"tick": 5, "do": "death", "pid": 1, "npc": 9}]},
             lambda o, a=run_npc(rbase | {"script": [{"tick": 5, "do": "death", "pid": 1}]}): o == a)
    # 0.10.0: values, zone and banner_packs given as null are as if absent
    for m in ("values", "zone", "banner_packs"):
        run_case(N, f"input-{m.replace('_', '-')}-null", f"{m} given as null runs as without it (since 0.9.0).",
                 "operations", base | {m: None}, lambda o, a=run_npc(base): o == a)
    bad_run_case(N, "settings-min-not-a-number", "A setting whose min is not a number, with an arena value for "
                 "it and a reference to it, is refused: the pack does not check valid (since 0.9.0).", "errors",
                 {"files": {MINI_PATH: mini(replace={"hp = 500": 'hp = { setting = "DroneHp", default = 500 }'})},
                  "settings": [{"key": "DroneHp", "type": "int", "min": "x"}], "values": {"DroneHp": 300}})
    run_case(N, "region-hidden-by-place-not-read", "A region whose name a pack place takes is not read: a null value "
             "under that name runs, and the NPC wanders the place.", "operations", {
        "files": drift | {"server/places.toml": '[circle]\nyard = { x = 1500, y = 1500, r = 200 }\n'},
        "regions": {"yard": None}, "seed": 3, "spawns": [{"npc": "drift", "at": [1500, 1500]}], "ticks": 120,
        "sample_every": 60},
        lambda o: len(evs(o, "spawn")) == 1 and all((e["x"] - 1500) ** 2 + (e["y"] - 1500) ** 2 <= 200 ** 2
                                                    for e in evs(o, "pos")))
    run_case(N, "region-pixel-whole-map", "The largest pixel rectangle runs: the whole map, 0 to 16383 each way, "
             "and the NPC wanders it.", "operations", {
        "files": drift, "regions": {"yard": {"x": 0, "y": 0, "w": 16384, "h": 16384}}, "seed": 7,
        "spawns": [{"npc": "drift", "at": [8192, 8192]}], "ticks": 120, "sample_every": 60},
        lambda o: len(evs(o, "spawn")) == 1 and o["npcs"][0]["alive"])

    build_host()



# ---------------------------------------------------------------- flight, firing and reactions (since 0.16.0)

def nose(x, y, rot, radius=14):
    """Where a shot leaves an NPC at (x, y) pixels facing rot."""
    return (x * 1000 + radius * ROT[rot][0]) // 1000, (y * 1000 + radius * ROT[rot][1]) // 1000


def samples(o, npc_i=0):
    return [e for e in o["events"] if e["ev"] == "pos" and e["npc"] == npc_i]


def at_tick(o, t, npc_i=0):
    return next(e for e in samples(o, npc_i) if e["tick"] == t)


def hold_at(at, extra=""):
    return f'[behaviour]\ninitial = "h"\nstates = [ {{ id = "h", kind = "hold", at = {at}{extra} }} ]\n'


def gunner(step, state='{ id = "f", kind = "idle" }'):
    return (f'[behaviour]\ninitial = "f"\naggro_radius = 2000\nstates = [ {state} ]\n'
            f'[[skill]]\nid = "shot"\ncooldown_ms = 60000\nunfair_ok = true\nsteps = [ {step} ]\n')


def build_flight():
    F = "run-flight"
    run_case(F, "ship-turns-accelerates-brakes", "Ship flight by default, with the model's settings (rotation "
             "400, thrust 16, speed 2000): facing down, it turns 90 degrees at 3.6 degrees a tick before thrusting, "
             "gains at most 16 milli-pixels a tick each tick up to 2000, then brakes into the point without an "
             "instant stop.", "flight", {
        "files": {"server/npcs/s.npc.toml": npc("s", hold_at("[5400, 5000]"), flight=None)},
        "spawns": [{"npc": "s", "at": [5000, 5000]}], "ticks": 420, "sample_every": 20},
        lambda o: (at_tick(o, 20)["rot"], at_tick(o, 20)["vx"]) == (12, 0)
        and max(e["vx"] for e in samples(o)) == 2000
        and all(abs(b["vx"] - a["vx"]) <= 16 * 20 for a, b in zip(samples(o), samples(o)[1:]))
        and all(a["x"] <= b["x"] for a, b in zip(samples(o), samples(o)[1:]))
        and any(0 < e["vx"] < 400 for e in samples(o)) and o["npcs"][0]["x"] == 5400 and samples(o)[-1]["vx"] == 0)
    run_case(F, "ship-settings-and-caps", "Each ship's row of ship_settings sets its flight, capped by the NPC's own "
             "stats: ship 3 turns at its lower rotation, 100 (0.9 degrees a tick), accelerates at the lower thrust (40) and "
             "tops out at the lowest speed (MaximumSpeed 800); ship 5, with no row, turns at stats.turn 90 degrees "
             "a second, also 0.9 degrees a tick.", "flight", {
        "files": {"server/npcs/a.npc.toml": npc("a", hold_at("[6000, 5000]"), flight=None),
                  "server/npcs/b.npc.toml": npc("b", "turn = 90\n" + hold_at("[6000, 6000]"), ship=5, flight=None)},
        "ship_settings": {"3": {"InitialRotation": 100, "MaximumRotation": 300, "InitialThrust": 40, "MaximumThrust": 50,
                                "InitialSpeed": 5000, "MaximumSpeed": 800},
                          "4": {"InitialRotation": 4000}},
        "spawns": [{"npc": "a", "at": [5000, 5000]}, {"npc": "b", "at": [5000, 6000]}], "ticks": 300,
        "sample_every": 10},
        lambda o: at_tick(o, 50)["rot"] == at_tick(o, 50, 1)["rot"] == 15 and at_tick(o, 50)["vx"] == 0
        and max(e["vx"] for e in samples(o)) == 800
        and all(abs(b["vx"] - a["vx"]) <= 400 for a, b in zip(samples(o), samples(o)[1:])))
    run_case(F, "drone-flight", "flight = \"drone\" keeps the instant movement: full speed at once, facing the way "
             "it goes, and a dead stop at the point, with no stored velocity.", "flight", {
        "files": {"server/npcs/s.npc.toml": npc("s", hold_at("[5400, 5000]"))},
        "spawns": [{"npc": "s", "at": [5000, 5000]}], "ticks": 250, "sample_every": 50},
        lambda o: [(e["x"], e["rot"], e["vx"]) for e in samples(o)] == [
            (5002, 10, 0), (5102, 10, 0), (5202, 10, 0), (5302, 10, 0), (5400, 10, 0), (5400, 10, 0)])
    run_case(F, "drone-state", "A state's flight overrides the NPC's: a ship NPC in a drone state moves "
             "instantly.", "flight", {
        "files": {"server/npcs/s.npc.toml": npc("s", hold_at("[5400, 5000]", ', flight = "drone"'), flight=None)},
        "spawns": [{"npc": "s", "at": [5000, 5000]}], "ticks": 0, "sample_every": 1},
        lambda o: (samples(o)[0]["x"], samples(o)[0]["vx"]) == (5002, 0))
    run_case(F, "nose-waits-for-aim", "An aimed volley at a pilot to its side waits while the ship turns, then "
             "leaves the nose along the facing once that is within aim_arc_deg (10) of the pilot.",
             "emits-and-telegraphs", {
        "files": {"server/npcs/g.npc.toml": npc("g", gunner('{ do = "emit", pattern = "aimed", target = "top_threat" }'),
                                                flight=None)},
        "players": [pl(1, 6000, 5000)], "spawns": [{"npc": "g", "at": [5000, 5000]}], "ticks": 60},
        lambda o: len(evs(o, "emit")) == 1 and evs(o, "emit")[0]["tick"] > 20 and evs(o, "emit")[0]["rot"] == [11]
        and (evs(o, "emit")[0]["x"], evs(o, "emit")[0]["y"]) == nose(5000, 5000, 11))
    run_case(F, "nose-wide-arc", "With aim_arc_deg 180 the volley fires at once, still from the nose along the "
             "facing (down), not toward the pilot to its side; a spread's shots all share the nose line.",
             "emits-and-telegraphs", {
        "files": {"server/npcs/g.npc.toml": npc("g", gunner('{ do = "emit", pattern = "spread", count = 3, '
                                                            'arc_deg = 90, target = "top_threat", aim_arc_deg = 180 }'),
                                                flight=None)},
        "players": [pl(1, 6000, 5000)], "spawns": [{"npc": "g", "at": [5000, 5000]}], "ticks": 5},
        lambda o: [(e["tick"], e["x"], e["y"], e["rot"]) for e in evs(o, "emit")] == [(0, 5000, 5014, [20, 20, 20])])
    run_case(F, "nose-zero-arc", "With aim_arc_deg 0 it fires only when its rotation is exactly the pilot's.",
             "emits-and-telegraphs", {
        "files": {"server/npcs/g.npc.toml": npc("g", gunner('{ do = "emit", pattern = "aimed", target = "top_threat", '
                                                            'aim_arc_deg = 0 }'), flight=None)},
        "players": [pl(1, 6000, 5000)], "spawns": [{"npc": "g", "at": [5000, 5000]}], "ticks": 60},
        lambda o: [e["rot"] for e in evs(o, "emit")] == [[10]])
    run_case(F, "aim-lead", "aim = \"lead\" turns toward where the pilot will be in 10 ticks at its last tick's "
             "speed: a pilot flying up is led, so the shot leaves pointing above it, marked lead.",
             "emits-and-telegraphs", {
        "files": {"server/npcs/g.npc.toml": npc("g", gunner('{ do = "emit", pattern = "aimed", target = "top_threat", '
                                                            'aim = "lead", aim_arc_deg = 0 }'), flight=None)},
        "players": [pl(1, 5300, 5000, track=[{"tick": 0, "x": 5300, "y": 5000}, {"tick": 100, "x": 5300, "y": 4000}])],
        "spawns": [{"npc": "g", "at": [5000, 5000]}], "ticks": 60},
        lambda o: len(evs(o, "emit")) == 1 and evs(o, "emit")[0].get("lead") is True and evs(o, "emit")[0]["rot"][0] < 9)
    run_case(F, "angle-turns-then-fires", "An untargeted volley with angle_deg 90 asks to turn 90 degrees clockwise "
             "from the facing it had when due, and fires along the nose within the arc.", "emits-and-telegraphs", {
        "files": {"server/npcs/g.npc.toml": npc("g", gunner('{ do = "emit", pattern = "aimed", angle_deg = 90 }'),
                                                flight=None)},
        "players": [pl(1, 5000, 5500)], "spawns": [{"npc": "g", "at": [5000, 5000]}], "ticks": 60},
        lambda o: [e["rot"] for e in evs(o, "emit")] == [[29]] and evs(o, "emit")[0]["tick"] > 0)
    still = '[behaviour]\ninitial = "s"\naggro_radius = 0\nstates = [ { id = "s", kind = "idle", hit = "turn" } ]\n'
    run_case(F, "hit-turns-to-attacker", "A hit raises hit; with hit = \"turn\" the NPC turns toward where the "
             "attacker was for one second, then keeps that heading.", "transitions", {
        "files": {"server/npcs/s.npc.toml": npc("s", still, flight=None)},
        "players": [pl(1, 5000, 4000)], "spawns": [{"npc": "s", "at": [5000, 5000]}],
        "script": [{"tick": 10, "do": "hit", "pid": 1, "npc": 0, "damage": 10}], "ticks": 140, "sample_every": 10},
        lambda o: at_tick(o, 10)["rot"] == 20 and at_tick(o, 30)["rot"] not in (0, 20) and at_tick(o, 140)["rot"] == 0)
    walk = ('[behaviour]\ninitial = "w"\nstates = [ { id = "w", kind = "patrol", path = [[5000, 5000], [6000, 5000]], '
            'speed = 100EXTRA } ]\n')
    run_case(F, "hit-patrol-evades", "A patrol's default reaction is evade: hit from above, it flies away from the "
             "attacker (down) for one second, then resumes its path.", "transitions", {
        "files": {"server/npcs/s.npc.toml": npc("s", walk.replace("EXTRA", ""))},
        "players": [pl(1, 5100, 4500)], "spawns": [{"npc": "s", "at": [5000, 5000]}],
        "script": [{"tick": 100, "do": "hit", "pid": 1, "npc": 0, "damage": 10}], "ticks": 300, "sample_every": 50},
        lambda o: at_tick(o, 50)["y"] == 5000 and at_tick(o, 150)["y"] > 5040
        and at_tick(o, 300)["x"] > at_tick(o, 200)["x"])
    # The defaults: chase and guard turn, wander evades. Each turn case pairs the default with a hit = "none"
    # twin; the attacker hits from above and then slips away to the left, so the twin (now facing its new target,
    # the attacker) looks left while the default keeps turning toward where the hit came from for one second.
    mover = pl(2, 5000, 4000, track=[{"tick": 0, "x": 5000, "y": 4000}, {"tick": 100, "x": 5000, "y": 4000},
                                     {"tick": 120, "x": 4000, "y": 5000}])
    for kind, body in (("chase", 'kind = "chase", keep = [100, 400]'),
                       ("guard", 'kind = "guard", at = [5000, 5000], radius = 100')):
        st = '[behaviour]\ninitial = "s"\naggro_radius = 1000\nstates = [ { id = "s", ' + body + "HIT } ]\n"
        run_case(F, f"hit-default-{kind}-turns", f"A {kind} state's default reaction is turn: hit from above by a "
                 "pilot who then moves left, it keeps facing up, where the hit came from, for one second, while a "
                 "twin with hit = \"none\" faces the pilot; then it too faces the pilot.", "transitions", {
            "files": {"server/npcs/a.npc.toml": npc("a", st.replace("HIT", ""), flight=None),
                      "server/npcs/b.npc.toml": npc("b", st.replace("HIT", ', hit = "none"'), flight=None)},
            "players": [pl(1, 5300, 5000), mover],
            "spawns": [{"npc": "a", "at": [5000, 5000]}, {"npc": "b", "at": [5000, 5000]}],
            "script": [{"tick": 100, "do": "hit", "pid": 2, "npc": 0, "damage": 10},
                       {"tick": 100, "do": "hit", "pid": 2, "npc": 1, "damage": 10}],
            "ticks": 260, "sample_every": 20},
            lambda o: all(at_tick(o, t)["rot"] == 0 for t in (140, 160, 180, 200))
            and all(at_tick(o, t, 1)["rot"] == 30 for t in (160, 180, 200)) and at_tick(o, 260)["rot"] == 30)
    run_case(F, "hit-default-wander-evades", "A wander state's default reaction is evade: flying up toward its "
             "point when hit from above, it turns and flies down, away from the attacker, for one second.",
             "transitions", {
        "files": {"server/npcs/a.npc.toml": npc("a", '[behaviour]\ninitial = "w"\nstates = [ { id = "w", '
                                                     'kind = "wander", region = "yard", speed = 200, '
                                                     'pause_ms = 5000 } ]\n', flight=None)},
        "regions": YARD, "seed": 3, "players": [pl(2, 1500, 900)], "spawns": [{"npc": "a", "at": [1500, 1500]}],
        "script": [{"tick": 100, "do": "hit", "pid": 2, "npc": 0, "damage": 10}], "ticks": 240, "sample_every": 20},
        lambda o: at_tick(o, 100)["y"] < at_tick(o, 80)["y"] and at_tick(o, 180)["rot"] == 20
        and at_tick(o, 240)["y"] > at_tick(o, 160)["y"])
    run_case(F, "hit-jink","evade = \"jink\" adds 5 rotations for the first half second and takes 5 off for the "
             "second, so the escape zigzags.", "transitions", {
        "files": {"server/npcs/s.npc.toml": npc("s", walk.replace("EXTRA", ', evade = "jink"'))},
        "players": [pl(1, 5100, 4500)], "spawns": [{"npc": "s", "at": [5000, 5000]}],
        "script": [{"tick": 100, "do": "hit", "pid": 1, "npc": 0, "damage": 10}], "ticks": 200, "sample_every": 50},
        lambda o: at_tick(o, 150)["x"] < at_tick(o, 100)["x"] and at_tick(o, 200)["x"] > at_tick(o, 150)["x"]
        and at_tick(o, 100)["y"] < at_tick(o, 150)["y"] < at_tick(o, 200)["y"])
    run_case(F, "hit-flinch", "hit = \"flinch\" stops it for one second (a ship brakes), pausing its path.",
             "transitions", {
        "files": {"server/npcs/s.npc.toml": npc("s", walk.replace("EXTRA", ', hit = "flinch"'), flight=None)},
        "players": [pl(1, 5100, 4500)], "spawns": [{"npc": "s", "at": [5000, 5000]}],
        "script": [{"tick": 150, "do": "hit", "pid": 1, "npc": 0, "damage": 10}], "ticks": 300, "sample_every": 25},
        lambda o: 0 < at_tick(o, 175)["vx"] < at_tick(o, 150)["vx"] and at_tick(o, 225)["vx"] == 0
        and at_tick(o, 300)["vx"] > 0)
    turn_on = walk.replace("EXTRA", "").replace(
        '} ]\n', '}, { id = "x", kind = "idle" } ]\non = [ { from = "w", when = "hit", to = "x" } ]\n')
    run_case(F, "hit-transition-wins", "A transition on hit wins over the reaction: the NPC changes state and does "
             "not evade.", "transitions", {
        "files": {"server/npcs/s.npc.toml": npc("s", turn_on)},
        "players": [pl(1, 5100, 4500)], "spawns": [{"npc": "s", "at": [5000, 5000]}],
        "script": [{"tick": 100, "do": "hit", "pid": 1, "npc": 0, "damage": 10}], "ticks": 200, "sample_every": 50},
        lambda o: [(e["to"], e["why"]) for e in evs(o, "state")] == [("x", "hit")] and at_tick(o, 200)["y"] == 5000)
    run_case(F, "hit-needs-damage", "A hit that does no damage (armor 0 against bullets) is attacked but not hit.",
             "transitions", {
        "files": {"server/npcs/s.npc.toml": npc("s", "armor = { bullet = 0.0 }\n" + turn_on)},
        "players": [pl(1, 5100, 4500)], "spawns": [{"npc": "s", "at": [5000, 5000]}],
        "script": [{"tick": 100, "do": "hit", "pid": 1, "npc": 0, "damage": 10}], "ticks": 200, "sample_every": 50},
        lambda o: not evs(o, "state") and [e["amount"] for e in evs(o, "hit")] == [0])
    circler = ('[behaviour]\ninitial = "c"\naggro_radius = 1000\nstates = [ { id = "c", kind = "chase", '
               'keep = [100, 400], strafe = "cw" } ]\n')
    run_case(F, "chase-strafe", "strafe = \"cw\" circles the target clockwise inside the keep band, facing it, "
             "instead of stopping.", "behaviour-kinds", {
        "files": {"server/npcs/s.npc.toml": npc("s", circler, flight=None)},
        "players": [pl(1, 5000, 5000)], "spawns": [{"npc": "s", "at": [5200, 5000]}], "ticks": 400, "sample_every": 50},
        lambda o: len({(e["x"], e["y"]) for e in samples(o)}) == len(samples(o))
        and all(100 ** 2 <= (e["x"] - 5000) ** 2 + (e["y"] - 5000) ** 2 <= 500 ** 2 for e in samples(o)))
    base = {"files": {"server/npcs/s.npc.toml": npc("s", hold_at("[5400, 5000]"), flight=None)},
            "spawns": [{"npc": "s", "at": [5000, 5000]}], "ticks": 10}
    for cid, desc, value in (
            ("ship-settings-not-object", "ship_settings given as a list is refused.", []),
            ("ship-settings-bad-ship", "ship_settings keyed 9, not a ship, is refused.", {"9": {}}),
            ("ship-settings-bad-key", "A ship row with a key that is not a flight setting is refused.",
             {"1": {"Thrust": 10}}),
            ("ship-settings-out-of-range", "A flight setting above 65535 is refused.", {"1": {"InitialSpeed": 65536}}),
            ("ship-settings-float", "A flight setting written as 16.0 is refused.", {"1": {"InitialThrust": 16.0}})):
        bad_run_case(F, cid, desc, "flight", base | {"ship_settings": value})

def build_host():
    """run-host: what a server's host calls and script failures do, and the clamps on their numbers."""
    H = "run-host"
    idle = '[behaviour]\ninitial = "f"\nstates = [ { id = "f", kind = "idle" } ]\n'
    run_case(H, "spawner-refusal-once", "A spawner at the NPC limit logs spawn_refused once, not at each respawn "
             "period it tries again; after one of its spawns succeeds, its next refusal is logged again. A direct "
             "spawn at the limit is logged every time.", "spawners-at-run-time", {
        "files": {"server/npcs/m.npc.toml": npc("m", idle, hp=100),
                  "server/spawners.toml": '[[spawner]]\nnpc = "m"\nregion = "yard"\ngroup_size = 1\nmax_alive = 2\n'
                                          'respawn_s = 1\n'},
        "regions": YARD, "seed": 2, "zone": {"MaxPerArena": 2}, "players": [pl(1, 1500, 1500)],
        "spawns": [{"npc": "m", "at": [1200, 1200]}, {"npc": "m", "at": [1300, 1200], "tick": 150},
                   {"npc": "m", "at": [1400, 1200], "tick": 160}, {"npc": "m", "at": [1500, 1200], "tick": 330}],
        "script": [{"tick": 250, "do": "hit", "pid": 1, "npc": 0, "damage": 100},
                   {"tick": 320, "do": "hit", "pid": 1, "npc": 1, "damage": 100}],
        "ticks": 450},
        lambda o: [e["tick"] for e in evs(o, "spawn_refused")] == [0, 150, 160, 420])
    run_case(H, "hit-clamped-and-negative", "A hit with negative damage is refused: no hit event, no threat. A hit "
             "for more than 1,000,000 deals 1,000,000.", "damage", {
        "files": {"server/npcs/m.npc.toml": npc("m", idle, hp=1000000)},
        "players": [pl(1, 1300, 1000)], "spawns": [{"npc": "m", "at": [1000, 1000]}],
        "script": [{"tick": 5, "do": "hit", "pid": 1, "npc": 0, "damage": -50},
                   {"tick": 10, "do": "hit", "pid": 1, "npc": 0, "damage": 2000000}], "ticks": 12},
        lambda o: [(e["tick"], e["amount"], e["kind"]) for e in evs(o, "hit")] == [(10, 1000000, "kill")]
        and not evs(o, "aggro") and not evs(o, "heal"))
    run_case(H, "heal-capped", "A host heal restores health up to full and logs the amount gained: 0 at full, and "
             "for a negative amount; nothing for a dead NPC.", "damage", {
        "files": {"server/npcs/m.npc.toml": npc("m", idle, hp=1000)},
        "players": [pl(1, 1300, 1000)], "spawns": [{"npc": "m", "at": [1000, 1000]}],
        "script": [{"tick": 2, "do": "hit", "pid": 1, "npc": 0, "damage": 300},
                   {"tick": 3, "do": "heal", "npc": 0, "amount": 100},
                   {"tick": 4, "do": "heal", "npc": 0, "amount": 5000},
                   {"tick": 5, "do": "heal", "npc": 0, "amount": 10},
                   {"tick": 6, "do": "heal", "npc": 0, "amount": -10},
                   {"tick": 7, "do": "hit", "pid": 1, "npc": 0, "damage": 1000},
                   {"tick": 8, "do": "heal", "npc": 0, "amount": 100}], "ticks": 10},
        lambda o: [e["amount"] for e in evs(o, "heal")] == [100, 200, 0, 0] and not o["npcs"][0]["alive"])
    run_case(H, "heal-amount-clamped", "A host heal of more than 1,000,000 restores 1,000,000.", "damage", {
        "files": {"server/npcs/m.npc.toml": npc("m", idle, hp=3000000)},
        "players": [pl(1, 1300, 1000)], "spawns": [{"npc": "m", "at": [1000, 1000]}],
        "script": [{"tick": 2, "do": "hit", "pid": 1, "npc": 0, "damage": 1000000},
                   {"tick": 3, "do": "hit", "pid": 1, "npc": 0, "damage": 1000000},
                   {"tick": 4, "do": "heal", "npc": 0, "amount": 5000000}], "ticks": 5},
        lambda o: [e["amount"] for e in evs(o, "heal")] == [1000000] and o["npcs"][0]["hp"] == 2000000)
    walker = ('[behaviour]\ninitial = "walk"\nstates = [ { id = "walk", kind = "patrol", path = [[1000, 1000], '
              '[1400, 1000]], speed = 400 }, { id = "rest", kind = "idle" } ]\n'
              'on = [ { from = "walk", when = "attacked", to = "rest" } ]\n')
    boss = ('[behaviour]\ninitial = "wait"\nstates = [ { id = "wait", kind = "idle" } ]\n'
            '[encounter]\ntrigger = "command"\nreset_after = 30\n'
            'announce = { engage = "It wakes.", reset = "It sleeps.", defeat = "It falls." }\n')
    run_case(H, "reset", "A reset puts an NPC without an encounter back at its home, at full health, in its "
             "initial state, and logs reset; an encounter NPC resets as on a wipe; a dead NPC is not reset.",
             "encounters-at-run-time", {
        "files": {"server/npcs/w.npc.toml": npc("w", walker), "server/npcs/k.npc.toml": npc("k", boss),
                  "server/npcs/d.npc.toml": npc("d", idle, hp=10)},
        "regions": YARD, "players": [pl(1, 1500, 1500)],
        "spawns": [{"npc": "w", "at": [1000, 1000]}, {"npc": "k", "at": [1500, 1500]}, {"npc": "d", "at": [500, 500]}],
        "script": [{"tick": 50, "do": "hit", "pid": 1, "npc": 0, "damage": 300},
                   {"tick": 50, "do": "hit", "pid": 1, "npc": 2, "damage": 10},
                   {"tick": 55, "do": "engage", "npc": 1},
                   {"tick": 60, "do": "reset", "npc": 0}, {"tick": 60, "do": "reset", "npc": 1},
                   {"tick": 60, "do": "reset", "npc": 2}], "ticks": 62},
        lambda o: [(e["npc"], e["x"], e["y"], e["hp"]) for e in evs(o, "reset")] == [(0, 1000, 1000, 1000)]
        and [e["state"] for e in evs(o, "encounter")] == ["engaged", "resetting", "idle"]
        and o["npcs"][0]["state"] == "walk")
    # since 0.29.0: the host calls
    hc = ('[behaviour]\ninitial = "walk"\nstates = [ { id = "walk", kind = "patrol", path = [[1000, 1000], '
          '[1400, 1000]], speed = 400 }, { id = "rest", kind = "idle" }, { id = "home", kind = "return" } ]\n'
          'on = [ { from = "rest", when = "timer 2000", to = "walk" } ]\n')
    run_case(H, "host-set-state", "set_state enters the state as a taken transition, why host, and the state's "
             "own transitions run from there (rest's timer of 2000 ms runs from tick 10); its own state is no change, and does not start the timer again; a state "
             "the NPC has not got is unknown and a dead NPC dead, each a call_refused (since 0.29.0).",
             "host-calls-at-run-time", {
        "files": {"server/npcs/w.npc.toml": npc("w", hc, hp=100)},
        "players": [pl(1, 1500, 1500)], "spawns": [{"npc": "w", "at": [1000, 1000]}],
        "script": [{"tick": 10, "do": "set_state", "npc": 0, "state": "rest"},
                   {"tick": 10, "do": "set_state", "npc": 0, "state": "rest"},
                   {"tick": 20, "do": "set_state", "npc": 0, "state": "dance"},
                   {"tick": 150, "do": "set_state", "npc": 0, "state": "rest"},
                   {"tick": 400, "do": "hit", "pid": 1, "npc": 0, "damage": 100},
                   {"tick": 401, "do": "set_state", "npc": 0, "state": "walk"}], "ticks": 402},
        lambda o: [(e["tick"], e["to"]) for e in evs(o, "state")] == [(10, "rest"), (210, "walk")]
        and evs(o, "state")[0]["why"] == "host" and [(e["tick"], e["do"], e["why"]) for e in evs(o, "call_refused")]
        == [(20, "set_state", "unknown"), (401, "set_state", "dead")])
    run_case(H, "host-set-state-return", "set_state into a return state clears the NPC's threat and target, as "
             "entering it by a transition does (since 0.29.0).", "host-calls-at-run-time", {
        "files": {"server/npcs/w.npc.toml": npc("w", hc.replace('initial = "walk"', 'initial = "walk"\naggro_radius = 800'),
                                                hp=1000)},
        "players": [pl(1, 1200, 1000)], "spawns": [{"npc": "w", "at": [1000, 1000]}],
        "script": [{"tick": 30, "do": "set_state", "npc": 0, "state": "home"}], "ticks": 31},
        lambda o: [(e["tick"], e["to"], e["why"]) for e in evs(o, "state")] == [(30, "home", "host")]
        and evs(o, "aggro") and o["npcs"][0]["target"] is None)
    run_case(H, "host-say", "say is a local say with the text as given, no tokens replaced; a dead NPC's say is "
             "refused (since 0.29.0).", "host-calls-at-run-time", {
        "files": {"server/npcs/m.npc.toml": npc("m", idle, hp=10)},
        "players": [pl(1, 1300, 1000)], "spawns": [{"npc": "m", "at": [1000, 1000]}],
        "script": [{"tick": 5, "do": "say", "npc": 0, "text": "Halt, {player}."},
                   {"tick": 6, "do": "hit", "pid": 1, "npc": 0, "damage": 10},
                   {"tick": 7, "do": "say", "npc": 0, "text": "Ugh."}], "ticks": 8},
        lambda o: [(e["tick"], e["text"], e["to"]) for e in evs(o, "say")] == [(5, "Halt, {player}.", "local")]
        and [(e["tick"], e["why"]) for e in evs(o, "call_refused")] == [(7, "dead")])
    locked = ('[behaviour]\ninitial = "wait"\nstates = [ { id = "wait", kind = "idle" } ]\n'
              '[encounter]\ntrigger = "command"\nreset_after = 30\nlate_join = "locked"\n')
    run_case(H, "host-encounter-open", "set_encounter_open true lets a player who is not engaged hit a locked "
             "encounter, false locks it again, and a reset ends the override; an NPC with no encounter is unknown "
             "(since 0.29.0).", "host-calls-at-run-time", {
        "files": {"server/npcs/k.npc.toml": npc("k", locked, hp=100000),
                  "server/npcs/m.npc.toml": npc("m", idle, hp=100)},
        "players": [pl(1, 1500, 1500), pl(2, 1600, 1500)],
        "spawns": [{"npc": "k", "at": [1500, 1500]}, {"npc": "m", "at": [500, 500]}],
        "script": [{"tick": 5, "do": "engage", "npc": 0},
                   {"tick": 4, "do": "death", "pid": 2}, {"tick": 6, "do": "respawn", "pid": 2},
                   {"tick": 10, "do": "hit", "pid": 2, "npc": 0, "damage": 10},
                   {"tick": 4, "do": "set_encounter_open", "npc": 1, "open": True},
                   {"tick": 20, "do": "set_encounter_open", "npc": 0, "open": True},
                   {"tick": 21, "do": "hit", "pid": 2, "npc": 0, "damage": 10},
                   {"tick": 30, "do": "set_encounter_open", "npc": 0, "open": False},
                   {"tick": 31, "do": "hit", "pid": 2, "npc": 0, "damage": 10},
                   {"tick": 40, "do": "set_encounter_open", "npc": 0, "open": True},
                   {"tick": 50, "do": "reset", "npc": 0},
                   {"tick": 54, "do": "death", "pid": 2}, {"tick": 55, "do": "engage", "npc": 0},
                   {"tick": 56, "do": "respawn", "pid": 2},
                   {"tick": 60, "do": "hit", "pid": 2, "npc": 0, "damage": 10}], "ticks": 61},
        lambda o: [(e["tick"], e["kind"]) for e in evs(o, "hit") if e["pid"] == 2]
        == [(10, "blocked"), (21, "hit"), (31, "blocked"), (60, "blocked")]
        and [(e["tick"], e.get("late_join")) for e in evs(o, "encounter") if "late_join" in e]
        == [(20, "open"), (30, "locked"), (40, "open")]
        and [(e["tick"], e["why"]) for e in evs(o, "call_refused")] == [(4, "unknown")])
    # since 0.37.1: a host's close locks an open file's encounter too
    opened = locked.replace('late_join = "locked"', 'late_join = "open"')
    run_case(H, "host-encounter-close-open-file", "set_encounter_open false locks an encounter whose file says "
             "late_join = \"open\": a player not engaged hits it until the close, then that player's hit and a "
             "damage naming them are blocked, as are those of a player who comes back after the close, and a "
             "damage naming no player lands (since 0.37.1).", "host-calls-at-run-time", {
        "files": {"server/npcs/k.npc.toml": npc("k", opened, hp=100000)},
        "players": [pl(1, 1500, 1500), pl(2, 1600, 1500), pl(3, 1400, 1500)],
        "spawns": [{"npc": "k", "at": [1500, 1500]}],
        "script": [{"tick": 4, "do": "death", "pid": 2}, {"tick": 4, "do": "death", "pid": 3},
                   {"tick": 5, "do": "engage", "npc": 0}, {"tick": 6, "do": "respawn", "pid": 2},
                   {"tick": 10, "do": "hit", "pid": 2, "npc": 0, "damage": 10},
                   {"tick": 20, "do": "set_encounter_open", "npc": 0, "open": False},
                   {"tick": 21, "do": "hit", "pid": 2, "npc": 0, "damage": 10},
                   {"tick": 22, "do": "damage", "npc": 0, "amount": 10, "pid": 2},
                   {"tick": 25, "do": "respawn", "pid": 3},
                   {"tick": 26, "do": "hit", "pid": 3, "npc": 0, "damage": 10},
                   {"tick": 27, "do": "damage", "npc": 0, "amount": 10, "pid": 3},
                   {"tick": 28, "do": "damage", "npc": 0, "amount": 10}], "ticks": 29},
        lambda o: [(e["tick"], e["pid"], e["kind"], e["amount"], e.get("by")) for e in evs(o, "hit")]
        == [(10, 2, "hit", 10, None), (21, 2, "blocked", 0, None), (22, 2, "blocked", 0, "host"),
            (26, 3, "blocked", 0, None), (27, 3, "blocked", 0, "host"), (28, None, "hit", 10, "host")]
        and [(e["tick"], e.get("late_join")) for e in evs(o, "encounter") if "late_join" in e] == [(20, "locked")])
    run_case(H, "host-encounter-open-idle", "set_encounter_open on an idle encounter is kept, reported with state "
             "idle, and holds once it engages: a player not engaged then hits it (since 0.29.0).",
             "host-calls-at-run-time", {
        "files": {"server/npcs/k.npc.toml": npc("k", locked, hp=100000)},
        "players": [pl(1, 1500, 1500), pl(2, 1600, 1500)], "spawns": [{"npc": "k", "at": [1500, 1500]}],
        "script": [{"tick": 2, "do": "set_encounter_open", "npc": 0, "open": True},
                   {"tick": 4, "do": "death", "pid": 2}, {"tick": 5, "do": "engage", "npc": 0},
                   {"tick": 6, "do": "respawn", "pid": 2},
                   {"tick": 10, "do": "hit", "pid": 2, "npc": 0, "damage": 10}], "ticks": 11},
        lambda o: [(e["tick"], e["state"], e.get("late_join")) for e in evs(o, "encounter")]
        == [(2, "idle", "open"), (5, "engaged", None)]
        and [(e["tick"], e["kind"]) for e in evs(o, "hit")] == [(10, "hit")])
    back = locked.replace("reset_after = 30\n", "reset_after = 30\nrespawn = 1\n")
    run_case(H, "host-encounter-open-defeat", "A defeat ends set_encounter_open's setting: after the NPC respawns "
             "and engages again, a player not engaged is blocked (since 0.29.0).", "host-calls-at-run-time", {
        "files": {"server/npcs/k.npc.toml": npc("k", back, hp=100)},
        "players": [pl(1, 1500, 1500), pl(2, 1600, 1500)], "spawns": [{"npc": "k", "at": [1500, 1500]}],
        "script": [{"tick": 4, "do": "death", "pid": 2}, {"tick": 5, "do": "engage", "npc": 0},
                   {"tick": 6, "do": "respawn", "pid": 2},
                   {"tick": 8, "do": "set_encounter_open", "npc": 0, "open": True},
                   {"tick": 10, "do": "hit", "pid": 2, "npc": 0, "damage": 10},
                   {"tick": 20, "do": "hit", "pid": 1, "npc": 0, "damage": 1000},
                   {"tick": 150, "do": "death", "pid": 2}, {"tick": 151, "do": "engage", "npc": 0},
                   {"tick": 152, "do": "respawn", "pid": 2},
                   {"tick": 160, "do": "hit", "pid": 2, "npc": 0, "damage": 10}], "ticks": 161},
        lambda o: [(e["tick"], e["kind"]) for e in evs(o, "hit") if e["pid"] == 2] == [(10, "hit"), (160, "blocked")]
        and [e["state"] for e in evs(o, "encounter")] == ["engaged", "engaged", "defeated", "engaged"]
        and any(e.get("respawn") for e in evs(o, "spawn")))
    # since 0.30.0: use_skill and move_to
    caster = ('[behaviour]\ninitial = "f"\naggro_radius = 3000\nstates = [ { id = "f", kind = "idle" }, '
              '{ id = "home", kind = "return" }, { id = "run", kind = "flee", from = "nearest", to = [50, 50] } ]\n'
              '[[skill]]\nid = "nope"\ncooldown_ms = 60000\nrange = [0, 1]\nwhen = "hp < 0.01"\nunfair_ok = true\n'
              'steps = [ { do = "emit", pattern = "aimed", target = "top_threat", weapon = "bullet" } ]\n'
              '[[skill]]\nid = "long"\ncooldown_ms = 100\nrange = [0, 1]\nwhen = "hp < 0.01"\nunfair_ok = true\n'
              'steps = [ { at_ms = 0, do = "telegraph", shape = "circle", target = "top_threat", size = 50, ms = 500 } ]\n'
              '[[skill]]\nid = "alt"\ncooldown_ms = 100\nrange = [0, 1]\nwhen = "hp < 0.01"\nunfair_ok = true\n'
              'steps = [ { do = "say", text = "Alt.", to = "local" } ]\n')
    run_case(H, "host-use-skill", "use_skill starts a skill its when and range never allow, on the first tick the "
             "main slot is free and its cooldown is over; one waiting is replaced by a later one with no refusal; "
             "a skill the NPC has not got is unknown; a reset drops one waiting, unreported (since 0.30.0).",
             "host-calls-at-run-time", {
        "files": {"server/npcs/c.npc.toml": npc("c", caster, hp=1000)},
        "players": [pl(1, 1500, 1000)], "spawns": [{"npc": "c", "at": [1000, 1000]}],
        "script": [{"tick": 20, "do": "use_skill", "npc": 0, "skill": "nope"},
                   {"tick": 21, "do": "use_skill", "npc": 0, "skill": "nope"},
                   {"tick": 22, "do": "use_skill", "npc": 0, "skill": "long"},
                   {"tick": 30, "do": "use_skill", "npc": 0, "skill": "alt"},
                   {"tick": 31, "do": "use_skill", "npc": 0, "skill": "fly"},
                   {"tick": 80, "do": "use_skill", "npc": 0, "skill": "long"},
                   {"tick": 81, "do": "use_skill", "npc": 0, "skill": "alt"},
                   {"tick": 85, "do": "reset", "npc": 0}], "ticks": 140},
        lambda o: [(e["tick"], e["skill"]) for e in evs(o, "skill")]
        == [(20, "nope"), (22, "long"), (73, "alt"), (80, "long")]
        and [(e["tick"], e["do"], e["why"]) for e in evs(o, "call_refused")] == [(31, "use_skill", "unknown")])
    run_case(H, "host-use-skill-pid", "use_skill's pid is its run's target in place of the selector's choice: the "
             "top_threat shot aims at the pid; a pid not alive is unknown (since 0.30.0).",
             "host-calls-at-run-time", {
        "files": {"server/npcs/c.npc.toml": npc("c", caster, hp=1000)},
        "players": [pl(1, 1500, 1000), pl(2, 1000, 1500)], "spawns": [{"npc": "c", "at": [1000, 1000]}],
        "script": [{"tick": 10, "do": "use_skill", "npc": 0, "skill": "nope", "pid": 2},
                   {"tick": 11, "do": "death", "pid": 2},
                   {"tick": 12, "do": "use_skill", "npc": 0, "skill": "alt", "pid": 2}], "ticks": 13},
        lambda o: [(e["tick"], e["rot"]) for e in evs(o, "emit")] == [(10, [20])]
        and [(e["tick"], e["why"]) for e in evs(o, "call_refused")] == [(12, "unknown")]
        and o["npcs"][0]["target"] == 1)
    run_case(H, "host-use-skill-busy", "use_skill is busy in return or flee; one waiting is dropped as busy when "
             "the NPC enters one, not when the running skill ends; move_to is busy in return (since 0.30.0).",
             "host-calls-at-run-time", {
        "files": {"server/npcs/c.npc.toml": npc("c", caster, hp=1000)},
        "players": [pl(1, 1500, 1000)], "spawns": [{"npc": "c", "at": [1000, 1000]}],
        "script": [{"tick": 5, "do": "use_skill", "npc": 0, "skill": "long"},
                   {"tick": 6, "do": "use_skill", "npc": 0, "skill": "nope"},
                   {"tick": 7, "do": "set_state", "npc": 0, "state": "run"},
                   {"tick": 8, "do": "use_skill", "npc": 0, "skill": "nope"},
                   {"tick": 100, "do": "set_state", "npc": 0, "state": "home"},
                   {"tick": 101, "do": "use_skill", "npc": 0, "skill": "nope"},
                   {"tick": 102, "do": "move_to", "npc": 0, "x": 500, "y": 500}], "ticks": 103},
        lambda o: [(e["tick"], e["skill"]) for e in evs(o, "skill")] == [(5, "long")]
        and [(e["tick"], e["do"], e["why"]) for e in evs(o, "call_refused")]
        == [(7, "use_skill", "busy"), (8, "use_skill", "busy"), (101, "use_skill", "busy"), (102, "move_to", "busy")])
    gapped = caster + '[[phase]]\nid = "one"\nskills = ["nope"]\ngap_ms = 2000\n'
    run_case(H, "host-use-skill-gap-cooldown", "use_skill ignores the phase's skill list and its gap (a skill "
             "starts 5 ticks after one whose 2000 ms gap has not run), but waits for its own skill's cooldown: a "
             "second use of a skill with a 60 s cooldown never starts (since 0.30.0).", "host-calls-at-run-time", {
        "files": {"server/npcs/c.npc.toml": npc("c", gapped, hp=1000)},
        "players": [pl(1, 1500, 1000)], "spawns": [{"npc": "c", "at": [1000, 1000]}],
        "script": [{"tick": 10, "do": "use_skill", "npc": 0, "skill": "alt"},
                   {"tick": 15, "do": "use_skill", "npc": 0, "skill": "long"},
                   {"tick": 70, "do": "use_skill", "npc": 0, "skill": "nope"},
                   {"tick": 72, "do": "use_skill", "npc": 0, "skill": "nope"}], "ticks": 120},
        lambda o: [(e["tick"], e["skill"]) for e in evs(o, "skill")] == [(10, "alt"), (15, "long"), (70, "nope")]
        and [e["phase"] for e in evs(o, "phase")] == [1] and not evs(o, "call_refused"))
    mover_sk = ('[behaviour]\ninitial = "f"\naggro_radius = 3000\nstates = [ { id = "f", kind = "idle" } ]\n'
                '[[skill]]\nid = "lunge"\ncooldown_ms = 60000\nrange = [0, 1]\nwhen = "hp < 0.01"\nunfair_ok = true\n'
                'steps = [ { do = "move", kind = "to", to = "target", speed = 400 } ]\n'
                '[[skill]]\nid = "blink"\ncooldown_ms = 60000\nrange = [0, 1]\nwhen = "hp < 0.01"\nunfair_ok = true\n'
                'steps = [ { do = "move", kind = "warp", to = "target" } ]\n')
    run_case(H, "host-use-skill-pid-move", "use_skill's pid stays the target while its skill's move step resolves, "
             "after the step itself: a move to target flies at the pid, and a warp to target lands on the pid, "
             "not the NPC's own target (since 0.30.0).", "host-calls-at-run-time", {
        "files": {"server/npcs/m.npc.toml": npc("m", mover_sk, hp=1000)},
        "players": [pl(1, 1500, 1000), pl(2, 1000, 1500), pl(3, 5500, 5000), pl(4, 5000, 5500)],
        "spawns": [{"npc": "m", "at": [1000, 1000]}, {"npc": "m", "at": [5000, 5000]}],
        "script": [{"tick": 10, "do": "use_skill", "npc": 0, "skill": "lunge", "pid": 2},
                   {"tick": 10, "do": "use_skill", "npc": 1, "skill": "blink", "pid": 4}], "ticks": 200},
        lambda o: [(e["tick"], e["npc"], e["x"], e["y"]) for e in evs(o, "warp")] == [(10, 1, 5000, 5500)]
        and (o["npcs"][0]["x"], o["npcs"][0]["y"]) == (1000, 1500)
        and [n["target"] for n in o["npcs"]] == [1, 3])
    bgc = caster + ('[[skill]]\nid = "bg"\ncooldown_ms = 100\nrange = [0, 3000]\nunfair_ok = true\n'
                    'steps = [ { do = "signal", name = "tick" } ]\n'
                    '[[phase]]\nid = "one"\nskills = ["nope"]\nbackground = ["bg"]\n')
    run_case(H, "host-use-skill-background", "A use_skill start does not hold back the phase's background skills: "
             "one ready on the tick the use_skill starts starts first, on that tick (since 0.30.0).",
             "host-calls-at-run-time", {
        "files": {"server/npcs/c.npc.toml": npc("c", bgc, hp=1000)},
        "players": [pl(1, 1500, 1000)], "spawns": [{"npc": "c", "at": [1000, 1000]}],
        "script": [{"tick": 10, "do": "use_skill", "npc": 0, "skill": "alt"}], "ticks": 12},
        lambda o: [(e["tick"], e["skill"]) for e in evs(o, "skill")] == [(0, "bg"), (10, "bg"), (10, "alt")])
    seqc = caster + ('[[phase]]\nid = "one"\nskills = ["nope"]\nuntil_hp = 0.5\n'
                     'on_exit = [ { at_ms = 0, do = "telegraph", shape = "circle", target = "top_threat", size = 50, '
                     'ms = 300 } ]\n[[phase]]\nid = "two"\nskills = ["nope"]\n')
    run_case(H, "host-use-skill-after-sequence", "A use_skill waiting while a phase change's sequence runs starts on "
             "the tick after the sequence ends, as after a main skill (since 0.30.0).", "host-calls-at-run-time", {
        "files": {"server/npcs/c.npc.toml": npc("c", seqc, hp=1000)},
        "players": [pl(1, 1500, 1000)], "spawns": [{"npc": "c", "at": [1000, 1000]}],
        "script": [{"tick": 20, "do": "hit", "pid": 1, "npc": 0, "damage": 600},
                   {"tick": 21, "do": "use_skill", "npc": 0, "skill": "alt"}], "ticks": 80},
        lambda o: [e["tick"] for e in evs(o, "telegraph")] == [20]
        and [(e["tick"], e["skill"]) for e in evs(o, "skill")] == [(51, "alt")])
    run_case(H, "host-use-skill-pid-gone", "A use_skill waiting whose pid dies is dropped, unreported: it does not "
             "start when that player respawns (since 0.30.0).", "host-calls-at-run-time", {
        "files": {"server/npcs/c.npc.toml": npc("c", caster, hp=1000)},
        "players": [pl(1, 1500, 1000), pl(2, 1000, 1500)], "spawns": [{"npc": "c", "at": [1000, 1000]}],
        "script": [{"tick": 5, "do": "use_skill", "npc": 0, "skill": "long"},
                   {"tick": 6, "do": "use_skill", "npc": 0, "skill": "alt", "pid": 2},
                   {"tick": 10, "do": "death", "pid": 2}, {"tick": 20, "do": "respawn", "pid": 2}], "ticks": 120},
        lambda o: [(e["tick"], e["skill"]) for e in evs(o, "skill")] == [(5, "long")] and not evs(o, "call_refused"))
    cut = caster + ('[[skill]]\nid = "zap"\ncooldown_ms = 100\nrange = [0, 3000]\nunfair_ok = true\n'
                    'steps = [ { do = "signal", name = "zap" } ]\n'
                    '[[phase]]\nid = "one"\nskills = ["nope"]\nuntil_hp = 0.5\n'
                    '[[phase]]\nid = "two"\nskills = ["zap"]\n')
    run_case(H, "host-use-skill-phase-cut", "A phase change with no steps cuts a running skill and frees the main "
             "slot; a use_skill waiting, off cooldown and with a target, starts on the next tick, and the new "
             "phase's ready skill does not take the slot ahead of it on that tick (since 0.30.0).",
             "host-calls-at-run-time", {
        "files": {"server/npcs/c.npc.toml": npc("c", cut, hp=1000)},
        "players": [pl(1, 1500, 1000)], "spawns": [{"npc": "c", "at": [1000, 1000]}],
        "script": [{"tick": 10, "do": "use_skill", "npc": 0, "skill": "long"},
                   {"tick": 11, "do": "use_skill", "npc": 0, "skill": "alt"},
                   {"tick": 20, "do": "hit", "pid": 1, "npc": 0, "damage": 600}], "ticks": 30},
        lambda o: [(e["tick"], e["phase"]) for e in evs(o, "phase")] == [(0, 1), (20, 2)]
        and [(e["tick"], e["skill"]) for e in evs(o, "skill")] == [(10, "long"), (21, "alt"), (22, "zap")])
    run_case(H, "host-use-skill-background-unknown", "use_skill names a main-slot skill: one a phase runs in the "
             "background is unknown (since 0.30.0).", "host-calls-at-run-time", {
        "files": {"server/npcs/c.npc.toml": npc("c", bgc, hp=1000)},
        "players": [pl(1, 1500, 1000)], "spawns": [{"npc": "c", "at": [1000, 1000]}],
        "script": [{"tick": 5, "do": "use_skill", "npc": 0, "skill": "bg"}], "ticks": 6},
        lambda o: [(e["tick"], e["why"]) for e in evs(o, "call_refused")] == [(5, "unknown")]
        and [(e["tick"], e["skill"]) for e in evs(o, "skill")] == [(0, "bg")])
    run_case(H, "host-use-skill-pid-gone-busy", "When a waiting use_skill's pid dies in the update the NPC enters "
             "a flee state, it is dropped unreported, not as busy (since 0.30.0).", "host-calls-at-run-time", {
        "files": {"server/npcs/c.npc.toml": npc("c", caster, hp=1000)},
        "players": [pl(1, 1500, 1000), pl(2, 1000, 1500)], "spawns": [{"npc": "c", "at": [1000, 1000]}],
        "script": [{"tick": 5, "do": "use_skill", "npc": 0, "skill": "long"},
                   {"tick": 6, "do": "use_skill", "npc": 0, "skill": "alt", "pid": 2},
                   {"tick": 20, "do": "death", "pid": 2}, {"tick": 20, "do": "set_state", "npc": 0, "state": "run"}],
        "ticks": 30},
        lambda o: not evs(o, "call_refused") and [(e["tick"], e["skill"]) for e in evs(o, "skill")] == [(5, "long")]
        and [(e["tick"], e["to"]) for e in evs(o, "state")] == [(20, "run")])
    volley = caster + ('[[skill]]\nid = "volley"\ncooldown_ms = 60000\nrange = [0, 1]\nwhen = "hp < 0.01"\n'
                       'unfair_ok = true\nsteps = [ { do = "emit", pattern = "aimed", target = "top_threat", '
                       'weapon = "bullet", shots = 3, every_ms = 500 } ]\n')
    run_case(H, "host-use-skill-pid-respawn", "While a use_skill's run goes on, its pid is its target whenever that "
             "player is alive: a volley falling due while they are dead is skipped, and once they respawn the next "
             "aims at them again (since 0.30.0).", "host-calls-at-run-time", {
        "files": {"server/npcs/c.npc.toml": npc("c", volley, hp=1000)},
        "players": [pl(1, 1500, 1000), pl(2, 1000, 1500)], "spawns": [{"npc": "c", "at": [1000, 1000]}],
        "script": [{"tick": 10, "do": "use_skill", "npc": 0, "skill": "volley", "pid": 2},
                   {"tick": 30, "do": "death", "pid": 2}, {"tick": 70, "do": "respawn", "pid": 2}], "ticks": 120},
        lambda o: [(e["tick"], e["rot"]) for e in evs(o, "emit")] == [(10, [20]), (110, [20])])
    enr = caster + '[enrage]\nhard_at = 1\n'
    run_case(H, "host-use-skill-hard-enrage", "A use_skill waiting is dropped as busy when the NPC hard-enrages, "
             "and one called after it is busy (since 0.30.0).", "host-calls-at-run-time", {
        "files": {"server/npcs/c.npc.toml": npc("c", enr, hp=1000)},
        "players": [pl(1, 1500, 1000)], "spawns": [{"npc": "c", "at": [1000, 1000]}],
        "script": [{"tick": 5, "do": "use_skill", "npc": 0, "skill": "nope"},
                   {"tick": 6, "do": "use_skill", "npc": 0, "skill": "nope"},
                   {"tick": 110, "do": "use_skill", "npc": 0, "skill": "alt"}], "ticks": 111},
        lambda o: [(e["tick"], e["stage"]) for e in evs(o, "enrage")] == [(100, "hard")]
        and [(e["tick"], e["why"]) for e in evs(o, "call_refused")] == [(100, "busy"), (110, "busy")]
        and [(e["tick"], e["skill"]) for e in evs(o, "skill")] == [(5, "nope")])
    calm = caster.replace('aggro_radius = 3000', 'aggro_radius = 0')
    run_case(H, "host-use-skill-waits-for-target", "A use_skill without a pid waits for the NPC to have a target: "
             "it starts on the tick a hit gives it one (since 0.30.0).", "host-calls-at-run-time", {
        "files": {"server/npcs/c.npc.toml": npc("c", calm, hp=1000)},
        "players": [pl(1, 1500, 1000)], "spawns": [{"npc": "c", "at": [1000, 1000]}],
        "script": [{"tick": 5, "do": "use_skill", "npc": 0, "skill": "alt"},
                   {"tick": 50, "do": "hit", "pid": 1, "npc": 0, "damage": 10}], "ticks": 60},
        lambda o: [(e["tick"], e["skill"]) for e in evs(o, "skill")] == [(50, "alt")]
        and [e["tick"] for e in evs(o, "aggro")] == [50])
    hop = ('[behaviour]\ninitial = "f"\nstates = [ { id = "f", kind = "idle" }, { id = "s", kind = "idle" } ]\n'
           '[[skill]]\nid = "hop"\ncooldown_ms = 60000\nrange = [0, 1]\nwhen = "hp < 0.01"\nunfair_ok = true\n'
           'steps = [ { do = "move", kind = "to", to = [1400, 1000], speed = 400 } ]\n')
    run_case(H, "host-move-to-step-first", "A skill's move step goes first over a move_to: the NPC flies the step "
             "to its point, then resumes the move_to and arrives (since 0.30.0).", "host-calls-at-run-time", {
        "files": {"server/npcs/h.npc.toml": npc("h", hop, hp=1000, hostile=False, speed=400)},
        "players": [pl(1, 9000, 9000)], "spawns": [{"npc": "h", "at": [1000, 1000]}],
        "script": [{"tick": 5, "do": "move_to", "npc": 0, "x": 1000, "y": 1600},
                   {"tick": 6, "do": "use_skill", "npc": 0, "skill": "hop", "pid": 1}], "ticks": 500,
        "sample_every": 25},
        lambda o: max(e["x"] for e in evs(o, "pos")) >= 1379
        and [(e["tick"], e["x"], e["y"]) for e in evs(o, "arrive")] == [(287, 1000, 1600)]
        and (o["npcs"][0]["x"], o["npcs"][0]["y"]) == (1000, 1600))
    run_case(H, "host-move-to-set-state", "A host set_state ends a move_to: the NPC stops where it is and never "
             "arrives (since 0.30.0).", "host-calls-at-run-time", {
        "files": {"server/npcs/h.npc.toml": npc("h", hop, hp=1000, hostile=False, speed=400)},
        "spawns": [{"npc": "h", "at": [1000, 1000]}],
        "script": [{"tick": 5, "do": "move_to", "npc": 0, "x": 3000, "y": 1000},
                   {"tick": 60, "do": "set_state", "npc": 0, "state": "s"}], "ticks": 200},
        lambda o: not evs(o, "arrive") and (o["npcs"][0]["x"], o["npcs"][0]["y"]) == (1220, 1000))
    run_case(H, "host-move-to-ship", "A ship brakes into a move_to's point and holds there: arrive is reported "
             "once, and its speed comes to 0 there (since 0.30.0).",
             "host-calls-at-run-time", {
        "files": {"server/npcs/h.npc.toml": npc("h", hop, hp=1000, hostile=False, speed=400, flight=None)},
        "spawns": [{"npc": "h", "at": [1000, 1000]}],
        "script": [{"tick": 5, "do": "move_to", "npc": 0, "x": 1600, "y": 1000}], "ticks": 600,
        "sample_every": 50},
        lambda o: [(e["tick"], e["x"], e["y"]) for e in evs(o, "arrive")] == [(435, 1600, 1000)]
        and max(e["vx"] for e in evs(o, "pos")) > 0
        and [(e["x"], e["y"], e["vx"], e["vy"]) for e in evs(o, "pos") if e["tick"] >= 500] == [(1600, 1000, 0, 0)] * 3)
    walk = ('[behaviour]\ninitial = "f"\nstates = [ { id = "f", kind = "idle" }, { id = "g", kind = "patrol", '
            'path = [[2000, 2000], [2400, 2000]] } ]\non = [ { from = "f", when = "timer 3000", to = "g" } ]\n')
    run_case(H, "host-move-to", "move_to flies to the point at the NPC's speed, reports arrive once, and holds "
             "there until a transition; a later move_to replaces one; a point off the map is clamped to it "
             "(since 0.30.0).", "host-calls-at-run-time", {
        "files": {"server/npcs/w.npc.toml": npc("w", walk, hp=1000, speed=400)},
        "spawns": [{"npc": "w", "at": [1000, 1000]}, {"npc": "w", "at": [16200, 200]}],
        "script": [{"tick": 10, "do": "move_to", "npc": 0, "x": 1500, "y": 1000},
                   {"tick": 10, "do": "move_to", "npc": 1, "x": 9000, "y": 200},
                   {"tick": 20, "do": "move_to", "npc": 1, "x": 20000, "y": -100}], "ticks": 400,
        "sample_every": 50},
        lambda o: [(e["tick"], e["npc"], e["x"], e["y"]) for e in evs(o, "arrive")]
        == [(94, 1, 16383, 0), (134, 0, 1500, 1000)]
        and [(e["x"], e["y"]) for e in evs(o, "pos") if e["npc"] == 0 and 150 <= e["tick"] <= 250] == [(1500, 1000)] * 3
        and [e["tick"] for e in evs(o, "state")] == [300, 300] and (o["npcs"][0]["x"], o["npcs"][0]["y"]) != (1500, 1000))
    leashed = ('[behaviour]\ninitial = "f"\nleash = { radius = 300 }\nstates = [ { id = "f", kind = "idle" }, '
               '{ id = "home", kind = "return" } ]\non = [ { from = "f", when = "leash", to = "home" }, '
               '{ from = "home", when = "home_reached", to = "f" } ]\n')
    run_case(H, "host-move-to-leash", "move_to does not move home: past the leash the NPC raises leash, the "
             "transition to return ends the move, and it flies home (since 0.30.0).", "host-calls-at-run-time", {
        "files": {"server/npcs/w.npc.toml": npc("w", leashed, hp=1000, speed=400)},
        "spawns": [{"npc": "w", "at": [1000, 1000]}],
        "script": [{"tick": 10, "do": "move_to", "npc": 0, "x": 2000, "y": 1000}], "ticks": 400},
        lambda o: [(e["tick"], e["to"], e["why"]) for e in evs(o, "state")] == [(86, "home", "leash"), (162, "f", "home_reached")]
        and not evs(o, "arrive") and (o["npcs"][0]["x"], o["npcs"][0]["y"]) == (1000, 1000))
    # since 0.31.0: module spawners
    routed = ('[behaviour]\ninitial = "f"\nstates = [ { id = "f", kind = "patrol", path = "$route" } ]\n')
    mod = {"server/npcs/m.npc.toml": npc("m", idle, hp=100), "server/npcs/r.npc.toml": npc("r", routed, hp=100),
           "server/places.toml": "[point]\nbeacon = [1500, 1500]\n\n[path]\nlane = [[1100, 1100], [1900, 1900]]\n\n"
                                 "[gates]\nloop = [\"yard\", \"post\"]\n"}
    add = {"do": "spawner_add", "id": "m", "region": "yard", "max_alive": 3, "respawn_s": 1}
    run_case(H, "host-spawner", "A module spawner fills to max_alive in groups of group_size at the spawner step "
             "of its tick, respawns a group of up to group_size respawn_s after it first has fewer (two lost, two back "
             "at once), and once stopped spawns no more while its "
             "NPCs stay (since 0.31.0).", "host-calls-at-run-time", {
        "files": mod, "regions": YARD, "seed": 3, "players": [pl(1, 3000, 3000)],
        "script": [add | {"tick": 10, "number": 7, "group_size": 2},
                   {"tick": 50, "do": "hit", "pid": 1, "npc": 0, "damage": 100},
                   {"tick": 50, "do": "hit", "pid": 1, "npc": 1, "damage": 100},
                   {"tick": 200, "do": "spawner_stop", "number": 7},
                   {"tick": 210, "do": "hit", "pid": 1, "npc": 2, "damage": 100}], "ticks": 400},
        lambda o: [(e["tick"], e["npc"]) for e in evs(o, "spawn")] == [(10, 0), (10, 1), (10, 2), (150, 3), (150, 4)]
        and [n["alive"] for n in o["npcs"]] == [False, False, False, True, True])
    run_case(H, "host-spawner-refusals", "spawner_add is checked in order: an id that is not an NPC of the pack, a "
             "region that is not a place, or is a point, a path or gates, not an area, or a parameter left unfilled is unknown; a number running is busy; with "
             "32 running, limit. spawner_stop of a number not running is unknown; a stopped number may be added "
             "again (since 0.31.0).", "host-calls-at-run-time", {
        "files": mod, "regions": YARD, "zone": {"MaxPerArena": 200},
        "script": [add | {"tick": 1, "number": 0, "id": "ghost"},
                   add | {"tick": 1, "number": 0, "region": "nowhere"},
                   add | {"tick": 1, "number": 0, "region": "beacon"},
                   add | {"tick": 1, "number": 0, "region": "lane"},
                   add | {"tick": 1, "number": 0, "region": "loop"},
                   add | {"tick": 1, "number": 0, "id": "r"},
                   add | {"tick": 2, "number": 0, "max_alive": 1},
                   add | {"tick": 3, "number": 0, "id": "ghost"},
                   add | {"tick": 3, "number": 0},
                   {"tick": 4, "do": "spawner_stop", "number": 9},
                   {"tick": 5, "do": "spawner_stop", "number": 0},
                   add | {"tick": 6, "number": 0, "max_alive": 1}]
        + [add | {"tick": 7, "number": k, "max_alive": 1} for k in range(1, 33)], "ticks": 8},
        lambda o: [(e["tick"], e["do"], e["number"], e["why"]) for e in evs(o, "call_refused")]
        == [(1, "spawner_add", 0, "unknown")] * 6 + [(3, "spawner_add", 0, "unknown"), (3, "spawner_add", 0, "busy"),
                                                     (4, "spawner_stop", 9, "unknown"), (7, "spawner_add", 32, "limit")]
        and [e["tick"] for e in evs(o, "spawn")] == [2, 6] + [7] * 31)
    pack_sp = {"server/spawners.toml": '[[spawner]]\nnpc = "m"\nregion = "yard"\nmax_alive = 4\n'}
    alone = run_npc({"files": mod, "regions": YARD, "seed": 5,
                     "script": [add | {"tick": 0, "number": 0}], "ticks": 1})
    run_case(H, "host-spawner-stream", "A module spawner draws its points from spawn:m<number>, apart from the "
             "pack spawners' streams (module spawner 0 beside pack spawner 0): its NPCs stand where they would with no "
             "pack spawner; module spawners run "
             "after the pack's (since 0.31.0).", "host-calls-at-run-time", {
        "files": mod | pack_sp, "regions": YARD, "seed": 5,
        "script": [add | {"tick": 0, "number": 0}], "ticks": 1},
        lambda o: [(e["x"], e["y"]) for e in evs(o, "spawn")][4:]
        == [(e["x"], e["y"]) for e in evs(alone, "spawn")] and len(evs(o, "spawn")) == 7)
    guard = ('[behaviour]\ninitial = "g"\nstates = [ { id = "g", kind = "guard", at = "$post", radius = 0 } ]\n')
    run_case(H, "spawn-param-point-form", "A parameter filling a point field is a point only as exactly two whole "
             "numbers x,y: 1500,1500 is one, so that guard walks there; a,b, 1,2,3 and 1, 2 name no point, so "
             "those guards have none and stay (since 0.32.0).", "spawning", {
        "files": {"server/npcs/gd.npc.toml": npc("gd", guard, hp=100)},
        "spawns": [{"npc": "gd", "at": [1000, 1000], "params": {"post": v}}
                   for v in ("1500,1500", "a,b", "1,2,3", "1, 2")], "ticks": 100},
        lambda o: [(n["x"], n["y"]) == (1000, 1000) for n in o["npcs"]] == [False, True, True, True]
        and not evs(o, "call_refused"))
    # since 0.33.0: a parameter's point, and a spawn's at, are on the map
    run_case(H, "spawn-param-point-off-map", "A parameter's point is a point only on the map: 16383,16383 is one, so "
             "that guard walks toward it; -1,0 and 16384,0 name no point, so those guards have none and stay "
             "(since 0.33.0).", "spawning", {
        "files": {"server/npcs/gd.npc.toml": npc("gd", guard, hp=100)},
        "spawns": [{"npc": "gd", "at": [1000, 1000], "params": {"post": v}}
                   for v in ("16383,16383", "-1,0", "16384,0")], "ticks": 100},
        lambda o: [(n["x"], n["y"]) == (1000, 1000) for n in o["npcs"]] == [False, True, True])
    still = npc("post", '[behaviour]\ninitial = "i"\nstates = [ { id = "i", kind = "idle" } ]\n', hp=100)
    run_case(H, "spawn-at-map-edges", "A spawn's at may be anywhere on the map, its edges included (since 0.33.0).",
             "spawning", {
        "files": {"server/npcs/post.npc.toml": still},
        "spawns": [{"npc": "post", "at": [0, 0]}, {"npc": "post", "at": [16383, 16383]}], "ticks": 5},
        lambda o: [(n["x"], n["y"]) for n in o["npcs"]] == [(0, 0), (16383, 16383)])
    for cid, at in (("spawn-at-past-map", [16384, 0]), ("spawn-at-negative", [0, -1])):
        bad_run_case("run-numbers", f"input-{cid}", f"A spawn's at of {at} is off the map, so the run refuses "
                     "the input (since 0.33.0).", "errors", {
            "files": {"server/npcs/post.npc.toml": still},
            "spawns": [{"npc": "post", "at": at}], "ticks": 5})
    # since 0.32.0: host calls made with a spawn
    walk = ('[behaviour]\ninitial = "g"\nstates = [ { id = "g", kind = "guard", at = [2000, 2000], radius = 0 }, '
            '{ id = "h", kind = "hold" } ]\n')
    wf = {"server/npcs/w.npc.toml": npc("w", walk, hp=100)}
    late = run_npc({"files": wf, "spawns": [{"npc": "w", "at": [1000, 1000]}],
                    "script": [{"tick": 0, "do": "set_state", "npc": 0, "state": "h"}], "ticks": 0})
    assert [(n["x"], n["y"]) for n in late["npcs"]] != [(1000, 1000)], late
    run_case(H, "host-spawn-calls", "A spawn's calls take effect right after its NPC is made and before its "
             "first update, in order: it enters hold before its guard state ever moves it, so it stays where it "
             "spawned (an entry on the same tick is a step too late: the NPC is not made yet), and says its line "
             "(since 0.32.0).", "host-calls-at-run-time", {
        "files": wf, "spawns": [{"npc": "w", "at": [1000, 1000], "calls": [
            {"do": "set_state", "state": "h"}, {"do": "say", "text": "Holding."}]}], "ticks": 20},
        lambda o: [(e["tick"], e["ev"]) for e in o["events"] if e["ev"] in ("spawn", "state", "say")]
        == [(0, "spawn"), (0, "state"), (0, "say")] and evs(o, "state")[0]["why"] == "host"
        and [(n["x"], n["y"], n["state"]) for n in o["npcs"]] == [(1000, 1000, "h")])
    sk = ('[behaviour]\ninitial = "i"\nstates = [ { id = "i", kind = "idle" } ]\n'
          '[[skill]]\nid = "hail"\ncooldown_ms = 100\nrange = [0, 1]\nwhen = "hp < 0.01"\nunfair_ok = true\n'
          'steps = [ { do = "say", text = "Hail.", to = "local" } ]\n')
    sf = {"server/npcs/c.npc.toml": npc("c", sk, hp=100)}
    run_case(H, "host-spawn-calls-first-update", "A spawn's use_skill (with a pid) and move_to apply before the "
             "NPC's first update: in that update, on its spawn tick, the skill starts and the NPC moves from its "
             "spawn point toward the move_to point, though its idle state never moves it; a use_skill without a "
             "pid waits, as the NPC has no target yet (since 0.32.0).", "host-calls-at-run-time", {
        "files": sf, "players": [pl(1, 3000, 3000)],
        "spawns": [{"npc": "c", "at": [1000, 1000], "calls": [
                       {"do": "use_skill", "skill": "hail", "pid": 1}, {"do": "move_to", "x": 2000, "y": 1000}]},
                   {"npc": "c", "at": [1000, 2000], "calls": [{"do": "use_skill", "skill": "hail"}]}],
        "ticks": 0},
        lambda o: [(e["tick"], e["npc"], e["skill"]) for e in evs(o, "skill")] == [(0, 0, "hail")]
        and [(e["tick"], e["npc"]) for e in evs(o, "say")] == [(0, 0)]
        and o["npcs"][0]["x"] > 1000 and o["npcs"][0]["y"] == 1000
        and (o["npcs"][1]["x"], o["npcs"][1]["y"]) == (1000, 2000))
    run_case(H, "host-spawn-calls-refused", "A spawn's call is refused as any host call is, with the NPC it made; "
             "a spawn not made, at the NPC limit, drops its calls unreported (since 0.32.0).",
             "host-calls-at-run-time", {
        "files": wf, "zone": {"MaxPerArena": 1},
        "spawns": [{"npc": "w", "at": [1000, 1000], "calls": [{"do": "set_state", "state": "dance"}]},
                   {"npc": "w", "at": [1200, 1200], "calls": [{"do": "set_state", "state": "dance"}]}],
        "ticks": 5},
        lambda o: [(e["tick"], e["do"], e["npc"], e["why"]) for e in evs(o, "call_refused")]
        == [(0, "set_state", 0, "unknown")] and len(evs(o, "spawn")) == 1 and len(evs(o, "spawn_refused")) == 1)
    run_case(H, "host-spawner-null-members", "A spawner_add whose group_size and params are null is as if they "
             "were absent: groups of 1, no parameters (since 0.31.0).", "host-calls-at-run-time", {
        "files": mod, "regions": YARD,
        "script": [add | {"tick": 0, "number": 2, "group_size": None, "params": None}], "ticks": 1},
        lambda o: [e["tick"] for e in evs(o, "spawn")] == [0, 0, 0] and not evs(o, "call_refused"))
    two = {"server/npcs/q.npc.toml": npc("q", idle, hp=100)}
    both = run_npc({"files": mod | two, "regions": YARD, "seed": 9,
                    "script": [add | {"tick": 0, "number": 1, "max_alive": 2}], "ticks": 1})
    run_case(H, "host-spawner-readd", "A number added again after a stop goes on drawing from its spawn:m<n> stream "
             "(its NPC stands at the stream's second point), and runs after the module spawners already running: "
             "on the tick both spawn, spawner 2's NPC comes first (since 0.31.0).", "host-calls-at-run-time", {
        "files": mod | two, "regions": YARD, "seed": 9, "players": [pl(1, 3000, 3000)],
        "script": [add | {"tick": 0, "number": 1, "max_alive": 1},
                   add | {"tick": 0, "number": 2, "id": "q", "max_alive": 1, "respawn_s": 0},
                   {"tick": 5, "do": "spawner_stop", "number": 1},
                   {"tick": 10, "do": "hit", "pid": 1, "npc": 1, "damage": 100},
                   add | {"tick": 10, "number": 1, "max_alive": 1}], "ticks": 11},
        lambda o: [(e["tick"], e["id"]) for e in evs(o, "spawn")] == [(0, "m"), (0, "q"), (10, "q"), (10, "m")]
        and [(e["x"], e["y"]) for e in evs(o, "spawn") if e["id"] == "m"]
        == [(e["x"], e["y"]) for e in evs(both, "spawn")])
    run_case(H, "host-spawner-limit", "A module spawner at the NPC limit logs spawn_refused once, until one of its "
             "spawns succeeds, as a pack spawner does (since 0.31.0).", "host-calls-at-run-time", {
        "files": mod, "regions": YARD, "zone": {"MaxPerArena": 2}, "players": [pl(1, 3000, 3000)],
        "script": [add | {"tick": 0, "number": 1},
                   {"tick": 150, "do": "hit", "pid": 1, "npc": 0, "damage": 100}], "ticks": 400},
        lambda o: [e["tick"] for e in evs(o, "spawn_refused")] == [0, 303]
        and [e["tick"] for e in evs(o, "spawn")] == [0, 0, 202])
    hooks = {"server/scripts/warden.lua": "-- hooks\n"}
    mover = ('[behaviour]\ninitial = "go"\nstates = [ { id = "go", kind = "script", fn = "edge" } ]\n')
    run_case(H, "waypoint-off-map", "A script behaviour's point off the map is clamped to it, 0 to 16383.",
             "script-hooks-at-run-time", {
        "files": {"server/npcs/g.npc.toml": npc("g", mover, top='hooks = "scripts/warden.lua"')} | hooks,
        "spawns": [{"npc": "g", "at": [16200, 300]}],
        "scripts": {"edge": [{"tick": 0, "to": [20000, -500], "speed": 2000}]}, "ticks": 100},
        lambda o: (o["npcs"][0]["x"], o["npcs"][0]["y"]) == (16383, 0))
    gun = ('[behaviour]\ninitial = "f"\naggro_radius = 2000\nstates = [ { id = "f", kind = "idle" } ]\n'
           '[[skill]]\nid = "fan"\ncooldown_ms = 60000\nunfair_ok = true\n'
           'steps = [ { do = "emit", pattern = "script:petals", shots = 3, every_ms = 100 } ]\n')
    run_case(H, "script-shot-clamped", "Since 0.16.0 a script pattern's shots all leave the nose along the facing, "
             "whatever rotation and offset the function answers (one shot each); a failed call fires nothing, "
             "reports no emit, and logs script_error.",
             "script-hooks-at-run-time", {
        "files": {"server/npcs/s.npc.toml": npc("s", gun, top='hooks = "scripts/warden.lua"')} | hooks,
        "players": [pl(1, 6000, 5000)], "spawns": [{"npc": "s", "at": [5000, 5000]}],
        "scripts": {"petals": [[{"rot": 45, "dx": 9000, "dy": -5000}, {"rot": -1}], {"error": "failed"},
                               [{"rot": 40, "dx": -4096}]]}, "ticks": 30},
        lambda o: [(e["at"], e["rot"]) for e in evs(o, "emit")] == [([[5000, 5014], [5000, 5014]], [20, 20]),
                                                                     ([[5000, 5014]], [20])]
        and [(e["name"], e["error"]) for e in evs(o, "script_error")] == [("petals", "failed")])
    picky = ('[behaviour]\ninitial = "go"\naggro_radius = 2000\nstates = [ { id = "go", kind = "script", '
             'fn = "drift" } ]\n'
             '[[skill]]\nid = "zap"\ncooldown_ms = 60000\nunfair_ok = true\nwhen = "script:angry"\n'
             'steps = [ { do = "emit", pattern = "aimed" } ]\n')
    run_case(H, "script-errors", "A script condition that times out is false; a behaviour call that fails leaves "
             "the NPC where it is for each tick it fails; each logs script_error with the NPC.",
             "script-hooks-at-run-time", {
        "files": {"server/npcs/p.npc.toml": npc("p", picky, top='hooks = "scripts/warden.lua"', speed=1000)} | hooks,
        "players": [pl(1, 3000, 1000)], "spawns": [{"npc": "p", "at": [1000, 1000]}],
        "scripts": {"angry": {"error": "timeout"},
                    "drift": [{"tick": 0, "to": [1000, 2000]}, {"tick": 3, "error": "failed"},
                              {"tick": 6, "to": [1000, 2000]}]}, "ticks": 8},
        lambda o: not evs(o, "skill") and {e["npc"] for e in evs(o, "script_error")} == {0}
        and sorted({e["tick"] for e in evs(o, "script_error", name="drift")}) == [3, 4, 5]
        and evs(o, "script_error", name="angry", error="timeout"))
    keeper = ('[behaviour]\ninitial = "f"\nstates = [ { id = "f", kind = "idle" } ]\n'
              '[dialogue]\nstart = "hi"\n[[dialogue.node]]\nid = "hi"\ntext = "Well met."\n'
              'options = [ { text = "Secret", do = "end", if = "script:trusted", else_text = "Not yet" },\n'
              '  { text = "Bye", do = "end" } ]\n')
    run_case(H, "dialogue-script-error", "A dialogue option's script condition that fails is false, and its "
             "script_error has npc null.", "script-hooks-at-run-time", {
        "files": {"server/npcs/k.npc.toml": npc("k", keeper, hostile=False, top='hooks = "scripts/warden.lua"')} | hooks,
        "players": [pl(1, 1050, 1000)], "spawns": [{"npc": "k", "at": [1000, 1000]}],
        "scripts": {"trusted": {"error": "failed"}},
        "script": [{"tick": 1, "do": "open", "pid": 1, "npc": 0}], "ticks": 2},
        lambda o: evs(o, "script_error", npc=None, name="trusted", error="failed")
        and evs(o, "dialog")[0]["options"][0]["enabled"] is False)
    run_case(H, "track-clamped", "A player's positions are clamped to the map: a keyframe at x = -300 is at 0, "
             "inside the aggro radius of an NPC at 100; one at y = 17000 is at 16383, inside that of an NPC at "
             "16300.", "time-and-numbers", {
        "files": {"server/npcs/a.npc.toml": npc("a", '[behaviour]\ninitial = "f"\naggro_radius = 150\n'
                                                 'states = [ { id = "f", kind = "idle" } ]\n')},
        "players": [pl(1, -300, 100), pl(2, 8000, 17000)],
        "spawns": [{"npc": "a", "at": [100, 100]}, {"npc": "a", "at": [8000, 16300]}], "ticks": 5},
        lambda o: evs(o, "aggro", npc=0, pid=1) and evs(o, "aggro", npc=1, pid=2))

    # since 0.35.0: a spectator, from a ship_change to 9 until one to a ship, is not a living player
    SP = "spectators-at-run-time"
    watcher = ('[behaviour]\ninitial = "f"\naggro_radius = 400\nstates = [ { id = "f", kind = "idle" } ]\n')
    run_case(H, "spectator-not-targeted", "A ship_change to 9 makes the player a spectator: the NPC drops them from "
             "its threat and does not aggro on them while they spectate, though they stay in range; a ship_change "
             "to a ship makes them living again, and the NPC aggroes on them (since 0.35.0).", SP, {
        "files": {"server/npcs/a.npc.toml": npc("a", watcher)},
        "players": [pl(1, 1200, 1000)], "spawns": [{"npc": "a", "at": [1000, 1000]}],
        "script": [{"tick": 10, "do": "ship_change", "pid": 1, "ship": 9},
                   {"tick": 30, "do": "ship_change", "pid": 1, "ship": 4}], "ticks": 40},
        lambda o: [e["tick"] for e in evs(o, "aggro", npc=0, pid=1)] == [0, 30]
        and [(e["tick"], e["pid"]) for e in evs(o, "target", npc=0)] == [(10, None)])
    run_case(H, "spectator-threat-dropped", "The change to 9 drops the player's threat for good, as a death does: "
             "they hit the NPC, spectate, move out of its aggro radius and come back on a ship there, and the NPC "
             "has no target, though they hurt it (since 0.35.0).", SP, {
        "files": {"server/npcs/a.npc.toml": npc("a", watcher)},
        "players": [{"pid": 1, "name": "Pilot1", "track": [{"tick": 0, "x": 1200, "y": 1000},
                                                           {"tick": 20, "x": 2000, "y": 1000}]}],
        "spawns": [{"npc": "a", "at": [1000, 1000]}],
        "script": [{"tick": 2, "do": "hit", "pid": 1, "npc": 0, "damage": 100},
                   {"tick": 10, "do": "ship_change", "pid": 1, "ship": 9},
                   {"tick": 30, "do": "ship_change", "pid": 1, "ship": 4}], "ticks": 40},
        lambda o: o["npcs"][0]["target"] is None and o["npcs"][0]["hp"] == 900)
    run_case(H, "spectator-retarget-same-tick", "Two players in the aggro radius; the target goes into "
             "spectator mode, and the NPC aggroes on the other in the same tick, as after a death, with no tick "
             "without a target (since 0.35.0).", SP, {
        "files": {"server/npcs/a.npc.toml": npc("a", watcher)},
        "players": [pl(1, 1100, 1000), pl(2, 1300, 1000)], "spawns": [{"npc": "a", "at": [1000, 1000]}],
        "script": [{"tick": 10, "do": "ship_change", "pid": 1, "ship": 9}], "ticks": 15},
        lambda o: [(e["tick"], e["pid"]) for e in evs(o, "aggro", npc=0)] == [(0, 1)]
        and [(e["tick"], e["pid"]) for e in evs(o, "target", npc=0)] == [(10, 2)] and o["npcs"][0]["target"] == 2)
    gate = ('[behaviour]\ninitial = "wait"\nstates = [ { id = "wait", kind = "idle" } ]\n'
            '[encounter]\ntrigger = "post"\nreset_after = 30\n')
    run_case(H, "spectator-encounter-not-engaged", "A player outside an idle encounter's trigger hits it and goes "
             "into spectator mode in the same tick: the change drops their threat at once, as a death does, so the "
             "encounter does not engage on them that tick; a host engage later neither lists nor counts them "
             "(since 0.35.0).", SP, {
        "files": {"server/npcs/k.npc.toml": npc("k", gate, hp=100000)}, "regions": YARD,
        "players": [pl(1, 1100, 1100), pl(2, 1900, 1900)], "spawns": [{"npc": "k", "at": [1000, 1000]}],
        "script": [{"tick": 5, "do": "hit", "pid": 1, "npc": 0, "damage": 10},
                   {"tick": 5, "do": "ship_change", "pid": 1, "ship": 9},
                   {"tick": 10, "do": "engage", "npc": 0}], "ticks": 12},
        lambda o: [(e["tick"], e["kind"]) for e in evs(o, "hit")] == [(5, "hit")]
        and [(e["tick"], e["state"], e.get("players")) for e in evs(o, "encounter", npc=0)] == [(10, "engaged", [])])
    run_case(H, "spectator-hit-ignored", "A hit from a spectating player does nothing and reports nothing, as one "
             "from a dead player; after a ship_change back to a ship it lands (since 0.35.0).", SP, {
        "files": {"server/npcs/m.npc.toml": npc("m", idle, hp=1000)},
        "players": [pl(1, 1100, 1000)], "spawns": [{"npc": "m", "at": [1000, 1000]}],
        "script": [{"tick": 5, "do": "ship_change", "pid": 1, "ship": 9},
                   {"tick": 6, "do": "hit", "pid": 1, "npc": 0, "damage": 100},
                   {"tick": 7, "do": "ship_change", "pid": 1, "ship": 2},
                   {"tick": 8, "do": "hit", "pid": 1, "npc": 0, "damage": 100}], "ticks": 10},
        lambda o: [(e["tick"], e["kind"]) for e in evs(o, "hit")] == [(8, "hit")] and o["npcs"][0]["hp"] == 900)
    run_case(H, "spectator-use-skill-unknown", "use_skill naming a spectating player is refused as unknown, as one "
             "naming a player who is not alive (since 0.35.0).", SP, {
        "files": {"server/npcs/c.npc.toml": npc("c", caster, hp=1000)},
        "players": [pl(1, 1500, 1000), pl(2, 1000, 1500)], "spawns": [{"npc": "c", "at": [1000, 1000]}],
        "script": [{"tick": 11, "do": "ship_change", "pid": 2, "ship": 9},
                   {"tick": 12, "do": "use_skill", "npc": 0, "skill": "alt", "pid": 2}], "ticks": 13},
        lambda o: [(e["tick"], e["do"], e["why"]) for e in evs(o, "call_refused")] == [(12, "use_skill", "unknown")])
    for cid, desc, entry in (
            ("spectator-ship-change-bad-ship", "A ship_change's ship is a whole number from 1 to 9: 10 is refused "
             "(since 0.35.0).", {"tick": 1, "do": "ship_change", "pid": 1, "ship": 10}),
            ("spectator-ship-change-no-ship", "A ship_change needs its ship (since 0.35.0).",
             {"tick": 1, "do": "ship_change", "pid": 1})):
        bad_run_case(H, cid, desc, SP, {"files": {"server/npcs/m.npc.toml": npc("m", idle)},
                                        "players": [pl(1, 1100, 1000)], "spawns": [{"npc": "m", "at": [1000, 1000]}],
                                        "script": [entry], "ticks": 2})
    bad_run_case(H, "spectator-starting-ship-nine", "A starting ship is never 9: a player already spectating is "
                 "given on a ship, with a ship_change to 9 (since 0.35.0 in run_npc too).", SP, {
        "files": {"server/npcs/m.npc.toml": npc("m", idle)},
        "players": [pl(1, 1100, 1000, ship=9)], "spawns": [{"npc": "m", "at": [1000, 1000]}], "ticks": 2})

    # since 0.37.0: a host's damage, with and without a pid, and a host loot roll
    HC = "host-calls-at-run-time"
    run_case(H, "damage-with-pid", "A host damage with a pid deals its amount as given, with no armour, as that "
             "player's hit: it raises attacked (the patrol rests) and counts toward threat and the share, and its "
             "kill credits that player, with XP by share (since 0.37.0).", HC, {
        "files": {"server/npcs/w.npc.toml": npc("w", "armor = { bullet = 0.5 }\n" + walker, top="level = 10")},
        "players": [pl(1, 1100, 1100, level=10), pl(2, 1200, 1100, level=10)],
        "spawns": [{"npc": "w", "at": [1000, 1000]}],
        "script": [{"tick": 5, "do": "damage", "npc": 0, "amount": 300, "pid": 1},
                   {"tick": 10, "do": "hit", "pid": 2, "npc": 0, "damage": 200},
                   {"tick": 15, "do": "damage", "npc": 0, "amount": 600, "pid": 1}], "ticks": 20},
        lambda o: [(e["tick"], e["pid"], e["amount"], e["kind"], e.get("by")) for e in evs(o, "hit")]
        == [(5, 1, 300, "hit", "host"), (10, 2, 100, "hit", None), (15, 1, 600, "kill", "host")]
        and [(e["tick"], e["to"]) for e in evs(o, "state")] == [(5, "rest")]
        and [(e["killer"], e["contributors"]) for e in evs(o, "death")] == [(1, [1, 2])]
        and [(e["pid"], e["amount"]) for e in evs(o, "xp")] == [(1, 99), (2, 11)])
    run_case(H, "damage-without-pid", "A host damage with no pid gives no threat and no share and raises nothing "
             "(the patrol walks on); more than 1,000,000 deals 1,000,000; its kill is credited to no one, with no "
             "XP or loot for no contributor (since 0.37.0).", HC, {
        "files": {"server/npcs/w.npc.toml": npc("w", walker + '[rewards]\nxp = 50\n', hp=1500000)},
        "players": [pl(1, 1100, 1100)], "spawns": [{"npc": "w", "at": [1000, 1000]}],
        "script": [{"tick": 5, "do": "damage", "npc": 0, "amount": 2000000},
                   {"tick": 10, "do": "damage", "npc": 0, "amount": 600000}], "ticks": 15},
        lambda o: [(e["tick"], e["pid"], e["amount"], e["kind"]) for e in evs(o, "hit")]
        == [(5, None, 1000000, "hit"), (10, None, 600000, "kill")]
        and not evs(o, "state") and not evs(o, "aggro")
        and [(e["killer"], e["contributors"]) for e in evs(o, "death")] == [(None, [])] and not evs(o, "xp"))
    locked = ('[behaviour]\ninitial = "wait"\nstates = [ { id = "wait", kind = "idle" } ]\n'
              '[encounter]\ntrigger = "command"\nreset_after = 30\nlate_join = "locked"\n')
    run_case(H, "damage-blocked", "A host damage is blocked, as a hit is, on a friendly or invulnerable NPC "
             "(reported as a blocked hit by the host); with a pid it is blocked by an encounter locked against that "
             "player (one who joined after the engage), and with none it lands (since 0.37.0).", HC, {
        "files": {"server/npcs/f.npc.toml": npc("f", idle, hostile=False),
                  "server/npcs/i.npc.toml": npc("i", idle, top="").replace("speed = 200\n",
                                                                           "speed = 200\ninvulnerable = true\n"),
                  "server/npcs/k.npc.toml": npc("k", locked, hp=1000)},
        "players": [pl(1, 3000, 3000), pl(2, 3100, 3000)],
        "spawns": [{"npc": "f", "at": [1000, 1000]}, {"npc": "i", "at": [1200, 1000]},
                   {"npc": "k", "at": [1400, 1000]}],
        "script": [{"tick": 2, "do": "damage", "npc": 0, "amount": 100, "pid": 1},
                   {"tick": 2, "do": "damage", "npc": 1, "amount": 100},
                   {"tick": 1, "do": "leave", "pid": 2},
                   {"tick": 3, "do": "engage", "npc": 2},
                   {"tick": 4, "do": "enter", "pid": 2},
                   {"tick": 5, "do": "damage", "npc": 2, "amount": 100, "pid": 2},
                   {"tick": 6, "do": "damage", "npc": 2, "amount": 100}], "ticks": 8},
        lambda o: [(e["npc"], e["pid"], e["amount"], e["kind"]) for e in evs(o, "hit")]
        == [(0, 1, 0, "blocked"), (1, None, 0, "blocked"), (2, 2, 0, "blocked"), (2, None, 100, "hit")]
        and o["npcs"][2]["hp"] == 900)
    run_case(H, "damage-refused", "A host damage on an NPC that is not alive is refused as dead; one naming a "
             "player who is dead or spectating as unknown (since 0.37.0).", HC, {
        "files": {"server/npcs/m.npc.toml": npc("m", idle, hp=1000)},
        "players": [pl(1, 1100, 1000), pl(2, 1200, 1000)], "spawns": [{"npc": "m", "at": [1000, 1000]}],
        "script": [{"tick": 2, "do": "death", "pid": 1},
                   {"tick": 3, "do": "damage", "npc": 0, "amount": 10, "pid": 1},
                   {"tick": 3, "do": "ship_change", "pid": 2, "ship": 9},
                   {"tick": 4, "do": "damage", "npc": 0, "amount": 10, "pid": 2},
                   {"tick": 5, "do": "damage", "npc": 0, "amount": 1000},
                   {"tick": 6, "do": "damage", "npc": 0, "amount": 10}], "ticks": 8},
        lambda o: [(e["tick"], e["do"], e["why"]) for e in evs(o, "call_refused")]
        == [(3, "damage", "unknown"), (4, "damage", "unknown"), (6, "damage", "dead")]
        and [(e["tick"], e["kind"]) for e in evs(o, "hit")] == [(5, "kill")])
    for cid, desc, entry in (
            ("damage-amount-zero", "A damage's amount is a whole number, 1 or more: 0 is refused (since 0.37.0).",
             {"tick": 1, "do": "damage", "npc": 0, "amount": 0}),
            ("damage-no-amount", "A damage needs its amount (since 0.37.0).", {"tick": 1, "do": "damage", "npc": 0}),
            ("roll-loot-no-pid", "A roll_loot needs its pid (since 0.37.0).",
             {"tick": 1, "do": "roll_loot", "table": "chest"})):
        bad_run_case(H, cid, desc, HC, {"files": {"server/npcs/m.npc.toml": npc("m", idle)},
                                        "players": [pl(1, 1100, 1000)], "spawns": [{"npc": "m", "at": [1000, 1000]}],
                                        "script": [entry], "ticks": 2})
    shielded = ('[behaviour]\ninitial = "f"\nstates = [ { id = "f", kind = "idle" } ]\n'
                '[[phase]]\nid = "one"\nuntil_hp = 0.5\non_exit = [ { do = "shield", ms = 1000 } ]\n'
                '[[phase]]\nid = "two"\ndamage_mult = 0.5\n')
    run_case(H, "damage-shield-and-phase", "A host damage is blocked by a shield, as a hit is, and the phase's "
             "damage_mult does not apply to it: in the second phase a hit of 100 deals 50 and a damage of 100 deals "
             "100 (since 0.37.0).", HC, {
        "files": {"server/npcs/b.npc.toml": npc("b", shielded, hp=1000)}, "players": [pl(1, 1000, 1200)],
        "spawns": [{"npc": "b", "at": [1000, 1000]}],
        "script": [{"tick": 10, "do": "damage", "npc": 0, "amount": 500, "pid": 1},
                   {"tick": 30, "do": "damage", "npc": 0, "amount": 100, "pid": 1},
                   {"tick": 150, "do": "hit", "pid": 1, "npc": 0, "damage": 100},
                   {"tick": 160, "do": "damage", "npc": 0, "amount": 100, "pid": 1}], "ticks": 170},
        lambda o: [(e["amount"], e["kind"], e.get("by")) for e in evs(o, "hit")]
        == [(500, "hit", "host"), (0, "blocked", "host"), (50, "hit", None), (100, "hit", "host")])
    pack = ('[behaviour]\ninitial = "w"\nsocial = { group = "pack", radius = 500 }\n'
            'states = [ { id = "w", kind = "idle" }, { id = "hurt", kind = "idle" } ]\n'
            'on = [ { from = "w", when = "hit", to = "hurt" } ]\n')
    run_case(H, "damage-social-and-hit", "A host damage with a pid raises hit (a transition on it is taken) and "
             "pulls in the NPC's social group (ally_attacked, threat for that player); one with no pid does "
             "neither (since 0.37.0).", HC, {
        "files": {"server/npcs/d.npc.toml": npc("d", pack)},
        "players": [pl(1, 3000, 3000)],
        "spawns": [{"npc": "d", "at": [1000, 1000]}, {"npc": "d", "at": [1300, 1000]},
                   {"npc": "d", "at": [5000, 5000]}, {"npc": "d", "at": [5300, 5000]}],
        "script": [{"tick": 5, "do": "damage", "npc": 0, "amount": 10, "pid": 1},
                   {"tick": 5, "do": "damage", "npc": 2, "amount": 10}], "ticks": 10},
        lambda o: [(e["npc"], e["to"]) for e in evs(o, "state")] == [(0, "hurt")]
        and [(e["npc"], e["pid"]) for e in evs(o, "aggro")] == [(0, 1), (1, 1)])
    still = '[behaviour]\ninitial = "s"\naggro_radius = 0\nstates = [ { id = "s", kind = "idle", hit = "turn" } ]\n'
    run_case(H, "damage-hit-reaction", "A host damage with a pid raises hit, so with no transition on it the NPC "
             "reacts from that player's position: hit = \"turn\" turns it toward them, as a hit does. One with no "
             "pid raises nothing, so the NPC beside it does not turn (since 0.37.0).", HC, {
        "files": {"server/npcs/s.npc.toml": npc("s", still, flight=None)},
        "players": [pl(1, 5000, 4000)],
        "spawns": [{"npc": "s", "at": [5000, 5000]}, {"npc": "s", "at": [8000, 5000]}],
        "script": [{"tick": 10, "do": "damage", "npc": 0, "amount": 10, "pid": 1},
                   {"tick": 10, "do": "damage", "npc": 1, "amount": 10}], "ticks": 140, "sample_every": 10},
        lambda o: at_tick(o, 10)["rot"] == 20 and at_tick(o, 30)["rot"] not in (0, 20) and at_tick(o, 140)["rot"] == 0
        and all(e["rot"] == 20 for e in samples(o, 1)))
    run_case(H, "damage-without-pid-kill-rewards", "A host damage with no pid that kills, after a player's hits: the "
             "death's killer is null, and the player who did damage is still a contributor and rewarded by share, "
             "with XP and loot (since 0.37.0).", HC, {
        "files": {"server/npcs/m.npc.toml": npc("m", idle + '[rewards]\nxp = 40\nloot = "chest"\n', hp=1000),
                  "server/loot/chest.toml": 'drops = [ { points = 100, split = "share" } ]\n'},
        "players": [pl(1, 1100, 1000)], "spawns": [{"npc": "m", "at": [1000, 1000]}],
        "script": [{"tick": 5, "do": "hit", "pid": 1, "npc": 0, "damage": 300},
                   {"tick": 10, "do": "damage", "npc": 0, "amount": 700}], "ticks": 12},
        lambda o: [(e["killer"], e["contributors"]) for e in evs(o, "death")] == [(None, [1])]
        and [(e["pid"], e["amount"]) for e in evs(o, "xp")] == [(1, 40)]
        and [(e["pid"], e["kind"], e["amount"], e["won"]) for e in evs(o, "loot")] == [(1, "points", 100, True)])
    run_case(H, "damage-spawn-call", "A damage made with a spawn goes with it, before the NPC's first update, "
             "as any host call does (since 0.37.0).", HC, {
        "files": {"server/npcs/m.npc.toml": npc("m", idle, hp=1000)},
        "players": [pl(1, 1100, 1000)],
        "spawns": [{"npc": "m", "at": [1000, 1000], "tick": 3,
                    "calls": [{"do": "damage", "amount": 250}, {"do": "damage", "amount": 100, "pid": 1}]}],
        "ticks": 5},
        lambda o: [(e["tick"], e["pid"], e["amount"]) for e in evs(o, "hit")] == [(3, None, 250), (3, 1, 100)]
        and o["npcs"][0]["hp"] == 650)
    bad_run_case(H, "damage-spawn-call-amount-zero", "A damage made with a spawn deals 1 or more: 0 is refused "
                 "(since 0.37.0).", HC, {
        "files": {"server/npcs/m.npc.toml": npc("m", idle)}, "players": [pl(1, 1100, 1000)],
        "spawns": [{"npc": "m", "at": [1000, 1000], "calls": [{"do": "damage", "amount": 0}]}], "ticks": 2})
    chest = ('drops = [\n  { points = 100, split = "share" },\n  { credits = 20, min_share = 0.3 },\n'
             '  { item = "gear", chance = 0.5 },\n]\nvariants.generous = { chance_scale = 2.0, credits_scale = 1.5 }\n')
    tables = {"server/npcs/m.npc.toml": npc("m", idle), "server/loot/chest.toml": chest}
    rolls = [{"tick": 1, "do": "roll_loot", "table": "chest", "pid": 1},
             {"tick": 2, "do": "roll_loot", "table": "chest", "pid": 1},
             {"tick": 3, "do": "roll_loot", "table": "chest", "pid": 2}]
    run_case(H, "roll-loot", "A host loot roll rolls the table for the player with the whole share, so points are "
             "whole and min_share always met, drawing from loot:host: the item is won and lost; the rows name the "
             "table in place of an NPC, and no NPC need be spawned (since 0.37.0).", HC, {
        "files": tables, "players": [pl(1, 1100, 1000), pl(2, 1200, 1000)], "seed": 1,
        "script": rolls, "ticks": 4},
        lambda o: [(e["pid"], e["table"], e["kind"], e["amount"]) for e in evs(o, "loot")][:2]
        == [(1, "chest", "points", 100), (1, "chest", "credits", 20)]
        and len(evs(o, "loot")) == 9 and all("npc" not in e for e in evs(o, "loot"))
        and {e["won"] for e in evs(o, "loot", kind="item")} == {True, False})
    run_case(H, "roll-loot-generous", "LootTable generous applies the table's variant to a host roll, and LootScale "
             "multiplies its chances (since 0.37.0).", HC, {
        "files": tables, "values": {"LootTable": "generous", "LootScale": 0.5},
        "players": [pl(1, 1100, 1000), pl(2, 1200, 1000)], "seed": 9, "script": rolls, "ticks": 4},
        lambda o: [e["amount"] for e in evs(o, "loot", kind="credits")] == [30, 30, 30]
        and {e["need"] for e in evs(o, "loot", kind="item")} == {50})
    run_case(H, "roll-loot-dead-or-spectating", "A host loot roll pays a dead player and a spectating one: a "
             "reward is not an action in play, so it is not refused (since 0.37.0).", HC, {
        "files": tables, "players": [pl(1, 1100, 1000), pl(2, 1200, 1000)], "seed": 1,
        "script": [{"tick": 1, "do": "death", "pid": 1}, {"tick": 1, "do": "ship_change", "pid": 2, "ship": 9},
                   {"tick": 2, "do": "roll_loot", "table": "chest", "pid": 1},
                   {"tick": 3, "do": "roll_loot", "table": "chest", "pid": 2}], "ticks": 4},
        lambda o: [e["pid"] for e in evs(o, "loot")] == [1, 1, 1, 2, 2, 2] and not evs(o, "call_refused"))
    run_case(H, "roll-loot-off-and-unknown", "With LootTable off a host roll gives no rows and no refusal; a table "
             "the pack does not have is refused as unknown, with table in place of npc (since 0.37.0).", HC, {
        "files": tables, "values": {"LootTable": "off"}, "players": [pl(1, 1100, 1000)],
        "script": [{"tick": 1, "do": "roll_loot", "table": "chest", "pid": 1},
                   {"tick": 2, "do": "roll_loot", "table": "nope", "pid": 1}], "ticks": 3},
        lambda o: not evs(o, "loot")
        and [(e["tick"], e["do"], e.get("table"), e["why"]) for e in evs(o, "call_refused")]
        == [(2, "roll_loot", "nope", "unknown")])


RIFT_MAP = {"rift": {"x": 2000, "y": 2000, "w": 2000, "h": 2000},
            "rift_centre": {"x": 2900, "y": 2900, "w": 200, "h": 200},
            "rift_gate": {"x": 2900, "y": 3950, "w": 200, "h": 50},
            "rift_exit": {"x": 2900, "y": 4100, "w": 200, "h": 100},
            "rift_north_wall": {"x": 2100, "y": 2000, "w": 1800, "h": 40},
            "drone_field": {"x": 5000, "y": 2000, "w": 800, "h": 800}}


def build_settings():
    """run-settings (since 0.32.1): place fields that refer to region, point and path settings, with the values a
    host passes for them: a region's name, and the centres of the arena's tiles in map pixels."""
    S = "run-settings"

    def c(t):
        return 16 * t + 8

    def states(s):
        return '[behaviour]\ninitial = "s"\nstates = [ { id = "s", ' + s + ' } ]\n'

    run_case(S, "path-setting-patrol", "A patrol's path refers to a path setting. The arena names the tiles "
             "(62, 62) and (68, 62); the host passes their centres in map pixels, [1000, 1000] and [1096, 1000], "
             "and the NPC patrols between them.", "setting-references", {
        "files": {"server/npcs/walker.npc.toml": npc("walker", states(
            'kind = "patrol", path = { setting = "Route" }, speed = 100, wait_ms = 500'))},
        "settings": [{"key": "Route", "type": "path"}],
        "values": {"Route": [[c(62), c(62)], [c(68), c(62)]]},
        "spawns": [{"npc": "walker", "at": [c(62), c(62)]}], "ticks": 400, "sample_every": 50},
        lambda o: any((e["x"], e["y"]) == (c(68), c(62)) for e in evs(o, "pos")) and all(c(62) <= e["x"] <= c(68) for e in evs(o, "pos")))
    blinker = npc("blinker", states('kind = "warp", to = { setting = "Post" }'))
    run_case(S, "point-setting-warp", "A warp's point refers to a point setting. The arena names the tile (40, 30); "
             "the host passes its centre, [648, 488], and the NPC warps there.", "setting-references", {
        "files": {"server/npcs/blinker.npc.toml": blinker},
        "settings": [{"key": "Post", "type": "point"}],
        "values": {"Post": [c(40), c(30)]},
        "spawns": [{"npc": "blinker", "at": [1000, 1000]}], "ticks": 20, "sample_every": 10},
        lambda o: (o["npcs"][0]["x"], o["npcs"][0]["y"]) == (648, 488))
    run_case(S, "point-setting-unset", "With no value for the point setting a warp refers to, the reference has no "
             "default, so the point is not given and the NPC stays where it spawned.", "setting-references", {
        "files": {"server/npcs/blinker.npc.toml": blinker},
        "settings": [{"key": "Post", "type": "point"}],
        "spawns": [{"npc": "blinker", "at": [1000, 1000]}], "ticks": 20, "sample_every": 10},
        lambda o: (o["npcs"][0]["x"], o["npcs"][0]["y"]) == (1000, 1000))
    run_case(S, "region-setting-wander", "A wander's area refers to a region setting. Its value is the name of one of "
             "the map's regions, here the 4 x 4 tiles from (40, 40), and the NPC wanders inside that region's "
             "pixels, 640 to 703 on each axis.", "setting-references", {
        "files": {"server/npcs/roamer.npc.toml": npc("roamer", states(
            'kind = "wander", region = { setting = "Yard" }, speed = 300'))},
        "settings": [{"key": "Yard", "type": "region"}],
        "values": {"Yard": "pen"},
        "regions": {"pen": {"tiles": [[40, 40, 4, 4]]}},
        "spawns": [{"npc": "roamer", "at": [c(41), c(41)]}], "seed": 7, "ticks": 600, "sample_every": 100},
        lambda o: len({(e["x"], e["y"]) for e in evs(o, "pos")}) > 3
        and all(640 <= e["x"] <= 703 and 640 <= e["y"] <= 703 for e in evs(o, "pos")))

    # since 0.32.2: a value off the map, or not whole numbers, is not used
    stays = lambda o: (o["npcs"][0]["x"], o["npcs"][0]["y"]) == (1000, 1000)  # noqa: E731
    for cid, post, what in [
        ("point-setting-off-map", [16384, 0], "x is 16384, one past the map's last pixel"),
        ("point-setting-negative", [-1, 0], "x is -1"),
        ("point-setting-not-whole", [648.5, 488], "x is not a whole number"),
    ]:
        run_case(S, cid, f"A point setting's value is not used when {what}: the warp's point is not given, and "
                 "the NPC stays where it spawned.", "setting-references", {
            "files": {"server/npcs/blinker.npc.toml": blinker},
            "settings": [{"key": "Post", "type": "point"}],
            "values": {"Post": post},
            "spawns": [{"npc": "blinker", "at": [1000, 1000]}], "ticks": 20, "sample_every": 10},
            stays, tags=["negative"])
    walker = npc("walker", states('kind = "patrol", path = { setting = "Route" }, speed = 100, wait_ms = 500'))
    for cid, route, what in [
        ("path-setting-off-map", [[1000, 1000], [16384, 1000]], "one of its points is off the map"),
        ("path-setting-not-points", [5, 6], "its items are numbers, not points"),
    ]:
        run_case(S, cid, f"A path setting's value is not used when {what}: the patrol has no path, and the NPC "
                 "stays where it spawned.", "setting-references", {
            "files": {"server/npcs/walker.npc.toml": walker},
            "settings": [{"key": "Route", "type": "path"}],
            "values": {"Route": route},
            "spawns": [{"npc": "walker", "at": [1000, 1000]}], "ticks": 200, "sample_every": 100},
            stays, tags=["negative"])


DESCRIPTIONS = {
    "examples": "check_npc_pack on whole example packs.",
    "errors": "check_npc_pack: one case for each error, and the order rules.",
    "warnings": "check_npc_pack: one case for each warning, and their order.",
    "values": "check_npc_pack: every value form, condition, event, step, pattern, move and behaviour, checked clean.",
    "run-behaviours": "run_npc: each behaviour kind and transition event.",
    "run-combat": "run_npc: threat, social aggro, skill choice, patterns, phases, shields, enrage and scaling.",
    "run-dialogue": "run_npc: dialogue walks, conditions, stale and refused picks.",
    "run-rewards": "run_npc: kill XP and personal loot rolls.",
    "run-extensions": "run_npc: script behaviours, patterns and conditions, emit budgets and the NPC limit.",
    "run-quests": "run_quest: the five example quests and world events, played through.",
    "run-quest-zone": "run_quest: zone-wide standing by pack, one XP total, levels without perks, personal loot "
                      "through the ledger, and the cap on stage changes in one tick.",
    "run-quest-parts": "run_quest: triggers, goal modifiers, timers, world flags and lasting results one by one.",
    "run-numbers": "run_npc: exact rounding, the seed's range and inclusive bounds, and input the run refuses.",
    "run-host": "run_npc: host calls (reset, heal, damage, roll_loot), script failures, spawner refusals and the clamps on hits, "
                "positions and script shots.",
    "run-flight": "run_npc: ship and drone flight, ship settings, nose-only firing and the aim arc, lead aim, hit "
                  "reactions and strafing (since 0.16.0).",
    "run-encounters": "run_npc: encounters (engage, wipe, reset, defeat, respawn, late join), spawners and the "
                      "example boss.",
    "run-settings": "run_npc: place fields that refer to region, point and path settings, with the values a host "
                    "passes for them (since 0.32.1), and values the engine does not use (since 0.32.2).",
}


def render():
    FILES.clear()
    build()
    build_run()
    build_flight()
    build_settings()
    build_quests(case, quest_run_case, DOCK_FILES, bad_quest_run_case)
    out = {}
    for name, cases in FILES.items():
        doc = {"$schema": "../../schema/vectors.schema.json", "spec": "npc", "spec_version": SPEC_VERSION,
               "description": DESCRIPTIONS[name], "cases": cases}
        out[f"{name}.json"] = json.dumps(doc, indent=2, ensure_ascii=False) + "\n"
    return out


def outputs():
    return {OUT / n: text for n, text in render().items()}


if __name__ == "__main__":
    sys.exit(genargs.run(outputs, "gen_npc_vectors.py"))
