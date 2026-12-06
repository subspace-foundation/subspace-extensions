---
id: hill
title: Hill DATA messages
version: 0.1.0
status: draft
ops: [decode, encode]
errors: [truncated, unknown_msg, malformed]
---

# Hill DATA messages

Hill is a game mode a zone runs in an arena: a ring in the middle of the map
that a team takes by holding it. While a team holds the ring it scores, and
the first team to the target wins the round. The server decides everything,
from the positions it already has; a pack on the client draws the ring in
the world in team colours, a capture meter and the scores. This page defines
the bytes the server's hill module sends the pack inside
[`DATA`](extension-packet.md#data-both-0x10) frames on the pack's
`pack_idx`. Servers and clients (through the pack) both implement it.

The reference pack is `foundation.hill`. A server's module is configured with
the pack id it serves, so a zone may ship its own pack that reads these
messages under another id.

## Compatibility

- Everything here travels in extension `DATA` frames, so only clients that
  completed the [capability handshake](extension-packet.md#compatibility)
  and hold the pack see it. A client without the pack drops `DATA` for a
  `pack_idx` it does not know.
- The game is played by every player in the arena, whatever their client,
  Continuum included: the server counts who is in the ring from the
  positions every client sends. A server SHOULD also tell the arena in
  ordinary arena messages when the ring is taken and when a round is won, so
  players without the pack can follow the game.
- The pack only draws. Nothing it does changes who holds the ring.

## Payload

The first byte of every payload is the message type. Bytes after the fields a
message defines are ignored, as in
[extension message bodies](extension-packet.md#message-bodies).

| Type | Name | Direction |
|---|---|---|
| `0x11` | `STATE` | S2C |
| `0x12` | `EVENT` | S2C |

An unknown type is `unknown_msg`: the receiver ignores it. There are no
client-to-server messages in this version; a server ignores `DATA` from a
client on this pack.

**Values.** Little-endian. A **freq** is a frequency (team) number, 0–9999;
`0xFFFF` means "no team" where a field allows it, and any other value above
9999 is `malformed`.

### `STATE` (S2C, 0x11)

The whole state of the hill, so a client that joins late, or misses one,
needs nothing else.

| Offset | Size | Type | Field | Meaning |
|---|---|---|---|---|
| 0 | 1 | u8 | `type` | `0x11` |
| 1 | 2 | u16 | `x` | Centre of the ring, world pixels, 0–16383. |
| 3 | 2 | u16 | `y` | Centre of the ring, world pixels, 0–16383. |
| 5 | 2 | u16 | `radius` | Radius in pixels, 1–4096. |
| 7 | 2 | u16 | `owner` | The freq holding the ring, or `0xFFFF` for none. |
| 9 | 2 | u16 | `capturing` | The freq taking the ring, or `0xFFFF` for none. |
| 11 | 1 | u8 | `progress` | How far `capturing` has got: 0–255, 255 taken. Must be 0 when `capturing` is none. |
| 12 | 1 | u8 | `flags` | Bit 0 `contested`: more than one team is in the ring. Bit 1 `paused`: between rounds. Other bits are 0; a set unknown bit is `malformed`. |
| 13 | 2 | u16 | `target` | Score that wins a round, 1–65535. |
| 15 | 1 | u8 | `count` | Number of score rows, 0–8. More is `malformed`. |
| 16 | 4 × `count` | | rows | Each a u16 `freq` (not `0xFFFF`) and a u16 `score`. Rows are in order of score, highest first, and no freq appears twice. |

Out-of-range values in `x`, `y` and `radius` are `malformed`.

```
11                STATE
00 1f 60 1a       x 7936, y 6752
a0 00             radius 160
01 00             owner freq 1
00 00             capturing freq 0
80                progress 128
01                contested
2c 01             target 300
02                2 rows
01 00 5a 00       freq 1, score 90
00 00 28 00       freq 0, score 40
```

A server sends `STATE` to every player in the arena who holds the pack:

- when the owner, the capturing team, the contested or paused flag or a
  score changes, and when `progress` changes, at most 10 times a second;
- and at least once a second, so a player who has just entered the arena or
  loaded the pack has the state within a second.

### `EVENT` (S2C, 0x12)

Something worth a sound or a banner. The state it leads to comes in the next
`STATE`.

| Offset | Size | Type | Field | Meaning |
|---|---|---|---|---|
| 0 | 1 | u8 | `type` | `0x12` |
| 1 | 1 | u8 | `kind` | 1 `taken`, 2 `won`, 3 `round`. 0 and values above 3 are `malformed`. |
| 2 | 2 | u16 | `freq` | `taken`: the freq that took the ring. `won`: the freq that won the round. `round`: `0xFFFF`. |

```
12 01 03 00       EVENT taken by freq 3
12 03 ff ff       EVENT a new round starts
```

## How a server runs the hill

These rules make every zone's hill play alike; the messages above are the
contract.

- A player **counts** while in a ship (not a spectator), alive, in the arena,
  and within `radius` of the centre by the last position the server has.
- The ring is **contested** while players of more than one freq count.
  Nothing changes while it is contested, and the owner does not score.
- While players of exactly one freq count and that freq is not the owner,
  that freq takes the ring: if another freq was capturing, its `progress`
  falls first, at the same rate, to 0, and then the new freq starts. When
  `progress` reaches 255 the freq owns the ring, `progress` returns to 0 and
  `capturing` to none, and the server sends `EVENT` `taken`.
- While only the owner counts, `progress` falls at the same rate, to 0: a
  holder that comes back undoes a capture.
- While nobody counts, `progress` falls at half the rate, to 0.
- The owner gains 1 point per second it holds the ring uncontested, the
  first a full second after it took the ring. The first
  freq to reach `target` wins: the server sends `EVENT` `won`, pauses for a
  few seconds with `paused` set, then clears the owner and the scores and
  sends `EVENT` `round`.

## Operations

- **`decode`** — input `{ "payload_hex" }`, the `DATA` payload. The result is
  `{ "msg": "state", "x", "y", "radius", "owner", "capturing", "progress",
  "contested", "paused", "target", "scores": [ { "freq", "score" } ] }` or
  `{ "msg": "event", "kind": "taken" | "won" | "round", "freq" }`, with
  `null` for a freq of `0xFFFF`.
- **`encode`** — input `{ "message" }` in the shape `decode` returns; the
  result is `{ "payload_hex" }`. Encoding refuses a value that decoding
  would call `malformed`.

## Errors

- **`truncated`** — the payload is empty, or ended before the message's last field.
- **`unknown_msg`** — the first byte is not a hill message type.
- **`malformed`** — a field outside its range: a position over 16383, a
  radius of 0 or over 4096, a freq over 9999 that is not `0xFFFF` (or
  `0xFFFF` in a score row), `progress` above 0 with no capturing freq, an
  unknown flag bit, a target of 0, more than 8 rows, rows out of score order
  or with a freq twice, an `EVENT` kind outside 1–3, or an `EVENT` whose
  `freq` does not fit its kind (`0xFFFF` for `taken` or `won`, anything else
  for `round`).

## Security considerations

- The server is the only judge: it counts players from the positions it
  holds, never from anything the pack says. A client cannot claim the ring.
- `STATE` carries no player and no position other than the ring's, which is
  part of the arena: a pack learns nothing the player could not see on the
  map.
- The send rate is bounded (10 a second on change, one a second otherwise),
  so the hill costs each holder well under 1 KB a second.
