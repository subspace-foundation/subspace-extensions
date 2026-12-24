"""Vectors for zone-link 0.40.0: an arena's owner discards (archives) their own arena.

Writes conformance/vectors/zone-link/arena-discard.json. Every case starts from a case in arenas.json
(the same zone, records and log), so only what discarding changes differs:

- the owner archives their own empty active arena when OwnerControls has `discard` (any case, among
  other entries), and the event's `by` is the owner;
- without `discard` the owner is forbidden, and so are a co-moderator and another player even with it;
  staff archive whatever OwnerControls holds;
- `move_players` true archives an occupied arena, for the owner and for staff; false or absent is
  occupied; any other value is bad_request, before forbidden;
- the state rules still apply to an owner (a suspended record is wrong_state);
- zone_info's owner_controls lists `discard` after the other kinds;
- an owner's discard and revive are checked against WritesPerMinute (after wrong_state, before occupied);
  staff's are not;
- an owner revives their own discard.

Every name and number is invented, as in arenas.json.

    python3 tools/gen_zone_link_discard.py [--check]
"""

import copy
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import genargs  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
VEC = ROOT / "conformance" / "vectors" / "zone-link"
OUT = VEC / "arena-discard.json"
VERSION = "0.40.0"

OWNER = "b_nova"  # Nova Pilot owns skyhall
STAFF = "b_mod"  # Zone Mod: zonelink_arenas zone-wide
OTHER = "b_gale"  # Gale Runner owns rockpit, not skyhall


def base(case_id):
    for case in json.loads((VEC / "arenas.json").read_text(encoding="utf-8"))["cases"]:
        if case["id"] == case_id:
            return copy.deepcopy(case)
    raise SystemExit(f"arenas.json has no case {case_id}")


NOW = 1765300000
FULL = {"writes_per_minute": 2}  # with two begun in the last 60 seconds, the limit is reached


def limited(policy, begun):
    """Add a WritesPerMinute and the times begun to a case's input."""
    def apply(case):
        if policy:
            case["input"]["policy"].update(policy)
        if begun:
            case["input"]["begun"] = begun
    return apply


def refused(case_id, description, code, binding, args, controls, occupied=False, rate=None, op="archive_arena"):
    case = base("archive-occupied" if occupied else "archive")
    request = case["input"]["request"]
    request.update(binding=binding, args=args, id=str(4000 + len(CASES)), op=op)
    case["input"]["policy"] = {"owner_controls": controls}
    if rate:
        rate(case)
    before = case["input"]["records"]
    error = {"code": code, "message": ""}
    if code == "limit_reached":
        error["limit"] = "per_minute"
    case["expect"] = {"ok": {"frames": [{"type": "res", "id": request["id"], "error": error}],
                             "after": {"records": sorted(copy.deepcopy(before), key=lambda r: r["name"]), "events": []}}}
    case["tags"] = ["negative"]
    return finish(case, case_id, description, op)


def archived(case_id, description, binding, by, args, controls, occupied=False, rate=None):
    case = base("archive")
    if occupied:  # the zone of archive-occupied: skyhall has 2 players
        case["input"]["zone"] = base("archive-occupied")["input"]["zone"]
    request = case["input"]["request"]
    request.update(binding=binding, args=args, id=str(4000 + len(CASES)))
    case["input"]["policy"] = {"owner_controls": controls}
    if rate:
        rate(case)
    ok = case["expect"]["ok"]
    ok["frames"][0]["id"] = request["id"]
    ok["frames"][1]["event"]["by"] = by
    for event in ok["after"]["events"]:
        event["by"] = by
    return finish(case, case_id, description)


def revived(case_id, description, binding, by, rate=None):
    """Ash Vane's archived oldyard revived, from arenas.json's revive-owner-archived."""
    case = base("revive-owner-archived")
    request = case["input"]["request"]
    request.update(binding=binding, id=str(4000 + len(CASES)))
    case["input"]["policy"] = {"owner_controls": "discard"}
    if rate:
        rate(case)
    ok = case["expect"]["ok"]
    ok["frames"][0]["id"] = request["id"]
    ok["frames"][1]["event"]["by"] = by
    for event in ok["after"]["events"]:
        event["by"] = by
    return finish(case, case_id, description, "revive_arena")


def revive_after_discard():
    """The owner revives the arena they discarded in discard-owner: its records and log are that case's after."""
    discard = next(c for c in CASES if c["id"] == "discard-owner")
    case = copy.deepcopy(discard)
    request = case["input"]["request"]
    request.update(op="revive_arena", args={"name": "skyhall"}, id=str(4000 + len(CASES)))
    ok = discard["expect"]["ok"]
    case["input"]["records"] = copy.deepcopy(ok["after"]["records"])
    case["input"]["log"] = case["input"]["log"] + copy.deepcopy(ok["after"]["events"])
    sky = dict(next(r for r in ok["after"]["records"] if r["name"] == "skyhall"), state="active")
    event = dict(ok["after"]["events"][0], seq=ok["after"]["events"][0]["seq"] + 1, kind="revived")
    records = [sky if r["name"] == "skyhall" else r for r in ok["after"]["records"]]
    case["expect"] = {"ok": {"frames": [{"type": "res", "id": request["id"], "ok": {"arena": sky}},
                                        {"type": "arena_event", "event": event, "record": sky}],
                             "after": {"records": copy.deepcopy(records), "events": [event]}}}
    return finish(case, "revive-after-discard", "The owner revives the arena they discarded; the revived event's by is the owner.",
                  "revive_arena")


def finish(case, case_id, description, section="archive_arena"):
    case["id"] = case_id
    case["description"] = description
    case["section"] = section
    CASES.append(case)
    return case


CASES = []


def build():
    CASES.clear()
    archived("discard-owner", "The owner discards their own empty active arena; the event's by is the owner.",
             OWNER, "nova pilot", {"name": "skyhall"}, "discard")
    archived("discard-owner-among-controls", "OwnerControls entries are compared without regard to case.",
             OWNER, "nova pilot", {"name": "skyhall"}, "privacy, DISCARD ,restart")
    refused("discard-not-allowed", "Without discard on OwnerControls the owner may not archive their arena.",
            "forbidden", OWNER, {"name": "skyhall"}, "privacy, restart, messages")
    refused("discard-not-allowed-empty", "With no OwnerControls the owner may not archive their arena.",
            "forbidden", OWNER, {"name": "skyhall"}, "")
    archived("discard-staff-without-switch", "Staff archive whatever OwnerControls holds: discard limits owners only.",
             STAFF, "zone mod", {"name": "skyhall"}, "")
    refused("discard-other-player", "Another player may not discard an arena they do not own, discard or not.",
            "forbidden", OTHER, {"name": "skyhall"}, "discard")
    comod = refused("discard-comod", "A co-moderator never discards the arena.",
                    "forbidden", OTHER, {"name": "skyhall"}, "discard")
    for record in comod["input"]["records"] + comod["expect"]["ok"]["after"]["records"]:
        if record["name"] == "skyhall":
            record["comods"] = ["gale runner"]
    refused("discard-occupied", "The owner discarding an arena with players in it, without move_players, is occupied.",
            "occupied", OWNER, {"name": "skyhall"}, "discard", occupied=True)
    refused("discard-occupied-false", "move_players false is as if absent: occupied.",
            "occupied", OWNER, {"name": "skyhall", "move_players": False}, "discard", occupied=True)
    archived("discard-move-players", "With move_players the owner's occupied arena is archived; its players go to the default arena.",
             OWNER, "nova pilot", {"name": "skyhall", "move_players": True}, "discard", occupied=True)
    archived("archive-move-players-staff", "Staff may move the players too.",
             STAFF, "zone mod", {"name": "skyhall", "move_players": True}, "", occupied=True)
    refused("discard-move-players-not-boolean", "A move_players that is not a boolean is bad_request, before forbidden.",
            "bad_request", OTHER, {"name": "skyhall", "move_players": "yes"}, "")
    refused("discard-move-players-null", "move_players null is not a boolean: bad_request.",
            "bad_request", OWNER, {"name": "skyhall", "move_players": None}, "discard")
    refused("discard-suspended", "The owner of a suspended record may not discard it: wrong_state.",
            "wrong_state", "b_frost", {"name": "frostbite"}, "discard")
    refused("discard-archived", "Discarding an archived record is wrong_state.",
            "wrong_state", "b_ash", {"name": "oldyard"}, "discard")
    refused("discard-requested", "The owner of a requested record may not discard it: wrong_state.",
            "wrong_state", OTHER, {"name": "rockpit"}, "discard")
    refused("discard-declined", "A declined record has freed its name and gives its player no rights: forbidden.",
            "forbidden", "b_new", {"name": "mossden"}, "discard")
    refused("discard-off-suspended", "Without discard the owner of a suspended record is forbidden, before wrong_state.",
            "forbidden", "b_frost", {"name": "frostbite"}, "")

    sky_full = limited(FULL, {"skyhall": [NOW - 59, NOW - 5]})
    refused("discard-per-minute", "An owner's discard counts towards WritesPerMinute: at the limit it is limit_reached.",
            "limit_reached", OWNER, {"name": "skyhall"}, "discard", rate=sky_full)
    archived("discard-per-minute-under", "One begun 61 seconds ago no longer counts, so the owner is under the limit.",
             OWNER, "nova pilot", {"name": "skyhall"}, "discard",
             rate=limited(FULL, {"skyhall": [NOW - 61, NOW - 5]}))
    refused("discard-per-minute-before-occupied", "The limit is checked before occupied.",
            "limit_reached", OWNER, {"name": "skyhall"}, "discard", occupied=True, rate=sky_full)
    refused("discard-per-minute-after-state", "wrong_state is checked before the limit.",
            "wrong_state", "b_ash", {"name": "oldyard"}, "discard",
            rate=limited(FULL, {"oldyard": [NOW - 59, NOW - 5]}))
    archived("discard-per-minute-staff", "Staff archiving is neither checked nor counted.",
             STAFF, "zone mod", {"name": "skyhall"}, "", rate=sky_full)
    yard_full = limited(FULL, {"oldyard": [NOW - 59, NOW - 5]})
    refused("revive-owner-per-minute", "An owner's revive counts towards WritesPerMinute: at the limit it is limit_reached.",
            "limit_reached", "b_ash", {"name": "oldyard"}, "discard", rate=yard_full, op="revive_arena")
    revived("revive-staff-per-minute", "Staff reviving is neither checked nor counted.", STAFF, "zone mod", rate=yard_full)
    revive_after_discard()

    info = base("zone-info-arenas")
    info["id"] = "discard-zone-info"
    info["description"] = "zone_info's owner_controls lists discard after the other kinds, each once; unknown entries are left out."
    info["input"]["policy"] = {"owner_controls": "discard, Privacy, bogus, discard"}
    info["expect"]["ok"]["ok"]["arenas"]["owner_controls"] = ["privacy", "discard"]
    CASES.append(info)

    return {"spec": "zone-link", "spec_version": VERSION,
            "description": "Discard: an arena's owner archives their own arena when OwnerControls has discard, "
                           "and archive_arena's move_players.",
            "cases": CASES}


def outputs() -> dict[Path, str]:
    return {OUT: json.dumps(build(), indent=2, ensure_ascii=False) + "\n"}


if __name__ == "__main__":
    sys.exit(genargs.run(outputs, "gen_zone_link_discard.py"))
