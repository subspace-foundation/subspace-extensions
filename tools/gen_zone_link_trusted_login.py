#!/usr/bin/env python3
"""Vectors for zone-link 0.38.0's trusted_login: the user login a zone sends its biller for a token login.

Writes conformance/vectors/zone-link/trusted-login.json. Each case's input is an ordinary S2B_USER_LOGIN built
here from invented values (a documentation address, made-up names and passwords); its expected result is what
trusted_login below gives, by Token logins through a biller.

    python3 tools/gen_zone_link_trusted_login.py [--check]
"""

from __future__ import annotations

import json
import struct
import sys
from pathlib import Path

import genargs

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "conformance" / "vectors" / "zone-link" / "trusted-login.json"
SPEC_VERSION = "0.38.0"
SECTION = "token-logins-through-a-biller"

TYPE_USER_LOGIN = 0x04
MIN_LEN = 86  # type to client_version; the client data after it may be empty
MAKE_NEW = 1
PASSWORD = slice(38, 70)
TIMEZONE = 78
MARKER_AT = slice(80, 82)
MARKER = b"\x54\x5a"  # 0x5A54, little-endian


def trusted_login(login: bytes, token_passed: bool) -> bytes | None:
    """The login a zone sends its biller, or None for a login that is malformed."""
    if len(login) < MIN_LEN or login[0] != TYPE_USER_LOGIN:
        return None
    out = bytearray(login)
    if token_passed:
        out[MAKE_NEW] = 0
        out[PASSWORD] = bytes(32)
        out[MARKER_AT] = MARKER
    elif bytes(out[MARKER_AT]) == MARKER:
        negative = struct.unpack_from("<h", out, TIMEZONE)[0] < 0
        out[MARKER_AT] = b"\xff\xff" if negative else b"\x00\x00"
    return bytes(out)


def _fixed(text: str) -> bytes:
    b = text.encode("ascii")
    assert len(b) < 32
    return b + bytes(32 - len(b))


def login(make_new: int = 1, name: str = "kite flyer", password: str = "lantern-42", tz: int = -300,
          high: int | None = None, extra: bytes = b"", sysop: int = 0, type_byte: int = TYPE_USER_LOGIN) -> bytes:
    """An S2B_USER_LOGIN as a zone builds it, the 2 bytes after the timezone its sign bits unless given."""
    if high is None:
        high = 0xFFFF if tz < 0 else 0
    return (bytes([type_byte, make_new]) + bytes([192, 0, 2, 10]) + _fixed(name) + _fixed(password)
            + struct.pack("<IIhHBBH", 7, 0x1234ABCD, tz, high, 0, sysop, 134) + extra)


def cases() -> list[dict]:
    rows = [
        ("trusted-passed", "A token passed: make_new 0, the password all zero, 54 5a after the timezone (here -300, "
         "sent with its sign bits ff ff), every other byte as given.", login(), True, []),
        ("trusted-passed-positive-timezone", "A token passed, with a timezone of +60 (sign bits 00 00): the "
         "timezone is kept and the marker takes the 2 bytes after it.", login(tz=60), True, []),
        ("trusted-passed-unused-bytes", "A zone that leaves the 2 bytes after the timezone 0 although the timezone "
         "is negative: the marker replaces them all the same.", login(high=0), True, []),
        ("trusted-passed-make-new-0", "A login that already has make_new 0.", login(make_new=0), True, []),
        ("trusted-passed-client-data", "A login with 64 bytes of client data after client_version: they are kept.",
         login(extra=bytes([0xA5]) * 64), True, []),
        ("trusted-not-passed", "No token passed: the login is sent as given, password and all.", login(), False, []),
        ("trusted-not-passed-marker", "No token passed, and the 2 bytes after a negative timezone hold 54 5a: they "
         "become its sign bits, ff ff, so no other login carries the marker.", login(high=0x5A54), False,
         ["security"]),
        ("trusted-not-passed-marker-positive", "The same with a positive timezone: the 2 bytes become 00 00.",
         login(tz=60, high=0x5A54), False, ["security"]),
        ("trusted-short", "A login of 85 bytes, one short of client_version's end, is malformed.", login()[:85],
         True, ["negative"]),
        ("trusted-short-not-passed", "A login that is too short is malformed whether or not a token passed.",
         login()[:40], False, ["negative"]),
        ("trusted-wrong-type", "A packet whose type byte is not 0x04 is malformed.", login(type_byte=0x05), True,
         ["negative"]),
    ]
    out = []
    for cid, desc, raw, passed, tags in rows:
        sent = trusted_login(raw, passed)
        case = {
            "id": cid,
            "description": desc,
            "section": SECTION,
            "op": "trusted_login",
            "input": {"login_hex": raw.hex(), "token_passed": passed},
            "expect": {"error": "malformed"} if sent is None else {"ok": {"login_hex": sent.hex()}},
        }
        if tags:
            case["tags"] = tags
        out.append(case)
    return out


def document() -> dict:
    return {
        "$schema": "../../schema/vectors.schema.json",
        "spec": "zone-link",
        "spec_version": SPEC_VERSION,
        "description": "Token logins through a biller (0.38.0): the S2B_USER_LOGIN a zone sends for a token login "
                       "(trusted_login).",
        "cases": cases(),
    }


def outputs() -> dict[Path, str]:
    return {OUT: json.dumps(document(), indent=2, ensure_ascii=False) + "\n"}


if __name__ == "__main__":
    sys.exit(genargs.run(outputs, "gen_zone_link_trusted_login.py"))
