---
id: pack-format
title: Pack format, zone declaration, download and cache
version: 0.19.1
status: draft
ops: [check_image, validate_manifest, validate_archive, content_hash, parse_packs_setting, personal_packs, load_layouts, load_hud, load_look, read_look_value, stock_sheets, verify_pack_signature, check_signed_entry]
errors: []
---

# Pack format, zone declaration, download and cache

A **pack** is a zip archive of scripts, images and sounds that a zone offers
and a client loads, so a zone can add features without a new client. This page
defines what is in the archive, how its manifest is validated, how a pack is
identified by hash, how a zone declares which packs an arena uses, how a
client downloads and caches them, how a publisher signs a pack, and when a
player's own packs may run. The bytes that carry packs over the network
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
with its usual refusal for an arena they may not enter. Neither the original
protocol nor the extension packet has a message that refuses arena entry, so
the usual refusal is to send the player to another running arena that admits
them, with a chat message saying why.

When no running arena admits the player, the server SHOULD send them an arena
message (chat type 0) saying why and MUST then disconnect them. A client kept
connected outside any arena would otherwise wait for an arena that never comes.
When the zone closes the connection before the player has entered an arena, a
client SHOULD show the last arena or server-error message (chat types 0 and 8)
it received on that connection.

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
| `pack_id` | yes | text | 1–64 of `a`–`z`, `0`–`9`, `.`, `_`, `-`. Must not start with `.`. Unique per pack. |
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
| `hud_style` | no | boolean | `true` if the pack is a HUD style; see [HUD styles](#hud-styles). Default `false`. Since 0.13.0. |
| `[files]` | in archives | table | Pack path → lower-case hex SHA-256; see [Files and hashes](#files-and-hashes). |
| `[[layout]]` | no | list of tables | The named layouts the pack offers; see [Layouts](#layouts). |
| `[[variant]]` | no | list of tables | The pack's art, sound and font variants; see [Look](#look). |
| `[[setting]]` | no | list of tables | The pack's look settings; see [Look](#look). |
| `[stock_sheets]` | no | table | The game's standard images the pack replaces; see [Stock sheets](#stock-sheets). |
| `[[hud_slot]]` | no | list of tables | The HUD slots the pack asks for; see [HUD slots and panels](#hud-slots-and-panels). |
| `[[hud_panel]]` | no | list of tables | The pack's HUD panels; see [HUD slots and panels](#hud-slots-and-panels). |

Fields this page does not define are ignored, so later versions can add them. Other pages define
some: a HUD pack's `game_hud` field, for one, states the version of the
[game HUD](game-hud.md#compatibility) page it reads.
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

### HUD slots and panels

Since 0.13.0. A pack can ask for [HUD
slots](lua-client-api.md#hud-slots-api-2) and add
[panels](lua-client-api.md#pack-panels) in its manifest, as well as from
its scripts, so a pack of art and a manifest can move the radar or give a
game mode's score a panel of its own:

```toml
[[hud_slot]]
name = "radar"
place = { anchor = "tl", dx = 4, dy = 40 }
size = { side = 120 }

[[hud_slot]]
name = "items"
row = true

[[hud_panel]]
name = "score"
w = 160
h = 24
place = { anchor = "tc", dy = 32 }
frame = "box"
```

Each `[[hud_slot]]` is an [`oss.hud_take(name,
how)`](lua-client-api.md#reading-and-taking-a-slot) call, and each
`[[hud_panel]]` an [`oss.hud_panel(name,
spec)`](lua-client-api.md#pack-panels) call, made for the pack when it
starts and before its `on_load`, the slots first and each table in the
manifest's order. They are requests and panels like any others: they rank
as the pack does in the [owner order](lua-client-api.md#who-owns-a-slot),
the player's pins come first, and the pack's scripts, if it has any, can
read, change or release them. They apply whatever the pack's `api_version`,
and to a pack with no entry script.

| `[[hud_slot]]` field | Type | Rule |
|---|---|---|
| `name` | text | A slot in the [slot table](lua-client-api.md#the-slots). Required. |
| `draw` | text | `classic` (default), `own` or `hidden`, as for `oss.hud_take`. |
| `place` | table | Optional: a look anchor `{ anchor, dx, dy }`, `anchor` required and one of `tl`, `tc`, `tr`, `ml`, `mc`, `mr`, `bl`, `bc`, `br` and `dx` and `dy` integers from −1000 to 1000, each default 0; other members are ignored. Absent, the slot stays at its home. |
| `size` | table | Optional: the slot's size fields, each an integer: `half` for `energy_bar`, `side` for `radar`, `lines` and `width` for `chat`, and, since 0.17.0, `scale` for every other slot in the table. Every value must be an integer; then a field the slot does not have is ignored. A value outside its range is kept within it when the client applies the request, as for `oss.hud_take`. `row` is a field of its own, not a size field. |
| `row` | boolean | Optional, default `false`: `true` draws the `items` or `weapons` column as a row. Ignored on any other slot. |

| `[[hud_panel]]` field | Type | Rule |
|---|---|---|
| `name` | text | 1–32 of `a`–`z`, `0`–`9` and `_`, and not the name of a slot in the slot table. Required. |
| `w`, `h` | integer | 8–1000: the panel's size. Required. |
| `min_w`, `min_h`, `max_w`, `max_h` | integer | Optional: the range the player can resize it within. Each min is at most the size and each max at least it; each defaults to the size. |
| `place` | table | Its default place: a look anchor, as for `[[hud_slot]]`. Required. |
| `frame` | text | `none` (default) or `box`. |

- **Each entry is checked on its own**, in order, and one that breaks a
  rule is skipped: it makes no call. First every required field must be
  there, then each field is checked in the order of its table, and last
  whether the entry is a duplicate and, for a panel, whether the pack has
  room for it; the first problem is reported, with the codes below. **An
  entry that breaks a rule does not make the pack invalid**, and the pack's
  other entries still apply. A tool SHOULD show the problem to the pack's
  author. `validate_manifest` and `validate_archive` do not report these
  tables.
- A field of the wrong type, or a value outside its listed values, is
  `hud_slot_value` or `hud_panel_value`. A field these tables do not define
  is ignored.
- A slot name that is not in the slot table is `hud_slot_unknown`, even one
  a later version of the slot table adds: a client that does not know a
  slot cannot hand it out.
- An entry for a slot, or with a panel name, that an earlier entry which
  applied already has is `hud_slot_duplicate` or `hud_panel_duplicate`, and
  is skipped; an entry that was skipped takes nothing. In a script a second
  call replaces the first, but a manifest is written at once, so a second
  entry is a mistake to report.
- A pack has at most 16 panels, those its scripts add included. A
  `[[hud_panel]]` entry after the 16th that applied is `hud_panel_count`.
- A `hud_slot` or `hud_panel` that is not a list of tables is
  `hud_slot_type` or `hud_panel_type`, and none of its entries applies.

| Code | Message |
|---|---|
| `hud_slot_type` | hud_slot must be a list of tables. |
| `hud_slot_missing` | hud_slot {i} is missing the field "name". |
| `hud_slot_unknown` | hud_slot {i} name "{v}" is not a HUD slot. |
| `hud_slot_value` | hud_slot {i} {f} is not valid. |
| `hud_slot_duplicate` | hud_slot {i} name "{v}" is already used by an earlier entry. |
| `hud_panel_type` | hud_panel must be a list of tables. |
| `hud_panel_missing` | hud_panel {i} is missing the field "{f}". |
| `hud_panel_name` | hud_panel {i} name "{v}" is not valid: use lowercase letters, digits or "_" (at most 32), and not the name of a HUD slot. |
| `hud_panel_value` | hud_panel {i} {f} is not valid. |
| `hud_panel_duplicate` | hud_panel {i} name "{v}" is already used by an earlier entry. |
| `hud_panel_count` | hud_panel {i} would be more than the 16 panels a pack may have. |

`{i}` is the entry's place in its list, from 1, `{f}` the field, and `{v}`
the name. A field is named as the table names it, so a `place` whose
`anchor` is not valid is `place`. A `name` that is not text is
`hud_slot_value` or `hud_panel_value`. `where` is `hud_slot` or `hud_panel`
for the two `_type` codes, `hud_panel.{i}` for `hud_panel_count`, and
`hud_slot.{i}.{f}` or `hud_panel.{i}.{f}` otherwise, with `{f}` `name` for
the `_unknown`, `_name` and `_duplicate` codes.

### Look

Since 0.5.0. A pack can declare its **look**: the knobs a zone's staff, an
arena's owner and, for readability, a player may turn to restyle it without a
new version. The knobs are **look settings**, `[[setting]]`, and the art,
sound and font they switch between are **variants**, `[[variant]]`: folders
of files the pack already carries. A change of look is a change of values,
never of files, so it reaches players live and costs no download.

```toml
[[variant]]
set = "banner"
id = "classic"
name = "Classic"
dir = "assets/banners/classic"
preview = "assets/banners/classic/preview.png"

[[variant]]
set = "banner"
id = "neon"
name = "Neon"
description = "Thin glowing lines."
dir = "assets/banners/neon"

[[setting]]
key = "team_colors"
type = "color"
name = "Team colours"
group = "Colours"
per_team = 4
player = true
default = ["#F5D04A", "#4AA8F5", "#E8503A", "#5BD49A"]

[[setting]]
key = "banner"
type = "variant"
from = "banner"
name = "Banner style"
group = "Banners"

[[setting]]
key = "capture_text"
type = "text"
max = 32
tokens = ["team", "player"]
default = "{team} CAPTURES!"
name = "Capture text"
group = "Banners"
```

- **What a look can and cannot do.** A look setting is data that the client
  checks before the pack sees it. It chooses among what the pack's own code
  and files already draw and play; it runs nothing and adds no file. A pack's
  drawing stays bound by its [draw cost](lua-client-api.md#draw-cost) and its
  drawing calls whatever its look.
- **Where values come from.** This page defines the tables, their values and
  their text forms. How a zone stores a look's values for an arena and sends
  them to players is for the [pack settings](pack-settings.md) page; how a
  pack reads them, and a player's own overrides, is for the
  [client API](lua-client-api.md). Who among a zone's staff and an arena's
  owner may set which, for a pack a feature brings, is the feature's
  [`[owner]`](feature-bundle.md#owner).
- **A bad table does not make the pack invalid.** As with
  [layouts](#layouts), a `[[variant]]` that breaks a rule leaves the pack with
  no variants, and a `[[setting]]` that breaks one leaves it with no look
  settings: the pack runs on its own defaults. The two tables are checked
  separately, `[[variant]]` first, and the settings are checked against the
  variants that were loaded, none if `[[variant]]` was refused. Each table's
  first problem is reported as in [Validation messages](#validation-messages),
  with the codes below. A tool SHOULD show them to the pack's author.
  `validate_manifest` and `validate_archive` do not report them.
- **Types first.** Each table is checked first for its shape: a list of
  tables, and each field this page defines for it of the right type, text,
  `true or false`, a whole number or a table as the tables below say. A
  field of a type's own, `default` and the range keys, is checked with its
  setting. Then the list's length, then each entry in order, its fields in
  the order of the tables below. A field this page does not define is
  ignored.

#### Variants

| Field | Type | Rule |
|---|---|---|
| `set` | text | The set the variant belongs to: 1–24 of `a`–`z`, `0`–`9` and `_`, beginning with a letter. |
| `id` | text | 1–32 of `a`–`z`, `0`–`9`, `_`, `-`. No two variants of a set share one; two sets may. |
| `name` | text | 1–64 characters, shown to whoever picks a variant. |
| `description` | text | Optional, 1–280 characters. |
| `dir` | text | A [pack path](#paths) of a folder the archive has: at least one file's path begins with `dir` and `/`. |
| `preview` | text | Optional. The pack path of a `.png` file in the archive: a still of the variant, for the pages that let a zone pick one. |

- A pack offers 1–128 variants in at most 8 sets of at most 16. **A set's
  first variant is its default.**
- A variant's `dir` holds the files it changes, under the same names in every
  variant of its set. A file a variant lacks is the default variant's: the
  [client API](lua-client-api.md) resolves it so. A variant may so change
  only a few files.

| Code | Message |
|---|---|
| `variant_type` | variant must be a list of tables, each with the text fields set, id, name and dir. |
| `variant_count` | variant must list 1 to 128 variants. |
| `variant_missing` | variant {i} is missing the field "{f}". |
| `variant_set` | variant {i} set "{v}" is not valid: use lowercase letters, digits or "_", starting with a letter (at most 24). |
| `variant_sets` | variant {i} set "{v}" would be a ninth set: a pack has at most 8. |
| `variant_id` | variant {i} id "{v}" is not valid: use lowercase letters, digits, "_" or "-" (at most 32). |
| `variant_duplicate` | variant {i} id "{v}" is already used by an earlier variant of set "{s}". |
| `variant_set_full` | variant {i} would be the 17th variant of set "{v}": a set has at most 16. |
| `variant_length` | variant {i} {f} must be {lo} to {hi} characters long. |
| `variant_dir` | variant {i} dir "{v}" is not a folder of the pack. |
| `variant_preview` | variant {i} preview "{v}" is not a .png file of the pack. |

`{i}` is the variant's place in the list, from 1, and `{s}` its set. `where`
is `variant` for the first two codes and `variant.{i}.{f}` otherwise:
`variant.{i}.set` for `variant_sets`, and `variant.{i}.id` for
`variant_duplicate` and `variant_set_full`. A set is checked against the
limit of 8 when its first variant comes; a variant is checked against its
set's limit of 16 after its id.

#### Look settings

| Field | Type | Rule |
|---|---|---|
| `key` | text | 1–24 of `a`–`z`, `0`–`9` and `_`, beginning with a letter. No two settings share one. |
| `type` | text | One of the types below. |
| `name` | text | 1–64 characters, shown to whoever sets it. |
| `group` | text | Optional, 1–32 characters: the heading a page shows it under. |
| `help` | text | Optional, 1–200 characters. |
| `player` | `true or false` | Optional, default `false`. `true` lets a player override the value for themself, for readability; only on a `color`, `bool`, `scale` or `volume` setting. |
| `per_team` | whole number | Optional, 1–8, only on a `color`, `bool`, `int` or `number` setting: the value is that many values, one per team. |
| | | The type's range keys, below, in the order the table gives them. |
| `default` | the type's | The value when nothing sets it. Required for `color`, `text`, `int`, `number` and `anchor`. |
| `show_if` | table | Optional, `{ key, equals }`: show the setting only while another one has a value. |

A pack has 1–32 look settings.

| Type | Value | Range keys | Default when absent |
|---|---|---|---|
| `color` | `"#RRGGBB"` or `"#RRGGBBAA"`, hexadecimal in either case; read upper-case | `palette`: 1–32 distinct colours, the only ones allowed | required |
| `text` | text of at most `max` bytes of UTF-8, no control character (U+0000–U+001F, U+007F–U+009F), and no `{` or `}` but in one of its tokens | `max`: 1–64, default 32; `tokens`: some of `team`, `player`, `score`, no repeats, default none | required |
| `int` | a whole number from `min` to `max`, a whole number of `step`s above `min` | `min`, `max`: whole numbers from −2147483648 to 2147483647, the defaults; `step`: at least 1, default 1; `unit`: 1–16 bytes | required |
| `number` | a number from `min` to `max`, with at most 6 digits after the point | `min`, `max`: at most a billion either way, with at most 6 digits after the point, default ±1000000000; `step`: above 0, with at most 6 digits after the point, a hint for the control only; `unit`: 1–16 bytes | required |
| `bool` | `true` or `false` | | `false` |
| `choice` | the id of one of `choices` | `choices`, required: 1–16 tables `{ id, name }`, the id as a variant's, the name 1–64 characters, no id twice | the first choice |
| `variant` | the id of a variant of set `from` | `from`, required: a set the pack's `[[variant]]` has | the set's first variant |
| `anchor` | a table `{ anchor, dx, dy }`: `anchor` one of `tl`, `tc`, `tr`, `ml`, `mc`, `mr`, `bl`, `bc`, `br` (top, middle or bottom; left, centre or right), `dx` and `dy` whole numbers from −200 to 200 in [HUD units](lua-client-api.md#units), each default 0 | | required |
| `scale` | a number from `min` to `max`, with at most 2 digits after the point | `min`, `max`: 0.5–2.0, each with at most 2 digits after the point, default 0.5 and 2.0 | `1.0` |
| `volume` | a whole number from 0 to 100 | | `100` |

- `min` is at most `max`. A range key's own value breaks a rule as
  `setting_range`, a missing `choices` or `from` is `setting_missing`, and a
  `from` that names no set the pack has is `setting_from`.
- **A `per_team` setting's value** is a list of `per_team` values, the first
  for team 0. Its `default` is either one value, for every team, or a list of
  exactly `per_team` values. A team above the last uses the last value.
- **A default** is checked as a value of its setting: within its range keys,
  in the palette, one of the choices, a variant of its set. The default of a
  `scale` without one, 1.0, must be within its `min` and `max`.
- **`show_if`** is checked after every setting has been: its `key` names
  another setting, a `bool`, `choice` or `variant` that is not `per_team`, and
  its `equals` is a value of that setting. It may name a later setting. A
  page that shows the settings hides this one while the other's value is not
  `equals`; the value still applies.
- **The player's overrides are for readability only**: colour-blind team
  colours, a larger or smaller element, a quieter sound, an effect turned
  off. A player never picks another variant or writes another text.
- **Room.** A look setting's value is at most 135 bytes in its
  [text form](#look-values) (a `per_team` `number` of 8 teams), and its
  store key, `look.` and its `key`, at most 29. So a whole look fits in 32
  keys and 5248 bytes of a pack's settings store, beside a feature's pack
  choices, within the store's [limits](pack-settings.md#limits).

| Code | Message |
|---|---|
| `setting_type` | setting must be a list of tables, each with the text fields key, type and name. |
| `setting_count` | setting must list 1 to 32 settings. |
| `setting_missing` | setting {i} is missing the field "{f}". |
| `setting_key` | setting {i} key "{v}" is not valid: use lowercase letters, digits or "_", starting with a letter (at most 24). |
| `setting_duplicate` | setting {i} key "{v}" is already used by an earlier setting. |
| `setting_kind` | setting {i} type "{v}" is not a setting type. |
| `setting_length` | setting {i} {f} must be {lo} to {hi} characters long. |
| `setting_player` | setting {i} player may be true only on a color, bool, scale or volume setting. |
| `setting_per_team` | setting {i} per_team must be a whole number from 1 to 8, on a color, bool, int or number setting. |
| `setting_range` | setting {i} {f} is not valid for a {t} setting. |
| `setting_from` | setting {i} from "{v}" names no variant set of the pack. |
| `setting_default` | setting {i} default is not a valid value for it. |
| `setting_show_if` | setting {i} show_if must name another setting that is a bool, choice or variant, and one of its values. |

`{i}` is the setting's place in the list, from 1, and `{t}` its type. `where`
is `setting` for the first two codes and `setting.{i}.{f}` otherwise, `{f}`
being the field: `setting.{i}.key` for `setting_duplicate`,
`setting.{i}.type` for `setting_kind`, `setting.{i}.palette` (or the range
key) for `setting_range`.

#### Look values

A look setting's value travels as text, the **text form**, in the pack
settings store's `look.` keys:

| Type | Text form |
|---|---|
| `color` | `#` and 6 or 8 hexadecimal digits, either case. |
| `text` | The text itself. |
| `int`, `volume` | An optional `-` and decimal digits, no leading zero (`0` alone is zero). |
| `number` | As an int, then optionally `.` and 1–6 digits. At most 16 bytes. No exponent, no `+`. |
| `scale` | Decimal digits, then optionally `.` and 1–2 digits. |
| `bool` | `1` or `0`. |
| `choice`, `variant` | The id. |
| `anchor` | The anchor, or the anchor, `,`, `dx`, `,`, `dy`: `br` or `br,-16,8`. |

A `per_team` value is its values' text forms in team order, separated by
`;`, exactly `per_team` of them. No spaces anywhere. Text that is not a
setting's text form, or whose value breaks the setting's rules, is not a
value of it, and a reader uses the setting's default instead. A writer
writes colours upper-case, an anchor alone when both offsets are 0, and a
number with no trailing zeros after the point.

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

### HUD styles

Since 0.13.0. A pack with `hud_style = true` is a [HUD
style](lua-client-api.md#hud-styles): a pack the player picks to draw their
whole HUD, which runs the HUD part of the client API only.

- **A style is always optional.** A zone that lists one under `Required` is
  treated as listing it under `Optional`, as for a [cosmetic
  pack](#cosmetic-packs).
- **A style runs only as the player's style.** A client runs at most one,
  the one the player picked for that zone, with the HUD part of the API
  only. A style that is not picked does not run. The style's `[[hud_slot]]`
  requests rank as a style's, third in the [owner
  order](lua-client-api.md#who-owns-a-slot).
- **Where a style may run.** A style the zone offers always may. A personal
  style runs only when [personal packs](#personal-packs) let it load, under
  the scope `all` or `hud_style`, and then, in an arena, only while the
  zone's [`HUD_POLICY`](extension-packet.md#hud_policy-s2c-0x1e) allows
  personal styles there, or the arena brought no `HUD_POLICY`.
- **A style replaces only HUD sheets.** Its [stock sheets](#stock-sheets)
  entries for any other sheet are `sheet_style`.

Unlike `cosmetic`, the flag is enforced: the client gives a style the HUD
part of the API only, so a pack that says it is a style can do no more than
one. A client that does not know the field ignores it, as any unknown
field, and offers no `hud_style` scope, so it never runs a personal pack
under that scope.

### Stock sheets

Since 0.11.0. A pack can replace the game's standard images, the **stock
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

Since 0.13.0, the **HUD sheets** too, these seven:

| Sheet | Width × height | Sheet | Width × height |
|---|---|---|---|
| `hlthbar` | 232 × 28 | `led` | 70 × 10 |
| `engyfont` | 160 × 24 | `radarh` | 75 × 7 |
| `icons` | 234 × 144 | `radarv` | 7 × 62 |
| `icondoor` | 132 × 26 | | |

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
| `sheet_style` | stock_sheets.{k} is not a HUD sheet, and a HUD style replaces only HUD sheets. |

`{k}` is the key and `{v}` the value. A `stock_sheets` that is not a table
is `sheet_type` and replaces nothing. Each entry is checked in this order,
and the first rule it breaks is reported: that the value is text
(`sheet_type`, and then only that entry is ignored), then the key, then the
path (as under [Paths](#paths), with one of the three extensions), then
that the file is in `[files]`, then that it is an image of the sheet's
size, and, for a [HUD style](#hud-styles), that the sheet is a HUD sheet.
An image that does not decode is `sheet_size`. An image the client refuses
under [Image limits](#image-limits) replaces nothing either, and the next
source that replaces the sheet is drawn, as for an entry that is ignored.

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

1. the player's [HUD style](#hud-styles), while it runs (since 0.13.0);
2. a running personal pack, the first in the byte order of entry names, as
   [`personal_packs`](#operations) orders them;
3. a running pack the zone offered, the first in `CAPS_ACK` order;
4. the zone's level files;
5. the stock sheet.

The player's choice wins on their own screen. The style is the player's
pick for the whole HUD, so it comes first. A personal pack runs only
because the player added it, and a zone's pack runs either because the zone
requires it or because the player chose to run an optional one, so each
comes before the level files the zone gives everyone. Otherwise a cosmetic
pack the player turned on would do nothing in any zone whose level files
replace the same sheet. The zone keeps control through what it offers and
whether it grants `personal_packs`. The price is that a player may
restyle, for themselves, a sheet the zone's level files changed on purpose;
a narrower scope for personal packs is the way for a zone to allow some
replacements and not others.

**Ships.** `ships` holds all eight ships, one 144-pixel band each from
`ship1` down, and `ship1` … `ship8` hold one ship each. For ship *n* a
client draws from the first source in the order above that replaces
`ship`*n* or `ships`, and from `ship`*n* when that source replaces both.
Where [ship visuals](ship-visual.md#drawing-a-skin) say to draw the stock
sprite, a client draws the ship's replacement, if one applies. A
replacement has no roll image, since the stock roll files match only the
stock art, so a ship drawn from one is drawn level.

A replacement from a [cosmetic pack](#cosmetic-packs) is drawn only while
"Show cosmetics" is on. A pack whose only purpose is to replace stock sheets
SHOULD set `cosmetic = true`, so that the player can see the plain game.

The client checks three rules here itself, because the `stock_sheets`
operation takes image sizes as given and models no drawing, so its result
does not show them: falling through to the next source when the client
refuses an image under [Image limits](#image-limits), drawing a replaced ship
level with no roll image, and drawing a cosmetic pack's replacements only
while "Show cosmetics" is on.

### Compatibility gates

After every field is valid, two checks compare the pack with the client:

- `api_version` greater than the script API the client implements is
  `api_unsupported`.
- `min_ext_protocol` greater than the extension protocol the client implements
  is `protocol_unsupported`.

A client MUST refuse such a pack and say why in its pack list or error overlay.

**The server applies both gates too.** No message lets a client tell the zone
that a pack failed, but the server has both numbers: the `api_version` and
`ext_protocol` the client reports in
[`CAPS`](extension-packet.md#caps-c2s-0x01), and each pack's manifest. A
required pack whose `api_version` is greater than the client's `api_version`,
or whose `min_ext_protocol` is greater than its `ext_protocol`, counts as a
pack the client does not hold, whether or not it holds it or was sent it, so
the server refuses that client the arena as [Compatibility](#compatibility)
says. A server SHOULD NOT send such a pack: to a `PACK_WANT` for one it
answers `PACK_UNAVAILABLE` with reason 2 (refused), so the client still gets
an answer, as [Download and cache](#download-and-cache) step 3 asks, and stops
waiting for it.

**An optional pack that fails either gate** gets the same answer. The
server SHOULD NOT send it, and to a `PACK_WANT` for one it answers
`PACK_UNAVAILABLE` with reason 2 (refused). The failure has no effect on
arena entry, as for any optional pack the client does not hold: the client
enters the arena without that pack.

**A pack that fails a gate is still listed.** The server lists it in the
pack lists it sends that client
([`CAPS_ACK`](extension-packet.md#caps_ack-s2c-0x02),
[`PACK_LIST`](extension-packet.md#pack_list-s2c-0x17) and
[`PACK_LIST_ADD`](extension-packet.md#pack_list_add-s2c-0x1b)) as it would
for a client that passes the gates; it MUST NOT leave it out because of the
gates. The client learns a pack's hash from the list, so it needs the pack
listed to ask for it and get the answer above, and the listing lets the
client tell the player which pack it could not get.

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
| `invalid_pack_id` | {f} "{v}" is not a valid pack id: use lowercase letters, digits, ".", "_" or "-" (at most 64). The id must not start with ".". |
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

**A size to aim for** (since 0.5.0). A pack that an arena requires, or that
draws a game mode's HUD, SHOULD be at most **2.5 MiB** (2 621 440 bytes), so
that it downloads in a few seconds while a player enters the arena. Ogg Vorbis keeps sounds small. A tool that builds or lists
packs SHOULD warn about one over it.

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

### Image limits

Since 0.5.0, a client bounds the images a pack loads, in `assets/`:

| Limit | Value |
|---|---|
| One image except a ship sheet or roll image | 2048 × 2048 pixels |
| A pack's decoded images held at once | 64 MiB (67 108 864 bytes) as RGBA |

A client MUST read an image's width and height from its header before
decoding it. It MUST refuse an image if either side exceeds 2048 pixels,
except when loading it as a [ship sheet](ship-visual.md#ship-sheets) or
[roll image](ship-visual.md#roll-images). Those uses follow the dimensions
in ship-visual. Loading the same file for any other use gets no exception.

For every image, including sheets and rolls, the client MUST refuse the
load before decoding if adding `width × height × 4` bytes to the pack's
decoded images held at once would exceed 64 MiB. A refused image draws
nothing, and a client SHOULD tell the pack's author once.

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
for tools and reproducible builds; [signatures](#signatures) cover the archive
hash, not this one.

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
`cosmetic = true` or `hud_style = true` is offered as optional
([cosmetic packs](#cosmetic-packs), [HUD styles](#hud-styles)).

## Download and cache

1. After `CAPS_ACK`, the client knows each pack's id, version, archive hash and
   whether it is required, and, where the zone sent one, its
   [signature](#signatures).
2. For each pack it lacks in its cache, the client sends `PACK_WANT` with the
   hash. It SHOULD fetch required packs first. It MUST NOT send a second
   `PACK_WANT` for the same hash in the same session
   ([a `PACK_WANT` with no answer](extension-packet.md#a-pack_want-with-no-answer)),
   except the one fallback request after a failed mirror fetch (step 3).
3. The server SHOULD answer every `PACK_WANT`, with `PACK_BLOB` in a sized
   transfer or with `PACK_UNAVAILABLE`. It MUST only serve hashes it offered to
   that client. A client MAY give up on a request that gets no answer, under
   the rule linked above. Since 0.19.0, a server that granted `pack_http`
   MAY answer instead with
   [`PACK_LOCATION`](extension-packet.md#pack_location-s2c-0x22): the
   client fetches the archive from that mirror over HTTPS, and if the fetch
   fails in any way, it asks the server once more for the archive itself,
   which the server answers with `PACK_BLOB` or `PACK_UNAVAILABLE`. The
   player can turn mirror fetching off.
   - The client gives up on a mirror fetch still unfinished **120 seconds**
     after `PACK_LOCATION` arrived, and falls back. It MAY also give up on a
     fetch that has stopped making progress, which it SHOULD NOT do in less
     than 30 seconds with no bytes arriving. Each fetch's limit runs from its
     own `PACK_LOCATION`, so a client fetches several at once in parallel, or
     asks for them one at a time.
   - Once the archive passes the checks in step 4, the client sends
     [`PACK_HAVE`](extension-packet.md#pack_have-c2s-0x23). The server counts
     a mirrored pack as held, for a required pack's arena, only after
     `PACK_HAVE` or once it has sent `PACK_BLOB` after the fallback request.
   - While it holds arena entry for that pack, the server restarts its wait
     when it sends `PACK_LOCATION`, and waits at least **150 seconds** for
     `PACK_HAVE` or the fallback request before it refuses entry.
4. The client checks that the SHA-256 of the received archive equals the hash,
   runs the [archive checks](#archive-checks), and only then stores and loads
   it.

**Cache.** Archives are stored by archive hash, one file per hash, for
example `<cache dir>/packs/<sha256 hex>.zip`. A pack whose hash is already
cached is not downloaded again, on reconnect or from another zone. A new
version or a changed archive has a new hash and is downloaded. A client MUST
check the hash again when it reads an archive from the cache and treat a
mismatch as a miss. It SHOULD bound the cache, least recently used first, and
SHOULD give it at least 256 MiB, in a browser as natively, so that the packs
of the zones a player visits stay cached between visits.

**Failures.** A hash mismatch, a failed archive check, `PACK_UNAVAILABLE`, a
`PACK_WANT` the client gave up on ([no answer](extension-packet.md#a-pack_want-with-no-answer)),
or a refused compatibility gate leaves that pack **inactive**: it is not loaded,
and the player keeps flying. The client discards the bad archive, tells the
player which pack failed and why (the message above, where there is one), and
does not request the same hash again in that session. If the pack was required,
the server keeps the player out of that arena, as [Compatibility](#compatibility)
says.

## Signatures

Since 0.15.0. A publisher signs a pack with an Ed25519 key
([RFC 8032](https://www.rfc-editor.org/rfc/rfc8032)), so a client can tell a
pack from a publisher it trusts from one anyone could have built. The signature
covers the pack's [identity](#pack-identity), its archive hash, so a pack is
trusted on its own bytes, whichever zone served it and however it was stored.
The signature is **detached**: a small text file published beside the archive,
named `<pack_id>-<version>.pack.sig`, so signing never changes the archive or
its hash.

### Signature file

The file is UTF-8, at most 512 bytes, and is exactly these three lines, each
ending in a line feed, with nothing before, between or after them:

```
pack-signature 1
key <public key>
sig <signature>
```

`<public key>` is the publisher's 32-byte Ed25519 public key and
`<signature>` the 64-byte signature, both in lower-case hex (64 and 128
digits). Anything else is `bad_signature_file`. The format is the [feature
bundle's](feature-bundle.md#signature-file) with its own first line.

### What is signed

The signed message is the UTF-8 bytes of

```
pack/1 sign\n<archive sha256>\n
```

where `<archive sha256>` is the pack's archive hash in 64 lower-case hex
digits. Signing the hash rather than the contents means the signature can
be checked without reading anything in the archive; [Checking a signed
entry](#checking-a-signed-entry) gives the order in which problems are
reported. The `pack/1` prefix keeps
a pack signature and a [feature bundle
signature](feature-bundle.md#what-is-signed) apart: a publisher who signs a
bundle and the pack inside it with one key makes two signatures over two
different messages, and neither verifies as the other.

### Verifying

A checker holds a list of **trusted keys**, each a 32-byte public key. It
verifies a signature in this order, stopping at the first problem:

1. The file follows [Signature file](#signature-file): `bad_signature_file`.
2. Its `key` is one of the trusted keys, compared as bytes (a list of
   trusted keys may write their hex in either case): `untrusted_key`.
3. The signature verifies for that key over [the message](#what-is-signed),
   by RFC 8032 section 5.1.7, with `S` less than the group order and the
   equation checked without the cofactor (`[S]B = R + [k]A`):
   `bad_signature`.

| Code | Message |
|---|---|
| `bad_signature_file` | The signature file is not a pack signature. |
| `untrusted_key` | The pack is signed with a key that is not trusted here. |
| `bad_signature` | The signature does not match the pack. |

These problems report `where` as `null`.

### Where a signature travels

- **Publisher.** The publisher writes `<pack_id>-<version>.pack.sig` with the
  key it signs its feature bundles with, or another, and publishes it beside
  the pack or the bundle that carries it, or, since feature-bundle 0.13.0,
  inside that bundle, beside the pack ([The pack's
  signature](feature-bundle.md#the-packs-signature)).
- **Zone.** A zone that holds a pack signature file beside an archive it
  serves (`<pack_id>-<version>.pack.sig` beside `<pack_id>-<version>.zip`, see
  [Zone declaration](#zone-declaration)) MAY send it with the pack's entry, to
  a client granted [`pack_signatures`](extension-packet.md#signed-pack-entries),
  as the file's key and signature. A zone SHOULD verify the signature against
  the archive's hash, with the key it carries as the one trusted key, when
  it loads the arena, and send none that fails. A zone that installs a
  feature bundle carrying the pack's signature holds it, when it verifies,
  as such a file, as [The pack's
  signature](feature-bundle.md#the-packs-signature) says.
- **Client.** A signed entry's key and signature are the file's, as bytes. A
  client that wants to know whether a pack is signed by a key it trusts runs
  [Verifying](#verifying) on them, with the archive hash from the entry and
  its own trusted keys, before it relies on the answer. It does not trust a
  signature because the zone sent it. A signature that fails is the same as
  none.

A client MUST NOT treat a pack as signed unless all of these hold:

1. The signature verifies, by [Verifying](#verifying), against the client's
   own trusted keys. The trusted keys MUST NOT come from the zone: not from a
   signed entry, a setting, a pack or anything else the zone sends. A key
   that only the zone vouches for proves nothing.
2. The verdict is for archive bytes whose SHA-256 the client computed itself
   and found equal to the entry's hash: an archive it received in `PACK_BLOB`
   or read from its cache, checked as [Download and cache](#download-and-cache)
   says. A verdict on a hash says nothing about bytes the client did not
   hash.
3. The archive passes the [archive checks](#archive-checks), and its
   manifest's `pack_id` and `version` equal the entry's id and version. The
   signature covers the bytes, not the label the zone put on them, so a pack
   offered under another pack's name or version is not signed.

### Checking a signed entry

Since 0.16.0. The three conditions above, checked for one signed entry, as a
client checks them before it treats the pack as signed. In this order,
stopping at the first problem:

1. The SHA-256 of the archive bytes the client holds equals the entry's
   hash: `entry_hash_mismatch`.
2. The archive passes the [archive checks](#archive-checks), each with its
   own code.
3. The manifest's `pack_id` and `version` equal the entry's id and version:
   `entry_mismatch`.
4. The entry's key and signature pass [Verifying](#verifying) against the
   client's own trusted keys, from its step 2, since a signed entry's key
   and signature always have the file's form: `untrusted_key` or
   `bad_signature`.

| Code | Message |
|---|---|
| `entry_hash_mismatch` | The archive is not the one the entry names. |
| `entry_mismatch` | The archive's manifest names another pack or version than the entry. |

These two, like the signature codes, report `where` as `null`; an archive
check reports its own.

Which keys to trust, and what to do with an unsigned pack, is the client's
choice. A client MAY let the player choose to run only the scripts of packs
signed by a trusted key; the pack's other files still load. The zone is told
nothing of that choice.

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
| `0x02` | `hud_style` | Since 0.13.0: only personal packs with `hud_style = true` may run, as [HUD styles](#hud-styles). |

Ids `0x03`–`0xFF` are reserved for narrower scopes in later versions (for
example, packs that only change how things look). A server MUST NOT grant a
scope broader than its operator allows. A client offers only scopes it can
enforce, so a scope it does not know is never granted to it, and its
personal packs stay off: the setting fails closed.

A client offers `hud_style` only if it gives a style the HUD part of the
API only, as [HUD styles](#hud-styles) say. A zone that grants it lets each
player restyle their own HUD and nothing else: a style cannot reach the
zone or change the game's world.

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

**Their art** (since 0.18.0). A personal pack's art is used only where a page
says it may. A running pack's stock sheets and lighting change only what its
player sees; a banner the player takes from one becomes their own banner:

- **Stock sheets:** its replacements are drawn as [Stock sheets](#stock-sheets)
  orders them, ahead of the zone's packs.
- **Lighting:** its `[lighting]` table lights the world for its player, ahead
  of the zone's packs ([lighting](lighting.md#when-lighting-is-on)). A HUD
  style never lights the world.
- **Ship sheets:** not used. A client MUST NOT load a personal pack's
  `[[ship_sheet]]` tables. A ship sheet is drawn for a player when the zone's
  [`SHIP_VISUAL`](ship-visual.md#visual-state) names it by the pack's
  `pack_idx`, which a personal pack does not have, and a skin is how a ship
  looks to everyone. For their own view of a ship, a personal pack replaces
  `ship1`…`ship8` as a [stock sheet](#stock-sheets).
- **Banners:** never worn as a pack's banner. A client MUST NOT offer a
  personal pack's `[[banner]]` tables as ready-made banners, which are
  granted from a banner pack the zone serves
  ([banners](banners.md#banner-packs)). A client MAY let the player take one
  as the frames of their own sequence
  ([banners](banners.md#a-players-own-sequence-from-a-personal-pack)); it is
  then the player's own banner, which every player sees, as the classic banner
  always was, under the limits of any own sequence.

Apart from that own banner, which the player sets on purpose, a personal pack
never changes what another player sees. A zone that wants its own lighting
kept grants `hud_style` only, which lets a player restyle their own HUD and
nothing else, or grants nothing.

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

- **`check_image`** — input `{ "use", "width", "height", "held_bytes" }`.
  For `other`, `ship_sheet` or `roll_asset`, given header dimensions and
  decoded bytes already held for the pack, return `{ "allowed" }`, true
  if the [image limits](#image-limits) permit the load. Ship dimensions
  are checked separately by `load_sheets`.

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
- **`verify_pack_signature`** — input `{ "archive_file", "signature",
  "keys" }`: the pack archive, the signature file's text, and the trusted
  keys in hex, upper or lower case. Result `{ "valid": true, "key" }`, the key
  that signed it in lower-case hex, or `{ "valid": false, "code", "where",
  "message" }` with a [signature](#verifying) code. Like validation, it never
  fails as an operation.
- **`check_signed_entry`** — since 0.16.0, input `{ "entry",
  "archive_file", "keys" }`: a signed pack entry as extension-packet's
  `decode` gives it, of which only `{ "id", "version", "sha256_hex",
  "signature": { "key_hex", "sig_hex" } }` is read; the archive the client
  holds for it; and the client's trusted keys in hex, upper or lower case.
  Result `{ "signed": true, "key" }`, the key that signed it in lower-case
  hex, or `{ "signed": false, "code", "where", "message" }` by [Checking a
  signed entry](#checking-a-signed-entry). Like validation, it never fails
  as an operation.
- **`parse_packs_setting`** — input `{ "required", "optional" }`, the two
  setting values as text. Result `{ "valid": true, "required": [...],
  "optional": [...] }` with entries `{ "pack_id", "version" }` in order, or the
  invalid shape.

- **`personal_packs`** — input `{ "zone", "granted", "zone_packs",
  "personal" }`. `zone` is `false` offline and `true` in a zone. `granted`
  is the granted scope name (`"all"` or `"hud_style"`) or `null` when
  nothing was granted. `zone_packs` lists the `pack_id`s the zone's
  `CAPS_ACK` offered, and `personal` lists the personal packs that passed
  their checks as `{ "name", "pack_id", "hud_style"? }` (`name` is the
  folder entry's name, and `hud_style` the manifest's, default `false`), in
  any order. Result `{ "run": [name, ...], "off": { name: reason } }`.
  `run` is in the byte order of names, and every input name appears in
  exactly one of the two. Each reason is `zone_off` (in a zone without a
  grant), `not_style` (in a zone that granted `hud_style`, a pack that is
  not a style), `zone_pack` (the zone offers a pack with that id) or
  `duplicate` (an earlier entry has that id). When more than one applies,
  the first in that order is given. A style in `run` may run; whether it
  does is the player's pick and `HUD_POLICY`'s, as [HUD
  styles](#hud-styles) say.

- **`load_layouts`** — input `{ "layout" }`: the manifest's `layout` value
  as JSON (a list of objects for `[[layout]]`), or `null` for a manifest
  without one. Result `{ "layouts": [ { "id", "name", "description" } ],
  "problem": null }` in the manifest's order, or `{ "layouts": [], "problem":
  { "code", "where", "message" } }` when the table breaks a rule. A manifest
  without `layout` gives no layouts and no problem.
- **`load_hud`** — input `{ "hud_slot", "hud_panel" }`: the manifest's
  `hud_slot` and `hud_panel` values as JSON (lists of objects for
  `[[hud_slot]]` and `[[hud_panel]]`), each `null` for a manifest without
  one. Result `{ "slots", "panels", "problems" }`:
  - `slots`: the entries that apply, in the manifest's order, each `{
    "name", "draw", "place", "size", "row" }`: `place` is `{ "anchor",
    "dx", "dy" }` or `null` when absent, `size` has only the fields the
    slot has, with the values as written (the client keeps them in range
    when it applies the request, which `hud_slots` models), and `row` is
    `false` unless the slot is `items` or `weapons`;
  - `panels`: likewise, each `{ "name", "w", "h", "min_w", "min_h",
    "max_w", "max_h", "place", "frame" }`, with the defaults filled in;
  - `problems`: `{ "code", "where", "message" }` for each entry skipped,
    `hud_slot`'s in order, then `hud_panel`'s.
- **`load_look`** — input `{ "variant", "setting", "files" }`: the
  manifest's `variant` and `setting` values as JSON (lists of objects for
  `[[variant]]` and `[[setting]]`), each `null` for a manifest without one,
  and `files`, the archive's file paths. Result `{ "variants", "settings",
  "problems" }`:
  - `variants`: `{ "set", "id", "name", "description", "dir", "preview" }`
    in the manifest's order, `description` and `preview` `null` when absent;
  - `settings`: `{ "key", "type", "name", "group", "help", "player",
    "per_team", "default", "show_if" }` in the manifest's order, with the
    type's range keys: `palette` for `color` (`null` when absent); `max` and
    `tokens` for `text`; `min`, `max`, `step` and `unit` for `int` and
    `number`; `choices` for `choice`; `from` for `variant`; `min` and `max`
    for `scale`. Absent optional fields are `null`, `player` is `false`, and
    range keys and `default` take the defaults the tables above give.
    Colours are upper-case, an anchor has `dx` and `dy`, and a `per_team`
    default is a list of `per_team` values;
  - `problems`: `{ "code", "where", "message" }` for `[[variant]]`'s first
    problem, then for `[[setting]]`'s, none, one or both. A table with a
    problem gives an empty list.
- **`read_look_value`** — input `{ "setting", "variants", "text" }`: a
  setting as `load_look` gives it, the pack's variants as `load_look` gives
  them, and a text. Result `{ "value" }`: the value as `load_look` gives a
  default, or `null` when the text is not a [value](#look-values) of the
  setting.

- **`stock_sheets`** — input `{ "zone_files", "zone_packs", "personal",
  "style"? }`. `zone_files` lists the stock sheets the zone's level files
  replace. `zone_packs` lists the packs the zone's `CAPS_ACK` offered that
  run, in `CAPS_ACK` order, and `personal` the personal packs that run (as
  `personal_packs` decides), in any order. `style` is the player's [HUD
  style](#hud-styles) while it runs, or `null` or absent; it is not listed
  again in the other two. Each pack is `{ "source", "stock_sheets",
  "images" }`: `source` is its `pack_id` for a zone pack, and for the style
  when the zone offered it, and its entry name for a personal pack,
  `stock_sheets` is the manifest's value as JSON or `null` without one, and
  `images` maps each path in `[files]` to its `{ "width", "height" }`, or
  to `null` when it is not an image that decodes. Result `{ "sheets": {
  sheet: { "from", "source", "path" } }, "ship_art": { "ship1" … "ship8": {
  "sheet", "from", "source", "path" } }, "ignored": [ { "source", "sheet",
  "code", "message" } ] }`. `from` is `style`, `personal`, `zone_files` or
  `zone_pack`; for `zone_files`, `source` and `path` are `null`. A sheet
  nothing replaces is absent. `ship_art` says where each ship is drawn
  from, by the rule under [Ships](#stock-sheets): `sheet` is `ship`*n* or
  `ships`, and a ship that neither replaces is absent. `ignored` lists
  every entry that broke a rule, the style's first, then personal packs in
  the byte order of their names, then zone packs in order, each pack's
  entries in the byte order of their keys; `sheet` is `null` for a
  `sheet_type` of the whole table.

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
  memory-safe language. Images are bound by the [image
  limits](#image-limits).
- A player can always turn off cosmetic packs, so a zone cannot use one to
  force looks on players who do not want them.
- Layouts are names in a manifest, and the code that draws them is the
  pack's, checked like the rest of it. Picking a layout chooses among what
  the pack's author wrote; it carries no code or format of its own.
- A [HUD style](#hud-styles) runs with the HUD part of the client API only,
  whatever its pack holds, so a zone that grants the `hud_style` scope, or
  allows personal styles in `HUD_POLICY`, lets a player change only how
  their own HUD is drawn.
- A [signature](#signatures) says who published a pack, not that it is
  safe: a signed pack is checked and sandboxed like any other. It covers the
  archive hash, which covers every byte of the archive, so a signed pack
  cannot be changed and stay signed. A zone can send a signature but cannot
  make one: a client verifies it against keys it chose itself. Holding back
  an unsigned pack's scripts protects only the player who chose it, and only
  from scripts; the zone still decides what the arena does.
- A signature has no expiry and cannot be revoked. A zone can serve any pack
  a trusted key ever signed: an older version with a fault its publisher has
  since fixed, or a pack signed for another zone or another purpose. Running
  only signed packs' scripts therefore means running only scripts a trusted
  publisher once released, in any version and any combination the zone
  chooses, still inside the sandbox. It does not mean the latest version, or
  the one the publisher meant for this zone. A client that needs more pins
  versions or hashes itself; a publisher who must withdraw a pack withdraws
  the key that signed it, and clients stop trusting that key.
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
- A personal pack's [lighting](lighting.md#security-considerations) is drawn
  for its player only. It lights only sprites drawn on that player's screen,
  never one beyond its edge. Its emissive masks add no glow where the art
  beneath is exactly black or fully transparent, so a zone that wants art
  hidden from them draws it that way. An operator who wants their own
  lighting kept grants `hud_style` only, or nothing.
- A banner the player takes from a personal pack becomes their own sequence,
  which every player sees, as the classic banner always was. It passes the
  banner art rules and this page's checks first, and then the zone's limits
  on any own sequence ([banners](banners.md#a-players-own-sequence-from-a-personal-pack)).
  The zone sees only the frames, never the pack.

## Changes

- **0.19.1** — [Download and cache](#download-and-cache): giving up on a
  stalled mirror fetch is written as MAY, in the same terms as the rest of
  the fetch limits. No behaviour changes.
- **0.19.0** — [Download and cache](#download-and-cache): an archive may
  come from a mirror over HTTPS after
  [`PACK_LOCATION`](extension-packet.md#pack_location-s2c-0x22)
  (extension-packet 0.21.0), with one fallback request for `PACK_BLOB` when
  the fetch fails. It is checked as a `PACK_BLOB` is. The client gives up on
  a fetch after 120 seconds and says it holds the pack with `PACK_HAVE`; the
  server counts the pack for arena entry only then, waiting at least 150
  seconds after `PACK_LOCATION`.
- **0.18.0** — [Personal packs](#personal-packs) says what their art does.
  Their lighting applies for their player only, ahead of the zone's packs
  (lighting 0.2.0), as their stock sheets already did. Their ship sheets are not used
  (ship-visual 0.4.2), and their banners are never worn as a pack's
  banners, though the player may take one as the frames of their own
  sequence (banners 0.2.0). A zone that wants its own lighting kept grants
  `hud_style` only, or nothing. No vectors change here; lighting's
  `choose_lighting` has the new cases.
- **0.17.0** — A [`[[hud_slot]]`](#hud-slots-and-panels)'s `size` may give
  `scale` (lua-client-api 0.21.0) for every slot in the table that has no
  other size field: kept as given, like any size field, and kept within
  1–4 when the client applies the request. Vectors in `hud.json`.
- **0.16.1** — [Where a signature travels](#where-a-signature-travels)
  says that a publisher may put a pack's signature file inside the feature
  bundle that carries the pack, and that a zone installing such a bundle
  holds it as a file beside the archive when it verifies (feature-bundle
  0.13.0). No change to a pack, a client or the vectors.

- **0.16.0** — Adds [Checking a signed entry](#checking-a-signed-entry):
  the three conditions of
  [Where a signature travels](#where-a-signature-travels) for one signed
  entry, in order (the entry's hash against the archive, the
  archive checks, the manifest's `pack_id` and `version` against the entry,
  then Verifying), with the new codes `entry_hash_mismatch` and
  `entry_mismatch`, and a `check_signed_entry` operation with its vectors in
  `signed-entry.json`. A client that already applied the three conditions
  changes nothing. The 0.15.1 entry now names condition 3's archive checks.

- **0.15.1** — Tightens [Where a signature travels](#where-a-signature-travels):
  a client MUST NOT treat a pack as signed unless the signature verifies against
  trusted keys that MUST NOT come from the zone, for archive bytes whose hash
  the client computed itself, and when the archive passes the archive checks
  and its manifest's `pack_id` and `version` equal the entry's. Security
  considerations say that a signature has no expiry or revocation, and what
  that means for a player who runs only signed packs' scripts. The content
  hash no longer says it is for later signing. No wire or vector change.

- **0.15.0** — Adds [signatures](#signatures): a detached Ed25519 signature
  file `<pack_id>-<version>.pack.sig` over the message `pack/1 sign`, the
  pack's archive hash and a line feed. It is checked in the feature bundle's
  order with the codes `bad_signature_file`, `untrusted_key` and
  `bad_signature`, and has a new `verify_pack_signature` operation with its
  vectors. A zone MAY send a pack's signature with its entry to a client
  granted `pack_signatures` ([extension packet
  0.17.0](extension-packet.md#signed-pack-entries)), and a client MAY run only
  the scripts of packs signed by a key it trusts. Replaces the security note
  that signing was not in this version. The content hash is unchanged and
  still not used on the wire. No other operation or vector changes.

- **0.14.0** — [Compatibility gates](#compatibility-gates) now say that a
  server lists a pack that fails a client's gates in that client's `CAPS_ACK`,
  `PACK_LIST` and `PACK_LIST_ADD` like any other pack: it MUST NOT leave it
  out. A server that left such a pack out is now non-conformant. No change to
  the vectors.

- **0.13.0** — Adds the manifest side of the [HUD
  slots](lua-client-api.md#hud-slots-api-2) of lua-client-api 0.18.0. [HUD
  slots and panels](#hud-slots-and-panels): `[[hud_slot]]` and `[[hud_panel]]`
  tables, applied as `oss.hud_take` and `oss.hud_panel` calls before
  `on_load`, whatever the pack's `api_version`; each entry is checked on its
  own, and one that breaks a rule is skipped with a `hud_slot_*` or
  `hud_panel_*` code. [HUD styles](#hud-styles): the `hud_style` field; a
  style is always optional, runs only as the player's pick with the HUD part
  of the API, and replaces only HUD sheets (`sheet_style`). The personal-packs
  scope `0x02` `hud_style`, registered in [extension packet
  0.15.0](extension-packet.md#capabilities), loads only styles, and the zone's
  `HUD_POLICY` says whether a personal style runs in an arena. [Stock
  sheets](#stock-sheets) gain the HUD's seven sheets, and the running style
  comes first in the order. The `load_hud` operation is new, `personal_packs`
  takes the `hud_style` scope and gives `not_style`, and `stock_sheets` takes
  a `style`. **Consumers.** `validate_manifest` and `validate_archive` results
  now include `hud_style`. A harness MUST emit it. When comparing with results
  written before 0.13.0, which lack the member, a missing `hud_style` compares
  as `false`. Every earlier valid result gains `"hud_style": false`; no other
  earlier vector changes.

- **0.12.1** — [Compatibility gates](#compatibility-gates) now say what a
  server does with an optional pack that fails either gate: as for a required
  pack, it SHOULD NOT send it, and it answers a `PACK_WANT` for it with
  `PACK_UNAVAILABLE` reason 2; the failure has no effect on arena entry. This
  extends to optional packs what the page already asked for required ones, and
  a client sees the same result, an inactive pack. The wire format and the
  vectors are unchanged.

- **0.12.0** — Brings Download and cache in line with
  [extension packet 0.14.0](extension-packet.md#a-pack_want-with-no-answer):
  a client sends one `PACK_WANT` per hash per session (MUST NOT ask again; it
  was a SHOULD of one outstanding request). Sending a second `PACK_WANT` for
  the same hash in one session, even after the first was answered or failed,
  is now non-conformant; the server SHOULD answer every
  `PACK_WANT`, and a request the client gave up on is among the failures that
  leave a pack inactive. The wire format and the vectors are unchanged.

- **0.11.1** — Says a client checks three rules of [Stock sheets](#stock-sheets)
  itself, because the `stock_sheets` operation's result does not show them:
  falling through to the next source when the client refuses an image under
  [Image limits](#image-limits), drawing a replaced ship level with no roll
  image, and drawing a cosmetic pack's replacements only while "Show
  cosmetics" is on. No change to behaviour.
- **0.11.0** — Adds the optional `[stock_sheets]` manifest table and
  [stock sheets](#stock-sheets): a pack, a personal pack included, replaces
  the game's standard images on the screen of the player who runs it, at
  their exact sizes, with the `sheet_*` codes and the `stock_sheets`
  operation. A personal pack's replacements apply only where personal packs
  run. For each sheet a personal pack comes first, then the zone's packs,
  then its level files, so the player's choice wins on their own screen;
  `ship_art` says which of `ships` and `ship1` … `ship8` each ship is drawn
  from. An
  entry that breaks a rule is ignored and leaves the pack valid. Additive: a
  reader of 0.10 ignores the table, and `validate_manifest` and
  `validate_archive` results are unchanged.
- **0.10.0** — The server applies the compatibility gates itself, from the
  client's `CAPS` versions: a required pack the client can't run refuses
  entry whether or not it was sent, and a `PACK_WANT` for one is answered
  `PACK_UNAVAILABLE` with reason 2 instead of the pack.

- **0.9.0** — An `int` setting's `min` and `max` must lie in the 32-bit
  range, −2147483648 to 2147483647 (`setting_range` otherwise), so every
  value it reads fits the 11 bytes of room
  [pack-settings](pack-settings.md#zone-keys) keeps for an `int`. Readers
  that accepted wider bounds must refuse them.

- **0.8.0** — Says what the usual refusal is: the protocol has no message
  for it, so the server sends the player to another running arena that admits
  them, with a chat message saying why. When there is none, the server tells
  them why and disconnects them, instead of leaving them connected outside
  any arena, and a client should show the zone's last arena or server-error
  message.

- **0.7.0** — Adds `check_image`. Clients applying the 2048-pixel limit to
  all images must skip that limit for ship sheets and roll images. Clients
  bypassing image checks for either must read their headers before decoding
  and count both against the same 64 MiB as other images.

- **0.6.0** — Rejects a leading `.` in `pack_id` (`invalid_pack_id`),
  including `.` and `..`, so ids can be used as path components.

- **0.5.0** — Adds the optional `[[variant]]` and `[[setting]]` manifest
  tables and a pack's [look](#look): variants of its art, sound and fonts,
  and look settings of ten types (`color`, `text`, `int`, `number`, `bool`,
  `choice`, `variant`, `anchor`, `scale`, `volume`), per team where it makes
  sense, with a player's readability overrides, and the text form a value
  travels in. A bad table leaves the pack valid without it. Adds the
  `variant_*` and `setting_*` codes and the `load_look` and
  `read_look_value` operations. Makes [image limits](#image-limits)
  normative: 2048 × 2048 per image and 64 MiB of decoded images per pack, in
  place of 0.4's advice of 4096. Recommends at most 2.5 MiB for a required
  pack or a mode's HUD, and a cache of at least 256 MiB, in a browser too.
  Additive for manifests: a reader of 0.4 ignores the tables, and
  `validate_manifest` and `validate_archive` results are unchanged. A client
  that loaded images up to 4096 pixels now refuses those over 2048.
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
