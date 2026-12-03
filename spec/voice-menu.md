---
id: voice-menu
title: Voice Menu DATA messages
version: 0.1.0
status: draft
ops: [decode, encode]
errors: [truncated, unknown_msg, malformed]
---

# Voice Menu DATA messages

Voice Menu is the first pack: a player opens a small menu, picks a clip, and
everyone in the arena who has the pack hears it. This page defines the bytes
its client script and the server's voice module exchange inside
[`DATA`](extension-packet.md#data-both-0x10) frames on the pack's `pack_idx`.
Clients (through the pack) and servers both implement it.

## Compatibility

Everything here travels inside extension `DATA` frames, so only peers that
completed the [capability handshake](extension-packet.md#compatibility) and
hold the pack ever see it. A client without the pack is never sent these
messages, and MUST NOT crash or stop if it receives `DATA` for a `pack_idx` it
does not know: it drops them.

## Payload

The first byte of every payload is the voice message type. Bytes after the
fields a message defines are ignored, as in
[extension message bodies](extension-packet.md#message-bodies).

| Type | Name | Direction |
|---|---|---|
| `0x01` | `PLAY_REQ` | C2S |
| `0x02` | `PLAY` | S2C |
| `0x03` | `NACK` | S2C |

An unknown type is `unknown_msg`: the receiver ignores it.

### `PLAY_REQ` (C2S, 0x01)

| Offset | Size | Type | Field | Meaning |
|---|---|---|---|---|
| 0 | 1 | u8 | `type` | `0x01` |
| 1 | 1 | u8 | `clip_id` | The clip asked for, 1–N. 0 is `malformed`. |

```
01 02          PLAY_REQ, clip 2
```

The server checks `clip_id` against the number of clips N it serves (an arena
setting) and applies a per-player rate limit, by default one request per
2 seconds. A valid request is broadcast as `PLAY` to every player in the arena
who holds the pack, the requester included, each on that player's own
`pack_idx`. An invalid or rate-limited request is not broadcast; the server
MAY answer the requester with `NACK`.

### `PLAY` (S2C, 0x02)

| Offset | Size | Type | Field | Meaning |
|---|---|---|---|---|
| 0 | 1 | u8 | `type` | `0x02` |
| 1 | 1 | u8 | `clip_id` | 1–N. 0 is `malformed`. |
| 2 | 2 | u16 | `pid` | The player who asked. Clients MAY show it; playback does not depend on it. |

```
02 02 02 01    PLAY, clip 2, pid 0x0102
```

Clients play the clip for everyone in the arena: there is no team or
frequency filter in this version. A client that has no clip with that id
plays nothing.

### `NACK` (S2C, 0x03)

| Offset | Size | Type | Field | Meaning |
|---|---|---|---|---|
| 0 | 1 | u8 | `type` | `0x03` |
| 1 | 1 | u8 | `reason` | 1 invalid clip, 2 too fast. 0 is `malformed`; other values are reported as is. |

```
03 02          NACK, too fast
```

## Operations

- **`decode`** — input `{ "payload_hex" }`, the `DATA` payload. The result is
  `{ "msg": "play_req", "clip_id" }`, `{ "msg": "play", "clip_id", "pid" }` or
  `{ "msg": "nack", "reason" }`.
- **`encode`** — input `{ "message" }` in the shape `decode` returns; the
  result is `{ "payload_hex" }`. Encoding refuses a value that decoding would
  call `malformed`.

## Errors

- **`truncated`** — the payload ended before the message's last field.
- **`unknown_msg`** — the first byte is not a voice message type.
- **`malformed`** — `clip_id` or `reason` is 0.

## Security considerations

- The server is the only judge of `clip_id` and rate: clients send requests,
  never `PLAY`. A server MUST NOT relay a `PLAY` received from a client.
- Rate limiting is per player, so one player cannot flood the arena with
  sound. Requests over the limit cost the server one comparison and are
  dropped.
