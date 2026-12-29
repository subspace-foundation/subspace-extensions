"""The zone-link 0.29.0 feature graphics vectors are up to date, and their hand-written answers agree with a reference
reading of the page, written here: for each set_arena_feature_graphics case, the first refusal in the page's order
(arguments, authorization, the record's state, WritesPerMinute, then the op's own steps 1 to 5, with since 0.45.0
the 7 MiB picture total at step 4, fetching, and feature-bundle's step 16 on each picture), or success with the picks it reports; slot clashes read from the two
fixture bundles' manifests; and the graphics file's name derived from the feature's id. Every zone_info case in
every vector file lists the new op after set_arena_feature_settings."""

import re
import hashlib
import io
import json
import sys
import tomllib
import unittest
import zipfile
from pathlib import Path
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(ROOT / "tools" / "tests"))
import gen_zone_link_graphics as gen  # noqa: E402
from test_feature_bundle_graphics import SHEETS, picture_size  # noqa: E402

FIX = ROOT / "conformance" / "fixtures"
VEC = ROOT / "conformance" / "vectors" / "zone-link"
OP = "set_arena_feature_graphics"
HEX = set("0123456789abcdef")


def graphics_name(fid):
    return "zlgfx-" + hashlib.sha256(fid.encode()).hexdigest()[:16] + ".lvz"


def manifest(bundle_file):
    with zipfile.ZipFile(io.BytesIO((FIX / bundle_file).read_bytes())) as z:
        return tomllib.loads(z.read("feature.toml").decode())


def stock_size(bundle_file, slot):
    """The size of a slot's stock picture in its bundle, 0 without one."""
    if "stock" not in slot:
        return 0
    with zipfile.ZipFile(io.BytesIO((FIX / bundle_file).read_bytes())) as z:
        return z.getinfo(slot["stock"]).file_size


PICTURES_MAX = 7340032


def bad_picks(picks):
    if not isinstance(picks, dict) or not 1 <= len(picks) <= 16:
        return True
    for v in picks.values():
        if v is None:
            continue
        if not isinstance(v, dict) or set(v) != {"url", "sha256", "size", "type"}:
            return True
        if not isinstance(v["url"], str) or v["type"] not in ("png", "bmp"):
            return True
        if not (isinstance(v["sha256"], str) and len(v["sha256"]) == 64 and set(v["sha256"]) <= HEX):
            return True
        if not (isinstance(v["size"], int) and not isinstance(v["size"], bool) and v["size"] >= 1):
            return True
    return False


def arena(inp):
    return next(a for a in inp["zone"]["arenas"] if a["name"] == "duel")


def slots_of(inp, fid):
    for f in inp["installed"]:
        m = manifest(f["bundle_file"])
        if m["id"] == fid:
            return m.get("graphics_slot", [])
    return []


def may(inp, binding, fid):
    """Owner of the arena's record, or zonelink_features zone-wide; and OwnerMay listed with the id on OwnerList."""
    player = inp["bindings"][binding].lower()
    owner = any(r["name"] == "duel" and r["owner"] == player for r in inp["records"])
    staff = "zonelink_features" in inp["groups"].get(player, {}).get("global", [])
    return (owner or staff) and inp.get("owner_may") == "listed" and fid in inp.get("owner_list", [])


def answer(inp):
    """The reference answer: ("ok", picks) or (code, stage, members). With installed_at_turn, an op that passes
    against installed is checked again, steps and pictures, against the features at its turn, at installing."""
    first = answer_against(inp, inp["installed"])
    if first[0] != "ok" or "installed_at_turn" not in inp:
        return first
    again = answer_against(inp, inp["installed_at_turn"])
    if again[0] == "ok":
        return again
    return (again[0], "installing", again[2])


def answer_against(inp, installed):
    args = inp["request"]["args"]
    if set(args) != {"name", "id", "picks"} or bad_picks(args["picks"]):
        return ("bad_request", None, {})
    if not may(inp, inp["request"]["binding"], args["id"]):
        return ("forbidden", None, {})
    pol = inp.get("policy", {})
    if "writes_per_minute" in pol:
        recent = [t for t in inp.get("begun", {}).get("duel", []) if inp["now"] - t < 60]
        if len(recent) >= pol["writes_per_minute"]:
            return ("limit_reached", None, {"limit": "per_minute"})
    mans = {}
    for f in installed:
        m = manifest(f["bundle_file"])
        mans[m["id"]] = (m, f)
    if args["id"] not in mans or "duel" not in mans[args["id"]][1].get("owner_arenas", []):
        return ("not_installed", None, {})
    slots = {s["id"]: s for s in mans[args["id"]][0].get("graphics_slot", [])}
    keys = sorted(args["picks"], key=lambda k: k.encode())
    for k in keys:
        if k not in slots:
            return ("unknown_slot", None, {"slot": k})
    for k in keys:
        if args["picks"][k] and args["picks"][k]["size"] > 1048576:
            return ("too_large", None, {"slot": k})
    kept = mans[args["id"]][1].get("graphics", {}).get("duel", {})
    total = 0
    for sid, slot in slots.items():
        if sid in args["picks"]:
            p = args["picks"][sid]
            total += p["size"] if p else stock_size(mans[args["id"]][1]["bundle_file"], slot)
        elif sid in kept:
            total += len(bytes.fromhex(kept[sid]["data_hex"]))
        else:
            total += stock_size(mans[args["id"]][1]["bundle_file"], slot)
    if total > PICTURES_MAX:
        return ("file_too_large", None, {"arena": "duel"})
    for k in keys:
        if args["picks"][k]:
            kind = "object" if "object" in slots[k] else "sheet"
            others = sorted(fid for fid, (m, f) in mans.items() if fid != args["id"] and "duel" in f["arenas"]
                            and any(s.get(kind) == slots[k][kind] for s in m.get("graphics_slot", [])))
            if others:
                return ("slot_clash", None, {"slot": k, kind: slots[k][kind], "with": others[0]})
    duel = next(a for a in inp["zone"]["arenas"] if a["name"] == "duel")
    if any(f["name"] == graphics_name(args["id"]) for f in duel.get("owner_files", [])):
        return ("name_taken", None, {})
    # since 0.47.0, step 6 also: another feature in the arena with graphics slots whose graphics file has the
    # same entry name, the first 16 bytes of its name; since 0.47.1 only when some pick is not null
    if any(args["picks"][k] for k in keys) and any(fid != args["id"] and "duel" in f["arenas"] and m.get("graphics_slot")
           and graphics_name(fid)[:16] == graphics_name(args["id"])[:16] for fid, (m, f) in mans.items()):
        return ("name_taken", None, {})
    data = {}
    for k in keys:
        p = args["picks"][k]
        if p is None:
            continue
        u = urlsplit(p["url"])
        if f"{u.scheme}://{u.netloc}" not in pol.get("sources", ["https://subspacefoundation.com"]):
            return ("source_denied", "fetching", {"slot": k})
        if p["url"] not in inp["fetch"]:
            return ("fetch_failed", "fetching", {"slot": k})
        d = bytes.fromhex(inp["fetch"][p["url"]]["data_hex"])
        if len(d) != p["size"] or hashlib.sha256(d).hexdigest() != p["sha256"]:
            return ("hash_mismatch", "fetching", {"slot": k})
        data[k] = d
    for k in keys:
        if k not in data:
            continue
        path = f"graphics/{k}.{args['picks'][k]['type']}"
        size = picture_size(path, data[k])
        s = slots[k]
        if size is None:
            return ("invalid_file", "checking", {"slot": k, "code": "graphics_image", "where": path})
        fits = (size == SHEETS[s["sheet"]] if "sheet" in s
                else size[0] <= s["max_width"] and size[1] <= s["max_height"])
        if not fits:
            return ("invalid_file", "checking", {"slot": k, "code": "graphics_size", "where": path})
    return ("ok", {k: (hashlib.sha256(data[k]).hexdigest() if k in data else None) for k in args["picks"]})


def built_files(inp, fid, picks):
    """The arena's level files after a set_arena_feature_graphics for `fid` with `picks` (key -> sha or None):
    its own level files, then each running feature's graphics file, in install order, where the feature has a
    picture in a slot that no other running feature's slot clashes with, no owner file has the file's name, and
    (since 0.47.0) no feature listed before it has a graphics file of the same entry name."""
    names = [f["name"] for f in arena(inp)["level_files"]]
    running = [(manifest(f["bundle_file"]), f) for f in inp["installed"] if "duel" in f["arenas"]]
    owner = {f["name"] for f in arena(inp).get("owner_files", [])}
    seen = []
    for m, f in running:
        slots = m.get("graphics_slot", [])
        if not slots:
            continue
        entry = graphics_name(m["id"])[:16]
        first = entry not in seen
        seen.append(entry)
        kept = f.get("graphics", {}).get("duel", {})
        has = False
        for sl in slots:
            kind = "object" if "object" in sl else "sheet"
            clash = any(o["id"] != m["id"] and any(x.get(kind) == sl[kind] for x in o.get("graphics_slot", []))
                        for o, _ in running)
            if m["id"] == fid and sl["id"] in picks:
                pic = bool(picks[sl["id"]]) or bool(sl.get("stock"))
            else:
                pic = sl["id"] in kept or bool(sl.get("stock"))
            has = has or (pic and not clash)
        if has and first and graphics_name(m["id"]) not in owner:
            names.append(graphics_name(m["id"]))
    return names


class ZoneLinkGraphicsVectors(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.text, cls.zips = gen.render()
        cls.cases = json.loads(cls.text)["cases"]

    def test_up_to_date(self):
        self.assertEqual(gen.OUT.read_text(encoding="utf-8"), self.text, "run python3 tools/gen_zone_link_graphics.py")
        for name, data in self.zips.items():
            self.assertEqual((FIX / "zone-link" / name).read_bytes(), data, name)

    def test_feature_ops_have_the_features_scope(self):
        """0.47.2: a case that expects a feature op to run (not refused scope_denied) lists the scope features, as
        Who may change features says; a zone without it refuses every feature op."""
        feature_ops = ("install_feature", "update_feature", "remove_feature", "list_features", "feature_log")
        for c in self.cases:
            inp = c["input"]
            if inp["request"]["op"] not in feature_ops:
                continue
            codes = [f.get("error", {}).get("code") for f in c["expect"]["ok"]["frames"]]
            if "scope_denied" in codes:
                continue
            with self.subTest(case=c["id"]):
                self.assertIn("features", inp["scopes"])

    def test_listed_features_sorted_by_id(self):
        """0.47.2: after.features is list_features' answer, the features sorted by id in byte order."""
        for c in self.cases:
            ids = [f["id"] for f in c["expect"]["ok"]["after"].get("features") or []]
            with self.subTest(case=c["id"]):
                self.assertEqual(ids, sorted(ids, key=str.encode))

    def test_version_matches_page(self):
        """The vectors' version is the page's, or an earlier one that a later page keeps."""
        page = (ROOT / "spec" / "zone-link.md").read_text(encoding="utf-8")
        m = re.search(r"\nversion: (\d+)\.(\d+)\.(\d+)\n", page)
        self.assertIsNotNone(m)
        self.assertGreaterEqual(tuple(int(x) for x in m.groups()),
                                tuple(int(x) for x in gen.SPEC_VERSION.split(".")))

    def test_graphics_name(self):
        name = "zlgfx-" + hashlib.sha256(b"example.beacon-hunt").hexdigest()[:16] + ".lvz"
        self.assertEqual(gen.gfx_name("example.beacon-hunt"), name)
        for c in self.cases:
            if c["id"].startswith("gfx-reserved"):
                self.assertEqual(c["input"]["request"]["args"]["file"], name)
                self.assertRegex(name, r"^[a-z0-9_-]{1,26}\.lvz$")

    def test_answers_follow_the_page(self):
        checked = 0
        for c in self.cases:
            inp = c["input"]
            if inp["request"]["op"] != OP:
                continue
            checked += 1
            ref = answer(inp)
            res = c["expect"]["ok"]["frames"][0]
            with self.subTest(c["id"]):
                if ref[0] == "ok":
                    self.assertIn("ok", res)
                    self.assertEqual(c["expect"]["ok"]["frames"][1]["event"]["change"],
                                     {"what": "feature_graphics", "id": inp["request"]["args"]["id"],
                                      "picks": ref[1]})
                    got = res["ok"]["feature"]["graphics"]
                    for k, sha in ref[1].items():
                        self.assertEqual(got[k]["sha256"] if got[k] else None, sha)
                    pictures = any(ref[1].get(s["id"]) or (s["id"] not in ref[1] and s.get("stock"))
                                   for s in slots_of(inp, inp["request"]["args"]["id"]))
                    want = graphics_name(inp["request"]["args"]["id"]) if pictures else None
                    self.assertEqual(res["ok"]["feature"]["graphics_name"], want)
                    self.assertEqual(c["expect"]["ok"]["after"]["level_files"]["duel"],
                                     built_files(inp, inp["request"]["args"]["id"], ref[1]))
                    continue
                code, stage, members = ref
                err = res["error"]
                self.assertEqual((err["code"], err["stage"]), (code, stage))
                for k in ("slot", "object", "sheet", "with", "limit", "arena"):
                    self.assertEqual(err.get(k), members.get(k), k)
                if code == "invalid_file":
                    self.assertEqual((err["check"]["code"], err["check"]["where"]), (members["code"], members["where"]))
                audit = c["expect"]["ok"]["after"]["audit"]
                self.assertEqual([a["result"] for a in audit], [code] if stage else [])
        self.assertEqual(checked, 39)

    def test_remove_and_update(self):
        """Removal takes the file away; an update keeps only picks that still fit the new version's slot."""
        by_id = {c["id"]: c for c in self.cases}
        rm = by_id["gfx-remove"]["expect"]["ok"]["after"]
        self.assertEqual((rm["content"]["features"], rm["level_files"]), ([], {"duel": ["duel.lvz"]}))
        up = by_id["gfx-update"]
        new = {s["id"]: s for s in manifest("zone-link/gfx-hunt-1.1.0.feature.zip")["graphics_slot"]}
        kept = {}
        for k, v in up["input"]["installed"][0]["graphics"]["duel"].items():
            data = bytes.fromhex(v["data_hex"])
            size = picture_size(f"graphics/{k}.{v['type']}", data)
            s = new[k]
            fits = size == SHEETS[s["sheet"]] if "sheet" in s else size[0] <= s["max_width"] and size[1] <= s["max_height"]
            kept[k] = hashlib.sha256(data).hexdigest() if fits else None
        got = up["expect"]["ok"]["after"]["content"]["features"][0]["graphics"]
        self.assertEqual({k: (v["sha256"] if v else None) for k, v in got.items()}, kept)
        self.assertEqual(kept["beacon"], None)
        self.assertIsNotNone(kept["flag"])
        self.assertEqual(up["input"]["content_arena"], "duel")

    def test_install_clash_from_manifests(self):
        hunt = manifest("zone-link/gfx-hunt-1.0.0.feature.zip")
        relay = manifest("zone-link/gfx-relay-1.0.0.feature.zip")
        shared = ({s["object"] for s in hunt["graphics_slot"] if "object" in s}
                  & {s["object"] for s in relay["graphics_slot"] if "object" in s})
        self.assertEqual(shared, {7000})
        c = next(c for c in self.cases if c["id"] == "gfx-clash-install")
        err = c["expect"]["ok"]["frames"][-1]["error"]
        self.assertEqual((err["code"], err["stage"], err["object"], err["with"], err["slot"]),
                         ("slot_clash", "checking", 7000, hunt["id"], "baton"))
        self.assertEqual(hashlib.sha256((FIX / "zone-link/gfx-relay-1.0.0.feature.zip").read_bytes()).hexdigest(),
                         c["input"]["request"]["args"]["sha256"])
        signal = manifest("zone-link/gfx-signal-1.0.0.feature.zip")
        sheets = ({s["sheet"] for s in hunt["graphics_slot"] if "sheet" in s}
                  & {s["sheet"] for s in signal["graphics_slot"] if "sheet" in s})
        self.assertEqual(sheets, {"flag"})
        c = next(c for c in self.cases if c["id"] == "gfx-clash-install-sheet")
        err = c["expect"]["ok"]["frames"][-1]["error"]
        self.assertEqual((err["code"], err["stage"], err["sheet"], err["with"], err["slot"]),
                         ("slot_clash", "checking", "flag", hunt["id"], "banner"))
        self.assertNotIn("object", err)
        c = next(c for c in self.cases if c["id"] == "gfx-install-name-taken")
        owner = [f["name"] for a in c["input"]["zone"]["arenas"] if a["name"] == "duel" for f in a["owner_files"]]
        self.assertEqual(owner, [graphics_name(relay["id"])])
        self.assertEqual(c["input"]["installed"], [])
        err = c["expect"]["ok"]["frames"][-1]["error"]
        self.assertEqual((err["code"], err["stage"]), ("name_taken", "checking"))
        self.assertEqual(c["expect"]["ok"]["after"]["audit"][0]["result"], "name_taken")

    def test_entry_names(self):
        """Since 0.47.0: the twin fixtures' ids give graphics files of the same entry name (16 bytes) and different
        full names, both cases refuse with name_taken, and the twins' slots clash with nothing, so the refusal
        is the entry name's alone."""
        a = manifest("zone-link/gfx-twin-a-1.0.0.feature.zip")
        b = manifest("zone-link/gfx-twin-b-1.0.0.feature.zip")
        self.assertEqual(graphics_name(a["id"])[:16], graphics_name(b["id"])[:16])
        self.assertNotEqual(graphics_name(a["id"]), graphics_name(b["id"]))
        self.assertNotEqual(graphics_name(a["id"])[:17], graphics_name(b["id"])[:17], "only the entry name")
        hunt = manifest("zone-link/gfx-hunt-1.0.0.feature.zip")
        objects = [s.get("object") for m in (a, b, hunt) for s in m["graphics_slot"] if "object" in s]
        self.assertEqual(len(objects), len(set(objects)), "no object clash")
        c = next(c for c in self.cases if c["id"] == "gfx-entry-name-taken")
        self.assertEqual(answer(c["input"]), ("name_taken", None, {}))
        self.assertEqual(c["expect"]["ok"]["frames"][0]["error"]["code"], "name_taken")
        c = next(c for c in self.cases if c["id"] == "gfx-install-entry-name-taken")
        self.assertEqual([manifest(f["bundle_file"])["id"] for f in c["input"]["installed"]], [hunt["id"], a["id"]])
        self.assertEqual(c["input"]["request"]["args"]["id"], b["id"])
        self.assertEqual(hashlib.sha256((FIX / "zone-link/gfx-twin-b-1.0.0.feature.zip").read_bytes()).hexdigest(),
                         c["input"]["request"]["args"]["sha256"])
        err = c["expect"]["ok"]["frames"][-1]["error"]
        self.assertEqual((err["code"], err["stage"]), ("name_taken", "checking"))
        self.assertEqual(c["expect"]["ok"]["after"]["audit"][0]["result"], "name_taken")

    def test_install_and_update_over_seven_mib(self):
        """Since 0.45.0, install_feature and update_feature refuse a feature whose stock pictures (with no pick
        kept) would make duel's graphics file hold more than 7 MiB. The bundle's stock pictures really do add up
        to more, each fits its slot and the 1 MiB a graphics/ file may have, and the archive is the one named."""
        found = 0
        for c in self.cases:
            req = c["input"]["request"]
            if req["op"] not in ("install_feature", "update_feature"):
                continue
            res = c["expect"]["ok"]["frames"][-1]
            if "error" not in res or res["error"]["code"] != "file_too_large":
                continue
            found += 1
            with self.subTest(c["id"]):
                self.assertEqual((res["error"]["stage"], res["error"]["arena"]), ("checking", "duel"))
                archive = c["input"]["fetch"][req["args"]["url"]]["archive_file"]
                data = (FIX / archive).read_bytes()
                self.assertEqual(hashlib.sha256(data).hexdigest(), req["args"]["sha256"])
                slots = manifest(archive)["graphics_slot"]
                total = 0
                with zipfile.ZipFile(io.BytesIO(data)) as z:
                    for s in slots:
                        info = z.getinfo(s["stock"])
                        self.assertLessEqual(info.file_size, 1048576)
                        w, h = picture_size(s["stock"], z.read(s["stock"]))
                        self.assertTrue(w <= s["max_width"] and h <= s["max_height"])
                        total += info.file_size
                self.assertGreater(total, PICTURES_MAX)
                self.assertEqual(c["expect"]["ok"]["after"]["audit"][0]["result"], "file_too_large")
        self.assertEqual(found, 2)

    def test_removal_over_seven_mib(self):
        """Since 0.46.0, a removal is never refused with file_too_large. In the case, the removed feature's slot
        really has the object number of the lamp row's first lamp; the lamp row's stock pictures fit 7 MiB with
        that lamp left out and not with it back; and the removal succeeds, with the lamp row's file not built."""
        c = next(c for c in self.cases if c["id"] == "gfx-remove-over-limit")
        req = c["input"]["request"]
        self.assertEqual(req["op"], "remove_arena_feature")
        removed = next(f for f in c["input"]["installed"] if manifest(f["bundle_file"])["id"] == req["args"]["id"])
        lamps = next(f for f in c["input"]["installed"] if manifest(f["bundle_file"])["id"] == gen.LAMPS)
        self.assertNotIn("owner_arenas", lamps)
        objects = {s["object"] for s in manifest(removed["bundle_file"])["graphics_slot"]}
        slots = manifest(lamps["bundle_file"])["graphics_slot"]
        with zipfile.ZipFile(FIX / lamps["bundle_file"]) as z:
            sizes = {s["id"]: z.getinfo(s["stock"]).file_size for s in slots}
        clashing = [s["id"] for s in slots if s["object"] in objects]
        self.assertEqual(clashing, ["lamp1"])
        self.assertLessEqual(sum(v for k, v in sizes.items() if k not in clashing), PICTURES_MAX)
        self.assertGreater(sum(sizes.values()), PICTURES_MAX)
        self.assertIn("ok", c["expect"]["ok"]["frames"][0])
        self.assertNotIn(gen.gfx_name(gen.LAMPS), c["expect"]["ok"]["after"]["level_files"]["duel"])

    def test_hostile_pictures_are_never_decoded(self):
        """A picture whose header claims an enormous size is refused by reading the header alone."""
        c = next(c for c in self.cases if c["id"] == "gfx-huge-width")
        data = bytes.fromhex(next(iter(c["input"]["fetch"].values()))["data_hex"])
        self.assertEqual(len(data), 33)
        self.assertEqual(picture_size("graphics/beacon.png", data), (0xFFFFFFFF, 8))

    def test_zone_info_lists_the_op(self):
        seen = 0
        for f in sorted(VEC.glob("*.json")):
            for c in json.loads(f.read_text(encoding="utf-8"))["cases"]:
                inp = c["input"]
                if not isinstance(inp, dict) or inp.get("request", {}).get("op") != "zone_info":
                    continue
                ok = c["expect"].get("ok")
                frames = ok.get("frames", [ok]) if isinstance(ok, dict) else []
                for fr in frames:
                    ops = fr.get("ok", {}).get("ops") if isinstance(fr.get("ok"), dict) else None
                    if ops is None:
                        continue
                    seen += 1
                    with self.subTest(f.name, case=c["id"]):
                        i = ops.index("set_arena_feature_settings")
                        self.assertEqual(ops[i + 1], OP)
                        self.assertEqual(ops.count(OP), 1)
        self.assertGreater(seen, 10)


if __name__ == "__main__":
    unittest.main()
