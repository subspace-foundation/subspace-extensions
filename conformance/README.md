# Conformance vectors

The vectors are the part of the contract a machine can check. Every
implementation loads them, runs each case, and compares its result with the
case's expectation. An implementation conforms to a spec page when it passes
every case for that page.

## Where they live

```
conformance/vectors/<spec id>/<name>.json   cases for spec/<spec id>.md
conformance/fixtures/<spec id>/...          binary inputs those cases refer to
conformance/schema/vectors.schema.json      the schema every vector file matches
```

`conformance/test-keys/` holds Ed25519 private keys that sign test fixtures,
so anyone can rebuild those fixtures and their vectors. They are public, are
test keys only, and sign nothing real: no zone or catalogue should trust them.
`test-fixtures-look.key` signs the zone-link `look-race-*` bundles, and the
`psf-*` bundles that zone-link's `pack-signature-files.json` installs; the
pack signatures inside the `psf-*` bundles are by the invented keys of
`tools/gen_pack_signature_vectors.py`.

A fixture is checked by every page it passes through, not only the one whose
vector names it. A bundle a zone-link case installs or updates successfully
must also pass feature-bundle's checks and its pack pack-format's, so when a
fixture is built or rebuilt, run it through those pages' own operations (for
a bundle, `check_feature`) and keep it only if they accept it. A fixture that
one page accepts and another refuses makes the vectors contradict each other,
and no implementation can pass them all.

Split a page's cases into files however reads best (one per op, or one per
section). A case is addressed as `<spec id>/<file name without .json>/<case id>`,
which is what an implementation should print when a case fails.

## A vector file

```json
{
  "$schema": "../../schema/vectors.schema.json",
  "spec": "example-feature",
  "spec_version": "0.1.0",
  "description": "Decoding example-feature frames.",
  "cases": [
    {
      "id": "decode-one-byte-payload",
      "description": "Kind 1 with a single payload byte.",
      "section": "layout",
      "op": "decode",
      "input": { "bytes_hex": "01ff" },
      "expect": { "ok": { "kind": 1, "payload_hex": "ff" } }
    },
    {
      "id": "decode-empty",
      "description": "No bytes at all is refused.",
      "op": "decode",
      "input": { "bytes_hex": "" },
      "expect": { "error": "truncated" },
      "tags": ["negative"]
    }
  ]
}
```

| Field | Required | Meaning |
|---|---|---|
| `spec` | yes | The spec page id. Must match the directory the file is in. |
| `spec_version` | yes | The page version the cases were written against: same major as the page, not newer. |
| `description` | yes | What the file covers. |
| `cases[].id` | yes | Lower case, digits and hyphens; unique in the file. |
| `cases[].description` | yes | What the case checks, in a sentence. |
| `cases[].section` | no | Anchor of the page heading the case tests. Must exist. |
| `cases[].op` | yes | What to do with `input`. Must be in the page's `ops`, which the page defines. |
| `cases[].input` | yes | An object; its shape is defined by the op. |
| `cases[].expect` | yes | Exactly one of `{"ok": <result>}` or `{"error": "<code>"}`. The code must be in the page's `errors`. |
| `cases[].tags` | no | Free labels, e.g. `negative`, `security`. |

## Value conventions

- **Bytes** go in members whose name ends in `_hex`: lower-case hex, two digits
  per byte, no spaces or prefix. `""` is zero bytes.
- **Files** go in members whose name ends in `_file`: a path relative to
  `conformance/fixtures/`. The file must exist and may not be outside that
  directory. Use this for inputs that are awkward as hex, such as archives.
  Every fixture must be used by at least one case.
- **Numbers** are integers unless the page says otherwise. Values that may not
  fit in a double (above 2^53) are written as decimal strings.
- **Text** is UTF-8.
- **Newer versions:** a case whose id says `newer-major`, `newer-minor` or
  `newer-patch` and whose input holds a manifest `api = "x.y.z"` must name a
  version newer than its page's own in that way. So when a page's version
  goes up, the validator points at the cases that need a newer version.
- All other members are defined by the op, in the spec page.

All of it is invented for the test. No real account, zone, address, key or
capture is ever used as a vector or fixture, however ordinary it looks.

## How an implementation runs them

1. For each spec page it claims, read every file in
   `conformance/vectors/<spec id>/`.
2. For each case, run `op` on `input`.
3. **`ok`**: the result, converted to JSON, must equal `ok` exactly — same
   members, same values, member order ignored.
4. **`error`**: the operation must refuse the input with that error code, and
   must not crash, hang or allocate without bound while doing so. Refusing
   with a different code is a failure.
5. A case whose `op` the implementation has no harness for is a failure, not a
   skip: claiming a page means supporting all of its ops.

## Checking them

`python3 tools/validate.py` checks every vector file against the schema and
against its spec page, and is what the `ci` job runs. It does not run the cases:
that is each implementation's job.
