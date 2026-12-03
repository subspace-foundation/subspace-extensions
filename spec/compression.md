---
id: compression
title: Compression of large reliable packets
version: 0.1.0
status: draft
ops: [decompress, may_compress]
errors: [truncated, oversize, malformed, length_mismatch]
---

# Compression of large reliable packets

Once the [`compress`](extension-packet.md#capabilities) capability is granted,
either side may send a large reliable game packet compressed with zstd, inside
one `COMPRESSED` extension frame. The receiver decompresses it and handles the
packet inside exactly as if that packet had arrived reliably at that point in
the stream. Small packets, position packets and data that is already compressed
(maps, pack archives) are never compressed. Its conformance vectors are in
[`conformance/vectors/compression/`](../conformance/vectors/compression/).

## Compatibility

- `compress` is capability `0x04` of the
  [capability handshake](extension-packet.md#capabilities). Its value is a list
  of algorithm ids; this page defines `0x01`, **zstd**
  ([RFC 8878](https://www.rfc-editor.org/rfc/rfc8878)). A `CAPS_ACK` that grants
  `compress` names exactly one of the offered ids.
- A peer that was not granted `compress` is never sent `COMPRESSED`, and never
  sends it. Original clients and servers never send `CAPS`, so they never see
  one; everything they are sent is unchanged.
- A server may send `COMPRESSED` from the moment it sends `CAPS_ACK` with the
  grant. A client may send it from the moment it receives that `CAPS_ACK`. Both
  `CAPS_ACK` and `COMPRESSED` are reliable, so a client always has the grant
  before the first `COMPRESSED` it is sent.
- Maps keep the original protocol's zlib. The map file transfer is not changed.

## `COMPRESSED` (both, 0x06)

A control message (`pack_idx` `0xFFFF`) of the
[extension packet](extension-packet.md#messages). It MUST be sent reliably: as a
reliable datagram when the frame fits the frame limit, otherwise in a sized
transfer. A receiver MAY drop one that arrived unreliably.

| Size | Type | Field | Meaning |
|---|---|---|---|
| 1 | u8 | `algorithm` | The granted algorithm: `0x01` zstd. |
| 4 | u32 | `raw_len` | Length of the packet inside, 1–16 777 216 bytes. |
| rest | bytes | `data` | One zstd frame that decompresses to exactly `raw_len` bytes. |

The decompressed bytes are one **inner packet**: a game packet, starting with
its type byte, as the sender would otherwise have sent it reliably. An inner
packet is never a core packet (type `0x00`). An inner extension frame is
decoded as if it arrived in a sized transfer: it may be up to 16 MiB and may use
the long flag.

### Worked example

An S2C `DATA` frame for pack index 0 whose payload is 1200 bytes of `0x61`
(1208 bytes with its header), sent compressed in 35 bytes. The zstd frame has a
raw block for the 8-byte header and an RLE block for the payload:

```
40 01 06 00 ff ff 1b 00          header: COMPRESSED, control, len 27
01                               algorithm: zstd
b8 04 00 00                      raw_len: 1208
28 b5 2f fd                      zstd magic
60 b8 03                         single segment, content size 256 + 952 = 1208
40 00 00                         raw block, 8 bytes
40 01 10 00 00 00 b0 04          ... the inner DATA frame's header
83 25 00 61                      last block, RLE, 1200 × 0x61
```

This is case `worked-example` in
[`decompress.json`](../conformance/vectors/compression/decompress.json).

## Sending

A sender MAY compress a game packet only when all of these hold:

- `compress` was granted in this session;
- the packet is sent reliably;
- it is at least **1024 bytes** long, uncompressed;
- it is not one of the packets below.

These are never compressed:

| Direction | Type | Why |
|---|---|---|
| both | `0x00` | Core packets: the transport itself. |
| C2S | `0x03` | Position. |
| S2C | `0x05`, `0x28`, `0x39`, `0x3A` | Positions. |
| S2C | `0x2A` | Map file: already zlib. |
| both | `0x40` with `msg` `0x01` `CAPS`, `0x02` `CAPS_ACK` | Must be readable before the grant. |
| S2C | `0x40` with `msg` `0x04` `PACK_BLOB` | A pack archive: already compressed. |
| S2C | `0x40` with `msg` `0x13` `POS_EXT` | Positions. |
| both | `0x40` with `msg` `0x06` `COMPRESSED` | No nesting. |

A sender SHOULD send the packet uncompressed when compressing would not make it
shorter. Which zstd level and settings to use is the sender's choice, within the
[limits](#limits) a receiver enforces.

## Limits

A receiver enforces these on every zstd frame. A frame outside them is refused,
so a sender MUST stay inside them:

- **One frame.** `data` holds exactly one zstd frame (magic `28 b5 2f fd`).
  Skippable frames, a second frame or any byte after the frame are refused.
- **No dictionary.** The frame's dictionary id is absent or 0.
- **Window.** The frame's window size, as RFC 8878 defines it, is at most 8 MiB
  (8 388 608 bytes), the size RFC 8878 recommends every decoder support. For a
  single-segment frame the window is the content size, so a packet over 8 MiB
  is sent in a frame with a window descriptor.
- **Content size.** If the frame header gives a content size, it equals
  `raw_len`.
- **Output.** The decompressed output is exactly `raw_len` bytes. A receiver
  MUST stop decompressing as soon as the output would pass `raw_len`, and MUST
  NOT allocate more than `raw_len` bytes for it, whatever the frame says.
- **Checksum.** If the frame carries a content checksum, it matches.

## Decoding order

The frame header and `pack_idx` are checked first, by the
[extension packet](extension-packet.md#decoding-order) decoder. Then, in this
order, stopping at the first failure:

1. `compress` was not granted in this session: the frame is **ignored**, as a
   message the receiver doesn't know.
2. The body is shorter than 5 bytes: `truncated`.
3. `algorithm` is not the granted one: `malformed`.
4. `raw_len` is 0: `malformed`. Over 16 777 216: `oversize`.
5. The zstd frame header, as far as it goes: fewer bytes than the header needs,
   `truncated`; a wrong magic number, a reserved bit set, a dictionary id other
   than 0, a window over 8 MiB, or a content size other than `raw_len`,
   `malformed`.
6. The blocks, in order. The first of these to happen decides:
   - output that would pass `raw_len`: `oversize`;
   - a block that cannot be decoded: `malformed`;
   - the bytes end before the frame does, including inside its 4-byte
     checksum: `truncated`.
7. Then, once the frame's last block is decoded, in this order:
   - less output than `raw_len`: `length_mismatch`;
   - a checksum that doesn't match: `malformed`;
   - bytes after the frame: `length_mismatch`.
8. The inner packet is one that is [never compressed](#sending) in the
   direction it travelled (for an extension frame, by its byte 2, `msg`):
   `malformed`. A shorter inner extension frame is left to the extension packet
   decoder.

Every error means the `COMPRESSED` frame is dropped, and nothing inside it is
handled. The order matters only for which code a conformance case expects.

## Operations

Bytes are hex, as in [the vector format](../conformance/README.md#value-conventions).

- **`decompress`** — input `{ "dir", "granted", "frame_hex" }`. `dir` is
  `"s2c"` or `"c2s"`: which way the frame travelled. `granted` is the granted
  algorithm's name (`"zstd"`) or `null` when `compress` was not granted.
  `frame_hex` is a whole `COMPRESSED` extension frame. The result is
  `{ "packet_hex" }`, the inner packet, or `{ "ignored": true }` when step 1
  applies.
- **`may_compress`** — input `{ "dir", "granted", "reliable", "type", "msg"?,
  "len" }`: a packet about to be sent, by its type byte, its extension `msg`
  when `type` is `0x40`, and its length. `granted` is a boolean. The result is
  `{ "compress": boolean }`: whether the rules under [Sending](#sending) allow
  compressing it.

## Errors

- **`truncated`** — the body or the zstd frame ended early.
- **`oversize`** — `raw_len` over 16 MiB, or more output than `raw_len`.
- **`malformed`** — a wrong algorithm, a zero `raw_len`, a zstd frame outside the
  [limits](#limits) or that cannot be decoded, or an inner packet that is never
  compressed.
- **`length_mismatch`** — less output than `raw_len`, or bytes after the frame.

## Security considerations

- A zstd frame is untrusted input. Its size on the wire says nothing about its
  output: a few bytes of RLE blocks can expand to gigabytes. A receiver bounds
  its output by `raw_len`, never by anything in the frame, and bounds `raw_len`
  by 16 MiB, so the most a peer can make it allocate is 16 MiB per frame.
- The window limit bounds a decoder's working memory to 8 MiB. Decoders that allocate the
  window up front MUST apply it before decoding a block.
- The packet inside goes through the same checks as the same packet sent
  uncompressed. Compression is never a way to send something a peer would
  otherwise refuse, and never a way around a size limit.
- Compressing reveals something about the content through the compressed size.
  Nothing in the game protocol mixes secrets with attacker-chosen data in one
  packet, so this is accepted; a pack that does SHOULD NOT have its `DATA`
  compressed.
- A peer that keeps sending frames that fail these checks MAY be treated like any
  peer that sends bad frames ([extension packet](extension-packet.md#security-considerations)).
