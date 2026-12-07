# The extension packet and CAPS, in brief

> **DRAFT.** The type byte `0x40` is provisional until unmodified Continuum
> clients are shown to ignore it
> ([oss-core#2](https://github.com/subspace-foundation/oss-core/issues/2)). If
> that test fails, the byte changes and the framing stays as it is. See
> [Type byte](../spec/extension-packet.md#type-byte).

This note is for anyone writing a SubSpace client or server: a SubspaceServer
module, an ASSS module, a Hyperspace tool, a fork of the Open SubSpace
repositories, or something new. It summarises how extensions travel between a
client and a server. The normative text is the spec page
[Extension packet and capability handshake](../spec/extension-packet.md). Its
conformance vectors under
[conformance/vectors/extension-packet/](../conformance/vectors/extension-packet/)
are what an implementation runs to show that it agrees. Where this note and the
page differ, the page is right.

## The idea

Everything beyond the original protocol travels in **one game packet type**, in
both directions. Nothing else on the wire changes. Login, positions, the map
download and the reliable layer stay as they are.

A client opts in by sending `CAPS` after login. A server that understands it
answers with `CAPS_ACK`; one that doesn't drops it, as it drops any unknown
packet type. Until a server has seen `CAPS` from a client, it never sends that
client an extension frame. So Continuum and other classic clients never see
one, and an extended client on a classic server simply plays classic.

## Framing

Every frame starts with an 8-byte header, little-endian like the rest of the
protocol:

| Offset | Size | Field | Meaning |
|---|---|---|---|
| 0 | 1 | `type` | `0x40` |
| 1 | 1 | `proto` | Wire version of the rest of the frame; currently `1` |
| 2 | 1 | `msg` | Which message this is |
| 3 | 1 | `flags` | Bit 0 is the long flag; the other bits are 0 |
| 4 | 2 | `pack_idx` | `0xFFFF` for control messages, otherwise the pack's index |
| 6 | 2 | `len` | Payload length |
| 8 | `len` | `payload` | The message body |

A `DATA` frame for pack index 0 carrying the bytes `01 02`:

```
40 01 10 00 00 00 02 00 01 02
```

- **Size.** A frame sent as a datagram is at most 480 bytes, which leaves room
  for the core, reliable and encryption headers. A granted `max_datagram` raises
  that limit for the session
  ([Core transport](../spec/extension-packet.md#core-transport-with-max_datagram)). Larger payloads, such as pack
  archives, go in the original protocol's sized transfer, where a frame may be
  up to 16 MiB. With the long flag set, `len` is 0 and the payload runs to the
  end of the transfer.
- **Reliability** is whatever the frame is sent with: an extension frame is an
  ordinary game packet to the reliable layer underneath.
- **Unknown is ignored, never fatal.** A receiver drops a frame with a `proto`
  or `msg` it doesn't know, and keeps the connection. Every other error also
  just drops the frame
  ([Decoding order](../spec/extension-packet.md#decoding-order)).

## The handshake

```
client                                   server
  │  login (unchanged)                     │
  │ ─────────────────────────────────────▶ │
  │  login response (unchanged)            │
  │ ◀───────────────────────────────────── │
  │  CAPS: capabilities offered,           │
  │        packs already held              │
  │ ─────────────────────────────────────▶ │
  │  CAPS_ACK: capabilities granted,       │
  │            pack catalogue + pack_idx   │
  │ ◀───────────────────────────────────── │
  │  PACK_WANT / PACK_BLOB, DATA, ...      │
```

The rules that keep it safe:

1. **The client opts in.** A server MUST NOT send an extension frame to a peer
   that hasn't sent a valid `CAPS` in this session.
2. **The client waits, but not for long.** Before `CAPS_ACK`, a client sends
   nothing but `CAPS`. If no answer arrives within about 5 seconds, it carries
   on as classic. It never holds up gameplay waiting.
3. **Grant only what was offered.** `CAPS_ACK` grants a subset of the offer,
   never more. A client that receives a grant it didn't offer ignores the
   `CAPS_ACK` and stays classic
   ([Granting capabilities](../spec/extension-packet.md#granting-capabilities)).
4. **One answer per session.** A server answers the first valid `CAPS` and
   ignores any later one.
5. **No other new packet types, and login stays the same.** The login packets
   keep their fixed sizes, and a public arena never requires the handshake.

Capabilities are `cap_id`, `value_len`, `value` entries, so a decoder skips an
id it doesn't know. The current ones include extended positions, the tile
layer, ship visuals, compression, larger datagrams and position rate; the
[Capabilities](../spec/extension-packet.md#capabilities) table lists them all.
Each feature's behaviour is defined on its own page. The handshake only
negotiates it.

`CAPS_ACK` lists the zone's packs, but one frame holds only a handful. A
client that offers `pack_list` gets the whole list instead, in `PACK_LIST`
frames right after the `CAPS_ACK`
([PACK_LIST](../spec/extension-packet.md#pack_list-s2c-0x17)).

## Adding a message without a new packet type

You never need another type byte. Pick the smallest option that fits:

| You want to… | Use | What it takes |
|---|---|---|
| Send data only your pack's client and server code understand | `DATA` (`msg` `0x10`) on the pack's `pack_idx` | Nothing here. The payload layout belongs to the pack. If other implementations should speak it too, give it a spec page (as [Voice Menu](../spec/voice-menu.md) has). |
| Add a field to an existing message | Append it to the body | A minor version of that page. Receivers already ignore bytes after the fields they know ([Message bodies](../spec/extension-packet.md#message-bodies)). |
| Add a feature built into the client or server itself | A new `msg` value, switched on by a new capability | A minor version of the extension-packet page with the new `msg` and `cap_id`, plus a page for the body, with vectors. Send it only to peers whose `CAPS_ACK` granted the capability, so older peers never see it, and those that do ignore an unknown `msg`. |
| Change the header itself | A new `proto` value | A major change. Receivers ignore a `proto` they don't implement, so old and new peers can coexist. |

Unassigned `msg` and `cap_id` values are reserved for later versions of the
page, so new ones are assigned here rather than claimed by one implementation.
That way two independent servers never give the same number two meanings.

## Getting involved

Questions, proposals and implementations in any language are welcome. A
feature that more than one implementation will support starts as an issue and
a pull request in this repository, with its spec page and vectors together
([CONTRIBUTING.md](../CONTRIBUTING.md)). If your implementation runs the
vectors, it can say which tag of this repository it conforms to
([Versioning](../README.md#versioning)), and anyone can check that claim.
