"""feature-bundle 0.13.0's pack signature vectors are up to date and agree with the page.

    python -m unittest discover -s tools/tests -v
"""

import hashlib
import json
import re
import sys
import unittest
import zipfile
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "tools"))

import gen_feature_bundle_pack_sig as gen  # noqa: E402
import gen_pack_signature_vectors as sig  # noqa: E402

FIX = REPO / "conformance" / "fixtures"
SIG_RE = re.compile(r"pack-signature 1\nkey ([0-9a-f]{64})\nsig ([0-9a-f]{128})\n")


def zip_files(case):
    with zipfile.ZipFile(FIX / case["input"]["archive_file"]) as z:
        return {n: z.read(n) for n in z.namelist()}


class PackSignature(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cases = {c["id"]: c for c in gen.document()["cases"]}

    def test_up_to_date(self):
        for path, data in gen.outputs().items():
            want = data.encode("utf-8") if isinstance(data, str) else data
            self.assertEqual(path.read_bytes(), want,
                             f"{path.name} is out of date: run python3 tools/gen_feature_bundle_pack_sig.py")

    def test_kept_signature_is_checked_on_its_own(self):
        # Independently of the generator: a kept file parses, names a key, and verifies over the pack's own hash
        # with that key; anything else is kept as none with the page's code.
        for c in self.cases.values():
            if c["op"] != "pack_signature":
                continue
            files = zip_files(c)
            pack = files[gen.PACK_PATH]
            raw = files.get(gen.SIG_PATH)
            ok = c["expect"]["ok"]
            if raw is None:
                self.assertEqual(ok, {"signature": None, "problem": None}, c["id"])
                continue
            try:
                text = raw.decode("utf-8")
            except UnicodeDecodeError:
                self.assertEqual(ok, {"signature": None, "problem": "bad_signature_file"}, c["id"])
                continue
            m = SIG_RE.fullmatch(text) if len(raw) <= 512 else None
            if m is None:
                self.assertEqual(ok, {"signature": None, "problem": "bad_signature_file"}, c["id"])
                continue
            good = sig.verify(bytes.fromhex(m.group(1)), sig.pack_message(hashlib.sha256(pack).digest()),
                              bytes.fromhex(m.group(2)))
            self.assertEqual(ok, {"signature": text, "problem": None} if good
                             else {"signature": None, "problem": "bad_signature"}, c["id"])

    def test_kept_regardless_of_signer(self):
        # The zone does not judge trust: a pack signed by another key than the publisher's is kept.
        self.assertIn(sig.KEY_B.hex(), self.cases["other-key"]["expect"]["ok"]["signature"])
        self.assertIn(sig.KEY_A.hex(), self.cases["valid"]["expect"]["ok"]["signature"])

    def test_bad_signature_never_makes_a_bundle_invalid(self):
        base = gen.BASE_OK
        for cid in ("absent", "valid", "other-key", "tampered", "other-archive", "bundle-signature", "malformed",
                    "oversize", "not-utf8"):
            c = self.cases[f"{cid}-check"]
            ok = c["expect"]["ok"]
            self.assertTrue(ok["valid"], cid)
            data = (FIX / c["input"]["archive_file"]).read_bytes()
            self.assertEqual(ok["archive_sha256_hex"], hashlib.sha256(data).hexdigest(), cid)
            self.assertEqual({k: v for k, v in ok.items() if k != "archive_sha256_hex"},
                             {k: v for k, v in base.items() if k != "archive_sha256_hex"}, cid)
            self.assertEqual(c["input"], self.cases[cid]["input"], cid)

    def test_step_order_is_the_pages(self):
        # The generator's step 10 order is read out of the page, so the answers it derives cannot drift from it.
        page = (REPO / "spec" / "feature-bundle.md").read_text(encoding="utf-8")
        step = re.search(r"\n10\. The layout against the manifest:(.*?)\n11\. ", page, re.S).group(1)
        while re.search(r"\([^()]*\)", step):  # parenthesised notes name codes too, but are not the order
            step = re.sub(r"\([^()]*\)", "", step)
        codes = [c for c in re.findall(r"`([a-z_]+)`", step)]
        self.assertEqual(codes, gen.LAYOUT_ORDER)

    def test_sig_never_counts_as_a_pack(self):
        # A .pack.sig is never pack_undeclared's file, and never makes a pack missing or undeclared.
        for c in self.cases.values():
            ok = c["expect"]["ok"]
            if c["op"] == "check_feature" and not ok["valid"]:
                if ok["code"] in ("pack_undeclared", "pack_missing"):
                    self.assertFalse(ok["where"].endswith(".pack.sig"), c["id"])
        self.assertEqual(self.cases["order-pack"]["expect"]["ok"]["code"], "pack_undeclared")
        self.assertEqual(self.cases["order-pack"]["expect"]["ok"]["where"], "pack/example.other-0.2.0.zip")
        self.assertEqual(self.cases["order-graphics"]["expect"]["ok"]["code"], "graphics_undeclared")
        self.assertEqual(self.cases["no-pack"]["expect"]["ok"]["code"], "pack_signature_undeclared")

    def test_undeclared(self):
        for cid in ("wrong-version", "wrong-id", "second", "no-pack"):
            ok = self.cases[cid]["expect"]["ok"]
            self.assertEqual(ok["code"], "pack_signature_undeclared", cid)
            self.assertIn(ok["where"], zip_files(self.cases[cid]), cid)
            self.assertTrue(ok["where"].startswith("pack/") and ok["where"].endswith(".pack.sig"), cid)
            self.assertNotEqual(ok["where"], gen.SIG_PATH if cid != "no-pack" else None, cid)
            self.assertEqual(ok["message"],
                             f"{ok['where']} is in pack/, but it is not the signature of the bundle's pack.")
        # In a bundle with no pack even the pack's own name is undeclared.
        self.assertNotIn(gen.PACK_PATH, zip_files(self.cases["no-pack"]))
        self.assertEqual(self.cases["file-type"]["expect"]["ok"]["code"], "file_type")

    def test_page(self):
        page = (REPO / "spec" / "feature-bundle.md").read_text(encoding="utf-8")
        self.assertIn("pack_signature]", page.split("\n---", 1)[0])
        self.assertIn("### The pack's signature", page)
        self.assertIn("| `pack_signature_undeclared` | `{p}` | {p} is in pack/, but it is not the signature of the "
                      "bundle's pack. |", page)
        # A patch changes wording only, never the vectors: the page's major.minor is the vectors', and the page is
        # at or above them.
        page_version = re.search(r"^version: (\d+)\.(\d+)\.(\d+)$", page, re.M).groups()
        vectors_version = gen.SPEC_VERSION.split(".")
        self.assertEqual(page_version[:2], tuple(vectors_version[:2]))
        self.assertGreaterEqual(tuple(map(int, page_version)), tuple(map(int, vectors_version)))


if __name__ == "__main__":
    unittest.main()
