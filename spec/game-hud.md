---
id: game-hud
title: Game HUD DATA messages
version: 0.4.2
status: draft
ops: [decode, encode]
errors: [truncated, unknown_msg, malformed]
---

# Game HUD DATA messages

A game mode the server runs (capture the flag, king of the hill, timed
rounds) has state that players want on screen: which phase the game is in,
the round, a clock, what to do, and the team scores. This page defines the
bytes a server sends a HUD pack for that, inside
[`DATA`](extension-packet.md#data-both-0x10) frames on the pack's
`pack_idx`. Version 0.2.0 adds markers on the map (an object to escort, a
zone to hold, a place to go) and a track that shows progress along a route
with its stops. Version 0.3.0 adds what a mode with computer-controlled ships
(NPCs) needs: units with health and a place on the screen, hits, attack
warnings, experience and levels, loot, dialogue, a quest tracker and player
titles, and the page's first client-to-server message, a dialogue choice.
Version 0.4.0 adds named arena timers that the player can move. It
is generic: one HUD pack can show any mode, and a mode written
as a [server module](lua-server-api.md#hud) sends these messages through
`hud.*` without building the bytes itself.

The reference pack is `foundation.round-hud`. A server is configured with
the pack id it sends to, so a zone may ship its own pack that reads these
messages under another id.

## Compatibility

- Everything here travels in extension `DATA` frames, so only clients that
  completed the [capability handshake](extension-packet.md#compatibility)
  and hold the pack see it. A client without the pack drops `DATA` for a
  `pack_idx` it does not know.
- The game is played by every player in the arena, whatever their client.
  A server SHOULD also tell the arena in ordinary arena messages what the
  banners say, so players without the pack can follow the game.
- The pack only draws. Nothing it does changes the game.
- **Older packs.** Since 0.3.0, a HUD pack states the version of this page it
  reads with a `game_hud` field in its [manifest](pack-format.md#manifest-fields),
  for example `game_hud = "0.3.0"`: a `major.minor.patch` string of whole
  numbers. A value of another form counts as absent. The pack format
  ignores fields it does not define, so older clients load such a pack
  unchanged. A server sends the 0.3.0 message types (`0x06`–`0x0D`) and the
  banner styles `boss` and `quest` only to a pack whose `game_hud` is 0.3.0
  or later with the same major number: while the major is 0, that is any
  0.y.z with y at least 3. A pack without the field, or with an earlier
  version, never receives them: it would treat them as `unknown_msg` or `malformed`.
  For such a pack a server MAY send a `boss` or `quest` banner's text with
  style `info` instead. The server also ignores `DIALOG_PICK` from a pack
  that does not declare 0.3.0. In the same way, since 0.4.0 a server sends
  `HUD_TIMER` (`0x0E`) only to a pack whose `game_hud` is 0.4.0 or later
  with the same major number.

## Payload

The first byte of every payload is the message type. Bytes after the fields a
message defines are ignored, as in
[extension message bodies](extension-packet.md#message-bodies).

| Type | Name | Direction |
|---|---|---|
| `0x01` | `HUD_STATE` | S2C |
| `0x02` | `HUD_BANNER` | S2C |
| `0x03` | `HUD_POINT` | S2C |
| `0x04` | `HUD_MARKER` | S2C, 0.2.0 |
| `0x05` | `HUD_TRACK` | S2C, 0.2.0 |
| `0x06` | `HUD_UNIT` | S2C, 0.3.0 |
| `0x07` | `HUD_HIT` | S2C, 0.3.0 |
| `0x08` | `HUD_TELEGRAPH` | S2C, 0.3.0 |
| `0x09` | `HUD_PROGRESS` | S2C, 0.3.0 |
| `0x0A` | `HUD_LOOT` | S2C, 0.3.0 |
| `0x0B` | `HUD_DIALOG` | S2C, 0.3.0 |
| `0x0C` | `HUD_QUEST` | S2C, 0.3.0 |
| `0x0D` | `HUD_TITLE` | S2C, 0.3.0 |
| `0x0E` | `HUD_TIMER` | S2C, 0.4.0 |
| `0x81` | `DIALOG_PICK` | C2S, 0.3.0 |

An unknown type is `unknown_msg`: the receiver ignores it. `DIALOG_PICK` is
the only client-to-server message; a server ignores any other `DATA` from a
client on this pack, and a client ignores a `DIALOG_PICK` from the server.

**Size.** Most messages fit the default frame limit of a datagram. A
`HUD_DIALOG` or `HUD_QUEST` larger than the session's
[frame limit](extension-packet.md#size-limits) travels in a sized transfer,
as that page says for any large frame; a server SHOULD keep dialogue and
quest text short enough that it rarely needs to.

**Values.** Little-endian. A **freq** is a frequency (team) number, 0–9999;
`0xFFFF` means "no team" where a field allows it, and any other value above
9999 is `malformed`. **Text** is UTF-8, its length in bytes given by the
byte before it; text that is not valid UTF-8 is `malformed`.

### `HUD_STATE` (S2C, 0x01)

The whole state of the game, so a client that joins late, or misses one,
needs nothing else.

| Offset | Size | Type | Field | Meaning |
|---|---|---|---|---|
| 0 | 1 | u8 | `type` | `0x01` |
| 1 | 1 | u8 | `phase` | 0 `none`, 1 `warmup`, 2 `playing`, 3 `over`. Above 3 is `malformed`. |
| 2 | 2 | u16 | `round` | The round's number; 0 when the mode has no rounds. |
| 4 | 4 | u32 | `timer_ms` | The clock, in milliseconds, when the message was sent. 0 when there is no clock. |
| 8 | 1 | u8 | `flags` | Bit 0 `timer`: a clock is shown. Bit 1 `running`: the clock is moving. Bit 2 `up`: it counts up (time played) rather than down (time left). Other bits are 0. |
| 9 | 1 | u8 | `len` | Length of `objective` in bytes, 0–64. |
| 10 | `len` | | `objective` | One line on what to do, such as "Capture the enemy flag". |
| 10 + `len` | 1 | u8 | `count` | Number of score rows, 0–8. |
| 11 + `len` | 6 × `count` | | rows | Each a u16 `freq` (not `0xFFFF`) and an i32 `score`. |

It is `malformed` when:

- a set bit of `flags` is unknown, or bit 1 or 2 is set without bit 0;
- bit 0 is clear and `timer_ms` is not 0;
- `len` is over 64, or `count` over 8;
- a row's freq is above 9999, or appears twice;
- the rows are not in order: highest score first, and equal scores by
  freq, lowest first.

A client shows a running clock moving from `timer_ms` from the moment the
message arrived, down (stopping at 0) or up. A stopped clock shows
`timer_ms`.

```
01                HUD_STATE
02                playing
03 00             round 3
40 7e 05 00       timer 360000 ms (6:00)
03                timer, running
16                objective, 22 bytes
43 61 70 74 75 72 65 20 74 68 65 20 65 6e 65 6d 79 20 66 6c 61 67
                  "Capture the enemy flag"
02                2 rows
01 00 02 00 00 00 freq 1, score 2
00 00 01 00 00 00 freq 0, score 1
```

A server sends `HUD_STATE` to every player in the arena who holds the pack:

- when the state changes, at most 10 times a second;
- at least every 5 seconds while the mode is running, so clocks stay in step;
- and to a player within a second of entering the arena or loading the pack.

A clock that moves on its own is not a change: a server does not send a
`HUD_STATE` because a running clock has ticked.

### `HUD_BANNER` (S2C, 0x02)

A line to show large for a moment: a capture, a round won, a warning. It
does not change the state.

| Offset | Size | Type | Field | Meaning |
|---|---|---|---|---|
| 0 | 1 | u8 | `type` | `0x02` |
| 1 | 1 | u8 | `style` | 0 `info`, 1 `win`, 2 `alert`; since 0.3.0, 3 `boss` (a boss's name as it engages or changes phase) and 4 `quest` (a quest starting or ending). Above 4 is `malformed`. |
| 2 | 2 | u16 | `freq` | The team it is about, for its colour, or `0xFFFF` for none. |
| 4 | 2 | u16 | `ms` | How long to show it, 100–60000. Outside that is `malformed`. |
| 6 | 1 | u8 | `len` | Length of `text` in bytes, 1–64. 0 or over 64 is `malformed`. |
| 7 | `len` | | `text` | The line. |

```
02                HUD_BANNER
01                win
01 00             freq 1
b8 0b             3000 ms
0f                15 bytes
46 72 65 71 20 31 20 63 61 70 74 75 72 65 73
                  "Freq 1 captures"
```

### `HUD_POINT` (S2C, 0x03)

A team scored: for a "+1" rising from its score, or a sound. The new score
comes in the next `HUD_STATE`.

| Offset | Size | Type | Field | Meaning |
|---|---|---|---|---|
| 0 | 1 | u8 | `type` | `0x03` |
| 1 | 2 | u16 | `freq` | The team, 0–9999. `0xFFFF` is `malformed`. |
| 3 | 2 | i16 | `delta` | Points gained, or lost when negative. 0 is `malformed`. |
| 5 | 2 | u16 | `pid` | The player who scored, or `0xFFFF` for none. |

```
03 01 00 01 00 07 00   freq 1, +1, by player 7
```

A server sends `HUD_BANNER` and `HUD_POINT` at once to every player in the
arena who holds the pack.

### `HUD_MARKER` (S2C, 0x04)

Since 0.2.0. A marker on the map: an object such as a beacon, a zone such as
a hill, or a waypoint. A client keeps up to 16 markers, one for each `id`;
a `HUD_MARKER` replaces the marker with its `id`, or removes it.

| Offset | Size | Type | Field | Meaning |
|---|---|---|---|---|
| 0 | 1 | u8 | `type` | `0x04` |
| 1 | 1 | u8 | `id` | 0–15. Above 15 is `malformed`. |
| 2 | 1 | u8 | `kind` | 0 `remove`, 1 `object`, 2 `zone`, 3 `waypoint`. Above 3 is `malformed`. |
| 3 | 2 | u16 | `freq` | The team it belongs to, for its colour, or `0xFFFF` for none. |
| 5 | 2 | u16 | `x` | World pixels, 0–16383. |
| 7 | 2 | u16 | `y` | World pixels, 0–16383. |
| 9 | 1 | u8 | `state` | 0 `idle`, 1 `moving`, 2 `contested`, 3 `returning`. Above 3 is `malformed`. |
| 10 | 2 | u16 | `radius` | Pixels around it that count (the area that moves a beacon, the size of a zone), 0–16383; 0 for none. |

It is `malformed` when `x`, `y` or `radius` is above 16383. A `remove`
removes marker `id`; its other fields are ignored, and a server sends them
as `freq` `0xFFFF` and the rest 0.

```
04                HUD_MARKER
00                id 0
01                object
00 00             freq 0
08 20             x 8200
08 1f             y 7944
01                moving
60 00             radius 96
```

### `HUD_TRACK` (S2C, 0x05)

Since 0.2.0. Progress along a path, such as the route an escorted beacon
follows, with its stops. There is at most one track; a `HUD_TRACK` replaces
it, or removes it.

| Offset | Size | Type | Field | Meaning |
|---|---|---|---|---|
| 0 | 1 | u8 | `type` | `0x05` |
| 1 | 2 | u16 | `progress` | How far along, 0 (start) to 65535 (end). |
| 3 | 2 | u16 | `freq` | The team advancing, or `0xFFFF` for none. |
| 5 | 1 | u8 | `state` | 0 `idle`, 1 `moving`, 2 `contested`, 3 `returning`, 255 `none`: there is no track. Other values are `malformed`. |
| 6 | 1 | u8 | `pushers` | How many players are moving it. |
| 7 | 1 | u8 | `reached` | How many stops have been reached, 0–`stops`. |
| 8 | 1 | u8 | `stops` | The number of stops, 0–16. |
| 9 | 2 × `stops` | u16 | positions | Where each stop is, on the scale of `progress`, in increasing order. |

It is `malformed` when `stops` is above 16, `reached` is above `stops`, or
the positions are not in strictly increasing order. A `none` track removes
the track; its other fields are ignored, and a server sends them as `freq`
`0xFFFF`, the rest 0 and no stops.

```
05                HUD_TRACK
00 60             progress 24576 (37.5%)
01 00             freq 1
01                moving
03                3 pushers
01                1 stop reached
03                3 stops
00 40 00 80 00 c0 at 16384, 32768, 49152
```

A server sends `HUD_MARKER` and `HUD_TRACK`:

- when one changes, at most 10 times a second for each marker and for the
  track, the latest value replacing one not yet sent;
- and the current markers and track to a player within a second of entering
  the arena or loading the pack.

Markers and the track belong to the arena's game: a client drops them when
the player leaves the arena.

### Units and dialogue (0.3.0)

Version 0.3.0's messages are for modes with computer-controlled ships: NPCs a
server flies itself, which may fight, talk, drop loot and give experience. A
**unit** is one such ship (or a fixed object, such as a beacon) as the HUD
shows it. The server decides everything; these messages only tell a pack what
to draw. Text is UTF-8 and lengths are in bytes, as above; a length over its
limit is `malformed` as soon as it is read. A **pid** is a player id; `0xFFFF`
means none where a field allows it. A **rotation** is 0–39, as a ship's: 0
points up (north) and each step turns 9° clockwise. Anything above 39 is
`malformed`.

### `HUD_UNIT` (S2C, 0x06)

Since 0.3.0. A unit on display, or its removal. A client keeps up to 32
units, one for each `id`; a `HUD_UNIT` replaces the unit with its `id`, or
removes it. A client that holds 32 ignores a set for a new `id` until one is
removed.

| Offset | Size | Type | Field | Meaning |
|---|---|---|---|---|
| 0 | 1 | u8 | `type` | `0x06` |
| 1 | 2 | u16 | `id` | The unit, 0–65534. `0xFFFF` is `malformed`. |
| 3 | 1 | u8 | `op` | 0 `remove`, 1 `set`. Above 1 is `malformed`. A `remove` ends here: bytes after it are ignored. |
| 4 | 2 | u16 | `pid` | The ship that is this unit (it moves with the ship), or `0xFFFF` for a unit at `x`, `y`. |
| 6 | 2 | u16 | `x` | World pixels, 0–16383; 0 when `pid` is given. |
| 8 | 2 | u16 | `y` | World pixels, 0–16383; 0 when `pid` is given. |
| 10 | 1 | u8 | `prominence` | How much the HUD shows, 0–4: 0 nothing, 1 a name tag, 2 also a bar over the unit, 3 also a bar near the top of the screen while engaged, 4 a boss bar. |
| 11 | 1 | u8 | `attitude` | 0 `hostile`, 1 `neutral`, 2 `friendly`: its colour. |
| 12 | 1 | u8 | `level` | 0–99; 0 shows no level. |
| 13 | 1 | u8 | `marker` | 0 `none`, 1 `offer` (an "!": it has something for the player), 2 `turn_in` (a "?": the player can finish something with it), 3 `shop`. |
| 14 | 1 | u8 | `flags` | Bit 0 `engaged` (it is fighting this player or their group), 1 `shielded`, 2 `enraged`, 3 `defeated`, 4 `you_are_target`, 5 `elite`. Bits 6 and 7 are 0. |
| 15 | 4 | u32 | `hp` | Health, 0–`hp_max`. |
| 19 | 4 | u32 | `hp_max` | Full health, at least 1. |
| 23 | 1 | u8 | `phase` | The current phase, 1–`phases`, or 0 when `phases` is 0. |
| 24 | 1 | u8 | `phases` | The number of phases to show, 0–8. |
| 25 | 2 | u16 | `enrage_s` | Seconds until it enrages, as sent, or `0xFFFF` for no enrage clock. |
| 27 | 1 | u8 | `notches` | The number of notches, 0–7. |
| 28 | 2 × `notches` | u16 | positions | Marks on the health bar, such as where phases change, on a scale of 0 (empty) to 65535 (full), in strictly increasing order. |
| 28 + 2n | 1 | u8 | `name_len` | 1–32. |
| | `name_len` | | `name` | The name. |
| | 1 | u8 | `title_len` | 0–32. |
| | `title_len` | | `title` | A line under the name, such as "The Rift Warden". |

It is `malformed` when, besides the ranges above, `pid` is given and `x` or
`y` is not 0, `hp` is above `hp_max`, or `phase` is 0 while `phases` is not.

```
06                HUD_UNIT
29 00             id 41
01                set
ff ff             pid: none, so x and y place it
08 20             x 8200
08 1f             y 7944
04                prominence 4
00                hostile
14                level 20
00                no marker
11                engaged, you_are_target
d0 20 00 00       hp 8400
e0 2e 00 00       hp_max 12000
02 03             phase 2 of 3
5f 00             enrage in 95 s
02                2 notches
55 55 aa aa       at 21845 and 43690 (a third, two thirds)
06                name, 6 bytes
56 65 73 70 65 72
                  "Vesper"
0f                title, 15 bytes
54 68 65 20 52 69 66 74 20 57 61 72 64 65 6e
                  "The Rift Warden"
```

A server sends `HUD_UNIT` to a player who holds the pack for each unit within
2000 pixels of their ship, or anywhere in the arena at prominence 3 and above:

- when the unit's shown state changes, at most 10 times a second for each
  unit and player, the latest value replacing one not yet sent;
- a `remove` when the unit leaves that range or is gone, and 3 seconds after
  it is `defeated`;
- and the current units to a player within a second of entering the arena or
  loading the pack.

`engaged` and `you_are_target` are for the player the message is sent to, so
two players can be sent different flags for one unit. A server sends no more
than 32 units to a player.

### `HUD_HIT` (S2C, 0x07)

Since 0.3.0. A hit this player landed on a unit, for a spark or a number. It
goes to the shooter only.

| Offset | Size | Type | Field | Meaning |
|---|---|---|---|---|
| 0 | 1 | u8 | `type` | `0x07` |
| 1 | 2 | u16 | `unit` | The unit hit. `0xFFFF` is `malformed`. |
| 3 | 1 | u8 | `part` | 0 the body, or 1–15 a part of it. Above 15 is `malformed`. |
| 4 | 1 | u8 | `kind` | 0 `hit`, 1 `weak_point`, 2 `blocked` (no damage: shielded or immune), 3 `kill`. Above 3 is `malformed`. |
| 5 | 4 | u32 | `amount` | The damage. 0 for `blocked`, and only then; otherwise `malformed`. |
| 9 | 2 | u16 | `x` | Where, in world pixels, 0–16383. |
| 11 | 2 | u16 | `y` | Where, in world pixels, 0–16383. |

```
07                HUD_HIT
29 00             unit 41
01                part 1
01                weak_point
f0 00 00 00       240
fe 1f             x 8190
fa 1e             y 7930
```

A server sends at most 20 a second to a player; beyond that it drops them.

### `HUD_TELEGRAPH` (S2C, 0x08)

Since 0.3.0. A warning of an attack about to land: the shape it will cover,
and whether that shape is where to be (`safe`) or where not to be. A client
keeps up to 16, one for each `id`; a `HUD_TELEGRAPH` replaces the one with
its `id`, or cancels it.

| Offset | Size | Type | Field | Meaning |
|---|---|---|---|---|
| 0 | 1 | u8 | `type` | `0x08` |
| 1 | 1 | u8 | `id` | 0–15. Above 15 is `malformed`. |
| 2 | 1 | u8 | `shape` | 0 `cancel`, 1 `line`, 2 `cone`, 3 `circle`, 4 `ring`, 5 `lane`. Above 5 is `malformed`. |
| 3 | 1 | u8 | `flags` | Bit 0 `safe`; clear means danger. Other bits are 0. |
| 4 | 2 | u16 | `unit` | The unit attacking, for its colour, or `0xFFFF` for none. |
| 6 | 2 | u16 | `x` | The shape's origin in world pixels, 0–16383. |
| 8 | 2 | u16 | `y` | The shape's origin in world pixels, 0–16383. |
| 10 | 1 | u8 | `rotation` | The direction it points, 0–39. |
| 11 | 2 | u16 | `size` | Pixels, 1–4096: the length of a `line`, `cone` or `lane`, the radius of a `circle`, the outer radius of a `ring`. |
| 13 | 2 | u16 | `size2` | The width of a `line` or `lane`, 1–1024 pixels; the angle a `cone` spans, 1–360 degrees, centred on `rotation`; the inner radius of a `ring`, 1 to less than `size`; 0 for a `circle`. |
| 15 | 2 | u16 | `ms` | Milliseconds until it lands, 0–10000. |
| 17 | 2 | u16 | `hold_ms` | Milliseconds to keep showing it after it lands, 0–10000. |

A `line` is a beam from the origin. A `lane` is a strip with the same
measures that the attack sweeps along, drawn with its direction. A `cancel`
removes telegraph `id`. It is still 19 bytes long, but its fields after
`shape` are ignored, unchecked; a server sends them as `unit` `0xFFFF` and the
rest 0.

```
08                HUD_TELEGRAPH
03                id 3
02                cone
00                danger
29 00             unit 41
08 20             x 8200
08 1f             y 7944
0a                rotation 10 (90°, east)
58 02             size 600 px
3c 00             size2 60°
84 03             fires in 900 ms
2c 01             then shown 300 ms
```

A client draws a telegraph from the moment it arrives, filling it until `ms`
have passed, then shows it for `hold_ms` and removes it. A server sends
telegraphs to every player who holds the pack within 2000 pixels of the
origin.

### `HUD_PROGRESS` (S2C, 0x09)

Since 0.3.0. The player's experience and level on one track (a ladder a zone
or arena keeps), and what changed.

| Offset | Size | Type | Field | Meaning |
|---|---|---|---|---|
| 0 | 1 | u8 | `type` | `0x09` |
| 1 | 1 | u8 | `track_len` | 1–16. |
| 2 | `track_len` | | `track` | The track's id, such as `main`. |
| | 1 | u8 | `level` | 1–99. |
| | 4 | u32 | `xp` | Experience into this level. |
| | 4 | u32 | `xp_next` | Experience this level needs, more than `xp`; 0 at the top level, where `xp` is 0 too. |
| | 4 | u32 | `gain` | Experience just gained; 0 for a refresh. |
| | 1 | u8 | `reason` | Why: 0 `none` (a refresh), 1 `kill`, 2 `quest`, 3 `dialogue`, 4 `other`. Above 4 is `malformed`. |
| | 1 | u8 | `flags` | Bit 0 `level_up`: this gain reached `level`. Other bits are 0. |

It is `malformed` when `gain` is 0 and `reason` is not `none` or `level_up`
is set, or `gain` is not 0 and `reason` is `none`.

```
09                HUD_PROGRESS
04                track, 4 bytes
6d 61 69 6e
                  "main"
07                level 7
d8 04 00 00       xp 1240
fc 08 00 00       xp_next 2300
23 00 00 00       gain 35
01                kill
00                no level-up
```

A server sends `HUD_PROGRESS` to the player on every gain, and with no gain
within a second of entering the arena or loading the pack.

### `HUD_LOOT` (S2C, 0x0A)

Since 0.3.0. What this player got from a unit: each drop, its roll if it was
rolled for, and whether the player won it. It goes to that player only.

| Offset | Size | Type | Field | Meaning |
|---|---|---|---|---|
| 0 | 1 | u8 | `type` | `0x0A` |
| 1 | 2 | u16 | `unit` | The unit it came from, or `0xFFFF` for none (a reward with no unit). |
| 3 | 2 | u16 | `share` | The player's share of the effort, in hundredths of a percent, 0–10000. |
| 5 | 1 | u8 | `name_len` | 1–32. |
| 6 | `name_len` | | `name` | What it came from, as shown. |
| | 1 | u8 | `count` | Rows, 0–8. |
| | | | rows | `count` rows, below. |

Each row:

| Size | Type | Field | Meaning |
|---|---|---|---|
| 1 | u8 | `kind` | 0 `points`, 1 `credits`, 2 `item`, 3 `xp`. Above 3 is `malformed`. |
| 4 | u32 | `amount` | How many, at least 1. |
| 1 | u8 | `item_len` | 1–32 for an `item`, 0 for anything else. |
| `item_len` | | `item` | The item's id. |
| 1 | u8 | `roll` | The roll, 0–100, or `0xFF` when nothing was rolled. |
| 1 | u8 | `need` | The roll needed, 0–100 (a roll this or lower wins), or `0xFF` with `roll` `0xFF`. |
| 1 | u8 | `flags` | Bit 0 `won`. Other bits are 0. |

It is `malformed` when `roll` and `need` are not both `0xFF` or both 0–100,
or a rolled row's `won` is not exactly whether `roll` is `need` or lower.

```
0a                HUD_LOOT
29 00             unit 41
1c 0c             share 3100 (31%)
06                name, 6 bytes
56 65 73 70 65 72
                  "Vesper"
04                4 rows
00 9b 00 00 00    points, 155
00                no item
ff ff             no roll, no need
01                won
02 01 00 00 00    item, 1
0a                item id, 10 bytes
72 69 66 74 2d 73 68 61 72 64
                  "rift-shard"
17 23             rolled 23, needed 35 or less
01                won
02 01 00 00 00    item, 1
0c                item id, 12 bytes
77 61 72 64 65 6e 73 2d 6c 65 6e 73
                  "wardens-lens"
58 05             rolled 88, needed 5 or less
00                not won
03 6c 02 00 00    xp, 620
00                no item
ff ff             no roll, no need
01                won
```

### `HUD_DIALOG` (S2C, 0x0B)

Since 0.3.0. One step of a conversation with a unit: what it says and the
answers the player may give, or the end of the conversation. A client shows
one dialogue at a time; a `HUD_DIALOG` replaces it.

| Offset | Size | Type | Field | Meaning |
|---|---|---|---|---|
| 0 | 1 | u8 | `type` | `0x0B` |
| 1 | 2 | u16 | `unit` | The unit talking. `0xFFFF` is `malformed`. |
| 3 | 2 | u16 | `node` | This step's id, 0–65534, or `0xFFFF` to close: the message ends there and bytes after it are ignored. |
| 5 | 2 | u16 | `text_len` | 1–400. |
| 7 | `text_len` | | `text` | What the unit says. |
| | 1 | u8 | `count` | Options, 0–6. |
| | | | options | `count` options, below. |

Each option:

| Size | Type | Field | Meaning |
|---|---|---|---|
| 1 | u8 | `len` | 1–64. |
| `len` | | `text` | The answer. |
| 1 | u8 | `flags` | Bit 0 `enabled`. Other bits are 0. |
| 1 | u8 | `reason_len` | 0–32; 0 for an enabled option. |
| `reason_len` | | `reason` | Why a disabled option can't be picked, such as "Lv 5+". |

```
0b                HUD_DIALOG
0c 00             unit 12
01 00             node 1
1c 00             text, 28 bytes
50 69 6c 6f 74 2e 20 54 68 65 20 52 69 66 74 20 69 73 20 73
74 69 72 72 69 6e 67 2e
                  "Pilot. The Rift is stirring."
03                3 options
13                19 bytes
57 68 61 74 27 73 20 69 6e 20 74 68 65 20 52 69 66 74 3f
                  "What's in the Rift?"
01                enabled
00                no reason
15                21 bytes
49 27 6c 6c 20 72 75 6e 20 74 68 65 20 6c 61 6e 74 65 72 6e
2e
                  "I'll run the lantern."
00                disabled
05                reason, 5 bytes
4c 76 20 35 2b
                  "Lv 5+"
08                8 bytes
47 6f 6f 64 62 79 65 2e
                  "Goodbye."
01                enabled
00                no reason
```

A client shows the options numbered from 1, in order, and greys out a disabled
one with its reason. A dialogue with no options shows only a way to close it.

### `DIALOG_PICK` (C2S, 0x81)

Since 0.3.0. The player starts a conversation, answers, or closes the window.
It is the only message a client sends on this page.

| Offset | Size | Type | Field | Meaning |
|---|---|---|---|---|
| 0 | 1 | u8 | `type` | `0x81` |
| 1 | 2 | u16 | `unit` | The unit. `0xFFFF` is `malformed`. |
| 3 | 2 | u16 | `node` | The `node` of the `HUD_DIALOG` answered, or `0xFFFF` with `open`. |
| 5 | 1 | u8 | `option` | 0–5, the option picked (0 is the first); `0xFE` `open`, to start talking to the unit; `0xFF` `close`. Other values are `malformed`. |

It is `malformed` when `option` is `open` and `node` is not `0xFFFF`, or it
is anything else and `node` is `0xFFFF`.

```
81                DIALOG_PICK
0c 00             unit 12
01 00             node 1
01                the second option
```

A server holds, for each player and unit, the `node` of the last
`HUD_DIALOG` it sent that player for that unit, or none. It:

- checks the rate first: at most 5 `DIALOG_PICK` per player per second of
  server time, counted in whole seconds (a fixed window, as the
  [player card](player-card.md#server-behaviour) counts requests). Later
  ones in the same second are dropped;
- acts on a pick only when it holds a node for that unit, the pick's `node`
  is that node, and `option` is one the node offered, enabled. It drops any
  other pick silently, with no answer, so a client can't skip ahead or
  choose what it wasn't offered;
- clears the node it holds for that unit when it acts on a pick, and when it
  takes a `close` for the node it holds. A pick it acts on usually leads to a
  new `HUD_DIALOG`, which it then holds; a `close` has no answer;
- decides itself whether the player may talk to the unit (how close, whether
  they are fighting), and answers an `open` it refuses with nothing. A
  `HUD_DIALOG` with `node` `0xFFFF` (close) also clears the node it holds.

### `HUD_QUEST` (S2C, 0x0C)

Since 0.3.0. The tracker for the player's current quest: its name, what to do
now, up to five goals, and up to two clocks. A `HUD_QUEST` replaces the
tracker, or clears it.

| Offset | Size | Type | Field | Meaning |
|---|---|---|---|---|
| 0 | 1 | u8 | `type` | `0x0C` |
| 1 | 1 | u8 | `op` | 0 `clear`, 1 `set`. Above 1 is `malformed`. A `clear` ends here. |
| 2 | 1 | u8 | `name_len` | 1–32. |
| 3 | `name_len` | | `name` | The quest. |
| | 1 | u8 | `stage_len` | 0–64. |
| | `stage_len` | | `stage` | What to do now. |
| | 1 | u8 | `goals` | 0–5. |
| | | | goals | Each: a u8 `flags`, a u16 `count`, a u16 `of`, a u8 `len` (0–64) and the goal's `text`. |
| | 1 | u8 | `timers` | 0–2. |
| | | | timers | Each: a u32 `ms`, a u8 `flags`, a u8 `len` (0–32) and a `label`. |

A goal's `flags`: bit 0 `done`, 1 `hidden`, 2 `optional`, 3 `counted`; other
bits are 0. A counted goal has `of` at least 1 and `count` no more than `of`;
any other goal has both 0. A goal that is `hidden` and not `done` has no text,
and a client shows it as "???", so its text is not sent until it is earned.
Every other goal has text. A timer's `flags`: bit 0 `running`, bit 1 `up`
(counting up rather than down); other bits are 0. Its clock behaves as
`HUD_STATE`'s.

```
0c                HUD_QUEST
01                set
0f                name, 15 bytes
54 68 65 20 4c 61 6e 74 65 72 6e 20 52 75 6e
                  "The Lantern Run"
27                stage, 39 bytes
48 6f 6c 64 20 74 68 65 20 62 75 6f 79 20 77 68 69 6c 65 20
74 68 65 20 62 61 72 67 65 20 72 65 73 74 61 72 74 73 2e
                  "Hold the buoy while the barge restarts."
03                3 goals
01 00 00 00 00    done; no count
16                22 bytes
52 65 61 63 68 20 74 68 65 20 68 61 6c 66 77 61 79 20 62 75
6f 79
                  "Reach the halfway buoy"
08 12 00 1e 00    counted: 18 of 30
0d                13 bytes
48 6f 6c 64 20 74 68 65 20 62 75 6f 79
                  "Hold the buoy"
06 00 00 00 00    hidden, optional; no count
00                no text: shown as ???
01                1 timer
60 d8 03 00       252000 ms (4:12)
01                running, counting down
09                label, 9 bytes
54 69 6d 65 20 6c 65 66 74
                  "Time left"
```

A server sends `HUD_QUEST` to the player when their tracker changes, at most
10 times a second, and within a second of entering the arena or loading the
pack.

### `HUD_TITLE` (S2C, 0x0D)

Since 0.3.0. The title a player wears under their name, such as one earned in
a quest.

| Offset | Size | Type | Field | Meaning |
|---|---|---|---|---|
| 0 | 1 | u8 | `type` | `0x0D` |
| 1 | 2 | u16 | `pid` | The player. `0xFFFF` is `malformed`. |
| 3 | 1 | u8 | `len` | 0–32; 0 for no title. |
| 4 | `len` | | `title` | The title. |

```
0d                HUD_TITLE
82 00             pid 130
0d                13 bytes
4c 61 6e 74 65 72 6e 6b 65 65 70 65 72
                  "Lanternkeeper"
```

A server sends `HUD_TITLE` to everyone in the arena who holds the pack when a
player's title changes, and every title worn there to a player within a
second of entering the arena or loading the pack. A client drops a player's
title when that player leaves the arena.

### Arena timers (0.4.0)

Since 0.4.0 an arena may have **named timers** of its own, beside the one
clock of `HUD_STATE` and the clocks of a quest: a countdown an owner sets up
for the arena, say. Each has an id. A pack shows them all stacked in **one
timer panel**, which the player can move and resize as any other part of
the HUD: `place` only says where that panel starts
([Client behaviour](#client-behaviour)).

### `HUD_TIMER` (S2C, 0x0E)

Since 0.4.0. Shows one arena timer, or takes it away. A `set` for an id the
pack already shows replaces it.

| Offset | Size | Type | Field | Meaning |
|---|---|---|---|---|
| 0 | 1 | u8 | `type` | `0x0E` |
| 1 | 1 | u8 | `op` | 0 `clear`, 1 `set`. Above 1 is `malformed`. |
| 2 | 1 | u8 | `id_len` | 1–32. |
| 3 | `id_len` | | `id` | The timer: `a`–`z`, `0`–`9`, `_` and `-`. A `clear` ends here. |
| | 4 | u32 | `ms` | The time left, in milliseconds, when the message was sent: 0 to `total_ms`. |
| | 4 | u32 | `total_ms` | The timer's whole length, 1–86400000, so a bar can show how much is left. |
| | 1 | u8 | `flags` | Bit 0 `running`: the timer is counting down. Other bits are 0. |
| | 1 | u8 | `anchor` | Where the timer panel starts: 0 `tl`, 1 `tc`, 2 `tr`, 3 `ml`, 4 `mc`, 5 `mr`, 6 `bl`, 7 `bc`, 8 `br`, a [look anchor](lua-client-api.md#where-slots-go). Above 8 is `malformed`. |
| | 2 | i16 | `dx` | Offset from the anchor, −1000 to 1000. |
| | 2 | i16 | `dy` | Offset from the anchor, −1000 to 1000. |
| | 1 | u8 | `look` | 0 `clock` (the time left as `m:ss`), 1 `bar` (a bar that empties). Above 1 is `malformed`. |
| | 3 | u8 × 3 | `colour` | Red, green and blue. |
| | 2 | u16 | `freq` | The team the timer is for, or `0xFFFF` for everyone. |
| | 1 | u8 | `len` | Length of `label`, 1–32. |
| | `len` | | `label` | What the timer counts, such as "Next wave". |

It is `malformed` when an id is empty, over 32 bytes or has another
character, when `ms` is over `total_ms` or `total_ms` is 0 or over
86400000, when a set bit of `flags` is unknown, when `dx` or `dy` is
outside −1000 to 1000, or when the label is empty or over 32 bytes.

A running timer counts down from `ms` from the moment the message arrived and
stops at 0; a stopped one shows `ms`. A running timer sent at 0 shows 0. A
timer at 0 stays shown until a `clear` for it, or until the server sends it
again.

```
0e                HUD_TIMER
01                set
04                id, 4 bytes
77 61 76 65       "wave"
e0 93 04 00       300000 ms left (5:00)
e0 93 04 00       of 300000 ms
01                running
01                tc
00 00             dx 0
30 00             dy 48
00                clock
ff c8 3c          colour #ffc83c
ff ff             everyone
09                9 bytes
4e 65 78 74 20 77 61 76 65
                  "Next wave"
```

A server sends `HUD_TIMER` only to players who hold the pack, and only to a
pack whose `game_hud` is 0.4.0 or later ([Compatibility](#compatibility)). A
timer with a `freq` goes only to the players on that team, and a server
sends a player at most 16 timers at a time. A server whose arenas can never
have more than 16 timers, as a [zone-link](zone-link.md#owner-timers) zone's
cannot, never has to choose which timers a player gets. A server sends:

- a `set` when a timer starts, stops or is changed, and a `clear` when it is
  removed;
- a `clear` to each player who no longer sees a timer after a `set` that
  changes its `freq`, or makes a timer for everyone a team's;
- when a player's team changes, a `clear` for each timer of the old team and
  then a `set` for each of the new team's, the clears first;
- every timer the player should see within a second of entering the arena or
  loading the pack.

The first two are sent at most 10 times a second for each player. A message
over that rate is held, never dropped: a later message for the same id
replaces one not yet sent, so the player always gets the latest, and a
`clear` is always delivered. Held messages go out with each held `clear`
before any held `set` for a new id, so a client is never sent a seventeenth
timer while it still shows one that is gone. The sends on entering, loading
the pack and changing team are outside the rate. A running timer moving on
its own is not a change.

A server SHOULD also say in an arena message when a timer runs out, for
players without the pack: for a team's timer, only to that team's players
without the pack.

## Client behaviour

A pack SHOULD show the latest `HUD_STATE` in place of anything it shows on
its own for the arena's game, and MAY go back to its own display when no
`HUD_STATE` has arrived for 15 seconds (three missed refreshes), or when the
player leaves the arena.

Since 0.4.2: a client MAY also read the clock of each `HUD_STATE` and the
`HUD_TIMER`s out of the messages it receives for such a pack, and give them
to every pack: lua-client-api's [game clock](lua-client-api.md#the-game-clock)
(0.24.0). The messages still go to that pack unchanged, and nothing here
changes for the server.

Units, telegraphs, the dialogue, the quest tracker and, since 0.4.0, timers
belong to the arena: a client drops them when the player leaves it. A client
closes the dialogue on its own when the player flies away or the unit is
removed, and then sends no `DIALOG_PICK` for it. A pack that holds
`HUD_UNIT`s draws each at its prominence; how it draws them is the pack's
choice.

Since 0.4.0 a pack shows every timer it holds stacked in one timer panel,
one row each, in order of id (by bytes, lowest first), each row with its
own label, look and colour. The panel is one of the pack's
[panels](lua-client-api.md#pack-panels): the player can move and resize it
as they can any other part of the HUD, and the pack keeps where the player
put it. Until the player moves it, the panel stands at the `place` of the
timer whose id comes first. The server never learns where a player put the
panel.

A pack that draws a HUD from these messages places it beside the game's own
parts with [`ui.slot` and `ui.ref`](lua-client-api.md#hud-slots-api-2), never
where the classic HUD would have them: the player and other packs may have
moved them. Its own parts SHOULD be [panels](lua-client-api.md#pack-panels),
so the player can move them and they keep clear of the rest of the HUD.

## Operations

- **`decode`**: input `{ "payload_hex" }`, the `DATA` payload. The result is
  one of:
  - `{ "msg": "state", "phase", "round", "timer", "objective", "scores": [ { "freq", "score" } ] }`,
    where `phase` is `"none"`, `"warmup"`, `"playing"` or `"over"` and
    `timer` is `null` (bit 0 clear) or `{ "ms", "running", "up" }`;
  - `{ "msg": "banner", "style": "info" | "win" | "alert", "freq", "ms", "text" }`, and since 0.3.0 also `"style": "boss" | "quest"`;
  - `{ "msg": "point", "freq", "delta", "pid" }`;
  - since 0.2.0, `{ "msg": "marker", "id", "kind": "object" | "zone" | "waypoint", "freq", "x", "y", "state", "radius" }`,
    where `state` is `"idle"`, `"moving"`, `"contested"` or `"returning"`,
    or `{ "msg": "marker", "id", "kind": "remove" }`;
  - since 0.2.0, `{ "msg": "track", "progress", "freq", "state", "pushers", "reached", "stops": [ position, ... ] }`,
    or `{ "msg": "track", "state": "none" }`;
  - since 0.3.0, `{ "msg": "unit", "id", "op": "set", "pid", "x", "y", "prominence", "attitude", "level", "marker", "flags": [ name, ... ], "hp", "hp_max", "phase", "phases", "enrage_s", "notches": [ position, ... ], "name", "title" }`,
    with `flags` the names of the set bits in the table's order, or
    `{ "msg": "unit", "id", "op": "remove" }`;
  - since 0.3.0, `{ "msg": "hit", "unit", "part", "kind", "amount", "x", "y" }`;
  - since 0.3.0, `{ "msg": "telegraph", "id", "shape", "safe", "unit", "x", "y", "rotation", "size", "size2", "ms", "hold_ms" }`,
    or `{ "msg": "telegraph", "id", "shape": "cancel" }`;
  - since 0.3.0, `{ "msg": "progress", "track", "level", "xp", "xp_next", "gain", "reason", "level_up" }`;
  - since 0.3.0, `{ "msg": "loot", "unit", "share", "name", "rows": [ { "kind", "amount", "item", "roll", "need", "won" } ] }`,
    with `item` `null` for a row that is not an item and `roll` and `need`
    `null` for `0xFF`;
  - since 0.3.0, `{ "msg": "dialog", "unit", "node", "text", "options": [ { "text", "enabled", "reason" } ] }`,
    with `reason` `null` for an enabled option, or
    `{ "msg": "dialog", "unit", "op": "close" }`;
  - since 0.3.0, `{ "msg": "dialog_pick", "unit", "node", "action": "pick", "option" }`,
    `{ "msg": "dialog_pick", "unit", "node", "action": "close" }` or
    `{ "msg": "dialog_pick", "unit", "action": "open" }`;
  - since 0.3.0, `{ "msg": "quest", "op": "set", "name", "stage", "goals": [ { "text", "done", "hidden", "optional", "count", "of" } ], "timers": [ { "ms", "running", "up", "label" } ] }`,
    with a goal's `text` `null` while it is hidden and not done, and `count`
    and `of` `null` for a goal that is not counted, or
    `{ "msg": "quest", "op": "clear" }`;
  - since 0.3.0, `{ "msg": "title", "pid", "title" }`, with `title` `null`
    for none;
  - since 0.4.0, `{ "msg": "timer", "op": "set", "id", "ms", "total_ms", "running", "place": { "anchor", "dx", "dy" }, "look", "colour", "freq", "label" }`,
    with `anchor` the anchor's name, `look` `"clock"` or `"bar"` and
    `colour` `"#rrggbb"` in lower case, or
    `{ "msg": "timer", "op": "clear", "id" }`;

  with `null` for a freq, pid, unit or `enrage_s` of `0xFFFF`. Names of
  values are as the tables give them.
- **`encode`**: input `{ "message" }` in the shape `decode` returns; the
  result is `{ "payload_hex" }`. Encoding refuses a value that decoding
  would call `malformed`, and any message that would not decode back to
  itself: flags out of order, an empty string where `null` means none.

## Errors

| Code | Meaning |
|---|---|
| `truncated` | The payload ended before the message's last field. |
| `unknown_msg` | The first byte is not a message type of this page. |
| `malformed` | A field outside its range or a broken rule, as each message says. |

## Security considerations

- Every length is bounded: a `HUD_STATE` is at most 123 bytes, a
  `HUD_BANNER` 71, a `HUD_POINT` 7, a `HUD_MARKER` 12, a `HUD_TRACK` 41, a
  `HUD_UNIT` 108, a `HUD_HIT` 13, a `HUD_TELEGRAPH` 19, a `HUD_PROGRESS` 33,
  a `HUD_LOOT` 367, a `HUD_DIALOG` 1002, a `DIALOG_PICK` 6, a `HUD_QUEST` 528,
  a `HUD_TITLE` 36 and a `HUD_TIMER` 88. A client keeps at most 16 markers,
  one track, 32 units, 16 telegraphs, one dialogue, one quest tracker, one
  title for each player in the arena and 16 timers, so it never allocates
  for a length or a count it was sent. A server sends at most 16 timers at
  a time, and a client drops a `set` for a new timer id while 16 are
  shown.
- `DIALOG_PICK` is the one thing a client says on this page, and it is a
  request: the server checks it against the dialogue it last sent that
  player, ignores what it did not offer, and limits how often it is sent.
- A unit's `engaged` and `you_are_target` flags, its hits and loot are sent
  only to the player they are about. A unit tells a player nothing about
  other players.
- A hidden quest goal's text is not sent until it is earned.
- Text is shown, never run or parsed for markup. A pack draws it as plain
  text.
- A pack trusts no message for anything beyond drawing, and the server
  sends these messages only to the arena they are about.
- Markers carry positions the server module chooses to show, of objectives
  rather than players. A module could put a marker on a player; that is its
  author's choice, as with any `DATA` it sends, and a zone owner installs
  modules knowingly.

## Changes

- **0.4.2**: [Client behaviour](#client-behaviour): a client may give the
  clock and the arena timers it reads from these messages to every pack,
  as lua-client-api's game clock (0.24.0). Nothing changes on the wire.
- **0.4.1**: A server sends held `clear`s before held `set`s for new ids,
  and a server whose arenas have at most 16 timers (zone-link's `TimersMax`)
  never chooses which timers a player gets. Wording only; no new vectors.

- **0.4.0**: [`HUD_TIMER`](#hud_timer-s2c-0x0e) (`0x0E`), a named arena timer
  with a look, a colour and an optional team. A pack stacks all timers, by
  id, in one timer panel that the player can move and resize like any other
  HUD part; `place` is that panel's default. A server sends it only to
  packs whose `game_hud` is 0.4.0 or later, a team's timer only to that
  team, and at most 16 timers to a player; over 10 a second it holds
  messages, keeping the latest for each id, and never drops a `clear`. The
  vector that used `0x0E` as an unknown type uses `0x0F`.

- **0.3.1**: [Client behaviour](#client-behaviour): a pack places its HUD
  beside the game's parts with `ui.slot` and `ui.ref`, and its own parts
  should be panels.
- **0.3.0**: `HUD_UNIT`, `HUD_HIT`, `HUD_TELEGRAPH`, `HUD_PROGRESS`,
  `HUD_LOOT`, `HUD_DIALOG`, `HUD_QUEST`, `HUD_TITLE`, the first
  client-to-server message `DIALOG_PICK`, and the banner styles `boss` and
  `quest`. Types 0x06 and banner style 3, which earlier vectors used as
  unknown, are now defined. A pack declares the version it reads with the
  manifest field `game_hud`; a server sends the 0.3.0 messages only to packs
  that declare it. A server holds one dialogue node per player and unit,
  drops picks that don't match it silently, and counts the pick rate in
  whole seconds.
- **0.2.0**: `HUD_MARKER` and `HUD_TRACK`.
- **0.1.0**: First version.
