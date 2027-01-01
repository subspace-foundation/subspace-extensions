---
id: banners
title: Animated banners
version: 0.2.0
status: draft
ops: [decode, encode, assemble, frame_at, check_banner_pack]
errors: [truncated, unknown_form, malformed]
---

# Animated banners

A player's banner is the 12×8 picture the player list draws after their name. An **animated
banner** is a short sequence of such pictures, which clients show one after another. A player
can draw their own sequence, or wear a ready-made one that a zone gives as a reward: from a
quest, a shop, staff or an event. Ready-made sequences come in **banner packs**.

This page defines:
- the sequence;
- the `BANNER_SEQ` and `BANNER_SEQ_SET` messages that carry it, and the `animated_banners`
  capability;
- the `[[banner]]` table of a banner pack;
- where clients draw banners, and the options;
- the grant kind that rewards use.

Servers and clients both implement it.

## Compatibility

- **Classic clients.** The first frame of every sequence is the player's banner, sent as the
  core banner packet (S2C `0x1F`) exactly as today. Classic clients, Continuum included, see a
  still banner and nothing else.
- **Extension clients.** The messages travel only after
  [`animated_banners`](extension-packet.md#capabilities) (`0x0E`) was granted. A client
  without the grant gets frame 0 only, as a classic client does.
- **No per-frame traffic.** A sequence is sent once: when a player enters an arena, and when
  it changes. Every client animates it on its own clock.

## The sequence

A **sequence** is:

- 1–16 **frames**. Each frame is a classic banner: 96 bytes, one palette index a pixel, row by
  row from the top left, 12 pixels a row. Index 0 is see-through.
- A **hold**: how long each frame shows, in 10 ms units, 10–255 (0.1 s to 2.55 s). So a
  banner changes at most ten times a second.

A one-frame sequence is an ordinary still banner. Frame 0 is the classic banner.

**The palette** is the game's 256-colour palette, the one the classic banner already uses.
Implementations read it at run time from the game's graphics (`tiles.bm2`). This page, its
vectors and packs carry indices only, never the colours.

### Showing a sequence

A client shows frame `floor(t / (hold × 10 ms)) mod count`, where `t` is the client's own
clock in milliseconds: any clock that runs at the true rate, for example the time since the
client started. Players wearing the same sequence then move together on one screen. Different
screens need not agree.

When animation is off (see [Options](#options)), the client shows frame 0.

## Messages

Both bodies follow the [extension header](extension-packet.md#frame-header) on `pack_idx`
`0xFFFF`. They are sent as reliable datagrams within the frame limit. Values are
little-endian. A receiver ignores bytes after the last field a body defines, as in
[extension message bodies](extension-packet.md#message-bodies).

### `BANNER_SEQ` (S2C, 0x1C)

| Offset | Size | Type | Field | Meaning |
|---|---|---|---|---|
| 0 | 2 | u16 | `pid` | The player, or `0xFFFF` for form 3 |
| 2 | 1 | u8 | `version` | Changes with every change of this player's sequence (it wraps at 255). Form 3 carries 0 |
| 3 | 1 | u8 | `form` | What follows |

| `form` | Name | Fields after `form` | Meaning |
|---|---|---|---|
| 0 | none | none | The player shows their still banner (the `0x1F` one). |
| 1 | frames | `hold` u8, `count` u8, `first` u8, `n` u8, then `n` × 96 bytes | Part of a sequence: frames `first` to `first + n − 1` of `count`. `n` is 1–4, so a message is at most 392 bytes. |
| 2 | pack | `pack_idx` u8, `banner_id` u16 | The banner `banner_id` (1–65535) of the pack the recipient holds at `pack_idx`. |
| 3 | options | `max_frames` u8, `flags` u8 | The arena's [options](#options). `max_frames` is 1–16. `flags` bit 0 is animated, bit 1 chat, bit 2 over the ship; bits 3–7 are reserved and ignored. |

A form-1 sequence longer than 4 frames takes several messages, all with the same `version`,
`hold` and `count`. Form 2 lets a client that holds the pack take the frames from it, so a
granted banner costs 7 bytes. A server sends form 2 only to a client that holds that pack, and
form 1 to the rest.

Worked example: pid 5's 2-frame sequence, version 3, 120 ms a frame, in one message.

```
05 00        pid 5
03           version 3
01           form 1: frames
0c           hold 12 (120 ms)
02           count 2
00           first 0
02           n 2
<96 bytes>   frame 0
<96 bytes>   frame 1
```

The same player then wears the pack banner 1 of the pack at `pack_idx` 2:

```
05 00 04 02 02 01 00     pid 5, version 4, form 2, pack_idx 2, banner_id 1
```

### `BANNER_SEQ_SET` (C2S, 0x1D)

A player sets their own sequence.

| Offset | Size | Type | Field | Meaning |
|---|---|---|---|---|
| 0 | 1 | u8 | `version` | Chosen by the client, changed with every new sequence |
| 1 | 1 | u8 | `form` | 0 (none: the player's own sequence is cleared) or 1 (frames, laid out as in `BANNER_SEQ`) |

Forms 2 and 3 are `malformed` here: a player wears a granted banner with `?banner`, not with
this message.

### Assembling a sequence

A receiver keeps, for each player, the sequence it **shows** and at most one it is
**assembling**:

- A form-1 part whose `version` differs from the one being assembled, or that arrives when
  nothing is being assembled, starts a new assembly with its `version`, `hold` and `count`.
  Any earlier unfinished assembly is dropped.
- A form-1 part with the same `version` but another `hold` or `count` is `malformed`.
- When every frame from 0 to `count − 1` has arrived, the assembled sequence becomes the one
  shown. A frame sent twice keeps the later bytes.
- Until then the previous sequence stays shown.
- Forms 0 and 2 replace what is shown at once and drop any assembly.

A server assembles `BANNER_SEQ_SET` the same way, for the sender only.

## How a server sends banners

- When a client granted `animated_banners` enters an arena, the server sends it:
  - first, a form-3 message with the arena's options;
  - then the sequence of every player in the arena who wears more than a still banner.

  These go behind game traffic, at most 8 KiB a second to that client, nearest players first.
  A server MAY use the [`compress`](compression.md) capability for them.
- When a player's sequence changes, the server sends the new one to every granted client in
  the arena. A change is a new own sequence, a granted banner worn or taken off, or a grant
  revoked.
- When a player wearing a sequence enters the arena, the server sends it to every granted
  client already there.
- When a player wearing a sequence leaves, the server sends form 0 for them, so a later player
  with the same pid does not inherit it.
- When the arena's options change, the server sends a new form 3.
- The server always sends frame 0 as the core banner packet, to every client, as it sends
  banners today.

**Limits.**
- **Frames.** A zone allows at most `MaxFrames` frames, 1–16 and 8 by default. A longer
  sequence from a player is cut to that many frames, and the player is told.
- **Changes.** A player may change their banner at most once every `MinChangeSeconds`,
  30 by default. A change is a `BANNER_SEQ_SET` or a `?banner` choice. A change sooner than
  that is refused, and the player is told when they may change it again.
- **Classic banners.** A classic banner set with C2S `0x19` replaces the player's own sequence
  with that one still frame, and takes off any granted banner they wear: they wear their own,
  now still, banner. The grant itself is kept, so `?banner <key>` can wear it again. The core
  packet's own rules apply to `0x19`, not the change limit: it is never refused for the limit,
  and it does not start or reset the player's change clock. So the classic way of setting a
  banner keeps working.

**Storage.** A server keeps each player's own sequence and their choice per player name, so
they survive reconnects.

## Banner packs

A **banner pack** is a [cosmetic pack](pack-format.md#cosmetic-packs) (`cosmetic = true`)
that declares banners in `[[banner]]` tables. It needs no script. `[[banner]]` tables in a pack
that is not cosmetic are not used. A [personal pack](pack-format.md#personal-packs)'s banners
are never ready-made banners, but the player may take one as their own sequence
([below](#a-players-own-sequence-from-a-personal-pack)). An invalid banner does not make the
pack invalid.

```toml
cosmetic = true

[[banner]]
id = 1
key = "lanternkeeper"
name = "Lanternkeeper"
frames = "assets/banners/lanternkeeper.png"
hold = 12
```

| Field | Rule |
|---|---|
| `id` | An integer, 1–65535, unique among the pack's banners. Form 2 carries it. |
| `key` | 1–32 of `a`–`z`, `0`–`9`, `-` and `_`, unique among the pack's banners. Zones, quests and shops name a banner by it. |
| `name` | 1–32 characters, shown to players. |
| `frames` | A [pack path](pack-format.md#paths) under `assets/` ending `.png`: an **indexed** PNG, 8 pixels tall and 12 × the frame count wide, frames left to right. |
| `hold` | An integer, 10–255. |

**Reading `frames`.** Readers use only the PNG's pixel indices. The colour table a PNG must
carry is ignored; a pack SHOULD give it a grey ramp (index `i` is grey `i`), so the game's
palette is never copied into a pack.

**The art rules** (`check_banner_pack` applies them):
- 1–16 frames;
- **no flashing**. A frame's **brightness** is the mean, over its pixels other than index 0,
  of (0.2126 R + 0.7152 G + 0.0722 B) / 255 in the palette's colours, and 0 if it has none. A
  **swing** is a step between consecutive frames, the last to the first included, whose
  brightness changes by more than 0.20. A banner flashes when, played on a loop, more than 3
  swings fall in any one second;
- a pack holds at most 256 banners. Any after the 256th are not used.

A banner whose pixels are mostly close to the team name colours, the bright yellow and blue
that tell friend from foe, gets a **warning**, not an error. Mostly means more than a third of
its pixels other than index 0; close means a hue within 20° of 60° or 240°, saturation at least
0.6 and value at least 0.7.

**Where the pack is used.** The zone serves the pack, reads frame 0 and the frames for form 1
from it, and sends form 2 to clients that hold it.

## Grants and choosing

Ready-made banners are grants of kind **`banner`** in the zone's grant store, the store that
also keeps skins and name effects.
- The item is the banner's **ref**, `<pack_id>/<key>`, for example
  `example.banners/lanternkeeper`.
- A bare key may stand for a ref where only one of the zone's banner packs has that key.
  An NPC pack narrows this to the banner packs it lists in `uses_banners`
  ([npc](npc.md#banner-references)).
- A server maps refs to whatever ids its store uses, and SHOULD keep a grant when the pack's
  `id` numbers change.

**Granting.** Staff, scripts, quests and shops grant banners the way they grant every kind:
- staff: `?grant banner <name>:<ref or key>`;
- quests: the `grant_banner` action of the NPC page;
- server scripts: the grant calls of the server API.

A zone SHOULD also let banners be free to all, to staff or to a squad, as it does for skins.
When a player is granted a banner and wears nothing but a still banner, they wear it at once.

**Choosing.**
- `?banner` lists the banners the player may wear, their own sequence if they have one, and
  which they wear.
- `?banner <key or name>` wears a granted banner.
- `?banner own` wears their own sequence.
- `?banner off` goes back to the still banner.

The choice is kept per player name. Revoking the banner a player wears puts them back on their
own sequence if they have one, otherwise on the still banner.

## Where banners are drawn

| Place | Rule |
|---|---|
| Player list (the Points, Point Sort, Team Sort and Full views) | The classic banner place, after the name column, 12×8. Nothing else moves. |
| Chat | Before the name on a player's own chat lines, 2 pixels before it, in the line's height. While chat banners are on, every player line gets the slot, so names line up. |
| Over the ship | After the `name(bounty)` tag, 2 pixels past its end, level with its top. Hidden whenever name tags are. |
| Player card | Beside the name, at 2×. |

Every place shows the same frame for a player at a given moment, and a player's own banner is
drawn too. A client SHOULD animate at most 64 banners on screen at once: the nearest name
tags first, then the player list, then chat. The rest show frame 0. A banner off screen costs
nothing.

### Options

| Option | Who | Default | Effect |
|---|---|---|---|
| `Animated` | Zone | on | Off: the server sends no sequences, only frame 0 |
| `Chat` | Zone, with an arena override | on | Banners in chat |
| `OverShip` | Zone, with an arena override | on | Banners after name tags |
| **Animate banners** | Player | on, or off when the system asks for reduced motion | Off: every banner shows frame 0 |
| **Banners in chat** | Player | on | Within what the arena allows |
| **Banners over ships** | Player | on | Within what the arena allows |

The zone's options reach the client in form 3. Until a client has received form 3 in an
arena, it draws banners only in the player list.

**"Show cosmetics" off.** Banner packs do not run, and a form-2 banner shows its frame 0 from
the core banner packet. Players' own sequences are not pack art, and "Animate banners" governs
them.

### A player's own sequence in other zones

A client keeps the player's own sequence. After entering a zone that grants `animated_banners`,
it sends it with `BANNER_SEQ_SET` unless the zone already holds the same one (the zone's own
copy arrives as the player's `BANNER_SEQ`). The zone's limits apply as to any change.

When the copy the zone sends back has fewer frames than the client sent, the zone cut it to its
`MaxFrames`. The client tells the player once in that zone, for example "This zone shows the
first 8 frames of your banner." It keeps the full sequence, so a zone that allows more shows
all of it.

### A player's own sequence from a personal pack

Since 0.2.0. A client MAY let the player take a banner from a cosmetic
[personal pack](pack-format.md#personal-packs) of their own as their own sequence. The client
reads the banner's frames from the pack, and uses its `hold` and the frame count. The banner
MUST pass the [art rules](#banner-packs) (`check_banner_pack`) first. The frames then become
the player's own sequence: the client keeps it and sends it with `BANNER_SEQ_SET` form 1, exactly
as a sequence drawn in its editor.

From then on it is an own sequence in every way:
- every player in the arena sees it;
- frame 0 is their classic banner;
- the zone's `MaxFrames` and `MinChangeSeconds`, and the size, count and hold checks of any
  sequence, apply to it;
- nothing about the pack is sent, only the frames. A zone can't tell it came from a pack.

The pack need not be running, but it MUST pass the same checks as any personal pack before it
is used: the [archive checks](pack-format.md#archive-checks), with the
[image limits](pack-format.md#image-limits) that bound what the client decodes, and the
[compatibility gates](pack-format.md#compatibility-gates). Taking its
banner is the player's choice of their own art, so it doesn't depend on a zone's
`personal_packs` grant: once taken, it is kept and sent like any own sequence.

## Operations

- **`decode`** — input `{ "msg", "body_hex" }`, where `msg` is `"seq"` (`BANNER_SEQ`) or
  `"set"` (`BANNER_SEQ_SET`) and `body_hex` is the body after the extension header.
  - The result is `{ "msg", "form", … }`, with `form` as `"none"`, `"frames"`, `"pack"` or
    `"options"`.
  - `seq` adds `"pid"` and `"version"`, and `set` adds `"version"`.
  - Form 1 adds `"hold"`, `"count"`, `"first"` and `"frames"`, a list of 96-byte frames in
    hex.
  - Form 2 adds `"pack_idx"` and `"banner_id"`.
  - Form 3 adds `"max_frames"`, `"animated"`, `"chat"` and `"over_ship"`.
- **`encode`** — input `{ "message" }` in the shape `decode` returns. The result is
  `{ "body_hex" }`. Encoding refuses what decoding would refuse.
- **`assemble`** — input `{ "bodies" }`: the `BANNER_SEQ` bodies one client received, in
  order, each in hex. It applies [Assembling a sequence](#assembling-a-sequence), and the first error is the
  result. Otherwise the result is `{ "options", "players" }`:
  - `options` is the last form 3's options, or `null`;
  - `players` lists every pid the bodies named, in pid order, as `{ "pid", "form", "pending" }`;
  - `form` is what is shown: `"none"`, `"frames"` (with `"hold"`, and `"frames"`: the frames in hex) or
    `"pack"` (with `"pack_idx"` and `"banner_id"`);
  - `pending` says whether an assembly is unfinished.
- **`frame_at`** — input `{ "hold", "count", "t_ms" }`. The result is `{ "frame" }`, as in
  [Showing a sequence](#showing-a-sequence). A `hold` or `count` out of range, or a negative
  `t_ms`, is `malformed`.
- **`check_banner_pack`** — input `{ "cosmetic", "banners", "images", "palette" }`:
  - `banners`: the `[[banner]]` tables in order;
  - `images`: each pack path to `{ "width", "height", "indexed", "pixels_hex" }`, the indices
    row by row;
  - `palette`: a list of `[r, g, b]`. An index past its end counts as black. The vectors use an
    invented palette.

  The result is `{ "valid", "invalid", "warnings" }`:
  - `valid` lists `{ "id", "key", "frames", "hold" }`;
  - `invalid` lists `{ "index", "id"?, "reason" }`, where `index` is the table's position from
    0 and `id` is given when the table has an integer `id`;
  - `warnings` lists `{ "id", "warning": "team_colour" }`.

  A banner's reason is the first that applies, in this order:
  1. `not_cosmetic`: the pack is not cosmetic.
  2. `too_many`: past the 256th table.
  3. `bad_field`: a field is missing, of the wrong type or out of range.
  4. `duplicate_id`, then `duplicate_key`: another banner that got this far shares it. Every
     banner sharing it is invalid.
  5. `missing_file`: `frames` names no image.
  6. `not_indexed`: the image is not indexed.
  7. `frame_size`: not 8 tall or not a multiple of 12 wide.
  8. `frame_count`: over 16 frames.
  9. `flashing`.

## Errors

A decoder checks in this order and reports the first that fails:
1. The body is shorter than its fixed fields (`pid`, `version` and `form`, or `version` and
   `form`): `truncated`.
2. `form` is not 0–3: `unknown_form`. The receiver ignores the message.
3. `BANNER_SEQ`: form 3 without `pid` `0xFFFF` and `version` 0, or another form with `pid`
   `0xFFFF`. `BANNER_SEQ_SET`: form 2 or 3. Either is `malformed`.
4. The form's fields are cut short: `truncated`.
5. A value out of range is `malformed`:
   - `hold` not 10–255;
   - `count` not 1–16;
   - `n` not 1–4, or `first + n` over `count`;
   - `banner_id` 0;
   - `max_frames` not 1–16.
6. Fewer than `n` frames follow: `truncated`.

- **`truncated`** — the body ended before a field or frame it promises.
- **`unknown_form`** — a form this page does not define.
- **`malformed`** — a value out of range, a pid that doesn't fit the form, a form not allowed
  in the message, or an assembly part that disagrees with its sequence.

## Security considerations

- **The server decides who wears what.** A client can set only its own sequence, within the
  zone's frame and change limits. It can choose only among the banners granted to it.
- **Bounded memory.** A sequence is at most 16 × 96 bytes, and a receiver keeps at most one
  shown and one assembling per pid. So hostile input costs a bounded table. A server drops an
  assembly that is still unfinished 10 seconds after its first part.
- **Bounded traffic.** Sequences are sent on change and on entry only, never per frame. The
  change limit stops a player flooding an arena, and the entry pacing keeps a crowded arena
  from crowding out game traffic.
- **Flashing.** Players' own sequences are checked by their client's editor, and one taken
  from a personal pack by the art rules. A server cannot check them without the palette, so it
  checks only size, count and hold. Every player can turn
  animation off, and it is off by default for players whose system asks for reduced motion.
- **Friend or foe.** A banner never changes a name's colour or hides a name. Banners sit
  beside names. The team-colour warning keeps pack art from mimicking the name colours.
- **Pack art.** It is checked like any pack image, and the client bounds what it decodes
  ([image limits](pack-format.md#image-limits)).

## Changes

- **0.2.0** — A player may take a banner from a personal pack of their own as their own
  sequence ([A player's own sequence from a personal
  pack](#a-players-own-sequence-from-a-personal-pack)), after the art rules, with the limits
  of any own sequence. A personal pack's banners are never ready-made banners to wear
  (pack-format 0.18.0). No change to a message or the vectors.
- **0.1.0** — First version: banner sequences of classic 12×8 frames, `BANNER_SEQ` and
  `BANNER_SEQ_SET`, the `animated_banners` capability, banner packs, the `banner` grant kind,
  where banners are drawn and the options.
