---
id: npc
title: NPC packs
version: 0.1.0
status: draft
ops: [check_npc_pack]
errors: []
---

# NPC packs

An **NPC** is a computer-flown ship that a zone puts in an arena: a swarm
drone, an elite guard, a quest-giver at the docks, a convoy to escort, or a
boss with phases. An **NPC pack** describes NPCs as data, in TOML files that
a server's NPC engine reads, so a zone can add them without writing engine
code. A pack can also hold loot tables, named places, the rewards it can
give, and spawners.

This page defines those files and the checks a server, a catalogue and an
author's tool apply to them (`check_npc_pack`). What the engine does with a
checked file (how NPCs move, choose skills, take damage and reward players)
is the subject of later versions of this page. Quests and world events, the
script API for NPCs, and how a feature bundle carries an NPC pack are on
their own pages or in later versions. The HUD messages that show NPCs to
players are on the [game HUD](game-hud.md) page.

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
server/scripts/*.lua         hooks, for NPCs that name them
```

Only files whose paths have exactly this form are checked: a `.npc.toml`
file directly in `server/npcs/`, a `.toml` file directly in `server/loot/`,
and the three named files. Other files are not read, though a `hooks` entry
may name one under `server/scripts/`. An NPC's id is its file name without
`.npc.toml`, and a loot table's id is its file name without `.toml`.

The pack's [settings](lua-server-api.md#settings-schema) are declared in its
module manifest, as for any server module. The engine adds a
[standard block](#standard-settings) of its own.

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
setting, a point to a `point` setting and a path to a `path` setting. Their
values are read from the map, as the module API's map-bound settings are.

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
| a dialogue option's `if` | `level`, `ship`, `items:<id>` (how many the player has), `standing:<faction>` | `flag:<name>`, `title:<id>`, `world:<name>`, `quest:<id> = <state>`, `script:<function>` |

Anything else is an error (`bad_condition`). `part:<id>` must name a part
of the NPC (`unknown_ref`). `items:<id>` is checked as an
[item reference](#pack-rewards).

### Events

An **event** is what a behaviour transition or a bark waits for. It is one
of:

| Event | Fires when |
|---|---|
| `aggro` | the NPC takes a target |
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

Any of these in an NPC without `hooks` is an error (`needs_hooks`). How the
functions are called, and their limits, are part of the script API.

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

Each state has `id` and `kind`, checked in that order, then the keys of its
kind. A `speed` left out is the NPC's `stats.speed`. Every `speed` is a
whole number from 0 to 5000.

| Kind | Keys |
|---|---|
| `idle` | `face` (`none`, `spin`, `target`; default `none`), `spin_dps` (0–3600, default 0) |
| `patrol` | `path` (a path, required), `speed`, `loop` (`loop`, `pingpong`, `once`; default `loop`), `wait_ms` (0–60000, default 0) |
| `wander` | `region` (an area, required), `speed`, `pause_ms` (0–60000, default 0) |
| `guard` | `at` (a point, required), `radius` (0–4096, default 100) |
| `chase` | `target` (a selector, default `top_threat`), `keep` (a pair, 0–4096, default `[0, 300]`), `speed` |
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
| `emitter` | true or false: it fires from its own position as its own ship | `false` |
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
| `angle_deg` | whole number, 0–359: a fixed direction | toward the target |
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
| `angle_deg` | whole number, 0–359 | |
| `lead` | true or false: aim where the target will be | `false` |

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
(0–8 ids): names of tracks in the client half of the pack.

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
`give_credits` (`amount` 1–1000000), `start_quest` (`arg` a quest id),
`standing` (`arg` a faction, `amount` −1000 to 1000) and `script` (`arg` a
function name). A missing `arg` or `amount` is `missing_field`.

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
their own page. The actions that grant these (`grant_banner`, which takes a
banner, and `title`, which may also carry one), and the checks on banner
references, come with quests in a later version of this page.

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

## Checking a pack

### Order

The pack is checked in this order:

1. The pack settings, in order, for `setting_clash`.
2. `server/places.toml`.
3. `server/rewards.toml`.
4. The loot tables, in byte order of path.
5. The NPC files, in byte order of path.
6. `server/spawners.toml`.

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
`rewards.toml`, and parameters only against valid NPC files.

### Problems

A problem has a `code`, a `severity` (`error` or `warning`), the `file` it
is in (`null` for the pack settings), `where` it is, and a one-sentence
`message`. `where` is the key's path, written with `.` between keys and
`[i]` for the entry of a list, counting from 0: `skill[2].steps[0].ms`. It
is `null` for `toml_syntax`, and is `settings` for `setting_clash`.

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
| `bad_condition` | {f} "{v}" is not a valid condition here. |
| `bad_event` | {f} "{v}" is not a valid event. |
| `place_kind` | {f} names "{v}", which is a {k}, but it must be {w}. |
| `setting_type` | {f} refers to the {t} setting "{v}", but it must be {w}. |
| `setting_clash` | The pack setting "{v}" has the name of a standard NPC setting. |
| `needs_hooks` | {f} uses a script function, but the NPC has no hooks file. |
| `bad_weapon` | {f} "{v}" cannot be used with the pattern "{s}". |
| `missing_param` | {f} spawns "{v}" without its parameter "{s}". |
| `phase_no_end` | {f} needs until_hp, until_parts or until_ms: only the last phase may run to the end. |

Placeholders:

- `{f}` is `where`, and `{g}` the path of the other key of the rule.
- `{p}` is the file's path.
- `{v}` is the value as written: text as it is, a number as below.
- `{lo}`, `{hi}`, `{n}`, `{m}`: numbers, written as below.
- `{t}`, for `wrong_type`: `text`, `a whole number`, `a number`, `true or
  false`, `a table`, `a list`, `a point [x, y]`, `an offset [x, y]` or `a
  pair [low, high]`; for a field that takes a setting reference, `a whole
  number or a setting reference` or `a number or a setting reference`; for
  a place field, `a place name or a setting reference` (an area), `a place
  name, a point [x, y] or a setting reference` (a point) or `a place name, a
  list of points or a setting reference` (a path). For `setting_type`, the
  setting's type.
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
  "reserved_ships"?, "npc_emit_budget"? }`.
  - `files`: path → text, for the pack's files under `server/`.
  - `settings`: the pack's own settings, as the module manifest declares
    them, each `{ "key", "type", ... }` with the manifest's other members;
    only `key` and `type` are read. Default `[]`.
  - `regions`: the names of the arena map's regions, or `null` (the
    default) when the check has no map.
  - `reserved_ships`: the arena's reserved ship types. Default `[]`, which
    turns `ship_not_reserved` off.
  - `npc_emit_budget`: default 60.

  Result `{ "valid", "problems", "npcs", "settings" }`:
  - `valid` is `true` exactly when no problem is an error;
  - `problems` lists them in [order](#order), each `{ "code", "severity",
    "file", "where", "message" }`;
  - `npcs` has an entry for each NPC file without errors, in byte order of
    path: `{ "id", "file", "prominence", "params", "settings" }`, with
    `params` the names of its [spawn parameters](#spawn-parameters) without
    `$` and `settings` the keys of its setting references as written, both
    without repeats in byte order;
  - `settings` is the [standard block](#standard-settings), each entry `{
    "key", "type", "default" }` with `"choices"` for a choice and `"min"`
    and `"max"` for a number or an int.

Checking never fails as an operation: a bad pack is a valid result that
says it is invalid. So this page defines no error codes.

The vectors are generated by `tools/gen_npc_vectors.py` from the checker in
`tools/npc_check.py`, and the repository's tests check they are up to date.

## Security considerations

A pack is untrusted input to a zone and to a catalogue. Every list and
number on this page has an upper bound, so a checked file describes a
bounded amount of work: at most 32 skills of 32 steps, 1000 volleys a step,
and 40 projectiles a volley. The budget warning is advice for authors; a
zone enforces its own emit limits at run time, whatever a file says.

A condition is parsed by the grammar above and never evaluated as code.
Text from a pack (names, titles, dialogue, barks) is shown to players and
goes through the zone's usual chat and name rules. Hooks run in the
server's Lua sandbox, under its budgets.

## Changes

- **0.1.0**: First version: the NPC file, loot tables, places, pack
  rewards, spawners, the standard settings, and `check_npc_pack`.
