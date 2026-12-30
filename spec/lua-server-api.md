---
id: lua-server-api
title: Lua server module API
version: 0.18.1
status: draft
ops: [run, parse_settings]
errors: [bad_manifest, unbound]
---

# Lua server module API

A server module script adds game logic to a zone without rebuilding the
server: it reacts to events, allows or denies requests, sends extension data
to clients, and keeps saved data. It runs in the [Lua sandbox](lua-sandbox.md)
with the `server` profile. Servers implement it, the Rust server and the C#
plugin alike. It shares the sandbox with client packs but nothing else.

Version 0.1.0 had the events a Voice Menu module needs and the request
pattern. Version 0.3.0 adds what a **game mode** needs (capture the flag,
flag hold, king of the hill, lives, rounds): player state, map regions,
flags and balls, teams, prizes, scores, the zone's own commands, per-arena
settings and a [HUD](#hud). Version 0.4.0 adds a
[module manifest](#module-manifest) whose typed settings a setup wizard can
fill in, the map's [named regions](#map-regions), the `flag.win` event,
sounds on arena messages, and HUD [markers and a track](#hud) for objectives
such as an escorted beacon. Version 0.5.0 lets a module pay, charge and give
items through the zone's native [ledger](#ledger), within limits the zone
sets, and keep [per-player data](#per-player-data). Version 0.6.0 says which
players are [bots](#bots), and the ledger refuses them. Version 0.7.0 adds
what a shop needs: [large sends](#large-sends), the catalogue's
[item numbers](#calls), and [transactions](#transactions) that apply several
ledger changes all or nothing. Version 0.8.0 lets a module be a
[matchmaking](#matchmaking) game mode: it plays the matches the zone's
queues make, and the zone runs the queues, readiness, substitutes, ratings
and the pack messages. Version 0.12.0 lets a module check a player's
[staff level](#staff-levels) and capabilities, and give one of its commands a
lowest level. Version 0.14.0 lets a mode show, hide and move the [map
objects](#map-objects) its bundle declares. Later versions add events and actions; existing ones keep their
meaning.

## Compatibility

Modules are server-side only. A zone without modules behaves as it does
today, and a module's effects on clients go through the
[extension packet](extension-packet.md), so clients without the matching pack
see nothing.

## Server API

| Global | Contents |
|---|---|
| `on(event, fn)` | Register `fn` as a handler for `event`. |
| `server` | `send`, `message`, `arena_message`, `players`, and since 0.3.0 `player`, `now`, `arena`, `prize_arena`; 0.7.0: `send_large` ([Large sends](#large-sends)) |
| `store` | `get`, `set` |
| `player` | 0.3.0: `set_freq`, `set_ship`, `warp`, `reset`, `prize` ([Teams and prizes](#teams-and-prizes)); 0.12.0: `level`, `has` ([Staff levels](#staff-levels)) |
| `score` | 0.3.0: `add`, `get` ([Scores](#scores)) |
| `flags` | 0.3.0: `take`, `list`, `place`, `give`, `remove` ([Flags](#flags)) |
| `balls` | 0.3.0: `list`, `place` ([Balls](#balls)) |
| `command` | 0.3.0: `add`; 0.12.0: its `level` ([Commands](#commands)) |
| `config` | 0.3.0: `get`, `int` ([Settings](#settings)) |
| `hud` | 0.3.0: `state`, `banner`, `point`; 0.4.0: `marker`, `track` ([HUD](#hud)) |
| `settings` | 0.4.0: the module's typed settings ([Reading settings](#reading-settings)) |
| `map` | 0.4.0: `regions`, `region`, `pick`, `contains` ([Map regions](#map-regions)) |
| `wallet` | 0.5.0: `get`, `credit`, `debit` ([Ledger](#ledger)) |
| `items` | 0.5.0: `count`, `give`, `take`; 0.7.0: `info` ([Ledger](#ledger)) |
| `ledger` | 0.7.0: `transact` ([Transactions](#transactions)) |
| `pstore` | 0.5.0: `get`, `set` ([Per-player data](#per-player-data)) |
| `mm` | 0.8.0: `play`, `score`, `lives`, `finish` ([Matchmaking](#matchmaking)); `nil` unless the module asks for it and the zone gives it ([Access](#access)) |
| `npc` | 0.10.0: `spawn`, `spawn_group`, `spawner`, `find`, `on`, `on_group_cleared`, `roll_loot` ([NPCs, RPG and quests](#npcs-rpg-and-quests)); `nil` without [NPC access](#npc-access) |
| `rpg` | 0.10.0: `xp`, `level`, `grant`, `flag`, `set_flag`, `on` ([RPG](#rpg)); as `npc` |
| `quest` | 0.10.0: `start`, `state`, `fire`, `world_flag`, `standing`, `on` ([Quests](#quests)); as `npc` |
| `grants` | 0.11.0: `give`, `take`, `has` ([Grants](#grants)) |

Server scripts have no `oss` global. A module is tied to one pack id, set by
the zone's configuration; its `DATA` traffic is that pack's.

## Events

| Event | Arguments | Kind |
|---|---|---|
| `player.enter` | player | notice |
| `player.leave` | player | notice |
| `ext.data` | player, payload | notice |
| `player.kill` | killer, killed, bounty, flags | notice |
| `chat.message` | player, kind, text, freq | notice |
| `ship_change.request` | player, ship (0–8) | [request](#requests) |
| `freq_change.request` | player, freq | [request](#requests) |
| `module.unload` | | notice |
| `player.ship` | player, old ship | 0.3.0, notice |
| `player.freq` | player, old freq | 0.3.0, notice |
| `player.spawn` | player | 0.3.0, notice |
| `region.enter` | player, region | 0.3.0, notice |
| `region.leave` | player, region | 0.3.0, notice |
| `flag.touch` | player, flag | 0.3.0, [request](#requests), [flag game](#flags) only |
| `flag.pickup` | player, flag | 0.3.0, notice |
| `flag.drop` | player, flag, reason | 0.3.0, notice |
| `ball.pickup` | player, ball | 0.3.0, notice |
| `ball.fire` | player, ball | 0.3.0, notice |
| `ball.goal` | player, ball, freq | 0.3.0, notice |
| `arena.empty` | | 0.3.0, notice |
| `flag.win` | freq, points | 0.4.0, notice |

A player is the table `{ pid, name, ship, freq }`, and since 0.6.0 it also has
`bot` ([Bots](#bots)). Registering an unknown event
name is a runtime error. Handlers of one event run in registration order,
each as its own call with its own budget. A handler error is reported and the
remaining handlers still run.

`ext.data` delivers the payload of a `DATA` frame from a player on the
module's pack. `module.unload` runs before the module is replaced by a reload
or stopped.

`player.kill` runs after the server has recorded a kill in the module's
arena. `killer` and `killed` are player tables (`{ pid, name, ship, freq }`,
and `bot` since 0.6.0, as for every event) and may be the same player.
`bounty` is what the kill was worth, and `flags` is how many flags passed to
the killer.

`chat.message` runs for a chat message in the module's arena that every
player it was sent to can read:

| `kind` | Message | `freq` |
|---|---|---|
| `"public"` | Public chat, macros included. | `nil` |
| `"team"` | A message to the sender's own frequency. | the sender's frequency |
| `"freq"` | A message to another frequency. | the frequency it was sent to |

Some messages never fire `chat.message`: private messages, messages to or
from other zones, chat channels, and commands (messages the server handles
as a command, such as those starting with `?` or `*`). A module sees the
zone's open chat, not players' private conversations with each other or
with the zone. Handlers run after the server has accepted the message. A message the
server drops (a muted player, say) is not delivered.

### Game events

These run after the server has made the change they report; the player
table they carry is the player's state after it. A player is in the
module's arena for all of them.

- `player.ship`: the player's ship changed, from `old ship` (0–8, 8 being
  spectator) to `player.ship`, whatever caused it: the player, staff, or a
  module.
- `player.freq`: the player's frequency changed, from `old freq`.
- `player.spawn`: the player is in play in a ship: after entering the arena
  in a ship, leaving spectator mode, or coming back after a death.
- `region.enter`, `region.leave`: the player's position entered or left one
  of the map's named regions (the eLVL `REGN` chunks), `region` being its
  name. A position in several regions gives one event for each. A player
  who leaves the arena or becomes a spectator gets no `region.leave`;
  `player.leave` and `player.ship` say so.
- `flag.touch`: the player touched a flag on the map, in an arena whose
  flags this module runs ([Flags](#flags)). Allowed, the player picks it up
  and `flag.pickup` follows; denied, the flag stays where it is. Only the
  module running the flag game is asked.
- `flag.pickup`: the player picked up a flag. `flag` is a flag table
  ([Flags](#flags)) with `carrier` set.
- `flag.drop`: the player stopped carrying a flag. `reason` is `"death"`,
  `"ship"` (ship change), `"freq"` (frequency change), `"leave"` (left the
  arena or the zone) or `"drop"` (anything else, such as a flag timer). In
  the module's flag game, the flag is then on the map where the carrier last
  was, keeping its `freq`, and the handler may move it.
- `ball.pickup`, `ball.fire`: the player picked up or fired a ball. `ball`
  is a ball table ([Balls](#balls)).
- `ball.goal`: the player scored a goal with the ball, for `freq` (the team
  the server credits it to).
- `arena.empty`: the last player left the module's arena. The module keeps
  running.
- `flag.win`: since 0.4.0. A team won the arena's own flag game, the one its
  configuration gives (not a flag game a module took with `flags.take`, which
  decides its own wins). `freq` is the winning team and `points` the flag
  reward the server gave each of its players for the win, 0 if none. It
  runs after the server has given the reward and taken the flags off the
  map: they stay off it until the flag game places them for the next game.
  A reset with no winner (a staff command, say) is not a win and fires
  nothing.

### Requests

A request event asks whether something may happen. Every handler is asked. A
handler that returns `false` denies; anything else (including `nil` and an
error) is no objection. The request is allowed unless some handler denies it.
With no handlers, it is allowed, so a server with no modules behaves as
today.

## Actions

- `server.send(to, payload)` sends `payload` as `DATA` on the module's pack.
  `to` is a player id or `"arena"`, meaning everyone in the module's arena who
  holds the pack. The host stamps each player's own `pack_idx`. The payload is
  at most 472 bytes (more is a `limit` error). At most 100 sends per second of
  host time, counted as for client sends; further sends return `false`.
- Since 0.7.0 `server.send_large(to, payload)` sends a larger payload: see
  [Large sends](#large-sends).
- `server.message(pid, text)` sends a private chat message, and
  `server.arena_message(text[, sound])` an arena message. The text is at most
  200 bytes; more is a `limit` error. Since 0.4.0 `sound` is the sound byte
  classic clients play with the message, an integer 0–255 (0, the default,
  is none); anything else is a `runtime` error. Which sound each number plays
  is the client's.
- `server.players()` returns a copy of the list of players in the arena.

### Large sends

Since 0.7.0. `server.send_large(to, payload)` sends `payload` as `DATA` on
the module's pack in a sized transfer, for a message larger than a datagram
holds, such as a shop's `CATALOG`. `to` is as for `server.send`.

- `payload` is a string of 1–262144 bytes (256 KiB). A payload that isn't a
  string, or is empty, is a `runtime` error; one over 262144 bytes is a
  `limit` error.
- Every player it reaches has a budget of **524288 bytes** (512 KiB) of large
  sends in any 1000 ms of host time, shared by every module in the arena and
  counted as the ledger's windows are: a send at `a` counts at `t` when
  `t − 1000 < a ≤ t`. A send that would take any player it reaches past
  their budget sends nothing to anyone, counts nothing, and returns
  `false, "busy"`.
- It counts as one send against `server.send`'s 100 a second; over that, it
  returns `false, "busy"` too.
- Otherwise it returns `true`. The payload reaches each player whole, but a
  sized transfer is not ordered with the reliable packets around it
  ([extension packet](extension-packet.md)): `DATA` sent after it, by
  `server.send` or by the host (`INVENTORY` among them), may arrive first,
  and so may `DATA` sent just before it. A module whose messages depend on
  order should say so in its own protocol, for example by numbering them.

## Player state

Since 0.3.0. Event handlers get a player as `{ pid, name, ship, freq }`.
`server.player(pid)` returns more, as a copy, or `nil` for a pid not in the
module's arena:

| Field | Value |
|---|---|
| `pid`, `name`, `ship`, `freq` | As in events. |
| `x`, `y` | The last position the server has, in world pixels (0–16383). |
| `alive` | `true` while in a ship and not dead. A spectator is not alive. |
| `flags` | How many flags the player carries. |
| `bot` | Since 0.6.0, as in events ([Bots](#bots)). |

- `server.now()` returns host time in milliseconds, the clock timers run
  on.
- `server.arena()` returns the module's arena name.

## Bots

Since 0.6.0. Every player table a module gets, in events, from
`server.players()` and from `server.player(pid)`, has **`bot`**: `true` for
a player the zone itself drives (a bot or another fake player), `false`
for a player on a client. A player's `bot` doesn't change while they are in
the arena.

A module that rewards kills or counts players can leave bots out: a kill of
a bot, or a minimum number of players, needn't count them. The
[ledger](#ledger) refuses bots itself: every call on a bot is
`not_allowed`, so a module can't pay, charge or give items to one, whatever
its access.

## Staff levels

Since 0.12.0. A zone's staff have the four levels of the classic game
servers, lowest first: `default` (every player), `mod`, `smod` and `sysop`.
[Zone link](zone-link.md#staff-levels-and-scopes) defines them, with the
groups a zone ranks at each level, their scopes and the capabilities. A
module checks them in its own arena, by the rule zone link uses for a check
that names an arena, except for records in numbered copies (below):

- **`player.level(pid)`** returns the level of the player's **effective
  group** in the module's arena: the highest-ranked of their zone-wide
  group, the staff list's group for the arena, and the group an `active`
  record of the arena gives them (`arenaowner` to its owner, ranked `smod`;
  `arenacomod` to each co-mod, ranked `mod`). It is one of `"default"`,
  `"mod"`, `"smod"` and `"sysop"`.
- **`player.has(pid, cap)`** returns whether the capability `cap` holds for
  the player in the module's arena: `true` when any of those groups has it,
  or when the `active` record's [grant](zone-link.md#record-grants) gives it
  (its owner the eight arena capabilities, a co-mod the three `mod` ones).
  No group takes away what another gives. The zone-wide-only capabilities
  (`zonelink_zone`, `zonelink_link`, `zonelink_features` and
  `zonelink_arenas`) count only from the zone-wide group. A capability that
  none of the player's groups has, one the zone has never heard of
  included, is `false`.

Both return `nil` for a pid not in the module's arena. A pid that is not an
integer, or a `cap` that is not a string of 1–64 bytes of lower-case
letters, digits and `_`, is a `runtime` error. They are reads: they are not
actions and cost nothing against the [action quota](#action-quota).

In a numbered copy of an arena (`duel2` of `duel`, as servers that group
arenas by base name make them), the staff list's group is its entry for the
base name, the name without its trailing digits, which covers every copy.
So does a record, since 0.13.0: a copy is overflow of the same arena, so
the `active` record of `duel` gives its owner and co-mods in `duel2` both
their groups and its [grant](zone-link.md#record-grants), for
`player.level`, `player.has` and an owner script's command levels alike.
Zone link says a record grant holds "in its arena only"; that is about its
ops, which name one arena and count a record only in the arena they name.
In the game a copy is that arena.

A public arena's name is all digits (`0`, `1`, …), so its base name would
be empty: every public arena takes the staff list's entry for the zone's
public arenas instead (`[(public)]` in ASSS-style servers' `staff.conf`).
No record names a public arena, since a name that can be requested for one
starts with a letter.

They answer from the player's groups at the time of the call, so a
`?setgroup`, or a change to the arena's record, shows in the next call. A
module that needs a player's level later asks again rather than keeping it.

`player.level` is the staff level, not the RPG level `rpg.level` returns. A
bot has the groups the zone gives it, usually none, so `default`.

A level only orders the groups; it is no power of its own. A module that
guards something a zone's groups decide, such as a ban or a setting, checks
`player.has` with the zone's capability. The level suits the module's own
staff commands, which no group definition names
([Commands](#commands)).

**Owner scripts.** What an arena owner's script
([zone link](zone-link.md#what-a-script-may-call)) prints reaches its author
in the script log, and which players are a zone's staff is the zone's to
show, not an arena owner's to read. So an owner script has neither
`player.level` nor `player.has` (zone link's list of an owner script's
`player` members names neither), and its `command.add` checks `level`
against the arena's own record only: while the record is `active`, its
owner is at `smod` and each co-mod at `mod`, and every other player is at
`default`, whatever their zone-wide or staff list group. The record is the
one [above](#staff-levels): the arena's, or for a numbered copy its base
name's, so the owner of `duel` is at `smod` for an owner script's command
in `duel2` as well. A zone's sysop
who is not in the record is refused an owner script's `mod` command like
any other player. A command with a level thus runs only for people the
owner named themselves, and its function, which sees the player, can't be
used to find out who the zone's staff are. Zone link's owner scripts have
`command.add` as this page defines it, so this is their rule.

## Map regions

Since 0.4.0. A map's named regions are its eLVL `REGN` chunks: each is a set
of tiles with a name, as `region.enter` reports. `map` reads them; it is not
an action and does not count against the quota. A tile is 16 × 16 world
pixels, so tile `tx`, `ty` covers pixels `16 × tx` to `16 × tx + 15`.

- `map.regions()` returns the names of the arena map's regions, sorted
  bytewise.
- `map.region(name)` returns `{ left, top, right, bottom, tiles }` for the
  region: its bounding box in world pixels, `left` and `top` the corner of
  its top-left tile and `right` and `bottom` one past its bottom-right
  pixel, and `tiles` how many tiles it has. It returns `nil` for a name the
  map has no region for.
- `map.pick(name)` returns the world pixel `x`, `y` (two values) of the
  centre of one of the region's tiles, `16 × tx + 8`, chosen at random with
  each tile equally likely, or `nil` for an unknown region. A spawn point a
  mode warps players to is one use.
- `map.contains(name, x, y)` returns whether the tile holding the world
  pixel `x`, `y` belongs to the region; `false` for an unknown region.

`name` is a string and `x`, `y` integers 0–16383; anything else is a
`runtime` error. Region names are matched exactly, case included.

Since 0.9.0 a zone may also give a module regions of its own, beside the
map's: a rectangle of tiles that an arena's owner set for one of the
module's `region` [settings](#settings-schema), through the [zone
link](zone-link.md#owner-feature-settings). Such a region is named
`<module id>:<key>`, the key as the module's manifest spells it, and is the
setting's value as `settings` gives it. For that module it is one of the
arena's regions in every way: `map` reads it, `region.enter` and
`region.leave` report it, and it replaces a map region of the same name.
Other modules do not see it.

## Actions since 0.3.0

These change the game. A change takes effect after the current call ends,
and the events it causes (`player.freq` after `player.set_freq`, say) run
later as their own calls, never inside the call that asked. Changes a module
makes are not requests: no module is asked about them.

Arguments are checked first: a wrong type, a number that is not an integer
where one is needed, or a value out of range is a `runtime` error. Then a
`pid` not in the module's arena makes the call return `false` and do
nothing. Then the [action quota](#action-quota) applies. Otherwise the call
returns `true`.

### Teams and prizes

- `player.set_freq(pid, freq)`: moves the player to `freq`, 0–9999.
- `player.set_ship(pid, ship)`: puts the player in `ship`, 0–8, 8 being
  spectator.
- `player.warp(pid, x, y)`: moves the player's ship to `x`, `y`, world
  pixels, 0–16383.
- `player.reset(pid)`: a ship reset: full energy, prizes cleared, as after
  a respawn.
- `player.prize(pid, prize, count)`: gives the player `count` (1–100) of
  `prize`, a prize number 1–28 as the game defines them, or takes them away
  for a negative number −28 to −1.
- `server.prize_arena(prize, count[, freq])`: the same, for every player in
  a ship in the arena, or on frequency `freq` only. There is no `pid`, so it
  only returns `false` over the quota.

### Scores

- `score.add(pid, points)`: adds `points` (−100000 to 100000) to the
  player's flag points, the score the stat box shows and the server keeps
  with the player's other points.
- `score.get(pid)` returns the player's points (kill and flag points
  together) or `nil` for a pid not in the arena. It is not an action and
  does not count against the quota.

A mode's team scores are its own: it keeps them in Lua and shows them with
[`hud.state`](#hud).

### Flags

A flag is `{ id, x, y, freq, carrier }`: `id` from 0, `x` and `y` in world
pixels or `nil` when the flag is not on the map, `freq` its owner or `nil`
for a neutral flag, `carrier` the carrying player's pid or `nil`.

- `flags.list()` returns a copy of the arena's flags, in order of `id`.
- `flags.take(count)` makes this module the arena's **flag game**, with
  `count` flags (1–64), all off the map, in place of any flag game the arena
  had. A player may carry any number of flags. It returns `true`, or
  `false` if another module in the arena runs the flags. Calling it again
  after it has returned `true` is a `runtime` error.

The rest need the flag game (a `runtime` error otherwise) and an `id`
below its `count` (a `runtime` error otherwise):

- `flags.place(id, x, y[, freq])`: puts the flag on the map at `x`, `y`
  (0–16383), owned by `freq` (0–9999) or neutral. A carried flag is taken
  from its carrier.
- `flags.give(id, pid)`: the player carries the flag.
- `flags.remove(id)`: the flag leaves the map, or its carrier.

When the module stops (reload, unload or disabled), the flag game ends: its
flags are removed and the arena goes back to the flag game its
configuration gives, so flags never stay frozen.

### Balls

A ball is `{ id, x, y, carrier }`: `id` from 0, its position in world pixels,
and the carrier's pid or `nil` for a free ball.

- `balls.list()` returns a copy of the arena's balls, in order of `id`.
- `balls.place(id, x, y)`: puts the ball, stopped and free, at `x`, `y`
  (0–16383), taking it from any carrier. An `id` the arena has no ball for
  is a `runtime` error.

### Commands

`command.add(name, help, fn[, level])` adds the command `?name` for players
in the module's arena. `fn(player, args)` runs when one uses it, `args` being the
text after the name and one space (an empty string if none). Its return
value is ignored; it answers with `server.message`.

- `name` is 1–16 bytes of lower-case letters, digits and `_`; `help` is at
  most 100 bytes. Anything else is a `runtime` error.
- A name the server already has, or that another module in the arena
  added, is a `runtime` error. Adding a name this module already added
  replaces its function and help.
- Since 0.12.0, `level` is the lowest [staff level](#staff-levels) that may
  use the command: `"default"`, `"mod"`, `"smod"` or `"sysop"`. Left out or
  `nil`, it is `"default"`: every player. Any other value is a `runtime`
  error. When a player whose [`player.level`](#staff-levels) in the arena is
  below it uses the command (for an owner script, the level its record
  gives them: see [Owner scripts](#staff-levels)), `fn` is not called, and
  the server answers them as it answers a player who uses one of its own
  commands they may not run. In an owner script a `"sysop"` command runs for
  no one, since a record gives at most `smod`.
  The level is checked each time the command is used, against the player's
  level then. Adding the name again replaces its level with the new one.
- A module adds at most 16 commands; a 17th is a `limit` error.
- The commands go when the module stops; a reload's new version adds its
  own.
- A server that implements [command discovery](commands.md) lists them,
  with `help` as the summary, for players in the arena; a command with a
  `level` only to players at that level or above, since discovery lists
  only what a player may run.

It is not an action and does not count against the quota.

### Settings

A module reads the arena's settings from the section named after the module
(in the arena's configuration file, `[ctf]` for a module named `ctf`). They
are read-only to the module; a change reloads the module.

- `config.get(key)` returns the setting as a string, or `nil`.
- `config.int(key, default)` returns the setting as an integer, or
  `default` when it is missing or is not an optional `-` and decimal digits
  (spaces around it are ignored).
- `key` is 1–64 bytes of letters, digits and `_`, and `default` a number;
  anything else is a `runtime` error.

Since 0.4.0 a module with a [manifest](#module-manifest) declares its
settings there and reads them, checked and typed, from
[`settings`](#reading-settings).

### HUD

`hud` sends [game HUD](game-hud.md) messages to every player in the arena
who holds the module's HUD pack. The host builds the bytes; a module never
needs to. Each call returns `true`, or `false` over the
[action quota](#action-quota).

The zone's configuration says which pack is a module's HUD pack in an
arena. A server takes the first of these that names a valid pack id:

1. the HUD pack the zone's configuration names for the arena;
2. the `hud` of the module's [manifest](#module-manifest);
3. the pack of the [feature bundle](feature-bundle.md) the zone installed
   to run the module in that arena, one installed in the arena before one
   installed zone-wide;
4. the server's default HUD pack.

Step 3 is what lets a mode whose bundle ships its own HUD draw in it with
no line of configuration and no `hud` in its manifest. A bundle whose pack
draws no HUD gets messages it ignores; its module names the pack it means
in `hud`. Each module's messages go to its own HUD pack, so two modules in
one arena naming different packs each reach only the holders of theirs.

- `hud.state(t)` replaces the arena's HUD state, which the server then sends
  as the game HUD page says (on change, at most 10 a second, a refresh every
  5 seconds, and to players who enter). Fields of `t`, all optional:

  | Field | Value | Default |
  |---|---|---|
  | `phase` | `"none"`, `"warmup"`, `"playing"` or `"over"` | `"none"` |
  | `round` | 0–65535 | 0 |
  | `timer` | seconds on the clock, 0–4294967, or `nil` for no clock | `nil` |
  | `running` | the clock moves | `true` |
  | `up` | the clock counts up | `false` |
  | `objective` | at most 64 bytes | `""` |
  | `scores` | `{ [freq] = score }`, at most 8 entries, freq 0–9999, score an integer −2147483648 to 2147483647 | `{}` |

  `timer_ms` is `timer × 1000` rounded to the nearest integer (halves up). Without a `timer`, `running` and `up` are ignored. Rows are sorted as the game HUD
  page requires. An objective over 64 bytes or more than 8 scores is a
  `limit` error; any other wrong value a `runtime` error.
- `hud.banner(text, opts)` sends `HUD_BANNER`. `text` is 1–64 bytes (more
  is a `limit` error, empty a `runtime` error). `opts` is optional:
  `style` (`"info"`, `"win"` or `"alert"`, default `"info"`), `freq`
  (0–9999 or `nil`), `secs` (0.1–60, default 3; `ms` is
  `secs × 1000` rounded the same way).
- `hud.point(freq, delta[, pid])` sends `HUD_POINT`: `freq` 0–9999, `delta`
  a non-zero integer −32768 to 32767, `pid` 0–65534 or `nil`.

Since 0.4.0, a module can mark objectives on the map and show progress along
a track. The host keeps the last value of each marker and of the track, and
sends them as the game HUD page says: on change, at most 10 times a second
for each marker and for the track (a newer value replaces one not yet sent),
and to players who enter the arena or load the HUD pack. When the module
stops, the host removes its markers and track for the players holding the
pack, as it drops its HUD state.

- `hud.marker(id, t)` sets marker `id` (0–15) and sends `HUD_MARKER`.
  Fields of `t`:

  | Field | Value | Default |
  |---|---|---|
  | `kind` | `"object"`, `"zone"` or `"waypoint"` | `"object"` |
  | `x`, `y` | world pixels, 0–16383 | required |
  | `freq` | the team it belongs to, 0–9999, or `nil` | `nil` |
  | `state` | `"idle"`, `"moving"`, `"contested"` or `"returning"` | `"idle"` |
  | `radius` | pixels, 0–16383 | 0 |

  `hud.marker(id, nil)` removes the marker. A wrong value is a `runtime`
  error.
- `hud.track(t)` sets the track and sends `HUD_TRACK`. Fields of `t`:

  | Field | Value | Default |
  |---|---|---|
  | `progress` | how far along, 0–1 | 0 |
  | `stops` | positions of the stops along the track, each 0–1, in increasing order, at most 16 | `{}` |
  | `reached` | how many stops have been reached, 0 to the number of stops | 0 |
  | `pushers` | players moving it, 0–255 | 0 |
  | `freq` | the team advancing, 0–9999, or `nil` | `nil` |
  | `state` | as for a marker | `"idle"` |

  `progress` and each stop are sent as `round(value × 65535)`, halves up.
  The rounded stops MUST still be in strictly increasing order: two stops
  that round to the same position (0.5 and 0.500001, say) are a `runtime`
  error. `hud.track(nil)` removes the track. More than 16 stops is a `limit`
  error; any other wrong value a `runtime` error.

### Map objects

Since 0.14.0. A mode whose [feature bundle](feature-bundle.md#graphics-slots)
declares `object` graphics slots has those map objects in each arena it runs
in: the zone builds them into the arena's [graphics
file](zone-link.md#feature-graphics), hidden, each at the position the zone
gives it there. `lvz` lets the module show, hide and move them.

**Its objects** are the `object` numbers of the graphics slots of the
feature bundle the zone installed to run the module in that arena (one
installed in the arena before one installed zone-wide, as for the [HUD
pack](#hud)). A module that no bundle runs, or whose bundle declares no
`object` slot, has none: every call answers `undeclared`.

The bound is on the numbers a module may name, not on what carries them. A
map object is known by its number alone, so the arena's other level files,
the zone's own or a mode's `arena/` files, may have objects with the same
number, and a call shows, hides or moves those too: the zone link does not
check level files ([Clashes](zone-link.md#feature-graphics)). Two features
in one arena may also declare the same number when a sysop's feature ops
installed them, which no owner op allows: the zone then leaves that number
out of both graphics files, and calls for it answer `clash`.

- `lvz.show(object[, pid])` shows the object.
- `lvz.hide(object[, pid])` hides it.
- `lvz.move(object, x, y[, pid])` puts its top-left corner at `x`, `y`,
  world pixels, 0–16383. A hidden object moves too, and shows there when
  it is next shown.

Without `pid` a call changes the object for everyone in the arena, players
who enter later included, and ends any change made for one player. With
`pid` it changes the object for that player only, until they leave the
arena or a call without `pid` changes that object. When a call without `pid`
ends a change made for one player, the server sends that player the
object's other attribute as the arena has it too: after an arena-wide
`show`, a player whose object had been moved for them alone gets the
arena's position as well, and after an arena-wide `move`, the arena's
visibility.

**Answers.** A call answers `true`, or `nil` and a code and changes nothing:

| Code | Meaning |
|---|---|
| `undeclared` | The number is not one of the module's objects. |
| `clash` | Another feature running in the arena declares the number too, so the zone left it out of both graphics files ([Clashes](zone-link.md#feature-graphics)). Nothing is sent. |
| `unknown` | No such player in the arena. |
| `quota` | Over the [action quota](#action-quota). |

An `object` that is not an integer 0–32767, an `x` or `y` that is not an
integer 0–16383, or a `pid` that is not an integer is a `runtime` error. A
call is checked in this order: its arguments, the number against the
module's objects (`undeclared`), then against the arena's clashes
(`clash`), the quota, then the player. Each call costs 1 against the
[action quota](#action-quota) once past the number, so one refused as
`unknown` costs its unit too, and one refused as `undeclared` or `clash`
costs nothing.
A bot is a player in the arena: a call for it answers `true` and nothing
reaches it.

**What players see** is the zone's to send. An object with no picture (its
slot has neither a stock picture nor a pick) shows nothing in the graphics
file, though calls for it answer `true` and still reach any other level
file's object with that number. A server sends the changes
as the game's own map object messages, at once and in order. A client that
cannot move map objects is the server's to serve: it SHOULD keep an object
hidden from that client while the object is anywhere but where the
graphics file put it, rather than show it in the wrong place.

When the module stops (reload, unload or disabled), the server puts back
each object the module changed, its visibility and its position, as the
arena's level files give it, and sends that to everyone in the arena: an
object only the graphics file has goes back to hidden where the file put
it, and another level file's object with that number to what that file
gives. Then it forgets every change, except as below for a reload. A
number that answered `clash` was never sent, so there is nothing to put
back. A change made before a sysop's feature op made that number clash is
put back all the same. A main chunk that fails when the module first loads
stops it too: what it changed before failing is put back.

A [reload](#lifecycle) runs the new main chunk before the old version's
`module.unload` handlers, so the putting back comes after those handlers
and leaves out every number the new chunk changed. For each number the new
chunk changed, after the old version's unload handlers the server sends
everyone in the arena the level files' state as changed by the new chunk's
calls without `pid`; a player the new chunk changed it for with `pid` is
sent that state with their own change on top. So if the old version showed
an object and the new chunk only moved it, everyone sees it hidden where
the new chunk put it. The numbers the new chunk changed are its own, put
back when it stops in turn. A reload whose new chunk fails puts nothing back: the old version
keeps running with its changes, and what the failed chunk changed before
it failed counts as the old version's.

### Action quota

`player.*`, `server.prize_arena`, `score.add`, `flags.place`, `flags.give`,
`flags.remove`, `balls.place`, `hud.*` (`hud.marker` and `hud.track`
included) and, since 0.8.0, `mm.score`, `mm.lives` and `mm.finish` share a
quota of **100 calls per second** of host time, which since 0.10.0 the
changing NPC calls share too, at their [costs](#costs), and since 0.11.0
`grants.give` and `grants.take` ([Grants](#grants)), and since 0.14.0
`lvz.show`, `lvz.hide` and `lvz.move` ([Map objects](#map-objects)), counted as for
sends: in whole seconds (0–999 ms, 1000–1999 ms, …). A call over it returns
`false` (an NPC call, a grants call or an `lvz` call, `nil, "quota"`) and does nothing. `server.send` keeps
its own quota.

## Saved data

`store` is a small key-value store per module that survives reloads and
restarts. Where it is kept is up to the server.

- `store.get(key)` returns the string stored under `key`, or `nil`.
- `store.set(key, value)` stores a string; `nil` deletes.
- Keys are strings of 1–64 bytes, values are strings; anything else is a
  runtime error.
- Keys and values together are at most 64 KiB per module; a `set` that would
  exceed that is a `limit` error and changes nothing.

## Ledger

Since 0.5.0. The zone's **ledger** keeps, for each player name:

- **money** and **experience**, each a whole number from 0 to 4294967295;
- an **item count** for each item in each of the player's ship hulls 0–7.

The ledger is native to the server. A module never writes a balance: it asks
the ledger to credit, debit, give or take, and the ledger decides, records
the change and tells the player. Each call that changes something is one
record (a ledger row) holding the module's id, the `reason` the module gave
and the amounts as applied. It is stored before the call returns, all of it
or none.

The zone's catalogue names each item with a **key**: 1–32 of `a`–`z`,
`0`–`9`, `_` and `-`, as a [feature bundle](feature-bundle.md#uses) lists
it. Each item has a limit on how many one hull may hold, at most 65535.

A server that has the ledger reports the native capability `ledger`,
version 1, for [feature bundles](feature-bundle.md#capability-requirements)
that require it.

### Access and limits

A module has no ledger access unless the zone gives it some. A module
installed from a feature bundle gets exactly what its
[`[uses] ledger`](feature-bundle.md#uses) declares. For a module installed
another way, the zone's configuration sets the same four values. Without
access, every call below answers `not_allowed`.

| Limit | Set by | Holds |
|---|---|---|
| `earn_per_player_hour` | the module's access | Money credited to one player by this module in any hour, and separately experience credited: 500 means up to 500 money and up to 500 experience. 0: the module may not credit. |
| `spend_per_player_hour` | the module's access | Money debited from one player by this module in any hour, and separately experience debited. 0: the module may not debit. |
| `items` | the module's access | The item keys the module may give, take or count. |
| `items_per_player_hour` | the module's access | Items given to one player by this module in any hour, counted one by one over all its keys. 0: the module may not give. Taking is not counted. |
| per-call cap | the zone | The most money, the most experience, and the most items one call may move. |

Windows are rolling: at host time `t` (in milliseconds), a change made at
time `a` counts when `t − 3600000 < a ≤ t`, so a module can't pay twice
across the turn of an hour. They are kept per module and player name, and
are taken from the ledger rows themselves (each row holds the module, the
player, the time and the amounts), so they hold across the module's reloads,
the player's reconnects and the server's restarts. A call is checked against
what it would apply, and **a call that would break any limit is refused
whole**: it changes nothing, writes no row and counts nothing.

A limit of 0 means the module may not do that at all: crediting with
`earn_per_player_hour` 0, debiting with `spend_per_player_hour` 0 and giving
with `items_per_player_hour` 0 are `not_allowed`, before any other check.

Besides the hourly limits, a module's calls that **change** something share a
limit of **20 per 1000 ms** of host time (any 1000 ms, counted as the hourly
windows are). A call over it is `busy` and changes nothing. Refusals,
`wallet.get` and `items.count` don't count, and don't use the storage: the
ledger answers them from what it holds, without a transaction.

### Calls

A player is named by `pid`, and must be in the module's arena. Amounts,
counts and `ship` are integers: a Lua integer, or a float with no fractional
part (`2.0` is 2, `2.5` is a `runtime` error). A wrong argument type, an amount out of range, or a `reason` that
isn't a string of 1–64 bytes is a `runtime` error. A refusal is not an error:
the call returns `nil` and a code from [Ledger codes](#ledger-codes).

- **`wallet.get(pid)`** returns `money, exp`.
- **`wallet.credit(pid, amounts, reason[, notice])`** adds to money and
  experience. `amounts` is a table `{ money = m, exp = e }`. Each is 0 to
  4294967295 and defaults to 0, and at least one must be more than 0. A
  balance stops at 4294967295. The call returns the money and experience
  actually added, which may be less than asked; the limits count those. A
  credit that adds nothing at all (both balances already at 4294967295)
  returns `0, 0`, changes nothing, writes no row and sends nothing.
- **`wallet.debit(pid, amounts, reason[, notice])`** takes from money and
  experience, with `amounts` as for `credit`. A player who has less than
  either amount is `short`, and nothing is taken. It returns the amounts
  taken, which are the amounts asked.
- **`items.count(pid, key[, ship])`** returns how many of `key` the hull
  holds.
- **`items.give(pid, key, count, reason[, ship])`** adds `count` (1–65535) of
  `key` to the hull and returns its new count. More than the item's most is
  `full`, and nothing is given.
- **`items.take(pid, key, count, reason[, ship])`** removes `count` (1–65535)
  and returns the new count. Fewer than `count` held is `short`, and nothing
  is taken.

- **`items.info(key)`**, since 0.7.0, returns `{ id = n, most = m }`: the
  item's number in the zone's catalogue (1–65535, the `item_id` that
  [shop](shop.md) messages, `INVENTORY` among them, carry) and the most a hull
  holds. It answers `nil, "not_allowed"` for a key not in the module's
  `items` (or with no access), and `nil, "unknown_item"` for one not in the
  catalogue. It changes nothing and needs no player.

`ship` is a hull, 0–7. Without it, the call uses the player's current ship,
and a spectator is `wrong_ship`.

`notice` is optional: `{ kind = k, text = t }`. `k` is one of `"other"`,
`"kill"`, `"play_time"`, `"objective"` and `"staff"`, and defaults to
`"other"`. `t` is a string of 0–64 bytes and defaults to `""`. Anything else is
a `runtime` error. With a notice, a player holding the [shop](shop.md) pack
is sent `REWARD` with the change as applied and the matching reason before
the `INVENTORY`. Without one, only the `INVENTORY` is sent. Every change sends
the holder an `INVENTORY` that carries the new totals; a classic client is told
nothing.

Since 0.7.0 the host sends these when the module's current run ends, not at
each call. A run is one entry into the module: loading it (the main chunk),
one event handler, one timer callback, or one command handler, whether it
returns or raises an error (the changes stay made). Each player its single
calls and [transactions](#transactions) changed is then sent one `INVENTORY`
with the totals as they stand, after the `REWARD`s for those changes in the
order they were made. A pack must not expect an `INVENTORY` per change.

The ledger calls are not game actions: they don't count against the
[action quota](#action-quota). The hourly limits and the 20-per-second limit
above bound them instead.

### Transactions

Since 0.7.0. **`ledger.transact(steps, reason[, notice])`** applies several
ledger changes as one: all of them, or none. Any module can use it, for a
purchase (money for an item), a sale, or a trade between two players.

`steps` is a list of 1–16 tables, each one change:

| `op` | Fields | As |
|---|---|---|
| `"credit"`, `"debit"` | `pid`, `amounts` | `wallet.credit`, `wallet.debit` |
| `"give"`, `"take"` | `pid`, `key`, `count`, optional `ship` | `items.give`, `items.take` |

Each field is checked as in the single call. `reason` and `notice` are as
for `wallet.credit`, and apply to every step. A `steps` that isn't such a
list (empty, more than 16, a wrong `op`, a missing or wrong field) is a
`runtime` error, before anything is checked.

The call checks the steps in order. Each step is checked as its single call
would be, codes and order alike, up to `rate`, **against the state the
earlier steps leave**: a debit after a credit to the same player sees the
credited money, a give after a take sees the taken items, and a credit at
the top of the balance adds what the earlier steps left room for.

- **The per-call cap applies per player to the whole transaction.** For each
  player and each direction (credits, debits, gives, takes), the money, exp
  and item counts of its steps naming that player, added up, must each be
  within the cap. The step that takes a sum past it is `cap`. Two credits of
  300 to one player with a cap of 300 are refused; a credit of 300 and a
  debit of 300, or a credit of 300 to each of two players, are not.
- The hourly limits count every step of the transaction, per player and per
  module: two gives to one player count together.
- A step that would change nothing (a credit to a full balance) is allowed
  and changes nothing.

Then the transaction is checked against the 20-per-second limit (`busy`):
**every step that changes something counts as one changing call**, and a
transaction that changes nothing counts as one. A transaction that would
take the module past 20 in the last 1000 ms is `busy`. A step's own refusal
comes first: a transaction refused at a step is answered with that step's
code even when it would also be `busy`. Last, it is stored (`failed`).

- **Refused:** nothing changes, no row is written and nothing is counted.
  A step's refusal returns `nil`, its code and the step's 1-based index.
  `busy` and `failed` return `nil` and the code.
- **Applied:** every change is stored in one database transaction, one
  ledger row per step that changed something, the rows sharing a `txn` id
  that no other transaction has. The call returns `true`.
- **Applied, changing nothing:** when no step changes anything, the call
  returns `true`, counts once against the 20-per-second limit, writes no
  row, uses no `txn` id and sends nothing.

A transaction's players are told as for the single calls: one `INVENTORY`
per player changed when the module's run ends, coalesced with the run's
other changes. With a `notice`, a pack holder is first sent a `REWARD` for
each `credit` or `debit` step naming them that changed something, in step
order. Without one, no `REWARD` is sent.

A transaction is not a game action, as for the single calls. The single
calls keep their meaning.

### Ledger codes

A call checks in this order and answers with the first that applies:

| Code | Meaning |
|---|---|
| `not_allowed` | The module has no ledger access, `key` is not one of its `items`, the call needs a limit that is 0 ([Access and limits](#access-and-limits)), or, since 0.6.0, `pid` is a [bot](#bots) in the arena. |
| `not_here` | The ledger doesn't run in the module's arena. |
| `no_wallet` | `pid` is not a player in the arena with a wallet (not logged in yet, or gone). |
| `unknown_item` | `key` is not in the zone's catalogue. |
| `wrong_ship` | No `ship` was given and the player is spectating. |
| `cap` | The call moves more than the zone's per-call cap. In a [transaction](#transactions), the steps naming one player, added up per direction, move more than it. |
| `short` | A debit or take of more than the player has. |
| `full` | A give past the item's most per hull. |
| `rate` | The call would take the player past an hourly limit. |
| `busy` | The module has made 20 changing calls in the last 1000 ms. Each changing step of a [transaction](#transactions) is one. |
| `failed` | The change could not be stored. Nothing changed. |

`wallet.get` and `items.count` change nothing and are checked only up to
`wrong_ship`. `items.info` is checked only for `not_allowed` and
`unknown_item`.

## Per-player data

Since 0.5.0. `pstore` keeps small strings for each player, per module, across
arenas, reloads, reconnects and restarts. It is keyed by player name, so a
streak or a chosen look follows the player anywhere the module runs.

- `pstore.get(pid, key)` returns the string stored under `key` for that
  player, or `nil`.
- `pstore.set(pid, key, value)` stores a string; `nil` deletes.
- `pid` must be a player in the module's arena; anything else is a `runtime`
  error. Keys are strings of 1–64 bytes and values are strings; anything else
  is a `runtime` error.
- Keys and values together are at most **4 KiB per player per module**,
  checked on the total the `set` would leave: replacing a value counts only
  the new one. A `set` that would leave more is a `limit` error and changes
  nothing.
- A module installed from a feature bundle with
  [`store = "none"`](feature-bundle.md#uses) has no saved data: `pstore.set`
  is a `runtime` error and `pstore.get` returns `nil`, as for `store`.

## Matchmaking

Since 0.8.0. A zone that runs [matchmaking](matchmaking.md) makes matches
from its queues: it gathers the players, checks they are ready, puts them on
their teams' frequencies and in ships, and handles lag-outs, substitutes,
ratings and the pack messages. What the match *is* — how it is scored, when
it is won — is its **game mode**, named by the queue. A module can be one,
for a match type the zone doesn't already have.

### Access

`mm` is a table only for a module that asks for it and is given it:

- its manifest lists `"matchmaking"` in [`uses`](#module-manifest), and
- the zone runs matchmaking and its configuration doesn't withhold it from
  the module.

For any other module `mm` is `nil`, so `if mm then … end` is how a module
checks.

### Playing a match type

`mm.play(type, handlers)` makes the module the game mode for `type` and
returns `true`.

- `type` is a string of 1–16 bytes of `a`–`z`, `0`–`9`, `_` and `-`, as a
  queue's mode names it and `MATCH_STATE` shows it. Anything else is a
  `runtime` error.
- `handlers` is a table whose keys are among the callbacks below, each a
  function; a value that isn't a table is a `runtime` error. It must have `on_start`. Another key, a value that isn't a
  function, or no `on_start` is a `runtime` error.
- A type the zone already has, built in or played by another module, is a
  `runtime` error. Calling `play` again for a type this module plays replaces
  its handlers; matches already running use the new ones.
- A module plays at most 4 types; a 5th is a `limit` error.
- `play` may be called from the main chunk or any later call.

On [reload](#lifecycle), the new main chunk's `play` calls count as if the
old version played nothing: the old version's types don't count towards its
limit, and playing one of them is no error. They take effect only when the
chunk succeeds, as for commands. Until then, and for good if it fails, the
old version keeps its types, handlers and matches.

It is not an action and does not count against the
[quota](#action-quota). The zone may call a module's callbacks once its main
chunk has run.

### Callbacks

Each callback runs as its own call, with its own budget. `id` is the match's
id, `freq` a team's frequency, `pid` a player's id and `name` a player's name.
Every number the zone passes a callback, in its arguments or in `match`, is a
Lua integer.

| Callback | Called |
|---|---|
| `on_start(match)` | When play starts, after the countdown: every player is on their team's frequency and in a ship. |
| `on_return(id, pid)` | A lagged-out player came back to their slot. |
| `on_lagout(id, freq, name)` | A player lagged out. Their slot waits for them to return. |
| `on_slot_open(id, freq, name)` | `name`'s slot on `freq` is offered to substitutes: they didn't return in time, or asked for a substitute and play on until one comes. |
| `on_sub(id, freq, replaced, pid)` | `pid` took the slot on `freq` that the player named `replaced` held. |
| `on_tick(id)` | Once a second of host time while the match is played. |
| `on_time_up(id)` | The queue's time limit ran out. A mode that breaks ties calls `mm.finish` here. |
| `decided(id)` | Whether the outcome is already settled, so that a player who leaves earns no penalty for it. It must return `true` for yes; any other value, or an error, is no. |
| `on_end(id, winner, reason)` | The match is over, however it ended. `winner` is a frequency, or `nil` for a draw; `reason` is a `MATCH_END` reason name: `"decided"`, `"time_limit"`, `"forfeit"` or `"cancelled"`. |

`match` is a fresh table each time:

| Field | Value |
|---|---|
| `id` | The match id, 1–4294967294, as `MATCH_STATE` has it. |
| `type` | The match type, as `play` was given it. |
| `arena` | The name of the arena it is played in. |
| `time_limit` | Seconds until the time limit, an integer, or `nil` for none. |
| `teams` | The teams in order, 2–8 of them, each `{ freq = …, players = { pid, … } }`. |

A match is a module's **running** match from `on_start` until it ends. It
ends when:

- the module calls `mm.finish`;
- the time limit runs out and `on_time_up` didn't finish it: it ends as a
  draw, `"time_limit"`, **not rated**;
- the zone ends it (a team forfeits, staff cancel it): `"forfeit"` or
  `"cancelled"`, as the zone decides;
- a callback for it ends in any outcome other than values (`runtime`,
  `limit`, `budget` or `memory`): it ends at once as a draw, `"cancelled"`,
  **not rated**, and the error is reported. This holds for `on_time_up` too.
  `decided` is the exception: its error only means no;
- the module is reloaded and the new version's main chunk succeeds, or the
  module is disabled or stopped: every running match of it ends as a draw,
  `"cancelled"`, **not rated**, in the order the matches started. A module
  disabled by an overrun in a callback ends that callback's match first, as
  above, then the rest; an overrun in `decided` ends no match of its own, so
  then every running match ends in start order.

However a match ends, the zone releases its players as it does for any match
end, so a broken mode never leaves anyone stuck in one. `on_end` runs after
the call that ended the match returns, as its own call, except after a reload
or when the module is disabled or stopped: then no callback of the old
version runs (a reload's `module.unload` handlers still do). An `on_end`
that fails changes nothing more.

### Match calls

`id`, `freq`, `pid` and the numbers are integers, as for the
[ledger](#calls): a Lua integer, or a float with no fractional part. `id` is
1–4294967294, `freq` 0–9999, `pid` 0–65534, and each call's own values are
given below. A wrong type or a value out of range is a `runtime` error,
checked before anything else. Then the call counts against the [action quota](#action-quota): over it,
it returns `false` and does nothing. Then the match is checked: a call for a
match that isn't one of the module's running matches, or a `freq` or `pid`
that isn't in it, returns `false` and does nothing.

- `mm.score(id, freq, n)` sets team `freq`'s score to `n`, 0–65535, and
  returns `true`. `freq` is 0–9999.
- `mm.lives(id, pid, n)` sets the lives left of the player `pid`, who holds a
  slot in the match, to `n`: 0–254, or 255 for no limit. It returns `true`.
- `mm.finish(id, winner, reason)` ends the match and returns `true`.
  `winner` is a team's frequency (0–9999) or `nil` for a draw. `reason` is
  `"decided"`, `"time_limit"` or `"forfeit"`; anything else is a `runtime`
  error. A `winner` that isn't one of the match's teams returns `false`. The
  match ends when the call returns `true`, not after the current call as
  other actions do: later calls for it, in the same callback too, answer
  `false`, and `on_end` runs once the current call returns. A finished match
  counts for ratings if its queue rates matches.

Scores and lives are what the zone shows in `MATCH_STATE` and its own
commands; the zone counts no kills or deaths for a module's matches itself.

## NPCs, RPG and quests

Since 0.10.0. A zone that runs the [NPC engine](npc.md) lets modules work
with it through three globals: `npc` (spawning NPCs, their hooks and the
script callbacks), `rpg` (XP, levels and flags) and `quest` (quests, world
flags and standing). The engine does the flying, fighting, dialogue and
quests natively, from the packs' files; a module decides when and where,
and reacts.

A server with the NPC engine reports the native capability `npc`, version
1, for [feature bundles](feature-bundle.md#capability-requirements).

### NPC access

`npc`, `rpg` and `quest` are tables only for a module that

- has a manifest with `npc = true` or a non-empty `npcs`
  ([Module manifest](#module-manifest)),
- runs in a zone with the NPC engine, and
- is admitted by the zone's `[Lua] NpcModules`.

For any other module all three are `nil`, and the engine calls none of its
hooks or callbacks: a script hook then answers as one with no answer does
([script hooks at run time](npc.md#script-hooks-at-run-time)).

`[Lua] NpcModules` is a list of words separated by spaces: module ids, and
`bundles` for every module installed from a feature bundle. The default is
`bundles`; an empty value admits none.

**Packs.** A module with `npc = true` is the server half of an NPC pack:
its **own pack**, whose id is the id of the feature bundle it was installed
from, or the module's `id` otherwise. Its main chunk and `scripts/` hold
the pack's hooks and callbacks. A module may also name other NPC packs in
`npcs`. It can spawn, find and hook the NPCs of its own pack and of those,
and no others. An NPC is named by its id for the own pack, or as
`<pack_id>/<id>` for any pack it may use; quests, loot tables, places,
flags and factions are named the same way.

**What it may do.** `npc_access` lists what the module may change:

| Name | Allows |
|---|---|
| `spawn` | `npc.spawn`, `npc.spawn_group`, `npc.spawner` and the handle actions |
| `rewards` | `npc.roll_loot`, `rpg.grant`, `rpg.set_flag`, changing standing with `quest.standing`, and since 0.18.0 `h:damage` with a `pid`: everything that pays a player |
| `quests` | `quest.start`, `quest.fire`, and setting world flags with `quest.world_flag` |

The default is `["spawn"]`. Reading needs no access: `npc.find`, a
handle's reads, `rpg.xp`, `rpg.level`, `rpg.flag`, `quest.state`, and
`quest.world_flag` and `quest.standing` with no value to set. Neither do
`npc.on`, `npc.on_group_cleared`, `rpg.on` and `quest.on`. A call the
module has no access for, or that names a pack it may not use, answers
`nil, "not_allowed"` and does nothing.

### Calls and answers

A call that is refused answers `nil` and a code, and changes nothing:

| Code | Meaning |
|---|---|
| `not_allowed` | No access for it, or a pack the module may not use. |
| `unknown` | No such NPC, group, loot table, quest, state, skill or place; since 0.16.0, for `rpg.grant` and `rpg.set_flag`, no such player in the module's arena; since 0.18.0 so for `npc.roll_loot`, and for `h:damage` a `pid` that is not a living player in the arena. |
| `missing_param` | A spawn (since 0.17.0, or a spawner) leaves out one of the NPC's [spawn parameters](npc.md#spawn-parameters). |
| `full` | The arena or zone is at its [NPC limit](npc.md#limits). |
| `limit` | Since 0.17.0: the arena already runs 32 [module spawners](npc.md#host-calls-at-run-time), of all its modules. |
| `dead` | The handle's NPC has died or despawned. |
| `pending` | Since 0.17.0: the handle's NPC is pending: it waits for room and has not spawned. |
| `bot` | The player is a bot. |
| `quota` | Over the [action quota](#action-quota). |

`quest.start` answers instead with the refusal's reason from
[running quests](npc.md#running-quests): `running`, `active`, `limit`,
`repeat`, `cooldown` or `requires`. An argument of the wrong type, or out
of the range given, is a `runtime` error, as everywhere on this page. A
call is checked in this order: its access, its arguments, the
[cost](#costs), then the rest.

Places are a place name of the pack's `places.toml`, a map region's name,
or `{ x, y }` in pixels, each 0–16383.

### Spawning

- `npc.spawn(id, opts)` spawns one NPC and returns its **handle**. `opts`
  is a table: `at` (a place, required: a point, or an area's centre),
  `params` (name → value, the NPC's spawn parameters without `$`) and
  `queue` (default `false`). At the limit it answers `nil, "full"`, or with
  `queue = true` a handle whose NPC is **pending**: it spawns as soon as
  there is room, first come first served, and fires `spawned`.
- `npc.spawn_group(id, opts)` spawns `opts.count` NPCs (1–16) as one group,
  for social aggro and `on_group_cleared`, with the same `at` and `params`.
  It returns a list of handles and the group's number, or spawns none: a
  group never spawns in part.
- `npc.spawner(id, opts)` starts a [spawner](npc.md#spawners) of the module
  with `region` (an area), `max_alive` (1–64), `respawn_s` (0–86400),
  since 0.17.0 `group_size` (1–16, default 1), the ranges of a spawner in
  a pack, and `params`. It returns a spawner handle whose `stop()` ends it;
  its NPCs stay until they die. Since 0.17.0, it is the NPC engine's
  [module spawner](npc.md#host-calls-at-run-time): the zone gives it a
  number, unique among the arena's running spawners and at most
  2147483647, and makes the host call `spawner_add` with the NPC's id
  within its pack (without `<pack_id>/`), and `stop()` makes
  `spawner_stop`. A `region` that is a point or a path, not an area, is
  `nil, "unknown"`. A parameter it leaves out is `nil, "missing_param"`,
  and with 32 module spawners running in the arena it answers `nil,
  "limit"`.
- `npc.find(filter)` returns the handles of the module's NPCs that match
  `filter`, a table with any of `id`, `group` and `alive`, in the order
  they spawned. Others' NPCs are not found.
- `npc.roll_loot(table, opts)` rolls a loot table for `opts.pid`, as the
  engine rolls an NPC's for a contributor with the whole share, and grants
  what is won through the ledger as the engine does. It returns the rows,
  each `{ kind, amount, item, won, roll, need }` as `run_npc`'s `loot`
  event has them. It needs `rewards`, as it pays the player. A bot is
  `nil, "bot"`. Since 0.18.0 it is the NPC engine's `roll_loot`
  [host call](npc.md#host-calls-at-run-time) (npc 0.37.0), with the loot
  table's id within its pack, answered at once, and a player not in the
  module's arena when called is `nil, "unknown"`, as for `rpg.grant`. A
  dead or spectating player in the arena may be paid.

A handle has reads, which work while its NPC lives and answer `nil` after:

| Read | Answer |
|---|---|
| `h:id()` | The NPC id, `<pack_id>/<id>` (also after death) |
| `h:pid()` | Its player id: NPCs fly as players whose table has `bot = true` |
| `h:alive()`, `h:pending()` | Whether it lives; whether it waits for room (both also after) |
| `h:hp()`, `h:hp_max()` | Health, whole numbers |
| `h:pos()` | `x`, `y` in pixels |
| `h:state()`, `h:phase()` | Its behaviour state's id; its phase, from 1, or 0 with none |
| `h:group()` | Its group's number, or `nil` |

Since 0.16.0, a zone may make a spawn when the [run](#calls) that asked
for it ends, not when `npc.spawn` returns, and the NPC's player on a later
tick. So in that run, a handle's `h:pid()`, `h:hp()`, `h:hp_max()`,
`h:state()` and `h:phase()` may answer `nil`, and `h:pos()` answers the
point asked for. It can rely on `h:id()`, `h:alive()` and `h:pending()`.
Once the spawn is made every read answers as the table says, except
`h:pid()`, which may answer `nil` until the NPC's player has joined the
arena.

and actions, which need `spawn` and answer `true`, or `nil, "dead"`:
`h:set_state(state)`, `h:signal(name)`, `h:use_skill(skill, pid)` (`pid`
optional: the target), `h:move_to(x, y)` (it flies there and holds),
`h:say(text)` (a bark, 1–200 bytes), `h:damage(amount, pid)` (`pid`
optional, the credit), `h:heal(amount)`, `h:despawn()` and
`h:set_encounter_open(open)`. An unknown state or skill is `nil,
"unknown"`; since 0.17.0 so are, as the zone knows them when called, a
`use_skill` whose `pid` is not a living player in the arena, a `use_skill`
of a skill that a phase lists in `background`, and a `set_encounter_open`
on an NPC with no `[encounter]`. Since 0.17.0, every action on a pending
handle answers `nil, "pending"` and does nothing: it is not kept for when
the NPC spawns.

Since 0.18.0, `h:damage(amount, pid)` is the NPC engine's `damage`
[host call](npc.md#host-calls-at-run-time) (npc 0.37.0): `amount` is an
integer, 1 or more, which the engine takes as at most 1,000,000. An
`amount` that is not an integer, or is below 1, is a runtime error and does
nothing. An `amount` over 1,000,000 is passed on, and recorded, as given:
the engine applies the cap.

- **With a `pid`** it is that player's hit: it counts toward their share,
  and so their XP and loot when the NPC dies. That pays the player, so it
  needs `rewards` as well as `spawn`; without `rewards` it answers `nil,
  "not_allowed"`. A `pid` that is not a living player in the arena, as
  the zone knows it when called (dead, spectating or gone), is `nil,
  "unknown"`, as for `h:use_skill`. A bot's `pid`, an NPC's included, is
  `nil, "bot"`, as for `rpg.grant`: a bot is never paid. A bot is checked
  first, so a dead or spectating bot's `pid` is `bot`, not `unknown`.
- **With no `pid`** it needs only `spawn`. It gives no one threat or a
  share, and a kill it makes is credited to no one.

A damage the engine blocks (a shield, an invulnerable or friendly NPC, an
encounter locked against the `pid`) still answers `true`: it is not a
refusal, as a `use_skill`'s later `busy` is not. Nor is a refusal the engine
makes when the call takes effect, such as `unknown` for a `pid` who died or
left between the call and the next step: as for the 0.17.0 calls below, it
is not answered or reported to the module.

Since 0.17.0, `h:set_state`, `h:say`, `h:use_skill`, `h:move_to` and
`h:set_encounter_open` are the NPC engine's
[host calls](npc.md#host-calls-at-run-time) of the same names, with the
same arguments, and act as those pages say. The action answers at once,
from what the zone knows when it is called: `true`, or the refusals
above. A refusal the engine makes later, when the call takes effect
(`busy` for `use_skill` or `move_to`, or a `use_skill` dropped before it
starts), is not answered or reported to the module.

Since 0.17.0, an action called in the run that spawned its NPC, where the
zone makes the spawn when that run ends, answers as if the NPC had
spawned, and the zone makes it right after the spawn, in the order called,
before the NPC's first update: the host calls go [with the
spawn](npc.md#host-calls-at-run-time), and the others are applied then,
keeping the order called across both kinds. If the spawn is then refused
(the NPC limit), they are dropped with it, unreported; the module's
`npc.spawn` has already answered.

Since 0.10.0, every player table has **`npc`**: for an NPC, its id as
`<pack_id>/<id>`; for anyone else `nil`. NPCs have `bot = true`
([Bots](#bots)), so modules that leave bots out of kills, streaks and
counts leave NPCs out too, and the ledger refuses them.

### Hooks

`npc.on(id, event, fn)` calls `fn` when `event` happens to an NPC with
that id, spawned by anyone. It returns `true`; registering again for the
same id and event replaces `fn`.

| Event | `fn` gets | Notes |
|---|---|---|
| `spawn` | `h` | |
| `spawned` | `h` | A pending NPC has spawned. |
| `aggro` | `h`, `pid` | |
| `phase` | `h`, `phase` | |
| `damaged` | `h`, `pid`, `amount`, `part` | Summed per NPC, player and part, and called at most 10 times a second per NPC. `part` is `nil` for the body. Since 0.18.0, a host `h:damage` with no `pid` is summed apart, under no player, and called with `pid` `nil` and `part` `nil`; one with a `pid` is summed with that player's hits on the body, with `part` `nil`, never with their hits on a part. |
| `death` | `h`, `contributors` | `contributors` is a list of `{ pid, share }`, `share` in millionths, in pid order. |
| `despawn` | `h` | |
| `talk` | `h`, `pid`, `node` | May return another node's id to send it instead; anything else keeps `node`. |
| `dialogue_action` | `h`, `pid`, `action`, `arg` | |

`npc.on_group_cleared(fn)` calls `fn(group)` when every NPC of a group the
module spawned has died or despawned.

### Script callbacks

The functions an NPC or quest file names for its
[script extension points](npc.md#script-extension-points) are global
functions of its pack's module, looked up when called. A missing function,
or one that fails, answers as no answer does, and a failure records a
handler error.

| Point | Called as | Answer |
|---|---|---|
| condition `script:<fn>` in an NPC | `fn(h)` | truthy or not |
| condition in a dialogue option | `fn(h, pid)` | truthy or not |
| condition in a quest | `fn(q, pid)`, `pid` `nil` with no player | truthy or not |
| behaviour `kind = "script"` | `fn(h)` | a list of moves `{ tick, x, y, speed }`, `speed` optional: the NPC page's move `{ tick, to, speed }` with `to` the point `x`, `y` |
| pattern `script:<fn>` | `fn(h, pid, emitter)`, `pid` the target or `nil`, `emitter` its name or `nil` | a list of shots `{ rot, dx, dy }`, `dx` and `dy` optional |
| step or dialogue option `do = "script"` | `fn(h, pid, arg)`, `pid` `nil` in a step | ignored |
| quest action `script` | `fn(q)` | ignored |

`q` is a table `{ quest, inst, stage, pids }`. Answers are read as
[script hooks at run time](npc.md#script-hooks-at-run-time) says: a move
list in ascending `tick` (whole numbers from 0, `x` and `y` 0–16383,
`speed` 1–10000), at most 64 moves, and a shot list of at most 32 shots
(`rot` 0–39, `dx` and `dy` −1024 to 1024); an answer of another form, or
past those lengths, is no answer. The engine reads a move `{ tick, x, y,
speed }` as the NPC page's `{ "tick", "to": [x, y], "speed" }`, with
`speed` left out when absent, so a script behaviour runs as one described
there.

**Quotas.** A callback runs under the sandbox's limits for one handler.
Conditions, behaviours and patterns only read: in them, every action of
this page (any call that would change something) is a `runtime` error. The
engine makes at most **400 callback calls a second** in an arena, counted
in whole seconds of host time; a call past it is not made and answers as
no answer. A condition is called at most once every 100 ms for one NPC and
function; between calls its last answer stands.

### RPG

- `rpg.xp(pid)` and `rpg.level(pid)` return the player's zone-wide XP
  total and level ([lasting results](npc.md#lasting-results)). The level
  is the zone's, from its own curve.
- `rpg.grant(pid, xp, reason)` adds `xp` (1–1000000) to the total and
  returns the new total; `reason` is 1–64 bytes for the zone's log. A bot
  is `nil, "bot"`, and since 0.16.0 a player not in the module's arena
  `nil, "unknown"`. XP is not the ledger's `experience`, which modules earn
  and spend; a grant never touches it.
- `rpg.flag(pid, name)` reads a player flag, `rpg.set_flag(pid, name, on)`
  sets or clears one of the own pack and returns `true`, or, since 0.16.0,
  `nil, "unknown"` for a player not in the module's arena. Flags are kept
  per pack; a name may be `<pack_id>/<name>` to read a flag of a pack the
  module may use, but only the own pack's are set.
- `rpg.on("level_up", fn)` calls `fn(pid, level)` when a player's level
  rises. Any other event name is a `runtime` error.

### Quests

- `quest.start(id, pid)` starts a quest of a pack the module may use for
  `pid`, as a `start_quest` would, and returns `true` or the refusal.
- `quest.state(id, pid)` returns `none`, `active`, `done` or `failed`.
- `quest.fire(name)` raises a [signal](npc.md#triggers), seen on the next
  tick, and returns `true`.
- `quest.world_flag(name)` returns whether a world flag of the arena is
  set; `quest.world_flag(name, on, secs)` sets or clears it, for `secs`
  (1–86400) or with none for good, and returns `true`.
- `quest.standing(pid, faction)` returns the player's standing with a
  faction, named by its id for the own pack or `<pack_id>/<faction>` for
  any pack the module may use; `quest.standing(pid, faction, amount)` adds
  `amount` (−1000 to 1000) to a faction of the own pack, clamped to −1000
  to 1000, and returns the new value. Changing another pack's faction is
  `nil, "not_allowed"`: each pack's standing is changed only by that pack,
  as each pack's flags are.
- `quest.on(event, fn)` calls `fn` for the own pack's quests: `start`
  (`quest`, `inst`, `pids`), `stage` (`quest`, `inst`, `stage`), `goal`
  (`quest`, `inst`, `goal`, `pid`), `complete` and `fail` (`quest`,
  `inst`, `pids`). Any other event name is a `runtime` error.

### Costs

The changing calls share the [action quota](#action-quota) of 100 a second,
at these costs; a call that would go over answers `nil, "quota"` and does
nothing. Reads, hooks and callbacks' answers cost nothing.

| Call | Cost |
|---|---|
| `npc.spawn` | 5 |
| `npc.spawn_group` | 5, plus 1 per NPC |
| `npc.spawner` | 10 |
| `npc.roll_loot` | 2 |
| a handle action | 1 |
| `rpg.grant`, `rpg.set_flag` | 1 |
| `quest.start` | 2 |
| `quest.fire`, setting a world flag, changing standing | 1 |

## Grants

Since 0.11.0. A zone keeps a **grant store**: what each player holds of the
things a zone hands out by name, such as the `banner`, `skin` and `title`
grants of the [NPC page](npc.md#pack-rewards) and the
[banner page](banners.md#grants-and-choosing). Staff, quests and shops grant
them; with `grants` a module can too. A shop script, for example, can sell a
banner and give it.

`grants` is a table for every module, with three calls:

- `grants.give(pid, kind, item[, reason])` gives the player `item` of grant
  kind `kind`. It answers `true`, or `false` when they held it already and
  nothing changed.
- `grants.take(pid, kind, item[, reason])` takes it back. It answers `true`,
  or `false` when they did not hold it.
- `grants.has(pid, kind, item)` answers whether they hold it.

`kind` is a grant kind's name. `item` is the item's id in that kind: for
`banner`, its ref `<pack_id>/<key>`, or the bare `<key>` where only one of
the zone's banner packs has that key. `reason`, 0–64 bytes, goes to the
zone's log with the change.

**What a module may touch.** The zone lists the kinds modules may use in
`[Grants] ScriptKinds`, words separated by spaces, for example `banner skin`.
It is empty by default, so a zone that lists nothing lets no module grant
anything. A call for a kind it does not list answers `nil, "not_allowed"`,
`has` included.

**Answers.** A call that is refused answers `nil` and a code, and changes
nothing:

| Code | Meaning |
|---|---|
| `not_allowed` | `[Grants] ScriptKinds` does not list the kind. |
| `unknown` | No such player in the arena, or no such item of the kind (a bare key two banner packs have included). |
| `bot` | `give` to a bot. `has` answers `false` for a bot, and `take` takes as for anyone. |
| `quota` | Over the [action quota](#action-quota). |
| `failed` | Since 0.15.0: the zone's grant store could not write the change (a database error, say). |

A pid that is not an integer, a `kind` or `item` that is not a string, or a
`reason` that is not a string of 0–64 bytes is a `runtime` error. A call is
checked in this order: its arguments, the kind against `ScriptKinds`, the
quota, then the rest, and last, for a `give` or `take` that would change
something, the write.

**A change is stored before the call answers.** `give` and `take` write the
change to the grant store before they answer, so `true` means it is stored.
Since 0.15.0, when the store cannot write it, the call answers `nil,
"failed"` and nothing changes: the player holds what they held, `has`
answers as before, and nothing that follows a change happens. A
shop that charges before it gives can refund on `failed`. A `give` or
`take` that answers `false` changes nothing and writes nothing, so it
answers `false` whether or not the store can write.

`give` and `take` cost 1 against the [action quota](#action-quota), whatever
they answer once past it: one refused as `unknown`, `bot` or `failed`, or
answering `false`, costs its unit too. One refused as `not_allowed` is
stopped before the quota and costs nothing, so it answers `not_allowed`
even with the quota used up. `has` is a read and costs nothing.

A grant made with `give` is kept in the zone's grant store under the
player's name, like every grant there and like the banner choice
[banners](banners.md#grants-and-choosing) keeps per player name. It lasts
past the session and the arena: `has` sees it in any later session until
something takes it.

What follows a change is the zone's, as for a grant made any other way: a
player granted a banner while wearing only a still banner wears it at once,
and taking the banner a player wears puts them back on their own sequence
([banners](banners.md#grants-and-choosing)).

## Module manifest

Since 0.4.0. A module MAY have a manifest, `module.toml`, beside its
`main.lua`. It names the module and declares its settings with their types,
so a setup wizard can show a form for them and the server can check the
values before the module runs. A module without a manifest works as before:
it reads its settings with `config.get` and `config.int`, and `settings` is
empty.

The manifest is TOML:

```toml
id = "escort"
name = "Escort"
version = "0.1.0"
api = "0.4.0"
summary = "Escort the beacon along its route before time runs out."
hud = "foundation.escort-hud"

[[setting]]
key = "RoundSecs"
type = "int"
label = "Round length"
help = "Seconds attackers have to reach the first checkpoint."
group = "Timing"
unit = "seconds"
min = 60
max = 3600
default = 300

[[setting]]
key = "BeaconRoute"
type = "path"
label = "Beacon route"
help = "The tiles the beacon travels through, start to end."
group = "Map"
```

| Key | Value | Required |
|---|---|---|
| `id` | The module's name, as the zone's configuration gives it: 1–32 bytes of lower-case letters, digits, `-` and `_`. | yes |
| `name` | What a wizard shows, 1–64 bytes. | yes |
| `version` | The module's own version, `MAJOR.MINOR.PATCH`. | yes |
| `api` | The version of this page the module is written for, `MAJOR.MINOR.PATCH`. | yes |
| `summary` | One line on what it does, at most 200 bytes. | no |
| `pack` | The pack id its `DATA` traffic uses when the zone's configuration names none. | no |
| `hud` | The id of the [HUD pack](game-hud.md) it is drawn for, when the zone's configuration names none for the arena ([HUD](#hud) has the order). | no |
| `setting` | The settings, an array of tables, at most 64. | no |
| `npc` | 0.10.0: `true` for the server half of an NPC pack ([NPC access](#npc-access)). Default `false`. | no |
| `npcs` | 0.10.0: the NPC packs, other than its own, whose NPCs the module uses: an array of at most 16 pack ids without repeats. Default `[]`. | no |
| `npc_access` | 0.10.0: what it may change: an array without repeats of `"spawn"`, `"rewards"` and `"quests"`. Default `["spawn"]`. Another name, a repeat, or a value that isn't an array of strings is refused, as for `uses`. | no |
| `uses` | 0.8.0: what the module asks the zone for, an array of names without repeats. This version defines one, `"matchmaking"` ([Matchmaking](#matchmaking)). A name it doesn't define, a repeat, or a value that isn't an array of strings breaks this rule: unlike an unknown key, an unknown use is refused, because the module would run without something it needs. | no |

`pack` and `hud` are pack ids as the [pack format](pack-format.md#manifest-fields)
has them: 1–64 bytes of lower-case letters, digits, `.`, `_` and `-`.

A server refuses to load a module whose manifest is not valid TOML, breaks a
rule on this page, has an `id` other than the module's name, or has an `api`
the server does not implement, and says why in its module status. A server
implements an `api` with its own major version and a minor version no newer
than its own; the patch version does not matter. A server implementing
0.4.0 takes 0.3.0, 0.4.0 and 0.4.1, and refuses 0.5.0 and 1.0.0. Keys the manifest does not define are
ignored, so later versions can add some.

### Settings schema

Each `[[setting]]` table declares one setting of the arena's `[<module>]`
section:

| Key | Value | Default |
|---|---|---|
| `key` | The setting's name, 1–64 bytes of letters, digits and `_`. Two settings whose keys differ only in case are not allowed. | required |
| `type` | One of the [setting types](#setting-types). | required |
| `label` | What a wizard shows, 1–64 bytes. | required |
| `help` | A sentence on what it does, at most 200 bytes. | `""` |
| `group` | The heading a wizard shows it under, at most 32 bytes. | `""` |
| `default` | The value used when the arena gives none, or one that is not valid, in the TOML form of its type. | see below |
| `advanced` | A wizard hides it until asked. | `false` |
| `show_if` | `{ key = "...", equals = ... }`: a wizard shows it only while the setting `key` (another setting of this manifest) has the value `equals`. | none |
| range keys | As each type allows. | as each type says |

Every setting of a type that is not map-bound MUST have a `default` that is
a valid value. A map-bound setting may have none; it is then required.
`advanced` and `show_if` are for the wizard only: the server reads every
setting the same way whatever they say.

### Setting types

The text form is what the arena's configuration holds, with spaces around
it and around each separator ignored. The TOML form is that of `default`.
The value is what [`settings`](#reading-settings) gives the module.

| Type | Text form | TOML form | Value | Range keys |
|---|---|---|---|---|
| `int` | an optional `-` and decimal digits | integer | integer | `min`, `max` (default −2147483648 and 2147483647), `unit` |
| `number` | an optional `-`, decimal digits, and optionally `.` and more digits | integer or float | number | `min`, `max` (default ±1000000000), `unit` |
| `bool` | `1`, `yes`, `true` or `on`; `0`, `no`, `false` or `off`; any case | boolean | boolean | |
| `choice` | one of `choices`, any case | string | that choice, as `choices` spells it | `choices`: 1–32 distinct strings of 1–32 bytes, differing in more than case |
| `text` | any text | string | string | `max`: 1–200 bytes, default 64 |
| `freq` | decimal digits, 0–9999 | integer | integer | |
| `region` | a region name | string | the name | |
| `regions` | region names separated by `,` | array of strings | array of names | `min`, `max`: how many, 1–16, default 1 and 16 |
| `staged_regions` | stages separated by `;`, each one or more region names separated by `,` | array of arrays of strings | array of stages, each an array of names | `min`, `max`: how many stages, 1–16, default 1 and 16; each stage has 1–8 names |
| `point` | a tile `tx, ty`, each 0–1023 | `[tx, ty]` | `{ x, y }`, the tile's centre in world pixels | |
| `path` | tiles separated by `;` | array of `[tx, ty]` | array of `{ x, y }` | `min`, `max`: how many tiles, 2–64, default 2 and 64 |
| `stops` | point numbers of a path, from 0, separated by `,`, in increasing order | array of integers | array of integers | `path`: the key of a `path` setting, required; `min`, `max`: how many, 0–16, default 0 and 16 |

The map-bound types are `region`, `regions`, `staged_regions`, `point`,
`path` and `stops`. A value is valid when it has the text form, is within
the range keys (`min` and `max` inclusive), names only regions the arena's
map has (none twice in a `regions` value or in one stage), and, for
`stops`, numbers only points of its path's value. A `text` value is valid
UTF-8 of at most `max` bytes. A tile's centre is `16 × t + 8` on each axis.

Range keys MUST be in range themselves, `min` at most `max`, and a `default`
MUST have its type's TOML form and be within the range keys. A
`show_if.key` MUST name another setting, and `show_if.equals` MUST have
the TOML form of that setting's type (and, for a type that is not
map-bound, be within its range keys). `unit` is at most 16 bytes. A
manifest that breaks any of these is refused.

### Reading settings

When the module loads, the server reads each setting in manifest order,
except that a `stops` setting is read after the path it names:

1. A value in the arena's `[<module>]` section, the key matched without
   regard to case, is used if valid.
2. Otherwise, the `default` is used if valid. A value that was there but
   was not valid gives a warning, `invalid`. A map-bound `default` that
   names something the map lacks is not valid.
3. Otherwise (a map-bound setting with no valid value), the module does not
   load, and the server's module status says which setting.

A key in the section that the manifest does not declare gives a warning,
`unknown`. If the section spells a declared key more than one way (`N` and
`n`), the spelling that sorts first bytewise is read, and each other
spelling gives an `unknown` warning. The server shows the warnings in its module status, and keeps
running the module. A missing value with a valid default is not a warning:
defaults are what settings normally have.

`settings` is a read-only table: `settings[key]` (by the manifest's
spelling of `key`) is the value, or `nil` for a key the manifest does not
declare. Assigning to it is a `runtime` error. A table value is a fresh copy
each time it is read, so changing it changes nothing. Its contents cannot
be listed with `pairs`; a module reads the keys it declared. `config.get`
and `config.int` keep working and return the section's raw text.

## Lifecycle

A module loads when its arena or the zone starts. Its main chunk registers
handlers; it has no load hook. On [reload](lua-sandbox.md#reload), the new
main chunk runs, then the old version's `module.unload` handlers, and the new
handlers replace the old. If the new chunk fails, the old handlers stay.
The same goes for [commands](#commands) and the [flag game](#flags): the
new main chunk adds its own commands and takes the flags as if the old
version had none, and only when it succeeds do the old version's commands
and flag game end. If it fails, the old ones stay. Since 0.8.0 the same goes
for [match types](#playing-a-match-type); when the new chunk succeeds, the old
version's running matches end as unrated draws.
A disabled module's handlers are not called, and its requests are allowed.
If a module is disabled by an overrun during an event, its remaining handlers
for that event are skipped.

## Operations

The [`run`](lua-sandbox.md#operations) operation with `profile` `"server"`.
`host` is the test server's state: `players` (the list `server.players()`
returns) and `store` (the saved data at start). An `event` step fires an
event. Its outcome is always values: `[allowed]` for a request, or empty for a
notice, so the host's decision is visible even when handlers fail. Each
handler that fails adds an effect `{ "handler_error": class }` at that point,
and the next handler runs. For a module that is not running, a request
outcome is `[true]` with no effects. Effects, besides `print`:

- `{ "send": { "to", "payload_hex" } }`
- `{ "message": { "to", "text" } }`
- `{ "arena_message": text }`

Since 0.3.0, `host` may also have:

| Member | Meaning | Default |
|---|---|---|
| `players[]` `x`, `y`, `alive`, `flags`, `points` | What `server.player` and `score.get` return. | 0, 0, `true`, 0, 0 |
| `arena` | The arena name. | `"test"` |
| `flags` | The list `flags.list()` returns. | `[]` |
| `balls` | The list `balls.list()` returns. | `[]` |
| `config` | The module's settings, key → string. | `{}` |
| `commands` | Command names the server already has. | `[]` |
| `flags_taken` | Another module runs the arena's flags. | `false` |

`server.now()` is host time. The test host records actions as effects and
does not apply them: `server.player`, `flags.list` and `balls.list` keep
returning what `host` says, except that `flags.take(count)` replaces the
host's flags with `count` flags off the map. Effects of 0.3.0:

- `{ "set_freq": { "pid", "freq" } }`, `{ "set_ship": { "pid", "ship" } }`,
  `{ "warp": { "pid", "x", "y" } }`, `{ "reset": pid }`
- `{ "prize": { "to", "prize", "count", "freq" } }`: `to` is a pid or
  `"arena"`; `freq` is `null` unless `server.prize_arena` gave one.
- `{ "score": { "pid", "points" } }`
- `{ "flags_take": count }`, `{ "flag_place": { "id", "x", "y", "freq" } }`
  (`freq` `null` for neutral), `{ "flag_give": { "id", "pid" } }`,
  `{ "flag_remove": id }`
- `{ "ball_place": { "id", "x", "y" } }`
- `{ "command_add": name }`
- `{ "hud": payload_hex }`: the [game HUD](game-hud.md) message the call
  produced. The test host does not rate-limit `HUD_STATE`, so every
  `hud.state` call records one.

New events are fired with `event` steps, with the arguments in the
[Events](#events) table.

The [`game` step](lua-sandbox.md#operations) gives the server a game event,
as its game code would see it. The host applies the rules in
[Events](#events) and fires `player.kill` or `chat.message` if the event is
delivered. The outcome is that of a notice: empty values, with handler
errors as effects. If the event is not delivered, there are no effects.

- `{ "game": "kill", "data": { "killer", "killed", "bounty", "flags" } }`
- `{ "game": "chat", "data": { "kind", "from", "text", "freq" } }`. `kind`
  is one of `"public"`, `"team"`, `"freq"`, `"private"`, `"remote"`,
  `"channel"` or `"command"`. `from` is the sender's player table, and
  `freq` is the frequency for `"team"` and `"freq"` (else `null`).
Since 0.3.0, two more game steps decide delivery:

- `{ "game": "flag_touch", "data": { "player", "flag" } }`. If the
  module runs the flag game, `flag.touch` is asked and the outcome is
  `[allowed]`, as for a request. Otherwise no handler runs and the outcome
  is `[true]`: the arena's own flag game decides.
- `{ "game": "command", "data": { "from", "name", "args" } }`, a
  player using `?name args`. If the module added `name`, its function runs
  with `from` and `args`; otherwise nothing runs. The outcome is that of a
  notice.

### Operations since 0.4.0

`host` may also have:

| Member | Meaning | Default |
|---|---|---|
| `manifest` | The text of the module's `module.toml`. | none: no manifest |
| `regions` | The map's regions: name → array of tiles `[tx, ty]`. | `{}` |

With a `manifest`, the host reads the settings from `config` and `regions`
as [`parse_settings`](#parse_settings) does before the main chunk runs. If
they refuse (`bad_manifest` or `unbound`), the module does not load: the
load outcome is `{ "error": "disabled" }` and every step is that of a module
that is not running. Otherwise each warning is an effect at the start of the
load outcome, in the order `parse_settings` lists them:
`{ "setting_warning": { "key", "problem" } }`. The host's `api` is this
page's version.

`map.pick` on the test host is random, as on a server; vectors check it on
one-tile regions or with `map.contains`. Effects of 0.4.0:

- `{ "arena_message": { "text", "sound" } }` for an arena message with a
  sound other than 0. Without one, the effect is `{ "arena_message": text }`
  as before.
- `{ "hud": payload_hex }` for `hud.marker` and `hud.track` too, one for
  every call, without the rate limit.

One more game step decides delivery:

- `{ "game": "flag_win", "data": { "freq", "points" } }`, the arena's own
  flag game won. If the module runs the arena's flag game
  ([`flags.take`](#flags)), the arena has no flag game of its own and
  nothing runs. Otherwise `flag.win` fires. The outcome is that of a
  notice.

### Operations since 0.5.0

`host` may also have:

| Member | Meaning | Default |
|---|---|---|
| `ledger` | The test ledger, below. | none: the module has no ledger access |
| `pstore` | Per-player data at start: player name → key → string. | `{}` |
| `store_mode` | `"module"` or `"none"`, as a bundle's `[uses] store`. | `"module"` |

`ledger` has:

| Member | Meaning | Default |
|---|---|---|
| `access` | The module's access: `earn_per_player_hour`, `spend_per_player_hour`, `items`, `items_per_player_hour`, as in a bundle's `[uses] ledger`. | `null`: no access |
| `cap` | The per-call cap: `money`, `exp`, `items`. | 1000000, 1000000, 1000 |
| `catalog` | Item key → the most a hull holds. | `{}` |
| `wallets` | pid (as text) → `{ money, exp, items }`, `items` being hull (as text) → key → count. A player without an entry has no wallet. | `{}` |
| `here` | The ledger runs in the module's arena. | `true` |
| `fail` | Every change fails to store. | `false` |

The test ledger applies its changes, so later calls see them, and records
each as an effect:

- `{ "wallet": { "pid", "money", "exp", "reason", "notice" } }`: `money` and
  `exp` are the change as applied, negative for a debit, and `notice` is
  `{ "kind", "text" }` or `null`.
- `{ "item": { "pid", "key", "ship", "delta", "count", "reason" } }`: `delta`
  is negative for a take, and `count` is the new count.

Limits use host time (`at_ms`): a change made at `a` counts at `t` when
`t − 3600000 < a ≤ t` for the hourly limits, and `t − 1000 < a ≤ t` for the
20-per-second limit.

### Operations since 0.6.0

`host.players[]` may have **`bot`**, default `false`: what `server.players()`,
`server.player` and the ledger see. A player table in an `event` step's
`args` or a `game` step's `data` may have `bot` too; one without it reaches
the module with `bot` `false`. A ledger call on a pid whose `host.players[]`
entry has `bot` `true` is `not_allowed`, whether or not the test ledger has a
wallet for it.

### Operations since 0.7.0

`ledger` may also have **`ids`**: item key → its number in the catalogue,
what `items.info` returns as `id`. It names every key in `catalog` or is
absent; a vector with `ids` for only some keys, or for a key not in
`catalog`, is invalid. Without it, the keys are numbered by their place
among the catalogue's keys sorted bytewise, from 1.

`server.send_large` records the effect
`{ "send_large": { "to", "len", "sha256_hex" } }`: `to` as for `send`,
`len` the payload's length, and `sha256_hex` its SHA-256. The byte budget
counts, for `to` `"arena"`, every player in `host.players`. A refused send
records nothing.

A transaction records its changes as the single calls do, in step order,
each `wallet` and `item` effect with one more member, `txn`: the
transaction's id. The test host numbers transactions 1, 2, 3 … in the order
they are applied; one that changes nothing takes no number and records
nothing. With `ledger.fail`, a transaction answers `nil, "failed"` and
records nothing. The test host checks the 20-per-second limit as the
ledger does: each recorded change counts one, and a transaction that
changed nothing counts one.

### Operations since 0.8.0

`host` may also have **`matchmaking`**, the test zone's matchmaking:

| Member | Meaning | Default |
|---|---|---|
| `taken` | Match types the zone already has. | `[]` |
| `withheld` | The zone's configuration withholds matchmaking from the module. | `false` |

`mm` is a table when the manifest's `uses` has `"matchmaking"`, `host` has
`matchmaking`, and `withheld` is `false`; otherwise it is `nil`.

`game` steps hand the module's matches to it, as the zone's matchmaking
would. Numbers in their `data` reach the module as Lua integers. `data.id`
names the match, and the step's outcome is that of a notice
(empty values), except for `match_decided`:

- `{ "game": "match_start", "data": match }`: `match` as `on_start` gets it
  (`time_limit` `null` for none), of a type the module plays (a vector that
  starts any other type is invalid). The match is running from then, and
  `on_start` runs.
- `{ "game": "match_return", "data": { "id", "pid" } }`,
  `{ "game": "match_lagout", "data": { "id", "freq", "name" } }`,
  `{ "game": "match_slot_open", "data": { "id", "freq", "name" } }`,
  `{ "game": "match_sub", "data": { "id", "freq", "replaced", "pid" } }`,
  `{ "game": "match_tick", "data": { "id" } }` and
  `{ "game": "match_time_up", "data": { "id" } }` run the callback of that
  name. A match's slots are held by the pids in its `teams`.
  `match_sub`'s `replaced` is the name, in `host.players`, of the player
  whose slot `pid` takes: from `on_sub` on, calls name `pid`, not that
  player.
- `{ "game": "match_decided", "data": { "id" } }` runs `decided`; the
  outcome's values are `[true]` or `[false]`.
- `{ "game": "match_cancel", "data": { "id" } }`: the zone cancels the match.

A step for a match that isn't running, or whose callback the mode doesn't
have, runs nothing; `match_decided` then answers `[false]`. A
`match_time_up` for a running match whose mode has no `on_time_up` still ends
it. Calls record effects:

- `{ "mm_score": { "id", "freq", "score" } }`
- `{ "mm_lives": { "id", "pid", "lives" } }`, `lives` 255 for no limit
- `{ "mm_end": { "id", "winner", "reason", "rated" } }` when a match ends,
  however it ends, at the point it ends: `winner` `null` for a draw, `reason`
  the name, and `rated` `true` for `mm.finish` (a result the queue may rate)
  and `false` for the zone's unrated draws (`time_limit` without a finish, and
  `cancelled`). The test host doesn't forfeit matches itself.

A callback that fails adds `{ "handler_error": class }` and then the
match's `mm_end`. For `on_end`, which runs after the match ended, and for
`decided`, whose error only means no, it adds the `handler_error` alone. `on_end`'s effects follow the `mm_end` in the same step.
A `reload` step whose new chunk succeeds records the running matches'
`mm_end` effects after the old version's `module.unload` effects, in the
order the matches started. A module disabled by a callback's overrun records
that callback's `handler_error` and its match's `mm_end`, then the other
running matches' `mm_end`, in the order they started. When the module is
disabled during a step whose outcome is an error and has no effects (a
`call` step, say), its matches end all the same but nothing records it; later
steps for them run nothing.

### Operations since 0.10.0

`host` may also have **`npc`**, the test zone's NPC engine. Without it the
zone has none, and `npc`, `rpg` and `quest` are `nil`.

| Member | Meaning | Default |
|---|---|---|
| `packs` | Pack id → what the pack has: `npcs` (id → `{ "params", "hp", "initial", "states", "skills" }`, the spawn parameters without `$`, health, first state, and the state and skill ids; since 0.17.1 also `background`, the skill ids a phase lists in `background`, default `[]`, and `encounter`, whether the NPC has an `[encounter]`, default `false`), `loot` (table → its drops, each `{ "kind", "amount", "item", "chance" }`, `chance` a whole percentage), `quests` (id → the reason `quest.start` is refused, or `null` to start it) and `places` (name → `[x, y]`, a point; since 0.17.0 also `{ "area": [x, y] }`, an area with that centre). | `{}` |
| `own` | The own pack's id. | the manifest's `id` |
| `admitted` | `[Lua] NpcModules` admits the module. | `true` |
| `limit` | NPCs that may be alive. | `24` |
| `rolls` | The loot draws, each 1–100, taken in order. | `[]` |
| `players` | pid (as a string) → `{ "xp", "level", "flags", "quests", "standing" }`: XP and level (0 and 1), flags as `<pack_id>/<name>`, quest id → state, faction as `<pack_id>/<faction>` → value. | `{}` |
| `world` | The world flags set. | `[]` |
| `callback_limit` | Callback calls an arena makes in one second; a vector may lower it to show the limit with few steps. | `400` |
| `spawner_limit` | Since 0.17.0: module spawners that may run at once; a vector may lower it to show the limit with few calls. | `32` |
| `late_spawn` | Since 0.16.0: spawns are made when the run that asked for them ends, as a zone may make them. In that run, a handle's `pid`, `hp`, `hp_max`, `state` and `phase` answer `nil`, its NPC's player is not yet in `server.players()`, and its `npc_spawn` records `pid` `null`; from the next step on they answer as usual. | `false` |

The test host keeps what the calls change (XP, flags, standing, world
flags, quest states it starts as `active`) so that later reads see it, but
runs no NPC: a spawned NPC stays at its place, with full health, in its
first state and phase 0, until a step says otherwise. Handles are numbered
1, 2, 3 … in the order the calls made them; a refused call makes none. An
NPC's player has the pid 99 plus its handle's number, and while it lives
(since 0.16.0, with `late_spawn`, from the step after its spawn) it is in
`server.players()` and `server.player`, with the NPC's `name`, ship 0,
frequency 9999, its place, `bot = true` and `npc`. The test host keeps the
callback limits of [Quotas](#script-callbacks) on `npc_script` steps, by
host time: a condition step less than 100 ms after the last call for the
same handle and function answers the last answer without calling, and a
step past `callback_limit` calls in one whole second makes no call and
answers no answer (`false` for a condition, `null` for a behaviour or
pattern, empty values for the others). Calls record effects:

- `{ "npc_spawn": { "handle", "id", "pid", "x", "y", "params", "group" } }`,
  `id` as `<pack_id>/<id>`, `params` as given (`{}` for none), `group`
  `null` outside a group; `{ "npc_pending": { "handle", "id" } }`
- `{ "npc_action": { "handle", "do", ... } }`, `do` the method's name
  without `h:` and its arguments by the names above (`state`, `name`,
  `skill`, `pid`, `x`, `y`, `text`, `amount`, `open`), `null` for one left
  out
- `{ "spawner": { "number", "id", "region", "max_alive", "respawn_s",
  "group_size", "params" } }` (since 0.17.0 with `group_size`, 1 when not
  given), `{ "spawner_stop": number }`
- `{ "loot": { "pid", "table", "kind", "amount", "item", "roll", "need",
  "won" } }` for each drop, `table` as `<pack_id>/<table>`; `need` is the
  drop's `chance`, and the draw is won when `roll ≤ need`
- `{ "rpg_grant": { "pid", "xp", "reason", "total" } }`,
  `{ "rpg_flag": { "pid", "name", "on" } }`
- `{ "quest_start": { "quest", "pid" } }`, `{ "quest_signal": name }`,
  `{ "world_flag": { "name", "on", "secs" } }`,
  `{ "standing": { "pid", "faction", "amount", "value" } }`

Names in effects are written in full, `<pack_id>/<name>`. A refused call
records nothing.

`game` steps play the engine's side:

- `{ "game": "npc", "data": { "event", "handle", ... } }` calls the module's
  `npc.on` function for that event and the handle's NPC id, with the
  members of the [Hooks](#hooks) table (`contributors` as a list of `{
  "pid", "share" }`). `death` and `despawn` end the NPC first, and then
  call `on_group_cleared` when it was its group's last. `spawned` makes a
  pending NPC spawn first, recording its `npc_spawn`. For `talk` the
  outcome's values are `[node]`, the node that will be sent; for the others,
  empty.
- `{ "game": "npc_script", "data": { "point", "fn", ... } }` calls a script
  callback: `point` is `condition`, `dialogue_condition`,
  `quest_condition`, `behaviour`, `pattern`, `step`, `dialogue_action` or
  `quest_action`, with the arguments of [Script callbacks](#script-callbacks)
  as `handle`, `pid`, `emitter`, `arg` and `q`. The values are `[answer]`:
  `true` or `false` for a condition, and the move or shot list as read,
  with every member (`speed` `null` when absent, `dx` and `dy` 0), or
  `null` for no answer; for the others, empty.
- `{ "game": "level_up", "data": { "pid", "level" } }` and
  `{ "game": "quest", "data": { "event", ... } }` call the `rpg.on` and
  `quest.on` functions, with the members of their tables.

### Operations since 0.11.0

`host` may also have **`grants`**, the test zone's grant store. Without it
the store holds nothing and no kind is listed, so every grants call is
`not_allowed`.

| Member | Meaning | Default |
|---|---|---|
| `items` | Kind → the ids of the items the zone has of it, in full (`<pack_id>/<key>` for a banner). A bare key is matched against the `banner` ids. | `{}` |
| `script_kinds` | The kinds `[Grants] ScriptKinds` lists. | `[]` |
| `held` | pid (as a string) → what the player holds, each `<kind>:<item>`. | `{}` |
| `write_fails` | Since 0.15.0: `true` makes the store refuse every write, so a `give` or `take` that would change something answers `failed`. | `false` |

The test host keeps what `give` and `take` change, so later calls see it.
They record effects, with `item` in full and `reason` `null` when left out:

- `{ "grant_give": { "pid", "kind", "item", "reason" } }`
- `{ "grant_take": { "pid", "kind", "item", "reason" } }`

A call that answers `false` or is refused records nothing.

### Operations since 0.12.0

`host` may also have **`groups`**, the zone's group definitions: group →
`{ "level", "caps" }`, the group's level and its capabilities. Default `{}`.
`mod`, `smod` and `sysop` rank as named, `arenaowner` as `smod` and
`arenacomod` as `mod`: their entries give `caps` only, and a vector that
gives one of them a `level` is invalid. Any other group ranks at its
`level`, `"default"` when it has none or is not in `groups`; a group not in
`groups` has no capabilities.

`host.players[]` may also have:

| Member | Meaning | Default |
|---|---|---|
| `group` | The zone-wide group. | `"default"` |
| `arena_group` | The staff list's group for the module's arena, given directly. | from `staff` |
| `record` | `"owner"` or `"comod"`: the player's place in the arena's `active` record. | none |

Since 0.12.1, `host` may also have **`staff`**, the staff list's arena
entries: a base name, or `(public)`, → pid (as a string) → group. Default
`{}`. A player without `arena_group` takes their group from the entry for
`host.arena`'s base name, or from `(public)` when `host.arena` is all
digits, as [Staff levels](#staff-levels) says; an entry under any other
name, the copy's own name included, does not count. A vector that gives a
player both `arena_group` and a `staff` entry for the arena is invalid.

Since 0.13.0, `host` may also have **`record_arena`**, the arena the
`active` record names; default `host.arena`. Players' `record` counts only
when `record_arena` is `host.arena` or its base name, as
[Staff levels](#staff-levels) says, and then gives both the record's group
and its grant; otherwise no player has either.

`host` may also have **`owner_script`**, default `false`. When `true`,
the module runs as an owner script would for staff levels: `player.level`
and `player.has` are `nil`, and a command's `level` counts only each
player's `record`, as [Owner scripts](#staff-levels) says. It changes
nothing else in the test host.

`player.level` and `player.has` answer from these, by the rules of
[Staff levels](#staff-levels); nothing in a vector changes them. A
`command` game step for a command added with a `level` that `from` is below
runs nothing and records
`{ "command_denied": { "to", "name" } }`, `to` being `from`'s pid; a
`from` that `host.players` does not list is at `default`. The outcome is
that of a notice.

### Operations since 0.14.0

`host` may also have **`objects`**, the module's objects: the `object`
numbers its bundle's graphics slots declare, in any order. Default `[]`.
And **`clashed`**: those of them that another feature in the arena declares
too. Default `[]`; a number not in `objects` makes the vector invalid. An
`lvz` call that changes an object records one effect:

- `{ "lvz_show": { "object", "to" } }`, `{ "lvz_hide": { "object", "to" } }`
- `{ "lvz_move": { "object", "x", "y", "to" } }`

`to` is the pid, or `"arena"` for a call without one. A refused call
records nothing. The test host keeps no object state beyond which numbers
were changed and the new chunk's calls during a reload: every call that
answers `true` records its effect, even one that changes nothing a player
would see. Its objects are taken to be in the graphics file alone, so the
level files' state of each is hidden, where the file put it. When the module stops, the step
records `{ "lvz_restore": [numbers] }`, each number once, in ascending
order, and nothing when there are none:

- A `reload` step whose new chunk succeeds records it after the old
  version's `module.unload` effects, with the numbers a call answered
  `true` for since the module last started, less those the new chunk's
  calls answered `true` for. Those count from then on, for the next stop.
  After it, for each number the new chunk's calls answered `true` for, in
  ascending order, the step records what everyone in the arena is sent:
  `{ "lvz_resend": { "object", "shown", "x", "y" } }`, where `shown` is
  the new chunk's last call without `pid` that showed or hid it (`false`
  if none), and `x` and `y` are its last `lvz.move` without `pid`, or
  `null` for where the file put it. What a player the new chunk changed it
  for with `pid` is sent on top is not recorded.
- A `reload` step whose new chunk fails records none; the numbers the
  failed chunk's calls answered `true` for count as the old version's.
- A step during which the module is disabled records it after the
  `handler_error` that disabled it, with every number a call answered
  `true` for since the module last started, the step's own calls included.
  When the module is disabled during a step whose outcome is an error and
  has no effects (a `call` step), its objects are put back all the same,
  but nothing records it, as for its [matches](#operations-since-080).
- A main chunk that fails at first load has an error outcome and no
  effects: what it changed is put back, and nothing records it.

### parse_settings

**`parse_settings`** reads a module's settings by its manifest, as
[Reading settings](#reading-settings) says. Input:

| Member | Meaning |
|---|---|
| `manifest` | The text of `module.toml`. |
| `config` | The arena's `[<module>]` section, key → text. Optional, default `{}`. |
| `regions` | The names of the map's regions. Optional, default `[]`. |

The result is `{ "values": { key: value }, "warnings": [ { "key", "problem" } ] }`,
with every declared setting in `values` under the manifest's spelling of its
key, values in the JSON form of the [`run` values](lua-sandbox.md#operations)
(a point is `{ "x", "y" }`). `warnings` lists `invalid` warnings in manifest
order, then `unknown` ones, with the key as the section spells it, sorted
bytewise. The checks of the manifest's top-level keys apply too, except the
`id` check against the module's name; an `api` this page's version does not
implement, by the rule in [Module manifest](#module-manifest), is
`bad_manifest`.

### Errors

| Code | Meaning |
|---|---|
| `bad_manifest` | The manifest is not valid TOML or breaks a rule of [Module manifest](#module-manifest), [Settings schema](#settings-schema) or [Setting types](#setting-types). |
| `unbound` | A map-bound setting has no valid value and no valid default. |

## Security considerations

- Modules are code the zone owner installs; the sandbox still applies, so a
  bad module cannot take the server down.
- A module decides requests but cannot reach the server's own state beyond
  the API.
- Game events carry the zone's open chat only. A module never sees private
  messages, messages between zones, chat channels or commands, so a module
  cannot be used to read players' private conversations.
- Requests fail open: a broken or disabled module never stops players from
  playing as they would without it. A disabled module's flag game ends and
  the arena's own flags come back.
- Game actions are bounded: ranges are checked, a module reaches only its
  own arena, and the [action quota](#action-quota) stops a module from
  flooding players with warps, prizes or HUD messages.
- A module may name only the map object numbers its own bundle declares
  ([Map objects](#map-objects)); any other number is refused, never
  ignored. The bound is on numbers: an object with the same number in the
  arena's other level files, the zone's or a mode's own, is shown, hidden
  or moved with it, since the zone link does not check level files
  ([Clashes](zone-link.md#feature-graphics)). A number two features
  declare, which only a sysop's feature ops can install, answers `clash`
  and is never sent. When the module stops (reload, unload or disabled),
  what it changed goes back to what the level files give, except, on a
  reload, what the new version has already changed. The pictures are
  checked by the zone, so a
  module only shows, hides and places them.
- Commands a module adds cannot replace the server's own, so a module
  cannot intercept staff commands.
- `player.level` and `player.has` read a player's groups in the module's
  arena only, and change nothing. A module can't raise anyone's level: a
  command's `level` only narrows who may use it, and the server, not the
  module, checks it before `fn` runs. A player below it is answered as for a
  server command they may not run, and command discovery leaves the command
  out of their list, so neither tells them the command exists.
- An owner script has neither `player.level` nor `player.has`, and the
  `level` of a command it adds counts only the arena's record, so an arena
  owner can't learn through the script log which players are the zone's
  staff: neither by asking, nor by a command whose function runs only for
  staff. Its levelled commands run only for the record's owner and co-mods,
  whom the owner already knows.
- A manifest is data: the server parses it without running anything, and
  every length, count and range in it is bounded, so a wizard can show a
  form for a module it has not run.
- Settings are checked before the module runs, so a module gets values of
  the types it declared, and a map-bound setting that the map cannot satisfy
  stops the module from loading rather than leaving it to fail later.
- A module never writes a balance. The ledger applies its calls within the
  module's declared access, a per-call cap and rolling hourly limits per
  player, and records each change with the module's id and reason, so a
  buggy or hostile module can move only what the zone allowed it, and every
  move can be traced to it. A refused call changes nothing.
- `items.take` has no hourly limit in this version: a module listed for an
  item can take any number of it from a player, within the per-call cap and
  the 20-per-second limit. A later version may add one. Zones should list
  items in a module's access only if it should be able to take them.
- A bot can't hold money a module pays: the ledger refuses every call on a
  bot, so a module that counts bot kills by mistake still can't pay a bot.
- A transaction is all or nothing, so a module can't leave a purchase half
  done: money taken and no item given, or the reverse. Each step is checked
  against the module's access and limits as its single call would be, and
  the rows share a `txn` id, so every part of a trade can be traced.
- A transaction moves no more than single calls could. The worst case is
  the same as for single calls: 20 changes a module in any 1000 ms, and in
  one transaction, per player and per direction, at most one per-call cap of
  money, of exp and of items. Sixteen steps can reach sixteen players, each
  within their own cap and hourly limits.
- `server.send_large` is bounded by size and by a per-player byte budget
  shared by every module, so modules can't use it to flood a client.
- `pstore` is bounded per player and per module, and reaches only players in
  the module's arena; a module can't read another module's data.
- A matchmaking mode is bounded like any module code: each callback is one
  call with the per-call budget, all of them share the per-second budget,
  and `mm.score`, `mm.lives` and `mm.finish` share the action quota. A
  mode that fails, overruns or is reloaded ends its matches as unrated
  draws, and the zone releases the players, so a broken mode costs no one a
  rating and strands no one in a match. Scores and lives are bounded to what
  `MATCH_STATE` carries.
- A module plays only match types the zone doesn't already have, so it
  can't take over a built-in mode or another module's, and it reaches only
  its own running matches. The zone, not the module, runs queues,
  readiness, substitutes and ratings, and `mm` is present only for modules
  that ask for it in their manifest and that the zone allows.
- `grants` reaches only the grant kinds the zone lists in `[Grants]
  ScriptKinds`, which is empty by default, and only players in the module's
  arena. A zone that lists a kind trusts every module it runs with it.
  `give` and `take` share the action quota, and bots are never granted.
- `server.player` gives a module positions of every player in its arena.
  That is the server's own knowledge; a module sends a client only what its
  author chooses, and a zone owner installs modules knowingly.

## Changes

- **0.18.1**: wording: `damaged` is summed per NPC, player and part, and
  `h:damage` checks a bot before an `unknown` player, so a dead or
  spectating bot's `pid` is `bot`.
- **0.18.0**: `h:damage` and `npc.roll_loot` are the NPC engine's
  `damage` and `roll_loot` [host calls](npc.md#host-calls-at-run-time)
  (npc 0.37.0).
  - `h:damage`'s `amount` is an integer, 1 or more (else a runtime
    error); one over 1,000,000 is passed on as given, for the engine to
    cap.
  - `h:damage` with a `pid` credits that player's share, XP and loot, so
    it needs `rewards` as well as `spawn` (`nil, "not_allowed"` without).
    A `pid` not a living player in the arena (dead, spectating or gone)
    is `nil, "unknown"`, and a bot's is `nil, "bot"`. With no `pid` it needs only `spawn`, gives no
    threat or share, and its kill is credited to no one; `damaged` then
    gets `pid` `nil`. A blocked damage still answers `true`.
  - `npc.roll_loot` answers `nil, "unknown"` for a player not in the
    module's arena, as `rpg.grant` does; a dead or spectating player there
    may be paid.
  - The `rewards` and `unknown` rows say so.
- **0.17.1**: Vectors for two of 0.17.0's call-time `unknown` answers: a
  `use_skill` of a background skill and a `set_encounter_open` on an NPC
  with no `[encounter]`. The test host's NPCs gain `background` and
  `encounter`, whose defaults leave every earlier case as it was.
- **0.17.0**: [Handles](#spawning) and the NPC engine's
  [host calls](npc.md#host-calls-at-run-time): `h:set_state`, `h:say`,
  `h:use_skill`, `h:move_to` and `h:set_encounter_open` are those calls,
  answered at once from what the zone knows, and `npc.spawner` is a
  module spawner (`spawner_add`, `spawner_stop`) with a new
  `group_size`. New codes: `pending`, which every action on a pending
  handle answers, and `limit`, for a 33rd module spawner in an arena;
  `missing_param` covers spawners, and a `region` not an area is
  `unknown`. A `use_skill` with a `pid` not a living player in the arena or
  of a background skill, and a `set_encounter_open` on an NPC with no
  encounter, answer `unknown`. An action in the run that spawned its
  NPC, where the zone spawns when that run ends, answers as if the NPC
  had spawned and is made right after the spawn, before the NPC's first
  update. The 0.16.0 wording says "the run that asked for it" and "once
  the spawn is made". The test host's `npc.spawner_limit`, and
  `group_size` in its `spawner` record, and area places.
- **0.16.0**: A zone may make a spawn when the run that asked for it ends:
  in that run a
  [handle](#npcs-rpg-and-quests)'s `pid`, `hp`, `hp_max`, `state` and
  `phase` may answer `nil`, and `pid` may stay `nil` until the NPC's
  player joins. `rpg.grant` and `rpg.set_flag` answer `nil,
  "unknown"` for a player not in the module's arena, and the `unknown` row
  of the refusals says so. The test host's `npc.late_spawn`, and phase 0
  for a spawned NPC. A module written for 0.15.0 runs unchanged where a
  zone spawns at once.
- **0.15.0**: [Grants](#grants): a `give` or `take` writes its change
  before it answers, so `true` means stored, and the new code `failed`
  answers one the zone's grant store could not write: nothing changes, and
  it costs its quota unit as `unknown` and `bot` do. It is checked last,
  after every other refusal, and only for a call that would change
  something, so `false` still means nothing to change. The test host's
  `grants` gains `write_fails`. Vectors in `grants-failed.json`.

- **0.14.0**: [Map objects](#map-objects): `lvz.show`, `lvz.hide` and
  `lvz.move` show, hide and move the map objects with the numbers that the
  module's feature bundle declares as graphics slots (feature-bundle
  0.12.0, built by the zone link's Feature graphics, 0.29.0), for the arena
  or for one player. The bound is on numbers: other level files' objects
  with the same number move too. A number the bundle does not declare
  answers `nil, "undeclared"`; one two features in the arena declare,
  `clash`, and nothing is sent; a pid not in the arena `unknown`; each call
  past the number costs 1 against the action quota. A server SHOULD keep an
  object hidden from a client that cannot move it while it is out of place.
  When the module stops (reload, unload or disabled), what it changed goes
  back to what the level files give, after a reload's unload handlers and
  less what the new chunk changed. The test host's `objects` and `clashed`
  members, and its `lvz_*` and `lvz_restore` effects.
- **0.13.0**: [Staff levels](#staff-levels): in the game a record covers
  its arena's numbered copies, as the staff list's entry does: the owner of
  `duel` has the record's group and grant in `duel2`, for `player.level`,
  `player.has` and an owner script's command levels alike. 0.12 counted a
  record only in the exact arena it names, so this changes an answer. Zone
  link's ops still count a record only in the arena they name. No record
  names a public arena. The test host's `record_arena` member.
- **0.12.1**: [Staff levels](#staff-levels) says how a public arena, whose
  name is all digits, maps to the staff list: by the entry for the zone's
  public arenas. [Commands](#commands) points to Owner scripts for how an
  owner script checks a command's level, and says that a `"sysop"` command
  runs for no one there. The test host's `staff` member, so vectors can
  check the base-name rule. No call changes.
- **0.12.0**: [Staff levels](#staff-levels): `player.level(pid)`, the
  level of the player's effective group in the module's arena, and
  `player.has(pid, cap)`, whether a capability holds for them there, both
  by [zone link](zone-link.md#staff-levels-and-scopes)'s rule (0.28.0);
  `command.add`'s optional `level`, the lowest level that may use the
  command. An owner script has neither call, and its commands' levels
  count only the arena's record. The staff list's entry for an arena's base
  name covers its numbered copies; a record only its exact arena. The test
  host's `groups` and `owner_script` members, `group`, `arena_group` and
  `record` on `host.players[]`, and the `command_denied` effect.

- **0.11.1**: [Grants](#grants) says that a grant is kept in the grant
  store under the player's name, and that a call refused as `unknown` or
  `bot` (or answering `false`) still costs its quota unit while
  `not_allowed` costs none. New vectors for both, and for the check order
  with the quota used up.

- **0.11.0**: [Grants](#grants): `grants.give`, `grants.take` and
  `grants.has`, limited to the kinds in the zone's `[Grants] ScriptKinds`,
  with `give` and `take` on the action quota. The test host's `grants`
  member and the `grant_give` and `grant_take` effects.

- **0.10.0**: [NPCs, RPG and quests](#npcs-rpg-and-quests): `npc.spawn`,
  `spawn_group`, `spawner`, `find`, `on`, `on_group_cleared` and
  `roll_loot`; handles with their reads and actions; the hooks; the script
  callbacks for the NPC page's extension points, with what they are called
  with, how answers are read, and their limits; `rpg.xp`, `level`, `grant`,
  `flag`, `set_flag` and `on("level_up")`; `quest.start`, `state`, `fire`,
  `world_flag`, `standing` and `on`; the costs against the action quota.
  The manifest's `npc`, `npcs` and `npc_access`, the zone's `[Lua]
  NpcModules`, the native capability `npc`, and `npc` in player tables.
  The test host's `npc` member, the `npc`, `npc_script`, `level_up` and
  `quest` game steps, and their effects.

- **0.9.1**: [HUD](#hud) states the order a server picks a module's HUD
  pack in: the arena's configured pack, the manifest's `hud`, the pack of
  the feature bundle installed to run the module, the server's default.
  The third step is new in writing: an installed bundle is part of the
  zone's configuration, which the page always left the choice to. No call,
  event or manifest rule changes, so a module's `api` is unaffected.
- **0.9.0**: [Map regions](#map-regions) a zone gives a module from an
  owner's rectangle, named `<module id>:<key>`. Additive: a module reads
  them as any region, and a zone without owner features gives none.
- **0.8.0**: [Matchmaking](#matchmaking): `mm.play` with the `on_start`,
  `on_return`, `on_lagout`, `on_slot_open`, `on_sub`, `on_tick`,
  `on_time_up`, `decided` and `on_end` callbacks; `mm.score`, `mm.lives`
  and `mm.finish`; matches ending as unrated draws on a failed callback, a
  missing finish by the time limit, a reload or a disabled module; the
  manifest's `uses`. The test host's `matchmaking` member, the `match_*`
  game steps and the `mm_score`, `mm_lives` and `mm_end` effects.
- **0.7.0**: [Large sends](#large-sends) (`server.send_large`, up to 256
  KiB, within a per-player budget of 512 KiB a second); `items.info`, the
  catalogue's item number and most per hull; [transactions](#transactions)
  (`ledger.transact`): several ledger changes, all or nothing, rows sharing a
  `txn` id; the per-call cap counts per player over the whole transaction,
  and each changing step counts against the 20 a second. `INVENTORY` is sent
  once per player at the end of a module's run. `send_large` is not ordered
  with other `DATA`. The test host's `ledger.ids`, the `send_large` effect,
  and `txn` on a transaction's effects.
- **0.6.0**: [Bots](#bots): `bot` on every player table (events,
  `server.players`, `server.player`), and the ledger answering
  `not_allowed` for a bot; the test host's `players[].bot` and `bot` in
  event and game step players.
- **0.5.0**: The [ledger](#ledger): `wallet.get`, `wallet.credit`,
  `wallet.debit`, `items.count`, `items.give` and `items.take`, with the
  module's access, per-call caps, rolling hourly limits and
  [codes](#ledger-codes), and the native capability `ledger` 1;
  [per-player data](#per-player-data) through `pstore`; the test host's
  `ledger`, `pstore` and `store_mode` members and the `wallet` and `item`
  effects.
- **0.4.0**: The [module manifest](#module-manifest), with typed settings a
  wizard can fill in, read into [`settings`](#reading-settings);
  [map regions](#map-regions) through `map.regions`, `map.region`,
  `map.pick` and `map.contains`; the `flag.win` event and the `flag_win`
  game step; a sound on `server.arena_message`; `hud.marker` and
  `hud.track` ([game HUD](game-hud.md) 0.2.0); the `parse_settings`
  operation.
- **0.3.0**: Game modes: `player.ship`, `player.freq`, `player.spawn`,
  `region.*`, `flag.*`, `ball.*` and `arena.empty` events;
  [player state](#player-state); [actions](#actions-since-030) for teams,
  prizes, scores, flags and balls; [commands](#commands);
  [settings](#settings); [HUD](#hud); the [action quota](#action-quota); the
  `flag_touch` and `command` game steps.
- **0.2.0**: `player.kill` and `chat.message` events, and the `game` step
  for testing them.
- **0.1.0**: First version.
