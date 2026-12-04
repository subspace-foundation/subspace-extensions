---
id: commands
title: Command discovery
version: 0.1.0
status: draft
ops: [decode, encode, answer]
errors: [truncated, malformed, oversize]
---

# Command discovery

Zones have many commands (`?find`, `?next`, `?help` and the rest), but nothing
tells a player which exist or how to use them. With this page, a client granted
[`commands`](extension-packet.md#capabilities) can ask the zone for the commands
this player may use, each with its arguments, a one-line summary, its full help,
a category and the ways it may be sent. The zone answers with `CMD_LIST`, and
says with `CMD_LIST_CHANGED` when that list has changed. How a client shows the
list is left to the client: see [Presenting the list](#presenting-the-list).
Its conformance vectors are in
[`conformance/vectors/commands/`](../conformance/vectors/commands/).

Discovery only. A command is still run the way it always has been: the client
sends the chat line `?name args` (or `*name`), publicly, to a team or privately
to a player. This page adds no way to run a command and changes nothing about
how a server checks one.

## Compatibility

- `commands` is capability `0x09` of the
  [capability handshake](extension-packet.md#capabilities), with no value.
- `CMD_LIST_REQ` (`0x14`), `CMD_LIST` (`0x15`) and `CMD_LIST_CHANGED` (`0x16`)
  are control messages (`pack_idx` `0xFFFF`) of the
  [extension frame](extension-packet.md#messages). Each is sent reliably.
  A `CMD_LIST` larger than the frame limit travels in a sized transfer.
- A server MUST NOT send `CMD_LIST` or `CMD_LIST_CHANGED` to a peer that was not
  granted `commands`, and ignores `CMD_LIST_REQ` from one. A client that was not
  granted `commands` MUST NOT send `CMD_LIST_REQ`.
- Original clients never send `CAPS`, so they never see these messages. Chat,
  commands and `?help` work for them exactly as before.

## Messages

All three bodies follow the extension packet's
[message body rules](extension-packet.md#message-bodies): little-endian, and
bytes after the last field this page defines are ignored.

### `CMD_LIST_REQ` (C2S, 0x14)

The client asks for the list.

| Size | Type | Field | Meaning |
|---|---|---|---|
| 4 | u32 | `revision` | The revision of the list the client holds from this session, or 0 for none. |

```
40 01 14 00 ff ff 04 00  00 00 00 00      first request: no list held
40 01 14 00 ff ff 04 00  07 00 00 00      holds revision 7
```

### `CMD_LIST` (S2C, 0x15)

The server's answer to `CMD_LIST_REQ`: the commands this player may use now.

| Size | Type | Field | Meaning |
|---|---|---|---|
| 4 | u32 | `revision` | This list's revision, never 0. |
| 1 | u8 | `flags` | Bit 0 **unchanged**: the client's revision is current; `count` is 0 and the client keeps its list. Bits 1–7 reserved: senders set them to 0, receivers ignore them. |
| 2 | u16 | `count` | Number of entries that follow, 0–1024. 0 with `unchanged` clear is an empty list: a player who may use no commands. |
| … | entry × `count` | `commands` | [Command entries](#command-entry). |

`unchanged` with a `count` other than 0 is `malformed`.

```
40 01 15 00 ff ff 07 00  07 00 00 00 01 00 00     revision 7, unchanged
```

### `CMD_LIST_CHANGED` (S2C, 0x16)

The list this player would be sent has changed. A client holding a list drops
it, or asks again (see [Refreshing](#refreshing)).

| Size | Type | Field | Meaning |
|---|---|---|---|
| 4 | u32 | `revision` | The new revision, never 0. |

```
40 01 16 00 ff ff 04 00  08 00 00 00      now revision 8
```

### Command entry

| Size | Type | Field | Meaning |
|---|---|---|---|
| 1 | u8 | `name_len` | 1–32. |
| `name_len` | bytes | `name` | The command as typed after `?` or `*`, in lower case: ASCII `a`–`z`, `0`–`9`, `_`, `-` and `.` only. |
| 1 | u8 | `targets` | How the command may be sent. Bit 0 **none**: typed in public chat, with no target. Bit 1 **player**: sent privately to a player, who is its target. Bit 2 **team**: sent to a team. Bit 3 **arena**: applies to the whole arena. At least one of bits 0–3 is set. Bits 4–7 reserved: senders set them to 0, receivers ignore them. |
| 1 | u8 | `category_len` | 0–32. |
| `category_len` | bytes | `category` | A short label to group commands by, such as `Matches`. Empty for none. |
| 1 | u8 | `args_len` | 0–128. |
| `args_len` | bytes | `args` | The arguments, in the usual notation: `<name>` required, `[queue]` optional. Empty for a command that takes none. |
| 1 | u8 | `summary_len` | 0–160. |
| `summary_len` | bytes | `summary` | One line saying what the command does. |
| 2 | u16 | `help_len` | 0–2048. |
| `help_len` | bytes | `help` | The full help, as `?help name` would show it. Empty when the summary says it all. |

The four bits of `targets` have the values of SubspaceServer's `CommandTarget`
(`None` 1, `Player` 2, `Team` 4, `Arena` 8), and mean what ASSS's command help
calls the targets of a command. A server sets only the bits for the ways this
player may send the command: a command the player may type publicly but not send
privately does not have bit 1. A server that has no target information for a
command sends bit 0 alone, if the player may type it publicly.

A list MUST NOT hold the same `name` twice. A server whose commands differ only
in case, or that registers one name twice, sends it once. A command whose name
cannot be written in these characters, or is longer than 32 bytes, is left out
of the list. It can still be run as before.

### Text

`category`, `args`, `summary` and `help` are UTF-8. They hold no control
characters (U+0000–U+001F and U+007F), except that `help` may break lines with
U+000A. A carriage return is a control character. Text that is not valid UTF-8,
or holds a control character it may not, is `malformed`.

A server converting help written for the original game's code page MUST
convert it to UTF-8, and SHOULD replace tabs with spaces and drop other control
characters rather than send a list that would be refused.

### Worked example

Revision 7, with two commands: `?next [queue]`, which joins a match queue, in
category `Matches`, and `?find <name>`, sent publicly or to the player it is
about, with no help beyond its summary.

```
40 01 15 00 ff ff a0 00                header: CMD_LIST, control, len 160
07 00 00 00                            revision 7
00                                     flags: not unchanged
02 00                                  count 2
04 6e 65 78 74                         name "next"
01                                     targets: none
07 4d 61 74 63 68 65 73                category "Matches"
07 5b 71 75 65 75 65 5d                args "[queue]"
14 4a 6f 69 6e 20 74 68 65 20 6e 65    summary "Join the next match."
   78 74 20 6d 61 74 63 68 2e
49 00 50 75 74 73 20 79 6f 75 20 69    help, 73 bytes: "Puts you in the queue for the
   6e 20 74 68 65 20 71 75 65 75 65    next match.\nWith no queue, the arena's own."
   20 66 6f 72 20 74 68 65 20 6e 65
   78 74 20 6d 61 74 63 68 2e 0a 57
   69 74 68 20 6e 6f 20 71 75 65 75
   65 2c 20 74 68 65 20 61 72 65 6e
   61 27 73 20 6f 77 6e 2e
04 66 69 6e 64                         name "find"
03                                     targets: none, player
00                                     category ""
06 3c 6e 61 6d 65 3e                   args "<name>"
12 57 68 65 72 65 20 61 20 70 6c 61    summary "Where a player is."
   79 65 72 20 69 73 2e
00 00                                  help ""
```

This is case `decode-list-worked-example` in
[`messages.json`](../conformance/vectors/commands/messages.json).

## Limits

- At most **1024** entries, and the fields within the lengths in
  [Command entry](#command-entry).
- A `CMD_LIST` body is at most **262 144** bytes (256 KiB). A longer one is
  `oversize`. A server with more to say SHOULD shorten `help` first: the full
  help is always one `?help name` away.

## Answering

A server answers every `CMD_LIST_REQ` from a granted client with one
`CMD_LIST`:

- When the request's `revision` is the list's current revision, the answer is
  `unchanged`, with no entries.
- Otherwise (0, an older revision, or one the server never sent) it is the whole
  list.

A server SHOULD answer within one second. It MAY answer several requests that
arrive close together with one `CMD_LIST` for the last of them. A client MUST
NOT have more than one `CMD_LIST_REQ` unanswered.

**Revisions.** The server chooses them. A revision names one list as sent to
one player in one session: whenever the list this player would be sent
changes, its revision changes, and it never goes back to a revision this
player was already sent in the session. A revision is never 0. A counter per
player, or per zone, is enough. A client MUST NOT keep a revision past the end
of the session; it starts each session holding none.

**What the list holds.** Exactly the commands this player may use at this
moment, in this arena: each command the server would run if the player typed
it now, by the same permission check (see
[Security considerations](#security-considerations)). Commands the client
handles itself are not listed. The order is the server's; a client sorts as it
likes.

## Refreshing

The server sends `CMD_LIST_CHANGED` whenever the list this player would be sent
changes, once the player has been granted `commands`. This includes:

- the player entering an arena, or leaving one for another;
- the player's permissions changing, such as by `?grplogin` or `?setgroup`;
- commands being added or removed while the player is in the arena (a module
  loaded or unloaded, an arena's own commands changed).

A server MAY coalesce changes and SHOULD send at most one `CMD_LIST_CHANGED` a
second to a player. A server need not send `CMD_LIST_CHANGED` before the first
`CMD_LIST_REQ`.

A client that holds a list and receives `CMD_LIST_CHANGED` with a revision
other than its own MUST NOT show that list as current. It MAY ask again at
once, or when the list is next needed. A client SHOULD ask only when it needs
the list (when the player opens it, say), rather than at every
`CMD_LIST_CHANGED`.

## Presenting the list

This page does not say how a client shows the list. A searchable command menu
on a key, completion of `?` in the chat line, and a pack that draws its own
menu through a pack API are all possible, and which one a client offers is the
client's decision. Whatever it offers:

- it MUST NOT send a command without the player's own action, such as choosing
  it and confirming, or pressing Enter on the chat line;
- it MUST show the text as plain text, with no markup, links or escape
  sequences interpreted;
- it MUST NOT change how the chat line works for a player who doesn't use it.

## Decoding order

The frame header and `pack_idx` are checked first, by the
[extension packet](extension-packet.md#decoding-order) decoder. A message from a
peer without the `commands` grant is ignored. Then, for the body, stopping at
the first failure:

1. `CMD_LIST` longer than 262 144 bytes: `oversize`.
2. The fixed fields (`revision`, and for `CMD_LIST` `flags` and `count`): fewer
   bytes than they need, `truncated`. A `revision` of 0 in `CMD_LIST` or
   `CMD_LIST_CHANGED`, a `count` over 1024, or `unchanged` with a non-zero
   `count`: `malformed`.
3. The entries, in order, each field in order: fewer bytes than the field
   needs, `truncated`; a length, name, `targets` or text outside the rules of
   [Command entry](#command-entry) and [Text](#text), or a name already seen,
   `malformed`.

Every error means the message is dropped. A client that drops a `CMD_LIST`
keeps no part of it and SHOULD NOT ask again for the same revision. The order
matters only for which code a conformance case expects.

## Operations

Bytes are hex, as in [the vector format](../conformance/README.md#value-conventions).
A message is one of `"cmd_list_req"`, `"cmd_list"` and `"cmd_list_changed"`.

- **`decode`** — input `{ "msg", "body_hex" }`: a message body, without the
  8-byte frame header. The result is:
  - `cmd_list_req`, `cmd_list_changed`: `{ "revision" }`;
  - `cmd_list`: `{ "revision", "unchanged", "commands" }`, where each command
    is `{ "name", "targets", "category", "args", "summary", "help" }`, and
    `targets` lists the set bits by name (`"none"`, `"player"`, `"team"`,
    `"arena"`) in bit order.
- **`encode`** — input `{ "msg", "message" }`, where `message` has the shape
  `decode` returns. The result is `{ "body_hex" }`.
- **`answer`** — input `{ "held", "current", "commands" }`: the revision in a
  `CMD_LIST_REQ`, the current revision of this player's list, and that list.
  The result is the `CMD_LIST` the server sends, in the shape `decode` returns.

## Errors

- **`truncated`** — the body ended before a fixed field or an entry's field.
- **`malformed`** — a field outside its allowed values: a zero revision, too
  many entries, `unchanged` with entries, a bad name or a repeated one, no
  target, text too long, not UTF-8, or holding a control character.
- **`oversize`** — a `CMD_LIST` body over 256 KiB.

## Security considerations

- **List only what the player may use.** A server MUST NOT list a command this
  player could not run now. Each command passes the same permission check as
  running it would (in SubspaceServer and ASSS, the player's `cmd_<name>` or
  `privcmd_<name>` capability for the way it may be sent). Staff commands are
  listed only to staff, so the list never tells an ordinary player which staff
  commands a zone has.
- **The list is not permission.** A server checks every command a player runs
  exactly as before. A client that runs a command it was not sent, or a forged
  list, gains nothing.
- **Help is untrusted text.** It comes from the zone and is shown to the
  player. The [Text](#text) rules keep control characters out of it, and a client
  shows it as plain text ([Presenting the list](#presenting-the-list)). A
  command in help text is never run by being shown.
- **Bounded size.** `count` and every length come from the wire. A decoder
  checks each against the bytes present before it allocates, and the whole
  body is bounded by 256 KiB.
- **Cost.** Building a list touches every command. A server MAY answer bursts of
  requests with one list, and MAY treat a client that keeps sending requests
  far faster than it gets answers like any peer that floods it
  ([extension packet](extension-packet.md#security-considerations)).

## Changes

- **0.1.0** — First version.
