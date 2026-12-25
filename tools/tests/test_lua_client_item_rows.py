"""lua-client-api 0.20.0, item rows: item-rows.json is up to date, and each case's rows are checked against the
page's rules from the rows' side: their size, where the first one is against the column, that each next one
touches the one before, that every row drawn is on screen and clear of the chat lines, that nil rows only come
after the last one drawn and each nil is justified, and that rows follow the column the player moved. The
item_rows cases are checked from the same side, with the cooldown rules and when the hook runs again."""

import json
import re
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import gen_lua_client_item_rows as g  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
PAGE = ROOT / "spec" / "lua-client-api.md"


def doc():
    return json.loads(g.OUT.read_text(encoding="utf-8"))


def rows_of(case):
    """The rects a case expects, each [x, y, w, h] or None, from its returned string."""
    text = case["expect"]["ok"]["steps"][0]["values"][0]
    return [None if t == "nil" else [int(v) for v in t.split(",")] for t in text.split()]


def touches_or_apart(a, b):
    return not (a[0] < b[0] + b[2] and b[0] < a[0] + a[2] and a[1] < b[1] + b[3] and b[1] < a[1] + a[3])


class ItemRows(unittest.TestCase):
    def test_up_to_date(self):
        for path, text in g.outputs().items():
            self.assertEqual(path.read_text(encoding="utf-8"), text, "run python3 tools/gen_lua_client_item_rows.py")

    def test_versions(self):
        page = PAGE.read_text(encoding="utf-8")
        version = doc()["spec_version"]
        self.assertEqual(version, g.SPEC_VERSION)
        self.assertIn(f"- **{version}**", page, "the vectors' version is one of the page's")
        page_version = tuple(int(n) for n in page.split("\nversion: ", 1)[1].split("\n", 1)[0].split("."))
        self.assertGreaterEqual(page_version, tuple(int(n) for n in version.split(".")))
        self.assertIn("item_rows]", page.split("\n", 6)[5])
        self.assertIn("### Item rows", page)
        for words in ("from 0 to 9999", "1 to 64 bytes", "greater than 0", "follow it wherever it is"):
            self.assertIn(words, " ".join(page.split()))

    def check_rows(self, ui, rows):
        """The page's rules for where rows go, from the rows' side; `rows` is each row's [x, y, w, h] or None."""
        fw, fh = ui.get("item_frame", [24, 25])
        col = ui["items"] if "items" in ui else None
        if "items" not in ui:
            sx, sy = ui.get("refs", {}).get("specials_bottom", [0, 0])
            col = {"x": sx - fw, "y": sy, "w": fw, "h": 0, "row": False}
        drawn = [r for r in rows if r is not None]
        if col is None:
            self.assertEqual(drawn, [])
        self.assertEqual(rows[:len(drawn)], drawn, "nil rows come only after the last one drawn")
        before = ui.get("rows_before", 0)
        chat = ui.get("chat")
        if chat is None and "chat_top" in ui.get("refs", {}):
            x, y = ui["refs"]["chat_top"]
            chat = {"x": x, "y": y, "w": ui["width"] - x, "h": ui["height"] - y}
        if col is not None and len(drawn) < len(rows):
            k = before + len(drawn)
            if col["row"]:
                nxt = [col["x"] + col["w"] + k * fw, col["y"] + col["h"] - fh, fw, fh]
            else:
                nxt = [col["x"] + col["w"] - fw, col["y"] + col["h"] + k * fh, fw, fh]
            off = not (0 <= nxt[0] <= ui["width"] - fw and 0 <= nxt[1] <= ui["height"] - fh)
            over = chat is not None and not touches_or_apart(nxt, [chat["x"], chat["y"], chat["w"],
                                                                 chat["h"]])
            self.assertTrue(off or over, f"the first nil row, at {nxt}, is neither off screen nor over chat")
        for i, r in enumerate(drawn):
            self.assertEqual(r[2:], [fw, fh])
            self.assertTrue(0 <= r[0] <= ui["width"] - fw and 0 <= r[1] <= ui["height"] - fh)
            if col["row"]:
                self.assertEqual(r[1] + fh, col["y"] + col["h"], "aligned with the turned column's bottom")
            else:
                self.assertEqual(r[0] + fw, col["x"] + col["w"], "right-aligned with the column")
            if i == 0:
                start = (col["x"] + col["w"], r[0]) if col["row"] else (col["y"] + col["h"], r[1])
                self.assertEqual(start[1], start[0] + before * (fw if col["row"] else fh))
            else:
                p = drawn[i - 1]
                self.assertEqual((r[0] - p[0], r[1] - p[1]), (fw, 0) if col["row"] else (0, fh))
            if chat:
                self.assertTrue(touches_or_apart(r, [chat["x"], chat["y"], chat["w"], chat["h"]]))
        return drawn

    def test_rows_from_the_page(self):
        checked = 0
        for c in doc()["cases"]:
            if c["op"] != "run":
                continue
            step = c["expect"]["ok"]["steps"][0]
            if "error" in step or not isinstance(step["values"][0], str):
                continue
            ui = c["input"]["steps"][0]["args"][0]["ui"]
            with self.subTest(c["id"]):
                rows = rows_of(c)
                self.assertEqual(len(rows), c["input"]["source"].count("ui.item_row("))
                drawn = self.check_rows(ui, rows)
                effects = [e["ui"] for e in step["effects"]]
                self.assertEqual([[e["x"], e["y"], e["w"], e["h"]] for e in effects], drawn)
                self.assertTrue(all(e["op"] == "item_row" and e["style"] == {} for e in effects))
                checked += 1
        self.assertGreaterEqual(checked, 12)

    def test_rows_follow_the_moved_column(self):
        """The rows sit against the column the same way wherever the player put it."""
        cases = {c["id"]: c for c in doc()["cases"]}
        for cid in ("item-row-column", "item-row-player-moved"):
            c = cases[cid]
            col = c["input"]["steps"][0]["args"][0]["ui"]["items"]
            offsets = [(r[0] - (col["x"] + col["w"]), r[1] - (col["y"] + col["h"])) for r in rows_of(c)]
            self.assertEqual(offsets, [(-24, 0), (-24, 25)], cid)

    def test_kept_rows(self):
        """item_rows: the kept rows are placed by the same rules; a row with time left of its cooldown is dimmed
        and shows that time rounded up, otherwise it shows its count or nothing; and the hook runs again exactly
        when a placed rect, or nil, differs from what its call returned."""
        found = 0
        for c in doc()["cases"]:
            if c["op"] != "item_rows":
                continue
            found += 1
            inp, out = c["input"], c["expect"]["ok"]
            with self.subTest(c["id"]):
                placed = [None if r is None else [r["x"], r["y"], r["w"], r["h"]] for r in out["rows"]]
                self.check_rows(inp["ui"], placed)
                self.assertEqual(out["rerun"], placed != [row["returned"] for row in inp["rows"]])
                for row, r in zip(inp["rows"], out["rows"]):
                    if r is None:
                        continue
                    left = (row["cooldown"] or 0) - inp["elapsed"]
                    self.assertEqual(r["dim"], left > 0)
                    if left > 0:
                        self.assertTrue(r["tab"] - 1 < left <= r["tab"], "the seconds left, rounded up")
                    else:
                        self.assertEqual(r["tab"], row["count"])
        self.assertGreaterEqual(found, 10)
        ids = {c["id"] for c in doc()["cases"]}
        for want in ("item-rows-column-moved", "item-rows-cooldown-counting", "item-rows-cooldown-ended-count",
                     "item-rows-cooldown-ended-no-count"):
            self.assertIn(want, ids)

    def test_errors(self):
        errors = [c for c in doc()["cases"] if c["op"] == "run" and "error" in c["expect"]["ok"]["steps"][0]]
        self.assertEqual({c["expect"]["ok"]["steps"][0]["error"] for c in errors}, {"runtime", "limit"})
        self.assertGreaterEqual(len(errors), 11)
        self.assertTrue(all("negative" in c.get("tags", []) for c in errors))
        ids = {c["id"] for c in errors}
        for want in ("item-row-icon-unknown", "item-row-count-too-big", "item-row-count-string",
                     "item-row-cooldown-zero", "item-row-id-too-long", "item-row-opts-not-table",
                     "item-row-drawing-calls", "item-row-error-without-column"):
            self.assertIn(want, ids)
        self.assertTrue(all(re.search(r"ui\.item_row\(", c["input"]["source"]) for c in errors))


if __name__ == "__main__":
    unittest.main()
