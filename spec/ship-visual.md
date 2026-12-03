---
id: ship-visual
title: Ship visuals (SHIP_VISUAL) and ship sheets
version: 0.1.0
status: draft
ops: [resolve, fanout, load_sheets]
errors: [malformed]
---

# Ship visuals (SHIP_VISUAL) and ship sheets

A server module (a shop selling a larger hull, for example) can give one
player's ship a larger collision radius and a sprite from a pack. The original
protocol can tell only that player: its radius travels in the per-player
settings packet, S2C `0x0F`, and nobody else receives that packet. Everyone else
would still draw and collide with a stock ship. The
[`SHIP_VISUAL`](extension-packet.md#ship_visual-s2c-0x12) message tells every
client granted `ship_visual` how to draw and collide with that ship. This page
says when servers send it, what clients do with it, and how a pack declares
the ship sheets it refers to. Servers and clients both implement it.

The bytes of `SHIP_VISUAL` are defined on the
[extension packet page](extension-packet.md#ship_visual-s2c-0x12).

## Compatibility

- `SHIP_VISUAL` is `msg` `0x12`, server to client, a control message, sent
  reliably. A server MUST NOT send it to a peer whose `CAPS_ACK` did not grant
  `ship_visual`.
- Clients that were not granted `ship_visual`, Continuum among them, draw and
  collide with the stock ship. An arena that gives ships a non-stock radius
  SHOULD therefore admit only clients granted `ship_visual`. A server MUST NOT
  treat a client as cheating because it collided with the stock radius when it
  was not granted `ship_visual`.
- The settings packet is unchanged. When a radius is 255 or less, the server
  SHOULD also give the described player the same `Ship:Radius` in its own
  settings packet, so that the settings checksum and the player's own client
  agree with everyone else.

## Visual state

Each player in an arena has a **visual**: a radius, and optionally a sprite.
The stock visual is the arena's `Ship:Radius` for the player's ship (with 0
meaning 14 pixels) and the ship's ordinary sprite.

A `SHIP_VISUAL` for player `pid` carries:

- `ship_kind`, 0–7: the ship this visual is for;
- `radius_px`, 0–1024: the collision radius in pixels, or 0 for the stock
  radius;
- optionally a sprite: `sprite_id` in the pack whose index, **in the
  receiving client's session**, is `sheet_pack_idx`.

### Client rules

A client keeps, for each player, the last `SHIP_VISUAL` it received for that
player, and applies it as follows.

- The stored visual applies only while the player flies the ship `ship_kind`.
  Otherwise the player has the stock visual.
- **Any ship change of that player clears the stored visual**, including a
  change into spectator mode and a change back to the same ship. The server
  sends a new `SHIP_VISUAL` after the change if the new ship is not stock.
- A player leaving the arena clears it. A `SHIP_VISUAL` for a player id the
  client does not know is ignored.
- A `SHIP_VISUAL` with `radius_px` 0 and no sprite returns the player to the
  stock visual.
- The **radius** is used everywhere the client uses that ship's radius: its
  collision with walls, weapons hitting it, prizes, flags and the ball. It
  applies to the client's own ship too, and then takes precedence over the
  radius in the client's settings.
- The **sprite** is the [ship sheet](#ship-sheets) with id `sprite_id` in the
  pack at `sheet_pack_idx`. If the client does not hold that pack, the pack
  has no valid sheet with that id, or its image cannot be loaded, the client
  draws the stock sprite. The radius still applies.
- A sprite frame is drawn centred on the ship's position, whatever its size.

A `SHIP_VISUAL` that the extension packet decoder refuses is ignored and
changes nothing.

### Server rules

- A server sends a `SHIP_VISUAL` for a player to every client in the arena
  granted `ship_visual`, the described player included:
  - when that player's visual changes;
  - after that player changes ship, if the new ship's visual is not stock;
  - to a granted client entering the arena, one for every other player in
    the arena whose visual is not stock, after the server has told that client
    about those players.
- To return a player to the stock visual without a ship change, the server
  sends `radius_px` 0 with no sprite.
- The sprite is sent per recipient. The server writes the sprite only to a
  recipient that holds the sheet's pack, with that recipient's own
  `pack_idx` for it, and leaves it out for everyone else.
- A spectator has no visual; no `SHIP_VISUAL` describes a spectator.
- Weapons, collisions and any anti-cheat check the server runs MUST use the
  described player's radius from its visual, the same one the clients use.

## Ship sheets

A pack declares ship sprites in its `manifest.toml` as `[[ship_sheet]]` tables
(the [pack format](pack-format.md#manifest-fields) reserves them for this
page):

```toml
[[ship_sheet]]
id = 7                              # 1–65535, unique in the pack
asset = "assets/graphics/hull.png"  # a PNG in the pack
frame_width = 96                    # optional, with frame_height
frame_height = 96
```

| Field | Required | Meaning |
|---|---|---|
| `id` | yes | Integer 1–65535, unique among this pack's sheets. |
| `asset` | yes | A pack path under `assets/` ending `.png`, listed in the pack's `[files]`. |
| `frame_width`, `frame_height` | no | Integers 8–1024. Both or neither. |

A sheet holds the 40 rotation frames of one ship in 10 columns and 4 rows,
like the stock ship sheets: frame `n` is at column `n mod 10`, row `n div 10`,
frame 0 points up and frames turn clockwise. So the image MUST be exactly
`10 × frame_width` pixels wide and `4 × frame_height` high. Without
`frame_width` and `frame_height`, they are the image width over 10 and the
height over 4, which must both be whole numbers from 8 to 1024. Frames need
not be square.

A sheet that breaks any rule is invalid and is not used, and so is every sheet
of the pack that shares an id with another. An invalid sheet does not make the
pack invalid: the pack loads, and players with that sprite are drawn stock.
Sheet size and radius are independent; a pack SHOULD give a sheet a
size close to twice the radius the server uses with it.

## Operations

- **`resolve`** — what a client draws and collides with. Input
  `{ "stock_radius", "events", "pid" }`. `stock_radius` is a list of 8 numbers,
  the arena's `Ship:Radius` for ships 0–7. `events` are applied in order, each
  one of:
  - `{ "enter": { "pid", "ship" } }` — a player enters the arena;
  - `{ "ship_change": { "pid", "ship" } }`;
  - `{ "leave": { "pid" } }`;
  - `{ "ship_visual_hex": "…" }` — a whole `SHIP_VISUAL` extension frame,
    decoded as a datagram with the default frame limit. A frame the decoder
    refuses is ignored.

  `ship` is 0–7 for the ships or 8 for spectator. The result for player `pid`
  is `{ "present", "ship", "radius", "sprite" }`: whether the player is in the
  arena, its ship, the radius in pixels, and `{ "pack_idx", "sprite_id" }` or
  `null`. A spectator has `radius` `null` and `sprite` `null`; a player not
  present has `ship`, `radius` and `sprite` `null`.
- **`fanout`** — what a server sends when one player's visual is set. Input
  `{ "subject", "players" }`. `subject` is
  `{ "pid", "ship", "radius_px", "sprite" }`, with `sprite`
  `{ "pack", "sprite_id" }` (a pack id) or `null`. `players` lists everyone in
  the arena, the subject included, as `{ "pid", "granted", "packs" }`, where
  `granted` says whether `ship_visual` was granted and `packs` maps each pack id
  the player holds to its `pack_idx`. The result is `{ "frames" }`, a list of
  `{ "to", "frame_hex" }` in ascending `to`: the whole extension frames sent.
  A spectator subject gives no frames. A field outside its range is
  `malformed`.
- **`load_sheets`** — input `{ "sheets", "images" }`: the `[[ship_sheet]]`
  tables as JSON objects, and a map from asset path to `{ "width", "height" }`
  for the PNG files the pack holds. The result is
  `{ "valid", "invalid" }`: `valid` lists `{ "id", "frame_width",
  "frame_height" }` for the sheets that can be used, in input order, and
  `invalid` lists the indexes (from 0) of the others.

## Errors

- **`malformed`** — a `fanout` input with a field outside its range: a ship
  above 8, a radius above 1024, or a sprite id of 0.

## Security considerations

- `SHIP_VISUAL` is server-sent only. A client cannot change its own radius:
  there is no client-to-server form, and a pack script cannot send one.
- A large radius is a gameplay choice the server makes for everyone at once.
  Because the server's own hit tests use the same radius, a client that
  ignores `SHIP_VISUAL` gains nothing against the server.
- Ship sheet images are untrusted pack content: a client checks their
  dimensions before allocating frames, and the size limits above bound the
  memory one sheet can take.
