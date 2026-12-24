"""zone-link's pack-signature-files.json, checked against the page's rules without the generator's model.

Each case is replayed from its own input: the installed features' bundles, the bundle the request fetches, and the
features listed after the op. The files after it are worked out file by file from zone-link's Applying, Rollback
and remove_feature, and compared with the case's `after`.
"""

import hashlib
import json
import re
import sys
import tomllib
import unittest
import zipfile
from io import BytesIO
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import gen_zone_link_pack_sig as gen  # noqa: E402
from gen_pack_signature_vectors import verify_pack_signature  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
FIX = ROOT / "conformance" / "fixtures"
PAGE = ROOT / "spec" / "zone-link.md"


def bundle(path):
    with zipfile.ZipFile(BytesIO((FIX / path).read_bytes())) as z:
        files = {n: z.read(n) for n in z.namelist()}
    pack = tomllib.loads(files["feature.toml"].decode())["pack"]
    stem = f"{pack['id']}-{pack['version']}"
    return {"id": tomllib.loads(files["feature.toml"].decode())["id"], "sig_name": f"{stem}.pack.sig",
            "archive": files[f"pack/{stem}.zip"], "sig": files.get(f"pack/{stem}.pack.sig")}


def verified(b):
    """The bundle's pack signature text when it verifies with the key it names, else None."""
    if b["sig"] is None:
        return None
    text = b["sig"].decode()
    key = re.search(r"^key ([0-9a-f]{64})$", text, re.M)
    if key is None:
        return None
    return text if verify_pack_signature(b["archive"], text, [key.group(1)])["valid"] else None


def replay(case):
    inp = case["input"]
    req = inp["request"]
    op, fid = req["op"], req["args"]["id"]
    before = inp["pack_signature_files"]
    frames = case["expect"]["ok"]["frames"]
    if "error" in frames[-1]:
        # Refused or rolled back: every file as it was, its vouchers included.
        return before
    used_after = {f"{f['pack']['id']}-{f['pack']['version']}.pack.sig"
                  for f in case["expect"]["ok"]["after"]["features"] if f.get("pack")}
    installed = {bundle(i["bundle_file"])["id"]: bundle(i["bundle_file"]) for i in inp.get("installed", [])}
    brought = None
    if op in ("install_feature", "update_feature") and req["args"].get("url") in inp.get("fetch", {}):
        brought = bundle(inp["fetch"][req["args"]["url"]]["archive_file"])
    after = {}
    names = set(before) | ({brought["sig_name"]} if brought else set())
    for name in sorted(names):
        text = before.get(name, {}).get("text")
        vouchers = set(before.get(name, {}).get("vouchers", []))
        if op == "install_arena_feature":
            pass  # nothing fetched: the file is left alone
        elif op == "remove_feature" or (op == "update_feature" and fid in installed
                                        and installed[fid]["sig_name"] == name and brought["sig_name"] != name):
            vouchers.discard(fid)  # the vouching ends; the file stays until its archive goes
        elif brought and brought["sig_name"] == name:
            vouchers.discard(fid)
            if verified(brought) is not None:
                text, vouchers = verified(brought), vouchers | {fid}
            elif not vouchers:
                text = None  # none, or one that fails: a file nobody vouches for is removed
        was_used = any(b["sig_name"] == name for b in installed.values())
        if was_used and name not in used_after:
            text = None  # the archive went, and its signature file with it
        if text is not None:
            after[name] = {"text": text, "vouchers": sorted(vouchers)}
    return after


class PackSignatureFiles(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = json.loads(gen.OUT.read_text(encoding="utf-8"))
        cls.cases = {c["id"]: c for c in cls.doc["cases"]}

    def test_replay(self):
        for case in self.doc["cases"]:
            with self.subTest(case=case["id"]):
                self.assertEqual(case["expect"]["ok"]["after"]["pack_signature_files"], replay(case))

    def test_vouchers_are_users(self):
        # A voucher is an installed feature whose pack is that archive, before the op and after it, and the file
        # it vouches for verifies against that archive.
        for case in self.doc["cases"]:
            inp = case["input"]
            before = {bundle(i["bundle_file"])["id"]: bundle(i["bundle_file"]) for i in inp.get("installed", [])}
            after_features = {f["id"]: f for f in case["expect"]["ok"]["after"]["features"]}
            for name, f in inp["pack_signature_files"].items():
                for v in f["vouchers"]:
                    with self.subTest(case=case["id"], when="before", voucher=v):
                        self.assertEqual(before[v]["sig_name"], name)
                        self.assertTrue(verify_pack_signature(before[v]["archive"], f["text"],
                                                              [f["text"].split("\n")[1][4:]])["valid"])
            for name, f in case["expect"]["ok"]["after"]["pack_signature_files"].items():
                self.assertEqual(f["vouchers"], sorted(f["vouchers"]))
                for v in f["vouchers"]:
                    with self.subTest(case=case["id"], when="after", voucher=v):
                        pack = after_features[v]["pack"]
                        self.assertEqual(f"{pack['id']}-{pack['version']}.pack.sig", name)

    def test_cases_tell_the_rules_apart(self):
        # Each rule has a case where getting it wrong changes the answer.
        c = self.cases
        operator = {"text": gen.OPERATOR, "vouchers": []}

        def files(cid, when):
            return c[cid]["input" if when == "before" else "expect"]["pack_signature_files"] if when == "before" \
                else c[cid]["expect"]["ok"]["after"]["pack_signature_files"]

        self.assertEqual(files("psf-install-replaces-operator", "before"), {gen.HUD_10: operator})
        self.assertNotEqual(files("psf-install-replaces-operator", "after")[gen.HUD_10]["text"], gen.OPERATOR)
        for cid in ("psf-install-none-removes-operator", "psf-install-bad-removes-operator",
                    "psf-update-none-removes-operator"):
            self.assertEqual(files(cid, "after"), {}, cid)
        for cid in ("psf-shared-bad-keeps", "psf-shared-none-keeps"):
            self.assertEqual(files(cid, "after"), files(cid, "before"), cid)
        self.assertEqual(files("psf-shared-valid-adds", "after")[gen.HUD_10]["vouchers"],
                         ["example.beacon-skin", "example.beacon-voice"])
        self.assertEqual(files("psf-remove-archive-stays", "after")[gen.HUD_10]["vouchers"], [])
        self.assertEqual(files("psf-remove-last", "after"), {})
        change = files("psf-update-pack-change", "after")
        self.assertEqual(change[gen.HUD_10]["vouchers"], [])
        self.assertEqual(change[gen.HUD_11]["vouchers"], ["example.beacon-skin"])
        for cid in ("psf-rollback-absent", "psf-rollback-restores"):
            self.assertEqual(files(cid, "after"), files(cid, "before"), cid)
            self.assertEqual(c[cid]["expect"]["ok"]["frames"][-1]["error"]["rolled_back"], True)
        # The rolled-back bundle carries a file that verifies, so a zone that did not put things back would differ.
        rolled = c["psf-rollback-restores"]["input"]
        self.assertIsNotNone(verified(bundle(rolled["fetch"][rolled["request"]["args"]["url"]]["archive_file"])))
        self.assertEqual(files("psf-arena-install-leaves", "after"), {gen.HUD_02: operator})
        self.assertEqual([e["archive_file"] for e in c["psf-install-bad-removes-operator"]["input"]["fetch"].values()],
                         ["zone-link/psf-voice-bad.feature.zip"])

    def test_bundles(self):
        # The fetched bundles are what the cases say: their hashes, the test key's signatures, the files they carry.
        for case in self.doc["cases"]:
            args = case["input"]["request"]["args"]
            for url, entry in case["input"].get("fetch", {}).items():
                if url == args.get("url"):
                    data = (FIX / entry["archive_file"]).read_bytes()
                    self.assertEqual(hashlib.sha256(data).hexdigest(), args["sha256"], case["id"])
        self.assertIsNone(verified(bundle("zone-link/psf-voice-bad.feature.zip")))
        self.assertIsNotNone(bundle("zone-link/psf-voice-bad.feature.zip")["sig"])
        for name in ("voice-a", "voice-b", "skin-a", "skin-1.1.0-a", "run-a"):
            self.assertIsNotNone(verified(bundle(f"zone-link/psf-{name}.feature.zip")), name)

    def test_page(self):
        page = PAGE.read_text(encoding="utf-8")
        self.assertIn("`pack_signature_files`", page)
        self.assertIn("an install\n    or update that brings none removes it", page)
        page_version = re.search(r"^version: (\d+)\.(\d+)\.(\d+)$", page, re.M).groups()
        vectors_version = self.doc["spec_version"].split(".")
        self.assertEqual(page_version[:2], tuple(vectors_version[:2]))
        self.assertGreaterEqual(tuple(map(int, page_version)), tuple(map(int, vectors_version)))


if __name__ == "__main__":
    unittest.main()
