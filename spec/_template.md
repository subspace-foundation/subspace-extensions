---
id: example-feature
title: Example feature
version: 0.1.0
status: draft
ops: [decode, encode]
errors: [truncated]
---

<!--
Copy this file to spec/<id>.md, set the front matter, and delete this comment.
Files whose names start with "_" are not checked as spec pages.
-->

# Example feature

One paragraph: what this feature is for and who implements it (client, server,
or both).

## Compatibility

How a peer that does not support this feature is protected from it: what is
negotiated first, and what happens when it is not.

## Layout

| Offset | Size | Type | Field | Meaning |
|---|---|---|---|---|
| 0 | 1 | u8 | `kind` | ... |
| 1 | n | bytes | `payload` | ... |

### Worked example

```
01 ab cd   kind = 1, payload = ab cd
```

## Operations

- **`decode`** — input `bytes_hex`; result `{ "kind": ..., "payload_hex": ... }`.
- **`encode`** — the reverse.

## Errors

- **`truncated`** — the input ended before a complete value.

## Security considerations

Limits on sizes and counts, and what an implementation does with hostile input.
