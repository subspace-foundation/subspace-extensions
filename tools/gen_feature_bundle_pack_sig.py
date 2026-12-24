#!/usr/bin/env python3
"""Fixtures and vectors for feature-bundle 0.13.0: the embedded pack's signature, pack/<pack_id>-<version>.pack.sig.

Writes conformance/fixtures/feature-bundle/ps-*.feature.zip and conformance/vectors/feature-bundle/pack-signature.json.
Each bundle is archive.json's pack-native bundle (a pack, no module) with a signature file added in pack/, or with
its pack/ changed. A check_feature answer is pack-native's, with the new archive's hash, unless the model below of
the page's Checking steps 4 and 10, in the page's order, finds a problem: then it is the first. The pack_signature answers come from pack-format's verify_pack_signature, as written out in
gen_pack_signature_vectors.py, with the key the file names as the one trusted key. The keys are that tool's
invented ones, made for these vectors only. Every name and number is invented.

    python3 tools/gen_feature_bundle_pack_sig.py [--check]
"""

from __future__ import annotations

import copy
import hashlib
import json
import sys
import tomllib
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


# Checking step 10's codes, in the page's order. tools/tests/test_feature_bundle_pack_sig.py reads the same list
# out of the page, so the two cannot drift apart.
LAYOUT_ORDER = ["module_missing", "module_undeclared", "pack_missing", "pack_undeclared", "no_server_half",
                "npc_files_undeclared", "arena_in_npc_pack", "graphics_missing", "graphics_undeclared",
                "pack_signature_undeclared"]
MESSAGES = {
    "pack_undeclared": "{p} is in pack/, but feature.toml does not name it as the bundle's pack.",
    "graphics_undeclared": "{p} is in graphics/, but no graphics slot names it.",
    "pack_signature_undeclared": "{p} is in pack/, but it is not the signature of the bundle's pack.",
}


def problem(code, path):
    if code == "file_type":
        return {"valid": False, "code": code, "where": path,
                "message": f"{path} has a file type bundles may not contain there."}
    return {"valid": False, "code": code, "where": path, "message": MESSAGES[code].format(p=path)}


def check(data):
    """check_feature for these bundles: step 4's file types in pack/, then step 10 in LAYOUT_ORDER. Only the parts
    these bundles can reach are modelled; one they reach that is not is an error here, never a guess."""
    with zipfile.ZipFile(__import__("io").BytesIO(data)) as z:
        names = z.namelist()
        manifest = tomllib.loads(z.read("feature.toml").decode("utf-8"))
    for n in names:
        if n.startswith("pack/") and not (n.endswith(".zip") or n.endswith(".pack.sig")):
            return problem("file_type", n)
    assert not manifest.get("graphics_slot") and not any(n.startswith(("arena/", "server/npcs/")) for n in names)
    module, pack = manifest.get("module"), manifest.get("pack")
    has_server = any(n.startswith("server/") for n in names)
    assert bool(module) == has_server, "module_missing and module_undeclared are not modelled"
    assert module or pack, "no_server_half is not modelled"
    pack_path = f"pack/{pack['id']}-{pack['version']}.zip" if pack else None
    sig_path = f"pack/{pack['id']}-{pack['version']}.pack.sig" if pack else None
    archives = [n for n in names if n.startswith("pack/") and not n.endswith(".pack.sig")]
    found = {
        "pack_missing": [pack_path] if pack and pack_path not in names else [],
        # A .pack.sig never counts for pack_missing or pack_undeclared (0.13.0).
        "pack_undeclared": [n for n in archives if n != pack_path],
        "graphics_undeclared": [n for n in names if n.startswith("graphics/")],
        "pack_signature_undeclared": [n for n in names if n.endswith(".pack.sig") and n.startswith("pack/")
                                      and n != sig_path],
    }
    assert not found["pack_missing"], "pack_missing is not modelled"
    for code in LAYOUT_ORDER:
        if found.get(code):
            return problem(code, found[code][0])
    return None


def kept(raw):
    """What the zone keeps: pack-format's verify_pack_signature, with the file's own key as the one trusted key."""
    if raw is None:
        return {"signature": None, "problem": None}
    try:
        text = raw.decode("utf-8") if isinstance(raw, bytes) else raw
    except UnicodeDecodeError:
        return {"signature": None, "problem": "bad_signature_file"}
    lines = text.split("\n")
    key = lines[1][4:] if len(lines) > 2 and lines[1].startswith("key ") else ""
    r = verify_pack_signature(PACK, text, [key] if key else [])
    if r["valid"]:
        return {"signature": text, "problem": None}
    # The trusted key is the file's own, so a file that parses always names a trusted key.
    assert r["code"] != "untrusted_key"
    return {"signature": None, "problem": r["code"]}


def answer(data):
    return check(data) or valid(data)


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
        ("oversize", "A file over 512 bytes is not a signature file: bad_signature_file.", GOOD + "#" * 400,
         ["negative", "security"]),
        ("not-utf8", "A file that is not UTF-8 is not a signature file: bad_signature_file.",
         GOOD.encode() + b"\xff\xfe", ["negative"]),
    ]
    file, data = bundle("absent", dict(BASE_FILES))
    case("absent-check", "check_feature", "A bundle whose pack has no signature file is valid, as before 0.13.0.",
         file, answer(data))
    case("absent", "pack_signature", "Without a signature file the pack is unsigned: no signature, no problem.",
         file, kept(None))
    for cid, desc, text, tags in rows:
        file, data = bundle(cid, with_sig(text))
        case(f"{cid}-check", "check_feature", f"{desc} check_feature does not read the signature file: the bundle "
             "is valid.", file, answer(data), tags)
        case(cid, "pack_signature", desc, file, kept(text), tags)
    wrong = f"pack/{PACK_ID}-9.9.9.pack.sig"
    with zipfile.ZipFile(FIX / "module-only.feature.zip") as z:
        no_pack = {n: z.read(n) for n in z.namelist()}
    no_pack[SIG_PATH] = GOOD
    with zipfile.ZipFile(FIX / "gs-archive-undeclared.feature.zip") as z:
        spare = z.read("graphics/spare.png")
    second = with_sig(GOOD)
    second[wrong] = GOOD
    after_graphics = with_sig(GOOD, wrong)
    after_graphics["graphics/spare.png"] = spare
    after_pack = with_sig(GOOD, wrong)
    after_pack["pack/example.other-0.2.0.zip"] = PACK
    layout_rows = [
        ("wrong-version", "A signature file named for another version of the pack: pack_signature_undeclared, not "
         "pack_undeclared, since a .pack.sig never counts as a pack.", with_sig(GOOD, wrong)),
        ("wrong-id", "A signature file named for another pack: pack_signature_undeclared.",
         with_sig(GOOD, "pack/example.other-0.2.0.pack.sig")),
        ("second", "Beside its own, a second signature file is pack_signature_undeclared.", second),
        ("file-type", "In pack/ a .sig file is allowed only as a .pack.sig: anything else is file_type, at step 4.",
         with_sig(GOOD, "pack/notes.sig")),
        ("no-pack", "A bundle with no pack has no pack signature: a signature file in pack/ is "
         "pack_signature_undeclared, not pack_undeclared, since a .pack.sig never counts as a pack.", no_pack),
        ("order-graphics", "pack_signature_undeclared comes after graphics_undeclared in step 10: a bundle with both "
         "is graphics_undeclared.", after_graphics),
        ("order-pack", "pack_undeclared comes before pack_signature_undeclared, and names the archive, never the "
         ".pack.sig.", after_pack),
    ]
    for cid, desc, files in layout_rows:
        file, data = bundle(cid, files)
        ans = answer(data)
        assert not ans["valid"], cid
        case(cid, "check_feature", desc, file, ans, ["negative"])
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
