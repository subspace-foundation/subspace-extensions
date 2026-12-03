---
id: position-rate
title: Position rate
version: 0.2.0
status: draft
ops: [thin]
errors: []
---

# Position rate

`position_rate` lets a client and a server that both have it exchange positions more
often than the arena's `Misc:SendPositionDelay` allows, while every other player keeps
today's rate and bandwidth. Clients send the faster positions; servers grant the rate
and limit who receives the extra positions. Its conformance vectors are in
[`conformance/vectors/position-rate/`](../conformance/vectors/position-rate/), and its
capability entry is tested with the
[extension packet vectors](../conformance/vectors/extension-packet/).

## Compatibility

- `position_rate` is capability `0x08` of the
  [capability handshake](extension-packet.md#capabilities). A peer that does not know
  it skips it in `CAPS`, so a server that does not implement this page never grants it,
  and a client that never offers it is never sent extra positions.
- The settings packet is not changed. `Misc:SendPositionDelay` goes to every client
  as it does today: Continuum and other original clients keep the arena's rate, and a
  server MUST NOT send that setting as 0 for this or any other reason (0 crashes
  Continuum).
- A client and a server with `position_rate` but without
  [`positions_ext`](positions-ext.md) still exchange positions faster; the two
  capabilities are independent.
- The simulation rate is unchanged (100 ticks per second).

## Layout

The capability entry's value is one byte:

| Offset | Size | Type | Field | Meaning |
|---|---|---|---|---|
| 0 | 1 | u8 | `delay` | Ticks between position packets, 1–100. |

In `CAPS`, `delay` is the shortest gap the client is able to send at. In `CAPS_ACK` it
is the gap the client uses from then on. `value_len` other than 1, or a `delay` of 0
or over 100, is `malformed` (see [extension packet](extension-packet.md#capabilities)).

A granted `delay` MUST be at least the offered one; a smaller one is `not_offered`.

### Worked example

A client offers 2 ticks (50 positions per second), and the server grants 5 (20 per
second):

```
08 01 02    CAPS:     position_rate, value_len 1, delay 2
08 01 05    CAPS_ACK: position_rate, value_len 1, delay 5
```

## Client

- While the player is in a ship, a client that was granted `position_rate` sends
  C2S `0x03` at least every `delay` ticks, in place of the arena's
  `Misc:SendPositionDelay` when `delay` is the shorter of the two. When the setting is
  shorter, the setting wins.
- Everything else about sending positions is unchanged: packets for weapons, deaths
  and status changes are sent when they happen, as before.
- A client MAY show the rate in use, for example in a network graph.

## Server

The server limits who receives the extra positions. A **fast sender** is a player
whose client was granted `position_rate`. The **classic interval** is the arena's
`Misc:SendPositionDelay` as sent to clients (so never 0).

- A position from a fast sender goes, as before, to every recipient the arena's
  interest rules choose. Of those recipients, only the ones that were granted
  `position_rate` **and** were chosen because the sender is near enough to be on their
  screen (or because they spectate the sender, or are attached to it) receive every
  packet, unless the server limits them as below.
- Every other chosen recipient — one without `position_rate`, or one chosen only by
  the radar rule for distant players — receives a plain position from a fast sender
  only when the packet is **due**: at most one per classic interval, by the
  [thinning rule](#thinning-rule). This keeps classic clients at the rate they would
  get from a classic sender, and keeps radar updates at the classic cadence for
  everyone.
- A server MAY send a packet that is not due to only some of the recipients that
  would otherwise receive every packet, to bound its cost in a crowded arena. When it
  does, it SHOULD keep the ones nearest to the sender. It MUST still send every
  packet to a recipient that spectates the sender or is attached to it, and these do
  not count toward the number kept. A recipient that is left out receives the sender's due packets,
  like any other chosen recipient. Recipients without `position_rate` are not
  affected.
- Packets that are never thinned: those with a weapon, and those the interest rules
  send to every player in the arena (for example a safe-zone entry or a flash).
- Positions from a sender without `position_rate` are never thinned.
- A server chooses the `delay` it grants (at least the offered one). It SHOULD grant
  less than the classic interval only when it can afford the extra traffic, and it MAY
  grant nothing.

### Thinning rule

For each fast sender the server keeps `last_slot`, initially empty. For a packet with
client time `t` (u32 ticks), let `slot = floor(t / classic_interval)`.

1. A packet that is never thinned is due. It sets `last_slot = slot`.
2. Otherwise the packet is due when `last_slot` is empty or `slot` differs from
   `last_slot`; then it sets `last_slot = slot`.
3. Otherwise it is not due, and goes only to the recipients that receive every packet
   (or to those of them the server keeps, if it limits them).

Slots on a fixed grid keep the average rate to classic recipients at one packet per
interval even when packets arrive with jitter, which a "time since the last one" rule
would cut below that. Packets older than the newest one a sender has sent are dropped
before this rule, as they are today.

## Operations

- **`thin`** — input `{ "classic_interval", "packets": [ { "t", "always"? } ] }`: the
  classic interval in ticks (1 or more) and one fast sender's packets in arrival order,
  `always` true for a packet that is never thinned. Result `{ "due": [ bool ] }`, one
  per packet.

## Errors

None. The capability's own errors are the
[extension packet's](extension-packet.md#errors).

## Security considerations

- A client's offer cannot raise its rate past what the server grants: a client that
  sends faster than its granted `delay` is treated as any client sending too fast is
  today.
- The thinning state is one value per player, so it cannot be grown by a peer.
- A server sends a recipient only the positions its interest rules allow; this page
  changes how often, never what a player may see. A limit on fast recipients
  lowers how often some recipients hear from a sender, never what they see.
