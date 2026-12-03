# subspace-extensions — agent conventions

The specification and conformance vectors for Open SubSpace extensions: the
extension packet and capability handshake, the pack format, the Lua APIs and
their sandbox. Licence **MIT**. This repository is the contract that the Rust
client and server and the C# SubspaceServer plugin all implement; it contains
no implementation code beyond the checker in `tools/`.

## What must never reach this repository

**This section is identical in all four public repositories. Change it in all four or
in none.** It is written as a test rather than a list on purpose: a rule written as a
list of past mistakes guards only the places where mistakes have already happened.

### The test

**Before anything is committed, ask: does this narrow the search for someone trying to
obtain the material that is being kept back?** If it does, it does not go in — however
small it is, however incidental to what you were doing, and whatever else in the commit
is perfectly fine.

That test is the rule. There is deliberately no list of examples under it: **an example
of what is being kept back would describe what is being kept back**, which is the thing
the test exists to prevent.

### What fails it

**Anything specific about the withheld material fails the test** — its nature, how it
works, how it is made or organised, where it came from, where it is kept, why it is kept
back, or anything about any of those. Paraphrase counts, and so does a partial answer: a
detail is not made safe by being small, vague or incomplete, because a search is
narrowed a little at a time. A denial counts too, since a denial names the thing it
denies.

**The names of anything private fail it as well** — repositories, tools, files, paths,
notes, and any relationship stated between them. A private name is a pointer, so a bare
name with nothing else said about it can be the whole leak.

**So does a signpost.** A sentence that tells a reader where withheld detail is kept, or
to look somewhere for it, fails the test even when it names nothing. Drop the sentence;
do not reword it into a vaguer signpost.

### Where this applies

**Not only to file content.** All of it applies equally to:

- **commit messages**, subject and body;
- **branch names and tag names**;
- code comments, test fixtures and their headers, documentation prose, changelog
  entries;
- issue and pull-request text, release notes, CI logs and workflow output;
- and anything a note or report quotes out of any of the above.

**A repository is its history, not its tip.** Taking something out at the tip does not
unpublish it. Once a commit is pushed, the only remedies are a rewrite and the lead's
decision, so the cheap moment is before the commit, every time.

### It applies to passing remarks

**The subject of a commit does not limit the rule.** A commit about something unrelated
is checked exactly as carefully as one about the private material, because that is
where nobody is looking. An aside, a parenthesis, a "while I was at it", a name
mentioned only to explain something else — those are where this kind of thing slips
through, not in the places anyone is guarding.

### Fixtures, examples and screenshots are invented

**Test fixtures, examples and screenshots use invented names and values, never a real
account, settings file, log or capture.** That covers player and login names, zone and
server names, hosts and addresses, identities, keys and passwords. A value copied from
the machine you are working on, or from a real session, is a real person's, however
much it looks like ordinary test data — and a "realistic" example is exactly where one
gets copied in. Make one up.

### When you find something the guard missed

**Report it to the lead, and add it to the guard, in the same change.** Do not handle it
quietly and move on: a gap that is noticed and not closed is a gap that gets found again
the hard way. **Do not add it to this section as an example** — this section is public,
and an example here would publish the very thing the guard was just taught to stop.

### What is permitted, so this is not read as a gag

- **Compatibility is permitted. The method is not.** A public client or server may be
  fully compatible with the original. What may not appear is anything about how.
- **Saying that something is supplied by a private module is allowed**, and so is naming
  the public interface it plugs into. The cipher trait, the security hooks and the
  documentation describing their shape are this repository's own contents and belong
  here. They are what makes the rest work unchanged.
- **Saying the material exists and is being kept back is allowed**, including in public
  documentation, as long as the saying carries nothing that fails the test above. The
  public repositories already say it, and should.
- **The VIE-era stack and OpenSec are public in full**, constants, vectors and all.
  Nothing in this section narrows them, and nothing here is a reason to redact them.

### The mechanical check

A local guard refuses a commit whose staged content, message or ref names match a
private pattern list. **The list is not in this repository and must never be**: a
denylist of forbidden terms, committed to a public repository, is itself a disclosure —
the most efficient index to the problem anyone could write. It is kept outside this
repository, and the hooks that read it live in `.git/hooks`, which is neither committed
nor cloned.

Three things about it that matter more than its existence:

- **It fails closed.** If it cannot find or read its list it refuses the commit and says
  so. A check that passes when it cannot find its list is worse than no check at all.
- **It is a floor, not a ceiling.** It matches known shapes and has nothing to say about
  one nobody has thought of yet. **The test at the top of this section is the rule; the
  guard only catches the part of it that a regular expression can see.**
- **A clone does not have it.** Anyone working from a fresh clone, without the private
  list, has no guard at all — only this section and review. That is the price of not
  publishing the list, and it is the right way round: the written rule travels, the index
  does not.

Bypassing the guard with `--no-verify` is a decision to report to the lead, not a step.

### When in doubt

**It does not go in.** There is no deadline that trades against this. It cannot be
reasoned around case by case, and it does not expire. Ask the lead instead of deciding.

The reasoning behind all of the above is recorded as decisions **`D10`, `D17`, `D19`
and `D33`**. If you think one of them is wrong, that is a question for the lead rather
than an edit.

## If the local-only card is not beside this file

This repository is one of several developed together, and what is agreed across them —
conventions, decisions already taken, and work already in progress — is recorded outside
it, in a checkout that the local-only card beside this file names. That card is
deliberately not committed, so a working copy can arrive without it: a fresh clone does,
and so does a secondary working tree made from this one.

**A missing card is not evidence that there is no earlier work.** If you are working
here and it is not present, stop and ask for it rather than carrying on from this file
alone. Do not re-decide something that has already been settled, and do not start work
that may already belong to somebody else.

## The project's name

**This section is identical in all four public repositories. Change it in all four or
in none.**

The project is called Open SubSpace, written as two words with a capital S at the start
of Sub and of Space. Its repositories, crates, programs and folders carry the lower-case
prefix oss-, which is the three capitals of Open SubSpace: oss-core, oss-server,
oss-client, oss-bot. In text a player or operator reads, the name is written in full,
never as OSS on its own, because OSS usually means open-source software. SubSpace and
Continuum are the names of the original games; Open SubSpace is an independent,
compatible implementation and is not affiliated with their authors.

## What this repository is for

- **A feature both servers implement starts here**, as a spec page and its
  vectors in one pull request, before either implementation merges it. See
  [CONTRIBUTING.md](CONTRIBUTING.md).
- **Language-independent.** Pages describe bytes and behaviour, never a Rust or
  C# type. Vectors are JSON that any harness can load.
- **Upstream-friendly and general.** Nothing here is specific to one zone or
  one deployment. A feature is described so that any client or server could
  implement it.

## Layout

- `spec/<id>.md` — one page per feature, with YAML front matter (`id`, `title`,
  `version`, `status`, `ops`, `errors`). Rules in [spec/README.md](spec/README.md).
- `conformance/vectors/<id>/*.json` — cases for that page. Format in
  [conformance/README.md](conformance/README.md).
- `conformance/fixtures/<id>/` — binary inputs that cases name through `*_file`
  members. Invented, every one.
- `conformance/schema/` — JSON Schemas for vector files and page front matter.
- `tools/validate.py` — the checker the `ci` job runs; `tools/tests/` tests it.

## Rules

- **Spec and vectors change together.** A change to required behaviour comes with
  vectors that check it, and bumps the page's `version` by the rules in
  [the README](README.md#versioning).
- **Negative cases are not optional.** Truncated, oversize, unknown and hostile
  inputs get vectors, tagged `negative` or `security`.
- **Every value in a vector or fixture is invented** (see the disclosure test
  above): player and zone names, hosts, keys, archives, captures.
- **Never weaken the checker or the schema to get a vector through.** If the
  schema is wrong, fix it with a test in `tools/tests/` in the same change.
- The type byte `0x40` is provisional: pages stay at 0.x `draft` until it is
  confirmed that unmodified Continuum clients ignore it.

## Before committing

```sh
python3 -m pip install -r tools/requirements.txt   # once, in a virtualenv
python3 -m unittest discover -s tools/tests -v
python3 tools/validate.py
```

Both must pass; the `ci` job runs exactly these. Pull requests also need the
`claude-review` check.
