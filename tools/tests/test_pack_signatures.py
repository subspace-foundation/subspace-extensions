"""The pack signature generator's Ed25519 and verifier, and its vectors.

    python -m unittest discover -s tools/tests -v
"""

from __future__ import annotations

import hashlib
import json
import sys
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "tools"))

import gen_pack_signature_vectors as gen  # noqa: E402

# RFC 8032 section 7.1, tests 1 to 3: secret key, public key, message, signature.
RFC8032 = [
    (
        "9d61b19deffd5a60ba844af492ec2cc44449c5697b326919703bac031cae7f60",
        "d75a980182b10ab7d54bfed3c964073a0ee172f3daa62325af021a68f707511a",
        "",
        "e5564300c360ac729086e2cc806e828a84877f1eb8e5d974d873e065224901555fb8821590a33bacc61e39701cf9b46bd25bf5f0595bbe24655141438e7a100b",
    ),
    (
        "4ccd089b28ff96da9db6c346ec114e0f5b8a319f35aba624da8cf6ed4fb8a6fb",
        "3d4017c3e843895a92b70aa74d1b7ebc9c982ccf2ec4968cc0cd55f12af4660c",
        "72",
        "92a009a9f0d4cab8720e820b5f642540a2b27b5416503f8fb3762223ebdb69da085ac1e43e15996e458f3613d0f11d8c387b2eaeb4302aeeb00d291612bb0c00",
    ),
    (
        "c5aa8df43f9f837bedb7442f31dcb7b166d38535076f094b85ce3a2e0b4458f7",
        "fc51cd8e6218a1a38da47ed00230f0580816ed13ba3303ac5deb911548908025",
        "af82",
        "6291d657deec24024827e69c3abe01a30ce548a284743a445e3680d7db5ac3ac18ff9b538d16f290ae67f760984dc6594a7c15e9716ed28dc027beceea1ec40a",
    ),
]


class Ed25519(unittest.TestCase):
    def test_rfc8032_vectors(self):
        for secret, public, msg, sig in RFC8032:
            seed, msg_b = bytes.fromhex(secret), bytes.fromhex(msg)
            self.assertEqual(gen.public_key(seed).hex(), public)
            self.assertEqual(gen.sign(seed, msg_b).hex(), sig)
            self.assertTrue(gen.verify(bytes.fromhex(public), msg_b, bytes.fromhex(sig)))

    def test_rejects_changed_message_and_large_s(self):
        secret, public, msg, sig = RFC8032[1]
        pub, sig_b = bytes.fromhex(public), bytes.fromhex(sig)
        self.assertFalse(gen.verify(pub, b"\x73", sig_b))
        s = int.from_bytes(sig_b[32:], "little")
        self.assertFalse(gen.verify(pub, bytes.fromhex(msg), sig_b[:32] + (s + gen.L).to_bytes(32, "little")))


class Verifier(unittest.TestCase):
    def setUp(self):
        self.archive = (gen.FIXTURES / gen.PACK).read_bytes()
        digest = hashlib.sha256(self.archive).digest()
        self.text = gen.signature_file(gen.KEY_A, gen.sign(gen.SEED_A, gen.pack_message(digest)))

    def test_message_is_the_pack_domain(self):
        digest = hashlib.sha256(self.archive).digest()
        self.assertEqual(gen.pack_message(digest), b"pack/1 sign\n" + digest.hex().encode() + b"\n")

    def test_order_file_then_key_then_signature(self):
        # A file that is not a pack signature is reported before its key is looked at.
        r = gen.verify_pack_signature(self.archive, self.text.replace("pack-", "Pack-"), [])
        self.assertEqual(r["code"], "bad_signature_file")
        # An untrusted key is reported before the signature is checked.
        broken = self.text[:-3] + ("0" if self.text[-3] != "0" else "1") + self.text[-2:]
        r = gen.verify_pack_signature(self.archive, broken, [gen.KEY_B.hex()])
        self.assertEqual(r["code"], "untrusted_key")
        r = gen.verify_pack_signature(self.archive, broken, [gen.KEY_A.hex()])
        self.assertEqual(r["code"], "bad_signature")

    def test_valid(self):
        r = gen.verify_pack_signature(self.archive, self.text, [gen.KEY_A.hex().upper()])
        self.assertEqual(r, {"valid": True, "key": gen.KEY_A.hex()})

    def test_test_keys_are_distinct(self):
        self.assertNotEqual(gen.KEY_A, gen.KEY_B)


class SignedEntries(unittest.TestCase):
    def test_entry_layout(self):
        p = gen._pack(3, False, 2, True)
        entry = gen._entry(p)
        self.assertEqual(len(entry), 1 + 15 + 6 + 32 + 1 + 2 + 96)
        self.assertEqual(entry[54], 0b110)  # optional, signed
        self.assertEqual(entry[-96:-64], gen.KEY_A)
        self.assertEqual(len(gen._entry(gen._pack(3, False, 2, False))), 57)

    def test_frames_fit_480(self):
        for case in json.loads(gen.EXT_OUT.read_text(encoding="utf-8"))["cases"]:
            for frame in case["input"].get("frames", []):
                self.assertLessEqual(len(frame) // 2, 480)


class BundleCases(unittest.TestCase):
    def test_pack_signature_is_not_a_bundle_signature(self):
        cases = {c["id"]: c for c in json.loads(gen.BUNDLE_OUT.read_text(encoding="utf-8"))["cases"]}
        self.assertEqual(cases["pack-signature-file"]["expect"]["ok"]["code"], "bad_signature_file")
        self.assertEqual(cases["pack-domain-signature"]["expect"]["ok"]["code"], "bad_signature")

    def test_other_bundle_cases_kept(self):
        cases = json.loads(gen.BUNDLE_OUT.read_text(encoding="utf-8"))["cases"]
        ids = [c["id"] for c in cases]
        self.assertEqual(
            ids,
            [
                "valid",
                "valid-second-key",
                "untrusted",
                "no-keys",
                "other-archive",
                "tampered",
                "s-plus-order",
                "upper-case-trusted-key",
                "upper-hex",
                "no-final-newline",
                "crlf",
                "extra-line",
                "other-format-version",
                "empty",
                "pack-signature-file",
                "pack-domain-signature",
            ],
        )


class SignedEntryCheck(unittest.TestCase):
    def setUp(self):
        self.ok = next(c for c in gen.signed_entry_cases() if c["id"] == "entry-signed")["input"]["entry"]

    def check(self, entry, archive=gen.PACK, keys=None):
        return gen.check_signed_entry(entry, archive, [gen.KEY_A.hex()] if keys is None else keys)

    def test_valid(self):
        self.assertEqual(self.check(self.ok), {"signed": True, "key": gen.KEY_A.hex()})

    def test_order(self):
        other_hash = hashlib.sha256(gen._archive(gen.OTHER_PACK)).hexdigest()
        worst = dict(self.ok, id="example.other", sha256_hex=other_hash)
        self.assertEqual(self.check(worst, keys=[])["code"], "entry_hash_mismatch")
        # The hash is checked before the archive checks: an archive that would fail them still reports the hash.
        self.assertEqual(self.check(dict(self.ok, sha256_hex=other_hash), archive=gen.SYMLINK_PACK)["code"],
                         "entry_hash_mismatch")
        # The archive checks come before Verifying.
        sym = hashlib.sha256(gen._archive(gen.SYMLINK_PACK)).hexdigest()
        self.assertEqual(self.check(dict(self.ok, sha256_hex=sym), archive=gen.SYMLINK_PACK, keys=[])["code"],
                         "symlink")
        self.assertEqual(self.check(dict(self.ok, id="example.other"), keys=[])["code"], "entry_mismatch")
        self.assertEqual(self.check(self.ok, keys=[])["code"], "untrusted_key")
        bad = dict(self.ok, signature=dict(self.ok["signature"], sig_hex="00" * 64))
        self.assertEqual(self.check(bad)["code"], "bad_signature")

    def test_archive_check_before_manifest(self):
        sym = hashlib.sha256(gen._archive(gen.SYMLINK_PACK)).hexdigest()
        r = self.check(dict(self.ok, id="example.other", sha256_hex=sym), archive=gen.SYMLINK_PACK)
        self.assertEqual((r["code"], r["where"]), ("symlink", "scripts/main.lua"))

    def test_version_compared(self):
        self.assertEqual(self.check(dict(self.ok, version="1.0.1"))["code"], "entry_mismatch")

    def test_cases_reach_every_code(self):
        codes = {c["expect"]["ok"].get("code", "signed") for c in gen.signed_entry_cases()}
        self.assertTrue({"signed", "entry_hash_mismatch", "symlink", "entry_mismatch", "untrusted_key",
                         "bad_signature"} <= codes, codes)


class UpToDate(unittest.TestCase):
    def test_files_match_the_generator(self):
        for path, doc in gen.documents().items():
            self.assertEqual(path.read_text(encoding="utf-8"), gen.render(doc), f"{path.name}: run gen_pack_signature_vectors.py")


if __name__ == "__main__":
    unittest.main()
