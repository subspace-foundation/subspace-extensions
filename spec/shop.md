---
id: shop
title: Shop DATA messages
version: 0.4.0
status: draft
ops: [decode, encode, handle]
errors: [truncated, unknown_msg, malformed]
---

# Shop DATA messages

A shop lets players spend money on items: hull upgrades, abilities and
consumables. The server owns everything: the catalogue, each player's money
and inventory, whether a purchase succeeds, and what an item does. A shop pack
on the client shows a shop window, an inventory and ability cooldowns, using
only what the server sends. This page defines the bytes the shop pack and a
server's shop module exchange inside [`DATA`](extension-packet.md#data-both-0x10)
frames on the pack's `pack_idx`, and the order in which a server checks a
request, so that every server refuses the same requests for the same reasons.
Clients (through the pack) and servers both implement it.

The reference pack is `example.shop`. A server's shop module is configured
with the pack id it serves, so a zone may ship its own shop pack that speaks
these messages under another id.

## Compatibility

- Everything here travels in extension `DATA` frames, so only clients that
  completed the [capability handshake](extension-packet.md#compatibility) and
  hold the shop pack see it. A client without the pack drops `DATA` for a
  `pack_idx` it does not know.
- Players without the pack, Continuum among them, can still use the shop if
  the server also offers chat commands (`?buy`, `?sell` and so on). A server
  that does SHOULD apply the [request rules](#request-rules) below to those
  commands too, so that both kinds of client are treated alike.
- What an item does to a ship (more energy, a faster recharge, a larger
  radius) reaches its owner in the ordinary per-player settings packet, S2C
  `0x0F`, as it would without a pack. A changed radius or sprite reaches
  everyone else through [`SHIP_VISUAL`](ship-visual.md). What a client does
  with that packet while its ship is in play is in
  [The owner's settings in play](#the-owners-settings-in-play).
- Since 0.2.0 a server may add the player's experience to `INVENTORY` and send
  `REWARD`. Both are additions a 0.1 pack already ignores (bytes after a
  message's fields, and an unknown type), so a server sends them to every pack
  holder without asking which version the pack speaks. A pack that speaks 0.2
  shows exp only when `INVENTORY` carries it.
- Since 0.3.0 a server may end `CATALOG` with each item's
  [key](#item-keys). A pack older than 0.3 ignores it (bytes after the
  message's fields), so a server sends it to every pack holder. A pack that
  speaks 0.3 finds no keys in a catalogue from an older server, and treats
  every item as having none.

## Payload

The first byte of every payload is the shop message type. Bytes after the
fields a message defines are ignored, as in
[extension message bodies](extension-packet.md#message-bodies).

| Type | Name | Direction |
|---|---|---|
| `0x01` | `CATALOG_REQ` | C2S |
| `0x02` | `BUY` | C2S |
| `0x03` | `SELL` | C2S |
| `0x04` | `USE` | C2S |
| `0x11` | `CATALOG` | S2C |
| `0x12` | `INVENTORY` | S2C |
| `0x13` | `RESULT` | S2C |
| `0x14` | `COOLDOWN` | S2C |
| `0x15` | `REWARD` | S2C (since 0.2.0) |

An unknown type is `unknown_msg`: the receiver ignores it. A message received
in the wrong direction is ignored.

**Values.** Little-endian. Money and prices are u32. Times are in ticks of
1/100 second, relative to when the message is sent, so that client and server
need no common clock. A **string** (`str8`) is a u8 byte length followed by
that many bytes of UTF-8; invalid UTF-8 is `malformed`. Ships are numbered
0–7, and 8 means spectator.

A decoder reads fields in wire order and reports the first failure, except
that an `INVENTORY` whose `item_count` needs more bytes than are present is
`truncated` before any entry is checked.

### `CATALOG_REQ` (C2S, 0x01)

| Offset | Size | Type | Field |
|---|---|---|---|
| 0 | 1 | u8 | `type` = `0x01` |

Asks for the catalogue. The server answers with `CATALOG` and `INVENTORY`. A
server MAY ignore a `CATALOG_REQ` that comes less than 10 seconds after the
previous one from the same player.

### `BUY` (C2S, 0x02) and `SELL` (C2S, 0x03)

| Offset | Size | Type | Field | Meaning |
|---|---|---|---|---|
| 0 | 1 | u8 | `type` | `0x02` or `0x03` |
| 1 | 2 | u16 | `req` | Chosen by the client and returned in `RESULT`. |
| 3 | 2 | u16 | `item_id` | 1–65535. 0 is `malformed`. |
| 5 | 2 | u16 | `count` | 1–65535. 0 is `malformed`. |

```
02 05 00 03 00 01 00    BUY, req 5, item 3, count 1
```

### `USE` (C2S, 0x04)

| Offset | Size | Type | Field | Meaning |
|---|---|---|---|---|
| 0 | 1 | u8 | `type` | `0x04` |
| 1 | 2 | u16 | `req` | Returned in `RESULT`. |
| 3 | 2 | u16 | `item_id` | 1–65535. 0 is `malformed`. |

Activates an ability the player owns. What the ability does is the server
module's business; this page defines only whether the use is allowed.

### `CATALOG` (S2C, 0x11)

| Offset | Size | Type | Field | Meaning |
|---|---|---|---|---|
| 0 | 1 | u8 | `type` | `0x11` |
| 1 | 4 | u32 | `catalog_id` | Changes whenever the catalogue changes. A client MAY cache the catalogue by it. |
| 5 | 1 | u8 | `category_count` | |
| 6 | … | | categories | `category_count` × { `u8 category_id` 1–255, `str8 name` 1–32 bytes }. |
| … | 2 | u16 | `item_count` | 0–4096. More is `malformed`. |
| … | … | | items | `item_count` items, below. |
| … | … | | keys | Optional, since 0.3.0: `item_count` × `str8 key`, one per item in the order of the items. See [item keys](#item-keys). |

Each item:

| Size | Type | Field | Meaning |
|---|---|---|---|
| 2 | u16 | `item_id` | 1–65535. |
| 1 | u8 | `category_id` | One of the categories in this message. |
| 1 + n | str8 | `name` | 1–32 bytes. |
| 1 + n | str8 | `description` | 0–255 bytes. |
| 4 | u32 | `buy_price` | 0 means not for sale. |
| 4 | u32 | `sell_price` | What the server pays back for one; 0 means it cannot be sold. |
| 1 | u8 | `ships` | Bit `n` set: ship `n` may own it. 0 is `malformed`. |
| 2 | u16 | `max_count` | Most a hull may hold, 1–65535. 0 is `malformed`. |
| 1 | u8 | `item_flags` | Bit 0 **usable** (an ability, see `USE`); bit 1 **consumed** (one is used up per use; only with bit 0, otherwise `malformed`). Bits 2–7 reserved. |
| 4 | u32 | `cooldown` | Ticks between uses of a usable item; 0 for none. |
| 1 | u8 | `prop_count` | 0–32. More is `malformed`. |
| … | | props | `prop_count` × { `str8 key` 1–24 bytes, each 0x21–0x7E (printable ASCII, no spaces), `i32 delta` }. |

A category id or item id that appears twice, or an item whose category is not
in the message, is `malformed`.

`props` describe the item for the shop window ("energy +200", "radius +34"):
the keys are ship setting names in lower case, chosen by the server. The pack
MAY use them to preview a purchase. They are a description, not a command;
the effect of an item is whatever the server applies.

#### Item keys

An item's **key** is the zone's stable name for it, such as `capacitor-bank`:
1–32 bytes, each `a`–`z`, `0`–`9`, `_` or `-`. It stays the same when the
zone renames the item, renumbers it or reprices it, so a pack can tie art and
other presentation to it.

- The keys block is present when any bytes follow the items. It then holds
  exactly `item_count` strings; fewer is `truncated`. So a single stray byte
  after two or more items is `truncated`.
- An empty string (length 0) means the item has no key. Any other key outside
  the characters and length above is `malformed`, and so is a key that two
  items share.
- A catalogue that ends right after its items has no keys (a server older than
  0.3.0, or a zone that gives its items none). A server whose items have no
  keys SHOULD leave the block out.
- Bytes after the keys block are ignored.

**Art by key.** A pack that draws a picture for an item finds it by the
item's key and nothing else:

1. the picture the pack carries for that key (a sheet entry or a file named
   by the key), as the pack's current [variant](pack-format.md#look) for it
   resolves it, so a zone that picks a variant picks the art;
2. otherwise, no picture.

An item without a key has no picture. A pack MUST NOT pick a picture from an
item's name, description, props or id, so that two different items are never
shown with art chosen for something else.

A catalogue is normally larger than the frame limit, so the server sends it in
a sized transfer. A `CATALOG` payload MUST NOT exceed 256 KiB.

### `INVENTORY` (S2C, 0x12)

| Offset | Size | Type | Field | Meaning |
|---|---|---|---|---|
| 0 | 1 | u8 | `type` | `0x12` |
| 1 | 4 | u32 | `money` | The player's money. |
| 5 | 1 | u8 | `ship` | The hull this inventory is for, 0–7, or 8 when spectating. Above 8 is `malformed`. |
| 6 | 2 | u16 | `item_count` | Number of entries. Must be 0 when `ship` is 8, otherwise `malformed`. |
| 8 | 4 × n | | items | { `u16 item_id` 1–65535, `u16 count` 1–65535 }, ascending `item_id`. |
| 8 + 4n | 4 | u32 | `exp` | Optional, since 0.2.0: the player's experience. |

Items are held per hull: each of a player's eight ships has its own inventory,
and `INVENTORY` shows the one for the ship the player is flying. An item id
listed twice, out of order, or with `count` 0 is `malformed`.

`exp` is present when at least 4 bytes follow the items; a payload that ends
right after the items has no `exp` (a server that keeps none, or one older than
0.2.0), and 1 to 3 bytes after the items are `truncated`. Like money, exp is
zone-wide and the same in every hull. A server that keeps exp SHOULD send it in
every `INVENTORY`.

```
12 e8 03 00 00 01 01 00 03 00 01 00    money 1000, ship 1, item 3 × 1
12 e8 03 00 00 01 01 00 03 00 01 00 2c 01 00 00
                                       the same, with exp 300
```

### `RESULT` (S2C, 0x13)

| Offset | Size | Type | Field | Meaning |
|---|---|---|---|---|
| 0 | 1 | u8 | `type` | `0x13` |
| 1 | 2 | u16 | `req` | From the request. |
| 3 | 1 | u8 | `action` | 1 buy, 2 sell, 3 use. Other values are `malformed`. |
| 4 | 1 | u8 | `status` | Below. |
| 5 | 2 | u16 | `item_id` | From the request. |
| 7 | 1 + n | str8 | `message` | 0–255 bytes, shown to the player. |

| Status | Name | Meaning |
|---|---|---|
| 0 | `ok` | Done. |
| 1 | `unknown_item` | No such item in the catalogue. |
| 2 | `not_for_sale` | Buy: `buy_price` is 0. Sell: `sell_price` is 0. |
| 3 | `wrong_ship` | The current ship may not own it, or the player is spectating. |
| 4 | `not_here` | The server does not allow buying or selling where the player is (for example, outside a store region). |
| 5 | `max_count` | The hull would hold more than `max_count`. |
| 6 | `no_money` | Not enough money. |
| 7 | `not_owned` | The hull holds fewer than asked to sell, or none to use. |
| 8 | `not_usable` | The item is not usable. |
| 9 | `cooldown` | The item is still cooling down. |
| 10 | `busy` | Too many requests; try again later. |
| 11 | `refused` | Refused for another reason, given in `message`. |

Other status values are reported as is and treated as `refused`. When
`status` is not 0, `message` SHOULD say why, in a sentence the player can act
on; its wording is the server's choice.

```
13 05 00 01 06 03 00 00    RESULT req 5, buy, no_money, item 3, no message
```

### `COOLDOWN` (S2C, 0x14)

| Offset | Size | Type | Field | Meaning |
|---|---|---|---|---|
| 0 | 1 | u8 | `type` | `0x14` |
| 1 | 2 | u16 | `item_id` | 1–65535. |
| 3 | 4 | u32 | `remaining` | Ticks until the item can be used again; 0 means ready. |

The pack counts `remaining` down locally to draw the cooldown. It is a display
only: the server decides when a use is allowed.

### `REWARD` (S2C, 0x15)

Since 0.2.0. Tells the player why their money or exp just changed, so the
pack can show it ("+50 kill").

| Offset | Size | Type | Field | Meaning |
|---|---|---|---|---|
| 0 | 1 | u8 | `type` | `0x15` |
| 1 | 4 | i32 | `money_delta` | How much the money changed. |
| 5 | 4 | i32 | `exp_delta` | How much the exp changed. |
| 9 | 1 | u8 | `reason` | Below. |
| 10 | 1 + n | str8 | `text` | 0–64 bytes. More is `malformed`. |

`money_delta` and `exp_delta` are the change actually made, after any limit
the server applies, and either may be negative (a penalty, or staff taking
money away). Both 0 is `malformed`: a change of nothing is not sent.

| Reason | Name | Meaning |
|---|---|---|
| 0 | `other` | None of the below, or not given. |
| 1 | `kill` | The player killed a ship. |
| 2 | `play_time` | Time spent playing. |
| 3 | `objective` | A game objective: a flag game, a goal, a round won. |
| 4 | `staff` | Staff changed the money or exp by hand. |

Other reason values are reported as is and shown as `other`. `text` is
optional detail the pack MAY show beside the amounts, such as the name of the
ship killed; its wording is the server's choice. A pack shows a `REWARD` as a
notice and takes the totals from `INVENTORY`, never by adding the deltas up.

```
15 32 00 00 00 0a 00 00 00 01 00    +50 money, +10 exp, kill, no text
```

## Server behaviour

### When the server sends

- When a player holding the pack enters an arena where the shop runs: `CATALOG`,
  then `INVENTORY`, then a `COOLDOWN` for every item of the hull still cooling
  down.
- When the catalogue changes: `CATALOG` to every such player in the arena.
- After a ship change: `INVENTORY` for the new hull, and its cooldowns.
- When money, exp or the inventory changes for any other reason (a reward, an
  item expiring): `INVENTORY`. Since 0.2.0, when the change is to money or exp
  and the server can say why, it MAY send `REWARD` to that player first, then
  `INVENTORY`. Requests (`BUY`, `SELL`, `USE`) are answered by `RESULT` and
  never send `REWARD`.
- After every `BUY`, `SELL` and `USE`: the messages the
  [request rules](#request-rules) list, in that order. After a successful
  `BUY` or `SELL` that changes the ship's settings, the server then sends the
  owner's settings packet, S2C `0x0F`, once for all the changes, and after
  that any `SHIP_VISUAL` the change requires. What the owner's client does
  with it is in [The owner's settings in play](#the-owners-settings-in-play).

### The owner's settings in play

This is client behaviour, written down so that clients that follow this page
treat a settings packet that arrives in play alike, and a server can expect
what those players will see. It covers any S2C `0x0F` a client receives while
the player is in a ship, not only one sent after a `BUY` or `SELL`.

When such a packet arrives, a client SHOULD apply it to the player's own live
ship as follows:

- Each of the ship's stats (maximum energy, recharge, rotation, speed and
  thrust) that is below the new initial value for the ship's type rises to
  it, within that type's maximum.
- No stat is lowered, and the ship's current energy is left as it is.
- Items, capabilities, guns and bombs already collected are kept, and so is
  the ship's position.
- A player in spectator mode is unaffected.
- The five stats and the starting loadout are set from the new settings in
  full at the player's next spawn, and at the next S2C ship reset.

Every other setting (a ship's radius, the energy a weapon costs, delays and
the rest) takes effect as soon as the packet arrives. So a raise of the five
stats shows at once only for a stat below the new initial value: a stat that
prizes have already taken to or above it shows no gain until the next spawn.
A lowered initial or maximum of the five stats, and new initial guns, bombs
or items, wait for the next spawn or ship reset.

This follows nullspace, the nearest available client reference. A server
that wants a lower value to take effect at once sends a ship reset after the
settings packet. The rule is not on the wire, so it has no conformance
vectors.

### Request rules

A server checks a request in this order and stops at the first failure,
answering with `RESULT` alone. The checks use the player's current ship and
that hull's inventory.

`BUY`:

1. The item is not in the catalogue: `unknown_item`.
2. `buy_price` is 0: `not_for_sale`.
3. The player is spectating, or the item's `ships` does not include the ship:
   `wrong_ship`.
4. The server does not allow buying here: `not_here`.
5. The hull's count plus `count` exceeds `max_count`: `max_count`.
6. `buy_price` × `count` exceeds the player's money: `no_money`. Compute the
   product without overflow.

On success the server takes the money, adds `count` to the hull, and sends
`RESULT` `ok`, then `INVENTORY`.

`SELL`:

1. `unknown_item`, as for `BUY`.
2. `sell_price` is 0: `not_for_sale`.
3. The player is spectating: `wrong_ship`.
4. The server does not allow selling here: `not_here`.
5. The hull holds fewer than `count`: `not_owned`.

On success the server removes `count` from the hull and adds `sell_price` ×
`count` to the money, saturating at 4 294 967 295. It sends `RESULT` `ok`, then
`INVENTORY`.

`USE`:

1. `unknown_item`, as for `BUY`.
2. The item is not usable: `not_usable`.
3. The player is spectating: `wrong_ship`.
4. The hull holds none: `not_owned`.
5. The item's previous use was less than `cooldown` ticks ago: `cooldown`.

On success the server applies the ability, removes one from the hull if the
item is consumed, and starts its cooldown. It sends `RESULT` `ok`, then
`INVENTORY` if one was consumed, then `COOLDOWN` if `cooldown` is not 0.

A server MAY answer a player who sends requests faster than it allows with
`busy`, before any other check. Cooldowns are kept per player and item, and
carry over a ship change.

## Operations

- **`decode`** — input `{ "payload_hex" }`, the `DATA` payload. The result has
  `"msg"` (`"catalog_req"`, `"buy"`, `"sell"`, `"use"`, `"catalog"`,
  `"inventory"`, `"result"`, `"cooldown"`, `"reward"`) and the message's fields under
  their names in the tables above:
  - `buy`, `sell`: `req`, `item_id`, `count`; `use`: `req`, `item_id`.
  - `catalog`: `catalog_id`, `categories` as a list of
    `{ "category_id", "name" }`, `items` as a list of `{ "item_id",
    "category_id", "name", "description", "buy_price", "sell_price", "ships",
    "max_count", "usable", "consumed", "cooldown", "props" }` and, since
    0.3.0, `"key"` on an item that has a non-empty key, with `ships` a
    list of ship numbers ascending, `usable` and `consumed` booleans, and
    `props` a list of `{ "key", "delta" }`. Lists keep the wire order.
    Encoding writes the keys block when at least one item has `key`, an
    empty string for each item without one; an item's `key` that is empty
    or breaks the rules is `malformed`.
  - `inventory`: `money`, `ship`, `items` as a list of `{ "item_id", "count" }`,
    and `exp` only when the payload carries it.
  - `result`: `req`, `action` (`"buy"`, `"sell"`, `"use"`), `status` (the
    number), `item_id`, `message`.
  - `cooldown`: `item_id`, `remaining`.
  - `reward`: `money_delta`, `exp_delta`, `reason` (the number), `text`.
- **`encode`** — input `{ "message" }` in the shape `decode` returns; the
  result is `{ "payload_hex" }`. Encoding refuses what decoding would refuse.
- **`handle`** — the request rules. Input
  `{ "catalog", "player", "allowed_here", "now", "request" }`: `catalog` in the
  shape `decode` returns; `player` is `{ "money", "ship", "items",
  "cooldowns" }` and, since 0.2.0, optionally `exp`, with `items` the current hull's inventory as in `INVENTORY`
  and `cooldowns` a list of `{ "item_id", "ready_at" }` (absolute ticks);
  `allowed_here` says whether buying and selling are allowed where the player
  is; `now` is the time in ticks; `request` is a `buy`, `sell` or `use`
  message in the shape `decode` returns. The result is
  `{ "status", "player", "send" }`: the `RESULT` status, the player afterwards
  in the same shape (`items` ascending by `item_id`; `cooldowns` ascending by
  `item_id`, only those with `ready_at` after `now`), and `send`, the list of
  messages the server sends in order, each in the shape `decode` returns,
  with `message` `""` in `RESULT`. When `player` has `exp`, it is unchanged
  and every `INVENTORY` in `send` carries it.

## Errors

- **`truncated`** — the payload ended before the message's last field.
- **`unknown_msg`** — the first byte is not a shop message type.
- **`malformed`** — a value outside the range this page gives, a duplicate id or key
  or a missing id, items out of order, or invalid UTF-8.

## Security considerations

- The server is the only judge. A client sends requests, never results,
  inventory or money; a server MUST NOT accept a shop message type meant for
  clients from a client.
- Counts come from the wire (`category_count`, `item_count`, `prop_count`,
  string lengths): a decoder checks each against the bytes present before
  allocating.
- Prices times counts can exceed 32 bits; a server MUST NOT let the product
  wrap around.
- A server SHOULD rate-limit requests per player, and MUST NOT send one
  player's inventory or money to another.
- A server sends `REWARD` and exp only to the player they concern.
- Strings from the server are shown to players as plain text, never
  interpreted as markup or commands.

## Changes

- **0.4.0** — [The owner's settings in play](#the-owners-settings-in-play):
  what a client does with a settings packet that arrives while its ship is in
  play (each stat rises to the new initial value, none is lowered, and
  energy, items, capabilities, guns and bombs are kept). No change to the
  format.
- **0.3.0** — Optional [item keys](#item-keys) at the end of `CATALOG`: the
  zone's stable name for each item, so a pack picks each item's art by key and
  never guesses it. Ignored by older packs.
- **0.2.1** — Vector fix: `decode-unknown-type-s2c` still expected type 0x15 to be
  `unknown_msg`, which 0.2.0 made `REWARD`; it now uses 0x1f, and
  `decode-reward-type-only` covers a lone 0x15 (`truncated`). No change to the format.
- **0.2.0** — Optional `exp` at the end of `INVENTORY`, and the `REWARD`
  message (money and exp deltas with a reason), so a pack can show a player's
  exp and why their money changed. Both are ignored by 0.1 packs.
- **0.1.1** — Vector fix: `encode-result-unknown-status` expected one 0x00 after the
  empty message that `RESULT` does not have. No change to the format.
- **0.1.0** — First version.
