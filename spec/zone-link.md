---
id: zone-link
title: Zone link
version: 0.1.0
status: draft
ops: [parse_frame, normalize_code, auth_proof, answer]
errors: [malformed, oversize, unknown_type]
---

# Zone link

A zone link lets a website (a *site*: a creator suite, a pack hub, an admin
panel) work on a zone for the people the zone allows. The zone's server dials
out to the site over a WebSocket and keeps that connection open; the site sends
requests down it, and the zone answers each one after checking it against its
own staff groups. The zone opens no port, never stores a password for the site,
and can unlink at any time.

Zone servers implement the zone end; a site implements the other. This version
offers **read-only** operations: the zone's arenas, an arena's settings, its map
and its level files. Writing settings, maps, level files and packs comes in
later versions, under scopes a zone switches on itself.

Its conformance vectors are in
[`conformance/vectors/zone-link/`](../conformance/vectors/zone-link/).

## Compatibility

The link has nothing to do with game traffic: it uses no packet of the game
protocol and no capability of the [extension packet](extension-packet.md).
Players and their clients see no difference. A zone without the link works as
before; a zone with it does nothing until an operator links it.

The protocol version is the integer `1`. A breaking change raises it; adding a
frame member, an op or a scope does not.

## Roles and words

- **Zone:** the game server, with its own files, arenas and staff groups.
- **Site:** the website the zone links to. It has its own accounts.
- **Link:** a zone's lasting relation to one site, named by a **zone id** the
  site chose and proved by a **zone secret** the site gave the zone.
- **Binding:** a lasting relation between one site account and one player name
  in one zone, named by a **binding id** the site chose. A binding exists only
  because that player typed a code in the zone (see [Binding a
  player](#binding-a-player)). The site never names a player any other way.
- **Scope:** a group of operations. A zone lists the scopes it allows in its
  own configuration. This version defines one scope, `read`.

## Transport

- The zone opens a WebSocket to the URL its operator configured. The URL MUST
  use `wss://`. A zone MAY accept `ws://` only when the host is a loopback
  address, for testing.
- The zone MUST offer the WebSocket subprotocol `zone-link.1`, and the site
  MUST choose it. Either side closes a connection where it was not chosen.
- Every message is one **text** frame holding one JSON object (a *frame* below)
  in UTF-8. A binary frame is a protocol error: the receiver closes the
  connection.
- A frame is at most **4 MiB** (4 194 304 bytes) of UTF-8. A receiver closes the
  connection on a larger one, without parsing it.
- Either side sends WebSocket pings at least every 30 seconds and closes a
  connection on which nothing has arrived for 90 seconds.
- **Reconnecting.** When a connection drops, the zone waits and dials again:
  1 second, doubling after each failure up to 300 seconds, each wait varied at
  random by up to a quarter either way. The wait goes back to 1 second after a
  connection has been [ready](#handshake) for 60 seconds. After
  [`revoked`](#revoked-s2z) the zone does not dial again until it is linked
  anew.

## Frames

Every frame has a string member `type`. The members each type defines are
listed below; a receiver ignores members it does not know, so later versions
can add them. A frame whose `type` the receiver does not know is ignored (and
MAY be logged): it is never an error that closes the connection. Every
member listed is required unless marked optional.

**Identifiers** (`zone_id`, `binding`, `ref`, `id`) are strings of 1–64
characters from `A`–`Z`, `a`–`z`, `0`–`9`, `_` and `-`.

**Names** of players are strings of 1–24 characters with no control character,
compared without regard to ASCII case, as the zone compares player names.

### `hello` (Z2S)

The zone's first frame on every connection.

| Member | Type | Meaning |
|---|---|---|
| `protocol` | integer | `1`. |
| `software` | object | `name` and `version`: strings of 1–64 characters, the zone's server software. |
| `ops` | array of strings | The operations the zone implements. |
| `scopes` | array of strings | The scopes the zone allows. |
| `zone_id` | identifier | Optional. The zone's id, if it is linked. |
| `claim` | object | Optional. `code`: a [code](#codes) in normal form; `name`: the name of the player who typed it, or `null` when it came from the zone's configuration. |

Exactly one of `zone_id` and `claim` is present.

### `challenge` (S2Z)

| Member | Type | Meaning |
|---|---|---|
| `nonce` | string | 64 lower-case hex digits: 32 random bytes, new for every connection. |

### `auth` (Z2S)

| Member | Type | Meaning |
|---|---|---|
| `proof` | string | 64 lower-case hex digits: the [proof](#the-proof). |

### `welcome` (S2Z)

The site accepted a claim and linked the zone. The connection is ready.

| Member | Type | Meaning |
|---|---|---|
| `zone_id` | identifier | The zone's new id. |
| `secret` | string | 64 lower-case hex digits: the zone secret, 32 random bytes. |
| `binding` | identifier or `null` | The binding made for the player named in the claim, or `null` when the claim had no name. |

### `ready` (S2Z)

The site accepted the proof. The connection is ready.

| Member | Type | Meaning |
|---|---|---|
| `zone_id` | identifier | The zone's id, as in `hello`. |

### `bind` (Z2S)

A player typed a code in the zone. Sent only on a ready connection.

| Member | Type | Meaning |
|---|---|---|
| `ref` | identifier | Chosen by the zone, to match the answer. |
| `code` | string | The [code](#codes), in normal form. |
| `name` | string | The player's name. |

### `bound` (S2Z)

| Member | Type | Meaning |
|---|---|---|
| `ref` | identifier | As in `bind`. |
| `binding` | identifier | The new binding. |

### `bind_failed` (S2Z)

| Member | Type | Meaning |
|---|---|---|
| `ref` | identifier | As in `bind`. |
| `error` | object | An [error](#error-objects): `unknown_code` or `expired_code`. |

### `unbind` (Z2S)

The zone forgot a binding (its operator removed it). The site deletes it too.

| Member | Type | Meaning |
|---|---|---|
| `binding` | identifier | The binding. |

### `unlink` (Z2S)

The zone's operator unlinked the zone. The site forgets the zone id, its secret
and its bindings, and the zone closes the connection.

No members besides `type`.

### `req` (S2Z)

A request, sent only on a ready connection.

| Member | Type | Meaning |
|---|---|---|
| `id` | identifier | Chosen by the site, unique among its requests in flight on this connection. |
| `op` | string | The [operation](#operations). |
| `binding` | identifier | On whose behalf. |
| `args` | object | Optional; `{}` when absent. The operation's arguments. |

### `res` (Z2S)

The answer to one `req`. The zone answers every `req` exactly once, in any
order.

| Member | Type | Meaning |
|---|---|---|
| `id` | identifier | As in `req`. |
| `ok` | object | The result, when the request succeeded. |
| `error` | object | An [error object](#error-objects), when it did not. |

Exactly one of `ok` and `error` is present.

### `revoked` (S2Z)

The site no longer accepts this zone. The zone discards its zone id, secret and
bindings, closes the connection and does not dial again.

No members besides `type`.

### `error` (S2Z)

The site refuses the connection, then closes it.

| Member | Type | Meaning |
|---|---|---|
| `error` | object | An [error object](#error-objects): `unsupported_protocol`, `unauthorized`, `unknown_code` or `expired_code`. |

### Error objects

`{"code": "<code>", "message": "<text>"}`: `code` from the lists on this page,
`message` up to 300 characters for a person to read. A receiver acts on `code`
only.

## Handshake

A zone that is linked:

```
Z: {"type":"hello","protocol":1,"software":{"name":"example-server","version":"1.0.0"},
    "ops":["zone_info","list_arenas","get_settings","get_map","list_files"],
    "scopes":["read"],"zone_id":"z_4f2a"}
S: {"type":"challenge","nonce":"<64 hex>"}
Z: {"type":"auth","proof":"<64 hex>"}
S: {"type":"ready","zone_id":"z_4f2a"}          or error unauthorized / revoked
```

A zone that is not linked sends `claim` instead of `zone_id`, and the site
answers `welcome` (or `error` with `unknown_code` or `expired_code`). The zone
MUST store the zone id and secret before it answers any request, so a restart
does not lose the link.

A zone that gets `error` `unauthorized` in answer to its proof treats it like
[`revoked`](#revoked-s2z): it discards its zone id, secret and bindings, does
not dial again, and is linked again only with a new claim. It SHOULD log this
as an error its operator will see. (A site that has lost or reset its records
no longer knows the zone; retrying the old secret cannot succeed.)

The site answers `error` `unsupported_protocol` to a `protocol` it does not
speak. Neither side sends any other frame before the connection is ready.

### The proof

`proof` = HMAC-SHA256, keyed with the 32 bytes of the zone secret (decoded from
its hex), over the UTF-8 bytes of

```
zone-link/1 auth\n<zone_id>\n<nonce>
```

written as 64 lower-case hex digits. The site compares it in constant time.

## Codes

A site gives its account holder a short code, which a person then types in the
zone. A code is 8 characters from the alphabet `0123456789ABCDEFGHJKMNPQRSTVWXYZ`
(Crockford's base 32), shown as two groups of four: `7KQ2-M9XD`.

**Normal form.** Before a zone sends a code it puts it in normal form:
1. change lower-case ASCII letters to upper case;
2. remove spaces and hyphens;
3. change `O` to `0`, and `I` and `L` to `1`.

What is left MUST be exactly 8 characters of the alphabet; otherwise the zone
tells the player the code is wrong and sends nothing.

A site makes codes from at least 40 random bits, accepts each once, and lets it
expire after at most 10 minutes. There are two kinds, which the site tells
apart: a **claim code** links a zone (and binds its claimer); a **bind code**
binds a player in a zone that is already linked to the site, for the account
that asked for it.

## Linking a zone

An operator links a zone in one of two ways.

- **In game.** A player who is logged in with a verified password and has the
  capability `zonelink_link` (normally sysops) types `?link <code>` in a zone
  that is not linked. The zone dials the site with a claim naming that player,
  and the `welcome` binds them.
- **In configuration.** The operator puts the code in the zone's configuration.
  The zone dials with a claim whose `name` is `null` and then removes the code
  from use (it is single-use anyway). Nobody is bound yet.

`?unlink`, with `zonelink_link`, sends `unlink` and forgets the link.

## Binding a player

In a linked zone, a player who is logged in with a verified password types
`?link <code>` with a bind code. The zone sends `bind`, and on `bound` records
the binding id with that player's name and tells the player. On `bind_failed`
it tells the player the code was not accepted.

A zone MUST NOT bind a player who is not logged in with a verified password:
anyone can type an unverified name. A binding gives no rights by itself; every
request is checked as in [Authorizing a request](#authorizing-a-request).

A zone keeps its bindings with its zone id and secret. When its operator
removes a binding, it sends `unbind`.

## Authorizing a request

The zone checks every `req` in this order and answers with the first error that
applies:

1. **`unknown_op`:** the zone does not implement `op`.
2. **`scope_denied`:** `op` belongs to a scope the zone does not allow.
3. **`unknown_binding`:** the zone has no binding with that id.
4. **`bad_request`:** `args` are missing or wrong for the op.
5. **`not_found`:** the arena the op names does not exist.
6. **`forbidden`:** the binding's player may not do this (below).
7. **`busy`:** the zone already has 8 requests from this connection in
   progress.

The player of a binding may use an op that names an arena when their group has
`zonelink_zone` globally, or when their group **in that arena** has
`zonelink_arena`. A player's group in an arena is the one the zone's staff list
gives that name for that arena, or else their global group, the way the zone
decides groups for players who enter it. Ops that name no arena need only a
binding.

The zone looks the name up when the request arrives; nothing about rights is
remembered from earlier. Removing someone from a staff group takes effect on
their next request.

`zonelink_zone`, `zonelink_arena` and `zonelink_link` are ordinary
capabilities: a zone grants them in its group definitions like any other.

## Operations

All five are in scope `read`. An **arena name** argument is a string of 1–15
characters from `A`–`Z`, `a`–`z` and `0`–`9`, compared without regard to case
and written in results in lower case. Anything else is `bad_request`, so an
arena name can never be a path. An arena **exists** when the zone has a
configuration folder for it or it is running now.

Lists in results are in the order given, and every `sha256` is 64 lower-case
hex digits of the file's SHA-256.

### `zone_info`

No arguments. Result:

| Member | Meaning |
|---|---|
| `name` | The zone's name as it advertises itself, or `""`. |
| `software` | As in `hello`. |
| `protocol` | `1`. |
| `ops` | As in `hello`. |
| `scopes` | As in `hello`. |
| `players` | Players connected now. |

### `list_arenas`

No arguments. Result `{"arenas": [...]}`, sorted by name, each:

| Member | Meaning |
|---|---|
| `name` | The arena's name, lower case. |
| `live` | Whether it is running now. |
| `players` | Players in it now (0 when not live). |
| `may_edit` | Whether this binding passes the arena check for it. |
| `map` | `{"name", "size", "sha256"}` of its map file, or `null` when it has none. |

Arenas whose names a zone keeps for templates and defaults (in ASSS-style
servers, folders whose names start with `(`) are not listed.

### `get_settings`

Arguments `{"arena": <arena name>}`. Result `{"arena": <name>, "settings": [...]}`:
every setting the arena's configuration holds, after its includes, as
`{"section", "key", "value"}` strings, sorted by section and then by key, each
compared in lower case. **Denied settings** are left out: every key in section
`Modules`, and `Map`, `LevelFiles`, `ScoreGroup` and `NeedCap` in section
`General` (section and key compared without regard to case). A zone MAY leave
out more, never fewer.

### `get_map`

Arguments `{"arena": <arena name>}`. Result `{"arena": <name>, "map": ...}`,
where `map` is `null` when the arena has no map file, and otherwise:

| Member | Meaning |
|---|---|
| `name` | The file's name, without any folder. |
| `size` | Its size in bytes. |
| `sha256` | Its SHA-256. |
| `data` | Its bytes in base64 (RFC 4648, with padding). |

A map file larger than 2 MiB (2 097 152 bytes) is `too_large`.

### `list_files`

Arguments `{"arena": <arena name>}`. Result `{"arena": <name>, "files": [...]}`:
the arena's level files (its `General:LevelFiles` setting) in the order the
setting lists them, each `{"name", "size", "sha256"}`. `name` is the file's
name without any folder; `size` and `sha256` are `null` when the file is
missing.

## Errors

Errors in `res` and the handshake, carried in [error objects](#error-objects):

| Code | Meaning |
|---|---|
| `unknown_op` | The zone does not implement the op. |
| `scope_denied` | The zone does not allow the op's scope. |
| `unknown_binding` | No such binding in this zone. |
| `bad_request` | Arguments missing or wrong. |
| `not_found` | No such arena. |
| `forbidden` | The binding's player may not do this. |
| `busy` | Too many requests in progress. |
| `too_large` | The answer would be too large. |
| `internal` | The zone failed; the message says what it can. |
| `unsupported_protocol` | The site does not speak this `protocol`. |
| `unauthorized` | The proof is wrong, or the zone id is unknown. |
| `unknown_code` | No such code. |
| `expired_code` | The code was used or has expired. |

Errors the [harness operations](#harness-operations) report, as the
conformance vectors expect them:

- **`malformed`**: not a JSON object, or a member missing, of the wrong type, or
  out of range.
- **`oversize`**: the frame is over the size limit.
- **`unknown_type`**: `type` names no frame on this page.

## Harness operations

The vectors drive four pure functions, so a harness needs no network.

- **`parse_frame`**: input `{"text": <string>, "max_bytes": <integer, optional>}`.
  Parse one frame as a receiver would, with a limit of `max_bytes` (4 194 304
  when absent). Result: the frame with only the members this page defines for
  its type, `args` filled in as `{}` when absent. Errors `oversize`,
  `malformed`, `unknown_type`.
- **`normalize_code`**: input `{"code": <string>}`. Result `{"code": <normal
  form>}`. Error `malformed`.
- **`auth_proof`**: input `{"secret": <64 hex>, "zone_id": <string>, "nonce":
  <string>}`. Result `{"proof": <64 hex>}`.
- **`answer`**: a zone's answer to one `req`. Input:
  - `zone`: `{"name", "software", "players", "arenas": [...]}`; each arena
    `{"name", "live", "players", "settings": [{"section", "key", "value"}],
    "map": {"name", "data_hex"} or null, "level_files": [{"name", "data_hex"}
    or {"name", "missing": true}]}`;
  - `scopes`: the scopes the zone allows;
  - `bindings`: binding id → player name;
  - `groups`: player name (lower case) → `{"global": [caps], "arenas": {arena
    name: [caps]}}`, the capabilities of that player's group globally and, where
    the staff list gives them a different group, in an arena;
  - `in_flight`: requests already in progress (0 when absent);
  - `request`: a `req` frame.

  Result: the `res` frame. `ops` in `zone_info` is the five ops of this page.
  The `message` of an error object is free text, so the harness writes it as
  `""` and the vectors compare codes only.

## Security considerations

The link is remote control of a zone, so the zone trusts the site with nothing
it can check for itself.

- **The zone decides.** Rights come from the zone's own groups at the moment of
  each request. A site, or someone who has broken into one, can act only as
  players who bound themselves in that zone, only within what those players'
  groups allow, and only in scopes the zone allows.
- **No paths from the site.** Arena names are checked against a short
  alphabet; files are found only through the arena's own configuration. Names
  in results carry no folders.
- **Secrets.** The zone keeps its secret and bindings in a file only its own
  user can read, never in a configuration file that may be shared. Neither
  side logs secrets, proofs or codes. Codes are single-use, short-lived and
  rate-limited by the site.
- **Bounded work.** Frames are capped at 4 MiB, maps at 2 MiB, requests in
  flight at 8 per connection. A zone does its work for a request in its own
  time and MAY answer `busy` sooner.
- **Audit.** A zone SHOULD log every request with the binding's player name,
  the op and the arena, and every link, unlink, bind and unbind.
- **Settings leave the zone.** `get_settings` sends the arena's configuration
  to the site. A zone keeps secrets (passwords, tokens) out of arena
  configuration, or denies those keys too.
