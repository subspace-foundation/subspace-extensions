#!/usr/bin/env python3
"""Fixtures and vectors for feature-bundle 0.13.0: the embedded pack's signature, pack/<pack_id>-<version>.pack.sig.

Writes conformance/fixtures/feature-bundle/ps-*.feature.zip and conformance/vectors/feature-bundle/pack-signature.json.
Each bundle is archive.json's pack-native bundle (a pack, no module) with a signature file added in pack/, or with
its pack/ changed. The check_feature answers are pack-native's, with the new archive's hash, or the page's layout
problem. The pack_signature answers come from pack-format's verify_pack_signature, as written out in
gen_pack_signature_vectors.py, with the key the file names as the one trusted key. The keys are that tool's
invented ones, made for these vectors only. Every name and number is invented.

    python3 tools/gen_feature_bundle_pack_sig.py [--check]
"""

from __future__ import annotations

import copy
import hashlib
import json
import sys
import zipfile
from pathlib import Path

import genargs  # noqa: E402
from gen_feature_bundle_graphics import build_zip
from gen_pack_signature_vectors import (KEY_A, KEY_B, SEED_A, SEED_B, bundle_message, pack_message, sign,
                                        signature_file, verify_pack_signature)

ROOT = Path(__file__).resolve().parents[1]
FIX = ROOT / "conformance" / "fixtures" / "feature-bundle"
VEC = ROOT / "conformance" / "vectors" / "feature-bundle"
OUT = VEC / "pack-signature.json"
SPEC_VERSION = "0.13.0"
BASE = "pack-native"
SECTION = "the-packs-signature"


def _base():
    case = next(c for c in json.loads((VEC / "archive.json").read_text(encoding="utf-8"))["cases"] if c["id"] == BASE)
    with zipfile.ZipFile(FIX / f"{BASE}.feature.zip") as z:
        files = {n: z.read(n) for n in z.namelist()}
    return case["expect"]["ok"], files


BASE_OK, BASE_FILES = _base()
PACK_PATH = BASE_OK["pack"]["path"]
PACK_ID, PACK_VERSION = BASE_OK["feature"]["pack"]["id"], BASE_OK["feature"]["pack"]["version"]
SIG_PATH = f"pack/{PACK_ID}-{PACK_VERSION}.pack.sig"
PACK = BASE_FILES[PACK_PATH]
DIGEST = hashlib.sha256(PACK).digest()
assert DIGEST.hex() == BASE_OK["feature"]["pack"]["sha256"]

GOOD_SIG = sign(SEED_A, pack_message(DIGEST))
GOOD = signature_file(KEY_A, GOOD_SIG)
BY_B = signature_file(KEY_B, sign(SEED_B, pack_message(DIGEST)))
OTHER = signature_file(KEY_A, sign(SEED_A, pack_message(hashlib.sha256(b"another pack archive").digest())))
_tampered = bytearray(GOOD_SIG)
_tampered[40] ^= 0x01
TAMPERED = signature_file(KEY_A, bytes(_tampered))
BUNDLE_SIG = f"feature-bundle-signature 1\nkey {KEY_A.hex()}\nsig {sign(SEED_A, bundle_message(DIGEST)).hex()}\n"
NO_NEWLINE = GOOD[:-1]

ZIPS: dict[str, bytes] = {}
CASES: list[dict] = []


def bundle(name, files):
    data = build_zip(files)
    ZIPS[f"ps-{name}.feature.zip"] = data
    return f"feature-bundle/ps-{name}.feature.zip", data


def with_sig(text, path=SIG_PATH):
    files = dict(BASE_FILES)
    files[path] = text
    return files


def valid(data):
    return dict(copy.deepcopy(BASE_OK), archive_sha256_hex=hashlib.sha256(data).hexdigest())


def undeclared(path):
    return {"valid": False, "code": "pack_signature_undeclared", "where": path,
            "message": f"{path} is in pack/, but it is not the signature of the bundle's pack."}


def kept(text):
    """What the zone keeps: pack-format's verify_pack_signature, with the file's own key as the one trusted key."""
    if text is None:
        return {"signature": None, "problem": None}
    key = text.split("\n")[1][4:] if text.count("\n") >= 2 and text.split("\n")[1].startswith("key ") else ""
    r = verify_pack_signature(PACK, text, [key] if key else [])
    if r["valid"]:
        return {"signature": text, "problem": None}
    code = "bad_signature_file" if r["code"] == "untrusted_key" else r["code"]
    return {"signature": None, "problem": code}


def case(cid, op, description, archive_file, expect, tags=None):
    c = {"id": cid, "description": description, "section": SECTION, "op": op,
         "input": {"archive_file": archive_file}, "expect": {"ok": expect}}
    if tags:
        c["tags"] = tags
    CASES.append(c)


def build():
    ZIPS.clear()
    CASES.clear()
    rows = [
        ("valid", "The pack's own signature, beside it in pack/.", GOOD, None),
        ("other-key", "Signed by a key other than the bundle's publisher's: the zone keeps it, since which signers "
         "to trust is the client's choice.", BY_B, None),
        ("tampered", "A signature that does not verify over the pack's hash: kept as none, and the bundle is still "
         "valid.", TAMPERED, ["negative", "security"]),
        ("other-archive", "A signature made for another archive: bad_signature, kept as none.", OTHER,
         ["negative", "security"]),
        ("bundle-signature", "A bundle signature in the pack signature's place is not a pack signature: "
         "bad_signature_file.", BUNDLE_SIG, ["negative", "security"]),
        ("malformed", "A file without its last line feed is not a signature file: bad_signature_file.", NO_NEWLINE,
         ["negative"]),
    ]
    file, data = bundle("absent", dict(BASE_FILES))
    case("absent-check", "check_feature", "A bundle whose pack has no signature file is valid, as before 0.13.0.",
         file, valid(data))
    case("absent", "pack_signature", "Without a signature file the pack is unsigned: no signature, no problem.",
         file, kept(None))
    for cid, desc, text, tags in rows:
        file, data = bundle(cid, with_sig(text))
        case(f"{cid}-check", "check_feature", f"{desc} check_feature does not read the signature file: the bundle "
             "is valid.", file, valid(data), tags)
        case(cid, "pack_signature", desc, file, kept(text), tags)
    wrong = f"pack/{PACK_ID}-9.9.9.pack.sig"
    file, _ = bundle("wrong-version", with_sig(GOOD, wrong))
    case("wrong-version", "check_feature", "A signature file named for another version of the pack: "
         "pack_signature_undeclared.", file, undeclared(wrong), ["negative"])
    other_id = "pack/example.other-0.2.0.pack.sig"
    file, _ = bundle("wrong-id", with_sig(GOOD, other_id))
    case("wrong-id", "check_feature", "A signature file named for another pack: pack_signature_undeclared.", file,
         undeclared(other_id), ["negative"])
    both = with_sig(GOOD)
    both[f"pack/{PACK_ID}-9.9.9.pack.sig"] = GOOD
    file, _ = bundle("second", both)
    case("second", "check_feature", "Beside its own, a second signature file is pack_signature_undeclared.", file,
         undeclared(f"pack/{PACK_ID}-9.9.9.pack.sig"), ["negative"])
    notes = "pack/notes.sig"
    file, _ = bundle("file-type", with_sig(GOOD, notes))
    case("file-type", "check_feature", "In pack/ a .sig file is allowed only as a .pack.sig: anything else is "
         "file_type.", file, {"valid": False, "code": "file_type", "where": notes,
                              "message": f"{notes} has a file type bundles may not contain there."}, ["negative"])
    with zipfile.ZipFile(FIX / "module-only.feature.zip") as z:
        no_pack = {n: z.read(n) for n in z.namelist()}
    no_pack[SIG_PATH] = GOOD
    file, _ = bundle("no-pack", no_pack)
    case("no-pack", "check_feature", "A bundle with no pack has no pack signature: a signature file in pack/ is "
         "pack_signature_undeclared.", file, undeclared(SIG_PATH), ["negative"])
    return CASES, ZIPS


def document():
    cases, _ = build()
    return {"$schema": "../../schema/vectors.schema.json", "spec": "feature-bundle", "spec_version": SPEC_VERSION,
            "description": "The embedded pack's signature (0.13.0): pack/<pack_id>-<version>.pack.sig, its layout "
                           "check, and what a zone keeps.",
            "cases": cases}


def outputs() -> dict[Path, str | bytes]:
    doc = document()
    out: dict[Path, str | bytes] = {FIX / n: b for n, b in sorted(ZIPS.items())}
    out[OUT] = json.dumps(doc, indent=2, ensure_ascii=False) + "\n"
    return out


if __name__ == "__main__":
    sys.exit(genargs.run(outputs, "gen_feature_bundle_pack_sig.py"))
