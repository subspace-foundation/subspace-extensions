#!/usr/bin/env python3
"""Vectors for zone-link 0.45.0: Live swap, the LEVEL_FILE frames a zone sends when a graphics file changes.

Writes conformance/vectors/zone-link/live-swaps.json, the `live_swaps` operation: from the commits that
rebuilt or removed an arena's graphics files and the clients in the arena, which frames the zone sends,
when and to whom, with at most one send a second in each arena. Every name, number and digest is invented.

    python3 tools/gen_zone_link_live_swaps.py [--check]
"""

from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

import genargs  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "conformance" / "vectors" / "zone-link" / "live-swaps.json"
SPEC_VERSION = "0.45.0"
GAP = 1000


def live_swaps(inp: dict) -> dict:
    """The `live_swaps` operation, as Live swap says."""
    sent = {a: dict(f) for a, f in inp.get("files", {}).items()}  # what each arena's clients were last sent
    now = {a: dict(f) for a, f in sent.items()}                     # what each arena's files are
    seq: dict[tuple[str, str], int] = {}
    last_start: dict[str, int] = {}
    due: dict[str, int] = {}                                         # a held send, per arena
    commits = sorted(inp["commits"], key=lambda c: c["at"])
    times = sorted({c["at"] for c in commits})
    out = []

    def send(arena, at):
        names = sorted(set(now.get(arena, {})) | set(sent.get(arena, {})))
        changed = [n for n in names if now[arena].get(n) != sent.get(arena, {}).get(n)]
        if not changed:
            return
        last_start[arena] = at
        to = sorted(c["pid"] for c in inp["clients"] if c["granted"] and c["arena"] == arena
                    and c["entered"] < at and (c["left"] is None or c["left"] > at))
        for n in changed:
            seq[(arena, n)] = seq.get((arena, n), 0) + 1
            sha = now[arena].get(n)
            out.append({"at": at, "arena": arena, "name": n, "seq": seq[(arena, n)],
                        "action": "swap" if sha is not None else "remove", "sha256": sha, "to": to})
            sent.setdefault(arena, {})
            if sha is None:
                sent[arena].pop(n, None)
            else:
                sent[arena][n] = sha

    pending = list(times)
    while pending or due:
        t = min(pending + list(due.values()))
        if pending and pending[0] == t:
            pending.pop(0)
            for c in commits:
                if c["at"] == t:
                    now.setdefault(c["arena"], {})
                    if c["sha256"] is None:
                        now[c["arena"]].pop(c["name"], None)
                    else:
                        now[c["arena"]][c["name"]] = c["sha256"]
                    a = c["arena"]
                    if a in last_start and t < last_start[a] + GAP:
                        due[a] = last_start[a] + GAP
                    else:
                        due[a] = t
        for a in sorted(a for a, at in due.items() if at == t):
            del due[a]
            send(a, t)
    out.sort(key=lambda s: (s["at"], s["arena"].encode(), s["name"].encode()))
    return {"sends": out}


def name_of(feature_id):
    return "zlgfx-" + hashlib.sha256(feature_id.encode()).hexdigest()[:16] + ".lvz"


def digest(label):
    return hashlib.sha256(("invented graphics file " + label).encode()).hexdigest()


FLAG, BEACON = name_of("example.flag-duel"), name_of("example.beacon-run")
A, B, C = digest("A"), digest("B"), digest("C")


def commit(at, name, sha, arena="duel"):
    return {"at": at, "arena": arena, "name": name, "sha256": sha}


def client(pid, granted=True, arena="duel", entered=0, left=None):
    return {"pid": pid, "granted": granted, "arena": arena, "entered": entered, "left": left}


CLIENTS = [client(1), client(2, granted=False), client(3, arena="race"), client(4)]


def cases() -> list[dict]:
    rows = [
        ("live-swaps-one", "One commit: the swap goes at once to the granted clients in the arena, not to the "
         "client without level_file_swap nor to the one in another arena.",
         {}, [commit(1000, FLAG, A)], CLIENTS),
        ("live-swaps-coalesce", "Three commits within a second: the first goes at once, the next two wait for "
         "the second to end and only the latest is sent.",
         {}, [commit(1000, FLAG, A), commit(1200, FLAG, B), commit(1500, FLAG, C)], CLIENTS),
        ("live-swaps-back-as-sent", "A file that is back as it was last sent when the second ends is not sent "
         "again, and that moment starts no second: a commit just after it goes at once.",
         {}, [commit(1000, FLAG, A), commit(1300, FLAG, B), commit(1600, FLAG, A), commit(2100, FLAG, B)],
         CLIENTS),
        ("live-swaps-same-as-entry", "A commit that leaves the file as the clients already hold it sends "
         "nothing; the next change goes at once.",
         {"duel": {FLAG: A}}, [commit(1000, FLAG, A), commit(1100, FLAG, B)], CLIENTS),
        ("live-swaps-remove", "A file a transaction took away is sent as a removal.",
         {"duel": {FLAG: A}}, [commit(5000, FLAG, None)], CLIENTS),
        ("live-swaps-remove-then-rebuild", "A removal and a later rebuild of the same name go on with one "
         "count: seq 1, then seq 2.",
         {"duel": {FLAG: A}}, [commit(1000, FLAG, None), commit(3000, FLAG, B)], CLIENTS),
        ("live-swaps-arenas-apart", "Each arena has its own second: a commit in race just after one in duel "
         "goes at once.",
         {}, [commit(1000, FLAG, A), commit(1100, FLAG, A, arena="race")], CLIENTS),
        ("live-swaps-two-files", "Two files in one arena share its second: the beacon's file, changed after "
         "the flag's was sent, waits for the second to end.",
         {}, [commit(1000, FLAG, A), commit(1500, BEACON, C)], CLIENTS),
        ("live-swaps-two-files-one-moment", "Two files changed while a send waits go together when the second "
         "ends, each with its own seq.",
         {}, [commit(1000, FLAG, A), commit(1200, BEACON, C), commit(1400, FLAG, B)], CLIENTS),
        ("live-swaps-same-moment", "Two commits at the same moment count together: only the later file is "
         "sent.",
         {}, [commit(1000, FLAG, A), commit(1000, FLAG, B)], CLIENTS),
        ("live-swaps-who-is-in", "A client who entered while the send waited is sent it too (it got the "
         "file at entry, and a zone may leave it out); one who enters at the moment of the send gets it at "
         "entry instead, and one who left at or before that moment is not sent it.",
         {}, [commit(1000, FLAG, A), commit(1200, FLAG, B)],
         [client(1), client(5, entered=1500), client(6, entered=2000), client(7, left=2000),
          client(8, left=1100)]),
        ("live-swaps-nobody", "A send with nobody to send it to still starts the arena's second.",
         {}, [commit(1000, FLAG, A), commit(1500, FLAG, B)], []),
    ]
    out = []
    for cid, desc, files, commits, clients in rows:
        inp = {"files": files, "commits": commits, "clients": clients}
        out.append({"id": cid, "description": desc, "section": "live-swap", "op": "live_swaps", "input": inp,
                    "expect": {"ok": live_swaps(inp)}})
    return out


def document() -> dict:
    return {
        "$schema": "../../schema/vectors.schema.json",
        "spec": "zone-link",
        "spec_version": SPEC_VERSION,
        "description": "Live swap (0.45.0): the LEVEL_FILE frames a zone sends when an arena's graphics file "
                       "is rebuilt or removed, at most one send a second in each arena.",
        "cases": cases(),
    }


def outputs() -> dict[Path, str]:
    return {OUT: json.dumps(document(), indent=2, ensure_ascii=False) + "\n"}


if __name__ == "__main__":
    sys.exit(genargs.run(outputs, "gen_zone_link_live_swaps.py"))
