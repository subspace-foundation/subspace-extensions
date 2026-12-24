#!/usr/bin/env python3
"""Write the pack signature vectors.

    python3 tools/gen_pack_signature_vectors.py [--check]

Writes conformance/vectors/pack-format/signature.json (verify_pack_signature),
conformance/vectors/pack-format/signed-entry.json (check_signed_entry, whose
archive checks are taken from archive.json's validate_archive cases)
and conformance/vectors/extension-packet/pack-signatures.json (signed pack
entries: decode, encode, check_ack, assemble_pack_list), and keeps the two
cases in conformance/vectors/feature-bundle/signature.json that check a pack
signature fails as a bundle signature (the file's other cases are left as
they are).

Each case's input is written here by hand; its expected result is what the
reference code below gives. The keys are made for these vectors only, from the
invented seeds below, and sign nothing else. Ed25519 is RFC 8032's, written out
so that the tool needs nothing beyond the standard library;
tests/test_pack_signatures.py checks it against the RFC's own test vectors and
checks that both files are up to date.
"""

from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path
import sys
import genargs  # noqa: E402

REPO = Path(__file__).resolve().parents[1]
FIXTURES = REPO / "conformance" / "fixtures"
PACK_OUT = REPO / "conformance" / "vectors" / "pack-format" / "signature.json"
SIGNED_ENTRY_OUT = REPO / "conformance" / "vectors" / "pack-format" / "signed-entry.json"
EXT_OUT = REPO / "conformance" / "vectors" / "extension-packet" / "pack-signatures.json"
BUNDLE_OUT = REPO / "conformance" / "vectors" / "feature-bundle" / "signature.json"
BUNDLE_SPEC_VERSION = "0.12.3"
PACK_SPEC_VERSION = "0.15.0"
SIGNED_ENTRY_SPEC_VERSION = "0.16.0"
EXT_SPEC_VERSION = "0.17.0"

# ---------------------------------------------------------------- Ed25519

P = 2**255 - 19
L = 2**252 + 27742317777372353535851937790883648493
D = -121665 * pow(121666, P - 2, P) % P
SQRT_M1 = pow(2, (P - 1) // 4, P)


def _sha512(data: bytes) -> bytes:
    return hashlib.sha512(data).digest()


def _add(a, b):
    """Adds two points in extended coordinates (RFC 8032 section 5.1.4)."""
    x1, y1, z1, t1 = a
    x2, y2, z2, t2 = b
    aa = (y1 - x1) * (y2 - x2) % P
    bb = (y1 + x1) * (y2 + x2) % P
    cc = 2 * t1 * t2 * D % P
    dd = 2 * z1 * z2 % P
    e, f, g, h = bb - aa, dd - cc, dd + cc, bb + aa
    return (e * f % P, g * h % P, f * g % P, e * h % P)


def _mul(s: int, q):
    r = (0, 1, 1, 0)
    while s > 0:
        if s & 1:
            r = _add(r, q)
        q = _add(q, q)
        s >>= 1
    return r


def _equal(a, b) -> bool:
    x1, y1, z1, _ = a
    x2, y2, z2, _ = b
    return (x1 * z2 - x2 * z1) % P == 0 and (y1 * z2 - y2 * z1) % P == 0


def _recover_x(y: int, sign: int) -> int | None:
    if y >= P:
        return None
    x2 = (y * y - 1) * pow(D * y * y + 1, P - 2, P) % P
    if x2 == 0:
        return None if sign else 0
    x = pow(x2, (P + 3) // 8, P)
    if (x * x - x2) % P != 0:
        x = x * SQRT_M1 % P
    if (x * x - x2) % P != 0:
        return None
    if (x & 1) != sign:
        x = P - x
    return x


_GY = 4 * pow(5, P - 2, P) % P
_GX = _recover_x(_GY, 0)
G = (_GX, _GY, 1, _GX * _GY % P)


def _compress(q) -> bytes:
    x, y, z, _ = q
    zi = pow(z, P - 2, P)
    x, y = x * zi % P, y * zi % P
    return int.to_bytes(y | ((x & 1) << 255), 32, "little")


def _decompress(b: bytes):
    if len(b) != 32:
        return None
    y = int.from_bytes(b, "little")
    sign = y >> 255
    y &= (1 << 255) - 1
    x = _recover_x(y, sign)
    if x is None:
        return None
    return (x, y, 1, x * y % P)


def _expand(seed: bytes) -> tuple[int, bytes]:
    h = _sha512(seed)
    a = int.from_bytes(h[:32], "little")
    a &= (1 << 254) - 8
    a |= 1 << 254
    return a, h[32:]


def public_key(seed: bytes) -> bytes:
    a, _ = _expand(seed)
    return _compress(_mul(a, G))


def sign(seed: bytes, msg: bytes) -> bytes:
    a, prefix = _expand(seed)
    pub = _compress(_mul(a, G))
    r = int.from_bytes(_sha512(prefix + msg), "little") % L
    big_r = _compress(_mul(r, G))
    k = int.from_bytes(_sha512(big_r + pub + msg), "little") % L
    s = (r + k * a) % L
    return big_r + int.to_bytes(s, 32, "little")


def verify(pub: bytes, msg: bytes, sig: bytes) -> bool:
    """RFC 8032 section 5.1.7 with S below L, without the cofactor."""
    if len(sig) != 64:
        return False
    a = _decompress(pub)
    r = _decompress(sig[:32])
    if a is None or r is None:
        return False
    s = int.from_bytes(sig[32:], "little")
    if s >= L:
        return False
    k = int.from_bytes(_sha512(sig[:32] + pub + msg), "little") % L
    return _equal(_mul(s, G), _add(r, _mul(k, a)))


# ------------------------------------------------------- pack signatures

FILE_RE = re.compile(r"pack-signature 1\nkey ([0-9a-f]{64})\nsig ([0-9a-f]{128})\n")
MESSAGES = {
    "bad_signature_file": "The signature file is not a pack signature.",
    "untrusted_key": "The pack is signed with a key that is not trusted here.",
    "bad_signature": "The signature does not match the pack.",
}


def pack_message(archive_sha256: bytes) -> bytes:
    return b"pack/1 sign\n" + archive_sha256.hex().encode() + b"\n"


def bundle_message(archive_sha256: bytes) -> bytes:
    return b"feature-bundle/1 sign\n" + archive_sha256.hex().encode() + b"\n"


def signature_file(pub: bytes, sig: bytes) -> str:
    return f"pack-signature 1\nkey {pub.hex()}\nsig {sig.hex()}\n"


def verify_pack_signature(archive: bytes, text: str, keys: list[str]) -> dict:
    """The page's verify_pack_signature, in its order."""

    def invalid(code: str) -> dict:
        return {"valid": False, "code": code, "where": None, "message": MESSAGES[code]}

    m = FILE_RE.fullmatch(text)
    if len(text.encode()) > 512 or m is None:
        return invalid("bad_signature_file")
    pub = bytes.fromhex(m.group(1))
    if pub not in [bytes.fromhex(k) for k in keys]:
        return invalid("untrusted_key")
    digest = hashlib.sha256(archive).digest()
    if not verify(pub, pack_message(digest), bytes.fromhex(m.group(2))):
        return invalid("bad_signature")
    return {"valid": True, "key": pub.hex()}


# Invented seeds, for these vectors only.
SEED_A = hashlib.sha256(b"subspace-extensions pack signature vectors: key A").digest()
SEED_B = hashlib.sha256(b"subspace-extensions pack signature vectors: key B").digest()
KEY_A = public_key(SEED_A)
KEY_B = public_key(SEED_B)

PACK = "pack-format/explicit-entry.zip"
OTHER_PACK = "pack-format/asset-only.zip"


def _archive(name: str) -> bytes:
    return (FIXTURES / name).read_bytes()


def pack_cases() -> list[dict]:
    archive = _archive(PACK)
    digest = hashlib.sha256(archive).digest()
    good_sig = sign(SEED_A, pack_message(digest))
    good = signature_file(KEY_A, good_sig)
    by_b = signature_file(KEY_B, sign(SEED_B, pack_message(digest)))
    other_digest = hashlib.sha256(_archive(OTHER_PACK)).digest()
    other = signature_file(KEY_A, sign(SEED_A, pack_message(other_digest)))
    tampered_sig = bytearray(good_sig)
    tampered_sig[40] ^= 0x01
    tampered = signature_file(KEY_A, bytes(tampered_sig))
    s = int.from_bytes(good_sig[32:], "little")
    s_plus_l = signature_file(KEY_A, good_sig[:32] + int.to_bytes(s + L, 32, "little"))
    bundle_sig = sign(SEED_A, bundle_message(digest))
    bundle_reused = signature_file(KEY_A, bundle_sig)
    bundle_file = f"feature-bundle-signature 1\nkey {KEY_A.hex()}\nsig {bundle_sig.hex()}\n"
    a, b = KEY_A.hex(), KEY_B.hex()

    rows = [
        ("valid", "Signed by a trusted key.", "verifying", PACK, good, [a], []),
        ("valid-second-key", "The signing key is one of several trusted.", "verifying",
         PACK, good, [b, a], []),
        ("upper-case-trusted-key", "A trusted key written in upper case is the same key.",
         "verifying", PACK, good, [a.upper()], []),
        ("untrusted", "Signed by a key that is not trusted.", "verifying", PACK, by_b, [a],
         ["negative", "security"]),
        ("no-keys", "A checker that trusts no key trusts no pack.", "verifying", PACK, good, [],
         ["negative", "security"]),
        ("other-archive", "A valid signature, for another pack.", "verifying", PACK, other, [a],
         ["negative", "security"]),
        ("tampered-signature", "One bit of the signature changed.", "verifying", PACK,
         tampered, [a], ["negative", "security"]),
        ("tampered-archive", "The signature of the pack above, checked against another archive.",
         "verifying", OTHER_PACK, good, [a], ["negative", "security"]),
        ("s-plus-order",
         "S + L: the equation still holds, but S must be less than the group order.",
         "verifying", PACK, s_plus_l, [a], ["negative", "security"]),
        ("bundle-signature-reused",
         "The key's feature bundle signature over the same hash is not a pack signature.",
         "what-is-signed", PACK, bundle_reused, [a], ["negative", "security"]),
        ("bundle-signature-file", "A feature bundle signature file.", "signature-file", PACK,
         bundle_file, [a], ["negative"]),
        ("upper-hex", "Hex in capitals.", "signature-file", PACK,
         f"pack-signature 1\nkey {a.upper()}\nsig {good_sig.hex().upper()}\n", [a], ["negative"]),
        ("no-final-newline", "The last line has no line feed.", "signature-file", PACK,
         good[:-1], [a], ["negative"]),
        ("crlf", "Lines ending in CR LF.", "signature-file", PACK, good.replace("\n", "\r\n"),
         [a], ["negative"]),
        ("extra-line", "A comment after the signature.", "signature-file", PACK,
         good + "# signed for the vectors\n", [a], ["negative"]),
        ("other-format-version", "A format version this page does not define.",
         "signature-file", PACK, good.replace("pack-signature 1", "pack-signature 2"), [a],
         ["negative"]),
        ("empty", "An empty file.", "signature-file", PACK, "", [a], ["negative"]),
    ]
    cases = []
    for cid, desc, section, archive_file, text, keys, tags in rows:
        result = verify_pack_signature(_archive(archive_file), text, keys)
        case = {
            "id": cid,
            "description": desc,
            "section": section,
            "op": "verify_pack_signature",
            "input": {"archive_file": archive_file, "signature": text, "keys": keys},
            "expect": {"ok": result},
        }
        if tags:
            case["tags"] = tags
        cases.append(case)
    return cases


# ------------------------------------------------ checking a signed entry

ARCHIVE_VECTORS = REPO / "conformance" / "vectors" / "pack-format" / "archive.json"
ENTRY_MESSAGES = {
    "entry_hash_mismatch": "The archive is not the one the entry names.",
    "entry_mismatch": "The archive's manifest names another pack or version than the entry.",
}


def archive_check(name: str) -> dict:
    """The archive checks' result for a fixture: archive.json's validate_archive case for it, with no options."""
    doc = json.loads(ARCHIVE_VECTORS.read_text(encoding="utf-8"))
    for c in doc["cases"]:
        if c["op"] == "validate_archive" and c["input"] == {"archive_file": name}:
            return c["expect"]["ok"]
    raise KeyError(f"no validate_archive case for {name}")


def check_signed_entry(entry: dict, archive_file: str, keys: list[str]) -> dict:
    """The page's check_signed_entry, in the order of Checking a signed entry."""

    def invalid(code: str, where: str | None = None, message: str | None = None) -> dict:
        text = message or ENTRY_MESSAGES.get(code) or MESSAGES[code]
        return {"signed": False, "code": code, "where": where, "message": text}

    archive = _archive(archive_file)
    if hashlib.sha256(archive).digest() != bytes.fromhex(entry["sha256_hex"]):
        return invalid("entry_hash_mismatch")
    checked = archive_check(archive_file)
    if not checked["valid"]:
        return invalid(checked["code"], checked["where"], checked["message"])
    manifest = checked["manifest"]
    if manifest["pack_id"] != entry["id"] or manifest["version"] != entry["version"]:
        return invalid("entry_mismatch")
    sig = entry["signature"]
    text = signature_file(bytes.fromhex(sig["key_hex"]), bytes.fromhex(sig["sig_hex"]))
    result = verify_pack_signature(archive, text, keys)
    if not result["valid"]:
        return invalid(result["code"])
    return {"signed": True, "key": result["key"]}


SYMLINK_PACK = "pack-format/symlink.zip"


def signed_entry_cases() -> list[dict]:
    def entry(archive_file: str, seed: bytes, pack_id: str = "example.voice-menu", version: str = "1.0.0",
              sha_of: str | None = None, signed_over: str | None = None) -> dict:
        digest = hashlib.sha256(_archive(sha_of or archive_file)).digest()
        signed = hashlib.sha256(_archive(signed_over or archive_file)).digest()
        return {"id": pack_id, "version": version, "sha256_hex": digest.hex(),
                "signature": {"key_hex": public_key(seed).hex(), "sig_hex": sign(seed, pack_message(signed)).hex()}}

    a, b = KEY_A.hex(), KEY_B.hex()
    sec, neg, both = "checking-a-signed-entry", ["negative"], ["negative", "security"]
    rows = [
        ("entry-signed", "The entry matches its archive and the signature verifies for a trusted key: signed.",
         entry(PACK, SEED_A), PACK, [a], []),
        ("entry-signed-upper-key", "A trusted key written in upper case is the same key.",
         entry(PACK, SEED_A), PACK, [a.upper()], []),
        ("entry-other-id", "A correctly signed archive listed under another pack's id: not signed.",
         entry(PACK, SEED_A, pack_id="example.other"), PACK, [a], both),
        ("entry-other-version", "The same archive listed under another version: not signed.",
         entry(PACK, SEED_A, version="1.0.1"), PACK, [a], both),
        ("entry-hash-not-archive", "The entry names another archive's hash than the bytes the client holds.",
         entry(PACK, SEED_A, sha_of=OTHER_PACK, signed_over=OTHER_PACK), PACK, [a], both),
        ("entry-archive-fails", "The archive matches the entry's hash and is signed, but fails the archive checks: "
         "their own problem is reported.", entry(SYMLINK_PACK, SEED_A), SYMLINK_PACK, [a], neg),
        ("entry-untrusted", "The archive and entry match, but the signing key is not trusted.",
         entry(PACK, SEED_B), PACK, [a], both),
        ("entry-no-keys", "A client that trusts no key treats no pack as signed.",
         entry(PACK, SEED_A), PACK, [], both),
        ("entry-bad-signature", "The entry's signature is the trusted key's, but over another archive's hash.",
         entry(PACK, SEED_A, signed_over=OTHER_PACK), PACK, [a], both),
        ("entry-hash-before-id", "Order: an entry with another archive's hash and another id reports the hash.",
         entry(PACK, SEED_A, pack_id="example.other", sha_of=OTHER_PACK), PACK, [a], neg),
        ("entry-hash-before-archive", "Order: an archive that would fail the archive checks, named by an entry "
         "with another archive's hash, reports the hash: the hash is checked first.",
         entry(SYMLINK_PACK, SEED_A, sha_of=OTHER_PACK), SYMLINK_PACK, [a], neg),
        ("entry-archive-before-key", "Order: an archive that fails the archive checks, signed by an untrusted key, "
         "reports the archive check: Verifying comes last.", entry(SYMLINK_PACK, SEED_B), SYMLINK_PACK, [a], neg),
        ("entry-archive-before-id", "Order: an archive that fails the archive checks, listed under another id, "
         "reports the archive check.", entry(SYMLINK_PACK, SEED_A, pack_id="example.other"), SYMLINK_PACK, [a], neg),
        ("entry-id-before-key", "Order: another id and an untrusted key report the id: the manifest is checked "
         "before the signature.", entry(PACK, SEED_B, pack_id="example.other"), PACK, [a], neg),
        ("entry-second-key", "The signing key is one of several trusted.", entry(PACK, SEED_B), PACK, [a, b], []),
    ]
    cases = []
    for cid, desc, ent, archive_file, keys, tags in rows:
        case = {
            "id": cid,
            "description": desc,
            "section": sec,
            "op": "check_signed_entry",
            "input": {"entry": ent, "archive_file": archive_file, "keys": keys},
            "expect": {"ok": check_signed_entry(ent, archive_file, keys)},
        }
        if tags:
            case["tags"] = tags
        cases.append(case)
    return cases


# --------------------------------------------------- signed pack entries


def _ver(v: str) -> bytes:
    return b"".join(int(x).to_bytes(2, "little") for x in v.split("."))


def _entry(p: dict) -> bytes:
    ident = p["id"].encode()
    flags = 1 if p["required"] else 2
    sig = p.get("signature")
    if sig:
        flags |= 4
    out = bytes([len(ident)]) + ident + _ver(p["version"]) + bytes.fromhex(p["sha256_hex"])
    out += bytes([flags]) + p["pack_idx"].to_bytes(2, "little")
    if sig:
        out += bytes.fromhex(sig["key_hex"]) + bytes.fromhex(sig["sig_hex"])
    return out


def _frame(msg: int, body: bytes) -> str:
    return (bytes([0x40, 0x01, msg, 0x00, 0xFF, 0xFF]) + len(body).to_bytes(2, "little") + body).hex()


def _pack(n: int, required: bool, idx: int, signed: bool) -> dict:
    digest = bytes([n]) * 32
    p = {
        "id": f"example.pack-{n:02d}",
        "version": f"1.0.{n}",
        "sha256_hex": digest.hex(),
        "required": required,
        "pack_idx": idx,
    }
    if signed:
        p["signature"] = {
            "key_hex": KEY_A.hex(),
            "sig_hex": sign(SEED_A, pack_message(digest)).hex(),
        }
    return p


def _decoded(msg: str, body: dict) -> dict:
    return {"msg": msg, "pack_idx": 65535, "long": False, "body": body}


CAP_PACK_SIGNATURES = bytes([0x10, 0x00])


def ext_cases() -> list[dict]:
    cases: list[dict] = []

    def add(cid, desc, section, op, inp, expect, tags=()):
        case = {"id": cid, "description": desc, "section": section, "op": op, "input": inp,
                "expect": expect}
        if tags:
            case["tags"] = list(tags)
        cases.append(case)

    # CAPS offering pack_signatures.
    caps = _frame(0x01, bytes([1, 1, 1]) + CAP_PACK_SIGNATURES + bytes([0]))
    caps_body = {"ext_protocol": 1, "api_version": 1, "caps": {"pack_signatures": True},
                 "packs": []}
    add("decode-caps-pack-signatures", "CAPS offering pack_signatures.", "capabilities",
        "decode", {"bytes_hex": caps, "via": "datagram"}, {"ok": _decoded("caps", caps_body)})
    add("encode-caps-pack-signatures", "CAPS offering pack_signatures.", "capabilities",
        "encode", {"via": "datagram", "frame": _decoded("caps", caps_body)},
        {"ok": {"bytes_hex": caps}})

    # CAPS_ACK granting it, with a signed and an unsigned pack.
    signed, plain = _pack(1, True, 0, True), _pack(2, False, 1, False)
    ack = _frame(0x02, bytes([1, 1]) + CAP_PACK_SIGNATURES + bytes([2]) + _entry(signed)
                 + _entry(plain))
    ack_body = {"ext_protocol": 1, "caps": {"pack_signatures": True}, "packs": [signed, plain]}
    add("decode-caps-ack-signed-entry",
        "CAPS_ACK granting pack_signatures: a signed required pack and an unsigned optional one.",
        "signed-pack-entries", "decode", {"bytes_hex": ack, "via": "datagram"},
        {"ok": _decoded("caps_ack", ack_body)})
    add("encode-caps-ack-signed-entry",
        "CAPS_ACK granting pack_signatures: a signed required pack and an unsigned optional one.",
        "signed-pack-entries", "encode", {"via": "datagram", "frame": _decoded("caps_ack", ack_body)},
        {"ok": {"bytes_hex": ack}})

    # A signed entry in a CAPS_ACK that does not grant pack_signatures.
    bad_ack = _frame(0x02, bytes([1, 0, 1]) + _entry(signed))
    add("decode-caps-ack-signed-not-granted",
        "A signed entry in a CAPS_ACK that does not grant pack_signatures.",
        "signed-pack-entries", "decode", {"bytes_hex": bad_ack, "via": "datagram"},
        {"error": "malformed"}, ("negative",))
    add("encode-caps-ack-signed-not-granted",
        "Encoding refuses a signed entry in a CAPS_ACK that does not grant pack_signatures.",
        "signed-pack-entries", "encode",
        {"via": "datagram", "frame": _decoded(
            "caps_ack", {"ext_protocol": 1, "caps": {}, "packs": [signed]})},
        {"error": "malformed"}, ("negative",))

    # check_ack.
    offer_none = _frame(0x01, bytes([1, 1, 0, 0]))
    grant = _frame(0x02, bytes([1, 1]) + CAP_PACK_SIGNATURES + bytes([0]))
    add("check-ack-pack-signatures", "pack_signatures granted when offered.",
        "granting-capabilities", "check_ack", {"caps_hex": caps, "ack_hex": grant},
        {"ok": {"ext_protocol": 1, "caps": {"pack_signatures": True}, "max_frame": 480}})
    add("check-ack-pack-signatures-not-offered", "pack_signatures granted although not offered.",
        "granting-capabilities", "check_ack", {"caps_hex": offer_none, "ack_hex": grant},
        {"error": "not_offered"}, ("negative",))

    # PACK_LIST and PACK_LIST_ADD.
    one, two = _pack(1, True, 0, True), _pack(2, False, 1, False)
    plist = _frame(0x17, (2).to_bytes(2, "little") + bytes([2]) + _entry(one) + _entry(two))
    plist_body = {"total": 2, "packs": [one, two]}
    add("decode-pack-list-signed-entry", "PACK_LIST with a signed and an unsigned pack.",
        "signed-pack-entries", "decode", {"bytes_hex": plist, "via": "datagram"},
        {"ok": _decoded("pack_list", plist_body)})
    add("encode-pack-list-signed-entry", "PACK_LIST with a signed and an unsigned pack.",
        "signed-pack-entries", "encode", {"via": "datagram", "frame": _decoded("pack_list", plist_body)},
        {"ok": {"bytes_hex": plist}})
    three = _pack(3, False, 2, True)
    padd = _frame(0x1B, bytes([1]) + _entry(three))
    padd_body = {"packs": [three]}
    add("decode-pack-list-add-signed-entry", "PACK_LIST_ADD with one signed optional pack.",
        "signed-pack-entries", "decode", {"bytes_hex": padd, "via": "datagram"},
        {"ok": _decoded("pack_list_add", padd_body)})
    add("encode-pack-list-add-signed-entry", "PACK_LIST_ADD with one signed optional pack.",
        "signed-pack-entries", "encode",
        {"via": "datagram", "frame": _decoded("pack_list_add", padd_body)},
        {"ok": {"bytes_hex": padd}})

    # A signed entry cut short.
    cut = (2).to_bytes(2, "little") + bytes([1]) + _entry(one)[:-1]
    add("decode-pack-list-signed-entry-cut", "PACK_LIST whose signed entry is one byte short.",
        "signed-pack-entries", "decode", {"bytes_hex": _frame(0x17, cut), "via": "datagram"},
        {"error": "truncated"}, ("negative",))

    # Seven signed packs in 480-byte frames: three fit in a frame.
    packs = [_pack(n, n == 1, n - 1, True) for n in range(1, 8)]
    frames = []
    for start in range(0, 7, 3):
        part = packs[start:start + 3]
        body = (7).to_bytes(2, "little") + bytes([len(part)]) + b"".join(_entry(p) for p in part)
        frame = _frame(0x17, body)
        assert len(frame) // 2 <= 480, len(frame) // 2
        frames.append(frame)
    add("assemble-seven-signed-packs-480",
        "Seven signed packs in 3 PACK_LIST frames of at most 480 bytes: three to a frame.",
        "assembling-the-list", "assemble_pack_list", {"frames": frames},
        {"ok": {"complete": True, "total": 7, "packs": packs}})
    return cases


BUNDLE_MESSAGES = {
    "bad_signature_file": "The signature file is not a feature bundle signature.",
    "bad_signature": "The signature does not match the bundle.",
}
BUNDLE = "feature-bundle/full.feature.zip"
BUNDLE_IDS = ("pack-signature-file", "pack-domain-signature")


def bundle_cases() -> list[dict]:
    """A pack signature over a bundle archive's hash, offered as the bundle's."""
    digest = hashlib.sha256(_archive(BUNDLE)).digest()
    pack_sig = sign(SEED_A, pack_message(digest))
    a = KEY_A.hex()
    rows = [
        (BUNDLE_IDS[0], "A pack signature file, from a trusted key, over the bundle's hash.",
         signature_file(KEY_A, pack_sig), "bad_signature_file"),
        (BUNDLE_IDS[1],
         "A bundle signature file whose signature is over the pack message for the bundle's hash.",
         f"feature-bundle-signature 1\nkey {a}\nsig {pack_sig.hex()}\n", "bad_signature"),
    ]
    # The page's order: a pack signature file is not a bundle signature file,
    # and a signature over the pack message does not verify over the bundle's.
    assert not verify(KEY_A, bundle_message(digest), pack_sig)
    return [
        {
            "id": cid,
            "description": desc,
            "section": "verifying",
            "op": "verify_signature",
            "input": {"archive_file": BUNDLE, "signature": text, "keys": [a]},
            "expect": {"ok": {"valid": False, "code": code, "where": None,
                              "message": BUNDLE_MESSAGES[code]}},
            "tags": ["negative", "security"],
        }
        for cid, desc, text, code in rows
    ]


def bundle_document() -> dict:
    doc = json.loads(BUNDLE_OUT.read_text(encoding="utf-8"))
    doc["spec_version"] = BUNDLE_SPEC_VERSION
    doc["cases"] = [c for c in doc["cases"] if c["id"] not in BUNDLE_IDS] + bundle_cases()
    return doc


def documents() -> dict[Path, dict]:
    return {
        BUNDLE_OUT: bundle_document(),
        PACK_OUT: {
            "$schema": "../../schema/vectors.schema.json",
            "spec": "pack-format",
            "spec_version": PACK_SPEC_VERSION,
            "description": "Verifying a pack's detached signature (verify_pack_signature).",
            "cases": pack_cases(),
        },
        SIGNED_ENTRY_OUT: {
            "$schema": "../../schema/vectors.schema.json",
            "spec": "pack-format",
            "spec_version": SIGNED_ENTRY_SPEC_VERSION,
            "description": "Checking a signed pack entry against its archive (check_signed_entry).",
            "cases": signed_entry_cases(),
        },
        EXT_OUT: {
            "$schema": "../../schema/vectors.schema.json",
            "spec": "extension-packet",
            "spec_version": EXT_SPEC_VERSION,
            "description": "Signed pack entries: the pack_signatures capability and pack_flags bit 2.",
            "cases": ext_cases(),
        },
    }


def render(doc: dict) -> str:
    return json.dumps(doc, indent=2, ensure_ascii=False) + "\n"


def outputs() -> dict[Path, str]:
    return {path: render(doc) for path, doc in documents().items()}


if __name__ == "__main__":
    sys.exit(genargs.run(outputs, "gen_pack_signature_vectors.py"))
