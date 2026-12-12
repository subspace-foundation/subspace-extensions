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

REPO = Path(__file__).resolve().parents[1]
OUT = REPO / "conformance" / "vectors" / "npc"
SPEC_VERSION = "0.1.0"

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
    neg(E, "bad-pack-id", "A banner pack id with a space.", "pack-rewards",
        {"files": {"server/rewards.toml": 'uses_banners = ["Bad Pack"]\n'}}, ["bad_pack_id"])
    neg(E, "bad-param", "A parameter name with capitals.", "spawn-parameters",
        one(mini(replace={'{ id = "idle", kind = "idle" }': '{ id = "idle", kind = "patrol", path = "$Route" }'})),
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
    neg(E, "needs-hooks", "A script condition in an NPC without hooks.", "script-extension-points",
        one(mini(extra=SKILL_FAIR.replace('id = "zap"', 'id = "zap"\nwhen = "script:ready"'))), ["needs_hooks"])
    neg(E, "bad-weapon", "The mines pattern lays mines only.", "emit-patterns",
        one(mini(extra='\n[[skill]]\nid = "m"\nsteps = [ { do = "emit", pattern = "mines", weapon = "bullet" } ]\n')),
        ["bad_weapon"])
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

DESCRIPTIONS = {
    "examples": "check_npc_pack on whole example packs.",
    "errors": "check_npc_pack: one case for each error, and the order rules.",
    "warnings": "check_npc_pack: one case for each warning, and their order.",
    "values": "check_npc_pack: every value form, condition, event, step, pattern, move and behaviour, checked clean.",
}


def render():
    FILES.clear()
    build()
    out = {}
    for name, cases in FILES.items():
        doc = {"$schema": "../../schema/vectors.schema.json", "spec": "npc", "spec_version": SPEC_VERSION,
               "description": DESCRIPTIONS[name], "cases": cases}
        out[f"{name}.json"] = json.dumps(doc, indent=2, ensure_ascii=False) + "\n"
    return out


def main():
    files = render()
    if "--check" in sys.argv:
        stale = [n for n, text in files.items() if not (OUT / n).exists() or (OUT / n).read_text() != text]
        if stale:
            print("out of date: " + ", ".join(stale) + " (run python3 tools/gen_npc_vectors.py)")
            sys.exit(1)
        return
    OUT.mkdir(parents=True, exist_ok=True)
    for n, text in files.items():
        (OUT / n).write_text(text)
    print(f"wrote {len(files)} files, {sum(len(c) for c in FILES.values())} cases")


if __name__ == "__main__":
    main()
