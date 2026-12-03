---
id: positions-ext
title: Extended positions (POS_EXT)
version: 0.1.0
status: draft
ops: [decode, encode]
errors: [truncated, malformed]
---

# Extended positions (POS_EXT)

`POS_EXT` carries the positions a server relays to a client, at full precision and
batched, in one extension message. Servers send it and clients receive it, and only
when the client has been granted `positions_ext`. Its conformance vectors are in
[`conformance/vectors/positions-ext/`](../conformance/vectors/positions-ext/).

## Compatibility

- `POS_EXT` is `msg` `0x13` of the [extension frame](extension-packet.md#messages),
  server to client, a control message (`pack_idx` `0xFFFF`). A server MUST NOT send it
  to a peer whose `CAPS_ACK` did not grant `positions_ext`.
- Clients that never send `CAPS` (Continuum and other original clients) are not
  affected. They keep the original position packets, S2C `0x28` and `0x05`, and keep
  sending C2S `0x03`.
- **Only `POS_EXT` once granted.** After a server has sent a `CAPS_ACK` granting
  `positions_ext`, it MUST send that peer every relayed position as `POS_EXT`, and it
  MUST NOT send that peer S2C `0x28`, `0x05`, `0x39` or `0x3A`. Before the grant
  the peer receives the original packets, so a client MUST accept both until its
  `CAPS_ACK` arrives.
- Client to server is unchanged in this version: a client sends C2S `0x03` as before.
- The simulation rate is unchanged (100 ticks per second).

## Layout

The body of the extension frame:

| Offset | Size | Type | Field | Meaning |
|---|---|---|---|---|
| 0 | 4 | u32 | `base_time` | Server time in ticks (1/100 s). |
| 4 | 1 | u8 | `count` | Number of records, 1–255. 0 is `malformed`. |
| 5 | … | record × `count` | `records` | Below. |

### Record

| Offset | Size | Type | Field | Meaning |
|---|---|---|---|---|
| 0 | 2 | u16 | `pid` | Player id. |
| 2 | 2 | i16 | `dt` | The position is valid at `base_time + dt` ticks (modulo 2^32). |
| 4 | 3 | i24 | `x` | Pixels × 256. |
| 7 | 3 | i24 | `y` | Pixels × 256. |
| 10 | 2 | i16 | `vx` | Pixels per 10 seconds. |
| 12 | 2 | i16 | `vy` | Pixels per 10 seconds. |
| 14 | 1 | u8 | `rotation` | 0–39. Larger is `malformed`. |
| 15 | 1 | u8 | `status` | The status bits of the original position packets. |
| 16 | 2 | u16 | `bounty` | |
| 18 | 1 | u8 | `flags` | Which tail fields follow. |

`i24` is three bytes, little-endian, two's complement. A record without a tail is 19
bytes.

Tail fields follow `flags` in this order, each present only when its bit is set:

| Bit | Size | Field |
|---|---|---|
| 0 | 2 | `energy`, u16. |
| 1 | 10 | The 10-byte extra position data of the original packets, which begins with energy. Bits 0 and 1 set together is `malformed`. |
| 2 | 2 | The weapon word of S2C `0x05`. |
| 3 | 1 | `latency`, u8, in ticks. |
| 4–6 | | Reserved. A set bit is `malformed`. |
| 7 | 1 + n | An extension: `u8 len`, then `len` bytes. A receiver that does not know them MUST skip them. |

A record whose tail runs past the end of the body is `truncated`. Bytes after the last
record are ignored, as on every extension message body.

### Worked example

One record: player 7 at (512.5, 1024) pixels, 3 ticks before a base time of 100000,
moving right at 2000 pixels per 10 s, rotation 10, bounty 300, with energy 1200.

```
a0 86 01 00         base_time = 100000
01                  count = 1
07 00               pid = 7
fd ff               dt = -3
80 00 02            x = 131200 (512.5 px x 256)
00 00 04            y = 262144 (1024 px x 256)
d0 07               vx = 2000
00 00               vy = 0
0a                  rotation = 10
00                  status = 0
2c 01               bounty = 300
01                  flags = energy
b0 04               energy = 1200
```

## Sending

- A server SHOULD collect each recipient's records during a tick and send them at the
  end of the tick, in as few frames as fit. Each frame MUST respect the datagram frame
  limit of the [extension frame](extension-packet.md#size-limits).
- `POS_EXT` frames are sent unreliably; each frame stands alone.
- A frame MAY hold records for the same `pid` more than once; the newest wins.

## Receiving

- A client keeps, per `pid`, the record with the newest time, comparing times modulo
  2^32, and ignores older ones.
- A `malformed` or `truncated` frame is dropped whole, records before the fault
  included. It is never a reason to disconnect.

## Operations

- **`decode`** — input `bytes_hex`, the frame body. Result
  `{ "base_time", "records": [ { "pid", "dt", "x", "y", "vx", "vy", "rotation", "status", "bounty", "energy"?, "extra_hex"?, "weapon"?, "latency"?, "ext_hex"? } ] }`,
  or an error.
- **`encode`** — the inverse: input the decode result; output `bytes_hex`. It refuses,
  as `malformed`, anything `decode` would refuse and any value the layout cannot hold:
  no records or more than 255, an `x` or `y` outside the `i24` range
  (−2^23 to 2^23 − 1), or more than 255 extension bytes.

## Errors

- **`truncated`** — the body ends inside `base_time`, `count` or a record.
- **`malformed`** — `count` is 0, a `rotation` is over 39, a reserved flag bit is
  set, or flag bits 0 and 1 are both set.

## Security considerations

- Records are bounded: `count` is at most 255 and a record at most 19 + 2 + 10 + 2 + 1
  + 256 bytes, all inside one frame, so decoding needs no allocation beyond the
  frame.
- A server sends a peer only the positions it would have relayed with the original
  packets; `POS_EXT` changes the encoding, not what a player may see.
