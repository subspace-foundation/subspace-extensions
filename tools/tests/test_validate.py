"""Tests for tools/validate.py.

Each test builds a small repository in a temporary directory (the real
schemas, one invented spec page, one vector file, one fixture), breaks one
thing, and checks that the validator reports it. Run with:

    python -m unittest discover -s tools/tests -v
"""

from __future__ import annotations

import contextlib
import copy
import io
import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "tools"))

import validate  # noqa: E402

PAGE = """---
id: widget
title: Widget framing
version: 0.2.0
status: draft
ops: [decode, encode]
errors: [truncated, unknown_kind]
---

# Widget framing

## Layout

A widget is one kind byte and a payload.

## Errors

See [layout](#layout).
"""

VECTORS = {
    "$schema": "../../schema/vectors.schema.json",
    "spec": "widget",
    "spec_version": "0.1.0",
    "description": "Widget decode cases.",
    "cases": [
        {
            "id": "decode-ok",
            "description": "A kind byte and a two-byte payload.",
            "section": "layout",
            "op": "decode",
            "input": {"bytes_hex": "01abcd"},
            "expect": {"ok": {"kind": 1, "payload_hex": "abcd"}},
        },
        {
            "id": "decode-empty",
            "description": "No bytes at all.",
            "op": "decode",
            "input": {"bytes_hex": ""},
            "expect": {"error": "truncated"},
            "tags": ["negative"],
        },
        {
            "id": "decode-from-file",
            "description": "Input read from a fixture.",
            "op": "decode",
            "input": {"bytes_file": "widget/sample.bin"},
            "expect": {"ok": {"kind": 2, "payload_hex": ""}},
        },
    ],
}


class ValidatorTest(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp)
        shutil.copytree(REPO / "conformance" / "schema", self.tmp / "conformance" / "schema")
        (self.tmp / "spec").mkdir()
        (self.tmp / "spec" / "widget.md").write_text(PAGE, encoding="utf-8")
        (self.tmp / "conformance" / "fixtures" / "widget").mkdir(parents=True)
        (self.tmp / "conformance" / "fixtures" / "widget" / "sample.bin").write_bytes(b"\x02")
        (self.tmp / "README.md").write_text(
            "# Test\n\nSee [the widget page](spec/widget.md#layout).\n", encoding="utf-8"
        )
        self.vectors = copy.deepcopy(VECTORS)
        self.vector_path = self.tmp / "conformance" / "vectors" / "widget" / "decode.json"
        self.vector_path.parent.mkdir(parents=True)

    def run_validator(self) -> list[str]:
        if self.vectors is not None:
            self.vector_path.write_text(json.dumps(self.vectors, indent=2), encoding="utf-8")
        return validate.validate(self.tmp)

    def assertProblem(self, fragment: str) -> None:
        problems = self.run_validator()
        self.assertTrue(
            any(fragment in p for p in problems),
            f"expected a problem containing {fragment!r}, got {problems!r}",
        )

    # --- the baseline ---

    def test_valid_tree_passes(self) -> None:
        self.assertEqual(self.run_validator(), [])

    def test_this_repository_passes(self) -> None:
        self.assertEqual(validate.validate(REPO), [])

    def test_main_exit_status(self) -> None:
        out = io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
            self.run_validator()
            self.assertEqual(validate.main(["--root", str(self.tmp)]), 0)
            self.vectors["cases"][0]["op"] = "nope"
            self.run_validator()
            self.assertEqual(validate.main(["--root", str(self.tmp)]), 1)
        self.assertIn("op 'nope' is not in", out.getvalue())

    # --- well-formedness ---

    def test_malformed_json(self) -> None:
        self.vectors = None
        self.vector_path.write_text('{"spec": "widget",', encoding="utf-8")
        self.assertProblem("not well-formed JSON")

    def test_duplicate_key(self) -> None:
        self.vectors = None
        self.vector_path.write_text(
            '{"spec": "widget", "spec": "widget", "spec_version": "0.1.0", '
            '"description": "x", "cases": []}',
            encoding="utf-8",
        )
        self.assertProblem("duplicate key")

    def test_nan_rejected(self) -> None:
        self.vectors = None
        self.vector_path.write_text('{"spec": NaN}', encoding="utf-8")
        self.assertProblem("non-standard JSON value")

    # --- schema ---

    def test_missing_expect(self) -> None:
        del self.vectors["cases"][0]["expect"]
        self.assertProblem("'expect' is a required property")

    def test_unknown_field(self) -> None:
        self.vectors["cases"][0]["extra"] = 1
        self.assertProblem("Additional properties")

    def test_expect_both_ok_and_error(self) -> None:
        self.vectors["cases"][0]["expect"] = {"ok": 1, "error": "truncated"}
        self.assertProblem("schema")

    def test_empty_cases(self) -> None:
        self.vectors["cases"] = []
        self.assertProblem("schema")

    def test_bad_case_id(self) -> None:
        self.vectors["cases"][0]["id"] = "Decode OK"
        self.assertProblem("does not match")

    # --- agreement with the spec page ---

    def test_unknown_spec(self) -> None:
        self.vectors["spec"] = "gadget"
        self.assertProblem("no spec page spec/gadget.md")

    def test_wrong_directory(self) -> None:
        self.vector_path = self.tmp / "conformance" / "vectors" / "other" / "decode.json"
        self.vector_path.parent.mkdir(parents=True)
        self.assertProblem("but the file is in 'other'/")

    def test_file_outside_spec_directory(self) -> None:
        self.vector_path = self.tmp / "conformance" / "vectors" / "decode.json"
        self.assertProblem("vector files live at")

    def test_newer_spec_version(self) -> None:
        self.vectors["spec_version"] = "0.3.0"
        self.assertProblem("not compatible")

    def newer_case(self, case_id: str, api: str) -> None:
        self.vectors["cases"].append(
            {
                "id": case_id,
                "description": "A manifest for another version of the page.",
                "op": "decode",
                "input": {"manifest": f'id = "x"\napi = "{api}"\n'},
                "expect": {"error": "truncated"},
            }
        )

    def test_newer_minor_naming_the_page_version(self) -> None:
        # the case left behind when lua-server-api went to 0.8.0
        self.newer_case("bad-manifest-api-newer-minor", "0.2.0")
        self.assertProblem("is not a newer minor version than the page's 0.2.0")

    def test_newer_minor_above_the_page_version(self) -> None:
        self.newer_case("bad-manifest-api-newer-minor", "0.3.0")
        self.assertEqual(self.run_validator(), [])

    def test_newer_patch_of_an_older_minor(self) -> None:
        self.newer_case("api-newer-patch", "0.1.1")
        self.assertProblem("is not a newer patch version than the page's 0.2.0")

    def test_newer_patch_of_the_page_minor(self) -> None:
        self.newer_case("api-newer-patch", "0.2.1")
        self.assertEqual(self.run_validator(), [])

    def test_newer_major(self) -> None:
        self.newer_case("api-newer-major", "0.9.0")
        self.assertProblem("is not a newer major version")

    def test_other_major(self) -> None:
        self.vectors["spec_version"] = "1.0.0"
        self.assertProblem("not compatible")

    def test_unknown_op(self) -> None:
        self.vectors["cases"][0]["op"] = "transmogrify"
        self.assertProblem("op 'transmogrify' is not in")

    def test_unknown_error(self) -> None:
        self.vectors["cases"][1]["expect"] = {"error": "on_fire"}
        self.assertProblem("error 'on_fire' is not in")

    def test_unknown_section(self) -> None:
        self.vectors["cases"][0]["section"] = "no-such-heading"
        self.assertProblem("section 'no-such-heading' is not a heading")

    def test_duplicate_case_id(self) -> None:
        self.vectors["cases"][1]["id"] = "decode-ok"
        self.assertProblem("duplicate case id")

    # --- value conventions ---

    def test_hex_odd_length(self) -> None:
        self.vectors["cases"][0]["input"]["bytes_hex"] = "01a"
        self.assertProblem("must be lower-case hex")

    def test_hex_upper_case(self) -> None:
        self.vectors["cases"][0]["input"]["bytes_hex"] = "01AB"
        self.assertProblem("must be lower-case hex")

    def test_hex_in_expect(self) -> None:
        self.vectors["cases"][0]["expect"]["ok"]["payload_hex"] = "zz"
        self.assertProblem("must be lower-case hex")

    def test_missing_fixture(self) -> None:
        self.vectors["cases"][2]["input"]["bytes_file"] = "widget/absent.bin"
        self.assertProblem("no fixture")

    def test_fixture_escape(self) -> None:
        self.vectors["cases"][2]["input"]["bytes_file"] = "../schema/vectors.schema.json"
        self.assertProblem("leaves conformance/fixtures/")

    def test_unreferenced_fixture(self) -> None:
        (self.tmp / "conformance" / "fixtures" / "widget" / "stray.bin").write_bytes(b"")
        self.assertProblem("not referenced by any case")

    def test_non_json_in_vectors(self) -> None:
        (self.vector_path.parent / "notes.txt").write_text("x", encoding="utf-8")
        self.assertProblem("only .json vector files")

    # --- spec pages ---

    def test_page_without_front_matter(self) -> None:
        (self.tmp / "spec" / "widget.md").write_text("# Widget\n", encoding="utf-8")
        self.assertProblem("no front matter")

    def test_page_id_must_match_file(self) -> None:
        (self.tmp / "spec" / "widget.md").write_text(
            PAGE.replace("id: widget", "id: gadget"), encoding="utf-8"
        )
        self.assertProblem("must equal the file name")

    def test_zero_version_cannot_be_stable(self) -> None:
        (self.tmp / "spec" / "widget.md").write_text(
            PAGE.replace("status: draft", "status: stable"), encoding="utf-8"
        )
        self.assertProblem("spec/widget.md: schema")

    def test_template_pages_are_skipped(self) -> None:
        (self.tmp / "spec" / "_template.md").write_text("# no front matter\n", encoding="utf-8")
        self.assertEqual(self.run_validator(), [])

    # --- links ---

    def test_broken_link(self) -> None:
        (self.tmp / "README.md").write_text("[x](spec/nothing.md)\n", encoding="utf-8")
        self.assertProblem("no such file")

    def test_broken_anchor(self) -> None:
        (self.tmp / "README.md").write_text("[x](spec/widget.md#nowhere)\n", encoding="utf-8")
        self.assertProblem("no heading with that anchor")

    def test_broken_local_anchor(self) -> None:
        (self.tmp / "README.md").write_text("# Top\n\n[x](#bottom)\n", encoding="utf-8")
        self.assertProblem("no heading with that anchor")

    def test_link_leaving_repository(self) -> None:
        (self.tmp / "README.md").write_text("[x](../outside.md)\n", encoding="utf-8")
        self.assertProblem("leaves the repository")

    def test_links_in_code_are_ignored(self) -> None:
        (self.tmp / "README.md").write_text(
            "```\n[x](nothing.md)\n```\n\n`[y](nothing.md)`\n", encoding="utf-8"
        )
        self.assertEqual(self.run_validator(), [])

    def test_external_links_are_not_fetched(self) -> None:
        (self.tmp / "README.md").write_text("[x](https://example.invalid/)\n", encoding="utf-8")
        self.assertEqual(self.run_validator(), [])

    def test_duplicate_heading_anchor(self) -> None:
        (self.tmp / "README.md").write_text(
            "# A\n\n## Notes\n\n## Notes\n\n[x](#notes-1)\n", encoding="utf-8"
        )
        self.assertEqual(self.run_validator(), [])


if __name__ == "__main__":
    unittest.main()
