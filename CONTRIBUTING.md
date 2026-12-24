# Contributing to subspace-extensions

This repository is the contract. Implementations follow it; it does not follow
them.

## Before you commit anything

**Read [the "What must never reach this repository" section of
`CLAUDE.md`](CLAUDE.md#what-must-never-reach-this-repository).** It applies to
commit messages, branch names, issue and pull-request text as well as to files,
and to test vectors and fixtures in particular: every name, address and value in
a vector is invented.

## A shared feature starts here

**A feature that both the Rust and the C# servers implement — or any client and
server written by different people — starts in this repository, with vectors.**
The order is:

1. **An issue here** saying what the feature is for and which implementations
   intend to support it.
2. **A pull request here** with the spec page (or the change to one) and its
   conformance vectors, together. A page change that alters required behaviour
   without vectors that check it is not mergeable; neither are vectors for
   behaviour the page does not state.
3. **Implementations** merge their support only after that pull request has
   merged, and run the vectors in their own CI.

If an implementation finds the spec ambiguous or wrong, the fix is a pull
request here first, not a local reading of it. If two implementations disagree,
whichever one the vectors fail is wrong; if the vectors do not decide it, the
vectors are incomplete and that is the bug to fix.

## Writing a spec page

Copy [spec/_template.md](spec/_template.md) to `spec/<id>.md` and follow
[spec/README.md](spec/README.md). In short: front matter with `id`, `title`,
`version`, `status`, and the `ops` and `errors` your vectors use; byte layouts
as tables with worked examples; normative words (MUST, SHOULD, MAY) only where
you mean them.

The table of pages in spec/README.md is generated from the front matter.
After adding a page, or changing a page's `version` or `status`, run
`python3 tools/gen_spec_index.py` rather than editing the table; the tests
fail while it is out of date.

## Writing vectors

Follow [conformance/README.md](conformance/README.md). Cover the failures as
well as the successes: truncated input, oversize input, unknown values,
anything a hostile peer could send. A negative case is worth at least as much as
a positive one.

## Versions

Bump the page's `version` in the same pull request as the change, by the rules
in the [README](README.md#versioning). Vectors that test new behaviour name the
new version in `spec_version`.

## Checks

Pull requests need two checks to merge: **`ci`** (below) and **`claude-review`**.
Run `ci` locally before pushing:

```sh
python3 -m pip install -r tools/requirements.txt
python3 -m unittest discover -s tools/tests -v
python3 tools/validate.py
```

`ci` checks every vector file against the schema and against its spec page, and
every relative Markdown link and anchor in the repository. If the checker itself
needs to change, change its tests in the same pull request.
