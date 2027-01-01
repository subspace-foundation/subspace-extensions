---
id: lighting
title: Lighting packs
version: 0.2.0
status: draft
ops: [parse_look, load_lighting, choose_lighting, emissive_glow]
errors: []
---

# Lighting packs

A zone can give its arenas light: the walls and map objects round a bomb take
some of its colour, an explosion lights the asteroids beside it, and the lamps
on a station glow. The client does the work from what it already draws. A
pack only turns lighting on and sets its look. Without such a pack the client
draws the classic frame. This page says what a pack declares, what the client
lights, and what it never does. Only clients implement it.

## Compatibility

- Lighting is drawn only by clients. A client without lighting, Continuum
  among them, draws the classic frame. Nothing is sent over the network. The
  look comes in a pack, either one the zone declares, through the ordinary
  [pack download](pack-format.md#download-and-cache), or one of the player's
  own [personal packs](pack-format.md#personal-packs).
- Lighting changes how the frame looks, never what happens. It changes no
  position, collision, hit or setting, so players with and without it play
  the same game.

## The `[lighting]` table

A pack turns lighting on with a `[lighting]` table in its `manifest.toml` (the
[pack format](pack-format.md#manifest-fields) reserves it for this page):

```toml
[lighting]
look = "assets/lighting.txt"                 # optional
emissive = { tiles = "assets/tiles.glow.png", over4 = "assets/station.glow.png" }  # optional
```

| Field | Required | Meaning |
|---|---|---|
| `look` | no | A pack path under `assets/` ending `.txt`: the [look file](#the-look-file). Without it the client uses its own look. |
| `emissive` | no | A table from a [sheet name](#sheets) to a pack path under `assets/` ending `.png`: that sheet's [emissive mask](#emissive-masks). |

Both paths MUST be listed in the pack's `[files]`. A field this page does not
define is ignored. A `look` that breaks a rule is ignored, and the client uses
its own look. An `emissive` entry that breaks a rule is ignored on its own.
Neither makes the pack invalid, and an empty `[lighting]` table still turns
lighting on, in the client's own look.

### When lighting is on

A client draws lighting from the first of these packs with a `[lighting]`
table ([`choose_lighting`](#operations)):

1. a running [personal pack](pack-format.md#personal-packs), the first in the
   byte order of entry names, as pack-format's `personal_packs` orders them
   (since 0.2.0);
2. in a zone, one of the zone's
   [declared packs](pack-format.md#zone-declaration), loaded and enabled, the
   first in the zone's declaration.

The other packs' tables are ignored. A pack with `hud_style = true` is
skipped wherever it comes from: a [HUD style](pack-format.md#hud-styles)
reaches the player's HUD only, never the world. When none has a table, or the
pack used stops being loaded, enabled or running, the next pack in the order
is used. When there is none, lighting is off and the next frame is classic.

A personal pack runs offline, and in a zone only while that session's
`CAPS_ACK` grants `personal_packs`. A `hud_style` grant runs styles only, so no personal
pack lights the world under it. A zone that wants its own lighting kept
grants `hud_style` only, or nothing. A personal pack's lighting is drawn for
its player only, and nothing about it is sent.

The player decides last. A client MUST let the player turn lighting off, and
MAY offer [caps](#the-players-caps) that lower it. With lighting off, or a
level of 0, the client MUST draw the frame it would draw without lighting.

## What is lit

Lights are things the client is already drawing in the world. Each sprite
drawn from a sheet in the table below gives one light at its centre. A
client MUST NOT make a light for a sprite it doesn't draw, such as one just
beyond the screen's edge (since 0.2.0; see
[Security considerations](#security-considerations)). Here a sprite is
**drawn** when at least part of it is visible on the player's screen. One
that a renderer keeps in a margin round the screen, or handles in any other
way while it is wholly off the screen, is not drawn:

| Kind | Sheet | Radius | Strength |
|---|---|---|---|
| `bullets` | bullets | 26 | 45 |
| `shrapnel` | shrapnel | 16 | 30 |
| `bombs` | bombs | 68 | 85 |
| `mines` | mines | 50 | 55 |
| `explode0` | bullet hit | 40 | 70 |
| `explode1` | ship explosion | 112 | 100 |
| `explode2` | bomb explosion | 98 | 100 |
| `empburst` | EMP burst | 98 | 80 |
| `warp` | warp | 76 | 80 |
| `exhaust` | thrust | 20 | 22 |
| `rocket` | rocket | 30 | 40 |
| `ships` | ships | 30 | 12 |
| `warppnt` | portal | 20 | 35 |
| `repel` | repel | 62 | 60 |
| `powerb` | ball | 20 | 35 |

Radius is in game pixels and strength in percent: the client's own look,
which a [look file](#the-look-file) may change per kind. A light's colour is
its sprite's own (a red bomb lights red), unless the look gives the kind a
colour. Its strength follows the sprite's brightness, so an explosion's light
fades with its last frames. The client draws at most 256 lights in a frame,
and past that drops the weakest.

Lighting MUST keep to these rules:

- **Only surfaces are lit**: tiles, walls and map objects (asteroids,
  stations, doors, goals, flags, prizes). Empty space stays black.
- **The source never glows.** Shots, ships and explosions are drawn after the
  light, as in the classic frame, so a bomb looks like a bomb and a ship is
  never washed out.
- **Nothing is darkened** and nothing casts a shadow. The only exception is
  the starfield, which the look's `background` may dim.
- **The HUD is never lit.**

## The look file

The look file is UTF-8 text of at most 16 KiB. A longer file is ignored as a
whole. It is read line by line:

- `;` and `#` start a comment, to the end of the line.
- Blank lines, and lines starting with `[` (sections), are skipped.
- Every other line is `key = value`. Keys are not case-sensitive; spaces
  round the key and the value are trimmed.
- A line that is not `key = value`, has an unknown key or kind, or has a bad
  value is skipped. A skipped line is never fatal. A later line for the same
  key wins.

| Key | Value | Client's own |
|---|---|---|
| `intensity` | Percent, 0–100: the light on surfaces. | 60 |
| `bloom` | Percent, 0–100: the glow of emissive masks. | 40 |
| `background` | Percent, 0–100: the starfield's brightness. | 100 |
| `<kind>.radius` | Game pixels, a number from 0 to 256. | see [What is lit](#what-is-lit) |
| `<kind>.strength` | Percent, 0–100. | see [What is lit](#what-is-lit) |
| `<kind>.color` (or `.colour`) | `RRGGBB`, six hex digits (no `#`: it starts a comment), or `sprite` for the sprite's own colour. | `sprite` |

A percent is a whole number from 0 to 100, and a trailing `%` is allowed.
`<kind>` is a kind from [What is lit](#what-is-lit), in lower case.

```ini
; A darker, warmer zone.
intensity = 50
bloom = 30
background = 70

bombs.radius = 120
bombs.strength = 90
mines.color = 40c0ff
ships.strength = 0    ; ships give no light here
```

## Emissive masks

An emissive mask marks a sheet's glowing pixels. It is a PNG the size of the
sheet it belongs to, as the client draws that sheet. A mask of any other size
is ignored. Black or transparent pixels don't glow. Every other pixel is
added on top of the sheet at the same place, in its own colour, scaled by the
`bloom` level. That is how a zone makes the lamps in a tileset or the lights
on a station glow.

**A personal pack's mask** (since 0.2.0). A mask from a
[personal pack](pack-format.md#personal-packs) MUST NOT add glow at a pixel
where the sheet, as the client draws it, is exactly black or fully
transparent, whoever's art that is: the zone's tileset, a replacement or the
stock sheet. Otherwise a personal mask could light up a solid tile that the
zone drew to look empty. A pixel is exactly black when its red, green and
blue are all 0, and fully transparent when its alpha is 0
([`emissive_glow`](#operations)). Only those pixels are protected: a dark
pixel that is not exactly black may glow. So a zone that wants art hidden
from personal masks draws it exactly black or fully transparent. A zone
pack's mask has no such limit: the zone chose both the art and the mask.

"The sheet as the client draws it" means its pixels after colour keying (a
keyed pixel is fully transparent), and before ambient light, the light of
[What is lit](#what-is-lit) and any filtering or scaling.

### Sheets

A mask may belong to any sheet the client draws in the world: `tiles` (the
map's tileset), `wall`, `over1` to `over5`, `goal`, `flag`, `prizes`,
`ships`, and the sheets of [What is lit](#what-is-lit), named by their kind
(`bombs`, `explode1` and so on). No other sheet has a mask: a mask for a HUD
sheet, or for any name not on this list, is ignored. A client MAY place all of an arena's masks in one texture of at most
2048 × 2048 pixels, and leave out masks that don't fit.

## The player's caps

Caps are the player's own settings. Each is a share, from 0 to 1, of what the
look asks for, so a cap only ever lowers it:

| Cap | Scales |
|---|---|
| `light` | `intensity`, the light on surfaces. |
| `bloom` | `bloom`, the glow of masks. |
| `flash` | The light of explosions, warps and repels, on top of `light`. |

The level a frame is drawn with is the look's level times the player's cap.
Turning lighting off is the same as every cap at 0.

## Cost

A client SHOULD draw a frame's lights in one instanced pass, and the masks in
one more. Each pass is skipped outright when its level is 0. A client that
reports frame statistics SHOULD report the lights drawn in a frame.

## Operations

- **`parse_look`**: input `{ "text" }`, the look file as a string. The result
  is `{ "intensity", "bloom", "background", "kinds", "skipped" }`.
  `intensity`, `bloom` and `background` are the percent the file sets, or
  `null`. `kinds` maps each kind the file names in a line that was kept to
  `{ "radius", "strength", "color" }`. `radius` and `strength` are numbers or
  `null`. `color` is six lower-case hex digits, or `null` for the sprite's own.
  `skipped` lists the numbers (from 1) of the lines skipped for a missing
  `=`, an unknown key or kind, or a bad value. A file over 16 KiB gives every
  level `null`, `kinds` `{}` and `skipped` `[]`.
- **`load_lighting`**: input `{ "lighting", "files", "sheets" }`. `lighting`
  is the `[lighting]` table as a JSON object, or `null` for a pack without
  one. `files` maps each path in the pack's `[files]` to
  `{ "width", "height" }` for a PNG or `{}` for another file. `sheets` maps
  each sheet name the client draws to `{ "width", "height" }`. The result is
  `{ "on", "look", "emissive" }`: whether the pack turns lighting on, the look
  path used or `null`, and a map from sheet name to the mask path used. A
  mask is used only for a sheet named in [Sheets](#sheets) that is also in
  `sheets`, at that sheet's size.
- **`choose_lighting`** (since 0.2.0): input `{ "zone_packs", "personal" }`.
  `zone_packs` lists the zone's declared packs that are loaded and enabled, in
  the zone's declaration order, and is empty offline. `personal` lists the
  personal packs that run, as pack-format's `personal_packs` decides, in any
  order. Each pack is `{ "source", "lighting", "hud_style"? }`: `source` is its
  `pack_id` for a zone pack and its entry name for a personal pack,
  `lighting` is whether its manifest has a `[lighting]` table, and
  `hud_style` is the manifest's, default `false`. The result is
  `{ "from", "source" }`: `from` is `personal`, `zone_pack` or `null`, and
  `source` is the chosen pack's `source`, or `null` when no pack lights the
  world.
- **`emissive_glow`** (since 0.2.0): input `{ "from", "mask", "sheet" }`.
  `from` is `zone_pack` or `personal`: the kind of pack the mask comes from.
  `mask` and `sheet` are the same size, as lists of rows. Each pixel is eight
  lower-case hex digits, `rrggbbaa`: `mask` holds the mask's pixels, and
  `sheet` the pixels of the sheet as the client draws it (after colour
  keying, before light and filtering), at the same places.
  The result is `{ "glow" }`, rows of booleans the same size. A pixel glows
  when its mask pixel is neither black nor transparent, and, for a
  `personal` mask, its sheet pixel is neither black nor transparent too.

## Security considerations

- The look file and masks are untrusted pack content. The look file is
  bounded at 16 KiB and never fatal. A mask's size is checked against its
  sheet before it is decoded into a texture, and the shared mask texture is
  bounded.
- Lighting never darkens or hides the gameplay layer: shots, ships and the
  HUD are drawn as in the classic frame, after the light. A pack cannot use
  lighting to hide a shot or a player.
- The player can always turn lighting off, and the caps only lower it. Some
  players are sensitive to flashes, so the `flash` cap is worth offering.
- The light budget (256 a frame) bounds the work a busy arena can cause.
- A personal pack's lighting is drawn on its player's screen only and sends
  nothing. Its look may set any kind's radius and strength, as a zone's may,
  but a light only ever comes from a sprite the client is drawing on that
  player's screen ([What is lit](#what-is-lit)), so it shows nothing the
  game doesn't already show them. A client MUST NOT make a light for a sprite
  it doesn't draw, such as one just beyond the screen's edge: with a large
  radius, that light would give away a ship the player can't see.
- A personal pack's emissive mask adds no glow where the art beneath it is
  exactly black or fully transparent, so it can't light up a solid tile the
  zone drew that way to look empty. Other dark pixels aren't protected: a
  zone that wants art hidden from personal masks draws it exactly black or
  fully transparent. A zone pack's mask can glow anywhere, because the zone
  chose both.

## Changes

- **0.2.0**: [When lighting is on](#when-lighting-is-on) puts a running
  personal pack's `[lighting]` table ahead of the zone's declared packs, for
  its player only (pack-format 0.18.0). It also says a HUD style never
  lights the world, and that a zone keeps its own lighting by granting
  `hud_style` only, or nothing. A light comes only from a sprite the client
  draws, meaning at least partly visible on the screen, never one beyond the
  screen's edge. A personal pack's emissive mask adds no glow where the
  sheet beneath it is exactly black or fully transparent (after colour
  keying, before light and filtering). Adds the `choose_lighting`
  operation, with vectors in `choose.json`, and the `emissive_glow`
  operation, with vectors in `emissive.json`.
- **0.1.0**: first draft, from an existing client's lighting.
