#!/usr/bin/env python3
"""Vectors for lua-client-api 0.20.0: item rows, ui.item_row.

Writes conformance/vectors/lua-client-api/item-rows.json. Most cases are client runs of an API 2 pack whose
on_draw_hud asks for item rows and returns, as one string, the rect of each ("x,y,w,h") or "nil". The rest are
the item_rows operation: the rows a pack's last run kept, placed in a later frame, with their cooldowns counted
down, and whether the hook must run again. The expected values come from place_rows and shown below, which
follow the page's Item rows section and the test host's members for it. Every name and path is invented.

    python3 tools/gen_lua_client_item_rows.py [--check]
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import genargs  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "conformance" / "vectors" / "lua-client-api" / "item-rows.json"
SPEC_VERSION = "0.20.0"
SECTION = "item-rows"
FRAME = [24, 25]
IMAGES = {"img/dash.png": [32, 32], "img/shield.png": [48, 24]}


# ------------------------------------------------------------------------------------------------ the reference

def overlap(a, b):
    """Two rects share area; rects that only touch do not."""
    return a[0] < b[0] + b[2] and b[0] < a[0] + a[2] and a[1] < b[1] + b[3] and b[1] < a[1] + a[3]


def column(ui):
    """The items slot's rect as the test host gives it, or None when the client draws no item column."""
    fw = ui.get("item_frame", FRAME)[0]
    if "items" in ui:
        return ui["items"]
    sx, sy = ui.get("refs", {}).get("specials_bottom", [0, 0])
    return {"x": sx - fw, "y": sy, "w": fw, "h": 0, "row": False}


def chat(ui):
    if "chat" in ui:
        return ui["chat"]
    if "chat_top" in ui.get("refs", {}):
        x, y = ui["refs"]["chat_top"]
        return {"x": x, "y": y, "w": ui["width"] - x, "h": ui["height"] - y}
    return None


def place_rows(ui, count):
    """The rects of a pack's `count` rows this frame, each [x, y, w, h] or None, as Item rows says."""
    col, ch = column(ui), chat(ui)
    fw, fh = ui.get("item_frame", FRAME)
    out, stopped = [], col is None
    for i in range(count):
        if stopped:
            out.append(None)
            continue
        k = ui.get("rows_before", 0) + i
        if col["row"]:
            r = [col["x"] + col["w"] + k * fw, col["y"] + col["h"] - fh, fw, fh]
        else:
            r = [col["x"] + col["w"] - fw, col["y"] + col["h"] + k * fh, fw, fh]
        on = 0 <= r[0] and r[0] + fw <= ui["width"] and 0 <= r[1] and r[1] + fh <= ui["height"]
        if not on or (ch is not None and overlap(r, [ch["x"], ch["y"], ch["w"], ch["h"]])):
            stopped = True
            out.append(None)
        else:
            out.append(r)
    return out


def shown(inp):
    """The item_rows operation: the kept rows placed in this frame, each with whether it is dimmed and what its
    count tab shows, and whether the hook runs again because a rect, or a row's being nil, changed."""
    ui = dict(inp["ui"])
    rows = inp["rows"]
    rects = place_rows(ui, len(rows))
    out = []
    for row, r in zip(rows, rects):
        if r is None:
            out.append(None)
            continue
        left = row["cooldown"] - inp["elapsed"] if row["cooldown"] is not None else 0
        dim = left > 0
        tab = -(-left // 1) if dim else row["count"]
        out.append({"x": r[0], "y": r[1], "w": r[2], "h": r[3], "dim": dim,
                    "tab": int(tab) if tab is not None else None})
    return {"rows": out, "rerun": any(r != row["returned"] for r, row in zip(rects, rows))}


# -------------------------------------------------------------------------------------------------- the cases

def lua_opts(o):
    parts = []
    for k, v in o.items():
        parts.append(f"{k} = {repr(v) if isinstance(v, str) else json.dumps(v)}")
    return "{ " + ", ".join(parts) + " }" if parts else None


def source(rows):
    lines = ["function on_draw_hud(ui)", "  local out = {}"]
    for icon, opts in rows:
        args = repr(icon) if isinstance(icon, str) else json.dumps(icon)
        o = lua_opts(opts) if isinstance(opts, dict) else None
        if o:
            args += ", " + o
        lines.append(f"  local x, y, w, h = ui.item_row({args})")
        lines.append("  out[#out + 1] = x and (x .. ',' .. y .. ',' .. w .. ',' .. h) or 'nil'")
    lines += ["  return table.concat(out, ' ')", "end"]
    return "\n".join(lines)


def ok_step(ui, rows):
    rects = place_rows(ui, len(rows))
    effects = []
    for (icon, opts), r in zip(rows, rects):
        if r is None:
            continue
        effects.append({"ui": {"op": "item_row", "icon": icon, "x": r[0], "y": r[1], "w": r[2], "h": r[3],
                               "count": opts.get("count"), "cooldown": opts.get("cooldown"), "id": opts.get("id"),
                               "style": {}}})
    text = " ".join("nil" if r is None else ",".join(str(v) for v in r) for r in rects)
    return {"values": [text], "effects": effects}


CASES: list[dict] = []


def op_case(cid, description, ui, rows, elapsed=0.0, tags=None):
    ctx = {"width": 1280, "height": 800}
    ctx.update(ui)
    inp = {"ui": ctx, "rows": rows, "elapsed": elapsed}
    c = {"id": cid, "description": description, "section": SECTION, "op": "item_rows", "input": inp,
         "expect": {"ok": shown(inp)}}
    if tags:
        c["tags"] = tags
    CASES.append(c)


def kept(icon, returned, count=None, cooldown=None, id=None):
    return {"icon": icon, "count": count, "cooldown": cooldown, "id": id, "returned": returned}


def run_case(cid, description, ui, rows, tags=None, host=None, expect_step=None, src=None, api=2):
    ctx = {"width": 1280, "height": 800, "scale": 1}
    ctx.update(ui)
    h = {"api_version": api, "images": IMAGES}
    h.update(host or {})
    c = {"id": cid, "description": description, "section": SECTION, "op": "run",
         "input": {"profile": "client", "source": src or source(rows),
                   "steps": [{"call": "on_draw_hud", "args": [{"ui": ctx}]}], "host": h},
         "expect": {"ok": {"load": {"values": [], "effects": []},
                           "steps": [expect_step if expect_step is not None else ok_step(ctx, rows)]}}}
    if tags:
        c["tags"] = tags
    CASES.append(c)


COL = {"x": 0, "y": 300, "w": 36, "h": 100, "row": False}
DASH, SHIELD = "img/dash.png", "img/shield.png"


def cases():
    CASES.clear()
    run_case("item-row-column", "Two rows under the item column: each is the item frame's size, right-aligned with "
             "the column, the first just under it and the second touching the first.",
             {"items": COL}, [(DASH, {"count": 3, "id": "dash"}), (SHIELD, {})])
    run_case("item-row-after-other-packs", "Two earlier packs drew three rows this frame: this pack's first row is "
             "the fourth, so rows stack in pack order and then call order.",
             {"items": COL, "rows_before": 3}, [(DASH, {"count": 1}), (SHIELD, {"count": 2})])
    run_case("item-row-player-moved", "The player moved the item column to the right side and made it taller: the "
             "rows are part of it, so they follow it there, under its new bottom.",
             {"items": {"x": 1220, "y": 120, "w": 36, "h": 200, "row": False}}, [(DASH, {"id": "dash"}),
                                                                                (SHIELD, {"id": "shield"})])
    run_case("item-row-turned", "The column is turned into a row along the bottom: the rows continue to its right, "
             "aligned with its bottom edge.",
             {"items": {"x": 100, "y": 760, "w": 120, "h": 36, "row": True}}, [(DASH, {}), (SHIELD, {"count": 9})])
    run_case("item-row-stops-at-chat", "The chat lines start 40 units under the column: the first row fits, the "
             "second would overlap the chat slot and is nil, and so is the third, though it is asked for.",
             {"items": COL, "chat": {"x": 0, "y": 440, "w": 600, "h": 120}},
             [(DASH, {}), (SHIELD, {}), (DASH, {"count": 1})])
    run_case("item-row-touches-chat", "A row that only touches the chat slot's top edge does not overlap it.",
             {"items": COL, "chat": {"x": 0, "y": 450, "w": 600, "h": 120}}, [(DASH, {}), (SHIELD, {})])
    run_case("item-row-chat-top", "With no chat rect but a chat_top ref, the chat lines run from chat_top to the "
             "bottom right corner, and the rows stop above them.",
             {"items": COL, "refs": {"chat_top": [0, 460]}}, [(DASH, {}), (SHIELD, {}), (DASH, {})])
    run_case("item-row-off-screen", "With no chat lines, the second row ends at the screen's bottom edge, which is allowed, and the third, "
             "which would leave the screen, is nil.",
             {"items": {"x": 0, "y": 700, "w": 36, "h": 50, "row": False}}, [(DASH, {}), (SHIELD, {}), (DASH, {})])
    run_case("item-row-no-column", "The client draws no item column (the player is dead or spectating, or the "
             "slot is hidden or drawn by its owner): every row is nil and nothing is drawn.",
             {"items": None}, [(DASH, {"count": 1}), (SHIELD, {})])
    run_case("item-row-default-column", "With no items rect, the test host's column is a zero-height one whose "
             "bottom right is specials_bottom.",
             {"refs": {"specials_bottom": [40, 300]}}, [(DASH, {}), (SHIELD, {})])
    run_case("item-row-frame-size", "Rows are the client's item frame size, whatever it is.",
             {"items": COL, "item_frame": [32, 30]}, [(DASH, {}), (SHIELD, {})])
    run_case("item-row-cooldown", "A cooldown and a count together: the effect has both, as given; the client "
             "shows the seconds left in place of the count.",
             {"items": COL}, [(DASH, {"count": 4, "cooldown": 2.5})])
    run_case("item-row-limits", "The ends of the ranges are allowed: count 0 and 9999, an id of 64 bytes.",
             {"items": COL}, [(DASH, {"count": 0}), (SHIELD, {"count": 9999, "id": "x" * 64})])
    run_case("item-row-world-context", "item_row is nil on the world context.", {}, [],
             src="function on_draw_world(g) return g.item_row == nil end",
             expect_step={"values": [True], "effects": []})
    CASES[-1]["input"]["steps"] = [{"call": "on_draw_world", "args": [{"ui": {"width": 1280, "height": 800,
                                                                              "scale": 1}}]}]
    run_case("item-row-api-1", "item_row is nil in an API 1 pack.", {}, [],
             src="function on_draw_hud(ui) return ui.item_row == nil end", api=1,
             expect_step={"values": [True], "effects": []})
    for cid, desc, icon, opts in (
            ("item-row-icon-not-string", "An icon that is not a string", 7, {}),
            ("item-row-icon-unknown", "An icon that is not one of the pack's images", "img/none.png", {}),
            ("item-row-count-fraction", "A count that is not a whole number", DASH, {"count": 1.5}),
            ("item-row-count-string", "A count that is not a number", DASH, {"count": "3"}),
            ("item-row-count-negative", "A count below 0", DASH, {"count": -1}),
            ("item-row-count-too-big", "A count above 9999", DASH, {"count": 10000}),
            ("item-row-cooldown-zero", "A cooldown of 0", DASH, {"cooldown": 0}),
            ("item-row-cooldown-string", "A cooldown that is not a number", DASH, {"cooldown": "2"}),
            ("item-row-id-empty", "An empty id", DASH, {"id": ""}),
            ("item-row-id-too-long", "An id of 65 bytes", DASH, {"id": "x" * 65}),
            ("item-row-id-number", "An id that is not a string", DASH, {"id": 5})):
        run_case(cid, desc + " is a runtime error.", {"items": COL}, [(icon, opts)], ["negative"],
                 expect_step={"error": "runtime"})
    run_case("item-row-opts-not-table", "An opts that is not a table is a runtime error.", {"items": COL}, [],
             ["negative"], src="function on_draw_hud(ui) ui.item_row('img/dash.png', 3) end",
             expect_step={"error": "runtime"})
    run_case("item-row-drawing-calls", "item_row calls count toward the 1000 drawing calls of one hook call, nil "
             "ones included: with no column, 1000 calls are allowed and the 1001st is a limit error.",
             {"items": None}, [], ["negative"],
             src="function on_draw_hud(ui)\n  for i = 1, 1001 do ui.item_row('img/dash.png') end\nend",
             expect_step={"error": "limit"})
    run_case("item-row-drawing-calls-at-limit", "1000 item_row calls in one hook call are allowed.",
             {"items": None}, [],
             src="function on_draw_hud(ui)\n  local n = 0\n  for i = 1, 1000 do\n"
                 "    if ui.item_row('img/dash.png') == nil then n = n + 1 end\n  end\n  return n\nend",
             expect_step={"values": [1000], "effects": []})
    run_case("item-row-error-without-column", "A bad icon is a runtime error even while the client draws no "
             "column, when no row would be drawn.", {"items": None}, [("img/none.png", {})], ["negative"],
             expect_step={"error": "runtime"})
    # --- the item_rows operation: the rows kept from the last run, in a later frame ---
    first = [12, 400, 24, 25]
    second = [12, 425, 24, 25]
    op_case("item-rows-kept", "Nothing changed since the run: the rows are placed where the calls returned, and "
            "the hook does not run again.", {"items": COL}, [kept(DASH, first, count=3), kept(SHIELD, second)])
    op_case("item-rows-column-moved", "The player moved the column after the run: the kept rows are placed under "
            "it at once, and since their rects differ from what the calls returned, the hook runs again.",
            {"items": {"x": 1220, "y": 120, "w": 36, "h": 200, "row": False}},
            [kept(DASH, first, id="dash"), kept(SHIELD, second, id="shield")])
    op_case("item-rows-column-gone", "The player died after the run: no column, so no row is shown, and the hook "
            "runs again, since the calls returned rects.", {"items": None}, [kept(DASH, first), kept(SHIELD, second)])
    op_case("item-rows-column-back", "Rows that were nil when the hook ran, with no column, would now be drawn: "
            "the hook runs again, and until it does they are placed from what it kept.",
            {"items": COL}, [kept(DASH, None), kept(SHIELD, None)])
    op_case("item-rows-still-none", "Still no column: the rows stay nil, as the calls returned, and the hook does "
            "not run again.", {"items": None}, [kept(DASH, None)])
    op_case("item-rows-earlier-pack", "An earlier pack's run now draws one more row: this pack's kept rows move "
            "one row down, and its hook runs again.", {"items": COL, "rows_before": 1},
            [kept(DASH, first), kept(SHIELD, second)])
    op_case("item-rows-chat-grew", "The chat lines grew up over the second row: it is nil now, and the hook runs "
            "again.", {"items": COL, "chat": {"x": 0, "y": 440, "w": 600, "h": 120}},
            [kept(DASH, first), kept(SHIELD, second)])
    op_case("item-rows-no-cooldown", "Without a cooldown the tab shows the count, or nothing, and the row is not "
            "dimmed, however long since the run.", {"items": COL},
            [kept(DASH, first, count=7), kept(SHIELD, second)], elapsed=30.0)
    op_case("item-rows-cooldown-counting", "A cooldown of 5 seconds, 1.2 seconds after the run: the row is "
            "dimmed and its tab shows the 3.8 seconds left rounded up, 4, in place of its count; the hook need not "
            "run.", {"items": COL}, [kept(DASH, first, count=2, cooldown=5)], elapsed=1.2)
    op_case("item-rows-cooldown-last-second", "4.9 seconds into a cooldown of 5, the tab shows 1.", {"items": COL},
            [kept(DASH, first, cooldown=5)], elapsed=4.9)
    op_case("item-rows-cooldown-ended-count", "Exactly at the end of its cooldown the row is undimmed and shows its "
            "count again, without the hook running.", {"items": COL}, [kept(DASH, first, count=2, cooldown=3)],
            elapsed=3.0)
    op_case("item-rows-cooldown-ended-no-count", "After its cooldown a row given no count is undimmed and its tab "
            "shows nothing.", {"items": COL}, [kept(DASH, first, cooldown=1.5), kept(SHIELD, second, cooldown=60)],
            elapsed=10.0)
    return list(CASES)


def document() -> dict:
    return {"$schema": "../../schema/vectors.schema.json", "spec": "lua-client-api", "spec_version": SPEC_VERSION,
            "description": "Item rows (0.20.0): ui.item_row, rows a pack adds to the client's item column.",
            "cases": cases()}


def outputs() -> dict[Path, str]:
    return {OUT: json.dumps(document(), indent=2, ensure_ascii=False) + "\n"}


if __name__ == "__main__":
    sys.exit(genargs.run(outputs, "gen_lua_client_item_rows.py"))
