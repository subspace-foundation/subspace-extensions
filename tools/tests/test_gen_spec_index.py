"""spec/README.md's table of pages is the one tools/gen_spec_index.py generates, and the generator keeps it
in step with the pages' front matter.

    python -m unittest discover -s tools/tests -v
"""

import contextlib
import io
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import gen_spec_index as gen  # noqa: E402

PAGE = "---\nid: {id}\ntitle: {title}\nversion: {version}\nstatus: draft\nops: []\nerrors: []\n---\n\n# {title}\n"


def row(pid, title, version):
    return f"| [{title}]({pid}.md) | {version} | draft | [{pid}](../conformance/vectors/{pid}/) |"


class SpecIndexTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        (self.root / "spec").mkdir()
        self.page("beta", "Beta messages", "0.2.0")
        self.page("alpha", "Alpha messages", "0.1.0")
        (self.root / "spec" / "_template.md").write_text(PAGE.format(id="x", title="Template", version="0.0.1"), encoding="utf-8")

    def tearDown(self):
        self.tmp.cleanup()

    def page(self, pid, title, version):
        (self.root / "spec" / f"{pid}.md").write_text(PAGE.format(id=pid, title=title, version=version), encoding="utf-8")

    def readme(self, rows, begin=gen.BEGIN, end=gen.END):
        lines = ["# The specification", "", begin, *gen.HEADER, *rows, end, "", "Text after the table."]
        (self.root / "spec" / "README.md").write_text("\n".join(lines) + "\n", encoding="utf-8")

    def table(self):
        lines = gen.render(self.root).split("\n")
        return lines[lines.index(gen.BEGIN) + 3:lines.index(gen.END)]

    def test_repository_table_up_to_date(self):
        self.assertTrue(gen.is_current(), "spec/README.md's table is out of date: run tools/gen_spec_index.py")

    def test_current_table_passes(self):
        self.readme([row("beta", "Beta messages", "0.2.0"), row("alpha", "Alpha messages", "0.1.0")])
        self.assertTrue(gen.is_current(self.root))

    def test_stale_version_fails_and_is_redone(self):
        self.readme([row("beta", "Beta messages", "0.1.9"), row("alpha", "Alpha messages", "0.1.0")])
        self.assertFalse(gen.is_current(self.root))
        self.assertEqual(self.table(), [row("beta", "Beta messages", "0.2.0"), row("alpha", "Alpha messages", "0.1.0")])

    def test_order_kept_new_page_at_end_gone_page_dropped(self):
        self.page("aardvark", "Aardvark", "0.1.0")
        self.readme([row("beta", "Beta messages", "0.2.0"), row("gone", "Gone page", "1.0.0"),
                     row("alpha", "Alpha messages", "0.1.0")])
        self.assertEqual(self.table(), [row("beta", "Beta messages", "0.2.0"), row("alpha", "Alpha messages", "0.1.0"),
                                        row("aardvark", "Aardvark", "0.1.0")])

    def test_text_outside_the_markers_kept(self):
        self.readme([])
        text = gen.render(self.root)
        self.assertTrue(text.startswith("# The specification\n\n" + gen.BEGIN + "\n"))
        self.assertTrue(text.endswith(gen.END + "\n\nText after the table.\n"))

    def test_pipe_in_title_escaped(self):
        self.page("alpha", "Alpha | messages", "0.1.0")
        self.readme([])
        self.assertIn("| [Alpha \\| messages](alpha.md) |", gen.render(self.root))

    def test_missing_marker_refused(self):
        self.readme([], end="")
        with self.assertRaisesRegex(gen.SpecIndexError, "exactly one line"):
            gen.render(self.root)

    def test_reversed_markers_refused(self):
        self.readme([], begin=gen.END, end=gen.BEGIN)
        with self.assertRaisesRegex(gen.SpecIndexError, "before"):
            gen.render(self.root)

    def test_page_without_version_refused(self):
        (self.root / "spec" / "alpha.md").write_text("---\nid: alpha\ntitle: Alpha\nstatus: draft\n---\n", encoding="utf-8")
        self.readme([])
        with self.assertRaisesRegex(gen.SpecIndexError, "no version"):
            gen.render(self.root)

    def test_page_with_bad_yaml_refused_by_name(self):
        (self.root / "spec" / "alpha.md").write_text("---\nid: alpha\ntitle: [unclosed\n---\n", encoding="utf-8")
        self.readme([])
        with self.assertRaisesRegex(gen.SpecIndexError, r"spec/alpha\.md: front matter is not YAML"):
            gen.render(self.root)

    def readme_text(self):
        return (self.root / "spec" / "README.md").read_text(encoding="utf-8")

    def test_check_stale_fails_and_writes_nothing(self):
        self.readme([row("alpha", "Alpha messages", "0.0.9")])
        before = self.readme_text()
        with contextlib.redirect_stderr(io.StringIO()) as err:
            self.assertEqual(gen.main(self.root, ["--check"]), 1)
        self.assertIn("out of date", err.getvalue())
        self.assertEqual(self.readme_text(), before)

    def test_check_current_passes(self):
        self.readme([row("alpha", "Alpha messages", "0.1.0"), row("beta", "Beta messages", "0.2.0")])
        before = self.readme_text()
        self.assertEqual(gen.main(self.root, ["--check"]), 0)
        self.assertEqual(self.readme_text(), before)

    def test_write_makes_check_pass(self):
        self.readme([row("alpha", "Alpha messages", "0.0.9")])
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(gen.main(self.root, []), 0)
        self.assertEqual(self.readme_text(), gen.render(self.root))
        self.assertEqual(gen.main(self.root, ["--check"]), 0)

    def test_unknown_argument_refused_and_writes_nothing(self):
        self.readme([row("alpha", "Alpha messages", "0.0.9")])
        before = self.readme_text()
        for argv in (["--chek"], ["--check", "extra"], ["-c"]):
            with contextlib.redirect_stderr(io.StringIO()) as err:
                self.assertEqual(gen.main(self.root, argv), 1, argv)
            self.assertIn("unknown argument", err.getvalue())
            self.assertEqual(self.readme_text(), before, argv)

    def test_main_error_exits_non_zero(self):
        self.readme([], begin="no marker")
        before = self.readme_text()
        for argv in (["--check"], []):
            with contextlib.redirect_stderr(io.StringIO()) as err:
                self.assertEqual(gen.main(self.root, argv), 1)
            self.assertIn("exactly one line", err.getvalue())
            self.assertEqual(self.readme_text(), before)


if __name__ == "__main__":
    unittest.main()
