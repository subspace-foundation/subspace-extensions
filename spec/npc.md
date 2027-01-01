---
id: npc
title: NPC packs
version: 0.41.0
status: draft
ops: [check_npc_pack, run_npc, run_quest]
errors: [bad_input]
---

# NPC packs

An **NPC** is a computer-flown ship that a zone puts in an arena: a swarm
drone, an elite guard, a quest-giver at the docks, a convoy to escort, or a
boss with phases. An **NPC pack** describes NPCs as data, in TOML files that
a server's NPC engine reads, so a zone can add them without writing engine
code. A pack can also hold loot tables, named places, the rewards it can
give, spawners, and quests and world events.

This page defines those files, the checks a server, a catalogue and an
author's tool apply to them (`check_npc_pack`), and what the engine does with
a checked pack (`run_npc`): how NPCs move, choose skills, take damage, talk
and reward players. It also defines quests and world events, and how a
server runs them (`run_quest`). NPC packs, and the quests and storylines
built on them, install like any other pack: a zone adds them with no server
rebuild. The script API for NPCs, and how a feature bundle carries an NPC
pack, are on their own pages or in later versions. The HUD messages that
show NPCs to players are on the [game HUD](game-hud.md) page.

Servers implement this page. Clients do not read NPC packs: they see NPCs as
players, and, when granted, through the game HUD.

## Compatibility

NPCs fly as ordinary players of a real ship type (1–8), so every client,
classic ones included, sees and fights them with no change. Everything else
an NPC shows (bars, telegraphs, dialogue windows, its own look) goes through
messages that only clients granted those capabilities receive.

Each NPC file starts with `format = 1`. A checker refuses a format it does
not read, before reading anything else, so a later format can change the
file freely. Within format 1, a key the page does not define is a
[warning](#warnings), not an error, so later versions can add keys that
older checkers pass over.

## Pack layout

The files sit in the server half of a pack:

```
server/npcs/<id>.npc.toml    one NPC each
server/loot/<id>.toml        loot tables
server/places.toml           named places
server/rewards.toml          the titles, looks and items the pack can give
server/spawners.toml         spawners that keep NPCs in the arena
server/quests/<id>.quest.toml  quests and world events (since 0.3.0)
server/scripts/*.lua         hooks, for NPCs and quests that name them
```

Only files whose paths have exactly this form are checked: a `.npc.toml`
file directly in `server/npcs/`, a `.toml` file directly in `server/loot/`,
a `.quest.toml` file directly in `server/quests/`, and the three named
files. Other files are not read, though a `hooks` entry
may name one under `server/scripts/`. An NPC's id is its file name without
`.npc.toml`, a loot table's id is its file name without `.toml`, and a
quest's id is its file name without `.quest.toml`.

The pack's [settings](lua-server-api.md#settings-schema) are declared in its
module manifest, as for any server module. The engine adds a
[standard block](#standard-settings) of its own.

A pack may have no module at all: a **data-only** pack, only the files
above without `server/scripts/`. It runs no Lua, so none of its NPCs or
quests may name `hooks` (`missing_file`, there being no file to name) or
use a [script extension point](#script-extension-points) (`needs_hooks`),
and it has no settings but the standard block (`settings` `[]`). A pack
with hooks has a module. How each kind is installed is the
[feature bundle](feature-bundle.md#npc-packs) page's.

## Values

Every file is TOML. The tables below give each key's form and range, with
these words:

- **whole number**: a TOML integer. A float such as `500.0` is not one.
- **number**: a TOML integer or float.
- **text**: a TOML string. Lengths are in bytes of UTF-8.
- **id**: text of 1–32 bytes, each a lower-case ASCII letter, a digit, `_`
  or `-`.
- **fraction**: a number from 0 to 1.
- **pair**: `[low, high]`, two whole numbers in the given range, with `low`
  at most `high`.
- **offset**: `[x, y]`, two whole numbers from −1024 to 1024, in pixels
  from the NPC's centre, turning with it.
- **point**: `[x, y]`, two whole numbers from 0 to 16383, in map pixels.
- **steps**: a list of [steps](#steps).

Ranges are inclusive. A key with a default may be left out. In an NPC file
or `spawners.toml`, every whole number and number may instead be a
[setting reference](#setting-references), except `format` and
`prominence`. Numbers inside conditions and events are written in them.

### Setting references

```toml
hp = { setting = "WardenHp", default = 12000 }
```

A number that the arena's owner can tune. `setting` names one of the pack's
own settings, matched without regard to case, and `default` is the value to
use while the arena gives none; it is required, and must have the field's
form and range. A whole-number field may refer to an `int` setting, and a
number field to an `int` or `number` setting.

A [place field](#place-references) may also refer to a setting:
`{ setting = "Route" }`, with no default. An area refers to a `region`
setting, a point to a `point` setting and a path to a `path` setting; no
place field refers to a `regions`, `staged_regions` or `stops` setting
(`setting_type`). Their values are read from the map, as the module API's
map-bound settings are, and reach the engine in map pixels:

- a `region` value is the name of one of the map's regions;
- a `point` value is `[x, y]`, the centre of the tile the arena names,
  `16 × t + 8` on each axis, as the module API gives a module a `point`;
- a `path` value is a list of such points, one for each tile, in order.

The host converts the tiles. The engine never sees tile numbers. With no
valid value and no default in the setting itself, a reference has no
default of its own, so the field is as if not given. The engine uses no
other value: a `point` value that is not two whole numbers from 0 to
16383, or a `path` value with any point that is not, is as if not given.

A reference to a setting the pack does not declare is a warning
(`unknown_setting`): the default is used. A reference to a setting of the
wrong type is an error (`setting_type`).

No other templating exists, so every file can be checked on its own.

### Spawn parameters

A place field, and a behaviour's `who`, may be left for whoever spawns the
NPC to fill in: `path = "$route"`. A parameter is `$` and 1–32 lower-case
letters, digits or `_`. [`check_npc_pack`](#operations) lists each NPC's
parameters, and a [spawner](#spawners) must fill every one. The script API
fills them for the NPCs it spawns.

### Place references

A **place field** names somewhere on the map. Its value is one of:

- the name of a place in [`places.toml`](#places);
- the name of a region of the arena's map;
- a [spawn parameter](#spawn-parameters);
- a [setting reference](#setting-references) without a default;
- for a point field, a point `[x, y]`, and for a path field, a list of 2–64
  points.

There are three kinds of place field:

| Kind | Accepts |
|---|---|
| area | a circle, rect or polygon place, or a map region |
| point | any place but a path, or a map region; an area means its centre |
| path | a path place |

The centre of a rect is the middle of its box, of a polygon the mean of its
corners, and of a map region the middle of the box around its tiles.

A **map region** is a set of the map's 16-pixel tiles, as a map's regions
are: it may be any shape, such as an L, a ring around a hole or several
pieces. A point `(px, py)` is inside it when its tile, `(px ÷ 16, py ÷ 16)`
rounded down, is one of the region's tiles. [Random
numbers](#random-numbers) gives its bounding box and centre.

A name that is a place or region of the wrong kind is an error
(`place_kind`). A name that is neither is a warning (`unknown_place`) when
the check is given the map's regions, and is not checked otherwise: a mode
can supply regions that a pack does not know.

Some point fields also take a word, as their tables say: `target` (the
NPC's current target), `telegraph` (where its last telegraph pointed),
`home` (where it spawned or its encounter's `home`) and `group` (the nearest
NPC of its social group).

### Target selectors

Where a field takes a **selector**, it is one of `top_threat`,
`second_threat`, `nearest`, `farthest`, `random`, `all`, `charge` (the
player or NPC its `escort` or `follow` behaviour names) and `self`.

### Conditions

A **condition** is a test the engine evaluates when it needs it: a skill's
`when`, a dialogue option's `if`. It combines atoms with `and`, `or`, `not`
and parentheses; `not` binds tightest and `or` loosest. Atoms are separated
by spaces; an operator may be written with or without spaces around it.
`not` and `(` may nest at most 64 levels deep (since 0.4.0); anything
deeper is `bad_condition`.

```
atom      = name op number | name | "quest:" id ("=" | "!=") state | "script:" function
op        = "<" | "<=" | ">" | ">=" | "=" | "!="
number    = ["-"] digits ["." digits]
state     = "none" | "active" | "done" | "failed"
```

Which atoms exist depends on where the condition is:

| Where | Atoms with an operator | Atoms alone |
|---|---|---|
| a skill's `when` | `hp` (a fraction of full health), `phase`, `players` (engaged players), `elapsed` (seconds in the fight) | `part:<id>` (the part is alive), `shielded`, `enraged`, `script:<function>` |
| a dialogue option's `if` | `level`, `ship`, `items:<id>` (how many the player has), `standing:<faction>` or `standing:<pack_id>/<faction>` ([since 0.3.0](#lasting-results)) | `flag:<name>`, `title:<id>`, `world:<name>`, `quest:<id> = <state>`, `script:<function>` |

Anything else is an error (`bad_condition`). `part:<id>` must name a part
of the NPC (`unknown_ref`). `items:<id>` is checked as an
[item reference](#pack-rewards).

### Events

An **event** is what a behaviour transition or a bark waits for. It is one
of:

| Event | Fires when |
|---|---|
| `aggro` | the NPC takes a target |
| `hit` | a player deals positive damage to the body or a part |
| `attacked` | a player damages it |
| `no_target` | it has no target left |
| `leash` | it goes past its leash |
| `home_reached` | a `return` behaviour arrives home |
| `ally_attacked` | an NPC of its social group is attacked |
| `hp < x`, `hp <= x`, `hp > x`, `hp >= x` | its health crosses the fraction `x` (0–1) |
| `player_near r`, `player_far r` | a player comes within, or the last one leaves, `r` pixels (1–4096) |
| `timer ms` | `ms` milliseconds (1–3600000) after it entered the state |
| `phase n` | it enters phase `n` (1–8) |
| `signal name` | a step, script or mode raises the signal `name` (an id) |

The parts are separated by single spaces. Anything else is an error
(`bad_event`).

### Text tokens

In a greeting, a node's text, an option's text and a bark's lines, these
tokens are replaced when the text is sent: `$player` (the player's name),
`$level` (the player's level), `$name` (the NPC's name) and `$greeting`
(the NPC's greeting). Any other `$` followed by lower-case letters or `_` is
a warning (`unknown_token`).

### Script extension points

A pack can go beyond the built-in parts with functions in its hooks file,
named as Lua identifiers of at most 64 bytes (`bad_fn`):

- a behaviour of kind `script`;
- an emit pattern `script:<function>`;
- a step `do = "script"`;
- a condition atom `script:<function>`;
- a dialogue option `do = "script"`.

Any of these in an NPC without `hooks` is an error (`needs_hooks`). What
the engine does with each one's answers is in
[Script hooks at run time](#script-hooks-at-run-time). How the functions
are called, and how often and for how long they may run, are part of the
script API ([lua-server-api](lua-server-api.md)).

## The NPC file

`server/npcs/<id>.npc.toml`. The keys are checked in the order of these
tables: the identity keys, then `[stats]`, `[scale]`, `[behaviour]`,
`[[part]]`, `[[emitter]]`, `[[skill]]`, `[[phase]]`, `[enrage]`,
`[encounter]`, `[music]`, `[dialogue]` and `[rewards]`. `[stats]` and
`[behaviour]` are required.

### Identity

| Key | Form | Default | Meaning |
|---|---|---|---|
| `format` | whole number | required | `1`. Any other value is `unsupported_format`, checked first. |
| `id` | id | required | Must equal the file's name (`id_mismatch`). |
| `name` | 1–20 printable ASCII characters (`0x20`–`0x7E`), without a space at either end | required | The player name it flies under (`bad_name`). |
| `title` | text, 0–32 | `""` | Shown under the name where the HUD shows one. |
| `level` | whole number, 1–99 | `1` | |
| `attitude` | `hostile`, `neutral` or `friendly` | `hostile` | |
| `flight` | `ship` or `drone` | `ship` | [Flight](#flight) |
| `faction` | `""` or an id | `""` | |
| `prominence` | whole number, 0–4, not a setting reference | `0` | How much HUD it gets: 0 none, 1 a tag, 2 an overhead bar, 3 a top bar, 4 a boss presentation. |
| `marker` | `none`, `offer`, `turn_in` or `shop` | `none` | |
| `elite` | true or false | `false` | |
| `classic_hp_bounty` | true or false | `false` | Shows its health in its bounty for classic clients. |
| `look` | table: `sheet` (a pack path ending `.png`), `sprite` (id), `radius` (1–1024), all required | none | Its own look on clients granted ship visuals. |
| `hooks` | a pack path under `scripts/` ending `.lua` (`bad_path`) | none | Its script file, which must be in the pack as `server/<hooks>` (`missing_file`). |

A pack path is as the [pack format](pack-format.md#paths) defines it.

### Stats

`[stats]`:

| Key | Form | Default |
|---|---|---|
| `hp` | whole number, 1–10000000 | required |
| `armor` | table: `bullet`, `bomb`, `shrapnel`, `burst`, `thor`, each a number 0–10 | each `1` |
| `radius` | whole number, 1–1024 | `14` |
| `speed` | whole number, 0–5000 (pixels a second) | `200` |
| `turn` | whole number, 0–3600 (degrees a second) | `360` |
| `ship` | whole number, 1–8 | required |
| `freq` | whole number, 0–9999 | `9999` |
| `clip` | true or false (collides with walls) | `true` |
| `invulnerable` | true or false | `false` |
| `position_hz` | whole number, 1–100 | `10` |

### Scale

`[scale]`, optional:

| Key | Form | Default |
|---|---|---|
| `hp_per_player` | number, 0–10 | `0` |
| `rate_per_player` | number, 0–1 | `0` |
| `max_players` | whole number, 1–255 | `40` |
| `min_players` | whole number, 1–255, at most `max_players` (`min_over_max`) | `1` |
| `on` | `encounter` or `engaged` | `encounter` |

### Behaviour

`[behaviour]` is a small state machine:

| Key | Form | Default |
|---|---|---|
| `initial` | the id of one of `states` | required |
| `aggro_radius` | whole number, 0–4096 | `0` |
| `social` | table: `group` (id, required), `radius` (0–4096, default 400) | none |
| `leash` | table: `region` (an area), `radius` (0–16384); at least one (`needs_one`) | none |
| `states` | 1–16 tables, each a [behaviour](#behaviours) with an `id` unique in the list | required |
| `on` | 0–64 transitions: `from` (a state id or `*`), `when` (an [event](#events)), `to` (a state id), all required | `[]` |

```toml
[behaviour]
initial = "wander"
aggro_radius = 300
states = [
  { id = "wander", kind = "wander", region = "drone_field", speed = 120 },
  { id = "fight",  kind = "chase",  keep = [160, 380] },
  { id = "home",   kind = "return", heal = true },
]
on = [
  { from = "wander", when = "aggro",        to = "fight" },
  { from = "*",      when = "leash",        to = "home" },
  { from = "home",   when = "home_reached", to = "wander" },
]
```

### Behaviours

Each state has `id` and `kind`, checked in that order, then, since 0.16.0,
the optional `flight` (`ship` or `drone`: the NPC's [flight](#flight) while
in this state; default the NPC's `flight`), `hit` (`turn`, `evade`,
`flinch` or `none`: its [hit reaction](#transitions); default by kind) and
`evade` (`away` or `jink`, default `away`), then the keys of its kind. A
`speed` left out is the NPC's `stats.speed`. Every `speed` is a whole number
from 0 to 5000.

| Kind | Keys |
|---|---|
| `idle` | `face` (`none`, `spin`, `target`; default `none`), `spin_dps` (0–3600, default 0) |
| `patrol` | `path` (a path, required), `speed`, `loop` (`loop`, `pingpong`, `once`; default `loop`), `wait_ms` (0–60000, default 0) |
| `wander` | `region` (an area, required), `speed`, `pause_ms` (0–60000, default 0) |
| `guard` | `at` (a point, required), `radius` (0–4096, default 100) |
| `chase` | `target` (a selector, default `top_threat`), `keep` (a pair, 0–4096, default `[0, 300]`), `speed`, `strafe` (`none`, `cw` or `ccw`, default `none`; since 0.16.0) |
| `flee` | `from` (a selector, default `top_threat`), `to` (a point, or `group`), `speed` |
| `follow` | `who` (required), `offset` (default `[0, 0]`), `speed` |
| `escort` | `who` (required), `path` (a path), `mode` (`defend` or `assault`, default `defend`), `defend_radius` (0–4096, default 300), `speed` |
| `hold` | `at` (a point), `face`, `spin_dps` |
| `orbit` | `center` (a point, required), `radius` (1–4096, required), `speed`, `dir` (`cw` or `ccw`, default `cw`) |
| `dash` | `to` (a point, or `target`; required), `speed`, `overshoot` (0–1024, default 0) |
| `warp` | `to` (a point, required) |
| `return` | `speed`, `heal` (true or false, default `false`) |
| `script` | `fn` (a function name, required) |

`who` is `leader`, the id of an NPC in the pack (`unknown_ref`), or a
[spawn parameter](#spawn-parameters).

### Parts and emitters

`[[part]]`, at most 16: hit circles fixed to the body.

| Key | Form | Default |
|---|---|---|
| `id` | id, unique among parts and emitters | required |
| `offset` | offset | `[0, 0]` |
| `radius` | whole number, 1–1024 | required |
| `mult` | number, 0–10 (damage multiplier) | `1` |
| `active` | true or false | `true` |
| `hp` | whole number, 1–10000000 | none: shares the body's |
| `emitter` | true or false: it fires as its own ship | `false` |
| `ship` | whole number, 1–8 | `stats.ship` |
| `on_destroy` | 0–16 steps | `[]` |

`[[emitter]]`: hidden emitters at fixed points, with `id` (unique among parts
and emitters), `ship` (1–8) and `at` (a point), all required. An NPC has at
most 7 emitters, counting parts with `emitter = true` (`too_many`, reported
as `emitters`).

### Skills

`[[skill]]`, at most 32: a timed sequence of steps, and when the NPC may use
it.

| Key | Form | Default |
|---|---|---|
| `id` | id, unique among skills | required |
| `range` | pair, 0–16384: the target distances it is used at | `[0, 16384]` |
| `cooldown_ms` | whole number, 0–600000 | `0` |
| `weight` | whole number, 1–100 | `1` |
| `when` | a [condition](#conditions) | none |
| `emitters` | 1–8 distinct ids of emitters, or of parts with `emitter = true` (`not_emitter`, `unknown_ref`) | the body |
| `repeat` | whole number, 1–20 | `1` |
| `repeat_gap_ms` | whole number, 0–60000 | `0` |
| `unfair_ok` | true or false: turns the fairness warning off | `false` |
| `steps` | 1–32 steps | required |

### Steps

A step is a table with `at_ms` (0–600000, default 0, the time from the start
of its list) and `do`, checked in that order, then the keys of its kind:

| `do` | Keys |
|---|---|
| `telegraph` | below |
| `emit` | `pattern` (required), then the [pattern's keys](#emit-patterns) |
| `move` | `kind` (required), then the [move's keys](#moves) |
| `open`, `close` | `part` (a part id, required) |
| `shield` | `ms` (1–60000, required) |
| `unshield` | none |
| `bricks` | `at` (a path, required), `ms` (1–60000, required) |
| `summon` | `npc` (an NPC id in the pack, required), `count` (1–16, default 1), `at` (a point), `params` (a table of parameter name, without `$`, to text of 1–64 bytes) |
| `say` | `text` (1–200, required), `to` (`local`, `arena` or `banner`; default `local`) |
| `signal` | `name` (an id, required) |
| `heal` | `amount` (1–10000000) or `fraction` (a fraction): exactly one (`needs_one`, `conflict`) |
| `restore` | `parts` (1–8 part ids, required) |
| `script` | `fn` (a function name, required) |

A telegraph shows where an attack will land:

| Key | Form | Default |
|---|---|---|
| `shape` | `line`, `cone`, `circle`, `ring` or `lane` | required |
| `target` | a selector; not with `at` (`conflict`) | the NPC itself |
| `at` | a point | |
| `angle_deg` | whole number, 0–359 clockwise from facing | toward the target |
| `size` | whole number, 1–4096 (length or radius) | required |
| `size2` | as below | as below |
| `ms` | whole number, 1–10000 (wind-up) | required |
| `hold_ms` | whole number, 0–10000 | `0` |
| `safe` | true or false: marks a safe area | `false` |
| `tell` | `none` or `face` (the NPC turns to the target) | `none` |
| `count` | whole number, 1–4 (copies on different targets) | `1` |
| `arms` | whole number, 1–8 (copies turned evenly about the NPC) | `1` |

`size2` is a line's or lane's width (1–1024, default 16), a cone's arc in
degrees (1–360, required), a ring's inner radius (1 to `size` − 1, default
`size` ÷ 2 rounded down; a ring's `size` is at least 2), and nothing for a
circle (0 if given). After the telegraph's other keys, `conflict` is
checked, then a ring's `size`, then `size2`.

### Emit patterns

An emit fires projectiles. Every pattern takes:

| Key | Form | Default |
|---|---|---|
| `weapon` | `bullet`, `bomb`, `mine`, `thor`, `burst` or `repel` | as below |
| `level` | whole number, 1–4 | `1` |
| `bounce` | whole number, 0–15 | `0` |
| `inherit_velocity` | true or false | `false` |
| `shots` | whole number, 1–1000: volleys | `1` |
| `every_ms` | whole number, 10–60000: between volleys | `100` |
| `target` | a selector; not with `angle_deg` (`conflict`) | |
| `angle_deg` | whole number, 0–359: since 0.16.0 clockwise from the facing, which turns to it | |
| `lead` | true or false: the same as `aim = "lead"` | `false` |
| `aim` | `direct` or `lead` (since 0.16.0) | `lead` if `lead` is true, else `direct` |
| `aim_arc_deg` | whole number, 0–180: how far off the aim the nose may be when it fires (since 0.16.0) | `10` |

and the keys of its pattern. **Projectiles** is how many one volley fires,
for the [budget](#warnings):

| Pattern | Keys | Projectiles | Weapons |
|---|---|---|---|
| `aimed` | | 1 | `bullet` (default), `bomb`, `thor` |
| `spread` | `count` (2–40, required), `arc_deg` (1–360, required) | `count` | as `aimed` |
| `ring` | `count` (1–40; default 1 with `burst`, else 8) | `count` | as `aimed`, and `burst` |
| `spiral` | `arms` (1–8, default 1), `start_deg` (0–359, default 0), `step_deg` (−180–180, required) | `arms` | as `aimed` |
| `sweep` | `from_deg`, `to_deg` (−720–720, required), `step_deg` (1–180, required) | 1 | as `aimed` |
| `rain` | `at` (an area, required), `columns` (2–64, required), `gaps` (0 to `columns` − 1, default 0) | `columns` − `gaps` | as `aimed` |
| `mines` | `count` (1–16, default 1), `layout` (`around`, `trail`, `at`; default `around`), `spacing` (16–1024, default 100) | `count` | `mine` (default) |
| `bomb` | `shrapnel` (0–31, default 0) | 1 | `bomb` (default) |
| `thor` | | 1 | `thor` (default) |
| `repel` | | 0 | `repel` (default) |
| `script:<function>` | | 0 | any (default `bullet`) |

A weapon the pattern does not take is an error (`bad_weapon`), checked
after the pattern's keys and before `conflict`. A sweep fires
|`to_deg` − `from_deg`| ÷ `step_deg` volleys, rounded down, plus one; its
`shots` is not read.

### Moves

A move (a `move` step, or a phase's `move` table without `at_ms` and `do`)
has `kind`, then the keys of its kind:

| Kind | Keys |
|---|---|
| `to` | `to` (a point, `target`, `telegraph` or `home`; required), `speed` |
| `dash` | `to` (as for `to`, required), `speed`, `overshoot` (0–1024, default 0) |
| `warp` | `to` (a point, `target` or `home`; required) |
| `orbit` | `center` (a point, required), `radius` (1–4096, required), `speed`, `dir` |
| `hold` | `at` (a point), `face`, `spin_dps` |
| `path` | `path` (a path, required), `speed` |

### Phases

`[[phase]]`, at most 8, in order. Any NPC may have phases.

| Key | Form | Default |
|---|---|---|
| `id` | id, unique among phases | required |
| `banner` | text, 0–64 | `""` |
| `until_hp` | fraction | |
| `until_parts` | 1–8 distinct part ids: until all are destroyed | |
| `until_ms` | whole number, 1–3600000 | |
| `state` | a state id to switch to | |
| `move` | a [move](#moves) | |
| `skills` | 0–16 distinct skill ids | `[]` |
| `order` | `weight`, `cycle` or `random` | `weight` |
| `gap_ms` | whole number, 0–60000 | `0` |
| `background` | 0–4 distinct skill ids, run alongside | `[]` |
| `damage_mult` | number, 0–10 | `1` |
| `on_enter`, `on_exit` | 0–16 steps each | `[]` |

After the phases' own keys: every phase but the last needs `until_hp`,
`until_parts` or `until_ms` (`phase_no_end`, in order), and each `until_hp`
is below the last one before it (`not_below`, in order). A setting
reference counts as its default.

### Enrage

`[enrage]`, optional: `soft_at` (1–86400 seconds), `soft_rate` (number,
1–10, default 1.5), `hard_at` (1–86400), `hard_skill` (a skill id). With
both times, `soft_at` must be below `hard_at` (`not_below`).

### Encounter

`[encounter]`, optional:

| Key | Form | Default |
|---|---|---|
| `trigger` | an area, or `command` | required |
| `lock` | 0–8 areas | `[]` |
| `exit_spawn` | a point | |
| `reset_after` | whole number, 1–600 (seconds) | `10` |
| `respawn` | whole number, 0–86400 (seconds) | `600` |
| `home` | a point | |
| `late_join` | `locked`, `open` or `setting` (the arena's `LateJoin`) | `setting` |
| `announce` | table: `engage`, `reset`, `defeat`, each text 0–200, default `""` | |

### Music

`[music]`, optional: `engage`, `enrage` and `victory` (ids), and `phase`
(0–8 ids): names of tracks in the client half of the pack. Since 0.37.2, a
track's id is the name of a sound directly in the client half's `sounds/`,
without its extension, as [pack cues](pack-cues.md#cue-s2c-0x21) names it.

**When each track plays** (since 0.40.0). The host plays `[music]` from the
[encounter](#encounters-at-run-time) events the engine already reports, as
it shows `announce`; the engine has no music event of its own. Each track is
sent as a [`CUE`](pack-cues.md) of kind `music` on the pack's `pack_idx`:

| Key | Sent on | Op |
|---|---|---|
| `engage` | the encounter engaging (`encounter`, `state` `engaged`) | `loop` |
| `phase`, entry *n* (counted from 1) | the NPC entering phase *n* (`phase`, `phase` *n*) | `loop` |
| `enrage` | the soft enrage (`enrage`, `stage` `soft`); the hard enrage sends nothing new | `loop` |
| `victory` | the encounter's defeat (`encounter`, `state` `defeated`) | `play` |
| (none) | the encounter resetting (`encounter`, `state` `resetting`) | `stop` |

- A key with no track sends nothing, so the track already playing goes on:
  with no `enrage` track, the engage or phase track keeps looping through
  the enrage. A defeat with no `victory` track sends `stop`.
- The fight tracks (`engage`, `phase`, `enrage`) loop until a later cue
  replaces them, under pack cues' replacement rule; `victory` replaces the
  loop and plays once. The quest `music` action is not affected: it always
  sends `play`.
- A `stop` is sent only to the encounter's **listeners**: the players it
  has sent a fight loop that it has not since stopped, and that no later
  music cue of the pack has replaced: its own, another encounter's, or a
  quest `music` action's. An
  NPC with no `[music]`, or with no fight track, has no listeners, so it
  never sends `stop`; its `victory`, if it has one, still plays. A `stop`'s
  `name` is empty, as pack cues allows for a music `stop`.
- An `encounter` event that only reports a `set_encounter_open` setting is
  not an engage, a reset or a defeat, and sends nothing.
- Only an NPC with an `[encounter]` has these events, so the `[music]` of
  an NPC without one is never played.

**To whom.** The encounter's **audience**, among the players who hold the
pack and were granted `pack_cues`; others hear nothing, and a host with no
cue message plays nothing. The audience is the players in the `players`
of the encounter's `encounter` `engaged` event, and each player whose
accepted hit or damage lands on the NPC while the encounter is engaged: a
`hit` event naming their `pid` whose `kind` is not `blocked`. This is the
host's own list for music. The engine's engaged players are unchanged, and
the audience may hold players they do not.

- A player who joins the audience while a fight loop plays is sent that
  loop, as a `loop`.
- Dying and respawning keep a player in the audience, and the music plays
  on.
- A player who leaves the arena, or changes to the spectator ship, hears
  nothing until they are back: a listener among them is sent `stop` as
  they go. One who is back in the arena in a ship (entering it, or
  leaving the spectator ship) while the encounter is still engaged is sent
  the current fight loop again.
- The audience ends with the encounter: `victory` goes to those of it in
  the arena and not spectating at the defeat, and a reset's `stop` to its
  listeners.

**Timing.** A host sends each player at most one music cue for an
encounter in a tick: the last these rules give, in the engine's event order
for that tick. So at the engage of an NPC with phases, which enters phase 1
in the same tick, phase 1's track is the one sent when the `phase` list
gives it, and `engage`'s otherwise. A host also paces each player's music
cues for a pack to at most two a second, pack cues' limit of music changes.
A cue due sooner waits, and when the pace allows, only the latest waiting
cue is sent. A reset or a defeat (with or without a `victory` track), or a
player leaving the arena or spectating, drops any loop of that encounter
still waiting to be sent to them. All the encounters of one pack share its
one music track: a later encounter's cue replaces an earlier's for a
player in both audiences.

No vector checks these rules, because `run_npc` does not model cues; the
events they map are checked there. Implementations test them: each key's
event, a player joining the audience by a hit and a return to the arena
(entering it, or leaving the spectator ship) getting the current loop, a
death keeping the music, leaving the arena or spectating stopping it,
`stop` only to listeners, one cue a tick, and the pacing.

### Dialogue

`[dialogue]`, optional:

| Key | Form | Default |
|---|---|---|
| `talk_range` | whole number, 0–4096 | `180` |
| `greeting` | text, 0–400 | `""` |
| `start` | a node id; required when there are nodes | |
| `barks` | 0–16 tables: `when` (an event, required), `lines` (1–8 texts of 1–200, required), `every_s` (20–3600, default 20) | `[]` |
| `node` | 0–64 nodes | `[]` |

A node (`[[dialogue.node]]`) has `id` (unique among nodes, required),
`text` (1–400, required) and `options` (0–6). An option has:

| Key | Form | Default |
|---|---|---|
| `text` | text, 1–64 | required |
| `go` | a node id | |
| `do` | an action, below | |
| `arg` | text, 1–64 | |
| `amount` | whole number, as below | |
| `count` | whole number, 1–100 | `1` |
| `if` | a [condition](#conditions) | |
| `else_text` | text, 0–32: shown when `if` fails | `""` |

An option needs `go` or `do`, or both (`needs_one`). The actions are `end`,
`shop`, `set_flag`, `clear_flag` and `signal` (`arg` an id), `give_item` and
`take_item` (`arg` an [item](#pack-rewards), `count`), `give_xp` and
`give_credits` (`amount` 1–1000000), `start_quest` (`arg` a quest id, an
id), `standing` (`arg` a faction of this pack, an id, `amount` −1000 to
1000) and
`script` (`arg` a function name). A missing `arg` or `amount` is
`missing_field`. What these give lasts as
[lasting results](#lasting-results) says.

A hostile NPC talks only through barks: nodes in one are a warning
(`hostile_talk`).

### Rewards

`[rewards]`, optional: `xp` (0–100000), and either `loot` (the id of a
[loot table](#loot-tables) in the pack) or `drops` (1–16 drops, as a loot
table's), not both (`conflict`).

## Loot tables

`server/loot/<id>.toml`:

```toml
drops = [
  { points = 500, split = "share" },
  { credits = 150, min_share = 0.05 },
  { item = "rift-shard", chance = 0.35, min_share = 0.05 },
]
variants.generous = { chance_scale = 2.0 }
```

| Key | Form | Default |
|---|---|---|
| `drops` | 1–16 drops | required |
| `variants` | table: `generous`, a table of `chance_scale`, `points_scale` and `credits_scale`, each a number 0–10, default 1 | |

A drop gives exactly one of `points` (1–1000000), `credits` (1–1000000) or
`item` (an [item](#pack-rewards)); none is `needs_one`, and two are
`conflict`, naming the first two in that order. It may also have `count`
(1–100, default 1, for an item), `split` (`each` or `share`, default `each`,
for points), `chance` (a fraction, default 1) and `min_share` (a fraction,
default 0). Loot tables take no setting references.

## Places

`server/places.toml` names places in map pixels, layered over the map's own
regions, so a pack runs on any map that has room for it:

```toml
[circle]
dock_office = { x = 8192, y = 8600, r = 160 }

[rect]
south_docks = { x = 7600, y = 8800, w = 900, h = 400 }

[polygon]
reef = [[6000, 7000], [6300, 7050], [6200, 7300]]

[point]
wp1 = [7400, 8400]

[path]
route = [[7900, 8900], [7400, 8400], [6900, 7800]]

[gates]
harbour_run = ["dock_office", "south_docks"]
```

| Table | Entry |
|---|---|
| `circle` | `x`, `y` (0–16383), `r` (1–8192), all required |
| `rect` | `x`, `y` (0–16383, the top-left corner), `w`, `h` (1–16384), all required |
| `polygon` | 3–32 points |
| `point` | a point |
| `path` | 2–64 points |
| `gates` | 2–32 names of areas, in order |

Each name is an id, and is used once across all six tables
(`duplicate_id`). The tables are checked in that order, and the names in
each in byte order. A pack has at most 256 places (`too_many`, reported as
`places`). A gate list's names are place references to areas.

## Pack rewards

`server/rewards.toml` lists what the pack can give. A zone registers them
under the pack's id when it installs the pack, so two packs' ids do not
clash.

| Key | Entries |
|---|---|
| `titles` | 0–64: `id` (required), `text` (1–32, required) |
| `looks` | 0–64: `id`, `name` (1–32), `sheet` (a pack path ending `.png`), `ships` (1–8 distinct ship types 1–8), all required |
| `items` | 0–128: `id`, `name` (1–32), both required; `text` (0–200, default `""`), `stack` (1–1000, default 1), `cosmetic` (default `true`) |
| `uses_banners` | 0–16 distinct pack ids of banner packs (`bad_pack_id`) |

Ids are unique within each list.

What a zone grants a player from a pack has one of three **grant kinds**:
`title` (an entry of `titles`), `skin` (an entry of `looks`) and `banner`
(an animated banner from a banner pack). A banner's id is
`<pack_id>/<key>`: the id of a banner pack the pack lists in `uses_banners`,
and the banner's key in that pack. A pack may also write the bare `<key>`
when only one of those banner packs has it. The server maps each banner id
to a stable u32 for the wire. Banner packs, and their keys, are defined on
their own page. Quests grant them with the actions `title` (which may also
carry a banner), `look` and `grant_banner`
([lasting results](#lasting-results)); banner ids resolve as
[banner references](#banner-references) say.

An item that is not cosmetic is a warning
(`stat_item`): a zone gives one only where its operator allows items with
effects.

An **item reference** (a drop's `item`, an option's `arg` for `give_item`
and `take_item`, an `items:<id>` atom) is an id. When the pack has a valid
`rewards.toml`, an id it does not list is a warning (`unknown_item`); the
zone may still have the item from elsewhere.

## Spawners

`server/spawners.toml` keeps NPCs in the arena:

```toml
[[spawner]]
npc = "scrap-drone"
region = "drone_field"
group_size = 3
max_alive = 9
respawn_s = { setting = "DroneRespawn", default = 45 }
```

`[[spawner]]`, at most 32:

| Key | Form | Default |
|---|---|---|
| `npc` | the id of an NPC in the pack | required |
| `region` | an area | required |
| `group_size` | whole number, 1–16 | `1` |
| `max_alive` | whole number, 1–64 | `group_size` |
| `respawn_s` | whole number, 0–86400 | `30` |
| `params` | a table of parameter name, without `$`, to text of 1–64 bytes | `{}` |

A spawner must fill every parameter of a valid NPC file
(`missing_param`, for each missing one in byte order).

## Quest files

Since 0.3.0. `server/quests/<id>.quest.toml` holds one **quest** or one
**world event**. Quests here are built from what the game is already good
at: flying, racing, carrying the ball or a flag, holding ground as a team,
and a shared arena where everyone sees everything. The format gives authors
**parts to combine**, not a list of quest types.

A quest is a list of **stages**. In each stage, **rules** say *when this
happens, if this holds, do these actions*, and **goals** (rules that count
as progress) decide when the stage ends and which stage comes next.

| Key | Form | Default |
|---|---|---|
| `format` | `1`; checked first (`unsupported_format`) | required |
| `id` | the file name without `.quest.toml` (`id_mismatch`) | required |
| `name` | text, 1–64 | required |
| `kind` | `quest` or `event`; checked before the other keys | `quest` |
| `who` | `solo`, `party` or `arena`; for an event also `nearby` | `solo`, or `nearby` for an event |
| `party_max` | whole number, 1–16 | `4` |
| `join_range` | whole number, 0–4096 pixels | `600` |
| `start` | a [start](#starting) | required |
| `requires` | a [condition](#conditions-in-quests) | |
| `repeat` | `never`, `daily` or `always` | `never` |
| `cooldown_s` | whole number, 0–604800 | `0` |
| `time_limit` | whole number, 0–86400 seconds; 0 is none | `0` |
| `hooks` | a pack path under `scripts/` ending `.lua`, as an NPC's | |
| `auto_join` | true or false | `false` |
| `quiet` | true or false: no banner, the tracker shows it only once a goal is met | `false` |
| `stage` | 1–16 [stages](#stages) | required |
| `rewards` | [rewards](#rewards-of-a-quest) | |

### Who takes part

- `solo`: the player who starts it.
- `party`: the starter, then the present, living players on the starter's
  frequency within `join_range` pixels of them, in pid order, up to
  `party_max` in all. A player's frequency is the one they entered with,
  or since 0.17.0 the one their last `freq_change` gave (a team change,
  or spectating), as the host reports it. The party is chosen when the
  attempt starts: a later `freq_change`, the starter's too, neither
  removes a participant nor adds one. Since 0.17.0 a spectator, a player
  on the arena's spectator frequency (`run_quest`'s `spec_freq`), is never
  a party mate: a starter who is spectating takes part alone, and
  spectators in range are not picked. Picking reads only the frequency. A
  host reports a player going into spectator mode with both a
  `freq_change` to the spectator frequency and (since 0.27.0) a
  `ship_change` to 9, the spectator ship, so a spectator is one on either
  reading; a `ship_change` to 9 alone does not make a player a spectator
  for picking.
- `arena`: every player present.
- `nearby` (events only): everyone who is inside the event's area, or
  within `join_range` of its centre, when it starts or at any time while it
  runs. An event's area is its picked region, or the region of its start
  trigger; without one, `nearby` is everyone present.

What a quest spawns is in the shared arena, as everything in the game is:
others see the escort and can help or get in the way. Rewards go to the
participants.

### Starting

`start` is one of:

- `{ talk, node }`: a player reaches the node `node` of the NPC `talk`'s
  dialogue. A dialogue option's `start_quest` action also starts the quest.
- `{ on, ... }` with a [trigger](#triggers) and its filters, for a quest:
  any trigger except `gate`, `hold`, `near`, `elapsed` and `timer`, which
  need a running attempt to count from. With `auto_join` and a trigger that
  has no player (an NPC's phase, say), one attempt starts for each present,
  living player.
- For an event: `{ on = "schedule", every_s, jitter_s?, pick_region?, ref? }`
  (`every_s` 60–604800, `jitter_s` 0–604800, default 0; `pick_region` 1–16
  areas, and `ref` binds the one picked as `@<ref>`), or `{ on = "world",
  flag, set? }`.

`requires` is checked for the starting player, or with no player for an
event; `repeat` and `cooldown_s` apply to quests, per player. At most 2
attempts of one quest and 1 of an event run in an arena at once; a further
start is refused.

### Stages

| Key | Form | Default |
|---|---|---|
| `id` | an id, unique among the stages | required |
| `text` | text, 0–200, with [tokens](#text-tokens) | `""` |
| `on_enter` | 0–16 [actions](#actions) | `[]` |
| `rules` | 0–12 rules | `[]` |
| `goals` | 0–8 goals, ids unique in the stage | `[]` |
| `need` | `all` or `any` | `all` |
| `next` | a stage id | |
| `branch` | goal id → stage id, for the stage's goals | |

`next` and `branch` cannot both be set (`conflict`). A stage whose
`on_enter` ends with a `stage` action, through the `on_enter` of the stages
it moves to, must not come back to itself: that would change stage for
ever with no event between (`stage_loop`, reported at the first such stage
in the file). A **rule** is a
[trigger](#triggers) with its filters, an optional `if`, and `do`, 1–16
actions. A **goal** is a trigger with its filters and an optional `if`,
plus `id` (required), `text` (0–64), and:

- `count` (1–1000, default 1): it must fire that many times;
- `sustain` (integer, 1–86400 whole seconds): the condition must hold
  continuously that long. Only `near`, `hold` and `ball_carry` goals take
  it. A sustained `ball_carry` requires `to` (`missing_field` if absent).
  Other triggers, including one-shot events like `kill`, and all
  rules reject it as `unknown_key`;
- `within` (1–86400 seconds): it counts only that long after the stage starts;
- `together` (default false): every participant must fire it;
- `hidden` (default false): the tracker shows "???" until it is met;
- `optional` (default false): a bonus goal; it never ends the stage.

A stage ends when its goals that are not optional are met: all of them, or
any one with `need = "any"`. A stage with none ends only through actions.
`branch` maps the goal that ended it to the next stage; otherwise `next`
names it; with neither, the quest is complete.

### Triggers

`on` is one of these, with its filters:

| `on` | Filters | Fires |
|---|---|---|
| `enter`, `leave` | `region` (an area, required) | a participant enters or leaves it |
| `gate` | `gates` (1–32 areas, required) | a participant enters them in order |
| `near` | `at` (a point or area) or `npc`, one of them; `radius` (1–4096, default 200) | a participant comes within `radius` |
| `hold` | `region` (required), `seconds` (1–3600, required), `total` (default false) | participants have held it that long |
| `ball_carry` | `ball` (a ball ref), `to` (an area) | a participant picks it up, or carries it into `to` |
| `ball_goal` | `ball`; since 0.18.0 `at` (an area) | it goes into a goal, in `at` |
| `ball_drop` (since 0.18.0) | `ball` (a ball ref), `at` (an area) | a participant drops or throws it on purpose, in `at` |
| `flag_pickup`, `flag_drop` | `flag` (a flag ref), `at` (an area) | a participant picks up or drops it, in `at` |
| `prize` | `kind` (a prize name) | a participant picks up a prize |
| `attach` | | a participant attaches to a ship |
| `npc_arrive` | `npc` (required), `at` (a point or area, required) | the NPC arrives |
| `npc_hp` | `npc` (required), `below` or `above` (0–1), one of them | its health crosses the fraction |
| `npc_death` | `npc` (required) | it dies, or is killed |
| `npc_phase`, `npc_state` | `npc`, and `phase` or `state` (ids), required | it enters the phase or state |
| `talk` | `npc`, `node` (required) | a participant reaches the dialogue node |
| `choice` | `npc`, `node`, `option` (0–5), required | a participant picks the option |
| `hit_taken`, `death` | | a participant is hit, or dies |
| `kill` | `npc` | a participant kills an NPC, or that one |
| `ship_change` | `ship` (1–8) | a participant changes ship (since 0.27.0 also into spectator mode, ship 9, which no `ship` here names) |
| `timer` | `name` (required) | a timer the quest started fires |
| `elapsed` | `seconds` (1–86400, required) | that long into the stage |
| `world` | `flag` (required), `set` (default true) | a world flag is set or cleared |
| `signal` | `name` (required) | a signal is raised |

An `npc` is an NPC id of the pack, or `@<ref>` for one the quest spawned
with `ref`; a ball or flag ref is `@<ref>` from `spawn_ball` or
`spawn_flag`. A `ball_carry`, `ball_drop` or `ball_goal` with no `ball`
also fires for the arena's own balls, which the host reports with
`arena_ball`, as [Running quests](#running-quests) says; since 0.25.0 a
`flag_pickup` or `flag_drop` with no `flag` fires for the arena's own
flags, which the host reports with `arena_flag`. An area may be
`@<ref>` for a picked region. The prize names are `recharge`, `energy`,
`rotation`, `stealth`, `cloak`, `xradar`, `warp`, `guns`, `bombs`,
`bounce`, `thrust`, `speed`, `full_charge`, `shutdown`, `multifire`,
`proximity`, `super`, `shields`, `shrapnel`, `antiwarp`, `repel`, `burst`,
`decoy`, `thor`, `multiprize`, `brick`, `rocket` and `portal`. Every
trigger is built on what a server already knows, so classic players can do
every quest.

**An NPC named by its id** (since 0.12.0). A `near` naming an NPC id
centres on the position the host last reported for that id with an
`npc_move` entry, such as a pack NPC standing in the zone; before an
`npc_move` reports it there is no centre, and the trigger does not fire. It
never centres on a quest's own spawn, which a `near` names only by
`@<ref>`; event triggers such as `kill` and `npc_hp` naming an id still
match a spawn of that id. An `npc_hp` entry naming an id sets that id's
health, which starts at 1, is kept between reports and is apart from any
spawn's health, and reaches `npc_hp` triggers like one naming a spawn; it
reports no position. A `kill` or `npc_death` naming an id changes neither
the position nor the health, but the id is then dead (since 0.13.0): a
later `kill` or `npc_death` naming it does nothing, as for a spawn already
dead, until an `npc_move` or an `npc_hp` above 0 naming it brings it back.
An `npc_hp` of 0 sets its health and leaves it dead, so a host may send a
`kill`, an `npc_hp` of 0 and an `npc_death` for one death. Deaths and
revivals apply in the script's input order, within a tick too: an `npc_hp`
above 0 or an `npc_move` followed by a `kill` or `npc_death` in the same
tick is a second death, and a death followed by an `npc_hp` above 0 leaves
the id alive. A run keeps a reported position and health only for the
pack's NPC ids, the only ids a trigger may name; an `npc_move` naming any
other id does nothing, an `npc_hp` naming one reads its old health as 1
each time, and a death naming one is never a second death.

**Several NPCs of one id** (since 0.20.0). A pack, or an arena's spawn
lines, can have several NPCs of one id at once. Without more, a run cannot
tell them apart: it takes every NPC of the id for one NPC, so an `npc_hp`
trigger reads the health last reported for any of them, a `near` centres on
the position last reported for any of them, and after any of them dies the
id is dead until an `npc_move` or an `npc_hp` above 0 brings it back. A
host that reports several NPCs of one id this way SHOULD send an
`npc_move` with an NPC's position just before it reports that NPC's death:
the move brings the id back, so each death counts once. A death whose
position it does not know it reports as it is, and that death counts only
if the id is not dead already.

A host may tell them apart instead with **`instance`**, a whole number from
0 to 2147483647 that it gives each NPC of the id, different from that of
every other living NPC of the id, on the `npc_move`, `npc_hp`, `kill`,
`npc_death` and, since 0.24.0, `npc_gone` entries naming the id. A host
that gives `instance` on one such entry naming an id gives it on every such
entry naming that id; other entries naming the id, such as
`talk`, `choice`, `npc_arrive`, `npc_phase` and `npc_state`, take no
`instance` and work as before. The run then keeps each instance's health
(from 1), position and death apart, as for an id above, and reads the id
from all of them:

- its health, for `npc_hp` triggers, is the lowest health among its
  instances that are alive, or 1 when none is; an `npc_hp` entry's old and
  new health are the id's before and after the entry. Only an `npc_hp`
  entry crosses a threshold: when the instance with the lowest health
  dies, the id's health rises to the next lowest, or 1, and no trigger
  crosses then. A dead instance's health is not read, so an `npc_hp` of 0
  after its `kill` or `npc_death` crosses nothing; a host that wants the
  fall to 0 seen sends the `npc_hp` before the death;
- a `near` on it is within `radius` of any of its living instances whose
  position the host has reported;
- a `kill` or `npc_death` with an instance is a death of that instance,
  and a second one does nothing until an `npc_move`, or an `npc_hp` above
  0, with that instance brings it back. So each NPC's death counts once,
  and the deaths of different instances each count. An entry that brings
  an instance back starts it afresh, as a new NPC with that number: its
  health is 1, or the `npc_hp`'s, and it has no position until an
  `npc_move` gives one; a bringing `npc_move` gives its own position.

Should a host mix them all the same, the first entry naming an id with
`instance` ends the run's reading of it as one NPC: from then on an
`npc_move`, `npc_hp`, `kill`, `npc_death` or `npc_gone` entry naming that
id without `instance` does nothing, and the health, position and death
reported before without it are no longer read.

**An NPC gone without dying** (since 0.24.0). A host reports an NPC of an
id that leaves the arena without dying, such as one despawned, or one it
removes right after spawning it for want of room or a free slot, with an
`npc_gone` entry. It counts no death and fires no trigger:

- with `instance`, that instance leaves the living as after a death, but
  no death is counted: its health is no longer read (the id's falls back to
  the lowest of the others that are alive, or 1, crossing nothing), it is
  no centre for a `near`, and a `kill` or `npc_death` with it does nothing
  until an `npc_move`, or an `npc_hp` above 0, with that instance brings it
  back, afresh, as after a death;
- without `instance`, for an id read as one NPC, its health goes back to
  1, its position is forgotten, so a `near` has no centre, and it is dead
  for the next `kill` or `npc_death`, which does nothing, until an
  `npc_move` or an `npc_hp` above 0 naming it brings it back;
- naming an id the pack does not have, or an id read by instances without
  `instance`, it does nothing;
- naming a quest spawn's index, or an index no spawn has reported, it does
  nothing: the quest's own `despawn` takes its spawns away.

None of these is `bad_input`, so a host's mistake does not fail the run.

Without `instance`, an `npc_gone` is for the whole id, not for one NPC of
it (said outright in 0.24.1). On an id read as one NPC that several NPCs
share, it resets the id for the ones still there too: their last health
and position are no longer read, and a death reported next does nothing
unless an `npc_move` or an `npc_hp` above 0 has brought the id back first
(said outright in 0.26.0). A host
that can have several NPCs of one id SHOULD therefore give them
`instance`, as [Several NPCs of one id](#triggers) allows, above all when
it removes an NPC right at its spawn, while others of the id live on.

**When an NPC arrives** (since 0.12.0). An NPC arrives at an area when it
enters it. At a point, an NPC moved as in [Moving](#time-and-numbers)
arrives when it reaches the point, exactly; a host that moves NPCs another
way decides how close counts, and should count an NPC within 32 pixels of
the point as arrived. In `run_quest` the host reports an arrival with an
`npc_arrive` entry naming the place, so no vector depends on that distance.

### Conditions in quests

`requires` and a rule's or goal's `if` use the [condition](#conditions)
grammar with these atoms:

| Numbers (`name op number`) | True or false |
|---|---|
| `level`, `ship`, `items:<id>`, `standing:<faction>` or `standing:<pack_id>/<faction>` (the player); `hits_taken`, `deaths` (the player, this attempt); `elapsed` (seconds into the stage), `carried` (seconds of this attempt in which the player carried at least one ball or flag, however many: since 0.26.0 not once per ball or flag), `party` (participants); `hour` (0–23, UTC); `team_count:<area>` (living players in it, or `arena`); `npc_hp:@<ref>` (a fraction) | `alive`, `flag:<name>`, `title:<id>` (the player); `world:<name>`; `in:<area>` (the player is in it); `quest:<id> = <state>`; `chance:<n>` (true n times in 100, n 1–99); `script:<function>` |

"Hits" are the clients' damage reports, so a "no hit" goal is only as
trustworthy as the client: use it for titles and looks, not for anything
that gives power or money.

### Actions

An action is a table with `do`:

| `do` | Fields |
|---|---|
| `set_flag`, `clear_flag`, `unlock` | `flag` |
| `give_xp` | `amount` (1–1000000), `once_per_day` (default false) |
| `give_credits` | `amount` (1–1000000) |
| `give_item`, `take_item` | `item`, `count` (1–100, default 1) |
| `standing` | `faction`, `amount` (−1000 to 1000) |
| `signal` | `name` |
| `spawn` | `npc` (an NPC id of the pack), `at` (a point, an area or `[x, y]`), `ref` (binds `@<ref>`) |
| `spawn_group` | `npc`, `at`, `size` (1–16, or `party`, `party + n`, `party - n` or `party * n`, n 0–16; default 1) |
| `despawn`, `npc_state`, `npc_path`, `bark` | `npc`; and `state` (an id), `path` (a path place) or `text` (1–200) |
| `npc_attitude` | `npc` or `faction`, one of them; `attitude` (`hostile`, `neutral`, `friendly`); `to` (`player`, `team`, `everyone`; default `player`); `for` (seconds) |
| `bricks`, `clear_bricks` | `id` (a path place) |
| `lvz` | `show` or `hide` (an LVZ object number, 0–32767), one of them; `at`; `to` |
| `world_flag` | `flag`, `set` (default true), and `for` (seconds) or `until = "next_event"`, not both |
| `spawn_ball`, `spawn_flag` | `at`, `ref`; `lvz` (an LVZ object number, 0–32767) for a ball |
| `prize` | `kind` |
| `warp` | `to` (an area) |
| `stage` | `to` (a stage id) |
| `timer` | `name`; `s` (1–86400, required unless `stop`), `repeat` (default false), `stop` (default false) |
| `start` | `quest` (a quest id of the pack) |
| `complete` | |
| `fail` | `text` (0–200, default `""`), `silent` (default false) |
| `banner` | `text` (1–64), `style` (`info`, `quest`, `boss`; default `quest`), `to` |
| `message` | `text` (1–200), `to` |
| `sound` | `id` (a sound number, 1–255), `to` |
| `music` | `id` (a track of the pack's client half), `to` |
| `title` | `id` (a title of `rewards.toml`), `banner` (a [banner](#banner-references)) |
| `look` | `id` (a look of `rewards.toml`) |
| `grant_banner` | `banner` |
| `loot` | `table` (a loot table of the pack): rolled for each participant |
| `record` | `board`, `value` (`elapsed`, the default) |
| `script` | `fn`; the file needs `hooks` |

`to` is `participants` (the default) or `arena`. A missing field the table
requires is `missing_field`; a bad `size` is `bad_size`. A size's number
may have leading zeros, however many, and is read without them:
`party + 01` is `party + 1`. The whitespace around the operator, and before
and after the whole value, is ASCII space and tab only (since 0.15.0);
anything else is `bad_size`. Actions run in order; `stage`, `complete` and
`fail` end the list they are in.

**Numbers written as text** (since 0.14.0). An LVZ object number and a
sound number are text holding a whole number in decimal: the ASCII digits
`0`–`9` only, with no sign, space or leading zero, so `"0"` and `"12"` but
not `"012"`, `"+5"`, `" 5"` or `"-1"`. Anything else, or a number outside
the range, is `bad_number`; a value that is not text is `wrong_type`.

**What the world actions do** (since 0.14.0). The engine reports each
action to the host as an `action` event, which the host carries out. These
rules are the host's: the engine reports the action, with its `index` for a
`spawn_flag`, whether or not the host then does anything.

- `bricks` drops bricks along the path place `id`. The bricks belong to the
  attempt that dropped them: they are kept until that attempt's
  `clear_bricks` with the same `id`, or until that attempt ends. A `bricks`
  for an `id` whose bricks that attempt still keeps does nothing; another
  attempt's bricks on the same `id` are its own, and neither attempt's
  `clear_bricks` or end removes the other's. A `bricks` or `clear_bricks`
  `id` is checked as `npc_path`'s `path` is ([Place
  references](#place-references): `place_kind`, `unknown_place`).
- `lvz` shows or hides the LVZ object with that number, for the players
  `to` names.
- `sound` plays the sound with that number, sent as the sound byte of a
  chat message, to the players `to` names. Sounds are not named in this
  version.
- `music` names a track of the pack's client half, as [`[music]`](#music)
  does. Since 0.37.2, a host sends it as a [`CUE`](pack-cues.md) (`play`,
  `music`) on the pack's `pack_idx` to the players `to` names who hold the
  pack and were granted `pack_cues`; others hear nothing. Every id is a
  valid cue name. A host that has no cue message logs it and does nothing
  else. This action always sends `play`, so the track it names plays once
  and never loops; a later minor may add a loop flag if packs want one. An
  NPC's own `[music]` tracks are played as [Music](#music) says, not by
  this rule.
- `spawn_flag` in an arena with no flag game places nothing, and the host
  warns once. Its `ref` then names no flag: no `flag_pickup` or `flag_drop`
  comes for it, so a trigger naming it never fires.

### Lasting results

What a quest or an NPC gives a player belongs to the zone, not to the pack
or the arena: every pack, and the zone's own features, read and add to the
same records. Standing, flags and quest states are kept per pack, as below,
so two packs never share them.

- **Standing** is per player and faction, −1000 to 1000, kept zone-wide
  under `<pack_id>/<faction>`. A pack writes only its own factions: its
  `standing` actions and dialogue options name a bare faction, which means
  its own. Its conditions read `standing:<faction>` for its own, or
  `standing:<pack_id>/<faction>` for another pack's. Two packs that both
  have a `dock` faction keep two standings. An NPC pack installed from a
  [feature bundle](feature-bundle.md#npc-packs) has the bundle's `id` as
  its pack id, the same at every version, so an update keeps what players
  earned from it.
- **XP** is one zone-wide total per player. `give_xp` and the XP for an
  NPC kill add to it, scaled as their sections say; no pack keeps an XP
  total of its own.
- **Levels** are the zone's: it works a player's level out from their XP
  total by its own rule, which this page does not set. Packs read the
  level (`level` in conditions, the XP falloff for kills) and never change
  it. By default a level carries no perks: no ship stat, prize or power
  changes with it, and an NPC pack has no way to add one. A zone that wants
  level perks sets them up itself, outside NPC packs.
- **Credits and items** are kept in the zone's **ledger**, which records
  each entry once. `give_credits`, `give_item` and `take_item`, the credits
  and items of a won loot drop (a quest's `loot` or an NPC's), are personal:
  each is a ledger entry for one player, written before that player is
  told. `take_item` takes at most what the ledger says the player has.
- **World flags** are per arena, with an optional duration. Chains read
  them with `world:` and the `world` trigger.
- **Titles, looks and banners** are grants of the kinds `title`, `skin` and
  `banner` ([pack rewards](#pack-rewards)). `title` grants a title and,
  with `banner`, that banner too; `grant_banner` grants a banner alone. A
  player granted a banner while they wear nothing but a still banner wears
  it at once, as [banners](banners.md#grants-and-choosing) says.
- **Unlocks** are player flags that arenas, doors and dialogue check.
- **Flags and quest states** (since 0.28.0) are per player and pack, kept
  zone-wide under `<pack_id>/<name>` and `<pack_id>/<quest id>`, as
  standing is. A pack names only its own, by a bare name or id: `flag:`,
  `quest:`, `set_flag`, `clear_flag`, `unlock`, `start_quest` and a quest
  file's own id. So two packs that both have a `met_ilse` flag or a
  `lantern-run` quest keep two of each. Nothing in a pack's data files
  reads or changes another pack's flags or quest states. A server module
  reaches another pack's only by its full name, as the
  [module API](lua-server-api.md#npcs-rpg-and-quests) says.
- **Records** keep each player's best (lowest) time on a named board.

**Merged packs.** Since 0.36.0. A server may run several NPC packs in one
arena as one merged pack, telling the engine which pack each file came
from; the merged pack's own id is the arena's pack. A quest keys these by
the pack of its own file, and since 0.41.0 an NPC's dialogue keys its
flags, standing and titles by the pack of the NPC's file
(`server/npcs/<id>.npc.toml`):

- a flag (`flag:`, `set_flag`, `clear_flag`, `unlock`) and the faction an
  `npc_attitude` action names: bare for the arena's pack, as before, and
  `<pack_id>/<name>` for another pack's, so a host turns only that pack's
  NPCs of the faction;
- standing: a bare faction (in `standing:` and the `standing` action) is
  kept under `<pack_id>/<faction>` of the quest's pack;
- a title or look it grants, and a title its `title:` condition reads:
  bare for the arena's pack and `<pack_id>:<id>` for another's, in the
  `grant` event and in the player's titles and looks;
- a banner it grants (since 0.38.0): a full `<banner pack>/<key>` is a
  banner pack's, so it is passed as it is. A bare key is resolved as
  [banner references](#banner-references) say only in the arena's pack's
  quests. In another pack's it is `<pack_id>:<key>`, in the `grant` event
  and in the player's banners, whether it would resolve or not. A merged
  pack holds each file once, so its `uses_banners` are those of whichever
  pack holds its one `server/rewards.toml`, not necessarily that pack's.
  The host resolves it among that pack's own `uses_banners`, as that
  pack's install did, so a bare key gives the granting quest's pack's
  banner. If none of those banner
  packs has the key, or more than one does, it names no banner and the
  host grants nothing for that `grant` event (since 0.39.0). `run_quest`'s
  check likewise leaves such a key unresolved, checking only its form
  (`bad_banner`), so a key that only that pack's own `uses_banners` cover
  does not make the merged pack invalid (since 0.39.0).

In an NPC's dialogue (since 0.41.0) that is its `flag:` condition and its
`set_flag` and `clear_flag` options, a bare faction in its `standing:`
condition and its `standing` option, and its `title:` condition, so the NPC
of another pack sees the `<pack_id>:<id>` title its own pack's quest
grants. A dialogue option's `action` event still carries its bare `arg` and
names the NPC, so a host keys what it mirrors by that NPC's pack. A host's
attitude change by faction, as a quest's `npc_attitude` action asks for,
turns an NPC whose file gives faction `f` when it names `<pack_id>/f` with
the NPC's pack, or the bare `f` when the NPC is the arena's pack's.
`run_npc` has no input for such a change, so no vector checks it.

Quest ids are not keyed by pack in a merged pack: a quest file's own id,
`quest:`, `start_quest` and the quest states use the id as it is, whichever
pack's file names it. A merged pack holds each quest file once, so its ids
do not collide.

`run_quest` and, since 0.41.0, `run_npc` model it with `file_packs`.

**What lasts.** A player's XP, credits and items (the ledger), standing,
flags and unlocks, titles, looks, banners and the one worn, records, and
quest states with their last completion day and last end, last between
sessions and are the same in every arena of the zone. World flags,
running attempts, their timers and what they spawned belong to one arena
and end with it.

**A quest's NPCs** (since 0.11.0). An NPC a quest spawned outlives the
attempt that spawned it while it is alive: it keeps its index, id and
health, and an event naming it, such as a kill, counts toward any quest's
triggers. Once it is despawned or dead and its attempt has ended, it is
forgotten at the end of the tick in which both first hold, so the NPCs an
arena keeps are those alive and those of attempts still running. While its
attempt runs, a despawned or dead NPC is still known, so `@<ref>` names it
and `npc_hp:@<ref>` reads its last health. Indices count up from 0 and are
never reused, so a forgotten NPC's index is never given to another NPC; a
64-bit unsigned counter is enough. In `run_quest`, an NPC is despawned by a
`despawn` action naming it by `@<ref>` (a `despawn` naming an NPC id
despawns no quest NPC), and dead once an `npc_death` or `kill` entry names
its index. Since 0.12.0 a `kill` entry is also the NPC's death: it is one
event, which `kill` triggers match, crediting its `pid`, and `npc_death`
triggers match too, crediting no one, as an `npc_death` entry would; as a
start trigger's event it has no player, so it starts an `npc_death` quest
as an `npc_death` entry does. Being one event, it goes through the stage's
rules and goals once, as any event does: each rule and goal it matches sees
it, whichever of the two it is on, unless a rule before it has changed the
stage. A rule's stage change, on either, keeps the rules after it and every
goal from seeing the event, so a goal it would meet on the other is not
met. Otherwise, after every goal has seen it, the stage ends, if its goals
are met, by the first goal that is not optional and was met on it. A `kill`
naming an NPC id is likewise a death of that id; a second death of an id is
[as for an NPC named by its id](#triggers). An `npc_death` entry is a death
with no killer, and credits no one. A second `npc_death` or `kill` naming
an NPC already dead, before it is forgotten, does nothing: it emits no
event and counts toward no trigger. An `npc_hp` of 0 is not a death: the
NPC stays alive and kept, so a host sends `npc_death` when an NPC's health
reaches 0.

### Banner references

A banner is `<pack_id>/<key>` or a bare `<key>`, with the key's form from
[banners](banners.md) (`bad_banner`). It resolves among the banner packs
the NPC pack lists in `uses_banners`:

- `<pack_id>/<key>` names that pack, which must be in `uses_banners`
  (`banner_pack_not_used`). When the zone's banner packs are known, the
  pack must be one of them (`unknown_banner_pack`) and have the key
  (`unknown_banner_key`).
- A bare key must be in exactly one of the used packs that the zone has:
  none is `unknown_banner`, which lists the packs searched, and more than
  one `ambiguous_banner`, which lists the packs that have it.

`check_npc_pack` resolves them against its input's `banner_packs`, the
zone's banner packs and their keys. Without it, only the pack id of the
full form is checked; with no valid `rewards.toml`, nothing is. A zone
resolves the same way at install, among its own banner packs that the pack
uses. This narrows banners 0.1.0's rule for a bare key (only one of the
zone's banner packs has it) to the packs the NPC pack names, so installing
another banner pack never changes what an NPC pack grants.

In an arena running several packs merged, the engine resolves a bare key
only in the arena's pack's quests; another pack's quest names it
`<pack_id>:<key>` for the host to resolve, as above, among that pack's
`uses_banners` ([merged packs](#lasting-results), since 0.38.0). A key
none of them has, or more than one has, names no banner, and is not
granted (since 0.39.0).

### Rewards of a quest

`[rewards]`: `on_complete` (0–16 actions), run when the quest completes,
and `on_goal.<goal id>` (1–16 actions each), run when that goal is met. The
goal must be one of a stage's (`unknown_ref`).

### References in quests

Checked after the walk, in the order met: stages (`next`, `branch`, the
`stage` action), goals (`branch` keys, `on_goal`), `@` refs, which must be
bound somewhere in the file by `spawn`, `spawn_ball`, `spawn_flag` or a
schedule's `ref`, each bound once in the file (`duplicate_id`): the refs of
all kinds share one namespace; NPC ids, dialogue nodes of a valid NPC file, loot tables,
quest ids, titles and looks of a valid `rewards.toml`, items, places,
banners, and the hooks file (all `unknown_ref` unless named otherwise).

### Limits of quests

16 stages; 12 rules and 8 goals in a stage; 16 actions in a list. These
are format limits; a zone may run fewer quests at once.

## Standard settings

The engine gives every NPC pack a block of settings, so an arena's owner can
tune any pack with no pack code. Its schema has the form of the module API's
[settings](lua-server-api.md#settings-schema):

| Key | Type | Default | Effect |
|---|---|---|---|
| `Difficulty` | choice: `story`, `normal`, `hard`, `heroic` | `normal` | Health ×0.6, 1, 1.4 or 2, and skill rate ×0.8, 1, 1.15 or 1.3. |
| `HpScale` | number, 0.1–10 | 1 | Multiplies health. |
| `PlayerScaling` | bool | true | Turns `[scale]` on or off. |
| `RespawnScale` | number, 0–10 | 1 | Multiplies every respawn time; 0 never respawns. |
| `LootTable` | choice: `normal`, `generous`, `off` | `normal` | Picks the loot variant. |
| `LootScale` | number, 0–5 | 1 | Multiplies drop chances. |
| `XpScale` | number, 0–5 | 1 | Multiplies XP. |
| `LateJoin` | choice: `locked`, `open` | `locked` | Who may join an encounter under way. |
| `Prominence.<id>` | int, 0–4 | the NPC's `prominence` | One per NPC. |
| `Enabled.<id>` | bool | true | One per NPC: false leaves it out. |

A pack setting whose key equals a standard key without regard to case is an
error (`setting_clash`). `check_npc_pack` gives the block for a pack, the
per-NPC keys for its valid NPC files in byte order of their ids, all the
`Prominence` keys first.

## Limits

| What | Limit |
|---|---|
| States, transitions | 16, 64 |
| Parts, emitters | 16, 7 |
| Skills, steps in a skill | 32, 32 |
| Phases, steps in `on_enter`, `on_exit` or `on_destroy` | 8, 16 |
| Dialogue nodes, options in a node, barks | 64, 6, 16 |
| Drops in a table | 16 |
| Places | 256 |
| Spawners | 32 |

These are format limits. A zone sets its own limits on how many NPCs run
and how many projectiles they fire.

## The engine at run time

Since 0.2.0. This section is what a server's NPC engine does with a checked
pack. `run_npc` models it: the same pack, the same scripted arena and the
same seed give the same event log in every implementation. The model leaves
out what other pages own: walls and projectile flight (the simulation),
weapon speeds, and the wire messages. It reports what the
engine decides.

### Zone limits

A zone bounds how much NPC work its arenas can ask for. These are zone
settings that only the zone's operator can change; an arena's owner, a pack
and a mode cannot raise them:

| Setting | Default | Most an operator may set | Meaning |
|---|---|---|---|
| `[Npc] MaxPerArena` | 24 | 64 | NPCs alive in one arena |
| `[Npc] MaxPerZone` | 64 | 256 | NPCs alive in the zone |
| `[Npc] EmitsPerArena` | 160 | | projectiles a second from all NPCs in one arena |
| `[Npc] EmitsPerNpc` | 60 | | projectiles a second from one NPC; the checker's budget |

A spawn past either NPC limit does not happen, and logs `spawn_refused`. A
spawner logs its refusal once: it tries again at each respawn period, and
for each NPC of a group, without logging, until one of its spawns succeeds;
its next refusal after that is logged again. Any other spawn (the host's,
a summon) logs each refusal. Emits past a budget in the
current second are dropped, as in
[Emit budgets at run time](#emit-budgets-at-run-time). `run_npc` models one
arena in a zone with no other NPCs, so both NPC limits count its living
NPCs, and its input's `zone` may set the four values (`MaxPerArena` and
`MaxPerZone` are capped at 64 and 256).

### Time and numbers

The engine runs in **ticks** of 10 ms. A time in milliseconds becomes ticks
by dividing by 10, rounded down. Everything else is whole numbers:

- NPC positions are kept in **milli-pixels**; players' and reported
  positions are pixels (a milli-pixel position divided by 1000, rounded
  down).
- Fractions and multipliers (health fractions, armor, `mult`,
  `damage_mult`, scales, setting values) become **millionths**: the value ×
  1000000, rounded half away from zero. This is worked exactly from the
  number's decimal text, as written in the pack or the input, never through
  binary floating point: `0.0001245` is 125 millionths and `1.0000025` is
  1000003. (A reader that has already parsed a number as a 64-bit float
  gets the text back as the shortest decimal that reads as the same float,
  which is the written text for up to 15 significant digits.) A product
  `a × m` with `m` in millionths is `a × m ÷ 1000000`, rounded down, and a
  chain of them is worked left to right, rounding after each step.
- `isqrt(n)` is the integer square root, rounded down. A division of
  positions "toward zero" is the integer quotient with the fraction dropped;
  any other division here is of non-negative numbers and rounds down.
- Every value outside the random streams fits in a 64-bit signed integer,
  intermediate products included, for packs that check valid and inputs
  within their stated ranges. The random streams are unsigned 64-bit
  arithmetic modulo 2⁶⁴.
- **Directions** are the 40 classic rotations. Rotation `k` is 9k degrees
  clockwise from up (−y), with the unit vector `ROT[k]` in thousandths:

  ```
  (0,-1000) (156,-988) (309,-951) (454,-891) (588,-809)
  (707,-707) (809,-588) (891,-454) (951,-309) (988,-156)
  (1000,0) (988,156) (951,309) (891,454) (809,588)
  (707,707) (588,809) (454,891) (309,951) (156,988)
  (0,1000) (-156,988) (-309,951) (-454,891) (-588,809)
  (-707,707) (-809,588) (-891,454) (-951,309) (-988,156)
  (-1000,0) (-988,-156) (-951,-309) (-891,-454) (-809,-588)
  (-707,-707) (-588,-809) (-454,-891) (-309,-951) (-156,-988)
  ```

  The rotation **toward** a vector `(dx, dy)` is the `k` with the largest
  `dx × ROT[k].x + dy × ROT[k].y`, the lowest `k` on a tie; for `(0, 0)` it
  is the NPC's current facing. An angle in millidegrees `a` rounds to
  rotation `floor((a + 4500) ÷ 9000) mod 40`. Patterns work in
  millidegrees from a rotation (`k × 9000`) and round each direction at the
  end, so a spiral's unrounded angle carries forward.
- **Moving** as a drone (a ship flies as in [Flight](#flight)) toward a point
  at `speed` pixels a second covers `speed × 10` milli-pixels a tick. With `d = isqrt(dx² + dy²)` to the point: if `d` is at
  most that budget, the NPC arrives; otherwise it moves `dx × budget ÷ d`
  and `dy × budget ÷ d`, toward zero, and faces the rotation toward
  `(dx, dy)`. Moving **away** from a point is the same along the opposite
  vector (the facing's vector when they coincide), clamped to the map.

### Random numbers

Random choices come from named **streams** of SplitMix64, seeded by the
run's `seed`, an integer from 0 to 2⁶⁴ − 1 used as it is (no other value is
valid input). A stream's state starts at `seed XOR FNV-1a-64(name)` (the
64-bit FNV-1a of the name's UTF-8 bytes). Each draw adds
`0x9E3779B97F4A7C15` to the state, then mixes a copy `z`:
`z = (z ^ (z >> 30)) × 0xBF58476D1CE4E5B9`,
`z = (z ^ (z >> 27)) × 0x94D049BB133111EB`, `z ^ (z >> 31)`, all modulo
2⁶⁴. A number **below** `n` is a draw modulo `n`. The streams are
`wander:<i>`, `spawn:<s>`, `skill:<i>`, `target:<i>`, `gaps:<i>`, `bark:<i>`
and `loot:<i>`, where `<i>` is the NPC's index and `<s>` the spawner's;
since 0.31.0, `spawn:m<n>` for the module spawner number `<n>`; since
0.37.0, `loot:host` for the host's loot rolls.

An area's **bounding box** is inclusive, from `(x0, y0)` to `(x1, y1)`:
for a circle `x ± r` and `y ± r`, so it is `2r + 1` wide; for a rect `x` to
`x + w − 1` and `y` to `y + h − 1`; for a map region the box around its
tiles, `x0 = 16 × tx_min` and `x1 = 16 × (tx_max + 1) − 1`, where `tx_min`
and `tx_max` are its least and greatest tile columns, and `y0` and `y1`
likewise from its least and greatest tile rows;
for a polygon the least and greatest of its vertices' coordinates. Its
width `w` is `x1 − x0 + 1` and its height `h` is `y1 − y0 + 1`. An area's
**centre** is a circle's `(x, y)`, a rect's `(x + w ÷ 2, y + h ÷ 2)`, a map
region's `(x0 + w ÷ 2, y0 + h ÷ 2)`, and a polygon's vertex sums divided by
the vertex count, each rounded down. A map region's centre need not be one
of its tiles, as a polygon's need not be inside it.

A **random point** in an area draws `x` then `y` below the width and height
of its bounding box (added to `x0` and `y0`) until the point is inside, at
most 64 times, and then uses the area's centre. A point is inside a
circle when `dx² + dy² ≤ r²`, inside a rect when `x ≤ px < x + w` and
`y ≤ py < y + h`, inside a map region when its tile is one of the region's
(see [Place references](#place-references)), and inside a polygon by the
even-odd rule, comparing `(px − xi)(yj − yi)` with `(py − yi)(xj − xi)` for
each edge that crosses the point's row.

### The tick

Each tick, in order:

1. The script's entries for this tick, in input order: hits, deaths and
   respawns of players, players leaving and entering, ship changes (since
   0.35.0), signals, dialogue opens, picks and closes, and encounter starts
   by command.
2. Spawns due this tick, in input order, each followed by its host calls
   (since 0.32.0); then spawners, in order (since
   0.31.0 the pack's, then the module's in the order added); then
   encounter respawns that are due.
3. Each living NPC, in index order (the order NPCs were spawned):
   1. its shield expires if its time is up;
   2. threat upkeep, once every 100 ticks of its life;
   3. aggro;
   4. an idle encounter engages;
   5. its target;
   6. an engaged encounter's wipe check, which may reset it and end its tick;
   7. health crossings, `player_near` and `player_far`, the leash, the phase,
      enrage, and timers, which raise events;
   8. at most one transition;
   9. at most one bark;
   10. skills;
   11. movement.

Events an NPC raises while moving (`home_reached`), and those a hit raises
(`hit`, `attacked`, `ally_attacked`), are seen in step 3.8 of its next update.
Signals raised during a tick are delivered on the next tick.

### Spawning

An NPC spawns at its given position, or at its encounter's `home`. Its home
is where it spawned, or that `home`. It starts in its `initial` state, at
full health, facing rotation 20, with no threat. An NPC whose `Enabled.<id>`
is false does not spawn. Spawn parameters come from the spawn (a place
name, or `x,y` in pixels), whoever makes it: a `run_npc` spawn, a spawner,
a `summon` step, the script API or the host. For every parameter value,
whoever gives it: since 0.32.0, a value with a comma is a point only when it
is exactly two whole numbers, each digits with an optional leading `-`,
joined by one comma with no spaces, and since 0.33.0 only when the point
is on the map, each number from 0 to 16383; any other, such as `a,b`,
`1,2,3`, `1, 2` or `-1,0`, names no point, so a point field it fills is as
if not given.

Its full health is `stats.hp` (or the arena's value of its setting) ×
`Difficulty`'s health factor × `HpScale`, and with scaling on and `n`
players, × (1 + `hp_per_player` × (n − 1)), at least 1.

### Flight

Since 0.16.0. An NPC flies as a ship unless its `flight`, or its current
state's, is `drone`. It keeps a heading, a clockwise angle in millidegrees
(180000 on spawn: facing down), and a velocity in milli-pixels a tick
((0, 0) on spawn). Its facing is the heading rounded to a rotation as in
[Time and numbers](#time-and-numbers). Spawning, respawning and a reset set
both again; a warp sets the velocity to (0, 0); changing state keeps both.

**Ship settings.** On spawning, a ship NPC reads its `stats.ship`'s row of
the arena's ship settings and sets, per tick:

- turn `R = min(9 × min(InitialRotation, MaximumRotation), 10 × stats.turn)`
  millidegrees (the rotations are thousandths of a 9-degree rotation a tick);
- thrust `A = min(InitialThrust, MaximumThrust)` milli-pixels a tick, each
  tick;
- top speed `S = min(InitialSpeed, MaximumSpeed, 10 × stats.speed)`
  milli-pixels a tick (the arena's speeds are pixels per 10 seconds).

A setting of 0 gives no turning or no thrust.

**What the behaviour asks for.** In step 3.11 the behaviour asks for one
move: to a point at a speed (stopping there, or passing through it: below),
along a direction at a speed, or none (stop). It may also ask for a facing.
The heading the NPC turns toward is the first of:

1. a `turn` [hit reaction](#transitions): the rotation toward the
   attacker's position at the hit;
2. a held volley's aim ([Emits and telegraphs](#emits-and-telegraphs));
3. a telegraph's `tell = "face"`, until the facing reaches it;
4. the behaviour's facing: toward the target (`chase`, `guard`, `hold` with
   `face = "target"`), or, for `face = "spin"`, the heading plus
   `10 × spin_dps`;
5. the rotation toward the move (a point, or the direction), when it is not
   zero.

A rotation goal is the rotation × 9000.

**A ship**, each tick, in order:

1. **Turns** toward the goal heading the shorter way (clockwise when both
   are 180000), by at most `R`, never past it, modulo 360000. Its facing is
   the new heading's rotation.
2. **Chooses a velocity.** To a point within 1 pixel (squared distance at
   most 1000²) it is there: the wanted velocity is (0, 0) and it does not
   turn toward the point. Otherwise, for a point, the vector to it, for a
   direction, the direction, limited to `min(S, 10 × speed)`; for a point
   it stops at, limited also to `isqrt(2 × A × d)` with `d` the integer
   square root of its squared distance, so that it brakes into it. When the
   goal heading is the move's own (item 5) and the facing is more than one
   rotation from it, the wanted velocity is (0, 0): a ship turns before it
   thrusts. No move asked for wants (0, 0).
3. **Thrusts**: adds `limit(wanted − velocity, A)` to the velocity, then
   limits the velocity to `S`. Braking uses the same thrust.
4. **Moves**: adds the velocity to the position. A coordinate outside 0 to
   16383999 is clamped and its velocity component set to 0.
5. **Arrives** at a point when, after moving, it is within 1 pixel of it, or
   `(px − x0)(px − x1) + (py − y0)(py − y1) ≤ 0` for the point `p` and its
   positions before (`0`) and after (`1`): it passed the point. It keeps its
   velocity.

`limit(v, b)` is `v` when its squared length is at most `b²`, and (0, 0)
when `b` is 0 or less; otherwise each component × `b`, divided toward zero
by the ceiling of `v`'s length (the integer square root of the squared
length, plus 1 unless it is exact).

A ship stops at (brakes into) every point except: a `patrol` point it does
not wait at, unless it is an end of a path that does not `loop`; an
`escort`'s path points but its last; and an `orbit`'s points.

**A drone** has no velocity (it is set to (0, 0) each tick) and moves as in
[Time and numbers](#time-and-numbers): to a point, arriving when it is
within the tick's distance; along a direction, by `dx × budget ÷ d` and
`dy × budget ÷ d` toward zero, clamped to the map. It takes the goal
heading at once, uncapped, except that on the tick it arrives at a point it
does not turn toward that point: as before 0.16.0, a drone faces its move
only while it is still moving.

### Behaviour kinds

A `speed` left out is `stats.speed`. Each tick, in its current state:

- `idle` does nothing.
- `patrol` flies to its path's current point; on arriving it waits
  `wait_ms`, then takes the next point: back to the first (`loop`), turning
  back at an end (`pingpong`), or stopping at the last (`once`).
- `wander` picks a random point in its region (stream `wander:<i>`), flies
  there, and waits `pause_ms`.
- `guard` flies back to `at` while farther than `radius`, and faces its
  target.
- `chase` takes its selector's player; farther than `keep`'s high value it
  closes in, nearer than the low value it backs away, and it faces them.
  Inside the inclusive band it stops unless strafing. For `strafe` take
  the rotation from the target toward the NPC, plus 10 for `cw` or minus
  10 for `ccw` modulo 40, and travel along that ROT vector.
- `flee` flies to `to` when it has one, or away from its selector's player.
- `follow` flies to its `who`'s position plus `offset`.
- `escort` flies its path to the end, then follows its `who`. `who` is an NPC
  id, a parameter naming one, or `leader`: the first living NPC spawned
  into its group, when that is another NPC.
- `hold` flies to `at` if given; `face = "target"` turns to its target and
  `"spin"` turns `spin_dps` degrees a second.
- `orbit` flies to the point at rotation `k` on its circle (`center` +
  `ROT[k] × radius`), starting with the rotation toward it from the centre,
  and on arriving steps `k` by one, clockwise for `cw`.
- `dash` flies, once per entry into the state, to `to` fixed when it starts,
  plus `overshoot` pixels further along the line; `warp` moves there at once.
- `return` flies home ignoring players. Entering it clears the NPC's
  threat, target and skills. On arriving it heals to full if `heal`, and
  raises `home_reached`.
- `script` moves as its function decides, as in
  [Script hooks at run time](#script-hooks-at-run-time).

A phase's `move` replaces the state's movement, except in `return`. A `move`
step replaces both until it is done.

### Transitions

Each update collects the events that happened. Then the NPC takes the first
entry of `on`, in order, whose `from` is its state or `*`, whose `when` is
among them, and whose `to` is another state. Entering a state resets its
timer and its movement plan.

Since 0.16.0, a hit that does damage (more than 0) raises `hit` as well as
`attacked`; the last such hit's attacker position, at that tick, is
remembered. When no transition is taken in that update, `hit` starts the
state's reaction, or starts it again, for 100 updates (one second), counted
from 0. A state's `hit` defaults to `turn` for `chase` and `guard`, `evade`
for `wander` and `patrol`, and `none` for the others. Taking a transition
ends a reaction.

- `turn`: the movement goes on, and the NPC turns toward the attacker's
  position (first in the [heading order](#flight)).
- `flinch`: it asks for no move (a ship brakes).
- `evade`: it flies along the rotation from the attacker's position toward
  the NPC when the reaction started (its facing if they are at one place),
  at the state's speed. With `evade = "jink"` it adds 5 rotations for
  updates 0–49 and takes 5 away for 50–99, modulo 40.

`flinch` and `evade` replace the movement and pause it: a patrol's or a
wander's wait is put back a tick for each update, and the path resumes after.
A skill's `move` step goes first, as it does over the state's movement.

- `aggro`: it took a target, having none. `no_target`: it lost its last.
- `attacked`: a hit damaged it. `ally_attacked`: social aggro pulled it in.
- `hp < x` and the other three: the comparison is false for its health
  before this update's change and true after it, in millionths of full
  health.
- `player_near r`: the count of living players within `r` pixels went from
  0 to more; `player_far r`, from more to 0.
- `timer ms`: exactly `ms ÷ 10` ticks after it entered its state.
- `phase n`: it entered phase `n`. `signal name`: the signal arrived.
- `leash`, `home_reached`: below and above.

### Aggro, threat and leash

Each NPC keeps a **threat table**, in thousandths, of the players it fights.

- **Aggro**: a hostile NPC with an `aggro_radius`, an empty table and not in
  `return` takes the nearest living player within the radius whose
  frequency is not its own (the lowest pid on a tie), at threat 1000.
- **Damage** adds `amount × 1000` to the attacker's threat.
- **Upkeep**, every 100 ticks of the NPC's life: each player in the table
  within 1024 pixels gains 1000; then every entry becomes `× 98 ÷ 100`.
- A player who dies or leaves the arena leaves every table.
- **Target**: the player with the most threat, the lowest pid on a tie. A
  new top player takes over only after the current target has held it for
  100 ticks, unless the current target has left the table.
- **Social**: when an NPC with `social` is attacked or takes aggro, every
  living NPC of the same group within its `social.radius` that does not
  have the player adds them at threat 1000 and raises `ally_attacked`.
- **Leash**: outside `return`, farther than `leash.radius` from home, or
  outside `leash.region`, it raises `leash`.

Selectors at run time: `top_threat` is its target; `second_threat` the
second in the table's order (the first when there is one); `nearest` and
`farthest` by distance (the lower pid on a tie); `random` draws from
`target:<i>` among the table's living players in pid order; `all` is each of
them; `charge` is its escort's or follower's `who`; `self` is the NPC.

### Damage

A hit names the player, the NPC, optionally a part, the weapon and the
arena damage. It deals nothing (`blocked`) when the NPC is invulnerable,
friendly or shielded, the part is closed or destroyed, or the encounter is
locked against the player (below). Otherwise it deals arena damage × the
armor for the weapon × the part's `mult` × the phase's `damage_mult`, each
in millionths. A part with `mult` above 1 reports `weak_point`. A part with
its own `hp` takes the damage instead of the body; at 0 it is destroyed,
closes, and runs its `on_destroy` steps. A body at 0 dies (`kill`).

Since 0.6.0, the host's numbers are bounded. A hit with negative damage is
refused: nothing happens, with no `hit` event, no threat and no share in
rewards. Arena damage above 1,000,000 is taken as 1,000,000. The host
restores health only through **heal**, never by a negative hit: a heal of a
living NPC restores up to the amount (taken as 0–1,000,000), never above
full health, and logs a `heal` event with the amount gained, 0 when there
was nothing to restore. A heal adds no threat and counts toward no player's
rewards. A heal or hit of a dead NPC does nothing.

The host may also **reset** a living NPC. One with an `[encounter]` resets
as on a wipe ([Encounters at run time](#encounters-at-run-time)). Any other
goes back to its home at full health, in its `initial` state, with no
threat, phase 0 and its parts restored, and logs `reset`. It keeps its
facing, and a `script` initial state is not called again, so it logs no
`script` event; its moves count from the reset. A reset of a dead NPC does
nothing.

The host's player positions are clamped to the map: each of `x` and `y` to
0–16383.

A server module's own damage, with or without a player, is the `damage`
[host call](#host-calls-at-run-time) (since 0.37.0), not a hit.

### Skill choice

An NPC uses skills while it has a target (or, for a host `use_skill` with
`pid`, its player) and is not in `return` or `flee`.
A sequence (a phase change's `on_exit` and `on_enter` steps, or a part's
`on_destroy`) runs first, and no skill runs while it does.

Background skills of the current phase each start whenever ready and not
already running. The main slot holds one skill at a time. When it is free
and the gap since the last skill has passed, the NPC picks one among the
phase's `skills` (all its skills without phases, except a `hard_skill`):

- **ready** means off cooldown, the target's distance (rounded down to
  pixels) within `range`, and `when` true;
- `weight`: a draw below the total weight of the ready skills, from
  `skill:<i>`, walking them in list order;
- `cycle`: the next skill in the list, waiting until it is ready;
- `random`: a draw below the count of ready skills.

A skill's cooldown starts when it starts. Cooldowns and gaps are divided by
the NPC's **rate**: `Difficulty`'s rate factor × (1 + `rate_per_player` ×
(n − 1)) with scaling on, × `soft_rate` once soft-enraged. A run is over on
the tick its last step has run and its length has passed; the main slot is
free from the next tick plus the gap.

A run's steps happen at their `at_ms` from its start, each emit volley at
`at_ms + k × every_ms`, with repeats as in [Warnings](#warnings); steps due
on the same tick run in time order, then list order.

### Emits and telegraphs

Since 0.16.0 every projectile leaves the NPC's **nose** along its
**facing** `k`: from `position + stats.radius × ROT[k]` milli-pixels, each
coordinate clamped to 0 to 16383999, reported in pixels (rounded down). No
pattern, emitter or script changes either. An emit reports, for each
emitter of the skill (or once, without one), `x` and `y` at the nose and a
`rot` of `k` for each projectile: `aimed`, `bomb`, `thor` and `sweep` fire
one, `spread` and `ring` `count`, `spiral` `arms`, `rain` its `columns`
less `gaps` (drawn as before: below `columns` from `gaps:<i>`, a draw
already taken being drawn again), and `script:` one for each shot its
function answers; `rain` and `script:` report the nose in `at` for each
projectile instead (a script's `call` as before). `mines` keep their
placements, `around` at `ROT[40i ÷ count] × spacing` from the NPC (its
position for one mine), `trail` behind it every `spacing` pixels, `at` on
the target, and with `repel` report no `rot`.

**Aiming.** A projectile volley with a `target` other than `self` aims at
the first player its selector gives (none: the volley is skipped): at the
rotation from the NPC's position toward that player, or, with `aim =
"lead"`, toward their position plus 10 × how far they moved in the last
tick, clamped to the map (the emit then reports `lead: true`). An untargeted
volley aims at its facing when it fell due, turned clockwise by `angle_deg`
plus, for a `spiral`, `start_deg + volley × step_deg`, or for a `sweep`,
`from_deg` stepped toward `to_deg` by `volley × step_deg`, in millidegrees,
rounded once to a rotation; that aim stays fixed while it waits.

A volley fires when `9 × min(d, 40 − d) ≤ aim_arc_deg`, `d` being its aim's
rotation less the facing's, modulo 40. Otherwise it is **held**: it asks to
turn to its aim (the first held volley of the update asks) and is tried
again next tick (a targeted one aiming afresh), and its run, everything
after it included, waits a tick. A held volley is not charged to the
budget. Mines and repels fire when due.

A telegraph is reported for each of up to `count` selected targets, at its
`at`, or at the target for a circle, or at the NPC; its rotation is
`angle_deg` clockwise from the facing (since 0.16.0), or toward the target, or the facing, with `arms` copies turned
by `40 ÷ arms` rotations. `tell = "face"` turns the NPC to it (since 0.16.0 at its
[turn rate](#flight)). The point it
aims at is what a later `to = "telegraph"` means.

Other steps: `move` replaces movement until it arrives; `open` and `close`
set a part active; `shield` blocks hits for `ms`; `summon` spawns at `at` or
the NPC; `say`, `signal`, `heal` (by `amount`, or `fraction` of full
health), `restore` (a part's health, active state and life) and `script`
are reported.

### Emit budgets at run time

Each emit counts its projectiles: one per direction, or one per position
for `rain`, `mines` and `script:` (a `repel` counts none). Counting goes by
whole seconds of the run (the tick ÷ 100, rounded down) and starts again
at each second. An emit may use what is left of the NPC's `EmitsPerNpc`
and of the arena's `EmitsPerArena` in the current second, whichever is
less: it keeps its first projectiles, in the order the table above gives
them, up to that number, and the rest are dropped: for an emit with
positions (`rain`, `mines`, `script:`) the list `at` is cut to that number,
and `rot` with it where it has one entry per position. Script emits count
like any other.

### Script hooks at run time

A server calls the hooks file's functions through the script API, which
also sets how often a function may run and for how long
([lua-server-api](lua-server-api.md)). `run_npc` does not run Lua: its
input's `scripts` gives each function's answers, and the engine does with
them exactly what it would do with the function's results.

- **Condition** `script:<fn>`: the answer is `true` or `false`; a function
  with no answer is false.
- **Behaviour** `kind = "script"`: entering the state (or spawning in it)
  calls the function, reported as a `script` event with `call =
  "behaviour"`. The answer is a list of moves `{ "tick", "to", "speed"? }`,
  `tick` counted from entering the state and `to` a point in pixels, in
  ascending order of `tick`. Each
  tick in the state the NPC flies toward the `to` of the last move whose
  `tick` has come, at its `speed` (default `stats.speed`); before the first,
  or with no answer, it stays where it is. Since 0.6.0, a `to` off the map
  is clamped to it, each of `x` and `y` to 0–16383. The script decides
  nothing else: transitions, skills and threat work as for any state.
- **Pattern** `script:<fn>`: each volley calls the function once for each
  target its selector gives (once when it has none) and each emitter, in
  the order an emit is reported. The calls are counted for each NPC and
  function from 0, and call `k` uses the `k`th answer of a list; past the
  end of the list, or with no answer, the call fires nothing, and its emit
  is still reported, with `call` and empty `rot` and `at`. An answer is a
  list of shots `{ "rot", "dx"?, "dy"? }`: a rotation from 0 to 39, from
  the emit's origin offset by `dx` and `dy` pixels (default 0). Since
  0.6.0, a rotation outside 0–39 wraps (it is taken modulo 40, so −1 is
  39), and an offset beyond ±4096 pixels is clamped to it. The emit
  reports `call`, `rot` and `at` in the shots' order, replacing each
  direction and position with the facing and nose since 0.16.0, and the budget
  applies to it.
- **Steps and dialogue options** `do = "script"` are reported as `script`
  and `action` events; what the function then does is the script API's.

Since 0.6.0: a call can **fail**, when the function raises an error
(`failed`) or runs past its budget (`timeout`). Each failed call logs
`script_error` with the NPC (`null` for a dialogue option's condition), the
function's `name` and the `error`. A failed condition is false. A failed
pattern call fires nothing and reports no `emit`; it still counts as a
call. A failed behaviour call leaves the NPC where it is for that tick. In
`run_npc`, an answer `{ "error": "failed" }` or `{ "error": "timeout" }`
makes a call fail: as a condition's answer, as one call's entry in a
pattern's list, or as a move `{ "tick", "error" }` in a behaviour's list,
which fails each tick's call while it is the last move whose `tick` has
come.

### Phases and enrage

An NPC with phases enters phase 1 when it engages: its encounter starts, or,
without one, it takes its first target. Each update, the current phase ends
when health × 1000000 ≤ `until_hp` × full health, `until_ms` has passed, or
every `until_parts` part is destroyed; the last phase never ends. Entering
the next phase stops the running skill, switches `state` if given, and runs
a sequence: the old phase's `on_exit` steps, then the new phase's `on_enter`
steps 10 ms after the last `on_exit` step.

Enrage counts whole seconds from the engage: at `soft_at` the rate gains
`soft_rate`; at `hard_at` the running skill stops and only `hard_skill`
runs, again and again.

### Scaling

With `PlayerScaling` on and a `[scale]`, `n` is the number of players
engaged, between `min_players` and `max_players`: an encounter's engaged
players, or the NPC's threat table. When `n` grows, full health is worked
out again and health keeps its proportion, rounded down. `n` never falls.

### Encounters at run time

An NPC with `[encounter]` starts `idle`. It **engages** when a living player
is inside its trigger area, it takes threat, or the script starts it (for
`trigger = "command"`). The players inside the trigger then, and those in
its threat table, are its **engaged players**; each is added at threat 1000.

- **Late join**: with `late_join` `locked` (or `setting` and the arena's
  `LateJoin` locked), a hit from a player who is not engaged is blocked.
- **Wipe**: when none of its engaged players is alive, present and inside
  the trigger for `reset_after` seconds, it **resets**: back home at full
  health, phase 0, no threat, parts restored, in its initial state, `idle`.
- **Defeat**: on death it is `defeated`, and respawns at home after
  `respawn` × `RespawnScale` seconds, unless either is 0.

### Spawners at run time

When the run starts, each spawner fills to `max_alive` in groups of
`group_size`, at random points in its region (stream `spawn:<s>`). After
that, `respawn_s` × `RespawnScale` seconds after it first has fewer than
`max_alive`, it spawns one more group, up to `max_alive`. A `RespawnScale`
of 0 never respawns. A spawn the NPC limit refuses is logged as
[Zone limits](#zone-limits) says: once for the spawner, until one of its
spawns succeeds.

### Host calls at run time

Since 0.29.0. A server module acts on an NPC through its handle
([lua-server-api](lua-server-api.md#npcs-rpg-and-quests)); each such action
is a **host call** to the engine. A host call takes effect at the start of
the next tick the engine runs (in `run_npc`, the entry's tick), before the
NPCs update, after the calls made before it. In `run_npc` it is a script
entry, like `heal` and `reset`.

`set_state`, `say`, `set_encounter_open`, `use_skill`, `move_to` and
(since 0.37.0) `damage` name an NPC; one that is not alive is refused as
`dead`. (`heal` and `reset`
keep their own rule: on a dead NPC they do nothing, and report nothing.)
A refused call changes nothing and is reported as a `call_refused` event
(`do`, `npc`, `why`).
Otherwise:

- `set_state` (`state`) enters that state of the NPC's `[behaviour]`
  exactly as a taken [transition](#transitions) does: its timer and
  movement plan start again, a hit reaction ends, and entering `return`
  clears its threat, target and skills. It is reported as `state` with
  `why` `"host"`. A state the NPC does not have is refused as `unknown`.
  Its current state is no change and no event, as `on` never enters a
  state the NPC is in.
- `say` (`text`, 1–200 bytes) is a `say` step with `to = "local"`,
  reported as a `say` event. Its text is used as given: no
  [text tokens](#text-tokens) are replaced. The engine sets no limit on
  how often; the script API's limits do.
- `set_encounter_open` (`open`, true or false) sets who may join the NPC's
  [encounter](#encounters-at-run-time) under way: true as `late_join =
  "open"`, false as `"locked"`, in place of its `late_join` until the
  encounter resets or is defeated. False locks an encounter whose file
  says `late_join = "open"` too: from then on a player not engaged is
  blocked, by a `hit` or a `damage` naming them, until it resets or is
  defeated. It is reported as an `encounter` event
  with the encounter's `state` and `late_join` (`open` or `locked`). On an
  encounter not under way (`idle`) the setting is kept, reported with
  state `idle`, and holds once the encounter engages, until it resets or is
  defeated. Such an event reports the setting only: it is not an engage, a
  reset or a defeat, and nothing that follows those (an engage's hooks, its
  phase 1, its `announce`) happens on it. An NPC with no `[encounter]` is
  refused as `unknown`. Starting a
  `trigger = "command"` encounter stays the host's `engage`.
- `use_skill` (`skill`, and `pid` when given) puts one of the NPC's skills
  first for the [main slot](#skill-choice). It is checked in this order, and
  the first that applies is the answer: a skill the NPC does not have, or one
  that a phase lists in `background`, is refused as `unknown`; then a `pid`
  that is not a living player in the arena as `unknown`; then, in a `return`
  or `flee` state or after a hard enrage, the call is refused as `busy`.
  Otherwise it waits, and replaces one already waiting, which is not reported.
  At the NPC's update, after its background skills start, it starts on the
  first tick on which the main slot is free (no skill or sequence running) and
  was not freed on that tick, so it starts on the tick after a main skill, a
  sequence or a phase change frees it; its skill's cooldown is over; and it
  has a target, `pid` or else the NPC's own. On the tick the slot frees, while
  one waits whose cooldown is over and which has a target, no ordinary skill
  takes the main slot. It ignores the skill's `when` and range, the gap and
  the phase's list. Its cooldown starts then, as for any skill, and it is
  reported as a `skill` event. While it runs, every selector of its steps (and
  of its `move` step, while that resolves) except `self` and `charge` gives
  the `pid` alone, and `target` means their position; the state's own movement
  and its selectors are unchanged. While that player is dead or gone they give
  nobody, and once the player is alive in the arena again, while the run or
  the move goes on, they give that player again. One waiting is dropped, as
  `busy`, if the NPC is in a `return` or `flee` state or hard-enraged when it
  updates. It is dropped, unreported, on a reset or a death, or when its `pid`
  dies or leaves the arena, which is checked first: in an update when both
  apply, it is dropped unreported.
- `move_to` (`x`, `y`, pixels) replaces the NPC's movement as a `move` step
  does, toward the point with each coordinate clamped to 0–16383, at the NPC's
  speed. On arriving it holds there (a ship brakes), reported once as an
  `arrive` event (`npc`, and `x`, `y`: the point after clamping). The move and
  the hold last until another `move_to`, or until a transition is taken (a
  host `set_state` and a phase's `state` included), the NPC is reset (a host
  `reset` or an encounter's reset) or it dies. Threat, skills and transitions
  go on; a skill's `move` step goes first, and the `move_to` resumes after it.
  Home does not move, so the [leash](#aggro-threat-and-leash) still applies:
  past it the NPC raises `leash`, and a transition on it ends the move. In a
  `return` state it is refused as `busy`. `arrive` is an event of this call
  only, not a `when` for `on`.
- `damage` (`amount`, a whole number, 1 or more, and `pid` when given),
  since 0.37.0, takes health from the NPC's body; a `pid` that is not a
  living player in the arena is refused as `unknown`. It deals `amount` as
  given, at most 1,000,000: no armour, part `mult` or phase `damage_mult`
  applies, and it never hits a part. It is blocked, dealing nothing, as a
  [hit](#damage) is, when the NPC is invulnerable, friendly or shielded,
  and, with a `pid`, when the NPC's encounter is locked against that player
  ([late join](#encounters-at-run-time)); with no `pid` late join does not
  apply. It is reported as a `hit` event with `by` `"host"`, `part` `null`,
  and `kind` `hit`, `kill` or `blocked`.
  - **With a `pid`** it counts as that player's hit: it adds threat and
    damage toward their share as a hit does, raises `attacked` and `hit`
    (the reaction from the player's position) and social aggro, and a kill
    credits them, with XP and loot by share as for any death.
  - **With no `pid`** it adds no threat and no share and raises nothing.
    A kill is credited to no one: the `death` event's `killer` is `null`,
    and the NPC's contributors so far are rewarded by their shares as for
    any death.

**With a spawn.** Since 0.32.0, the host calls a module makes on an NPC in
the same run of its code that asked for the spawn
([lua-server-api](lua-server-api.md#spawning)) go with the spawn. They take
effect right after the NPC is made, in the order made, before its first
update, so its first update already has them; they are checked and refused
as any host call is. A call then sees the NPC as made and not yet updated:
at its spawn point, in its `initial` state, at full health and phase 0, with
no target or threat. So a `use_skill` with no `pid` waits until the NPC has
a target, one with a `pid` can start in that first update, and a `move_to`
moves from the spawn point in it. A spawn that is not made (the NPC limit,
or `Enabled.<id>` false) drops them, unreported. In `run_npc` they are the
spawn's `calls`.

**Module spawners.** Since 0.31.0, two host calls name no NPC:
`spawner_add` (`number`, `id`, `region`, `max_alive`, `respawn_s`, and
`group_size`, default 1, and `params`, default none, when given) and
`spawner_stop` (`number`). A refusal of either is a `call_refused` event
with `number` in place of `npc`.

- `spawner_add` starts a **module spawner**, which follows the
  [spawner rules](#spawners-at-run-time) of a pack's: it spawns the NPC
  `id` of the pack in the area `region`, filling to `max_alive` in groups
  of `group_size` at the spawner step of that tick, then respawning, with
  `RespawnScale` and the NPC limit applying, and its refusals logged once
  as a pack spawner's are. Its points are drawn from the stream
  `spawn:m<number>`, apart from the pack spawners' `spawn:<s>`; a number
  added again after a stop goes on drawing from the same stream. Module
  spawners run after the pack's, in the order they were added, so one
  added again runs after those already running. The ranges
  are a pack spawner's: `max_alive` 1–64, `respawn_s` 0–86400 and
  `group_size` 1–16, and `params` text of 1–64 bytes. It is checked in
  this order: an `id` that is not an NPC of the pack, a `region` that is
  not an area (a circle, rect, polygon or region; a point, a path or gates
  is not one), or a parameter of the NPC that `params` does not fill is
  refused as `unknown`; then a `number` already running as `busy`; then,
  with 32 module spawners running in the arena, as `limit`.
- `spawner_stop` ends the module spawner `number`: it spawns no more, and
  its NPCs stay until they die or a module despawns them. The number is
  then free, and a later `spawner_add` with it starts a new spawner. A
  number that is not running is refused as `unknown`.

**A host loot roll.** Since 0.37.0, the host call `roll_loot` (`table`,
`pid`) names no NPC: it rolls the pack's loot table `table` for the player
`pid` as a death rolls an NPC's for a contributor
([XP and loot](#xp-and-loot)) with the whole share. So every drop's
`min_share` is met and a `split = "share"` drop's points are whole;
`LootTable`, `LootScale` and the table's `generous` variant apply. It draws
from the stream `loot:host`, one draw a drop in order, apart from the NPCs'
`loot:<i>`. Its rows are `loot` events with `table` in place of `npc`; with
`LootTable` `off` there are none. The player need not be alive or in the
arena. A table the pack does not have is refused as `unknown`, even with
`LootTable` `off`, a
`call_refused` event with `table` in place of `npc`. Unlike the other host
calls it does not wait for a tick: the engine rolls when it is called, and
its rows are the call's answer, so a script API can return them at once.
In `run_npc` it is a script entry, rolled in its place among the tick's
entries. It is not one of a spawn's `calls`.

**Phase and state.** A host follows each NPC's state and phase from the
events it already gets: the `spawn` event (the NPC's `initial` state, phase
0), then each `state` and `phase` event. That is how a server answers a
handle's `h:state()` and `h:phase()`; there is no call to read them.

### Dialogue at run time

A player may open a conversation with a living NPC that is not hostile, has
nodes, is within `talk_range` pixels, and does not have them in its threat
table. The NPC sends its `start` node and **holds** it for that player. Each
option is enabled when its `if` is true for the player (its level, ship,
items, standing, flags, titles, quests and the world's flags); a disabled
option shows its `else_text`. Text tokens are filled in.

A pick counts only for the node held, and for an option that is enabled;
any other pick is dropped silently. A counted pick or a close clears the
held node. A counted pick runs its `do` and then sends its `go` node, or
closes the conversation.

### Spectators at run time

Since 0.35.0. A player in spectator mode has ship 9, the spectator ship, as
in the quest engine. A host tells the engine with a `ship_change` to 9 when
the player goes into spectator mode, and one to their new ship (1–8) when
they come out; a player already spectating when the engine starts is given
on a ship, then changed to 9. The `ship` a dialogue condition reads is the
last change's, so `ship >= 9` holds for a spectator.

A spectator is not in the world, so the engine treats them as it treats a
dead player, from the change to 9 until a change to a ship:

- **No NPC targets them.** The change drops them from every NPC's threat
  at once, as a death does, before any NPC's aggro or encounter trigger
  that tick, and no NPC aggroes on them, engages on them or counts
  them as a living player (`player_near`, a `return` or `flee` state's
  nearest player, `target:<i>`, an encounter's engage), wherever they are.
- **They do nothing to an NPC.** A `hit` from them does nothing, and an
  `open` from them opens nothing, both unreported, as from a dead player.
  A conversation already held stays held: a pick for it counts, as a dead
  player's does, and the next node's conditions read ship 9.
- **A host call naming them** is refused as for a player who is not alive:
  a `use_skill` or (since 0.37.0) `damage` with their `pid` is `unknown`.
  A `roll_loot` for them is not refused: a reward is not an action in play,
  so a dead or spectating player can be paid.

A change to a ship makes them a living player again, at their position
then, unless they are dead. A death and a respawn while spectating change
nothing until they come out. `run_npc` models it with its `ship_change`
script entry.

### XP and loot

When an NPC dies, its **contributors** are the players who damaged it, each
with a **share** of the damage in millionths.

- **XP**: the base is `rewards.xp`, or `10 × level × f`, where `f` is 1
  when the player's level is at most the NPC's and falls by 0.09 a level
  above it to at least 0.1. Each contributor gets base × `f` × share × (1 +
  0.1 × the other contributors, at most 3) × `XpScale`.
- **Loot**: with `LootTable` `off` there is none; `generous` applies the
  table's `generous` variant. For each contributor in pid order whose share
  is at least a drop's `min_share`, and each drop in order: the chance is
  `chance` × `LootScale` × `chance_scale`, at most 1; `need` is the chance ×
  100, rounded down; `roll` is a draw below 100 from `loot:<i>`, plus 1; it
  is won when `roll ≤ need`. Points are × `points_scale` and, with `split =
  "share"`, × the share; credits × `credits_scale`. Since 0.37.0 a host may
  roll a table for one player at any time, with the whole share
  ([a host loot roll](#host-calls-at-run-time)).

### Running quests

Since 0.3.0. `run_quest` models how a server runs a pack's quests and
events against a scripted arena, in the same 10 ms ticks and whole numbers
as the NPC engine. It does not run NPCs: the script says what they do.

**Each tick**, in order:

1. Signals raised and world flags changed on the previous tick are seen.
2. The script's entries for this tick, in input order.
3. World flags whose time is up are cleared.
4. Entering and leaving: for each present player in pid order, and each
   area a quest's `enter`, `leave` or `gate` trigger names or a running
   event picked (in byte order),
   an `enter` or `leave` when the player, alive, is inside now and was not
   last tick, or the reverse.
5. Starts, quest by quest in byte order of id: a `talk` start or a
   `start_quest` entry, a schedule whose time has come, or a start trigger
   among this tick's events.
6. Each running attempt, in the order they started: `nearby` events add
   players who have come near; carrying time, hits and deaths are counted;
   timers that are due fire; then this tick's events, and one last check
   for the triggers that need no event (`hold`, `near`, `elapsed`, a
   `ball_carry` with `to`), go through the stage's rules, in order, and
   then its goals. A stage change carried over from the last tick (below)
   comes first, and then the attempt sees nothing else that tick. After a
   stage changes, the attempt sees nothing more
   this tick. Then the time limit: an attempt that has run `time_limit`
   seconds fails, with `why = "time"`.

A **rule** fires for each participant its event is for, or once for an
event with no player; its `if` is checked for that player, or for the
attempt's starter while they take part, else its first participant. A
**goal** counts the same way, once for each participant the event fires
it for, until it is met. After every goal has
seen the event, the stage ends if its goals are met, by the first goal
that is not optional and was met on that event; `on_goal` actions run as
each goal is met. Conditions evaluate every atom, left to right, so
`chance:` draws do not depend on the other atoms.

Triggers with their own state count per attempt and stage:

- `gate`: each participant's next gate; entering it moves them on, and
  the last one fires the trigger and starts them again at the first.
- `hold`: one tick of progress each tick a living participant is inside;
  a tick with none resets it unless `total`. It fires once, at `seconds`.
- `near`: when a participant comes within `radius` (the distance squared
  at most `radius²`), having not been within it last tick.
- `elapsed`: on the tick exactly `seconds × 100` after the stage started.
- `ball_carry` with `to`: when the carrier, a participant, is in `to`,
  having not been last tick.

  Since 0.19.0 a ball is one a quest spawned or one of the arena's own,
  which the host names by its id (`run_quest`'s `arena_ball`). Either
  one's carrier counts for `ball_carry` with `to`, its `sustain`, and the
  `carried` condition, and either fires a `ball_carry`, `ball_drop` or
  `ball_goal` that has no `ball`. A `ball` ref names only the ball its
  spawn made, never an arena ball, even one whose id equals that spawn's
  index.

  A flag a quest spawned (`spawn_flag`) counts as well (said outright in
  0.20.2): from its `flag_pickup` until its carry ends, its carrier counts
  for a `ball_carry` with `to` whose `ball` is absent or is that flag's
  ref (`spawn_ball` and `spawn_flag` refs are one set of names), for its
  `sustain`, and for `carried`, so a quest can ask a player to carry a flag
  into an area. The ball triggers without `to` never fire for a flag, even
  one naming its ref: a `flag_pickup` does not fire a `ball_carry` without
  `to`, nor a `flag_drop` a `ball_drop`. A flag's pickup and drop are
  `flag_pickup` and `flag_drop`'s.

  Since 0.25.0 so does one of the arena's own flags, which the host names
  by its id (`run_quest`'s `arena_flag`): its carrier counts as a spawned
  flag's does, and it fires a `flag_pickup` or `flag_drop` that has no
  `flag`. A `flag` ref names only the flag its spawn made, never an arena
  flag, even one whose id equals that spawn's index; and an arena flag is
  never an arena ball of the same id.
- `ball_drop` and `flag_drop` with `at` (since 0.18.0 for `ball_drop`):
  when the participant who drops it is inside `at` on that tick.

  A `ball_drop` is only a deliberate drop or throw (since 0.19.0, said
  outright): a carrier who dies, changes ship or team, or leaves the arena
  loses the ball without dropping it, and a host reports none of those as
  `ball_drop`; nor, for a flag, as `flag_drop`. A `flag_drop` is any drop
  the carrier's client reports, by hand or when its drop timer runs out
  (said outright in 0.26.0).
  Since 0.19.0 those four (a `death`, `ship_change`, `freq_change` or
  `leave_arena` entry) end the player's carry of a ball or flag, spawned
  or the arena's own, as a `ball_drop`, `ball_goal` or `flag_drop` entry
  does: from then on the player carries no ball or
  flag, so `carried`, a `sustain` and `ball_carry` with `to` stop counting
  them, until a `ball_carry` or `flag_pickup` entry names them again.
  A `ball_carry` with `to` and a `ball` ref that names no ball yet (its
  spawn has not run) counts no ball, not every ball.

  Since 0.26.0 a host reports a flag whose carry ends in any other way
  without a drop, such as a flag game reset, a game won, or a flag another
  module takes back, with a `flag_lost` entry (`pid`, and `flag` or
  `arena_flag`). It ends that flag's carry as a `flag_drop` does, whoever
  carries it, and fires no trigger, as `npc_gone` does for an NPC: it
  meets no `flag_drop` goal, and `carried`, a `sustain` and `ball_carry`
  with `to` stop counting the flag. Like `flag_pickup` and `flag_drop`, a
  `flag_lost` whose `flag` is the index a `spawn_ball` reported, or an
  index no spawn has reported, does nothing.

  Since 0.27.0 the same holds for balls: a host reports a ball whose carry
  ends without a drop or one of the four losses, such as a ball game
  ended, a ball count lowered, or a ball the zone moves, with a
  `ball_lost` entry (`pid`, and `ball` or `arena_ball`). It ends that
  ball's carry whoever carries it and fires no trigger: it is never a
  `ball_drop` or a `ball_goal`, and `carried`, a `sustain` and
  `ball_carry` with `to` stop counting the ball. Like the other ball
  entries, a `ball_lost` whose `ball` is the index a `spawn_flag`
  reported, or an index no spawn has reported, does nothing. A player who
  goes into spectator mode changes ship to the spectator ship, and a host
  reports it as a `ship_change` entry with `ship` 9 (since 0.27.0), which
  ends their carry as any ship change does; the player's `ship` then reads
  9.
- `ball_goal` with `at` (since 0.18.0): when the entry's `x` and `y` are
  inside `at`. The host reports the centre of the goal tile it scored in,
  16 × tile + 8 pixels on each axis. An entry missing either one does not
  fire it.
- `npc_hp`: `below = x` when the old fraction is at least x and the new is
  below it; `above` the reverse.

For a goal with `sustain`, count consecutive qualifying ticks. For
`near` and `ball_carry`, track each participant separately while in range
or carrying a matching ball inside `to`, respectively. For `hold`, count
one streak for the attempt while any living participant is inside.
The tick on which hold progress reaches `seconds × 100` is the first
streak tick, so `seconds = 10` and `sustain = 5` take 1499 uninterrupted
ticks.

A tick that fails the trigger condition or the goal's `if` resets the
streak, even with `total` (which preserves only the hold progress).
Each time the streak reaches `sustain × 100` ticks, add one toward
`count` and restart the streak.

**Starting** an attempt checks, in order: for an event, that none is
running (`running`); for a quest, that the player takes part in no attempt
of it (`active`), that fewer than 2 run (`limit`), `repeat` (`never`: not
after a completion; `daily`: not twice in one UTC day), and `cooldown_s`
since their last attempt ended (`cooldown`); then `requires` (`requires`).
A refusal is reported with its reason. A schedule's next time is drawn when
the run starts and again each time it comes, whether the event starts or
not: `every_s` plus a draw below `jitter_s + 1` from the stream
`schedule:<id>`, in seconds. The picked region is a draw below the number
of `pick_region` entries from `pick:<id>`; `chance:` draws come from
`chance:<id>`. A day is the UTC day of `clock + tick ÷ 100`.

**Stage changes in one tick.** An attempt enters at most 8 stages in one
tick. A stage change past that is carried over: the stage is entered at the
start of the attempt's step on the next tick, and changes it as a stage
change does: once it is set, the attempt runs no more rules, goals or
actions that tick. On the next tick the attempt joins nearby players and
counts carrying, hits and deaths, then enters the stage and checks its time
limit; it fires no timer and sees no event or trigger that tick. The checker refuses an
`on_enter` loop (`stage_loop`), so this only spreads a long chain over
ticks, and a server that meets a loop anyway still never hangs.

**Actions.** Those that change a player (`set_flag`, `clear_flag`,
`unlock`, `give_xp`, `give_credits`, `give_item`, `take_item`, `standing`,
`title`, `look`, `grant_banner`, `record`, `loot`) apply to each
participant in order; the others run once. `take_item` takes at most what
the player has. `standing` changes `<pack_id>/<faction>`, the pack's
`pack_id`, clamped to −1000 to 1000. `give_xp` and `give_credits` add to
the player's totals, which the events report. `loot` rolls the table for
the player as an NPC's loot does for a contributor with the whole share,
drawing from the stream `loot:<quest id>`; won credits and items go to the
player as `give_credits` and `give_item` would.
`give_xp` with `once_per_day` gives nothing to a player who had it from the
same action today. `size` counts participants, between 1 and 16.
`$player` in a text becomes the participants' names, joined by `, `. A
`signal` is seen on the next tick, as are world flag changes. A world flag
set `until = "next_event"` is cleared when the same event next starts.
`record` keeps the time since the attempt started, in milliseconds.
`complete` runs `on_complete` for the participants and marks the quest
`done` for them; `fail` marks it `failed`. A participant who leaves the
arena leaves the attempt; a quest with nobody left fails.

## Checking a pack

### Order

The pack is checked in this order:

1. The input's `settings`. Since 0.9.0, first each entry in order for its
   form (`wrong_type`, `missing_field`): its `key`, `type`, `min` and
   `max` in that order, each reported. Then each well-formed entry in
   order for `setting_clash`. Then, since 0.9.0, the input's `regions`,
   `files` (the object, then each file in byte order of path),
   `reserved_ships` (the list, then each entry), `npc_emit_budget` and
   `banner_packs` (the object, then each pack in byte order of pack id:
   its keys, then each key), for `wrong_type`.
2. `server/places.toml`.
3. `server/rewards.toml`.
4. The loot tables, in byte order of path.
5. The NPC files, in byte order of path.
6. `server/spawners.toml`.
7. The quest files, in byte order of path (since 0.3.0).

Each file is checked in three passes:

1. **The walk.** The TOML is parsed (`toml_syntax`). Then the keys are
   checked in the order of the page's tables: for each table, first any key
   the table does not define (`unknown_key`, in byte order of the keys),
   then each key in turn: present when required (`missing_field`), its form
   (`wrong_type`), its range and length (`out_of_range`, `bad_length`,
   `too_many`, `too_few`), and its own rules (`bad_id`, `bad_value`,
   `bad_name` and the like). Lists are checked entry by entry, and then for
   repeated ids (`duplicate_id`). The rules of a table that involve more
   than one key (`conflict`, `needs_one`, `min_over_max`, `not_below`,
   `bad_weapon`, `phase_no_end`, and a telegraph's `size2`) run after its
   keys. Some keys decide what the others are, so they are checked first,
   before the table's unknown keys: `format` in an NPC file; a behaviour's
   `id` and `kind`; a step's `at_ms` and `do`, and an emit's `pattern` or a
   move step's `kind`; a move's `kind`.
2. **References**, in the order the walk met them: ids of states, skills,
   parts, emitters, nodes, NPCs and loot tables (`unknown_ref`,
   `not_emitter`), places (`place_kind`, `unknown_place`), settings
   (`setting_type`, `unknown_setting`), items (`unknown_item`), the hooks
   file (`missing_file`, `needs_hooks`), and for spawners, parameters
   (`missing_param`).
3. **The file's own checks**: for an NPC, `ship_not_reserved`, then for
   each skill in order `unfair_skill` and `emit_budget`, then
   `hostile_talk`; for `rewards.toml`, `stat_item` for each item in order.

A file stops at its **first error**: it reports that error alone, and none
of its warnings. A file without errors reports every warning, in the order
the passes found them. One file's error does not stop the others.

What other files may refer to does not depend on whether they are valid:
the NPC ids and loot table ids are the file names. Places are those of a
valid `places.toml`; with none, or an invalid one, names are checked
against the map's regions alone. Items are checked only against a valid
`rewards.toml`, and parameters only against valid NPC files. A quest's
titles and looks are checked only against a valid `rewards.toml`, its
banners as [banner references](#banner-references) say, and its dialogue
nodes only against valid NPC files.

### Problems

A problem has a `code`, a `severity` (`error` or `warning`), the `file` it
is in (`null` for a problem with the input other than a file), `where` it
is, and a one-sentence `message`. `where` is the key's path, written with
`.` between keys and `[i]` for the entry of a list, counting from 0:
`skill[2].steps[0].ms`. It is `null` for `toml_syntax` and for a file
that is not text, `settings` for `setting_clash`, and the input member's
path, such as `reserved_ships[1]`, for another problem with the input.

The message is the template below with its placeholders filled in. An
implementation MUST produce these English messages exactly, so authors see
the same sentence from every tool, catalogue and zone. It MAY show a
translation beside them.

| Code | Message |
|---|---|
| `toml_syntax` | {p} is not valid TOML. |
| `missing_field` | {f} is required. |
| `wrong_type` | {f} must be {t}. |
| `out_of_range` | {f} must be from {lo} to {hi}. |
| `bad_length` | {f} must be {lo} to {hi} bytes long. |
| `too_many` | {f} may have at most {n} entries. |
| `too_few` | {f} has too few entries: it needs at least {n}. |
| `bad_id` | {f} "{v}" is not a valid id: use 1 to 32 lowercase letters, digits, "_" or "-". |
| `bad_value` | {f} "{v}" is not one of: {list}. |
| `duplicate_id` | {f} "{v}" is used more than once. |
| `unsupported_format` | format {v} is not supported: this checker reads format 1. |
| `id_mismatch` | id "{v}" does not match the file name "{s}". |
| `bad_name` | name "{v}" must be 1 to 20 printable ASCII characters, without a space at either end. |
| `bad_path` | {f} "{v}" is not a valid pack path for this field. |
| `bad_pack_id` | {f} "{v}" is not a valid pack id. |
| `bad_param` | {f} "{v}" is not a valid parameter: use "$" and 1 to 32 lowercase letters, digits or "_". |
| `bad_fn` | {f} "{v}" is not a valid script function name. |
| `conflict` | {f} and {g} cannot both be set. |
| `needs_one` | {f} needs one of: {list}. |
| `min_over_max` | {f} is above {g}. |
| `not_below` | {f} must be below {g}. |
| `unknown_ref` | {f} names "{v}", but there is no {k} with that id. |
| `not_emitter` | {f} names "{v}", which is a part without emitter = true. |
| `missing_file` | {f} names "{v}", but the pack has no file server/{v}. |
| `bad_condition` | {f} "{v}" is not a valid condition: {why}. |
| `bad_event` | {f} "{v}" is not a valid event. |
| `place_kind` | {f} names "{v}", which is a {k}, but it must be {w}. |
| `setting_type` | {f} refers to the {t} setting "{v}", but it must be {w}. |
| `setting_clash` | The pack setting "{v}" has the name of a standard NPC setting. |
| `needs_hooks` | {f} uses a script function, but its file names no hooks file. |
| `bad_number` | {f} "{v}" must be a whole number from {lo} to {hi}, written as text. |
| `bad_size` | {f} "{v}" is not a size: use a whole number, or "party" with +, - or * and a whole number. |
| `bad_banner` | {f} "{v}" is not a banner id: use <pack_id>/<key> or a bare key. |
| `unknown_banner` | {f} "{v}" is a key in none of the banner packs the pack uses that the zone has ({list}). |
| `banner_pack_not_used` | {f} "{v}" names the banner pack {p}, which uses_banners does not list ({list}). |
| `unknown_banner_pack` | {f} "{v}" names the banner pack {p}, which the zone does not have. |
| `unknown_banner_key` | {f} "{v}": the banner pack {p} has no key "{k}". |
| `stage_loop` | {f} enters stage "{v}" again with no event between: {list}. |
| `ambiguous_banner` | {f} "{v}" is a key in more than one banner pack the pack uses ({list}): write <pack_id>/<key>. |
| `bad_weapon` | {f} "{v}" cannot be used with the pattern "{s}". |
| `missing_param` | {f} spawns "{v}" without its parameter "{s}". |
| `phase_no_end` | {f} needs until_hp, until_parts or until_ms: only the last phase may run to the end. |

In `bad_condition`, `{why}` is the first thing wrong, reading left to
right, as one of: `"<c>" is not a name, a number, a comparison or a
parenthesis`; `it is empty`; `it ends too early`; `it ends where a name
should be`; `"<word>" is where a name should be`; `"<name>" needs a
comparison and a number, such as <name> >= 1`; `it ends where a number
should follow "<name>"`; `"<word>" should be a number`; `"<word>" takes =
or != and a state (none, active, done, failed)`; `"<word>" is not a quest
state: use none, active, done, failed`; `a "(" is not closed`; `a ")" has
no "(" before it`; `"<word>" follows a complete condition: join them with
and or or`; `"<arg>" is not a function name`; `"<word>" is not a chance:
use chance: and a whole number from 1 to 99`; `"<arg>" is not a valid name after
<name>:`; `"<word>" is not something <kind> can read`, where `<kind>` is
`an NPC condition`, `a dialogue condition` or `a quest condition`. `{list}`
is `none` when it would be empty.

Placeholders:

- `{f}` is `where` (for a file that is not text, since 0.9.0, the file's
  path), and `{g}` the path of the other key of the rule.
- `{p}` is the file's path.
- `{v}` is the value as written: text as it is, a number as below.
- `{lo}`, `{hi}`, `{n}`, `{m}`: numbers, written as below.
- `{t}`, for `wrong_type`: `text`, `a whole number`, `a number`, `true or
  false`, `a table`, `a list`, `a point [x, y]`, `an offset [x, y]` or `a
  pair [low, high]`; for a field that takes a setting reference, `a whole
  number or a setting reference` or `a number or a setting reference`; for
  a place field, `a place name or a setting reference` (an area), `a place
  name, a point [x, y] or a setting reference` (a point) or `a place name, a
  list of points or a setting reference` (a path); in a quest file, `a place
  name`, `a place name or a point [x, y]` and `a whole number or a size such
  as "party + 1"`. For the input's members (since 0.9.0): `regions`, `a
  list of names or an object`; `settings` and `reserved_ships`, `a list`;
  a settings entry, `files` and `banner_packs`, `an object`; a settings
  entry's `key` and `type`, a file and a banner key, `text`; a settings
  entry's `min` and `max`, `a number`; a reserved ship and
  `npc_emit_budget`, `a whole number`; a banner pack's keys, `a list`. For
  `setting_type`, the setting's type.
- `{list}`: the allowed words in the order the page gives them, joined by
  `, `. For an emit's `pattern` the list ends with `script:<function>`.
- `{k}`: for `unknown_ref`, `state`, `skill`, `part`, `emitter`, `node`,
  `NPC` or `loot table`; for `place_kind`, `point place`, `circle place`,
  `rect place`, `polygon place`, `path place` or `map region`.
- `{w}`: for `place_kind`, `an area`, `a point or an area` or `a path`; for
  `setting_type`, `an int setting`, `an int or number setting`, `a region
  setting`, `a point setting` or `a path setting`.
- `{s}`: the file name's id for `id_mismatch`, the pattern for `bad_weapon`,
  the parameter with its `$` for `missing_param`.

Numbers are written in decimal without an exponent: a whole number as
digits, any other value as the shortest decimal that reads back as the same
double, and a float with no fraction (`10.0`) as a whole number (`10`).

A list's count is checked before its entries, and its upper limit before
its lower. A point that is not two whole numbers is `wrong_type`; a
coordinate out of range is `out_of_range` at `[0]` or `[1]`. A rain's
`gaps` that is not below `columns` is `out_of_range` with the limits 0 and
`columns` − 1. A setting reference's `setting` that is missing is
`missing_field`, and one that is not text is `wrong_type` with `{t}` `text`.

### Warnings

| Code | Message |
|---|---|
| `unknown_key` | {f} is not a key this format defines. |
| `unknown_setting` | {f} refers to the setting "{v}", which the pack does not declare. |
| `unknown_place` | {f} names "{v}", which is neither a place of the pack nor a region of the map. |
| `unknown_item` | {f} names the item "{v}", which rewards.toml does not list. |
| `unknown_token` | {f} has the token "{v}", which is not one of $player, $level, $name and $greeting. |
| `unfair_skill` | {f} can hit less than 300 ms after it starts with no telegraph before it. |
| `emit_budget` | {f} can fire {n} projectiles in one second, above the NPC budget of {m}. |
| `ship_not_reserved` | stats.ship {v} is not one of the arena's reserved ship types. |
| `hostile_talk` | dialogue has nodes, but a hostile NPC talks only through barks. |
| `stat_item` | {f} is not cosmetic: a zone gives it only where its operator allows items with effects. |

- **`unfair_skill`**: an emit with a `target` other than `self` is aimed.
  A skill is unfair when its earliest aimed emit starts before 300 ms and
  no telegraph step starts at or before it, unless `unfair_ok`. `where` is
  `skill[i]`.
- **`emit_budget`**: each volley of each emit step fires at `at_ms` +
  k × `every_ms`, for k from 0 to `shots` − 1, the pattern's projectiles. A
  skill's length is the latest of its steps' ends: an emit's last volley, a
  telegraph's `at_ms` + `ms`, any other step's `at_ms`. Repeat r (from 0)
  starts at r × (length + `repeat_gap_ms`). The skill's peak is the most
  projectiles fired at times t with s ≤ t < s + 1000, over every volley time
  s. A peak above the NPC budget (an input, 60 by default) is the warning,
  with `{n}` the peak and `{m}` the budget. `where` is `skill[i]`.
- **`ship_not_reserved`**: given the arena's reserved ship types, an NPC
  whose `stats.ship` is not among them. A setting reference counts as its
  default.

## Operations

- **`check_npc_pack`**: input `{ "files", "settings"?, "regions"?,
  "reserved_ships"?, "npc_emit_budget"?, "banner_packs"? }`.
  - `files`: path → text, for the pack's files under `server/`. Since
    0.9.0 a `files` that is not an object is `wrong_type` (`where`
    `files`), and the check goes on with no files; a file that is not text
    is `wrong_type` with the file's path as `file` and `where` `null`, and
    is not checked.
  - `settings`: the pack's own settings, as the module manifest declares
    them, each `{ "key", "type", ... }` with the manifest's other members;
    only `key`, `type`, `min` and `max` are read. Default `[]`. Since
    0.9.0 the check reports, with `file` `null`, a `settings` that is not
    a list, `null` included (`wrong_type`, `where` `settings`); an entry
    that is not an object (`wrong_type`, `settings[i]`); an entry without
    `key` or `type` (`missing_field`) or with one that is not text
    (`wrong_type`), at `settings[i].key` or `settings[i].type`; and a
    `min` or `max` that is given (`null` included) and is not a number
    (`wrong_type`, at `settings[i].min` or `settings[i].max`). Such an
    entry declares no setting.
  - `regions`: the names of the arena map's regions, or `null` (the
    default) when the check has no map. Since 0.7.0 it may also be the
    object `run_npc` takes, whose keys are the names; the check reads only
    the names, never the regions' values, so a malformed value is for the
    run to refuse. Since 0.9.0, any other `regions` is the problem
    `wrong_type` (`file` `null`, `where` `regions`), and the check goes on
    as if it had no map.
  - `reserved_ships`: the arena's reserved ship types. Default `[]`, which
    turns `ship_not_reserved` off.
  - `npc_emit_budget`: default 60.
  - `banner_packs` (since 0.3.0): the zone's banner packs, pack id → their
    keys, or absent or `null`; see [banner references](#banner-references).

  Since 0.9.0, a `reserved_ships` that is not a list, an entry of it that
  is not a whole number, an `npc_emit_budget` that is not a whole number
  (for both, `null` included: neither may be `null`), a
  `banner_packs` that is not an object, a pack's keys that are not a list
  and a key that is not text are each `wrong_type`, with `file` `null` and
  `where` the member's path (`banner_packs.<pack id>[i]` for a key). The
  check goes on without the bad value: as if `reserved_ships` or
  `banner_packs` were absent, without that entry, pack or key, or with
  `npc_emit_budget` 60.

  Result `{ "valid", "problems", "npcs", "quests", "settings" }`:
  - `valid` is `true` exactly when no problem is an error;
  - `problems` lists them in [order](#order), each `{ "code", "severity",
    "file", "where", "message" }`;
  - `npcs` has an entry for each NPC file without errors, in byte order of
    path: `{ "id", "file", "prominence", "params", "settings" }`, with
    `params` the names of its [spawn parameters](#spawn-parameters) without
    `$` and `settings` the keys of its setting references as written, both
    without repeats in byte order;
  - `quests` (since 0.3.0) has an entry for each quest file without errors,
    in byte order of path: `{ "id", "file", "kind" }`;
  - `settings` is the [standard block](#standard-settings), each entry `{
    "key", "type", "default" }` with `"choices"` for a choice and `"min"`
    and `"max"` for a number or an int.

- **`run_npc`** (since 0.2.0): input `{ "files", "settings"?, "values"?,
  "regions"?, "world"?, "scripts"?, "seed"?, "pack_id"?, "file_packs"?,
  "zone"?, "reserved_ships"?, "npc_emit_budget"?, "banner_packs"?, "players",
  "spawns", "script", "ticks", "sample_every"?, "ship_settings"? }`.
  - `ship_settings` (since 0.16.0): object keyed by ship number as text
    (`"1"` through `"8"`), each an object of the six [Flight](#flight)
    settings, whole numbers 0–65535: the arena's ship settings. A ship or
    setting not given is, in the model, both rotations 400, both thrusts
    16 and both speeds 2000. Another key or form is `bad_input`.
  - `pack_id` (since 0.3.0): the pack's id (a
    [pack id](pack-format.md#manifest-fields)), for its factions; default
    `example.pack`. A player's `standing` is keyed `<pack_id>/<faction>`.
  - `file_packs` (since 0.41.0): as for `run_quest`, an object of pack path
    to pack id, for a pack that is several packs [merged](#lasting-results):
    an NPC's pack is its file's (`server/npcs/<id>.npc.toml`) entry, else
    `pack_id`, and its dialogue keys its flags, standing and titles by that
    pack. Absent means every file is `pack_id`'s. A value that is not a pack
    id, or a `file_packs` that is not an object, is `bad_input`.
  - `files` and `settings`: as for `check_npc_pack`; the pack must check
    valid.
  - `values`: the arena's setting values, key → value, for the pack's
    settings and the standard block. A value outside its setting's range is
    not used. A `region`, `point` or `path` value has the form
    [Setting references](#setting-references) gives: a region's name (one
    of `regions`), `[x, y]` in map pixels, or a list of 2–64 such points. A
    host passes only values that the module API's reading found valid for
    the arena's map. A `point` value that is not two whole numbers from 0
    to 16383, or a `path` value with such a point, is not used.
  - `regions`: the map's regions, name → one of two forms:
    - since 0.7.0, the **tile form** `{ "tiles": [[tx, ty, tw, th], ...] }`:
      the region is every tile of the union of 1–1024 rectangles of tiles,
      each from column `tx` and row `ty`, `tw` tiles wide and `th` tiles
      high (`tx`, `ty` ≥ 0, `tw`, `th` ≥ 1, and within the map's 1024
      × 1024 tiles). Rectangles may overlap. A host that reads a map's
      region sends this form, for example one rectangle per run of tiles;
    - the **pixel form** `{ "x", "y", "w", "h" }`: one rectangle in pixels,
      inside when `x ≤ px < x + w` and `y ≤ py < y + h`, with the bounding
      box and centre of a rect. It is kept so that inputs written before
      0.7.0 run as they did. Since 0.9.0 it has exactly those four members,
      each a whole number written as an integer (`16`, not `16.0`), with
      `w`, `h` ≥ 1 and the rectangle on the map:
      `x`, `y` ≥ 0, `x + w` ≤ 16384 and `y + h` ≤ 16384.

    Any other value, such as a tile form with another member, a rectangle
    of either form outside its limits, or a region that is not an object,
    is not valid input (see [Errors](#errors)), and so is a `regions` that
    is not an object, such as `check_npc_pack`'s list of names. A region
    whose name a pack place takes is not read, so its value is not checked.
  - `world`: the world flags that are set.
  - `scripts`: function name → its answers, as in
    [Script hooks at run time](#script-hooks-at-run-time). Since 0.6.0, an
    answer `{ "error": "failed" }` or `{ "error": "timeout" }` makes a call
    fail: as a condition's answer, as one call's entry in a pattern's list,
    or as a move `{ "tick", "error" }` in a behaviour's list.
  - `zone`: `{ "MaxPerArena"?, "MaxPerZone"?, "EmitsPerArena"?,
    "EmitsPerNpc"? }`, the zone limits; defaults as in
    [Zone limits](#zone-limits).
  - `seed`: an integer from 0 to 2⁶⁴ − 1, default 0.
  - `players`: `{ "pid", "name"?, "level"?, "ship"?, "freq"?, "flags"?,
    "items"?, "standing"?, "titles"?, "quests"?, "track" }`, where `track`
    is keyframes `{ "tick", "x", "y" }`: the position at a tick between two
    keyframes is linear between them, rounded down, and before the first or
    after the last it is that keyframe's. Since 0.6.0, each keyframe's `x`
    and `y` are clamped to the map first, as the host's positions are.
  - `spawns`: `{ "npc", "at", "tick"?, "params"?, "group"?, "calls"? }`;
    since 0.32.0, `calls` the [host calls](#host-calls-at-run-time) made
    with the spawn, each a `set_state`, `say`, `set_encounter_open`,
    `use_skill`, `move_to` or (since 0.37.0) `damage` entry without `npc`
    and `tick`.
  - `script`: entries with `tick` and `do`: `hit` (`pid`, `npc` index,
    `part`?, `weapon`? default `bullet`, `damage`), `death`, `respawn`,
    `leave`, `enter` (`pid`), `signal` (`name`, `npc`? for one NPC),
    `engage` (`npc`), `open` (`pid`, `npc`), `pick` (`pid`, `npc`, `node`,
    `option`, the node's index in the file), `close` (`pid`, `npc`,
    `node`); since 0.6.0, `heal` (`npc`, `amount`) and `reset` (`npc`), the
    host's calls in [Damage](#damage); since 0.29.0, `set_state` (`npc`,
    `state`), `say` (`npc`, `text`) and `set_encounter_open` (`npc`,
    `open`), the [host calls](#host-calls-at-run-time); since 0.30.0,
    `use_skill` (`npc`, `skill`, `pid` when given) and `move_to` (`npc`,
    `x`, `y`); since 0.31.0, `spawner_add` (`number`, `id`, `region`,
    `max_alive`, `respawn_s`, and `group_size` and `params` when given) and
    `spawner_stop` (`number`); since 0.35.0, `ship_change` (`pid`, `ship`,
    9 for going into spectator mode: see [Spectators at run
    time](#spectators-at-run-time)); since 0.37.0, `damage` (`npc`,
    `amount`, `pid` when given) and `roll_loot` (`table`, `pid`), the
    [host calls](#host-calls-at-run-time).
  - `ticks`: the run covers ticks 0 to `ticks`.
  - `sample_every`: when above 0, a `pos` event for each living NPC every
    that many ticks, after the NPCs' updates.

  Since 0.9.0, the input's members have these forms, or the run refuses it
  with `bad_input` (see [Errors](#errors)); `run_quest` takes the same, as
  its own members allow:
  - `values` and `zone`: an object, or absent or `null`; `zone`'s four
    limits, when given, whole numbers, 0 or more.
  - In a script entry, a member its list marks optional (`?`, or with a
    default), given as `null`, is as if absent; a member it does not mark
    is needed. Elsewhere `null` is a value only where this page allows it.
  - `scripts`: an object; for `run_quest`, each answer `true` or `false`.
  - `world`: a list of text.
  - `players`: a list of objects, each with a whole-number `pid` that no other
    player has (since 0.10.0); a `track`, when given, a list of at least one
    `{ "tick", "x", "y" }`, each a whole number. Since 0.10.0, each other
    member, when given: `name`, text; `level`, a whole number, 1 or more;
    `ship`, a whole number from 1 to 8 (a starting ship is never 9: a
    player already spectating when the run starts is given as on a ship
    and needs a `ship_change` entry to 9, since 0.27.0 in `run_quest` and
    since 0.35.0 in `run_npc`); `freq`, a whole
    number; `flags` and
    `titles`, lists of text; `items` and `standing`, objects of whole numbers;
    `quests`, an object of text (since 0.28.0, `flags` and `quests` hold the
    run's own pack's by bare name or id, and other packs' as
    `<pack_id>/<name>`, which nothing in the run matches or changes, even
    when written with the run's own `pack_id`. The exception is a flag of
    another pack than `pack_id` that `file_packs` gives a file to: that
    pack's quests (since 0.36.0, in `run_quest`) and NPCs' dialogue (since
    0.41.0, in `run_npc`) read, set and clear it as `<pack_id>/<name>`, as
    [merged packs](#lasting-results) say. Quest states have no such
    exception); and
    for `run_quest`, `xp` and `credits`, whole numbers, 0 or more, `looks`
    and `banners`, lists of text, and `wearing`, text.
  - `spawns`: a list of objects, each with an `npc` id as text, `at` a list of
    two whole numbers (since 0.33.0, each from 0 to 16383, on the map), and a
    `tick`, when given, a whole number; since 0.10.0,
    `params`, when given, an object of text, and `group` text; since 0.32.0,
    `calls`, when given, a list of objects, each with a `do` that is a host
    call naming an NPC, its members as a script entry has them, and no `npc`
    or `tick`.
  - `script`: a list of objects, each with a whole-number `tick`, its `do`
    (`ev` for `run_quest`) as text, and the members its `do` or `ev` lists; a
    `pid`, when given, a whole number; for `run_npc` an `npc`, when given, a
    whole number, 0 or more; for a `run_quest` `world` entry, `flag` text and
    `set` `true` or `false`. Since 0.10.0, a member of one of the names below
    has its form in any entry, whether or not the entry's `do` or `ev` lists
    it, when given and not `null`. For `run_npc`: `part`, `weapon` and `name`,
    text; `damage` and `amount`, whole numbers (a negative one does what the
    host call does with it); `node` and `option`, whole numbers, 0 or more;
    since 0.29.0, `state`, text; `text`, text of 1–200 bytes of UTF-8;
    `open`, true or false; since 0.30.0, `skill`, text; `x` and `y`,
    whole numbers; since 0.31.0, `number`, a whole number, 0 or more (since
    0.32.0, at most 2147483647); `id`
    and `region`, text; `max_alive`, 1–64, `respawn_s`, 0–86400, and
    `group_size`, 1–16, whole numbers; `params`, an object of text of 1–64
    bytes; since 0.35.0, `ship`, a whole number from 1 to 9, 9 the
    spectator ship; since 0.37.0, `table`, text, and a `damage` entry's
    (or call's) `amount` 1 or more.
    For `run_quest`: an `npc`, a whole number, 0 or more, or text; `node`,
    `quest`, `kind`, `at`, `phase`, `state` and `name`, text; `option` and
    `ball`, whole numbers, 0 or more; since 0.19.0 `arena_ball`, a whole
    number from 0 to 255, and a `ball_carry`, `ball_drop`, `ball_goal` or
    (since 0.27.0) `ball_lost` entry that gives both `ball` and
    `arena_ball`, or neither, is `bad_input`; since 0.25.0 `arena_flag`, a
    whole number from 0 to 255, and a `flag_pickup`, `flag_drop` or (since
    0.26.0) `flag_lost` entry that gives both `flag` and `arena_flag`, or
    neither, is `bad_input`; `flag`, text in a `world` entry and a whole
    number, 0 or more, in any other; `ship`, a whole number from 1
    (Warbird) to 8 (Shark), one more than the game's 0–7, and since 0.27.0
    9, the spectator ship;
    since 0.17.0 `freq`, a whole number from 0 to 9999; `hp`, a number
    from 0 to 1 (a fraction of the NPC's health, an exponent allowed), read
    to the nearest millionth, halves away from zero; `x` and `y`, whole
    numbers.
  - `ticks`: a whole number from 0 to 8,640,000 (since 0.10.0; one day of
    ticks), which both runs need. `sample_every`: a whole number, 0 or more.
    `run_quest`'s `clock`: a whole number; its `spec_freq` (since 0.17.0),
    a whole number from 0 to 9999.

  The pack's own inputs (`files`, `settings`, `regions`'s names,
  `reserved_ships`, `npc_emit_budget`, `banner_packs`) are checked as
  `check_npc_pack` checks them: a problem there leaves the pack invalid.

  References (since 0.10.0). A spawn's `npc` must name an NPC of the pack, and
  a script entry's `pid` one of the run's players; either one that does not is
  `bad_input`. An NPC's index is known only once the run makes that NPC, and a
  tick's script runs before its spawns. So an entry whose `do` or `ev` lists
  `npc`, naming an index the run has not made when the entry runs, or
  (`run_quest`, since 0.11.0) one it has forgotten (see [Lasting
  results](#lasting-results)), does nothing, as an entry for an NPC that is
  dead does what its host call does for one. Any other entry runs whatever its
  `npc`, and a `run_npc` `signal` for one NPC reaches no NPC that does not
  exist when it arrives. A `run_quest` `npc` given as text is an NPC id,
  checked against nothing: an id the pack does not have matches only a trigger
  with no `npc` filter.

  A whole number on this page is a JSON number written without a fraction or
  an exponent. One written `-0`, or one below −2⁶³ or above 2⁶⁴ − 1, is not
  defined here: an implementation may refuse it as `bad_input`.

  Result `{ "events", "npcs" }`. `events` is in the order they happened,
  each with `tick` and `ev`:

  | `ev` | Members |
  |---|---|
  | `spawn` | `npc`, `id`, `x`, `y`, `hp`; `by` (a summoner), `respawn` |
  | `spawn_refused` | `id`, `why` (`limit`) |
  | `reset` | `npc`, `x`, `y`, `hp`: a host reset of an NPC with no encounter |
  | `script_error` | `npc` (`null` for a dialogue condition), `name`, `error` (`failed`, `timeout`) |
  | `state` | `npc`, `from`, `to`, `why` (the event) |
  | `aggro`, `target` | `npc`, `pid` (`null` for no target) |
  | `scale` | `npc`, `players`, `hp`, `hp_max` |
  | `skill` | `npc`, `skill` |
  | `telegraph` | `npc`, `skill`, `shape`, `x`, `y`, `rot` (a list), `size`, `size2`, `ms`, `hold_ms`, `safe` |
  | `emit` | `npc`, `skill`, `pattern`, `weapon`, `level`, `x`, `y` (or `at`, a list of points), `rot` (a list); `from` (an emitter), `lead`, `call` (a script pattern's call), `dropped` (projectiles past the budget) |
  | `hit` | `npc`, `pid`, `part`, `amount`, `kind` (`hit`, `weak_point`, `blocked`, `kill`); since 0.37.0 `by` `host` for a host `damage`, whose `pid` is `null` when it names none |
  | `part` | `npc`, `part`, `state` (`open`, `closed`, `destroyed`, `restored`) |
  | `shield` | `npc`, `on`, `ms` |
  | `phase` | `npc`, `phase`, `id`, `banner` |
  | `enrage` | `npc`, `stage` (`soft`, `hard`) |
  | `leash`, `home` | `npc` |
  | `heal` | `npc`, `amount`; `full` when `return` heals |
  | `warp` | `npc`, `x`, `y` |
  | `say`, `signal`, `script`, `bricks` | `npc` and the step's `text` and `to`, `name`, `fn`, or `path` and `ms`; a script behaviour's `script` has `fn` and `call` (`behaviour`) |
  | `bark` | `npc`, `text`, `to` (pids within 1024 pixels) |
  | `death` | `npc`, `killer` (since 0.37.0 `null` for a host `damage` with no `pid`), `contributors` |
  | `xp` | `pid`, `npc`, `amount`, `reason` (`kill`, `dialogue`) |
  | `loot` | `pid`, `npc` (since 0.37.0 `table` in its place for a host `roll_loot`), `roll`, `need`, `won`, `kind` (`points`, `credits`, `item`), `amount`, `item` |
  | `dialog` | `npc`, `pid`, `node`, `text`, `options` (`text`, `enabled`, `reason`) |
  | `dialog_close` | `npc`, `pid` |
  | `action` | `npc`, `pid`, `do`, `arg`, `amount`, `count` |
  | `encounter` | `npc`, `state` (`engaged`, `resetting`, `idle`, `defeated`), and `players`, `lock`, `announce` or `hp`; since 0.29.0, `late_join` (`open`, `locked`) when a host call sets it |
  | `call_refused` | since 0.29.0: `do`, `npc`, `why` (`dead`, `unknown`; since 0.30.0 `busy`; since 0.31.0 `limit`): a [host call](#host-calls-at-run-time) that changed nothing; since 0.31.0 a spawner call's has `number` in place of `npc`; since 0.37.0 a `roll_loot`'s has `table` |
  | `arrive` | since 0.30.0: `npc`, `x`, `y`: a host `move_to` arrived |
  | `pos` | `npc`, `x`, `y`, `hp`, `state`; since 0.16.0 `rot` (the facing), `vx` and `vy` (the velocity, milli-pixels a tick) |

  `npcs` gives each NPC's end state: `{ "npc", "id", "alive", "x", "y",
  "hp", "hp_max", "state", "phase", "target" }`. Outside `run_npc`, a
  server that runs for a long time may forget NPCs that are dead with no
  respawn coming, and stop reporting them; an NPC's index is never given
  to another NPC.

  Barks: at most one per NPC each 20 seconds, and each bark entry at most
  each `every_s`; the line is drawn from `bark:<i>`.

- **`run_quest`** (since 0.3.0): input `{ "files", "settings"?,
  "values"?, "regions"?, "banner_packs"?, "reserved_ships"?,
  "npc_emit_budget"?, "scripts"?, "seed"?, "clock"?, "pack_id"?,
  "file_packs"?, "spec_freq"?, "world"?, "players", "script", "ticks" }`.
  - `files`, `settings` and `banner_packs`: as for `check_npc_pack`; the
    pack must check valid. `values`, `regions` (since 0.7.0 either form)
    and `pack_id`: as for `run_npc`.
  - `file_packs` (since 0.36.0): an object of pack path to pack id, for a
    pack that is several packs [merged](#lasting-results): a quest's pack is
    its file's (`server/quests/<id>.quest.toml`) entry, else `pack_id`.
    Absent means every file is `pack_id`'s. A value that is not a pack id,
    or a `file_packs` that is not an object, is `bad_input`. Since 0.39.0
    the pack check does not resolve a bare banner key in a quest file that
    `file_packs` gives another pack than `pack_id`: only its form is
    checked ([merged packs](#lasting-results)).
  - `scripts`: function name → `true` or `false`, for `script:` atoms.
  - `seed`: as for `run_npc`. `clock`: the Unix time in seconds at tick 0,
    default 0.
  - `spec_freq` (since 0.17.0): the arena's spectator frequency, as the
    host reports it, default 8025. A player on it is a spectator (see
    [Who takes part](#who-takes-part)).
  - `world`: the world flags set when the run starts.
  - `players`: as for `run_npc`, and `xp` and `credits` (their zone-wide
    totals, default 0), `looks`, `banners` (granted already) and `wearing`
    (a banner id, or `still`, the default).
  - `script`: entries with `tick` and `ev`: `talk` (`pid`, `npc`, `node`),
    `choice` (`pid`, `npc`, `node`, `option`), `start_quest` (`pid`,
    `quest`), `prize` (`pid`, `kind`), `attach`, `hit_taken`, `death`,
    `respawn`, `leave_arena`, `enter_arena` (`pid`), `kill` (`pid`, `npc`),
    `ship_change` (`pid`, `ship`; since 0.27.0 `ship` 9 for going into
    spectator mode), since 0.17.0 `freq_change` (`pid`,
    `freq`: the player's frequency from then on, which `party` reads; no
    trigger takes it), `ball_carry` and `ball_drop` (`pid`,
    `ball`; a `ball_drop` only for a deliberate drop or throw),
    `ball_goal` (`ball`; since 0.18.0 `x`? and `y`?, the centre
    of the goal tile it scored in, 16 × tile + 8 pixels; with only one of
    them it fires no `ball_goal` that has `at`), since 0.27.0 `ball_lost`
    (`pid`, and `ball` or `arena_ball`: a carry that ends without a drop,
    as [Running quests](#running-quests) says), `flag_pickup` and
    `flag_drop` (`pid`, and `flag` or, since 0.25.0, `arena_flag`; a
    `flag_drop` for any drop the carrier's client reports, by hand or by
    its drop timer, and none for a death, a ship or team change, or
    leaving), since 0.26.0 `flag_lost` (`pid`, and `flag` or `arena_flag`:
    a carry that ends without a drop, as [Running quests](#running-quests)
    says),
    `npc_arrive` (`npc`, `at`, a place name), `npc_hp` (`npc`,
    `hp`, a fraction), `npc_death` (`npc`), `npc_phase` (`npc`, `phase`),
    `npc_state` (`npc`, `state`), `npc_move` (`npc`, `x`, `y`), since 0.24.0
    `npc_gone` (`npc`: an NPC removed without dying, as [An NPC gone without
    dying](#triggers) says), `signal` (`name`), `world` (`flag`, `set`?
    default `true`). An `npc` is the
    index a quest's spawn reported, or an NPC id; a `ball` or `flag` is the
    index its spawn reported. Ball and flag indices are one sequence for the
    whole run, counting up from 0, and like NPC indices are never reused in
    a run. Since 0.21.0 a `ball_carry`, `ball_drop` or
    `ball_goal` entry (and since 0.27.0 a `ball_lost` entry) whose `ball` is
    the index a `spawn_flag` reported does
    nothing: it fires no trigger and starts or ends no carry, as a ref not
    yet bound names nothing. It is not `bad_input`, so a host's mistake does
    not fail the run; a host reports a flag's pickup and drop as
    `flag_pickup` and `flag_drop`. Since 0.22.0 the same holds for a `ball`
    that is an index no spawn has reported yet: the entry does nothing, so
    a host reports the arena's own balls with `arena_ball`, never by a
    plain index. Since 0.23.0 the mirror holds for flags: a `flag_pickup`
    or `flag_drop` entry whose `flag` is the index a `spawn_ball` reported,
    or an index no spawn has reported yet, does nothing, and is not
    `bad_input`, so a host reports the arena's own flags with
    `arena_flag` (since 0.25.0), never by a plain index. Since 0.25.0 a
    `flag_pickup` or `flag_drop` entry, and since 0.26.0 a `flag_lost`
    entry, may give `arena_flag` (0–255), one
    of the arena's own flags by the host's id, in place of `flag`; it gives
    exactly one of the two. An `arena_flag` is always valid: no spawn's
    index is checked against it, and it is never a ball. Since 0.19.0 a
    `ball_carry`, `ball_drop` or
    `ball_goal` entry, and since 0.27.0 a `ball_lost` entry,
    may give `arena_ball` (0–255), one of the arena's own
    balls by the host's id, in place of `ball`; it gives exactly one of
    the two. Since 0.27.0 a ball entry (`ball_carry`, `ball_drop`,
    `ball_goal`, `ball_lost`) reads only its `ball` or `arena_ball`, and a
    flag entry (`flag_pickup`, `flag_drop`, `flag_lost`) only its `flag` or
    `arena_flag`: any other of those members it gives is not read, though
    its form is still checked, so `ball` -1 on a flag entry is
    `bad_input`. Before,
    a flag entry naming a spawned flag by `flag` that also gave a `ball`
    started or ended that ball's carry in place of the flag's. Since 0.20.0
    an `npc_move`, `npc_hp`, `kill` or `npc_death`
    entry, and since 0.24.0 an `npc_gone` entry, whose `npc` is an NPC id
    may give `instance` (0–2147483647), as [Several NPCs of one
    id](#triggers) says; on any other entry, or with an index, it is
    `bad_input`.
  - `ticks`: the run covers ticks 0 to `ticks`.

  Result `{ "events", "players", "world" }`. `events`, each with `tick` and
  `ev`:

  | `ev` | Members |
  |---|---|
  | `start` | `quest`, `inst` (the attempt's number, from 0), `pids`; `region` (a picked region) |
  | `join`, `leave` | `inst`, `pid`; `why` for a leave |
  | `refused` | `quest`, `pid` (or `null`), `why` (`running`, `active`, `limit`, `repeat`, `cooldown`, `requires`) |
  | `stage` | `inst`, `stage` |
  | `goal` | `inst`, `goal`, `pid` (or `null`), `count`, `met`; `hidden`, `optional` |
  | `action` | `inst`, `do` and the action's fields; `index` for what a spawn made or an `@` ref names; `size` for a group; picked regions written out |
  | `complete`, `fail` | `inst`, `quest`, `pids`; for a fail `text`, `silent` or `why` |
  | `world` | `flag`, `set` |
  | `xp`, `credits` | `pid`, `amount`, `quest`, `total` (the player's total after it) |
  | `loot` | `pid`, `quest`, `table`, `roll`, `need`, `won`, `kind` (`points`, `credits`, `item`), `amount`; `item` |
  | `item` | `pid`, `item`, `count` (negative when taken) |
  | `standing` | `pid`, `faction`, `amount`, `value` |
  | `flag` | `pid`, `flag`, `set` |
  | `grant` | `pid`, `kind` (`title`, `skin`, `banner`), `item`; `worn` when a banner is worn at once. Since 0.36.0 a title's or look's `item` is `<pack_id>:<id>` when the quest is another pack's than `pack_id` ([merged packs](#lasting-results)), and since 0.38.0 so is a banner's given by a bare key, as `<pack_id>:<key>` |
  | `record` | `pid`, `quest` (since 0.34.0: that quest's id, the quest whose action kept the time), `board`, `ms`, `best` |

  `players` gives each player's end state: `{ "pid", "level", "xp", "credits",
  "flags", "items", "standing", "titles", "looks", "banners", "wearing",
  "records", "quests" }`; `world` lists the flags set at the end.

The vectors are generated by `tools/gen_npc_vectors.py` from the checker in
`tools/npc_check.py`, and the repository's tests check they are up to date.

## Errors

`check_npc_pack` never fails as an operation: a bad pack is a valid result
that says it is invalid, so it defines no error codes. `run_npc` and
`run_quest` refuse these inputs:

- a region in the tile form that breaks one of its rules (see
  [Place references](#place-references));
- since 0.9.0, a region in the pixel form that breaks one of its rules, a
  region that is not an object, and a `regions` that is not an object (see
  the `run_npc` input's `regions`);
- a `seed` outside its range;
- a `pack_id` that is not a pack id;
- since 0.9.0, an input member of the wrong form (see the `run_npc`
  input), including the input not being an object;
- since 0.10.0, a `ticks` above 8,640,000, two players with one `pid`, a
  spawn of an NPC the pack does not have, and a script entry whose `pid`
  names no player (see the `run_npc` input's references);
- a pack that does not check valid, which since 0.9.0 includes a pack
  input of the wrong form (see the `check_npc_pack` input).

The refusal is the error `bad_input`, reported as the result
`{ "error": "bad_input" }`. What a run does with other malformed input is
not defined here.

## Security considerations

A pack is untrusted input to a zone and to a catalogue. Every list and
number in a pack file has an upper bound, so a checked file describes a
bounded amount of work: at most 32 skills of 32 steps, 1000 volleys a step,
and 40 projectiles a volley. The budget warning is advice for authors; a
zone enforces its own emit limits at run time, whatever a file says.

The inputs of `run_npc` and `run_quest` are a test harness's, not a pack's
(since 0.10.0). Of their numbers only `ticks` multiplies the work a run
does, so only it is bounded here, at 8,640,000; otherwise a run's work
grows with the size of its input. A harness may set its own lower limits on
`ticks` or on the size of an input's lists and objects, and refuse an input
beyond them as `bad_input`; an implementation that does is still
conformant.

A condition is parsed by the grammar above and never evaluated as code.
Text from a pack (names, titles, dialogue, barks) is shown to players and
goes through the zone's usual chat and name rules. Hooks run in the
server's Lua sandbox, under its budgets.

## Changes

- **0.41.0**: [merged packs](#lasting-results) for NPCs. `run_npc` gains
  `file_packs` (pack path to pack id), as `run_quest` has had since 0.36.0,
  and an NPC's dialogue keys what it names by the pack of the NPC's file:
  its `flag:` condition and `set_flag` and `clear_flag` options are bare for
  `pack_id`'s own NPCs and `<pack_id>/<flag>` for another pack's, and a bare
  faction in its `standing:` condition and `standing` option is kept under
  `<pack_id>/<faction>` of the NPC's pack. A host's attitude change by
  faction turns an NPC when it names `<pack_id>/<faction>` of the NPC's
  pack, or the bare faction for `pack_id`'s own NPCs. These specify what an
  existing engine already does. The players input's `flags` now says that
  such a pack's `<pack_id>/<flag>` is matched and changed, where it said
  nothing in the run does. New: a dialogue's `title:` condition reads
  `<pack_id>:<id>` for another pack's NPC, as that pack's quest grants it,
  and bare for `pack_id`'s own. Lasting results now says that quest ids
  (`quest:`, `start_quest`, quest states) are not keyed by pack. New vectors
  in `run-dialogue.json`: `file-packs-dialogue-flags`,
  `file-packs-dialogue-flag-passed` (a player's `<pack_id>/<flag>` passed
  in), `file-packs-dialogue-standing`, `file-packs-dialogue-titles`, and the
  refusals `file-packs-bad-pack-id` and `file-packs-not-object`. Every npc
  vector file moves to 0.41.0.
- **0.40.1**: wording in [Music](#music), with no change to what a host
  does. A listener is one whose fight loop no later music cue of the pack
  has replaced, a quest `music` action's included. A return is being back
  in the arena in a ship: entering it, or leaving the spectator ship. A
  reset or a defeat, or a player leaving or spectating, drops any loop of
  that encounter still waiting on the pace. The list of what implementations test no longer names "a late
  arrival", which no rule has. Every npc vector file moves to 0.40.1.
- **0.40.0**: [Music](#music): when a host plays an NPC's `[music]` tracks,
  and to whom. The host maps the engine's existing encounter events, with
  no new engine event. `engage` loops on the engage, `phase` entry *n* on
  entering phase *n*, and `enrage` on the soft enrage; `victory` plays once
  on the defeat (a `stop` with no `victory` track); a reset sends `stop`. A
  key with no track sends nothing, and a `stop` (with an empty `name`) goes
  only to the players the encounter has sent a fight loop it has not
  stopped or seen replaced. The audience is the players of the engage,
  plus each player whose accepted hit lands while it is engaged, among
  those holding the pack with `pack_cues`. A death keeps the music; leaving
  the arena or spectating stops it; coming back while still engaged gets
  the current loop again. Each player is sent at most one music cue for an
  encounter a tick, the last in the engine's event order, and at most two
  music cues a pack a second, the latest waiting one when the pace allows.
  The encounters of one pack share its one track. The quest `music`
  action's text now says it covers only that action. No new vectors, since
  `run_npc` does not model cues; implementations test the rules. Wording:
  a merged pack's `uses_banners` are those of whichever pack holds its one
  `server/rewards.toml`, not always the arena's pack's, in
  [merged packs](#lasting-results) and the 0.38.0 entry. Every npc vector
  file moves to 0.40.0.
- **0.39.1**: vectors for [merged packs](#lasting-results)' banner rule,
  and a wording fix: a host grants nothing for the `grant` event (not
  "row") of a `<pack_id>:<key>` that names no banner. New vectors in
  `run-quests.json`: `grant-banner-key-other-pack-title` (a `title`
  action's banner in another pack's quest), and the refusals
  `grant-banner-key-other-pack-malformed` (the key's form is still
  checked), `grant-banner-full-id-other-pack-not-used` (a full id is
  checked as before) and `grant-banner-key-file-packs-own-pack` (a file
  `file_packs` maps to `pack_id` is `pack_id`'s own). Every npc vector
  file moves to 0.39.1.
- **0.39.0**: [Merged packs](#lasting-results), finishing 0.38.0's banner
  rule. `run_quest`'s pack check no longer resolves a bare banner key in a
  quest file that `file_packs` gives another pack than `pack_id` against
  the merged pack's `uses_banners`; it checks only the key's form, as the
  engine grants it as `<pack_id>:<key>` and the host resolves it. So a key
  only that pack's own `uses_banners` cover no longer makes the run
  `bad_input`. A host resolving `<pack_id>:<key>` among that pack's
  `uses_banners` grants nothing when none of them has the key or more than
  one does. New vectors in `run-quests.json`:
  `grant-banner-key-other-pack-not-checked`,
  `grant-banner-key-own-pack-unknown`, `grant-banner-key-own-pack-ambiguous`
  and `grant-banner-key-other-pack-without-file-packs`. Every npc vector
  file moves to 0.39.0.
- **0.38.0**: [Merged packs](#lasting-results): a quest of another pack
  than the arena's that grants a banner by a bare key (`grant_banner`, or a
  `title` action's `banner`) names it `<pack_id>:<key>` in the `grant`
  event and the player's banners, as its titles and looks are named, and
  the host resolves it among that pack's own `uses_banners`. Before, it was
  resolved among the merged pack's `uses_banners`, which are those of
  whichever pack holds its one `server/rewards.toml` (a merged pack holds
  each file once), or passed on bare, so the host could not tell whose
  banner it was. The arena's own pack's quests, and a full `<banner pack>/<key>`,
  are unchanged. The `grant-by-pack` vector in `run-quests.json` now
  expects `<pack_id>:<key>`; new vectors `grant-banner-bare-key-by-pack`
  and `grant-banner-bare-key-by-pack-unresolved`. Every npc vector file
  moves to 0.38.0.
- **0.37.3**: wording: the `music` action always sends `play`, so an NPC's
  track does not loop.
- **0.37.2**: a clarification: a `[music]` id and a `music` action's `id`
  name a sound directly in the client half's `sounds/`, and a host sends the
  `music` action as [pack cues](pack-cues.md)' `CUE`, to players granted
  `pack_cues`. Nothing else changes.
- **0.37.1**: a clarification, and a vector for it: a host's
  `set_encounter_open` false locks an encounter whose file says
  `late_join = "open"` too, against a `hit` and a `damage` naming a player
  not engaged (`host-encounter-close-open-file`). Nothing changes for an
  engine that reads whether the encounter is open now.
- **0.37.0**: two [host calls](#host-calls-at-run-time) for a server
  module's `h:damage` and `npc.roll_loot` (lua-server-api).
  - `damage` (`npc`, `amount` 1 or more, `pid` optional) deals its amount
    to the body, at most 1,000,000, with no armour, part or phase
    multiplier. It is blocked as a hit is, and with a `pid` by an encounter
    locked against that player. With a `pid` it counts as that player's
    hit (threat, share, `attacked`, the kill). With none it gives no threat
    or share and raises nothing, and its kill has `killer` `null`. It is
    reported as a `hit` with `by` `host`.
  - `roll_loot` (`table`, `pid`) rolls a loot table for one player with the
    whole share, from the new stream `loot:host`, answered at once. Its
    `loot` rows have `table` in place of `npc`; a table the pack lacks is
    `unknown`.
  - `run_npc` gains both as script entries (`damage` also as a spawn's
    call) and the member `table`.
  - A spectating or dead player is `unknown` for `damage`'s `pid`, as for
    `use_skill`'s, but `roll_loot` pays them: a reward is not an action in
    play.
  - New vectors in `run-host.json`: `damage-with-pid`,
    `damage-without-pid`, `damage-blocked`, `damage-shield-and-phase`,
    `damage-social-and-hit`, `damage-hit-reaction`,
    `damage-without-pid-kill-rewards`, `damage-refused`, `damage-spawn-call`,
    `damage-spawn-call-amount-zero`, `damage-amount-zero`,
    `damage-no-amount`, `roll-loot`, `roll-loot-generous`,
    `roll-loot-dead-or-spectating`, `roll-loot-off-and-unknown` and
    `roll-loot-no-pid`. Every npc vector file moves to 0.37.0.
- **0.36.0**: [Merged packs](#lasting-results). New: a quest of another
  pack than the arena's names the titles and looks it grants as
  `<pack_id>:<id>`, in the `grant` event and the player's titles and looks,
  and its `title:` condition reads them so; the arena's own pack's stay
  bare, and a banner is passed as it resolves. So a server running several
  NPC packs in one arena gives the granting quest's pack's title or look.
  Specified here, already the engine's behaviour for a merged pack: such a
  quest's flags and `npc_attitude` factions are `<pack_id>/<name>`, and a
  bare faction's standing is kept under its own pack. `run_quest` gains
  `file_packs` (pack path to pack id). New vectors `grant-by-pack` in
  `run-quests.json`, and `file-packs-flags`, `file-packs-standing`,
  `file-packs-npc-attitude`, `file-packs-bad-pack-id` and
  `file-packs-not-object` in `run-quest-zone.json`. Every npc vector file
  moves to 0.36.0.
- **0.35.0**: [Spectators at run time](#spectators-at-run-time): the NPC
  engine's players can spectate, as the quest engine's can since 0.27.0.
  `run_npc` gains a `ship_change` script entry (`pid`, `ship` 1–9), and a
  starting ship stays 1–8 in both ops. A spectator has ship 9, which a
  dialogue `ship` condition reads, and the engine treats them as a dead
  player until they change to a ship: dropped from every NPC's threat and
  never targeted; a `hit` or `open` from them does nothing, unreported; a
  `use_skill` naming them is `unknown`; a conversation already held goes
  on. New vectors `spectator-not-targeted`, `spectator-threat-dropped`,
  `spectator-retarget-same-tick`, `spectator-encounter-not-engaged`,
  `spectator-hit-ignored`, `spectator-use-skill-unknown`,
  `spectator-ship-change-bad-ship`, `spectator-ship-change-no-ship` and
  `spectator-starting-ship-nine` in `run-host.json`, and
  `dialogue-ship-change` in `run-dialogue.json`.
  Every npc vector file moves to 0.35.0.

- **0.34.0**: `run_quest`'s `record` event names the quest whose action kept
  the time (`quest`), as `xp`, `credits` and `loot` do. Boards stay shared,
  as [Lasting results](#lasting-results) says: one best time per player on
  each named board, whichever quest or pack keeps it; `quest` only says
  which quest's action kept this time. [Spawning](#spawning) now says
  outright that the `x,y` point rule holds for every parameter value,
  whoever gives it (a spawn, a spawner, a `summon`, the script API or the
  host); the rule is unchanged. Every npc vector file moves to 0.34.0.
- **0.33.0**: every point from `run_npc`'s input is on the map: a spawn
  parameter's point `x,y` off the map (a number below 0 or above 16383)
  names no point, as a malformed one does (see [Spawning](#spawning)), and
  a spawn's `at` off the map is `bad_input`. So no implementation's
  position arithmetic meets a huge coordinate. Every npc vector file moves
  to 0.33.0.
- **0.32.2**: a `point` setting value that is not two whole numbers from
  0 to 16383 (the map's pixels), or a `path` value with any point that is
  not, is not used: the field is as if not given (see
  [setting references](#setting-references)). New negative vectors in
  `run-settings.json`; every npc vector file moves to 0.32.2.
- **0.32.1**: [setting references](#setting-references) say how a place
  field's `region`, `point` and `path` setting values reach the engine: a
  region's name, and the centres of the arena's tiles in map pixels
  (`16 × t + 8`), as the module API gives them; `run_npc`'s `values` takes
  them in that form. New vectors in `run-settings.json`; every npc vector
  file moves to 0.32.1.
- **0.32.0**: [host calls](#host-calls-at-run-time) made with a spawn, for
  lua-server-api's handle actions in the run that spawned the NPC: they
  take effect right after the NPC is made, before its first update, and a
  spawn not made drops them. In `run_npc` they are a spawn's new `calls`.
  A parameter's value with a comma is a point only as exactly two whole
  numbers `x,y`; any other names no point, where one with too many parts
  or a part not a number made the run fail. A module spawner's `number`
  is at most 2147483647. Every npc vector file moves to 0.32.0.
- **0.31.0**: module spawners, the last of the
  [host calls](#host-calls-at-run-time). `spawner_add` starts a spawner
  that follows a pack spawner's rules and ranges, drawing from its own
  stream `spawn:m<n>` and running after the pack's; `spawner_stop` ends it
  and leaves its NPCs. Refusals, in order: `unknown` (an NPC, an area or a
  parameter), `busy` (a number running) and a new code, `limit` (32
  running). A spawner call's `call_refused` has `number` in place of
  `npc`. New `run_npc` script entries `spawner_add` and `spawner_stop`, and
  `run-host.json` cases for each. Every npc vector file moves to 0.31.0.
- **0.30.0**: two more [host calls](#host-calls-at-run-time). `use_skill` puts
  a skill first for the main slot: refused in order as `unknown` (skill, then
  `pid`) or `busy`, it starts on the tick after the slot frees, once its
  cooldown is over and it has a target, after the background skills start,
  ignoring `when`, range, the gap and the phase's list; its optional `pid` is
  the target of all its selectors but `self` and `charge`, its move steps
  included. `move_to` replaces the movement with a move to a point clamped to
  the map, and holds there until another `move_to`, a transition, a reset or a
  death; home does not move, so the leash applies. A new refusal, `busy`
  (`use_skill` in `return` or `flee` or after a hard enrage, `move_to` in
  `return`), and a new event, `arrive`. Skill choice names the `pid` as a
  target. New `run_npc` script entries `use_skill` and `move_to`, and
  `run-host.json` cases for each. Every npc vector file moves to 0.30.0.
- **0.29.0**: [Host calls at run time](#host-calls-at-run-time), the first of
  the calls a server module makes through an NPC handle. They take effect at
  the start of the next tick the engine runs, in order, are refused as `dead`
  for an NPC not alive, and are reported, when refused, as a `call_refused`
  event. This version has `set_state` (a taken transition, `why` `"host"`),
  `say` (a local `say`) and `set_encounter_open` (late join, until a reset or
  a defeat). The `encounter` event gains `late_join`, given only when a host
  call sets it, so earlier vectors are unchanged. A host follows each NPC's
  state and phase from the `spawn`, `state` and `phase` events. New `run_npc`
  script entries `set_state`, `say` and `set_encounter_open`, and
  `run-host.json` cases for each. Every npc vector file moves to 0.29.0.
- **0.28.0**: [Lasting results](#lasting-results): player flags and quest
  states are kept per pack, as standing is. A bare name or id in a pack's
  files is its own pack's, and nothing in a pack's data files reads or
  changes another pack's, so same-named flags or quests of two packs never
  collide; a server module still reaches another pack's by its full name,
  as the module API says. In
  `run_npc` and `run_quest` a player's `flags` and `quests` may hold other
  packs' entries as `<pack_id>/<name>`. New `run-quest-zone.json` cases
  `flags-by-pack` and `quests-by-pack`. Every npc vector file moves to
  0.28.0.
- **0.27.2**: Wording only; no behaviour changes. [Lasting
  results](#lasting-results) says an NPC pack installed from a feature
  bundle has the bundle's `id` as its pack id, at every version.
- **0.27.1**: Wording only; no behaviour changes. A `ship` names 1
  (Warbird) to 8 (Shark), one more than the game's 0–7, and 9 the
  spectator ship. A starting ship is never 9: a player already spectating
  needs a `ship_change` to 9. Party picking reads the spectator frequency,
  and a host reports spectating with both changes. A stray member a ball
  or flag entry does not read still has its form checked. New vectors in
  `run-quests`: a `flag_lost` with a stray `ball`
  ends only the flag's carry; a `ball_lost` with a stray `flag` ends only
  the ball's; a `ship_change` trigger with no `ship` fires on a change to
  9; a stray `ball` of -1 on a flag entry is `bad_input`; a starting
  `ship` of 9 is `bad_input`. Every npc vector file moves to 0.27.1.
- **0.27.0**: A new `run_quest` entry, `ball_lost` (`pid`, and `ball` or
  `arena_ball`), ends a ball's carry without a drop and fires no trigger,
  as `flag_lost` does for a flag: for a ball game ended, a ball count
  lowered, or a ball the zone moves ([Running quests](#running-quests)).
  A `ship_change` entry's `ship` may be 9, the spectator ship: a host
  reports a player going into spectator mode that way, which ends their
  carry, and their `ship` reads 9. A ball entry reads only its `ball`
  or `arena_ball`, and a flag entry only its `flag` or `arena_flag`:
  before, a flag entry naming a spawned flag by `flag` that also gave a
  `ball` moved that ball's carry in place of the flag's. Earlier vector
  that changes: the
  refusal of a `ship_change` `ship` of the wrong form now gives 10, since
  9 is accepted. New vectors in `run-quests` and `run-quest-parts`:
  `ball_lost` meets no `ball_drop` or `ball_goal` goal (arena and spawned
  ball), even inside `at`; ends a `ball_carry`-with-`to` carry, also when
  it names another pilot; leaves an arena flag of the same id carried;
  does nothing on a flag's index or an unreported one; is among the
  losses for `to`, `sustain` and `carried`; bad input: no `pid`, both or
  neither of `ball` and `arena_ball`, `arena_ball` 256; a `ship_change`
  to 9 ends a carry and reads as `ship` 9; a stray `ball` on a
  `flag_pickup` and on a `flag_drop` of a spawned flag is ignored. Every
  npc vector file moves to 0.27.0.
- **0.26.0**: `carried` counts the seconds of an attempt in which the
  player carried at least one ball or flag, however many: before, a run
  counted one per ball or flag each tick, so a player with two counted two
  seconds a second. A new `run_quest` entry, `flag_lost` (`pid`, and
  `flag` or `arena_flag`), ends a flag's carry without a drop and fires no
  trigger, for a flag game reset, a game won, or a flag another module
  takes back ([Running quests](#running-quests)). Said outright: a
  `flag_drop` is any drop the carrier's client reports, by hand or by its
  drop timer; an `npc_gone` without `instance` on an id read as one NPC
  leaves it dead only until an `npc_move` or an `npc_hp` above 0 brings it
  back. Vectors in `run-quests` and `run-quest-parts`: `flag_lost`; an
  arena ball and an arena flag of one id; `sustain`, `carried` and the
  four losses with an arena flag; `carried` with two flags at once; and
  `gone-unknown-id-does-nothing` now reports the smuggler's position
  before the entries it shows do nothing. Every npc vector file moves to
  0.26.0.
- **0.25.0**: Quests follow the arena's own flags again. Since 0.23.0 a
  `run_quest` `flag_pickup` or `flag_drop` entry counted only for a flag a
  `spawn_flag` reported, and nothing named one of the arena's own flags,
  so a host could not report a game flag's pickup or drop at all. Such an
  entry may now give `arena_flag` (0–255, the host's id for the flag) in
  place of `flag`, as `arena_ball` (0.19.0) does for balls. It is always
  valid. A `flag_pickup` or `flag_drop` with no `flag` fires for it, and
  its carrier counts for `ball_carry` with `to`, `sustain` and `carried`,
  as a spawned flag's does; a `flag` ref never names it. Both keys in one
  entry, neither, or an `arena_flag` outside 0–255 is `bad_input`. No
  earlier vector changes. New `run-quests` vectors: an arena flag picked
  up, dropped in and out of `at`, beside a spawned ball, against a `@ref`
  of the same index, carried into `to`, dropped before it, its carrier's
  death, and no `ball_carry` without `to`; plus the refusals. Every npc
  vector file moves to 0.25.0.
- **0.24.1**: [An NPC gone without dying](#triggers) says outright that an
  `npc_gone` without `instance` resets an id that several NPCs share for
  the ones still there too, so a host with several NPCs of one id SHOULD
  give `instance`. The 0.24.0 entry below now lists every `bad_input`
  `npc_gone` has. New `run-quests` vectors: `npc_gone` on an id the pack
  does not have (`negative`), revival by an `npc_hp` above 0 after it, and
  a `kill` naming a gone instance or plain id. Every npc vector file moves
  to 0.24.1.
- **0.24.0**: A `run_quest` script entry `npc_gone` (`npc`, `instance`?):
  an NPC removed without dying, for a despawn or an NPC refused at its
  spawn ([An NPC gone without dying](#triggers)). With `instance` the
  instance leaves the living with no death counted: its health is no longer
  read, it is no centre for `near`, and a later `npc_move` or `npc_hp`
  above 0 brings it back afresh. Without `instance` it clears a plain id's
  health and position and leaves it dead, counting no death. Naming a quest
  spawn's index, or an id the pack does not have, it does nothing, and it
  is `bad_input` only as any entry is: without `npc`, with a malformed
  `instance`, or with `instance` and an index. Vectors in
  `run-quests`; every npc vector file moves to 0.24.0.
- **0.23.0**: A `run_quest` `flag_pickup` or `flag_drop` entry whose
  `flag` is the index a `spawn_ball` reported, or an index no spawn has
  reported yet, does nothing: it fires no trigger and starts or ends no
  carry, as a ball entry naming a flag's index has since 0.21.0 and one
  naming an unspawned index since 0.22.0. Before, the reference runner
  made the player that ball's carrier, or ended their carry, and fired
  the flag triggers. It is not `bad_input`. New vectors in `run-quests`;
  every npc vector file moves to 0.23.0.

- **0.22.2**: A new vector only; no behaviour changes. `ball-then-flag-index`
  in `run-quests` checks that ball and flag indices are one sequence for
  the run: a quest that spawns a ball and then a flag gets 0 and 1.

- **0.22.1**: Wording only; no behaviour changes. By the trigger table, a
  pointer to the arena's own balls (`arena_ball`) firing the ball triggers
  that have no `ball`; ball and flag indices are one run-wide sequence and,
  like NPC indices, never reused in a run; and the 0.22.0 entry says why
  `ball-drop-start` uses `arena_ball` (nothing in that run spawned a ball).

- **0.22.0**: A `run_quest` `ball_carry`, `ball_drop` or `ball_goal` entry
  whose `ball` is an index no spawn has reported yet does nothing, as one
  naming a flag's index has since 0.21.0. Before, it started or ended no
  carry but still fired the ball triggers that have no `ball`. It is not
  `bad_input`. A host reports the arena's own balls with `arena_ball`
  (since 0.19.0); one that reported them by a plain index no longer fires
  triggers with them. The vector `ball-drop-start` now reports its drops
  with `arena_ball`, since nothing in that run has spawned a ball (ball
  indices are run-wide). New vectors in `run-quests`; every npc vector
  file moves to 0.22.0.

- **0.21.0**: A `run_quest` `ball_carry`, `ball_drop` or `ball_goal` entry
  whose `ball` is the index a `spawn_flag` reported does nothing: it fires
  no trigger and starts or ends no carry. Before, the reference runner read
  it as the flag's pickup, drop or goal and fired the ball triggers. It is
  not `bad_input`. New vectors in `run-quests`; every npc vector file moves
  to 0.21.0.

- **0.20.2**: Said outright, with no behaviour change: a `ball_carry` with
  `to` whose `ball` is absent or is the flag's ref, its `sustain`, and
  `carried` count the carrier of a flag a quest spawned, as well as a
  ball's; the ball triggers without `to` never fire for a flag: a
  `flag_pickup` does not fire a `ball_carry` without `to`, nor a
  `flag_drop` a `ball_drop`. New vectors in `run-quests`.

- **0.20.1**: Wording only; no behaviour changes. In [Several NPCs of one
  id](#triggers), `choice` is among the entries that take no `instance`,
  and an `npc_move` that brings an instance back gives it its own position.

- **0.20.0**: [Several NPCs of one id](#triggers). The page says what a run
  reads when a pack NPC id has several NPCs at once and the host does not
  tell them apart: one NPC, the one last reported, with a host advised to
  send a move before each death. A `run_quest` `npc_move`, `npc_hp`,
  `kill` or `npc_death` entry naming an NPC id may now give `instance`:
  the run keeps each instance apart, an `npc_hp` trigger reads the lowest
  health among the living ones, a `near` is near any living one, each
  instance's death counts once, and an instance brought back starts
  afresh. A host gives `instance` on every `npc_move`, `npc_hp`, `kill`
  and `npc_death` entry naming an id or on none; mixed, the first entry
  with it ends the reading as one NPC. New vectors in `run-quests`.
- **0.19.0**: Quests follow the arena's own balls. A `run_quest`
  `ball_carry`, `ball_drop` or `ball_goal` entry may give `arena_ball`
  (0–255, the host's id for the ball) in place of `ball`. An arena ball's
  carrier counts for `ball_carry` with `to`, `sustain` and `carried`, as
  a spawned ball's does. Before, only balls a quest spawned were followed,
  so a quest could not ask for an arena ball carried somewhere. A `ball`
  ref never names an arena ball. Both keys in one entry, neither, or an
  `arena_ball` outside 0–255 is `bad_input`. No earlier vector changes. New
  vectors: in `run-quests`, an arena ball carried into `to`, without `to`,
  dropped before it, and one whose id equals a spawned ball's index
  against a `@ref`, plus the refusals; in `run-quest-parts`, a sustained
  carry and `carried` with an arena ball. Said outright: `ball_drop`, like
  `flag_drop`, is only a deliberate drop or throw; a carrier's death, ship
  or team change, or leaving the arena is none, and a host reports none of
  them as `ball_drop`, nor, for a flag, as `flag_drop`. Those four now end
  the carry of a ball or flag (a ball spawned or an arena one): before,
  the player stayed its carrier, so `carried`, `sustain` and `ball_carry`
  with `to` went on counting. And a `ball_carry`
  with `to` whose `ball` ref is not yet bound counts no ball; before, it
  counted every ball. New vectors: a `ball_drop` goal not met by any of
  the four, for both kinds of ball (`run-quests`); for each of the four
  and both kinds, `ball_carry` with `to`, a `sustain` and `carried` no
  longer counting, and `carried` no longer counting a flag
  (`run-quest-parts`); and an arena ball reaching `to` before `@b` spawns
  (`run-quests`).
- **0.18.1**: A `ball_goal` entry's `x`? and `y`? are the centre of the
  goal tile, 16 × tile + 8 pixels, which narrows what a host may report:
  0.18.0 said only where it scored. An entry with only one of them fires
  no `ball_goal` with `at`. Matching is unchanged. No earlier vector
  changes, but for one description that no longer says the `x` form is
  new. New vectors in `run-quests`: a `ball_drop` of another ball than its
  `ball` names does not fire it; an event's `@<ref>` picked region as a
  `ball_drop`'s `at`, inside and outside it; and a `ball_goal` entry with
  only `x`.
- **0.18.0**: A `ball_drop` trigger, a goal or a start: a participant drops
  or throws a ball, with an optional `ball` ref and `at` area, matched on
  the dropper's position as `flag_drop`'s is. `ball_goal` takes an optional
  `at`, matched on where the ball scores, which the host gives as the
  `run_quest` `ball_goal` entry's optional `x` and `y` (pixels); an entry
  without them never fires a `ball_goal` with `at`. Wording: a spectating
  starter takes part alone. Earlier vectors that change: the every-form
  check case, which now has a `ball_drop` rule, and the refusal of an
  unknown `on`, whose message lists `ball_drop`. New vectors: the
  checker accepts `ball_drop` with and without `at` and `ball_goal` with
  `at`, and refuses an `at` naming no area; in `run-quests`, a drop and a
  goal inside and outside `at`, a goal without a position, `ball_drop` as a
  start, a `ball_goal`'s `x` as text, and a `spec_freq` of -1 and as text.
- **0.17.0**: A `run_quest` script entry `freq_change` (`pid`, `freq`), the
  host's report that a player's frequency changed: a team change or going
  into spectator mode. `party` picks the starter's teammates on the
  frequency each has now, where before only the one given on entering
  counted, so a player who changed team was matched on the old one. The
  party is still chosen at the start: a later `freq_change` neither removes
  nor adds anyone. It is not a trigger. Its `freq` is a whole number from 0
  to 9999; any other is `bad_input`. A spectator is never a party mate: a
  new `run_quest` input `spec_freq` (default 8025, a whole number from 0 to
  9999, else `bad_input`) names the arena's spectator frequency, and a
  starter on it has no party, while players on it are not picked. Before,
  spectators on the starter's frequency were picked as a team. No earlier
  vector changes. New vectors in `run-quests`: a party start after a
  teammate left the starter's frequency, and after another player joined
  it; members who change frequency mid-attempt stay, and no one is added; a
  spectating starter with spectators in range, on the default `spec_freq`
  and on one given, and 8025 as a team when `spec_freq` is another; a
  `freq_change` without its `freq`, with text, with -1 and with 10000; and
  a `spec_freq` of 10000.
- **0.16.0**: NPCs fly as ships by default ([Flight](#flight)): they turn at
  their ship's rotation speed, accelerate and brake with its thrust, and
  keep momentum, from the arena's ship settings (`run_npc` takes them as
  `ship_settings`), capped by `stats.turn` and `stats.speed`. `flight =
  "drone"`, on the NPC or a state, keeps the instant movement, facing its
  move only while still moving as before, but a drone also fires from the
  nose and waits for the aim arc like a ship. Every projectile leaves the nose along the facing; a volley waits until the
  facing is within the new `aim_arc_deg` (default 10) of its aim, and an
  untargeted angle, spiral or sweep turns the NPC instead of the shots. A
  volley aims at the first player its selector gives; `aim = "lead"` leads
  them. Telegraph `angle_deg` is clockwise from the facing. A damaging hit
  raises the new `hit` event and, with no transition taken, the state's
  reaction (`hit`: `turn`, `evade`, `flinch`, `none`; `evade = "jink"`).
  `chase` takes `strafe`. `pos` samples report `rot`, `vx` and `vy`.
  Existing packs stay valid and change only in how they fly and fire, so
  their replays change; the vectors from before 0.16.0 now set `flight =
  "drone"`, and `run-flight.json` covers the new behaviour.

- **0.15.0**: The whitespace around the [size](#actions) operator is ASCII
  space and tab only, and so is before and after the whole value: anything
  else is `bad_size`. Before, any whitespace was allowed, so a size with,
  say, a no-break space around the `+`, or a trailing newline or carriage
  return, was accepted. New vector in `errors`:
  `quest-size-non-ascii-whitespace`. The npc vector files now name 0.15.0.
- **0.14.0**: [Actions](#actions) say what the world actions name and do.
  `bricks` and `clear_bricks` name a path place, checked as `npc_path`'s
  `path` is (`place_kind`, `unknown_place`). Bricks belong to the attempt that
  dropped them: a repeated `bricks` while that attempt keeps them does
  nothing, and they go at its `clear_bricks` or its end, never another
  attempt's. An `lvz` action's `show` and `hide` and a `spawn_ball`'s `lvz`
  are LVZ object numbers, 0–32767, and a `sound` `id` is a sound number,
  1–255, sent as a chat sound byte: each is decimal text in ASCII digits with
  no sign, space or leading zero, and anything else is the new code
  `bad_number`. `music` names a track of the client half; a host with no cue
  message logs it. A `spawn_flag` in an arena with no flag game places
  nothing, and its `ref` names no flag. The engine reports every action as an
  `action` event whatever the host then does. Packs that named LVZ objects or
  sounds, or whose bricks name a place of another kind, are now refused. A
  `size`'s number is read without its leading zeros, however many, and one
  above 16 is `bad_size` however long it is. The example quests use numbers,
  and the place `vault_door`. New vectors in `errors`: `quest-lvz-name`,
  `quest-lvz-over`, `quest-lvz-sign`, `quest-lvz-leading-zero`,
  `quest-lvz-integer`, `quest-lvz-plus`, `quest-lvz-space`,
  `quest-lvz-non-ascii`, `quest-lvz-long`, `quest-ball-lvz-name`,
  `quest-sound-name`, `quest-sound-zero`, `quest-sound-over`,
  `quest-sound-newline`, `quest-sound-empty`, `quest-bricks-circle`,
  `quest-clear-bricks-circle` and `quest-size-long`; in `run-quests`,
  `size-leading-zeros`.
- **0.13.0**: [An NPC named by its id](#triggers) is dead after a `kill` or
  `npc_death` naming it: a second one does nothing, as for a spawn already
  dead, until an `npc_move` or an `npc_hp` above 0 naming it brings it back;
  an `npc_hp` of 0 leaves it dead. Deaths and revivals apply in input order,
  within a tick too. Before, every death of an id counted, so a host that sent
  an `npc_death` after a `kill` fired the id's `npc_death` triggers twice.
  Only a `kill` entry is also a death, whatever other members an entry
  carries; the vector `only-a-kill-is-a-death` checks it. No earlier vector's
  expected output changes. New vectors in `run-quests`:
  `id-kill-then-death-is-one-death`, `id-hp-0-does-not-bring-it-back`,
  `id-move-brings-it-back`, `id-hp-brings-it-back`, `id-hp-0-is-not-a-death`,
  `other-id-death-is-never-a-second-death`, `id-kill-leaves-the-position`,
  `id-revival-then-kill-in-one-tick`, `id-death-then-revival-in-one-tick` and
  `only-a-kill-is-a-death`.
- **0.12.0**: [An NPC named by its id](#triggers) is the NPC the host reports
  by that id. A `near` naming an id centres on its last `npc_move` report, has
  no centre before one, and never centres on a quest spawn, which a `near`
  names only by `@<ref>`. An `npc_hp` naming an id sets that id's kept health
  (from 1, apart from a spawn's) and reaches `npc_hp` triggers; it gives no
  position, and a `kill` or `npc_death` by id changes neither. A [`kill` is
  also the NPC's death](#lasting-results) as one event that `npc_death`
  triggers match too, so a stage's rules and goals on the death and on the
  kill all see it, unless a rule's stage change comes first, and the death
  credits and starts as an `npc_death` entry would; a later `npc_death` or
  `kill` on it does nothing, and an `npc_death` credits no one. [When an NPC
  arrives](#triggers) at a point is said: exactly, when moved as in
  [Moving](#time-and-numbers), and otherwise as the host decides, within 32
  pixels recommended. Before, the spec said nothing of a `near` by id or of an
  arrival's distance, the reference model ignored `npc_move` and `npc_hp`
  entries naming an id, and a `kill` reached no `npc_death` trigger. No
  earlier vector changes. New vectors in `run-quests`: `near-by-id-no-report`,
  `near-by-id-after-report`, `near-by-id-re-centres`,
  `near-by-id-not-a-quest-spawn`, `near-by-id-hp-gives-no-position`,
  `near-by-id-after-death`, `npc-hp-by-id-crosses-below`,
  `npc-hp-by-id-is-kept`, `npc-hp-by-id-kept-through-death`,
  `npc-hp-by-id-not-reset-by-death`, `npc-hp-by-id-apart-from-a-spawn`,
  `kill-is-also-a-death`, `kill-then-death-is-one-death`,
  `kill-ending-a-stage-still-fires-death-rule`,
  `death-goal-ending-a-stage-still-credits-the-kill`,
  `death-rule-stage-change-skips-the-kill-goal`,
  `kill-rule-stage-change-skips-a-later-death-rule`,
  `kill-starts-a-death-quest-for-everyone` and
  `death-then-kill-gives-no-credit`.
- **0.11.0**: A quest's NPC is kept while it is alive, whether or not its
  attempt has ended, and forgotten once it is despawned or dead and its
  attempt has ended ([Lasting results](#lasting-results)). `run_quest` forgets
  it at the end of the tick in which both first hold, and an entry naming a
  forgotten index does nothing, as one naming an index not yet made does. A
  second `npc_death` or `kill` on an NPC already dead does nothing, and a host
  sends `npc_death` when an NPC's health reaches 0. Before, the reference
  model kept every NPC a quest spawned for the run, and an engine had no rule
  for when it could forget one. No earlier vector changes. New vectors in
  `run-quests`: `leftover-npc-kill-counts` (a kill on a raider still alive
  after its escort completed counts toward another quest's goal),
  `forgotten-npc-hp-does-nothing` (an `npc_hp` on that raider once it is dead
  does nothing), `despawned-npc-forgotten` (nor does a kill once escort
  despawned it by `@ref` and completed), `dead-npc-known-while-attempt-runs`
  (`npc_hp:@ref` reads a dead NPC's last health, 0.5, not 0, while its attempt
  runs), `forgotten-at-end-of-tick` (an `npc_hp` in the tick of the kill still
  applies) and `second-death-does-nothing` (a second kill on a dead NPC whose
  attempt runs counts toward nothing).
- **0.10.0**: The run inputs' remaining members have forms, and references are
  defined. `run_npc` and `run_quest` refuse with `bad_input` a `ticks` above
  8,640,000 (one day of ticks), two players with one `pid`, a script entry
  whose `pid` names no player, a player member, script member or spawn
  `params` (an object of text) or `group` of the wrong form, and (`run_npc`) a
  spawn of an NPC the pack does not have. An entry whose `do` or `ev` lists
  `npc`, naming an index the run has not made yet, does nothing, and a
  `run_quest` `hp` is a fraction from 0 to 1, read to the nearest millionth:
  an `npc_hp` entry whose `hp` is above 1 (a percentage, say), accepted
  before, is now refused. A player's `present`, never part of the input, is
  not read: a player starts present. `damage` and `amount` stay whole numbers
  of either sign, so a negative one keeps its meaning. A whole number written
  `-0`, or out of the 64-bit range, is not defined here, and an implementation
  may refuse it. [Security considerations](#security-considerations) now
  separate a pack's bounds from a run input's, and let a harness set lower
  limits of its own. 0.9.0 also made `ticks` required for `run_npc`, which its
  entry did not say; and a `null` `reserved_ships` or `npc_emit_budget` is
  `wrong_type`, as it was. No earlier vector changes. New vectors: in
  `errors`, problems in every input group at once, in order; in `run-numbers`,
  each new `run_npc` refusal, a hit on an NPC not yet made, a death whose
  `npc` its `do` does not list, and `values`, `zone` and `banner_packs` given
  as null; in `run-quests`, each new `run_quest` refusal, a non-boolean `set`,
  a `kill` on an NPC not yet made, which a quest that starts on any kill does
  not take, a `kill` naming an id the pack does not have, which it does, and a
  `leave_arena` whose `npc` its `ev` does not list.
- **0.9.0**: A pixel-form region `{ "x", "y", "w", "h" }` has limits: exactly
  those members, each a whole number written as an integer, at least 1 × 1,
  and on the map. Before, it had no limits, and a rectangle 0 pixels wide had
  no defined result. The operations' inputs now have defined forms, apart from
  the members the runs' inputs leave undefined, where before a wrong one could
  crash an implementation: `check_npc_pack` reports a `regions`, `settings`
  (with each entry's `key`, `type`, `min` and `max`), `files`, file,
  `reserved_ships`, `npc_emit_budget` or `banner_packs` of the wrong form as
  `wrong_type` or `missing_field`, and goes on without it; before, a number or
  a boolean `regions` crashed it and text matched names by substring.
  `check_npc_pack` reads only a region's name. `run_npc` and `run_quest`
  refuse with `bad_input` a pixel form that breaks its limits, a region or
  `regions` that is not an object, a pack input the check reports, and a
  `values`, `scripts`, `world`, `zone`, `players`, `spawns`, `script`,
  `ticks`, `sample_every` or `clock` of the wrong form, including a script
  entry without the members its `do` or `ev` lists. An optional member of a
  script entry given as `null` is as if absent. `run_quest` needs `ticks`, as
  its input always said. No earlier vector changes. New vectors: in `errors`,
  each `check_npc_pack` input of the wrong form; in `run-numbers`, each
  pixel-form refusal, the whole map as one pixel rectangle, a null region
  hidden by a pack place, one `run_npc` refusal per input, and script members
  given as null run as if absent; in `run-quests`, one `run_quest` refusal per
  input, and a `world` entry with `set` null.
- **0.8.0**: [Errors](#errors): `run_npc` and `run_quest` refuse a tile-form
  region that breaks its rules, a `seed` out of range, a bad `pack_id` and a
  pack that does not check valid, with the error `bad_input`, reported as the
  result `{ "error": "bad_input" }`. Before, such input was only "not valid"
  and no result was defined. `check_npc_pack` still defines no error codes.
  New vectors: the tile form's limits in `run-numbers` (each refusal, and
  1024 rectangles accepted), and `regions-object-form` in `warnings`.
- **0.7.0**: A map region is a set of tiles, any shape: a point is inside it
  when its tile is one of the region's, and its bounding box and centre are
  those of the box around its tiles. The `run_npc` and `run_quest` inputs'
  `regions` take a tile form, `{ "tiles": [[tx, ty, tw, th], ...] }`, beside
  the pixel form, which keeps its meaning, so earlier vectors are
  unchanged; `check_npc_pack` also takes that object for its region names.
  New vectors: `region-l-shape-wander`, `region-hole-leash`,
  `region-hole-spawner` and `region-l-shape-enter-leave`.
- **0.6.1**: The `run_npc` input's `scripts` names the failing answer
  `{ "error": "failed" | "timeout" }` and where it may appear. No change in
  behaviour: [Script hooks at run time](#script-hooks-at-run-time) already
  defined it.

- **0.6.0**: What a server's host calls and failing scripts do.
  [Damage](#damage): a hit with negative damage is refused, damage above
  1,000,000 is clamped, and the host's heal and reset are defined, with
  the `reset` event; player positions are clamped to the map.
  [Zone limits](#zone-limits) and [spawners](#spawners-at-run-time): a
  spawner logs `spawn_refused` once until one of its spawns succeeds.
  [Script hooks](#script-hooks-at-run-time): a behaviour's points are
  clamped to the map, a pattern's rotations wrap and its offsets are
  clamped to ±4096, and a failed or timed-out call logs `script_error`.
  `run_npc` gains the `heal` and `reset` entries and failing answers, and
  clamps its players' tracks (and so `run_quest`'s, whose players are as
  for `run_npc`); an index is never reused. Vectors in `run-host`.

- **0.5.0**: [Stages](#stages) adds `sustain` to `near`, `hold` and
  `ball_carry` goals with `to`. [Running quests](#running-quests) defines
  how streaks count and reset. For `hold`, the streak starts on the tick
  when hold progress reaches `seconds × 100`.

- **0.4.0**: [Conditions](#conditions): `not` and `(` may nest at most 64
  levels deep; anything deeper is `bad_condition`. The reference checkers
  now reject a trailing newline in every whole-text name, id and number
  check, as the page has always meant.

- **0.3.1**: [Pack layout](#pack-layout) names the data-only pack, one
  with no module, and what it may not use. No change in behaviour: the
  checks it relies on were already there.

- **0.3.0**: [Quest files](#quest-files): quests and world events, with
  stages, rules, goals, triggers, quest conditions, actions and lasting
  results; [banner references](#banner-references) for `title` and
  `grant_banner`, with `banner_pack_not_used`, `unknown_banner_pack`,
  `unknown_banner_key`, `unknown_banner` and `ambiguous_banner`;
  [running quests](#running-quests) and `run_quest`. `check_npc_pack` reads
  quest files and `banner_packs`, and reports `quests`; `bad_size` and
  `bad_banner`, `stage_loop`, and `duplicate_id` for a ref bound twice.
  `bad_condition` says what is wrong. `needs_hooks` names the file, since
  quests have hooks too. Lasting results are zone-wide: standing under
  `<pack_id>/<faction>` (dialogue's `standing` too, with `pack_id` in
  `run_npc`), one XP total, levels without perks, credits and items in the
  ledger, personal loot; what lasts between sessions. At most 8 stages in
  one tick per attempt.
  The script hooks text says how a script pattern is called per target and
  emitter, that move lists are in order of `tick`, and how budget drops cut
  `at`.
- **0.2.0**: [The engine at run time](#the-engine-at-run-time) and
  `run_npc`: ticks and whole-number arithmetic, the 40 rotations, seeded
  random streams, behaviours, transitions, threat, damage, skill choice,
  emits, phases, enrage, scaling, encounters, spawners, dialogue, XP and
  loot; script hooks; emit budgets and the zone's NPC limits.
- **0.1.0**: First version: the NPC file, loot tables, places, pack
  rewards, spawners, the standard settings, and `check_npc_pack`.
