---
id: ship-visual
title: Ship visuals (SHIP_VISUAL) and ship sheets
version: 0.4.2
status: draft
ops: [resolve, fanout, load_sheets, choose_sprite]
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
- A visual whose radius is the stock radius for its ship is a
  [skin](#skins): its sprite is drawn only if the sheet is a valid skin for
  that ship (see [Drawing a skin](#drawing-a-skin)); otherwise the client
  draws the stock sprite.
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
- A player's [skin](#skins) is sent as a visual with `radius_px` 0 and the
  skin's sheet as the sprite. When the arena itself gives the player's ship a
  visual that is not stock, that visual is sent instead and the skin is not.
- Weapons, collisions and any anti-cheat check the server runs MUST use the
  described player's radius from its visual, the same one the clients use.

## Ship sheets

A pack declares ship sprites in its `manifest.toml` as `[[ship_sheet]]` tables
(the [pack format](pack-format.md#manifest-fields) reserves them for this
page). A [personal pack](pack-format.md#personal-packs)'s ship sheets are not
used: no `SHIP_VISUAL` can name one, since a personal pack has no `pack_idx`.

```toml
[[ship_sheet]]
id = 7                              # 1–65535, unique in the pack
asset = "assets/graphics/hull.png"  # a PNG in the pack
frame_width = 96                    # optional, with frame_height
frame_height = 96
roll_asset = "assets/graphics/hull-roll.png"  # optional roll image
```

A [skin](#skins) is a sheet with `skin_ships`:

```toml
[[ship_sheet]]
id = 2
asset = "assets/ships/ember.png"    # 360 × 144: 36-pixel frames
roll_asset = "assets/ships/ember-roll.png"
skin_ships = [0]                    # Warbird
name = "Ember"
```

| Field | Required | Meaning |
|---|---|---|
| `id` | yes | Integer 1–65535, unique among this pack's sheets. |
| `asset` | yes | A pack path under `assets/` ending `.png`, listed in the pack's `[files]`. |
| `frame_width`, `frame_height` | no | Integers 8–1024. Both or neither. |
| `roll_asset` | no | A pack path under `assets/` ending `.png`, listed in the pack's `[files]`: the sheet's [roll image](#roll-images). |
| `skin_ships` | no | A non-empty list of distinct integers 0–7, the ships (0 Warbird to 7 Shark) that may wear this sheet as a [skin](#skins). |
| `name` | no | A string of 1–32 characters: the sheet's name, for menus and lists. |

A sheet holds the 40 rotation frames of one ship in 10 columns and 4 rows,
like the stock ship sheets: frame `n` is at column `n mod 10`, row `n div 10`,
frame 0 points up and frames turn clockwise. So the image MUST be exactly
`10 × frame_width` pixels wide and `4 × frame_height` high. Without
`frame_width` and `frame_height`, they are the image width over 10 and the
height over 4, which must both be whole numbers from 8 to 1024. Frames need
not be square.

For both sheets and roll images, the dimensions here replace the
2048-pixel side limit in [pack-format](pack-format.md#image-limits).
A client MUST check the header dimensions before decoding and count both
images against the pack's shared 64 MiB decoded RGBA budget. If the sheet
would exceed the budget, draw stock. If only the roll image would exceed
it, keep the sheet and draw level.

A sheet that breaks any rule is invalid and is not used, and so is every sheet
of the pack that shares an id with another. An invalid sheet does not make the
pack invalid: the pack loads, and players with that sprite are drawn stock.
Sheet size and radius are independent; a pack SHOULD give a sheet a
size close to twice the radius the server uses with it.

### Roll images

A classic ship banks: when it thrusts across the direction it is moving in, it
is drawn rolled, one wing down. Each stock ship has a roll file beside its flat
frames (`wbroll.bm2` for the Warbird, `jvroll.bm2` for the Javelin, and so on),
and a ship sheet MAY have one too, named by `roll_asset`.

A roll image holds the ship at 10 roll angles, each a block laid out like the
sheet itself (40 headings in 10 columns and 4 rows), the blocks stacked top to
bottom: rolled left 45°, 36°, 27°, 18° and 9°, then right 9°, 18°, 27°, 36°
and 45°. Left means the ship's left wing goes down. The level ship is not
repeated: it is the sheet. Roll step `r`, from −5 (left 45°) to 5 (right 45°),
is block `r + 5` when `r` is negative and block `r + 4` when it is positive,
so heading `n` at roll step `r` is at column `n mod 10`, row
`4 × block + n div 10`. The stock roll files have this layout with 36-pixel
frames (360 × 1440).

A roll image uses its sheet's frame size: it MUST be exactly
`10 × frame_width` pixels wide and `40 × frame_height` high, and a sheet with a
roll image MUST have frames no larger than 64 × 64 pixels. A roll image that
breaks a rule, or whose path breaks the `asset` rules, is not used: the sheet
stays valid and its ship is drawn level. Clients that do not draw roll frames
ignore `roll_asset`.

### Choosing the roll frame

Roll is drawing only. It MUST NOT change the ship's position, its collisions,
or anything the client sends. The rule below is how a client SHOULD choose the
roll step; a client MAY draw every ship level instead.

- **When.** Only a thrusting ship rolls, forward or in reverse. A ship with no
  thrust, or one moving slower than 100 pixels per 10 seconds, has target
  roll step 0.
- **Target.** Let `φ` be the angle from the ship's direction of travel (its
  velocity) to its heading (where its nose points), measured clockwise on
  screen. The target roll step is `round(5 × sin φ)`, rounding halves away
  from zero. So a ship whose nose is turned square across its travel rolls the
  full 45° towards the side its nose is turned to, and one flying nose first
  or tail first stays level. The rule is the same in reverse: what decides the
  roll is how far the ship is turned across its travel.
- **Easing.** The drawn roll step moves one step towards the target every
  40 ms (every 4 ticks of 10 ms), so a full roll takes 200 ms, and it returns
  to level the same way when the thrust stops.
- **Other players.** The original position packets do not say whether a ship
  is thrusting. For other players a client MAY estimate it from the change in
  the ship's reported velocity: a change along its heading means it is
  thrusting. It then holds that estimate until the next report.
- **Which image.** A ship drawn with a pack sheet uses that sheet's roll
  image, and a ship drawn with a stock sprite uses the stock roll file for its
  ship if the client has one. Where a [stock sheet](pack-format.md#stock-sheets)
  replaces the ship, the client draws the ship's replacement instead, which
  has no roll image, so it is drawn level. With no usable roll image, the ship
  is drawn level, whatever its roll step.

For example, take a ship travelling up the screen while it thrusts. With its
nose turned 90° clockwise (pointing right) the target is step 5, right 45°;
36° clockwise (four headings), step 3 (right 27°: 5 × sin 36° is about 2.94);
90° anticlockwise, step −5; 180° (tail first), step 0.

### Skins

A skin changes how one player's ship looks to everyone in the arena, and
nothing else: the ship keeps its radius, its physics and its settings. A zone
decides who wears which skin (for example a reward, a squad's colours or a
staff hull) and sends it as an ordinary `SHIP_VISUAL` with the stock radius.
Clients that were not granted `ship_visual`, or that do not hold the skin's
pack, draw the stock ship.

[Name effects](name-effects.md) are assigned the same way: the zone decides
who may wear which, and the player chooses among them. They travel as `DATA`
on their own pack rather than in `SHIP_VISUAL`.

A skin must not hide or disguise a ship. So a sheet with `skin_ships` is a
**skin sheet**, and it is valid only if, besides the rules for every sheet:

- its frames are exactly 36 × 36 pixels, the size of the stock ships (the
  image is 360 × 144);
- in each of its 40 frames, at least **200** pixels are opaque (alpha 128 or
  more; every pixel of an image without alpha is opaque). The thinnest stock
  frame has about 420;
- in each frame, the centre of its opaque pixels is at most **5 pixels** from
  the frame's centre. The stock ships are within 4.

Pixel `(x, y)` of a frame counts at its centre, `(x + 0.5, y + 0.5)`, and the
frame's centre is `(18, 18)`. A skin sheet that breaks a rule is invalid, like
any other invalid sheet.

A skin sheet's roll image follows the [roll image](#roll-images) rules and,
block by block, the same two pixel rules for each of its 400 frames. A roll
image that breaks them is not used, and the skin is drawn level.

#### Drawing a skin

A client chooses what to draw for a player's sprite as follows (operation
`choose_sprite`):

1. With no usable sheet (the cases in [Client rules](#client-rules)), draw
   the stock sprite.
2. If the player's radius is not the stock radius for its ship, draw the
   sheet. This is a visual such as a larger hull, not a skin.
3. Otherwise the visual is a skin. Draw the sheet only if it is a valid skin
   sheet whose `skin_ships` lists the player's ship, and the viewer has not
   asked to see stock ships. Otherwise draw the stock sprite.

Where a [stock sheet](pack-format.md#stock-sheets) replaces the ship, the
client draws the ship's replacement instead of the stock sprite, and asking
to see stock ships shows the viewer's own replacement, not the original art.

A skin replaces the ship's frames and nothing else. The client MUST draw
everything else about a skinned ship as it would for the stock ship: its name
and the colour that tells a teammate from an enemy, its radar dot, its
exhaust, its explosion and the rest. A client SHOULD give the player an option
to draw every skin as the stock ship.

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
  for the PNG files the pack holds. For the pixel rules of
  [skins](#skins), an image may also give `min_opaque`, the fewest opaque
  pixels in any of its frames, and `max_offset`, the largest distance of any
  frame's opaque centre from that frame's centre; an implementation computes
  them from the image. A skin sheet or roll image whose image lacks them breaks
  the pixel rules. The result is
  `{ "valid", "invalid" }`: `valid` lists `{ "id", "frame_width",
  "frame_height", "roll", "skin" }` for the sheets that can be used, in input
  order, where `roll` is `true` when the sheet has a usable roll image and
  `skin` is the sheet's `skin_ships` (or `null` for a sheet that is not a
  skin), and `invalid` lists the indexes (from 0) of the others.
- **`choose_sprite`** — what a client draws for one player
  ([Drawing a skin](#drawing-a-skin)). Input `{ "ship", "radius",
  "stock_radius", "sheet", "show_stock" }`: the player's ship 0–7, its radius
  and the stock radius for that ship in pixels, the sheet its sprite names as
  a `load_sheets` `valid` entry (or `null` when there is no usable sheet), and
  whether the viewer asked to see stock ships (absent means `false`). The
  result is `{ "draw" }`: `"sheet"` or `"stock"`.

## Errors

- **`malformed`** — a `fanout` input with a field outside its range: a ship
  above 8, a radius above 1024, or a sprite id of 0.

## Security considerations

- `SHIP_VISUAL` is server-sent only. A client cannot change its own radius:
  there is no client-to-server form, and a pack script cannot send one.
- A large radius is a gameplay choice the server makes for everyone at once.
  Because the server's own hit tests use the same radius, a client that
  ignores `SHIP_VISUAL` gains nothing against the server.
- Ship sheet and roll images are untrusted pack content: a client checks their
  dimensions before allocating frames, and the size limits above bound the
  memory one sheet can take. The 64-pixel frame limit for roll images keeps a
  roll image to at most 640 × 2560 pixels.
- A skin is chosen by the zone, but its sheet is still checked by every
  client: with the stock radius, only a stock-sized sheet that is visibly
  there and centred, declared for that ship, is drawn. A zone cannot make a
  ship smaller, invisible or off-centre on screen with a skin, and a player
  can always turn skins off for themselves.

## Changes

- **0.4.2** — [Ship sheets](#ship-sheets) says a personal pack's ship sheets
  are not used, as pack-format 0.18.0 "Personal packs" requires. No change to
  a message or the vectors.
- **0.4.1** — Points at [stock sheets](pack-format.md#stock-sheets) where the
  page says to draw the stock sprite and the stock roll file: where a stock
  sheet replaces the ship, the client draws the ship's replacement, which has
  no roll image and is drawn level, and asking to see stock ships shows the
  viewer's own replacement, not the original art. No change to behaviour.

- **0.4.0** — Clients that capped sheets and roll images at 2048 pixels
  must use the frame rules here instead. Clients checking only frame sizes
  must also enforce the pack's shared 64 MiB budget before decoding.

- **0.3.1**: Points [skins](#skins) at [name effects](name-effects.md), which are
  assigned the same way. No change to behaviour.
- **0.3.0**: Adds [skins](#skins): the `[[ship_sheet]]` fields `skin_ships`
  and `name`, the rules for skin sheets, and how a client chooses between a
  sheet and the stock sprite (`choose_sprite`). A visual with the stock radius
  now draws only a valid skin for its ship; a 0.2.0 server that sent a sprite
  with the stock radius is drawn stock by 0.3.0 clients. `load_sheets` results
  gain `skin`. Messages are unchanged.
- **0.2.0**: Adds the optional [roll image](#roll-images) (`roll_asset`) of a
  ship sheet, and [how a client chooses the roll frame](#choosing-the-roll-frame).
  `load_sheets` results gain `roll`. Messages and server rules are unchanged.
- **0.1.0**: First version.
