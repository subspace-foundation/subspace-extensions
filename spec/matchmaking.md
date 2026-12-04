---
id: matchmaking
title: Matchmaking DATA messages
version: 0.1.0
status: draft
ops: [decode, encode]
errors: [truncated, unknown_msg, malformed]
---

# Matchmaking DATA messages

A zone with matchmaking puts players in queues and starts a match when a
queue can fill one: teams of players on their own frequencies, with lives,
ready checks, substitutes and ratings. Today players follow it in chat lines
and commands. A matchmaking pack on the client shows it instead: the queues
with their sizes and expected waits, a "match found" panel with each team's
rating and chance to win, who has not readied, the countdown, a live
scoreboard, sub offers and each player's rating change at the end, and it
joins or leaves a queue with one key or click. This page defines the bytes the
pack and a server's matchmaking module exchange inside
[`DATA`](extension-packet.md#data-both-0x10) frames on the pack's `pack_idx`.
Clients (through the pack) and servers both implement it.

The server owns everything: the queues, who is matched with whom, ratings and
results. The pack only shows what the server sends and passes on the player's
requests. The reference pack is `example.matchmaking`; a server's module is
configured with the pack id it serves, so a zone may ship its own pack that
speaks these messages under another id.

## Compatibility

- Everything here travels in extension `DATA` frames, so only clients that
  completed the [capability handshake](extension-packet.md#compatibility) and
  hold the pack see it. A client without the pack drops `DATA` for a
  `pack_idx` it does not know.
- Players without the pack, Continuum among them, keep using the zone's
  matchmaking commands (such as `?next` to join a queue). The pack adds a view
  and a shortcut, not a second way to queue: a server MUST run `JOIN`, `LEAVE`
  and `SUB_ACCEPT` through the same handling as the commands a player types
  (see [Requests](#requests)), so both kinds of player follow exactly the same
  rules.
- A server that cannot yet tell the earlier phases of a match apart MAY send
  `MATCH_STATE` only with phase `playing`, and `MATCH_END` at the end.

## Payload

The first byte of every payload is the message type. Bytes after the fields a
message defines are ignored, as in
[extension message bodies](extension-packet.md#message-bodies).

| Type | Name | Direction |
|---|---|---|
| `0x01` | `STATUS_REQ` | C2S |
| `0x02` | `JOIN` | C2S |
| `0x03` | `LEAVE` | C2S |
| `0x04` | `SUB_ACCEPT` | C2S |
| `0x11` | `QUEUES` | S2C |
| `0x12` | `MATCH_STATE` | S2C |
| `0x13` | `MATCH_END` | S2C |
| `0x14` | `SUB_OFFER` | S2C |
| `0x15` | `RESULT` | S2C |

An unknown type is `unknown_msg`: the receiver ignores it. A message received
in the wrong direction is ignored.

**Values.** Little-endian. Times are in ticks of 1/100 second, relative to when
the message is sent, except waits in `QUEUES`, which are whole seconds. A
**string** (`str8`) is a u8 byte length followed by that many bytes of UTF-8;
invalid UTF-8 is `malformed`. Ships are numbered 0–7, and 8 means spectator.
A **name** is a player name, a `str8` of 1–20 bytes. A **rating** is a u16;
`0xFFFF` means unknown.

**Size.** Every payload is at most 472 bytes, the most one `DATA` frame
carries. A longer payload is `malformed`, and an encoder refuses a message
that would be longer. The limits below keep most messages inside it: 8 queues
are at most 466 bytes, and a 4 against 4 `MATCH_STATE` at most 260. A
`MATCH_STATE` with 16 slots, long names and a long `match_type` can pass the
cap: with 20-byte names and a 16-byte `match_type` it is 476 bytes for two
teams of eight and 492 for four teams of four. A server shortens names or
sends fewer slots rather than send it.

**Decoding.** An empty payload is `truncated`, and an unknown first byte
`unknown_msg`. Then a payload over 472 bytes is `malformed`. Then the
decoder reads the fields in wire order and reports the first failure: a field
that does not fit in the bytes left is `truncated`, and a value outside its
range is `malformed`.

### `STATUS_REQ` (C2S, 0x01)

| Offset | Size | Type | Field |
|---|---|---|---|
| 0 | 1 | u8 | `type` = `0x01` |

Asks for the player's view: the server answers with `QUEUES`, and with
`MATCH_STATE` if the player is in a match. A pack sends it when it starts.

### `JOIN` (C2S, 0x02) and `LEAVE` (C2S, 0x03)

| Offset | Size | Type | Field | Meaning |
|---|---|---|---|---|
| 0 | 1 | u8 | `type` | `0x02` or `0x03` |
| 1 | 2 | u16 | `req` | Chosen by the client and returned in `RESULT`. |
| 3 | 1 + n | str8 | `queue` | A queue name from `QUEUES`, 1–16 bytes. For `LEAVE`, 0 bytes means every queue the player is in. An empty `queue` in `JOIN` is `malformed`. |

`JOIN` asks to search for a match in the queue; `LEAVE` stops searching. A
player in a group joins and leaves for the whole group, as the commands do.

```
02 07 00 03 32 76 32    JOIN, req 7, queue "2v2"
03 08 00 00             LEAVE, req 8, every queue
```

### `SUB_ACCEPT` (C2S, 0x04)

| Offset | Size | Type | Field | Meaning |
|---|---|---|---|---|
| 0 | 1 | u8 | `type` | `0x04` |
| 1 | 2 | u16 | `req` | Returned in `RESULT`. |
| 3 | 4 | u32 | `match_id` | From the `SUB_OFFER` being accepted. |

Takes the open slot a `SUB_OFFER` offered.

### `QUEUES` (S2C, 0x11)

| Offset | Size | Type | Field | Meaning |
|---|---|---|---|---|
| 0 | 1 | u8 | `type` | `0x11` |
| 1 | 1 | u8 | `queue_count` | 0–8. More is `malformed`. |
| 2 | … | | queues | `queue_count` queues, below, in the order the server lists them. |

Each queue:

| Size | Type | Field | Meaning |
|---|---|---|---|
| 1 + n | str8 | `name` | 1–16 bytes, as `JOIN` takes it. |
| 1 + n | str8 | `description` | 0–32 bytes. |
| 1 | u8 | `queue_flags` | Bit 0 **solo**: a player may join alone. Bit 1 **groups**: a group may join. Bits 2–7 are reserved: sent as 0, ignored. |
| 2 | u16 | `queued` | Players searching in the queue now, group members included. |
| 2 | u16 | `est_wait` | The server's estimate of the wait for a player who joins now, in seconds; `0xFFFF` when it has none. |
| 1 | u8 | `state` | The receiving player: 0 not in the queue, 1 searching, 2 playing a match from it. Other values are `malformed`. |
| 2 | u16 | `wait` | Seconds the player has searched, when `state` is 1; otherwise 0. |

A queue name that appears twice is `malformed`. How the server estimates the
wait (from recent matches, the queue's size, the time of day) is its own
choice; an estimate is a hint for the player, never a promise.

```
11 01 03 32 76 32 00 03 04 00 3c 00 01 0c 00
    1 queue: "2v2", no description, solo and groups, 4 searching,
    about 60 s to wait, the player searching for 12 s
```

### `MATCH_STATE` (S2C, 0x12)

| Offset | Size | Type | Field | Meaning |
|---|---|---|---|---|
| 0 | 1 | u8 | `type` | `0x12` |
| 1 | 4 | u32 | `match_id` | Chosen by the server, the same for the whole match. |
| 5 | 1 + n | str8 | `match_type` | 1–16 bytes, such as `2v2`. |
| … | 1 | u8 | `phase` | Below. Other values are `malformed`. |
| … | 4 | u32 | `ticks_left` | Until the phase ends: the time to arrive or ready, the countdown, or the match's time limit; `0xFFFFFFFF` when there is no limit. |
| … | 1 | u8 | `team_count` | 2–4. Fewer or more is `malformed`. |
| … | … | | teams | `team_count` teams, below. |

| Phase | Name | Meaning |
|---|---|---|
| 1 | `arriving` | The match was found; players are being moved to it. |
| 2 | `ready_check` | Waiting for players or teams to say they are ready. |
| 3 | `countdown` | Everyone is in; the match starts when `ticks_left` runs out. |
| 4 | `playing` | The match is on. |

Each team:

| Size | Type | Field | Meaning |
|---|---|---|---|
| 2 | u16 | `freq` | The team's frequency. Two teams with the same `freq` are `malformed`. |
| 2 | u16 | `score` | Kills, goals or rounds won: whatever the match type counts. |
| 2 | u16 | `rating` | The team's average rating, or `0xFFFF`. |
| 1 | u8 | `win_pct` | The server's predicted chance that this team wins, 0–100, or 255 for none. 101–254 is `malformed`. |
| 1 | u8 | `slot_count` | 1–8. 0, or more than 8, is `malformed`. |
| … | | slots | `slot_count` slots, below. |

The teams together have at most 16 slots; more is `malformed`.

Each slot:

| Size | Type | Field | Meaning |
|---|---|---|---|
| 1 + n | str8 | `name` | The player in the slot, 1–20 bytes; 0 bytes when the slot has no player. |
| 1 | u8 | `ship` | 0–8. Above 8 is `malformed`. |
| 1 | u8 | `lives` | Lives left, 0–254, or 255 for no limit. |
| 1 | u8 | `slot_flags` | Bit 0 **ready**. Bit 1 **lagged out**: the player has left the match and may return. Bit 2 **sub wanted**: the slot is open for a substitute. Bits 3–7 are reserved: sent as 0, ignored. |
| 1 | u8 | `lagouts` | Times the player has lagged out of this match. |
| 2 | u16 | `rating` | The player's rating, or `0xFFFF`. |

A server whose match type readies whole teams rather than players sets the
ready bit on every slot of a ready team.

```
12 2a 00 00 00 03 32 76 32 04 70 17 00 00 02
   0a 00 03 00 ff ff ff 01 04 6c 75 6d 61 01 02 00 00 b0 04
   14 00 01 00 ff ff ff 01 00 00 ff 00 00 ff ff
    match 42, "2v2", playing, 6000 ticks left, 2 teams:
    freq 10, score 3, rating and win % unknown, 1 slot: "luma", ship 1,
      2 lives, not ready, no lag-outs, rating 1200;
    freq 20, score 1, rating and win % unknown, 1 slot: empty, ship 0,
      no life limit, no rating
```

### `MATCH_END` (S2C, 0x13)

| Offset | Size | Type | Field | Meaning |
|---|---|---|---|---|
| 0 | 1 | u8 | `type` | `0x13` |
| 1 | 4 | u32 | `match_id` | As in `MATCH_STATE`. |
| 5 | 2 | u16 | `winner` | The winning team's `freq`, or `0xFFFF` for a draw. |
| 7 | 1 | u8 | `reason` | Below. |
| 8 | 8 | u64 | `game_id` | Where the server recorded the game (for a results page), or 0 when it did not. |
| 16 | 1 | u8 | `change_count` | 0–16. More is `malformed`. |
| 17 | … | | changes | `change_count` × { `name`, `u16 freq`, `i16 change` }: each player's rating change, in the server's order. |

| Reason | Name | Meaning |
|---|---|---|
| 1 | `decided` | Won on score, or by knockout. |
| 2 | `time_limit` | The time limit ran out. |
| 3 | `forfeit` | A team left or could not field enough players. |
| 4 | `cancelled` | Stopped by staff, or before it started. |

Other `reason` values are reported as they are and shown as the match having
ended.

```
13 2a 00 00 00 0a 00 01 00 00 00 00 00 00 00 00 01 04 6c 75 6d 61 0a 00 0c 00
    match 42 ended: freq 10 won on score, not recorded; "luma" +12
```

### `SUB_OFFER` (S2C, 0x14)

| Offset | Size | Type | Field | Meaning |
|---|---|---|---|---|
| 0 | 1 | u8 | `type` | `0x14` |
| 1 | 4 | u32 | `match_id` | The match with the open slot. |
| 5 | 1 + n | str8 | `match_type` | 1–16 bytes. |
| … | 2 | u16 | `freq` | The team the slot is on. |
| … | 1 | u8 | `ship` | The slot's ship, 0–7, or 8 for any. Above 8 is `malformed`. |
| … | 4 | u32 | `expires` | Ticks until the offer is withdrawn, or `0xFFFFFFFF` when the server does not say. |

A server sends it to players searching in a queue of the match's type when a
slot opens for a substitute. The pack shows it; `SUB_ACCEPT` takes it. The
first player to accept gets the slot; a later one gets `RESULT` `no_slot`.

### `RESULT` (S2C, 0x15)

| Offset | Size | Type | Field | Meaning |
|---|---|---|---|---|
| 0 | 1 | u8 | `type` | `0x15` |
| 1 | 2 | u16 | `req` | From the request. |
| 3 | 1 | u8 | `action` | 1 join, 2 leave, 3 sub. Other values are `malformed`. |
| 4 | 1 | u8 | `status` | Below. |
| 5 | 1 + n | str8 | `message` | 0–255 bytes, shown to the player. |

| Status | Name | Meaning |
|---|---|---|
| 0 | `ok` | Done. |
| 1 | `unknown_queue` | No such queue. |
| 2 | `not_allowed` | The queue does not take a player alone, or a group, or this player. |
| 3 | `already` | Already searching in that queue, or already playing a match. |
| 4 | `not_queued` | Leave: the player was not searching there. |
| 5 | `hold` | The player must wait before searching again. |
| 6 | `no_slot` | Sub: the slot was taken or the offer withdrawn. |
| 7 | `busy` | Too many requests; try again later. |
| 8 | `refused` | Refused for another reason, given in `message`. |

Other status values are reported as they are and treated as `refused`. When
`status` is not 0, `message` SHOULD say why in a sentence the player can act
on, such as the line the command would have printed.

```
15 07 00 01 00 00    RESULT req 7, join, ok, no message
```

## Server behaviour

### Requests

A server runs each request through its own handling of the matching command,
as if the player had typed it, and answers with one `RESULT`:

- `JOIN` with `queue`: the command that starts a search in that queue, such
  as `?next <queue>`.
- `LEAVE`: the command that stops a search, with the queue, or with none for
  every queue.
- `SUB_ACCEPT`: the command that takes a substitute's slot in that match.

Whatever rules those commands apply (groups, holds after leaving a match,
permissions) apply unchanged. The `RESULT` status is the server's reading of
the outcome; when it cannot tell which status fits, it sends `ok` or
`refused` with the command's reply as `message`.

A server MAY answer a player who sends requests faster than it allows with
`busy`, before running the command.

### When the server sends

- After `STATUS_REQ`: `QUEUES`, then `MATCH_STATE` if the player is in a
  match.
- When a queue changes (a player joins or leaves, the estimate changes, the
  player's own state or wait changes): `QUEUES` to each player holding the
  pack in the arena. A server MUST NOT send a player more than 2 `QUEUES` a
  second, counted in whole seconds of server time as
  [client sends](lua-client-api.md#send-and-receive) are: it sends the latest
  view when the next is allowed, and drops the ones in between. The `wait`
  field counts up on the client between messages; a server does not send
  `QUEUES` only because a wait grew.
- To every player in a match, and MAY to players watching it: `MATCH_STATE`
  when the match is found, when its phase changes, and when a score, a slot or
  a ready flag changes. A server SHOULD NOT send more than 4 a second.
- When the match ends: `MATCH_END` to the same players.
- When a slot opens for a substitute: `SUB_OFFER`, as above.

## Operations

- **`decode`** — input `{ "payload_hex" }`, the `DATA` payload. The result has
  `"msg"` (`"status_req"`, `"join"`, `"leave"`, `"sub_accept"`, `"queues"`,
  `"match_state"`, `"match_end"`, `"sub_offer"`, `"result"`) and the
  message's fields under their names in the tables above:
  - `join`, `leave`: `req`, `queue`; `sub_accept`: `req`, `match_id`.
  - `queues`: `queues`, a list of `{ "name", "description", "solo",
    "groups", "queued", "est_wait", "state", "wait" }`, with `solo` and
    `groups` booleans, `est_wait` `null` for `0xFFFF`, and `state`
    `"none"`, `"searching"` or `"playing"`.
  - `match_state`: `match_id`, `match_type`, `phase` (the name), `ticks_left`
    (`null` for `0xFFFFFFFF`), and `teams`, a list of `{ "freq", "score",
    "rating", "win_pct", "slots" }` with `slots` a list of `{ "name", "ship",
    "lives", "ready", "lagged_out", "sub_wanted", "lagouts", "rating" }`.
    `rating` is `null` for `0xFFFF`, `win_pct` `null` for 255, `lives` `null`
    for 255, and `name` `""` for an empty slot.
  - `match_end`: `match_id`, `winner` (`null` for a draw), `reason` (the
    number), `game_id` (`null` for 0), and `changes`, a list of `{ "name",
    "freq", "change" }`.
  - `sub_offer`: `match_id`, `match_type`, `freq`, `ship` (`null` for 8),
    `expires` (`null` for `0xFFFFFFFF`).
  - `result`: `req`, `action` (`"join"`, `"leave"`, `"sub"`), `status` (the
    number), `message`.

  Lists keep the wire order. Reserved bits are not reported.
- **`encode`** — input `{ "message" }` in the shape `decode` returns; the
  result is `{ "payload_hex" }`, with reserved bits 0. Encoding refuses what
  decoding would refuse, a payload over 472 bytes included.

## Errors

- **`truncated`** — the payload is empty, or ended before the message's last
  field.
- **`unknown_msg`** — the first byte is not a matchmaking message type.
- **`malformed`** — a payload over 472 bytes, a value outside the range this
  page gives, a duplicate queue name or team frequency, or invalid UTF-8.

## Security considerations

- The server is the only judge. A client sends requests, never queue
  contents, match state or results; a server MUST NOT accept a message type
  meant for clients from a client.
- Requests go through the same command handling as typed commands, so the
  pack cannot do anything a player could not do by typing, and a server keeps
  one set of rules to get right.
- Counts and string lengths come from the wire: a decoder checks each against
  the bytes present before reading on, and the 472-byte cap bounds every
  message.
- `MATCH_STATE` and `MATCH_END` carry only what the zone already announces in
  the arena (names, ships, lives, scores, ratings), and never positions.
  `QUEUES` tells each player only their own state and wait.
- Names, descriptions and messages are shown as plain text, never interpreted
  as markup or commands.
