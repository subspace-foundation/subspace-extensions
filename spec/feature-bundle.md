---
id: feature-bundle
title: Feature bundles
version: 0.13.3
status: draft
ops: [parse_feature, check_feature, resolve, migrate, verify_signature, pack_signature]
errors: []
---

# Feature bundles

A **feature** is something a zone owner adds to a zone as one unit: a shop,
kill streaks, a game mode, name effects. Most features have two halves, a
[server module](lua-server-api.md) that runs the rules and a
[client pack](pack-format.md) that shows them, and they only work together. A
**feature bundle** carries both halves as one archive with one version number,
says what the feature needs from the zone, and says what it may do there. This
page defines the archive, its manifest `feature.toml`, how a bundle is checked,
how its requirements are resolved against a zone, and how its settings move
from one version to the next.

Three parties implement it:

- a **publisher's tool** builds bundles and runs the checks before publishing;
- a **catalogue** (a website listing bundles) runs the checks, and resolves a
  bundle against each zone to show only what that zone can run, or why not;
- a **zone** runs the checks again on every bundle it is asked to install,
  refuses one whose requirements it cannot meet, and enforces what the bundle
  declares it may do.

How a zone is asked to install a bundle is on the [zone link](zone-link.md)
page, not here.

## Compatibility

A bundle changes nothing on the wire. Its pack is an ordinary pack: the zone
serves it and clients fetch, check and run it exactly as the
[pack format](pack-format.md) says, whether or not it came in a bundle, and a
client never sees `feature.toml`. Its module is an ordinary server module. A
zone that does not implement this page can still be given the two halves
separately, as before.

A pack inside a bundle can also be used on its own, and the same pack can be
inside several bundles.

A reader of an earlier version of this page refuses a [pack-only
bundle](#pack-only-bundles) with `no_server_half`. A site that offers one to a
zone can ask first with the zone link's `check_feature`, and explain that
answer as a server that is too old for pack-only features.

## Archive layout

A bundle is a zip archive, named `<id>-<version>.feature.zip` where a file
name is needed. Its root holds:

```
feature.toml                 required: the bundle's manifest
server/                      the module, when the bundle has one
  module.toml                required in server/: the module manifest
  main.lua                   required in server/: the module's main chunk
  scripts/                   optional: the module's other scripts (.lua)
  npcs/ loot/ quests/        since 0.9.0, in an NPC pack: its files (NPC packs)
  places.toml rewards.toml spawners.toml
pack/                        the pack, when the bundle has one
  <pack_id>-<version>.zip    exactly one file: an unchanged pack archive
  <pack_id>-<version>.pack.sig  since 0.13.0, optional: the pack's signature
README.md                    optional: shown by a catalogue
CHANGELOG.md                 optional: shown by a catalogue
media/                       optional: pictures shown by a catalogue
arena/                       since 0.9.0, optional, not in an NPC pack: map, level files
graphics/                    since 0.12.0, optional: stock pictures of graphics slots
```

Nothing else may appear at the root (`unexpected_path`), and nothing else may
appear in `server/` (`unexpected_path`). Directory entries in the zip are
allowed and ignored.

A bundle is one of three kinds, by what it holds:

- a **bundle with a module**: `server/`, with or without a pack;
- a **bundle with a native server half**: no module, and at least one
  native capability in [`[requires]`](#requires) `server`, which is its
  server half, built into the zone; with or without a pack;
- a **pack-only bundle** (since 0.3.0): a pack, no module, and an empty
  `[requires] server`. It is a client-only feature: a HUD, a sound set, a
  window. See [Pack-only bundles](#pack-only-bundles).

A bundle with no module, no pack and an empty `[requires] server` has nothing
to install (`no_server_half`).

### File types

| Where | Extensions |
|---|---|
| `server/` (`module.toml`, `main.lua`) and `server/scripts/` | `toml` (only `server/module.toml`), `lua` |
| `pack/` | `zip`; since 0.13.0 also a name ending `.pack.sig` |
| Directly in `server/npcs/` (since 0.9.0) | `toml`, each name ending `.npc.toml` |
| Directly in `server/loot/` (since 0.9.0) | `toml` |
| Directly in `server/quests/` (since 0.9.0) | `toml`, each name ending `.quest.toml` |
| `server/places.toml`, `server/rewards.toml`, `server/spawners.toml` (since 0.9.0) | `toml` |
| Directly in `arena/` (since 0.9.0) | `lvl`, `lvz` |
| Directly in `graphics/` (since 0.12.0) | `png`, `bmp` |
| `media/` | `png`, `jpg` |
| root | `toml` (only `feature.toml`), `md` (only `README.md` and `CHANGELOG.md`) |

Anything else is `file_type`.

### Paths

A **bundle path** follows the pack format's [path rules](pack-format.md#paths)
(relative, `/` between components, at most 128 bytes, each component lower-case
ASCII letters, digits, `.`, `_` and `-`, never `.` or `..`), with one
exception: the two root files `README.md` and `CHANGELOG.md` are spelled with
capitals. A path that breaks a rule is `unsafe_path`.

### Limits

| Limit | Value | Code |
|---|---|---|
| Archive size | 8 MiB (8 388 608 bytes) | `too_large` |
| Files | 512 | `too_many_files` |
| One script in `server/` | 256 KiB (262 144 bytes), declared size | `script_too_large` |
| The pack archive | 4 MiB (4 194 304 bytes), declared size | `file_too_large` |
| `feature.toml`, `server/module.toml` | 64 KiB (65 536 bytes) each, declared size | `file_too_large` |
| `README.md`, `CHANGELOG.md` | 64 KiB (65 536 bytes) each, declared size | `file_too_large` |
| One file in `media/` | 1 MiB (1 048 576 bytes), declared size | `file_too_large` |
| Files in `media/` | 16 | `too_many_files` |
| One NPC pack file in `server/` (since 0.9.0) | 64 KiB (65 536 bytes), declared size | `file_too_large` |
| A map in `arena/` (since 0.9.0) | 2 MiB (2 097 152 bytes), declared size | `file_too_large` |
| A level file in `arena/` (since 0.9.0) | 4 MiB (4 194 304 bytes), declared size | `file_too_large` |
| Files in `arena/` (since 0.9.0) | 16 | `too_many_files` |
| One file in `graphics/` (since 0.12.0) | 1 MiB (1 048 576 bytes), declared size | `file_too_large` |
| Files in `graphics/` (since 0.12.0) | 16 | `too_many_files` |
| Unpacked total | 16 MiB (16 777 216 bytes), declared sizes | `too_large_unpacked` |

The pack archive is held to the pack format's own 4 MiB limit, so a bundle
cannot carry a pack that could not be served on its own.

## Manifest fields

`feature.toml` is TOML 1.0, UTF-8. Lengths of text count Unicode characters,
not bytes. An example:

```toml
id = "example.beacon-run"
version = "0.2.0"
name = "Beacon run"
summary = "Carry the beacon through every gate before time runs out."
license = "MIT"
authors = ["Zone Team"]
module = "server/"
pack = { id = "example.beacon-hud", version = "0.2.0", sha256 = "…", cosmetic = false }

[requires]
server_api = ">=0.4"
client_api = ">=0.14"
server = ["ledger>=1"]
features = []

[uses]
ledger = { earn_per_player_hour = 500, items = ["gate-badge"], items_per_player_hour = 3 }
store = "module"
scope = ["arena"]

[migrate]
"0.2.0" = { rename = { RoundTime = "RoundSecs" }, drop = ["OldMode"] }
```

| Field | Required | Type | Rule |
|---|---|---|---|
| `id` | yes | text | 1–64 of `a`–`z`, `0`–`9`, `.`, `_`, `-`, as a pack id. Must not start with `.`. Unique per feature. An id that starts with `owner.` is reserved for what an arena's owner installs through the zone link ([owner pack ids](zone-link.md#owner-pack-ids)): a zone refuses a feature with one through the feature ops. |
| `version` | yes | text | `major.minor.patch`, as a pack's `version`. One version for the whole bundle. |
| `name` | yes | text | 1–64 characters, shown to zone owners. |
| `summary` | yes | text | 1–200 characters: one line on what it does. |
| `license` | yes | text | 1–64 characters, for example an SPDX id. |
| `authors` | no | list of text | At most 16, each 1–64 characters. Default `[]`. |
| `homepage` | no | text | 1–256 characters, starting `https://` or `http://`. |
| `module` | no | text | `"server/"`: the bundle has a module. The only value in this version. |
| `pack` | no | table | The bundle's pack; see [The pack](#the-pack). |
| `kind` | no | text | Since 0.9.0. `"npcs"`: the bundle is an [NPC pack](#npc-packs). The only value in this version (`bad_kind`). |
| `[requires]` | no | table | See [Requires](#requires). |
| `[uses]` | no | table | See [Uses](#uses). |
| `[migrate]` | no | table | See [Migrate](#migrate). |
| `[owner]` | no | table | Since 0.4.0. What an arena's owner may do with it; see [Owner](#owner). |
| `[pack_settings]` | no | table | Since 0.5.0. Choices the zone passes to the bundle's pack; see [Pack choices](#pack-choices). |
| `[[graphics_slot]]` | no | array of tables | Since 0.12.0. The pictures an arena may pick for the mode; see [Graphics slots](#graphics-slots). |

Top-level fields this page does not define are ignored, so later versions can
add them. Inside `pack` and `[requires]` an unknown key is `unknown_key`, and
inside `[uses]` it is `bad_uses`, inside `[owner]` `bad_owner`, inside
`[pack_settings]` `bad_pack_settings`, and inside a `[[graphics_slot]]`
`bad_graphics_slot`: those tables decide what a zone checks and
allows, so a key a reader does not understand must not be passed over as if it
were met.
In an archive, `module` is set exactly when `server/` holds files
(`module_missing`, `module_undeclared`), not counting, since 0.9.0, an NPC
pack's [NPC files](#npc-packs), and `pack` is set exactly when
`pack/` holds files (`pack_missing`, `pack_undeclared`), not counting, since
0.13.0, a `.pack.sig` file: [the pack's signature](#the-packs-signature)
never counts for `pack_missing` or `pack_undeclared`, and
`pack_undeclared` never names one.

### The pack

`pack` is an inline table:

| Key | Required | Type | Rule |
|---|---|---|---|
| `id` | yes | text | The embedded pack's `pack_id`. The same id rules apply, including no leading `.`. |
| `version` | yes | text | A version, the embedded pack's `version`. |
| `sha256` | yes | text | 64 lower-case hex digits: SHA-256 over the embedded archive's bytes, its [pack identity](pack-format.md#pack-identity). |
| `cosmetic` | no | boolean | The embedded pack's `cosmetic`. Default `false`. |

The pack keeps its own version: a pack that does not change between two
versions of a feature keeps its version and its hash, so clients that already
hold it download nothing.

The module's version is the bundle's: `server/module.toml`'s `version` MUST
equal `version` (`version_mismatch`). The module has no identity apart from
its bundle.

### Module identity

The module's `id` in `server/module.toml` is where the zone keeps its
[settings](lua-server-api.md#reading-settings) and its
[saved data](lua-server-api.md#saved-data). A module that took another
module's id would read and write that module's data, so:

- A zone MUST refuse to install a bundle whose module id is already used by a
  module of another feature, or by a module the zone runs without a feature,
  native modules included (`module_taken` in
  [Resolving](#resolving-against-a-zone)).
- When the installed version has a module, an update MUST keep its module id,
  and MUST still have a module (`module_changed`). When it has none (a
  [pack-only bundle](#pack-only-bundles)), there is no id to keep: an update
  that adds a module is checked as an install is, for `module_taken`.

### Data on update and removal

- Updating a feature MUST NOT change the module's saved data or any ledger
  balance or item. `[migrate]` changes settings only: it renames and drops
  setting keys, and nothing else.
- Removing a feature stops its module and removes its settings. It MUST NOT
  change ledger balances or items. The zone keeps the module's saved data
  under its module id, so reinstalling the feature finds it; deleting that
  data is a separate act of the zone's owner, outside this page.

### Pack-only bundles

Since 0.3.0. A pack-only bundle installs, updates and is removed like any
other bundle, through the same [checks](#checking-a-bundle),
[signature](#signatures) and [resolving](#resolving-against-a-zone); what it
does in a zone is only its pack:

- **Installing** copies the pack into the zone and lists it, for the arenas
  chosen or for the whole zone as `[uses] scope` allows, as Required or
  Optional as the install request says. Nothing runs on the server.
- **Configuring**: it has no module settings. A setting given to it is
  unknown, as for any bundle without a module, unless it is one of its
  [pack choices](#pack-choices).
- **Updating** lists the new version's pack in place of the old one, where
  the old one was listed, Required or Optional as before. When the installed
  version has no pack, the new pack is listed as the install asked: Required
  if it was installed with its pack Required, Optional otherwise. A pack that did not
  change keeps its hash, so clients that hold it download nothing. An update
  to a version with a module is allowed: there is no installed module id to
  keep, so only `module_taken` can stop it; an update of a feature whose
  installed version has a module to a pack-only version is `module_changed`.
- **Removing** takes the pack off every list it was on. There is no saved
  data and no ledger use to keep.

Its `[requires]` may name a `client_api` and other `features`; `server_api`
is not allowed without a module (`bad_requires`), and `[uses] ledger` needs
`ledger` in `[requires] server` (`ledger_not_required`), so a pack-only
bundle never has ledger access. `[uses] store` and `[migrate]` change nothing
for it: there is no module to keep data and no settings to move. `[uses]
scope` still decides where it may be installed.

### Pack choices

Since 0.5.0. `[pack_settings]` names choices that the zone passes to the
bundle's pack rather than to a module: a zone's staff, or an arena's owner
when [`[owner]`](#owner) allows it, picks one of a few values the pack's
author made, and the pack follows it. The first is the HUD layout: a game
mode's HUD pack offers ready-made [layouts](pack-format.md#layouts), and a
zone picks one instead of editing a layout format.

```toml
[pack_settings.layout]
type = "choice"
from = "layouts"
```

Since 0.7.0 a pack choice may also be a place on the arena's map: a point,
or a path of tiles, that the pack draws or reads (a race's gates, its start
and finish lines). An arena's owner places it on their own map as they
place a module's map-bound settings, and the pack reads it from the store:

```toml
[pack_settings.gates]
type = "path"
min = 2
max = 32

[pack_settings.start]
type = "point"
```

`[pack_settings]` is a table from a key to an entry, at most 8 entries. A
key is 1–24 of `a`–`z`, `0`–`9` and `_`, beginning with a letter, so that
`feature.<key>` is a [pack settings key](pack-settings.md#limits). This
version defines three kinds of entry:

| Entry | Keys | Meaning |
|---|---|---|
| `{ type = "choice", from = "layouts" }` | `layout` only | One of the ids of the embedded pack's [`[[layout]]`](pack-format.md#layouts). Unset, it is the pack's default, its first layout. |
| `{ type = "point" }` | any but `layout` | Since 0.7.0. A tile of the arena's map, as a [`point`](lua-server-api.md#setting-types) setting. Unset, the pack uses its own. |
| `{ type = "path", min, max }` | any but `layout` | Since 0.7.0. Tiles of the arena's map in order, as a [`path`](lua-server-api.md#setting-types) setting: `min` and `max` are how many, each optional, 2–64, default 2 and 64, `min` at most `max`. Unset, the pack uses its own. |

`type` is required. A `choice` entry has exactly `type` and `from`, a
`point` entry only `type`, and a `path` entry `type` and any of `min` and
`max`. The **map-bound pack choices** are the `point` and `path` ones.

A pack choice is a setting of the bundle, alongside the module's settings,
if it has any: an install or configure request names it by its key, a zone
keeps its value as for any setting, and the value is always one of the
choices, or a place on the map within its range, never text the zone
passes on unchecked. How the zone stores it and tells the pack is for the
[zone link](zone-link.md) and [pack settings](pack-settings.md) pages.
`[migrate]` does not rename or drop a pack choice.

It is checked:

- in the manifest (`bad_pack_settings`): `[pack_settings]` is a table of at
  most 8 entries whose keys follow the rule above, each entry a table with
  the members above and their values, a `choice` only under `layout` and a
  `point` or `path` under any other key; and `[pack_settings]` without
  `pack` is `bad_requires`;
- against the module, when the bundle has one: no module setting has the
  key, compared without regard to case (`pack_setting_clash`);
- against the pack: an entry with `from = "layouts"` needs the pack to offer
  layouts, a valid [`[[layout]]`](pack-format.md#layouts)
  (`no_layouts`). A pack whose `[[layout]]` breaks a rule offers none.

### Requires

| Key | Type | Rule |
|---|---|---|
| `server_api` | text | A [version range](#version-ranges) over the [Lua server module API](lua-server-api.md): the API versions the module runs on. Required when the bundle has a module, not allowed without one (`bad_requires`). |
| `client_api` | text | A version range over the [Lua client pack API](lua-client-api.md). Optional, and only with a pack (`bad_requires`). |
| `server` | list of text | Native capabilities the zone must have, each a [capability requirement](#capability-requirements). At most 16. Default `[]`. |
| `features` | list of text | Other bundles the zone must have installed, each a [feature requirement](#feature-requirements). At most 16, not this bundle's own id. Default `[]`. |

`client_api` is for catalogues: a zone does not run the pack, so it does not
check it. A client checks the pack's own `api_version` when it loads it.

Any other key in `[requires]` is `unknown_key`. Within `[requires]`, keys are
checked in the order of the table above, then unknown keys in byte order; the
same holds for `pack`.

#### Version ranges

A **version range** is one to four comparators separated by `,`, with spaces
around each ignored. A comparator is an operator, `>=`, `>`, `<=`, `<` or `=`,
followed by a version of one to three decimal parts (`1`, `1.2` or `1.2.3`,
no leading zeros, each part at most 65535). Missing parts are 0. A version is
in the range when it satisfies every comparator, comparing parts as numbers
from the left. Anything else is `bad_range`.

`>=0.4, <1` admits `0.4.0` and `0.9.3`, and not `0.3.9` or `1.0.0`.

#### Capability requirements

A **capability requirement** is a capability name, 1–32 of `a`–`z`, `0`–`9`,
`_` and `-`, optionally followed by `>=` and a whole number from 1 to 65535:
`voice`, `ledger>=1`. Without a number, any version of the capability
satisfies it. Anything else is `bad_requirement`. The same name twice is
`bad_requirement`.

A zone reports each native capability it has as a name and a whole-number
version. Which names exist is up to the pages that define them; this page only
matches them.

#### Feature requirements

A **feature requirement** is a feature id, optionally followed at once by a
version range: `example.shop`, `example.shop>=1.0, <2`. The id ends at the
first `<`, `>` or `=`. Without a range, any installed version satisfies it.
A bad id, a bad range, or the same id twice is `bad_requirement`; this
bundle's own id is `self_reference`.

### Uses

`[uses]` says what the module may do in the zone. A catalogue shows it to the
owner before installing, and **a zone enforces it**: it is a limit, not a
label.

| Key | Type | Rule |
|---|---|---|
| `ledger` | table | The module's use of the zone's ledger, if any. Allowed only when `[requires] server` names `ledger` (`ledger_not_required`). |
| `ledger.earn_per_player_hour` | integer | 0–1000000: the most the module may give one player in one hour. Default 0. |
| `ledger.spend_per_player_hour` | integer | 0–1000000: the most the module may take from one player in one hour. Default 0: it may not take. |
| `ledger.items` | list of text | Item ids the module may give or take, each 1–32 of `a`–`z`, `0`–`9`, `_`, `-`. At most 32. Default `[]`. |
| `ledger.items_per_player_hour` | integer | 0–1000: the most items, counted one by one over all of `items`, the module may give one player in one hour. Default 0. |
| `store` | text | `"none"` or `"module"`: whether the module keeps [saved data](lua-server-api.md#saved-data). Default `"none"`. |
| `banners` | list of text | Since 0.9.0, only with `kind = "npcs"`: the banner packs its NPC pack grants from, pack ids, at most 16, no repeats. Default `[]`. |
| `scope` | list of text | Where it may be installed: one or both of `"zone"` (every arena, including new ones) and `"arena"` (chosen arenas), no repeats. Default `["zone", "arena"]`. |

A value of the wrong type is `wrong_type`, as for every field. A value of the
right type that breaks a rule is `bad_uses`, except for two list limits.
Report `too_many` for more than 32 entries in `ledger.items` or more than
16 in `banners`. An unknown key in `[uses]` or `ledger` is `bad_uses` because
a zone cannot enforce a limit it does not know. Check values in the order of the
table, then unknown keys in byte order. Check `banners` after `store` and
before `scope`, even without `kind = "npcs"`. `scope` may not be empty.

An **hour** here is any 60 minutes: a cap holds over every window of 3600
seconds, not per clock hour, so a module cannot pay twice across the turn of
an hour. Amounts are in the ledger's own unit, as its page defines.

A zone that installs a bundle:

- MUST give its module no ledger access unless `ledger` is set, and then no
  more than it declares: earnings past `earn_per_player_hour`, spending past
  `spend_per_player_hour` and items past `items_per_player_hour` for a player
  in any hour, and any item not in `items`, are refused by the ledger, as the
  [Lua server module API](lua-server-api.md#ledger) defines;
- with `store = "none"`, MUST make `store.set` a runtime error and
  `store.get` return `nil` for the module;
- MUST refuse to install it with a scope not in `scope`.

### NPC packs

Since 0.9.0. An **NPC pack** is a bundle with `kind = "npcs"`. Its server
half is the **NPC files** of the [NPC pack format](npc.md#pack-layout) in
`server/` (`npcs/`, `loot/`, `quests/`, `places.toml`, `rewards.toml`,
`spawners.toml`). Its pack, if it has one, holds the client half: ship
sheets, sounds and music. It is one of two kinds, which install by
different routes:

- A **data-only** NPC pack has no module. `server/` holds only NPC files,
  so no NPC or quest can name `hooks` or use a
  [script extension point](npc.md#script-extension-points):
  `check_npc_pack` refuses those as `missing_file` and `needs_hooks`. Its
  pack, if it has one, holds art and sounds only: no file under `scripts/`
  and no `entry` in its manifest (`npc_pack_scripts`), so no client script
  rides in with it either. It runs no Lua, on the server or in clients; the
  zone's NPC engine only reads its files. So an arena's
  owner may install one in their own arena without a signature, with the
  zone operator's leave: through the zone link's owner write
  [`set_arena_npc_pack`](zone-link.md#set_arena_npc_pack) (zone-link
  0.19.0), which the zone allows when its `OwnerWrites` names `npcs`, and
  which checks the bundle when it is installed.
- An NPC pack **with hooks** has a module whose manifest sets `npc = true`,
  holding its hooks files (`server/scripts/`) and script callbacks
  ([Lua server module API](lua-server-api.md#npcs-rpg-and-quests)). It
  runs Lua, so it installs only as every bundle with a module does: signed
  ([Signatures](#signatures)), by the zone's staff or as an
  [owner feature](zone-link.md#owner-features) the zone lists.

- It needs the zone's NPC engine: `[requires] server` names `npc`
  (`npc_not_required`).
- `[uses] banners` lists the banner packs its NPC pack grants from: every
  pack its `rewards.toml` lists in `uses_banners` (`banners_not_used`). A
  zone resolves its banner ids among those, as the
  [NPC page](npc.md#banner-references) says.
- Installed in an arena, its [spawners](npc.md#spawners) keep their NPCs
  there, and its NPCs talk, fight and give quests as their files say.
  Without spawners it spawns nothing alone: a mode's module spawns its
  NPCs.
- Installed by either route, its **pack id**, the id the
  [NPC page](npc.md#lasting-results) keys a pack's lasting results by
  (such as standing, under `<pack_id>/<faction>`), is the bundle's `id`,
  the same at every version. So what players earned from it carries across
  an update, and two NPC packs never share it, even at the same version.
  Each NPC pack an arena runs keeps its own pack id: a zone never keys one
  pack's results under another's, whatever other packs run there or in
  what order.

### Mode bundles

Since 0.9.0. A **mode bundle** is any other bundle whose module uses NPC packs: its
manifest's `npcs` names them. Each must be one of its `[requires]
features` (`npcs_not_required`), and it too needs `npc` in `[requires]
server`. Requirements are resolved per scope as always, so installing a
mode in one arena needs its NPC packs installed for that arena, not for
the whole zone.

A mode bundle may carry an **`arena/`** folder: at most one map (a `.lvl`
file) and level files (`.lvz`) for the arenas it is installed in, each with
a [file name](zone-link.md#files) of the zone link and passing the zone
link's check for its kind (`too_many_maps`, `arena_file_invalid`). A zone
writes them into an arena only as the zone link's
[owner writes](zone-link.md#owner-writes) `map` and `files` would: when its
`OwnerWrites` allows those kinds, and with the consent of whoever installs
the bundle there, who is shown the files first. A zone that doesn't allow
them installs the mode without its arena files, and the zone's
`MapMaxBytes`, `FileMaxBytes` and `FilesMax` hold as for an owner.
Removing the mode removes the files it wrote. An NPC pack has no `arena/`
(`arena_in_npc_pack`).

### Graphics slots

Since 0.12.0. A mode's **graphics slots** are the pictures an arena may pick
for it in place of the ones it comes with. A slot is either a stock sheet
that the arena wears in place of the game's own (a flag), or a picture
that the mode places on the map as a level-file object (a beacon). The
manifest declares them, so that the site that offers the picks, the zone
that applies them and the module that drives the objects agree on each
one:

```toml
[[graphics_slot]]
id = "flag"
label = "Flag"
hint = "The flags on the map and on a carrier."
sheet = "flag"

[[graphics_slot]]
id = "beacon"
label = "Beacon"
hint = "The beacon the attackers push along the route."
object = 7000
max_width = 96
max_height = 96
stock = "graphics/beacon.bmp"
```

| Member | Required | Type | Rule |
|---|---|---|---|
| `id` | yes | text | 1–24 of `a`–`z`, `0`–`9` and `_`, beginning with a letter. No two slots share one. |
| `label` | yes | text | 1–48 characters, shown to whoever picks. |
| `hint` | no | text | 1–200 characters: one line on what the picture is. |
| `sheet` | one of `sheet` and `object` | text | A [stock sheet](pack-format.md#stock-sheets)'s name, from either of its tables. No two slots name the same sheet. The pick replaces that sheet for everyone in the arena. |
| `object` | one of `sheet` and `object` | whole number | 0–32767: the number of the level-file object that shows the picture, which the module shows, hides and moves. No two slots of one manifest share one. |
| `max_width`, `max_height` | both with `object`, and only there | whole number | 1–2048: the largest picture, in pixels, that the object takes. |
| `stock` | no | text | The [bundle path](#paths) of the slot's own picture, directly in `graphics/` and ending `.png` or `.bmp`, worn while nothing else is picked. Without it, a `sheet` slot keeps the game's own sheet, and an `object` slot shows nothing until a picture is picked. |

Object numbers are checked here only within one manifest. In an arena,
an owner's feature ops refuse a second feature whose numbers or sheets
clash with one already there, while a sysop's do not check; the zone link
does not check the arena's level files, the zone's
own or the mode's `arena/` files ([Clashes](zone-link.md#feature-graphics)):
a module that moves its object moves theirs with the same number too
([Map objects](lua-server-api.md#map-objects)), so a publisher picks
numbers its mode's own files do not use.

A bundle has at most 16 slots. A slot with `object` needs a module
(`bad_requires`), since the module is what drives the object; a bundle of
any kind may have `sheet` slots.

**A picture fits a slot** when it is exactly its sheet's size, for a `sheet`
slot, or at most `max_width` by `max_height`, for an `object` slot. A
slot's `stock` must fit it, and so must any picture picked for it. How an
arena wears its pictures is for the zone link's [Feature
graphics](zone-link.md#feature-graphics) (zone link 0.29.0). A module
shows, hides and moves its objects with the [Lua server module
API's](lua-server-api.md#map-objects) `lvz` calls (0.14.0).

**Stock pictures.** Each `stock` must be in the bundle
(`graphics_missing`), and each file in `graphics/` must be some slot's
`stock` (`graphics_undeclared`). A picture's width and height are read
from its header, by its file's ending:

- `.png`: the file has at least 24 bytes. Bytes 0–7 are
  `89 50 4E 47 0D 0A 1A 0A` and bytes 12–15 are `IHDR`; bytes 8–11 (the
  chunk's length) are not looked at. The width and height are the unsigned
  32-bit big-endian numbers at bytes 16–19 and 20–23.
- `.bmp`: the file has at least 26 bytes. Bytes 0–1 are `BM`, and the
  header size, the unsigned 32-bit little-endian number at bytes 14–17, is
  at least 40. The width and height are the signed 32-bit little-endian
  numbers at bytes 18–21 and 22–25. A negative height (an image stored top
  row first) counts as its absolute value, except that −2147483648, which
  has none in 32 bits, is `graphics_image`.

These are the only bytes read: the header size is never used to read
further or to set aside memory, and nothing is decoded. A file without
those bytes, or whose width or height is then not at least 1, is
`graphics_image`. A picture that does not fit its slot is `graphics_size`,
whatever its size (a PNG may say it is 4294967295 pixels wide). Whether the
rest of the image draws is for whoever decodes it, and they bound that
decoding, as for any image.

### Migrate

`[migrate]` says how settings move when a zone updates the feature from an
older version. Each key is a version (`major.minor.patch`), the version that
made the change, at most this bundle's `version`. Each value is a table with:

| Key | Type | Rule |
|---|---|---|
| `rename` | table | Old setting key → new setting key. |
| `drop` | list of text | Setting keys that version removed. |

Setting keys follow the [settings schema](lua-server-api.md#settings-schema):
1–64 of letters, digits and `_`. An entry with neither member, an unknown
member, a bad key, a key renamed to itself, or a version above `version` is
`bad_migrate`. At most 32 entries, each with at most 64 renames and 64 drops.

**Updating** a zone's settings for the feature from installed version `I` to
this bundle's version `N` applies, in increasing version order, every entry
whose version `V` has `I < V ≤ N`. For each entry, in this order:

1. Each `rename` pair, in byte order of the old key. The settings whose keys
   match the old key without regard to case are taken in byte order of their
   keys. If no setting matches the new key (in any case), the first is
   renamed to the new key, keeping its value. Every other match is dropped
   and is a `conflict`: when a setting with the new key is already there it
   is kept and all the matches are conflicts, and when a section spells the
   old key more than one way (`RoundTime` and `roundtime`) only the first is
   renamed.
2. Each `drop` key: every setting whose key matches it without regard to case
   is removed, in byte order of their keys.

A zone applies this to each arena's section, then checks the result against
the new module's settings as [Reading settings](lua-server-api.md#reading-settings)
says. Settings the new manifest does not declare give their usual `unknown`
warnings.

A zone MUST write the updated settings and the new installed version together,
in one step that either happens whole or not at all. Then an update that is
interrupted leaves the old version and the old settings, and is run again from
the same `I`; it never runs a second time from an `I` the settings have
already moved past.

A feature without a module has no settings. Its `[migrate]` entries are still
checked, and updating applies them to an empty set, so nothing is renamed,
dropped or in conflict.

### Owner

Since 0.4.0. `[owner]` says that the owner of an [owned
arena](zone-link.md#arena-ownership) may install the feature in their own
arena, and which of its settings they may set there. A bundle without it is
for a zone's staff only: a zone never lets an owner install it, whatever the
zone's own list of features for owners says. With it, a zone still lets
owners install it only if its operator lists it ([zone
link](zone-link.md#owner-features)): `[owner]` is the publisher's consent,
the operator's list is the zone's.

It has one key:

| Key | Type | Rule |
|---|---|---|
| `settings` | table | Setting key → a table of limits, at most 64 entries. The settings an owner may set; every other setting keeps what the zone gives it. Default `{}`: the owner may install the feature and set nothing. |

Each key is a setting key, 1–64 of letters, digits and `_`, or, since
0.8.0, `look.` and the key of one of the pack's [look
settings](pack-format.md#look-settings) (`look.team_colors`), and no two
differ only in case. Each value is a table with any of these members, which
narrow what the module's [settings schema](lua-server-api.md#settings-schema)
allows, for an owner only:

| Member | Type | For the types | Rule |
|---|---|---|---|
| `min` | integer, or for `number` integer or float | `int`, `number`, `regions`, `staged_regions`, `path`, `stops` | At least the setting's own `min`. A `path` [pack choice](#pack-choices) is a `path` here. |
| `max` | the same | `int`, `number`, `text`, `regions`, `staged_regions`, `path`, `stops` | At most the setting's own `max`. |
| `choices` | list of text | `choice` | Some of the setting's own `choices`, as it spells them, no repeats. |

An empty table, `{}`, narrows nothing. A `region` setting an owner may set
takes either the name of a region the arena's map has or a rectangle of
tiles, as the [zone link](zone-link.md#owner-feature-settings) says; it takes
no members. Since 0.6.0 a `staged_regions` setting may be an owner setting
too: its `min` and `max` count stages, as its own do, and each name in a
stage may also be a rectangle of tiles, as the zone link says.

The manifest alone is checked for the shape (`bad_owner`): `[owner]` is a
table whose only key is `settings`; `settings` is a table of at most 64
entries; each key is a setting key, or `look.` and 1–24 of letters, digits and
`_`, and not a second spelling of an earlier one; each value is a table whose only members are `min`, `max` and
`choices`, with `min` and `max` numbers and `choices` a list of 1–32 texts,
each 1–32 characters, no repeats. Entries are checked in byte order of their
keys, and within one in the order `min`, `max`, `choices`.

Against the module it is checked when the bundle is
[checked](#checking-a-bundle) (`owner_mismatch`): each key is a setting the
module declares, matched without regard to case, or, since 0.5.0, a [pack
choice](#pack-choices) of the bundle, matched the same way; each member is
allowed for the setting's type, and within its own range keys (their
defaults when it gives none); `min` is at most `max`, also when only one is
given and the other is the setting's own. A `layout` pack choice is a
`choice` setting whose choices are the pack's layout ids: it takes
`choices` only, each one of those ids, checked once the pack has been
(step 13). Since 0.7.0 a `point` pack choice is a `point` setting and takes
no members, and a `path` pack choice is a `path` setting whose own `min`
and `max` are its entry's: it takes `min` and `max`. A bundle without a module has no module
settings, so its `[owner] settings` may name only its pack choices and,
since 0.8.0, its pack's look settings.

Since 0.8.0 a key `look.<key>` names a look setting of the bundle's pack,
`<key>` matched without regard to case, and is checked once the pack has
been (step 13), against the pack's manifest: the pack declares that setting;
`choices` is allowed only for a `choice` setting, each one of its choices'
ids, and for a `variant` setting, each the id of a variant of its set
`from`; `min` and `max` only for an `int`, `number` or `scale` setting,
within the setting's own (their defaults when it gives none); `min` is at
most `max`, as above. Every other type takes no members: an owner may set
it, or not. A `per_team` setting's limits hold for each team's value. The
zone's operator may still keep owners from setting `text` settings
([`OwnerLookText`](zone-link.md#who-may-change-features)).

`[migrate]` does not change `[owner]`: each version names its own owner
settings, by its own keys.

## Checking a bundle

A bundle archive is checked in this order, stopping at the first problem.
Publishers' tools, catalogues and zones all apply the same checks.

1. Larger than 8 MiB: `too_large`.
2. Not a readable zip: `not_zip`.
3. More than 512 files, counting `feature.toml` and not counting directory
   entries: `too_many_files`.
4. For each entry of the zip's central directory, in order, checking in turn:
   compression and encryption (`unsupported_zip`), links (`symlink`), the
   [path rules](#paths) (`unsafe_path`), duplicates (`duplicate_path`), the
   [layout](#archive-layout) (`unexpected_path`), [file types](#file-types)
   (`file_type`), and the [limits](#limits) for one file (`script_too_large`,
   `file_too_large`). A directory entry is checked for the first five only,
   with its trailing `/` removed for the path rules.
   An NPC file in the wrong folder or with the wrong ending, or a file
   nested in a subfolder of `arena/` or, since 0.12.0, of `graphics/`, is
   `file_type`.
   The pack format's [zip rules](pack-format.md#zip-rules) apply unchanged.
5. Count files in `media/`, then in `arena/`, then, since 0.12.0, in
   `graphics/`. Report `too_many_files` for the first folder with more
   than 16 files.
6. The declared uncompressed sizes add up to more than 16 MiB:
   `too_large_unpacked`.
7. No `feature.toml`: `missing_manifest`.
8. Every file is read and checked against the zip directory: `corrupt`.
9. `feature.toml`, as in [Manifest fields](#manifest-fields), with the
   codes of [Manifest problems](#manifest-problems). A manifest that is not
   UTF-8 is `toml_syntax`.
10. The layout against the manifest: `module_missing`, `module_undeclared`,
    `pack_missing`, `pack_undeclared` (since 0.13.0 neither counts a
    `.pack.sig` file, and `pack_undeclared` never names one),
    `no_server_half`, and since 0.9.0
    `npc_files_undeclared` (an NPC file, in zip order, in a bundle that is
    not an NPC pack) and `arena_in_npc_pack` (an `arena/` file, in zip
    order, in an NPC pack), and since 0.12.0 `graphics_missing` (each
    slot's `stock`, in slot order) and `graphics_undeclared` (a
    `graphics/` file, in zip order), and since 0.13.0
    `pack_signature_undeclared` (a `.pack.sig` file in `pack/`, in zip
    order, that is not [the pack's signature](#the-packs-signature)), in
    that order.
11. With a module:
    1. `server/module.toml` exists (`missing_module_manifest`), and
       `server/main.lua` exists (`missing_main`);
    2. `server/module.toml` is a valid [module manifest](lua-server-api.md#module-manifest)
       by every rule of that page except the check of its `id` against the
       zone's configuration and of its `api` against a server
       (`module_invalid`);
    3. its `version` equals `version` (`version_mismatch`);
    4. its `api` is in `[requires] server_api` (`api_mismatch`);
    5. if it has a `pack` key and the bundle has a pack, the two ids are
       equal (`module_pack_mismatch`);
    6. since 0.4.0, `[owner] settings` fit the module's settings, as
       [Owner](#owner) says (`owner_mismatch`), the entries that name a
       pack choice aside, and since 0.8.0, when the bundle has a pack, those
       whose key starts with `look.`, without regard to case;
    7. since 0.5.0, no module setting has the key of a pack choice
       (`pack_setting_clash`);
    8. since 0.9.0, the module manifest sets `npc = true` exactly when
       `kind` is `"npcs"` (`npc_kind_mismatch`);
    9. since 0.9.0, each id in the module manifest's `npcs`, in order, is a
       feature in `[requires] features` (`npcs_not_required`), and with any,
       `[requires] server` names `npc` (`npc_not_required`).
12. Since 0.4.0, without a module, `[owner] settings` names nothing but
    pack choices and, since 0.8.0 when the bundle has a pack, keys that
    start with `look.` (`owner_mismatch`).
13. With a pack:
    1. the archive's SHA-256 equals `pack.sha256` (`pack_hash`);
    2. the archive passes the pack format's [archive checks](pack-format.md#archive-checks)
       (`pack_invalid`). The pack format's
       [compatibility gates](pack-format.md#compatibility-gates)
       (`api_unsupported`, `protocol_unsupported`) are not applied: they
       depend on the client reading the pack, which `[requires] client_api`
       describes, so a zone, a catalogue and a publisher's tool give the same
       result for the same bundle;
    3. its manifest's `pack_id`, `version` and `cosmetic` equal `pack.id`,
       `pack.version` and `pack.cosmetic` (`pack_mismatch`);
    4. since 0.5.0, for each [pack choice](#pack-choices) with
       `from = "layouts"`, in byte order of the keys, the pack offers
       layouts (`no_layouts`);
    5. since 0.5.0, the `[owner] settings` entries that name a pack choice
       fit it, as [Owner](#owner) says (`owner_mismatch`);
    6. since 0.8.0, the `[owner] settings` entries whose key starts with
        `look.` fit the pack's look settings, as [Owner](#owner) says
        (`owner_mismatch`). A pack whose `[[setting]]` or `[[variant]]` the
        pack format refused still passes step 13.2, but it then has no look
        settings ([Look](pack-format.md#look)), so each `look.` key is
        `owner_mismatch`, with the reason `the pack has no such look setting.`

14. Since 0.9.0, in an NPC pack:
    1. without a module, the embedded pack, if any, has no file under
       `scripts/` and its manifest no `entry` (`npc_pack_scripts`);
    2. the NPC files pass [`check_npc_pack`](npc.md#operations), given
       every file in `server/` by its path, the module's settings (none
       without a module), and no map, banner packs or reserved ships: its
       first error, in its own order, is `npc_pack_invalid`; warnings don't
       make a bundle invalid;
    3. each pack in `rewards.toml`'s `uses_banners`, in order, is in
       `[uses] banners` (`banners_not_used`).
15. Since 0.9.0, the `arena/` files in zip order: a second map is
    `too_many_maps`, and a file whose name or content fails the zone
    link's checks is `arena_file_invalid`.
16. Since 0.12.0, each slot's `stock`, in slot order: its header
    (`graphics_image`), then whether it fits the slot (`graphics_size`), as
    [Graphics slots](#graphics-slots) says.

The order makes a cheap problem show before an expensive one, and the hash
before anything in the pack is read.

### Problem reports

A problem is reported as a `code`, `where` the problem is (a field name, a
bundle path, or nothing), and a one-sentence `message`. The message is the
template below with its placeholders filled in. An implementation MUST
produce these English messages exactly, so authors see the same sentence from
every tool, catalogue and zone. It MAY show a translation beside them.

### Archive problems

The zip-level codes and messages are the pack format's, with "bundle" for
"pack":

| Code | Message |
|---|---|
| `too_large` | The bundle is {n} bytes; bundles may be at most 8 MiB (8388608 bytes). |
| `not_zip` | The bundle is not a readable zip archive. |
| `too_many_files` | The bundle has {n} files; bundles may have at most 512. |
| `unsupported_zip` | {p} is encrypted or uses a compression method other than stored or deflate. |
| `symlink` | {p} is a symbolic link; bundles may not contain links. |
| `unsafe_path` | {p} is not a valid bundle path: use relative paths with "/" and only lowercase letters, digits, ".", "_" and "-". |
| `duplicate_path` | {p} appears more than once in the bundle. |
| `unexpected_path` | {p} is outside feature.toml, server/, pack/, media/, README.md and CHANGELOG.md. |
| `file_type` | {p} has a file type bundles may not contain there. |
| `script_too_large` | {p} is {n} bytes; scripts may be at most 256 KiB (262144 bytes). |
| `file_too_large` | {p} is {n} bytes; it may be at most {m} bytes. |
| `too_large_unpacked` | The bundle unpacks to {n} bytes; bundles may unpack to at most 16 MiB (16777216 bytes). |
| `missing_manifest` | The bundle has no feature.toml at its root. |
| `corrupt` | {p} is damaged: its contents do not match the zip directory. |

`{p}` is the entry's name exactly as stored in the zip, and is also `where`;
the other archive codes report no `where` (`null`). `{m}` is the limit for
that file in bytes. `too_many_files` for `media/` reads "The bundle has {n}
files in media/; bundles may have at most 16 there." and reports `where` as
`media/`. For `arena/`, report `where` as `arena/` and "The bundle has {n}
files in arena/; bundles may have at most 16 there.", and for `graphics/`
the same with `graphics/`.

### Layout problems

| Code | Where | Message |
|---|---|---|
| `module_missing` | `module` | feature.toml names a module, but the bundle has no server/ folder. |
| `module_undeclared` | `module` | The bundle has a server/ folder, but feature.toml does not set module = "server/". |
| `pack_missing` | `{p}` | feature.toml names the pack {v}, but the bundle has no {p}. |
| `pack_undeclared` | `{p}` | {p} is in pack/, but feature.toml does not name it as the bundle's pack. |
| `pack_signature_undeclared` | `{p}` | {p} is in pack/, but it is not the signature of the bundle's pack. |
| `no_server_half` | `requires.server` | The bundle has no module and no pack, so [requires] server must name the capability that is its server half. |
| `missing_module_manifest` | `server/module.toml` | The bundle has no server/module.toml. |
| `missing_main` | `server/main.lua` | The bundle has no server/main.lua. |
| `module_invalid` | `server/module.toml` | server/module.toml is not a valid module manifest ({d}). |
| `version_mismatch` | `server/module.toml` | server/module.toml has version "{v}", but the bundle is version "{s}". |
| `api_mismatch` | `server/module.toml` | server/module.toml is written for server API {v}, which [requires] server_api "{s}" does not admit. |
| `module_pack_mismatch` | `server/module.toml` | server/module.toml sends its data as pack "{v}", but the bundle's pack is "{s}". |
| `owner_mismatch` | `owner.settings` | [owner] settings "{k}" does not fit the module: {d} |
| `pack_setting_clash` | `pack_settings` | pack_settings "{k}" has the name of the module setting "{v}". |
| `pack_hash` | `{p}` | {p} does not match pack.sha256 in feature.toml. |
| `pack_invalid` | `{p}` | {p} is not a valid pack: {d} |
| `pack_mismatch` | `{p}` | {p} has {f} "{v}", but feature.toml says "{s}". |
| `no_layouts` | `pack_settings` | pack_settings "{k}" takes its choices from the pack's layouts, but {p} offers none. |
| `npc_files_undeclared` | `{p}` | {p} is an NPC pack file, but feature.toml does not set kind = "npcs". |
| `arena_in_npc_pack` | `{p}` | {p} is an arena file, which a bundle of kind "npcs" may not have. |
| `npc_kind_mismatch` | `server/module.toml` | server/module.toml must set npc = true in a bundle of kind "npcs", and only there. |
| `npcs_not_required` | `server/module.toml` | server/module.toml uses the NPC pack "{v}", which [requires] features does not name. |
| `npc_not_required` | `requires.server` | A module with npcs needs "npc" in [requires] server. |
| `npc_pack_scripts` | `{p}` | {p} holds client scripts, which a data-only NPC pack's pack may not have. |
| `npc_pack_invalid` | `{p}` | {p} is not a valid NPC pack file: {d} |
| `banners_not_used` | `server/rewards.toml` | server/rewards.toml uses the banner pack "{v}", which [uses] banners does not list. |
| `too_many_maps` | `{p}` | {p} is a second map; arena/ may hold one. |
| `arena_file_invalid` | `{p}` | {p} does not pass the zone link's check for a {t}. |
| `graphics_missing` | `{p}` | graphics_slot "{k}" names {p}, but the bundle has no such file. |
| `graphics_undeclared` | `{p}` | {p} is in graphics/, but no graphics slot names it. |
| `graphics_image` | `{p}` | {p} is not a {t} image whose size can be read. |
| `graphics_size` | `{p}` | {p} is {w}×{h}; graphics_slot "{k}" takes {d}. |

For the `graphics_` codes, `{p}` is the picture's path, `{k}` its slot's
`id`, `{t}` `PNG` or `BMP` by the file's ending, `{w}` and `{h}` its width
and height in decimal, and `{d}` `exactly {W}×{H}` for a `sheet` slot (its
sheet's size) or `at most {W}×{H}` for an `object` slot (its `max_width`
and `max_height`).

For `npc_pack_invalid`, `{p}` is the first error's `file`, or `server/` if
it has no file, both for `where` and in the message. `{d}` is its message.

For pack errors, `{p}` is the pack's path, `pack/<id>-<version>.zip`: for `pack_missing` the
path `pack` names, for the other pack codes the path in the archive. For
`pack_undeclared` it is never a `.pack.sig` file, and for
`pack_signature_undeclared` it is the `.pack.sig` file's path. For
`pack_missing`, `{v}` is `<id> <version>`. `{d}` is the inner problem: for
`module_invalid`, the [Lua server module API](lua-server-api.md#errors)'s
code, `bad_manifest`; for `pack_invalid`, the pack format's own message for
the pack's first problem, unchanged. `pack_mismatch` names the first field
that differs, in the order `pack_id`, `version`, `cosmetic`: `{f}` is that
field, `{v}` the pack's value and `{s}` the manifest's, booleans written
`true` and `false`.

For `owner_mismatch`, `{k}` is the key as `[owner]` writes it, the entries
are checked in byte order of their keys and each in the order of
[Owner](#owner), and `{d}` is one of:

- `the module has no such setting.`
- `{m} is not allowed for a {t} setting.`, `{m}` the member, `{t}` the type;
- `{m} is outside the setting's own range.`
- `min is greater than max.`
- `"{c}" is not one of the setting's choices.`, `{c}` as written;
- since 0.5.0, for a pack choice: `{m} is not allowed for a choice
  setting.` for `min` or `max`, and `"{c}" is not one of the pack's
  layouts.`, `{c}` as written; since 0.7.0, for a `point` or `path` pack
  choice, the messages above with `{t}` `point` or `path`, the path's own
  range being its entry's `min` and `max`;
- since 0.8.0, for a `look.` key: `the pack has no such look setting.`, the
  messages above with `{t}` the look setting's type, and for a `variant`
  setting `"{c}" is not a variant of the set "{s}".`, `{s}` its `from`.

For a bundle without a module, `{k}` is the first key in byte order that is
not a pack choice, and `{d}` is `the module has no such setting.` For
`pack_setting_clash`, `{k}` is the pack choice's key as `[pack_settings]`
writes it and `{v}` the module setting's key as the module spells it; for
`no_layouts`, `{k}` is the key and `{p}` the pack's path.

### Manifest problems

Validation of `feature.toml` stops at the **first** problem, checking fields
in the order of the [table](#manifest-fields), and within `pack`,
`[requires]`, `[uses]` and `[migrate]` in the order of their own tables and
then of their entries. `[migrate]` entries are checked in byte order of their
keys, and within one entry its keys before its `rename` pairs and `drop`
keys. `[owner]` is checked as [Owner](#owner) orders it. Since 0.9.0,
`[uses] banners` without `kind = "npcs"` is `bad_uses` at `uses.banners`
with `{f}` = `uses` and `{v}` = `banners`. An entry that is not a pack id, or
repeats one, is `bad_uses` with that entry. After `[uses]`, `kind = "npcs"` without `npc`
in `[requires] server` is `npc_not_required`.

| Code | Message |
|---|---|
| `toml_syntax` | feature.toml is not valid TOML. |
| `missing_field` | feature.toml is missing the required field "{f}". |
| `wrong_type` | {f} must be {t}. |
| `invalid_id` | {f} "{v}" is not a valid id: use lowercase letters, digits, ".", "_" or "-" (at most 64). The id must not start with ".". |
| `invalid_version` | {f} "{v}" is not a version like "1.0.0" (each part at most 65535). |
| `bad_length` | {f} must be {lo} to {hi} characters long. |
| `too_many` | {f} may list at most {n} entries. |
| `unknown_key` | {f} has no key "{v}". |
| `bad_homepage` | homepage must be a web address starting with https:// or http://. |
| `bad_module` | module must be "server/". |
| `bad_sha256` | pack.sha256 must be a 64-character lowercase SHA-256. |
| `bad_range` | {f} "{v}" is not a version range like ">=0.4, <1". |
| `bad_requirement` | {f} "{v}" is not a valid requirement, or repeats one. |
| `self_reference` | {f} cannot name this feature itself ("{v}"). |
| `bad_requires` | {f} is only for a bundle with {s}. |
| `ledger_not_required` | [uses] ledger needs "ledger" in [requires] server. |
| `bad_uses` | {f} "{v}" is not allowed in [uses]. |
| `bad_migrate` | [migrate] "{v}" is not a valid entry: {d} |
| `bad_owner` | {f} "{v}" is not allowed in [owner]. |
| `bad_pack_settings` | {f} "{v}" is not allowed in [pack_settings]. |
| `bad_kind` | kind must be "npcs". |
| `npc_not_required` | kind = "npcs" needs "npc" in [requires] server. |
| `bad_graphics_slot` | {f} "{v}" is not allowed in [[graphics_slot]]. |

Placeholders: `{f}` is the field's dotted name (`pack.id`, `requires.server_api`,
`requires.server entry` for one item of that list, `each of authors` for one
author); `{v}` is the offending value as written; `{t}` is `text`, `a whole
number`, `a list of text`, `a table` or `true or false`; `{lo}`, `{hi}`, `{n}`
are decimal numbers. For `unknown_key`, `{f}` is `pack` or `requires` and
`{v}` the key. `where` is the field's dotted name without ` entry` or
`each of ` (`requires.server`, `authors`), or `migrate` for `bad_migrate`.
For `bad_requires`, `{s}` is `a module` or `a pack`; `missing_field` covers
`requires.server_api` missing from a bundle with a module. For `bad_uses`,
`{f}` is the field (`uses.store`) and `{v}` the offending value as written (an
offending list item, or `[]` for an empty `scope`); for an unknown key, `{f}`
is the table (`uses` or `uses.ledger`) and `{v}` the key. For `bad_migrate`,
`{v}` is the entry's version and `{d}` one of:

- `it has neither rename nor drop.`
- `"{k}" is not a valid setting key.` for a bad key, `{k}` as written;
- `"{k}" is renamed to itself.`
- `it is newer than the bundle's version.`
- `it has a member other than rename and drop.`
- `it is not a version like "1.0.0".`
- `it has more than 64 renames or 64 drops.`

For `bad_owner`, `{f}` is the table (`owner`, `owner.settings`, or
`owner.settings.<key>` for one entry, the key as written) and `{v}` the
offending key, member or list item as written; for more than 64 entries,
`{f}` is `owner.settings` and `{v}` `{}`. A value of the wrong type is
`bad_owner` too, not `wrong_type`: an `[owner]` or `settings` that is not a
table, with `{v}` the table's own name (`owner`, `settings`), an entry that
is not a table, with `{f}` `owner.settings` and `{v}` its key, and a member
of the wrong type, with `{v}` the member. `where` is `owner`.

For `bad_pack_settings`, `{f}` is the table (`pack_settings`, or
`pack_settings.<key>` for one entry, the key as written) and `{v}` the
offending key, member or value as written. A `[pack_settings]` that is not a
table is `bad_pack_settings` with `{f}` `pack_settings` and `{v}`
`pack_settings`; an entry that is not a table, with `{f}` `pack_settings`
and `{v}` its key; a missing or unknown member, with `{v}` the member's
name; a member of the wrong type or with another value, with `{v}` the value
as written.
Keys are checked in byte order: a key that breaks the key rule, or the
ninth key, is `{f}` `pack_settings` with `{v}` the key. Within an entry,
`type` first; then whether the kind fits the key (a `choice` under a key
other than `layout`, or a `point` or `path` under `layout`), with `{f}`
`pack_settings` and `{v}` the key; then `from`, or `min` and then `max`
(a whole number from 2 to 64), then `min` greater than `max`, either given
or its default, with `{v}` `min`'s value; an unknown member last. `where`
is `pack_settings`. `[pack_settings]` is checked after `[owner]`, and
`bad_requires` for one without `pack` before its entries.

Since 0.12.0, `[[graphics_slot]]` is checked after `[pack_settings]`, with
`where` `graphics_slot`. A `graphics_slot` that is not an array is
`bad_graphics_slot` with `{f}` and `{v}` both `graphics_slot`, and more
than 16 entries, with `{f}` `graphics_slot` and `{v}` the number of
entries. Then each entry in order, numbered `n` from 1: one that is not a
table, with `{f}` `graphics_slot` and `{v}` `n`; for a slot, with `{f}`
`graphics_slot[n]`, its members in the order `id`, `label`, `hint`,
`sheet`, `object`, `max_width`, `max_height`, `stock`, and an unknown
member last. A missing member, or one that is not allowed, gives `{v}`
its name; so does a member of the wrong type. A value of the right type
that breaks its rule, or repeats an earlier slot's `id`, `sheet` or
`object`, gives `{v}` the value, text as it is and whole numbers in
decimal. With neither `sheet` nor `object`, `{v}` is `sheet`; with both,
`object`. A valid `object` in a bundle without a module is
`bad_requires`, with `{f}` `graphics_slot[n].object` and `{s}` `a
module`, before the slot's next member.

## Signatures

Since 0.2.0. A publisher signs a bundle with an Ed25519 key
([RFC 8032](https://www.rfc-editor.org/rfc/rfc8032)), so a zone can tell a
bundle from a publisher it trusts from one anyone could have built. The
signature is **detached**: a small text file published beside the archive,
named `<id>-<version>.feature.sig`, so signing never changes the archive or
its hash.

### Signature file

The file is UTF-8, at most 512 bytes, and is exactly these three lines, each
ending in a line feed, with nothing before, between or after them:

```
feature-bundle-signature 1
key <public key>
sig <signature>
```

`<public key>` is the publisher's 32-byte Ed25519 public key and
`<signature>` the 64-byte signature, both in lower-case hex (64 and 128
digits). Anything else is `bad_signature_file`.

### What is signed

The signed message is the UTF-8 bytes of

```
feature-bundle/1 sign\n<archive sha256>\n
```

where `<archive sha256>` is the archive's SHA-256 in 64 lower-case hex
digits. Signing the hash rather than the contents means the signature can
be checked without reading anything in the archive.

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
| `bad_signature_file` | The signature file is not a feature bundle signature. |
| `untrusted_key` | The bundle is signed with a key that is not trusted here. |
| `bad_signature` | The signature does not match the bundle. |

A [pack signature](pack-format.md#signatures) is not a bundle signature: its
file starts with another line, and it signs another message, so it fails here
as `bad_signature_file` or `bad_signature`, even when one key signs both.

These problems report `where` as `null`. Which keys to trust is the
checker's choice: a zone pins them in its own configuration (see the
[zone link](zone-link.md#signatures-and-keys)).

### The pack's signature

Since 0.13.0. A bundle may carry its pack's [pack
signature](pack-format.md#signatures): the pack's own signature file,
`<pack_id>-<version>.pack.sig`, unchanged, in `pack/` beside the archive it
signs, so that the signature travels with the bundle through a catalogue or
a copy on disk, and a zone that installs the bundle can send it with the
pack's entry ([Where a signature
travels](pack-format.md#where-a-signature-travels)). The name is the
pack's `id` and `version` from [`pack`](#the-pack); any other `.pack.sig`
in `pack/`, and any at all in a bundle without a pack, is
`pack_signature_undeclared`.

The two signatures are separate. The bundle signature covers the bundle's
archive, so it shows that the file arrived as the publisher packed it, but
it says nothing about who signed the pack: the pack signature is checked on
its own, against the pack's archive, with the key it names, whoever signed
the bundle and whether or not anyone did. The pack's signer may be the
bundle's publisher or someone else.

[Checking a bundle](#checking-a-bundle) does not read the file: a missing,
malformed or failing pack signature never makes a bundle invalid. A zone
that installs the bundle checks it by the pack format's
[Verifying](pack-format.md#verifying), against the pack's archive hash
(`pack.sha256`), with the key the file names as the one trusted key:

- it verifies: the zone keeps the file, as it is, beside the pack's archive
  in its pack folder, and MAY send it as the pack format says;
- there is none: the pack is unsigned, as before 0.13.0;
- it fails, `bad_signature_file` (a [bundle signature](#signature-file) in
  its place included) or `bad_signature`: the zone keeps none and sends
  none, tells its operator, and installs the bundle as if the pack had no
  signature. This is the pack format's rule that a signature that fails is
  the same as none: the zone fails closed, treating the pack as unsigned,
  never as signed, and does not refuse the install for it.

Installing or updating the bundle replaces the pack signature file the zone
holds beside that pack's archive, in the same transaction as the archive:
the zone writes the file that verified, or, when the bundle's is absent or
fails, removes the file it held there, so a signature from an earlier
install never outlives it. Since 0.13.1, the one exception is a file
another installed feature using the same archive still vouches for, which
stays, as the [zone link's Applying](zone-link.md#applying) says. Removing
the feature ends its vouching, and the file is deleted with the archive
when no installed feature vouches for it. An apply that is rolled back,
including one the zone rolls back at start from its
[journal](zone-link.md#journal), puts back the file the zone held before,
or its absence ([Rollback](zone-link.md#rollback)).

A zone that verifies a pack signature proves only that it is well formed and
signed by the key it names. A client still decides whether that key is one
it trusts, with its own trusted keys, as [Where a signature
travels](pack-format.md#where-a-signature-travels) says. Nothing in the
bundle, its signature or the zone makes a pack trusted.

## Resolving against a zone

**Resolving** decides whether a zone can run a bundle, and if not, every
reason why, so a catalogue can say "needs a newer server" or "needs the
Ledger" instead of hiding the bundle. A zone describes itself as:

- `server_api`: the version of the Lua server module API it implements;
- `capabilities`: each native capability's name and version;
- `features`: each installed feature's id and version.

A bundle can run in the zone, in a scope, when all of these hold:

1. **`server_api`**: with a module, the zone's `server_api` is in
   `[requires] server_api`, and the zone implements the module's `api` by the
   rule in [Module manifest](lua-server-api.md#module-manifest) (same major,
   minor no newer). A bundle without a module has nothing to check here.
2. **`module_taken`**, **`module_changed`**: the [module identity](#module-identity)
   rules hold. A bundle without a module takes no module id, but an update
   of a feature whose installed version has a module to one without is
   `module_changed`. A zone lists every module it runs by id, with the feature that
   installed it, or none.
3. **`capability`**: each `[requires] server` entry is satisfied: the zone has
   the capability, at the version given or newer.
4. **`feature`**: each `[requires] features` entry is satisfied: the feature
   is installed, at a version in the range.
5. **`scope`**: the scope asked for is in `[uses] scope`.

A zone MUST refuse to install a bundle that does not resolve, and MUST NOT
start its module. A catalogue SHOULD list a bundle a zone cannot run with its
reasons rather than leave it out.

Resolving does not check `client_api`, and does not check that an installed
feature's own requirements still hold: each bundle is resolved when it is
installed or updated.

## Operations

- **`parse_feature`** — input `{ "feature_toml" }`, the text of a
  `feature.toml`. Result `{ "valid": true, "feature" }` or `{ "valid": false,
  "code", "where", "message" }`. `feature` has every field of the
  [table](#manifest-fields) with defaults filled in: `null` for absent
  `homepage`, `module` and `pack`; `requires` with `server_api` and
  `client_api` (`null` when absent), `server` and `features`; `uses` with
  `ledger` (`null` when absent, else all four members), `store` and
  `scope`; `migrate` as a table of version → `{ "rename", "drop" }` with
  both members (`{}` and `[]` when absent); `pack` with `cosmetic`; since
  0.4.0 `owner`, `null` when absent, else `{ "settings" }`, each entry
  keyed as written with the members it gives; since 0.5.0
  `pack_settings`, `{}` when absent, else key → `{ "type", "from" }`;
  since 0.7.0 a `point` entry is `{ "type" }` and a `path` entry `{ "type",
  "min", "max" }`, with the defaults filled in; since 0.9.0 `kind`, `null`
  when absent, and `uses` with `banners`, `[]` when absent; since 0.12.0
  `graphics_slots`, a list in the manifest's order, `[]` when absent, each
  `{ "id", "label", "hint", "sheet", "object", "max_width",
  "max_height", "stock" }` with `null` for a member it doesn't give.
- **`check_feature`** — input `{ "archive_file" }`, and optionally
  `"append_zeros"`: a number of zero bytes the harness appends to the file's
  bytes before checking, so a vector can describe an archive over 8 MiB
  without the repository holding one. Result `{ "valid": true,
  "archive_sha256_hex", "feature", "module", "pack" }`, where `feature` is as
  for `parse_feature`, `module` is `{ "id", "version", "api" }` from
  `server/module.toml` or `null`, and `pack` is `{ "path",
  "archive_sha256_hex", "content_hash_hex", "layouts" }` for the embedded
  pack or `null`, `layouts` being the ids of the layouts the pack offers, in
  order (`[]` for none; since 0.5.0); since 0.9.0 the valid result also has
  `npc_pack`, `null` unless `kind` is `"npcs"`, else `{ "npcs", "quests",
  "hooks" }`: the ids `check_npc_pack` gives, in its order, and whether the
  pack has a module (`false` for a data-only pack); or the invalid shape. For
  `module_invalid`, `pack_invalid` and, since 0.9.0, `npc_pack_invalid` the
  invalid result also has `"inner"`: the inner problem's code,
  `bad_manifest`, a pack format code or an [NPC page](npc.md#problems)
  code.
- **`resolve`** — input `{ "feature_toml", "module_id", "module_api", "zone",
  "scope" }`. `feature_toml` is a valid manifest's text; `module_id` and
  `module_api` are the module's `id` and `api` (`null` without a module);
  `zone` is `{ "server_api", "capabilities": { name: version }, "features":
  { id: version }, "modules": { module id: feature id or null } }`, where
  `features` holds the installed version of each feature, this one included
  when this is an update; `scope` is `"zone"` or
  `"arena"`. Result `{ "runnable", "unmet" }`: `unmet` lists every condition
  that does not hold, in the order of [Resolving](#resolving-against-a-zone)
  and then of the entries, each `{ "kind", "name", "need", "have" }`. `kind`
  is `server_api`, `module_api`, `module_taken`, `module_changed`,
  `capability`, `feature` or `scope`. `name` is the capability or feature,
  the module id for `module_taken`, or `null`. `need` is the requirement as
  written (for `module_api`, the module's `api`; for `scope`, the scope
  asked for; for `module_taken`, this feature's id; for `module_changed`,
  the installed module id, one entry per installed module id in byte order),
  and `have` is the zone's value as text, or `null` when it has none (for
  `scope`, the allowed scopes joined by `,`; for `module_taken`, the feature
  that owns the id, or `null` for a module without a feature; for
  `module_changed`, this bundle's module id or `null`). `runnable` is `true`
  exactly when `unmet` is empty. The two halves of condition 1 are separate
  kinds, `server_api` first.
- **`verify_signature`** — input `{ "archive_file", "signature", "keys" }`:
  the archive, the signature file's text, and the trusted keys in hex, upper
  or lower case.
  Result `{ "valid": true, "key" }`, the key that signed it, or `{ "valid":
  false, "code", "where", "message" }` with a [signature](#verifying) code.
- **`pack_signature`** — since 0.13.0, input `{ "archive_file" }`, a bundle
  that passes [checking](#checking-a-bundle). Result `{ "signature",
  "problem" }`: what a zone that installs it keeps, as [The pack's
  signature](#the-packs-signature) says. `signature` is the text of the
  pack's signature file when it verifies, else `null`; `problem` is `null`,
  or the pack format's `bad_signature_file` or `bad_signature` when the
  bundle has a file that fails.
- **`migrate`** — input `{ "feature_toml", "from_version", "settings" }`:
  a valid manifest's text, the installed version, and one arena's section,
  key → text. Result `{ "settings", "renamed", "dropped", "conflicts" }`: the
  section after [updating](#migrate), and the keys affected, each list in the
  order the steps ran. `renamed` holds `{ "from", "to" }` with `from` as the
  section spelled it; `dropped` and `conflicts` hold keys as the section
  spelled them. A `from_version` at or above the bundle's version changes
  nothing.

Checking never fails as an operation: a bad manifest or archive is a valid
result that says it is invalid. So this page defines no error codes.

## Security considerations

- A bundle puts code on someone else's server. Every check above runs before
  anything in it is used, and a zone runs them again however the bundle
  reached it, whoever checked it before.
- The archive rules are the pack format's: no links, no parent references,
  lower-case paths, sizes bounded by declared sizes and again while
  inflating, so unpacking a valid bundle cannot write outside its own
  directory on any file system.
- The embedded pack is pinned by its hash in `feature.toml` and checked with
  the pack format's own checks, so a bundle cannot carry a pack that would
  not pass on its own, and cannot swap the pack without changing the
  manifest.
- `[uses]` is enforced by the zone, not trusted: a module that declared no
  ledger access gets none, and one that declared a cap cannot pay out past
  it. What a bundle declares is what a zone owner reads before installing,
  so the two cannot differ.
- The module still runs in the [Lua sandbox](lua-sandbox.md) under the
  server's budgets: no files, network or processes, whatever the bundle
  declares.
- A [pack-only bundle](#pack-only-bundles) runs nothing on the server: what
  it adds to a zone is a pack, checked by the pack format's own rules, which
  clients check again and run in their own sandbox.
- Requirements are matched, never fetched: resolving does not download or
  install another bundle, so one bundle cannot pull in others on its own.
- `[migrate]` only renames and drops keys in the feature's own section; it
  cannot write a value, or touch another module's settings.
- `[owner]` only narrows: it lets a zone offer the feature to owners, and
  names the settings they may set, within bounds the module already allows.
  It cannot make a zone list the feature for owners, which only the zone's
  operator does, and it gives an owner nothing a sysop could not set.
- Nothing in a bundle decides who may install it, or where. Only a zone's
  owner installs a feature, through the [zone link](zone-link.md); the
  install request, not the bundle, says whether its pack is Required or
  Optional for players, and public arenas follow the pack format's
  [zone declaration](pack-format.md#zone-declaration) rule for that. A bundle can only narrow what it is allowed, through `[uses] scope`.
- A module id is the key to a module's settings and saved data, so a bundle
  cannot take an id another module uses, and an update cannot change it
  ([Module identity](#module-identity)). Updates and removal never touch
  saved data or ledger balances.
- A catalogue pins a bundle by the SHA-256 of its archive, and a zone
  refuses a bundle whose hash is not the one it was asked to install. Since
  0.2.0 a bundle also carries a [signature](#signatures): a checker that
  trusts only its publishers' keys refuses a bundle anyone else built, even
  one served with a matching hash by a catalogue that was broken into. A
  signature says who published a bundle, not that it is safe: the checks
  above and the sandbox still apply to every signed bundle.
- Signatures cover the archive's hash, which covers every byte of it,
  `feature.toml` and the embedded pack included.

## Changes

- **0.13.3** — Vectors: in `graphics.json`, `png-exactly-24` and
  `bmp-header-huge` expect the graphics slots their own fixtures declare.
  The first's slot has no `hint`, so it is `null`; the second lists both
  of its manifest's slots, `flag` then `beacon`. Their checks were right.
  The file's vectors move to 0.13.3.
- **0.13.2** — Wording: [NPC packs](#npc-packs) says an installed NPC
  pack's pack id is its bundle's `id`, the same at every version, and that
  each NPC pack an arena runs keeps its own.

- **0.13.1** — Wording: [The pack's signature](#the-packs-signature) says
  that a signature file another installed feature still vouches for stays,
  and that a rollback, at start included, puts back the file held before or
  its absence, as the zone link says. `{p}` for
  `pack_signature_undeclared` is the `.pack.sig` file's path.

- **0.13.0** — [The pack's signature](#the-packs-signature): a bundle may
  carry its pack's signature file, `pack/<pack_id>-<version>.pack.sig`,
  beside the pack. Checking a bundle does not read it; any other `.pack.sig`
  in `pack/` is the new `pack_signature_undeclared`, and a `.sig` file that
  is not a `.pack.sig` is `file_type`. A zone verifies it as a pack
  signature on its own, with the key it names, keeps it beside the pack
  when it verifies, and keeps none when it fails, installing the bundle as
  if the pack were unsigned. Installing or updating the bundle replaces the
  file the zone held beside the archive, removing it when the bundle's is
  absent or fails; removing the feature removes it, and a rollback restores
  it. A `.pack.sig` never counts for `pack_missing` or `pack_undeclared`.
  A checker older than 0.13.0 refuses a bundle that carries the file, as
  `file_type`. New operation `pack_signature`. Vectors in
  `pack-signature.json`.

- **0.12.4** — [What is signed](#what-is-signed) no longer says the
  signature is checked before anything in the archive is read: it can be
  checked without reading the archive, as pack-format 0.16.0 now says of a
  pack signature. No change to required behaviour or vectors.

- **0.12.3** — [Verifying](#verifying) says that a pack signature (pack-format
  0.15.0) fails as a bundle signature, with two `verify_signature` vectors: a
  pack signature file, and a pack-domain signature in a bundle signature
  file. No change to behaviour; the earlier vectors are unchanged.

- **0.12.2** — [Graphics slots](#graphics-slots) points to where object
  numbers are settled in an arena, the zone link's Clashes and the Lua
  server module API's Map objects, in place of the issues that were to
  settle them. Wording only.
- **0.12.1** — A PNG cut at 23 bytes and a PNG 0 pixels high
  (`graphics_image`), and the two header cases that are valid
  (`png-exactly-24`, `bmp-header-huge`) tagged `security` alone, since they
  are not refusals. [Graphics slots](#graphics-slots) points to the zone
  link's Feature graphics, which now defines how an arena wears pictures.
- **0.12.0** — [Graphics slots](#graphics-slots): `[[graphics_slot]]` declares
  the pictures an arena may pick for a mode, each a stock sheet the arena
  wears (`sheet`) or a level-file object the module drives (`object`, with
  `max_width` and `max_height`), with an optional stock picture in a new
  `graphics/` folder (PNG or BMP, at most 16, 1 MiB each). Adds the codes
  `bad_graphics_slot` (a manifest problem), `graphics_missing` and
  `graphics_undeclared` (step 10) and `graphics_image` and `graphics_size`
  (step 16); step 5 counts `graphics/`. **Consumers.** `parse_feature`'s
  `feature` has `graphics_slots`: a harness MUST emit it, and when
  comparing with results written before 0.12.0 a missing
  `graphics_slots` compares as `[]`. A 0.11 reader ignores
  `[[graphics_slot]]` as an unknown top-level field but refuses
  `graphics/` as `unexpected_path`, so a bundle with stock pictures needs
  a 0.12 zone. New vector file `graphics.json`.

- **0.11.1** — Step 13.6 says what happens when the pack's `[[setting]]` or
  `[[variant]]` was refused by the pack format: the pack still passes step
  13.2, but it then has no look settings ([Look](pack-format.md#look)), so
  each `look.` key in `[owner]` is `owner_mismatch`, with the reason `the
  pack has no such look setting.` It had said such a pack had failed step 2.
  New vector `look-owner-setting-refused`.

- **0.11.0** — Step 5 checks the `arena/` count after `media/`
  (`arena-too-many-files`). Step 4 gives `file_type` for misplaced or
  wrongly named NPC files and nested arena files (`npc-bad-ending`,
  `npc-nested`, `arena-nested`). More than 16 banners gives `too_many`
  (`banners-too-many`). An NPC error without a file uses `server/`
  (`npc-setting-clash`). Check banners without NPC kind after `store`
  and before `scope` (`banners-before-scope`).

- **0.10.0** — Rejects a leading `.` in `id` and `pack.id` (`invalid_id`),
  including `.` and `..`, so ids can be used as path components.

- **0.9.2** — The `id` field says that ids starting with `owner.` are
  reserved for owner installs, as the zone link (0.19.0) already refuses
  them. No change in behaviour.

- **0.9.1** — [NPC packs](#npc-packs) and the 0.9.0 entry link the zone
  link's [`set_arena_npc_pack`](zone-link.md#set_arena_npc_pack)
  (zone-link 0.19.0), the owner write they named. No change in behaviour.

- **0.9.0** — [NPC packs](#npc-packs): `kind = "npcs"` marks a bundle as an
  NPC pack, whose `server/` holds the NPC page's files (`npcs/*.npc.toml`,
  `loot/*.toml`, `quests/*.quest.toml`, `places.toml`, `rewards.toml`,
  `spawners.toml`); `check_feature` runs `check_npc_pack` on them (step
  14). A data-only pack has no module and may be installed by an arena's
  owner, unsigned, with the operator's leave, through the zone link's
  [`set_arena_npc_pack`](zone-link.md#set_arena_npc_pack); a pack with hooks has a module with `npc = true` and
  installs signed, as any module does. `[uses] banners` names the banner
  packs it grants from. A mode bundle names the NPC packs its module uses in
  `[requires] features`, and may carry an `arena/` folder with a map and
  level files, written into its arenas as the zone link's owner writes,
  with consent. Adds the codes `bad_kind` and `npc_not_required` (manifest
  problems), `npc_files_undeclared` and `arena_in_npc_pack` (step 10),
  `npc_kind_mismatch` and `npcs_not_required` (steps 11.8–11.9),
  `npc_pack_scripts`, `npc_pack_invalid` and `banners_not_used` (step 14),
  and `too_many_maps` and `arena_file_invalid` (step 15), and the file
  types and limits for the new files. **Consumers.** `parse_feature`'s `feature` has
  `kind` and `uses.banners`, and `check_feature`'s result has `npc_pack`: a
  harness MUST emit them, and when comparing with results written before
  0.9.0 a missing `kind` or `npc_pack` compares as `null` and a missing
  `banners` as `[]`. A 0.8 reader ignores `kind`, but refuses the new files
  as `file_type` and `[uses] banners` as `bad_uses`, so an NPC pack or a
  mode with `arena/` needs a 0.9 zone.

- **0.8.0** — `[owner] settings` may name a pack's [look
  settings](pack-format.md#look-settings) (pack-format 0.5.0) as
  `look.<key>`: an owner may then set them in their arena, a `choice` or
  `variant` narrowed by `choices` (ids), an `int`, `number` or `scale` by
  `min` and `max`. They are checked against the pack as step 13.6
  (`owner_mismatch`, with the reasons `the pack has no such look setting.`
  and `"{c}" is not a variant of the set "{s}".`). A 0.7 checker refuses a
  `look.` key as `bad_owner`, so a bundle that uses it needs a 0.8 zone.

- **0.7.1** — Two vectors fixed, no change in behaviour: in
  `pack-settings`, `map-path-max-text` writes the string `"8"` bare in its
  message, as the other cases write a string value, and
  `map-owner-over-max` is `min is greater than max.`, since an owner's
  `min` is checked against the entry's own `min` only (as `owner.json`'s
  `owner-min-over-max` checks `max`).

- **0.7.0** — A [pack choice](#pack-choices) may be a place on the map: a
  `point`, or a `path` with `min` and `max` on how many tiles, under any key
  but `layout` (1–24 of `a`–`z`, `0`–`9` and `_`, beginning with a letter),
  at most 8 pack choices. An arena's owner may set one when `[owner]` names
  it, a `path` narrowed by `min` and `max`. The zone writes its value to the
  pack's store as `feature.<key>` ([zone link](zone-link.md#pack-choices-in-the-store)
  from 0.15.0, [pack settings](pack-settings.md#zone-keys) from 0.3.0), so
  a pack with no module, a time trial say, can take its course from the
  arena's owner. `parse_feature` gives `{ "type" }` and `{ "type", "min",
  "max" }` for them. Bundles of 0.6.0 read the same.

- **0.6.0** — A `staged_regions` setting may be an [owner](#owner) setting,
  with `min` and `max` on how many stages, so an owner can set staged spawns
  (an escort's attackers and defenders, say). Each name in such a stage may
  be a rectangle of tiles, as the [zone
  link](zone-link.md#owner-feature-settings) says from 0.13.0. The
  `owner_mismatch` reason `a staged_regions setting cannot be an owner
  setting.` is gone. The fixture `owner-staged.feature.zip` is now accepted,
  with limits, and `owner-staged-range.feature.zip` is refused for a `max`
  above 16. A 0.5 checker refuses such a bundle with `owner_mismatch`, so a
  publisher who needs 0.5 checkers to accept it leaves the setting out of
  `[owner]`.
- **0.5.0** — Adds [pack choices](#pack-choices): `[pack_settings]`, whose
  one entry in this version, `layout`, is a choice among the embedded pack's
  [layouts](pack-format.md#layouts) (pack-format 0.4.0). A pack-only bundle
  may have them, and `[owner] settings` may name them with `choices` from
  the pack's layout ids. Adds the codes `bad_pack_settings` (a manifest
  problem), `pack_setting_clash` (step 11.7) and `no_layouts` (step 13.4),
  two `owner_mismatch` reasons and step 13.5; step 12 now allows pack
  choices in `[owner]`. **Consumers.** `parse_feature`'s `feature` has
  `pack_settings` and `check_feature`'s `pack` has `layouts`: a harness
  MUST emit them, and when comparing with results written before 0.5.0 a
  missing `pack_settings` compares as `{}` and a missing `layouts` as `[]`.
  A 0.4 reader ignores `[pack_settings]` as an unknown top-level field, so a
  bundle with it installs there without its choices. How a zone delivers a
  choice is for the zone link (subspace-foundation/subspace-extensions#145).
- **0.4.0** — Adds the [`[owner]`](#owner) table: whether the owner of an
  owned arena may install the feature, and which of its settings they may
  set, within narrower bounds. The codes `bad_owner` (a manifest problem)
  and `owner_mismatch` (checked against the module as step 11.6, and as
  step 12 for a bundle without a module; pack checks are now step 13), and
  `owner` in `parse_feature`'s `feature`, `null` when absent. Additive: a
  0.3 reader ignores `[owner]` as an unknown top-level field, so a bundle
  with it installs there as before, for staff only.

- **0.3.0** — Adds [pack-only bundles](#pack-only-bundles): a pack with no
  module and no native capability is now a valid bundle, a client-only
  feature, where 0.2.0 refused it with `no_server_half`. `no_server_half` is
  now only for a bundle with no module, no pack and no native capability, and
  its message says so. What installing, configuring, updating and removing
  one does, and that resolving such a bundle checks no server API and takes
  no module id. Signatures are unchanged. The vectors that 0.2.0 called
  "pack-only" (a pack with a native server half) are renamed
  `pack-native...`, and their fixture `pack-native.feature.zip`; the fixture
  that 0.2.0 named `no-server-half.feature.zip` is a valid pack-only bundle
  now, `pack-only.feature.zip`.
- **0.2.0** — Adds [signatures](#signatures): a detached Ed25519 signature
  file over the archive's hash, the `verify_signature` operation and its
  three codes. Archives and their checks are unchanged.
- **0.1.0** — First version.
