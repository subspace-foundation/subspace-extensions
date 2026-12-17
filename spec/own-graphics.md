---
id: own-graphics
title: A pilot's own graphics
version: 0.1.0
status: draft
ops: [allowed, parse_wearing, check_image, resolve, icon_cells, device_token]
errors: [malformed, unknown_slot, not_image, wrong_size, too_large, digest_mismatch, authorization_pending, slow_down, expired_token, access_denied]
---

# A pilot's own graphics

A pilot keeps graphics in their account's Armory on a hub (a website with
accounts, such as a zone's or the Foundation's) and wears some of them: a bomb
sheet, an explosion, a set of item icons, a ship. With this feature the
pilot's client draws what they wear **for that pilot only**, in place of the
graphics the zone uses. Nobody else sees it, the zone is not told, and the
zone's own graphics are untouched for every other player.

This page is for clients. A server's only part is one capability, which lets
a zone forbid the feature ([Where they show](#where-they-show)). The hub's
part is the read-only interface under [The hub](#the-hub).

## Compatibility

- **No zone message.** The client fetches what the pilot wears from its hub,
  over HTTPS, and draws it itself. Nothing about it goes to the zone: no
  extension frame, no `DATA`, no change to any original packet. A Continuum
  client, a classic server and every other player see exactly what they saw
  before.
- **The zone can forbid it.** A zone that speaks the
  [extension handshake](extension-packet.md) allows own graphics by granting
  the `own_graphics` capability, and forbids them by not granting it.
- **A zone without the handshake** has no way to say. There the pilot's own
  switch decides, as it always could: a player has always been able to replace
  the graphics files in their own client.
- **A client without a hub, or not signed in to one,** draws what it drew
  before.

## Where they show

The client keeps one switch for the pilot, **Use my own**, on until the pilot
turns it off. Turning it off shows the zone's graphics again without
forgetting the pilot's, so turning it back on is instant.

Own graphics are drawn when all of these hold:

1. the pilot has turned Use my own on;
2. the client is signed in to a hub and has fetched what the pilot wears;
3. the session allows them:

| The session | Own graphics |
|---|---|
| Offline: a practice or sandbox game with no zone | shown |
| A zone whose `CAPS_ACK` grants `own_graphics` | shown |
| A zone whose `CAPS_ACK` does not grant it | **not shown** |
| A zone that never answers `CAPS` (the client went classic, as [Compatibility](extension-packet.md#compatibility) says) | shown |
| A zone whose `CAPS_ACK` has not arrived yet | not shown, until the answer comes or the client goes classic |
| A `CAPS_ACK` the client ignored as [`not_offered`](extension-packet.md#granting-capabilities) | shown: the client is classic for the session |

A client that does not offer `own_graphics` in `CAPS` cannot be granted it,
so in a zone that answers `CAPS` it MUST NOT show own graphics.
A grant never carries over: each session starts with them off until its own
answer. A client SHOULD tell the pilot when the current zone has them off.

**For the zone.** `own_graphics` (`0x0D`) takes no value. A client offers it
when it implements this page. A server SHOULD grant it unless its operator
turns it off: own graphics change nothing a zone or other players can see.
An operator might turn it off in an arena where a stock look matters, such
as a tournament.

Worked example:

```
0d 00    CAPS:     own_graphics, value_len 0
0d 00    CAPS_ACK: own_graphics granted
```

## The hub

The client is set up with one hub, by its base URL (`https://` only), for
example `https://hub.example.org`. Every request below goes to that origin,
with the token as `Authorization: Bearer <token>`, and every answer is JSON
unless it says otherwise. Errors have the hub's usual shape:
`{"error": {"code": "...", "message": "..."}}`.

### Signing in

A client signs in with a device sign-in, in the manner of OAuth device
authorization (RFC 8628), so the pilot's password is typed only into the hub's
own page, never into the client.

1. The client sends `POST /api/device/start` with `{"client": "<name>"}`, a
   short name for the client that the hub shows the pilot. The answer is
   `{"device_code", "user_code", "verify_url", "interval", "expires_in"}`.
   `interval` and `expires_in` are seconds.
2. The client shows `user_code` and `verify_url`, or opens `verify_url` in the
   browser. On the hub's page the pilot signs in as usual, checks that the
   code shown matches, and approves.
3. Meanwhile the client polls `POST /api/device/token` with
   `{"device_code"}`, no more often than every `interval` seconds. Until the
   pilot approves, the answer is the error `authorization_pending`. When they
   approve, it is `{"token", "scope": "armory:read", "expires_at"}`, with
   `expires_at` in Unix seconds.

| Error code | Meaning | The client |
|---|---|---|
| `authorization_pending` | The pilot has not approved yet. | polls again after `interval` |
| `slow_down` | It polled too soon. | adds 5 seconds to `interval` for the rest of this sign-in, then polls again |
| `expired_token` | `expires_in` passed, or the code was already used. | stops, and starts again only if the pilot asks |
| `access_denied` | The pilot refused. | stops |

The token is scoped `armory:read`: it reads what [What the pilot wears](#what-the-pilot-wears)
needs and nothing else. It cannot change the Armory or the account, and the
hub refuses it for anything else with `401 not_signed_in`. The client stores
it in its own data folder, readable only by the user. Signing out is
`DELETE /api/device/token` with the token; the client then forgets it. A
`401` on any request means the token has ended: the client forgets it, shows
the zone's graphics, and tells the pilot to sign in again.

### What the pilot wears

`GET /api/me/armory/slots` answers, for example:

```json
{
  "slots": [
    {"slot": "bombs", "ship": 0, "item": "Ab3dEfGh1jKlMn0p"},
    {"slot": "bombs", "ship": 2, "item": "Zz9yXw8vUt7sRq6p"},
    {"slot": "ship", "ship": 5, "item": "Qw3rTy-u1oPa_sDf"},
    {"slot": "icons", "ship": 0, "item": "Ic0nSheetItem001"}
  ],
  "patches": [{"item": "OneIconItem00001", "cells": [12, 13]}],
  "cells": {"OneIconItem00001": [12, 13]},
  "rules": {"per_ship": ["bullets", "bombs", "mines", "shrapnel"], "ships": 8}
}
```

- **`slots`** is what is worn on each slot. `slot` is `ship` or the name of a
  sheet in [Sheets](#sheets). For `ship`, `ship` is the ship it goes on, 1 to
  8. For the kinds in `per_ship`, `ship` is 0 for every ship or 1 to 8 for one
  ship, over the one for every ship. For every other sheet, `ship` is 0.
- **`patches`** are single item icons worn over the item icons sheet, each
  with the cells it changes. They are in order, later ones on top.
- **`cells`** and **`rules`** are for the hub's own pages. A client reads
  `slots` and `patches` only.

The client checks the answer with [`parse_wearing`](#operations). A slot it
does not know (a sheet from a later version, or `banner`, which a client
sends to zones rather than keeping to itself) is dropped, not refused, so a
hub can add slots. Anything else wrong refuses the whole answer as
`malformed`, and the client shows the zone's graphics.

For each item it needs, the client then reads `GET /api/me/armory/{item}`:
the item's `sheet`, `size` in bytes and `sha256` (hex). If it holds no file
with that SHA-256 already, it fetches the bytes from
`GET /api/me/armory/{item}/file` and [checks them](#checking-a-file).

**When to read.** When the client signs in, when a session starts, and when
the pilot asks. Not more than once a minute otherwise. A failure leaves what
was fetched before in use.

**Cache.** Files are kept by SHA-256 in the client's data folder, like
[pack archives](pack-format.md#download-and-cache), and checked again when
read. A file no longer worn MAY be dropped.

## Sheets

The sheets a pilot can wear, with their size in pixels:

| Sheet | Size | Sheet | Size | Sheet | Size |
|---|---|---|---|---|---|
| `ship1`–`ship8` (slot `ship`) | 360×144 | `bullets` | 20×50 | `bombs` | 160×208 |
| `mines` | 160×128 | `shrapnel` | 80×48 | `prizes` | 160×16 |
| `explode0` | 112×16 | `explode1` | 288×288 | `explode2` | 320×880 |
| `empburst` | 400×160 | `warp` | 288×144 | `exhaust` | 304×32 |
| `trail` | 160×80 | `rocket` | 312×48 | `repel` | 480×192 |
| `shield` | 160×16 | `super` | 160×16 | `powerb` | 160×48 |
| `goal` | 144×32 | `flag` | 160×32 | `warppnt` | 160×16 |
| `wall` | 160×32 | `over1` | 240×32 | `over2` | 320×96 |
| `over3` | 240×32 | `over4` | 480×192 | `over5` | 320×480 |
| `gradient` | 14×8 | `engyfont` | 160×24 | `hlthbar` | 232×28 |
| `icons` | 234×144 | `icondoor` | 132×26 | `tallfont` | 384×192 |
| `colors` | 128×40 | | | | |

A worn sheet has the same frames, in the same places, as the sheet it stands
in for, so the client draws it the same way. The item icons sheet (`icons`)
is 9 cells across and 6 down, each 26×24, numbered 0 to 53 from the top left.

## Checking a file

Before it uses a file, the client checks it ([`check_image`](#operations)):

- **Size in bytes.** At most 2 MiB (2,097,152), both the item's `size` and
  the bytes received; otherwise `too_large`. A client does not fetch a file
  whose `size` is too large.
- **Digest.** The SHA-256 of the bytes equals the item's `sha256`; otherwise
  `digest_mismatch`.
- **Kind.** The bytes are a PNG (they start `89 50 4e 47 0d 0a 1a 0a` and the
  first chunk is `IHDR`) or a BMP (`42 4d`, with a header of at least 40
  bytes); otherwise `not_image`.
- **Size in pixels.** The width and height in the header are the slot's sheet
  size from [Sheets](#sheets) (for a BMP, the height's absolute value);
  otherwise `wrong_size`. An unknown slot is `unknown_slot`.

A file that fails is not used and not cached; the zone's graphic is drawn in
its place. Pure black (`0,0,0`) is see-through, as in the game's own sheets.

Worked example: the first 24 bytes of a PNG worn as `bombs`, 160×208:

```
89 50 4e 47 0d 0a 1a 0a   PNG signature
00 00 00 0d 49 48 44 52   IHDR, 13 bytes
00 00 00 a0 00 00 00 d0   width 160, height 208 (big-endian)
```

## Choosing what draws

For each sheet, when [own graphics show](#where-they-show), the client draws
the pilot's own in place of the zone's ([`resolve`](#operations)):

- **Ships.** A ship worn on ship *n* is drawn for every player flying ship
  *n*, the pilot included, wherever the client would draw `ship`*n* (the
  stock sheet or a zone pack's replacement for it). A per-player look the zone
  sends ([`SHIP_VISUAL`](ship-visual.md)) is not replaced: the zone chose it
  for that player.
- **Shots** (`bullets`, `bombs`, `mines`, `shrapnel`). A shot fired from ship
  *n* uses the item worn for ship *n*, else the one for every ship (ship 0),
  else the zone's.
- **Every other sheet** uses its one worn item, else the zone's.
- **Item icons.** The base sheet is the worn `icons` item, else the zone's.
  Each patch then replaces its cells, in order, later ones on top
  ([`icon_cells`](#operations)). A patch's file is a whole `icons` sheet, and
  only the patch's cells are taken from it.

"The zone's" is whatever the client would have drawn without this feature: a
zone pack's replacement, or the stock sheet. With own graphics off, all of
this is skipped.

## Operations

- **`allowed`**: input `{ "use_own", "signed_in", "session" }`. `use_own` and
  `signed_in` are booleans, and `session` is `offline`, `granted`,
  `not_granted`, `classic` or `waiting`, for the rows of
  [Where they show](#where-they-show). Result `{ "show": bool }`.
- **`parse_wearing`**: input `{ "answer" }`, the JSON value of
  `GET /api/me/armory/slots`. Result `{ "slots": [{slot, ship, item}],
  "patches": [{item, cells}], "dropped": [slot] }`. `slots` keeps the answer's
  order, minus the slots it drops; `dropped` lists the dropped slot names, in
  order, once each. The answer is `malformed` when:
  - it is not an object, or `slots` or `patches` is missing or not an array;
  - an entry is not an object with a string `slot`, an integer `ship` and a
    string `item`;
  - an item id is not 16 characters of `A`–`Z`, `a`–`z`, `0`–`9`, `-` and `_`;
  - in a slot it keeps, `ship` is outside the slot's range (`ship`: 1 to 8;
    the `per_ship` kinds: 0 to 8; other sheets: 0), or the same slot and ship
    appear twice (a dropped slot is checked only for its shape and item id);
  - a patch's `cells` is empty, or holds a number outside 0 to 53, or the same
    number twice;
  - there are more than 128 slots or 64 patches.
  Unknown members of the answer or of an entry are ignored.
- **`check_image`**: input `{ "slot", "ship"?, "item_size", "sha256", "bytes_hex" }`,
  where `bytes_hex` may be only the start of the file. Size, digest and header
  are checked on the bytes given, so a vector needs only the headers. Result
  `{ "width", "height", "format": "png" | "bmp" }`. The checks run in the
  order of [Checking a file](#checking-a-file), and the first failure is the
  error.
- **`resolve`**: input `{ "show", "slots", "zone": [sheet], "draw": {
  "sheet", "ship"? } }`. `slots` is as `parse_wearing` returns them. `zone`
  lists the sheets a zone pack replaces. `draw` is what is being drawn: a
  sheet, and for a ship sheet or a shot, the ship it is for. Result
  `{ "from": "own", "item" }`, `{ "from": "zone" }` or `{ "from": "stock" }`.
  A sheet not in [Sheets](#sheets) is `unknown_slot`.
- **`icon_cells`**: input `{ "patches" }`, as `parse_wearing` returns them.
  Result `{ "cells": { "<cell>": "<item>" } }`, the item that draws each
  patched cell. Cells no patch holds are left out.
- **`device_token`**: input `{ "answer", "interval" }`, the JSON value of a
  `POST /api/device/token` answer and the current polling interval. Result
  `{ "token", "expires_at", "interval" }` once approved. Otherwise it is the
  answer's error code, from the table under [Signing in](#signing-in). A
  `slow_down` result says to poll again after `interval` + 5 seconds. An answer
  with neither a string `token` nor a known error code, or with a `scope`
  other than `armory:read`, is `malformed`.

## Errors

- **`malformed`**: a hub answer that breaks the rules above.
- **`unknown_slot`**: a slot or sheet that is not in [Sheets](#sheets).
- **`not_image`**: the bytes are neither a PNG nor a BMP.
- **`wrong_size`**: the image is not its sheet's size.
- **`too_large`**: the file is over 2 MiB.
- **`digest_mismatch`**: the bytes are not the item's SHA-256.
- **`authorization_pending`**, **`slow_down`**, **`expired_token`**,
  **`access_denied`**: a device sign-in that has not, or will not, end in a
  token ([Signing in](#signing-in)).

## Security considerations

- **The token goes only to the hub.** A client MUST send it only to the hub's
  origin, over HTTPS. It MUST NOT follow a redirect to another origin with it,
  and MUST NOT send it, or anything it reads with it, to a zone. A zone never
  learns which graphics a pilot wears, or that they wear any.
- **Read-only.** The `armory:read` token cannot change anything, so a leaked
  token shows what someone wears and nothing more. A hub SHOULD let the pilot
  see and end their devices' tokens, and SHOULD end one unused for 90 days.
- **Hostile files.** The size and digest are checked before a file is decoded,
  and the header before its pixels. A client decodes images with a decoder
  that bounds memory: a sheet is at most 480×880 pixels.
- **Hostile answers.** `parse_wearing` bounds the answer (128 slots, 64
  patches). A client SHOULD refuse an answer over 64 KiB before parsing it.
- **No advantage.** Own graphics change only the pilot's own view, which a
  player could always change with local files. A zone that wants every pilot
  on its own graphics does not grant `own_graphics`.

## Follow-ups

- **oss-client**: implement this page: the switch, the device sign-in, the
  fetch and cache, and drawing over the zone's sheets, with the conformance
  ops in its test harness. Offer `own_graphics` in `CAPS`.
- **oss-server** and the **SubspaceServer plugin**: grant `own_graphics`
  unless the operator turns it off.
- **site-service**: the device sign-in (`/api/device/start`,
  `/api/device/token`) and `armory:read` bearer tokens for the reads above.
- **website**: the page at `verify_url` where a pilot approves a device, and a
  list of their devices with a way to end each.

## Changes

- **0.1.0**: First draft.
