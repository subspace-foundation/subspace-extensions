---
id: pack-format
title: Pack format, zone declaration, download and cache
version: 0.5.0
status: draft
ops: [validate_manifest, validate_archive, content_hash, parse_packs_setting, personal_packs, load_layouts, stock_sheets]
errors: []
---

# Pack format, zone declaration, download and cache

A **pack** is a zip archive of scripts, images and sounds that a zone offers
and a client loads, so a zone can add features without a new client. This page
defines what is in the archive, how its manifest is validated, how a pack is
identified by hash, how a zone declares which packs an arena uses, how a
client downloads and caches them, and when a player's own packs may run. The bytes that carry packs over the network
are on the [extension packet](extension-packet.md) page; the script API is on
its own page.

Clients and servers both implement this page: a server validates the packs it
serves with the same rules a client applies before loading one.

## Compatibility

Packs reach a client only through the
[capability handshake](extension-packet.md#compatibility), so a client that does
not speak it never sees one. Packs are not added to the original protocol's
map and LVZ file list: that list truncates names, and every client in the arena,
original ones included, would try to load its entries.

An arena that requires no packs is open to every client. An arena that requires
a pack is entered only by clients that hold it; the server refuses the others
with its usual refusal for an arena they may not enter.

## Archive layout

A pack is a zip archive, named `<pack_id>-<version>.zip` where a file name is
needed. Its root holds:

```
manifest.toml        required: the only schema
scripts/             optional: Lua source (.lua)
  main.lua           the default entry script
assets/              optional: images and data (assets/graphics/, assets/sound/ are fine)
sounds/              optional: sounds
```

Nothing else may appear at the root (`unexpected_path`). A pack without
`scripts/` is an asset-only pack: it loads no code. Directory entries in the zip
are allowed and ignored.

### File types

Each file's extension, the text after the last `.` of its name, must be on the
list for its top-level folder (`file_type`):

| Folder | Extensions |
|---|---|
| `scripts/` | `lua` |
| `sounds/` | `wav`, `wa2`, `ogg` |
| `assets/` | `png`, `bmp`, `bm2`, `wav`, `wa2`, `json`, `txt` |

Native code, executables and archives inside the pack are never allowed. Later
versions of this page may add extensions.

An `ogg` file is Ogg Vorbis audio, for music and long sounds that would be too
large as WAV. It is for script API 2: in a pack whose `api_version` is 1 it is
`needs_api_2` (see [Archive checks](#archive-checks)), so an API 1 pack still
loads on a client that knows only WAV.

### Paths

A **pack path** is relative, uses `/` between components, and is at most 128
bytes. Each component is one or more of lower-case ASCII letters, digits, `.`,
`_` and `-`, and is not `.` or `..`. So there are no absolute paths, drive
letters, backslashes, empty components or parent references, and no two paths
differ only by case, which keeps packs safe to unpack on case-insensitive
disks. A path that breaks a rule is `unsafe_path`.

## Manifest fields

`manifest.toml` is TOML 1.0, UTF-8. Lengths of text count Unicode characters,
not bytes.

| Field | Required | Type | Rule |
|---|---|---|---|
| `pack_id` | yes | text | 1–64 of `a`–`z`, `0`–`9`, `.`, `_`, `-`. Unique per pack. |
| `version` | yes | text | `major.minor.patch`, decimal, no leading zeros, each part ≤ 65535. |
| `api_version` | yes | integer | 1–255: the script API major the pack is written for. |
| `name` | yes | text | 1–64 characters, shown to players. |
| `description` | yes | text | 1–280 characters. |
| `authors` | no | list of text | At most 16, each 1–64 characters. Default `[]`. |
| `license` | no | text | 1–64 characters, for example an SPDX id. |
| `homepage` | no | text | 1–256 characters, starting `https://` or `http://`. |
| `entry` | no | text | A pack path under `scripts/` ending `.lua`. |
| `min_ext_protocol` | no | integer | 1–255. Default 1. |
| `requires` | no | list of text | Pack ids this pack needs. At most 32, not its own id. Default `[]`. |
| `conflicts` | no | list of text | Pack ids it cannot run beside. At most 32, not its own id. Default `[]`. |
| `cosmetic` | no | boolean | `true` if the pack only changes how players look; see [Cosmetic packs](#cosmetic-packs). Default `false`. |
| `[files]` | in archives | table | Pack path → lower-case hex SHA-256; see [Files and hashes](#files-and-hashes). |
| `[[layout]]` | no | list of tables | The named layouts the pack offers; see [Layouts](#layouts). |
| `[stock_sheets]` | no | table | The game's standard images the pack replaces; see [Stock sheets](#stock-sheets). |

Fields this page does not define are ignored, so later versions can add them.
`[[ship_sheet]]` tables are defined by the [ship visuals](ship-visual.md#ship-sheets)
page; an invalid sheet does not make the pack invalid.
The `[lighting]` table is defined by the [lighting](lighting.md#the-lighting-table)
page; an invalid entry in it does not make the pack invalid either.

**Entry script.** If `entry` is set, that file is the entry script and MUST be
in the archive (`missing_entry`). If it is not set and `scripts/main.lua`
exists, that is the entry. Otherwise the pack has no entry and runs no code.

An example manifest:

```toml
pack_id = "example.voice-menu"
version = "1.0.0"
api_version = 1
name = "Voice Menu"
description = "Open a menu, pick a clip, play it for the arena."
authors = ["Zone Team"]
license = "MIT"

[files]
"scripts/main.lua" = "785528ad181e6ab868bd16bada3ef474eb3c71355d00072f7a68f5be1af834eb"
"sounds/clip1.wav" = "c38b5a652b34accc29e08e9828d6b993f54523fa801cf0d9d75536499a3c86cf"
"sounds/clip2.wav" = "2c38a492492775ea68e4f3b70f761f664bb995e3870d82d21f14247d3f0af87c"
"sounds/clip3.wav" = "45a898eca997314f690c10e116a6311e416d7431f861ad777beadbb84f9d1fab"
```

### Layouts

Since 0.4.0. A pack that draws a game's HUD can offer a few ready-made
**layouts** of it, for example `classic`, `minimal` and `big-score`, so a
zone picks one from a list instead of editing a layout format. The pack's
scripts draw each layout; the manifest names them, for catalogues, tools and
the pages that let a zone pick one:

```toml
[[layout]]
id = "classic"
name = "Classic"
description = "Score at the top, flag carriers on the radar."

[[layout]]
id = "big-score"
name = "Big score"
description = "The score large in the middle, for watching from far away."
```

| Field | Type | Rule |
|---|---|---|
| `id` | text | 1–32 of `a`–`z`, `0`–`9`, `_`, `-`. No two layouts of a pack share one. |
| `name` | text | 1–64 characters, shown to whoever picks a layout. |
| `description` | text | 1–280 characters. |

- A pack offers 1–16 layouts. **The first is the pack's default**: the one
  it draws when nothing has picked another, and whenever what was picked is
  not one of its layouts.
- Each layout is checked in order, its fields in the order of the table
  above, and the first problem is reported as in [Validation
  messages](#validation-messages), with the codes below. A field this page
  does not define is ignored.
- **A `[[layout]]` that breaks a rule does not make the pack invalid.** The
  pack offers no layouts at all, as if it had none, and draws its own
  default. A tool SHOULD show the problem to the pack's author.
  `validate_manifest` and `validate_archive` do not report layouts.
- How a zone picks a layout, and how the pack learns which, are for other
  pages. A layout is the pack's own code and art: picking one never gives a
  zone a way to change what the pack draws beyond choosing among them.

| Code | Message |
|---|---|
| `layout_type` | layout must be a list of tables, each with the text fields id, name and description. |
| `layout_count` | layout must list 1 to 16 layouts. |
| `layout_missing` | layout {i} is missing the field "{f}". |
| `layout_id` | layout {i} id "{v}" is not valid: use lowercase letters, digits, "_" or "-" (at most 32). |
| `layout_length` | layout {i} {f} must be {lo} to {hi} characters long. |
| `layout_duplicate` | layout {i} id "{v}" is already used by an earlier layout. |

`{i}` is the layout's place in the list, from 1. `where` is `layout` for the
first two codes and `layout.{i}.{f}` otherwise (`layout.{i}.id` for
`layout_duplicate`). A field of the wrong type, or a `layout` that is not a
list of tables, is `layout_type`, with `where` `layout`. The list's length is
checked before its entries.

### Cosmetic packs

A pack with `cosmetic = true` only changes how players look (name effects,
ship looks) and nothing that affects play or what the player can read. So
that a player can always see the plain game:

- A client MUST give the player a "Show cosmetics" option, on by default.
  With it off, no cosmetic pack runs and every ship is drawn with its
  standard look.
- A cosmetic pack is always optional. A zone that lists one under `Required`
  is treated as listing it under `Optional`: a client that lacks it, or
  turns it off, still enters the arena.
- The player can turn each cosmetic pack off on its own, as any optional
  pack.

`cosmetic` is the pack's own claim, and nothing checks it. It gives a pack
no extra trust: a cosmetic pack is sandboxed like any other, and the flag
only lets the player turn it off. A cosmetic pack SHOULD NOT use the game
state that script API 2 adds ([lua-client-api](lua-client-api.md#game-state-api-2)),
and a client MAY warn the player when one does. That means `oss.players`,
`oss.flags`, `oss.balls`, `oss.scores` and the API 2 events. The fields API 2
adds to `visible_players()` (`on_screen`, `rotation` and `label`) only
describe the ships and name labels drawn on screen, which is what a cosmetic
pack decorates, so it may read them; [name effects](name-effects.md) do.

A client that does not know the field ignores it, as any unknown field.

### Stock sheets

Since 0.5.0. A pack can replace the game's standard images, the **stock
sheets** (ships, bombs, explosions, the flag and so on), on the screen of
the player whose client runs it. A zone's level files can already do this
for everyone in an arena; this lets a pack do it too, and lets a player do
it for themselves with a [personal pack](#personal-packs). The manifest
names each replacement:

```toml
[stock_sheets]
ship3 = "assets/graphics/ship3.png"
bombs = "assets/graphics/heavy-bombs.bmp"
```

Each key is a stock sheet's name, and each value is the pack path of the
image that replaces it. Only the images the table names replace anything, so
a pack that holds `assets/graphics/bombs.png` for its own scripts to draw
changes no stock sheet.

**The sheets and their sizes.** A replacement MUST be exactly its sheet's
size, in pixels, so that every frame lands where the game expects it:

| Sheet | Width × height | Sheet | Width × height |
|---|---|---|---|
| `ships` | 360 × 1152 | `explode2` | 320 × 880 |
| `ship1` … `ship8` | 360 × 144 | `empburst` | 400 × 160 |
| `bullets` | 20 × 50 | `warp` | 288 × 144 |
| `bombs` | 160 × 208 | `exhaust` | 304 × 32 |
| `mines` | 160 × 128 | `trail` | 160 × 80 |
| `shrapnel` | 80 × 48 | `rocket` | 312 × 48 |
| `prizes` | 160 × 16 | `repel` | 480 × 192 |
| `explode0` | 112 × 16 | `shield` | 160 × 16 |
| `explode1` | 288 × 288 | `super` | 160 × 16 |
| `powerb` | 160 × 48 | `over1` | 240 × 32 |
| `goal` | 144 × 32 | `over2` | 320 × 96 |
| `flag` | 160 × 32 | `over3` | 240 × 32 |
| `warppnt` | 160 × 16 | `over4` | 480 × 192 |
| `wall` | 160 × 32 | `over5` | 320 × 480 |
| `gradient` | 14 × 8 | | |

Some sheets share a size, `flag` and `wall` for one. The key says which is
meant, never the size.

**Each entry is checked on its own**, in the byte order of the keys, and one
that breaks a rule is ignored. The client tells the player which pack, which
sheet and why, with the codes below. **An entry that breaks a rule does not
make the pack invalid**, and the pack's other entries still apply.
`validate_manifest` and `validate_archive` do not report stock sheets.

| Code | Message |
|---|---|
| `sheet_type` | stock_sheets must be a table of text values. |
| `sheet_unknown` | stock_sheets.{k} is not a stock sheet. |
| `sheet_path` | stock_sheets.{k} must be a pack path under assets/ ending .png, .bmp or .bm2. |
| `sheet_missing` | stock_sheets.{k} names {v}, which is not in the pack. |
| `sheet_size` | stock_sheets.{k} must be a {w}×{h} image. |

`{k}` is the key and `{v}` the value. A `stock_sheets` that is not a table
is `sheet_type` and replaces nothing; so is a table with a value that is not
text, and then only that entry is ignored. The rules apply in the order of
the table: the key, then the path (as under [Paths](#paths), with one of the
three extensions), then that the file is in `[files]`, then that it is an
image of the sheet's size. An image that does not decode is `sheet_size`.

**Only the player who runs the pack sees it.** A replacement changes what is
drawn on that player's own screen and nothing else. It sends nothing to the
zone, and every other player keeps seeing the stock sheets, or the zone's
own replacements, exactly as before. For a personal pack, that means only
the player wearing it.

**The zone decides about personal packs.** A personal pack's replacements
apply only while the pack runs, which is offline or in a zone whose
`CAPS_ACK` grants [`personal_packs`](#personal-packs). A zone that grants
nothing, which is every zone by default, shows its players the stock sheets
and its own replacements only.

**Which replacement is drawn.** For each sheet, the first of these that
replaces it:

1. a running personal pack, the first in the byte order of entry names, as
   [`personal_packs`](#operations) orders them;
2. the zone's level files;
3. a pack the zone offered, the first in `CAPS_ACK` order;
4. the stock sheet.

A replacement from a [cosmetic pack](#cosmetic-packs) is drawn only while
"Show cosmetics" is on. A pack whose only purpose is to replace stock sheets
SHOULD set `cosmetic = true`, so that the player can see the plain game.

### Compatibility gates

After every field is valid, two checks compare the pack with the client:

- `api_version` greater than the script API the client implements is
  `api_unsupported`.
- `min_ext_protocol` greater than the extension protocol the client implements
  is `protocol_unsupported`.

A client MUST refuse such a pack and say why in its pack list or error overlay.

### Validation messages

Validation stops at the **first** problem, checking fields in the order of the
table above (TOML syntax first, the compatibility gates last), and reports
three things: a `code`, `where` the problem is (a field name, a pack path,
`manifest.toml`, or nothing), and a one-sentence `message` for the author.

The message is the template below with its placeholders filled in. An
implementation MUST produce these English messages exactly, so authors see the
same sentence from every client, server and tool. It MAY show a translation
beside them.

| Code | Message |
|---|---|
| `toml_syntax` | manifest.toml is not valid TOML. |
| `missing_field` | manifest.toml is missing the required field "{f}". |
| `wrong_type` | {f} must be {t}. |
| `invalid_pack_id` | {f} "{v}" is not a valid pack id: use lowercase letters, digits, ".", "_" or "-" (at most 64). |
| `invalid_version` | {f} "{v}" is not a version like "1.0.0" (each part at most 65535). |
| `out_of_range` | {f} must be a whole number from {lo} to {hi}. |
| `bad_length` | {f} must be {lo} to {hi} characters long. |
| `too_many` | {f} may list at most {n} entries. |
| `bad_homepage` | homepage must be a web address starting with https:// or http://. |
| `bad_entry` | entry "{v}" must be a .lua file under scripts/. |
| `self_reference` | {f} cannot name this pack itself ("{v}"). |
| `bad_files_path` | [files] lists "{v}", which is not a valid pack path. |
| `bad_files_hash` | [files] entry "{v}" must be a 64-character lowercase SHA-256. |
| `api_unsupported` | This pack needs script API {v}, but this client supports API {s}. |
| `protocol_unsupported` | This pack needs extension protocol {v}, but this client supports protocol {s}. |

Placeholders: `{f}` is the field name (`requires entry` or `conflicts entry`
for one item of those lists, `each of authors` for one author); `{v}` is the
offending value as written; `{t}` is `text`, `a whole number`, `a list of text`
`a table` or `true or false`; `{lo}`, `{hi}`, `{n}` and `{s}` are decimal numbers. A wrong type
in `[files]` (a table expected) reports `where` as `files`.

## Archive checks

A pack archive is checked in this order, stopping at the first problem. The
same rules apply to a server loading a pack it will serve and to a client
loading a downloaded or local pack.

1. Larger than 4 MiB: `too_large`.
2. Not a readable zip: `not_zip`.
3. More than 256 files, counting `manifest.toml` and not counting directory
   entries: `too_many_files`.
4. For each entry of the zip's central directory, in order, checking in turn:
   compression and encryption (`unsupported_zip`), links (`symlink`), the
   [path rules](#paths) (`unsafe_path`), duplicates (`duplicate_path`), the
   [layout](#archive-layout) (`unexpected_path`), [file types](#file-types)
   (`file_type`), and the script size [limit](#limits) (`script_too_large`).
   A directory entry is checked for the first five only, with its trailing `/`
   removed for the path rules.
5. The declared uncompressed sizes add up to more than 16 MiB:
   `too_large_unpacked`.
6. No `manifest.toml`: `missing_manifest`.
7. Every file is read and checked against the zip directory: `corrupt`.
8. The manifest, as in [Manifest fields](#manifest-fields); its codes and
   messages are reported unchanged. A manifest that is not UTF-8 is
   `toml_syntax`.
9. With `api_version` 1, each `ogg` file, in the zip directory's order:
   `needs_api_2`.
10. [Files and hashes](#files-and-hashes).
11. The entry script exists: `missing_entry`.

| Code | Message |
|---|---|
| `too_large` | The pack is {n} bytes; packs may be at most 4 MiB (4194304 bytes). |
| `not_zip` | The pack is not a readable zip archive. |
| `too_many_files` | The pack has {n} files; packs may have at most 256. |
| `unsupported_zip` | {p} is encrypted or uses a compression method other than stored or deflate. |
| `symlink` | {p} is a symbolic link; packs may not contain links. |
| `unsafe_path` | {p} is not a valid pack path: use relative paths with "/" and only lowercase letters, digits, ".", "_" and "-". |
| `duplicate_path` | {p} appears more than once in the pack. |
| `unexpected_path` | {p} is outside manifest.toml, scripts/, assets/ and sounds/. |
| `file_type` | {p} has a file type packs may not contain. |
| `script_too_large` | {p} is {n} bytes; scripts may be at most 256 KiB (262144 bytes). |
| `too_large_unpacked` | The pack unpacks to {n} bytes; packs may unpack to at most 16 MiB (16777216 bytes). |
| `missing_manifest` | The pack has no manifest.toml at its root. |
| `corrupt` | {p} is damaged: its contents do not match the zip directory. |
| `needs_api_2` | {p} is Ogg Vorbis audio, which needs api_version 2 or later. |
| `missing_files_table` | manifest.toml has no [files] table; run the pack tool to fill it. |
| `file_not_listed` | {p} is in the pack but not listed in [files]. |
| `file_missing` | {p} is listed in [files] but missing from the pack. |
| `hash_mismatch` | {p} does not match its hash in [files]. |
| `missing_entry` | {p} is listed as entry but missing from the pack. |

`{p}` is the entry's name exactly as stored in the zip, and is also `where`.
`missing_files_table` reports `where` as `files`; the other codes without `{p}`
report no `where` (`null`).

### Zip rules

- Only compression methods 0 (stored) and 8 (deflate). Any other method, or an
  entry marked encrypted, is `unsupported_zip`.
- An entry whose external attributes mark it as a symbolic link (the upper 16
  bits, masked with `0xF000`, equal `0xA000`) is `symlink`, whatever its name.
- The same name twice is `duplicate_path`.
- The name in each entry's local header MUST equal its central directory name;
  inflated data MUST be exactly the declared size and match the declared
  CRC-32. Otherwise `corrupt`. A reader MUST stop inflating an entry as soon as
  its output exceeds the declared size.
- Readers MUST NOT follow links, create files outside the directory they unpack
  into, or trust any path before these checks pass. A client SHOULD read packs
  in memory rather than unpacking them to disk at all.

### Limits

| Limit | Value | Code |
|---|---|---|
| Archive size | 4 MiB (4 194 304 bytes) | `too_large` |
| Files | 256 | `too_many_files` |
| One script | 256 KiB (262 144 bytes), declared size | `script_too_large` |
| Unpacked total | 16 MiB (16 777 216 bytes), declared sizes | `too_large_unpacked` |

### Sound limits

The archive checks see only a file's path, type and size. What a sound
decodes to is bounded when a client loads or plays it, for WAV and Ogg Vorbis
alike, in `sounds/` and `assets/`:

| Limit | Value |
|---|---|
| Channels | 1 or 2 |
| Sample rate | 8 000 to 48 000 Hz |
| WAV samples | 8- or 16-bit PCM |
| One sound, decoded | 10 seconds, and at most 1 920 000 bytes as 16-bit PCM (10 seconds of 48 kHz stereo) |
| A pack's decoded sounds held at once | 16 MiB (16 777 216 bytes) as 16-bit PCM |
| Music decoded ahead of what is playing | 1 second |

- A client MUST read a sound's channels and sample rate from its header
  before decoding any of it, and MUST refuse a sound outside them. A refused
  sound plays nothing.
- A sound played as a sound (not as music) MUST either be refused at load
  when it decodes to more than 10 seconds, or be decoded as it plays and
  stopped at 10 seconds. A client MAY decode any sound as it plays.
- A decoder MUST stop as soon as its output passes the limit, so a file that
  lies about its length costs no more than the limit to find out.
- A sound that would take a pack's decoded sounds past 16 MiB is not held
  decoded: the client decodes it as it plays, or it plays nothing.
- Music is never decoded whole. A client MUST hold at most 1 second of a
  track decoded ahead of what is playing, so a track of any length costs
  memory for one second and decoding at the speed it plays. A track whose
  decoding falls behind its playing SHOULD be stopped.

Images are bound only by the decoders that load them in this version. A
client SHOULD refuse an image wider or taller than 4096 pixels before
decoding it. A later version will make an image limit normative.

## Files and hashes

`[files]` maps every file in the archive except `manifest.toml` to the
lower-case hex SHA-256 of its contents. Each key MUST be a valid
[pack path](#paths) other than `manifest.toml`, which cannot list its own hash
(`bad_files_path`), and each value 64 lower-case hex digits (`bad_files_hash`).
Keys are checked in byte order. It is written by the pack tool when the
archive is built. In an archive, `[files]` MUST be present
(`missing_files_table`) and MUST match the archive exactly. The paths are
checked in byte order of their names: a file not listed is `file_not_listed`,
a listed path not in the archive is `file_missing`, and a wrong hash is
`hash_mismatch`. A loose directory loaded for development MAY omit `[files]`.

### Pack identity

A pack is identified on the wire, in the cache and in a zone's pack list by
the **archive hash**: SHA-256 over the archive's bytes. It is the `sha256` in
the extension packet's [pack entry](extension-packet.md#pack-entry), the key
of `PACK_WANT` and `PACK_BLOB`, and the cache key. Two zones that serve the
same bytes share one cached copy.

### Content hash

The **content hash** identifies a pack's contents independent of how the zip
was built: two archives with the same files have the same content hash even if
their compression differs. It is not used on the wire in this version. It is
for tools, reproducible builds and later signing.

1. Take every file except `manifest.toml`.
2. For each, write the line `<sha256 hex>  <path>\n`: lower-case hex, two
   spaces, the pack path, a line feed.
3. Sort the lines by path, comparing bytes.
4. The content hash is the SHA-256 of the concatenated lines.

The lines are what `sha256sum` prints, so in a pack directory this computes
the same value:

```sh
find . -type f ! -path ./manifest.toml | sed 's|^\./||' | LC_ALL=C sort \
  | while read -r p; do sha256sum "$p"; done | sha256sum
```

For the example pack above the listing is four lines, starting
`785528ad…  scripts/main.lua`, and the content hash is
`e6ae554c87d0daee7586d14354742b281c5b73ecd14ac2bf5b969c8c2d7f7878`.

## Zone declaration

A zone serves pack archives from a folder of its own, one file per pack and
version, named `<pack_id>-<version>.zip`. Each arena lists its packs in its
settings:

```ini
[Packs]
Required = example.voice-menu 1.0.0
Optional = example.lights 1.0.0, example.hud 0.2.1
```

- Each setting is a comma-separated list of entries. Spaces around an entry
  are ignored. An empty or missing setting means no packs.
- An entry is a pack id and a version separated by spaces
  (`bad_setting_entry`). Both follow the [manifest rules](#manifest-fields).
- A pack appears at most once across `Required` and `Optional`
  (`duplicate_pack`).
- Public arenas SHOULD leave `Required` empty, so every client can play.

| Code | Message |
|---|---|
| `bad_setting_entry` | {f} entry "{v}" must be a pack id and a version, like "example.voice-menu 1.0.0". |
| `invalid_pack_id` | as above, with `{f}` = `Required pack id` or `Optional pack id` |
| `invalid_version` | as above, with `{f}` = `Required version` or `Optional version` |
| `duplicate_pack` | "{v}" is listed more than once in [Packs]. |

`{f}` is `Required` or `Optional` and `where` is the same. When it loads an
arena, the server validates each listed archive with the
[archive checks](#archive-checks), requires its manifest's `pack_id` and
`version` to match the entry, and computes its archive hash. A required pack
that fails stops the arena from loading, with the message in the server log;
an optional one is left out of the list. A required pack whose manifest says
`cosmetic = true` is offered as optional ([cosmetic packs](#cosmetic-packs)).

## Download and cache

1. After `CAPS_ACK`, the client knows each pack's id, version, archive hash and
   whether it is required.
2. For each pack it lacks in its cache, the client sends `PACK_WANT` with the
   hash. It SHOULD fetch required packs first and have at most one request
   outstanding per hash.
3. The server answers with `PACK_BLOB` in a sized transfer, or
   `PACK_UNAVAILABLE`. It MUST only serve hashes it offered to that client.
4. The client checks that the SHA-256 of the received archive equals the hash,
   runs the [archive checks](#archive-checks), and only then stores and loads
   it.

**Cache.** Archives are stored by archive hash, one file per hash, for
example `<cache dir>/packs/<sha256 hex>.zip`. A pack whose hash is already
cached is not downloaded again, on reconnect or from another zone. A new
version or a changed archive has a new hash and is downloaded. A client MUST
check the hash again when it reads an archive from the cache and treat a
mismatch as a miss. It SHOULD bound the cache (for example 256 MiB, least
recently used first).

**Failures.** A hash mismatch, a failed archive check, `PACK_UNAVAILABLE`, or a
refused compatibility gate leaves that pack **inactive**: it is not loaded,
and the player keeps flying. The client discards the bad archive, tells the
player which pack failed and why (the message above, where there is one), and
does not request the same hash again in that session. If the pack was required,
the server keeps the player out of that arena; the connection stays up.

## Personal packs

A **personal pack** is one the player adds to their own client, rather than
one a zone offers. Players use them to change their own game: a waypoint
marker, a menu, a different HUD, the look of the ships ([stock
sheets](#stock-sheets)). A zone decides whether they may run there,
and the default is no.

**Where they come from.** A client MAY load personal packs from a folder in
its own data directory that the player fills. Each entry in the folder is a
pack archive (`.zip`) or a folder holding what the archive would hold once
unpacked. A client SHOULD skip entries whose names start with `.`. Personal
packs are never downloaded from a zone and never stored in the
[cache](#download-and-cache).

**The same checks and sandbox.** A personal pack MUST pass the
[archive checks](#archive-checks) and the [compatibility
gates](#compatibility-gates) before it is used. For a folder, the checks
apply to its files as if they were an archive's. It runs in the same sandbox,
with the same limits, as a pack from a zone. A pack that fails a check is
inactive, and the client tells the player which pack failed and why, as
under [Failures](#download-and-cache).

**Where they run.**

- **Offline**, with no zone (a practice or sandbox game): personal packs run.
- **In a zone**, only while that session's `CAPS_ACK` grants the
  [`personal_packs`](extension-packet.md#capabilities) capability, and only
  within the granted scope. A zone that grants nothing turns them off. That
  includes a zone without the capability handshake, one that does not
  implement this capability, and one whose operator leaves it off. A client
  MUST NOT run a personal pack in a zone that has not granted the capability.
- A new session starts with them off until its own `CAPS_ACK`, so a grant
  never carries over to a reconnect or to another zone.

**Scopes.** The capability's value is a list of scope ids. A client offers
the scopes it implements, and a server grants at most one of them.

| Scope id | Name | Granted means |
|---|---|---|
| `0x01` | `all` | Every personal pack that passes its checks may run. |

Ids `0x02`–`0xFF` are reserved for narrower scopes in later versions (for
example, packs that only change how things look). A server MUST NOT grant a
scope broader than its operator allows. A client offers only scopes it can
enforce, so a scope it does not know is never granted to it, and its
personal packs stay off: the setting fails closed.

Worked example: a client offers `all`, and a zone that allows personal packs
grants it.

```
0a 01 01    CAPS:     personal_packs, value_len 1, scopes [all]
0a 01 01    CAPS_ACK: personal_packs, value_len 1, scope all
```

**No channel to the zone.** A personal pack has no `pack_idx`. It sends no
`DATA`: in the [client API](lua-client-api.md#send-and-receive), `oss.send`
returns `false` and sends nothing. It receives none either: `on_ext` is never
called. A client MUST NOT list personal packs in `CAPS`, so a zone never
learns which ones a player has.

**When ids clash.** When the zone's `CAPS_ACK` offers a pack, required or
optional, with the same `pack_id` as a personal pack, the zone's pack is used
and the personal pack is not started in that session, whatever the two
versions. When two personal packs share a `pack_id`, the client starts at
most one of them: the first by the byte order of their entry names. It
reports the others as duplicates.

**For the player.** A client SHOULD let the player turn each personal pack on
or off, and SHOULD show when the current zone has personal packs off.

**For the zone.** A server MUST NOT grant `personal_packs` unless its
operator has turned it on, so the default is off. Granting it changes nothing
else on the server: it never sees the packs, gets no `DATA` from them, and
cannot add, require or remove one. A zone's own packs stay the zone's choice.

## Operations

- **`validate_manifest`** — input `{ "manifest_toml", "api_version"?,
  "ext_protocol"? }`: the manifest's text and the client's script API and
  extension protocol (both default 1). Result `{ "valid": true, "manifest" }`
  or `{ "valid": false, "code", "where", "message" }`. `manifest` has every
  field of the table, with defaults filled in and `null` for absent text fields
  and an absent `entry` or `files`.
- **`validate_archive`** — input `{ "archive_file", "api_version"?,
  "ext_protocol"? }`. Result `{ "valid": true, "archive_sha256_hex",
  "content_hash_hex", "entry", "manifest" }`, where `entry` is the resolved
  entry script or `null`, or the same invalid shape, with `where` `null` when
  the code has no `{p}`.
- **`content_hash`** — input `{ "files": [ { "path", "data_hex" } ] }`, the
  files except `manifest.toml`. Result `{ "files": { path: sha256 hex },
  "listing", "content_hash_hex" }`, where `listing` is the text that is hashed.
- **`parse_packs_setting`** — input `{ "required", "optional" }`, the two
  setting values as text. Result `{ "valid": true, "required": [...],
  "optional": [...] }` with entries `{ "pack_id", "version" }` in order, or the
  invalid shape.

- **`personal_packs`** — input `{ "zone", "granted", "zone_packs",
  "personal" }`. `zone` is `false` offline and `true` in a zone. `granted` is
  the granted scope name (`"all"`) or `null` when nothing was granted.
  `zone_packs` lists the `pack_id`s the zone's `CAPS_ACK` offered, and
  `personal` lists the personal packs that passed their checks as
  `{ "name", "pack_id" }` (`name` is the folder entry's name), in any order.
  Result `{ "run": [name, ...], "off": { name: reason } }`. `run` is in the
  byte order of names, and every input name appears in exactly one of the
  two. Each reason is `zone_off` (in a zone without a grant), `zone_pack`
  (the zone offers a pack with that id) or `duplicate` (an earlier entry has
  that id). When more than one applies, the first in that order is given.

- **`load_layouts`** — input `{ "layout" }`: the manifest's `layout` value
  as JSON (a list of objects for `[[layout]]`), or `null` for a manifest
  without one. Result `{ "layouts": [ { "id", "name", "description" } ],
  "problem": null }` in the manifest's order, or `{ "layouts": [], "problem":
  { "code", "where", "message" } }` when the table breaks a rule. A manifest
  without `layout` gives no layouts and no problem.

- **`stock_sheets`** — input `{ "zone_files", "zone_packs", "personal" }`.
  `zone_files` lists the stock sheets the zone's level files replace.
  `zone_packs` lists the packs the zone's `CAPS_ACK` offered, in that order,
  and `personal` the personal packs that run (as `personal_packs` decides),
  in any order. Each pack is `{ "source", "stock_sheets", "images" }`:
  `source` is its `pack_id` for a zone pack and its entry name for a
  personal pack, `stock_sheets` is the manifest's value as JSON or `null`
  without one, and `images` maps each path in `[files]` to its
  `{ "width", "height" }`, or to `null` when it is not an image that
  decodes. Result `{ "sheets": { sheet: { "from", "source", "path" } },
  "ignored": [ { "source", "sheet", "code", "message" } ] }`. `from` is
  `personal`, `zone_files` or `zone_pack`; for `zone_files`, `source` and
  `path` are `null`. A sheet nothing replaces is absent. `ignored` lists
  every entry that broke a rule, personal packs first in the byte order of
  their names, then zone packs in order, each pack's entries in the byte
  order of their keys; `sheet` is `null` for a `sheet_type` of the whole
  table.

Validation never fails as an operation: a bad manifest or archive is a valid
result that says it is invalid. So this page defines no error codes.

## Security considerations

- Archives come from servers, and servers are not trusted. Every check above
  runs before anything in the archive is used, and the hash is checked before
  the archive checks.
- Size checks use declared sizes first and are enforced again while inflating,
  so an archive that lies about its sizes stops early (`corrupt`) instead of
  filling memory.
- Lower-case-only paths, no links and no parent references mean that unpacking
  a valid pack can never write outside its own directory, on any file system.
- `[files]` makes every file accountable: nothing can be added to a pack
  without changing the manifest.
- Sounds are decoded by the client from an untrusted pack. The
  [sound limits](#sound-limits) bound the channels, rate, length and memory
  of every decoded sound, and music is streamed with a bounded decode-ahead,
  so a small file cannot unpack into a large one. A file that cannot be
  decoded plays nothing. A client SHOULD use decoders written in a
  memory-safe language. Images are not yet bound by this page beyond their
  decoders.
- A player can always turn off cosmetic packs, so a zone cannot use one to
  force looks on players who do not want them.
- Layouts are names in a manifest, and the code that draws them is the
  pack's, checked like the rest of it. Picking a layout chooses among what
  the pack's author wrote; it carries no code or format of its own.
- Signing is not in this version. A later version may add a signature over the
  content hash.
- Personal packs come from the player's own disk, but are checked and
  sandboxed like any other pack: a pack the player was given by someone else
  is untrusted input. They cannot reach the zone, and the zone cannot see
  them.
- A [stock sheet](#stock-sheets) replacement changes only the screen of the
  player who runs the pack, and draws nothing the game does not already
  draw for that player; other players see what they saw before. An
  operator who does not want players restyling, say, mines for themselves
  leaves `personal_packs` off, which is the default. A narrower scope for
  personal packs is the way to allow some replacements and not others.
- A replacement must be exactly its sheet's size, so a pack cannot make a
  sheet's frames land anywhere the game does not expect.

## Changes

- **0.5.0** — Adds the optional `[stock_sheets]` manifest table and
  [stock sheets](#stock-sheets): a pack, a personal pack included, replaces
  the game's standard images on the screen of the player who runs it, at
  their exact sizes, with the `sheet_*` codes and the `stock_sheets`
  operation. A personal pack's replacements apply only where personal packs
  run, and come before the zone's own; an entry that breaks a rule is
  ignored and leaves the pack valid. Additive: a reader of 0.4 ignores the
  table, and `validate_manifest` and `validate_archive` results are
  unchanged.
- **0.4.0** — Adds the optional `[[layout]]` manifest table and
  [layouts](#layouts): the named, ready-made layouts a HUD pack offers, the
  first being its default, with their limits, the `layout_*` codes and the
  `load_layouts` operation. A `[[layout]]` that breaks a rule leaves the pack
  valid and offering no layouts. Additive: a reader of 0.3 ignores the
  table, as it ignores any field it does not define, and `validate_manifest`
  and `validate_archive` results are unchanged.
- **0.3.1** — Says which API 2 game state a [cosmetic pack](#cosmetic-packs)
  should not use, and that the `visible_players()` fields describing what is
  drawn on screen are not among it. No change to behaviour or vectors.
- **0.3.0** — Adds `ogg` (Ogg Vorbis) under `sounds/` for packs with
  `api_version` 2 or later, and the `needs_api_2` archive code for one in an
  API 1 pack. Adds the `cosmetic` manifest field and
  [cosmetic packs](#cosmetic-packs): a "Show cosmetics" option, and a
  cosmetic pack is always optional; the flag is self-declared. Adds
  [sound limits](#sound-limits) for WAV and Ogg Vorbis, the same for every
  pack: channels, sample rate, 10 seconds per sound, 16 MiB of decoded sound
  per pack, and 1 second of music decoded ahead. Adds `true or false` to the
  `wrong_type` message's types.

  **Consumers.** `validate_manifest` and `validate_archive` results now
  include `cosmetic`. A harness MUST emit it. When comparing with results
  written before 0.3.0, which lack the member, a missing `cosmetic` compares
  as `false`. A server that loads a cosmetic pack listed under `Required`
  offers it as optional. Follow-ups: subspace-foundation/oss-client#200
  (validation and vectors) and subspace-foundation/oss-server#93 (cosmetic
  packs under `Required`).
- **0.2.0** — Adds [personal packs](#personal-packs): packs the player adds
  to their own client. They run offline, and in a zone only while it grants
  the `personal_packs` capability. Adds the `personal_packs` operation.
  Archives, manifests and zone declarations are unchanged.
