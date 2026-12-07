---
id: name-effects
title: Name effects DATA messages
version: 0.1.0
status: draft
ops: [decode, encode]
errors: [truncated, unknown_msg, malformed]
---

# Name effects DATA messages

A name effect is an animated decoration a player wears on their name: flames,
sparkles, smoke, electric arcs, frost, stars in orbit. Everyone in the arena
whose client holds the effects pack sees it round that player's name label.
The zone decides who wears what, the way it decides
[ship skins](ship-visual.md#skins): a player earns an effect or is given one,
then chooses which to wear. This page defines the bytes the server sends the
pack inside [`DATA`](extension-packet.md#data-both-0x10) frames on the pack's
`pack_idx`, so the pack knows which effect each player wears. Servers and
clients (through the pack) both implement it.

The reference pack is `foundation.name-fx`. A server's module is configured
with the pack id it serves, so a zone may ship its own pack that reads these
messages under another id.

## Compatibility

- Everything here travels in extension `DATA` frames, so only clients that
  completed the [capability handshake](extension-packet.md#compatibility)
  and were given the pack's `pack_idx` see it. A client without the pack
  drops `DATA` for a `pack_idx` it does not know. Classic clients, Continuum included, and
  clients without the pack see every name plain.
- The effects pack is a [cosmetic pack](pack-format.md#cosmetic-packs): its
  manifest says `cosmetic = true`, so it is always optional and a player who
  turns "Show cosmetics" off sees plain names.
- A name effect changes nothing but drawing. The player's name, its colour
  (the one that tells friend from foe), the ship and the radar are drawn as
  they would be without it.

## Payload

The first byte of every payload is the message type. Bytes after the fields a
message defines are ignored, as in
[extension message bodies](extension-packet.md#message-bodies).

| Type | Name | Direction |
|---|---|---|
| `0x01` | `HELLO` | C2S |
| `0x11` | `ALL` | S2C |
| `0x12` | `SET` | S2C |

An unknown type is `unknown_msg`: the receiver ignores it, and so does a
server that receives a server-to-client type.

**Values.** Little-endian. A **pid** is a player id as the core protocol
gives it, 0–65534; `0xFFFF` is `malformed`. An **effect** is a u8: 0 means
none (a plain name), and 1–255 name an effect the pack draws (see
[Effect ids](#effect-ids)).

Both messages carry a list of entries, each 3 bytes:

| Offset | Size | Type | Field | Meaning |
|---|---|---|---|---|
| 0 | 2 | u16 | `pid` | The player. |
| 2 | 1 | u8 | `effect` | The effect the player wears, or 0 for none. |

A message holds at most 150 entries, so that it fits the default
[frame limit](extension-packet.md#size-limits): 2 + 3 × 150 = 452 bytes. More
is `malformed`, and so is a pid that appears twice in one message.

### `HELLO` (C2S, 0x01)

The pack has just started and knows nothing. A client drops `DATA` for a pack
that is not running, so a pack that starts after the player entered the arena
(it was downloaded, turned on, or "Show cosmetics" was turned on) has missed
the `ALL`. It sends `HELLO` when it starts, and the server answers with
`ALL`.

| Offset | Size | Type | Field | Meaning |
|---|---|---|---|---|
| 0 | 1 | u8 | `type` | `0x01` |

```
01                HELLO
```

### `ALL` (S2C, 0x11)

Every effect worn in the arena. The receiver forgets what it knew and keeps
these.

| Offset | Size | Type | Field | Meaning |
|---|---|---|---|---|
| 0 | 1 | u8 | `type` | `0x11` |
| 1 | 1 | u8 | `count` | Number of entries, 0–150. |
| 2 | 3 × `count` | | entries | Players wearing an effect. An `effect` of 0 is `malformed`: a plain name is not listed. |

```
11                ALL
02                2 entries
05 00 01          pid 5 wears effect 1 (flames)
2a 00 06          pid 42 wears effect 6 (orbit)
```

An arena where nobody wears an effect is `11 00`.

### `SET` (S2C, 0x12)

Changes. The receiver updates the players listed and keeps the rest.

| Offset | Size | Type | Field | Meaning |
|---|---|---|---|---|
| 0 | 1 | u8 | `type` | `0x12` |
| 1 | 1 | u8 | `count` | Number of entries, 1–150. 0 is `malformed`. |
| 2 | 3 × `count` | | entries | Each player's effect from now on; 0 takes it off. |

```
12                SET
01                1 entry
05 00 00          pid 5 now has a plain name
```

## How a server sends effects

These rules keep every holder's view of the arena the same.

- "A holder" below is a client the server has given the pack's `pack_idx`
  in its extension handshake: the server cannot tell whether the player has
  the pack turned on, so it sends to every client it gave the index.
- When a holder enters an arena, and when it sends `HELLO` from inside one,
  the server sends it `ALL` with every player in that arena who wears an
  effect, the client's own player included. If more than 150 do, `ALL`
  carries the first 150 and `SET` messages carry the rest.
- A server answers at most one `HELLO` a second from each client, and
  defers rather than drops: a `HELLO` within a second of the last answer is
  answered when that second is up, and further `HELLO`s while one is waiting
  add nothing (one waiting answer per client). So a pack turned off and on
  again within a second still gets the table. A `HELLO` from a client in no
  arena is ignored, and a waiting answer is dropped if the client leaves
  the arena first (entering the next one sends `ALL` anyway).
- When a player who wears an effect enters the arena, the server sends `SET`
  with that player to every holder already in it.
- When a player puts an effect on, changes it or takes it off, or loses the
  right to wear it, the server sends `SET` with the new effect (0 for none)
  to every holder in the arena.
- When a player who wears an effect leaves the arena, the server sends `SET`
  with effect 0 to every holder still in it, so a later player given the same
  pid does not inherit the effect.
- Messages go as reliable datagrams, in order, and never to a client outside
  that arena.

A server MUST NOT send an effect a player may not wear. Who may wear what is
the zone's business; a server SHOULD treat effects as it treats
[skins](ship-visual.md#skins): some free to all, some for staff or a squad,
and others earned as grants that are kept per player name. The player chooses
among the effects they may wear, and the choice is kept per name.

## Effect ids

Ids 1–255 are the pack's own: the pack decides how each is drawn, and the
zone is configured with the ids its pack draws. A pack draws an id it does
not know, and a pid it is not drawing, as a plain name. That is not an error.

The reference pack, `foundation.name-fx`, draws:

| Id | Effect |
|---|---|
| 1 | Flames rising from the name |
| 2 | Sparkles twinkling round it |
| 3 | Smoke drifting off it |
| 4 | Electric arcs along it |
| 5 | Frost crystals and a cold mist |
| 6 | Stars and a comet in orbit round it |

## How a pack draws effects

These rules hold for any pack that reads these messages.

- A pack draws an effect only round a name label the client draws now, from
  the `label` box of
  [`visible_players()`](lua-client-api.md#what-a-pack-can-see), and only on
  [the under layer](lua-client-api.md#the-under-layer), so an effect never
  covers a ship, a shot or a name.
- A player the client does not draw on screen gets no effect, whatever the
  pack has been told. The messages say who wears what; they never say where
  anyone is.
- A pack SHOULD keep its drawing small, beyond the client's own
  [particle](lua-client-api.md#particles) and [draw cost](lua-client-api.md#draw-cost)
  caps: at most 24 live particles per name; the full effect only on the 8
  labels nearest the player's ship, a glow alone on the next 16, and nothing
  on the rest; and an effect fading out over half a second when its label
  leaves the screen.

## Operations

- **`decode`** — input `{ "payload_hex" }`, the `DATA` payload. The result is
  `{ "msg": "hello" }`, or `{ "msg": "all" | "set", "entries": [ { "pid",
  "effect" } ] }` with the entries in payload order.
- **`encode`** — input `{ "message" }` in the shape `decode` returns; the
  result is `{ "payload_hex" }`. Encoding refuses a message that decoding
  would call `malformed`.

The vectors cover these two operations. The server rules in
[How a server sends effects](#how-a-server-sends-effects) (when `ALL` and
`SET` go, and the deferred `HELLO` answer) are not wire operations, so an
implementation tests them itself: for example, a second `HELLO` within the
second is answered once, when the second is up, and not before.

## Errors

A decoder checks in this order and reports the first that fails:
1. the payload is empty: `truncated`;
2. the first byte is not a message type: `unknown_msg` (a `HELLO` is
   complete after its type byte);
3. there is no `count` byte: `truncated`;
4. `count` is over 150, or 0 in a `SET`: `malformed`;
5. the payload is shorter than `count` entries: `truncated`;
6. the entries, in order: a pid of `0xFFFF`, effect 0 in `ALL`, or a pid
   already seen: `malformed`.

So `11 97` (151 entries promised, none present) is `malformed`, and
`12 02 ff ff 01` (two promised, one present) is `truncated`.

- **`truncated`** — the payload is empty, or ended before the last entry its
  `count` promises.
- **`unknown_msg`** — the first byte is not a name-effects message type.
- **`malformed`** — a `count` over 150, a `SET` with no entries, an `ALL`
  entry with effect 0, a pid of `0xFFFF`, or a pid twice in one message.

## Security considerations

- The server is the only judge of who wears what. The pack can only ask
  for the table again with `HELLO`, which changes nothing and is answered
  at most once a second, so a client cannot use it to make the server flood
  the arena: the answer goes to that client alone.
- The messages carry pids and effect ids only: no position, ship or state.
  Every pid listed is a player in the arena, which the stat box lists for
  every player. A pack still learns where a player is only from
  `visible_players()`, which holds only what the client draws.
- An effect is drawn beneath ships and names and can be turned off with
  "Show cosmetics", so a zone cannot use one to hide a ship, disguise a name
  or force looks on a player who does not want them.
- A message is at most 452 bytes and a receiver keeps at most one effect per
  pid, so hostile input costs the receiver a bounded table. The server sends
  on change only, plus one `ALL` per arena entry.
