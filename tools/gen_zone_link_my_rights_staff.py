"""Vectors for zone-link 0.34.0: each my_rights entry's staff list line on its own.

Writes conformance/vectors/zone-link/my-rights-staff.json. The rights, may and answer cases reuse the
zone, group definitions and records of tools/gen_zone_link_staff_levels.py (staff-levels.json), and add
`staff` to each my_rights entry: the staff list's line for that arena, with only the arena capabilities its
group gives. Every name is invented.

    python3 tools/gen_zone_link_my_rights_staff.py [--check]
"""

import copy
import json
import sys
from pathlib import Path

import gen_zone_link_staff_levels as sl

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "conformance" / "vectors" / "zone-link" / "my-rights-staff.json"

CASES = []


def staff_line(inp, arena):
    """The staff list's line for `arena` on its own, or None: its group, level and the capabilities of this
    page it gives in that arena (never a zone-wide-only one, which counts only in the zone-wide group)."""
    defs, entries = inp["group_defs"], sl.staff_entries(inp["staff"])
    group = entries.get(sl.base_name(arena))
    if group is None:
        return None
    held = (sl.caps(defs, group) - sl.ZONE_ONLY) & sl.LINK_CAPS
    return {"group": group, "level": sl.level(defs, group), "capabilities": sorted(held, key=str.encode)}


def rights(inp):
    """What my_rights answers since 0.34.0: the 0.28.1 answer, each entry with `staff` after `record`."""
    out = sl.rights(inp)
    entries = []
    for e in out["arenas"]:
        new = {}
        for k, v in e.items():
            new[k] = v
            if k == "record":
                new["staff"] = staff_line(inp, e["arena"])
        entries.append(new)
    out["arenas"] = entries
    return out


def copy_caps(answer, base):
    """What a site computes for a numbered copy of `base` where the player has no record: the zone-wide
    group's capabilities joined with the base entry's staff line's."""
    entry = next(e for e in answer["arenas"] if e["arena"] == base)
    return sorted(set(answer["zone"]["capabilities"]) | set(entry["staff"]["capabilities"]), key=str.encode)


DUEL = {"name": "duel", "owner": "duel keeper", "state": "active", "template": "default",
        "pitch": "Two ships, one lane.", "reason": None}
RECORDS = sorted(sl.RECORDS + [DUEL], key=lambda r: r["name"])


def rights_case(cid, description, staff, player, records=RECORDS):
    inp = {"group_defs": sl.GROUP_DEFS, "staff": staff, "records": records, "player": player}
    out = rights(inp)
    CASES.append({"id": cid, "description": description, "section": "my_rights", "op": "rights",
                  "input": inp, "expect": {"ok": out}})
    return out


STAFF_OVER = {"global": None, "arenas": {"duel": "sysop"}}
STAFF_UNDER = {"global": None, "arenas": {"duel": "mod"}}

a = rights_case("staff-outranks-record", "The owner of duel whom the staff list makes a sysop there: the entry is "
                "from staff, and staff gives the line on its own, its zone-wide-only capabilities left out; the "
                "entry's capabilities still have the record grants.", STAFF_OVER, "duel keeper")
e = a["arenas"][0]
assert (e["from"], e["staff"]["group"]) == ("staff", "sysop") and "zonelink_arenas" not in e["staff"]["capabilities"]

b = rights_case("record-outranks-staff", "The owner of duel whom the staff list makes a mod there: the entry is "
                "from owner, with the record's capabilities, and staff still shows the mod line, which the "
                "answer could not show before 0.34.0.", STAFF_UNDER, "duel keeper")
e = b["arenas"][0]
assert (e["from"], e["staff"]["group"]) == ("owner", "mod")
assert set(e["staff"]["capabilities"]) < set(e["capabilities"])

rights_case("no-staff-line", "An owner with no staff list line for the arena: staff is null.",
            {"global": None, "arenas": {}}, "duel keeper")

rights_case("zone-wide-and-staff", "A zone-wide referee (no link capability) whom the staff list makes an smod for "
            "duel, with no record: the line outranks the zone-wide group, so the entry is from staff, and staff "
            "lists the smod arena capabilities, the same as the entry's.", {"global": "referee", "arenas": {"duel": "smod"}}, "whistle")

z = rights_case("zone-caps-not-in-staff", "A zone-wide mod whom the staff list puts in reader (zonelink_arena, ranked "
                "lower) for duel: zone has the three mod capabilities and the entry is from zone with all four, but "
                "staff has only reader's zonelink_arena, never the zone-wide group's.",
                {"global": "mod", "arenas": {"duel": "reader"}}, "whistle")
e = z["arenas"][0]
assert z["zone"]["capabilities"] == sl.MOD_CAPS, z["zone"]
assert e["from"] == "zone" and e["staff"]["capabilities"] == ["zonelink_arena"], e
assert e["capabilities"] == sorted(sl.MOD_CAPS + ["zonelink_arena"], key=str.encode), e

g = rights_case("staff-from-without-grants", "The owner of duel whom the staff list puts in arenastaff (level smod, only "
                "the zone-wide-only zonelink_arenas) there: the line ties the record and wins, so the entry is from "
                "staff, yet its capabilities are the record's eight grants, and staff's are [] (a line, not null).",
                {"global": None, "arenas": {"duel": "arenastaff"}}, "duel keeper")
e = g["arenas"][0]
assert e["from"] == "staff" and e["staff"] == {"group": "arenastaff", "level": "smod", "capabilities": []}, e
assert e["capabilities"] == sl.SMOD_CAPS, e

# A numbered copy: a record's grants hold only in duel itself, the staff line in every copy. A site computes
# duel2 from zone and the duel entry's staff alone; the may cases check that against step 7.
copy_expect = copy_caps(b, "duel")
assert copy_expect == sl.MOD_CAPS, copy_expect
sl.ACTORS["duel-keeper-mod"] = ("duel keeper", STAFF_UNDER, "the owner of duel, a staff list mod there")


def may_case(cid, description, op, args, arena):
    player, staff, _ = sl.ACTORS["duel-keeper-mod"]
    inp = {"group_defs": sl.GROUP_DEFS, "staff": staff, "records": RECORDS, "player": player, "op": op,
           "args": sl.op_args(op, args, arena), "policy": sl.ALL_ON, "owner_may": "listed",
           "owner_list": [sl.FEATURE]}
    answer = sl.may(inp)
    CASES.append({"id": cid, "description": description.format(answer=answer), "section": "my_rights",
                  "op": "may", "input": inp, "expect": {"ok": {"answer": answer}}})
    return answer


GREET = {"changes": [{"section": "Misc", "key": "GreetMessage", "value": "Hi"}]}
MAP = {"url": "https://subspacefoundation.com/m.lvl", "sha256": "0" * 64, "size": 4}
checks = [
    ("copy-settings", "set_arena_settings", GREET, "duel2", "arena_settings"),
    ("copy-upload", "set_arena_map", MAP, "duel2", "arena_upload"),
    ("base-upload", "set_arena_map", MAP, "duel", "arena_upload"),
]
for tag, op, args, arena, cap in checks:
    held = cap in (copy_expect if arena == "duel2" else b["arenas"][0]["capabilities"])
    got = may_case(f"may-{tag}", f"The owner of duel, a staff list mod there, {op} on {arena}: {{answer}}. "
                   f"{cap} is {'in' if held else 'not in'} what my_rights gives for {arena}"
                   + (" (zone and the duel entry's staff)." if arena == "duel2" else " (the duel entry)."),
                   op, args, arena)
    assert (got == "allowed") == held, (tag, got)

# my_rights over the link, as staff-levels.json's ans-my-rights-owner, at 0.34.0.
src = {c["id"]: c for c in json.loads(sl.OUT.read_text())["cases"]}["ans-my-rights-owner"]
c = copy.deepcopy(src)
inp = c["input"]
player = inp["bindings"][inp["request"]["binding"]].lower()
c["expect"]["ok"]["ok"] = rights({"group_defs": inp["group_defs"], "staff": inp["staff"],
                                  "records": inp["records"], "player": player})
CASES.append({"id": "ans-my-rights-staff", "description": "my_rights over the link for an owner who is also a staff "
              "list mod in another arena: meadow's entry has its staff line, skyhall's staff is null.",
              "section": "my_rights", "op": "answer", "input": inp, "expect": c["expect"]})


def render():
    doc = {
        "$schema": "../../schema/vectors.schema.json",
        "spec": "zone-link",
        "spec_version": "0.34.0",
        "description": "my_rights (0.34.0): each arena entry's staff list line on its own, beside the merged "
                       "group and capabilities, so a site can tell a numbered copy's capabilities.",
        "cases": CASES,
    }
    return json.dumps(doc, indent=2, ensure_ascii=False) + "\n"


def main():
    text = render()
    if "--check" in sys.argv:
        if not OUT.exists() or OUT.read_text() != text:
            sys.exit(f"{OUT} is out of date: run tools/gen_zone_link_my_rights_staff.py")
        return
    OUT.write_text(text)
    print(f"wrote {len(CASES)} cases to {OUT.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
