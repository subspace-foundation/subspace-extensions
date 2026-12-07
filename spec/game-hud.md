---
id: game-hud
title: Game HUD DATA messages
version: 0.1.0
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
`pack_idx`. It is generic: one HUD pack can show any mode, and a mode written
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

## Payload

The first byte of every payload is the message type. Bytes after the fields a
message defines are ignored, as in
[extension message bodies](extension-packet.md#message-bodies).

| Type | Name | Direction |
|---|---|---|
| `0x01` | `HUD_STATE` | S2C |
| `0x02` | `HUD_BANNER` | S2C |
| `0x03` | `HUD_POINT` | S2C |

An unknown type is `unknown_msg`: the receiver ignores it. There are no
client-to-server messages in this version; a server ignores `DATA` from a
client on this pack.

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
| 1 | 1 | u8 | `style` | 0 `info`, 1 `win`, 2 `alert`. Above 2 is `malformed`. |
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

## Client behaviour

A pack SHOULD show the latest `HUD_STATE` in place of anything it shows on
its own for the arena's game, and MAY go back to its own display when no
`HUD_STATE` has arrived for 15 seconds (three missed refreshes), or when the
player leaves the arena.

## Operations

- **`decode`**: input `{ "payload_hex" }`, the `DATA` payload. The result is
  one of:
  - `{ "msg": "state", "phase", "round", "timer", "objective", "scores": [ { "freq", "score" } ] }`,
    where `phase` is `"none"`, `"warmup"`, `"playing"` or `"over"` and
    `timer` is `null` (bit 0 clear) or `{ "ms", "running", "up" }`;
  - `{ "msg": "banner", "style": "info" | "win" | "alert", "freq", "ms", "text" }`;
  - `{ "msg": "point", "freq", "delta", "pid" }`;

  with `null` for a freq or pid of `0xFFFF`.
- **`encode`**: input `{ "message" }` in the shape `decode` returns; the
  result is `{ "payload_hex" }`. Encoding refuses a value that decoding
  would call `malformed`.

## Errors

| Code | Meaning |
|---|---|
| `truncated` | The payload ended before the message's last field. |
| `unknown_msg` | The first byte is not a message type of this page. |
| `malformed` | A field outside its range or a broken rule, as each message says. |

## Security considerations

- Every length is bounded: a `HUD_STATE` is at most 123 bytes, a
  `HUD_BANNER` 71 and a `HUD_POINT` 7, so a client never allocates for a
  length it was sent.
- Text is shown, never run or parsed for markup. A pack draws it as plain
  text.
- A pack trusts no message for anything beyond drawing: these messages
  carry no positions, and the server sends a banner only to the arena it
  happened in.

## Changes

- **0.1.0**: First version.
