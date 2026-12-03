---
id: tile-layer
title: Tile layer (TILE_LAYER)
version: 0.1.1
status: draft
ops: [decode, encode, apply]
errors: [truncated, unknown_kind, malformed]
---

# Tile layer (TILE_LAYER)

The tile layer is a server-owned overlay of map tiles for one arena. A server
module changes it at run time (walls that appear, break or move) and the server
sends each change to every client granted `tile_layer`. Clients draw and
collide with the overlay exactly as with map tiles. The downloaded map file is
never changed. This page defines the body of the
[`TILE_LAYER`](extension-packet.md#tile_layer-s2c-0x11) extension message and
what client and server do with it. Servers send it; clients receive it.

## Compatibility

- `TILE_LAYER` is `msg` `0x11` of the [extension frame](extension-packet.md#messages),
  server to client, a control message (`pack_idx` `0xFFFF`), sent as a reliable
  datagram or, when larger than the frame limit, in a sized transfer. A server
  MUST NOT send it to a peer whose `CAPS_ACK` did not grant `tile_layer`.
- Clients that never send `CAPS`, and clients not granted `tile_layer`, see no
  overlay. They fly through overlay walls. An arena whose overlay changes where
  ships can go SHOULD therefore admit only clients granted `tile_layer`, by the
  server's usual arena refusal. In any arena, a server MUST NOT treat a client
  that was not granted `tile_layer` as cheating because it ignored the overlay.
- The map file (`.lvl`), its checksum and the map checksum exchange are not
  changed: a client computes them over the downloaded map alone, never over
  the overlay.
- Doors (S2C `0x18`) and bricks (S2C `0x21`) work as before. Where a brick lies
  on an overlay cell, the cell is solid either way.

## The overlay

The overlay has one cell for each map tile position: x and y from 0 to 1023.
Each cell holds a tile value:

| Value | Meaning |
|---|---|
| `0` | No overlay. The map tile applies. |
| `1`–`160` | A wall tile of that number. |
| `171` | The safe-zone tile. |

Every other value is `malformed` in this version. A later version may allow
more.

The **effective tile** of a position is its overlay value when that is not 0,
and otherwise the map tile. A client MUST draw and collide with the effective
tile, as it would with a map tile of that value: ships, bullets, bombs, mines,
bricks placed by players, and prizes. An overlay cell replaces the map tile
under it, so an overlay can cover map tiles but cannot remove a map wall.

A server that simulates movement or weapons (for example, for anti-cheat or
bots) MUST use the effective tile for clients granted `tile_layer`.

### Lifetime

- The overlay belongs to the arena and starts empty when the arena is created.
- A client's copy starts empty when it enters an arena, and is discarded when it
  leaves the arena or receives a new map for it.
- After a client granted `tile_layer` has entered an arena (after the server
  sends S2C `0x02`), the server MUST send it the arena's whole non-empty
  overlay, as `SET` and `FILL` messages, before any later change.
- After that, the server sends every change to every granted client in the
  arena, in the order the changes were made. `TILE_LAYER` is sent reliably, so
  clients apply messages in the order sent.

## Layout

The body of the extension frame. Little-endian.

| Offset | Size | Type | Field | Meaning |
|---|---|---|---|---|
| 0 | 1 | u8 | `kind` | 1 `SET`, 2 `FILL`, 3 `RESET`. Other values are `unknown_kind`. |
| 1 | … | | | Depends on `kind`, below. |

A message is applied whole or not at all: a receiver that finds any error in
a body ignores the whole message. Bytes after the last field of a kind are
ignored, as on every [extension message body](extension-packet.md#message-bodies).
An encoder writes the fields of the kind and nothing after them.

### `SET` (kind 1)

Sets individual cells.

| Offset | Size | Type | Field | Meaning |
|---|---|---|---|---|
| 1 | 2 | u16 | `count` | Number of changes, 1–65535. 0 is `malformed`. |
| 3 | 5 × `count` | | changes | Each below. |

Each change:

| Size | Type | Field | Meaning |
|---|---|---|---|
| 2 | u16 | `x` | 0–1023, otherwise `malformed`. |
| 2 | u16 | `y` | 0–1023, otherwise `malformed`. |
| 1 | u8 | `tile` | A [tile value](#the-overlay). |

A `SET` whose `count` needs more bytes than are present is `truncated` before
any change is checked; otherwise fields are checked in wire order. Changes apply in order, so when a position appears twice the later value
stays. A `SET` that fits one datagram under the default frame limit carries at
most 93 changes.

Worked example: wall tile 5 at (512, 300), and clear (513, 300):

```
01                kind SET
02 00             count 2
00 02 2c 01 05    x 512, y 300, tile 5
01 02 2c 01 00    x 513, y 300, tile 0 (clear)
```

### `FILL` (kind 2)

Sets every cell of a rectangle to one value.

| Offset | Size | Type | Field | Meaning |
|---|---|---|---|---|
| 1 | 2 | u16 | `x` | Left column, 0–1023. |
| 3 | 2 | u16 | `y` | Top row, 0–1023. |
| 5 | 2 | u16 | `w` | Width in tiles, 1–1024. |
| 7 | 2 | u16 | `h` | Height in tiles, 1–1024. |
| 9 | 1 | u8 | `tile` | A [tile value](#the-overlay). |

The rectangle MUST lie inside the map: `x + w` ≤ 1024 and `y + h` ≤ 1024.
Anything else, or a field out of range, is `malformed`.

Worked example: a 1 × 4 wall of tile 1 from (100, 200) down:

```
02  64 00  c8 00  01 00  04 00  01
```

### `RESET` (kind 3)

No fields: every cell of the overlay becomes 0.

```
03
```

## Operations

- **`decode`** — input `{ "body_hex" }`, the extension message body. The
  result is `{ "kind": "set", "changes": [ { "x", "y", "tile" } … ] }`,
  `{ "kind": "fill", "x", "y", "w", "h", "tile" }` or `{ "kind": "reset" }`.
- **`encode`** — input `{ "message" }` in the shape `decode` returns; the
  result is `{ "body_hex" }`. Encoding refuses what decoding would refuse.
- **`apply`** — input `{ "map", "bodies", "probe" }`. `map` is a list of
  `{ "x", "y", "tile" }`: the map's non-zero tiles (every other map tile is 0).
  `bodies` is a list of `{ "body_hex" }`, message bodies applied in order to an empty
  overlay; a body that `decode` refuses is skipped. `probe` is a list of
  `{ "x", "y" }`. The result is
  `{ "tiles": [ … ], "overlay_cells", "skipped": [ … ] }`: the effective tile at
  each probe, the number of non-zero overlay cells at the end, and the indexes
  (from 0) of the skipped bodies.

## Errors

- **`truncated`** — the body ended before the last field of its kind, or
  before the last change of a `SET`.
- **`unknown_kind`** — `kind` is not one this page defines. Ignore the message.
- **`malformed`** — a field out of range: a coordinate, size, count or tile
  value, or a `FILL` that leaves the map.

## Security considerations

- The server alone writes the overlay. There is no client-to-server tile
  message, and pack scripts can read the overlay but not change it.
- `count` comes from the wire: check it against the bytes present before
  allocating. A `FILL` touches at most 1 048 576 cells; a client SHOULD store
  the overlay so that this costs no more than the map itself.
- Because the map checksum ignores the overlay, a client cannot use the
  overlay to pass a modified map, and a server cannot use it to make a classic
  client fail its checksum.

## Changes

- **0.1.1** — Vectors only, no change on the wire. `encode-fill-whole-map`
  expected a stray byte after `tile` and now expects the 10-byte body.
  `encode-reset-trailing-ignored` expected bytes no message field produces and
  is removed. Its decode twin still checks that trailing bytes are ignored. The
  page now states that an encoder writes nothing after the last field.
