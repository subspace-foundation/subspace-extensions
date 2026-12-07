---
id: lua-server-api
title: Lua server module API
version: 0.3.0
status: draft
ops: [run]
errors: []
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
settings and a [HUD](#hud). Later versions add events and actions; existing
ones keep their meaning.

## Compatibility

Modules are server-side only. A zone without modules behaves as it does
today, and a module's effects on clients go through the
[extension packet](extension-packet.md), so clients without the matching pack
see nothing.

## Server API

| Global | Contents |
|---|---|
| `on(event, fn)` | Register `fn` as a handler for `event`. |
| `server` | `send`, `message`, `arena_message`, `players`, and since 0.3.0 `player`, `now`, `arena`, `prize_arena` |
| `store` | `get`, `set` |
| `player` | 0.3.0: `set_freq`, `set_ship`, `warp`, `reset`, `prize` ([Teams and prizes](#teams-and-prizes)) |
| `score` | 0.3.0: `add`, `get` ([Scores](#scores)) |
| `flags` | 0.3.0: `take`, `list`, `place`, `give`, `remove` ([Flags](#flags)) |
| `balls` | 0.3.0: `list`, `place` ([Balls](#balls)) |
| `command` | 0.3.0: `add` ([Commands](#commands)) |
| `config` | 0.3.0: `get`, `int` ([Settings](#settings)) |
| `hud` | 0.3.0: `state`, `banner`, `point` ([HUD](#hud)) |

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

A player is the table `{ pid, name, ship, freq }`. Registering an unknown event
name is a runtime error. Handlers of one event run in registration order,
each as its own call with its own budget. A handler error is reported and the
remaining handlers still run.

`ext.data` delivers the payload of a `DATA` frame from a player on the
module's pack. `module.unload` runs before the module is replaced by a reload
or stopped.

`player.kill` runs after the server has recorded a kill in the module's
arena. `killer` and `killed` are player tables (`{ pid, name, ship, freq }`, as
for every event) and may be the same player.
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
- `server.message(pid, text)` sends a private chat message, and
  `server.arena_message(text)` an arena message. The text is at most 200 bytes;
  more is a `limit` error.
- `server.players()` returns a copy of the list of players in the arena.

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

- `server.now()` returns host time in milliseconds, the clock timers run
  on.
- `server.arena()` returns the module's arena name.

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

`command.add(name, help, fn)` adds the command `?name` for players in the
module's arena. `fn(player, args)` runs when one uses it, `args` being the
text after the name and one space (an empty string if none). Its return
value is ignored; it answers with `server.message`.

- `name` is 1–16 bytes of lower-case letters, digits and `_`; `help` is at
  most 100 bytes. Anything else is a `runtime` error.
- A name the server already has, or that another module in the arena
  added, is a `runtime` error. Adding a name this module already added
  replaces its function and help.
- A module adds at most 16 commands; a 17th is a `limit` error.
- The commands go when the module stops; a reload's new version adds its
  own.
- A server that implements [command discovery](commands.md) lists them,
  with `help` as the summary, for players in the arena.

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

### HUD

`hud` sends [game HUD](game-hud.md) messages to every player in the arena
who holds the arena's HUD pack, which the server's configuration names.
The host builds the bytes; a module never needs to. Each call returns `true`,
or `false` over the [action quota](#action-quota).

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

### Action quota

`player.*`, `server.prize_arena`, `score.add`, `flags.place`, `flags.give`,
`flags.remove`, `balls.place` and `hud.*` share a quota of **100 calls per
second** of host time, counted as for sends. A call over it returns `false`
and does nothing. `server.send` keeps its own quota.

## Saved data

`store` is a small key-value store per module that survives reloads and
restarts. Where it is kept is up to the server.

- `store.get(key)` returns the string stored under `key`, or `nil`.
- `store.set(key, value)` stores a string; `nil` deletes.
- Keys are strings of 1–64 bytes, values are strings; anything else is a
  runtime error.
- Keys and values together are at most 64 KiB per module; a `set` that would
  exceed that is a `limit` error and changes nothing.

## Lifecycle

A module loads when its arena or the zone starts. Its main chunk registers
handlers; it has no load hook. On [reload](lua-sandbox.md#reload), the new
main chunk runs, then the old version's `module.unload` handlers, and the new
handlers replace the old. If the new chunk fails, the old handlers stay.
The same goes for [commands](#commands) and the [flag game](#flags): the
new main chunk adds its own commands and takes the flags as if the old
version had none, and only when it succeeds do the old version's commands
and flag game end. If it fails, the old ones stay.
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
- Commands a module adds cannot replace the server's own, so a module
  cannot intercept staff commands.
- `server.player` gives a module positions of every player in its arena.
  That is the server's own knowledge; a module sends a client only what its
  author chooses, and a zone owner installs modules knowingly.

## Changes

- **0.3.0**: Game modes: `player.ship`, `player.freq`, `player.spawn`,
  `region.*`, `flag.*`, `ball.*` and `arena.empty` events;
  [player state](#player-state); [actions](#actions-since-030) for teams,
  prizes, scores, flags and balls; [commands](#commands);
  [settings](#settings); [HUD](#hud); the [action quota](#action-quota); the
  `flag_touch` and `command` game steps.
- **0.2.0**: `player.kill` and `chat.message` events, and the `game` step
  for testing them.
- **0.1.0**: First version.
