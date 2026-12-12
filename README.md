# subspace-extensions

**The contract between SubSpace clients and servers for everything beyond the
original protocol.** It specifies the extension packet and the capability
handshake, the pack format, the Lua APIs that packs and server modules run
against, and the sandbox limits around them. It does this in prose that does not
depend on any programming language, and in conformance vectors: JSON test cases
that every implementation runs and must pass.

A client and a server that both pass the vectors for a feature can use that
feature with each other, whoever wrote them and in whatever language. Classic
clients and servers that know nothing of extensions keep working, because the
extension traffic is only sent after both sides have said they understand it.

The implementations that run these vectors today:

| Repository | Side | Language |
|---|---|---|
| [oss-client](https://github.com/subspace-foundation/oss-client) | client | Rust |
| [oss-server](https://github.com/subspace-foundation/oss-server) | server | Rust |
| [subspaceserver-extensions](https://github.com/subspace-foundation/subspaceserver-extensions) | server (plugin for SubspaceServer) | C# |

Any other implementation is welcome to run them too; nothing here is specific to
those three.

New here? [The extension packet and CAPS, in brief](docs/extension-packet-in-brief.md)
is a one-page introduction to the framing, the handshake and how to add a
message.

> **Status: draft.** Every page is at version 0.x and may change incompatibly.
> The extension packet's type byte, `0x40`, is provisional until it has been
> confirmed that unmodified Continuum clients ignore it.

## Layout

```
docs/                    short introductions; the spec pages are normative
spec/                    the specification, one Markdown page per feature
  README.md              index of the pages and the rules every page follows
  _template.md           starting point for a new page
conformance/
  schema/                JSON Schemas for vector files and for spec page front matter
  vectors/<spec id>/     conformance cases for spec/<spec id>.md, as JSON
  fixtures/<spec id>/    binary inputs that cases refer to (zips, captures made up for the test)
templates/
  banner-pack/           a starting point for an animated banner pack, with a guide
tools/
  validate.py            the checker the ci job runs
  banner_kit.py          check, build and preview banner packs (spec/banners.md)
  tests/                 tests for the tools
```

How to write and read a vector file is in
[conformance/README.md](conformance/README.md). How to write a spec page is in
[spec/README.md](spec/README.md).

## Versioning

**Each spec page has its own version**, in its front matter, following
semantic versioning:

- **0.x** — draft. Anything may change, including incompatibly, in a minor
  release. A page cannot be marked `stable` while it is at 0.x.
- **Major** (from 1.0) — an incompatible change: bytes on the wire, a removed
  field, a behaviour an existing peer would get wrong.
- **Minor** — a compatible addition: a new optional field, a new message that
  older peers ignore, a new API function.
- **Patch** — clarified wording, and new vectors for behaviour the page already
  required.

**The repository as a whole is released by tag**, `vMAJOR.MINOR.PATCH`. A tag
is a snapshot of every page and every vector at once. The tag's major goes up
when any page's major does, its minor when any page's minor does, and its patch
otherwise. Until the first tag exists, implementations pin a commit of `main`.

**Every vector file names the page version it was written against**
(`spec_version`). The checker refuses a vector that names a newer version than
the page, or another major.

**How an implementation states what it conforms to.** It says which tag of this
repository it was tested against and which pages it implements, for example:

> Conforms to subspace-extensions v0.3.0: `extension-packet`, `pack-format`.

Conformance is claimed per page, never per case: claiming a page means passing
every vector under `conformance/vectors/<page id>/` at that tag. The
implementation's own CI should fetch this repository at that tag and run those
vectors, so the claim is checked rather than remembered.

**On the wire**, the capability handshake advertises a version per feature, and
those versions are the spec pages' versions. The encoding is defined by the
handshake's own page.

## Contributing

A feature that more than one implementation will support starts here, as a
spec page with vectors, before any implementation merges it. See
[CONTRIBUTING.md](CONTRIBUTING.md).

## Licence

MIT. See [LICENSE](LICENSE). The specification and vectors are deliberately
under a permissive licence so that an implementation under any licence can
include the vectors in its own test suite.
