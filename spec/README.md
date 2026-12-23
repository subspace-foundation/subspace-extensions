# The specification

One Markdown page per feature. Each page is versioned on its own and has its own
directory of conformance vectors, `conformance/vectors/<page id>/`.

## Pages

| Page | Version | Status | Vectors |
|---|---|---|---|
| [Extension packet and capability handshake](extension-packet.md) | 0.16.0 | draft | [extension-packet](../conformance/vectors/extension-packet/) |
| [Voice Menu DATA messages](voice-menu.md) | 0.2.0 | draft | [voice-menu](../conformance/vectors/voice-menu/) |
| [Lua sandbox](lua-sandbox.md) | 0.4.0 | draft | [lua-sandbox](../conformance/vectors/lua-sandbox/) |
| [Lua client pack API](lua-client-api.md) | 0.18.0 | draft | [lua-client-api](../conformance/vectors/lua-client-api/) |
| [Lua server module API](lua-server-api.md) | 0.14.0 | draft | [lua-server-api](../conformance/vectors/lua-server-api/) |
| [Pack format, zone declaration, download and cache](pack-format.md) | 0.14.0 | draft | [pack-format](../conformance/vectors/pack-format/) |
| [Extended positions (POS_EXT)](positions-ext.md) | 0.1.0 | draft | [positions-ext](../conformance/vectors/positions-ext/) |
| [Position rate](position-rate.md) | 0.2.0 | draft | [position-rate](../conformance/vectors/position-rate/) |
| [Compression of large reliable packets](compression.md) | 0.1.0 | draft | [compression](../conformance/vectors/compression/) |
| [Tile layer (TILE_LAYER)](tile-layer.md) | 0.1.1 | draft | [tile-layer](../conformance/vectors/tile-layer/) |
| [Ship visuals (SHIP_VISUAL) and ship sheets](ship-visual.md) | 0.4.1 | draft | [ship-visual](../conformance/vectors/ship-visual/) |
| [Lighting packs](lighting.md) | 0.1.0 | draft | [lighting](../conformance/vectors/lighting/) |
| [Shop DATA messages](shop.md) | 0.3.0 | draft | [shop](../conformance/vectors/shop/) |
| [Command discovery](commands.md) | 0.1.0 | draft | [commands](../conformance/vectors/commands/) |
| [Matchmaking DATA messages](matchmaking.md) | 0.2.0 | draft | [matchmaking](../conformance/vectors/matchmaking/) |
| [Player card DATA messages](player-card.md) | 0.1.0 | draft | [player-card](../conformance/vectors/player-card/) |
| [Zone link](zone-link.md) | 0.29.1 | draft | [zone-link](../conformance/vectors/zone-link/) |
| [Hill DATA messages](hill.md) | 0.1.0 | draft | [hill](../conformance/vectors/hill/) |
| [Bots DATA messages](bots.md) | 0.4.0 | draft | [bots](../conformance/vectors/bots/) |
| [Pack settings](pack-settings.md) | 0.4.0 | draft | [pack-settings](../conformance/vectors/pack-settings/) |
| [Name effects DATA messages](name-effects.md) | 0.1.0 | draft | [name-effects](../conformance/vectors/name-effects/) |
| [Game HUD DATA messages](game-hud.md) | 0.3.1 | draft | [game-hud](../conformance/vectors/game-hud/) |
| [Feature bundles](feature-bundle.md) | 0.12.1 | draft | [feature-bundle](../conformance/vectors/feature-bundle/) |
| [A pilot's own graphics](own-graphics.md) | 0.1.0 | draft | [own-graphics](../conformance/vectors/own-graphics/) |
| [NPC packs](npc.md) | 0.18.1 | draft | [npc](../conformance/vectors/npc/) |
| [Animated banners](banners.md) | 0.1.0 | draft | [banners](../conformance/vectors/banners/) |

Add a row to the table when a page merges.

## Rules every page follows

**File and id.** A page is `spec/<id>.md`, where `<id>` is lower case, digits
and hyphens. The id never changes once merged: vectors, implementations and the
capability handshake refer to it. Pages are flat files in `spec/`; no
subdirectories.

**Front matter.** Every page starts with YAML front matter, checked against
[spec-page.schema.json](../conformance/schema/spec-page.schema.json):

```yaml
---
id: example-feature
title: Example feature
version: 0.1.0
status: draft          # draft | stable | deprecated; 0.x cannot be stable
ops: [decode, encode]  # operations its vectors may use
errors: [truncated]    # error codes its vectors may expect
---
```

`ops` and `errors` are the page's interface to the vectors. Each op is one thing
an implementation's test harness can do with a case's `input` (decode these
bytes, parse this manifest, run this script), and each error is a reason it can
refuse. Define every op and error in the page's text. The checker refuses a
vector that uses an op or error the front matter does not list.

**Normative language.** MUST, MUST NOT, SHOULD, SHOULD NOT and MAY are used as
in RFC 2119, in capitals, and only where a requirement is meant. Everything
else is explanation.

**Byte layouts** are tables of offset, size, type and meaning, little-endian
unless the page says otherwise (as the original protocol is), with at least one
worked example in hex. Every worked example is also a vector.

**Headings are anchors.** A vector's `section` names the heading it tests by
its GitHub anchor (lower case, spaces to hyphens, punctuation dropped). Renaming
a heading breaks those vectors, and the checker will say so.

**Invented values only.** Names, addresses, keys and captures in examples are
made up for the page. See the disclosure rule in
[CLAUDE.md](../CLAUDE.md#what-must-never-reach-this-repository).

Start from [_template.md](_template.md).
