---
id: voice-menu
title: Voice Menu DATA messages
version: 0.2.0
status: draft
ops: [decode, encode, parse_phrases, square]
errors: [truncated, unknown_msg, malformed, bad_line, bad_code, duplicate, no_menu, too_long, empty]
---

# Voice Menu DATA messages

Voice Menu is a pack of quick voice lines. A player opens a menu from the
keyboard, walks it with letters, and picks a line such as "Defend the base!".
The server sends the line as the player's own chat, to the whole arena or to
the player's team, so every client reads it, and tells the clients that hold
the pack which clip to play. This page defines the bytes the pack's client
script and the server's voice module exchange inside
[`DATA`](extension-packet.md#data-both-0x10) frames on the pack's `pack_idx`,
the [phrase table](#the-phrase-table) both of them read, and the
[server's rules](#the-servers-rules) for a line. Clients (through the pack)
and servers both implement it.

Version 0.1.0 defined numbered clips played to the arena (`PLAY_REQ`, `PLAY`).
They are unchanged. Version 0.2.0 adds phrases (`SAY_REQ`, `SAY`), which carry
text, scope and a voice.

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
| `0x04` | `SAY_REQ` | C2S |
| `0x05` | `SAY` | S2C |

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
| 1 | 1 | u8 | `reason` | Why the request was refused (below). 0 is `malformed`; other values are reported as is. |
| 2 | 2 | u16 | `seconds` | Optional: for reason 4, the seconds until the player may speak again. |

| Reason | Meaning |
|---|---|
| 1 | Invalid clip (`PLAY_REQ`). |
| 2 | Too fast (`PLAY_REQ`). |
| 3 | Unknown phrase or voice (`SAY_REQ`). |
| 4 | Silenced: too many lines in a row (`SAY_REQ`). |
| 5 | Not allowed: the player may not send that chat now, or the arena has voice lines off (`SAY_REQ`). |

`seconds` is present when the payload has at least 4 bytes. A client that
does not read it (a 0.1.0 client) ignores the extra bytes.

```
03 02          NACK, too fast
03 04 0a 00    NACK, silenced, 10 seconds left
```

### `SAY_REQ` (C2S, 0x04)

| Offset | Size | Type | Field | Meaning |
|---|---|---|---|---|
| 0 | 1 | u8 | `type` | `0x04` |
| 1 | 1 | u8 | `voice` | The voice to speak in, a voice id of the [phrase table](#the-phrase-table). 0 is `malformed`. |
| 2 | 1 | u8 | `len` | The code's length, 1–8. Anything else is `malformed`. |
| 3 | `len` | ASCII | `code` | The phrase's code: `len` letters `a`–`z`. Any other byte is `malformed`. |

```
04 01 02 67 68    SAY_REQ, voice 1, "gh"
```

### `SAY` (S2C, 0x05)

| Offset | Size | Type | Field | Meaning |
|---|---|---|---|---|
| 0 | 1 | u8 | `type` | `0x05` |
| 1 | 2 | u16 | `pid` | The player who spoke. |
| 3 | 1 | u8 | `scope` | 1 the arena (`global`), 2 the player's team (`team`). Anything else is `malformed`. |
| 4 | 1 | u8 | `voice` | As in `SAY_REQ`. |
| 5 | 1 | u8 | `len` | As in `SAY_REQ`. |
| 6 | `len` | ASCII | `code` | As in `SAY_REQ`. |

```
05 02 01 02 01 02 64 62    SAY, pid 0x0102, team, voice 1, "db"
```

A client that holds the pack plays the phrase's clip in that voice,
`sounds/voice<voice>/<code>.wav` ([layout](#pack-layout)), without a position
in the world. A client that has no such clip plays nothing. The text has
already arrived as a chat line; `SAY` carries no text.

## The phrase table

The pack holds its phrases in one UTF-8 text file,
`assets/voice/phrases.txt`. The client script reads it (with
[`oss.read`](lua-client-api.md#reading-the-packs-files)) to build its menu,
and the server reads it from the archive it offers to know each phrase's text
and scope. One table serves both, so they cannot disagree.

Lines end with LF; a CR before the LF is dropped. A line that is empty, only
spaces, or starts with `#` is skipped. Every other line is a record, its
fields separated by one TAB each:

| Record | Fields |
|---|---|
| `voice` | `id` (1–255, decimal, no sign or leading zero), `name` (1–24 characters) |
| `menu` | `code`, `label` (1–40 characters) |
| `say` | `code`, `scope` (`global` or `team`), `label` (1–40 characters), `text` (1–200 bytes) |

```
voice	1	Standard
menu	g	Global
say	gh	global	Hi	Hi!
menu	t	Target
say	ta	team	Target acquired	Target at {square}!
```

- A record with another first field, the wrong number of fields, an empty
  field, a bad `id`, `scope` or text with a control character (below `0x20`,
  or `0x7F`) is `bad_line`.
- A `code` is 1–8 letters `a`–`z`; anything else is `bad_code`.
- Two voices with one `id`, or two records (`menu` or `say`) with one `code`,
  are a `duplicate`.
- Every code longer than one letter is reached through menus: the code
  without its last letter MUST be a `menu`'s code, else `no_menu`. So a
  `say` code is never the start of another code, and the last letter of a
  `say` sends it.
- A name, label or text over its length, or a file over 65 536 bytes, is
  `too_long`.
- A table without at least one `voice` and one `say` is `empty`.

A file over the size limit is refused before anything else. Otherwise the
first error in file order is reported, and `no_menu` and `empty` only once
every line has been read.

The order of records is the order a menu lists them; records may come in any
order otherwise (a `say` may come before its `menu`).

**`{square}`.** In a `say` text, each `{square}` is replaced by the map square
the speaking player is in when the server sends the line, as the radar names
it: a column letter `A`–`T` and a row number `1`–`20` (`G7`). With the map's
16 384 pixels split into 20 columns and 20 rows, the column is
`floor(x × 20 / 16384)` and the row `floor(y × 20 / 16384) + 1`, clamped to
the map. A spectator's square is their camera's position. No other
placeholder exists; other braces are text.

### Pack layout

```
assets/voice/phrases.txt         the phrase table
sounds/voice<id>/<code>.wav      a clip: voice id, phrase code
```

Every phrase SHOULD have a clip in every voice. A label is what the menu
shows, and a text is what the line says; they often match.

## The server's rules

A server's voice module serves one Voice Menu pack, which it also offers to
clients ([pack format](pack-format.md#zone-declaration)); it reads the phrase
table from that archive. If the table does not parse, the module answers no
`SAY_REQ` at all and reports the error in its log.

For each `SAY_REQ` from a player who is in an arena and holds the pack:

1. **Burst.** Every request counts, whatever the answer to it: a player may
   send a few in a row, by default 3 within 6 seconds. The request beyond
   that silences the player's voice lines for 10 seconds by default and is
   answered with `NACK` 4 with `seconds` left. During the silence the server
   drops requests; it MAY answer them with `NACK` 4 too. Arenas MAY set the
   three numbers. Counting refused requests too means a client cannot make
   the server work without limit by asking for phrases that do not exist or
   lines it may not say.
2. **Phrase.** `voice` must be a voice id of the table and `code` a `say`
   record's code; otherwise `NACK` 3.
3. **Allowed.** The player must be allowed to send that chat now, by the
   rules the server applies to typed public chat (`global`) or team chat
   (`team`): mutes, the arena's chat restrictions, the player's own chat
   mask. The arena may turn voice lines off. Otherwise `NACK` 5.
4. **The line.** The server sends the phrase's text, with `{square}` filled,
   as the player's own chat: public chat to the arena for `global`, team
   chat to the player's frequency for `team`. It goes out as typed chat
   would, with no chat sound, so every client, classic or not, shows it, and
   whatever watches the arena's chat sees it. It counts toward the server's
   chat flood limit like a typed line, so a player who mixes voice lines and
   typed chat can be muted for flooding as one who only types.
5. **The clip.** Right after, the server sends `SAY` to every player who
   received that chat line and holds the pack, the speaker included, each on
   their own `pack_idx`. Nobody who did not receive the line is told of it.

A client without the pack sees only the chat line.

## Operations

- **`decode`** — input `{ "payload_hex" }`, the `DATA` payload. The result is
  `{ "msg": "play_req", "clip_id" }`, `{ "msg": "play", "clip_id", "pid" }`,
  `{ "msg": "nack", "reason" }` (plus `"seconds"` when the payload has it),
  `{ "msg": "say_req", "voice", "code" }` or
  `{ "msg": "say", "pid", "scope", "voice", "code" }`, with `scope`
  `"global"` or `"team"`.
- **`encode`** — input `{ "message" }` in the shape `decode` returns; the
  result is `{ "payload_hex" }`. Encoding refuses a value that decoding would
  call `malformed`, and writes `seconds` only when the message has it.
- **`parse_phrases`** — input `{ "text" }`, the file's content. The result is
  `{ "voices": [{ "id", "name" }], "menus": [{ "code", "label" }],
  "phrases": [{ "code", "scope", "label", "text" }] }`, each list in file
  order.
- **`square`** — input `{ "x", "y" }` in map pixels; the result is
  `{ "square" }`, such as `"G7"`.

## Errors

- **`truncated`** — the payload ended before the message's last field.
- **`unknown_msg`** — the first byte is not a voice message type.
- **`malformed`** — `clip_id`, `reason` or `voice` is 0; a code's length or
  letters, or a `scope`, is out of range.
- **`bad_line`**, **`bad_code`**, **`duplicate`**, **`no_menu`**,
  **`too_long`**, **`empty`** — the [phrase table](#the-phrase-table) is
  refused, as that section says.

## Security considerations

- The server is the only judge of `clip_id` and rate: clients send requests,
  never `PLAY`. A server MUST NOT relay a `PLAY` received from a client.
- Rate limiting is per player and counts every request, refused ones
  included, so one player cannot flood the arena with sound or make the
  server look up phrases without limit. Requests over the limit cost the
  server one comparison and are dropped. Lines also count toward the chat
  flood limit.
- A client asks for a phrase by code; the text comes from the server's own
  copy of the table. A client cannot make the server say anything a player
  could not already type, and a line obeys every rule typed chat obeys.
- `SAY` reaches only players who received the chat line, so a team line's
  clip tells no other team anything.
- The client never trusts `SAY` for text: it only picks a clip from the
  pack.

## Changes

- **0.2.0**: phrases: `SAY_REQ`, `SAY`, `NACK` reasons 3–5 and `seconds`;
  the phrase table and `{square}`; the server's rules for a line; the
  `parse_phrases` and `square` operations.
- **0.1.0**: First version.
