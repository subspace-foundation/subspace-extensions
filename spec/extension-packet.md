---
id: extension-packet
title: Extension packet and capability handshake
version: 0.21.1
status: draft
ops: [decode, encode, check_ack, transport_limits, assemble_pack_list, hud_policy, staff_levels, level_files, pack_location, mirror_hold]
errors: [truncated, wrong_type, unknown_proto, unknown_msg, length_mismatch, oversize, bad_pack_idx, malformed, not_offered]
---

# Extension packet and capability handshake

Every Open SubSpace extension travels in one game packet type, the **extension
frame**, in both directions. A client that wants extensions offers its
capabilities and installed packs with `CAPS` right after login; a server that
supports extensions answers with `CAPS_ACK`, granting a subset and assigning
each pack a `pack_idx` (in `CAPS_ACK` itself, or in `PACK_LIST` frames right
after it when the list is long). From then on, packs exchange opaque `DATA` on their
`pack_idx`, and the host features the two sides agreed on (extended positions,
live tile layers, ship visuals, compression, larger datagrams, another
transport, login tokens, command discovery, personal packs, pack settings,
signed pack entries) are switched on.

Clients and servers both implement this page. The pack format and the Lua APIs
that sit on top of it are separate pages.

## Compatibility

A peer that never sends `CAPS` plays exactly as today. The handshake is the
only way into extensions, and it is opt-in from the client side:

- A server MUST NOT send an extension frame to a peer that has not sent a
  valid `CAPS` in the current session. Original clients never send `CAPS`, so
  they never see an extension frame.
- A client MUST NOT send any extension frame other than `CAPS` until it has
  received `CAPS_ACK`. A server without extension support ignores the `CAPS`
  (servers log and drop unknown packet types); the client then stays classic.
  A client SHOULD stop waiting for `CAPS_ACK` and continue as classic after
  5 seconds, and MUST NOT hold gameplay waiting for it.
- The login packets (C2S `0x09` and `0x24`) and their responses are not
  changed. Their sizes are fixed and old servers check them.
- No other new packet type is used. A new feature is a new `msg` value in a
  new `proto`, a new capability, or a `DATA` payload inside a pack. An
  implementation MUST NOT claim further type bytes for extensions.
- Requiring a pack to enter an arena is a server policy. A public arena MUST
  NOT require the extension handshake.

### Type byte

The extension frame uses type byte **`0x40`** in both directions. It lies above
every type the original protocol uses, in both directions.

**This choice is draft.** It becomes final once unmodified Continuum clients
are shown to ignore an S2C `0x40` without disconnecting
([oss-core#2](https://github.com/subspace-foundation/oss-core/issues/2)), and
servers without extension support are shown not to kick a C2S `0x40`. If the
client test fails for `0x40` but passes for `0x26`, which the original client
also ignores, the type byte becomes `0x26` with the framing on this page
unchanged, in a new version of this page and its vectors. No other fallback is
planned. Until then this page stays at 0.x.

## Frame header

Little-endian. Every extension frame starts with an 8-byte header:

| Offset | Size | Type | Field | Meaning |
|---|---|---|---|---|
| 0 | 1 | u8 | `type` | `0x40` |
| 1 | 1 | u8 | `proto` | Wire version of everything after this byte. This page defines `1`. |
| 2 | 1 | u8 | `msg` | Message type, from the table under [Messages](#messages). |
| 3 | 1 | u8 | `flags` | Bit 0 is [the long flag](#the-long-flag). Bits 1–7 are reserved: senders MUST set them to 0 and receivers MUST ignore them. |
| 4 | 2 | u16 | `pack_idx` | `0xFFFF` for control messages; otherwise the pack index assigned in `CAPS_ACK`. See [`pack_idx`](#pack_idx). |
| 6 | 2 | u16 | `len` | Number of payload bytes that follow; 0 when the long flag is set. |
| 8 | `len` | bytes | `payload` | The message body. |

Without the long flag, the frame is exactly `8 + len` bytes: fewer is
`truncated`, more is `length_mismatch`.

### Worked example

A `DATA` frame for pack index 0 carrying two payload bytes:

```
40 01 10 00 00 00 02 00 01 02
│  │  │  │  └───┘ └───┘ └───┘
│  │  │  │    │     │     payload 01 02
│  │  │  │    │     len = 2
│  │  │  │    pack_idx = 0
│  │  │  flags = 0
│  │  msg = 0x10 DATA
│  proto = 1
type = 0x40
```

### The long flag

A frame may travel either as an ordinary game datagram (reliable or not) or
inside the original protocol's sized transfer, the one used for large map
downloads. When a frame travels in a sized transfer and its payload may exceed
65535 bytes, the sender sets flag bit 0 (**long**) and `len` to 0; the payload
is then everything from offset 8 to the end of the transfer.

- The long flag MUST NOT be used outside a sized transfer. A receiver that
  sees it on a datagram reports `malformed`.
- With the long flag set, `len` MUST be 0, otherwise `malformed`.
- A frame in a sized transfer MAY instead leave the long flag clear and use
  `len` as usual.

### Size limits

- A frame sent as a datagram MUST NOT exceed the **frame limit**: 480 bytes
  by default, or `max_datagram − 32` once `max_datagram` has been granted (see
  [Capabilities](#capabilities)). The 32 bytes are left for the core,
  reliable and encryption headers around the frame. A larger frame is
  `oversize`.
- A frame in a sized transfer MUST NOT exceed 16 MiB (16 777 216 bytes)
  including its header. A larger frame is `oversize`.

Anything larger than the frame limit, such as a pack archive or a long
catalogue, goes in a sized transfer.

### `pack_idx`

`DATA` frames, and since 0.20.0 [`CUE`](pack-cues.md) frames, MUST carry
the `pack_idx` assigned to their pack in `CAPS_ACK` and MUST NOT use
`0xFFFF`. Every other message is a control message and MUST use `0xFFFF`. A
frame that breaks either rule is `bad_pack_idx`.

A receiver drops `DATA` whose `pack_idx` was not assigned in this session.
`pack_idx` values are per session: the same pack may have different indexes
for different clients. A host stamps `pack_idx` on everything a pack sends;
scripts never choose it.

### Unknown proto and msg

A receiver MUST ignore a frame with a `proto` it does not implement
(`unknown_proto`) or a `msg` it does not know (`unknown_msg`), and MUST NOT
disconnect the peer for it. `proto` is checked as soon as byte 1 is read,
because the rest of the header may differ in another version.

`msg` values not listed on this page are reserved for later versions of this
page.

## Messages

| msg | Name | Direction | Control | Body |
|---|---|---|---|---|
| `0x01` | `CAPS` | C2S | yes | [CAPS](#caps-c2s-0x01) |
| `0x02` | `CAPS_ACK` | S2C | yes | [CAPS_ACK](#caps_ack-s2c-0x02) |
| `0x03` | `PACK_WANT` | C2S | yes | [PACK_WANT](#pack_want-c2s-0x03) |
| `0x04` | `PACK_BLOB` | S2C | yes | [PACK_BLOB](#pack_blob-s2c-0x04) |
| `0x05` | `PACK_UNAVAILABLE` | S2C | yes | [PACK_UNAVAILABLE](#pack_unavailable-s2c-0x05) |
| `0x06` | `COMPRESSED` | both | yes | [COMPRESSED](#compressed-both-0x06), body in [compression](compression.md) (draft) |
| `0x10` | `DATA` | both | no | [DATA](#data-both-0x10) |
| `0x11` | `TILE_LAYER` | S2C | yes | [TILE_LAYER](#tile_layer-s2c-0x11), body in [tile-layer](tile-layer.md) (draft) |
| `0x12` | `SHIP_VISUAL` | S2C | yes | [SHIP_VISUAL](#ship_visual-s2c-0x12), rules in [ship-visual](ship-visual.md) (draft) |
| `0x13` | `POS_EXT` | S2C | yes | [positions-ext](positions-ext.md) (draft) |
| `0x14` | `CMD_LIST_REQ` | C2S | yes | [CMD_LIST_REQ and the rest](#cmd_list_req-c2s-0x14-cmd_list-s2c-0x15-cmd_list_changed-s2c-0x16), body in [commands](commands.md) (draft) |
| `0x15` | `CMD_LIST` | S2C | yes | the same |
| `0x16` | `CMD_LIST_CHANGED` | S2C | yes | the same |
| `0x17` | `PACK_LIST` | S2C | yes | [PACK_LIST](#pack_list-s2c-0x17) |
| `0x18` | `SETTINGS` | S2C | yes | [SETTINGS and the rest](#settings-s2c-0x18-settings_set-c2s-0x19-settings_result-s2c-0x1a), body in [pack settings](pack-settings.md) (draft) |
| `0x19` | `SETTINGS_SET` | C2S | yes | the same |
| `0x1A` | `SETTINGS_RESULT` | S2C | yes | the same |
| `0x1B` | `PACK_LIST_ADD` | S2C | yes | [PACK_LIST_ADD](#pack_list_add-s2c-0x1b) |
| `0x1C` | `BANNER_SEQ` | S2C | yes | [BANNER_SEQ and BANNER_SEQ_SET](#banner_seq-s2c-0x1c-banner_seq_set-c2s-0x1d), body in [banners](banners.md) (draft) |
| `0x1D` | `BANNER_SEQ_SET` | C2S | yes | the same |
| `0x1E` | `HUD_POLICY` | S2C | yes | [HUD_POLICY](#hud_policy-s2c-0x1e) |
| `0x1F` | `STAFF_LEVELS` | S2C | yes | [STAFF_LEVELS](#staff_levels-s2c-0x1f) |
| `0x20` | `LEVEL_FILE` | S2C | yes | [LEVEL_FILE](#level_file-s2c-0x20) |
| `0x21` | `CUE` | S2C | no | body and rules in [pack cues](pack-cues.md) (draft), since 0.20.0 |
| `0x22` | `PACK_LOCATION` | S2C | yes | [PACK_LOCATION](#pack_location-s2c-0x22), since 0.21.0 |
| `0x23` | `PACK_HAVE` | C2S | yes | [PACK_HAVE](#pack_have-c2s-0x23), since 0.21.0 |

A message sent in the wrong direction is ignored.

### Message bodies

A receiver MUST ignore bytes after the last field a body defines, so that a
later minor version can append fields without a new `proto`. Fields before
that point are strict: a body that ends early is `truncated`, and a value
outside the range this page gives is `malformed`. Encoders MUST NOT append
bytes this page does not define.

### `CAPS` (C2S, 0x01)

Sent once per session by the client, as a reliable datagram, right after the
login response. A server answers the first valid `CAPS` of a session and
ignores any later one.

| Size | Type | Field | Meaning |
|---|---|---|---|
| 1 | u8 | `ext_protocol` | Highest extension protocol the client implements; `1` here. 0 is `malformed`. |
| 1 | u8 | `api_version` | Highest pack script API version the client implements. 0 is `malformed`. |
| 1 | u8 | `cap_count` | Number of capability entries. |
| … | | caps | `cap_count` [capability entries](#capabilities). |
| 1 | u8 | `pack_count` | Number of pack entries. |
| … | | packs | `pack_count` [pack entries](#pack-entry): packs the client already holds. |

The pack list is a hint: a client lists the packs that fit in the frame, and
fetches anything else it needs after `CAPS_ACK`.

Worked example: `compress` (zstd) and `max_datagram` 1200 offered, one pack
held:

```
40 01 01 00 ff ff 44 00          header: CAPS, control, len 68
01 01                            ext_protocol 1, api_version 1
02                               2 capabilities
04 01 01                         compress, 1 byte: zstd
05 02 b0 04                      max_datagram, 2 bytes: 1200
01                               1 pack
12 6578616d706c652e766f6963652d6d656e75   id "example.voice-menu"
01 00 00 00 00 00                version 1.0.0
11 × 32                          sha256
```

### `CAPS_ACK` (S2C, 0x02)

The server's answer to `CAPS`.

| Size | Type | Field | Meaning |
|---|---|---|---|
| 1 | u8 | `ext_protocol` | Protocol chosen; at most the client's. 0 is `malformed`. |
| 1 | u8 | `cap_count` | Number of granted capability entries. |
| … | | caps | Granted [capability entries](#capabilities). |
| 1 | u8 | `pack_count` | Number of pack entries. |
| … | | packs | Each a [pack entry](#pack-entry) followed by `u8 pack_flags` and `u16 pack_idx`. |

`pack_flags`: bit 0 = required, bit 1 = optional. Exactly one of the two MUST
be set. Bit 2 = signed: the entry carries the pack's signature after its
`pack_idx` ([signed pack entries](#signed-pack-entries)). Bits 3–7 are
reserved (send 0, ignore). `pack_idx` MUST be in
`0`–`0xFFFE` and unique within the message. Breaking either rule is
`malformed`. In `CAPS_ACK`, a `compress`, `transport` or `personal_packs` entry
MUST name exactly one id the receiver knows, and an unknown capability id is
`malformed`, since the server can only grant what the client offered.

The pack list in `CAPS_ACK` must fit in one datagram frame, which holds only a
handful of packs. A server whose packs do not all fit SHOULD first send
entries unsigned ([signed pack entries](#signed-pack-entries)), then list the
required packs first and leave out the ones that still do not fit: a pack
without its signature still loads, and a pack left out does not. A client that offered
[`pack_list`](#capabilities) avoids the cut: when the server grants it,
`CAPS_ACK` MUST list no packs (`pack_count` 0, otherwise `malformed`) and the
whole list follows in [`PACK_LIST`](#pack_list-s2c-0x17) frames. A pack that
fails the client's [compatibility gates](pack-format.md#compatibility-gates)
is listed like any other pack, in `CAPS_ACK`, `PACK_LIST` and
`PACK_LIST_ADD`. Only `CAPS_ACK`, which must fit in one frame, can leave a pack
out; `PACK_LIST` and `PACK_LIST_ADD` take as many frames as the list needs.

A client fetches required packs it lacks with `PACK_WANT` before entering an
arena that requires them. The server holds arena entry until they are ready,
or refuses it with its usual refusal; it never changes the login response.
A pack the server sent to a mirror is ready only once the client sends
`PACK_HAVE` ([arena entry](#pack_location-s2c-0x22)).

Worked example: granting zstd and a 1000-byte `max_datagram`, with the pack
above required at index 0:

```
40 01 02 00 ff ff 46 00          header: CAPS_ACK, control, len 70
01                               ext_protocol 1
02  04 01 01  05 02 e8 03        compress zstd, max_datagram 1000
01                               1 pack
12 6578616d706c652e766f6963652d6d656e75 01 00 00 00 00 00 11 × 32
01                               pack_flags: required
00 00                            pack_idx 0
```

The frame limit for this session becomes 1000 − 32 = 968 bytes.

### `PACK_WANT` (C2S, 0x03)

| Size | Type | Field |
|---|---|---|
| 32 | bytes | `sha256` of the wanted pack archive |
| 1 | u8 | `want_flags`, optional, since 0.21.0 |

```
40 01 03 00 ff ff 20 00  11 × 32
```

`want_flags` bit 0 is **no location**: the client asks for the archive itself,
as `PACK_BLOB`, and not for a [`PACK_LOCATION`](#pack_location-s2c-0x22). A
client sets it only on the one fallback request that `PACK_LOCATION`
allows. Bits 1–7 are reserved: a sender sets them to 0 and a receiver ignores
them. A client sends `want_flags` only when it sets a bit, so a request
without it is exactly the 32 bytes above. A server that does not know the
byte ignores it, as [Message bodies](#message-bodies) says, and it is never
sent to a server that did not grant `pack_http`.

```
40 01 03 00 ff ff 21 00  11 × 32  01      no location
```

### `PACK_BLOB` (S2C, 0x04)

| Size | Type | Field |
|---|---|---|
| 32 | bytes | `sha256` |
| 4 | u32 | `zip_len` |
| `zip_len` | bytes | the archive |

Sent in a sized transfer, normally with the long flag. The client MUST check
that the SHA-256 of the archive equals `sha256` before storing or using it,
and discards it otherwise. The archive's format is the pack format page's
business; this page carries the bytes.

```
40 01 04 01 ff ff 00 00          header: PACK_BLOB, long flag, len 0
11 × 32                          sha256
06 00 00 00                      zip_len 6
50 4b 05 06 00 00                archive bytes (an invented stub)
```

### `PACK_UNAVAILABLE` (S2C, 0x05)

| Size | Type | Field | Meaning |
|---|---|---|---|
| 32 | bytes | `sha256` | The hash asked for. |
| 1 | u8 | `reason` | 1 not found, 2 refused, 3 busy (try later: in a later session, since a client asks for a hash once per session). Other values are reported as is and treated as refused. |

### `PACK_LOCATION` (S2C, 0x22)

Since 0.21.0. An answer to `PACK_WANT` that sends the client to fetch the
archive over HTTPS, from a web host the zone's operator chose (a **mirror**),
instead of carrying it in `PACK_BLOB`. It lets a zone serve large packs
without holding them in its game connection. A client that fails to fetch the
archive falls back to `PACK_BLOB`, so a broken mirror costs a player time and
never a pack.

| Size | Type | Field | Meaning |
|---|---|---|---|
| 32 | bytes | `sha256` | The hash asked for. |
| 4 | u32 | `size` | The archive's length in bytes, 1–4194304 (the [pack format's archive limit](pack-format.md#limits)). Anything else is `malformed`. |
| 2 | u16 | `url_len` | 9–400. Anything else is `malformed`. |
| `url_len` | bytes | `url` | Where to fetch the archive. One that breaks the [mirror URL rules](#mirror-urls) is `malformed`. |

It is a control message (`pack_idx` `0xFFFF`) sent in a reliable datagram;
the limits above keep it within the 480-byte frame limit. The decoded body
is `{ sha256_hex, size, url }`.

```
40 01 22 00 ff ff 48 00          header: PACK_LOCATION, control, len 72
11 × 32                          sha256
06 00 00 00                      size 6
22 00                            url_len 34
68747470733a2f2f6d6972726f722e6578616d706c652e6f72672f702f612e7a6970
                                 https://mirror.example.org/p/a.zip
```

**What a server does.** A server sends `PACK_LOCATION` only to a client it
granted `pack_http`, only for a hash it offered that client, only in answer
to a `PACK_WANT` without the no-location bit, and only with a URL its
operator set for that archive. It SHOULD check, when it takes the URL up, that
the file there has that `size` and `sha256`, and use the URL only if it
does. It answers a `PACK_WANT` with the no-location bit with `PACK_BLOB` or
`PACK_UNAVAILABLE`, as a server without mirrors would, and never with
`PACK_LOCATION`. Whether it answers a given request with `PACK_LOCATION` or
`PACK_BLOB` is its own choice. A server MAY limit how many `PACK_WANT`s for
one hash it answers in a session, but such a limit MUST still let it answer
the one no-location request that follows a `PACK_LOCATION`.

**Arena entry.** A server counts a client as holding a pack that was sent
to a mirror only once the client says so with
[`PACK_HAVE`](#pack_have-c2s-0x23), or once it has sent the client that
pack's `PACK_BLOB` after the fallback request. A `PACK_LOCATION` alone
counts for nothing. While it holds the client's arena entry for a required
pack (see [`CAPS_ACK`](#caps_ack-s2c-0x02)), a server that sends
`PACK_LOCATION` for it restarts its wait from then, and waits at least the
**mirror hold** of **150 seconds** for `PACK_HAVE` or the fallback request
before it refuses entry. After the fallback request it waits as it would for
any `PACK_BLOB` it sends. The mirror hold is the client's fetch limit below,
with time for the fallback request to arrive.

**What a client does.** It ignores a `PACK_LOCATION` when it was not granted
`pack_http`, when it has no request for that `sha256` still waiting for an
answer, or when that request had the no-location bit. An ignored
`PACK_LOCATION` answers nothing: the request goes on waiting, under
[a `PACK_WANT` with no answer](#a-pack_want-with-no-answer). Otherwise the
request is answered, and the client fetches `url` with a plain `GET` that
carries nothing from the session: no player name, password, token or cookie,
and no `Referer`.

- **Redirects.** A client that sees each redirect (a native client) follows
  at most **3**. It resolves each `Location` against the URL it came from,
  and the result must pass the mirror URL rules, with a length of at most
  2048 bytes instead of 400. A client that cannot see or count redirects (a
  browser client, whose `fetch()` follows them under the browser's own rules
  or refuses them all) either refuses every redirect, as a failure, or
  follows them as the browser does, and then the final response's URL must
  pass the same rules. The `pack_location` operation's `client` input says
  which of these a case tests.
- **The body.** `size` and `sha256` apply to the body after any HTTP
  content coding is removed: the bytes a client's HTTP stack delivers, which
  a browser has already decompressed. A mirror SHOULD serve the archive
  with no content coding. The client stops and fails as soon as the body
  exceeds `size` bytes, so it never holds more than `size` bytes of it.

The fetch **succeeds** when the final response has status 200, its body is
exactly `size` bytes, and the SHA-256 of those bytes is `sha256`. The client
then treats the archive exactly as a `PACK_BLOB` that passed its hash check:
it runs the [archive checks](pack-format.md#archive-checks), and only if they
pass stores and uses it, and sends [`PACK_HAVE`](#pack_have-c2s-0x23). An
archive that fails those checks leaves the pack inactive with no fallback,
since `PACK_BLOB` would carry the same bytes, and no `PACK_HAVE` is sent.

The fetch **fails** on anything else: a redirect the rules above refuse, a
TLS or network error, another status, a body longer or shorter than `size`,
another hash, a browser refusing the response for its own reasons (a mirror
serving a browser client must allow it to read the response, for example
with CORS), or the fetch taking too long. A client MAY give up on a fetch that
has stopped making progress, which it SHOULD NOT do in less than 30 seconds
with no bytes arriving, and gives up on any fetch still unfinished
**120 seconds** after the `PACK_LOCATION` arrived (the **fetch limit**), so
that its fallback request reaches the server within the mirror hold. On a
failure the client discards what it fetched and sends `PACK_WANT` for the
same `sha256` again with the no-location bit. That second request is a new
request under
[a `PACK_WANT` with no answer](#a-pack_want-with-no-answer), and a client
sends at most one of them per hash in a session.

Each fetch's limit runs from its own `PACK_LOCATION`, however many fetches
are waiting. A client that sends several `PACK_WANT`s at once SHOULD fetch
the mirrors it is sent to in parallel; one that would rather fetch one at a
time SHOULD send each `PACK_WANT` only once the fetch before it has ended,
so that no fetch spends its limit queued behind another.

A client MAY resume a fetch that broke off, within the fetch limit, with a
`Range` request from the bytes it holds; the length and hash are checked on
the whole archive, however many responses brought it. It SHOULD show the
player the fetch's progress.

**The player decides.** Fetching from a mirror tells the mirror's host the
player's network address and when they joined, and a browser client's
request also carries an `Origin` header naming the site the web client was
loaded from. A client MUST let the player turn mirror fetching off, and then
does not offer `pack_http`, so every pack comes from the zone. Whether it is
on by default is the client's choice.

#### Mirror URLs

A mirror URL is a string that:

- is 9 to 400 bytes long, each byte from `0x21` to `0x7E` (printable ASCII, no
  space: anything else already percent-encoded);
- starts with `https://`, in lower case;
- has an authority, the part after `https://` up to the first `/`, `?` or the
  end, that is a host of 1–253 of `a`–`z`, `A`–`Z`, `0`–`9`, `.` and `-`,
  optionally followed by `:` and a port from 1 to 65535 without leading zeros
  (so no `@` and no credentials);
- has no `#` (no fragment).

These are the rules zone-link gives a zone's [`play_url`](zone-link.md#zone_info), with another length limit.
They allow an IP address or a local name as the host, so a zone could send
its clients to a host on their own network; TLS still applies. A client MAY
treat a mirror whose host is an IP address, or a name for the client's own
machine or network, as a failed fetch.

### `PACK_HAVE` (C2S, 0x23)

Since 0.21.0. The client's word that it fetched an archive from a mirror and
holds the pack, so the server can count it for arena entry.

| Size | Type | Field | Meaning |
|---|---|---|---|
| 32 | bytes | `sha256` | The archive's hash. |

A control message (`pack_idx` `0xFFFF`) sent in a reliable datagram. A client
sends it once, only after a fetch that followed a
[`PACK_LOCATION`](#pack_location-s2c-0x22) for that `sha256` succeeded and
the archive passed the archive checks, and never otherwise. A server ignores
a `PACK_HAVE` from a client it did not grant `pack_http`, and one for a hash
it has not sent that client a `PACK_LOCATION` for in the session. The
decoded body is `{ sha256_hex }`.

```
40 01 23 00 ff ff 20 00  11 × 32
```

### A `PACK_WANT` with no answer

A server SHOULD answer every `PACK_WANT` it receives, with `PACK_BLOB` or
`PACK_UNAVAILABLE` (or, since 0.21.0, with `PACK_LOCATION` when the request
allows it). An answer can still fail to arrive: an older server
dropped requests it would not serve, and a lost reliable stream or a server
restart during a transfer loses one too.

- A client MAY treat a `PACK_WANT` as failed after a **quiet period**: a time
  in which neither its answer (`PACK_BLOB`, `PACK_UNAVAILABLE` or a
  `PACK_LOCATION` it does not ignore, for that hash) nor any progress of a sized transfer from the server arrives. The
  period counts from the request, and again from each slice of a sized
  transfer (the original protocol's `00 0A`) the client receives, whatever
  that transfer carries (a pack, a map or anything else).
  A `PACK_BLOB` is one frame that the client sees only once its whole
  transfer has arrived, so slices are the progress it can see; and counting
  every transfer's slices means a pack queued behind another transfer is not
  failed while the server is still sending.
- The quiet period MUST be at least **30 seconds**. The exact value is the
  client's. A client MAY also give up on a `PACK_WANT` that is still
  unanswered after a longer overall limit of its own, counted from the
  request, so transfers of other things cannot hold one open for ever.
- A client that gives up reports it as it reports `PACK_UNAVAILABLE`: the pack
  is left inactive, and the player is told which pack failed and that the
  server did not answer the request
  ([pack format: failures](pack-format.md#download-and-cache)).
- A client MUST NOT send a second `PACK_WANT` for the same hash in the same
  session, after giving up or otherwise, so a slow server is not flooded. The
  one exception is the fallback request with the no-location bit after a
  [`PACK_LOCATION`](#pack_location-s2c-0x22) whose fetch failed. It
  MAY ask again in a later session, for example after reconnecting.
- An answer that arrives after the client gave up does not change that
  session: the pack stays inactive. A late `PACK_UNAVAILABLE` is ignored. A
  late `PACK_BLOB` MAY be stored in the client's cache once it passes the
  hash and [archive checks](pack-format.md#archive-checks), so a later
  session has it; otherwise it is discarded.

### `COMPRESSED` (both, 0x06)

A large reliable game packet compressed with the algorithm granted in
`compress`, sent only when `compress` was granted. The body and what may be
inside it are defined by the [compression](compression.md) page; the frame
decoder here passes the body on as bytes. A receiver that has not been granted
`compress` ignores it.

### `DATA` (both, 0x10)

The whole payload belongs to the pack at `pack_idx`. Its layout is defined by
that pack (for example [Voice Menu](voice-menu.md)). A `DATA` payload SHOULD
fit the frame limit; larger ones go in a sized transfer.

### `TILE_LAYER` (S2C, 0x11)

A change to the arena's live overlay of map tiles, sent only when `tile_layer`
was granted. The body is defined by the [tile layer](tile-layer.md) page; the
frame decoder here passes it on as bytes. Receivers that have not been granted
`tile_layer` ignore it.

### `SHIP_VISUAL` (S2C, 0x12)

Tells clients how to draw and collide another player's ship when a server
module changes it. Sent only when `ship_visual` was granted. When it is sent
and what clients do with it is defined by the [ship visuals](ship-visual.md)
page.

| Size | Type | Field | Meaning |
|---|---|---|---|
| 2 | u16 | `pid` | Player id. |
| 2 | u16 | `radius_px` | Collision radius in pixels, 0–1024; 0 means the stock radius. Above 1024 is `malformed`. |
| 1 | u8 | `ship_kind` | 0–7, the eight ships. Other values are `malformed`. |
| 1 | u8 | `vis_flags` | Bit 0: a sprite follows. Bits 1–7 reserved. |
| 2 | u16 | `sprite_id` | Present only when bit 0 is set: a ship sheet id, 1–65535. 0 is `malformed`. |
| 2 | u16 | `sheet_pack_idx` | Present only when bit 0 is set: the receiver's `pack_idx` of the pack holding that sheet, 0–`0xFFFE`. `0xFFFF` is `malformed`. |

```
40 01 12 00 ff ff 06 00  2a 00 14 00 04 00               pid 42, radius 20, ship 4, no sprite
40 01 12 00 ff ff 0a 00  2a 00 30 00 04 01 07 00 01 00   pid 42, radius 48, ship 4, sheet 7 of pack_idx 1
```

### `CMD_LIST_REQ` (C2S, 0x14), `CMD_LIST` (S2C, 0x15), `CMD_LIST_CHANGED` (S2C, 0x16)

Command discovery, sent only when `commands` was granted: the client asks for
the commands the player may use, and the server answers with them and says when
they change. The bodies are defined by the [commands](commands.md) page; the
frame decoder here passes them on as bytes. Receivers without the grant ignore
them.

### `PACK_LIST` (S2C, 0x17)

The zone's pack list, for a client granted `pack_list`. It carries the same
entries `CAPS_ACK` would, split over as many frames as the list needs.

| Size | Type | Field | Meaning |
|---|---|---|---|
| 2 | u16 | `total` | Number of packs in the whole list, the same in every frame of it. |
| 1 | u8 | `count` | Number of entries in this frame, at most `total`, otherwise `malformed`. |
| … | | packs | `count` entries as in `CAPS_ACK`: a [pack entry](#pack-entry), `u8 pack_flags` and `u16 pack_idx`, with the same rules. `pack_idx` MUST be unique within the frame, otherwise `malformed`. |

How the server sends it:

- Only to a client it granted `pack_list`, in answer to the `CAPS_ACK` that
  grants it.
- Immediately after that `CAPS_ACK`, as reliable datagrams, before any other
  extension frame to that client. The frames MUST NOT go in a sized
  transfer: the original protocol does not order a sized transfer with the
  reliable packets around it, and a frame that names a `pack_idx`
  (`DATA`, `SHIP_VISUAL`) must not overtake the list that assigns it.
- Each frame within the session's frame limit, which already includes a
  `max_datagram` granted in that `CAPS_ACK`.
- At least one frame, even when `total` is 0, so the client knows the list
  is complete. Every frame but the last SHOULD hold as many entries as fit.
- Once per session.

```
40 01 17 00 ff ff 75 00          header: PACK_LIST, control, len 117
02 00                            total 2
02                               2 entries in this frame
0f 6578616d706c652e7061636b2d3031 01 00 00 00 01 00 01 × 32   "example.pack-01" 1.0.1
01 00 00                         required, pack_idx 0
0f 6578616d706c652e7061636b2d3032 01 00 00 00 02 00 02 × 32   "example.pack-02" 1.0.2
02 01 00                         optional, pack_idx 1
```

#### Assembling the list

The client adds each frame's entries to the list in arrival order. The list is
complete when it holds `total` entries. While assembling:

- a frame whose `total` differs from the first frame's is `malformed`;
- a `pack_idx` already in the list is `malformed`;
- entries beyond `total` are `malformed`.

The offending frame is dropped, as with every error. A client ignores
`PACK_LIST` when it was not granted `pack_list`, and after its list is
complete. A client SHOULD NOT wait more than 5 seconds after `CAPS_ACK` for
the list to complete. After that it goes on with the packs it has, and a
later frame may still add packs. As in `CAPS_ACK`, a client fetches required
packs it lacks with `PACK_WANT`. It may ask for each pack as soon as that pack
is listed.

Until a pack is listed, its `pack_idx` is not assigned in this session. A
client drops a `DATA` frame on it, and a `SHIP_VISUAL` whose `sheet_pack_idx`
names it, as for any `pack_idx` not assigned in the session (see
[`pack_idx`](#pack_idx)). A server following this page never sends either
before the list, so this only guards against a broken or hostile one.

### `PACK_LIST_ADD` (S2C, 0x1B)

Since 0.10.0. A **catalogue update**: packs the zone added to its list during
the session, for a client granted `pack_list`. Without it, a pack added while
a player is online reaches them only at their next login.

| Size | Type | Field | Meaning |
|---|---|---|---|
| 1 | u8 | `count` | Number of entries, 1–255; 0 is `malformed`. |
| … | | packs | `count` entries as in `PACK_LIST`: a [pack entry](#pack-entry), `u8 pack_flags` and `u16 pack_idx`, with the same rules. `pack_idx` MUST be unique within the frame, otherwise `malformed`. |

How the server sends it:

- Only to a client it granted `pack_list`, and only after the last
  `PACK_LIST` frame of that session's list. A client that did not offer
  `pack_list` (a Continuum client, or any client without the extension)
  never receives it, and its session is unchanged.
- As reliable datagrams within the session's frame limit, never in a sized
  transfer, for the reason given under `PACK_LIST`; as many frames as the
  new entries need.
- Each new pack gets a `pack_idx` not yet assigned in the session. An index
  is never reused in a session, so a newer version of a pack already listed
  is a new entry with a new index.
- Before any frame that names the new `pack_idx`, and before the player can
  enter an arena that requires the pack.
- Only for a pack that is on the zone's list for good: after the change that
  added it has succeeded, never for one that may still be rolled back.

A pack the zone takes off its list during a session is not announced: its
`pack_idx` stays assigned, the server stops naming it, and an arena stops
requiring it.

```
40 01 1b 00 ff ff 3a 00          header: PACK_LIST_ADD, control, len 58
01                               1 entry
0f 6578616d706c652e7061636b2d3033 01 00 00 00 03 00 03 × 32   "example.pack-03" 1.0.3
02 02 00                         optional, pack_idx 2
```

The client adds the entries to its list as for `PACK_LIST`. A
`PACK_LIST_ADD` before the list is complete, or one whose `pack_idx` is
already in the list, is `malformed` and dropped whole. A client ignores it
when it was not granted `pack_list`. As in `CAPS_ACK`, a client fetches a
new required pack it lacks with `PACK_WANT` before entering an arena that
requires it.

### `SETTINGS` (S2C, 0x18), `SETTINGS_SET` (C2S, 0x19), `SETTINGS_RESULT` (S2C, 0x1A)

[Pack settings](pack-settings.md): the zone's settings for each pack in the
player's arena, and the staff's changes to them. Their bodies are defined on
that page; at this layer they are opaque. They are sent only after
`pack_settings` was granted, always as reliable datagrams within the frame
limit.

### `BANNER_SEQ` (S2C, 0x1C), `BANNER_SEQ_SET` (C2S, 0x1D)

[Animated banners](banners.md): a player's banner as a sequence of classic 12×8
frames, sent once when it changes rather than once a frame, and a player
setting their own. Their bodies are defined on that page; at this layer they
are opaque. They are sent only after `animated_banners` was granted, always as
reliable datagrams within the frame limit.

### `HUD_POLICY` (S2C, 0x1E)

The zone's rule for [HUD slots](lua-client-api.md#hud-slots-api-2) in the
player's arena. A server sends it only after `hud_layout` was granted, on each
arena entry once the arena's packs are known, as a reliable control message
(`pack_idx` `0xFFFF`). A client that was not granted `hud_layout` ignores
it. A later `HUD_POLICY` replaces the one before. A client keeps it until
the player leaves the arena, so an arena whose entry brings none has no
zone rule.

| Size | Type | Field | Meaning |
|---|---|---|---|
| 1 | u8 | `version` | 0. Any other value is `malformed`. |
| 2 | u16 | `pack_slots` | One bit per slot, in the order of the [slot table](lua-client-api.md#the-slots): bit 0 `energy_bar` to bit 9 `centre_note`. Packs may take a slot whose bit is set. Bits 10–15 are reserved: senders MUST set them to 0 and receivers MUST ignore them. An encoder writes bits 0–9 of the value it is given, so reserved bits it is given are sent as 0. |
| 1 | u8 | `flags` | Bit 0: the player's personal HUD styles may run here. Bits 1–7 are reserved: senders MUST set them to 0 and receivers MUST ignore them. |

The fields are read in order and each is checked as it is read, so a body
whose `version` is not 0 is `malformed` even when it is too short to hold
the rest. The decoded body is `{ version, pack_slots, personal_styles }`, with
`pack_slots` holding bits 0–9 only. `HUD_POLICY` limits packs only: it never
limits the player, and a pack's own panels are outside it.

For example, a zone that keeps packs off the radar (bit 6) and allows
personal styles sends:

```
40 01 1e 00 ff ff 04 00   header: HUD_POLICY, 4 bytes
00                        version 0
bf 03                     pack_slots 0x03BF
01                        personal styles allowed
```

### `STAFF_LEVELS` (S2C, 0x1F)

Since 0.18.0. The staff levels of players in the receiver's arena, so that a
client can mark the zone's staff in its player list. A server sends it only
after `staff_levels` was granted, and only when its zone shows staff levels
([Showing staff levels](zone-link.md#showing-staff-levels)), as a control
message (`pack_idx` `0xFFFF`) in reliable datagrams within the frame limit,
never in a sized transfer, as `PACK_LIST` is, so that an update never
overtakes the full list before it. When the zone stops showing staff levels
(its `ShowLevels` becomes `none`), the server sends each granted player in
an arena one last full list with no entry, and then nothing more. A client
that was not granted `staff_levels` ignores it.

| Size | Type | Field | Meaning |
|---|---|---|---|
| 1 | u8 | `version` | 0. Any other value is `malformed`. |
| 1 | u8 | `full` | 1: the entries are the whole list and replace it. 0: they update it, each replacing that player's entry. Any other value is `malformed`. |
| 2 | u16 | `count` | The number of entries. |
| 3 × `count` | | entries | Each a u16 `pid` and a u8 `level`: 0 none, 1 mod, 2 smod, 3 sysop. Any other level is `malformed`, and so is a `pid` that comes twice in one body. |

The fields are read in order and each is checked as it is read, so a body
whose `version` is not 0 is `malformed` even when it is too short to hold
the rest, and a body with fewer than `count` entries is `truncated`. The
decoded body is `{ version, full, entries }`, `full` a boolean and each
entry `{ pid, level }` in the order sent.

**What a server sends.** On each arena entry, once the player is in the
arena, a full list: every player in the arena whose level is above 0, or no
entry when there is none. While the player stays, an update when a player
whose level is above 0 enters the arena, and when a player's level changes,
with level 0 when it drops to none. A list that does not fit one frame is
sent as a full list of its first part and updates for the rest. A player
who leaves the arena needs no entry. The level is the one the zone shows
for that player, which is never an arena's own staff or owner.

**What a client does.** It keeps one list per arena, empty on entry: a full
list replaces it, an update replaces the listed players' entries, an entry
with level 0 removes its player, and a player who leaves the arena is
removed. It marks each listed player in its player list with a one-letter
tag beside the name: `M` for mod, `S` for smod and `Z` for sysop. A player
not in the list is not marked, and a client never marks anyone from any
other source. A client SHOULD let its user hide the tags, with the tags
shown by default.

For example, a full list in which pid 5 is a sysop and pid 42 a mod:

```
40 01 1f 00 ff ff 0a 00   header: STAFF_LEVELS, 10 bytes
00                        version 0
01                        full list
02 00                     2 entries
05 00 03                  pid 5, sysop
2a 00 01                  pid 42, mod
```

### `LEVEL_FILE` (S2C, 0x20)

Since 0.19.0. A **live swap** of one of the receiver's arena's level files:
the zone has rebuilt or removed it, and a client that may swap level files
wears the new one at once, with no re-entry. A server sends it only after
`level_file_swap` was granted, only for an arena's [graphics
file](zone-link.md#feature-graphics), and only as zone-link's [Live
swap](zone-link.md#live-swap) says, as a control message (`pack_idx`
`0xFFFF`), always reliably: a removal, and a swap that fits the frame limit,
in reliable datagrams within it, as `STAFF_LEVELS` is; a swap that does not
fit in a sized transfer, with the long flag when it needs it. A removal
always fits a datagram. A client that was not granted `level_file_swap`
ignores it, and a client without the extension is never sent one: it keeps
the arena's level files as it got them on entry, until it enters again.

| Size | Type | Field | Meaning |
|---|---|---|---|
| 1 | u8 | `version` | 0. Any other value is `malformed`. |
| 4 | u32 | `stay` | Which of the receiver's arena stays it is for: the number of core `0x02` (entering arena) packets the server had sent the receiver in the session when it sent this one, so 1 in its first arena, 2 in the next, and so on. 0 is `malformed`. |
| 4 | u32 | `seq` | The file's swap number in the arena, from 1, greater with each `LEVEL_FILE` the zone sends for that file there. 0 is `malformed`. |
| 1 | u8 | `action` | 1: swap, the file follows. 2: removal. Any other value is `malformed`. |
| 1 | u8 | `name_len` | 26. Any other value is `malformed`. |
| 26 | bytes | `name` | The file's name: `zlgfx-`, 16 lower-case hex digits and `.lvz`, as zone-link names a graphics file. Anything else is `malformed`. |
| 32 | bytes | `sha256` | Swap only: the SHA-256 of the file. |
| 4 | u32 | `size` | Swap only: the file's length, 1–8388608 (8 MiB, the limit of zone-link's [graphics file check](zone-link.md#feature-graphics)). Anything else is `malformed`. |
| `size` | bytes | `file` | Swap only: the file. |

The fields are read in order and each is checked as it is read, as for
`STAFF_LEVELS`; a body with fewer than `size` bytes of file is `truncated`.
A removal ends after `name`. The decoded body is `{ version, stay, seq,
action, name }`, `action` `"swap"` or `"remove"`, and for a swap also
`sha256_hex` and `file_hex`.

**What a client does.** It counts the core `0x02` (entering arena) packets
it receives in the session, as the server counts those it sends, so both
ends agree on the current stay; and it keeps, for each level file of the
arena, the greatest `seq` it has applied for that file in this stay, none on
entry. It drops a `LEVEL_FILE` whose `stay` is not its current stay
(one sent before it left, overtaken by its next entry), and one whose
`seq` is not greater than the file's kept `seq` (an older swap overtaken
by a newer one, as a sized transfer and a datagram may be). Otherwise:

**Which file a name means.** A client that downloaded the arena's level
files on entry knows each by the name the entry listing (core `0x29`) gave
it, at most 16 bytes, while `name` is 26: zone-link gives a graphics file an
[entry name](zone-link.md#feature-graphics) of its first 16 bytes (15 where
the zone keeps a NUL in that field), unique in the arena. So the arena's
level file of `name` is the one of that full name, if it holds one, and
only else the one whose entry-listing name begins `zlgfx-`, is 15 or 16
bytes long, and is the start of `name`. That is the file a swap replaces, in its place among the
arena's level files, and a removal takes away; once swapped it goes by
`name`. Where more than one level file of the arena matches `name` so (a
zone that broke that rule), the client replaces and removes none of them,
treats the swap or removal as one of a file it does not hold, and says so
in its log.

- **A swap** whose `sha256` is that of the file it holds under `name`
  changes nothing, and keeps `seq`. Else it checks the file: its SHA-256 is
  `sha256`, and it passes zone-link's [level file check](zone-link.md#files).
  A file that fails changes nothing and keeps nothing: the client goes on
  with what it had (the old file, or none) and says so in its log. A file
  that passes replaces the arena's level file of that name, or, when it has
  none, is added after the arena's other level files, and is worn at once:
  its sheet replacements, its images and its map objects. Each map object
  keeps what the server last did to it in this stay (shown, hidden or
  moved); an object the server has not touched takes the file's own state.
  The client remembers what the server does in this stay to an object
  number that no file it holds has yet, and applies it when a file brings
  that object. The client keeps `seq`.
- **A removal** takes the arena's level file of that name away, and keeps
  `seq`: the arena goes back to its stock sheets and its map's own object
  images, as it would have been on entering with no such file, and its
  other level files stay worn. A removal of a file it does not hold changes
  nothing but `seq`, and what is said below of a download still running.

A swap or a removal the client has applied wins over the arena's level
file of the same name, as above, that it was still downloading at entry:
when that download ends afterwards, the client keeps the swapped file, or
after a removal wears no file of that name (since 0.19.2; before, only a
swap was said to win). A client never writes a
swapped file anywhere the arena's next entry would read it from: on its next
entry it takes the arena's level files from the zone again, as always.

For example, the removal of a graphics file in a client's second stay, as
the zone's third swap of that file:

```
40 01 20 00 ff ff 25 00                header: LEVEL_FILE, 37 bytes
00                                     version 0
02 00 00 00                            stay 2
03 00 00 00                            seq 3
02                                     removal
1a                                     26 bytes of name
7a6c6766782d30313233343536373839616263646566 2e6c767a  the name
```

## Capabilities

Capabilities are a list of entries, each:

| Size | Type | Field |
|---|---|---|
| 1 | u8 | `cap_id` |
| 1 | u8 | `value_len` |
| `value_len` | bytes | `value` |

| cap_id | Name | Value | When both sides have it | Without it |
|---|---|---|---|---|
| `0x01` | `positions_ext` | none | Extended position payloads ([positions-ext](positions-ext.md)). | Original position packets. |
| `0x02` | `tile_layer` | none | `TILE_LAYER` messages. | Doors and bricks only. |
| `0x03` | `ship_visual` | none | `SHIP_VISUAL` messages. | Stock radius and sprite for everyone. |
| `0x04` | `compress` | list of u8 algorithm ids, in preference order: `0x01` zstd | Large reliable packets may be sent compressed with the chosen algorithm ([compression](compression.md)). | Uncompressed. |
| `0x05` | `max_datagram` | u16 N, 512–1400 | Core datagrams up to N bytes, larger transfer chunks and a 64-packet reliable window ([Core transport](#core-transport-with-max_datagram)). N SHOULD NOT exceed 1200. | 512-byte datagrams and the original reliable window. |
| `0x06` | `transport` | list of u8 transport ids, in preference order: `0x01` QUIC | The session may move to the chosen transport. | Stay on UDP. |
| `0x07` | `login_token` | none | The login password field may be empty, with a token sent over the extension frame. | Classic password login. |
| `0x08` | `position_rate` | u8 `delay`, 1–100 ticks | The client sends positions every `delay` ticks; the server limits who receives the extra ones ([position-rate](position-rate.md)). | The arena's `Misc:SendPositionDelay`. |
| `0x09` | `commands` | none | The client may ask for the commands the player may use, with their help ([commands](commands.md)). | Chat commands and `?help` only. |
| `0x0A` | `personal_packs` | list of u8 scope ids, in preference order: `0x01` all, `0x02` hud_style (since 0.15.0) | The client may run the player's own packs in this zone, within the granted scope ([personal packs](pack-format.md#personal-packs)). | The player's own packs stay off in this zone. |
| `0x0B` | `pack_list` | none | `CAPS_ACK` lists no packs; the whole list follows in [`PACK_LIST`](#pack_list-s2c-0x17) frames, so a zone may offer any number of packs. | `CAPS_ACK` lists the packs that fit in one frame. |
| `0x0C` | `pack_settings` | none | The zone sends each pack's settings for the player's arena, and the player's packs may ask to change them ([pack settings](pack-settings.md)). | Packs run on their own defaults. |
| `0x0D` | `own_graphics` | none | The client may draw the pilot's own Armory graphics for the pilot alone ([own graphics](own-graphics.md)). | Own graphics stay off in this zone. |
| `0x0E` | `animated_banners` | none | `BANNER_SEQ` and `BANNER_SEQ_SET` messages: players' banners may be sequences of frames that the client animates ([animated banners](banners.md)). | Every banner is the still 12×8 core banner. |
| `0x0F` | `hud_layout` | none | The zone sends [`HUD_POLICY`](#hud_policy-s2c-0x1e) on each arena entry: which [HUD slots](lua-client-api.md#hud-slots-api-2) packs may take, and whether personal HUD styles may run. | The client applies no zone rule to HUD slots. |
| `0x10` | `pack_signatures` | none | Pack entries may carry the pack's [signature](pack-format.md#signatures) ([signed pack entries](#signed-pack-entries)). | No entry carries a signature. |
| `0x11` | `staff_levels` | none | The zone may send [`STAFF_LEVELS`](#staff_levels-s2c-0x1f): the staff levels of players in the arena, for the client's player list. | No player is marked as staff. |
| `0x12` | `level_file_swap` | none | Since 0.19.0. The zone may send [`LEVEL_FILE`](#level_file-s2c-0x20): a rebuilt or removed graphics file of the client's arena, which the client wears at once. | The client wears an arena's level files as they were on entry, until it enters again. |
| `0x13` | `pack_cues` | none | Since 0.20.0. The zone may send [`CUE`](pack-cues.md): one of a pack's own sounds or its music, which the client plays. | No cue is sent; a pack's audio plays only from its own script. |
| `0x14` | `pack_http` | none | Since 0.21.0. The zone may answer `PACK_WANT` with [`PACK_LOCATION`](#pack_location-s2c-0x22), sending the client to fetch the archive from a mirror over HTTPS, with `PACK_BLOB` as the fallback. A client offers it only while its player allows mirror fetching. | Every archive comes in `PACK_BLOB`. |

`ext_protocol` is a field of `CAPS` and `CAPS_ACK` rather than a capability
entry. Ids `0x15`–`0xFF` are reserved for later versions; `0x00` is never
used. Encoders SHOULD write entries in ascending `cap_id` order; decoders MUST
accept any order. How each feature behaves is defined by its own page; this
page only negotiates it.

Rules for decoding a capability list (in `CAPS`; `CAPS_ACK` adds the rules
under [CAPS_ACK](#caps_ack-s2c-0x02)):

- `cap_id` 0, or the same `cap_id` twice, is `malformed`.
- An unknown `cap_id` is skipped using `value_len`.
- A capability with no value MUST have `value_len` 0, otherwise `malformed`.
- `max_datagram` MUST have `value_len` 2 and N in 512–1400, otherwise
  `malformed`.
- `position_rate` MUST have `value_len` 1 and `delay` in 1–100, otherwise
  `malformed`.
- A `compress`, `transport` or `personal_packs` list MUST be non-empty,
  without id 0 or duplicates, otherwise `malformed`. Unknown ids in it are dropped; if none is
  left, the capability counts as not offered.

### Granting capabilities

A `CAPS_ACK` MUST NOT grant anything the `CAPS` did not offer:

- every granted capability was offered;
- a granted `compress`, `transport` or `personal_packs` names one id from the
  offered list;
- a granted `max_datagram` is at most the offered N;
- a granted `position_rate` `delay` is at least the offered one;
- `ext_protocol` is at most the client's.

A client that receives a `CAPS_ACK` breaking any of these reports
`not_offered`, ignores the `CAPS_ACK` and stays classic for the session.

### Core transport with `max_datagram`

`max_datagram` is the one capability that changes the core protocol beneath
the extension frame: the reliable layer that carries every game packet. A
granted N changes four limits, in both directions, for the rest of the
session:

| Limit | Without the grant | With N granted |
|---|---|---|
| Largest core datagram on the wire, headers and encryption included | 512 bytes | N bytes |
| Extension frame limit for datagrams ([Size limits](#size-limits)) | 480 bytes | N − 32 bytes |
| Largest slice of a big packet (`00 08`/`00 09`) or a sized transfer (`00 0A`), before its own header | 480 bytes | N − 32 bytes |
| Reliable window | the original protocol's | 64 |

With the grant, the **reliable window** is 64 packets each way. A receiver
MUST accept and acknowledge a reliable packet whose sequence number is up to
63 past the next one it expects, rather than dropping it as out of window. A
sender MUST NOT have more than 64 reliable packets sent and unacknowledged at
once. Within that bound how many it keeps in flight, and how it paces
retransmissions, are its own choice.

Without the grant nothing changes: a peer sends datagrams of at most 512 bytes
and keeps the reliable window it would use with an original client. Original
clients and servers never offer `max_datagram`, so they always get the
original transport.

**When the limits change.** Each side starts *accepting* the larger limits
before it starts *sending* with them, so neither ever sends something the
other would drop:

1. A client that offers N accepts datagrams up to N and the 64-packet window
   from the moment it sends `CAPS`. If the server grants less, or nothing,
   accepting more than the server sends does no harm.
2. A server that grants N accepts and sends with the granted limits from the
   moment it sends `CAPS_ACK`. The client already accepts them, by rule 1.
3. The client sends with the granted N, which may be smaller than its offer,
   from the moment it receives the `CAPS_ACK`.

The switch is one way: limits only grow, and never shrink again within the
session. A client that offered N keeps accepting N and the 64-packet window
for the whole session, even if it is granted less or nothing, and even if it
stopped waiting for `CAPS_ACK` ([Compatibility](#compatibility)). It cannot
tell "not granted" from "`CAPS_ACK` not yet received", and the server may
already be sending with the grant. A client that is not granted
`max_datagram` sends with the original limits throughout. If a `CAPS_ACK`
arrives after the client stopped waiting, the client MAY start sending with
its grant then, or keep the original limits. Both are safe, because the
server accepts either.

Because limits only grow, everything sent before the switch is still
acceptable after it. A reliable packet retransmitted after the switch is the
same packet, and only the datagram it is grouped into may be larger. Once a
side sends with the grant, any datagram it sends may be up to N bytes, and
that includes clusters (`00 0E`) of small packets. N counts the whole
datagram as it goes on the wire, encryption included.

An implementation that grows its receive window during a session MUST keep
the reliable packets it has already buffered out of order. They are still
inside the larger window.

**What a client offers.** A client MUST NOT offer an N larger than its path
can carry. Behind a WebSocket relay, that is at most the relay's own
datagram limit. Without a better idea of the path, 1200 avoids IP
fragmentation on almost every network.

## Pack entry

| Size | Type | Field | Meaning |
|---|---|---|---|
| 1 | u8 | `id_len` | 1–64, otherwise `malformed`. |
| `id_len` | bytes | `id` | Pack id: lower-case ASCII letters, digits, `.`, `-`, `_` only, otherwise `malformed`. |
| 6 | u16 × 3 | `version` | major, minor, patch. |
| 32 | bytes | `sha256` | SHA-256 of the pack archive. |

## Signed pack entries

Since 0.17.0. A server that granted `pack_signatures` MAY sign any entry in
`CAPS_ACK`, `PACK_LIST` and `PACK_LIST_ADD` whose pack it holds a [pack
signature](pack-format.md#signatures) for: it sets bit 2 of `pack_flags`, and
the key and signature follow the entry's `pack_idx`.

| Size | Type | Field | Meaning |
|---|---|---|---|
| 32 | bytes | `key` | The signature file's public key. |
| 64 | bytes | `sig` | The signature file's signature. |

- Bit 2 is part of the entry: a decoder that finds it set reads the 96 bytes
  after `pack_idx` as the signature, in every message that carries entries.
  An entry cut short is `truncated`.
- A server MUST NOT set bit 2 for a client it did not grant `pack_signatures`.
  Pack entries follow each other with no length, so a client that does not
  know bit 2 would read the signature as the next entry: the grant is what
  keeps a signed entry from a client that cannot read it. A `CAPS_ACK` that
  carries a signed entry and does not grant `pack_signatures` in the same
  frame is `malformed`. `PACK_LIST` and `PACK_LIST_ADD` do not repeat the
  grant, so a decoder takes their bit 2 as it finds it.
- A signed entry is 96 bytes larger, so fewer fit in a frame. The frame-space
  rules for `CAPS_ACK` and `PACK_LIST` count signed entries at their size. In
  a `CAPS_ACK` whose packs do not all fit, a server drops signatures before
  it drops packs ([CAPS_ACK](#caps_ack-s2c-0x02)). `PACK_LIST` has no such
  limit, since it takes as many frames as the list needs.
- The signature is the publisher's, carried as is. The client
  [verifies](pack-format.md#verifying) it against its own trusted keys before
  it relies on it; what it does with a pack that is unsigned, or whose
  signature fails, is [its own choice](pack-format.md#where-a-signature-travels),
  and it tells the zone nothing.

A `PACK_LIST_ADD` carrying one signed optional pack, `example.pack-03` 1.0.3 at
`pack_idx` 2, with the key and signature written as `kk` and `ss`:

```
40 01 1b 00 ff ff 9a 00          header: PACK_LIST_ADD, control, len 154
01                               1 entry
0f 6578616d706c652e7061636b2d3033 01 00 00 00 03 00 03 × 32   "example.pack-03" 1.0.3
06                               pack_flags: optional, signed
02 00                            pack_idx 2
kk × 32                          key
ss × 64                          sig
```

## Decoding order

A decoder checks, in this order, and stops at the first failure:

1. No bytes: `truncated`.
2. Byte 0 is not the extension type: `wrong_type`.
3. Fewer than 2 bytes: `truncated`.
4. `proto` is not 1: `unknown_proto`.
5. Fewer than 8 bytes: `truncated`.
6. In a datagram: the long flag is set, `malformed`; more bytes than the frame
   limit, `oversize`. In a sized transfer: more than 16 MiB, `oversize`.
7. Long flag set with `len` not 0: `malformed`. Otherwise, fewer than `len`
   bytes after the header: `truncated`; more: `length_mismatch`.
8. `msg` unknown: `unknown_msg`.
9. `pack_idx` rule broken: `bad_pack_idx`.
10. The body, field by field: `truncated` or `malformed`.

The order matters only for which code a conformance case expects; a receiver
drops the frame in every case.

## Operations

Vectors use these operations. Bytes are hex, as in
[the vector format](../conformance/README.md#value-conventions).

- **`decode`** — input `{ "bytes_hex", "via", "max_frame"? }`. `via` is
  `"datagram"` or `"sized"`: how the frame arrived. `max_frame` is the frame
  limit for datagrams (default 480). The result is
  `{ "msg", "pack_idx", "long", "body" }`, where `msg` is the lower-case name
  (`"caps"`, `"caps_ack"`, `"pack_want"`, `"pack_blob"`, `"pack_unavailable"`,
  `"compressed"`, `"data"`, `"tile_layer"`, `"ship_visual"`, `"cmd_list_req"`,
  `"cmd_list"`, `"cmd_list_changed"`, `"pack_list"`, `"settings"`,
  `"settings_set"`, `"settings_result"`, `"pack_list_add"`, `"banner_seq"`,
  `"banner_seq_set"`, `"staff_levels"`, `"level_file"`, `"cue"`, `"pack_location"`, `"pack_have"`) and `body` is:
  - `caps`: `{ "ext_protocol", "api_version", "caps", "packs" }`
  - `caps_ack`: `{ "ext_protocol", "caps", "packs" }`, each pack also with
    `"required"` (boolean) and `"pack_idx"`, and a signed pack with
    `"signature": { "key_hex", "sig_hex" }`, absent when the entry is not
    signed
  - `pack_want`: `{ "sha256_hex" }`, with `"no_location": true` when
    `want_flags` has bit 0 set, absent otherwise
  - `pack_location`: `{ "sha256_hex", "size", "url" }`
  - `pack_have`: `{ "sha256_hex" }`
  - `pack_blob`: `{ "sha256_hex", "zip_hex" }`
  - `pack_unavailable`: `{ "sha256_hex", "reason" }`
  - `compressed`: `{ "body_hex" }`
  - `data`: `{ "data_hex" }`
  - `tile_layer`: `{ "body_hex" }`
  - `cmd_list_req`, `cmd_list`, `cmd_list_changed`: `{ "body_hex" }`
  - `settings`, `settings_set`, `settings_result`: `{ "body_hex" }`
  - `banner_seq`, `banner_seq_set`: `{ "body_hex" }`
  - `cue`: `{ "body_hex" }`, read with [pack cues](pack-cues.md#operations)
  - `pack_list`: `{ "total", "packs" }`, each pack as in `caps_ack`
  - `pack_list_add`: `{ "packs" }`, each pack as in `caps_ack`
  - `staff_levels`: `{ "version", "full", "entries" }`, each entry
    `{ "pid", "level" }`
  - `level_file`: `{ "version", "stay", "seq", "action", "name" }`,
    `action` `"swap"` or `"remove"`, and for a swap also `"sha256_hex"` and
    `"file_hex"`
  - `ship_visual`: `{ "pid", "radius_px", "ship_kind", "sprite_id",
    "sheet_pack_idx" }`, with `sprite_id` and `sheet_pack_idx` `null` when
    absent

  `caps` is an object holding only the known capabilities that were present:
  flag capabilities as `true`, `compress`, `transport` and `personal_packs` as
  lists of names (`"zstd"`, `"quic"`, `"all"`, `"hud_style"`) in the order
  received, `max_datagram` and `position_rate` as numbers.
  A pack is `{ "id", "version": "major.minor.patch", "sha256_hex" }`.
- **`encode`** — input `{ "via", "frame" }`, where `frame` has the shape
  `decode` returns. The result is `{ "bytes_hex" }`. Capabilities are written
  in ascending `cap_id` order. Encoding refuses what decoding would refuse
  (`bad_pack_idx`, `oversize`, the long flag in a datagram as `malformed`).
  A `pack_want` is written with `want_flags` `01` when `no_location` is
  `true`, and without `want_flags` otherwise.
- **`check_ack`** — input `{ "caps_hex", "ack_hex" }`: a `CAPS` frame and the
  `CAPS_ACK` frame answering it, both as datagrams. Decodes both (their errors
  apply), then checks [Granting capabilities](#granting-capabilities). The
  result is `{ "ext_protocol", "caps", "max_frame" }`: the chosen protocol,
  the granted capabilities, and the session's new frame limit.
- **`transport_limits`** — input `{ "max_datagram" }`: the granted N, or
  `null` when `max_datagram` was not granted. The result is
  `{ "max_datagram", "max_frame", "chunk", "reliable_window" }`, the limits of
  [Core transport](#core-transport-with-max_datagram): the largest core
  datagram, the frame limit, the largest transfer slice, and the reliable
  window (`null` for the original protocol's). An N outside 512–1400 is
  `malformed`.
- **`assemble_pack_list`** — input `{ "frames", "max_frame"? }`: the
  `PACK_LIST` frames a client received after a `CAPS_ACK` granting
  `pack_list`, in order, each as a datagram with frame limit `max_frame`
  (default 480). Decodes each frame (its errors apply; a frame other than
  `PACK_LIST` or `PACK_LIST_ADD` is `malformed`) and adds it to the list as
  [Assembling the list](#assembling-the-list) and
  [PACK_LIST_ADD](#pack_list_add-s2c-0x1b) say. The first error is the
  result. Otherwise the result is `{ "complete", "total", "packs" }`: whether
  the `PACK_LIST` frames brought the list to `total` entries, that total,
  and every entry in arrival order, those of `PACK_LIST_ADD` included, each
  as in `caps_ack`.
- **`hud_policy`** — input `{ "granted", "frames" }`: whether `hud_layout` was
  granted, and the frames a client received in one arena, in order, each as a
  datagram. The result is the [`HUD_POLICY`](#hud_policy-s2c-0x1e) in force
  after them, `{ "pack_slots", "personal_styles" }` as `decode` gives them,
  without `decode`'s `version`, or `null` when there is none. Without the
  grant every frame is ignored. With it, each `HUD_POLICY` replaces the one
  before, and a frame that does not decode, or is not a `HUD_POLICY`, changes
  nothing.

- **`staff_levels`** — since 0.18.0, input `{ "granted", "steps", "show"? }`:
  whether `staff_levels` was granted; what happened to a client, in order,
  each step `{ "frame" }` (a frame received, as a datagram), `{ "enter":
  true }` (the player entered an arena) or `{ "leave" }` (the player with
  that pid left the arena); and `show`, the client's setting for the tags
  (default `true`). The result is every player the client marks, pid as a
  decimal string → `"M"`, `"S"` or `"Z"`, `{}` for none, by
  [`STAFF_LEVELS`](#staff_levels-s2c-0x1f). Without the grant, or with
  `show` `false`, nobody is marked. A frame that does not decode, or is not
  a `STAFF_LEVELS`, changes nothing.

- **`level_files`** — since 0.19.0, input `{ "granted", "steps" }`: whether
  `level_file_swap` was granted, and what happened to a client, in order,
  each step `{ "enter": { name: sha256 hex } }` (the client entered an arena
  and got these graphics files there, by their entry-listing names, in this
  order; `{}` for none), since 0.19.1 `{ "entry_done": { name: sha256 hex
  } }` (the downloads of these level files of the arena, started at the
  last entry, ended now: each is added after the others, unless a swap or,
  since 0.19.2, a removal of that file has already been applied in this
  stay), or `{ "frame",
  "via" }` (a frame received, `via` `"datagram"` or `"sized"` as for
  `decode`). The result is `{ "files", "log" }`: the graphics files the
  client wears after the last step, name → SHA-256 hex (a file got on entry
  and not swapped since is keyed by its entry-listing name), and the number of
  swaps it refused and logged, and since 0.19.1 of swaps and removals whose
  `name` matched more than one file and were logged, by
  [`LEVEL_FILE`](#level_file-s2c-0x20).
  Without the grant every frame is ignored. A frame that does not decode,
  or is not a `LEVEL_FILE`, changes nothing, and nor does a frame before the
  first entry. The level file check is zone-link's.

- **`pack_location`** — since 0.21.0, input `{ "granted", "want_hex",
  "frame_hex", "client"?, "fetch"? }`: whether `pack_http` was granted; the `PACK_WANT`
  the client sent, still waiting for an answer; a frame the client then
  received, as a datagram with frame limit 480; `client`, which redirect rule
  the client follows: `"native"` (the default: at most 3 redirects, each
  checked), `"browser"` (redirects followed as the browser does, only the
  final URL checked) or `"no_redirects"` (every redirect refused); and, when
  given, how the
  client's fetch of the URL went, `{ "redirects", "status", "body_hex" }`:
  the URLs it was redirected to, in order, each already resolved, `[]` for
  none (for a `"browser"` client, whatever the browser followed, of which
  only the last counts); the final
  response's status, or `null` for a fetch that got none (a TLS, network or
  browser error, or the client giving up); and the body it received, `""`
  when there was none. The result is what the client does by
  [`PACK_LOCATION`](#pack_location-s2c-0x22):
  - `{ "action": "ignore" }` — the frame does not decode, is not a
    `PACK_LOCATION`, or is one the client ignores; `fetch` plays no part;
  - `{ "action": "fetch", "url", "size" }` — without `fetch`: the client
    fetches `url`;
  - `{ "action": "store", "have_hex" }` — the fetch succeeded, and the
    archive goes on to the archive checks; if they pass, the client sends
    this `PACK_HAVE`, as a datagram;
  - `{ "action": "fall_back", "want_hex" }` — the fetch failed, and the
    client sends this `PACK_WANT`, with the no-location bit, as a datagram.

  For a `"native"` client the redirects are checked in order, and the first
  that breaks the rules, or a fourth, fails the fetch whatever came after it.
  Cases with no redirects hold for every kind of client. A `want_hex` that
  is not a `PACK_WANT` is a broken case, not a vector.

- **`mirror_hold`** — since 0.21.0, the server's side, input `{ "granted",
  "sha256_hex", "steps", "at" }`: whether `pack_http` was granted; the hash
  of a required pack the server is holding a client's arena entry for; what
  happened, in order, each step `{ "at", "sent" }` (the server sent
  `"pack_location"` or `"pack_blob"` for that hash) or `{ "at", "frame_hex"
  }` (a frame received from the client, as a datagram), `at` in seconds; and
  the time now. The result is `{ "held", "waiting" }`: whether the server
  counts the client as holding the pack, and, when it does not, whether
  [Arena entry](#pack_location-s2c-0x22) still has it wait rather than
  refuse entry: until the mirror hold has passed since its last
  `PACK_LOCATION`, unless the fallback request came first (after which its
  wait is its own, and `waiting` is `false`). A `PACK_HAVE` counts only after
  a `PACK_LOCATION` for that hash and with the grant; a frame that does not
  decode, or is not a `PACK_HAVE` or `PACK_WANT` for that hash, changes
  nothing.

## Errors

- **`truncated`** — the input ended before a complete header, payload or field.
- **`wrong_type`** — byte 0 is not the extension type.
- **`unknown_proto`** — `proto` is not one this receiver implements. Ignore the frame.
- **`unknown_msg`** — `msg` is not one this receiver knows. Ignore the frame.
- **`length_mismatch`** — more bytes follow the header than `len` says.
- **`oversize`** — the frame exceeds its size limit.
- **`bad_pack_idx`** — a control message not on `0xFFFF`, or `DATA` on `0xFFFF`.
- **`malformed`** — a field outside its allowed values, or the long flag misused.
- **`not_offered`** — a `CAPS_ACK` grants something its `CAPS` did not offer.

## Security considerations

- Every error means the frame is dropped. A receiver MUST NOT disconnect a
  peer for `unknown_proto` or `unknown_msg`, and a client MUST NOT disconnect
  for any malformed frame. A server MAY apply its usual abuse and flood limits
  to a peer that keeps sending bad frames.
- Counts come from the wire (`cap_count`, `pack_count`, `count`, `zip_len`): a decoder
  MUST check each against the bytes actually present and MUST NOT allocate from
  a count before that check.
- `PACK_BLOB` archives are untrusted until their hash matches, and remain
  untrusted input to the pack loader after that. So is an archive fetched
  after `PACK_LOCATION`: a mirror is trusted for nothing, since the hash the
  zone sent decides whether its bytes are used, and the size the zone sent
  bounds what the client reads.
- A `PACK_LOCATION` URL is chosen by the zone's operator, so a zone can send
  its clients to fetch from any HTTPS host. The mirror URL rules keep it to
  HTTPS on a named host and port, with no credentials, and the request
  carries nothing from the session, so the host learns only what any web
  request tells it: the player's network address and the time. That is why
  the player can turn mirror fetching off, and why a client that has it off
  does not offer `pack_http`.
- A client stops reading a mirror's body as soon as it exceeds `size` bytes,
  and a native client follows at most 3 redirects (a browser its own limit),
  within the 120-second fetch limit, so a hostile mirror can neither fill
  its memory nor hold it in a redirect loop. A server counts a mirrored pack
  only after `PACK_HAVE`, so a client that never got the archive is never
  admitted on the strength of a `PACK_LOCATION`. A fetch that fails falls back to the zone, once per hash
  in a session, so a broken mirror cannot make the client ask the zone
  without end either.
- A server MUST NOT accept `DATA` on a `pack_idx` it did not assign to that
  client, so a pack cannot speak for another.
- Granting `max_datagram` raises the frame limit only after `CAPS_ACK` has been
  sent and received; frames before that use 480.
- A larger window lets a peer have more unacknowledged data outstanding. It is
  still bounded, at 64 × N bytes each way. A server MAY keep the limits it
  applies to any peer's queued data, and disconnect a peer that exceeds them,
  exactly as without the grant.

## Changes

- **0.21.1** — [`PACK_LOCATION`](#pack_location-s2c-0x22): giving up on a
  stalled mirror fetch is written as MAY, as in pack-format 0.19.1, and the
  120-second fetch limit stays a rule. No behaviour changes.
- **0.21.0** — Assigns capability `0x14` to `pack_http`, which takes no
  value, and msg `0x22` to [`PACK_LOCATION`](#pack_location-s2c-0x22)
  (S2C): a granted zone may answer `PACK_WANT` with the archive's size and a
  [mirror URL](#mirror-urls), and the client fetches it over HTTPS and
  checks its length and hash. On any failure the client sends `PACK_WANT`
  once more with the new optional `want_flags` byte's no-location bit, and
  the zone answers that with `PACK_BLOB` or `PACK_UNAVAILABLE`. Msg `0x23`
  is [`PACK_HAVE`](#pack_have-c2s-0x23) (C2S): after a successful fetch the
  client says it holds the pack, and only then does the server count it for
  arena entry, waiting the 150-second mirror hold after `PACK_LOCATION`; a
  client gives up on a fetch after 120 seconds. A browser client may refuse
  redirects or follow the browser's own, with the final URL checked. The
  player can turn mirror fetching off, and a client that has it off does not
  offer `pack_http`. The `pack_location` operation gives what a client does
  with a frame after its request and, when given, with its fetch, and
  `mirror_hold` whether a server counts the pack or still waits; vectors
  `pack-location.json`, with decode and encode cases in `decode.json` and
  `encode.json`. The vector for an unknown `msg` moves from `0x22` to
  `0x24`.
- **0.20.0** — Assigns message `0x21` to `CUE` and capability `0x13` to
  `pack_cues`, both defined in [pack cues](pack-cues.md). `CUE` travels on
  its pack's `pack_idx`, as `DATA` does. The vector for an unknown `msg` moves
  from `0x21` to `0x22`.
- **0.19.2** — A removal applied while the client is still downloading
  that file from entry wins over that download, as a swap does: the copy is
  not worn when it ends. A level file held under the full `name` is the
  file `name` means even where entry-listing names also match it. New
  vectors in `level-files.json`.
- **0.19.1** — [`LEVEL_FILE`](#level_file-s2c-0x20) says which level file
  a `name` means: a client knows a file it got on entry by the entry
  listing's name of at most 16 bytes, so a `zlgfx-` name of 15 or 16 bytes
  that starts `name` is that file (zone-link 0.47.0 keeps such entry names
  unique in an arena); a swap replaces it in its place, and where more than
  one matches, none is replaced and the client logs it. The `level_files`
  operation takes a step `entry_done` for a download from entry that ends
  late, and its `log` counts a swap or removal that matched more than one
  file. New vectors in `level-files.json`.
- **0.19.0** — Assigns capability `0x12` to `level_file_swap`, which takes
  no value, and msg `0x20` to [`LEVEL_FILE`](#level_file-s2c-0x20) (S2C):
  the live swap of an arena's graphics file, rebuilt or removed, which a
  granted client wears at once, keeping each map object's state, while
  other clients keep the file they got on entry. It is always sent
  reliably. A frame names the stay it is for, counted in core `0x02`
  packets, and the file's swap number, so a client drops one that a later
  entry or a newer swap overtook, and a client that refuses a swapped file
  keeps what it had and logs it. Capability ids `0x13`–`0xFF` are reserved.
  The `level_files` operation gives the files a client wears after a
  sequence of entries and frames; vectors `level-files.json`, with decode
  and encode cases in `decode.json` and `encode.json`. The
  `decode-unknown-msg-0x20` vector, which used `0x20` as unassigned, is now
  `decode-unknown-msg-0x21`.

- **0.18.0** — Assigns capability `0x11` to `staff_levels`, which takes
  no value, and msg `0x1F` to [`STAFF_LEVELS`](#staff_levels-s2c-0x1f)
  (S2C): the staff levels of players in the arena, which a client shows as
  the tags `M`, `S` and `Z` in its player list, shown by default. A zone
  sends it only when it shows staff levels (zone-link 0.37.0), which it
  does not unless its operator turns it on, in reliable datagrams and never
  in a sized transfer. A zone that stops showing them sends one last empty
  full list. Capability ids `0x12`–`0xFF`
  are reserved. The `staff_levels` operation gives the tags a client shows
  after a sequence of frames and arena events; vectors `staff-levels.json`,
  with decode and encode cases in `decode.json` and `encode.json`. The
  `decode-unknown-msg-0x1f` vector, which used `0x1F` as unassigned, is now
  `decode-unknown-msg-0x20`.

- **0.17.1** — A server whose `CAPS_ACK` packs do not all fit sends entries
  unsigned before it leaves any pack out. Says that only `CAPS_ACK` can leave
  a pack out for lack of frame space; `PACK_LIST` and `PACK_LIST_ADD` take as
  many frames as the list needs. No wire or vector change.

- **0.17.0** — Assigns capability `0x10` to `pack_signatures`, which takes no
  value, and `pack_flags` bit 2 to a [signed pack
  entry](#signed-pack-entries): the pack's 32-byte key and 64-byte
  [signature](pack-format.md#signatures) (pack-format 0.15.0) follow the
  entry's `pack_idx`. A server sets it only for a client it granted
  `pack_signatures`; a `CAPS_ACK` with a signed entry and no such grant is
  `malformed`. `decode` and `encode` give a signed pack a `signature` member;
  an unsigned pack is written as before. Capability ids `0x11`–`0xFF` are
  reserved. Fails closed with older peers: an older client never offers
  `pack_signatures` and so is never sent a signed entry, and an older server
  never grants it. New vectors in `pack-signatures.json`; the earlier vectors
  are unchanged.

- **0.16.0** — Says that `CAPS_ACK`, `PACK_LIST` and `PACK_LIST_ADD` list a
  pack that fails the client's [compatibility
  gates](pack-format.md#compatibility-gates) like any other pack (pack-format
  0.14.0). A server that left such a pack out is now non-conformant. No change
  to the vectors.
- **0.15.1** — Adds the `decode` and `encode` vectors for the `personal_packs`
  scope `0x02` `hud_style` that 0.15.0 registered: a `CAPS` offering
  `hud_style` then `all`, a `CAPS_ACK` granting `hud_style`, and an unknown
  scope id dropped beside it. No change to behaviour; the earlier vectors are
  unchanged.
- **0.15.0** — Registers the `personal_packs` scope `0x02` `hud_style`
  ([personal packs](pack-format.md#personal-packs), pack-format 0.13.0): only
  personal packs that are HUD styles may run. `decode` and `encode` name it
  `"hud_style"`. It fails closed with older peers: an older server drops it
  from a `CAPS` list, as any unknown scope id, and an older client never
  offers it, so it is never granted it. Says that the
  [`hud_policy`](#operations) operation's result leaves out the `version` that
  `decode` gives a `HUD_POLICY`. The `decode` and `encode` vectors for the new
  scope follow in a later change; the earlier vectors are unchanged.
- **0.14.0** — Says what a client does when a `PACK_WANT` gets no answer
  ([A `PACK_WANT` with no answer](#a-pack_want-with-no-answer)): it MAY give
  up after a quiet period of at least 30 seconds, counted from the request and
  from each slice of a sized transfer from the server, reports it as
  `PACK_UNAVAILABLE` is reported, and sends no second `PACK_WANT` for that
  hash in the session. A late answer leaves the pack inactive for the session
  (a late archive may be cached). Reason 3's "try later" means a later
  session.
  A server SHOULD answer every `PACK_WANT`. The wire format is unchanged.
  The rule has no vectors: no operation on this page or pack format's models
  a client's clock or its outstanding requests, and adding one is left for
  later; the exact period is the client's anyway.

- **0.13.0** — Assigns capability `0x0F` to `hud_layout`, which takes no value,
  and msg `0x1E` to `HUD_POLICY` (S2C): the zone's `pack_slots` and whether
  personal HUD styles may run, for [HUD slots](lua-client-api.md#hud-slots-api-2).
  Capability ids `0x10`–`0xFF` are reserved. The `hud_policy` operation
  gives the policy in force after an arena's frames; vectors
  `hud-policy.json`. The `decode-unknown-msg-0x1e`
  vector, which used `0x1E` as unassigned, now uses `0x1F`.
- **0.12.0** — Assigns capability `0x0E` to `animated_banners`, which takes no
  value, and msg `0x1C` and `0x1D` to `BANNER_SEQ` and `BANNER_SEQ_SET`,
  defined in [animated banners](banners.md). Sessions without the grant, and
  Continuum clients, are unchanged. The decode vector for an unassigned msg
  now uses `0x1E`.

- **0.11.0** — Assigns capability `0x0D` to `own_graphics`, which takes no
  value. Its meaning is in [own graphics](own-graphics.md): granted, the
  client may draw the pilot's own graphics for the pilot alone. Sessions
  without the grant are unchanged.

- **0.10.0** — Assigns msg `0x1B` to `PACK_LIST_ADD`, a catalogue update for
  clients granted `pack_list`, so packs a zone adds during a session (for
  example by installing a [feature](zone-link.md#feature-operations)) reach
  players already online. `assemble_pack_list` accepts it. Sessions without
  the grant, and Continuum clients, are unchanged. The decode vector for an
  unassigned msg now uses `0x1C`.

- **0.9.0** — Assigns capability `0x0C` to `pack_settings`, and msg `0x18`,
  `0x19` and `0x1A` to `SETTINGS`, `SETTINGS_SET` and `SETTINGS_RESULT`,
  defined in [pack settings](pack-settings.md). Sessions without the grant
  are unchanged.

- **0.8.1** — Clarifies that a client drops `DATA` or `SHIP_VISUAL` that
  names a `pack_idx` not yet listed in `PACK_LIST`. Prose only: the wire
  format and the vectors are unchanged.

- **0.8.0** — Assigns capability `0x0B` to `pack_list` and msg `0x17` to
  `PACK_LIST`, so a zone can offer more packs than fit in one `CAPS_ACK`
  frame. With the grant, `CAPS_ACK` lists no packs and the list follows in
  `PACK_LIST` frames, sent as reliable datagrams. Adds the
  `assemble_pack_list` operation. Clients that do not offer `pack_list` are
  unchanged: they get the packs that fit, required first.

- **0.7.0** — Assigns capability `0x0A` to `personal_packs`, a list of scope
  ids like `compress`, with one scope defined: `0x01` all. Its meaning is in
  [personal packs](pack-format.md#personal-packs). Sessions without the grant
  are unchanged: the player's own packs stay off.

- **0.6.0** — Assigns capability `0x09` to `commands`, and msg `0x14`, `0x15`
  and `0x16` to `CMD_LIST_REQ`, `CMD_LIST` and `CMD_LIST_CHANGED`, defined in
  [commands](commands.md). Sessions without the `commands` grant are unchanged.
- **0.5.1** — Fixes a decode vector that still expected msg `0x06` to be
  unknown; it now uses the unassigned msg `0x07`. The wire format is unchanged.
- **0.5.0** — Assigns msg `0x06` to `COMPRESSED`, defined in
  [compression](compression.md). Sessions without the `compress` grant are
  unchanged.
- **0.4.0** — Defines what a granted `max_datagram` changes in the core
  transport: datagrams of N bytes, big-packet and sized-transfer slices of
  N − 32 bytes, and a 64-packet reliable window. It also defines when each
  side switches to them ([Core transport](#core-transport-with-max_datagram)).
  Adds the `transport_limits` operation. The wire format is unchanged, and
  sessions without the grant are unchanged.
