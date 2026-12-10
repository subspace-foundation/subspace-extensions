#!/usr/bin/env python3
"""Validate the spec pages, the conformance vectors and the Markdown links.

This is what the `ci` job runs. It needs only the packages in
tools/requirements.txt and checks, in order:

1. Both JSON Schemas under conformance/schema/ are valid schemas.
2. Every spec page (spec/<id>.md, except README.md and files starting with
   `_`) has front matter that matches spec-page.schema.json, and its `id` is
   its file name.
3. Every vector file (conformance/vectors/<spec>/<name>.json) is strict JSON,
   matches vectors.schema.json, and agrees with the spec page it names: the
   page exists, the versions are compatible, each case's `op`, `error` and
   `section` are declared by that page, case ids are unique, `*_hex` values are
   hex and `*_file` values name an existing fixture.
4. Every file under conformance/fixtures/ is referenced by some case.
5. Every relative Markdown link in the repository resolves, including its
   `#anchor` when it points at a Markdown file.

Usage: python tools/validate.py [--root DIR]
Exit status 0 when everything passes, 1 with one line per problem otherwise.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

import yaml
from jsonschema import Draft202012Validator

SPEC_SCHEMA = "conformance/schema/spec-page.schema.json"
VECTORS_SCHEMA = "conformance/schema/vectors.schema.json"
SPEC_DIR = "spec"
VECTORS_DIR = "conformance/vectors"
FIXTURES_DIR = "conformance/fixtures"

HEX_RE = re.compile(r"^(?:[0-9a-f]{2})*$")
SEMVER_RE = re.compile(r"^(\d+)\.(\d+)\.(\d+)$")
# A manifest's `api = "x.y.z"` line, in a string of a case's input.
MANIFEST_API_RE = re.compile(r'^\s*api\s*=\s*"(\d+)\.(\d+)\.(\d+)"', re.MULTILINE)
# A case id saying its manifest is written for a newer version of the page.
NEWER_RE = re.compile(r"(?:^|-)newer-(major|minor|patch)(?:-|$)")
SKIP_DIRS = {".git", "node_modules", ".venv", "venv", "__pycache__"}
# Files that only mark an otherwise empty directory.
PLACEHOLDERS = {".gitkeep"}


class Problems:
    def __init__(self, root: Path) -> None:
        self.root = root
        self.items: list[str] = []

    def add(self, path: Path | str, message: str) -> None:
        if isinstance(path, Path):
            try:
                path = path.relative_to(self.root).as_posix()
            except ValueError:
                path = str(path)
        self.items.append(f"{path}: {message}")


# --- JSON -----------------------------------------------------------------


def _reject_duplicates(pairs):
    seen = {}
    for key, value in pairs:
        if key in seen:
            raise ValueError(f"duplicate key {key!r}")
        seen[key] = value
    return seen


def _reject_constant(name):
    raise ValueError(f"non-standard JSON value {name}")


def load_strict_json(path: Path):
    text = path.read_text(encoding="utf-8")
    return json.loads(
        text,
        object_pairs_hook=_reject_duplicates,
        parse_constant=_reject_constant,
    )


def schema_errors(validator: Draft202012Validator, instance) -> list[str]:
    out = []
    for err in sorted(validator.iter_errors(instance), key=lambda e: list(e.path)):
        where = "/".join(str(p) for p in err.path) or "(top level)"
        out.append(f"schema: at {where}: {err.message}")
    return out


# --- Markdown -------------------------------------------------------------

FENCE_RE = re.compile(r"^\s*(```|~~~)")
HEADING_RE = re.compile(r"^(#{1,6})\s+(.*?)\s*#*\s*$")
INLINE_LINK_RE = re.compile(r"!?\[(?:[^\]\\]|\\.)*\]\(\s*<?([^)\s>]+)>?(?:\s+\"[^\"]*\")?\s*\)")
REF_DEF_RE = re.compile(r"^\s{0,3}\[[^\]]+\]:\s*<?(\S+?)>?(?:\s+.*)?$")
CODE_SPAN_RE = re.compile(r"`+[^`]*`+")
EXTERNAL_RE = re.compile(r"^[a-zA-Z][a-zA-Z0-9+.-]*:")


def split_front_matter(text: str) -> tuple[str | None, str]:
    """Return (front matter or None, body)."""
    if not text.startswith("---\n"):
        return None, text
    end = text.find("\n---\n", 4)
    if end == -1:
        return None, text
    return text[4:end], text[end + 5 :]


def prose_lines(text: str):
    """Yield (line number, line) outside fenced code blocks."""
    in_fence = None
    for number, line in enumerate(text.splitlines(), 1):
        m = FENCE_RE.match(line)
        if m:
            if in_fence is None:
                in_fence = m.group(1)
            elif m.group(1) == in_fence:
                in_fence = None
            continue
        if in_fence is None:
            yield number, line


def github_slug(heading: str) -> str:
    text = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", heading)  # links -> text
    text = text.replace("`", "")
    text = re.sub(r"<[^>]+>", "", text)
    text = text.strip().lower()
    text = re.sub(r"[^\w\- ]", "", text)
    return text.replace(" ", "-")


def anchors_of(text: str) -> set[str]:
    _, body = split_front_matter(text)
    seen: dict[str, int] = {}
    out = set()
    for _, line in prose_lines(body):
        m = HEADING_RE.match(line)
        if not m:
            continue
        slug = github_slug(m.group(2))
        n = seen.get(slug, 0)
        seen[slug] = n + 1
        out.add(slug if n == 0 else f"{slug}-{n}")
    for m in re.finditer(r"<a\s+(?:name|id)=\"([^\"]+)\"", body):
        out.add(m.group(1))
    return out


def links_of(text: str):
    for number, line in prose_lines(text):
        m = REF_DEF_RE.match(line)
        if m:
            yield number, m.group(1)
            continue
        for m in INLINE_LINK_RE.finditer(CODE_SPAN_RE.sub("", line)):
            yield number, m.group(1)


def markdown_files(root: Path):
    for path in sorted(root.rglob("*.md")):
        if any(part in SKIP_DIRS for part in path.relative_to(root).parts):
            continue
        yield path


def check_links(root: Path, problems: Problems) -> None:
    anchor_cache: dict[Path, set[str]] = {}

    def anchors(path: Path) -> set[str]:
        if path not in anchor_cache:
            anchor_cache[path] = anchors_of(path.read_text(encoding="utf-8"))
        return anchor_cache[path]

    for md in markdown_files(root):
        text = md.read_text(encoding="utf-8")
        for number, target in links_of(text):
            if EXTERNAL_RE.match(target) or target.startswith("//"):
                continue
            path_part, _, anchor = target.partition("#")
            path_part = path_part.split("?", 1)[0]
            if path_part:
                base = root if path_part.startswith("/") else md.parent
                dest = (base / path_part.lstrip("/")).resolve()
                try:
                    dest.relative_to(root.resolve())
                except ValueError:
                    problems.add(md, f"line {number}: link {target!r} leaves the repository")
                    continue
                if not dest.exists():
                    problems.add(md, f"line {number}: link {target!r}: no such file")
                    continue
            else:
                dest = md.resolve()
            if anchor and dest.is_file() and dest.suffix == ".md":
                if anchor not in anchors(dest):
                    problems.add(md, f"line {number}: link {target!r}: no heading with that anchor")


# --- Spec pages -----------------------------------------------------------


class SpecPage:
    def __init__(self, meta: dict, anchors: set[str]) -> None:
        self.id = meta["id"]
        self.version = meta["version"]
        self.ops = set(meta.get("ops", []))
        self.errors = set(meta.get("errors", []))
        self.anchors = anchors


def load_spec_pages(root: Path, problems: Problems) -> dict[str, SpecPage]:
    schema = load_strict_json(root / SPEC_SCHEMA)
    validator = Draft202012Validator(schema)
    pages: dict[str, SpecPage] = {}
    spec_dir = root / SPEC_DIR
    if not spec_dir.is_dir():
        problems.add(SPEC_DIR, "missing directory")
        return pages
    for md in sorted(spec_dir.glob("*.md")):
        if md.name == "README.md" or md.name.startswith("_"):
            continue
        text = md.read_text(encoding="utf-8")
        front, _ = split_front_matter(text)
        if front is None:
            problems.add(md, "no front matter (a block between '---' lines at the top)")
            continue
        try:
            meta = yaml.safe_load(front)
        except yaml.YAMLError as exc:
            problems.add(md, f"front matter is not valid YAML: {exc}")
            continue
        if not isinstance(meta, dict):
            problems.add(md, "front matter must be a mapping")
            continue
        errs = schema_errors(validator, meta)
        for e in errs:
            problems.add(md, e)
        if errs:
            continue
        if meta["id"] != md.stem:
            problems.add(md, f"id {meta['id']!r} must equal the file name {md.stem!r}")
            continue
        pages[meta["id"]] = SpecPage(meta, anchors_of(text))
    for sub in sorted(p for p in spec_dir.iterdir() if p.is_dir()):
        problems.add(sub, "spec pages are flat files in spec/; no subdirectories")
    return pages


# --- Vectors --------------------------------------------------------------


def semver(v: str) -> tuple[int, int, int]:
    m = SEMVER_RE.match(v)
    assert m, v  # already checked by the schema
    return tuple(int(x) for x in m.groups())  # type: ignore[return-value]


def walk_values(value, path=""):
    """Yield (key, value, json path) for every object member, recursively."""
    if isinstance(value, dict):
        for k, v in value.items():
            here = f"{path}/{k}"
            yield k, v, here
            yield from walk_values(v, here)
    elif isinstance(value, list):
        for i, v in enumerate(value):
            yield from walk_values(v, f"{path}/{i}")


def strings_of(value):
    """Yield every string in a JSON value, recursively."""
    if isinstance(value, str):
        yield value
    elif isinstance(value, dict):
        for v in value.values():
            yield from strings_of(v)
    elif isinstance(value, list):
        for v in value:
            yield from strings_of(v)


def newer_problem(case: dict, page_version: str) -> str | None:
    """A case whose id says `newer-major`, `newer-minor` or `newer-patch`
    and whose input holds a manifest `api = "x.y.z"` must name a version
    newer than the page's own in that way, so a page bump can't leave the
    case describing the current version."""
    m = NEWER_RE.search(case["id"])
    if m is None:
        return None
    part = m.group(1)
    have = semver(page_version)
    for text in strings_of(case["input"]):
        for api in MANIFEST_API_RE.findall(text):
            want = tuple(int(x) for x in api)
            newer = {
                "major": want[0] > have[0],
                "minor": want[0] == have[0] and want[1] > have[1],
                "patch": want[:2] == have[:2] and want[2] > have[2],
            }[part]
            if not newer:
                v = ".".join(api)
                return (
                    f"says newer-{part}, but its manifest's api {v} is not a newer "
                    f"{part} version than the page's {page_version}"
                )
    return None


def check_vector_file(
    root: Path,
    path: Path,
    validator: Draft202012Validator,
    pages: dict[str, SpecPage],
    referenced: set[Path],
    problems: Problems,
) -> None:
    try:
        doc = load_strict_json(path)
    except (ValueError, UnicodeDecodeError) as exc:
        problems.add(path, f"not well-formed JSON: {exc}")
        return
    errs = schema_errors(validator, doc)
    for e in errs:
        problems.add(path, e)
    if errs:
        return

    spec_id = doc["spec"]
    if path.parent.name != spec_id:
        problems.add(path, f"spec is {spec_id!r} but the file is in {path.parent.name!r}/")
    page = pages.get(spec_id)
    if page is None:
        problems.add(path, f"no spec page spec/{spec_id}.md (or its front matter is invalid)")
        return
    want, have = semver(doc["spec_version"]), semver(page.version)
    if want[0] != have[0] or want > have:
        problems.add(
            path,
            f"spec_version {doc['spec_version']} is not compatible with "
            f"spec/{spec_id}.md version {page.version} (same major, not newer)",
        )

    fixtures_root = (root / FIXTURES_DIR).resolve()
    seen_ids: set[str] = set()
    for i, case in enumerate(doc["cases"]):
        where = f"case {case['id']!r}"
        if case["id"] in seen_ids:
            problems.add(path, f"{where}: duplicate case id")
        seen_ids.add(case["id"])
        if case["op"] not in page.ops:
            problems.add(path, f"{where}: op {case['op']!r} is not in spec/{spec_id}.md 'ops'")
        err = case["expect"].get("error")
        if err is not None and err not in page.errors:
            problems.add(path, f"{where}: error {err!r} is not in spec/{spec_id}.md 'errors'")
        stale = newer_problem(case, page.version)
        if stale is not None:
            problems.add(path, f"{where}: {stale}")
        section = case.get("section")
        if section is not None and section not in page.anchors:
            problems.add(path, f"{where}: section {section!r} is not a heading in spec/{spec_id}.md")
        for key, value, jpath in walk_values({"input": case["input"], "expect": case["expect"]}):
            if key.endswith("_hex"):
                if not isinstance(value, str) or not HEX_RE.match(value):
                    problems.add(
                        path,
                        f"{where}: {jpath} must be lower-case hex, two digits per byte, no spaces",
                    )
            elif key.endswith("_file"):
                if not isinstance(value, str) or not value:
                    problems.add(path, f"{where}: {jpath} must be a path under {FIXTURES_DIR}/")
                    continue
                target = (fixtures_root / value).resolve()
                try:
                    target.relative_to(fixtures_root)
                except ValueError:
                    problems.add(path, f"{where}: {jpath} leaves {FIXTURES_DIR}/")
                    continue
                if not target.is_file():
                    problems.add(path, f"{where}: {jpath}: no fixture {FIXTURES_DIR}/{value}")
                    continue
                referenced.add(target)


def check_vectors(root: Path, pages: dict[str, SpecPage], problems: Problems) -> None:
    schema = load_strict_json(root / VECTORS_SCHEMA)
    validator = Draft202012Validator(schema)
    vectors = root / VECTORS_DIR
    referenced: set[Path] = set()
    if not vectors.is_dir():
        problems.add(VECTORS_DIR, "missing directory")
    else:
        for path in sorted(vectors.rglob("*")):
            if path.is_dir() or path.name in PLACEHOLDERS or path.name == "README.md":
                continue
            rel = path.relative_to(vectors)
            if path.suffix != ".json":
                problems.add(path, "only .json vector files belong here")
            elif len(rel.parts) != 2:
                problems.add(path, f"vector files live at {VECTORS_DIR}/<spec id>/<name>.json")
            else:
                check_vector_file(root, path, validator, pages, referenced, problems)

    fixtures = root / FIXTURES_DIR
    if fixtures.is_dir():
        for path in sorted(fixtures.rglob("*")):
            if path.is_dir() or path.name in PLACEHOLDERS or path.name == "README.md":
                continue
            if path.resolve() not in referenced:
                problems.add(path, "fixture is not referenced by any case")


# --- Entry point ----------------------------------------------------------


def validate(root: Path) -> list[str]:
    root = root.resolve()
    problems = Problems(root)
    for rel in (SPEC_SCHEMA, VECTORS_SCHEMA):
        try:
            Draft202012Validator.check_schema(load_strict_json(root / rel))
        except Exception as exc:  # noqa: BLE001 - report any failure as a problem
            problems.add(rel, f"not a valid JSON Schema: {exc}")
    if problems.items:
        return problems.items
    pages = load_spec_pages(root, problems)
    check_vectors(root, pages, problems)
    check_links(root, problems)
    return problems.items


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument(
        "--root",
        type=Path,
        default=Path(__file__).resolve().parent.parent,
        help="repository root (default: the checkout this script is in)",
    )
    args = parser.parse_args(argv)
    items = validate(args.root)
    for item in items:
        print(item)
    if items:
        print(f"\n{len(items)} problem(s).", file=sys.stderr)
        return 1
    root = args.root.resolve()
    n_pages = len(
        [p for p in (root / SPEC_DIR).glob("*.md") if p.name != "README.md" and not p.name.startswith("_")]
    )
    n_vectors = len(list((root / VECTORS_DIR).rglob("*.json")))
    print(f"ok: {n_pages} spec page(s), {n_vectors} vector file(s), links checked.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
