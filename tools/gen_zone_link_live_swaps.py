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
SPEC_VERSION = "0.46.0"
GAP = 1000


def live_swaps(inp: dict) -> dict:
    """The `live_swaps` operation, as Live swap says: the zone keeps, for each granted client, the files it
    holds (from entry, or its last send), and sends each client the settled files that differ."""
    base = {a: dict(f) for a, f in inp.get("files", {}).items()}
    now = {a: dict(f) for a, f in base.items()}                      # each arena's settled files
    seq: dict[tuple[str, str], int] = {}
    last_start: dict[str, int] = {}
    due: dict[str, int] = {}                                          # a held send, per arena
    commits = sorted(inp["commits"], key=lambda c: c["at"])
    times = sorted({c["at"] for c in commits})
    held: dict[int, dict] = {}                                        # what each granted client holds
    out = []

    def settled(arena, t):
        files = dict(base.get(arena, {}))
        for c in commits:
            if c["arena"] == arena and c["at"] <= t:
                if c["sha256"] is None:
                    files.pop(c["name"], None)
                else:
                    files[c["name"]] = c["sha256"]
        return files

    def send(arena, at):
        clients = sorted((c for c in inp["clients"] if c["granted"] and c["arena"] == arena
                          and c["entered"] < at and (c["left"] is None or c["left"] > at)), key=lambda c: c["pid"])
        for c in clients:
            held.setdefault(c["pid"], settled(arena, c.get("taken", c["entered"])))
        names = sorted(set(now.get(arena, {})).union(*(held[c["pid"]] for c in clients)), key=str.encode)
        sends = []
        for n in names:
            sha = now.get(arena, {}).get(n)
            to = [c["pid"] for c in clients if held[c["pid"]].get(n) != sha]
            if to:
                sends.append((n, sha, to))
        if not sends:
            return
        last_start[arena] = at
        for n, sha, to in sends:
            seq[(arena, n)] = seq.get((arena, n), 0) + 1
            out.append({"at": at, "arena": arena, "name": n, "seq": seq[(arena, n)],
                        "action": "swap" if sha is not None else "remove", "sha256": sha, "to": to})
            for pid in to:
                if sha is None:
                    held[pid].pop(n, None)
                else:
                    held[pid][n] = sha

    def catch_up(c):
        """Since 0.46.0: a client whose entry files were taken before it entered is sent, at entry, alone, each
        file that differs from what settled by then; this neither waits for the second nor starts one."""
        arena, at = c["arena"], c["entered"]
        held[c["pid"]] = settled(arena, c["taken"])
        for n in sorted(set(now.get(arena, {})) | set(held[c["pid"]]), key=str.encode):
            sha = now.get(arena, {}).get(n)
            if held[c["pid"]].get(n) != sha:
                seq[(arena, n)] = seq.get((arena, n), 0) + 1
                out.append({"at": at, "arena": arena, "name": n, "seq": seq[(arena, n)],
                            "action": "swap" if sha is not None else "remove", "sha256": sha, "to": [c["pid"]]})
                if sha is None:
                    held[c["pid"]].pop(n, None)
                else:
                    held[c["pid"]][n] = sha

    late = sorted((c for c in inp["clients"] if c["granted"] and c.get("taken", c["entered"]) < c["entered"]),
                  key=lambda c: (c["entered"], c["pid"]))
    pending = sorted(set(times) | {c["entered"] for c in late})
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
        for c in late:
            if c["entered"] == t:
                catch_up(c)
        for a in sorted(a for a, at in due.items() if at == t):
            del due[a]
            send(a, t)
    out.sort(key=lambda s: (s["at"], s["arena"].encode(), s["name"].encode(), s["seq"]))
    return {"sends": out}


def name_of(feature_id):
    return "zlgfx-" + hashlib.sha256(feature_id.encode()).hexdigest()[:16] + ".lvz"


def digest(label):
    return hashlib.sha256(("invented graphics file " + label).encode()).hexdigest()


FLAG, BEACON = name_of("example.flag-duel"), name_of("example.beacon-run")
A, B, C = digest("A"), digest("B"), digest("C")


def commit(at, name, sha, arena="duel"):
    return {"at": at, "arena": arena, "name": name, "sha256": sha}


def client(pid, granted=True, arena="duel", entered=0, left=None, taken=None):
    c = {"pid": pid, "granted": granted, "arena": arena, "entered": entered, "left": left}
    if taken is not None:
        c["taken"] = taken
    return c


CLIENTS = [client(1), client(2, granted=False), client(3, arena="race"), client(4)]


def cases() -> list[dict]:
    rows = [
        ("live-swaps-one", "One commit: the swap goes at once to the granted clients in the arena, not to the "
         "client without level_file_swap nor to the one in another arena.",
         {}, [commit(1000, FLAG, A)], CLIENTS),
        ("live-swaps-coalesce", "Three commits within a second: the first goes at once, the next two wait for "
         "the second to end and only the latest is sent.",
         {}, [commit(1000, FLAG, A), commit(1200, FLAG, B), commit(1500, FLAG, C)], CLIENTS),
        ("live-swaps-back-as-sent", "A file that is back, when the second ends, as every client in the arena "
         "holds it is not sent again, and that moment starts no second: a commit just after it goes at once.",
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
        ("live-swaps-who-is-in", "A client who entered while the send waited got the settled file at entry, "
         "so it is not sent it again; one who enters at the moment of the send gets it at entry instead, and "
         "one who left at or before that moment is not sent it.",
         {}, [commit(1000, FLAG, A), commit(1200, FLAG, B)],
         [client(1), client(5, entered=1500), client(6, entered=2000), client(7, left=2000),
          client(8, left=1100)]),
        ("live-swaps-nobody", "With nobody in the arena nothing is sent, and no second starts.",
         {}, [commit(1000, FLAG, A), commit(1500, FLAG, B)], []),
        ("live-swaps-entered-with-replaced", "A is sent; B waits for the second to end; a client enters with "
         "B; A again before the second ends. The client that was there all along holds A and is sent nothing, "
         "but the one that entered holds B and is sent A.",
         {}, [commit(1000, FLAG, A), commit(1200, FLAG, B), commit(1700, FLAG, A)],
         [client(1), client(5, entered=1500)]),
        ("live-swaps-entered-with-added", "The beacon's file is added and taken away again within a wait. A "
         "client there all along never held it and is sent nothing for it; one that entered between got it at "
         "entry and is sent its removal.",
         {}, [commit(1000, FLAG, A), commit(1200, BEACON, C), commit(1600, BEACON, None)],
         [client(1), client(5, entered=1400)]),
        ("live-swaps-only-who-differs", "Each send goes only to the clients whose file differs: a client that "
         "entered after the beacon file was added and before the flag changed is sent only the flag's.",
         {}, [commit(1000, FLAG, A), commit(1500, BEACON, C), commit(1600, FLAG, B)],
         [client(1), client(5, entered=1550)]),
        ("live-swaps-catch-up", "Since 0.46.0. A client's entry files were taken at 900, before the commit "
         "at 1000, and its entry completed at 1100: it is sent the flag's file at 1100, alone, at once; the "
         "commit at 1300 still waits for the second the 1000 send started, which the catch-up did not move.",
         {}, [commit(1000, FLAG, A), commit(1300, FLAG, B)], [client(1), client(5, entered=1100, taken=900)]),
        ("live-swaps-catch-up-during-wait", "Since 0.46.0. A send waits for the second to end at 2000 when a "
         "client whose files were taken at 1100 completes its entry at 1500: it is caught up at once with the "
         "file settled at 1200, and the waiting send at 2000 then goes to the client there all along only.",
         {}, [commit(1000, FLAG, A), commit(1200, FLAG, B)], [client(1), client(5, entered=1500, taken=1100)]),
        ("live-swaps-catch-up-removal", "Since 0.46.0. The beacon's file is removed between the moment a "
         "client's entry files were taken and the end of its entry: the catch-up sends it the removal, and "
         "the flag's file, unchanged, is not sent.",
         {"duel": {FLAG: A, BEACON: C}}, [commit(5000, BEACON, None)],
         [client(1), client(5, entered=5200, taken=4900)]),
        ("live-swaps-catch-up-nothing", "Since 0.46.0. A client whose entry files were taken before its entry "
         "completed, with no commit between, is sent nothing at entry.",
         {"duel": {FLAG: A}}, [commit(1000, FLAG, B)], [client(1), client(5, entered=3000, taken=2000)]),
        ("live-swaps-catch-up-not-granted", "Since 0.46.0. A client without level_file_swap is never caught up: "
         "it keeps the files it got until it next enters.",
         {}, [commit(1000, FLAG, A)], [client(1), client(2, granted=False, entered=1100, taken=900)]),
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
                       "is rebuilt or removed, at most one send a second in each arena, and since 0.46.0 the "
                       "catch-up send that completes a client's entry.",
        "cases": cases(),
    }


def outputs() -> dict[Path, str]:
    return {OUT: json.dumps(document(), indent=2, ensure_ascii=False) + "\n"}


if __name__ == "__main__":
    sys.exit(genargs.run(outputs, "gen_zone_link_live_swaps.py"))
