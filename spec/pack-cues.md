---
id: pack-cues
title: Pack sound and music cues
version: 0.1.0
status: draft
ops: [decode, encode]
errors: [truncated, malformed]
---

# Pack sound and music cues

A zone sometimes wants a pack's own audio to play at a moment only the
server knows: a boss's music when its encounter engages, a victory track
when it falls, a sting when a quest step is done. A **cue** tells the
client to play, loop or stop one sound or music track from a pack's
`sounds/`. The client plays it itself, so a pack needs no script for its
cues: an NPC pack's client half can be audio alone.

This page defines the `CUE` message and the `pack_cues` capability, and how
a client plays a cue. Servers and clients both implement it.

## Compatibility

- **Classic clients** never see a cue. A server SHOULD also say in ordinary
  arena messages anything a player must know: a cue only adds sound.
- **Extension clients.** A server sends `CUE`
  ([extension-packet](extension-packet.md#messages) type `0x21`) only to a
  client it granted [`pack_cues`](extension-packet.md#capabilities)
  (`0x13`), and only on the `pack_idx` of a pack that client holds. A client
  that was not granted `pack_cues` ignores a `CUE`. A client drops a `CUE`
  whose `pack_idx` was not assigned in this session, or names a pack it has
  not loaded (still downloading, or failed): it is not kept for later.
- **No manifest field.** A pack does not declare that it can be cued: the
  `pack_idx` names the pack, and the server half of a pack chooses whether
  to send cues. Capability `0x13` is the whole gate.
- **A pack plays only its own audio.** A cue names a sound of the pack on
  whose `pack_idx` it comes, never another pack's, as lua-client-api's
  [sound and music](lua-client-api.md#sound-and-music-api-2) keeps each
  pack to its own files.

## `CUE` (S2C, 0x21)

Sent in reliable datagrams on the pack's `pack_idx` (not `0xFFFF`), within
the frame limit, never in a sized transfer.

| Size | Type | Field | Meaning |
|---|---|---|---|
| 1 | u8 | `version` | 0. Any other value is `malformed`. |
| 1 | u8 | `op` | 0 `play`, 1 `loop`, 2 `stop`. Above 2 is `malformed`. |
| 1 | u8 | `kind` | 0 `sound`, 1 `music`. Above 1 is `malformed`. |
| 1 | u8 | `name_len` | 0–64. |
| `name_len` | | `name` | A sound of the pack: the stem of a file directly in its `sounds/` folder (no subfolder), without its extension, in `a`–`z`, `0`–`9`, `_` and `-`. |

A `name` that is empty is `malformed`, except in a music `stop`, where it
may be empty (a pack has one track). A `name` with another character is
`malformed`. Bytes after `name` are ignored, as in [extension message
bodies](extension-packet.md#message-bodies).

```
00                version 0
01                loop
01                music
08                name, 8 bytes
76 65 73 70 65 72 2d 31   "vesper-1"
```

## Playing a cue

The client finds `sounds/<name>` with the extension `ogg`, `wav` or `wa2`
([pack format](pack-format.md#file-types)), in that order, in the pack. The
first that exists is the cue's file: if it cannot be decoded, or is outside
the [sound limits](pack-format.md#sound-limits), the cue plays nothing, and
the client does not try the next extension. Only a file directly in
`sounds/` whose stem fits `name`'s characters can be cued; others can still
be played by the pack's own script.

The client plays it under lua-client-api's [sound and music (API
2)](lua-client-api.md#sound-and-music-api-2) rules, whatever the pack's own
`api_version`:

- **`sound`:** `play` plays it once and `loop` plays it again and again, as
  the pack's sound with the key `name`, so a later cue with the same name
  replaces it; `stop` stops the pack's sound with that key. It plays at the
  "Pack sounds" level. The 10-second cap on a pack's sounds applies to each
  pass of a loop, not to the loop as a whole.
- **`music`:** `play` makes it the pack's track, played once, and `loop` the
  pack's track, repeated, with lua-client-api's default `fade` and
  `crossfade`; `stop` stops the pack's track, falling to silence over the
  default `fade`, whatever `name` says. It plays at the "Pack music" level.
  With "Allow pack music" off, a music cue is dropped: it is not kept for
  when the player allows music again.
- **Loops** (sound or music) run until a `stop` cue, a replacement (a cue
  or a script call with the same key, or a new track), eviction by the
  limits below, or the pack stopping. For a pack with no code, stopping
  includes the player leaving the arena.
- **Limits.** Cues share lua-client-api's limits with the pack's own script
  calls, counted together:
  - 8 sound starts a second (a `play` or `loop` of a `sound`); a start past
    them is dropped;
  - 16 of the pack's sounds playing at once; a 17th stops the one that
    started longest ago;
  - 2 music changes a second (`play`, `loop` or `stop` of `music`), counted
    as `oss.music` counts them; a change past them is dropped.
- **A name the pack doesn't have** is ignored. The client logs it once for
  each pack and name.
- A cue never changes the game, and the pack's script, if any, is not told
  of it.

## Operations

The vectors in [`conformance/vectors/pack-cues/`](../conformance/vectors/pack-cues/)
use two operations:

- **`decode`**: input `{ "body_hex" }`, a `CUE` body after the extension
  header. The result is `{ "version", "op", "kind", "name" }`, with `op`
  as `"play"`, `"loop"` or `"stop"` and `kind` as `"sound"` or `"music"`.
- **`encode`**: input the shape `decode` returns. The result is
  `{ "body_hex" }`. Encoding refuses what decoding would refuse.

## Errors

A decoder reads the fields in order and checks each as it is read, so a bad
value is `malformed` even in a body too short for the rest:

1. `version` not 0: `malformed`.
2. `op` above 2, or `kind` above 1: `malformed`.
3. `name_len` above 64: `malformed`.
4. Fewer than `name_len` bytes follow: `truncated`.
5. A `name` that is empty outside a music `stop`, or has another
   character: `malformed`.

A body that ends before a field is `truncated`.

- **`truncated`**: the body ended before a field it promises.
- **`malformed`**: a value outside its range, or a name of the wrong form.

## Security considerations

- **A pack plays only its own audio**, at the player's levels, and the
  player can turn pack music off. A cue cannot reach another pack's
  files, the game's sounds or the disk.
- **Bounded work.** A name is at most 64 bytes of a small alphabet, a
  lookup in the pack it came with. The pack's sound and music limits hold
  however many cues come, and a missing name is logged once, so a flood of
  cues costs a bounded mixer and log.

## Changes

- **0.1.0**: the `CUE` message and the `pack_cues` capability.
