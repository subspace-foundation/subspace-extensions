---
id: zone-link
title: Zone link
version: 0.47.4
status: draft
ops: [parse_frame, normalize_code, auth_proof, answer, zone_facts, catch_up, join_link, chat_token, check_chat_token, owner_script, rights, may, shown_level, trusted_login, live_swaps]
errors: [malformed, oversize, unknown_type, bad_token, bad_mac, not_bound, expired, too_far, before_start, replayed]
---

# Zone link

A zone link lets a website (a *site*: a creator suite, a pack hub, an admin
panel) work on a zone for the people the zone allows. The zone's server dials
out to the site over a WebSocket and keeps that connection open; the site sends
requests down it, and the zone answers each one after checking it against its
own staff groups. The zone opens no port, never stores a password for the site,
and can unlink at any time.

Zone servers implement the zone end; a site implements the other. The
**read** operations show the zone's arenas, an arena's settings, its map and
its level files. Since 0.2.0 the **feature** operations let a zone's sysop
install, configure, update and remove [feature bundles](feature-bundle.md)
from the site: the zone fetches and checks each bundle itself, and nothing
changes unless every check passes. Since 0.3.0 the **arena** operations let
players ask for an arena of their own and staff decide, with every decision in
a public log; since 0.4.0 an arena's owner may change their arena's
settings, map, level files and cosmetic pack as the zone allows, and since
0.5.0 install and configure in it the signed features that the zone lists
for owners and whose publisher allows it. Since 0.10.0 an owner may name a
few co-moderators who look after the arena with them. Since 0.26.0 a
site can let a bound account talk in the zone's chat with a short-lived
[chat token](#chat-tokens) instead of a password. Since 0.27.0 an
operator may let owners set [every setting](#every-setting) of their arena
and keep [scripts](#owner-scripts) in it. Since 0.28.0 every rule of who
may do what is a named capability of the classic [staff
levels](#staff-levels-and-scopes), `mod`, `smod` and `sysop`, zone-wide or
in one arena: an owner counts as an arena's `smod` and a co-mod as its
`mod`, and [`my_rights`](#my_rights) tells a site what a player may do.
Each group of operations is under a scope the zone switches on itself.

Its conformance vectors are in
[`conformance/vectors/zone-link/`](../conformance/vectors/zone-link/).

## Compatibility

The link has nothing to do with game traffic: it uses no packet of the game
protocol and no capability of the [extension packet](extension-packet.md).
Players and their clients see no difference. A zone without the link works as
before; a zone with it does nothing until an operator links it.

The protocol version is the integer `1`. A breaking change raises it; adding a
frame member, an op or a scope does not.

Since 0.21.0 the arena [policy](#policy) limits players and not staff. A
0.20 site ignores the new `per_player` member of
[`list_my_arenas`](#list_my_arenas) and never sends the new staff ops
([`create_arena`](#create_arena), [`set_arena_limit`](#set_arena_limit),
[`list_arena_limits`](#list_arena_limits)); a 0.20 zone answers them
`unknown_op`, so a site offers them only when `zone_info` lists them.

Since 0.28.0 every who-may rule is a [capability](#capabilities). A zone
whose groups have none of the new `arena_` capabilities answers every
request as 0.27 did but one (below): owners, co-mods and holders of
`zonelink_arenas` or `zonelink_features` keep exactly their rights. What
changes is what a zone gains by giving them: a zone-wide `mod` or `smod`,
or staff the staff list names for one arena, may use the owner ops at their
level, where before only owners, co-mods and sysops could; and no arena
group takes away a zone-wide group's capabilities, so a sysop who owns an
arena is no longer only its owner there. The one answer that changes for
every zone: a staff list group for an arena
no longer replaces the zone-wide group there, nor the record's group, so it
cannot take away a capability either has (a player with `zonelink_arena`
globally can read an arena whose staff list group lacks it, which 0.27
refused; and an owner or co-mod whom the staff list puts in a group without
`zonelink_arena` there, who had only that group in 0.27, now has the read
ops through the record). A 0.27 site never sends the new op `my_rights`, and a 0.27 zone
answers it `unknown_op`, so a site that sees no `my_rights` in `zone_info`
offers tools as before.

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
  own configuration. This version defines three scopes, `read`, `features`
  and `arenas`.
- **Feature:** a [feature bundle](feature-bundle.md) installed in the zone.
- **Owned arena:** an arena a player asked for through the zone's [arena
  ownership](#arena-ownership) rules, or since 0.20.0 one the zone's staff
  [gave them](#adopt_arena). Its **owner** is that player, as the zone's
  record of it names them.
- **Staff level, capability:** since 0.28.0, a group's rank, `default`,
  `mod`, `smod` or `sysop`, and the named rights a group has, zone-wide or
  in one arena ([Staff levels and scopes](#staff-levels-and-scopes)).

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
| `arena_after` | integer | Optional, since 0.3.1. The highest `seq` of the zone's [arena log](#log-and-events) the site holds, 0 for none: the zone then [catches the site up](#catching-up). A JSON number written without a fraction or exponent, from 0 to 9007199254740991 (2^53 − 1); anything else, `14.0` and `1e1` included, is `malformed`. |
| `arena_changes` | boolean | Optional, since 0.4.0, default `false`. Whether the site reads [`changed`](#log-and-events) events: the zone sends them on this connection only when it is `true`. Anything but a boolean is `malformed`. |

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

### `progress` (Z2S)

Since 0.2.0. How far an [`install_feature`](#install_feature) or
[`update_feature`](#update_feature) request has got, sent before its `res`.

| Member | Type | Meaning |
|---|---|---|
| `id` | identifier | As in the `req`. |
| `stage` | string | `fetching`, `checking`, `installing` or `starting`: the [stage](#stages) the zone has begun. |

The zone sends one `progress` frame as it begins each stage, in that order,
and none after the `res`. A `stage` other than these four is `malformed`. A site that does not know the frame ignores it, as
any unknown frame.

### `arena_event` (Z2S)

Since 0.3.0. Something changed in the zone's [arena log](#log-and-events).
Sent only on a ready connection.

| Member | Type | Meaning |
|---|---|---|
| `event` | object | The [event](#log-and-events), with all its members. |
| `record` | object | Since 0.3.1. The [record](#records) that has the event's arena name when the zone sends the frame, with all its members: after a declined record is [replaced](#records), the new one. A zone implementing 0.3.1 always sends it; one implementing 0.3.0 leaves it out. |

`event` is `malformed` unless it has every member the event table lists,
each of its type and range: `seq` an integer from 1; `at` an integer from 0;
`arena` a [requestable name](#names); `kind` one of the nine kinds; `owner`
a player name; `by` a player name or `null`; `reason` a string of 1–120
characters or `null`. Player names here are 1–24 characters, as in
`bind`, with no upper-case letter `A`–`Z`. Whether `reason` is `null` is not
checked against `kind`. With `kind` `changed`, `change` is also required, an
object whose `what` is a string of 1–32 characters, each `a`–`z`, `0`–`9` or
`_`; a `change` without `what`, or with a `what` that is not such a string, is
`malformed`. The kinds this page defines are `settings`, `map`, `file_added`,
`file_removed`, `pack`, since 0.5.0 `feature_installed`, `feature_settings`
and `feature_removed`, since 0.6.0 `bots`, since 0.10.0 `comods`, and
since 0.32.0 `timers`. Since 0.6.0 a `what` that is
not one of them is not malformed: a site MUST accept the frame, keep the
event and its `record`, and show the event generically from its own members
(a change to the arena, by `by`, at `at`), so a later version's new kinds
never cost a site an arena's record or state. The other members of `change`
are not checked and are kept as sent, and a site shows what it understands
of them. With any other kind, `change` is not looked at and is left out.

`record`, when present, is `malformed` unless it has every member the
records table lists, each of its type and range: `name` a requestable name
equal to the event's `arena`; `owner` a player name as above; `state` one of
the five states; `template` a requestable name; `pitch` a string of 1–120
characters, none of them a control character; `reason` a string of 1–120
characters or `null`; and since 0.10.0 `comods`, when present, a list of
1–16 player names as above, none twice. A record without `comods` has none.
Whether `reason` is `null` is not checked against
`state`, nor `owner` against the event's `owner`. A frame without `record`
is not malformed. A site that
does not know the frame ignores it, as any unknown frame, and one that knows
only 0.3.0 ignores `record`.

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
`message` up to 300 characters for a person to read. Some errors add members,
which their op says: the [feature errors](#errors-of-the-feature-ops), and
`limit` with `limit_reached`. A receiver acts on `code` and those members, and
ignores any member it does not know.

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
request is checked as in [Authorizing a request](#authorizing-a-request). Nor
does the login it allows through a [chat token](#chat-tokens), which is not a
login with a verified password.

A zone keeps its bindings with its zone id and secret. When its operator
removes a binding, it sends `unbind`.

## Chat tokens

Since 0.26.0 a site can let a signed-in account talk in the zone's chat as
the player name it is [bound](#binding-a-player) to, without knowing that
name's password. The site makes a short-lived **chat token** for the binding,
and the page logs in to the zone's chat with the token where the password
goes (for example in the password field of a chat-protocol `LOGIN` line
carried over a web socket). The token takes the place of the password check
and nothing else.

A zone accepts chat tokens only when its operator switches them on (in
ASSS-style servers `[ZoneLink] ChatTokens = 1`); they are off by default, and
a zone that is not linked has no secret and accepts none. A zone with them off
does not look for tokens: what a page sends is a password like any other,
`zlc1.` or not.

### Token form

A chat token is ASCII text of five fields joined by `.`:

```
zlc1.<binding>.<expires>.<nonce>.<mac>
```

| Field | Meaning |
|---|---|
| `zlc1` | The tag of this form, exactly. |
| `binding` | The binding [identifier](#frames) of the account's player. |
| `expires` | When the token stops working, in whole seconds since 1970-01-01 UTC: 1 to 10 decimal digits with no leading zero. The first digit is never `0`, so `0` itself is malformed. |
| `nonce` | 32 lower-case hex digits: 16 bytes the site drew at random for this token. |
| `mac` | 64 lower-case hex digits: the HMAC below. |

The token is at most 4 + 64 + 10 + 32 + 64 + 4 = 178 bytes and has no `:`, `*`,
space or control character. That is longer than the game's 32-byte password
field, so tokens are for logins that arrive as a line of text, such as the
chat protocol over a web socket; the zone checks a token where that line
arrives, before the login goes on.

`mac` = HMAC-SHA256, keyed with the 32 bytes of the zone secret (decoded from
its hex, as in [the proof](#the-proof)), over the UTF-8 bytes of

```
zone-link/1 chat\n<binding>\n<name>\n<expires>\n<nonce>
```

where `<name>` is the player's name with `A`–`Z` changed to `a`–`z` and
every other byte left as it is, so that one token serves the name however
its case is typed, as the zone [compares names](#frames). `<binding>`,
`<expires>` and `<nonce>` are the token's own fields, byte for byte. The
harness op `chat_token` makes a token.

### Issuing a token

A site makes a chat token only for an authenticated session of the account
the binding belongs to, for that binding's player name as the zone sent it in
`bind`. It sets `expires` at most 60 seconds after the moment it makes the
token (30 is enough for a page to open its socket), draws a fresh nonce for
each token, and gives the token only to that session, over HTTPS. It does not
log tokens.

### Checking a token

**Token or password.** With chat tokens on, a password that begins with
`zlc1.` is a token: the zone checks it only as one, by the checks below,
and never as a password. Any other password is checked as a password, as
it would be with tokens off.

The zone checks a login with a token, for the login's name `name`, at its
own time `now` (seconds since 1970), in this order, and refuses at the first
check that fails:

1. **`bad_token`:** the text is not of the [form](#token-form) above.
2. **`bad_mac`:** `mac` is not the HMAC over the token's fields and `name`,
   compared in constant time.
3. **`not_bound`:** the zone has no binding `binding`, or that binding's
   name is not `name` (ASCII case ignored).
4. **`expired`:** `expires` ≤ `now`.
5. **`too_far`:** `expires` > `now` + 60. The zone caps a token's lifetime
   itself, whatever the site set.
6. **`before_start`:** `expires` ≤ `started` + 60, where `started` is when
   the zone started. Any token the zone could have accepted before it
   started expired by then, so the zone holds used nonces in memory only
   and still never accepts a token twice. (Token logins therefore work from
   a minute after a start.) This assumes the zone's clock never steps back:
   a clock set back, at a restart or while running, could let a used token
   in again.
7. **`replayed`:** the zone has accepted a token with this `nonce` before.

When every check passes the zone keeps `nonce` until `expires` and lets the
login go on in place of the password check; it is never a login with a
verified password (below). The harness op
`check_chat_token` is these checks.

**A refusal is a wrong password.** Whichever check fails, the player is told
the same as for a wrong password (in ASSS-style servers, "invalid
password"), and nothing else happens: no connection is replaced, no
binding or account is changed, and the zone's own counts of bad logins go up
as for any wrong password. The zone MAY log which check failed; it never
logs the token.

**A good token is a normal login.** The rest of the zone's login checks
apply to it as to a password login: bans of the name or of the address, a
locked or disabled account, limits on clients and connections, and any
other check the zone makes. Like any second login, it replaces a
connection already logged in under that name. A token gives no rights of
its own, and since 0.30.0 a zone MUST NOT count a token login as a login
with a verified password, neither for staff rights nor for changes to the
account such as changing its password; nor can a token login bind with
`?link`, which [needs a verified password](#binding-a-player). The site holds the
zone secret, so a site that was broken into could otherwise act as any bound
staff member or take over a bound account. A zone whose logins are checked
by a biller passes a good token on as described in [Token logins through a
biller](#token-logins-through-a-biller).

### Token logins through a biller

Since 0.38.0. A zone whose logins are checked by a biller (a billing server,
over the classic zone-to-biller protocol) cannot pass a token on as a
password: the biller knows nothing of tokens. Instead, when a token passes
every check of [Checking a token](#checking-a-token), the zone sends the
biller a **trusted login**, and a biller that trusts the zone lets it go on
without a password.

A zone sends trusted logins only when its operator has turned them on for
its biller. They are off by default, and with them off a zone whose
authenticator is a biller has no token logins: with chat tokens on, a
password that begins `zlc1.` is refused as [a wrong
password](#checking-a-token) and never forwarded to the biller, as a
password or otherwise. An operator turns them on
only for a biller that implements them, since another biller may let a
trusted login in, as the end of this section says.

A trusted login is the biller's user login (`S2B_USER_LOGIN`, type `0x04`)
as the zone builds it for any player, with three changes, made by the op
`trusted_login`:

- the `make_new` byte, at offset 1 (counting the type byte as 0), is 0:
  the biller is not asked to create an account for a name it does not
  know;
- the password field, the 32 bytes from offset 38, is empty: all zero;
- the 2 bytes at offset 80, right after the 16-bit timezone, hold `0x5A54`
  (bytes `54 5a`): the **trusted-login marker**.

Every other byte is as the zone builds it for any login, the client data
after `client_version` included. A login shorter than the 86 bytes up to
the end of `client_version` is not a user login.

One description of the packet calls the 2 bytes after the timezone unused,
and another makes them the upper half of a 32-bit timezone, which a zone
fills with its sign bits, `0x0000` or `0xFFFF`. Either way the timezone
stays in the 16 bits before them. A zone sets the marker only for a login
whose token passed, and never forwards `54 5a` there in any other login,
whatever a client sends: where those 2 bytes would hold `54 5a`, it sends
the timezone's sign bits instead, so no other login carries the marker.

When the biller lets a trusted login in, the zone:

- does not treat it as a login with a verified password: it puts the
  player in no staff group, and gives nothing else that a zone gives only
  for a password it checked;
- records or updates no stored or cached password for the name, and keeps
  no record that an empty password worked. A zone that caches logins so it
  can let players in while its biller is unreachable caches nothing for a
  trusted login, so an empty password never works for that name later.

A biller that implements trusted logins:

1. honours the marker only from a zone on its own list of **trusted
   zones**, which is empty unless its operator names zones in it. A
   trusted zone is identified only by a secret that it alone holds: the
   zone password it gives when it connects to the biller. Never by a name,
   address, id or anything else the zone says about itself. A zone that
   connects with no password, or with a password that another zone also
   uses, is not trusted;
2. from a zone that is not trusted, handles the login as what it looks
   like, a login with an empty password: refused, unless the biller would
   let that name in with any password (a guest name, say), which gives the
   zone nothing that a player who typed any password would not get;
3. for a trusted zone, lets the login go on in place of the password check
   and nothing else: its bans, locks, lockouts and limits apply as to any
   login, and it creates no account for a name it does not know;
4. never counts a trusted login as a login with a verified password, and
   issues nothing because of it that the player could log in with later:
   no password, one-time pass or other credential.

A biller that does not implement trusted logins sees a login with an empty
password and `make_new` 0. It refuses it unless it would accept an empty
password for that name, including by registering the name on the spot
whatever `make_new` says. When it refuses, the token login fails as a wrong
password would, and the zone answers the player as [A refusal is a wrong
password](#checking-a-token) says. When it accepts, the player is in
without the biller having trusted anything: that is why trusted logins are
off until the zone's operator turns them on for a biller that implements
them.

## Staff levels and scopes

Since 0.28.0. A zone's staff have the four levels of the classic game
servers, lowest first:

| Level | Who |
|---|---|
| `default` | Every player. |
| `mod` | Moderators: they look after play. |
| `smod` | Super moderators: they look after content as well. |
| `sysop` | The zone's operators. |

A zone ranks each of its groups at one of these levels: its built-in groups
as named (a group above `sysop`, such as ASSS's `god`, ranks as `sysop`),
`arenaowner` as `smod` and `arenacomod` as `mod`, whatever their
definitions say, and any group of its own where its operator puts it,
`default` when they say nothing. A zone may add groups of its own (in
ASSS-style servers, groups such as event referees); this page builds in
none. A rank only picks the group a player is reported in (below): ranking
`arenaowner` as `smod` gives an owner no power in the game beyond what the
group's definition says, and no rank over other players, such as the right
to set their groups.

### Scopes

A player's group is either:

- **zone-wide**: the group the zone's staff list gives them for every arena
  (in ASSS-style servers, `staff.conf`'s `[(global)]`), or `default`; or
- **arena-scoped**: a group that counts only for checks that name one
  arena. It comes from the staff list's entry for that arena (in ASSS-style
  servers, `staff.conf`'s `[<arena>]`, written by `?setgroup`) or from a
  [record](#records): the owner of an `active` record has `arenaowner` there
  and each of its co-mods `arenacomod`.

Since 0.28.1, the staff list's entry for an arena is the one for its
**base name**, the name without its trailing digits, as servers that group
arenas by base name keep it: one entry for `duel` covers `duel`, `duel2`
and every other numbered copy, and an entry under a copy's own name, such
as `duel2`, never counts. A public arena's name is all digits (`0`, `1`,
…), so its base name would be empty: every public arena takes the entry
for the zone's public arenas instead (`[(public)]` in ASSS-style servers).
A record counts over the link only in the arena it names, as before.

**The higher level wins**, and no group takes away what another gives:

- a check that names an arena passes when **any** of the player's groups
  that count there has the capability (their zone-wide group, the staff
  list's group for that arena, or the group a record gives them there), or
  a [record grant](#record-grants) gives it; a check that names none uses
  the zone-wide group. So a zone's sysop who owns an arena keeps every
  sysop capability in it, an owner whom the staff list makes a `mod` there
  keeps their record's rights, and staff the staff list names for one arena
  have their group's capabilities there whatever their zone-wide group is;
- a player's **effective group** in an arena, the one
  [`my_rights`](#my_rights) reports with its level, is the highest-ranked
  of those groups: the zone-wide group when it ranks at least as high as
  the others, else the staff list's group when it ranks at least as high as
  the record's, else the record's.

`zonelink_zone`, `zonelink_link`, `zonelink_features` and
`zonelink_arenas` are **zone-wide only**: they count only in the zone-wide
group, never from an arena group, whatever the arena group's definition
says.

Before 0.28.0 a staff list group for an arena replaced the zone-wide group
there, so it could take a capability away in that arena; since then it only
adds.

### Record grants

Whatever its group's definition says, a record gives, in its arena only:

- its **owner** the `smod` arena capabilities below, so an owner counts as
  an arena-scoped `smod`. In a state other than `active` the owner keeps
  them only to reach each op's own check of the record's state (so an owner
  write on a `suspended` arena is `wrong_state`, not `forbidden`), and they
  never allow the [read ops](#authorizing-a-request) or the [bot
  ops](#bots) then;
- each of its **co-mods**, while it is `active`, the `mod` arena
  capabilities, so a co-mod counts as an arena-scoped `mod`.

A record grant is never a zone-wide capability, and never allows anything
in another arena.

### Capabilities

Each "who may" rule of this page is one capability, checked in the scope of
the arena the op names:

| Capability | Level | What it allows over the link |
|---|---|---|
| `arena_settings` | `mod` | [`set_arena_settings`](#set_arena_settings), [`set_arena_feature_settings`](#set_arena_feature_settings), since 0.29.0 [`set_arena_feature_graphics`](#set_arena_feature_graphics), since 0.41.0 [`arena_zone_packs`](#arena_zone_packs) and [`set_arena_zone_pack`](#set_arena_zone_pack), [`arena_content`](#arena_content), reading the arena's scripts ([`list_arena_scripts`](#list_arena_scripts), [`get_arena_script`](#get_arena_script), [`arena_script_log`](#arena_script_log)), since 0.32.0 the [timer ops](#owner-timers), and the read ops for the arena. |
| `arena_bots` | `mod` | [`list_bots`](#list_bots), [`set_bots`](#set_bots). |
| `arena_controls` | `mod` | [`arena_controls`](#arena_controls), [`restart_arena`](#restart_arena), [`cancel_restart`](#cancel_restart), [`set_arena_messages`](#set_arena_messages). |
| `arena_upload` | `smod` | [`set_arena_map`](#set_arena_map), [`add_arena_file`](#add_arena_file), [`remove_arena_file`](#remove_arena_file), [`set_arena_pack`](#set_arena_pack), [`set_arena_npc_pack`](#set_arena_npc_pack). |
| `arena_features` | `smod` | [`install_arena_feature`](#install_arena_feature), [`remove_arena_feature`](#remove_arena_feature). |
| `arena_privacy` | `smod` | [`set_arena_privacy`](#set_arena_privacy). |
| `arena_comods` | `smod` | [`add_arena_comod`](#add_arena_comod), [`remove_arena_comod`](#remove_arena_comod). |
| `arena_scripts` | `smod` | [`set_arena_script`](#set_arena_script), [`remove_arena_script`](#remove_arena_script), [`set_arena_script_enabled`](#set_arena_script_enabled), [`wipe_arena_script_data`](#wipe_arena_script_data). |
| `zonelink_arenas` | `sysop`, zone-wide only | The [staff ops](#who-may-use-the-arena-ops): approving, declining, suspending, archiving, reviving, transferring, adopting and creating arenas, and players' limits; and, as before 0.28.0, the owner ops in every arena (the "also" column of [Who may use each op](#who-may-use-each-op)); and, since 0.43.0, the read ops for every arena. |
| `zonelink_features` | `sysop`, zone-wide only | The [feature ops](#who-may-change-features), and with them zone-wide features and the zone's own Lua modules. |
| `zonelink_zone` | zone-wide only | The read ops for every arena. |
| `zonelink_arena` | any | The read ops for the arena. |
| `zonelink_link` | zone-wide only | Linking the zone, in the game (not an op). |

The eight `arena_` capabilities are the **arena capabilities**; the first
three are the `mod` ones, all eight the `smod` ones. A capability's level
is the lowest built-in group that SHOULD have it; a zone's group
definitions decide, and a zone SHOULD give them as follows (in ASSS-style
servers, in `groupdef.conf`, each group having those of the groups below
it):

| Group | Arena capabilities |
|---|---|
| `mod`, `arenacomod` | `arena_settings`, `arena_bots`, `arena_controls` |
| `smod`, `arenaowner` | the `mod` ones and `arena_upload`, `arena_features`, `arena_privacy`, `arena_comods`, `arena_scripts` |
| `sysop` | the `smod` ones, `zonelink_arenas` and `zonelink_features` |

A zone MUST NOT give `zonelink_arenas` or `zonelink_features` to
`arenaowner` or `arenacomod`, and SHOULD NOT give them below `sysop`.
Other powers a zone's groups have in the game (grants, security, pack
settings, NPCs, bans and the wallet at `smod`; matchmaking at `mod`) are
the zone's own and are not link capabilities.

So a zone-wide `smod` may change any arena's content, owned or not, and a
zone-wide `mod` any arena's settings, bots and controls, while approving,
transferring and the zone's own features stay with sysops. A staff list
entry for one arena gives the same powers in that arena only.

### Who may use each op

Every op that names an arena is allowed when its capability holds in that
arena's scope, through any of the player's groups that count there or a
record grant ([Scopes](#scopes)), or when the
"also" column allows it, and then only within the operator's switches. A
switch binds everyone it names, staff included, as each op's section says.

| Op | Capability | Also | Switches |
|---|---|---|---|
| `get_settings`, `get_map`, `list_files` | `arena_settings` (a record grant only while `active`) | `zonelink_zone` zone-wide, `zonelink_arena`, and since 0.43.0 `zonelink_arenas` | |
| `arena_content`, `list_arena_scripts`, `get_arena_script`, `arena_script_log` | `arena_settings` | `zonelink_arenas` | |
| `set_arena_settings` | `arena_settings` | `zonelink_arenas` | `OwnerWrites` `settings`; `OwnerSettings` |
| `get_arena_timers` (since 0.32.0) | `arena_settings` | `zonelink_arenas` | |
| `set_arena_timers` (since 0.32.0) | `arena_settings` | `zonelink_arenas` | `OwnerWrites` `timers` |
| `set_arena_map`, `add_arena_file`, `remove_arena_file`, `set_arena_pack`, `set_arena_npc_pack` | `arena_upload` | `zonelink_arenas` | `OwnerWrites` `map`, `files`, `pack`, `npcs` |
| `set_arena_script`, `remove_arena_script`, `set_arena_script_enabled`, `wipe_arena_script_data` | `arena_scripts` | `zonelink_arenas` | [owner scripts on](#script-policy), for adding, changing and enabling only |
| `install_arena_feature` | `arena_features` | `zonelink_features` | `OwnerMay` `listed` and `OwnerList` |
| `set_arena_feature_settings`, `set_arena_feature_graphics` | `arena_settings` | `zonelink_features` | `OwnerMay` `listed` and `OwnerList` |
| `arena_zone_packs` (since 0.41.0) | `arena_settings` | `zonelink_arenas`, `zonelink_features` | |
| `set_arena_zone_pack` (since 0.41.0) | `arena_settings` | `zonelink_arenas`, `zonelink_features` | `OwnerWrites` `look` |
| `remove_arena_feature` | `arena_features` | `zonelink_arenas`, `zonelink_features` | |
| `arena_controls` | `arena_controls` | `zonelink_arenas` | |
| `restart_arena`, `cancel_restart`, `set_arena_messages` | `arena_controls` | `zonelink_arenas` | `OwnerControls` `restart`, `messages` |
| `set_arena_privacy` | `arena_privacy` | `zonelink_arenas` | `OwnerControls` `privacy` |
| `list_bots` | `arena_bots` (a record grant only while `active`) | `zonelink_arenas` | |
| `set_bots` | `arena_bots` (a record grant only while `active`) | `zonelink_arenas` | `OwnerWrites` `bots`, unless the zone-wide group has `arena_bots` or `zonelink_arenas` |
| `add_arena_comod` | `arena_comods` | `zonelink_arenas` | |
| `remove_arena_comod` | `arena_comods` | `zonelink_arenas`; the player it names, themselves | |
| `revive_arena` | | `zonelink_arenas`; the owner of an `archived` record | |
| `archive_arena` (since 0.40.0) | | `zonelink_arenas`; the owner of the record | `OwnerControls` `discard`, for the owner only |
| the other [staff ops](#who-may-use-the-arena-ops) | | `zonelink_arenas` | |

`zonelink_arenas` and `zonelink_features` in the "also" column count only
zone-wide, as always: a 0.27 zone's sysops keep exactly the rights they
had, whether or not their group has the arena capabilities, and since
0.43.0 `zonelink_arenas` gives them the read ops too. The [feature
ops](#who-may-change-features) need `zonelink_features` zone-wide, as
before, and `request_arena`, `arena_status`, `list_my_arenas`,
`arena_log`, `my_rights` and the read ops that name no arena need only a
binding. Anyone else is `forbidden`, at step 7 of [Authorizing a
request](#authorizing-a-request). A [zone arena](#zone-arenas) has no
record, so only the player's groups and the "also" column count there.
For `arena_zone_packs` and `set_arena_zone_pack`, `zonelink_arenas` in
the "also" column does not count on a zone arena ([Zone
arenas](#zone-arenas)).

Since 0.43.0 `zonelink_arenas` also allows the read ops that name an arena,
`get_settings`, `get_map` and `list_files`, in every arena, and so counts
for [`list_arenas`](#list_arenas)' `may_edit`. Staff who may write an
arena may read it: they may replace its map, settings and files, so a site
that lets them do that needs to show them what is there now. Before 0.43.0
staff whose groups had `zonelink_arenas` and none of the read rights could
change an arena they could not read, and saw `may_edit` false on it.

### Showing staff levels

Since 0.37.0. A zone may show its staff to players whose extension clients
ask for it ([`STAFF_LEVELS`](extension-packet.md#staff_levels-s2c-0x1f)),
and such a client marks them in its player list: `M` for a mod, `S` for an
smod and `Z` for a sysop. It is off unless the zone's operator turns it on,
since otherwise a zone tells no ordinary player who its staff are (as
[commands](commands.md) keeps the staff commands from doing). The operator
sets it in section `[Staff]`:

| Key | Default | Meaning |
|---|---|---|
| `ShowLevels` | `none` | The lowest level shown: `none`, `mod`, `smod` or `sysop`. `none` shows nobody; `smod`, say, shows smods and sysops. |

A value that is not one of the four, compared without regard to case, is
`none`, and the zone tells its operator.

**The level shown is the player's zone-wide level**: the level of their
zone-wide group ([Scopes](#scopes)), `default` when they have none. A sysop
is a sysop in every arena. A group that counts in one arena only (the staff
list's entry for that arena, or `arenaowner` and `arenacomod` from a
record) never shows, not even in that arena: an arena's owner and co-mods
have powers there, but they are not the zone's staff. A level below
`ShowLevels` is sent as none (0), so a zone that shows only its sysops says
nothing of its mods.

When a player's shown level changes, because their zone-wide group changes
or `ShowLevels` does, the zone sends it again to every player in the same
arena who was granted `staff_levels`, as `STAFF_LEVELS` says. When
`ShowLevels` becomes `none`, the zone instead sends each granted player in
every arena one last full list with no entry, so that no tag stays, and
then sends nothing more until it shows staff levels again. The harness
op `shown_level` is the level a zone sends.

## Authorizing a request

The zone checks every `req` in this order and answers with the first error that
applies:

1. **`unknown_op`:** the zone does not implement `op`.
2. **`scope_denied`:** `op` belongs to a scope the zone does not allow.
3. **`unknown_binding`:** the zone has no binding with that id.
4. **`bad_request`:** `args` are missing or wrong for the op.
5. **`not_found`:** the arena the op names does not exist. For the [arena
   ops](#arena-ownership), the owner writes, the [owner feature
   ops](#owner-features) and `arena_content` included,
   the arena the op names has no [record](#records), except that since
   0.25.0 the owner writes, `arena_content`, the owner feature ops and the
   control ops, since 0.27.0 the [script ops](#owner-scripts), since
   0.32.0 the [timer ops](#owner-timers), and since 0.41.0
   [`arena_zone_packs`](#arena_zone_packs) and
   [`set_arena_zone_pack`](#set_arena_zone_pack), also take a [zone
   arena](#zone-arenas), an arena that exists
   with no record: for those, `not_found` means the arena neither has a
   record nor exists; `request_arena` and,
   since 0.21.0, [`create_arena`](#create_arena) name a new arena and skip
   this step. The [bot ops](#bots) and, since 0.20.0,
   [`adopt_arena`](#adopt_arena) need the arena to exist, not a record.
6. **`bad_request`:** for feature ops, `pack_required` with an arena that is
   [public](#arguments).
7. **`forbidden`:** the binding's player may not do this (below).
8. **`busy`:** the zone already has 8 requests from this connection in
   progress, or the op [changes features](#feature-operations) (an [owner
   feature op](#owner-features) included) and another op that changes
   features is in progress in the zone, from any connection. Since 0.30.0
   a [dry run](#feature-settings-dry-run) of `set_arena_feature_settings`
   and, since 0.41.0, one of [`set_arena_zone_pack`](#set_arena_zone_pack)
   is refused `busy` as the op is; it changes nothing, so it is never the
   feature op in progress that makes another `busy`.
9. For feature ops: `blocked`, when the op changes features and the zone
   is [blocked](#rollback) after a failed rollback; then the state the op
   needs: `not_installed`, `already_installed`, `not_newer`, `not_placed`,
   `in_use`, since 0.23.0 `no_such_pack` (each op says which). For arena ops: the state the op needs:
   `name_refused`, `name_taken`, `limit_reached`, `wrong_state`,
   `unknown_player`, `occupied` (each op says which, in its order). For owner
   writes: as [Carrying out a write](#carrying-out-a-write) says; for owner
   feature ops, as [Owner features](#owner-features) says; for the script
   ops, as [Owner scripts](#owner-scripts) says; for `set_bots`,
   as [its section](#set_bots) says; for the control ops, as [Carrying out
   a control op](#carrying-out-a-control-op) says.

The player of a binding may use a read op that names an arena when their group has
`zonelink_zone` globally, or when their group **in that arena** has
`zonelink_arena` or, since 0.28.0, `arena_settings`, or, since 0.43.0, when
their **global** group has `zonelink_arenas`. Before 0.28.0 a player's
group in an arena was the one the zone's staff list gives that name for that
arena, or else their global group; since 0.28.0 a capability holds in an
arena when any of their groups that count there has it ([Scopes](#scopes)),
so a group for one arena adds to the global group and never takes away. Read ops that name no arena need only a binding. The rules for every op
are in [Who may use each op](#who-may-use-each-op). [Feature ops](#who-may-change-features) have their own rule,
which ignores arena groups, whether or not the op names an arena, and so do
the [arena ops](#who-may-use-the-arena-ops).

The zone looks the name up when the request arrives; nothing about rights is
remembered from earlier. Removing someone from a staff group takes effect on
their next request.

`zonelink_zone`, `zonelink_arena`, `zonelink_link`, `zonelink_features` and
`zonelink_arenas`, and since 0.28.0 the eight [arena
capabilities](#capabilities), are ordinary capabilities: a zone grants them
in its group definitions like any other.

### Who may change features

Feature ops are in scope `features`. A zone that does not list `features` in
its scopes refuses every one of them with `scope_denied`, so a zone linked for
reading can never be changed through the link. The scope is off unless the
zone's operator switches it on (in ASSS-style servers, `[ZoneLink] Scopes =
read, features`).

The player of a binding may use a feature op when their **global** group has
`zonelink_features`, a [zone-wide-only](#scopes) `sysop` capability. A zone SHOULD give it only to sysops, and MUST NOT give
it to any group by default except the sysop group. The read-only feature ops,
`list_features`, `feature_log` and since 0.23.0 `list_zone_packs`, are also allowed when the player's
**global** group has `zonelink_zone`. A group's capabilities in one arena
(`zonelink_arena`, and `zonelink_zone` or `zonelink_features` given in an
arena, included) never allow a feature op: a feature puts code on the zone's
server, whatever arenas it runs in.

`[Features] OwnerMay` names what the owners of [owned
arenas](#arena-ownership) may do with features. This version defines two
values:

- **`none`**, the default: nothing.
- **`listed`** (since 0.3.0): owners may have the features on the zone's
  list, in their own arena only. The list is `[Features] OwnerList`, a
  comma-separated list of feature ids, empty by default; an entry that is
  not a feature id is ignored, and the zone tells its operator. Since 0.5.0
  an owner installs, configures and removes them only through the [owner
  feature ops](#owner-features), and only those whose bundle has an
  [`[owner]`](feature-bundle.md#owner) table.

Since 0.18.0, `[Features] OwnerLookText`, `on` by default, says whether
owners may set a pack's `text` [look settings](#look-settings) that a
bundle's `[owner]` names: with `off`, the zone treats such a key as one
`[owner]` does not name (`not_owner`). Any other value is `on`, and the zone
tells its operator. Staff are not affected. Since 0.24.0
[`zone_info`](#zone_info) reports it in its `arenas` as `owner_look_text`,
`"on"` or `"off"` as the zone reads it, so a site can tell before it offers
the control; a site that sees no such member (a zone before 0.24.0) treats it
as `"on"`.

`any` is reserved for a later version, and a zone implementing this version
treats it as `none`. A zone that finds any other value also treats it as
`none` and tells its operator.

Since 0.5.0, owning an arena never allows a feature op. A feature op from a
player whose global group does not allow it is `forbidden`, except that
when `OwnerMay` is `listed` and the player owns a record that is `active`,
the zone answers **`owner_route_removed`** instead, at the same step. A
site written for 0.3 or 0.4, which sent an owner's feature requests here,
can then tell them to use the owner feature ops. Arena group capabilities
still never allow a feature op.

## Operations

The five operations below, and since 0.28.0 [`my_rights`](#my_rights), are in scope `read`; the
[feature operations](#feature-operations) are in scope `features`, and the
[arena operations](#arena-ownership) in scope `arenas`. An **arena name**
argument is a string of 1–15 characters from `A`–`Z`, `a`–`z`, `0`–`9` and,
since 0.3.0, `-`, compared without regard to case and written in results in
lower case. Anything else is `bad_request`, so an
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

Since 0.7.0 the result may also have `play_url`, in any scope: where a player
plays in the zone from a web page, so a site can link a player straight into
one of its arenas. The zone sets it from `[ZoneLink] PlayUrl` (in ASSS-style
servers), which has no default; without it, or when it breaks the rules
below, the zone leaves `play_url` out, and in the second case tells its
operator. A valid `play_url` is a string that:

- is 9 to 512 bytes long, each byte from `0x21` to `0x7E` (printable ASCII, no
  space: anything else already percent-encoded);
- starts with `https://`, in lower case;
- has an authority, the part after `https://` up to the first `/`, `?` or the
  end, that is a host of 1–253 of `a`–`z`, `A`–`Z`, `0`–`9`, `.` and `-`,
  optionally followed by `:` and a port from 1 to 65535 without leading zeros
  (so no `@` and no credentials);
- has no `#` (no fragment).

A site MUST check `play_url` by these rules and ignore one that breaks them,
as if the zone had sent none; it is never a reason to refuse the rest of the
result. The link into an arena is `play_url`, then `?arena=` (or `&arena=`
when `play_url` already has a `?`), then the arena's name with every byte of
its UTF-8 percent-encoded as `%XX`, in upper-case hex, except `A`–`Z`,
`a`–`z`, `0`–`9`, `-`, `.`, `_` and `~`. The harness op `join_link` is this
check and this link. The page at `play_url` decides what a link does; a zone
that has no web client leaves `play_url` out.

When the zone allows the scope `features`, the result also has what a site
needs to [resolve](feature-bundle.md#resolving-against-a-zone) a catalogue's
bundles against the zone before it offers them:

| Member | Meaning |
|---|---|
| `server_api` | The version of the [Lua server module API](lua-server-api.md) the zone implements, `major.minor.patch` (no leading zeros, each part at most 65535). |
| `capabilities` | Each native capability the zone has: name → version. A name is 1–32 of `a`–`z`, `0`–`9`, `_` and `-`, as in a [capability requirement](feature-bundle.md#capability-requirements); a version is a whole number from 1 to 65535. |
| `modules` | Every module the zone runs, in any arena: module id → the id of the installed feature whose module it is, or `null` for a module of the zone's own. A module id is as in the [module manifest](lua-server-api.md#module-manifest); a feature id as in [feature.toml](feature-bundle.md#manifest-fields). |

These are the `zone` input of feature-bundle's `resolve`, with `features`
from `list_features`. A zone without the scope `features` leaves all three
out.

A site reads them as `zone_facts` does: all three present and valid, or none.
A site MUST NOT guess what a zone can run: a zone that leaves them out (one
that knows only 0.2.0, say), or sends them partly or malformed, is one that
does not report it, and a catalogue says so rather than mark bundles
runnable or not. The zone still resolves every bundle itself when it is
installed.

When the zone allows the scope `arenas`, the result also has `arenas`, the
zone's [arena policy](#policy) as a site shows it to players:

| Member | Meaning |
|---|---|
| `mode` | `"auto"` or `"approve"`. |
| `per_player`, `per_day`, `archive_after_days` | As in the policy. |
| `templates` | The template names, the default first. |
| `owner_may` | `"none"` or `"listed"`: what [`OwnerMay`](#who-may-change-features) is in effect. |
| `owner_list` | With `"listed"`, the ids on `OwnerList` in byte order; otherwise `[]`. |
| `owner_look_text` | Since 0.24.0. `"on"` or `"off"`: what [`OwnerLookText`](#who-may-change-features) is in effect. |
| `owner_writes` | Since 0.4.0. The kinds of [owner write](#owner-policy) the zone allows, each once, in the order `settings`, `map`, `files`, `pack`, `bots`, `npcs`, `scripts`, `timers`, `look`. |
| `owner_settings` | Since 0.4.0. The owner settings, in `OwnerSettings` order, each `{"section", "key", "type"}` as [`arena_content`](#arena_content) gives them, with `label`, `help` and `group` since 0.14.0 when the operator [sets them](#owner-setting-text). With `all`, only the typed entries. |
| `owner_settings_all` | Since 0.27.0. `true` when `OwnerSettings` begins with `all` ([Every setting](#every-setting)), else `false`. |
| `owner_scripts` | Since 0.27.0. `"on"` when [owner scripts are on](#script-policy) (`OwnerScripts` `on` and `scripts` on `OwnerWrites`), else `"off"`. |
| `script_store_max_bytes` | Since 0.27.0. `ScriptStoreMaxBytes`. |
| `writes_per_minute`, `map_max_bytes`, `files_max`, `file_max_bytes` | Since 0.4.0. As in the owner policy. |
| `features_max` | Since 0.5.0. As in the owner policy. |
| `comods_max` | Since 0.10.0. `CoModsMax`, as in the policy. |
| `timers_max` | Since 0.32.0. `TimersMax`, as in the owner policy. |
| `owner_controls` | Since 0.16.0. The kinds of [arena control](#control-policy) the zone allows, each once, in the order `privacy`, `restart`, `messages`, and since 0.40.0 `discard`. |
| `invites_max`, `messages_max`, `message_min_secs`, `restarts_per_hour` | Since 0.16.0. As in the [control policy](#control-policy). |
| `sources` | Since 0.4.0. The origins of `[Arenas] Sources` that the zone uses, in order, each as `https://` and the host, with `:` and the port unless it is 443. |

### `list_arenas`

No arguments. Result `{"arenas": [...]}`, sorted by name, each:

| Member | Meaning |
|---|---|
| `name` | The arena's name, lower case. |
| `live` | Whether it is running now. |
| `players` | Players in it now (0 when not live). |
| `may_edit` | Whether this binding may use the read ops that name it ([Authorizing a request](#authorizing-a-request)); since 0.43.0 that includes staff whose global group has `zonelink_arenas` ([Who may use each op](#who-may-use-each-op)). |
| `map` | `{"name", "size", "sha256"}` of its map file, or `null` when it has none. |
| `record` | Since 0.25.0. Whether the arena has a [record](#records) that is not `declined`: `false` for a [zone arena](#zone-arenas), such as a public arena or one from the zone's own configuration, so a site can show it as the zone's rather than an owner's. A site that sees no such member (a zone before 0.25.0) does not know. |

Since 0.16.0 an arena that is `hidden` or `invite` is listed only to the
players its [privacy](#controls) says.

Arenas whose names a zone keeps for templates and defaults (in ASSS-style
servers, folders whose names start with `(`) are not listed.

### `get_settings`

Arguments `{"arena": <arena name>}`. Result `{"arena": <name>, "settings": [...]}`:
every setting the arena's configuration holds, after its includes, as
`{"section", "key", "value"}` strings, sorted by section and then by key, each
compared in lower case. **Denied settings** are left out: every key in section
`Modules`, and `Map`, `LevelFiles`, `ScoreGroup` and `NeedCap` in section
`General`, and since 0.27.0 every key whose name holds `password`, `passwd`,
`secret` or `token`, in any section (section and key compared without regard
to case). A zone MAY leave out more, never fewer.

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

### `my_rights`

Since 0.28.0. No arguments. What the binding's player may do in the zone,
by the [staff levels and scopes](#staff-levels-and-scopes) as the zone
decides them at this request, so a site shows each player the tools they
have and keeps no copy of anyone's rights. It changes nothing, and a site
asks again rather than remember the answer: a later request is checked
afresh whatever this one said. Result:

| Member | Meaning |
|---|---|
| `zone` | `{"group", "level", "capabilities"}`: the player's zone-wide group, its [level](#staff-levels-and-scopes), and the [capabilities](#capabilities) of this page that it has, in byte order. |
| `arenas` | One entry for each arena where the player has an arena group or owns a record that is not `declined`, sorted by name. |

Each entry of `arenas` is:

| Member | Meaning |
|---|---|
| `arena` | The arena's name, in lower case. For an arena the staff list has an entry for, the base name that entry covers ([Scopes](#scopes)), `(public)` for the public arenas. |
| `group` | The player's [effective group](#scopes) there, the highest-ranked of their groups. |
| `level` | Its level. |
| `from` | Where that group comes from: `"zone"` (the zone-wide group, which outranks the arena group), `"staff"` (the staff list's entry for the arena), `"owner"` or `"comod"` (a record). |
| `record` | The state of the arena's record when the player owns it or is one of its co-mods, else `null`. |
| `staff` | Since 0.34.0. The staff list's line for the player for this arena on its own, the entry for its base name ([Scopes](#scopes)), or `null` when there is none: `{"group", "level", "capabilities"}`, the line's group, its level, and the capabilities of this page that the group gives in an arena, in byte order. The zone-wide-only capabilities are never among them, since they count only in the zone-wide group, and neither are the zone-wide group's or a record's. |
| `capabilities` | Every capability of this page that holds for an op naming this arena: the zone-wide-only ones the zone-wide group has, the others that any of the player's groups that count there has (the zone-wide group, the staff list's group for the arena, a record's group), and the [record grants](#record-grants) of an `active` record; in byte order. |

Only this page's capability names are listed, never a group's other
powers, and a zone lists no arena where the player has neither an arena
group nor such a record (their zone-wide group holds there). A site reads
[Who may use each op](#who-may-use-each-op) with the answer to tell which
ops to offer, and still lets the zone decide each request: a
capability in `my_rights` does not make an op succeed, since the
operator's switches and the op's own checks still apply. The owner of a
record that is not `active` has no record grant listed, yet still reaches
the ops whose own checks take such a record: `arena_content`,
`arena_controls`, the owner writes and control ops (which answer
`wrong_state`), `remove_arena_comod`, and `revive_arena` on an `archived`
record. A site offers those by the entry's `record`.

An entry's `group`, `from` and `capabilities` merge every group that counts
in the arena it names, a record's included, while a staff list line also
covers the arena's numbered copies, where a record does not count. So since
0.34.0 an entry also gives its staff line on its own, in `staff`: in a
numbered copy that has no entry of its own, the capabilities that hold are
exactly `zone`'s `capabilities` together with that `staff`'s, and with
`staff` `null` only `zone`'s. A site no longer guesses them from an entry
whose `from` is `"staff"` (its capabilities may include a record's grants),
nor misses a staff line under an entry whose `from` is `"owner"` or
`"comod"`.

## Feature operations

Since 0.2.0. Seven operations work on features. `install_feature`,
`update_feature`, `configure_feature` (without `preview`) and
`remove_feature` **change features**; the others change nothing. Since
0.23.0 two more, in the same scope, work on the [zone's own
packs](#zone-packs), and `configure_zone_pack` (without `preview`) changes
features too.

The zone does every step itself: the site names a bundle and its hash, and
the zone fetches it, checks it and applies it. The site never writes a file
in the zone.

### Arguments

The feature ops use these arguments. Anything else that is wrong is
`bad_request`.

| Argument | Rule |
|---|---|
| `id` | A feature id, as `id` in [feature.toml](feature-bundle.md#manifest-fields). |
| `version` | A version, `major.minor.patch`, as in feature.toml. |
| `url` | A string of at most 2048 characters: the bundle's address. |
| `sha256` | 64 lower-case hex digits: the SHA-256 of the bundle archive. |
| `signature` | The text of the bundle's [signature file](feature-bundle.md#signature-file), at most 512 characters. |
| `scope` | `"zone"` (every arena) or `"arena"` (the arenas in `arenas`). |
| `arenas` | With scope `"arena"`, 1–64 [arena names](#operations), no repeats; otherwise absent. |
| `settings` | An object of setting key → text, at most 128 keys, each value at most 1024 characters. Two keys that differ only in case are `bad_request`. In `configure_feature` and `update_feature` a value may also be `null`: remove that key. |
| `pack_required` | Boolean, default `false`: whether the bundle's pack is listed as Required rather than Optional. |
| `target` | `"zone"` or an arena name: whose settings `configure_feature` changes. |
| `preview` | Boolean, default `false`. |
| `delete_data` | Boolean, default `false`. |
| `confirm` | A string; with `delete_data` it MUST equal `id`. |
| `arena` | An arena name. |

A named arena that does not exist is `not_found`. `pack_required` is allowed
only with scope `"arena"` (`bad_request`), and only when none of those arenas
is public (in ASSS-style servers, an arena whose name is all digits): that
last check comes after `not_found`, and is also `bad_request`. A link never makes a public arena require a pack: the pack
format asks public arenas to [leave Required
empty](pack-format.md#zone-declaration), and an automated install keeps to
that.

### Sources

The zone fetches bundles only from the origins in its configuration,
`[Features] Sources`: a comma-separated list of origins, each `https://`
followed by a host name and optionally `:` and a port. The default is the
Foundation site, `https://subspacefoundation.com`.

A URL's **origin** is `https://`, its host and its port, where:

- the URL is absolute and its scheme is `https`;
- it has no user name or password (no `@` before the host);
- the host is a DNS name, not an IP address in any form, and does not end
  in `.`;
- the host is compared after IDNA processing
  ([UTS #46](https://www.unicode.org/reports/tr46/), non-transitional, to
  A-labels) and in lower case, so `Bücher.example` and
  `xn--bcher-kva.example` are the same host;
- port 443 is left out, written or not.

The same rules apply to the entries of `Sources`; an entry that breaks them
is ignored, and the zone tells its operator.

- A `url` without an origin, or whose origin is not on the list, is
  `source_denied`. The zone sends nothing to it.
- The zone validates the server's TLS certificate against the system's
  trusted roots, for the host name, and fails on any certificate error
  (`fetch_failed`). It never offers an option to skip validation.
- The zone follows at most 5 redirects, and only to origins on the list;
  any other redirect is `fetch_failed`.
- A response that is not status 200, does not arrive within 60 seconds, or
  is longer than 8 MiB (the [bundle limit](feature-bundle.md#limits)) is
  `fetch_failed`. The zone stops reading at 8 MiB.
- An archive whose SHA-256 is not `sha256` is `hash_mismatch`, and nothing
  in it is read.
- The zone keeps the bytes it fetched, hashed and verified in memory or in a
  file only its own user can write, and checks, unpacks and installs exactly
  those bytes. It never fetches the bundle a second time, and never reads it
  again from a path another user or process could write.

### Signatures and keys

A zone installs only bundles signed by a publisher it trusts. It pins the
publishers' Ed25519 public keys in `[Features] Keys`, a comma-separated list
of 64-digit hex keys, in upper or lower case (a zone compares them in lower
case, as the signature file writes them). The default is the Foundation's
release key, which the server ships in its default configuration; a zone's
operator may add keys or replace the list. An entry that is not 64 hex
digits is ignored, and the zone tells its operator.

After the hash, still in `fetching`, the zone [verifies](feature-bundle.md#verifying)
`signature` against those keys before it reads anything in the archive. Any
problem is `signature_rejected`, with the feature bundle code in `check`.

So a site that has been broken into can offer only bundles that a trusted
publisher signed, fetched from the zone's own sources; it cannot build a
bundle and have a zone install it, whichever sysop's binding it uses.

### Stages

`install_feature` and `update_feature` go through four stages, sending
[`progress`](#progress-z2s) as each begins. `check_feature` runs the first
two and stops. Each problem stops the op at once.

1. **`fetching`**: [Sources](#sources): `source_denied`, `fetch_failed`,
   `hash_mismatch`; then [the signature](#signatures-and-keys):
   `signature_rejected`.
2. **`checking`**, changing nothing:
   1. the bundle's [checks](feature-bundle.md#checking-a-bundle):
      `invalid_bundle`;
   2. its `id` and `version` equal the request's: `bundle_mismatch`;
   3. since 0.8.0, its pack, if it has one, has a `pack_id` that does not
      start with `owner.`, which [owner packs](#owner-pack-ids) keep for
      themselves; and since 0.17.0, the zone's own pack list does not list
      that `pack_id` at another version ([One pack per id](#one-pack-per-id)):
      `pack_conflict`;
   4. it [resolves](feature-bundle.md#resolving-against-a-zone) against the
      zone, for the scope asked: `unmet`;
   5. the settings, as [Settings](#settings) says: `bad_settings`;
   6. with a module, for each arena it will run in, its main chunk compiles
      and runs in a **throwaway host**: one with the arena's map and the
      settings it will have, that delivers no events and sends nothing to
      anyone. A compile error, an error in the main chunk or an overrun is
      `load_failed`;
   7. since 0.45.0, each [graphics file](#feature-graphics) the op would
      build holds pictures that add up to at most 7 MiB: `file_too_large`,
      with `arena`.
3. **`installing`**: the [config transaction](#applying).
4. **`starting`**: the module reloads in every target arena that is running,
   and the zone waits until each reports that it is running, for at most 10
   seconds. A load error, or no answer in 10 seconds, is `start_failed`,
   and the zone [rolls back](#rollback). Target arenas that are not running
   were loaded in a throwaway host at `checking`, and count as started.

A bundle without a module, such as a [pack-only
bundle](feature-bundle.md#pack-only-bundles), skips 2.6 and has nothing to
start: its `starting` stage ends at once. A bundle without graphics slots
builds no graphics file, so 2.7 never refuses it.

### Settings

`settings` are checked against the module's
[settings schema](lua-server-api.md#settings-schema), as
[Reading settings](lua-server-api.md#reading-settings) reads them, but
stricter: a link refuses what a hand-edited file would only warn about. The
values checked for an arena are the zone's settings for the feature with
that arena's own on top, key by key. Since 0.27.0, for an arena the op
[adds the module to](#applying), that arena's own are only the settings
the op writes: keys its configuration held in the module's section before
are neither checked nor seen by the throwaway load, since the op clears
them. Problems are listed in this order:

1. Each key that the schema does not declare (`unknown`), in byte order,
   with `arena` `null`; for the [owner feature ops](#owner-features), then
   each key that `[owner]` does not name (`not_owner`), the same way.
2. For each arena the feature runs in, in name order, each declared setting
   in manifest order: a value that is there but not valid (`invalid`), or a
   map-bound setting with no valid value and no valid default (`unbound`).
3. Since 0.35.0, for an op that writes the zone's values of a feature with
   scope `"zone"` ([`install_feature`](#install_feature),
   [`update_feature`](#update_feature), and
   [`configure_feature`](#configure_feature) with target `"zone"`), each
   zone value that holds in no arena, because every arena the feature runs
   in sets its own, or it runs in none: a value that is not valid
   (`invalid`, `arena` `null`). Step 2 never reads such a value, but the op
   writes it, so it is checked here, after all of step 2's problems: the
   module's settings in manifest order, then the pack choices in byte order
   of the keys, then the look settings in the order of the pack's
   `[[setting]]`. A value is checked as step 2 checks it, but with no map:
   its text form, its range keys, how many names, tiles or stops it has, a
   region named twice, a `stops` value against its path's zone value, a
   `point` or `path` pack choice, a layout and a look value are all
   checked, and only whether a region name is one the map has is not. No
   value is `unbound` here.

   A `stops` value is checked against the path it names as
   [Reading settings](lua-server-api.md#reading-settings) would read that
   path from the zone's values (said outright in 0.35.1): the path's zone
   value, as the op leaves it, if that is valid without a map; otherwise
   the path's `default`. A path with neither leaves no points to check
   against: the `stops` value is then checked for its text form, its order
   and how many stops it has, and is not `invalid` for numbering points
   of no path.

   Step 3 never runs for `configure_feature` with an arena target, nor for
   the [owner feature ops](#owner-features), which write no zone value: a
   zone value edited by hand that would fail it does not block an op that
   leaves it as it is.

Since 0.34.1 a value that the zone [cannot keep as
given](#configure_zone_pack), one its configuration would give back with
other text once written, is also `invalid`, and is never written altered:
a module setting, a [pack choice](#settings) or a [look
setting](#look-settings), in the feature ops and the [owner feature
ops](#owner-features) alike. Steps 2 and 3 check the values that hold in
each arena, and the zone values that hold in none, those the configuration
already keeps included, so a kept value that the op writes again is
checked as well. As for `configure_zone_pack`, what a zone can keep depends
on how it keeps its configuration, so this has no vector.

A zone that reads its configuration with the spaces around a value ignored,
as [Setting types](lua-server-api.md#setting-types) allows, cannot keep a
value with a space or tab at either end as given: the link refuses such a
value as `invalid` rather than writing it trimmed (said outright in
0.35.0). A value in a file edited by hand is still read with the spaces
ignored.

Any problem is `bad_settings`, and the error object lists all of them, each
`{"arena", "key", "problem"}`, `key` as the request or the schema spells it.
A bundle without a module takes no settings: any key is `unknown`, except
its pack choices.

**Pack choices.** Since 0.9.0. A bundle's [pack
choices](feature-bundle.md#pack-choices) are settings like the module's, in
a bundle with or without a module: a key that names one, without regard to
case, is declared. Each is checked after the module's settings in step 2,
in byte order of the keys, and listed, set and removed as they are. A
`layout` value that is not the id of one of the bundle's pack's
[layouts](pack-format.md#layouts), compared exactly, is `invalid`. Since
0.15.0 a `point` or `path` pack choice (feature-bundle 0.7.0) is checked as
a `point` or `path` setting with the entry's `min` and `max`: a value is
`invalid` when it does not have the text form or has too few or too many
tiles. It names no region, so the arena's map does not change whether it
is valid. Unset, the pack uses its default, or its own place. The zone passes each arena's value to the pack as
[Pack choices in the store](#pack-choices-in-the-store) says.

### Look settings

Since 0.18.0. When a bundle's pack declares a [look](pack-format.md#look),
each of its look settings is a setting of the feature too, in a bundle with
or without a module, named `look.` and its key (`look.team_colors`): a key
that starts with `look.`, without regard to case, and names one of the
pack's look settings is declared, and one that names none is `unknown`. Each
is checked after the pack choices in step 2, in the order of the pack's
`[[setting]]`, and listed, set and removed as the module's settings are.

A value is the setting's [text form](pack-format.md#look-values): a
`per_team` value is its teams' values separated by `;`, a `bool` is `1` or
`0`, an anchor `br` or `br,-16,8`. It is `invalid` when pack-format's
`read_look_value` reads no value from it: it is not in the text form, or
breaks the setting's rules (outside its range, not in its palette, not one
of its choices, not a variant of its set, too long a text). A look setting
is never `unbound`: unset, it takes the zone's value, then the setting's
`default`. The zone keeps the value as it was given, and writes it to the
pack in the form a writer writes ([Look in the store](#look-in-the-store)).

[`list_features`](#list_features) and the [owner feature
entries](#owner-feature-entries) carry the pack's look, so a site can draw
its controls without the pack: `look` is `{"settings", "variants"}` as
pack-format's `load_look` gives them. It is there only when the feature's
pack declares a look, so an entry is unchanged for every other feature.

### Look in the store

Since 0.18.0. The zone tells a feature's pack its look through the [pack
settings](pack-settings.md) store, as it tells it its pack choices, with the
same transactions, journal, rollback and sending: for each arena the
feature runs in, and each look setting of its pack that the zone's value
or the arena's own sets, it writes the key `look.<key>`, the key as the
pack spells it, in that arena's store for the pack's `pack_id`, and deletes
the key when neither sets it. Where the pack is also a [zone
pack](#zone-packs), an arena the feature leaves gets the zone pack's values
in place of deleted keys, in the same transaction. It writes the value as pack-format's [look
values](pack-format.md#look-values) say a writer does, whatever form it was
given in: colours upper-case, an anchor alone when both offsets are 0, a
number with no trailing zeros after the point. `look.team_colors` given as
`#f5d04a; #4aa8f5`, with a space, is `invalid`; given as `#f5d04a;#4aa8f5`
it is written `#F5D04A;#4AA8F5`. Players cannot write `look.` keys
([zone keys](pack-settings.md#zone-keys)), and the store keeps room for
them.

On `update_feature`, after migrating and before checking, a look setting
whose value in a target the new version's pack does not read (the setting
is gone, or the value is not valid for it) is removed from that target as
a pack choice is: listed in that target's `dropped`, and logged for each
arena of the target the feature runs in, in name order, as the `warn` line
`<key> "<value>" does not fit <pack_id> <version>; using the zone's or the default.`,
`<key>` as the target spelled it. When the new version has no pack, the line is
`<key> "<value>": <feature_id> <version> has no pack; using the zone's or the default.`,
with the feature's id and new version.

### Pack choices in the store

Since 0.9.0. The zone tells a feature's pack its choices through the
[pack settings](pack-settings.md) store, with no new message. For each arena
the feature runs in, it writes the arena's value of each pack choice (the
zone's value with the arena's own on top) as the key `feature.<key>`
(`feature.layout`) in that arena's store for the pack's `pack_id`, and
deletes the key when the choice is unset there. A layout is written as it
is; since 0.15.0 a `point` or `path` value is written in the store's form,
`tx,ty` tiles separated by `;` with no spaces or leading zeros
([zone keys](pack-settings.md#zone-keys)), whatever spacing it was set
with. It does so in
`install_feature`, `configure_feature`, `update_feature` and the [owner
feature ops](#owner-features), as part of the op's [config
transaction](#applying): the store writes are lines of its
[snapshot](#rollback) and covered by its [journal](#journal), and a rollback
puts each key back as it was. `remove_feature` and `remove_arena_feature`
delete the keys from the arenas the feature leaves, in the same transaction.
An update whose pack has a new `pack_id` writes the new pack's store and
deletes the keys from the old one's.

Each write is made as [the store](pack-settings.md#how-a-server-keeps-the-store)
makes any: it changes the revision only when it changes a key, is saved
before the op answers, and is sent to the players in the arena who run the
pack. Restoring a key in a rollback is a write too, so a revision never goes
back. The keys are the zone's own: no player can write them, as
pack-settings' [zone keys](pack-settings.md#zone-keys) says, so only these
ops change a pack choice.

### Applying

The zone applies a change in one **config transaction**: it writes every
line below, or none, and the zone's server reloads modules from the result
without restarting.

- The bundle is unpacked into a folder of its own per id and version (in
  ASSS-style servers, `features/<id>/<version>/`). An update unpacks
  beside the old version's folder.
- The pack archive is copied, unchanged, into the zone's pack folder as
  `<pack_id>-<version>.zip`, and the pack is listed for every arena the
  feature runs in (for scope `"zone"`, in the zone's defaults and in every
  arena that sets its own list), as Required when `pack_required` and
  Optional otherwise. An update lists the new version's pack in place of the
  installed version's, in the same lists and as Required or Optional as
  before, and takes the installed pack off them when the new version has
  none. Neither touches an entry on the zone's [own pack
  list](#one-pack-per-id), and when that entry has the same pack, which
  flag players get is [One pack per id](#one-pack-per-id)'s. When the
  installed version has no pack, the new one is listed as `pack_required`
  was given at install.
- Since 0.42.0, the [pack's signature](feature-bundle.md#the-packs-signature)
  a bundle carries, when it verifies, is written beside the archive as
  `<pack_id>-<version>.pack.sig`, unchanged, and the feature's record says
  that the feature **vouches** for it. Several installed features can use
  one pack archive, so the file stays while any of them vouches for it:
  - an install or update whose bundle's signature verifies writes it,
    replacing the file there;
  - one whose bundle has none, or one that fails, vouches for none, and
    removes the file only when no other installed feature vouches for it;
  - an update that takes a feature to another pack, or to none, ends its
    vouching for the old archive's file, but does not remove that file: it
    goes when the old archive goes, with the archive, if no installed
    feature vouches for it by then;
  - a file no feature vouches for, such as one the operator placed, is
    replaced like any other: a verified file overwrites it, and an install
    or update that brings none removes it;
  - an `install_arena_feature` of a feature already installed (one more
    arena, nothing fetched) leaves the file alone.
- The module is named for every arena it runs in (in ASSS-style servers, in
  `[Lua] Modules`), and its settings are written to the arena's
  `[<module id>]` section, or for scope `"zone"` to that section in the
  zone's defaults.
- Since 0.27.0, for each arena the module is **added** to (one it did not
  run in before: every arena of an `install_feature`, each arena a scope
  `"zone"` install covers, the arena of an `install_arena_feature`, and
  every arena a feature runs in when an update takes it from a version
  without a module, such as a [pack-only
  bundle](feature-bundle.md#pack-only-bundles), to one with a module), the
  arena's own configuration first loses every key of the module's section,
  in this same transaction, and then gets the settings the op writes. While
  a module did not run there, that section was not
  [locked](#locked-settings), so an owner may have written keys into it
  with `OwnerSettings = all`; clearing it means the module only ever reads
  settings its installer wrote, within the publisher's limits and
  `OwnerMay`. An update that keeps its module, `configure_feature` and
  `set_arena_feature_settings` add no module and clear nothing. A scope
  `"zone"` install also removes keys staff wrote by hand in that section of
  each arena it covers: an operator who wants such keys sets them again
  after the install, and the zone SHOULD tell its operator which arenas
  lost keys.
- The feature's record (id, version, hash, scope, arenas, pack, and its
  [`[uses]`](feature-bundle.md#uses), which the zone enforces from the
  record) and, for an update, the [migrated](feature-bundle.md#migrate)
  settings are written in the same transaction, so the installed version and
  the settings never disagree. This is the single step the feature bundle
  page asks for when [updating](feature-bundle.md#migrate).

A pack archive that sessions may still fetch is not deleted until the zone
restarts.

Only after the op has succeeded, its [journal](#journal) is deleted and its
`res` is sent, does the zone tell players already in the zone of a new pack,
with a [catalogue update](extension-packet.md#pack_list_add-s2c-0x1b). A
pack that was rolled back is never announced. A pack that only [owner
arenas](#arena-only-packs) list is the exception: it is offered as those
arenas' packs are.

### Journal

Before the transaction, the zone writes a **journal** to stable storage:
the op, the feature id, the [snapshot](#rollback), and the folders and pack
archive it is about to add. Since 0.42.0 it also names every pack
signature file the op may write or remove, or whose vouching it changes
(for an update that changes the pack, both the new archive's and the old
one's), and for each which features vouch for it before and after. It
writes the journal to a temporary file,
flushes it to disk (`fsync`), renames it into place, and flushes the
directory, all before it changes anything. It deletes the journal only when
the op has succeeded or been rolled back.

When the zone starts, it looks for a journal before it loads any module. A
journal that cannot be read in full (a crash while writing it, before the
rename) means nothing was changed: the zone deletes it, and any temporary
journal file, and goes on. If it finds a whole journal, the op did not
finish: the zone rolls it back as in
[Rollback](#rollback), deletes the folders and archive the journal names,
puts back each pack signature file as the snapshot kept it, and deletes
any unpacked folder under its features folder that no installed feature
uses, writes the result to the [audit log](#audit-log) as
`rolled_back_at_start`, and deletes the journal. An interrupted op is never
completed at start: the site did not get `done`, and finds the zone as it
was before the request. If that rollback fails, the zone sets
[blocked](#rollback). A zone that is already blocked stays blocked, even when
this rollback succeeds.

### Rollback

Before the transaction the zone takes a **snapshot**: every line it will
change, as it was, and which folders it will add. Since 0.42.0 it also keeps
every [pack signature file](#applying) the op may write or remove, or
whose vouching it changes (for an update that changes the pack, both the
new archive's and the old one's), each as it was, its bytes or that there
was none, with which features vouched for it. When `installing` or
`starting` fails, the zone:

1. restores every line of the snapshot, in one transaction;
2. reloads the modules of the target arenas from the restored lines, so an
   update's old version runs again and a new install's module stops;
3. deletes the folders and the pack archive it added, and puts back each
   pack signature file as the snapshot kept it, with its vouching: the file
   it held before, or none if there was none;
4. answers the error with `rolled_back: true`.

After a rollback the zone's configuration, files and running modules are
what they were before the request, except for the audit log. During an
update the old version keeps running until the new one has started in every
target arena.

If the rollback itself fails, the zone answers `rollback_failed` with
`rolled_back: false`, stops the feature's module in every arena, keeps the
journal, and tells its operator. The zone is then **blocked**: every op that
changes features is refused with `blocked`, until the operator repairs the
zone and clears the state on the server itself (in ASSS-style servers, a
command only sysops may use). `list_features` reports `"blocked": true`.

`blocked` is stored on its own in stable storage, apart from the journal, so
it survives restarts, including one whose start-up rollback succeeds. Only
the operator clears it; neither the link, nor a restart, nor a later
successful op does.

### Audit log

A zone keeps a local log of every op that changes features and passed
[Authorizing a request](#authorizing-a-request), except a dry run
([`set_arena_feature_settings`](#feature-settings-dry-run)'s, and since
0.41.0 [`set_arena_zone_pack`](#set_arena_zone_pack)'s), which changes
nothing: the time; the binding and
its player's name; the op; the feature id; the version before and after;
the bundle's SHA-256; and the result, `done` or the error code. A zone
never deletes it through the link.

Since 0.25.0 the zone also keeps there, or in a local log beside it, a
record of every op that names a [zone arena](#zone-arenas) and reaches step
7 of [Authorizing a request](#authorizing-a-request), whether it then
succeeds or is refused (`forbidden` included), except a dry run, of
[`set_arena_settings`](#dry-run), of
[`set_arena_feature_settings`](#feature-settings-dry-run) or, since 0.41.0,
of [`set_arena_zone_pack`](#set_arena_zone_pack): no dry run is recorded,
since it changes nothing. A record has the time; the binding and
its player's name; the op; the arena; and the result, `done` or the error
code. A zone arena has no public log, so this is the only record of what
staff did to it. A feature op on a zone arena is in both. A zone never
deletes these records through the link.

### Errors of the feature ops

The `error` of a feature op's `res` is an [error object](#error-objects) with
these members besides `code` and `message`:

| Member | When | Meaning |
|---|---|---|
| `stage` | ops that change features, and `check_feature` | The [stage](#stages) that failed, or `null` for an error before the stages. |
| `rolled_back` | ops that change features | `true` when the zone [rolled back](#rollback) changes it had made, `false` when it had made none. |
| `arena` | `start_failed`, `load_failed`, `rollback_failed`, and since 0.45.0 `file_too_large` | The arena it failed in, or `null` when the op is not tied to one (`configure_zone_pack`). |
| `check` | `invalid_bundle`, `signature_rejected` | The bundle problem: `{"code", "where", "message"}` from [Checking a bundle](feature-bundle.md#checking-a-bundle) or [Verifying](feature-bundle.md#verifying). |
| `unmet` | `unmet` | The unmet conditions, as [`resolve`](feature-bundle.md#operations) lists them. |
| `settings` | `bad_settings` | The [setting problems](#settings). |
| `by` | `in_use` | The ids of installed features that require this one, in byte order. |
| `slot` | since 0.29.0, `set_arena_feature_graphics`'s errors from its steps 2, 3 and 5 (2 to 4 before 0.45.0), `fetching` and `checking`, and from a picture that fails the check again at `installing`; and every `slot_clash` | The slot id the error is about, as the request spelled it, or for `install_arena_feature` as the bundle does. |
| `object`, `sheet`, `with` | since 0.29.0, `slot_clash` | The object number, or the sheet's name, whichever clashes (the other is absent), and the id of the other feature that declares it. |
| `check` | since 0.29.0 also `invalid_file` from `set_arena_feature_graphics` | The feature-bundle problem, `{"code", "where", "message"}`, as [Feature graphics](#feature-graphics) says. |

`configure_feature` reports a settings problem at stage `checking` and a
failed restart at `starting`; `remove_feature` has no stages, and its errors
have `stage` `null`.

### `list_features`

No arguments. Result `{"features": [...], "blocked": <boolean>}`: whether
the zone is [blocked](#rollback), and the features sorted by id, each:

| Member | Meaning |
|---|---|
| `id`, `version`, `sha256` | The installed bundle. |
| `name` | Its `name`. |
| `module` | Its module's id, or `null`. |
| `pack` | `{"id", "version", "sha256", "required"}`, or `null`. |
| `scope`, `arenas` | Where it runs; `arenas` is `[]` for scope `"zone"`. |
| `uses` | Its `[uses]`, as [`parse_feature`](feature-bundle.md#operations) gives it: what the zone lets it do. |
| `settings` | `{target: {key: text}}`: `"zone"` and arena names, each with the keys set there, sorted, [pack choices](#settings) included. |
| `look` | Since 0.18.0, only when the pack declares one: the pack's [look](#look-settings), `{"settings", "variants"}`. |
| `status` | For each arena it runs in, in name order, `{"arena", "state", "error"}`: `state` is `running`, `stopped` (the arena is not running) or `failed` (it is running and the module is not), and `error` the module status's last error or `null`. A feature without a module is `running` in each arena that is running and `stopped` in the others, with `error` `null`. |

### `check_feature`

Arguments: `id`, `version`, `url`, `sha256`, `signature`, `scope`,
`arenas`, `settings`, `pack_required`, as for `install_feature`. A dry run: the zone
runs the `fetching` and `checking` stages and changes nothing. Result
`{"installable": true, "problem": null}`, or `{"installable": false,
"problem": <error object>}` with the error `install_feature` would give from
those stages. Errors before the stages (`already_installed` and the rest)
are answered as errors.

### `install_feature`

Arguments: `id`, `version`, `url`, `sha256`, `signature`, `scope`,
`arenas` (with scope `"arena"`), `settings` (default `{}`),
`pack_required`. The id MUST NOT be
installed (`already_installed`). The settings are written for `"zone"` or for
each arena. The zone goes through the [stages](#stages) and answers
`{"feature": <entry>}`, the feature as `list_features` shows it, or an error.

### `configure_feature`

Arguments: `id`, `target`, `settings`, `preview`. The feature MUST be
installed (`not_installed`). `target` is `"zone"` for a feature with scope
`"zone"`, or an arena it runs in (`not_placed` otherwise). The new settings
are the target's settings with `settings` applied, a `null` removing the key;
they are checked as in [Settings](#settings), for the arenas the target
covers (`bad_settings`).

Result `{"changes": [...]}`, each `{"key", "old", "new"}` with text or
`null`, for every key whose text would change, in byte order. With
`preview`, nothing changes and nothing is logged. Without it, the zone
applies the settings in a config transaction, reloads the module in the
running arenas the target covers and waits as in `starting`; on a failure it
[rolls back](#rollback) and answers `start_failed`. The result then also has
`"feature"`, the new entry.

### `update_feature`

Arguments: `id`, `version`, `url`, `sha256`, `signature`, and optionally
`settings`, with
`null` allowed, applied to every target after migrating. The feature MUST
be installed (`not_installed`), and `version` MUST be newer than the
installed one (`not_newer`). Scope, arenas and `pack_required` stay as
installed.

The zone goes through the [stages](#stages). At `checking`, the bundle
resolves as an update (when the installed version has a module, the
bundle's module id MUST be that one), and each
target's settings are [migrated](feature-bundle.md#migrate) from the
installed version and then checked. The module's saved data and any ledger
balances are not touched. Result `{"feature": <entry>, "migrated":
{target: {"renamed", "dropped", "conflicts"}}}`, each target as `migrate`
reports it.

Since 0.9.0, after migrating and before checking, a pack choice whose value
in a target is not a layout of the new version's pack is removed from that
target, which stays a target, so its arenas fall back to the pack's default instead of failing the
update. The key is listed in that target's `dropped`, after the keys
`migrate` dropped, and the zone adds to the feature's log, for each arena
of the target the feature runs in, in name order, the `warn` line
`layout "<value>" is not in <pack_id> <version>; using the default.`, with
the removed value and the new pack. Since 0.15.0 a `point` or `path` pack
choice is removed the same way when the new version's pack choice of that
key is not of the same type, or, for a `path`, its value has fewer tiles
than the new `min` or more than the new `max`; the line is
`<key> "<value>" does not fit <pack_id> <version>; using the pack's own.`,
with the key as the new version spells it.

When the new version has no pack, every pack choice is removed the same
way, and the line, for each arena of the target the feature runs in, in name
order, is `<key> "<value>": <feature_id> <version> has no pack; using the default.`,
with the key as the target spelled it.

### `remove_feature`

Arguments: `id`, `delete_data`, `confirm`. The feature MUST be installed
(`not_installed`), and no other installed feature may require it in
`[requires] features` (`in_use`). `delete_data` without `confirm` equal to
`id` is `bad_request`, so deleting data is never a single slip.

The zone removes, in one config transaction, the module from every arena,
its settings, the pack from every list it added it to (an entry on the
zone's [own pack list](#one-pack-per-id) stays), and the feature's record, then
reloads the modules. The folder is deleted and the pack archive kept until
restart. Since 0.42.0 the feature no longer vouches for its pack's
[signature file](#applying), which is deleted with the archive when no
other installed feature vouches for it. With `delete_data`, the module's [saved
data](lua-server-api.md#saved-data) is then deleted too; without it, the
data stays under the module id, so installing the feature again finds it.
Ledger balances and items are never touched. Result `{"removed": <id>,
"data_deleted": <boolean>}`.

### `feature_log`

Arguments: `id`, and optionally `arena`. The feature MUST be installed
(`not_installed`); `arena` MUST be one it runs in (`not_placed`). Result
`{"lines": [...]}`: the last at most 200 lines its module wrote to the
zone's log and its load errors, oldest first, each `{"arena", "level",
"text"}`, `level` `info`, `warn` or `error`, `text` at most 300 characters.
Since 0.9.0 they include the lines the zone writes for the feature itself,
such as the [update fallback](#update_feature) of a pack choice. A feature
without a module has only those.

### Zone packs

Since 0.23.0. The packs on the zone's [own pack list](#one-pack-per-id),
the ones its configuration offers to every player (in `oss-server`, global
`[Packs]`), are not features, so the feature ops never set their
[look](pack-format.md#look). Two ops in scope `features` do:
`list_zone_packs` reports those packs and their look, and
`configure_zone_pack` sets their look values for the zone or one arena.
They are feature ops for [Authorizing a request](#authorizing-a-request)
and [Who may change features](#who-may-change-features), with one
difference: a player whose global group does not allow them is
`forbidden`, never `owner_route_removed`: since 0.41.0 owners set a zone
pack's look for their own arenas with the arena ops below, never with
these.

The zone's **own packs** here are the packs it serves from its own list
after pack-format's [checks](pack-format.md#zone-declaration): an entry it
leaves out (a `pack_id` listed twice, an archive it cannot read or that
fails its checks) is not one.

A zone pack may also be an installed feature's pack: [One pack per
id](#one-pack-per-id) lets a feature use it at the same version. In each
arena that feature runs in, the pack's look is the feature's [look
settings](#look-settings), and the zone writes none of the zone pack's
values there; in every other arena the zone pack's values apply. A feature
is matched by its pack's `pack_id`, at any version. So the two never write
the same store, and a feature an owner installs in their arena changes the
look of no other arena.

**Owners.** Since 0.41.0, when the operator allows it (`OwnerWrites`
`look`), an arena's owner sets the arena's own values for a zone pack with
[`set_arena_zone_pack`](#set_arena_zone_pack), and reads them with
[`arena_zone_packs`](#arena_zone_packs). Those are arena ops, like the
other owner ops, so an owner never uses the two ops here, and never sets
the zone's values. No other owner write sets one: an [owner
setting](#owner-settings) cannot name a `Look:` section or a `look.` key,
and players cannot write `look.` keys ([zone
keys](pack-settings.md#zone-keys)). A feature an owner installs from
`OwnerList` keeps its own [look settings](#look-settings), as since 0.18.0:
when its pack is a zone pack, they apply in the owner's arena as the rule
above says for any feature.

A zone pack's **look values** are kept with the zone's configuration, for
the zone and for each arena, apart from any feature's settings (in
ASSS-style servers, the section `[Look:<pack_id>]` of the zone's defaults
and of the arena's configuration, a line `look.<key>` = value each), and
written as a feature's look settings are:

- A value is a setting's [text form](pack-format.md#look-values), named
  `look.<key>` (`look.credits`), and kept as it was given. Its key matches a
  look setting without regard to case, and so does its `look.` prefix. A
  target holds at most one value per key so matched: a new value with other
  text replaces the one whose key matches it without regard to case, and is
  kept with the new key's spelling; the same text under another spelling
  changes nothing, and the kept spelling stays.
- For each arena that exists and that no installed feature with the
  pack's `pack_id` runs in, and each look setting of the pack that the
  zone's value or the arena's own sets (the arena's on top), the zone writes
  the key `look.<key>`, the key as the pack spells it, in that arena's store
  for the pack's `pack_id`, in the form a writer writes ([Look in the
  store](#look-in-the-store)). It deletes the key when neither sets it.
- A value that the served version's pack does not read (the setting is
  gone, or the value is not valid for it) is not written to the store, and
  the zone tells its operator. `list_zone_packs` leaves it out, and
  `configure_zone_pack` removes it from the target it writes.

The zone brings each arena's store into line with these rules whenever what
they depend on changes: when it starts, after reading its configuration and
before any player enters; when an arena comes into existence, before any
player enters it; in `configure_zone_pack`; and in each op that changes
which arenas a feature with a zone pack's `pack_id` runs in
(`install_feature`, `update_feature`, `remove_feature` and the [owner
feature ops](#owner-features)), as part of that op's config transaction
and its journal and rollback, for the arenas it changes. So when the operator lists
another version of a pack and restarts, its values carry over where the new
pack reads them, and the zone tells its operator of each one it does not; a
new arena gets the zone's values. Values are kept while their pack is off
the list or their arena does not exist, and are used again if it comes
back: they are not reported, and their keys are deleted from the stores in
the meantime.

#### `list_zone_packs`

No arguments. Read-only, and also allowed when the player's **global**
group has `zonelink_zone`, as `list_features` is. Result `{"packs": [...]}`,
the zone's own packs sorted by `pack_id`, each:

| Member | Meaning |
|---|---|
| `pack_id`, `version`, `sha256` | The pack the zone serves. |
| `required` | `true` when the zone's own list has it as Required, `false` for Optional. Since 0.33.0 stated: an installed feature with the same pack does not change it, though players may be offered the pack as Required ([One pack per id](#one-pack-per-id)). |
| `settings` | `{target: {key: text}}`: `"zone"` and the names of arenas that exist, each with the look values set there that the pack reads, as they were given, keys in byte order. A target with none is left out. Values for an arena an installed feature with the pack runs in are reported, though not written there. |
| `look` | Only when the pack declares one: its [look](#look-settings), `{"settings", "variants"}`, as pack-format's `load_look` gives them. |

The entries the zone adds for installed features' packs are not zone
packs, and neither are the packs owner arenas list: `list_features` and
[`arena_content`](#arena_content) report those.

#### `configure_zone_pack`

Arguments: `pack_id`, a pack id as in [pack-format](pack-format.md);
`target`, `"zone"` or an arena name; `settings`, as for the [feature
ops](#arguments); and `preview`. The pack MUST be one of the zone's [own
packs](#zone-packs), as above (`no_such_pack`). Without `preview` it **changes features**: it is
refused with `busy` or `blocked` as they are, and goes in the [audit
log](#audit-log) with `id` the pack id, `from` and `to` its version and
`sha256` its archive's.

The new values are the target's kept values, without those the pack does
not read, with `settings` applied, a `null` removing the key. They are
checked against the pack's look settings, the problems listed as
[Settings](#settings) lists them:

1. each key of `settings` that does not start with `look.` (without regard
   to case), or names none
   of the pack's look settings, in byte order (`unknown`, `arena` `null`);
2. each look setting in the order of the pack's `[[setting]]`, whose value
   pack-format's `read_look_value` reads nothing from, or, since 0.33.1,
   that the zone cannot keep as given (`invalid`, `arena` the target arena,
   or `null` for `"zone"`).

A value the zone **cannot keep as given** is one its configuration would
give back with other text once written: in ASSS-style servers, an INI
value with a space or tab at either end, which reading trims, or one that
ends in `\`, which joins the next line. What a zone can keep depends on how
it keeps its configuration, so this has no vector. Such a value is
`invalid`, never written altered, so the change list, the pack entry and
the configuration never disagree. Kept values are checked too, since the
zone writes every value of the target again.

Any problem is `bad_settings`, at stage `checking`; with `preview`, which
changes no features, the error has neither `stage` nor `rolled_back`. A
pack without a look takes no values: every key is `unknown`.

Result `{"changes": [...]}`, each `{"key", "old", "new"}` with text or
`null`, for every key whose text would change, in byte order of the keys,
a removed value the pack does not read included. A value replaced under
another spelling of its key is one change, listed with the new spelling;
a removal is listed with the spelling that was kept. With `preview`, nothing
changes and nothing is logged. Without it, the zone writes the values and
the stores in one config transaction, with its [journal](#journal) and
[rollback](#rollback); the store writes are made and sent as [Pack choices
in the store](#pack-choices-in-the-store) says. A pack has no module, so
nothing reloads, and the op sends no `progress`. The result then also has
`"pack"`, the new entry as `list_zone_packs` shows it. If the transaction
fails, the zone restores the snapshot as [Rollback](#rollback) says (there
is no module to reload or stop) and answers `internal` with `stage`
`installing` and `rolled_back` `true`; if that rollback fails, it answers
`rollback_failed` with `arena` `null` and the zone is blocked.

## Arena ownership

Since 0.3.0. The arena operations let a player ask for an arena of their
own, let staff decide, and keep every decision in a public log. They are in
scope `arenas`, which is off unless the zone's operator switches it on (in
ASSS-style servers, `[ZoneLink] Scopes = read, arenas`). A zone that does
not allow it refuses each of them with `scope_denied`.

Ownership is per arena: a player owns one arena, never the zone, and an
owner's rights stop at its edge.

### Policy

The zone's operator sets the policy in its configuration (in ASSS-style
servers, the section `[Arenas]`, which also holds the keys of the [owner
policy](#owner-policy)):

| Key | Default | Meaning |
|---|---|---|
| `Mode` | `auto` | `auto`: a request that passes every check is approved at once. `approve`: it waits for staff. Any other value is `approve`, and the zone tells its operator. |
| `PerPlayer` | `1` | The most [records](#records) one player may own, counting every record that is not `declined`. |
| `PerDay` | `5` | The most requests the zone accepts in any 24 hours, from all players together. |
| `Templates` | `default` | Comma-separated template names, each a [requestable name](#names). A template is an arena configuration that the zone copies to make a new arena. The first is the default. |
| `ArchiveAfterDays` | `30` | An active owned arena that no player has entered for this many days is [archived](#states). `0`: never. |
| `Reserved` | empty | Comma-separated names nobody may request, besides the [built-in ones](#names). |
| `CoModsMax` | `5` | Since 0.10.0. The most [co-moderators](#co-moderators) one arena may have. `0`: owners name none. |

`PerPlayer`, `PerDay` and `ArchiveAfterDays` are whole numbers from 0 to
65535, and `CoModsMax` from 0 to 16; a value that is not is the default, and
the zone tells its operator.
`PerPlayer` or `PerDay` `0` means no one may request an arena. An entry of
`Templates` or `Reserved` that is not a requestable name is ignored, and the
zone tells its operator.

Since 0.21.0 the policy limits players, not staff. **Staff** here are the
players with `zonelink_arenas` in their **global** group, as for the [staff
ops](#who-may-use-the-arena-ops); the zone looks this up when a request
arrives. A staff player's `request_arena` is not checked against `PerPlayer`
or `PerDay`, and a `requested` event whose `by` is staff does not count
towards `PerDay`. Staff may also give one player a **limit of their own**
with [`set_arena_limit`](#set_arena_limit). A player's **limit** is:

- none, when they are staff;
- otherwise their own limit, when staff have set one;
- otherwise `PerPlayer`.

The zone keeps the players' own limits with its records, in stable storage,
so they last across restarts. An own limit is kept while its player is
staff, and applies again when they no longer are. Changing a limit or the
policy never takes an arena away: a player who owns more records than their
limit keeps them, and may not request another until they own fewer.

### Names

A **requestable name** is an [arena name](#operations), in lower case, that
also:

- starts with a letter, `a`–`z`;
- does not end in a digit, because servers that group arenas by base name
  (the name without its trailing digits) would join it to other arenas;
- does not end in `-`, and has no `--`.

Its **skeleton** is what is left after these steps, in order: the trailing
digits are removed; every `-` is removed; then `0` becomes `o`, `1` and `i`
become `l`, and `5` becomes `s`. Two names whose skeletons are equal could be
taken for each other.

A name is **reserved** when its skeleton equals the skeleton of a built-in
name (`admin`, `help`, `mod`, `pub`, `public`, `staff`, `sysop`, `zone`) or
of a name in `Reserved`. A name is **taken** when its skeleton equals the
skeleton of an arena that [exists](#operations), or of the name of a record
that is not `declined`. So `p-ub` and `adm1n` are reserved; `d-uel` is
taken once `duel` exists or is owned, and `duel` is taken while an arena
`duel7` exists; `duelx` is neither.

### Records

The zone keeps one **record** for each owned arena, by name, in stable
storage:

| Member | Meaning |
|---|---|
| `name` | The arena's name, a requestable name. |
| `owner` | The owner's player name, in lower case. |
| `state` | `requested`, `active`, `declined`, `suspended` or `archived`. |
| `template` | The template it was made from; for a record made by [`adopt_arena`](#adopt_arena), which was not made from one, the arena's own name. |
| `pitch` | The owner's one-line description, 1–120 characters. |
| `reason` | The public reason of the last `decline_arena` or `suspend_arena` while it is `declined` or `suspended`, otherwise `null`. |
| `comods` | Since 0.10.0. The arena's [co-moderators](#co-moderators): player names in lower case, in the order they were added. Left out when there are none. |

A record that is `declined` frees its name: a later `request_arena` for that
name replaces it.

### States

| From | Op or cause | To | Events |
|---|---|---|---|
| (none) | `request_arena`, mode `auto` | `active` | `requested`, `approved`, `created` |
| (none) | `request_arena`, mode `approve` | `requested` | `requested` |
| `requested` | `approve_arena` | `active` | `approved`, `created` |
| `requested` | `decline_arena` | `declined` | `declined` |
| `active`, `archived` | `suspend_arena` | `suspended` | `suspended` |
| `active` | `archive_arena` (by staff, or since 0.40.0 by its owner), or no one entered it for `ArchiveAfterDays` | `archived` | `archived` |
| `suspended`, `archived` | `revive_arena` | `active` | `revived` |
| `active`, `suspended`, `archived` | `transfer_arena` | unchanged | `transferred` |
| (none) | `adopt_arena` | `active` | `transferred` |
| (none) | `create_arena` | `active` | `requested`, `approved`, `created` |

- **`created`:** the zone copies the record's template to the new arena's
  configuration, so the arena exists from then on.
- **`adopt_arena`:** since 0.20.0. The arena exists already, so nothing is
  copied and there is no `created` event; its configuration and files stay
  as they are.
- **`active`:** players may enter the arena, and the zone gives its owner
  the group **`arenaowner`** in that arena only, unless the zone's staff
  list already gives them a group there (what that group may do is then the
  operator's own choice, as for any staff entry). The zone's operator decides what
  `arenaowner` may do, except that it MUST NOT have `zonelink_features` or
  `zonelink_arenas`. Since 0.10.0 the zone gives each of the record's
  [co-moderators](#co-moderators) the group **`arenacomod`** in that arena
  only, on the same terms: not when the staff list gives them a group
  there, chosen by the operator, and never with `zonelink_features` or
  `zonelink_arenas`. In every other state the owner and co-moderators have
  no group from the record. Since 0.28.0 `arenaowner` ranks as an
  arena-scoped `smod` and `arenacomod` as an arena-scoped `mod`, and a
  staff list group for the arena no longer replaces the record's: the
  capabilities of every group the player has there count, the rank only
  picks the group `my_rights` reports ([Scopes](#scopes)), and the [record
  grants](#record-grants) hold whatever the groups are.
  Since 0.20.0 a zone SHOULD NOT let its staff give a player `arenaowner` or
  `arenacomod` by hand (in ASSS-style servers, with `?setgroup`): those
  groups come from records, and a hand-given one makes a player look like
  staff of an arena that has no record. A zone may instead offer staff a
  command that gives an arena an owner, which is `adopt_arena` for an arena
  without a record and `transfer_arena` for one with a record (in
  oss-server, `?arenaowner <arena> <player>`).
- **`suspended`** and **`archived`:** the arena does not run and no one may
  enter it; players in it when it is suspended, or archived with
  `move_players` (since 0.40.0), are sent to the zone's default arena. Its
  files and configuration are kept.
- The zone archives on its own only an arena no player is in, and
  `archive_arena` on an arena with players in it is `occupied`, unless it
  asks to move them ([`archive_arena`](#archive_arena)'s `move_players`,
  since 0.40.0).

### Log and events

The **arena log** is public: every change of a record is one event,
appended and never changed or deleted through the link. Each event:

| Member | Meaning |
|---|---|
| `seq` | 1 for the zone's first event, then one more for each. |
| `at` | When, in whole seconds since 1970-01-01 UTC. |
| `arena` | The record's name. |
| `kind` | `requested`, `approved`, `declined`, `created`, `suspended`, `archived`, `revived`, `transferred`, or since 0.4.0 `changed`: an [owner write](#owner-writes), since 0.5.0 an [owner feature op](#owner-features), since 0.6.0 a [`set_bots`](#set_bots), since 0.10.0 a change of [co-moderators](#co-moderators), since 0.16.0 an [arena control](#arena-controls), or since 0.27.0 a [script op](#owner-scripts) that changes a script (`what` `"script"`) or the script data (`what` `"script_data"`). |
| `owner` | The record's owner after the event, in lower case. |
| `by` | The player whose request caused it, in lower case, or `null` when the zone did it on its own (approving in mode `auto`, `created`, archiving after `ArchiveAfterDays`). |
| `reason` | For `declined` and `suspended`, the public reason; otherwise `null`. |
| `change` | Only with `kind` `changed`: what the op changed, as [each op](#owner-writes) says. Never a file's contents. |
| `adopted` | Since 0.22.0, `true` for a `transferred` event from [`adopt_arena`](#adopt_arena). Omitted for [`transfer_arena`](#transfer_arena) and all other events. |

For a `transferred` event logged before 0.22.0, read the [arena log](#arena_log)
for that name in `seq` order from the start. If this is its first event or
the previous event for that name was `declined`, it was an
[`adopt_arena`](#adopt_arena). Otherwise it was a
[`transfer_arena`](#transfer_arena), even if the previous event was itself
`transferred`. A partial log cannot reliably tell the two apart. A
catch-up with `arena_after` or a page past the first 200 events of
`arena_log` can leave out the previous event for that name.

The zone carries out arena ops that change records one at a time, in the
order they arrive, so each sees the records and log the one before it left.
Arena ops wait their turn rather than being refused; they count towards the
8 requests in progress like any other. One op's events have the same `at` and follow each other in the order the
[states](#states) table lists them. After the op's `res`, the zone sends an
[`arena_event`](#arena_event-z2s) for each of them, in `seq` order, on every
ready connection; and for an event it caused on its own, as it happens. A
site SHOULD show the log to players as it is, reasons included.

Each frame's `record` is the arena's record when the zone sends it, so the
frames of one op all carry the record as the op left it, and a site keeps
an arena's pitch, state and reason from the frames alone.

**`changed` events.** A site that knows only 0.3 would refuse a ninth kind,
so the zone sends a `changed` event in an `arena_event` frame, live or
[catching up](#catching-up), only on a connection whose `ready` had
`arena_changes` `true`, and [`arena_log`](#arena_log) returns them only when
asked. The log itself holds them all, numbered like any other event, so a
site that leaves them out sees gaps in `seq`.

### Catching up

Since 0.3.1. A site that was not connected misses the events of that time.
When a site's [`ready`](#ready-s2z) has `arena_after`, the zone sends, on
that connection, an `arena_event` for each event whose `seq` is greater than
`arena_after`, oldest first, at most the first 2000, before any other
`arena_event` on it. `changed` events are among them only when the `ready`
had `arena_changes` `true`; the 2000 counts the frames sent. Each frame's `event` is the event as the log holds it.
Other frames, such as an op's `res`, may come between them: only the order
of the `arena_event` frames is fixed. An event that happens meanwhile is sent after them,
once: the zone never sends one event twice on a connection. Each frame's
`record` is the arena's record when it is sent, as for any other, so a
caught-up frame may show a later state than its event left.

A site cannot tell from the frames alone where the catching up ends. One
that gets 2000 frames with `seq` above its `arena_after` before any newer
event may be further behind: it reads the rest with
[`arena_log`](#arena_log), `after` its highest `seq`, which may repeat
events it has; a site keeps each `seq` once. A `ready` without
`arena_after` asks for nothing, as in 0.3.0. With `arena_after` at or past
the zone's last `seq` the zone sends no caught-up frame.

### Who may use the arena ops

`request_arena`, `arena_status`, `list_my_arenas` and `arena_log` need only
a binding: any player bound in the zone may ask. The zone binds only
players who logged in to it, so a request always comes from an account the
zone checked.

`approve_arena`, `decline_arena`, `suspend_arena`, `archive_arena`,
`transfer_arena`, since 0.20.0 `adopt_arena`, and since 0.21.0
`create_arena`, `set_arena_limit` and `list_arena_limits`, the **staff
ops**, need `zonelink_arenas` in the player's **global** group: deciding
about arenas is a zone-wide `sysop` capability, which no arena group and no
zone-wide `smod` has.
The [co-moderator ops](#co-moderators) have their own rule, in their
section.
`revive_arena` needs the same, except that the owner of an `archived` record
may revive their own arena; the owner of a record in any other state, without
`zonelink_arenas`, is `forbidden`. Since 0.40.0 `archive_arena` needs the
same, except that the owner of a record that is not `declined` may archive
(**discard**) their own arena when the zone's
[`OwnerControls`](#control-policy) has `discard`; an owner who may not is
`forbidden`, and so is the player of a `declined` record, which has freed
its name. That switch limits owners only: staff
archive as before, whatever `OwnerControls` holds. Co-moderators never may.
Arena groups never allow a staff op: being an
owner, or staff in one arena, gives no right over other arenas' records.

### Arguments of the arena ops

| Argument | Rule |
|---|---|
| `name` | An [arena name](#operations); the zone writes it in lower case. |
| `pitch` | A string of 1–120 characters, none of them a control character. |
| `template` | A string; MUST be one of the zone's templates. |
| `reason` | A string of 1–120 characters, none of them a control character: shown to players in the log. |
| `to` | A player [name](#frames). |
| `player` | A player [name](#frames). Since 0.10.0. |
| `per_player` | A whole number from 0 to 65535, or `null`. Since 0.21.0, for [`set_arena_limit`](#set_arena_limit). |
| `after` | A whole number from 0, default 0. |
| `with_changes` | Boolean, default `false`. Since 0.4.0. |
| `changes` | For `set_arena_settings`: as [that op](#set_arena_settings) says. Each change has exactly the three members. |
| `dry_run` | Boolean, default `false`. Since 0.14.0, for [`set_arena_settings`](#set_arena_settings); since 0.30.0 also for [`set_arena_feature_settings`](#set_arena_feature_settings); since 0.41.0 also for [`set_arena_zone_pack`](#set_arena_zone_pack). |
| `privacy` | `"open"`, `"invite"` or `"hidden"`. Since 0.16.0, as are the four below. |
| `invited` | A list of 0–1000 player [names](#frames), none twice compared without regard to case. |
| `move_players` | Boolean, default `false`. Since 0.40.0, for [`archive_arena`](#archive_arena). |
| `at` | A whole number from 0 to 9007199254740991. |
| `greeting` | A string of 1–200 characters, none of them a control character, and since 0.39.0 at least one that is not white space, as [`set_arena_messages`](#set_arena_messages) says; or `null`. |
| `timed` | A list of 0–16 objects, each with exactly `text`, a string as `greeting` is (not `null`), and `every`, a whole number from 1 to 86400. |
| `file` | A [file name](#files). |
| `url` | A string of at most 2048 characters, or `null` where [`set_arena_pack`](#set_arena_pack) or, since 0.19.0, [`set_arena_npc_pack`](#set_arena_npc_pack) allows it. |
| `sha256` | 64 lower-case hex digits. |
| `size` | A whole number from 1 to 9007199254740991 (2^53 − 1). |

Anything else wrong is `bad_request`, including an argument the op does not
take.

### `request_arena`

Arguments: `name`, `pitch`, and optionally `template` (the default
template when absent). A template the zone does not have, and any request
when the policy has no templates, is `bad_request`, at step 4 of
[Authorizing a request](#authorizing-a-request). Then the zone checks, in
this order:

1. `name` is a requestable name and not reserved (`name_refused`);
2. it is not taken (`name_taken`);
3. unless the player is [staff](#policy), the player owns fewer records
   that are not `declined` than their [limit](#policy), and fewer than
   `PerDay` `requested` events have `at` within the last 24 hours, that is
   greater than now minus 86 400, counting only events whose `by` is not
   staff (`limit_reached`, with `limit` `"per_player"` or `"per_day"`, the
   first that applies). A request that was later declined still counts
   towards `PerDay`, though its record no longer counts towards the
   player's limit. Before 0.21.0 staff were checked like anyone else, and
   every `requested` event counted.

Then it makes the record, owned by the binding's player, and goes on as the
[states](#states) table says for its mode. Result `{"arena": <record>}`.

### `arena_status`

Arguments: `name`. Result `{"arena": <record>}`.

### `list_my_arenas`

No arguments. Result `{"arenas": [...]}`: every record the binding's player
owns, `declined` ones included, sorted by name. Since 0.10.0 the result also
has `helping` when the player is a [co-moderator](#co-moderators) of any
record: those records, sorted by name; it is left out otherwise. Since
0.21.0 it also has `per_player`: the player's [limit](#policy), a whole
number, or `null` when they have none because they are staff. A site can
then tell a player how many arenas they may own without guessing from the
policy.

### `arena_log`

Arguments: optionally `name`, `after`, and `with_changes`. Result
`{"events": [...]}`: the events with `seq` greater than `after`, and with
`name` only that arena's, `changed` events only with `with_changes` `true`,
oldest first, at most the first 200 of those. A name's events include those of
earlier records that had the name and were declined. With `name`, a name that has no record
is `not_found`.

### `approve_arena`, `decline_arena`

Arguments: `name`, and for `decline_arena` `reason`. The record MUST be
`requested` (`wrong_state`). For `approve_arena`, the name MUST NOT have
become [taken](#names) while the request waited, by an arena that exists now
or by another record (`name_taken`), and staff may then decline it. Result `{"arena": <record>}`.

### `suspend_arena`

Arguments: `name`, `reason`. The record MUST be `active` or `archived`
(`wrong_state`); suspending an archived arena keeps its owner from reviving
it. Result `{"arena": <record>}`.

### `archive_arena`

Arguments: `name`, and since 0.40.0 optionally `move_players`. The zone
checks, in this order: the record is `active` (`wrong_state`); since
0.40.0, for an owner's discard (below), the [rate limit](#owner-discard-and-revive-rate);
and no player is in the arena (`occupied`) unless `move_players` is
`true`. Result `{"arena": <record>}`.

- **`move_players`:** since 0.40.0, a boolean, `false` when absent; any
  other value is `bad_request`. With `true`, the players in the arena are
  sent to the zone's default arena, as for a suspended arena, each with an
  arena message (chat type 0) saying that the arena was closed, and the
  arena is archived. With `false`, an occupied arena is `occupied`, as
  before 0.40.0. A zone before 0.40.0 answers a request with
  `move_players` `bad_request`, as it does any argument an op does not
  take, so a site that gets `bad_request` for it may ask again without it
  and show `occupied` to the player.
- **Discard.** Since 0.40.0 the record's owner may call it, as [Who may use
  the arena ops](#who-may-use-the-arena-ops) says; the `archived` event's
  `by` is then the owner. It is not a deletion: the arena's files and
  configuration are kept, and the owner may [`revive_arena`](#revive_arena)
  it, as for any `archived` record. An archived record still counts
  towards its owner's `PerPlayer` (or their own [limit](#policy)) and
  keeps the arena's name, so no one else may request it. Staff who want to
  keep it closed suspend it. A site SHOULD ask the player to confirm a
  discard, naming the arena, and SHOULD say how many players are in it.

#### Owner discard and revive rate

Since 0.40.0 an owner's discard and an owner's `revive_arena` of their own
record count towards the arena's `WritesPerMinute`, with the [owner
writes](#carrying-out-a-write), and are checked against it: the zone
refuses one when it has begun `WritesPerMinute` or more of those ops for
the arena within the last 60 seconds (`limit_reached`, `limit`
`"per_minute"`); "those ops" is the one shared count of step 2 of
[Carrying out a write](#carrying-out-a-write), not a count of its own. One
that passes this check is begun, whether it then succeeds or fails. So an
owner who discards and revives an arena over and over, to send its players
away or fill the public log, is slowed to `WritesPerMinute` of those ops a
minute, shared with the arena's other writes. Staff archiving and
reviving are neither checked nor counted, as before 0.40.0: an op is the
owner's when the player's global group does not have `zonelink_arenas`.

### `revive_arena`

Arguments: `name`. The record MUST be `suspended` or `archived`
(`wrong_state`); since 0.40.0, when the owner revives their own record,
the [rate limit](#owner-discard-and-revive-rate) is checked next. Result
`{"arena": <record>}`.

### `transfer_arena`

Arguments: `name`, `to`. The zone checks, in this order: the record is
`active`, `suspended` or `archived`, and `to` is not its owner
(`wrong_state`); the zone knows a player called `to`, compared without
regard to case, that is one who has logged in to it (`unknown_player`). The record's `owner` becomes `to`
in lower case, and in an active arena the group moves with it. Since 0.10.0
the record's co-moderators are removed, and their groups with them: the new
owner names their own. Since 0.27.0 every [owner script](#scripts) of the
arena is disabled. Result `{"arena": <record>}`.

Since 0.21.0 `to`'s [limit](#policy) is not checked: a limit is for what
players ask for, and staff move an arena on purpose, as with
[`adopt_arena`](#adopt_arena). Before, `to` had to own fewer than
`PerPlayer` records that are not `declined` (`limit_reached`, `limit`
`"per_player"`).

### `adopt_arena`

Since 0.20.0. Gives an arena that exists, and has no record, an owner: an
arena from the zone's own configuration, which nobody asked for. Arguments:
`name`, `to`, and optionally `pitch` (default: the arena's name). An arena
called `name` MUST [exist](#operations) (`not_found`, at step 5 of
[Authorizing a request](#authorizing-a-request), before `forbidden`). Then
the zone checks, in this order:

1. `name` is a [requestable name](#names) and not reserved
   (`name_refused`), so a public arena, whose name is only digits, is
   refused too;
2. no record that is not `declined` has the name (`wrong_state`: an arena
   with a record changes owner with `transfer_arena`);
3. the zone knows a player called `to`, compared without regard to case,
   that is one who has logged in to it (`unknown_player`).

Then it makes an `active` record for the arena: `name` in lower case,
`owner` `to` in lower case, `template` the arena's own name, `pitch`, and
`reason` `null`, in place of a `declined` record of that name if there is
one. Its one event is `transferred`, with `by` the staff player and,
since 0.22.0, `adopted` set to `true`. A 0.3 site ignores `adopted` and
reads the event as an owner change. The owner gets the group `arenaowner`
there as for any active record.

`PerPlayer` is not checked: it limits what players ask for, and staff give
an arena on purpose. The public arenas and the reserved names are refused,
so the zone's main arenas never become a player's. The name MUST be
requestable because records and the [`arena_event`](#arena_event-z2s)
frame carry only requestable names: a site that knows any version would
refuse a frame naming anything else. An operator who wants to give an
owner a configuration arena whose name isn't requestable (one that ends in
a digit or `-`, or has `--`, such as `duel2v2`) first renames its folder to
a requestable name, while nobody is in it, and then adopts it. Result
`{"arena": <record>}`.

### `create_arena`

Since 0.21.0. Staff make a new arena, for themselves or for another player,
without any limit. Arguments: `name`, and optionally `to` (default: the
binding's player), `pitch` (default: `name` in lower case) and `template`
(default: the default template). A template the zone does not have, and any
request when the policy has no templates, is `bad_request`, at step 4 of
[Authorizing a request](#authorizing-a-request). Then the zone checks, in
this order:

1. `name` is a requestable name and not reserved (`name_refused`);
2. it is not taken (`name_taken`);
3. the zone knows a player called `to`, compared without regard to case,
   that is one who has logged in to it (`unknown_player`).

No [limit](#policy) is checked, neither `to`'s nor `PerDay`, and `Mode` is
not looked at: the record is made `active` at once. It is the record
`request_arena` would make, owned by `to` in lower case, in place of a
`declined` record of that name if there is one. Its events are those of a
request in mode `auto`, `requested`, `approved` and `created`, so a site
that knows only 0.3 reads it with no new event kind; `requested` and
`approved` have `by` the staff player, and `created` has `by` `null`. The
`requested` event does not count towards `PerDay`, since its `by` is
staff. Result `{"arena": <record>}`.

### `set_arena_limit`

Since 0.21.0. Gives a player a [limit of their own](#policy), or takes it
away. Arguments: `player` and `per_player`, both required. The zone checks
that it knows a player called `player`, compared without regard to case,
that is one who has logged in to it (`unknown_player`).

With a number, the player's own limit becomes that number; with `null`, the
player has no own limit any more, and `PerPlayer` applies to them again
(which is not an error when they had none). The limit is kept by the
player's name in lower case. It takes away no arena, and the arena log is
not changed: a limit is not a change of a record. Result `{"player":
<player in lower case>, "per_player": <the number, or null>}`.

### `list_arena_limits`

Since 0.21.0. No arguments. Result `{"limits": [...]}`: each player who has
a limit of their own, as `{"player", "per_player"}`, the name in lower case,
sorted by name in byte order. Staff with a limit of their own are listed
too, though it does not apply while they are staff.

### Co-moderators

Since 0.10.0. An arena's owner may name up to `CoModsMax` other players as
its **co-moderators** (co-mods), who look after the arena with them. A
co-mod may change what an owner may change in the arena's settings, its
owner features' settings and, since 0.29.0, pictures, and its bots, but uploads nothing and decides
nothing about the arena itself:

Since 0.28.0 the table is the [record grants](#record-grants): a co-mod
has the `mod` arena capabilities in the arena and not the `smod` ones, and
each row names its [capability](#capabilities).

| A co-mod of an `active` record may | A co-mod may not |
|---|---|
| `arena_settings`: [`set_arena_settings`](#set_arena_settings) | `arena_upload`: [`set_arena_map`](#set_arena_map), [`add_arena_file`](#add_arena_file), [`remove_arena_file`](#remove_arena_file), [`set_arena_pack`](#set_arena_pack), [`set_arena_npc_pack`](#set_arena_npc_pack) |
| `arena_settings`: [`set_arena_feature_settings`](#set_arena_feature_settings), since 0.29.0 [`set_arena_feature_graphics`](#set_arena_feature_graphics), and since 0.41.0 [`arena_zone_packs`](#arena_zone_packs) and [`set_arena_zone_pack`](#set_arena_zone_pack) | `arena_features`: [`install_arena_feature`](#install_arena_feature), [`remove_arena_feature`](#remove_arena_feature) |
| `arena_bots`: [`list_bots`](#list_bots), [`set_bots`](#set_bots) | `zonelink_arenas`: [`revive_arena`](#revive_arena), or any other arena op on the record |
| `arena_controls`: since 0.16.0, [`arena_controls`](#arena_controls), [`restart_arena`](#restart_arena), [`cancel_restart`](#cancel_restart) and [`set_arena_messages`](#set_arena_messages) | `arena_privacy`: [`set_arena_privacy`](#set_arena_privacy) |
| `arena_settings`: [`arena_content`](#arena_content), and the read ops [`get_settings`](#get_settings), [`get_map`](#get_map) and [`list_files`](#list_files) for the arena | `arena_comods`: [`add_arena_comod`](#add_arena_comod), or [`remove_arena_comod`](#remove_arena_comod) for anyone but themselves |
| `arena_settings`: since 0.27.0, [`list_arena_scripts`](#list_arena_scripts), [`get_arena_script`](#get_arena_script) and [`arena_script_log`](#arena_script_log) | `arena_scripts`: [`set_arena_script`](#set_arena_script), [`remove_arena_script`](#remove_arena_script), [`set_arena_script_enabled`](#set_arena_script_enabled), [`wipe_arena_script_data`](#wipe_arena_script_data) |

Each op a co-mod may use is allowed to them exactly as to the owner, under
every rule the owner meets: `OwnerWrites`, `OwnerSettings`, `OwnerMay`,
`OwnerList`, `WritesPerMinute`. A co-mod's rights hold only while the
record is `active`; in any other state the ops in the left column are
`forbidden` to them, and `arena_content` with them. Being a co-mod counts
towards no one's `PerPlayer`, and a player may be a co-mod of any number of
arenas. Every change a co-mod makes is one event in the [arena
log](#log-and-events), with `by` the co-mod, so the log tells their changes
from the owner's.

#### Who may use the co-moderator ops

- `add_arena_comod`: `arena_comods` in the arena (the owner of the arena's
  record has it), or a player whose **global** group has `zonelink_arenas`.
- `remove_arena_comod`: the same, or the player it names, when that is the
  binding's player: a co-mod steps down without the owner.

Anyone else is `forbidden`. Before 0.28.0 arena groups never allowed a
co-moderator op; since then an arena group allows one when it has
`arena_comods`, as a staff list `smod` for the arena does.

#### `add_arena_comod`

Arguments: `name`, `player`. After the checks of [Authorizing a
request](#authorizing-a-request) up to `busy`, the zone checks, in this
order, stopping at the first that fails:

1. the record is `active` (`wrong_state`);
2. the zone has begun fewer than `WritesPerMinute` owner writes, owner
   feature ops, `set_bots` and `add_arena_comod` for the arena within the
   last 60 seconds (`limit_reached`, `limit` `"per_minute"`), counted as
   for [owner writes](#carrying-out-a-write), whose limit this is;
3. `player` is not the record's owner and not already one of its co-mods,
   compared without regard to case (`wrong_state`);
4. the zone knows a player called `player`, compared without regard to
   case, that is one who has logged in to it (`unknown_player`);
5. the record has fewer than `CoModsMax` co-mods (`limit_reached`, `limit`
   `"comods"`).

`player` is added, in lower case, at the end of the record's `comods`, and
the zone gives them the group `arenacomod` in the arena. Result `{"arena":
<record>}`. The op appends one `changed` event, with `by` the binding's
player and `change` `{"what": "comods", "added": <the name in lower
case>}`.

#### `remove_arena_comod`

Arguments: `name`, `player`. After the checks of [Authorizing a
request](#authorizing-a-request) up to `busy`, the zone checks, in this
order:

1. the record is `active`, `suspended` or `archived` (`wrong_state`);
2. `player` is one of the record's co-mods, compared without regard to case
   (`not_comod`).

`player` is removed from the record's `comods`, and their group with it.
Result `{"arena": <record>}`. The op appends one `changed` event, with `by`
the binding's player and `change` `{"what": "comods", "removed": <the name
in lower case>}`. It is not counted by `WritesPerMinute`, so a co-mod can
always step down.

### Zone arenas

Since 0.25.0. A **zone arena** is an arena that [exists](#operations) and
has no [record](#records), or only `declined` ones: a public arena (one
whose name is only digits, such as `0`) or an arena from the zone's own
configuration that nobody owns. The zone's staff run its zone arenas from a
site as an owner runs their own. On a zone arena, a player whose **global**
group has:

- `zonelink_arenas` may use the owner writes (`set_arena_settings`,
  `set_arena_map`, `add_arena_file`, `remove_arena_file`, `set_arena_pack`
  and `set_arena_npc_pack`), `arena_content`, the control ops
  (`arena_controls`, `set_arena_privacy`, `restart_arena`, `cancel_restart`
  and `set_arena_messages`), since 0.27.0 the [script
  ops](#owner-scripts), since 0.32.0 the [timer
  ops](#owner-timers), and since 0.43.0 the read ops (`get_settings`,
  `get_map` and `list_files`);
- `zonelink_features` may use `install_arena_feature`,
  `set_arena_feature_settings`, since 0.29.0 `set_arena_feature_graphics`
  and, since 0.41.0, `arena_zone_packs` and `set_arena_zone_pack`: on a
  zone arena they are for that staff alone, `zonelink_arenas` not being
  enough, since nobody owns the arena. Since 0.44.0 `install_arena_feature`
  and `set_arena_zone_pack` are refused in an arena whose name ends in a
  digit, other than `0` ([Numbered arenas](#numbered-arenas));
- `zonelink_arenas` or `zonelink_features` may use `remove_arena_feature`.

Since 0.28.0 a player with the op's [capability](#capabilities) in the
zone arena, through any of their groups that count there, may use it too: a zone-wide `smod` any
of them, a zone-wide `mod` those of `arena_settings`, `arena_bots` and
`arena_controls`, and staff the staff list names for that arena the same
there ([Who may use each op](#who-may-use-each-op)).
Anyone else is `forbidden`, at step 7 of [Authorizing a
request](#authorizing-a-request); owners and co-mods keep exactly the rights
their records give them, and no more. `OwnerWrites`, `OwnerSettings`,
`OwnerControls`, `OwnerMay` and `OwnerList` still limit what may be done,
for staff too, as for an owned arena (`OwnerWrites` since 0.27.0 except `remove_arena_script`, `set_arena_script_enabled` with `enabled` `false`, and `wipe_arena_script_data`, which owner scripts being off never forbids ([Who may use the script ops](#who-may-use-the-script-ops))).

The zone's operator controls every arena of their zone, so a zone's group
for its operator (in ASSS-style servers, `sysop`) SHOULD have both
`zonelink_arenas` and `zonelink_features` in its global group. A zone
whose top group lacks them has staff who cannot run its zone arenas from a
site.

On a zone arena:

- a write lands where an owner write lands in an owned arena: in the
  arena's own configuration and files, the ones the zone's operator would
  edit by hand (in ASSS-style servers, the arena's folder, or for a public
  arena the folder the zone loads it from), with the same checks and
  limits. Step 1 of [Carrying out a write](#carrying-out-a-write) does not
  apply, since there is no record whose state to check; `WritesPerMinute`
  does, as the limit is the arena's;
- nor, for the same reason, does step 1 of [Carrying out an owner feature
  op](#carrying-out-an-owner-feature-op) (`wrong_state`); the rest of that
  section applies as for an owned arena, except the event (below);
- a write, an owner feature op and a control op that succeed append no
  event: the [arena log](#log-and-events) is a log of records, and a zone
  arena has none. Each is still answered with its `res`, and each but a
  dry run (of [`set_arena_settings`](#dry-run),
  [`set_arena_feature_settings`](#feature-settings-dry-run) or
  [`set_arena_zone_pack`](#set_arena_zone_pack)) is in the zone's local
  [audit log](#audit-log), done or refused, as that section says;
- `arena_content` answers with the arena's own values, map, files, packs
  and features, as for an owned arena, and `arena_controls` with its
  controls;
- what staff wrote stays with the arena. If the arena later gets a record
  through [`adopt_arena`](#adopt_arena), its new owner finds it there.

### Owner writes

Since 0.4.0. An arena's owner may change their own arena from the site:
some of its settings, its map, its level files (LVZ), a cosmetic pack of
art and sounds with no scripts and, since 0.19.0, a data-only NPC pack.
These ops are in scope `arenas`. What an owner may put in their arena this
way is cosmetic content and the settings the zone's operator lists (since
0.27.0, with [`all`](#every-setting), every setting that is not locked); an
owner adds game rules through the [owner feature ops](#owner-features), with
signed features the zone lists for owners, and since 0.27.0, when the
operator allows it, through [owner scripts](#owner-scripts) in the sandbox.

`set_arena_settings`, `set_arena_map`, `add_arena_file`, `remove_arena_file`,
`set_arena_pack`, since 0.19.0 `set_arena_npc_pack`, since 0.27.0
`set_arena_script`, `remove_arena_script`, `set_arena_script_enabled` and
`wipe_arena_script_data`, and since 0.32.0 `set_arena_timers` are the
**owner writes**; `arena_content` reads what the first six wrote, the
[script ops](#owner-scripts) that read what the next four did, and
`get_arena_timers` what the last did.

#### Owner policy

The zone's operator allows owner writes in the same section as the rest of
the [policy](#policy):

| Key | Default | Meaning |
|---|---|---|
| `OwnerWrites` | empty | Comma-separated, any of `settings`, `map`, `files`, `pack`, since 0.6.0 `bots`, since 0.19.0 `npcs` and, since 0.27.0, `scripts`: the kinds of owner write the zone allows. `files` allows both `add_arena_file` and `remove_arena_file`; `bots` allows owners [`set_bots`](#set_bots); `npcs` allows [`set_arena_npc_pack`](#set_arena_npc_pack); `scripts` allows the [script ops](#owner-scripts) that change scripts, when `OwnerScripts` is `on`, except `remove_arena_script`, `set_arena_script_enabled` with `enabled` `false`, and `wipe_arena_script_data`, which owner scripts being off never forbids ([Who may use the script ops](#who-may-use-the-script-ops)). Since 0.32.0, `timers` allows [`set_arena_timers`](#set_arena_timers). Since 0.41.0, `look` allows [`set_arena_zone_pack`](#set_arena_zone_pack). Empty: none. |
| `OwnerSettings` | empty | Comma-separated [owner settings](#owner-settings): the only settings `set_arena_settings` may change; since 0.27.0, `all` first makes [every setting](#every-setting) one. Since 0.31.0 the list may go on in `OwnerSettings2` to `OwnerSettings16` ([Several keys](#several-keys)). |
| `WritesPerMinute` | `20` | The most owner writes and, since 0.5.0, [owner feature ops](#owner-features) and, since 0.6.0, [`set_bots`](#set_bots) and, since 0.10.0, [`add_arena_comod`](#add_arena_comod) and, since 0.40.0, an owner's [discard and revive](#owner-discard-and-revive-rate) the zone begins for one arena in any 60 seconds, together, whether they succeed or fail. `0`: none. |
| `MapMaxBytes` | `2097152` | The largest map file an owner may set, in bytes. |
| `FilesMax` | `10` | The most level files an owner may add to one arena. |
| `FileMaxBytes` | `5242880` | The largest level file an owner may add, in bytes. |
| `Sources` | `https://subspacefoundation.com` | The origins the zone fetches owners' files and packs from, under the same rules as [`[Features] Sources`](#sources). |
| `FeaturesMax` | `5` | Since 0.5.0. The most [owner features](#owner-features) one arena may have. |
| `TimersMax` | `8` | Since 0.32.0. The most [timers](#owner-timers) one arena may have. |

`WritesPerMinute` and `FilesMax` are whole numbers from 0 to 65535,
`FeaturesMax` from 0 to 64, `TimersMax` from 0 to 16,
`MapMaxBytes` from 0 to 2097152 (the [`get_map`](#get_map) limit), and
`FileMaxBytes` from 0 to 8388608. A value that is not is the default, and an
entry of `OwnerWrites` that is not one of the nine words is ignored; either
way the zone tells its operator. Entries are compared without regard to case.

#### Owner settings

Each entry of `OwnerSettings` is a section, `:`, a key, a space, and a type:

- `int <min> <max>`: the value is a whole number from `min` to `max`;
- `text <max>`: the value is text of at most `max` characters;
- `bool`: since 0.14.0, the value is `0` (off) or `1` (on);
- `choice <options>`: since 0.14.0, the value is one of the options,
  written as one word with `|` between options, such as `choice 0|1|2`.

For example, `OwnerSettings = Misc:GreetMessage text 120, Ship1:InitialSpeed int 0 5000, Flag:FlagDropOnDeath bool, Soccer:Mode choice 0|1|2|3`.
Spaces around an entry and between its words are ignored; there is at least
one between the key and the type and between the type's words, and none
around the `:` or a `|`. `int`, `text`, `bool` and `choice` are written in
lower case, and a text `max` as an [int value](#values) is.

- A **section** or **key** is 1–64 characters from `A`–`Z`, `a`–`z`, `0`–`9`,
  `_` and `-`, compared without regard to case.
- `min` and `max` are written as an [int value](#values) is, from
  −2147483648 to 2147483647, with `min` at most `max`; a text `max` is from 1
  to 1024.
- A `choice` has 2–32 options, each 1–64 characters from `A`–`Z`, `a`–`z`,
  `0`–`9`, `_`, `-` and `.`, and no option twice. Options are compared
  exactly, case included, and kept in the order written.
- An entry that breaks these rules, one for a [locked
  setting](#locked-settings), and one whose section and key are those of an
  earlier entry, are ignored, and the zone tells its operator. A locked
  setting can never be an owner setting, and the packs an arena lists change
  only through [`set_arena_pack`](#set_arena_pack).

Any other setting can be listed, game settings included, so an operator
lists only what they would let any owner set: a greeting, say, or a ship's
speed, but not a setting that shapes the zone beyond the arena, gives a
player rights, or turns a check off.

##### Several keys

Since 0.31.0 a zone reads `OwnerSettings` and then `OwnerSettings2`,
`OwnerSettings3` and so on up to `OwnerSettings16`, in that order, and joins
their entries into one list, as if they were one key with commas between.
ASSS-style servers read a configuration line of at most 4096 bytes, about
120 entries, so a zone that offers more owner settings than that spreads
them over several keys.

- `OwnerSettings` is the first key. When it is absent, no later key is
  read, so the arena has no owner settings, and if any later key is
  present the zone tells its operator that it skipped them.
- Reading stops at the first number whose key is absent: with
  `OwnerSettings2` absent, `OwnerSettings3` and every later key are not
  read, and the zone tells its operator that it skipped them. An empty key
  is present: it adds no entry, and reading goes on.
- `OwnerSettings1` and a key numbered above 16, such as `OwnerSettings17`,
  are never read; when one is present the zone tells its operator.
- The rules above apply to the joined list: an entry whose section and key
  are those of an earlier entry, in the same key or an earlier one, is
  ignored, so the first wins, and the zone tells its operator.
- [`all`](#every-setting) is read only as the first word of `OwnerSettings`
  itself. In a later key it is an entry that breaks the rules, ignored, and
  the zone tells its operator.
- What the zone reports is unchanged in shape: `zone_info`'s
  `owner_settings` and `arena_content`'s `settings` list the joined entries
  in their order, so a site cannot tell how many keys the operator used.
  Wherever this page says `OwnerSettings` order, or a section and key as
  `OwnerSettings` writes them, it means the joined list.

[Owner setting text](#owner-setting-text) gives each setting keys of its
own, so it needs no such rule.

#### Locked settings

Since 0.27.0 some settings are **locked**: none is ever an owner setting,
whatever `OwnerSettings` says, by a typed entry or by [`all`](#every-setting),
because each loads or configures code, gives rights, holds a secret or
shapes the zone beyond the arena. Sections and keys are compared without
regard to case. The locked settings are:

- every [denied setting](#get_settings), including any more the zone leaves
  out of `get_settings`;
- every key in the sections `Packs`, `Modules`, `Lua`, `Npc` (whose
  [zone limits](npc.md#zone-limits) no owner may raise), `Grants`,
  `Security`, `Features`, `ZoneLink`, `OwnerSettingText`, and the section
  that holds the [policy](#policy) (in ASSS-style servers, `Arenas`);
- every key in a section named after a module the arena runs: a module its
  `[Lua] Modules` or `[Lua] NpcModules` names, the module of an
  [installed feature](#install_feature) or [owner
  feature](#owner-features) (whose settings change only through
  [`set_arena_feature_settings`](#set_arena_feature_settings), within its
  publisher's limits), and any other module of the zone's own that reads
  its settings from a section of the arena's configuration. A module's
  section is locked only while the arena runs the module, so the ops that
  add a module to an arena (an update that adds one included) [clear its
  section](#applying) first, and staff
  who add a module to an owned arena by hand clear its section in that
  arena themselves: a zone that starts a module, in an arena with a record,
  whose section the arena's own configuration already held before the module
  was named there MUST tell its operator, and SHOULD offer to clear it;
- every key whose name holds `password`, `passwd`, `secret` or `token`, in
  any section (a denied setting too, so `get_settings` never sends one);
- every setting in which the zone keeps what another op changes, if it
  keeps it in the arena's configuration: the arena's controls, privacy and
  invite list, its bots, co-mods, owner features, owner files and pack, and
  its scripts.

A zone MAY lock more settings, never fewer, and treats each as these. Before
0.27.0 an operator could list a setting that is now locked; such an entry is
now ignored, and the zone tells its operator.

#### Every setting

Since 0.27.0, `OwnerSettings` may begin with the word `all` (compared
without regard to case), alone or followed by `,` and typed entries:
`OwnerSettings = all` or `OwnerSettings = all, Ship1:InitialSpeed int 0
5000`. Then every setting of the arena is an owner setting, except the
[locked settings](#locked-settings):

- a setting a typed entry names has that entry's type, as before;
- any other has the type `text 1024`: text of at most 1024 characters with
  no control character. Results write its section and key as the arena's
  own configuration writes them when it has the setting, and otherwise as
  the change wrote them; a new setting is added after the arena's others.

A section and key are still 1–64 characters of the [owner
settings](#owner-settings) alphabet; a change whose section or key breaks
that is `bad_request` at step 4 of [Authorizing a
request](#authorizing-a-request), and one for a locked setting is
`forbidden` at step 7, as for a setting that is not an owner setting.
`all` anywhere but first is an entry that breaks the rules: it is ignored,
and the zone tells its operator. The zone's own checks of a setting's value
apply after the type's, as they do for staff: a value the zone would refuse
from staff is `bad_value` too.

With `all`, [`arena_content`](#arena_content)'s `settings` lists the typed
entries in `OwnerSettings` order and then each other setting the arena's
own configuration has that is not locked, in the order the configuration has them, with the
type `{"type": "text", "max": 1024}` and no `label`, `help` or `group`
unless the operator [sets them](#owner-setting-text); a site offers the rest
by section and key. [`zone_info`](#zone_info) says `owner_settings_all`
`true`, so a site offers an editor for any setting and shows a locked one
as locked when the zone refuses it. Owner setting text may name any setting
that is an owner setting this way.

`all` lets an owner set the game settings of their own arena; an operator
who writes it accepts that, as with listing such a setting. Locked settings
never become owner settings, so `all` gives no way to load or configure a
module, name files or packs, give anyone rights, read or change a secret,
change the zone's policy, or change who may enter.

#### Owner setting text

Since 0.14.0 the operator may give an owner setting words for players: a
**label** to show in place of its section and key, **help** that says what
it does, and a **group** that sites gather settings under (such as Teams,
Scoring or Time). They are keys of their own section (in ASSS-style
servers, `[OwnerSettingText]`), each the setting's section, `.`, its key,
`.`, and one of `Label`, `Help` or `Group`:

```ini
[OwnerSettingText]
Ship1.InitialSpeed.Label = Starting speed
Ship1.InitialSpeed.Help = How fast a Warbird moves when it spawns, in pixels per 10 seconds.
Ship1.InitialSpeed.Group = Ships
```

- Keys are compared without regard to case; spaces around a value are
  ignored.
- A label is 1–40 characters, help 1–300 and a group 1–32, none of them a
  control character.
- A key for a setting that is not an owner setting, a key whose last part
  is not one of the three words, and a value that breaks these rules are
  ignored, and the zone tells its operator.

A setting without them has none of the three; a site shows its section and
key, and puts it with the settings that have no group. Sites show groups in
the order their first setting comes in `OwnerSettings`. The words change
nothing in what an owner may set.

#### Values

A value in `set_arena_settings` is a string or `null`. A string is checked
against its owner setting's type:

- **int:** an optional `-`, then `0` or a digit `1`–`9` followed by digits,
  nothing else (so no `+`, spaces or leading zeros, and `-0` is not one),
  whose number is from `min` to `max`;
- **text:** at most `max` characters, none of them a control character;
- **bool:** exactly `0` or `1`;
- **choice:** exactly one of the options, case included.

`null` removes the setting from the arena's own configuration, so whatever
its template or the zone's defaults give applies again. It needs no check.

#### Files

A **file name** is 1–32 characters from `a`–`z`, `0`–`9`, `_` and `-`,
followed by `.lvl` for a map or `.lvz` for a level file, compared without
regard to case; the zone writes it in lower case, and anything else is
`bad_request`. It is a name in the arena's
own folder, never a path.

A **map file** passes the zone's check when:

1. if it begins with the two bytes `BM`, the 32-bit little-endian number at
   bytes 2–5 (the tileset's length) is at least 14 and at most the file's
   length, and the tiles start after that many bytes; otherwise they start
   at byte 0;
2. the tiles are a whole number of 4-byte entries, possibly none;
3. in each entry, read as a 32-bit little-endian number `v`, `x` = `v` & 0xFFF
   and `y` = (`v` >> 12) & 0xFFF are each at most 1023, and the tile
   `v` >> 24 is not 0.

A **level file** passes when:

1. it begins with the four bytes `CONT`, then a 32-bit little-endian count
   of sections from 1 to 1024;
2. each section, one after the other, is `CONT`, three 32-bit little-endian
   numbers (the section's unpacked length, a file time, and its packed
   length `n`), a name of 0–255 bytes ended by a zero byte, then `n` bytes;
3. no name holds `/`, `\` or `:`, or is `.` or `..`, or holds a byte below
   0x20;
4. nothing follows the last section;
5. the unpacked lengths of all sections add up to at most 16 MiB
   (16 777 216 bytes);
6. each section's `n` bytes are one complete zlib stream
   ([RFC 1950](https://www.rfc-editor.org/rfc/rfc1950)) that unpacks to
   exactly its unpacked length.

The zone checks 1 to 5 from the headers alone, before it unpacks anything,
and stops unpacking a section as soon as it gives more than its unpacked
length, so a file can never make it unpack more than 16 MiB.

A zone checks a file it fetched against these rules before it writes
anything, and may then also check it as its own server loads such files.

#### Who may use the owner writes

The player of a binding may use an owner write, and `arena_content`, for an
arena whose record they own; a player whose **global** group has
`zonelink_arenas` may use them for any record and, since 0.25.0, for any
[zone arena](#zone-arenas). Since 0.10.0 a
[co-mod](#co-moderators) of a record that is `active` may use
`set_arena_settings` and `arena_content` for it, and no other owner write:
since 0.27.0 not the [script ops](#owner-scripts) that change scripts
either. Since 0.28.0 these are [capabilities](#capabilities), held through
any of the player's groups that count in the arena or a [record
grant](#record-grants):
`set_arena_settings` and `arena_content` need `arena_settings` (`mod` and
up: an owner, a co-mod); `set_arena_map`, `add_arena_file`,
`remove_arena_file`, `set_arena_pack` and `set_arena_npc_pack` need
`arena_upload` (`smod` and up: an owner); the script ops that change
scripts need `arena_scripts` (`smod` and up). `zonelink_arenas` in the
global group still allows them all. Anyone else is `forbidden`.
The owner writes are also `forbidden` when their kind is not on
`OwnerWrites`, for staff too: the operator decides what may be written into
owned arenas. Since 0.27.0 the script ops are the exception: owner scripts
being off forbids adding, changing and enabling a script, never removing or
disabling one or wiping the data ([Who may use the script
ops](#who-may-use-the-script-ops)). `set_arena_settings` with a change whose section and key are not
an owner setting is `forbidden`.

In a zone that allows the scope `arenas`, an owner may also use the read ops
[`get_settings`](#get_settings), [`get_map`](#get_map) and
[`list_files`](#list_files) for an arena whose record they own and is
`active`, besides what their groups allow, and so may its co-mods. `list_files` lists the owner
files with the arena's other level files.

#### Carrying out a write

The zone carries out the end of each owner write one at a time, together
with the arena ops that change records, in the order they reach it. A write
fetches and checks its file before it takes its turn, so staff ops such as
`suspend_arena`, `archive_arena` and `transfer_arena` never wait for an
owner's fetch; when its turn comes, the zone checks step 1 again
(`wrong_state` if the record has meanwhile left `active`) and, since
0.27.0, whether each setting a `set_arena_settings` changes is still an
owner setting (`forbidden` if it has meanwhile become
[locked](#locked-settings), as a module's section does once the module is
added), and then writes.
After the checks of
[Authorizing a request](#authorizing-a-request) up to `busy`, it checks, in
this order, stopping at the first that fails:

1. the record is `active` (`wrong_state`);
2. the zone has begun fewer than `WritesPerMinute` owner writes, [owner
   feature ops](#owner-features), [`set_bots`](#set_bots),
   [`add_arena_comod`](#add_arena_comod) and, since 0.40.0, an owner's
   [discard and revive](#owner-discard-and-revive-rate), together, for the
   arena within the last 60
   seconds (`limit_reached`, `limit` `"per_minute"`). A write is **begun** when it passes this step, so a
   write that then fails counts, and one refused here does not. Staff
   writes count too, since the limit is the arena's;
3. what the op itself checks, in the order it says.

A write that fetches a file takes it only from an origin on `[Arenas]
Sources`, under every rule of [Sources](#sources) for bundles: `source_denied`,
`fetch_failed` (a response longer than the op's limit included, and the zone
stops reading there) and `hash_mismatch`; a response whose length is not the
request's `size` is `hash_mismatch` too. The whole fetch, redirects
included, gets 30 seconds rather than 60: one that takes longer is
`fetch_failed`. It keeps the bytes it checked and
writes exactly those.

Each write changes the arena all at once: the zone writes the new files
under names of its own, then puts them and the arena's new configuration in
place in one step (writing then swapping, as in renaming a file over
another). A write that fails changes nothing, and a zone that stops part way
through comes back with the arena as it was before the write or as it is
after, never a mix of the two.

A write that succeeds appends one `changed` event to the [arena
log](#log-and-events), with `by` the player, and `change` saying what
changed; a write that changes nothing (setting a value to what it already is,
say) still succeeds and appends its event. A write that fails appends
nothing.

#### `set_arena_settings`

Arguments: `name`, and `changes`, a list of 1–64 objects, each `{"section",
"key", "value"}`: a section and key as in [owner settings](#owner-settings),
and a value, a string of at most 1024 characters or `null`. Two changes to
the same section and key are `bad_request`.

Then, in order, each value is checked against its owner setting's type
(`bad_value`, with members `section` and `key` as the change wrote them, for
the first that fails). The zone then sets every value.

Result `{"arena": <name>, "settings": [...]}`: the changes in the order
given, each `{"section", "key", "value"}`, with the section and key as
`OwnerSettings` writes them. The event's `change` is `{"what": "settings",
"settings": <the same list>}`.

##### Dry run

Since 0.14.0, with `dry_run` `true` the zone says what the changes would do
and changes nothing, so a site can show an owner the difference before they
save. It checks the arguments, who may use the op and the record's state as
for a write (step 1 of [Carrying out a write](#carrying-out-a-write)), but
not `WritesPerMinute`: a dry run is not begun, not counted, appends no
event, and is in no [audit log](#audit-log), a zone arena's included. Then,
rather than stop at the first change that fails, it checks
every change:

- a change whose section and key are not an owner setting is refused with
  `forbidden`;
- one whose value fails its type is refused with `bad_value`.

Result `{"arena": <name>, "dry_run": true, "changes": [...], "refused":
[...]}`:

- `changes`: each change that would be accepted and whose value differs
  from the arena's own value, in the order given, `{"section", "key",
  "from", "to"}`: the section and key as `OwnerSettings` writes them,
  `from` the arena's own value or `null` when its configuration has none,
  and `to` the change's value. A change to the value it already has is left
  out.
- `refused`: each refused change, in the order given, `{"section", "key",
  "code"}`, with the section and key as the change wrote them.

So a write of the same changes would succeed, given the same state and
limits, exactly when `refused` is empty. A dry run with `dry_run` `false`
is a write, as before.

#### `set_arena_map`

Arguments: `name`, `file` (a file name ending `.lvl`), `url`, `sha256`, and
`size`, a whole number from 1. In order: `size` above `MapMaxBytes` is
`too_large`; the fetch, with `MapMaxBytes` as its limit; then the [map
check](#files) (`invalid_file`).

The map becomes the arena's map file, and any pending map is dropped. When
players are in the arena, it is **pending** instead: the zone puts it in use
the next time the arena has no players, and until then the arena keeps its
map, and `get_map` shows that one; a later `set_arena_map` replaces a
pending map. Staff who want a pending map in use at once can suspend the
arena, which sends its players away, and revive it. Result `{"arena": <name>, "map": {"name", "size",
"sha256"}, "pending": <boolean>}`. The event's `change` is `{"what": "map",
"name", "size", "sha256"}`.

#### `add_arena_file`

Arguments: `name`, `file` (a file name ending `.lvz`), `url`, `sha256`, and
`size`, a whole number from 1.

The arena's **owner files** are the level files added through
`add_arena_file`, in the order they were first added; the zone lists them in
the arena's level files after those it had before. Adding a file under the
name of an owner file replaces that file and keeps its place.

In order: a name that is one of the arena's other level files, not an owner
file, or since 0.29.0 begins `zlgfx-` ([Feature graphics](#feature-graphics)),
is `name_taken`; `size` above `FileMaxBytes` is `too_large`; a new name
when the arena has `FilesMax` owner files already is `limit_reached`, with
`limit` `"files"`; the fetch, with `FileMaxBytes` as its limit; then the
[level file check](#files) (`invalid_file`).

Players who enter the arena afterwards get the file as they get any level
file; a zone MAY also send it to those in the arena. Result `{"arena":
<name>, "files": [...]}`: the owner files afterwards, each `{"name", "size",
"sha256"}`. The event's `change` is `{"what": "file_added", "name", "size",
"sha256"}`.

#### `remove_arena_file`

Arguments: `name`, `file` (a file name ending `.lvz`). A name that is not an
owner file, a graphics file's included, is `no_such_file`. The zone takes the file out of the arena's
level files and deletes it. Result as for `add_arena_file`. The event's
`change` is `{"what": "file_removed", "name"}`.

#### `set_arena_pack`

Arguments: `name`, and either `url` and `sha256`, or `url` `null` (and no
`sha256`) to remove the arena's owner pack.

An owner pack holds art and sounds only: [ship sheets](ship-visual.md#ship-sheets),
skins, images and sounds that the client and the zone's own packs use as
data. It runs no code, since `cosmetic` is only the pack's own claim; client
scripts reach an arena only through features the zone lists for owners.

An arena has at most one **owner pack**, listed under `Optional` in its
[`[Packs]`](pack-format.md#zone-declaration) after the packs it had before.
With `url` `null`, the zone takes the owner pack out of the arena's list, if
it has one. Otherwise, in order:

1. the fetch, with 4 MiB (4 194 304 bytes) as its limit, the pack limit;
2. the pack's [archive checks](pack-format.md#archive-checks), with the API
   version and extension protocol the zone serves (`invalid_pack`, with
   member `check`, `{"code", "where", "message"}` as the archive check
   reports them, the same shape as a feature error's `check`);
3. the pack has no file under `scripts/` and its manifest no `entry`
   (`has_scripts`);
4. the manifest has `cosmetic = true` (`not_cosmetic`);
5. since 0.8.0, its `pack_id` starts with `owner.<name>.`, `<name>` the
   arena's name, and has more after it ([Owner pack ids](#owner-pack-ids));
   it is not that of another pack the arena lists; and the zone does not
   already serve a different archive as `<pack_id>-<version>.zip`
   (`pack_conflict`).

The zone then serves the archive as `<pack_id>-<version>.zip` and lists it
as the arena's owner pack in place of any earlier one. Since 0.5.0 it
offers it only as an [arena-only pack](#arena-only-packs): to players
entering or in that arena, never in the zone's own list.
A cosmetic pack is always optional and players may turn it off, so an owner
pack cannot keep anyone out of an arena, and with no scripts it runs nothing
in their clients. Result `{"arena": <name>, "pack":
{"id", "version", "sha256"} or null}`. The event's `change` is `{"what":
"pack", "pack": <the same>}`.

##### Owner pack ids

Since 0.8.0 the pack ids that start with `owner.` are kept for owner packs.
An owner pack's `pack_id` starts with `owner.<arena>.`, `<arena>` the name
of its arena as results write it (in lower case), and has at least one more
character: `owner.skyhall.banner` for the arena `skyhall`. An arena name is
at most 15 characters, so the prefix leaves at least 42 of a pack id's 64.

Nothing else uses the prefix: no feature bundle's pack, no pack in a site's
catalogue, no `[Packs]` entry of a zone's own configuration, global or of an
arena (other than an owner arena's owner pack, which the zone lists itself),
and no pack that a module's configuration names. A zone refuses with
`pack_conflict`:

- a feature whose pack has the prefix, at stage `checking` of
  `install_feature`, `update_feature`, `check_feature` and
  `install_arena_feature`;
- an owner pack whose `pack_id` does not start with its own arena's prefix,
  at step 5 of `set_arena_pack`;
- since 0.19.0, a feature whose own `id` has the prefix, at the same stages
  as a feature's pack: the prefix is also kept for owner NPC packs' ids;
- since 0.19.0, an owner NPC pack whose `id` does not start with its own
  arena's prefix, at step 6 of `set_arena_npc_pack`.

A zone serves and finds packs by id, and modules and other packs look them
up by id too. With the prefix kept apart, an owner pack can never take the
id of a feature's pack, whether that feature is installed yet or not, and
holders of an owner's pack are never taken for holders of a feature's; and
one owner's pack can never take another arena's.

#### `set_arena_npc_pack`

Since 0.19.0. Arguments: `name`, and either `url` and `sha256`, or `url`
`null` (and no `sha256`) to remove the arena's owner NPC pack.

An owner NPC pack is a [data-only NPC pack](feature-bundle.md#npc-packs):
a feature bundle of kind `"npcs"` with no module, whose NPC files the
zone's NPC engine reads. Nothing in it runs code, on the zone or in
clients, so it needs no signature: the operator's leave, `npcs` on
`OwnerWrites`, is what allows it. An NPC pack with hooks has a module, and
reaches an arena only as a signed feature, through the feature ops or the
[owner feature ops](#owner-features).

An arena has at most one owner NPC pack. With `url` `null`, the zone takes
it out of the arena, if it has one. Otherwise, in order:

1. the fetch, with 8 MiB (8 388 608 bytes) as its limit, the bundle limit;
2. the bundle passes [Checking a bundle](feature-bundle.md#checking-a-bundle)
   (`invalid_npc_pack`, with member `check`, `{"code", "where", "message"}`
   as the check reports it, the same shape as a feature error's `check`);
3. its `kind` is `"npcs"` and it has no module (`not_data_only`);
4. it has no pack (`has_pack`): its NPCs' looks are ship sheets that the
   zone's packs or the arena's [owner pack](#set_arena_pack) already serve;
5. it resolves against the zone in scope `"arena"`, as feature-bundle's
   [`resolve`](feature-bundle.md#operations) decides (`unmet`, with member
   `unmet` as for the feature ops): the zone has the `npc` capability, and
   every feature the bundle requires is installed;
6. its `id` starts with `owner.<name>.`, `<name>` the arena's name, and has
   more after it ([Owner pack ids](#owner-pack-ids)) (`pack_conflict`).

The zone then puts it in place of any earlier owner NPC pack, in one step:
the earlier pack's NPCs despawn and its spawners stop, and the new pack's
spawners start. It does so at once, with players in the arena or not,
where a new map waits until the arena is empty: NPCs enter and leave as
players do, and nothing a player has loaded changes. The pack runs in that
arena only, with no settings but the NPC page's standard block (it has no
module), and its NPCs count against `[Npc] MaxPerArena` and `MaxPerZone`
as any NPCs do ([NPC limits](npc.md#limits)). It is not a feature: it is
not in `list_features`, and the [audit log](#audit-log), which records the
feature ops, does not record it; the arena log does, as for every owner
write. Result `{"arena": <name>, "npc_pack": {"id", "version", "sha256"}
or null}`. The event's `change` is `{"what": "npc_pack", "npc_pack": <the
same>}`.

Since 0.19.1. Since an owner NPC pack reaches the arena without staff
review, a zone SHOULD show its operator, wherever it shows what owners
have put in their arenas (an in-game status command, an admin page, its
logs), each arena's owner NPC pack: its `id`, `version` and `sha256`, who
set it and when. An operator who finds one unwelcome can take it out with
`set_arena_npc_pack` and `url` `null` while `OwnerWrites` names `npcs`, or
in the zone's own configuration; taking `npcs` off `OwnerWrites` stops new
ones, for staff too, and leaves those already set in place.

#### `arena_content`

Arguments: `name`. Result:

| Member | Meaning |
|---|---|
| `arena` | The name. |
| `settings` | Each owner setting, in `OwnerSettings` order, `{"section", "key", "type", "value"}`: `type` `{"type": "int", "min", "max"}`, `{"type": "text", "max"}`, or since 0.14.0 `{"type": "bool"}` or `{"type": "choice", "options": [...]}` (the options in the order written), and `value` the arena's own value or `null` when its configuration has none. Since 0.27.0, with `OwnerSettings` `all`, the list is as [Every setting](#every-setting) says. Since 0.14.0 a setting also has `label`, `help` and `group`, each only when the operator [sets it](#owner-setting-text). |
| `map` | `{"name", "size", "sha256"}` of the arena's map file, or `null`. |
| `pending_map` | The same for a pending map, or `null`. |
| `files` | The owner files, as `add_arena_file` gives them. |
| `pack` | The owner pack, `{"id", "version", "sha256"}`, or `null`. |
| `npc_pack` | Since 0.19.0. The owner NPC pack, `{"id", "version", "sha256"}`, or `null`. |
| `features` | Since 0.5.0. The arena's [owner features](#owner-features), in the order they were first installed in it, each an [owner feature entry](#owner-feature-entries). |

A record whose arena does not exist yet (one that is `requested`) has no
values, map, files, packs or features. `arena_content` works in every state of the
record, changes nothing and is not counted by `WritesPerMinute`.

### Owner scripts

Since 0.27.0. When the zone's operator allows it, an arena's owner may keep
a few Lua scripts in their arena that the zone runs there: a greeting, a
custom round, a scoreboard message. They are unsigned code from players, so
the zone runs them in the [Lua sandbox](lua-sandbox.md) with the `server`
profile and a smaller surface than a feature's module has
([What a script may call](#what-a-script-may-call)), and only while the
operator keeps the switch on. A feature brings rules from a publisher the
zone trusts; an owner script brings only what that surface allows, within
one arena.

The **script ops** are in scope `arenas`: `list_arena_scripts`,
`get_arena_script`, `set_arena_script`, `remove_arena_script`,
`set_arena_script_enabled`, `arena_script_log` and
`wipe_arena_script_data`. `set_arena_script`, `remove_arena_script`,
`set_arena_script_enabled` and `wipe_arena_script_data` are owner writes:
each is carried out as [Carrying out a write](#carrying-out-a-write) says,
counts towards `WritesPerMinute`, and appends a `changed` event. The other
three only read, like `arena_content`. Owner scripts are code, so only the
arena's owner and staff change them; a [co-mod](#co-moderators) may read
them and never changes them ([Who may use the script ops](#who-may-use-the-script-ops)).

#### Script policy

| Key | Default | Meaning |
|---|---|---|
| `OwnerScripts` | `off` | `on`: owners may keep scripts, when `OwnerWrites` also names `scripts`. `off`: no owner script runs in any arena, and no script may be added, changed or enabled ([Who may use the script ops](#who-may-use-the-script-ops)). The value is compared without regard to case, spaces around it ignored. Any other value is `off`, and the zone tells its operator. |
| `ScriptStoreMaxBytes` | `65536` | The most bytes of [saved data](#script-data) one arena's scripts keep together, from 0 to 1048576. |

Both are in the same section as the rest of the [policy](#policy).
`OwnerWrites` gains the word `scripts`. A value of `ScriptStoreMaxBytes`
that is not a whole number in its range is the default, and the zone tells
its operator.

**Owner scripts are on** for the zone when `OwnerScripts` is `on` and
`OwnerWrites` names `scripts`. While they are off, no owner script runs in
any arena: turning them off stops every one at once, and turning them on
again starts the enabled scripts of arenas that are running. Scripts and
their data are kept either way, and an owner may still remove or disable a
script and wipe the data while they are off.

#### Scripts

An arena has at most **8 scripts**. Each has a **script name**: `game`, or
1–32 characters from `a`–`z`, `0`–`9`, `_` and `-` that start with a
letter, compared without regard to case and written in results in lower
case. Anything else is `bad_request` at step 4 of [Authorizing a
request](#authorizing-a-request), as is a `source` that is not a string. A script's **source** is its Lua text,
UTF-8, at most 65536 bytes (64 KiB). Each script is **enabled** or not; a
new script is enabled.

A script **runs** while owner scripts are on, the script is enabled, the
arena's record is `active` (or the arena is a [zone arena](#zone-arenas))
and the arena is running. The zone loads each running script in a sandbox
of its own, in the order of its name in byte order, `game` first, and
unloads it when any of these stops being true: suspending or archiving
the arena, or the arena stopping (a zone that closes an empty arena closes
its scripts with it), stops its scripts. A script whose load fails, or that
fails at run time often enough that the sandbox stops it, is **failed**
until its source changes, it is enabled again or the arena starts again;
the zone writes why to the [script log](#arena_script_log).

[`transfer_arena`](#transfer_arena) disables every script of the arena, so
its new owner sees what the scripts do before any of them runs again; their
data stays. Removing a co-mod changes no script, since co-mods never change
scripts. Staff who disable a script do not lock it: its owner may enable it
again, so staff who want it kept off remove it, suspend the arena, or turn
owner scripts off.

A script's **state** in results is:

- `"running"`: it runs now;
- `"stopped"`: it is enabled but does not run now (the arena is not
  running, or its record is not `active`);
- `"failed"`: it failed, as above, and has not been tried again;
- `"disabled"`: it is not enabled;
- `"off"`: owner scripts are off for the zone.

When more than one applies, `"off"` wins over `"disabled"`, which wins over
`"failed"`, which wins over `"stopped"`: a disabled script in a zone with
scripts off is `"off"`.

A **script entry** in results is `{"script", "size", "sha256", "enabled",
"state"}`: its name, the size of its source in bytes and the SHA-256 of
those bytes, whether it is enabled, and its state.

#### Checking a script

Before the zone keeps a source, it **compiles** it with the compiler of the
engine its [Lua sandbox](lua-sandbox.md) runs scripts in, whichever engine
the sandbox allows that is, as a chunk in text mode, without running it. A source that
does not compile is `compile_failed`, with member `errors`, a list of one
object `{"line", "message"}`: the line the compiler reported the first
error at, counted from 1, and its message as free text, which differs from
engine to engine. A source written in the sandbox's [language
subset](lua-sandbox.md#language) compiles on every host; one that uses more
may compile on one host and not on another. A source may also be refused
before it is compiled:

- more than 65536 bytes: `too_large`;
- not valid UTF-8, or holding a zero byte: `bad_request`;
- beginning with the byte 0x1B (a compiled Lua chunk): `bad_request`. Owner
  scripts are only ever source text, and the sandbox loads nothing else.

Compiling runs none of the script, so a source that compiles may still fail
when it loads; that is a failed script, not a refused write.

#### What a script may call

An owner script runs in the [Lua sandbox](lua-sandbox.md) with the `server`
profile and the [lua-server-api](lua-server-api.md), but its global table
starts with exactly these globals:

| Global | What an owner script has |
|---|---|
| base | `assert`, `error`, `ipairs`, `next`, `pairs`, `pcall`, `print`, `select`, `setmetatable`, `tonumber`, `tostring`, `type`, `xpcall` and `_G`: the sandbox's base without `require`. |
| `string`, `table`, `math` | As the sandbox gives them. |
| `on(event, fn)` | Every [event](lua-server-api.md#events) of the arena it runs in except `ext.data`, and `chat.message` only for public chat. |
| `server` | `message`, `arena_message`, `players`, `player`, `now`, `arena`, `prize_arena`. |
| `store` | `get`, `set`, over the arena's [script data](#script-data). |
| `player` | `set_freq`, `set_ship`, `warp`, `reset`, `prize`. |
| `score` | `add`, `get`. |
| `flags` | `take`, `list`, `place`, `give`, `remove`. |
| `balls` | `list`, `place`. |
| `command` | `add`, for commands players use in that arena. |
| `config` | `get`, `int`, reading that arena's settings, as below. |
| `hud` | Every member. Its HUD pack is the first valid one of steps 1 and 4 of [lua-server-api's list](lua-server-api.md#hud): the one the zone's configuration names for the arena, else the server's default; with neither, a call draws nothing and returns `true`. |
| `map` | `regions`, `region`, `pick`, `contains`. |

Every other global is absent (`nil`): besides everything the sandbox leaves
out, `require` (an owner script is one chunk, with no files beside it),
`timer` (an owner script runs only when its load, an event or a command
calls it, so the players' activity paces it), and `settings`, `wallet`,
`items`, `ledger`, `pstore`, `mm`, `npc`, `rpg`, `quest` and `grants`;
`server.send` and `server.send_large` are absent too, since an owner script
has no pack. Registering `ext.data` is the `runtime` error of an unknown
event. Each member works as lua-server-api defines it, except as the list below
says. A call that may return `false` checks, in this order: its arguments
(a `runtime` or `limit` error, as lua-server-api says); then the player id,
returning `false` for a player not in the arena; then this section's own
rules (the message limits, shared points), returning `false`; then the
action quota. A call that returns `false` this way counts towards no limit
or quota. The exceptions:

- **Players.** A player id an owner script is given or passes is a player
  in its own arena; any other is as a player who has left.
- **Chat.** `chat.message` runs only for public chat (`kind` `"public"`).
  Team and frequency messages never reach an owner script: its author reads
  what it prints in the [script log](#arena_script_log), and must not read
  other teams' chat that way.
- **Messages.** `server.message` and `server.arena_message` return `true`
  when the message is sent, and `server.message` to a player not in the
  arena returns `false`. An arena's scripts together send at most **5
  messages a second** of host time, counted in whole seconds as the [action
  quota](lua-server-api.md#action-quota) is; a message over that returns
  `false` and sends nothing. An arena message with a `sound` other than 0
  plays its sound only when no message of the arena's scripts played one in
  the last 10 seconds of host time (less than 10000 ms before); otherwise it
  is sent without its sound, and still returns `true`.
- **Scores.** `score.add` returns `false` and does nothing in an arena whose
  points other arenas share (in ASSS-style servers, an arena whose `General`
  `ScoreGroup` another arena also has), since points there reach beyond the
  arena.
- **Settings.** `config.get(section, key)` returns that setting of the
  arena, after its includes, as a string, or `nil`; `config.int(section,
  key, default)` returns it as lua-server-api's `config.int` does. A
  [locked setting](#locked-settings) reads as missing (`nil`, or `default`),
  whatever the arena holds. `section` and `key` are 1–64 characters of the
  [owner settings](#owner-settings) alphabet and `default` a number;
  anything else, the one-argument `config.get(key)` of a module included, is
  a `runtime` error. A change of the arena's settings reloads no owner
  script; its next read sees the change.
- **Commands.** The arena's zone modules come first: the zone loads owner
  scripts after them, a name the server or a zone module already has is
  `command.add`'s `runtime` error, and when a zone module adds a name an
  owner script added, the module's command replaces the script's.

#### Script limits

Each script has the `server` profile's limits of the sandbox on its own:
the [instruction budget](lua-sandbox.md#instruction-budget) of each call,
the [memory cap](lua-sandbox.md#memory-cap), and the wall-clock backstop of
each call. Beyond those, an arena's scripts share, all together:

- one [per-second budget](lua-sandbox.md#per-second-budget) and one
  per-second [wall-clock backstop](lua-sandbox.md#wall-clock-backstop),
  each that of a single script: a second in which the arena's scripts
  together went over either is an [overrun](lua-sandbox.md#overruns-and-disabling)
  of every script of the arena that ran in that second;
- one [action quota](lua-server-api.md#action-quota) of 100 calls a second;
- one memory total: together the arena's scripts hold at most twice the
  [memory cap](lua-sandbox.md#memory-cap) of one script (about 16 MiB). A
  call that takes them over it ends as `memory`, an overrun of the script
  that made it;
- the message limits above.

So 8 scripts cost the zone no more than one, or two in memory. A script disabled by its
overruns is failed. The zone MUST NOT let owner scripts slow the game or
its own modules: when it cannot keep up, it stops owner scripts first (each
failed, with a line in its script log), before anything else waits.

#### Script data

An arena's scripts share one `store`, the arena's **script data**: keys and
values as [saved data](lua-server-api.md#saved-data) has them, together at
most `ScriptStoreMaxBytes` bytes, the size of every key and value added up.
A `set` that would go over is a `limit` error and changes nothing. The data
outlasts its scripts: removing or changing a script keeps it, and only
`wipe_arena_script_data`, or staff deleting the arena, empties it.

#### Who may use the script ops

- `list_arena_scripts`, `get_arena_script` and `arena_script_log`:
  `arena_settings` in the arena (the owner of the arena's record, and a
  [co-mod](#co-moderators) of a record that is `active`, have it), and a
  player whose **global** group has `zonelink_arenas`, for any record and
  any [zone arena](#zone-arenas).
- `set_arena_script`, `remove_arena_script`, `set_arena_script_enabled`
  and `wipe_arena_script_data`: **`arena_scripts`** in the arena, a `smod`
  capability that the owner of the arena's record has, and a player whose
  global group has `zonelink_arenas`, for any record and any zone arena. A
  co-mod is `forbidden`: co-mods upload nothing, and a script is code.
  Since 0.28.0 a zone-wide `smod`, and a staff list `smod` for the arena,
  may change scripts too, under the same switch.

Anyone else is `forbidden`. While owner scripts are off, `set_arena_script`
and `set_arena_script_enabled` with `enabled` `true` are `forbidden`, for
staff too, at the step where a kind not on `OwnerWrites` is; removing a
script, disabling one and wiping the data are not, even when `OwnerWrites`
does not name `scripts`, so an owner can clear out an arena after the
operator turned scripts off. The three that read are never `forbidden` for
that, so a site can show what an arena has.

#### `list_arena_scripts`

Arguments: `name`. Result `{"arena": <name>, "scripts": [...], "store_bytes",
"store_max"}`: the arena's [script entries](#scripts), `game` first and the
rest in byte order of their names; the bytes its script data holds now; and
`ScriptStoreMaxBytes`. It works in every state of the record, changes
nothing and is not counted by `WritesPerMinute`.

#### `get_arena_script`

Arguments: `name`, `script`. A name the arena has no script of is
`no_such_script`. Result `{"arena": <name>, "script": <script entry>,
"source": <the source>}`. It works as `list_arena_scripts` does.

#### `set_arena_script`

Arguments: `name`, `script`, and `source`, a string. In order, after step 2
of [Carrying out a write](#carrying-out-a-write):

1. the source's checks before compiling (`too_large`, `bad_request`);
2. a new script name when the arena has 8 scripts already: `limit_reached`,
   with `limit` `"scripts"`;
3. the compile (`compile_failed`).

The source becomes the script's, under the name given; a new script is
enabled, and one that existed keeps whether it was. A script that runs is
unloaded and loaded again with the new source, and a failed one is tried
again. Result `{"arena": <name>, "script": <script entry>}`. The event's
`change` is `{"what": "script", "script": <name>, "sha256": <its source's
SHA-256>, "enabled": <boolean>}`. The event never holds the source.

#### `remove_arena_script`

Arguments: `name`, `script`. A name the arena has no script of is
`no_such_script`. The zone unloads the script if it runs and deletes it;
the script data stays. Result `{"arena": <name>, "scripts": [...]}`, the
script entries afterwards, as `list_arena_scripts` gives them. The event's
`change` is `{"what": "script", "script": <name>, "sha256": null,
"enabled": false}`.

#### `set_arena_script_enabled`

Arguments: `name`, `script`, and `enabled`, a boolean (anything else is
`bad_request`). A name the arena has no script of is `no_such_script`. Disabling a script unloads it if it runs;
enabling one loads it when it would run, a failed one included. Setting
what it already is still succeeds. Result `{"arena": <name>, "script":
<script entry>}`. The event's `change` is as for `set_arena_script`, with
the source's SHA-256.

#### `arena_script_log`

Arguments: `name`, and optionally `script`, a script name. The **script
log** keeps, for each arena, the last 50 lines its scripts wrote with
`print` and the zone wrote about them (a load failure, a run-time error,
a script the sandbox stopped). Result `{"arena": <name>, "lines": [...]}`:
those lines, oldest first, each `{"at", "script", "line"}`, `at` in seconds
since 1970-01-01 UTC and `line` at most 200 bytes of text, cut at a
character boundary; with `script`, only that script's (a name it has no
script of gives `[]`, since a removed script's lines stay until they are
pushed out). It works as `list_arena_scripts` does. A line is text from a
player's script: a site shows it as text, never as markup.

#### `wipe_arena_script_data`

Arguments: `name`, and `confirm`, a string. After step 2 of [Carrying out
a write](#carrying-out-a-write), a `confirm` that is not the arena's name,
compared without regard to case, is `bad_request`, so a site cannot wipe by
accident. The zone empties the
arena's script data. Running scripts keep running and see an empty store.
Result `{"arena": <name>, "store_bytes": 0}`. The event's `change` is
`{"what": "script_data"}`. Wiping data that is already empty succeeds and
counts towards `WritesPerMinute`, but changes nothing and, unlike other
owner writes, appends no event, so empty wipes cannot fill the public log.

### Owner features

Since 0.5.0. An arena's owner may install in their own arena a signed
feature from the zone's sources, set the settings its publisher lets owners
set, pick its pictures (since 0.29.0), and remove it again:
`install_arena_feature`, `set_arena_feature_settings`,
`set_arena_feature_graphics` and `remove_arena_feature`, the **owner
feature ops**, in scope `arenas`, and since 0.41.0
[`set_arena_zone_pack`](#set_arena_zone_pack), which sets a zone pack's
look for the arena. They change features, as the [feature
operations](#feature-operations) do, and they are owner writes in all but
name: they count towards `WritesPerMinute`, take their turn with the arena
ops and append `changed` events.

A feature may be installed this way when all of these hold:

- the zone's [`OwnerMay`](#who-may-change-features) is `listed`, and the
  feature's id is on `OwnerList`: the operator's choice;
- its bundle has an [`[owner]`](feature-bundle.md#owner) table: the
  publisher's;
- it passes every check a sysop's install does: [sources](#sources), the
  hash, the [signature](#signatures-and-keys), the bundle's checks, the
  [stages](#stages) and the [settings](#settings).

An arena's **owner features** are those installed in it with
`install_arena_feature`, until they are removed. An arena where the feature
already runs, however it got there, is `already_installed`.

**Shared installs.** A zone has one installed version of each feature, as
the feature ops say. The first owner to install a feature installs it, with
scope `"arena"` and that one arena; a later owner adds their arena to the
same install, at the same version. So an owner never changes the version
another arena runs: the request MUST name the installed version and archive
(`wrong_version`), and only staff [update](#update_feature) a feature. When
the feature is installed with scope `"zone"`, it already runs in every
arena (`already_installed`).

**Packs.** A feature that needs a client pack brings it in its bundle, as
every feature does, so an owner arena only ever offers the signed bundle's
pack, never a pack the owner supplies. An owner feature's pack is listed in
that arena's own `[Packs]` only, never in the zone's defaults or another
arena's, and always under `Optional`: whatever `pack_required` the feature
was installed with, and after every update, including one that brings a
pack the installed version did not have or one installed for other arenas
with its pack Required. So an owner feature cannot keep anyone out of an
arena. It is offered as an [arena-only pack](#arena-only-packs).

#### Arena-only packs

An owner arena's packs, its [owner pack](#set_arena_pack) and the packs of
its owner features, are **arena-only** when neither the zone's defaults nor
any arena that is not an owner arena lists them. The zone offers an
arena-only pack only to players entering or in an arena that lists it:

- it is not in the [pack list](extension-packet.md#pack_list-s2c-0x17) a
  session gets at login;
- the zone adds it to a session's list, with a [catalogue
  update](extension-packet.md#pack_list_add-s2c-0x1b), when that player
  asks to enter such an arena, before they enter, and when it is added to
  an arena a player is in;
- a player in any other arena is never sent it, so an owner's pack costs
  nothing to players who never visit.

A session's list cannot lose an entry, so a pack once added stays on that
session's list until it ends, as for any pack the zone stops listing; the
zone stops naming it when the player leaves, and adds nothing more for
them. A pack that the zone's defaults or a staff arena list is offered as
any pack is.

Since 0.17.0 the zone never offers an arena-only pack whose `pack_id` its
own pack list offers, at any version ([One pack per id](#one-pack-per-id)):
players in that arena keep the zone-wide one. The rule applies whenever the
zone would offer the pack, so once its own list stops offering that id, the
arena's pack is offered again.

#### One pack per id

Since 0.17.0. A session's [pack list](extension-packet.md#pack_list-s2c-0x17)
holds the zone's own packs from login and can never lose an entry, and a
client runs every pack on its list. So a second pack with the same
`pack_id` would run beside the first: an arena cannot take the zone's pack
away for its players, only keep a second one from being offered. The
**zone's own pack list** is the list of packs its configuration offers to
every player (in `oss-server`, global `[Packs]`), without the entries the
zone adds for installed features' packs.

- `checking` refuses a feature whose pack has a `pack_id` that the zone's
  own pack list has at another version, with `pack_conflict`: for
  `install_feature`, `update_feature`, `check_feature`, and
  `install_arena_feature` of a feature that is not installed yet. The
  message says both versions. The operator takes the entry off the zone's
  list, or installs the version of the feature whose pack matches.
- The same `pack_id` at the same version is no conflict: the zone already
  serves that archive, and the feature uses it.
- Since 0.33.0, for a pack on the zone's own list that is also an
  installed feature's pack, the **feature's flag** in an arena is how the
  feature lists the pack there: Required when `pack_required`, Optional
  otherwise, and always Optional in an arena where it is an [owner
  feature](#owner-features), whose pack is always listed under `Optional`.
  In each arena the feature runs in, the pack is offered as Required when
  the own entry or the feature's flag there is Required, and as Optional
  only when both are Optional, so in an owner arena only the own entry can
  make it Required. In every other arena the own entry's flag applies.
- The own entry is never rewritten: [`list_zone_packs`](#list_zone_packs)
  reports its flag as `required`, [`list_features`](#list_features)
  reports the feature's `pack_required` as its pack's `required`, and an
  [owner feature entry](#owner-feature-entries) reports `false`, how its
  arena lists it. Once the feature is removed, or an update leaves it with
  no pack or gives it another pack, the own entry's flag alone applies
  again; an update that keeps the pack keeps its flag, as
  [Applying](#applying) says.
- Each arena's flag is enforced when a player enters that arena, as
  [`CAPS_ACK`](extension-packet.md#caps_ack-s2c-0x02) says. The session's
  pack list carries one flag per pack: Required when any arena the player
  may enter at login has the pack as Required, Optional otherwise. The
  server's check of the arena entered decides entry, not the session's
  flag, which may say Required for a pack that arena has as Optional. A
  [cosmetic pack](pack-format.md#cosmetic-packs) or [HUD
  style](pack-format.md#hud-styles) is offered as Optional whatever either
  list says, as pack-format says.
- The entry a zone added for an installed feature's pack is not on its own
  list, so an update that brings that pack at a new version is not
  refused because of it.
- An [arena-only pack](#arena-only-packs) whose `pack_id` the zone's own
  list offers is never offered, as above. A zone whose configuration
  already lists both, because it was written by hand or before 0.17.0,
  gives its players one copy: the zone's own.

#### Numbered arenas

Since 0.44.0. No owner feature is installed, and no zone pack look is set,
in an arena whose name ends in a digit, except the public arena `0`:
`install_arena_feature` and `set_arena_zone_pack` naming one are
`name_refused`. Servers that group arenas by base name, the name without
its trailing digits, load such an arena's configuration from its base
name's (`duel2` from `duel`'s, and every public arena from the public
arenas' one), as they group the staff list's entries ([Scopes](#scopes)). A
feature written there would run in every arena of that base name, though it
was asked for one; written under the arena's own name it would never run.
An owner's powers are for their own arena only. `0` keeps the public
arenas' configuration, where [Zone arenas](#zone-arenas) puts any write to
a public arena, so a feature installed in `0` runs in every public arena.
No owner owns such an arena: a record's name is a [requestable
name](#names), which never ends in a digit. So the refusal matters for
[zone arenas](#zone-arenas), where staff use the owner feature ops.
`set_arena_feature_settings`, `set_arena_feature_graphics` and
`remove_arena_feature` need the feature to be an owner feature of the arena
already (`not_installed`), so they are not refused: a feature installed in
such an arena before 0.44.0 can still be set and removed, and an operator
can take it out.
A zone pack look already kept for such an arena can be removed only by
staff, with [`configure_zone_pack`](#configure_zone_pack) and the arena as
`target`.

#### Who may use the owner feature ops

- `install_arena_feature` and `set_arena_feature_settings`, and since
  0.29.0 `set_arena_feature_graphics` as `set_arena_feature_settings`: the
  owner of the arena's record, or a player whose **global** group has
  `zonelink_features`; and since 0.10.0 `set_arena_feature_settings` also a
  [co-mod](#co-moderators) of a record that is `active`. Since 0.28.0:
  `install_arena_feature` needs `arena_features` in the arena (`smod` and
  up: an owner) and `set_arena_feature_settings` `arena_settings` (`mod`
  and up: an owner, a co-mod), or `zonelink_features` globally. Both are
  `forbidden` when `OwnerMay` is not
  `listed` or the feature's id is not on `OwnerList`, for sysops too.
- since 0.41.0, `set_arena_zone_pack` and the read op `arena_zone_packs`:
  `arena_settings` in the arena (an owner, a co-mod of an `active`
  record), or a player whose **global** group has `zonelink_arenas` or
  `zonelink_features`; on a [zone arena](#zone-arenas), which has no
  owner, only `zonelink_features` (or the op's capability there, as that
  section says). `set_arena_zone_pack` is `forbidden` unless
  `OwnerWrites` names `look`, for staff too; `OwnerMay` and `OwnerList`
  have no say over it, since a zone pack is not a feature.
- `remove_arena_feature`: the owner (since 0.28.0, `arena_features` in
  the arena), or a player whose **global** group has
  `zonelink_arenas` or `zonelink_features`, so staff who look after arenas
  can take a feature out of one. It is allowed whatever `OwnerMay` and
  `OwnerList` say now, so an owner can always remove what they installed.

Anyone else is `forbidden`. A sysop's own feature ops act on owner arenas
as on any other: `update_feature` moves every arena to the new version,
`configure_feature` sets any setting, and `remove_feature` removes the
feature from every arena, owner arenas included. Those appear in the
[audit log](#audit-log), not in the arena log, and append no `changed`
event: the arena log records what is done to one arena through the [arena
ops](#arena-ownership) and its owner's rights, while a sysop's feature op
is a change to the zone's features that may reach many arenas at once, and
is recorded with every other such change in the audit log. A site that
shows an owner arena reads its owner features from `arena_content`.

An operator SHOULD list on `OwnerList` only features whose
[`[uses]`](feature-bundle.md#uses) they would accept in any owner's arena:
the publisher's `[owner]` decides which settings owners may set, not what
the module may do.

#### Carrying out an owner feature op

After the checks of [Authorizing a request](#authorizing-a-request) up to
`busy`, the zone checks, in this order, stopping at the first that fails:

1. the record is `active` (`wrong_state`); for `remove_arena_feature`,
   `active`, `suspended` or `archived`;
2. the `WritesPerMinute` limit, as for [owner
   writes](#carrying-out-a-write), which this op counts towards when it is
   begun here (`limit_reached`, `limit` `"per_minute"`);
3. the zone is not [blocked](#rollback) (`blocked`);
4. what the op itself checks, in the order it says.

The fetch and the `checking` stage come before the op's turn, so staff ops
never wait for them. The `installing` stage is its turn: the zone checks
step 1 again (`wrong_state`) and the op's own state checks again, then
writes the config transaction. Since 0.29.0 the state checks again
include, against the features installed then, `install_arena_feature`'s
graphics checks from its `checking` stage (`slot_clash`, `name_taken`) and
`set_arena_feature_graphics`'s, as [Feature graphics](#feature-graphics)
says, so two ops that each passed alone never both install; the `starting`
stage follows. A failure in `installing` or `starting` is [rolled
back](#rollback) as for any feature op, and the [journal](#journal) covers
them as it covers the feature ops.
Their errors have the members of [feature
errors](#errors-of-the-feature-ops). The [audit log](#audit-log) records an
op that got past step 4, as it records the ops that change features, except
a dry run, of [`set_arena_feature_settings`](#feature-settings-dry-run) or,
since 0.41.0, of [`set_arena_zone_pack`](#set_arena_zone_pack): `from`
is the version installed before it, or `null`; `to` is the version the arena
runs after it, `null` after a removal, and for a failed install the version
asked for; `sha256` is the request's archive, or the installed one.

An op that succeeds appends one `changed` event, with `by` the player and
`change` as the op says; one that fails appends nothing.

#### Owner feature settings

An owner sets only the settings that the bundle's `[owner] settings` names,
within the limits given there. A `settings` argument is an object of
setting key → text, at most 64 keys, each value at most 1024 characters,
and in `set_arena_feature_settings` a value may also be `null`. Two keys
that differ only in case are `bad_request`. They are checked as
[Settings](#settings) says, for the one arena, with these problems first:

1. each key the module's schema does not declare and that is not a [pack
   choice](#settings) (`unknown`), in byte order;
2. each other key of `settings` that `[owner] settings` does not name
   (`not_owner`), in byte order;

Since 0.18.0 a [look setting](#look-settings) is named by `[owner]` as
`look.<key>`, and is `not_owner` when `[owner]` does not name it, or it is
a `text` setting and the zone's `OwnerLookText` is `off`.

And then a value an owner gives is `invalid` when it is outside the limits
`[owner]` gives it, as well as when the schema refuses it: for a pack
choice, a value that is not one of `[owner]`'s `choices`, as well as one
that is not a layout of the pack; since 0.15.0, for a `path` pack choice,
one with fewer tiles than `[owner]`'s `min` or more than its `max`; since
0.18.0, for a look setting, a `choice` or `variant` not one of `[owner]`'s
`choices`, and an `int`, `number` or `scale` below its `min` or above its
`max`, for any team of a `per_team` value. Any problem is
`bad_settings`, listed as Settings lists them.

A `region` setting that `[owner]` names takes, besides the name of a region
the arena's map has, a **rectangle**, whoever wrote it: `rect:` followed by four whole numbers
separated by `,`, with no spaces or leading zeros, `tx1,ty1,tx2,ty2`, each
from 0 to 1023, with `tx1` at most `tx2` and `ty1` at most `ty2`. It is the
tiles from (`tx1`, `ty1`) to (`tx2`, `ty2`), both included. The zone
writes the text as given; when the module reads the setting, the zone gives
the arena a region named `<module id>:<key>`, the key as the module's
manifest spells it, of exactly those tiles, and gives the module that name
as the setting's value. That region is the arena's like a region of its map,
for that module only, and replaces a map region of that name. So an owner
can mark a flag base or a goal on any map, their own included, without
writing regions into it.

Since 0.13.0 the same goes for each name in a stage of a `staged_regions`
setting that `[owner]` names (feature-bundle 0.6.0). A stage is split at
`,` as its type says, except that a name beginning `rect:` runs to the
third `,` after it: `rect:` and its four numbers are one name, with the
form above, no spaces inside it. So `rect:0,0,9,9, gate; rect:40,40,49,49`
is two stages, the first a rectangle and the region `gate`, the second a
rectangle. Spaces around a whole name are ignored, as around any name. A
value that does not split that way, or with a `rect:` name that lacks the
form, is `invalid`; so is a stage with the same rectangle twice, as with
any name twice. When the module reads the setting, the zone gives the arena
a region named `<module id>:<key>:<stage>:<n>` for each rectangle, `<stage>`
the stage's place in the value and `<n>` the name's place in its stage, both
counted from 1, and gives the module that name in its place. In the example
the module reads `[["<module id>:<key>:1:1", "gate"], ["<module id>:<key>:2:1"]]`.

#### Owner feature entries

An **owner feature entry** is what an owner sees of one of their arena's
owner features:

| Member | Meaning |
|---|---|
| `id`, `version`, `sha256` | The installed bundle. |
| `name` | Its `name`. |
| `module` | Its module's id, or `null`. |
| `pack` | `{"id", "version", "sha256", "required"}`, or `null`; `required` is how the arena lists it, always `false`. |
| `settings` | `{key: text}`: the arena's own settings for the feature, sorted, whoever set them, pack choices included. |
| `look` | Since 0.18.0, only when the pack declares one: the pack's [look](#look-settings). |
| `state`, `error` | As in the feature's `status` for this arena in [`list_features`](#list_features). |
| `graphics` | Since 0.29.0. `{slot id: pick or null}` for each of the bundle's [graphics slots](feature-bundle.md#graphics-slots), in slot order: the arena's pick, `{"sha256", "size", "type"}`, or `null` where the slot wears its stock picture or none. `{}` for a bundle without slots. |
| `graphics_name` | Since 0.29.0. The name of the arena's [graphics file](#feature-graphics) for the feature, or `null` when it has none. |

#### Feature graphics

Since 0.29.0. A feature whose bundle declares [graphics
slots](feature-bundle.md#graphics-slots) (feature-bundle 0.12.0) wears, in
each arena it runs in, a picture for each slot: the one picked for that
arena with `set_arena_feature_graphics`, or else the slot's `stock`, or
none. The zone builds those pictures into one level file per feature and
arena, the arena's **graphics file**, and owns it:

- **Its name** is `zlgfx-`, the first 16 hex digits of the SHA-256 of the
  feature's id (its UTF-8 bytes, in lower case), and `.lvz`, in that
  arena's own folder. Names beginning `zlgfx-` are the zone's: in
  `add_arena_file` one is `name_taken`. A graphics file is not an owner
  file, so `remove_arena_file` does not find it (`no_such_file`). No owner,
  site or request names the file, and no op writes it into another arena or
  replaces a level file the zone did not build for this purpose.
- **An older owner file** that was given such a name before 0.29.0 stays
  an owner file: `remove_arena_file` removes it as any other. While an
  owner file has the name of a feature's graphics file in its arena, the
  zone does not build that file there and tells its operator, and
  `install_arena_feature` (at `checking`) and `set_arena_feature_graphics`
  (its step 6, step 5 before 0.45.0) for that feature in that arena are
  `name_taken`.
- **Its entry name.** Since 0.47.0. A client that downloads an arena's level
  files on entry knows each only by the name the arena's entry listing (core
  `0x29`) gives it, which holds 16 bytes: a graphics file's **entry name** is
  the first 16 bytes of its name (`zlgfx-` and 10 hex digits), or the first
  15 where the zone's entry listing keeps a NUL in that field. No two
  graphics files in one arena have the same entry name, so a client can
  match the file it got on entry to a [`LEVEL_FILE`](extension-packet.md#level_file-s2c-0x20)
  that names it in full. `install_arena_feature` (at `checking`) and
  `set_arena_feature_graphics` (its step 6) for a feature in an arena are
  `name_taken` while another feature running there that declares graphics
  slots has a graphics file name with the same entry name as this
  feature's; since 0.47.1, `set_arena_feature_graphics` only when some pick
  is not `null`. One whose picks are all `null` adds no new picture and
  passes step 6, though the feature may keep a file (a `null` pick is the
  slot's stock, and a slot it does not name keeps its pick); the clash
  stands all the same. A sysop's [feature ops](#feature-operations) do not check this:
  when two features in an arena have the same entry name all the same, the
  zone builds there only the graphics file of the one listed first (see
  below), leaves the other's out until one of them goes, and tells its
  operator, as for an older owner file.
- **What it holds** is the zone's to decide, since every client reads level
  files: for a `sheet` slot, its picture as that stock sheet's replacement;
  for an `object` slot, its picture and one map object with the slot's
  number, hidden until the module shows it. A slot with no picture adds
  nothing, and a feature none of whose slots has a picture has no file.
- **It is rebuilt** in the config transaction of every change to the
  feature's pictures in the arena: the feature added to the arena, a
  `set_arena_feature_graphics`, or an update (a pick is kept for a slot of
  the same id and kind in the new version that it still fits, and dropped
  otherwise). It is removed, with the arena's picks, in the transaction
  that takes the feature out of the arena. In the transaction of any op that
  adds a feature to the arena or takes one out of it, the zone also
  rebuilds the graphics file of every other feature there that the change
  makes or ends a [clash](#feature-graphics) with, an entry-name clash
  included: when one of two features with the same entry name goes, the
  other's file is built. It builds a feature's
  file in an arena when the feature starts running there, a zone-scope
  feature in an arena made later included, and builds every feature's
  files when it first runs a version that implements 0.29.0.
- **It is listed** after the arena's other level files, by the order the
  features were first installed there. Players who enter the arena
  afterwards get it as they get any level file. Before 0.45.0 a zone MAY
  also have sent it to those in the arena; since 0.45.0 it sends a rebuilt
  or removed graphics file to those in the arena only as [Live
  swap](#live-swap) says.
- **It is outside** the owner's `FilesMax`, and outside what `list_files`
  and `arena_content`'s `files` show; an [owner feature
  entry](#owner-feature-entries) names it.
- **Its check.** Since 0.45.0. A graphics file passes the zone's **graphics
  file check** when it passes the [level file check](#files) and is at most
  8 MiB (8 388 608 bytes) long. The zone holds each picture in the file as
  the bytes it checked, so a file whose pictures add up to at most 7 MiB
  (7 340 032 bytes) always passes: the rest is room for the file's headers,
  its map objects and its zlib framing. The pictures a file would hold are, for
  each slot of the feature, its pick in the arena or else its stock picture,
  by their sizes, leaving out a slot left out for a
  [clash](#feature-graphics). Every op whose config transaction would build
  a graphics file checks, before it changes anything, that the pictures of
  each file it would build add up to at most 7 MiB, and refuses with
  `file_too_large`, with `arena` the first such arena in name order, when
  one would not: [`set_arena_feature_graphics`](#set_arena_feature_graphics)
  at its step 4, from the sizes the request declares, and every other op at
  `checking`, after its other checks, among them
  [`install_feature`](#install_feature), [`update_feature`](#update_feature)
  (with the picks it keeps) and
  [`install_arena_feature`](#install_arena_feature). Since 0.46.0 an op that
  takes a feature out of an arena is never refused for this, though ending a
  [clash](#feature-graphics) can bring a slot back into another feature's
  file there: the feature goes, and that other file, if its pictures would
  then add up to more, is treated as below. So a file a committed
  transaction wrote always passes. A file the zone would build outside any
  op (a feature starting in an arena made later, or a zone's first run of
  0.29.0), or since 0.46.0 after a removal, whose pictures add up to more is
  not built: the arena has no graphics file for that feature until its
  pictures change, and the zone tells its operator. The zone builds, serves
  at entry and sends in a [live swap](#live-swap) only a file that passes
  this check. `FileMaxBytes` limits only owner files, and keeps its meaning:
  with it `0`, an owner adds no level file, and graphics files are built all
  the same.

**Pictures.** A pick names a picture as an owner write names a file:
`{"url", "sha256", "size", "type"}`, `type` `"png"` or `"bmp"`. The zone
fetches it exactly as [Carrying out a write](#carrying-out-a-write) says
for the owner writes, only from an origin on `[Arenas] Sources`, with 1 MiB
(1 048 576 bytes, feature-bundle's limit for one file in `graphics/`) as the
op's limit. It never fetches from anywhere else, and keeps and builds from
exactly the bytes it checked. It then checks the picture as feature-bundle's
[step 16](feature-bundle.md#checking-a-bundle) checks a stock picture: read
as the file `graphics/<slot id>.<type>`, its header (`graphics_image`), then
whether it fits the slot (`graphics_size`); a failure is `invalid_file`,
with `check` the feature-bundle problem. Only the header is read; a zone
that decodes a picture to build the file bounds that decoding, as for any
image. Stock pictures were checked with the bundle.

The fetches and checks come before the op's turn, as for every [owner
feature op](#carrying-out-an-owner-feature-op), so no feature change ever
waits on them: at most 16 fetches of 30 seconds each, made one after
another, before the zone takes its turn. At `installing` the zone checks the
op's steps 1 to 6, and each fetched picture as `checking` does, again
against the bundle installed then, so a feature updated meanwhile, whose
slot was narrowed or changed kind, never takes a picture that no longer
fits it.

**Clashes.** Feature-bundle checks object numbers and sheets within one
manifest. In an arena, two features that both run there may not declare
the same object number, nor slots for the same stock sheet (which would
leave the sheet's picture to chance): `install_arena_feature` refuses a
feature that would (`slot_clash`, before any pick is made), and
`set_arena_feature_graphics` refuses a picture for a slot whose number or
sheet another feature running in the arena also declares (`slot_clash`).
A sysop's [feature ops](#feature-operations) do not check this: when two
features in an arena clash all the same, the zone leaves that object, or
that sheet, out of both graphics files there until one of them goes.

The arena's other level files, the zone's or its owner's or a mode's own
`arena/` files, are not checked, and can clash all the same. A module that
shows, hides or moves its object number N shows, hides or moves object N of
those files too, and a picture for a `sheet` slot replaces whatever those files give
that sheet, because the graphics file is listed after them. A publisher
picks numbers that its mode's own files do not use; an operator whose own
level files draw a sheet that a feature on `OwnerList` declares lets
owners' pictures cover that art in their arenas, or leaves the feature off
the list.

#### Live swap

Since 0.45.0. A client granted
[`level_file_swap`](extension-packet.md#capabilities) wears a change to its
arena's graphics files at once, without entering the arena again: the zone
sends it the rebuilt file, or the file's removal, in a
[`LEVEL_FILE`](extension-packet.md#level_file-s2c-0x20). Every other
client, a Continuum client included, keeps the graphics files it got on
entry until it next enters, and is sent nothing mid-stay. The graphics file
stays the one thing every client wears: a live swap sends that file, not
another form of the picks.

- **When.** Only after the config transaction that rebuilt or removed the
  file has committed, never for one that is [rolled back](#rollback), and
  only once the change can no longer be rolled back. A swap carries exactly
  the file the transaction wrote. A removal is sent for a file a transaction
  took away: the feature taken out of the arena, or no slot of it left with
  a picture. The arena's **settled** graphics files are those of the last
  transaction that can no longer be rolled back.
- **What each client holds.** For each client granted `level_file_swap` in
  the arena, the zone keeps the state of each of the arena's graphics files
  that the client holds: the file, or none, as it got it at entry or as it
  was last sent to it.
- **At most one send a second.** In each arena, the zone starts a send at
  least 1 second (1000 milliseconds) after the last send it started there.
  The one exception, since 0.46.0, is the catch-up send that completes a
  client's entry (see **To whom**), which neither waits for the second nor
  starts one. A commit within that second waits until the second is over.
  Then, and at a commit that need not wait, the zone sends each granted
  client in the arena, for each graphics file whose settled state differs
  from the state that client holds, the settled file, or its removal; a
  client whose files are all as settled is sent nothing. So pictures changed
  many times in quick succession, by an owner trying one after another,
  reach the arena as at most one swap a second for each file, each the
  latest, and a client that holds a file that was later replaced, whenever
  it got it, is always sent the settled one. A moment at which no client is
  to be sent anything is no send, and starts no second.
- **To whom.** A client is in the arena at the moment of a send when the
  zone completed its arena entry before that moment and it has not left. A
  swap queued for a client that has not begun to go out when a newer send of
  the same file is made for that client is dropped, and only the newer one
  goes. Since 0.46.0, a change that settles while a client's entry is under
  way, after the zone took the files it serves that client, is sent to that
  client when its entry completes, in a **catch-up send**: the zone then
  sends it alone each file whose settled state differs from the one it got,
  at once, neither waiting for the arena's second nor starting one. A
  catch-up send counts in `seq` as any send does.
- **Entry.** A client entering the arena gets its graphics files as settled
  at that moment, the same state that sends use: never a file that a settled
  transaction has replaced or removed, and never one from a transaction that
  could still be rolled back. So a client never gets a file that is then
  rolled back, and one that enters while a send waits, or is on its way,
  gets the settled file at entry; what it holds is then that file, and a
  send that reaches it afterwards with the same file changes nothing, as
  `LEVEL_FILE` says.
- **Fields.** `stay` is the number of core `0x02` (entering arena) packets
  the zone has sent the client in the session, the one that completed the
  current entry included: the same count the client keeps, as `LEVEL_FILE`
  says. `seq` counts the zone's sends of that file name in that arena, from
  1, a send counting once however many clients it goes to, and only grows
  while the zone runs: a removal and a later rebuild of the same name go on
  with the count. A swap carries the file's SHA-256, its size and its bytes.
- **Checks.** The zone sends only a file that passes the [graphics file
  check](#feature-graphics), as it serves at entry; a committed file always
  does.

A client that refuses a swapped file keeps what it had and says so in its
log; a removal takes the arena back to its stock sheets and its map's own
object images, as an entry with no such file would
([`LEVEL_FILE`](extension-packet.md#level_file-s2c-0x20)). Neither changes
anything for other clients, nor for the zone.

#### `install_arena_feature`

Arguments: `name`, `id`, `version`, `url`, `sha256`, `signature`, and
`settings` (default `{}`, no `null` values). In order, as step 4 of
[Carrying out an owner feature op](#carrying-out-an-owner-feature-op):

1. since 0.44.0, the arena's name does not end in a digit, or is `0`
   (`name_refused`, [Numbered arenas](#numbered-arenas));
2. the feature does not already run in the arena, and is not installed
   with scope `"zone"` (`already_installed`);
3. when it is installed, the request's `version` and `sha256` are the
   installed ones (`wrong_version`), and it runs in fewer than 64 arenas
   (`limit_reached`, `limit` `"arenas"`);
4. the arena has fewer than `FeaturesMax` owner features (`limit_reached`,
   `limit` `"features"`).

Then the [stages](#stages), with a `progress` frame as each begins:

- **`fetching`**: as for `install_feature`. When the feature is installed,
  the zone already holds the archive the request names, checked and
  verified: it fetches nothing, and checks `signature` against the archive's
  hash and `[Features] Keys` as they are now (`signature_rejected`).
- **`checking`**, for scope `"arena"` and this arena, in this order: the
  bundle's checks (`invalid_bundle`); its `id` and `version`
  (`bundle_mismatch`); it has an `[owner]` table (`not_for_owners`); since
  0.8.0, only when the feature is not yet installed, its pack's id does not
  start with `owner.` (`pack_conflict`, [Owner pack ids](#owner-pack-ids)); it
  resolves against the zone, only when the feature is not yet installed
  (`unmet`); the settings, as [Owner feature
  settings](#owner-feature-settings) says (`bad_settings`); since 0.29.0,
  no slot of the bundle's graphics slots has an object number or a sheet
  that another feature running in the arena declares ([Feature
  graphics](#feature-graphics), `slot_clash`, for the bundle's first such
  slot in slot order, with `slot`, `object` or `sheet`, and `with` as for
  `set_arena_feature_graphics`), and no owner file there has the name of
  its graphics file, nor, since 0.47.0, another feature running there that
  declares graphics slots a graphics file of the same [entry
  name](#feature-graphics) (`name_taken`); since 0.45.0, its stock pictures add
  up to at most 7 MiB ([Feature graphics](#feature-graphics),
  `file_too_large`); and the throwaway load in this arena (`load_failed`).
- **`installing`**: the config transaction names the module in the arena,
  writes `settings` to its section there, lists the pack in the arena under
  `Optional`, writes the feature's [graphics file](#feature-graphics) there
  when it has one (since 0.29.0), and adds the arena at the end of the feature's `arenas` and
  of its owner arenas. A feature that was not installed is installed with
  scope `"arena"`, this one arena and `pack_required` `false`.
- **`starting`**: in this arena only.

Result `{"arena": <name>, "feature": <owner feature entry>}`. The event's
`change` is `{"what": "feature_installed", "id", "version"}`.

#### `set_arena_feature_settings`

Arguments: `name`, `id`, `settings` (at least one key), and since 0.30.0
`dry_run` (boolean, default `false`). With `dry_run` `false` or absent the
op is the write this section describes; with `true` it is a [dry
run](#feature-settings-dry-run). The feature MUST be
an owner feature of the arena (`not_installed`, at step 4). The arena's new
settings for it are its own with `settings` applied, a `null` removing the
key, checked as [Owner feature settings](#owner-feature-settings) says
(`bad_settings`, stage `checking`). The zone applies them in a config
transaction, reloads the module in the arena if it is running and waits as
in `starting` (`start_failed`, rolled back), as `configure_feature` does,
without `progress` frames.

Result `{"arena": <name>, "changes": [...], "feature": <owner feature
entry>}`, `changes` as for `configure_feature`. The event's `change` is
`{"what": "feature_settings", "id", "settings": {key: text or null}}`,
the `settings` argument with keys as the request spelled them.

##### Feature settings dry run

Since 0.30.0, with `dry_run` `true` the zone says what the settings would
do and changes nothing, so a site can show an owner the zone's own checks
before they apply them. It checks as for the write: [Authorizing a
request](#authorizing-a-request) up to `busy`, and steps 1, 3 and 4 of
[Carrying out an owner feature op](#carrying-out-an-owner-feature-op)
(`wrong_state`, `blocked`, `not_installed`, and `settings`' own form,
`bad_request`), which answer as errors as they would for the write. It
skips step 2: a dry run is not begun, does not count toward
`WritesPerMinute`, appends no event, goes in no [audit
log](#audit-log), writes nothing and reloads nothing. Then, rather than
answer `bad_settings`, it checks the settings as [Owner feature
settings](#owner-feature-settings) says and lists what it finds.

Result `{"arena": <name>, "id": <id>, "dry_run": true, "changes": [...],
"refused": [...]}`:

- `changes`: as the write's, each `{"key", "old", "new"}` with text or
  `null`, in byte order of the keys, for each key of `settings` whose text
  would change and that no problem names.
- `refused`: every problem, each `{"arena", "key", "problem"}`, in the
  order and form `bad_settings` lists them in.

So `refused` is empty exactly when the write would pass `checking`, given
the same state and limits. A dry run cannot tell whether the module would
then start (`start_failed`).

`busy` applies to a dry run as to any request: it is one of the 8 requests
a connection may have in progress, and it is refused while an op that
changes features is in progress. It is never the feature op in progress
that makes another op `busy`. The link has no other limit on how often a site may ask, so a site
limits its own dry runs as it limits its own checks. A zone older than
0.30.0 refuses `dry_run` here as `bad_request`, so a site can fall back to
its own checks.

#### `set_arena_feature_graphics`

Since 0.29.0. Arguments: `name`, `id`, and `picks`, an object of 1–16
keys: a slot id → a picture, `{"url", "sha256", "size", "type"}` (`url` a
string; `sha256` 64 lower-case hex digits; `size` a whole number from 1;
`type` `"png"` or `"bmp"`), or `null` to go back to the slot's stock
picture. Anything else is `bad_request`. The arena's picks afterwards are
its own with `picks` applied. In order, as step 4 of [Carrying out an owner
feature op](#carrying-out-an-owner-feature-op):

1. the feature is an owner feature of the arena (`not_installed`);
2. each key of `picks`, in byte order, is the id of one of the installed
   bundle's graphics slots (`unknown_slot`, with `slot`);
3. each picture's `size`, in byte order of the keys, is at most 1 048 576
   (`too_large`, with `slot`);
4. since 0.45.0, the pictures the arena's graphics file would hold
   afterwards, each new pick by the `size` the request declares, add up to
   at most 7 MiB ([Feature graphics](#feature-graphics), `file_too_large`,
   with `arena`);
5. each picture, in byte order of the keys, is for a slot whose object
   number, or sheet, no other feature running in the arena declares
   (`slot_clash`, with `slot`; `object` the number, for an `object` slot,
   or `sheet` the sheet's name, for a `sheet` slot; and `with` the first
   such feature's id in byte order);
6. no owner file in the arena has the name of the feature's graphics file
   there, and, since 0.47.0, when some pick is not `null` (since 0.47.1;
   before, for any picks), no other feature running in the arena that
   declares graphics slots has a graphics file of the same entry name
   (`name_taken`; see [Feature graphics](#feature-graphics)).

Then, without `progress` frames:

- **`fetching`**: each picture, in byte order of the keys, as [Feature
  graphics](#feature-graphics) says (`source_denied`, `fetch_failed`,
  `hash_mismatch`, each with `slot`);
- **`checking`**: each picture, in the same order (`invalid_file`, with
  `slot` and `check`);
- **`installing`**: the config transaction rebuilds the arena's graphics
  file for the feature and swaps it in.

The module is not reloaded. Result `{"arena": <name>, "feature": <owner
feature entry>}`. The event's `change` is `{"what": "feature_graphics",
"id", "picks": {slot id: sha256 or null}}`, with the keys as the request
gave them.

#### `arena_zone_packs`

Since 0.41.0. Arguments: `name`, an arena that exists, owned or a [zone
arena](#zone-arenas) (`not_found` otherwise, at step 5 of [Authorizing a
request](#authorizing-a-request)). Read-only, and allowed by [Who may use
each op](#who-may-use-each-op) whatever `OwnerWrites` says, so a site can
show an arena's zone pack looks before it offers to change them. Result
`{"arena": <name>, "packs": [...]}`: the zone's [own packs](#zone-packs)
that declare a [look](#look-settings), sorted by `pack_id`, each:

| Member | Meaning |
|---|---|
| `pack_id`, `version`, `sha256`, `required` | As [`list_zone_packs`](#list_zone_packs) gives them. |
| `zone` | `{key: text}`: the look values set for the zone that the pack reads, as they were given, keys in byte order. |
| `arena` | `{key: text}`: the arena's own values that the pack reads, the same way. |
| `feature` | `true` when an installed feature with the pack's `pack_id` runs in the arena: the pack's look there is that feature's [look settings](#look-settings), and the zone keeps these values without writing them ([Zone packs](#zone-packs)). Else `false`. |
| `look` | The pack's look, `{"settings", "variants"}`, as `list_zone_packs` gives it. |

A zone pack without a look is left out: nothing in it can be set.

#### `set_arena_zone_pack`

Since 0.41.0. Arguments: `name`; `pack_id`, a pack id as in
[pack-format](pack-format.md); `settings`, an object of 1–64 keys, each a
look value's name → its text, at most 1024 characters, or `null` to remove
it, two keys that differ only in case being `bad_request`; and `dry_run`
(boolean, default `false`). It sets the arena's own values for one of the
zone's packs, the values [`configure_zone_pack`](#configure_zone_pack) sets
with the arena as `target`: the two ops write the same values, and staff
see an owner's in `list_zone_packs`. It never sets the zone's values. It
takes a [zone arena](#zone-arenas) too, for staff with `zonelink_features`,
carried out as that section says: no `wrong_state` check and no event.

It is an [owner feature op](#owner-features), carried out as [Carrying out
an owner feature op](#carrying-out-an-owner-feature-op) says, and allowed
only when `OwnerWrites` names `look`. In order, as its step 4:

1. since 0.44.0, the arena's name does not end in a digit, or is `0`
   (`name_refused`, [Numbered arenas](#numbered-arenas));
2. `pack_id` is one of the zone's [own packs](#zone-packs)
   (`no_such_pack`);
3. the new values are the arena's kept values for the pack, without those
   the pack does not read, with `settings` applied, a `null` removing the
   key, checked as `configure_zone_pack` checks them for an arena target.
   Its two problems come with one between them: each key of `settings`
   that names a `text` look setting while the zone's `OwnerLookText` is
   `off`, in byte order (`not_owner`), unless the player's **global** group
   has `zonelink_arenas` or `zonelink_features`. Any problem is
   `bad_settings`, at stage `checking`.

The zone then writes the values and the stores as `configure_zone_pack`
does, in one config transaction with its journal and rollback, without
`progress` frames. A failure there is answered as for `configure_zone_pack`,
with `arena` the arena for `rollback_failed`. The [audit log](#audit-log)
entry has `id` the pack id, `from` and `to` its version and `sha256` its
archive's.

Result `{"arena": <name>, "changes": [...], "pack": <the pack's entry as
arena_zone_packs gives it afterwards>}`, `changes` as for
`configure_zone_pack`. The event's `change` is `{"what": "zone_pack",
"pack_id", "settings": {key: text or null}}`, the `settings` argument with
keys as the request spelled them.

With `dry_run` `true` it is a dry run as for
[`set_arena_feature_settings`](#feature-settings-dry-run): it checks
[Authorizing a request](#authorizing-a-request) up to `busy`, steps 1 and 3
of Carrying out an owner feature op, `settings`' own form, and
`name_refused` and `no_such_pack` above, all answered as errors, and
changes, counts, logs and
appends nothing. Then, rather than answer `bad_settings`, it lists what the
check finds. Result `{"arena": <name>, "pack_id": <pack_id>, "dry_run":
true, "changes": [...], "refused": [...]}`. `changes` is the write's, as
`configure_zone_pack` gives it: every key whose text would change, a
removed kept value the pack does not read included, over the keys
`refused` leaves out. `refused` is as for that op, and is empty exactly
when the write would pass `checking`.

#### `remove_arena_feature`

Arguments: `name`, `id`. The feature MUST be an owner feature of the arena
(`not_installed`, at step 4); when it is the last arena the feature runs in,
no other installed feature may require it (`in_use`).

In one config transaction the zone takes the module out of the arena, its
settings from the arena's section, its pack from the arena's list, and since
0.29.0 its [graphics file](#feature-graphics) and picks from the arena, and
takes the arena off the feature's arenas; when it was the last one, it
removes the feature as `remove_feature` does without `delete_data`, keeping
its saved data. It then reloads the arena's modules. The errors have
`stage` `null`. Result `{"arena": <name>, "removed": <id>}`. The event's
`change` is `{"what": "feature_removed", "id"}`.

#### Owner features over an arena's life

- **Suspended and archived:** the arena does not run, so neither do its
  features; they stay installed in it, with their settings, and show
  `stopped`. Staff may remove them; the owner may remove them too.
- **Revived:** they run again as they were.
- **Transferred:** they stay, and the new owner may change them.
- **Taken off the list:** when the operator takes a feature off `OwnerList`,
  or sets `OwnerMay` to `none`, owner features keep running; owners may no
  longer install or configure it, and may still remove it.
- **Updated by staff:** every arena moves to the new version, with its
  settings migrated, and owner arenas list its pack, if it has one, under
  `Optional`, as [Packs](#owner-features) says. An owner then sets only what the new version's
  `[owner]` names; a version without `[owner]` keeps running in their
  arena, and they may only remove it.

### Owner timers

Since 0.32.0. An arena may have up to 16 named **timers**: countdowns that
start, stop and restart on things that happen in the arena, and do
something when they run out. Players whose client holds the zone's HUD pack
see them drawn by [`HUD_TIMER`](game-hud.md#hud_timer-s2c-0x0e); everyone
else hears when one runs out in an arena message. These ops are in scope
`arenas`. [`set_arena_timers`](#set_arena_timers) is an [owner
write](#owner-writes) of the kind `timers`, and
[`get_arena_timers`](#get_arena_timers) reads what it wrote.

#### Who may use the timer ops

Both ops need the [capability](#capabilities) `arena_settings` (`mod` and
up: an owner, a co-mod), or `zonelink_arenas` zone-wide, as `arena_content`
and `set_arena_settings` do. `set_arena_timers` is also `forbidden` when
`timers` is not on `OwnerWrites`, for staff too; `get_arena_timers` is not.

#### Timers

A timer is an object with these members; the first three are required and
the others have the defaults shown.

| Member | Default | Value |
|---|---|---|
| `id` | | 1–32 characters from `a`–`z`, `0`–`9`, `_` and `-`, no two timers of an arena the same. |
| `label` | | What it counts, such as "Next wave": 1–32 bytes of UTF-8, no control character, and since 0.36.0 at least one character that is not white space. |
| `seconds` | | Its length, a whole number from 1 to 86400. |
| `place` | `{"anchor": "tc", "dx": 0, "dy": 0}` | Where the HUD's timer panel starts, as `HUD_TIMER`'s `place`: `anchor` one of `tl`, `tc`, `tr`, `ml`, `mc`, `mr`, `bl`, `bc`, `br`, and `dx` and `dy` whole numbers from −1000 to 1000. |
| `look` | `"clock"` | `"clock"` or `"bar"`. |
| `colour` | `"#ffffff"` | `#` and six digits `0`–`9`, `a`–`f`. |
| `team` | `null` | A freq from 0 to 9999: only that team's players see the timer and hear its end. `null` for everyone. |
| `start` | `["set"]` | The [triggers](#running-timers) that start it. |
| `stop` | `[]` | The triggers that stop it. |
| `restart` | `[]` | The triggers that start it again from its full length. |
| `on_end` | `[]` | 0–4 [actions](#running-timers), carried out in order when it runs out. |

`start`, `stop` and `restart` each hold 0–8 triggers. A trigger is one of
`set`, `occupied`, `empty`, `flag_win`, `ball_goal`, or `end:` and the id
of a timer of the same list; a timer's own id is allowed, so a timer that
restarts on its own end repeats. No trigger is in two of one timer's lists,
or twice in one.

An action is one of:

- `{"do": "message", "text"}`: an arena message, `text` 1–200 characters,
  none of them a control character;
- `{"do": "banner", "style", "text"}`: a
  [`HUD_BANNER`](game-hud.md#hud_banner-s2c-0x02), `style` `"info"`, `"win"`
  or `"alert"` and `text` 1–64 bytes of UTF-8 with no control character;
- `{"do": "start", "timer"}`: starts the timer of the same list with that
  id, as a `start` trigger would;
- `{"do": "reset_flags"}`: resets the arena's own flag game with no winner.

Since 0.36.0 a `label`, and a `message` or `banner` action's `text`, holds
at least one character that is not white space (Unicode's `White_Space`,
such as U+0020 SPACE or U+3000 IDEOGRAPHIC SPACE). One made only of spaces
would put a nameless timer on the HUD, or a blank message or banner in the
arena, which an owner never means: it is `bad_timer`, with `field`
`label` or `on_end`. White space at either end of a text that has more is
kept as given.

**Shape and values.** What does not have the shape above is `bad_request`:
a timer that is not an object, lacks `id`, `label` or `seconds`, or has a
member the table does not name or a member of the wrong JSON type (a string
`seconds`, a trigger that is not a string, say); and the same inside `place`
and inside an action, which have only the members shown, of those types,
and an action lacks none its kind names. A `place` may leave out any of its
members, which then take their defaults. A member of the right JSON type
whose value breaks the rules above is `bad_timer`
([`set_arena_timers`](#set_arena_timers)): a `seconds` of 0 or 1.5, an
`anchor` of `"top"`, say. An action whose `do` is a string but not one of
the four is `bad_timer` whatever else it holds, since its members are only
known from its kind.

#### Running timers

Each timer is **idle** (not shown) or **running**, counting down. A trigger
happens:

- `set`: when `set_arena_timers` has replaced the timers, and when the arena
  is loaded or restarted;
- `occupied`: when a player enters the arena and it had none;
- `empty`: when the last player leaves it. For both, a player is anyone in
  the arena in a ship or spectating; bots do not count. A timer that starts
  on `occupied` and is set while the arena has players waits for the next
  `occupied`;
- `flag_win`: when a team wins the arena's own flag game (the game its
  configuration gives, not one a module runs);
- `ball_goal`: when a goal is scored with any ball;
- `end:<id>`: when that timer runs out.

When a trigger happens, the zone goes through the timers in their order. A
timer whose `restart` has it starts again from its full length. Otherwise
one whose `stop` has it becomes idle if running, and one whose `start` has
it starts from its full length if idle (a running one goes on). A timer that
reaches 0 **runs out**: the zone carries out its `on_end` actions in order,
the timer becomes idle, and then its `end:` trigger happens. A `start`
action starts an idle timer as a `start` trigger would. Timers that reach 0
at the same moment run out one at a time, in list order, each with its
`end:` trigger carried out before the next runs out; one that a trigger
has meanwhile restarted or stopped does not run out.

No action makes a trigger happen: a `start` action is not a trigger, a
`message` or `banner` is only sent, and `reset_flags` causes no `flag_win`.
Only running out does, and a timer runs for at least a second before it can
run out again, so no chain of timers can go round within one moment.

- A `message` goes to every player in the arena, or with a `team` to that
  team's players; a `banner` goes, with the timer's team as its `freq` and
  `ms` 3000 (as `hud.banner` shows one by default), to the same players who
  hold the HUD pack, and its text as an arena message to those who don't.
- `reset_flags` ends the arena's own flag game with no winner, as a staff
  reset does, so `flag_win` does not happen. With no flag game it does
  nothing.
- A running timer is sent to players with `HUD_TIMER` as game-hud says: its
  `label`, `place`, `look`, `colour` and `team`, `total_ms` its `seconds`
  times 1000, and a `clear` when it becomes idle. A zone can never have more
  than 16 timers in an arena (`TimersMax`), so no player is ever owed more
  than game-hud's 16.
- When a timer runs out, the zone tells the players who see it but are not
  sent `HUD_TIMER` in an arena message naming its `label`, as game-hud
  says.

`set_arena_timers` first makes every running timer idle (sending each its
`clear`), then puts the new list in place, and then `set` happens. Timers
run only while the arena is live: when it stops, every timer becomes idle,
and they start again from `set` when it is loaded. A [zone
arena](#zone-arenas) runs its timers as an owned one does.

#### `get_arena_timers`

Arguments: `name`. It answers for a record in any state, as `arena_content`
does, and for a [zone arena](#zone-arenas), as do `set_arena_timers` and the
other owner writes. Result `{"arena": <name>, "timers": [...]}`: the
arena's timers in order, each with all eleven members, defaults included
(`[]` for none).

#### `set_arena_timers`

Arguments: `name`, and `timers`, a list of at most 16 [timers](#timers)
(`[]` for none), which replaces the arena's. More than 16 is `bad_request`.
After the steps of [carrying out a write](#carrying-out-a-write) up to
step 2, it checks, in this order:

1. `timers` has at most `TimersMax` timers (`limit_reached`, `limit`
   `"timers"`);
2. each timer, in order, keeps the rules of [Timers](#timers)
   (`bad_timer`, with `index`, the timer's place in `timers` from 0, and
   `field`, the first member in the table's order that breaks them; a
   repeated `id` is the later timer's `id`, and a trigger in two of a
   timer's lists, or twice in one, is the list where it comes again, in the
   order `start`, `stop`, `restart`).

Result `{"arena": <name>, "timers": [...]}`, as `get_arena_timers` would
answer afterwards. The event's `change` is `{"what": "timers", "timers":
<how many the arena now has>}`.

### Arena controls

Since 0.16.0. An arena's owner, its [co-mods](#co-moderators) and staff may
run the arena from the site, beyond its settings and content: who may enter
it and whether it is listed (its **privacy**), a **restart** now or at a set
time, and the arena's **messages**, a greeting and timed arena messages. The
**control ops** are `arena_controls`, which reads them, and
`set_arena_privacy`, `restart_arena`, `cancel_restart` and
`set_arena_messages`, which change them. They are in scope `arenas`, and
each names an arena with a [record](#records) or, since 0.25.0, a [zone
arena](#zone-arenas), which only staff may run (`not_found` otherwise, at
step 5 of [Authorizing a request](#authorizing-a-request)).

#### Control policy

The zone's operator allows them in the same section as the rest of the
[policy](#policy):

| Key | Default | Meaning |
|---|---|---|
| `OwnerControls` | empty | Comma-separated, any of `privacy`, `restart`, `messages` and since 0.40.0 `discard`: the kinds of control the zone allows. `privacy` allows `set_arena_privacy`; `restart` allows `restart_arena` and `cancel_restart`; `messages` allows `set_arena_messages`; `discard` allows an arena's owner to [`archive_arena`](#archive_arena) it (staff archive whatever the key holds). Empty: none. |
| `InvitesMax` | `50` | The most players one arena's invite list may hold. |
| `MessagesMax` | `5` | The most timed messages one arena may have. `0`: none. |
| `MessageMinSecs` | `300` | The shortest time between two sendings of one timed message, in seconds. |
| `RestartsPerHour` | `4` | The most `restart_arena` ops the zone begins for one arena in any 3600 seconds. `0`: none. |

`InvitesMax` is a whole number from 0 to 1000, `MessagesMax` from 0 to 16,
`MessageMinSecs` from 60 to 86400 and `RestartsPerHour` from 0 to 60. A
value that is not is the default, and an entry of `OwnerControls` that is
not one of those words is ignored; either way the zone tells its
operator. A zone before 0.40.0 ignores `discard`, so its owners never
discard. Entries are compared without regard to case.

#### Who may use the control ops

These rules are for the control ops only; an owner's discard, which
`OwnerControls` `discard` allows, is in [Who may use the arena
ops](#who-may-use-the-arena-ops).

- `arena_controls`: `arena_controls` in the arena (the owner of the
  arena's record has it in any state, its co-mods while it is `active`),
  and a player whose **global** group has `zonelink_arenas`.
- `set_arena_privacy`: `arena_privacy` in the arena, a `smod` capability
  the owner has, and a player whose global group has `zonelink_arenas`. A
  co-mod may not: who may come into the arena is the owner's to decide, as
  the arena itself is.
- `restart_arena`, `cancel_restart` and `set_arena_messages`:
  `arena_controls` in the arena (the owner, its co-mods while the record is
  `active`), and a player whose global group has `zonelink_arenas`.

Anyone else is `forbidden`, and so is any change op whose kind is not on
`OwnerControls`, for staff too, as for the [owner writes](#owner-policy).
Before 0.28.0 arena groups never allowed a control op; since then an arena
group allows one when it has the op's capability.

#### Controls

An arena's **controls** are what `arena_controls` answers:

| Member | Meaning |
|---|---|
| `arena` | The name. |
| `privacy` | `open`, `invite` or `hidden`, as below. A new arena is `open`. |
| `invited` | The invite list: player names in lower case, in the order they were set. It is kept whatever the privacy, and counts only while the arena is `invite`. |
| `restart_at` | When the arena's next restart is set for, in seconds since 1970-01-01 UTC, or `null` when none is. |
| `greeting` | The arena's greeting, or `null`. |
| `timed` | The arena's timed messages, in order, each `{"text", "every"}`. |

The privacy says who may enter the arena and who sees it listed:

- **`open`:** anyone may enter, and the arena is listed as any other.
- **`hidden`:** anyone may enter, by its name, but the zone leaves it out of
  the arena lists it shows players, and [`list_arenas`](#list_arenas)
  leaves it out for anyone but its owner, its co-mods, and players who may
  use the read ops that name it (its `may_edit`) or whose global group has
  `zonelink_arenas`. A hidden arena is not a secret: anyone who knows its
  name gets in.
- **`invite`:** only its owner, its co-mods, the players on its invite list,
  and the players the zone's operator lets into every arena (its staff, as
  the operator decides) may enter. Anyone else who asks to enter is refused
  and stays where they were, with a message saying the arena is invite only.
  It is left out of the lists as a hidden arena is, except that its invited
  players see it in `list_arenas` too.

When an arena becomes `invite`, or a player is taken off its list while it
is, each player in it who may no longer enter is sent to the zone's default
arena. Bots in it stay: the owner or staff put them there.

The controls belong to the arena and are kept in every state of its record
and through [`transfer_arena`](#transfer_arena), except that a record that
leaves `active` loses its pending restart. A record whose arena does not
exist yet (one that is `requested`) has the controls of a new arena.

#### Messages

- **The greeting** is sent, as a message only that player sees, to each
  player who enters the arena, after any greeting the arena's own settings
  give.
- **A timed message** is sent as an arena message to every player in the
  arena, every `every` seconds counted from when `set_arena_messages` set
  it, while the arena is live and has a player in it. A time that passes
  with no one there is skipped, not sent later.

A zone sends a message's text as it is, with the zone's usual rules for
arena messages (its chat filter, say) applied. Messages are not chat from
the owner: they do not carry the owner's name.

#### Restarting an arena

A restart ends the arena's game and starts it again from its configuration,
as if the arena had been stopped and created again: scores, flags, balls,
timers and the state of its modules start over, and every player in it is
sent into it again, as if they had just entered (the greeting included).
Its files, settings, features, bots and controls are kept. A zone SHOULD
tell the players in the arena, with an arena message, 60 seconds before a
restart set for later, and again as it happens.

A restart set for later takes place at `restart_at`, or as soon after as the
zone can. An arena that is not live then is not started for it: the restart
is dropped. Either way `restart_at` becomes `null`.

#### Carrying out a control op

The control ops that change something are carried out one at a time with
the [arena ops](#log-and-events) and the owner writes, in the order they
reach the zone. After the checks of [Authorizing a
request](#authorizing-a-request) up to `busy`, each checks, in this order,
stopping at the first that fails:

1. the record is `active` (`wrong_state`);
2. the zone has begun fewer than `WritesPerMinute` owner writes, owner
   feature ops, `set_bots`, `add_arena_comod` and control ops for the arena
   within the last 60 seconds (`limit_reached`, `limit` `"per_minute"`),
   counted as for [owner writes](#carrying-out-a-write): a control op that
   passes here is begun, from staff too;
3. what the op itself checks, in the order it says.

A control op that succeeds appends one `changed` event to the [arena
log](#log-and-events), with `by` the binding's player and `change` as each
op says; one that changes nothing still succeeds and appends its event. One
that fails changes nothing and appends nothing. Its result is the arena's
[controls](#controls) afterwards. When a restart set for later takes place,
the zone appends a `changed` event of its own, with `by` `null` and
`change` `{"what": "restarted"}`; a restart that is dropped appends nothing.

#### `arena_controls`

Arguments: `name`. Result: the arena's [controls](#controls).
`arena_controls` changes nothing and is not counted by `WritesPerMinute`.

#### `set_arena_privacy`

Arguments: `name`, `privacy` (`open`, `invite` or `hidden`), and optionally
`invited`, a list of player [names](#frames) with none twice (compared
without regard to case), which replaces the invite list; left out, the list
is kept. After the two steps of [carrying out a control
op](#carrying-out-a-control-op), it checks, in this order:

1. each name of `invited`, in order, is one the zone knows, as for
   [`add_arena_comod`](#add_arena_comod) (`unknown_player`, with `index`,
   the name's place in `invited` from 0);
2. `invited` has at most `InvitesMax` names (`limit_reached`, `limit`
   `"invites"`).

The `change` is `{"what": "privacy", "privacy": <the new privacy>,
"invited": <how many names the list now holds>}`: the names themselves are
not in the public log.

#### `restart_arena`

Arguments: `name`, and optionally `at`, a whole number, the time in seconds
since 1970-01-01 UTC. Without `at` the arena restarts now. After the two
steps of [carrying out a control op](#carrying-out-a-control-op), it checks,
in this order:

1. the zone has begun fewer than `RestartsPerHour` `restart_arena` ops for
   the arena within the last 3600 seconds (`limit_reached`, `limit`
   `"restarts"`); a `restart_arena` that passes here is begun, from staff
   too;
2. with `at`, it is later than now and at most 604800 seconds (seven days)
   from now (`bad_time`); without it, the arena is live (`not_running`).

Without `at`, the zone restarts the arena, and any restart set for later is
dropped; the `change` is `{"what": "restarted"}`. With `at`, the restart is
set for then, in place of any restart set before; the `change` is
`{"what": "restart", "at": <at>}`.

#### `cancel_restart`

Arguments: `name`. After the two steps of [carrying out a control
op](#carrying-out-a-control-op), it checks that a restart is set for the
arena (`no_restart`). The restart is dropped; the `change` is `{"what":
"restart", "at": null}`.

#### `set_arena_messages`

Arguments: `name`, and at least one of `greeting`, a text or `null` to have
none, and `timed`, a list of `{"text", "every"}` objects, which replaces the
arena's timed messages (`[]` for none). A text is 1–200 characters, none of
them a control character, and since 0.39.0 at least one of them not white
space (Unicode's `White_Space`, such as U+0020 SPACE or U+3000
IDEOGRAPHIC SPACE): a text made only of spaces would show players a blank
line. White space around other text is kept as given. `every` is a whole
number of seconds, at most 86400. A member left out is kept. After the two
steps of [carrying out a control op](#carrying-out-a-control-op), it
checks, in this order:

1. `timed` has at most `MessagesMax` messages (`limit_reached`, `limit`
   `"messages"`);
2. each `every` of `timed`, in order, is at least `MessageMinSecs`
   (`limit_reached`, `limit` `"message_secs"`, with `index`, the message's
   place in `timed` from 0).

The `change` is `{"what": "messages", "greeting": <whether the arena now has
a greeting>, "timed": <how many timed messages it now has>}`. A message's
time starts again from this op, even for a message that is unchanged.

### Bots

Since 0.6.0. An arena's owner, and staff, may see and manage the arena's
headless [bots](bots.md) from the site: `list_bots` and `set_bots`, the
**bot ops**, in scope `arenas`. They are the bots page's requests carried
over the link, so a zone answers them by the same [rules](bots.md#the-servers-rules):
the same limits, checked in the same order, the same names, teams, match
sizes and placement, and the same bots, which players holding the Bots pack
see in the arena at once. A zone that does not serve the Bots pack does not
implement them (`unknown_op`) and leaves them out of `hello`'s `ops`.

A bot op names an arena that exists (`not_found` otherwise, at step 5 of
[Authorizing a request](#authorizing-a-request)), owned or not.
Bots play only in a running arena: `list_bots` on an arena that is not live
answers no bots and no match sizes, and `set_bots` on one is `not_running`.

#### Who may use the bot ops

- The owner of the arena's record, and since 0.10.0 its
  [co-mods](#co-moderators), while it is `active`. `set_bots` from an
  owner or co-mod is also `forbidden` unless `OwnerWrites` has **`bots`**: the operator
  decides whether owners manage bots, as for every [owner
  write](#owner-policy).
- A player whose **global** group has `zonelink_arenas`, in any arena, owned
  or not, whatever `OwnerWrites` says: staff who look after arenas already
  manage bots in the game.
- Since 0.28.0, a player with **`arena_bots`** (`mod` and up) in the
  arena, through any of their groups that count there, owned or not. `set_bots` is then also
  `forbidden` unless `OwnerWrites` has `bots`, as for an owner, except when
  their **zone-wide** group has `arena_bots`: a zone-wide `mod` manages
  bots everywhere, whatever `OwnerWrites` says, while staff the staff list
  names for one arena are held to the owners' switch.

Anyone else is `forbidden`. Before 0.28.0 arena groups never allowed a bot
op; since then an arena group allows one only through `arena_bots`, so an
owner manages bots in their own arena only, never in another, and a right
to manage bots in the game that is not `arena_bots` is not a right over the
link. Over the link the player need not be in the arena or hold the pack,
and has no [burst](bots.md#the-servers-rules)
of their own: `set_bots` counts towards the arena's `WritesPerMinute`
instead, as below.

#### Bot entries

Since 0.47.0 (bots 0.5.0), the bot ops see and change only the bots
players added. An arena's [fill bots](bots.md#filling-teams), which the zone
adds and removes on its own, are no bot entries: `list_bots` leaves them out
of `bots`, `zone_bots` and `your_bots`, as `LIST`'s `max` leaves them out of
the limits, and `set_bots` never names, changes or removes one (below). A
fill bot's name is still a bot's name in the zone.

A **bot entry** is one bot as the bot ops show it:

| Member | Meaning |
|---|---|
| `name` | The bot's name, as it was added. |
| `ship` | 1 (Warbird) to 8 (Shark). |
| `behaviour` | `idle`, `roam`, `chase`, `patrol` or `guard`. |
| `team` | Its frequency, 0–9999. |
| `priority` | 1–9. |
| `state` | `joining`, `playing`, `leaving` or `waiting`, as in bots' [`LIST`](bots.md#list-s2c-0x10). |
| `by` | The player whose request added it, in lower case: the one it counts against for the per-player limit. |
| `route` | Only for `patrol`: its waypoints, `[[x, y], ...]`, tiles 0–1023, in the order it flies them. |
| `region` | Only for `guard`: the name of its map region. |
| `skill` | Since 0.11.0: its [skill](bots.md#skill), `easy`, `normal`, `hard` or `expert`; left out when the bot plays at the arena's default level (bots' skill 0, `default`). |
| `senses` | Since 0.12.0: its [senses](bots.md#senses), `human` or `machine`; left out when the bot has the arena's default senses (bots' senses 0, `default`). |

#### `list_bots`

Arguments: `name`. Result:

| Member | Meaning |
|---|---|
| `arena` | The name. |
| `bots` | The arena's bots, in the order they were added, each a [bot entry](#bot-entries). |
| `matches` | The arena's match sizes, `{"team", "size"}`, in increasing order of team. |
| `max` | `LIST`'s `max`: the most bots the arena may have now, from the [limits](bots.md#limits). |
| `limits` | `{"arena", "zone", "player"}`: the per-arena, zone-wide and per-player limits, `player` `null` when the zone states none. |
| `zone_bots` | The bots in every arena of the zone. |
| `your_bots` | The bots this binding's player has added, in every arena. |
| `skills` | Since 0.11.0: `{"default", "max"}`, the arena's default [skill](bots.md#skill) and the highest it allows, each `easy`, `normal`, `hard` or `expert`. A site offers a skill only when the answer has `skills`: a 0.10 zone has none, and refuses a `skill` member with `bad_request`. |
| `senses` | Since 0.12.0: `{"default", "machine"}`, the arena's default [senses](bots.md#senses), `human` or `machine`, and whether it allows `machine`, a boolean. An arena that does not allow `machine` has the default `human`. A site offers senses only when the answer has `senses`: a 0.11 zone has none, and refuses a `senses` member with `bad_request`. |

`list_bots` changes nothing and is not counted by `WritesPerMinute`.

#### `set_bots`

Arguments: `name`, and `changes`, a list of 1–16 objects. Each has a member
`do` and exactly the members its kind lists:

| `do` | Members | Like bots' |
|---|---|---|
| `add` | `bot` (the new bot's name), `ship`, `behaviour`, `team`, `priority`, `route` for `patrol` or `region` for `guard`, and optionally (since 0.11.0) `skill` and (since 0.12.0) `senses` | `ADD_REQ` |
| `remove` | `bot` | `REMOVE_REQ` |
| `remove_all` | none | `REMOVE_ALL_REQ` |
| `set` | `bot`, `team`, `priority`, and optionally (since 0.11.0) `skill` and (since 0.12.0) `senses` | `SET_REQ` |
| `match` | `team`, and `size` 0–16, 0 to remove the team's match size | `MATCH_REQ` |

Every member is bounded as a [bot entry](#bot-entries) gives it. `bot` is a
string of 1–20 printable ASCII characters; `route` is 1–16 waypoints, each a
list of two whole numbers 0–1023; `region` is 1–32 printable ASCII
characters with no space at either end. `skill` is `default`, `easy`,
`normal`, `hard` or `expert`: in `add`, `default` is as if it were left out;
in `set`, `default` puts the bot back on the arena's default, and leaving it
out keeps the bot's skill. A skill above the arena's highest is not an
error: the bot gets the highest, as [the bots page](bots.md#the-servers-rules)
says. `senses` is `default`, `human` or `machine`, and works the same way:
in `add`, `default` is as if it were left out; in `set`, `default` puts the
bot back on the arena's default senses, and leaving it out keeps the bot's.
`machine` in an arena that does not allow it is not an error: the bot gets
`human`. A `route` that is not `patrol`'s,
a `region` that is not `guard`'s, a `patrol` without `route`, a `guard`
without `region`, and a member the kind does not list are `bad_request`, at
step 4 of [Authorizing a request](#authorizing-a-request). The site always
names a new bot: over the link the zone never chooses a name, so what the
site shows is what the zone made.

After the checks of [Authorizing a request](#authorizing-a-request) up to
`busy`, the zone checks, in this order, stopping at the first that fails:

1. the arena is live (`not_running`);
2. the zone has begun fewer than `WritesPerMinute` owner writes, owner
   feature ops, `set_bots` and `add_arena_comod` for the arena within the
   last 60 seconds
   (`limit_reached`, `limit` `"per_minute"`), counted as for [owner
   writes](#carrying-out-a-write): a `set_bots` that passes here is begun,
   from staff too;
3. each change, in the order given, against the arena as the changes before
   it left it:
   - `add`, `set` and `match` for the spectators' team: `bad_team`;
   - `add`: the [limits](bots.md#limits) in their order: the zone-wide limit
     0 (`bots_off`), the arena or the zone full (`limit_reached`, `limit`
     `"bots"`), the player's own limit (`limit_reached`, `limit`
     `"bots_per_player"`); then the [name rules](bots.md#bot-names)
     (`name_refused`); a name a player the zone knows, or any bot in the
     zone, already has (`name_taken`), a fill bot's too; and for `guard`, a
     region the arena's map does not have, compared exactly
     (`no_such_region`). Since 0.47.0 the arena and the zone are full only
     when the bots players added fill the limit by themselves, as for
     `ADD_REQ`: otherwise the zone takes a fill bot out to make room when it
     makes the change;
   - `remove` and `set`: a name no bot of the arena has, compared without
     regard to case (`no_such_bot`), a fill bot's too;
   - `match`: a ninth team's match size (`limit_reached`, `limit`
     `"matches"`); changing or removing one never is;
   - `remove_all` always passes, and since 0.47.0 removes only the bots
     players added.

A change that fails is the error, with the member `index`, its place in
`changes` from 0, and **nothing changes**: `set_bots` is all or nothing.
Otherwise the zone makes every change, as the bots page says for each
request, and then places the arena's bots again, once, as [Making room for
pilots](bots.md#making-room-for-pilots) says: a bot added in this request is
`joining` if it is to play and `waiting` if not; the others step aside or
come back as that section says. A bot added and removed in the same request
was never there.

The bots' codes become these errors:

| Bots code | Error |
|---|---|
| 1, not allowed | `forbidden` |
| 2, too fast | `limit_reached`, `limit` `"per_minute"` |
| 3, full | `limit_reached`, `limit` `"bots"` |
| 4, bad name | `name_refused` |
| 5, name taken | `name_taken` |
| 6, no such bot | `no_such_bot` |
| 7, unavailable | `bots_off` |
| 8, no such region | `no_such_region` |
| 9, too many match sizes | `limit_reached`, `limit` `"matches"` |
| 10, bad team | `bad_team` |
| 11, your limit | `limit_reached`, `limit` `"bots_per_player"` |

Result: what `list_bots` answers for the arena afterwards. When the arena
has a record, the zone appends one `changed` event, with `by` the player and
`change` `{"what": "bots", "added", "removed", "set", "matches"}`: the names
added, the names removed (by `remove_all` too, each as the zone had it), the
names given a new team or priority (or, since 0.11.0, a `skill`, or since 0.12.0, `senses`), and each match size set,
`{"team", "size"}`, size 0 for a removal, each list in the order of
`changes`. An arena without a record has no log, and its changes append
nothing.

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
| `not_installed` | No such feature is installed. Since 0.2.0. |
| `no_such_pack` | The pack is not one of the zone's own packs: not on its list, or left out after pack-format's checks. Since 0.23.0. |
| `already_installed` | The feature is already installed; use `update_feature`. |
| `not_newer` | The update's version is not newer than the installed one. |
| `not_placed` | The feature does not run in that arena, or `"zone"` for a feature with scope `"arena"`. |
| `in_use` | Other installed features require this one. |
| `source_denied` | The URL is not on `[Features] Sources`. |
| `fetch_failed` | The bundle could not be fetched. |
| `hash_mismatch` | The fetched archive's SHA-256 is not the request's. |
| `signature_rejected` | The bundle is not signed by a key the zone trusts. |
| `invalid_bundle` | The bundle fails its checks. |
| `bundle_mismatch` | The bundle's id or version is not the request's. |
| `unmet` | The bundle does not resolve against the zone. |
| `bad_settings` | The settings do not fit the module's schema. |
| `load_failed` | The module failed in a throwaway host. |
| `start_failed` | The module did not start in a running arena; the change was rolled back. |
| `rollback_failed` | A rollback failed; the zone is now blocked. |
| `blocked` | The zone is blocked after a failed rollback until its operator clears it. |
| `name_refused` | The name is not a requestable name, or it is reserved. Since 0.3.0. Since 0.44.0 also `install_arena_feature` and `set_arena_zone_pack` in an arena whose name ends in a digit, other than `0` ([Numbered arenas](#numbered-arenas)). |
| `name_taken` | The name clashes with an arena or a record, or with a level file (`add_arena_file`), or since 0.29.0 an owner file has a feature's graphics file name, or since 0.47.0 another feature's graphics file has the same entry name ([Feature graphics](#feature-graphics)). |
| `limit_reached` | A limit of the policy is reached; `limit` says which, `"per_player"` or `"per_day"`, since 0.4.0 `"per_minute"` or `"files"`, since 0.5.0 `"features"` or `"arenas"`, since 0.6.0 one of the [bots' limits](#set_bots), `"bots"`, `"bots_per_player"` or `"matches"`, since 0.10.0 `"comods"`, or since 0.16.0 one of the [control limits](#arena-controls), `"invites"`, `"messages"`, `"message_secs"` or `"restarts"`, or since 0.27.0 `"scripts"`, or since 0.32.0 `"timers"`. |
| `wrong_state` | The record is not in a state the op acts on, a transfer names the owner, or since 0.10.0 `add_arena_comod` names the owner or a co-mod. |
| `unknown_player` | The zone knows no player of that name. |
| `occupied` | Players are in the arena. |
| `bad_value` | A setting's value does not fit its type; `section` and `key` say which. Since 0.4.0. |
| `bad_timer` | Since 0.32.0. A timer breaks the rules of [Timers](#timers); `index` and `field` say which. |
| `invalid_file` | A fetched map or level file fails its check. |
| `invalid_pack` | A fetched pack fails its archive checks; `check` says how. |
| `has_scripts` | The pack has scripts; an owner pack may not. |
| `invalid_npc_pack` | Since 0.19.0. A fetched NPC pack fails its bundle checks; `check` says how. |
| `not_data_only` | Since 0.19.0. The bundle is not a data-only NPC pack: it is not of kind `"npcs"`, or it has a module. |
| `has_pack` | Since 0.19.0. The NPC pack has a pack; an owner NPC pack may not. |
| `not_cosmetic` | The pack's manifest does not say `cosmetic = true`. |
| `pack_conflict` | The arena lists another pack with that id, or the zone serves a different archive under that name. Since 0.8.0 also a pack id that breaks the [owner pack id](#owner-pack-ids) rule: a feature's pack that starts with `owner.`, or an owner pack that does not start with its own arena's `owner.<arena>.`. Since 0.17.0 also a feature's pack whose id the zone's own pack list has at another version ([One pack per id](#one-pack-per-id)). |
| `no_such_file` | The arena has no owner file of that name. |
| `owner_route_removed` | An owner sent a feature op; since 0.5.0 owners use the [owner feature ops](#owner-features). |
| `not_for_owners` | The bundle has no `[owner]` table, so its publisher does not allow owners to install it. |
| `wrong_version` | The feature is installed at another version or from another archive; an owner arena uses the installed one. |
| `not_running` | The arena is not live, so it has no bots (since 0.6.0) or, since 0.16.0, cannot restart now. |
| `bots_off` | The zone allows no bots (its zone-wide limit is 0). |
| `bad_team` | The team is the spectators'. |
| `no_such_bot` | The arena has no bot of that name. |
| `no_such_region` | The arena's map has no region of that name. |
| `not_comod` | The player is not a co-moderator of the arena. Since 0.10.0. |
| `bad_time` | A restart's `at` is not in the next seven days. Since 0.16.0. |
| `no_restart` | No restart is set for the arena. Since 0.16.0. |
| `compile_failed` | Since 0.27.0. A script's source does not compile; `errors` says where. |
| `no_such_script` | Since 0.27.0. The arena has no script of that name. |
| `unknown_slot` | Since 0.29.0. The feature has no graphics slot of that id; `slot` says which. |
| `slot_clash` | Since 0.29.0. Another feature running in the arena declares the same object number or stock sheet; `object` or `sheet`, and `with`, say which. |
| `file_too_large` | Since 0.45.0. A graphics file the op would build would hold pictures adding up to more than 7 MiB, so it could fail the [graphics file check](#feature-graphics); `arena` says where. |

Errors the [harness operations](#harness-operations) report, as the
conformance vectors expect them:

- **`malformed`**: not a JSON object, or a member missing, of the wrong type, or
  out of range.
- **`oversize`**: the frame is over the size limit.
- **`unknown_type`**: `type` names no frame on this page.
- **`bad_token`**, **`bad_mac`**, **`not_bound`**, **`expired`**,
  **`too_far`**, **`before_start`**, **`replayed`**: since 0.26.0, the
  [checks of a chat token](#checking-a-token) that failed. They are not
  sent to anyone: to the player each is a wrong password.

## Harness operations

The vectors drive fifteen pure functions, so a harness needs no network.

- **`parse_frame`**: input `{"text": <string>, "max_bytes": <integer, optional>}`.
  Parse one frame as a receiver would, with a limit of `max_bytes` (4 194 304
  when absent). Result: the frame with only the members this page defines for
  its type, `args` filled in as `{}` when absent. Errors `oversize`,
  `malformed`, `unknown_type`.
- **`normalize_code`**: input `{"code": <string>}`. Result `{"code": <normal
  form>}`. Error `malformed`.
- **`auth_proof`**: input `{"secret": <64 hex>, "zone_id": <string>, "nonce":
  <string>}`. Result `{"proof": <64 hex>}`.
- **`catch_up`**: what a zone sends after a `ready`. Input `{"ready": <the
  ready frame's text>, "records": [...], "log": [...]}`, the records and log
  as for `answer`. Result `{"frames": [...]}`: the `arena_event` frames the
  zone [catches up](#catching-up) with, in order (`[]` when the frame has no
  `arena_after`). A `ready` that `parse_frame` would refuse is that error.
- **`zone_facts`**: what a site reads from a `zone_info` result to resolve
  bundles. Input `{"info": <the result object>}`. Result `{"reported": true,
  "server_api", "capabilities", "modules"}` when all three members are present
  and valid by [`zone_info`](#zone_info)'s rules, or `{"reported": false}`
  when none is present. One or two of them present, or any of them invalid,
  is the error `malformed`, which a site treats as not reported. Other
  members are not looked at.
- **`join_link`**: since 0.7.0, the link a site gives a player to join an
  arena. Input `{"info": <a zone_info result>, "arena": <an arena name>}`.
  Result `{"url": <the link>}` by [`zone_info`](#zone_info)'s `play_url`
  rules, or `{"url": null}` when `play_url` is absent, not a string, or
  breaks them. It is never an error. Other members are not looked at.
- **`chat_token`**: since 0.26.0, the [chat token](#token-form) a site
  makes. Input `{"secret": <64 hex>, "binding": <identifier>, "name":
  <string>, "expires": <integer>, "nonce": <32 hex>}`. Result `{"token":
  <string>}`.
- **`check_chat_token`**: since 0.26.0, a zone's [checks](#checking-a-token)
  of a token. Input `{"secret": <64 hex>, "bindings": {<binding id>:
  <player name>}, "name": <the login's name>, "token": <string>, "now":
  <integer>, "started": <integer>, "used": [<nonces already accepted>]}`.
  Result `{"binding": <the token's binding>, "nonce": <its nonce>,
  "keep_until": <its expires>}`: what the zone records. Errors as the checks
  name them.
- **`owner_script`**: since 0.27.0, one [owner script](#owner-scripts)
  running in its arena. Input and result as the sandbox's
  [`run`](lua-sandbox.md#operations), with `profile` `"server"` and the
  [lua-server-api](lua-server-api.md#operations) test host, except that the
  script has only the globals of [What a script may call](#what-a-script-may-call),
  and those members work as that section says. `host` also has:
  - `settings`: the arena's settings, `[{"section", "key", "value"}]` as
    the `answer` harness's arenas have them (default `[]`), which `config`
    reads; the host's `config` member is not used. A setting is locked by
    the rules of [Locked settings](#locked-settings), a module the arena
    runs being one its `Lua` `Modules` or `NpcModules` names (names
    separated by `,` and spaces);
  - `shared_score`: `true` when the arena's points are shared with another
    arena (default `false`).

  The script is the only one in its arena, so the message limits are its
  own. A message over the limit records no effect; an arena message whose
  sound is not played records `{"arena_message": text}`, as one without a
  sound does.
- **`rights`**: since 0.28.0, what [`my_rights`](#my_rights) answers. Input:
  - `group_defs`: group name → `{"level", "capabilities"}`, the zone's
    group definitions, each `level` one of the four and each capability a
    name; a group not in it has level `default` and no capabilities, and
    `arenaowner` and `arenacomod` rank as `smod` and `mod` whatever their
    `level`;
  - `staff`: `{"global", "arenas"}`, the staff list's entries for the
    player: `global` a group name or `null` (then `default`), `arenas`
    arena name → group name (default `{}`). Since 0.28.1 an arena takes the
    entry for its base name, `(public)` for an all-digit name, and an entry
    under a name that ends in a digit never counts ([Scopes](#scopes));
  - `records`: the zone's records, as for `answer` (default `[]`);
  - `player`: the player's name, in lower case.

  Result: the `my_rights` result. It is never an error. A `rights` result
  or `my_rights` answer in a vector file written before 0.34.0 has no
  `staff` in its entries, and is compared without it.
- **`may`**: since 0.28.0, whether step 7 of [Authorizing a
  request](#authorizing-a-request), `forbidden`, lets a request through, by
  [Who may use each op](#who-may-use-each-op). Input: that of `rights`,
  and:
  - `op` and `args`: the request's op and arguments (`args` default `{}`),
    the arena being `args`'s `name` or, for the read ops, its `arena`;
  - `policy`: `{"owner_writes", "owner_controls", "owner_scripts"}` as the
    configuration's text (defaults `""`, `""` and `"off"`);
  - `owner_may` (`"none"` when absent) and `owner_list` (`[]` when absent).

  Result `{"answer": "allowed"}`, `{"answer": "forbidden"}` or, for a
  feature op as [Who may change features](#who-may-change-features) says,
  `{"answer": "owner_route_removed"}`. The checks before step 7 and the
  checks of what a request carries (a `set_arena_settings` change that is
  not an owner setting, say) are not looked at: the arguments are taken as
  valid and the arena as existing. An `op` that is not an op of this page
  is the error `malformed`.
- **`shown_level`**: since 0.37.0, the level a zone sends for one player
  in [`STAFF_LEVELS`](extension-packet.md#staff_levels-s2c-0x1f), by
  [Showing staff levels](#showing-staff-levels). Input: that of `rights`,
  and `show_levels`, `ShowLevels` as the configuration's text (absent:
  `none`). Only the zone-wide group counts, so `staff`'s `arenas` and the
  `records` never change the result. Result `{"level": <0–3>}`: 0 none,
  1 mod, 2 smod, 3 sysop. It is never an error.
- **`trusted_login`**: since 0.38.0, the user login a zone sends its
  biller, by [Token logins through a
  biller](#token-logins-through-a-biller). Input: `login_hex`, the
  `S2B_USER_LOGIN` the zone builds for the player, and `token_passed`,
  whether the login is a chat token's that passed. Result `{"login_hex":
  ...}`, the login sent: with `token_passed`, byte 1 set to 0, bytes 38–69
  to 0 and bytes 80–81 to `54 5a`; without it, the login as given, except
  that bytes 80–81 holding `54 5a` become the timezone's sign bits (`ff
  ff` when the 16-bit timezone at offset 78 is negative, `00 00`
  otherwise). A login shorter than 86 bytes, or whose type byte is not
  `0x04`, is the error `malformed`.
- **`live_swaps`**: since 0.45.0, the
  [`LEVEL_FILE`](extension-packet.md#level_file-s2c-0x20) frames a zone
  sends, by [Live swap](#live-swap). Input: `files`, `{arena: {file name:
  sha256 hex}}`, each arena's settled graphics files before the first commit
  (default `{}`); `commits`, in time order, each `{"at", "arena", "name",
  "sha256"}`: at `at` milliseconds, a transaction settled, leaving the
  arena's graphics file `name` with that SHA-256, or removing it (`sha256`
  `null`); and `clients`, each `{"pid", "granted", "arena", "entered",
  "left"}`: a client, whether it was granted `level_file_swap`, the arena it
  was in, and when it entered and left it (`left` `null` while it stays),
  and since 0.46.0 optionally `"taken"`, when the zone took the files it
  serves that client at entry, at most `entered` (default `entered`). Every
  file is taken to pass the checks. A client is in the arena at `at` when
  `entered` < `at` and `left` is `null` or greater than `at`; at entry it
  holds the arena's files as settled by every commit at or before `taken`,
  and afterwards what it was last sent. Where those differ from the files
  settled by every commit at or before `entered`, the zone makes a catch-up
  send at `entered` of each file that differs, to that client alone, which
  neither waits for the arena's second nor starts one. Result `{"sends":
  [...]}`, in time order, then by arena and name in byte order, each `{"at",
  "arena", "name", "seq", "action", "sha256", "to"}`: `action` `"swap"` or
  `"remove"`, `sha256` `null` for a removal, and `to` the pids it goes to,
  ascending, never empty; sends at the same `at`, arena and name in `seq`
  order. Commits at the same `at` all count before that moment's send. It is
  never an error.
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

  Result: the `res` frame. `ops` in `zone_info` is the fifty-eight ops of
  this page other than the [bot ops](#bots), in the order of their
  headings (since 0.29.0 `set_arena_feature_graphics` after
  `set_arena_feature_settings`) (since 0.41.0 `arena_zone_packs` and
  `set_arena_zone_pack` after `set_arena_feature_graphics`) (since 0.28.0
  `my_rights` after `list_files`) (since 0.27.0 the seven [script
  ops](#owner-scripts) after
  `arena_content`) (since 0.23.0 `list_zone_packs` and `configure_zone_pack` after
  `feature_log`), followed by `list_bots` and `set_bots` when the input has
  `bots` (below). After `transfer_arena` come `adopt_arena` (since 0.20.0),
  `create_arena`, `set_arena_limit` and `list_arena_limits` (since 0.21.0),
  then `add_arena_comod` and `remove_arena_comod` (since 0.10.0).
  Since 0.16.0 the [control ops](#arena-controls) follow
  `remove_arena_feature` (since 0.32.0 after `get_arena_timers` and
  `set_arena_timers`, which follow it), and since 0.19.0
  `set_arena_npc_pack` follows
  `set_arena_pack`. A `zone_info` case whose `scopes`
  include `features` also has the feature op inputs `server`, `installed`
  and `modules` below, from which the zone reports `server_api`,
  `capabilities` and `modules` (each installed feature's module, and the
  `modules` input). The `message` of an error object is
  free text, so the harness writes it as `""` and the vectors compare codes
  only, with the other members of [feature errors](#errors-of-the-feature-ops).

  For a [feature op](#feature-operations) the input also has:
  - `server`: `{"server_api", "capabilities": {name: version}}`;
  - `sources`: the zone's `[Features] Sources` (default the Foundation site);
  - `keys`: the zone's `[Features] Keys`, in hex;
  - `installed`: the installed features, each `{"bundle_file", "scope",
    "arenas", "settings", "pack_required", "status_errors": {arena: text},
    "log": [lines]}`, the last two optional;
  - `modules`: module id → `null`, for modules the zone runs without a
    feature (default `{}`);
  - `fetch`: url → `{"archive_file"}` or `{"status": <integer>}`; a url not
    in it is not reachable;
  - `load_errors`: bundle SHA-256 → {arena: text}, the throwaway host's
    errors; `start_errors`: bundle SHA-256 → {arena: text}, a running arena's
    load errors; `"timeout"` as the text means no answer in 10 seconds;
  - `changing`: whether an op that changes features is in progress
    (default `false`); `blocked`: whether the zone is blocked (default
    `false`); `rollback_fails`: whether a rollback in this op fails
    (default `false`);
  - each arena may have `public` (default `false`) and `regions` (default
    `[]`).

  The result is then `{"frames": [...], "after": {"features", "blocked",
  "audit"}}`, with `stores` too since 0.9.0 when a feature installed before
  or after the op has [pack choices](#settings): the
  `progress` frames and the `res` frame the zone sends, in order, and then
  `features` and `blocked` as `list_features` would answer, and `audit`, the [audit
  log](#audit-log) entries the op wrote, each `{"binding", "name", "op",
  "id", "from", "to", "sha256", "result"}` (`from` and `to` versions or
  `null`; `name` in lower case). `stores` is `{arena: {pack_id: {key:
  value}}}`: the `feature.` keys and, since 0.18.0, `look.` keys in every arena's
  [stores](#pack-choices-in-the-store) after the op, listing only the arenas
  and packs that have one. Before the op, the stores hold the keys that the
  `installed` features' settings give. Since 0.27.0 an arena's `settings`
  in a section named for the module an op [adds](#applying) to that arena,
  compared without regard to case, are keys its own configuration held
  there before; the op neither checks nor keeps them, so `features` shows
  only what the op wrote.

  A feature op case may also have `owner_may` (`"none"` when absent) and
  `owner_list` (`[]` when absent), the zone's [`OwnerMay` and
  `OwnerList`](#who-may-change-features), since 0.18.0 `owner_look_text`
  (`"on"` when absent), the zone's `OwnerLookText`, and `records`, below. Since
  0.17.0 it may also have `zone_packs`, the zone's [own pack
  list](#one-pack-per-id): `{"required": [...], "optional": [...]}`, each
  entry `"<pack_id> <version>"` (both `[]` when absent). The zone serves
  those packs; they are not features. Since 0.23.0 it may also have
  `zone_pack_files`, `"<pack_id> <version>"` → `{"archive_file"}`, the
  archive of each pack on `zone_packs` (a [zone pack op](#zone-packs) case
  gives one for every entry), and `zone_pack_settings`, `{pack_id: {target:
  {key: text}}}`, the look values the zone keeps for its packs, which may
  name packs off the list and arenas that do not exist (default `{}`). Before the op, the stores also hold the `look.` keys those values
  give, as [Zone packs](#zone-packs) says. A zone pack op case's `after` also has `zone_packs`, what
  `list_zone_packs` would answer afterwards; and the `after` of any feature
  op case, a zone pack op's included, has `stores` whenever a zone pack has
  a `look.` key in a store before or after the op. A `configure_zone_pack`
  case may set `write_fails` (default `false`) to make the first store write
  fail. `rollback_fails` applies as for feature ops.

  Since 0.42.1 a feature op case may also have `pack_signature_files`, the
  [pack signature files](#applying) beside the zone's pack archives before
  the op: `"<pack_id>-<version>.pack.sig"` → `{"text", "vouchers"}`, the
  file's text and the ids of the installed features that vouch for it,
  sorted (default `{}`, no such file). A voucher is an `installed` feature
  whose pack is that archive; a file with no vouchers is one the operator
  placed, or one whose vouching ended while its archive stays. The `after`
  of a case that has it also has `pack_signature_files`, the files after
  the op, in the same form.

  For an [arena op](#arena-ownership), and for `zone_info` when `scopes`
  include `arenas`, the input also has:
  - `policy`: `{"mode", "per_player", "per_day", "templates",
    "archive_after_days", "reserved", "comods_max"}`, each member optional
    with the [policy](#policy)'s default (`templates` `["default"]`,
    `reserved` `[]`);
  - `records`: the zone's records, as [Records](#records) shows them
    (default `[]`), `comods` left out when there are none;
  - `log`: the arena log's events, oldest first (default `[]`);
  - `known`: the player names the zone knows, in lower case (default `[]`;
    every name in `bindings` and `records` is known too);
  - `now`: the time, in seconds since 1970-01-01 UTC;
  - since 0.21.0, `limits`: the players' [own limits](#policy), as
    [`list_arena_limits`](#list_arena_limits) gives them (default `[]`);
  - since 0.40.0, in `policy`, `owner_controls` as the configuration's text
    (default `""`), which an owner's [`archive_arena`](#archive_arena)
    reads. Players moved by `move_players` are not modelled: the case
    shows the arena archived where it would otherwise be `occupied`. An
    `archive_arena` or `revive_arena` case may also have `policy`'s
    `writes_per_minute` and `begun`, as for the owner writes.

  `zone_info`'s `arenas` member then comes from `policy`, `owner_may` and
  `owner_list`, read as the zone reads `[Features] OwnerMay` and `OwnerList`
  (so `"any"` reports `"none"`), and since 0.24.0 from `owner_look_text`
  (`"on"` when absent), read as the zone reads `[Features] OwnerLookText`
  (so any value but `off` reports `"on"`), whether or not `scopes` include
  `features`. An arena is occupied when its `players` is above 0.

  An op the zone does not implement is answered with the `res` frame alone. Each `arena_event`
  frame has `record`, as [0.3.1](#log-and-events) sends it. The result of
  an arena op is `{"frames": [...], "after": {"records",
  "events"}}`: the `res` frame and the `arena_event` frames the zone sends
  on that connection, in order; the zone's records afterwards, sorted by
  name; and the events the op appended, oldest first (`[]` for an op that
  changed nothing or failed). For [`set_arena_limit`](#set_arena_limit),
  `after` also has `limits`, as `list_arena_limits` would answer afterwards.

  For an [owner write](#owner-writes) and `arena_content`, the input may
  also have:
  - in `policy`, `owner_writes` and `owner_settings` as the configuration's
    text (default `""`; since 0.31.0 `null` when `OwnerSettings` is
    absent), since 0.31.0 `owner_settings_more`, the text of the other
    `OwnerSettings` keys by number, `{"2": text, ...}`, a number not in it
    being an absent key, and `"1"` or a number above 16 a key the zone
    never reads (default `{}`), since 0.14.0
    `owner_setting_text`, the [owner setting text](#owner-setting-text)
    section's keys → values as the
    configuration's text (default `{}`), `writes_per_minute`, `map_max_bytes`, `files_max`
    and `file_max_bytes` (the defaults when absent), and `sources`, a list of
    origins (the Foundation site when absent);
  - on each arena, `owner_files`, a list of `{"name", "data_hex"}` (default
    `[]`); `pending_map`, `{"name", "data_hex"}` or `null` (default); `packs`,
    the ids of the other packs the arena lists (default `[]`); and
    `owner_pack`, `{"id", "version", "sha256"}` or `null` (default), and
    since 0.19.0 `npc_pack`, the same (default `null`). An
    arena's `settings` are its own configuration, and its `level_files` are
    those it had before its owner files;
  - `served_packs`: archive name (`<pack_id>-<version>.zip`) → SHA-256 of the
    packs the zone serves (default `{}`);
  - `fetch` as for the feature ops, where a url may also give
    `{"data_hex"}`, the response's bytes, and since 0.19.1 an
    `{"archive_file"}` entry may also have `append_zeros`, a number of zero
    bytes the response has after the file's, as feature-bundle's
    `check_feature` takes it, so a vector can describe a response over a
    limit without the repository holding one;
  - `arena_changes`: whether this connection's `ready` had it `true`
    (default `false`);
  - `begun`: arena name → the times, in seconds since 1970-01-01 UTC, of
    the owner writes the zone has begun for it (default `{}`).

  Packs are checked as pack-format's `validate_archive` checks them, with its
  default `api_version` and `ext_protocol`. A set value replaces the arena's
  setting whose section and key match without regard to case, or is added,
  written as `OwnerSettings` writes it (since 0.27.0, for a setting only
  `all` makes an owner setting, as the change wrote it); `null` removes it. The result is
  then `{"frames": [...], "after": {"records", "events", "content"}}`, where
  `content` is what `arena_content` would answer for the arena afterwards
  (since 0.29.0 each owner feature entry with `graphics` and
  `graphics_name`: in a vector file written before 0.29.0, an owner
  feature entry, here or in a frame, that has neither member compares
  as if it had `graphics` `{}` and `graphics_name` `null`), and `null` when the answer is an error from steps 1 to 5 of [Authorizing a
  request](#authorizing-a-request). `catch_up` and
  `arena_log` cases may have `changed` events in `log`. Since 0.19.0 a
  `set_arena_npc_pack` case also has `server` and may have `installed`, as
  for the feature ops, for its step 5; and when comparing with results
  written before 0.19.0, a `content` without `npc_pack` compares as one
  with `npc_pack` `null`.

  Since 0.27.0 `policy`'s `owner_settings` may begin with `all`; the
  locked settings are exactly those [Locked settings](#locked-settings)
  lists, the denied ones those [`get_settings`](#get_settings) names, and a
  module the arena runs one its `Lua` `Modules` or `NpcModules` setting
  names or, in a case with `installed`, an installed feature's.
  A [script op](#owner-scripts) case has the inputs of the owner writes,
  and also:
  - in `policy`, `owner_scripts` as the configuration's text (default
    `"off"`) and `script_store_max_bytes` (the default when absent);
  - on each arena, `scripts`, its scripts, each `{"script", "source",
    "enabled", "failed"}` (default `[]`; `failed` `false` when absent, and
    `true` only for a script that failed); `script_data`, its script data
    as `{key: value}` (default `{}`); and `script_log`, its script log, each
    `{"at", "script", "line"}`, oldest first (default `[]`).

  A harness compiles sources with its host's own compiler. The vectors'
  sources are chosen so that every engine the sandbox allows agrees: each
  one that compiles is in the sandbox's language subset, and each one that
  does not is a plain syntax error that every such engine reports at the
  same line. A `compile_failed` error is compared
  by its `line` alone, the harness writing each `message` as `""`. The
  result is `{"frames": [...], "after": {"records", "events", "scripts"}}`:
  the `res` and `arena_event` frames in order, the records and events as
  for the arena ops, and `scripts`, what `list_arena_scripts` would answer
  for the arena afterwards, or `null` when the answer is an error from
  steps 1 to 5 of [Authorizing a request](#authorizing-a-request). An arena
  is running when its `live` is `true`.
  `zone_info` with `scopes` including `arenas` reports `owner_settings_all`,
  `owner_scripts` and `script_store_max_bytes` from `policy`. A
  `transfer_arena` case whose arena has `scripts` also has `scripts` in
  `after`, as a script op case does.

  An [owner feature op](#owner-features) case has the inputs of both the
  feature ops and the owner writes. `policy` may also have `features_max`;
  each `installed` feature may have `owner_arenas`, the arenas it is an
  owner feature of, in the order first installed (default `[]`), and
  since 0.29.0 `graphics`, `{arena: {slot id: {"data_hex", "type"}}}`,
  the picks before the op (default `{}`), from which the zone gives the
  picks' `sha256` and `size`; a picture is fetched through `fetch` as a
  `{"data_hex"}` entry. The zone builds the graphics files the installed
  features need before the op; an arena's `level_files` are only its
  other level files. Since 0.29.1 an owner feature op case may give
  `installed_at_turn`, the `installed` list as it stands when the op takes
  its turn, after `checking`, as if a sysop's feature op had changed it
  meanwhile (default: `installed` unchanged); the op's `installing` checks
  and `after` are against it. Since 0.29.0 a feature op case may give
  `content_arena`, an arena name: then its `after` also has `content`
  for that arena, as below. And a case's `after` may have `level_files`,
  `{arena: [names]}`: the names of each arena's level files afterwards, in
  the order the zone lists them, graphics files included; it is compared
  only when the case gives it; and an
  arena's `regions` are its map's. The result is `{"frames": [...],
  "after": {"records", "events", "features", "blocked", "audit",
  "content"}}`, with `stores` as for the feature ops: the `progress`, `res`
  and `arena_event` frames in order, then each member as above. `arena_content` cases may have `installed`
  too.

  Since 0.41.0 an `arena_zone_packs` or `set_arena_zone_pack` case has the
  inputs of an owner feature op case and of a zone pack op case
  (`zone_packs`, `zone_pack_files`, `zone_pack_settings`, `write_fails`).
  Its result is `{"frames": [...], "after": {"records", "events",
  "blocked", "audit", "zone_packs"}}`, with `stores` as for a zone pack op
  case: `zone_packs` is what `list_zone_packs` would answer afterwards.

  Since 0.41.0 an owner write case on a [zone arena](#zone-arenas) may give
  `zone_audit` `true`: its `after` then also has `zone_audit`, the records
  the op wrote in the zone's local [audit log](#audit-log), each
  `{"binding", "name", "op", "arena", "result"}` (`name` in lower case,
  `result` `"done"` or the error code), `[]` when it wrote none.

  A [bot op](#bots) case has the inputs of the arena ops, with `policy`'s
  `owner_writes` and `writes_per_minute`, `begun` and `arena_changes`, and
  also:
  - `bots`: `{"arena_limit", "zone_limit", "player_limit",
    "spectator_team"}`, the zone's bot [limits](bots.md#limits) as bots'
    `room` takes them and the team its spectators are on. A case without
    `bots` is a zone that does not serve the Bots pack, so the bot ops are
    `unknown_op`;
  - on each arena, `bots`, its bots in the order they were added, each a
    [bot entry](#bot-entries) (default `[]`); `matches`, its match sizes,
    `{"team", "size"}` (default `[]`); `pilots`, team as a decimal string →
    the pilots in a ship on it (default `{}`); and `regions`, its map's
    region names (default `[]`). An arena that is not live has none of the
    first three.
  - since 0.11.0, `bots` may have `skill`, `{"default", "max"}`, the zone's
    default skill and highest (default `{"default": "normal", "max":
    "expert"}`), and an arena may have its own `skill` in the same shape,
    which replaces the zone's for that arena.
  - since 0.12.0, `bots` may have `senses`, `{"default", "machine"}`, the
    zone's default senses and whether it allows `machine` (default
    `{"default": "human", "machine": true}`), and an arena may have its own
    `senses` in the same shape, which replaces the zone's for that arena; an
    arena's bots may have `senses`, as a [bot entry](#bot-entries) does.

  Since 0.28.0 a [`my_rights`](#my_rights) case has, in place of
  `groups`, the inputs `group_defs` and `staff` of the `rights` harness
  op, `staff` being the binding's player's, and `records`; its result is
  the `res` frame with what `rights` answers. In every other case
  `global` is the player's zone-wide group's capabilities and an arena's
  entry the staff list's group's for that arena; since 0.28.0 a capability
  holds in an arena when either has it ([Scopes](#scopes)), the
  zone-wide-only ones from `global` alone, and the [record
  grants](#record-grants) come from `records`.

  A [co-moderator op](#co-moderators) case has the inputs of the arena
  ops, with `policy`'s `writes_per_minute`, `begun` and `arena_changes`
  as for the owner writes; its result is as for the arena ops. A case of an
  op a co-mod uses has the inputs and result of that op.

  `known`, `bindings` and the records' owners are the players the zone
  knows, for `name_taken`. The result is `{"frames": [...], "after":
  {"records", "events", "bots"}}`: the `res` and `arena_event` frames in
  order, the records and events as for the arena ops, and `bots`, what
  `list_bots` would answer for the arena afterwards, or `null` when the
  answer is an error from steps 1 to 5 of [Authorizing a
  request](#authorizing-a-request).

  Since 0.16.0, a [control op](#arena-controls) case has the inputs of the
  arena ops, with `policy`'s `writes_per_minute`, `begun` and
  `arena_changes` as for the owner writes, and also:
  - in `policy`, `owner_controls` as the configuration's text (default
    `""`), and `invites_max`, `messages_max`, `message_min_secs` and
    `restarts_per_hour` (the defaults when absent);
  - on each arena, `controls`, `{"privacy", "invited", "restart_at",
    "greeting", "timed"}` as [Controls](#controls) shows them (default those
    of a new arena); only an arena whose record is `active` may have a
    `restart_at` other than `null`;
  - `restarts`: arena name → the times, in seconds since 1970-01-01 UTC, of
    the `restart_arena` ops the zone has begun for it (default `{}`).

  The result is `{"frames": [...], "after": {"records", "events",
  "controls"}}`: the `res` and `arena_event` frames in order, the records and
  events as for the arena ops, and `controls`, what `arena_controls` would
  answer for the arena afterwards, or `null` when the answer is an error
  from steps 1 to 5 of [Authorizing a request](#authorizing-a-request). A
  `list_arenas` case may have `records` and each arena's `controls` too,
  and a `zone_info` case `policy`'s control members.

  Since 0.32.0, a [timer op](#owner-timers) case has the inputs of the
  owner writes that it uses (`policy`'s `owner_writes`,
  `writes_per_minute`, `begun` and `arena_changes`), and also `policy`'s
  `timers_max` (the default when absent) and, on each arena, `timers`, its
  timers as `get_arena_timers` answers them (default `[]`). The result is
  `{"frames": [...], "after": {"records", "events", "timers"}}`: the `res`
  and `arena_event` frames in order, the records and events as for the arena
  ops, and `timers`, what `get_arena_timers` would answer for the arena
  afterwards, or `null` when the answer is an error from steps 1 to 5 of
  [Authorizing a request](#authorizing-a-request). A `zone_info` case may
  have `policy`'s `timers_max`. The harness does not run timers: what
  [Running timers](#running-timers) says is checked by review, not by
  vectors.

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
- **Levels are the zone's, at each request.** Since 0.28.0 a
  [capability](#capabilities) holds only in the scope that gives it: an
  arena group, an owner or a co-mod never reaches another arena, and the
  zone-wide-only capabilities, which put code on the zone or decide about
  arenas, never come from an arena group or a record. `my_rights` only
  reports; the zone checks every request afresh, so a stale answer on a
  site shows a tool the zone then refuses, never more. A zone whose
  operator gives `arena_` capabilities to `mod` or `smod` lets those staff
  change every arena's content from a site, as they could in the game.
- **Owner scripts are players' code.** An operator who turns [owner
  scripts](#owner-scripts) on lets any owner run unsigned Lua in their own
  arena. The zone runs each script in the [sandbox](lua-sandbox.md) with
  the `server` profile's budgets and a surface with no wallets, items,
  per-player data, other arenas or zone-wide calls, no files and no network.
  It can still change play in its arena in ways an owner cannot by hand
  (warping players, giving prizes, moving flags and balls, setting teams
  and ships), so an operator turns scripts on only for owners they would
  trust with that. Only owners and staff upload scripts, never co-mods. A script
  hears only public chat, since its author reads its log; it reads no
  [locked setting](#locked-settings); its `score.add` does nothing where
  points reach other arenas; and it has no timers or `require`. An arena's
  scripts together have one script's per-second budget and action quota,
  twice one script's memory, send at most 5 messages a second and play at most one sound per 10
  seconds, so neither 8 scripts nor a busy loop of messages floods an
  arena or the zone, and a zone sheds owner scripts before it slows the
  game. A zone MUST be able to stop every owner script at once: turning `OwnerScripts` off, or taking `scripts` off `OwnerWrites`,
  does that without a restart, and a zone SHOULD also give its operator a
  command that does. Suspending or archiving an arena stops its scripts.
  Scripts never see the source of another arena's scripts, and events about
  them never carry source. A site shows a script's log lines and source as
  text, never as markup.
- **Arena controls are bounded.** An owner can restart their arena at most
  `RestartsPerHour` times an hour and change its controls within
  `WritesPerMinute`; their messages are arena messages, under the zone's own
  chat rules, at most one per `MessageMinSecs` each. A `hidden` arena only
  stays off the lists; it is not access control, which `invite` is. The
  public log says how many players an arena invites, never who.
- **Audit.** A zone SHOULD log every request, a dry run included, with the
  binding's player name, the op and the arena, and every link, unlink, bind
  and unbind, in its own server log. This is apart from the [audit
  log](#audit-log), which keeps only the records that section lists.
- **Features put code on the server.** Only a binding whose player's global
  group has `zonelink_features` (sysops) may change features, only in a zone
  that switched on the `features` scope, and never from arena rights. A
  bundle cannot widen any of this: who may install it, where, and whether
  its pack is Required are decided by the zone and the request, not by the
  bundle.
- **The zone fetches, and trusts publishers, not the site.** Bundles come
  only from `[Features] Sources` over validated TLS, pinned by the request's
  SHA-256, and must be signed by a key in `[Features] Keys`; they then pass
  every check of the [feature bundle](feature-bundle.md) page and a
  throwaway load before anything changes. A site cannot write a file in a
  zone, and a site that was broken into cannot install a bundle no trusted
  publisher signed.
- **What is still trusted.** A zone trusts its publishers' keys: a stolen
  publisher key, or a signed bundle with a bug, gets as far as any signed
  bundle, and a breached site can still install, update, configure or remove
  any signed bundle as a bound sysop would, within the zone's sources and
  `[uses]`. Keys are therefore few, kept offline by their publishers, and
  replaced in `[Features] Keys` when one is lost.
- **Downgrades and revocation.** `update_feature` only moves forward, but a
  sysop's binding can remove a feature and install an older signed version,
  bugs and all; a zone's audit log shows it. There is no revocation of a
  single bundle: to stop trusting what a key signed, the operator removes
  that key from `[Features] Keys`, which refuses every bundle it signed from
  then on (installed ones keep running until removed). Publishers who may
  need to withdraw a version SHOULD sign with a key per release line. The sandbox, the `[uses]`
  limits and the audit log bound what such a bundle can do and show what
  was done.
- **The site's side.** A site MUST send a feature op that changes features
  only for an authenticated session of the account bound to the sysop, from
  a request protected against cross-site request forgery, and SHOULD ask the
  person to authenticate again shortly before it, as for any dangerous
  action on an account. A site SHOULD show the bundle's publisher key and
  `[uses]` before an install.
- **All or nothing.** Every change is one config transaction with a
  snapshot and a journal; a module that does not start puts everything back,
  a crash mid-change is rolled back at the next start, and a failed rollback
  blocks further changes until the operator looks. Saved data
  and ledger balances are never changed by an install, update or rollback,
  and deleting saved data needs `delete_data` with the feature id typed
  again.
- **Accountable.** Every change is in the zone's own audit log, with the
  player who asked, whatever the site keeps.
- **Arenas for players, within limits.** Any bound player may ask for an
  arena, so the policy bounds what that costs: one record per player and a
  few requests a day for the zone by default, names checked against
  reserved and look-alike names, and staff able to suspend at once and see
  everything in the log. An owner's group works in their arena only and
  never carries `zonelink_features` or `zonelink_arenas`; an owner can put
  code on the server only through the owner feature ops, in their own
  arena, with a signed feature that the operator listed and whose publisher
  marked it for owners, by every check a sysop's install gets.
- **Owners write only what the operator allows.** Owner writes are off
  until the operator lists them, and then reach only the owner's arena:
  settings on the operator's list, each checked by its type and never a
  denied one; a map and level files fetched from `[Arenas] Sources`, pinned
  by SHA-256 (and size, for maps and level files), checked as their formats before anything is
  written, and named only by a short alphabet; and a cosmetic pack that
  passes every archive check and has no scripts, so an owner never puts code
  in players' clients (a pack's `cosmetic` flag is only its own claim, see
  [cosmetic packs](pack-format.md#cosmetic-packs)). Writes are limited per
  minute, failed ones included, each fetch gets 30 seconds, and a fetch
  never holds up staff, who can suspend an arena at once. Writes are swapped
  in whole, and each one is in the public log.
- **One way in for owners.** Since 0.5.0 an owner's rights never reach the
  feature ops (`owner_route_removed`), so what an owner may do with features
  is one set of rules: the owner feature ops. They never change the version
  another arena runs, never make a pack Required, and set only the settings
  the publisher named, within its limits; a rectangle region is checked as
  numbers and named by the zone, never by the owner. Each is limited per
  minute with the owner writes, fetches before its turn so staff never wait
  on it, rolls back whole, and is in the audit log and the public log.
- **Owners' pictures.** Since 0.29.0 an owner or co-mod may give a feature
  on `OwnerList` pictures for the slots its publisher declared: fetched
  from `[Arenas] Sources` as an owner's files are, at most 1 MiB, read only
  for their headers, and built into a file the zone names, in that arena
  only. An operator has no switch for owners' pictures apart from
  `OwnerList`: listing a feature allows pictures for its slots, and an
  update of a listed feature that gains slots accepts pictures for them at
  once. An operator who does not want them leaves the feature off the list.
- **Co-moderators change, never upload.** A co-mod is named by the owner
  or staff, from players who logged in to the zone, at most `CoModsMax` per
  arena. They have no right the owner lacks and fewer than the owner has:
  settings, owner feature settings and bots, within the same operator
  limits and the same `WritesPerMinute` as the owner, and nothing that
  installs code or changes the record. The only thing a co-mod has the
  zone fetch is, since 0.29.0, an owner feature's pictures, checked as
  pictures. Their group works in
  that arena only and never carries `zonelink_features` or
  `zonelink_arenas`. Every change they make, and every change of who they
  are, is in the public log by name; a transfer removes them all, and a
  co-mod can always step down.
- **Zone arenas.** Staff may change an arena nobody owns, public arenas
  included, from a site ([Zone arenas](#zone-arenas)). Such a change has no
  public `changed` event, since there is no record, so the zone keeps a
  local [audit](#audit-log) record of each one, refused attempts included.
  Only the global capabilities `zonelink_arenas` and `zonelink_features`
  allow it, never an arena group, and the operator's policy keys still
  bind staff.
- **The log is public.** Pitches, owners, decisions and reasons are shown
  to everyone, so a site SHOULD tell a player so before they request, and
  staff SHOULD write reasons fit to be read by the player.
- **Chat tokens are passwords for a minute.** A [chat token](#chat-tokens)
  lets whoever holds it log in as one bound name, once, within 60 seconds,
  so a site makes one only for the account's own authenticated session and
  never logs it. The zone caps the lifetime itself, accepts each nonce once,
  refuses tokens from before it started so a restart opens no replay, and
  answers every bad token as a wrong password. Tokens are off until the
  operator switches them on, and a token login meets every other login
  check: bans, locks and limits hold. A breached site, which holds the zone
  secret, can log in as any bound name; the zone's operator removes the
  link to stop it.
- **A trusted zone can log in as any token holder.** A biller that trusts a
  zone's [trusted logins](#token-logins-through-a-biller) lets that zone log
  in, without a password, as any name it says passed a chat token; nothing
  the biller sees proves a token was checked. A zone that was broken into,
  or that lies, could so log in as any of the biller's players. That is why
  trust is per zone, empty by default, and given only to zones the biller's
  operator runs or vouches for, why a trusted login still meets the
  biller's bans and lockouts, and why it never counts as a verified password
  or yields a credential.
- **A trusted zone is only its password.** The zone's link to the biller
  is authenticated by the zone password alone, so whoever obtains a trusted
  zone's password can connect as that zone and send trusted logins. A
  biller's operator gives each trusted zone its own password, keeps it
  secret, and changes it if it may have leaked; a zone with no password, or
  one another zone shares, is never trusted.
- **A trusted login is not a password.** A zone that kept a trusted login's
  empty password, in a cache for when its biller is down or anywhere else,
  would let anyone in as that name with no password. A zone stores nothing
  for one, and gives it no staff group.
- **Settings leave the zone.** `get_settings` sends the arena's configuration
  to the site. A zone keeps secrets (passwords, tokens) out of arena
  configuration, or denies those keys too.
- **`all` stops at the locked settings.** With `OwnerSettings = all` an
  owner changes their arena's game settings, never a [locked
  setting](#locked-settings): nothing that loads or configures a module
  (sections `Modules` and `Lua`, and each module's own section while the
  arena runs the module; every op that adds a module to an arena [clears
  its section](#applying) first, so keys an owner wrote there earlier never
  reach it, and a feature's settings stay within its publisher's limits and
  `OwnerMay`), raises a zone limit (`Npc`), gives rights (`Grants`,
  `Security`), holds a secret (a key named for a password, secret or token,
  which `get_settings` leaves out too), or sets the zone's own policy
  (`Arenas`, `Features`, `ZoneLink`).

## Changes

- **0.47.4** — Vector fix, no change in behaviour: in
  `pack-signature-files.json`, which moves to 0.47.4, the cases
  `psf-update-none-shared` and `psf-update-bad-shared` list `after`'s
  `features` sorted by id, in byte order, as
  [`list_features`](#list_features) says: `example.beacon-glow` before
  `example.beacon-skin`. They had listed them in the order the features
  were installed.
- **0.47.3** — Vectors only, no change in behaviour: `zone-packs-owner.json`
  moves to 0.47.3 with five cases on `pub` holding only a declined record,
  which is still a zone arena: staff with `zonelink_features` read its zone
  pack looks, while `zonelink_arenas` alone, and the owner the declined
  record names, are `forbidden` for `arena_zone_packs` and
  `set_arena_zone_pack`, with nothing written or audited.
- **0.47.2** — Vector fixes, no change in behaviour, in `graphics.json`,
  which moves to 0.47.2:
  - `gfx-update`, `gfx-install-file-too-large` and
    `gfx-update-file-too-large` run `update_feature` and `install_feature`,
    so their zone lists the scope `features`, as [Who may change
    features](#who-may-change-features) requires; they had only `read` and
    `arenas`, under which a zone refuses those ops with `scope_denied`.
  - In `gfx-entry-name-taken`, `gfx-entry-name-first-listed`,
    `gfx-entry-name-take-back`, `gfx-entry-name-take-back-first` and
    `gfx-entry-name-keep`, `after.features` is sorted by id in byte order,
    as `list_features` lists it: `example.twin-796915` before
    `example.twin-97424`. Which twin is listed first among the arena's
    level files, by install order, is unchanged.

- **0.47.1** — [Feature graphics](#feature-graphics): after an entry-name
  clash that a sysop's op made, `set_arena_feature_graphics` whose picks
  are all `null` adds no new picture and passes step 6; one with a picture
  is still `name_taken`. The clash lasts until one of the features goes,
  and the zone builds only the first-listed one's file meanwhile. The rebuild when a feature goes
  covers entry-name clashes, and the errors table's `name_taken` row names
  them. New vectors `gfx-entry-name-first-listed`,
  `gfx-entry-name-gone-rebuilds`, `gfx-entry-name-take-back`,
  `gfx-entry-name-take-back-first` and `gfx-entry-name-keep` in
  `graphics.json`.
- **0.47.0** — [Feature graphics](#feature-graphics): a graphics file's
  **entry name**, the first 16 bytes of its name (15 where the zone's entry
  listing keeps a NUL), as the arena's entry listing gives it, is unique in
  its arena, so a client can match the file it got on entry to a
  `LEVEL_FILE` that names it in full (extension-packet 0.19.1).
  `install_arena_feature` at `checking` and `set_arena_feature_graphics` at
  its step 6 are `name_taken` while another feature running in the arena
  that declares graphics slots has a graphics file of the same entry name;
  after a sysop's ops, only the first-listed of two such files is built.
  Vectors `gfx-entry-name-taken` and `gfx-install-entry-name-taken` in
  `graphics.json`, with two invented features whose ids give the same
  entry name. The [bot ops](#bot-entries) see and change only the bots
  players added (bots 0.5.0): fill bots are no bot entries, `set_bots`
  never removes or changes one, a fill bot gives way to an `add` as it does
  to `ADD_REQ`, and its name is still taken.
- **0.46.0** — From review of 0.45.0. The [graphics file
  check](#feature-graphics): an op that takes a feature out of an arena is
  never refused with `file_too_large`, though ending a clash can bring a
  slot back into another feature's file; that file, if it would then hold
  more than 7 MiB of pictures, is not built and the operator is told, as for
  a build outside any op. [Live swap](#live-swap): a change that settles
  while a client's entry is under way is sent to it when the entry
  completes, in a catch-up send. Feature graphics says
  `set_arena_feature_graphics`'s steps 1 to 6 are checked again at
  `installing`, since 0.45.0 added a step. The catch-up send is named as the
  one exception to one send a second. The `live_swaps` op takes an optional
  `taken` for each client, with catch-up vectors in `live-swaps.json`.
  Vectors in `graphics.json` for `file_too_large` from `install_feature` and
  `update_feature`, and `gfx-remove-over-limit` for a removal that is not
  refused.
- **0.45.0** — [Live swap](#live-swap): a zone sends a rebuilt or removed
  graphics file to the clients in the arena granted `level_file_swap`
  (extension-packet 0.19.0), in `LEVEL_FILE`, only once the transaction can
  no longer be rolled back; at most one send a second in each arena, each
  the latest file, to each client whose file differs from it, as the zone
  keeps track for each client; an entering client gets the same settled
  file. Other clients keep what they got on entry, and the earlier MAY that
  let a zone send the file to those in the arena now goes through this. The
  [graphics file check](#feature-graphics): at most 8 MiB and the level file
  check, at build, entry and swap; an op that would build a file whose
  pictures add up to more than 7 MiB is `file_too_large` (a new code), so a
  committed file always passes. The `live_swaps` operation, with
  vectors `live-swaps.json`. [Numbered arenas](#numbered-arenas) also says
  that a zone pack look already kept for such an arena is removed with
  `configure_zone_pack`.

- **0.44.0** — [Numbered arenas](#numbered-arenas):
  `install_arena_feature` and `set_arena_zone_pack` in an arena whose name
  ends in a digit, other than the public arena `0`, are `name_refused`, as
  the first check of their step 4, since such an arena's configuration is
  its base name's. A feature installed in `0` runs in every public arena;
  one installed in a numbered arena before 0.44.0 can still be set and
  removed. New `zone-arenas.json` cases `za-feature-numbered` and
  `za-feature-public-other`; the file moves to 0.44.0, and its owner
  feature entries gain `graphics` and `graphics_name`, which the harness no
  longer supplies for it. New `zone-packs-owner.json` case
  `zone-packs-owner-numbered-arena`, and that file moves to 0.44.0.
  `owner-features.json`'s `install-arenas-limit` names its arenas `fieldaa`
  to `fieldck` rather than `field1` to `field63`; it answers the same under
  the 0.5.0 rules, so that file stays at 0.5.0. [Zone arenas](#zone-arenas)
  and [Who may use each op](#who-may-use-each-op) now also say that
  `zonelink_arenas` gives the read ops since 0.43.0.

- **0.43.0** — [Who may use each op](#who-may-use-each-op): `zonelink_arenas`
  zone-wide also allows `get_settings`, `get_map` and `list_files` in every
  arena, and counts for `list_arenas`' `may_edit`, since staff who may write
  an arena may read it. New `answer.json` cases for a player whose only
  right is `zonelink_arenas`, zone-wide and in one arena's group. In
  `arena-controls.json`, `list-staff` now expects `may_edit` true, and in
  `staff-levels.json` the six read cases for a group with `zonelink_arenas`
  alone are allowed. The three files move to 0.43.0.

- **0.42.3** — Vector fix: `arena-timers.json`'s `timers-zone-info` gives
  `policy`'s `timers_max` 12, and its `zone_info` answer now reports
  `timers_max` 12 rather than the default 8, as the harness says. The file
  moves to 0.42.3.

- **0.42.2** — More `pack-signature-files.json` cases: an update that
  keeps the same pack archive and brings no pack signature, or one that
  fails, by the file's only voucher, which removes the file; and an update
  to a version with no pack whose old archive no one else holds, which
  leaves the file with no voucher.

- **0.42.1** — [Applying](#applying): an install or update that brings no
  pack signature removes a file no feature vouches for (the update was
  left out). [Harness operations](#harness-operations): a feature op case's
  `pack_signature_files`, before the op and in `after`, and vectors for
  them in `pack-signature-files.json`.

- **0.42.0** — [Applying](#applying) carries a feature's [pack
  signature](feature-bundle.md#the-packs-signature) file,
  `<pack_id>-<version>.pack.sig`, beside the archive it signs: an install or
  update whose bundle's signature verifies writes it; the file stays while
  any installed feature using that archive vouches for it, which the
  feature's record says; one no feature vouches for, such as an operator's,
  is replaced like any other. An update to another pack, or a removal, ends
  the feature's vouching, and the old file goes with its archive; an
  `install_arena_feature` of an installed feature leaves it alone. The
  [journal](#journal) and the [snapshot](#rollback) keep every file the op
  may change, both for a pack change, as it was or that there was none, with
  its vouchers, and a rollback, at start included, puts each back.

- **0.41.0** — Owners set a zone pack's look for their own arenas
  ([Zone packs](#zone-packs)): two new arena ops,
  [`arena_zone_packs`](#arena_zone_packs), which reads an arena's zone
  pack looks, and [`set_arena_zone_pack`](#set_arena_zone_pack), an owner
  feature op that sets the arena's own values, as `configure_zone_pack`
  does for an arena target, with a `dry_run`. Both need `arena_settings`
  in the arena (an owner, a co-mod) or `zonelink_arenas` or
  `zonelink_features` zone-wide; the write also needs the new
  `OwnerWrites` word `look`, off by default. With `OwnerLookText` `off`, a
  `text` look setting is `not_owner` for a player the arena alone allows.
  `configure_zone_pack` and `list_zone_packs` stay staff-only. `zone_info`
  lists fifty-eight ops; the vectors that list them gain the two. Vectors
  in `zone-packs-owner.json`. And no dry run is audited: the [Audit
  log](#audit-log) and [Zone arenas](#zone-arenas) exceptions name the dry
  runs of `set_arena_settings`, `set_arena_feature_settings` and
  `set_arena_zone_pack`, which says what 0.30.0 meant and changes no
  answer. Harness input `zone_audit`; vectors in `zone-arenas-audit.json`.
  Wording: [Carrying out a write](#carrying-out-a-write) names an owner's
  discard and revive among the ops counted together, and [Owner discard and
  revive rate](#owner-discard-and-revive-rate) says it shares that count
  and slows, rather than stops, repeated discards; 0.40.0's entry says
  that with `WritesPerMinute` `0` an owner can no longer revive.
  On a [zone arena](#zone-arenas) both new ops are for staff with
  `zonelink_features`, as `set_arena_feature_settings` is. A
  `set_arena_zone_pack` dry run is refused `busy` as the write is, is in
  no audit log, and lists in `changes` the removed kept values the pack
  does not read, as the write does.
- **0.40.0** — **Discard**: an arena's owner may
  [`archive_arena`](#archive_arena) their own record when the zone's
  `OwnerControls` has `discard`, a new kind that limits owners only (staff
  archive as before; co-moderators never may). `archive_arena` takes an
  optional `move_players`: with `true`, the players in the arena are sent
  to the default arena with a message and the arena is archived, instead
  of `occupied`. An owner's discard is revived as any `archived` record
  is, by the owner or staff. An owner's discard and revive count towards
  and are checked against `WritesPerMinute`; staff's are not. So with
  `WritesPerMinute` `0` an owner can no longer revive their arena, which
  they could before 0.40.0. A zone
  before 0.40.0 answers `move_players` `bad_request`. `zone_info`'s
  `owner_controls` may list `discard`. Vectors in `arena-discard.json`.

- **0.39.1** — Token logins through a biller drops an "even": with chat
  tokens off, a `zlc1.` password is an ordinary password. Two more
  vectors in `arena-messages-blank.json`: a greeting of U+00A0 NO-BREAK
  SPACE and a timed text of U+2003 EM SPACE and U+3000, both `bad_request`.

- **0.39.0** — An arena's `greeting` and the `text` of each of its timed
  messages ([`set_arena_messages`](#set_arena_messages)) hold at least one
  character that is not white space, as owner timers' texts have since
  0.36.0; one made only of spaces is `bad_request`. White space around
  other text is kept as given. Vectors in `arena-messages-blank.json`.
  Wording from 0.38.0's review: with chat tokens on and trusted logins off,
  a `zlc1.` password on a biller-checked zone is a wrong password and never
  reaches the biller; a zone never forwards `54 5a` in a login that is not
  a token's, as `trusted_login` says; fourteen harness operations; and the
  0.38.0 entry counts three security considerations.

- **0.38.0** — [Token logins through a
  biller](#token-logins-through-a-biller): a zone whose authenticator is a
  biller, and whose operator has turned trusted logins on for it (off by
  default), sends a token login that passed as a trusted login:
  `S2B_USER_LOGIN` with `make_new` 0, an empty password and `0x5A54` in
  the 2 bytes after the 16-bit timezone. The zone treats the biller's yes
  as no verified password: no staff group, nothing cached or stored. A
  biller honours the marker only from zones on its own trust list, empty
  by default, each known only by its own zone password; bans and lockouts
  still apply, and it is never a verified password and yields no
  credential. A biller that does not implement it refuses unless it would
  accept an empty password for the name. Three new security considerations.
  New harness op `trusted_login`; vectors in `trusted-login.json`.

- **0.37.1** — [Showing staff levels](#showing-staff-levels) says outright
  that when `ShowLevels` becomes `none` the last empty full list goes to
  each granted player in every arena. A new vector: `ShowLevels` `none`
  and a player with no staff entry. No change to required behaviour.

- **0.37.0** — [Showing staff levels](#showing-staff-levels): a zone may
  show players' zone-wide staff levels to extension clients in
  `STAFF_LEVELS` (extension-packet 0.18.0), which mark them `M`, `S` or `Z`
  in the player list. It is off unless `[Staff] ShowLevels` names the
  lowest level shown. A group for one arena never shows, an arena's owner
  and co-mods included. A zone whose `ShowLevels` becomes `none` sends one
  last empty full list. New harness op `shown_level`; vectors in
  `staff-shown.json`.
- **0.36.0** — [Timers](#timers): a timer's `label`, and a `message` or
  `banner` action's `text`, holds at least one character that is not white
  space; one made only of spaces is `bad_timer` (`label` or `on_end`).
  Vectors in `arena-timers-blank.json`.
- **0.35.1** — [Settings](#settings) step 3, said outright: a `stops`
  value is checked against its path's zone value as the op leaves it, or,
  where that is absent or not valid, the path's `default`; with neither,
  only against its text form, order and count. New vectors in
  `zone-value-step3.json`: step 3's order (module setting, then pack
  choice, then look setting, after step 2's problems), a `stops` value or
  a `regions` value naming one twice, the path a `stops` value is checked
  against in each of those cases, and a feature that runs in no arena. A
  new fixture, `trail-run-1.0.0.feature.zip`, has a module with `path`,
  `stops` and `regions` settings, a pack choice and a pack with look
  settings; `tools/gen_zone_link_step3.py` builds it and the vectors.
- **0.35.0** — [Settings](#settings) step 3: an op that writes the zone's
  values of a feature with scope `"zone"` (`install_feature`,
  `update_feature`, `configure_feature` with target `"zone"`) still checks
  a zone value that holds in no arena, because every arena the feature runs
  in sets its own, or it runs in none. It is checked as step 2 checks a
  value but with no map, so only a region name goes unchecked against the
  map, and a problem is `invalid` with `arena` `null`, after step 2's:
  module settings, then pack choices, then look settings. An arena-target
  `configure_feature` and the owner feature ops never run it. Settings
  also says outright that a value with a space or tab at either end, which
  [Setting types](lua-server-api.md#setting-types) lets a reader ignore,
  is refused through the link by a zone that would read it back trimmed,
  never written trimmed. Vectors in `zone-value-overridden`.
- **0.34.1** — [Settings](#settings): a feature setting (module setting,
  pack choice or look setting, owner feature ops included) that the zone
  cannot keep as given is `invalid` and never written altered, as for
  `configure_zone_pack` since 0.33.1. Spec text only.
- **0.34.0** — [`my_rights`](#my_rights): each `arenas` entry has
  `staff`, the player's staff list line for that arena on its own
  (`{"group", "level", "capabilities"}`, arena capabilities only, or
  `null`), so a site can tell what holds in a numbered copy: `zone`'s
  capabilities with `staff`'s. The other members keep their meaning. The
  `rights` harness gives `staff`; results in files written before 0.34.0
  are compared without it. Vectors in `my-rights-staff.json`, written by
  `tools/gen_zone_link_my_rights_staff.py`.
- **0.33.1** — [`configure_zone_pack`](#configure_zone_pack): a value the
  zone cannot keep as given, one its configuration would give back with
  other text, is `invalid`, kept values included, and is never written
  altered. Spec text only: what a zone can keep depends on its
  configuration format. Wording: in [One pack per id](#one-pack-per-id) the
  server's check of the arena entered decides entry, not the session's
  flag.
- **0.33.0** — [One pack per id](#one-pack-per-id): a pack on the zone's
  own list that is also an installed feature's pack is offered, in each
  arena the feature runs in, as Required when the own entry or the
  feature's flag there (how the feature lists it: `pack_required`, always
  Optional in an owner arena) is Required; the own entry is never
  rewritten, so `list_zone_packs` reports its flag and `list_features` the
  feature's, and after removal, or an update that leaves the feature with
  no pack or gives it another, the own flag alone applies. Each arena's
  flag is enforced on entry, and the session's pack list carries Required
  when any arena the player may enter at login requires the pack; cosmetic
  packs and HUD styles stay Optional. Vectors in
  `one-pack-required.json`. Wording: [Zone arenas](#zone-arenas) names the
  timer ops, and an action with an unknown `do` is `bad_timer` whatever
  else it holds.
- **0.32.0** — [Owner timers](#owner-timers): `get_arena_timers` and
  `set_arena_timers`, an arena's named timers, up to `TimersMax` (default 8,
  at most 16). A timer has an id, a label, a length, where the HUD's timer
  panel starts, a look, a colour and an optional team; the triggers that
  start, stop and restart it (`set`, `occupied`, `empty`, `flag_win`,
  `ball_goal`, `end:<id>`); and what happens when it runs out (a message, a
  banner, starting another timer, `reset_flags`). Players with the HUD pack
  see timers through game-hud's `HUD_TIMER`. `set_arena_timers` is an owner
  write of the kind `timers` on `OwnerWrites`; both ops need
  `arena_settings`. New error `bad_timer`, limit `"timers"`. `zone_info`
  lists fifty-six ops and reports `timers_max`. Harness: `timers` on each
  arena, `policy`'s `timers_max`, `after.timers`. New vector file
  `arena-timers.json`; every `zone_info` case's `ops` gains the two ops and
  its `arenas`, where present, `timers_max`. Both ops take a zone arena. A
  banner shows for 3000 ms; timers reaching 0 together run out one at a time
  in list order; no action makes a trigger happen; bots do not count for
  `occupied` and `empty`; the `changed` kind `timers`.

- **0.31.1** — Vectors only; no behaviour changes. Every `arena_content`
  answer in a vector file written at 0.19.0 or later has `npc_pack`, as
  the page has said since 0.19.0: `npc_pack` `null` is added where it was
  missing, in `arenas-owner-may`, `comods`, `graphics`, `owner-scripts`,
  `owner-settings`, `staff-levels`, `zone-arenas` and `zone-packs`. Files
  written before 0.19.0 are unchanged, since the harness compares their
  answers without `npc_pack` as `null`.

- **0.31.0** — [Several keys](#several-keys): `OwnerSettings` may go on in
  `OwnerSettings2` to `OwnerSettings16`, read in order and joined as one
  list, so a zone can offer more owner settings than one 4096-byte
  configuration line holds. `OwnerSettings` is the first key: without it
  no later key is read. Reading stops at the first absent key, and the zone
  tells its operator of any later key it skipped, and of an
  `OwnerSettings1` or a key above 16, which are never read; across keys the
  first entry for a setting wins; `all` is read only at the start of
  `OwnerSettings`. `zone_info` and `arena_content` are unchanged in shape,
  and `OwnerSettings` order means the joined list. Harness: `policy`'s
  `owner_settings_more`, and `owner_settings` `null` for an absent key. New
  vectors in `owner-settings-keys`.
- **0.30.3** — Wording only; no behaviour changes. [Zone
  arenas](#zone-arenas) says that step 1 of [Carrying out an owner feature
  op](#carrying-out-an-owner-feature-op) does not apply to a zone arena, as
  step 1 of a write does not. The `dry-run-wrong-state` vector uses `cove`,
  whose record and log both say it is suspended.
- **0.30.2** — New vectors in `dry-run` for behaviour 0.30.0 already
  required: a [dry run](#feature-settings-dry-run) refused `busy`,
  `blocked` and `wrong_state` as the write would be, one on a [zone
  arena](#zone-arenas) with no audit record, and one with nothing refused.
  No behaviour changes.
- **0.30.1** — Wording only; no behaviour changes. A [dry
  run](#feature-settings-dry-run) is not in the audit log of the owner
  feature ops either, and the security note on auditing says which log it
  means: the zone's own server log, apart from the [audit log](#audit-log).
- **0.30.0** — [`set_arena_feature_settings`](#set_arena_feature_settings)
  takes `dry_run`: a [feature settings dry run](#feature-settings-dry-run)
  checks the owner's settings as the write would, except `WritesPerMinute`,
  and answers the `changes` the write would make and every problem as
  `refused`, changing nothing, counting nothing and logging nothing. A
  0.29 zone refuses `dry_run` there as `bad_request`. [Chat
  tokens](#chat-tokens) tighten: a zone MUST NOT (was SHOULD NOT) count a
  token login as a verified password for staff rights or changes to the
  account; `before_start`'s clock note covers a clock set back at a restart
  or while running. New vectors in `dry-run`.
- **0.29.2** — [Chat tokens](#chat-tokens), clarifications that change no
  conforming zone: a token login is not a verified password for staff
  rights, nor for changes to the account (its password, `?link`);
  `before_start` assumes the zone's clock never steps back; Binding a player
  says a token login gives no rights by itself; an `expires` of `0` is
  malformed. New vectors: a 64-character binding accepted, a short mac, a
  non-hex nonce, an `expires` of `0`, and `before_start` refused before
  `replayed`.
- **0.29.1** — `slot` is also on a picture that fails the check again at
  `installing` ([Feature graphics](#feature-graphics)). Harness:
  `installed_at_turn`, the features as they stand at the op's turn, so a
  vector can narrow a slot while the pictures are fetched. New vector for
  that re-check. Clashes: a module moves other level files' object N too,
  as well as showing and hiding it.
- **0.29.0** — [Feature graphics](#feature-graphics):
  `set_arena_feature_graphics` picks the pictures an owner feature wears in
  an arena, one per [graphics slot](feature-bundle.md#graphics-slots)
  (feature-bundle 0.12.0), with the rights and switches of
  `set_arena_feature_settings`. The site sends pictures, never a level
  file: the zone fetches each one as an owner write fetches a file, only
  from `[Arenas] Sources` and at most 1 MiB, checks its header and fit by
  feature-bundle's step 16, and builds the arena's graphics file itself,
  under a name of its own (`zlgfx-…`, refused to `add_arena_file`) in that
  arena's folder. The file is rebuilt on every change to the pictures and
  removed with the feature. Two features in one arena may not declare the
  same object number, or slots for the same stock sheet:
  `install_arena_feature` and `set_arena_feature_graphics` refuse it with
  `slot_clash`, and a clash the sysop ops make leaves both out. The level
  files' own clashes are not checked, and the page says what they do.
  Co-mods may pick pictures (`arena_settings`), and `zonelink_features`
  may in a zone arena. An owner file named `zlgfx-…` before 0.29.0 stays
  an owner file, and blocks that feature's graphics file (`name_taken`).
  New codes `unknown_slot` and `slot_clash`, and error members `slot`,
  `object`, `sheet`, `with`, and `check` on `invalid_file`; owner feature
  entries gain `graphics` and `graphics_name`. `zone_info` lists
  fifty-four ops. Harness: `installed` `graphics`, `content_arena` and
  `after.level_files`. New vector file `graphics.json`; every `zone_info`
  case's `ops` gains the op, and the staff-level vectors cover it.

- **0.28.1** — [Scopes](#scopes) says which staff list entry an arena
  takes: the one for its base name, which covers every numbered copy (an
  entry under a copy's own name never counts), and for a public arena, whose
  name is all digits, the entry for the zone's public arenas. `my_rights`
  names such an entry by its base name, and the `rights` and `may` harness
  ops resolve `staff` the same way. Records still count only in the arena
  they name. New vectors for a numbered copy and a public arena; the
  vectors' staff list mod and smod for zone arena `0` move from an entry
  `0` to `(public)`, with the same answers.
- **0.28.0** — [Staff levels and scopes](#staff-levels-and-scopes): the
  classic levels `default < mod < smod < sysop`, a group zone-wide or
  scoped to one arena (the staff list's entry for the arena, or a record),
  and the higher level wins: a capability holds in an arena when any of
  the player's groups there has it, so no group takes away what another
  gives (a sysop who owns an arena stays a sysop there, and a staff list
  group for an arena no longer replaces the zone-wide group, the one
  answer that changes for 0.27 zones: `answer.json`'s
  `arena-group-overrides` now allows the read); the effective group, the
  highest-ranked, is what `my_rights` reports. An
  owner counts as an arena-scoped `smod` and a co-mod as an arena-scoped
  `mod`, through [record grants](#record-grants) that hold whatever their
  groups say, still within `OwnerWrites`, `OwnerSettings`, `OwnerScripts`,
  `OwnerControls`, `OwnerMay` and `OwnerList`. Every who-may rule is a
  named [capability](#capabilities): `arena_settings`, `arena_bots` and
  `arena_controls` (`mod`), `arena_upload`, `arena_features`,
  `arena_privacy`, `arena_comods` and `arena_scripts` (`smod`), with
  `zonelink_arenas` and `zonelink_features` zone-wide only (`sysop`); the
  co-moderator table and the who-may rules of the owner writes, script ops,
  owner feature ops, controls, bots and co-moderator ops name them, and
  [Who may use each op](#who-may-use-each-op) gathers them in one table.
  A rank picks the reported group only, and gives no power in the game.
  A zone-wide `smod` may change any arena's content and a zone-wide `mod`
  its settings, bots and controls; staff the staff list names for one
  arena may use the owner ops there at their level. The read ops also
  allow `arena_settings`. New read op [`my_rights`](#my_rights): a binding's
  zone-wide group, level and capabilities, and each arena where they have
  an arena group or a record. New harness ops `rights` and `may`; the
  `answer` harness takes `my_rights` cases. Vectors in `staff-levels.json`,
  generated by `tools/gen_zone_link_staff_levels.py`; the `zone_info`
  vectors elsewhere list `my_rights`. A minor version: a zone whose groups
  have no `arena_` capability answers every other 0.27 request as before,
  a 0.27 site never sends `my_rights`, and a 0.27 zone answers it
  `unknown_op`.
- **0.27.0** — [Every setting](#every-setting): `OwnerSettings` may begin
  with `all`, making every setting of the arena an owner setting (typed
  entries after it narrow theirs; others are `text 1024`), except the
  [locked settings](#locked-settings), which no entry makes an owner
  setting (an entry naming one, allowed before, is now ignored);
  `zone_info`'s `arenas` gains `owner_settings_all`. [Owner
  scripts](#owner-scripts): `[Arenas] OwnerScripts` (`off` by default) with
  `scripts` on `OwnerWrites` lets an owner or staff keep up to 8 Lua scripts
  per arena, each at most 64 KiB, compiled by the host's engine before they
  are kept and run under the sandbox's `server` profile with a reduced
  lua-server-api surface (no `require`, `timer`, packs or chat beyond public
  chat; `config.get(section, key)`; message and sound limits), within one
  budget, action quota and store per arena (`ScriptStoreMaxBytes`); co-mods
  read them, and `transfer_arena` disables them. A new harness op
  `owner_script` runs one. Every op that adds a module to an arena, an
  update from a version without a module included, first clears the
  arena's own keys in its section ([Applying](#applying)), and checks
  ignore those keys.
  `get_settings` also leaves out keys named for a password, secret or
  token. Wiping empty script data appends no event. Seven ops in scope `arenas`: `list_arena_scripts`,
  `get_arena_script`, `set_arena_script`, `remove_arena_script`,
  `set_arena_script_enabled`, `arena_script_log` and
  `wipe_arena_script_data`; the four that change scripts are owner writes
  with `changed` events that carry a script's SHA-256, never its source.
  New errors `compile_failed` and `no_such_script`, and `limit_reached`
  with `limit` `"scripts"`. `zone_info`'s `arenas` gains `owner_scripts`
  and `script_store_max_bytes`, and `zone_info`'s `ops` the seven ops.
  Vectors in `owner-scripts.json`; the `zone_info` vectors elsewhere list
  the new ops and members. A minor version: a 0.26 site ignores the new
  members, and a zone keeps both switches off unless its operator turns
  them on.
- **0.26.0** — [Chat tokens](#chat-tokens): a site can give a signed-in
  account a token, good for 60 seconds and one login, to log in to the
  zone's chat as its bound name without the password:
  `zlc1.<binding>.<expires>.<nonce>.<mac>`, the MAC an HMAC-SHA256 with the
  zone secret over the binding, the name in ASCII lower case, the expiry and
  the nonce. With tokens on, a password beginning with `zlc1.` is a token
  and is checked only as one; any other is checked as a password. The zone
  checks form, MAC, binding, expiry, a 60-second cap, a token from before it
  started and replay, in that order, and answers any failure as a wrong
  password; a good token is otherwise a normal login.
  Off unless the operator switches it on (`[ZoneLink] ChatTokens`). Harness
  ops `chat_token` and `check_chat_token`, vectors in `chat-token.json`. A
  minor version: nothing earlier changes.
- **0.25.0** — [Zone arenas](#zone-arenas): staff (`zonelink_arenas` in the
  global group) may use the owner writes, `arena_content`, the control ops
  and, as the owner feature ops' own rules allow staff, the owner feature
  ops on an arena that exists and has no record, public arenas such as `0`
  included. Writes land in the arena's own configuration and append no
  event; the zone keeps a local audit record of every op on a zone arena
  that reaches the `forbidden` check, done or refused. `OwnerWrites` and the
  rest of the policy still bind staff, and the operator's group SHOULD
  have `zonelink_arenas` and `zonelink_features`. Anyone
  else is `forbidden` there, where 0.24 answered `not_found`; an arena that
  neither exists nor has a record is still `not_found`, at step 5.
  [`list_arenas`](#list_arenas) entries gain `record`. Owners and co-mods
  are unchanged. New vectors in `zone-arenas.json`, including a control op
  and an owner feature op on a zone arena; `ow-content-no-record`
  is now `forbidden`, and the `list_arenas` vectors list the new member. A
  minor version: a 0.24 site ignores `record`.
- **0.24.0** — `zone_info`'s [`arenas`](#zone_info) reports the zone's
  [`OwnerLookText`](#who-may-change-features) as `owner_look_text`, `"on"` or
  `"off"` as the zone reads it, so a site can tell whether owners may set a
  pack's `text` look settings before it offers the control, and not lose an
  edit when the zone refuses it `not_owner`. A site that sees no such member
  (a zone before 0.24.0) treats it as `"on"`. The harness takes
  `owner_look_text` for a `zone_info` case. New vectors in `arenas.json`:
  `zone-info-owner-look-text-off` and `zone-info-owner-look-text-on`; the
  `zone_info` vectors elsewhere list the new member. A minor version: a 0.23
  site ignores the new member, and a 0.23 zone reports none.
- **0.23.4** — [Look in the store](#look-in-the-store) and pack choices:
  the `warn` line for a value `update_feature` drops because the new version
  has no pack, which has no `<pack_id>` to name. Wording only; no behaviour
  or vector changes.
- **0.23.3** — [Zone packs](#zone-packs): vectors for `update_feature` of a
  feature whose pack is a zone pack: an update to a version with no pack
  writes the zone pack's values in the arenas the feature ran in, in the
  same transaction, and the zone's own list keeps the pack; an update from a
  version with no pack to one whose pack is a zone pack puts the feature's
  look in place of the zone pack's values in its arenas. New fixtures
  `look-race-1.2.0.feature.zip` (no pack) and `look-race-1.3.0.feature.zip`
  (`example.look-hud` 1.0.0). No behaviour changes.
- **0.23.2** — [Zone packs](#zone-packs): the vector `zone-packs-preview-bad`
  no longer expects `stage` and `rolled_back` on a preview's error, which the
  spec gives only to ops that change features; the text of
  `configure_zone_pack` now says so for `preview`. No behaviour changes.
- **0.23.1** — [Zone packs](#zone-packs): vectors for `configure_zone_pack`'s
  failure paths: a failed store write rolled back (`internal`, stage
  `installing`, `rolled_back` true) and a failed rollback (`rollback_failed`,
  `arena` null, the zone blocked). The harness gains the `write_fails` input
  for zone pack ops. No behaviour changes.
- **0.23.0** — [Zone packs](#zone-packs): the look of the packs on the
  zone's own pack list, which are not features. `list_zone_packs` reports
  them, each with its `look` and the values set zone-wide and per arena;
  `configure_zone_pack` lets staff with `zonelink_features` set those values
  for the zone or one arena, with `preview`, checked as a feature's look
  settings are (`bad_settings`: `unknown`, `invalid`) and written to each
  arena's store in the writer's form, in a config transaction with journal,
  rollback and audit log. A value the served version's pack does not read is
  not written and is not reported. Where an installed feature with the same
  `pack_id` runs, its look settings apply and the zone pack's values are not
  written. The zone brings the stores into line at start, for a new arena,
  and in the ops that change where such a feature runs. New error
  `no_such_pack`. Owner access to
  a zone pack's own values is not defined in this version. `zone_info`'s `ops`
  gains the two ops after `feature_log`; the harness takes
  `zone_pack_files` and `zone_pack_settings`, a zone pack op case's `after`
  has `zone_packs`, and a feature op case's `after` has `stores` when a zone
  pack has `look.` keys. A feature's look applies where it runs; an owner's
  feature keeps its own look settings. Removing or updating a feature never
  takes an entry off the zone's own pack list.
  Vectors in `zone-packs.json`.

- **0.22.0** — [`adopt_arena`](#adopt_arena) adds `adopted: true` to its
  [`transferred` event](#log-and-events) to distinguish it from a transfer.
  Older sites ignore the new member. Vectors in `adopt` cover a
  transfer after adoption and refusal of archived and suspended records.

- **0.21.0** — The arena [policy](#policy) limits players, not staff
  (`zonelink_arenas` in the global group). A staff `request_arena` skips
  `PerPlayer` and `PerDay`, and staff requests no longer count towards
  `PerDay`. [`create_arena`](#create_arena): staff make an `active` arena
  for themselves or another player with no limit, logged as a request in
  mode `auto`. [`set_arena_limit`](#set_arena_limit) gives one player a
  limit of their own in place of `PerPlayer`, kept across restarts, and
  [`list_arena_limits`](#list_arena_limits) lists them.
  [`list_my_arenas`](#list_my_arenas) gains `per_player`, the player's
  limit or `null` for staff. [`transfer_arena`](#transfer_arena) no longer
  checks `to`'s limit. `zone_info`'s `ops` gains the three ops after
  `adopt_arena`; the harness's `answer` takes `limits`. Vectors in
  `limits.json`; `arenas.json`'s `transfer-limit` becomes
  `transfer-past-limit`, the `list_my_arenas` cases gain `per_player`, and
  the `zone_info` vectors list the new ops. A minor version: a 0.20 site
  ignores the new member and ops.

- **0.20.1** — An adopted record stays within the
  [`arena_event`](#arena_event-z2s) frame rules, which 0.20.0 broke: every
  site, whatever its version, would have refused a frame for an adopted
  arena as `malformed`. `adopt_arena` now refuses a name that isn't
  requestable (`name_refused`), an adopted record's `template` is the
  arena's own name rather than the empty string, and records' `name` is
  always a requestable name again. The page says how an operator renames
  a configuration arena so it can be adopted. `adopt.json`'s cases follow.
  No zone implemented 0.20.0's forms.

- **0.20.0** — [`adopt_arena`](#adopt_arena): staff with `zonelink_arenas`
  give an arena that exists and has no record (one from the zone's own
  configuration) an owner. It makes an `active` record and logs one
  `transferred` event, so a 0.3 site needs no new event kind. Before this,
  such an arena could have no owner at all: `list_my_arenas` never listed
  it and every owner write on it was `not_found`. (As first published it
  gave an adopted record an empty `template` and allowed a name that isn't
  requestable, which the frame rules refuse; 0.20.1 corrects both.) A zone
  SHOULD NOT let staff give `arenaowner` or
  `arenacomod` by hand, since those groups come from records. `zone_info`'s
  `ops` gains the op after `transfer_arena`. Vectors in `arenas.json`; the
  `zone_info` vectors list the new op. A minor version: a 0.19 site ignores
  the new op, and a 0.19 zone has none.

- **0.19.1** — A zone SHOULD show its operator each arena's owner NPC pack
  ([`set_arena_npc_pack`](#set_arena_npc_pack)); no change on the wire.
  The harness's `fetch` takes `append_zeros`. New vectors in
  `npc-packs.json`: `install_feature` refusing a feature whose id starts
  with `owner.` (`snp-feature-owner-id`), which 0.19.0 made a
  `pack_conflict` where earlier versions accepted it; and
  `set_arena_npc_pack`'s fetch refusals (over the bundle limit,
  `hash_mismatch`, `fetch_failed`, `source_denied`) and `not_data_only` for
  a bundle that is not an NPC pack.

- **0.19.0** — [`set_arena_npc_pack`](#set_arena_npc_pack), an owner write
  that puts a [data-only NPC pack](feature-bundle.md#npc-packs)
  (feature-bundle 0.9.0) in an owner's arena, unsigned, when `OwnerWrites`
  names the new kind `npcs`. It is checked at install: fetched within the
  bundle limit, checked as a bundle, data-only, without a pack, resolved
  in scope `"arena"`, and with an id under the arena's `owner.` prefix,
  which feature ids may now not use either. It applies at once, players or
  not. Adds the codes `invalid_npc_pack`, `not_data_only` and `has_pack`,
  `npc_pack` in `arena_content`, and the `npc_pack` change; `zone_info`'s
  `ops` gains the op after `set_arena_pack`. A co-mod may not use it. NPC
  packs with hooks still reach an arena only as signed features.

- **0.18.0** — A feature's pack's [look](#look-settings) (pack-format
  0.5.0): each look setting is a setting of the feature named
  `look.<key>`, its value the setting's text form, checked as pack-format's
  `read_look_value` reads it (`invalid`), never `unbound`. The zone writes
  each arena's value to the pack's store as `look.<key>` in the writer's
  form ([look in the store](#look-in-the-store), pack-settings 0.4.0), and
  an update drops one the new pack does not read, as it drops a layout. An
  owner sets one that `[owner]` names (feature-bundle 0.8.0) within its
  `choices`, `min` and `max`, and a `text` one only while `[Features]
  OwnerLookText` is `on`, the default. `list_features` and owner feature
  entries carry `look`. The harness takes `owner_look_text`, and `stores`
  lists `look.` keys. Frames and ops are unchanged. Vectors `look.json`,
  their bundles signed with a published test key
  (`conformance/test-keys/`).

- **0.17.0** — [One pack per id](#one-pack-per-id). `checking` refuses a
  feature whose pack the zone's own pack list has at another version
  (`pack_conflict`, step 3), and a zone never offers an
  [arena-only pack](#arena-only-packs) whose id its own list offers. Before
  this, a player entering such an arena got both packs, and clients ran
  both. The same version is no conflict, and neither is the entry the
  zone added for an installed feature's earlier version. A 0.16 zone
  installs such a feature and offers both. Feature op cases may have
  `zone_packs`. New vectors in `one-pack.json`. The offer rule has no
  vectors, as arena-only packs have had none since 0.5.0: no vector op
  models what a session is offered.

- **0.16.1** — A vector fixed, no change in behaviour: in `pack-choices`,
  `map-configure-path`'s value has its spaces inside it, not at either end,
  so the case does not ask a zone to keep a setting value with spaces
  around it, which a zone that keeps settings in config lines cannot.

- **0.16.0** — [Arena controls](#arena-controls): an arena's owner, and
  within limits its co-mods, run the arena from the site. `set_arena_privacy`
  makes it `open`, `invite` (only the owner, co-mods, an invite list and
  staff may enter) or `hidden` (left out of the lists); `restart_arena`
  restarts it now or sets a restart for up to seven days ahead, and
  `cancel_restart` drops that; `set_arena_messages` sets a greeting and timed
  arena messages; `arena_controls` reads all of it. The operator allows each
  kind with `[Arenas] OwnerControls` and bounds them with `InvitesMax`,
  `MessagesMax`, `MessageMinSecs` and `RestartsPerHour`, which `zone_info`'s
  `arenas` reports, and every change counts towards `WritesPerMinute` and is
  a `changed` event. `list_arenas` leaves out hidden and invite-only arenas
  for players they are not shown to. New codes `bad_time` and `no_restart`,
  and new `limit_reached` limits. A 0.15 zone does not implement the five
  ops (`unknown_op`) and reports none of the new `zone_info` members. New
  vectors in `arena-controls`; the `zone_info` vectors list the new ops and
  members.

- **0.15.1** — A vector fixed, no change in behaviour: in
  `owner-settings`, `os-dry-run-wrong-state`'s `after.content` is now
  oldyard's, the arena the case asks about, rather than skyhall's.

- **0.15.0** — A bundle's `point` and `path` [pack choices](#settings)
  (feature-bundle 0.7.0) are settings like its `layout`: checked as `point`
  and `path` settings with the entry's range, set by an arena's owner within
  `[owner]`'s `min` and `max`, and written to the pack's store as
  `feature.<key>` in the store's form, `tx,ty;tx,ty` ([pack choices in the
  store](#pack-choices-in-the-store), pack-settings 0.3.0). An update drops
  one that no longer fits the new version, as it drops a layout the new pack
  lacks. Frames and ops are unchanged.
- **0.14.0** — Owner settings carry what an editor needs. Two more
  [types](#owner-settings), `bool` (`0` or `1`) and `choice` with its
  options; an operator may give each owner setting a `label`, `help` and a
  `group` ([owner setting text](#owner-setting-text)), which `zone_info`'s
  `owner_settings` and `arena_content`'s `settings` report when set; and
  `set_arena_settings` takes `dry_run`, which [checks every
  change](#dry-run) and answers the difference and the refused rows,
  changing nothing and counting nothing. A 0.13 zone ignores a `bool` or
  `choice` entry as it ignores any broken one, sends none of the three
  members, and refuses `dry_run` as `bad_request`. (`with_changes` stays
  `arena_log`'s.) New vectors in `owner-settings`.

- **0.13.0** — A `staged_regions` setting that `[owner]` names
  (feature-bundle 0.6.0) takes [rectangles](#owner-feature-settings) as
  names in its stages, as a `region` setting does: a name beginning `rect:`
  runs to the third `,` after it, and the zone gives each rectangle a
  region named `<module id>:<key>:<stage>:<n>`, both counted from 1. So an
  owner can set staged spawns on any map. No new ops, members or codes: a
  0.12 zone refuses a rectangle in a stage as `invalid`, and a 0.12 site
  sends none. No new vectors: the zone-link vectors install only signed
  bundles, and none of the signed fixtures has a staged setting; the
  feature-bundle vectors cover the `[owner]` side.

- **0.12.0** — Bots' [senses](bots.md#senses) (bots 0.4.0): a [bot
  entry](#bot-entries) has `senses` unless the bot has the arena's default;
  `set_bots`' `add` and `set` take an optional `senses`; a `set` that
  changes senses lists the bot in the `changed` event's `set`; and
  `list_bots` has `senses`, the arena's default and whether it allows
  `machine`, so a site knows the zone takes `senses` before it sends them.
  `machine` where it is not allowed becomes `human`. The harness's `bots`,
  and each arena, may have `senses`. Vectors in `bots.json`; every
  `list_bots` answer in the vectors has `senses`. A minor version: a 0.11
  site ignores the new members, and a 0.11 zone has no `senses`, so a site
  sends it none.

- **0.11.0** — Bots' [skill](bots.md#skill) (bots 0.3.0): a [bot
  entry](#bot-entries) has `skill` unless the bot plays at the arena's
  default; `set_bots`' `add` and `set` take an optional `skill`; a `set`
  that changes a skill lists the bot in the `changed` event's `set`; and
  `list_bots` has `skills`, the arena's default and highest levels, so a
  site knows the zone takes `skill` before it sends one. A skill above the
  highest is lowered to it. The harness's `bots`, and each arena, may have
  `skill`. Vectors in `bots.json`; every `list_bots` answer in the vectors
  has `skills`. A minor version: a 0.10 site ignores the new members, and a
  0.10 zone has no `skills`, so a site sends it no `skill`.

- **0.10.0** — [Co-moderators](#co-moderators): an owner names up to
  `CoModsMax` (default 5, 0–16) players who look after the arena with
  them, with `add_arena_comod` and `remove_arena_comod`. A co-mod of an
  `active` record may use `set_arena_settings`,
  `set_arena_feature_settings`, `list_bots`, `set_bots`, `arena_content`
  and the arena's read ops, as the owner may and under the same rules, and
  nothing that uploads, installs or removes a feature, or changes the
  record. A co-mod may remove themselves. Records gain `comods`, left out
  when empty; `list_my_arenas` gains `helping`, left out when empty; the
  in-game group `arenacomod`; the argument `player`; the code
  `not_comod`; the `limit` `comods`; and the `changed` kind `comods`, so a
  co-mod change is a `changed` event that 0.6 and later sites already
  accept. `add_arena_comod` counts towards `WritesPerMinute`;
  `remove_arena_comod` does not. `transfer_arena` removes the co-mods.
  `zone_info`'s `ops` lists the two new ops after `transfer_arena`, and its
  `arenas` has `comods_max`. Vectors
  in `comods.json`; the `zone_info` vectors list the new ops. A minor
  version: a 0.9 site ignores the new ops, members and kind, and a 0.9 zone
  has no co-mods.

- **0.9.0** — [Pack choices](#settings) from feature-bundle 0.5.0 are
  settings of a feature, under the rules of [Settings](#settings) and
  [owner feature settings](#owner-feature-settings): `unknown`, `not_owner`,
  `invalid` for a value that is not a layout of the pack, arena values over
  zone values, and the ops' `WritesPerMinute` limit, journal and rollback.
  The zone passes them to the pack as `feature.<key>` keys of the [pack
  settings](pack-settings.md) store ([Pack choices in the
  store](#pack-choices-in-the-store)); pack-settings 0.2.0 reserves the
  prefix. In `update_feature`, a stored layout the new pack lacks falls
  back to the default: it is listed in `dropped` and logged, and
  `feature_log` now includes the zone's own lines. `list_features` and
  `arena_content` show the values among the settings. The harness adds
  `stores`. Vectors in `pack-choices.json`. A 0.8 zone refuses a pack
  choice as `unknown`.

- **0.8.0** — [Owner pack ids](#owner-pack-ids): pack ids that start with
  `owner.` are kept for owner packs. An owner pack's id starts with
  `owner.<arena>.`, its own arena's name (`pack_conflict` at step 5 of
  `set_arena_pack` otherwise), and no feature's pack, catalogue pack, zone
  `[Packs]` entry or module configuration uses the prefix: a zone refuses a
  feature whose pack has it with `pack_conflict` at stage `checking` (new
  step 2.3; the later checking steps move down one), so an owner pack can
  never take the id of a feature's pack, installed or not. Vectors in
  `owner-packs.json`; the owner packs of the `arenas.json` vectors now have
  their arena's prefix. A minor version: an owner pack id a 0.7 zone took
  may now be refused, and owners upload it again under the prefix.

- **0.7.0** — `zone_info` may have `play_url`: where a player plays in the
  zone from a web page, from the zone's `[ZoneLink] PlayUrl` (no default), so
  a site can link a player straight into an arena as
  `play_url?arena=<name>`. It is an `https` URL of at most 512 printable ASCII
  bytes with a plain host and optional port, no credentials and no fragment.
  A site MUST ignore an invalid one and keep the rest of the result. The
  harness op `join_link` and its vectors in `join.json`. A minor version: a
  member a 0.6 site does not read, which a 0.6 zone does not send.

- **0.6.0** — [Bots](#bots): `list_bots` and `set_bots`, in scope
  `arenas`, so an arena's owner, in their own `active` arena, and staff
  with `zonelink_arenas`, in any arena, see and manage its
  [bots](bots.md) from the site. They carry bots 0.2.0's requests: the same
  limits, checked in the same order, names, teams, match sizes and
  placement, with each `RESULT` code mapped to an error here. `OwnerWrites`
  gains `bots`; `set_bots` counts towards `WritesPerMinute` and appends a
  `changed` event whose `what` is `bots`. The codes `not_running`,
  `bots_off`, `bad_team`, `no_such_bot` and `no_such_region`, the `limit`s
  `bots`, `bots_per_player` and `matches`, and the member `index` of an
  error from one change. **`what` is open:** a `changed` event's
  `change.what` is now any string of 1–32 of `a`–`z`, `0`–`9` and `_`, and a
  site MUST accept a kind it does not know and show the event generically,
  rather than call the frame malformed; only a missing or malformed `what`
  makes it so. Under 0.4.0 and 0.5.0 an unknown `what` was malformed, which
  would make a site drop the whole frame, the arena's record with it, on
  every new kind (0.5.0's own feature kinds were missing from the list). The
  list now names every kind this page defines. A minor version: the parse
  accepts more than before, a 0.5 site ignores the new ops in `hello`, and a
  zone that does not serve the Bots pack does not implement them. A site
  still at 0.5 or earlier may drop a `bots` event's frame; it sees a gap in
  `seq` and reads the arena again.

- **0.5.0** — [Owner features](#owner-features): `install_arena_feature`,
  `set_arena_feature_settings` and `remove_arena_feature`, in scope
  `arenas`; a feature is installable by owners when it is on `OwnerList`
  and its bundle has feature-bundle 0.4.0's [`[owner]`](feature-bundle.md#owner)
  table, and owners set only the settings it names, within its limits, with
  rectangles for regions. `FeaturesMax` and its report, `features_max`;
  `arena_content`'s `features`; the codes `owner_route_removed`,
  `not_for_owners` and `wrong_version`, the problem `not_owner`, and the
  `limit`s `features` and `arenas`; owner feature ops count towards
  `WritesPerMinute`. [Arena-only packs](#arena-only-packs): an owner arena's
  packs, its 0.4.0 owner pack included, are offered only to players entering
  or in it, which 0.4.0 left unsaid. **A deliberate tightening:** the 0.3.0 route, where an
  owner used `check_feature`, `install_feature`, `configure_feature`,
  `update_feature`, `remove_feature`, `feature_log` and `list_features` for
  their own arena, is closed: a zone at 0.5.0 answers an owner's feature op
  with `owner_route_removed`, and staff use of those ops is unchanged. One
  route for owners is easier to keep safe than two. **Migrating:** a site
  sends an owner's install, settings and removal as the owner feature ops
  instead, reads the arena's owner features from `arena_content`, and
  shows `owner_route_removed` as "update the site"; a feature an owner
  installed the old way keeps running and is staff's to change, and its
  publisher adds `[owner]` for owners to install it again. A zone keeps the
  same `OwnerMay` and `OwnerList`.
- **0.4.0** — [Owner writes](#owner-writes): `set_arena_settings`,
  `set_arena_map`, `add_arena_file`, `remove_arena_file` and
  `set_arena_pack`, and the read op `arena_content`; the [owner
  policy](#owner-policy) (`OwnerWrites`, `OwnerSettings`, `WritesPerMinute`,
  `MapMaxBytes`, `FilesMax`, `FileMaxBytes`, `[Arenas] Sources`) and its
  report in `zone_info`; the map and level file checks; the event kind
  `changed` and its `change`; `ready`'s `arena_changes` and `arena_log`'s
  `with_changes`; owners may read their arena with `get_settings`, `get_map`
  and `list_files`; the codes `bad_value`, `invalid_file`, `invalid_pack`,
  `has_scripts`, `not_cosmetic`, `pack_conflict` and `no_such_file`, and the `limit`s
  `per_minute` and `files`. The names 0.3.0 reserved stand, so the level-file
  write is `add_arena_file`. An owner pack carries no scripts. A minor version: everything is new within the
  scope `arenas` and off until the operator allows it, and a 0.3 site sees
  the new ops in `hello`, ignores the new members of `zone_info`, and never
  gets a `changed` event, since it does not send `arena_changes`.
- **0.3.1** — `arena_event` carries `record`, the arena's record when the
  frame is sent, outside `event`, so the public log is unchanged. `ready`
  carries the optional `arena_after`, and the zone [catches the site
  up](#catching-up) with up to 2000 missed events before any new one. The
  harness op `catch_up`. Additive: a 0.3.0 site ignores `record` and sends no
  `arena_after`, and a 0.3.0 zone ignores `arena_after`.
- **0.3.0** — Arena ownership: the scope `arenas` and the capability
  `zonelink_arenas`; the [policy](#policy) and its report in `zone_info`;
  requestable names; records and their states; the public arena log and the
  `arena_event` frame; the ops `request_arena`, `arena_status`,
  `list_my_arenas`, `arena_log`, `approve_arena`, `decline_arena`,
  `suspend_arena`, `archive_arena`, `revive_arena` and `transfer_arena`;
  their errors; the reserved owner-write op names. `[Features] OwnerMay =
  listed` and `[Features] OwnerList`. Arena names may contain `-`. A site
  that knows only 0.2 ignores the new ops in `hello`, the `arenas` member of
  `zone_info` and the new frame; a zone that does not allow `arenas` behaves
  as before. The reasons are recorded in oss-server's decision record
  [0002](https://github.com/subspace-foundation/oss-server/blob/main/docs/adr/0002-arena-ownership.md).
- **0.2.2** — Clarifies features without a module, which feature-bundle
  0.3.0's [pack-only bundles](feature-bundle.md#pack-only-bundles) are: their
  `starting` stage ends at once, `list_features` reports each arena
  `running` or `stopped` by the arena, and `feature_log` has no lines. Says
  how an update replaces the installed pack in the lists, and that an update
  keeps the installed module id only when the installed version has a
  module. The text only changes: the new vectors, for installing, checking,
  configuring, updating and removing a pack-only feature, need a reader of
  feature-bundle 0.3.0, as a zone that takes pack-only features is.
- **0.2.1** — With the scope `features`, `zone_info` also reports
  `server_api`, `capabilities` and `modules`, so a site can resolve a
  catalogue against the zone; the harness op `zone_facts`. Additive: a site
  that knows only 0.2.0 ignores the members, and one that knows 0.2.1 treats a
  zone that leaves them out as not reporting them.
- **0.2.0** — Adds the scope `features`, the capability
  `zonelink_features`, `[Features] Sources`, `Keys` and `OwnerMay`, bundle
  signatures, the journal, the
  [feature operations](#feature-operations) (`list_features`,
  `check_feature`, `install_feature`, `configure_feature`,
  `update_feature`, `remove_feature`, `feature_log`), the `progress` frame,
  their errors, and their cases for `answer`. Read operations, frames and
  the protocol version are unchanged; a site that knows only 0.1.0 sees the
  new ops in `hello` and ignores them.
- **0.1.0** — First version: claim, proof, bindings and the read
  operations.
