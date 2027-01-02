"""LEVEL_FILE and Live swap: extension-packet 0.19.0 and zone-link 0.45.0 (0.46.0: the catch-up at entry;
extension-packet 0.19.1 and 0.19.2: entry-listing names).

The generators are the vectors' source; these tests check them against the pages from the other side: the
page's worked example, the header rules, the level file check, and the one-second rule over every case.
"""

import hashlib
import json
import struct
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import gen_extension_packet_level_files as lf  # noqa: E402
import gen_zone_link_live_swaps as ls  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
EP = ROOT / "spec" / "extension-packet.md"
ZL = ROOT / "spec" / "zone-link.md"
DECODE = ROOT / "conformance" / "vectors" / "extension-packet" / "decode.json"
ENCODE = ROOT / "conformance" / "vectors" / "extension-packet" / "encode.json"


class LevelFiles(unittest.TestCase):
    def test_up_to_date(self):
        for gen in (lf, ls):
            with self.subTest(gen.__name__):
                for path, text in gen.outputs().items():
                    self.assertTrue(path.exists(), f"run python3 tools/{gen.__name__}.py")
                    self.assertEqual(path.read_text(encoding="utf-8"), text,
                                     f"{path.name} is out of date: run python3 tools/{gen.__name__}.py")

    def test_worked_example(self):
        """The page's example, byte for byte, decodes as a removal in stay 2 with seq 3."""
        page = EP.read_text(encoding="utf-8")
        start = page.index("40 01 20 00 ff ff 25 00")
        block = page[start:page.index("```", start)]
        hexs ="".join(w for line in block.splitlines() for w in line.split("  ")[0].split())
        data = bytes.fromhex(hexs)
        body = lf.decode_level_file(data, "datagram")
        self.assertEqual(body, {"version": 0, "stay": 2, "seq": 3, "action": "remove",
                                "name": "zlgfx-0123456789abcdef.lvz"})
        self.assertEqual(len(data) - 8, struct.unpack_from("<H", data, 6)[0])

    def test_names_are_graphics_file_names(self):
        """The names used are zone-link's: zlgfx-, 16 hex digits of the feature id's SHA-256, .lvz."""
        self.assertEqual(lf.FLAG, "zlgfx-" + hashlib.sha256(b"example.flag-duel").hexdigest()[:16] + ".lvz")
        self.assertEqual(len(lf.FLAG), 26)
        self.assertEqual(ls.FLAG, lf.FLAG)

    def test_level_file_check(self):
        self.assertTrue(lf.lvz_passes(lf.A))
        self.assertTrue(lf.lvz_passes(lf.C))
        self.assertFalse(lf.lvz_passes(lf.NOT_LVZ))
        self.assertFalse(lf.lvz_passes(lf.A + b"\0"), "nothing may follow the last section")
        self.assertFalse(lf.lvz_passes(lf.A[:-1]))
        bad = bytearray(lf.A)
        struct.pack_into("<I", bad, 12, struct.unpack_from("<I", bad, 12)[0] + 1)
        self.assertFalse(lf.lvz_passes(bytes(bad)), "a section must unpack to exactly its unpacked length")

    def test_decode_vectors(self):
        """Every LEVEL_FILE decode case agrees with the reference decoder, and every one is in decode.json."""
        cases = [c for c in json.loads(DECODE.read_text(encoding="utf-8"))["cases"]
                 if c["section"] == lf.SECTION]
        self.assertGreaterEqual(len(cases), 15)
        for c in cases:
            with self.subTest(c["id"]):
                try:
                    got = {"ok": {"msg": "level_file", "pack_idx": 65535,
                                  "long": bytes.fromhex(c["input"]["bytes_hex"])[3] & 1 == 1,
                                  "body": lf.decode_level_file(bytes.fromhex(c["input"]["bytes_hex"]),
                                                               c["input"]["via"])}}
                except lf.Bad as e:
                    got = {"error": str(e)}
                self.assertEqual(got, c["expect"])
        self.assertNotIn("decode-unknown-msg-0x20", {c["id"] for c in json.loads(DECODE.read_text(encoding="utf-8"))["cases"]})

    def test_encode_vectors(self):
        """Each LEVEL_FILE encode case that succeeds gives the bytes that decode back to its frame."""
        for c in json.loads(ENCODE.read_text(encoding="utf-8"))["cases"]:
            if c["section"] != lf.SECTION or "ok" not in c["expect"]:
                continue
            with self.subTest(c["id"]):
                data = bytes.fromhex(c["expect"]["ok"]["bytes_hex"])
                self.assertEqual(lf.decode_level_file(data, c["input"]["via"]), c["input"]["frame"]["body"])

    def test_client_drops(self):
        """Without the grant nothing changes; with it, a stale stay or seq is dropped."""
        doc = json.loads(lf.OUT.read_text(encoding="utf-8"))
        by = {c["id"]: c for c in doc["cases"]}
        entry = by["level-files-not-granted"]["input"]["steps"][0]["enter"]
        self.assertEqual(by["level-files-not-granted"]["expect"]["ok"], {"files": entry, "log": 0})
        self.assertEqual(by["level-files-overtaken"]["expect"]["ok"]["files"], {})
        # three refused swaps, and since 0.19.1 swaps and a removal that matched two files
        self.assertEqual(sum(c["expect"]["ok"]["log"] for c in doc["cases"]), 6)


class EntryNames(unittest.TestCase):
    """0.19.1: a client knows a file got on entry by the entry listing's name, at most 16 bytes."""

    def test_match_rule(self):
        name = lf.FLAG
        self.assertTrue(lf.entry_match(name, name))
        self.assertTrue(lf.entry_match(name[:16], name), "16 bytes: zlgfx- and 10 hex digits")
        self.assertTrue(lf.entry_match(name[:15], name), "15 bytes: the zone kept a NUL")
        self.assertFalse(lf.entry_match(name[:14], name), "only 15 or 16 bytes")
        self.assertFalse(lf.entry_match(name[:17], name))
        self.assertFalse(lf.entry_match(lf.BEACON[:16], name), "another file's entry name")
        self.assertFalse(lf.entry_match("duel.lvz", name))
        self.assertFalse(lf.entry_match("zlgfy-" + name[6:16], "zlgfy-" + name[6:]), "only zlgfx- names")

    def test_entry_name_cases(self):
        """Each 0.19.1 case's entry files are named as an entry listing names them, and a matched swap leaves
        the file under its full name only."""
        doc = json.loads(lf.OUT.read_text(encoding="utf-8"))
        by = {c["id"]: c for c in doc["cases"]}
        new = [c for c in doc["cases"] if "entry" in c["id"]]
        self.assertEqual(len(new), 14)
        for c in new:
            for step in c["input"]["steps"]:
                for k in {**step.get("enter", {}), **step.get("entry_done", {})}:
                    self.assertLessEqual(len(k), 16, c["id"])
        swapped = {lf.FLAG: by["level-files-entry-name"]["expect"]["ok"]["files"][lf.FLAG]}
        for cid in ("level-files-entry-name", "level-files-entry-name-nul", "level-files-entry-name-late"):
            self.assertEqual(by[cid]["expect"]["ok"], {"files": swapped, "log": 0}, cid)
        self.assertEqual(by["level-files-entry-name-remove"]["expect"]["ok"], {"files": {}, "log": 0})
        two = by["level-files-entry-name-two"]["expect"]["ok"]
        self.assertEqual((len(two["files"]), two["log"]), (3, 1), "neither replaced, the swap added, logged")
        full = by["level-files-entry-name-two-full"]["expect"]["ok"]
        self.assertEqual((sorted(full["files"]), full["log"]), (sorted([lf.FLAG[:16], lf.FLAG[:15]]), 1),
                         "the removal takes the full name's file, unlogged")
        self.assertEqual(by["level-files-entry-late-removed"]["expect"]["ok"], {"files": {}, "log": 0})

    def test_page_states_the_rule(self):
        ep = EP.read_text(encoding="utf-8")
        zl = ZL.read_text(encoding="utf-8")
        self.assertIn("is 15 or 16\nbytes long, and is the start of `name`", ep)
        self.assertIn("the one of that full name, if it holds one, and\nonly else", ep)
        self.assertIn("`entry_done`", ep)
        self.assertIn("- **Its entry name.** Since 0.47.0.", zl)


class LiveSwaps(unittest.TestCase):
    def test_one_send_a_second(self):
        """In every case, sends in one arena start at least 1000 ms apart, and seqs count up from 1 per file. A
        catch-up send (since 0.46.0: at a granted client's entry, to it alone, its entry files taken earlier) is
        the one exception: it counts in seq but neither waits for the second nor starts one."""
        doc = json.loads(ls.OUT.read_text(encoding="utf-8"))
        for c in doc["cases"]:
            with self.subTest(c["id"]):
                late = {(cl["entered"], cl["pid"]) for cl in c["input"]["clients"]
                        if cl["granted"] and cl.get("taken", cl["entered"]) < cl["entered"]}
                starts, seqs = {}, {}
                for s in c["expect"]["ok"]["sends"]:
                    key = (s["arena"], s["name"])
                    self.assertEqual(s["seq"], seqs.get(key, 0) + 1)
                    seqs[key] = s["seq"]
                    if len(s["to"]) == 1 and (s["at"], s["to"][0]) in late:
                        continue
                    starts.setdefault(s["arena"], [])
                    if not starts[s["arena"]] or starts[s["arena"]][-1] != s["at"]:
                        starts[s["arena"]].append(s["at"])
                    self.assertEqual(s["action"] == "remove", s["sha256"] is None)
                for at in starts.values():
                    self.assertTrue(all(b - a >= ls.GAP for a, b in zip(at, at[1:])), at)

    def test_nobody_is_stranded(self):
        """Replaying each case from the client side: a client holds the settled files at entry, then what it is
        sent. No send repeats a file the client holds, and once the last send is over every granted client still
        in the arena holds the arena's settled files, however it entered."""
        doc = json.loads(ls.OUT.read_text(encoding="utf-8"))
        for c in doc["cases"]:
            inp, sends = c["input"], c["expect"]["ok"]["sends"]
            with self.subTest(c["id"]):
                def settled(arena, t):
                    files = dict(inp["files"].get(arena, {}))
                    for m in inp["commits"]:
                        if m["arena"] == arena and m["at"] <= t:
                            if m["sha256"] is None:
                                files.pop(m["name"], None)
                            else:
                                files[m["name"]] = m["sha256"]
                    return files

                end = max([m["at"] for m in inp["commits"]] + [s["at"] for s in sends]) + ls.GAP
                for cl in inp["clients"]:
                    if not cl["granted"]:
                        self.assertFalse(any(cl["pid"] in s["to"] for s in sends))
                        continue
                    held = settled(cl["arena"], cl.get("taken", cl["entered"]))
                    for s in sends:
                        if cl["pid"] not in s["to"]:
                            continue
                        self.assertEqual(s["arena"], cl["arena"])
                        self.assertNotEqual(held.get(s["name"]), s["sha256"], "a send repeats what it holds")
                        if s["sha256"] is None:
                            held.pop(s["name"])
                        else:
                            held[s["name"]] = s["sha256"]
                    if cl["left"] is None and cl["entered"] < end:
                        self.assertEqual(held, settled(cl["arena"], end), f"pid {cl['pid']} is stranded")

    def test_catch_up(self):
        """Since 0.46.0, a granted client whose entry files were taken before a change settled holds the settled
        files as soon as its entry completes, whatever the arena's second is doing; one taken with nothing
        between is sent nothing at entry."""
        doc = json.loads(ls.OUT.read_text(encoding="utf-8"))
        found = 0
        for c in doc["cases"]:
            for cl in c["input"]["clients"]:
                if "taken" not in cl or not cl["granted"]:
                    continue
                found += 1
                with self.subTest(c["id"]):
                    at_entry = [s for s in c["expect"]["ok"]["sends"]
                                if s["at"] == cl["entered"] and cl["pid"] in s["to"]]
                    between = [m for m in c["input"]["commits"] if cl["taken"] < m["at"] <= cl["entered"]]
                    self.assertEqual(bool(at_entry), bool(between))
                    self.assertTrue(all(s["to"] == [cl["pid"]] for s in at_entry))
        self.assertEqual(found, 4)

    def test_latest_wins(self):
        """Within a held second only the last commit's file goes out."""
        doc = json.loads(ls.OUT.read_text(encoding="utf-8"))
        c = next(c for c in doc["cases"] if c["id"] == "live-swaps-coalesce")
        self.assertEqual([s["sha256"] for s in c["expect"]["ok"]["sends"]], [ls.A, ls.C])

    def test_pages(self):
        ep = EP.read_text(encoding="utf-8")
        zl = ZL.read_text(encoding="utf-8")
        self.assertIn("level_files", ep.split("\n", 6)[5][len("ops: ["):-1].split(", "))
        self.assertIn("live_swaps]", zl.split("\n", 6)[5])
        self.assertIn("| `0x12` | `level_file_swap` | none |", ep)
        self.assertIn("#### Live swap", zl)
        self.assertEqual(json.loads(lf.OUT.read_text(encoding="utf-8"))["spec_version"], "0.19.2")
        self.assertEqual(json.loads(ls.OUT.read_text(encoding="utf-8"))["spec_version"], "0.46.0")


if __name__ == "__main__":
    unittest.main()
