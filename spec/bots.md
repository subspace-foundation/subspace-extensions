---
id: bots
title: Bots DATA messages
version: 0.5.1
status: draft
ops: [decode, encode, check_name, who_plays, room, fill]
errors: [truncated, unknown_msg, malformed, too_many, bad_name]
---

# Bots DATA messages

Bots is a pack for running bots in an arena. A window in the game lists the
arena's bots, and a player the server trusts to manage bots there adds one
(its ship, behaviour, team, priority and name), changes its team or priority,
sets how many players a team fields, removes one, or removes them all. Bots
[make room for pilots](#making-room-for-pilots): when pilots fill a team, its
lowest-priority bots step aside, and they come back when the pilots go. Since
0.5.0 an arena may also [fill teams](#filling-teams): the zone adds bots of
its own up to a team's match size, and takes them away as pilots come. The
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

0.2.0 changes the bytes of `ADD_REQ` and `LIST` (see [Changes](#changes)).
The pack's client script and the server's module MUST speak the same version
of this page; a server offers the pack whose version matches its module, so a
client that holds the server's pack always does.

0.3.0 adds a bot's [skill](#skill) as optional fields at the ends of
`ADD_REQ`, `SET_REQ` and `LIST`, so it reads both ways with 0.2.0: a 0.2.0
reader ignores the bytes after the fields it knows, and a 0.2.0 message,
which has none, reads as the arena's default skill (and, in `SET_REQ`, as no
change to it).

0.4.0 adds a bot's [senses](#senses) the same way: an optional byte after
`skill` in `ADD_REQ` and `SET_REQ`, and in `LIST` two bits of `flags`, which
0.3.0 ignores, and an optional bit for each bot after the skills.

0.5.0 adds [filling teams](#filling-teams) the same way: in `LIST` a bit of
`flags`, whether the arena fills teams, and an optional byte after `machine`,
how many of the last entries are the zone's fill bots. A 0.4.0 reader ignores
both and shows fill bots as bots; it may offer to change or remove one, which
the server answers with code 6. The requests are unchanged.

## Payload

The first byte of every payload is the message type. Bytes after the fields a
message defines are ignored, as in
[extension message bodies](extension-packet.md#message-bodies). Numbers are
little-endian. A name is a length byte followed by that many bytes, each a
printable ASCII character (`0x20` to `0x7E`); any other byte in a name is
`malformed`. Decoding checks only that: whether a name obeys the [name
rules](#bot-names) is the server's question (`RESULT` code 4) and
`check_name`'s.

Fields are read in the order the tables give them, and each is checked as it
is read: the first field that is out of range, or that the payload ends
before, gives the error. So a `LIST` whose `count` is 17 is `too_many` even
when nothing follows it.

| Type | Name | Direction |
|---|---|---|
| `0x01` | `LIST_REQ` | C2S |
| `0x02` | `ADD_REQ` | C2S |
| `0x03` | `REMOVE_REQ` | C2S |
| `0x04` | `REMOVE_ALL_REQ` | C2S |
| `0x05` | `SET_REQ` | C2S |
| `0x06` | `MATCH_REQ` | C2S |
| `0x10` | `LIST` | S2C |
| `0x11` | `RESULT` | S2C |

An unknown type is `unknown_msg`: the receiver ignores it.

**Ships and behaviours.** A `ship` is 1 (Warbird) to 8 (Shark); 0 and values
over 8 are `malformed` (a bot never spectates by choice). A `behaviour` is one
of:

| Value | Name | What the bot does |
|---|---|---|
| 1 | `idle` | Stays in its ship where it entered, and does not fire. |
| 2 | `roam` | Flies about the arena and fires at enemies it meets. |
| 3 | `chase` | Flies at the nearest enemy and fires at it. With no enemy in the arena, it roams. |
| 4 | `patrol` | Flies to each of its waypoints in turn and, after the last, to the first again, round and round, and fires at enemies it meets on the way without leaving its route to follow them. |
| 5 | `guard` | Stays in its region. It flies at the nearest enemy inside the region and fires at it; when none is inside, it waits in the region, and it goes back there whenever it is outside. |

Any other value is `malformed`. An **enemy** is a pilot in a ship, bot or not,
on another team than the bot's. "Nearest" is by distance in the arena, the
server's own measure; between two at the same distance the server chooses.
How a bot flies, aims and fires is the server's choice: this page says what it
goes for, not how well.

**Teams and priority.** A `team` is a frequency, 0–9999; more is `malformed`.
A `priority` is 1–9; 0, or more than 9, is `malformed`. When a team has no room for
all its bots, lower priorities step aside first (see [Making room for
pilots](#making-room-for-pilots)).

<a id="skill"></a>**Skill.** A `skill` is how well a bot plays: 1 `easy`, 2 `normal`, 3 `hard`
or 4 `expert`, or 0 `default`, the arena's own level, which the server sets.
More than 4 is `malformed`. How each level plays is the server's choice; a
higher level plays better, but never by knowing more than a player in its
place would. A server MAY hold an arena's bots to a highest level it allows
(see [the server's rules](#the-servers-rules)).

<a id="senses"></a>**Senses.** A bot's `senses` are how fast and how far it
takes in the arena, apart from its skill: 1 `human`, a player's senses (it
learns what happens a little late, reacts to something new after a
moment, and sees about a screen around it, so it can be snuck up on), or
2 `machine`, the bot at its fastest (nothing added to the time the zone's
updates take to reach it, no reaction time, and every ship the zone sends
it), or 0 `default`, the arena's own, which the server sets. More than 2 is
`malformed`. Either way a bot never knows what a client in its place would
not be sent or would not show: no cloaked enemy, no stealthed enemy off
its screen, and nothing the zone does not send. The values behind each are
the server's choice. A server MAY not allow `machine` in an arena (see
[the server's rules](#the-servers-rules)). Any skill comes with either
senses.

**Waypoints and regions.** A waypoint is a tile, `x` and `y` each 0–1023 (u16;
more is `malformed`). A `patrol` bot has 1 to 16 waypoints, in the order it
flies them; with one, it holds that tile. A `guard` bot names one region of
the arena's map, 1–32 printable ASCII characters, as the map names it (map
region names are compared exactly). A waypoint on a wall is flown as near as
the bot can get.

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
| 2 | 1 | u8 | `behaviour` | 1–5. |
| 3 | 2 | u16 | `team` | 0–9999. |
| 5 | 1 | u8 | `priority` | 1–9. |
| 6 | 1 | u8 | `len` | The name's length, 0–20. More is `malformed`. 0 asks the server to choose a name. |
| 7 | `len` | ASCII | `name` | The bot's name. |
| | | | `route` | Only for `patrol`: a u8 `count`, 1–16 (0, or more than 16, is `malformed`), then `count` waypoints, each u16 `x` and u16 `y`. |
| | | | `region` | Only for `guard`: a u8 length, 1–32 (0, or more than 32, is `malformed`), then the region's name. |
| | 1 | u8 | `skill` | Optional (0.3.0): the bot's [skill](#skill), 0–4. A payload that ends before it asks for 0, the arena's default. |
| | 1 | u8 | `senses` | Optional (0.4.0): the bot's [senses](#senses), 0–2. A payload that ends before it asks for 0, the arena's default. |

The route or region follows the name directly. The other behaviours have
neither. `skill` comes after the route or region if there is one, and
`senses` after `skill`: to give senses, a pack gives a skill too (0 for the
arena's default).

```
02 03 02 01 00 05 07 53 70 61 72 72 6f 77
               ADD_REQ, Spider, roam, team 1, priority 5, "Sparrow"
02 01 01 00 00 05 00
               ADD_REQ, Warbird, idle, team 0, priority 5, the server picks the name
02 02 04 02 00 08 04 45 64 67 65 02 0a 00 14 00 c8 00 14 00
               ADD_REQ, Javelin, patrol, team 2, priority 8, "Edge",
               route (10, 20) then (200, 20)
02 05 05 00 00 03 00 04 62 61 73 65
               ADD_REQ, Leviathan, guard, team 0, priority 3, the server
               picks the name, region "base"
02 03 02 01 00 05 07 53 70 61 72 72 6f 77 03
               ADD_REQ, Spider, roam, team 1, priority 5, "Sparrow", hard
02 03 02 01 00 05 07 53 70 61 72 72 6f 77 03 02
               ADD_REQ, Spider, roam, team 1, priority 5, "Sparrow", hard,
               machine senses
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

### `SET_REQ` (C2S, 0x05)

| Offset | Size | Type | Field | Meaning |
|---|---|---|---|---|
| 0 | 1 | u8 | `type` | `0x05` |
| 1 | 1 | u8 | `len` | The name's length, 1–20. 0, or more than 20, is `malformed`. |
| 2 | `len` | ASCII | `name` | The bot, as `LIST` names it. |
| 2+`len` | 2 | u16 | `team` | Its new team, 0–9999. |
| 4+`len` | 1 | u8 | `priority` | Its new priority, 1–9. |
| 5+`len` | 1 | u8 | `skill` | Optional (0.3.0): its new [skill](#skill), 0–4. A payload that ends before it leaves the skill as it is. |
| 6+`len` | 1 | u8 | `senses` | Optional (0.4.0): its new [senses](#senses), 0–2. A payload that ends before it leaves the senses as they are. |

Sets team and priority; to change one, a pack sends the other as `LIST` has
it. With `skill`, it sets that too; 0 puts the bot back on the arena's
default. `senses` likewise, after `skill`: a pack that changes only a bot's
senses sends its skill as `LIST` has it. Ship, behaviour, route and region stay as added; to change them, a
pack removes the bot and adds it again.

```
05 07 53 70 61 72 72 6f 77 02 00 08
               SET_REQ, "Sparrow", team 2, priority 8
05 07 53 70 61 72 72 6f 77 02 00 08 04
               SET_REQ, "Sparrow", team 2, priority 8, expert
05 07 53 70 61 72 72 6f 77 02 00 08 04 01
               SET_REQ, "Sparrow", team 2, priority 8, expert, human senses
```

### `MATCH_REQ` (C2S, 0x06)

| Offset | Size | Type | Field | Meaning |
|---|---|---|---|---|
| 0 | 1 | u8 | `type` | `0x06` |
| 1 | 2 | u16 | `team` | 0–9999. |
| 3 | 1 | u8 | `size` | The team's **match size**, 1–16: how many players it fields, pilots and bots together. 0 removes the team's match size. More than 16 is `malformed`. |

```
06 02 00 04    MATCH_REQ, team 2 fields 4
06 02 00 00    MATCH_REQ, team 2 has no match size
```
### `LIST` (S2C, 0x10)

| Offset | Size | Type | Field | Meaning |
|---|---|---|---|---|
| 0 | 1 | u8 | `type` | `0x10` |
| 1 | 1 | u8 | `flags` | Bit 0 (`manage`): the receiver may add and remove bots here. Bit 1 (0.4.0, `machine_default`): the arena's default [senses](#senses) are `machine`; 0, `human`. Bit 2 (0.4.0, `no_machine`): the arena does not allow `machine` senses. A server never sets both bits 1 and 2; a reader takes them as they are. Bit 3 (0.5.0, `fill_teams`): the arena [fills teams](#filling-teams). Other bits are 0 in this version and ignored when read. |
| 2 | 1 | u8 | `max` | The most bots this arena takes now, 0–16: the arena's own limit, or fewer when the zone's total leaves less room (see [Limits](#limits)). More is `malformed`. |
| 3 | 1 | u8 | `count` | The bots that follow, 0–16. More is `too_many`. |
| 4 | … | | `bots` | `count` entries, below. |
| | 1 | u8 | `matches` | The match sizes that follow, 0–8. More is `too_many`. |
| | … | | | `matches` entries, each u16 `team` (0–9999) and u8 `size` (1–16; anything else is `malformed`), in increasing order of team; a team twice, or out of order, is `malformed`. |
| | … | | `skills` | Optional (0.3.0): each bot's [skill](#skill), two to a byte, `count` / 2 bytes rounded up. The first bot's is the low four bits of the first byte, the second's the high four, the third's the low four bits of the next byte, and so on; when `count` is odd the last byte's high four bits are 0 and ignored. Each is 0–4; more is `malformed`. With no bytes after the match sizes, or when `count` is 0, there are none and every bot shows as `default`; with some, but fewer than `count` / 2 rounded up, the payload is `truncated`. |
| | 2 | u16 | `machine` | Optional (0.4.0), only after the skills: a bit for each bot, the first bot's bit 0, the second's bit 1, and so on: 1 when the bot has `machine` [senses](#senses) now, whether asked for or the arena's default; 0, `human`. Bits from `count` up are 0 and ignored. When `count` is 0, or there are no skills or no bytes after them, there is none and no bot's senses are shown; with one byte after the skills, the payload is `truncated`. |
| | 1 | u8 | `fill` | Optional (0.5.0), only after `machine`: how many of the last entries are the zone's [fill bots](#filling-teams), 0–`count`; more is `malformed`. With no byte after `machine`, there is none and no bot is shown as a fill bot. |

Each bot entry:

| Size | Type | Field | Meaning |
|---|---|---|---|
| 1 | u8 | `state` | 1 `joining` (started, not in the arena yet), 2 `playing`, 3 `leaving` (stepping aside: spectating, still in the arena), 4 `waiting` (kept, out of the arena until its team has room). Anything else is `malformed`. |
| 1 | u8 | `ship` | 1–8. |
| 1 | u8 | `behaviour` | 1–5. |
| 2 | u16 | `team` | 0–9999. |
| 1 | u8 | `priority` | 1–9. |
| 1 | u8 | `len` | 1–20. |
| `len` | ASCII | `name` | The bot's name. |

Entries come in the order the bots were added, and since 0.5.0 the zone's fill
bots after all the others, in the order the zone added them. Routes and
regions are not listed. At most 16 entries of at most 27 bytes each after the
4-byte head, 8 match sizes of 3 bytes each after the count byte, 8 bytes of
skills, 2 of `machine` and 1 of `fill` make at most 472 bytes: with the 8-byte
frame header, a `LIST` fits one `DATA` frame within the default frame limit of
480 bytes.
(So skills are four bits each, and senses one bit, the senses the bot has
rather than those asked for: anything larger would not fit. A pack shows a
bot that follows the arena's default by its senses now; `flags` says what
the default is.) A server speaking 0.3.0 always sends the skills when
`count` is more than 0, one speaking 0.4.0 the skills and `machine`, and
one speaking 0.5.0 the skills, `machine` and `fill`.

```
10 01 08 01 02 03 02 01 00 05 07 53 70 61 72 72 6f 77 00
               LIST, manage, max 8, one bot: playing, Spider, roam,
               team 1, priority 5, "Sparrow"; no match sizes
10 00 08 00 01 02 00 04
               LIST, read only, max 8, no bots; team 2 fields 4
10 01 08 01 02 03 02 01 00 05 07 53 70 61 72 72 6f 77 00 03
               LIST, manage, max 8, one bot: playing, Spider, roam,
               team 1, priority 5, "Sparrow"; no match sizes; skills:
               Sparrow hard
10 03 08 01 02 03 02 01 00 05 07 53 70 61 72 72 6f 77 00 03 01 00
               LIST, manage, the arena's default senses machine, max 8,
               one bot: playing, Spider, roam, team 1, priority 5,
               "Sparrow"; no match sizes; skills: Sparrow hard; Sparrow
               has machine senses
10 09 08 02 02 03 02 01 00 05 07 53 70 61 72 72 6f 77 02 01 02 01 00 01
   04 42 6f 74 31 01 01 00 02 00 00 00 01
               LIST, manage, fills teams, max 8, two bots: Sparrow as
               above, and the zone's fill bot "Bot1" (Warbird, roam,
               team 1); team 1 fields 2; skills: both default; human
               senses; the last 1 entry is a fill bot
```

### `RESULT` (S2C, 0x11)

| Offset | Size | Type | Field | Meaning |
|---|---|---|---|---|
| 0 | 1 | u8 | `type` | `0x11` |
| 1 | 1 | u8 | `request` | The type of the request answered: `0x01` to `0x06`. Anything else is `malformed`. |
| 2 | 1 | u8 | `code` | The answer (below). Values over 11 are reported as is. |
| 3 | 2 | u16 | `seconds` | Optional: the seconds until the player may ask again. A server writes it only with code 2. |

| Code | Meaning |
|---|---|
| 0 | Done. |
| 1 | Not allowed: the player may not manage bots in this arena. |
| 2 | Too fast: too many requests in a row. |
| 3 | Full: the arena or the zone has as many bots as it takes. |
| 4 | Bad name: the name breaks the [name rules](#bot-names). |
| 5 | Name taken: a player or a bot already has the name. |
| 6 | No such bot in this arena, or since 0.5.0 a [fill bot](#filling-teams), which only the zone changes. |
| 7 | Unavailable: the server cannot start bots now. |
| 8 | No such region: the arena's map has no region of that name. |
| 9 | Too many match sizes: the arena already has 8 teams with one. |
| 10 | Bad team: the team is the server's spectator frequency. |
| 11 | Your limit: the player has added as many bots as one player may. |

`seconds` is present when the payload has at least 5 bytes, whatever the
code; a payload of 4 bytes has no `seconds` and is not `truncated`.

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
   MAY answer them with code 2 too. Servers MAY set the three numbers. A
   request the server cannot decode counts too, and is dropped.
2. **Who may.** Every request but `LIST_REQ` comes only from a player who
   may manage bots in that arena; otherwise `RESULT` code 1, and
   nothing changes. Who may is the server's choice, but never wider than
   these: staff the server's operator gave that right, and, on a server that
   has arena owners, the arena's owner and those the owner shares it with.
   A player manages bots only in the arena they are in. `LIST_REQ` is for
   every player in the arena who holds the pack; its `manage` flag says
   whether that player may change anything. The pack shows controls by that
   flag, but the server checks every request itself.
3. **Limits.** An `ADD_REQ` beyond the [limits](#limits) is answered with
   code 3, 7 or 11 as the limits say.
4. **Names.** An empty name asks the server to choose a free one that obeys
   the [name rules](#bot-names). A given name that breaks them is answered
   with code 4. A name in use by a player in the zone, by any bot, or by an
   account the server keeps is answered with code 5.
5. **The bot.** For a `guard` bot whose region the arena's map does not have,
   the server answers code 8 and adds nothing. For a valid `ADD_REQ` it adds
   the bot with the ship, behaviour, team, priority, route or region and
   [skill](#skill) asked for, and answers code 0. The arena's bots are then placed again, with the
   new one, as [Making room for pilots](#making-room-for-pilots) says: if it
   is to play, the server starts it as a pilot of its own (how is the
   server's choice) and puts it in the arena, the ship and the team;
   otherwise it is `waiting`. So a new bot on a full team plays if its
   priority is higher than another's there, and the lowest-priority bot of
   that team then steps aside. The bot logs in under its name with
   a credential that only the server issues, that works for one login, and
   that expires if unused (by default after 30 seconds). That login MUST NOT
   be treated as the account of the same name: a bot never has staff rights.
   While the bot exists, any other login under its name MUST be refused.
   **Skill:** a bot with skill 0 plays at the arena's default level, and
   follows it if the server's operator changes it. A server MAY hold an
   arena to a highest level: it then answers code 0 and gives the bot that
   level in place of a higher one asked for, and `LIST` shows the skill the
   bot has. A changed skill takes effect when the bot next starts: the
   server MAY restart a playing bot at once to give it its new skill, as a
   bot that steps aside and comes back.
   **Senses:** likewise, a bot with senses 0 has the arena's default
   senses, and follows them if the operator changes them. A server MAY not
   allow `machine` in an arena: it then answers code 0 and gives the bot
   `human` in place of `machine` asked for, and the arena's default is
   `human` whatever the operator set. `LIST` shows the senses the bot has,
   and changed senses take effect as a changed skill does.
6. **Removing.** A `REMOVE_REQ` takes the named bot out of the arena and the
   zone (code 0), or answers code 6 if the arena has no bot of that name.
   `REMOVE_ALL_REQ` takes out every bot in the arena and answers code 0. A
   removed bot is gone, waiting or not; the arena's match sizes stay. Since
   0.5.0, a `REMOVE_REQ` naming a [fill bot](#filling-teams) is answered with
   code 6, and `REMOVE_ALL_REQ` takes out only the bots players added: the
   zone's fill bots are then as [Filling teams](#filling-teams) says.
7. **Changing.** A `SET_REQ` for a bot the arena does not have, or since
   0.5.0 for a fill bot, is answered with code 6. Otherwise the server
   gives the bot its new team and priority, and its new skill and senses
   when the request has them (as for `ADD_REQ`), and answers code 0; a
   playing bot moves to its new team at once, and the arena's bots are then
   placed again as [Making room for pilots](#making-room-for-pilots) says.
8. **Match sizes.** A `MATCH_REQ` sets or removes one team's match size and
   answers code 0, after which the arena's bots are placed again. Setting a
   ninth team's match size is answered with code 9 and changes nothing;
   changing or removing one that is set never is. Match sizes belong to the
   arena: a team may have one with no bots on it.
9. **The list.** The server answers `LIST_REQ` with `LIST`, and after every
   change to an arena's bots or match sizes (added, changed, in the arena,
   stepping aside, waiting, back, removed, gone) sends `LIST` to every player
   in that arena who holds the pack, each with their own `manage` flag.
10. **Not population.** Bots SHOULD NOT count as players in what the zone
   reports to directory servers and in its counts of players online.
11. **Idle arenas.** A server MUST remove an arena's bots, waiting ones
   included, once the arena has had no [pilot](#making-room-for-pilots) for a
   while: 60 seconds by default, and at most 10 minutes, counted from when
   its last pilot left or, if it has had none since its first bot was
   added, from that add. Spectators do not keep bots: a manager who only
   watches them loses them too. The zone's fill bots go with them, and none
   is added again until the arena has a pilot. Bots never keep an
   arena or the zone busy on their own, and the room they took in the limits
   comes back. The arena's match sizes stay.

The rules apply in this order, and the first that refuses a request gives
its code. Bot names in requests are matched without regard to case, as the
[name rules](#bot-names) compare them. A server whose game has a spectator
frequency (8025 on classic servers) answers an `ADD_REQ`, `SET_REQ` or
`MATCH_REQ` for that team with code 10, checked right after rule 2 and
so before the limits, and
changes nothing: a bot is never
put on the spectators' team. A server MUST NOT act on `LIST` or `RESULT`
sent by a client.

### Limits

A server states two limits, both its own settings:

- **per arena**: the most bots one arena has, 0–16;
- **zone-wide**: the most bots all arenas have together, 0–65535.

It MAY state a third, and a server that has arena owners SHOULD:

- **per player**: the most bots one player has added that still exist, in
  all arenas together. Each bot counts against the player whose `ADD_REQ`
  added it, until it is removed, whoever removes it. When a server states
  it, the RECOMMENDED value is the per-arena limit or half the zone-wide
  limit (rounded up), whichever is smaller. A server MAY leave its staff out
  of it.

The zone-wide limit is one pool for every arena, first come first served,
so without the per-player limit one manager who keeps pilots in several
arenas can take all of it, and then every other arena is answered code 3.
The per-player limit, and [idle arenas](#the-servers-rules) losing their
bots, bound that.

Every bot counts against the limits from the moment it is added until it is
removed, `waiting` bots included, so a bot that steps aside can always come
back. Since 0.5.0 the zone's [fill bots](#filling-teams) count against the
per-arena and zone-wide limits too, never against the per-player limit, and
give way to bots players add. An `ADD_REQ`, checked in this order, is
answered:

1. code 7 if the zone-wide limit is 0: bots are off;
2. code 3 if the arena has at least as many bots as its limit, or the zone
   at least as many as its limit, not counting fill bots;
3. code 11 if the player has at least as many as the per-player limit.

When the request is allowed but the arena or the zone has no room left with
its fill bots counted, every state included, the zone first takes out at
once a fill bot: a `leaving` one if there is one, else any, each time the
one it added last, in the arena or, for the zone-wide limit, in the arena
whose fill bot of that kind was added last. Then it adds the new bot.

`LIST`'s `max` is the per-arena limit, or the arena's bots plus the room
left in the zone (the zone-wide limit less the zone's bots, or 0 if that is
negative) when that is smaller. Since 0.5.0 fill bots, which give way, are
left out on both sides: the arena's bots and the zone's bots here are those
players added. So a pack judges whether the arena is full by `count` less
the fill bots, never by `count` alone. The per-player limit does not change
`max`. The [`room`](#operations) op computes `max` and the answer.

Lowering a limit never removes bots players added: the arena keeps those it
has, `max` falls as the rule above says, and `ADD_REQ` is refused until there
is room. So `max` may be less than `count`; decoding does not compare them.
The zone's fill bots that no longer fit are taken out at once, as [Filling
teams](#filling-teams) says.

### Making room for pilots

Bots fill a team only as far as pilots leave room. A **pilot** here is a
player who is not a bot, in the arena and in a ship: spectators never count.
A server MUST NOT move or spectate a pilot to make room for a bot.

For each team with a match size `size`, the room for bots is `size` less the
team's pilots, or 0 if that is negative. The team's bots, ordered by priority
(highest first) and then by when they were added (earliest first), are placed
so: the first as many as there is room for **play**, and the rest **wait**.
So when there is too little room, the lowest priority steps aside first, and
of equal priority the bot added last. A team without a match size has room for
all its bots, which all play. The [`who_plays`](#operations) op computes this
placement.

The server places the arena's bots again whenever a pilot enters or leaves a
ship (changing ship is leaving one and entering another), the arena or a
team, and after a bot is added, changed or removed, or a
match size is set or removed:

- A bot that should wait and is in the arena **steps aside**: within 8 seconds
  it stops fighting and spectates (`leaving`), and 20 to 60 seconds later it
  leaves the arena (`waiting`).
- A bot that should wait and is `joining` does not enter: it is `waiting` at
  once.
- A bot that should play and is `waiting` **comes back** 3 to 15 seconds
  later, if it should still play then. One that is `leaving` and should play
  again goes back into its ship at once.
- The times are defaults a server MAY change; each wait is chosen at random
  within its range, so bots that step aside together do not come back
  together.

A bot that comes back has its ship, behaviour, team, priority and route or
region as before.

### Filling teams

Since 0.5.0. An arena that **fills teams** fields each team that has a match
size at that size: when the team's pilots and the bots players added that play
there are fewer than its size, the zone adds bots of its own, **fill bots**,
up to it, and takes them away again as pilots come or the size goes down.
Whether an arena fills teams is its setting `Bots:FillTeams`, `yes` or `no`,
by default `no`, so a match size only caps a team, as before 0.5.0, until an
operator turns it on. In a play-test, players setting a match size expected
the team to be filled, so an operator SHOULD turn it on in arenas where
players set up matches. `LIST`'s `fill_teams` flag says whether it is on.

- **What a fill bot is.** A bot of the zone's own, with the ship of the
  arena's setting `Bots:FillShip` (1–8, by default 1) and the behaviour of
  `Bots:FillBehaviour` (`roam` or `chase`, by default `roam`; a behaviour that
  needs a route or a region is not allowed), the arena's default skill and
  senses, and a name the server chooses as for an `ADD_REQ` without one. It
  ranks below every bot a player added, whatever their priorities, and `LIST`
  shows its priority as 1. It logs in and plays as any bot does.
- **How many.** With the bots players added placed as [Making room for
  pilots](#making-room-for-pilots) says, a team wants as many fill bots as
  its size, less its pilots, less those bots of its that play, or none if
  that is negative; a team without a match size wants none. An arena that
  has no pilot in any team wants none. The fill bots the [limits](#limits)
  leave room for, after the bots players added, go to the teams that want
  them in increasing order of team, as many as each wants, until the room is
  used up. A fill bot never makes a bot a player added wait. A fill bot
  counts as its team's, and against the limits, in every state, from the
  moment the zone adds it until it is removed: `joining`, whose join is
  pending, and `leaving` included.
- **Adding and taking away.** The zone works this out again whenever it
  places the arena's bots again, whenever a bot elsewhere in the zone is
  added or removed, and when a fill bot's pending join comes due, so a join
  that comes due is still wanted. If the arena has more fill bots than the
  limits leave room for, the zone takes out at once as many as it must,
  `leaving` ones first, each time the one it added last. Then each team
  keeps the fill bots it added first that are `joining` or `playing`, as
  many as the team wants. One it does not keep that is `playing` steps
  aside: it spectates (`leaving`), and is removed 20 to 60 seconds later in
  place of waiting, so a fill bot is never `waiting`. One it does not keep
  that is `joining` never logs in and is removed at once. A team that wants
  more than it keeps takes back first its `leaving` fill bots, the earliest
  added first, each going back into its ship at once with no new login, and
  then gets new fill bots, each joining 3 to 15 seconds later, as a bot
  that comes back does, in increasing order of team and only as far as the
  room left by every fill bot still in the arena allows. Fill bots are
  never moved from one team to another.
- **Players' requests.** Only the zone changes a fill bot: `SET_REQ` and
  `REMOVE_REQ` naming one are answered with code 6, and `REMOVE_ALL_REQ`
  leaves them, and then the arena is filled as these rules say. A fill bot's
  name is in use as any bot's is.

The [`fill`](#operations) op computes how many fill bots each team has, and
which step aside, go back, are taken out at once and are added.

## Operations

- **`decode`** — input `{ "payload_hex" }`, the `DATA` payload. The result is
  one of:
  - `{ "msg": "list_req" }`;
  - `{ "msg": "add_req", "ship", "behaviour", "team", "priority", "name" }`,
    with `behaviour` its name from the table above and `name` `""` when `len`
    is 0, plus `"route": [[x, y], ...]` for `patrol` or `"region"` for
    `guard`, and `"skill"` when the payload has it and `"senses"` when it
    has that too;
  - `{ "msg": "remove_req", "name" }`;
  - `{ "msg": "remove_all_req" }`;
  - `{ "msg": "set_req", "name", "team", "priority" }`, plus `"skill"` when
    the payload has it and `"senses"` when it has that too;
  - `{ "msg": "match_req", "team", "size" }`, `size` 0 to remove;
  - `{ "msg": "list", "manage", "max", "senses", "fill_teams", "bots": [{
    "state", "ship", "behaviour", "team", "priority", "name" }], "matches":
    [{ "team", "size" }] }`, with `manage` a boolean, `senses` `{ "default",
    "machine" }` from `flags` (`default` `"human"` or `"machine"`, and
    `machine` a boolean, true when the arena allows `machine`), `fill_teams`
    a boolean from `flags` bit 3, `state` `"joining"`, `"playing"`,
    `"leaving"` or `"waiting"`, and each bot with `"skill"` when the payload
    has the skills, `"senses"`, `"human"` or `"machine"`, when it has
    `machine`, and `"fill"`, a boolean, when it has `fill`;
  - `{ "msg": "result", "request", "code" }`, plus `"seconds"` when the
    payload has it, with `request` the request's message name
    (`"list_req"`, `"add_req"`, `"remove_req"`, `"remove_all_req"`,
    `"set_req"` or `"match_req"`).
- **`encode`** — input `{ "message" }` in the shape `decode` returns; the
  result is `{ "payload_hex" }`. A `skill` is written when the message has it,
  and a `list` writes the skills when its bots have them: some bots with
  `skill` and others without is `malformed`. `senses` likewise: an `add_req`
  or `set_req` writes it after the skill, and a `list` writes `machine` when
  its bots have `senses`; `senses` without `skill`, in a request or a bot, or
  some bots with `senses` and others without, is `malformed`. A `list` without
  `senses` writes `flags` bits 1 and 2 as 0, the default `human` with
  `machine` allowed. `fill` likewise: a `list` writes the `fill` byte when its
  bots have `fill`, counting those with `fill` true, which must be the last;
  `fill` without `senses`, some bots with `fill` and others without, or a bot
  with `fill` false after one with `fill` true, is `malformed`. A `list`
  without `fill_teams` writes bit 3 as 0. Encoding refuses a value that
  decoding would call `malformed` or `too_many`, and writes `seconds` when,
  and only when, the message has it, whatever the code (that a server sends it
  only with code 2 is the server's rule, not the encoding's). It writes 0 for
  the `flags` bits it is not given. An `add_req` with a `route` that is not
  `patrol`, a `region` that is not `guard`, or a `patrol` or `guard` without
  one, is `malformed`; so is a name or region with a character outside
  printable ASCII. A `msg` that is not one of these is `unknown_msg`. Names
  and regions are counted in characters, which for printable ASCII are bytes.
  A `skill` in these shapes is its name: `"default"`, `"easy"`, `"normal"`,
  `"hard"` or `"expert"`, for 0 to 4. A request's `senses` is `"default"`,
  `"human"` or `"machine"`, for 0 to 2.
- **`check_name`** — input `{ "name" }`; the result is `{ "name" }`, the same
  name, or the error `bad_name`.
- **`who_plays`** — the placement of [Making room for
  pilots](#making-room-for-pilots). Input `{ "matches": { team: size },
  "pilots": { team: count }, "bots": [{ "name", "team", "priority" }] }`, the
  keys of `matches` and `pilots` being teams as decimal strings and each
  bot's `team` a number, each match size 1–16, the bots in the order they were
  added with distinct names, each count in `pilots` an integer 0–65535, and
  a team missing from `pilots` having none. The result is `{ "play":
  [names], "wait": [names] }`, each in the order the bots were added.
- **`room`** — the [limits](#limits) for one `ADD_REQ`. Input `{
  "arena_limit", "zone_limit", "player_limit", "arena_bots", "zone_bots",
  "player_bots" }`: `arena_limit` 0–16, `player_limit` 1–65535 or `null` when
  the server states none, the rest integers 0–65535, with `arena_bots` and
  `player_bots` each at most `zone_bots`, and since 0.5.0 optionally
  `arena_fill` and `zone_fill` (default 0): how many of `arena_bots` and of
  `zone_bots` are fill bots, with `arena_fill` at most `arena_bots`,
  `zone_fill` at most `zone_bots`, and `arena_fill` at most `zone_fill`. The
  result is `{
  "max", "add" }`: `LIST`'s `max` for the arena, and the `RESULT` code the
  `ADD_REQ` gets from the limits, 0 when they allow it.
- **`fill`** — since 0.5.0, [Filling teams](#filling-teams) for one arena.
  Input `{ "fill_teams", "matches", "pilots", "bots", "fill_bots",
  "arena_limit", "zone_limit", "zone_other" }`: `fill_teams` a boolean;
  `matches`, `pilots` and `bots` (the bots players added) as for
  `who_plays`; `fill_bots` the arena's fill bots now, in the order the zone
  added them, each `{ "name", "team", "state" }`, `state` `"joining"`,
  `"playing"` or `"leaving"`, with names distinct from each other and from
  `bots`; `arena_limit` 0–16 and `zone_limit` 0–65535 as in
  [Limits](#limits), `bots` at most 16, and more than `arena_limit` only
  after a limit was lowered; and `zone_other` the bots of every other
  arena, fill bots included, 0–65535. The result is `{ "play", "wait",
  "fill", "leave", "back", "remove", "add" }`: `play` and `wait` as
  `who_plays` gives them; `fill`, `{ team: count }`, the fill bots each
  team has afterwards that are not `leaving`, those added now included,
  teams with none left out; `leave`, the names of the fill bots that step
  aside; `back`, of the `leaving` ones that go back; `remove`, of those the
  zone takes out at once; each list in the order the zone added them; and
  `add`, `{ team: count }`, the fill bots it adds to each team, teams with
  none left out.

`who_plays`, `room` and `fill` take only input in the ranges they state; they
define no errors, and no case gives them input outside those ranges.

## Errors

- **`truncated`** — the payload ended before a field the message has (but see
  `RESULT`'s optional `seconds`).
- **`unknown_msg`** — the first byte is not a bots message type.
- **`malformed`** — a `ship`, `behaviour`, `team`, `priority`, `skill`,
  `senses`, `size`, `state`, `max`, `fill`, `request`, waypoint, waypoint
  count, name length or region length out of range; a byte in a name or region
  that is not printable ASCII; or `LIST` match sizes out of order or with a
  team twice.
- **`too_many`** — a `LIST` with more than 16 bots or more than 8 match
  sizes.
- **`bad_name`** — a name that breaks the [name rules](#bot-names).

## Security considerations

- Bots cost the server a connection and a pilot each, so only players the
  server trusts may add or change them, the server checks that on every
  request, and the limits bound the total whoever asks. A waiting bot holds
  its place in the limits, so stepping aside and coming back never lets an
  arena go past them.
- The zone-wide limit is shared by every arena, first come first served. A
  manager could take all of it by keeping pilots in several arenas, and
  every other arena's owner would then be refused. Idle arenas MUST lose
  their bots, which stops bots holding the pool on their own, and the
  per-player limit, which servers with arena owners SHOULD state, stops one
  player holding more than a share of it.
- Bots never take a pilot's place: making room moves only bots, and only
  pilots in ships count, so nobody can push bots out, or in, by spectating.
- Fill bots are the zone's: they count against the per-arena and zone-wide
  limits, so filling never lets an arena or the zone go past them; they give
  way to bots players add, so filling never refuses a manager; an arena with
  no pilot has none, so they never hold the zone's pool on their own; and no
  player can change or remove one.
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

- **0.5.1**: Vectors only: `room-fill-own-arena`, in which `max` leaves the
  arena's own fill bots out as well as those of other arenas.
- **0.5.0**: [Filling teams](#filling-teams): an arena whose setting
  `Bots:FillTeams` is `yes` (by default `no`) fills each team with a match
  size up to that size with fill bots of the zone's own (ship and behaviour
  from `Bots:FillShip` and `Bots:FillBehaviour`), ranked below every bot a
  player added and taken away, the last added first, as pilots come or the
  size goes down: each steps aside and is then removed, never waiting. A
  fill bot counts as its team's and against the limits in every state, a
  `leaving` one wanted again goes back at once, and a pending join is
  checked again when it comes due. They count against the per-arena and
  zone-wide limits, never the per-player limit, and give way to bots players
  add, `leaving` ones first; `max` leaves them out, so a pack judges
  fullness by `count` less the fill bots; `SET_REQ` and `REMOVE_REQ` naming
  one are answered with code 6, and `REMOVE_ALL_REQ` leaves them. `LIST`'s
  `flags` bit 3 says whether the arena fills teams, fill bots are listed
  last, and `LIST` ends with an optional byte, how many of the last entries
  are fill bots, so the largest `LIST` is 472 bytes, 480 with the frame
  header, still within the default frame limit. Compatible with 0.4.0 both
  ways: a 0.4.0 reader ignores the bit and the byte. Bit 3, which 0.4.0
  ignored, now has a meaning, so the `decode-list-other-flags` vector sets
  bits 4 to 7 only. A byte after `machine`, which 0.4.0 ignored, is now
  `fill`: the `decode-list-senses-extra` vector puts its extra bytes after
  one. Every `list` that `decode` returns now has `fill_teams`. The `fill`
  op, vectors in `fill.json`; the `room` op takes the fill bots counted in
  the limits.
- **0.4.0**: A bot's [senses](#senses): `default` (the arena's), `human` or
  `machine`, chosen apart from its skill, so an arena can field the bot at
  its fastest as well as a human-like one; neither ever knows more than a
  client is sent and shows. `ADD_REQ` and `SET_REQ` end with an optional
  `senses` byte after `skill`. `LIST`'s `flags` gain the arena's default
  senses and whether it allows `machine`, and `LIST` ends with an optional
  bit for each bot, the senses it has, so the largest `LIST` (471 bytes)
  still fits one frame. A server MAY not allow `machine` in an arena.
  Compatible with 0.3.0 both ways, as 0.3.0 was with 0.2.0: a 0.3.0 reader
  ignores the new bytes and bits, and a 0.3.0 message reads as the default
  senses (in `SET_REQ`, no change). A byte after a skill, which 0.3.0 ignored, is now
  the senses: the `decode-add-req-skill-extra` vector puts its extra bytes
  after one. Every `list` that `decode` returns now
  has `senses`. Vectors in `messages.json`.

- **0.3.0**: A bot's [skill](#skill): `default` (the arena's level),
  `easy`, `normal`, `hard` or `expert`. `ADD_REQ` and `SET_REQ` end with an
  optional `skill` byte, and `LIST` ends with optional skills, four bits a
  bot, so the largest `LIST` (469 bytes) still fits one frame. A server MAY
  hold an arena to a highest level. Compatible with 0.2.0 both ways: a
  0.2.0 reader ignores the new bytes, and a 0.2.0 message reads as the
  default skill (in `SET_REQ`, no change). A byte after the fields 0.2.0
  defined, which 0.2.0 ignored, is now the skill: the `decode-add-req-extra`
  vector puts its extra bytes after one. Vectors in `messages.json`.
- **0.2.0**: Teams that make room for pilots, and more behaviours.
  - New behaviours `chase`, `patrol` (a route of waypoints) and `guard` (a
    region of the map).
  - Each bot has a priority, 1–9. `SET_REQ` changes a bot's team and
    priority, and `MATCH_REQ` sets a team's match size.
  - [Making room for pilots](#making-room-for-pilots): bots step aside, by
    priority, when pilots fill a team, wait out of the arena, and come back.
    The `who_plays` op.
  - The new `waiting` state.
  - [Limits](#limits): per arena and zone-wide, counted with waiting bots.
  - [Limits](#limits) gain an optional per-player limit (`RESULT` code 11)
    and the `room` op. Removing an idle arena's bots becomes a MUST.
  - `RESULT` codes 8 (no such region), 9 (too many match sizes), 10 (bad
    team: the spectator frequency) and 11 (your limit).
  - Decoding checks each field as it reads it, and says so.
  - **Incompatible with 0.1.0:** `ADD_REQ` gains `priority` after `team`,
    and a route or region; `LIST` entries gain `priority`, and `LIST` ends
    with the match sizes. Pack and server module move to 0.2.0 together.
- **0.1.0**: First version.
