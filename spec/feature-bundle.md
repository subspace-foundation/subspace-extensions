---
id: feature-bundle
title: Feature bundles
version: 0.1.0
status: draft
ops: [parse_feature, check_feature, resolve, migrate]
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

## Archive layout

A bundle is a zip archive, named `<id>-<version>.feature.zip` where a file
name is needed. Its root holds:

```
feature.toml                 required: the bundle's manifest
server/                      the module, when the bundle has one
  module.toml                required in server/: the module manifest
  main.lua                   required in server/: the module's main chunk
  scripts/                   optional: the module's other scripts (.lua)
pack/                        the pack, when the bundle has one
  <pack_id>-<version>.zip    exactly one file: an unchanged pack archive
README.md                    optional: shown by a catalogue
CHANGELOG.md                 optional: shown by a catalogue
media/                       optional: pictures shown by a catalogue
```

Nothing else may appear at the root (`unexpected_path`), and nothing else may
appear in `server/` (`unexpected_path`). Directory entries in the zip are
allowed and ignored.

A bundle has a module, a pack, or both. A bundle without a module MUST name at
least one native capability in [`[requires]`](#requires) `server`: that
capability is its server half, built into the zone (`no_server_half`).

### File types

| Where | Extensions |
|---|---|
| `server/` (`module.toml`, `main.lua`) and `server/scripts/` | `toml` (only `server/module.toml`), `lua` |
| `pack/` | `zip` |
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
| `README.md`, `CHANGELOG.md` | 64 KiB (65 536 bytes) each, declared size | `file_too_large` |
| One file in `media/` | 1 MiB (1 048 576 bytes), declared size | `file_too_large` |
| Files in `media/` | 16 | `too_many_files` |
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
ledger = { earn_per_player_hour = 500, spend = false, items = [] }
store = "module"
scope = ["arena"]

[migrate]
"0.2.0" = { rename = { RoundTime = "RoundSecs" }, drop = ["OldMode"] }
```

| Field | Required | Type | Rule |
|---|---|---|---|
| `id` | yes | text | 1–64 of `a`–`z`, `0`–`9`, `.`, `_`, `-`, as a pack id. Unique per feature. |
| `version` | yes | text | `major.minor.patch`, as a pack's `version`. One version for the whole bundle. |
| `name` | yes | text | 1–64 characters, shown to zone owners. |
| `summary` | yes | text | 1–200 characters: one line on what it does. |
| `license` | yes | text | 1–64 characters, for example an SPDX id. |
| `authors` | no | list of text | At most 16, each 1–64 characters. Default `[]`. |
| `homepage` | no | text | 1–256 characters, starting `https://` or `http://`. |
| `module` | no | text | `"server/"`: the bundle has a module. The only value in this version. |
| `pack` | no | table | The bundle's pack; see [The pack](#the-pack). |
| `[requires]` | no | table | See [Requires](#requires). |
| `[uses]` | no | table | See [Uses](#uses). |
| `[migrate]` | no | table | See [Migrate](#migrate). |

Fields this page does not define are ignored, so later versions can add them.
In an archive, `module` is set exactly when `server/` holds files
(`module_missing`, `module_undeclared`), and `pack` is set exactly when
`pack/` holds files (`pack_missing`, `pack_undeclared`).

### The pack

`pack` is an inline table:

| Key | Required | Type | Rule |
|---|---|---|---|
| `id` | yes | text | A pack id, the embedded pack's `pack_id`. |
| `version` | yes | text | A version, the embedded pack's `version`. |
| `sha256` | yes | text | 64 lower-case hex digits: SHA-256 over the embedded archive's bytes, its [pack identity](pack-format.md#pack-identity). |
| `cosmetic` | no | boolean | The embedded pack's `cosmetic`. Default `false`. |

The pack keeps its own version: a pack that does not change between two
versions of a feature keeps its version and its hash, so clients that already
hold it download nothing.

The module's version is the bundle's: `server/module.toml`'s `version` MUST
equal `version` (`version_mismatch`). The module has no identity apart from
its bundle.

### Requires

| Key | Type | Rule |
|---|---|---|
| `server_api` | text | A [version range](#version-ranges) over the [Lua server module API](lua-server-api.md): the API versions the module runs on. Required when the bundle has a module, not allowed without one (`bad_requires`). |
| `client_api` | text | A version range over the [Lua client pack API](lua-client-api.md). Optional, and only with a pack (`bad_requires`). |
| `server` | list of text | Native capabilities the zone must have, each a [capability requirement](#capability-requirements). At most 16. Default `[]`. |
| `features` | list of text | Other bundles the zone must have installed, each a [feature requirement](#feature-requirements). At most 16, not this bundle's own id. Default `[]`. |

`client_api` is for catalogues: a zone does not run the pack, so it does not
check it. A client checks the pack's own `api_version` when it loads it.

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
| `ledger.spend` | boolean | Whether the module may take from players. Default `false`. |
| `ledger.items` | list of text | Item ids the module may give or take, each 1–32 of `a`–`z`, `0`–`9`, `_`, `-`. At most 32. Default `[]`. |
| `store` | text | `"none"` or `"module"`: whether the module keeps [saved data](lua-server-api.md#saved-data). Default `"none"`. |
| `scope` | list of text | Where it may be installed: one or both of `"zone"` (every arena, including new ones) and `"arena"` (chosen arenas), no repeats. Default `["zone", "arena"]`. |

A key or value that breaks a rule is `bad_uses`, and so is a key `[uses]` or
`ledger` does not define: unlike other fields, an unknown use is refused,
because a zone cannot enforce a limit it does not know. Values are checked in
the order of the table, then unknown keys in byte order; `scope` may not be
empty.

A zone that installs a bundle:

- MUST give its module no ledger access unless `ledger` is set, and then no
  more than it declares: earnings past `earn_per_player_hour` for a player in
  any hour, any spending when `spend` is `false`, and any item not in `items`
  are refused by the ledger, as its own page defines;
- with `store = "none"`, MUST make `store.set` a runtime error and
  `store.get` return `nil` for the module;
- MUST refuse to install it with a scope not in `scope`.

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

1. Each `rename` pair, in byte order of the old key: a setting whose key
   matches the old key without regard to case is renamed to the new key, keeping its value. If a
   setting with the new key (any case) is already there, it is kept and the
   old one is dropped instead; that is a `conflict`.
2. Each `drop` key: a setting whose key matches it without regard to case is
   removed.

A zone applies this to each arena's section, then checks the result against
the new module's settings as [Reading settings](lua-server-api.md#reading-settings)
says. Settings the new manifest does not declare give their usual `unknown`
warnings.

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
   `file_too_large`). A directory entry is checked for the first five only.
   The pack format's [zip rules](pack-format.md#zip-rules) apply unchanged.
5. More than 16 files in `media/`: `too_many_files`.
6. The declared uncompressed sizes add up to more than 16 MiB:
   `too_large_unpacked`.
7. No `feature.toml`: `missing_manifest`.
8. Every file is read and checked against the zip directory: `corrupt`.
9. `feature.toml`, as in [Manifest fields](#manifest-fields), with the
   codes of [Manifest problems](#manifest-problems). A manifest that is not
   UTF-8 is `toml_syntax`.
10. The layout against the manifest: `module_missing`, `module_undeclared`,
    `pack_missing`, `pack_undeclared`, `no_server_half`, in that order.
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
       equal (`module_pack_mismatch`).
12. With a pack:
    1. the archive's SHA-256 equals `pack.sha256` (`pack_hash`);
    2. the archive passes the pack format's [archive checks](pack-format.md#archive-checks),
       with the checker's script API and extension protocol set to the
       highest it knows (`pack_invalid`);
    3. its manifest's `pack_id`, `version` and `cosmetic` equal `pack.id`,
       `pack.version` and `pack.cosmetic` (`pack_mismatch`).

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
`media/`.

### Layout problems

| Code | Where | Message |
|---|---|---|
| `module_missing` | `module` | feature.toml names a module, but the bundle has no server/ folder. |
| `module_undeclared` | `module` | The bundle has a server/ folder, but feature.toml does not set module = "server/". |
| `pack_missing` | `{p}` | feature.toml names the pack {v}, but the bundle has no {p}. |
| `pack_undeclared` | `{p}` | {p} is in pack/, but feature.toml does not name it as the bundle's pack. |
| `no_server_half` | `requires.server` | The bundle has no module, so [requires] server must name the capability that is its server half. |
| `missing_module_manifest` | `server/module.toml` | The bundle has no server/module.toml. |
| `missing_main` | `server/main.lua` | The bundle has no server/main.lua. |
| `module_invalid` | `server/module.toml` | server/module.toml is not a valid module manifest ({d}). |
| `version_mismatch` | `server/module.toml` | server/module.toml has version "{v}", but the bundle is version "{s}". |
| `api_mismatch` | `server/module.toml` | server/module.toml is written for server API {v}, which [requires] server_api "{s}" does not admit. |
| `module_pack_mismatch` | `server/module.toml` | server/module.toml sends its data as pack "{v}", but the bundle's pack is "{s}". |
| `pack_hash` | `{p}` | {p} does not match pack.sha256 in feature.toml. |
| `pack_invalid` | `{p}` | {p} is not a valid pack: {d} |
| `pack_mismatch` | `{p}` | {p} has {f} "{v}", but feature.toml says "{s}". |

`{p}` is the pack's path, `pack/<id>-<version>.zip`: for `pack_missing` the
path `pack` names, for the other pack codes the path in the archive. For
`pack_missing`, `{v}` is `<id> <version>`. `{d}` is the inner problem: for
`module_invalid`, the [Lua server module API](lua-server-api.md#errors)'s
code, `bad_manifest`; for `pack_invalid`, the pack format's own message for
the pack's first problem, unchanged. `pack_mismatch` names the first field
that differs, in the order `pack_id`, `version`, `cosmetic`: `{f}` is that
field, `{v}` the pack's value and `{s}` the manifest's, booleans written
`true` and `false`.

### Manifest problems

Validation of `feature.toml` stops at the **first** problem, checking fields
in the order of the [table](#manifest-fields), and within `pack`,
`[requires]`, `[uses]` and `[migrate]` in the order of their own tables and
then of their entries. `[migrate]` entries are checked in byte order of their
keys, and within one entry its keys before its `rename` pairs and `drop`
keys.

| Code | Message |
|---|---|
| `toml_syntax` | feature.toml is not valid TOML. |
| `missing_field` | feature.toml is missing the required field "{f}". |
| `wrong_type` | {f} must be {t}. |
| `invalid_id` | {f} "{v}" is not a valid id: use lowercase letters, digits, ".", "_" or "-" (at most 64). |
| `invalid_version` | {f} "{v}" is not a version like "1.0.0" (each part at most 65535). |
| `bad_length` | {f} must be {lo} to {hi} characters long. |
| `too_many` | {f} may list at most {n} entries. |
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

Placeholders: `{f}` is the field's dotted name (`pack.id`, `requires.server_api`,
`requires.server entry` for one item of that list, `each of authors` for one
author); `{v}` is the offending value as written; `{t}` is `text`, `a whole
number`, `a list of text`, `a table` or `true or false`; `{lo}`, `{hi}`, `{n}`
are decimal numbers. `where` is the field's dotted name without ` entry` or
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
   minor no newer).
2. **`capability`**: each `[requires] server` entry is satisfied: the zone has
   the capability, at the version given or newer.
3. **`feature`**: each `[requires] features` entry is satisfied: the feature
   is installed, at a version in the range.
4. **`scope`**: the scope asked for is in `[uses] scope`.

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
  `ledger` (`null` when absent, else all three members), `store` and
  `scope`; `migrate` as a table of version → `{ "rename", "drop" }` with
  both members (`{}` and `[]` when absent); `pack` with `cosmetic`.
- **`check_feature`** — input `{ "archive_file" }`. Result `{ "valid": true,
  "archive_sha256_hex", "feature", "module", "pack" }`, where `feature` is as
  for `parse_feature`, `module` is `{ "id", "version", "api" }` from
  `server/module.toml` or `null`, and `pack` is `{ "path",
  "archive_sha256_hex", "content_hash_hex" }` for the embedded pack or
  `null`; or the invalid shape. For `module_invalid` and `pack_invalid` the
  invalid result also has `"inner"`: the inner problem's code, `bad_manifest`
  or a pack format code.
- **`resolve`** — input `{ "feature_toml", "module_api", "zone", "scope" }`.
  `feature_toml` is a valid manifest's text; `module_api` is the module's
  `api` (`null` without a module); `zone` is `{ "server_api", "capabilities":
  { name: version }, "features": { id: version } }`; `scope` is `"zone"` or
  `"arena"`. Result `{ "runnable", "unmet" }`: `unmet` lists every condition
  that does not hold, in the order of [Resolving](#resolving-against-a-zone)
  and then of the entries, each `{ "kind", "name", "need", "have" }`. `kind`
  is `server_api`, `module_api`, `capability`, `feature` or `scope`. `name`
  is the capability or feature, or `null`. `need` is the requirement as
  written (for `module_api`, the module's `api`; for `scope`, the scope
  asked for), and `have` is the zone's value as text, or `null` when it has
  none (for `scope`, the allowed scopes joined by `,`). `runnable` is `true`
  exactly when `unmet` is empty. The two halves of condition 1 are separate
  kinds, `server_api` first.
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
- Requirements are matched, never fetched: resolving does not download or
  install another bundle, so one bundle cannot pull in others on its own.
- `[migrate]` only renames and drops keys in the feature's own section; it
  cannot write a value, or touch another module's settings.
- Signing is not in this version. A catalogue pins a bundle by the SHA-256 of
  its archive, and a zone refuses a bundle whose hash is not the one it was
  asked to install.

## Changes

- **0.1.0** — First version.
