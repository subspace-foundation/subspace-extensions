---
id: player-card
title: Player card DATA messages
version: 0.1.0
status: draft
ops: [decode, encode]
errors: [truncated, unknown_msg, malformed]
---

# Player card DATA messages

A player clicks a ship and sees a small card about its pilot: name, titles,
and per game type their rating, wins, losses, matches and rank. A player card
pack on the client asks the zone for the card of the
[selected](lua-client-api.md#selecting-a-ship) player and shows the answer.
This page defines the bytes the pack and a server's player card module
exchange inside [`DATA`](extension-packet.md#data-both-0x10) frames on the
pack's `pack_idx`. Clients (through the pack) and servers both implement it.

The zone owns the data and decides what a card holds, within the
[privacy rules](#privacy). The pack only asks and shows. The reference pack is
`example.player-card`; a server's module is configured with the pack id it
serves, so a zone may ship its own pack that speaks these messages under
another id.

## Compatibility

- Everything here travels in extension `DATA` frames, so only clients that
  completed the [capability handshake](extension-packet.md#compatibility) and
  hold the pack see it. A client without the pack drops `DATA` for a
  `pack_idx` it does not know.
- Any player in the arena has a card, whatever their client, Continuum
  included. The way to hide it is a command the player types
  ([Privacy](#privacy)), so every player can use it.
- Packs have no network access of their own: a card comes only from the zone,
  over `DATA`.

## Payload

The first byte of every payload is the message type. Bytes after the fields a
message defines are ignored, as in
[extension message bodies](extension-packet.md#message-bodies).

| Type | Name | Direction |
|---|---|---|
| `0x01` | `CARD_REQ` | C2S |
| `0x11` | `CARD` | S2C |
| `0x12` | `CARD_NONE` | S2C |

An unknown type is `unknown_msg`: the receiver ignores it. A message received
in the wrong direction is ignored.

**Values.** Little-endian. A **string** (`str8`) is a u8 byte length followed
by that many bytes of UTF-8; invalid UTF-8 is `malformed`. A `pid` is the
player id the client already knows the player by.

**Size.** Every payload is at most 472 bytes, the most one `DATA` frame
carries. A longer payload is `malformed`. The limits below keep every `CARD`
inside it: at most 445 bytes.

**Decoding.** An empty payload is `truncated`, and an unknown first byte
`unknown_msg`. Then a payload over 472 bytes is `malformed`. Then the
decoder reads the fields in wire order and reports the first failure: a field
that does not fit in the bytes left is `truncated`, and a value outside its
range is `malformed`.

### `CARD_REQ` (C2S, 0x01)

| Offset | Size | Type | Field | Meaning |
|---|---|---|---|---|
| 0 | 1 | u8 | `type` | `0x01` |
| 1 | 2 | u16 | `req` | Chosen by the client and returned in the answer. |
| 3 | 2 | u16 | `pid` | The player whose card is asked for. |

```
01 07 00 2a 00    CARD_REQ, req 7, pid 42
```

### `CARD` (S2C, 0x11)

| Offset | Size | Type | Field | Meaning |
|---|---|---|---|---|
| 0 | 1 | u8 | `type` | `0x11` |
| 1 | 2 | u16 | `req` | From the `CARD_REQ`. |
| 3 | 2 | u16 | `pid` | From the `CARD_REQ`. |
| 5 | 1 + n | str8 | `name` | The player's name, 1–20 bytes. |
| | 1 | u8 | `card_flags` | Bit 0 **own**: the card is the asker's own. Bit 1 **hidden**: the player has hidden their card; set only on the asker's own card, and ignored by a client when **own** is clear. Bits 2–7 are reserved: sent as 0, ignored. |
| | 1 | u8 | `title_count` | 0–8. More is `malformed`. |
| | … | | titles | `title_count` titles, each a `str8` of 1–24 bytes, in the order the zone lists them. |
| | 1 | u8 | `stat_count` | 0–8. More is `malformed`. |
| | … | | stats | `stat_count` rows, below, in the order the zone lists them. |

Each stats row:

| Size | Type | Field | Meaning |
|---|---|---|---|
| 1 + n | str8 | `game_type` | 1–16 bytes, such as `"2v2"`. A game type that appears twice is `malformed`. |
| 2 | u16 | `rating` | `0xFFFF` means none yet. A rating above `0xFFFE` is sent as `0xFFFE`. |
| 2 | u16 | `wins` | |
| 2 | u16 | `losses` | |
| 2 | u16 | `matches` | Matches played, draws and unfinished ones included. |
| 2 | u16 | `rank` | The player's place in the game type's public ranking, from 1; 0 means unranked. |

A zone with no statistics for the player sends `CARD` with `stat_count` 0.
`wins`, `losses`, `matches` and `rank` that would not fit in 16 bits are sent
as `0xFFFF`, so a receiver checks no sum between them.

```
11 07 00 2a 00 05 41 6c 69 63 65 00 01 07 56 65 74 65 72 61 6e
01 03 32 76 32 d2 04 0c 00 08 00 15 00 03 00
    CARD for req 7, pid 42: "Alice", not own, one title "Veteran",
    one row: 2v2, rating 1234, 12 wins, 8 losses, 21 matches, rank 3
```

### `CARD_NONE` (S2C, 0x12)

| Offset | Size | Type | Field | Meaning |
|---|---|---|---|---|
| 0 | 1 | u8 | `type` | `0x12` |
| 1 | 2 | u16 | `req` | From the `CARD_REQ`. |
| 3 | 2 | u16 | `pid` | From the `CARD_REQ`. |
| 5 | 1 | u8 | `reason` | 0 **not_here**: no such player in the asker's arena. 1 **hidden**: the player has hidden their card. 2 **rate**: the asker asked too often. Other values are `malformed`. |

```
12 08 00 2b 00 01    CARD_NONE for req 8, pid 43: hidden
```

## Server behaviour

A server answers each `CARD_REQ` it accepts with exactly one `CARD` or
`CARD_NONE`, carrying the request's `req` and `pid`, in this order of checks:

1. **Rate.** At most 2 requests per asking player per second of server time, counted
   in whole seconds. A later request in the same second is answered
   `CARD_NONE` with `rate`. A server MAY drop, without an answer, requests
   beyond 10 in a second.
2. **Same arena.** If `pid` is not a player in the asker's arena now
   (spectators included), the answer is `CARD_NONE` with `not_here`. The
   asker's own `pid` is always here.
3. **Hidden.** If the player has hidden their card and is not the asker, the
   answer is `CARD_NONE` with `hidden`.
4. Otherwise the answer is `CARD`. On the asker's own card the server sets
   **own**, and **hidden** if they have hidden it, so the player sees what
   others see and that it is hidden.

The pack asks for players the client shows, usually the selected one, and
asks again only when the selection changes or the player asks to refresh.

## Privacy

A card is public information, shown to whoever is in the same arena. A
server MUST follow these rules:

- **Public data only.** A card holds the player's name, the titles the zone
  shows publicly, and per game type the rating, wins, losses, matches and rank
  that the zone's public statistics already show. A server MUST NOT put any
  other information about the player in a card, in any field: never an IP
  address, machine id, email, real name, last time seen, arena, position or
  location, or anything only staff can see.
- **Same arena.** A server MUST answer `not_here` for a player outside the
  asker's arena, so cards cannot be used to find a player or to list a zone.
- **Rate.** A server MUST apply the rate limit above.
- **Opt out.** A server MUST let every player hide their card with a typed
  command, `?card off` (and `?card on` to show it again), keep the choice
  between visits, and answer `hidden` to others while it is off. Because it is
  a command, a player without the pack can use it too.

## Operations

- **`decode`** — input `{ "payload_hex" }`, the `DATA` payload. The result has
  `"msg"` (`"card_req"`, `"card"`, `"card_none"`) and the message's fields:
  - `card_req`: `req`, `pid`.
  - `card`: `req`, `pid`, `name`, `own`, `hidden` (booleans), `titles` (a
    list of strings) and `stats`, a list of `{ "game_type", "rating",
    "wins", "losses", "matches", "rank" }`, with `rating` `null` for
    `0xFFFF` and `rank` `null` for 0.
  - `card_none`: `req`, `pid`, `reason` (`"not_here"`, `"hidden"`,
    `"rate"`).

  Lists keep the wire order. Reserved bits are not reported.
- **`encode`** — input `{ "message" }` in the shape `decode` returns; the
  result is `{ "payload_hex" }`, with reserved bits 0. Encoding refuses what
  decoding would refuse.

## Errors

- **`truncated`** — the payload is empty, or ended before the message's last
  field.
- **`unknown_msg`** — the first byte is not a player card message type.
- **`malformed`** — a payload over 472 bytes, a value outside the range this
  page gives, a duplicate game type, or invalid UTF-8.

## Security considerations

- The server is the only judge of what a card holds; a server MUST NOT accept
  a message type meant for clients from a client.
- Counts and string lengths come from the wire: a decoder checks each against
  the bytes present before reading on, and the 472-byte cap bounds every
  message.
- The [privacy rules](#privacy) keep a card to what the zone already shows in
  public, keep cards inside the arena, and bound how fast anyone can collect
  them.
- Names, titles and game types are shown as plain text, never interpreted as
  markup or commands.
