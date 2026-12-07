---
id: pack-settings
title: Pack settings
version: 0.1.0
status: draft
ops: [decode, encode, decode_entries, split, assemble, apply_write]
errors: [truncated, malformed]
---

# Pack settings

A zone keeps a small store of settings for each pack in each arena: where a
race's gates are, where a game's ring sits, what a shop sells. The zone's
staff change them in game, through the pack, and every client running the
pack in that arena receives them when it enters and again whenever they
change. The server keeps the settings on disk and checks who may change them,
but never reads them: each pack defines what its values mean. Its
conformance vectors are in
[`conformance/vectors/pack-settings/`](../conformance/vectors/pack-settings/).

One store serves every pack. A pack reads and writes it through the
[client API](lua-client-api.md#pack-settings), so a new pack that wants
zone-wide settings needs no new messages and no server code of its own.

## Compatibility

- `pack_settings` is capability `0x0C` of the
  [capability handshake](extension-packet.md#capabilities), with no value. A
  server grants it when it keeps a settings store.
- `SETTINGS` (`0x18`), `SETTINGS_SET` (`0x19`) and `SETTINGS_RESULT`
  (`0x1A`) are control messages (`pack_idx` `0xFFFF`) of the
  [extension frame](extension-packet.md#messages). The pack each one is about
  is named inside its body, by the receiver's `pack_idx`. Every frame is
  sent as a reliable datagram within the session's frame limit, never in a
  sized transfer, so frames arrive in the order they were sent, and in order
  with the arena entry around them. Settings larger than one frame are split
  into [chunks](#chunks).
- A server MUST NOT send these messages to a peer that was not granted
  `pack_settings`, and ignores `SETTINGS_SET` from one. A client that was not
  granted `pack_settings` MUST NOT send `SETTINGS_SET`.
- **Old clients.** A client that does not offer `pack_settings`, Continuum
  included, receives nothing from this page. Packs on it run on their own
  defaults (a course list in the pack, say), exactly as before the zone had
  settings. Nothing a zone stores changes how such a client plays.
- **Old servers.** A server without a store never grants the capability. A
  pack sees no settings ([`oss.settings()`](lua-client-api.md#pack-settings)
  returns `nil`) and cannot write any, and runs on its defaults.
- **Old packs.** A pack that does not use the API ignores the messages: the
  client holds the settings, and nothing calls the pack.
- **New packs on old clients.** A client that predates this page has no
  `oss.settings` function. A pack that wants to run there checks for it
  before calling it.

## Versions

This page is versioned like every page. A later minor version may append
fields to a body (receivers ignore bytes after the fields they know, as in
[message bodies](extension-packet.md#message-bodies)), add a status, or raise
a limit; it does not change the meaning of a field or a status. A change that
would is a new message or a new capability.

**What a value means belongs to its pack.** The server never parses a value,
and the store is keyed by pack id, not by pack version or archive hash, so
settings outlive the pack version that wrote them. A pack SHOULD put a
format version in what it writes (a prefix such as `v1|`, or a key of its
own), MUST treat every value as untrusted input, and SHOULD skip a value it
cannot read rather than fail. A pack that changes its format SHOULD keep
reading the old one, or write the new format under new keys.

## Limits

| What | Limit |
|---|---|
| Key | 1–32 bytes, each `a`–`z`, `0`–`9`, `.`, `_` or `-`. |
| Value | 1–8192 bytes, any bytes. |
| Keys per pack per arena | 64 |
| Bytes per pack per arena | 16384: the sum of every key's and value's length. |

A server refuses a write that would break a limit (`too_large`, `invalid`).
A receiver treats a `SETTINGS` that breaks one as `malformed`.

## Entries

The settings of a pack, and the changes of a write, are an **entries** list:

| Size | Type | Field | Meaning |
|---|---|---|---|
| 1 | u8 | `count` | Number of entries, 0–64. |
| … | entry × `count` | | Each below. |

Each entry:

| Size | Type | Field | Meaning |
|---|---|---|---|
| 1 | u8 | `key_len` | 1–32. |
| `key_len` | bytes | `key` | The key, by the rule in [Limits](#limits). |
| 2 | u16 | `value_len` | 0–8192. |
| `value_len` | bytes | `value` | The value. |

Keys are in strictly ascending byte order, so no key appears twice and every
list has one encoding. Little-endian. The list is exactly `1 + Σ(3 +
key_len + value_len)` bytes: fewer is `truncated`, more is `malformed`.

There are two kinds of list:

- **Settings** (in `SETTINGS`): `value_len` is 1–8192, `count` is 0–64, and
  the keys' and values' lengths sum to at most 16384.
- **Changes** (in `SETTINGS_SET`): `count` is 1–64. A `value_len` of 0
  deletes the key; deleting a key that is not set is not an error. Any other
  value replaces or adds the key.

A list that breaks these rules is `malformed`. The largest list is 16577
bytes (64 entries with every byte of the 16384 used).

```
02                count 2
06 63 6f 75 72 73 65   key "course"
03 00 61 62 63         value "abc"
04 6d 6f 64 65         key "mode"
01 00 32               value "2"
```

## Chunks

A list travels in one or more frames of the same message, each carrying a
**chunk**: a run of the list's bytes. Every chunk has the same fixed fields
before it, and:

| Size | Type | Field | Meaning |
|---|---|---|---|
| 2 | u16 | `total` | Length of the whole list, 1–16577. |
| 2 | u16 | `offset` | Where this chunk starts in the list. |
| 2 | u16 | `chunk_len` | Bytes in this chunk, at least 1. |
| `chunk_len` | bytes | `chunk` | The bytes. |

`offset + chunk_len` above `total` is `malformed`.

**Sending.** A sender sends a list's chunks in order, back to back, starting
at offset 0, with no other chunk of the same message between them. Each
chunk is as long as the frame limit allows, the last one taking what is
left: with the default frame limit of 480 bytes, 8 bytes of frame header and
13 bytes of fixed fields, a chunk holds up to 459 bytes. The `split`
operation gives the frames.

**Receiving.** A receiver assembles each message's lists:

- A chunk at offset 0 starts a new list, dropping any list of that message
  not yet complete.
- A chunk at another offset continues the list being assembled. Its fixed
  fields and `total` MUST equal the first chunk's, and its `offset` MUST equal
  the bytes received so far. Otherwise the chunk is `malformed`, and the
  list being assembled is dropped with it.
- The list is complete when it holds `total` bytes. It is then decoded as
  [entries](#entries); an error drops it.

A server assembles each player's writes separately. A client assembles
`SETTINGS` for all packs in one stream, since a server sends one list at a
time.

## Messages

All three bodies follow the extension packet's
[message body rules](extension-packet.md#message-bodies): little-endian, and
bytes after the last field this page defines are ignored. The `pack_idx` in a
body is the receiver's pack index from `CAPS_ACK` or `PACK_LIST`, 0–`0xFFFE`;
`0xFFFF` is `malformed`. A receiver drops a message about a `pack_idx` that
was not assigned in the session.

### `SETTINGS` (S2C, 0x18)

The whole of one pack's settings in the arena the player is in.

| Size | Type | Field | Meaning |
|---|---|---|---|
| 2 | u16 | `pack_idx` | The pack. |
| 4 | u32 | `revision` | The settings' revision: 0 when nothing was ever written for this pack in this arena, then one more for every accepted write. |
| 1 | u8 | `flags` | Bit 0 **can_write**: this player may change these settings now. Bits 1–7 reserved: senders set them to 0, receivers ignore them. |
| 6 + | | chunk | A [chunk](#chunks) of a settings [entries](#entries) list. |

```
40 01 18 00 ff ff 16 00                     SETTINGS, control, len 22
02 00                                       pack_idx 2
07 00 00 00                                 revision 7
01                                          can_write
09 00 00 00 09 00                           total 9, offset 0, chunk 9
01 04 6d 6f 64 65 01 00 32                  1 entry: "mode" = "2"
```

**When a server sends it.** To a player granted `pack_settings`:

- **On entering an arena:** once the player is in the arena, one `SETTINGS`
  for every pack in the player's session, after the arena's entry packets.
  For a pack with nothing stored, that is revision 0 and an empty list (one
  chunk, `total` 1, `00`). So a client holds the arena's settings for every
  pack it may run, including packs it downloads later, and knows the arena
  has none rather than waiting for them.
- **On a change:** after accepting a write, to every player in the arena who
  was granted `pack_settings` and whose session has the pack, before the
  writer's `SETTINGS_RESULT`.
- **When a player's right to write changes,** a server SHOULD send that
  player the pack's `SETTINGS` again, with the same revision and the new
  `can_write`.

A server MUST NOT send `SETTINGS` for an arena other than the one the player
is in. The settings are the same for everyone in the arena; only `can_write`
differs from player to player.

**What a client does.** A completed `SETTINGS` replaces everything the client
held for that pack. A client discards all the settings it holds when the
player leaves the arena, and before entering another. Because frames arrive
in order, settings for the new arena always come after that.

`can_write` is a hint for the pack's interface (whether to offer a setup
mode). The server decides every write itself.

### `SETTINGS_SET` (C2S, 0x19)

A change to one pack's settings in the player's arena.

| Size | Type | Field | Meaning |
|---|---|---|---|
| 2 | u16 | `pack_idx` | The pack. |
| 1 | u8 | `request` | Chosen by the client, 1–255, returned in the answer. 0 is `malformed`. |
| 4 | u32 | `base` | The revision the client's change was made against. |
| 6 + | | chunk | A [chunk](#chunks) of a changes [entries](#entries) list. |

```
40 01 19 00 ff ff 17 00                     SETTINGS_SET, control, len 23
02 00                                       pack_idx 2
05                                          request 5
07 00 00 00                                 base revision 7
0a 00 00 00 0a 00                           total 10, offset 0, chunk 10
02 01 61 01 00 31 01 62 00 00               "a" = "1", delete "b"
```

A client has at most one write waiting for an answer per pack, and SHOULD
have at most one in all.

### `SETTINGS_RESULT` (S2C, 0x1A)

The answer to a `SETTINGS_SET`.

| Size | Type | Field | Meaning |
|---|---|---|---|
| 2 | u16 | `pack_idx` | The pack. |
| 1 | u8 | `request` | The write's `request`. |
| 1 | u8 | `status` | Below. |
| 4 | u32 | `revision` | After `ok`, the new revision; otherwise the current one (0 when unknown). |

| status | Name | Meaning |
|---|---|---|
| 0 | `ok` | Written. The new `SETTINGS` came first. |
| 1 | `denied` | This player may not change this pack's settings here. |
| 2 | `stale` | `base` is not the current revision: someone else wrote first. The current settings are in the last `SETTINGS`. |
| 3 | `too_large` | The result would break a [limit](#limits). |
| 4 | `invalid` | The changes could not be assembled or decoded. |
| 5 | `unavailable` | Not now: the player is not in an arena, the server could not save, or the store is off for this pack or arena. |
| 6 | `busy` | Too many writes; try again later. |

A status above 6 is `malformed`.

```
40 01 1a 00 ff ff 08 00  02 00 05 00 08 00 00 00   pack 2, request 5: ok, revision 8
```

## How a server keeps the store

- **Scope.** A store holds one entries list and one revision per pack id per
  arena. A server whose arenas share their configuration by base name (`duel`
  for `duel1`, `duel2`) SHOULD share the store the same way. A server MAY
  keep the store off for some packs or arenas; writes there are
  `unavailable`, and players are still sent revision 0.
- **Who may write.** The server decides, for every write, from what it knows
  about the player: by default the zone's staff (a staff group or a
  capability the operator gives). It MAY decide per pack and per arena. It
  MUST NOT trust anything the client says about its rights.
- **Order of checks.** A server checks a completed write in this order and
  answers the first that fails: `denied`, `invalid` (the list), `stale`,
  `too_large`. `busy` and `unavailable` may come first, before the write is
  examined. The `apply_write` operation checks the four.
- **Applying.** The changes are applied together or not at all: each key
  with a value replaces or adds that key, each with an empty value deletes
  it. An accepted write raises the revision by one, even if it changed
  nothing, and is saved before the server answers. A server MUST keep the
  settings and the revision across restarts: a revision never goes back. A
  store at revision `0xFFFFFFFF` takes no more writes (`unavailable`).
- **Unfinished writes.** A server keeps at most one write in assembly per
  player. It drops it when the player leaves the arena or sends a new first
  chunk, and MAY drop it after 10 seconds without a chunk. A chunk that
  breaks the [chunk rules](#chunks) is answered `invalid`, with the
  `request` of the chunk. A server answers every completed write.
- **Rate.** A server MAY limit writes per player and answer `busy` beyond
  the limit.
- **Record.** A server SHOULD log every accepted write: who, which pack and
  arena, and the new revision.

## Operations

- **`decode`** — input `{ "msg", "body_hex" }`, `msg` being `"settings"`,
  `"settings_set"` or `"settings_result"`, and `body_hex` the message body
  (after the frame header). The result is:
  - `settings`: `{ "pack_idx", "revision", "can_write", "total", "offset",
    "chunk_hex" }`
  - `settings_set`: `{ "pack_idx", "request", "base", "total", "offset",
    "chunk_hex" }`
  - `settings_result`: `{ "pack_idx", "request", "status", "revision" }`,
    `status` being the lower-case name.
- **`encode`** — input `{ "msg", "message" }`, `message` in the shape
  `decode` returns; the result is `{ "body_hex" }`. Encoding refuses what
  decoding would refuse.
- **`decode_entries`** — input `{ "kind", "list_hex" }`, `kind` being
  `"settings"` or `"changes"`. The result is `{ "entries" }`, a list of
  `{ "key", "value_hex" }` in order.
- **`split`** — input `{ "msg", "message", "entries", "max_frame"? }`:
  `msg` is `"settings"` or `"settings_set"`, `message` its fixed fields
  (`pack_idx`, `revision`, `can_write`, or `pack_idx`, `request`, `base`),
  `entries` the list as `decode_entries` returns it, of the kind the message
  carries, and `max_frame` the frame limit (default 480). The result is
  `{ "bodies" }`: the body of every frame, in order, as [Sending](#chunks)
  says. An `entries` that breaks the rules is `malformed`.
- **`assemble`** — input `{ "msg", "bodies" }`: the bodies of the frames of
  one message a receiver got, in order. Each is decoded (its errors apply)
  and assembled as [Receiving](#chunks) says; the first error is the result.
  Otherwise the result is `{ "lists", "pending" }`: every list completed, in
  order, each as `decode` returns its first chunk without `total`, `offset`
  and `chunk_hex` but with `entries`; and whether a list is still being
  assembled after the last body.
- **`apply_write`** — input `{ "settings", "write", "may_write" }`:
  `settings` is `{ "revision", "entries" }`, the store; `write` is
  `{ "base", "list_hex" }`, a completed changes list; `may_write` whether the
  writer may write. The result is `{ "status", "revision", "entries" }`: the
  [first check](#how-a-server-keeps-the-store) that fails, or `ok`, with the
  store after it.

## Errors

- **`truncated`** — the body or list ended before a field it needs.
- **`malformed`** — a field outside its allowed values, a list that breaks
  the [entries](#entries) or [limits](#limits) rules, or a chunk that breaks
  the [chunk rules](#chunks).

## Security considerations

- Every write is checked by the server, against its own idea of the player's
  rights. `can_write` only shapes a pack's menus.
- Values are opaque to the server and untrusted to the client. A pack
  validates what it reads, as it would a file from the network; the client
  API hands them over as plain strings.
- Settings are visible to every player in the arena who runs the pack.
  Nothing secret belongs in them.
- The limits bound what a zone stores and sends: at most 16577 bytes per
  pack per arena entry, in chunks a client assembles one at a time. A
  receiver checks `total`, `chunk_len` and `count` against the limits and the
  bytes present before allocating.
- A server bounds unfinished writes (one per player) and MAY rate-limit
  writes. A client cannot make the server send settings to anyone but the
  players already in its arena.

## Changes

- **0.1.0**: First version.
