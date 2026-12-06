---
id: bots
title: Bots DATA messages
version: 0.1.0
status: draft
ops: [decode, encode, check_name]
errors: [truncated, unknown_msg, malformed, too_many, bad_name]
---

# Bots DATA messages

Bots is a pack for running bots in an arena. A window in the game lists the
arena's bots, and a player the server trusts to manage bots there adds one
(its ship, behaviour, team and name), removes one, or removes them all. The
server alone decides who may, starts each bot as a pilot that logs in like any
other, and takes it out again. This page defines the bytes the pack's client
script and the server's bot-control module exchange inside
[`DATA`](extension-packet.md#data-both-0x10) frames on the pack's `pack_idx`,
the [bot name rules](#bot-names), and the [server's rules](#the-servers-rules).
Clients (through the pack) and servers both implement it.

## Compatibility

Everything here travels inside extension `DATA` frames, so only peers that
completed the [capability handshake](extension-packet.md#compatibility) and
hold the pack ever see it. A client without the pack is never sent these
messages, and MUST NOT crash or stop if it receives `DATA` for a `pack_idx` it
does not know: it drops them.

A bot is an ordinary pilot to every client: it has a name, a ship and a team,
and it flies and fires as players do. A classic client sees it as a player and
needs nothing from this page.

## Payload

The first byte of every payload is the message type. Bytes after the fields a
message defines are ignored, as in
[extension message bodies](extension-packet.md#message-bodies). Numbers are
little-endian. A name is a length byte followed by that many bytes, each a
printable ASCII character (`0x20` to `0x7E`); any other byte in a name is
`malformed`.

| Type | Name | Direction |
|---|---|---|
| `0x01` | `LIST_REQ` | C2S |
| `0x02` | `ADD_REQ` | C2S |
| `0x03` | `REMOVE_REQ` | C2S |
| `0x04` | `REMOVE_ALL_REQ` | C2S |
| `0x10` | `LIST` | S2C |
| `0x11` | `RESULT` | S2C |

An unknown type is `unknown_msg`: the receiver ignores it.

**Ships and behaviours.** A `ship` is 1 (Warbird) to 8 (Shark); 0 and values
over 8 are `malformed` (a bot never spectates). A `behaviour` is one of:

| Value | Name | What the bot does |
|---|---|---|
| 1 | `idle` | Stays in its ship where it entered, and does not fire. |
| 2 | `roam` | Flies about the arena and fires. |

Any other value is `malformed` in this version.

### `LIST_REQ` (C2S, 0x01)

| Offset | Size | Type | Field | Meaning |
|---|---|---|---|---|
| 0 | 1 | u8 | `type` | `0x01` |

```
01             LIST_REQ
```

Asks for the arena's bots. The server answers with `LIST`. A pack sends it
when its window opens; after that the server sends `LIST` on every change, so
the pack does not poll.

### `ADD_REQ` (C2S, 0x02)

| Offset | Size | Type | Field | Meaning |
|---|---|---|---|---|
| 0 | 1 | u8 | `type` | `0x02` |
| 1 | 1 | u8 | `ship` | 1–8. |
| 2 | 1 | u8 | `behaviour` | 1 or 2. |
| 3 | 2 | u16 | `team` | The team (frequency), 0–9999. More is `malformed`. |
| 5 | 1 | u8 | `len` | The name's length, 0–20. More is `malformed`. 0 asks the server to choose a name. |
| 6 | `len` | ASCII | `name` | The bot's name. |

```
02 03 02 01 00 07 53 70 61 72 72 6f 77
               ADD_REQ, Spider, roam, team 1, "Sparrow"
02 01 01 00 00 00
               ADD_REQ, Warbird, idle, team 0, the server picks the name
```

### `REMOVE_REQ` (C2S, 0x03)

| Offset | Size | Type | Field | Meaning |
|---|---|---|---|---|
| 0 | 1 | u8 | `type` | `0x03` |
| 1 | 1 | u8 | `len` | The name's length, 1–20. 0, or more than 20, is `malformed`. |
| 2 | `len` | ASCII | `name` | The bot to remove, as `LIST` names it. |

```
03 07 53 70 61 72 72 6f 77    REMOVE_REQ, "Sparrow"
```

### `REMOVE_ALL_REQ` (C2S, 0x04)

| Offset | Size | Type | Field | Meaning |
|---|---|---|---|---|
| 0 | 1 | u8 | `type` | `0x04` |

```
04             REMOVE_ALL_REQ
```

Removes every bot in the requester's arena.

### `LIST` (S2C, 0x10)

| Offset | Size | Type | Field | Meaning |
|---|---|---|---|---|
| 0 | 1 | u8 | `type` | `0x10` |
| 1 | 1 | u8 | `flags` | Bit 0 (`manage`): the receiver may add and remove bots here. Other bits are 0 in this version and ignored when read. |
| 2 | 1 | u8 | `max` | The most bots this arena takes now, 0–16. More is `malformed`. |
| 3 | 1 | u8 | `count` | The bots that follow, 0–16. More is `too_many`. |
| 4 | … | | `bots` | `count` entries, below. |

Each entry:

| Size | Type | Field | Meaning |
|---|---|---|---|
| 1 | u8 | `state` | 1 `joining` (started, not in the arena yet), 2 `playing`, 3 `leaving`. Anything else is `malformed`. |
| 1 | u8 | `ship` | 1–8. |
| 1 | u8 | `behaviour` | 1 or 2. |
| 2 | u16 | `team` | 0–9999. |
| 1 | u8 | `len` | 1–20. |
| `len` | ASCII | `name` | The bot's name. |

Entries come in the order the bots were added. At most 16 entries of at most
26 bytes each, after the 4-byte head, keep a `LIST` within one `DATA` frame.

```
10 01 08 01 02 03 02 01 00 07 53 70 61 72 72 6f 77
               LIST, manage, max 8, one bot: playing, Spider, roam,
               team 1, "Sparrow"
10 00 08 00    LIST, read only, max 8, no bots
```

### `RESULT` (S2C, 0x11)

| Offset | Size | Type | Field | Meaning |
|---|---|---|---|---|
| 0 | 1 | u8 | `type` | `0x11` |
| 1 | 1 | u8 | `request` | The type of the request answered: `0x01` to `0x04`. Anything else is `malformed`. |
| 2 | 1 | u8 | `code` | The answer (below). Values over 7 are reported as is. |
| 3 | 2 | u16 | `seconds` | Optional: for code 2, the seconds until the player may ask again. |

| Code | Meaning |
|---|---|
| 0 | Done. |
| 1 | Not allowed: the player may not manage bots in this arena. |
| 2 | Too fast: too many requests in a row. |
| 3 | Full: the arena or the zone has as many bots as it takes. |
| 4 | Bad name: the name breaks the [name rules](#bot-names). |
| 5 | Name taken: a player or a bot already has the name. |
| 6 | No such bot in this arena. |
| 7 | Unavailable: the server cannot start bots now. |

`seconds` is present when the payload has at least 5 bytes.

```
11 02 00       RESULT for ADD_REQ: done
11 02 02 0a 00 RESULT for ADD_REQ: too fast, 10 seconds
```

## Bot names

A bot's name is 1 to 20 characters:

- letters `A`–`Z` and `a`–`z`, digits `0`–`9`, the space, `_`, `-` and `.`;
- the first character a letter or a digit;
- no space at the end and no two spaces in a row.

Anything else is `bad_name`. Names are compared without regard to case: "Sparrow"
and "SPARROW" are the same name.

## The server's rules

A server's bot-control module serves the Bots pack, which it also offers to
clients ([pack format](pack-format.md#zone-declaration)). For each request from
a player who is in an arena and holds the pack:

1. **Burst.** Every request counts, whatever the answer to it, `LIST_REQ`
   included: by default 5 within 10 seconds. The request beyond that stops the
   player's requests for 10 seconds by default and is answered with `RESULT`
   code 2 and `seconds` left. During the pause the server drops requests; it
   MAY answer them with code 2 too. Servers MAY set the three numbers.
2. **Who may.** `ADD_REQ`, `REMOVE_REQ` and `REMOVE_ALL_REQ` come only from a
   player who may manage bots in that arena; otherwise `RESULT` code 1, and
   nothing changes. Who may is the server's choice, but never wider than
   these: staff the server's operator gave that right, and, on a server that
   has arena owners, the arena's owner and those the owner shares it with.
   A player manages bots only in the arena they are in. `LIST_REQ` is for
   every player in the arena who holds the pack; its `manage` flag says
   whether that player may change anything. The pack shows controls by that
   flag, but the server checks every request itself.
3. **Caps.** An arena takes at most `max` bots (a server setting, at most 16),
   and the zone at most a total the server sets. An `ADD_REQ` beyond either is
   answered with code 3.
4. **Names.** An empty name asks the server to choose a free one that obeys
   the [name rules](#bot-names). A given name that breaks them is answered
   with code 4. A name in use by a player in the zone, by any bot, or by an
   account the server keeps is answered with code 5.
5. **The bot.** For a valid `ADD_REQ` the server starts the bot as a pilot of
   its own (how is the server's choice), puts it in the arena, the ship and
   the team asked for, and answers code 0. The bot logs in under its name with
   a credential that only the server issues, that works for one login, and
   that expires if unused (by default after 30 seconds). That login MUST NOT
   be treated as the account of the same name: a bot never has staff rights.
   While the bot exists, any other login under its name MUST be refused.
6. **Removing.** A `REMOVE_REQ` takes the named bot out of the arena and the
   zone (code 0), or answers code 6 if the arena has no bot of that name.
   `REMOVE_ALL_REQ` takes out every bot in the arena and answers code 0.
7. **The list.** The server answers `LIST_REQ` with `LIST`, and after every
   change to an arena's bots (added, in the arena, removed, gone) sends `LIST`
   to every player in that arena who holds the pack, each with their own
   `manage` flag.
8. **Not population.** Bots SHOULD NOT count as players in what the zone
   reports to directory servers and in its counts of players online. A server
   SHOULD remove an arena's bots once no player who is not a bot has been in
   that arena for a while (by default 60 seconds), so bots never keep an arena
   or the zone busy on their own.

A request the server cannot decode is dropped. A server MUST NOT act on
`LIST` or `RESULT` sent by a client.

## Operations

- **`decode`** — input `{ "payload_hex" }`, the `DATA` payload. The result is
  one of:
  - `{ "msg": "list_req" }`;
  - `{ "msg": "add_req", "ship", "behaviour", "team", "name" }`, with
    `behaviour` `"idle"` or `"roam"` and `name` `""` when `len` is 0;
  - `{ "msg": "remove_req", "name" }`;
  - `{ "msg": "remove_all_req" }`;
  - `{ "msg": "list", "manage", "max", "bots": [{ "state", "ship",
    "behaviour", "team", "name" }] }`, with `manage` a boolean and `state`
    `"joining"`, `"playing"` or `"leaving"`;
  - `{ "msg": "result", "request", "code" }`, plus `"seconds"` when the
    payload has it, with `request` the request's message name
    (`"list_req"`, `"add_req"`, `"remove_req"` or `"remove_all_req"`).
- **`encode`** — input `{ "message" }` in the shape `decode` returns; the
  result is `{ "payload_hex" }`. Encoding refuses a value that decoding would
  call `malformed` or `too_many`, and writes `seconds` only when the message
  has it. It writes 0 for the `flags` bits other than `manage`.
- **`check_name`** — input `{ "name" }`; the result is `{ "name" }`, the same
  name, or the error `bad_name`.

## Errors

- **`truncated`** — the payload ended before the message's last field.
- **`unknown_msg`** — the first byte is not a bots message type.
- **`malformed`** — a `ship`, `behaviour`, `team`, `state`, `max`, `request`
  or name length out of range, or a byte in a name that is not printable
  ASCII.
- **`too_many`** — a `LIST` with more than 16 entries.
- **`bad_name`** — a name that breaks the [name rules](#bot-names).

## Security considerations

- Bots cost the server a connection and a pilot each, so only players the
  server trusts may add them, the server checks that on every request, and the
  caps bound the total whoever asks.
- The burst limit counts every request, refused ones included, so a player
  cannot make the server work without limit by sending requests it will
  refuse.
- A bot's credential is the server's own, works once and expires, and never
  carries the rights of an account of the same name: nobody can take a staff
  member's name and rights by naming a bot after them, and nobody can log in
  as a bot to speak or play under its name.
- Names are printable ASCII of a fixed shape, so a bot's name cannot carry
  control characters into chat or the player list, and no two pilots share a
  name.
- The client never decides anything: its controls only send requests, and a
  `LIST` or `RESULT` from a client is ignored.

## Changes

- **0.1.0**: First version.
