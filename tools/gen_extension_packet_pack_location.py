#!/usr/bin/env python3
"""Vectors for extension-packet 0.21.0: PACK_LOCATION, a pack archive fetched from a mirror over HTTPS.

Writes conformance/vectors/extension-packet/pack-location.json, the `pack_location` operation: what a client
does with a frame that arrives after its PACK_WANT, granted `pack_http` or not, and, when the case gives one,
with its fetch of the mirror URL. The frames and the archive are built here, so every host and byte is
invented. The decode and encode cases for the message itself are in decode.json and encode.json; the tests
check them against the decoder here.

    python3 tools/gen_extension_packet_pack_location.py [--check]
"""

from __future__ import annotations

import hashlib
import json
import re
import struct
import sys
from pathlib import Path

import genargs  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "conformance" / "vectors" / "extension-packet" / "pack-location.json"
SPEC_VERSION = "0.21.0"
SECTION = "pack_location-s2c-0x22"
MSG = 0x22
PACK_WANT = 0x03
MAX_SIZE = 4194304  # the pack format's archive limit
URL_MAX = 400
REDIRECT_URL_MAX = 2048
MAX_REDIRECTS = 3
HOST_RE = re.compile(r"[A-Za-z0-9.\-]{1,253}")
PORT_RE = re.compile(r"[1-9][0-9]{0,4}")


class Bad(Exception):
    def __init__(self, error: str):
        super().__init__(error)
        self.error = error


def url_ok(url: bytes, max_len: int = URL_MAX) -> bool:
    """The page's mirror URL rules, with the length limit given."""
    if not 9 <= len(url) <= max_len or any(b < 0x21 or b > 0x7E for b in url):
        return False
    text = url.decode("ascii")
    if not text.startswith("https://") or "#" in text:
        return False
    rest = text[len("https://"):]
    authority = re.split(r"[/?]", rest, maxsplit=1)[0]
    host, colon, port = authority.partition(":")
    if not HOST_RE.fullmatch(host):
        return False
    if colon and not (PORT_RE.fullmatch(port) and 1 <= int(port) <= 65535):
        return False
    return True


def frame(body: bytes, msg: int = MSG, pack_idx: int = 0xFFFF) -> bytes:
    return struct.pack("<BBBBHH", 0x40, 0x01, msg, 0, pack_idx, len(body)) + body


def location_body(sha256: bytes, size: int, url: bytes) -> bytes:
    return sha256 + struct.pack("<IH", size, len(url)) + url


def location(sha256: bytes, size: int, url: str | bytes) -> bytes:
    return frame(location_body(sha256, size, url.encode("latin-1") if isinstance(url, str) else url))


def want(sha256: bytes, flags: int | None = None) -> bytes:
    return frame(sha256 + (bytes([flags]) if flags is not None else b""), msg=PACK_WANT)


def decode(data: bytes, max_frame: int = 480):
    """(msg, body) of a datagram: the header rules, then a PACK_WANT or PACK_LOCATION body as the page reads
    it; any other message as (msg, None). Bad(error) for a frame that does not decode."""
    if len(data) < 8:
        raise Bad("truncated")
    if data[0] != 0x40:
        raise Bad("wrong_type")
    if data[1] != 0x01:
        raise Bad("unknown_proto")
    msg, flags = data[2], data[3]
    pack_idx, ln = struct.unpack_from("<HH", data, 4)
    if flags & 1:
        raise Bad("malformed")
    if len(data) > max_frame:
        raise Bad("oversize")
    if len(data) - 8 < ln:
        raise Bad("truncated")
    if len(data) - 8 > ln:
        raise Bad("length_mismatch")
    b = data[8:]
    if msg not in (MSG, PACK_WANT):
        return msg, None
    if pack_idx != 0xFFFF:
        raise Bad("bad_pack_idx")
    if len(b) < 32:
        raise Bad("truncated")
    if msg == PACK_WANT:
        body = {"sha256_hex": b[:32].hex()}
        if len(b) > 32 and b[32] & 1:
            body["no_location"] = True
        return msg, body
    if len(b) < 36:
        raise Bad("truncated")
    (size,) = struct.unpack_from("<I", b, 32)
    if not 1 <= size <= MAX_SIZE:
        raise Bad("malformed")
    if len(b) < 38:
        raise Bad("truncated")
    (url_len,) = struct.unpack_from("<H", b, 36)
    if not 9 <= url_len <= URL_MAX:
        raise Bad("malformed")
    if len(b) < 38 + url_len:
        raise Bad("truncated")
    url = b[38:38 + url_len]
    if not url_ok(url):
        raise Bad("malformed")
    return msg, {"sha256_hex": b[:32].hex(), "size": size, "url": url.decode("ascii")}


def pack_location(inp: dict) -> dict:
    """The `pack_location` operation."""
    _, w = decode(bytes.fromhex(inp["want_hex"]))
    try:
        msg, loc = decode(bytes.fromhex(inp["frame_hex"]))
    except Bad:
        return {"action": "ignore"}
    if msg != MSG or not inp["granted"] or loc["sha256_hex"] != w["sha256_hex"] or w.get("no_location"):
        return {"action": "ignore"}
    fetch = inp.get("fetch")
    if fetch is None:
        return {"action": "fetch", "url": loc["url"], "size": loc["size"]}
    fall_back = {"action": "fall_back", "want_hex": want(bytes.fromhex(loc["sha256_hex"]), 1).hex()}
    redirects = fetch["redirects"]
    if len(redirects) > MAX_REDIRECTS:
        return fall_back
    if not all(url_ok(r.encode("latin-1"), REDIRECT_URL_MAX) for r in redirects):
        return fall_back
    body = bytes.fromhex(fetch["body_hex"])
    if fetch["status"] != 200 or len(body) != loc["size"]:
        return fall_back
    if hashlib.sha256(body).hexdigest() != loc["sha256_hex"]:
        return fall_back
    return {"action": "store"}


URL = "https://mirror.example.org/p/a.zip"
ZIP = bytes.fromhex("504b0506") + bytes(18)  # an empty archive, invented
ZSHA = hashlib.sha256(ZIP).digest()
OTHER = bytes([0x22]) * 32
W = want(ZSHA).hex()
FALLBACK = want(ZSHA, 1).hex()
L = location(ZSHA, len(ZIP), URL).hex()
R3 = [f"https://cdn{i}.example.net/a.zip" for i in (1, 2, 3)]
R2048 = "https://cdn.example.net/" + "b" * (REDIRECT_URL_MAX - 24)


def fetch(redirects, status, body: bytes) -> dict:
    return {"redirects": redirects, "status": status, "body_hex": body.hex()}


def cases() -> list[dict]:
    rows = [
        ("pack-location-fetch", "A granted client with the request waiting fetches the URL.",
         {"granted": True, "want_hex": W, "frame_hex": L}, []),
        ("pack-location-not-granted", "Without pack_http the frame is ignored and the request goes on waiting.",
         {"granted": False, "want_hex": W, "frame_hex": L}, ["negative"]),
        ("pack-location-other-hash", "A PACK_LOCATION for a hash the client did not ask for is ignored.",
         {"granted": True, "want_hex": want(OTHER).hex(), "frame_hex": L}, ["negative", "security"]),
        ("pack-location-after-no-location", "A PACK_LOCATION answering the no-location request is ignored.",
         {"granted": True, "want_hex": FALLBACK, "frame_hex": L}, ["negative", "security"]),
        ("pack-location-malformed", "A PACK_LOCATION whose URL breaks the rules does not decode and is ignored.",
         {"granted": True, "want_hex": W,
          "frame_hex": location(ZSHA, len(ZIP), "http://mirror.example.org/p/a.zip").hex()},
         ["negative", "security"]),
        ("pack-location-other-frame", "A frame other than PACK_LOCATION changes nothing here.",
         {"granted": True, "want_hex": W, "frame_hex": frame(ZSHA + b"\x01", msg=0x05).hex()}, []),
        ("pack-location-store", "A fetch with status 200, the right length and the right hash succeeds.",
         {"granted": True, "want_hex": W, "frame_hex": L, "fetch": fetch([], 200, ZIP)}, []),
        ("pack-location-three-redirects", "Three redirects to valid https URLs are followed.",
         {"granted": True, "want_hex": W, "frame_hex": L, "fetch": fetch(R3, 200, ZIP)}, []),
        ("pack-location-redirect-2048", "A redirect URL may be up to 2048 bytes.",
         {"granted": True, "want_hex": W, "frame_hex": L, "fetch": fetch([R2048], 200, ZIP)}, []),
        ("pack-location-redirect-2049", "A redirect URL of 2049 bytes fails the fetch.",
         {"granted": True, "want_hex": W, "frame_hex": L, "fetch": fetch([R2048 + "b"], 200, ZIP)},
         ["negative", "security"]),
        ("pack-location-four-redirects", "A fourth redirect fails the fetch.",
         {"granted": True, "want_hex": W, "frame_hex": L,
          "fetch": fetch(R3 + ["https://cdn4.example.net/a.zip"], 200, ZIP)}, ["negative", "security"]),
        ("pack-location-redirect-http", "A redirect to http fails the fetch, whatever came after it.",
         {"granted": True, "want_hex": W, "frame_hex": L,
          "fetch": fetch(["http://cdn.example.net/a.zip"], 200, ZIP)}, ["negative", "security"]),
        ("pack-location-redirect-userinfo", "A redirect carrying credentials fails the fetch.",
         {"granted": True, "want_hex": W, "frame_hex": L,
          "fetch": fetch(["https://u:p@cdn.example.net/a.zip"], 200, ZIP)}, ["negative", "security"]),
        ("pack-location-status-404", "Any status other than 200 fails the fetch.",
         {"granted": True, "want_hex": W, "frame_hex": L, "fetch": fetch([], 404, b"")}, ["negative"]),
        ("pack-location-status-206", "A lone partial response is not a whole archive: the fetch fails.",
         {"granted": True, "want_hex": W, "frame_hex": L, "fetch": fetch([], 206, ZIP)}, ["negative"]),
        ("pack-location-no-response",
         "A fetch that got no response (TLS, network, browser refusal, or given up) fails.",
         {"granted": True, "want_hex": W, "frame_hex": L, "fetch": fetch([], None, b"")}, ["negative"]),
        ("pack-location-short-body", "A body shorter than size fails the fetch.",
         {"granted": True, "want_hex": W, "frame_hex": L, "fetch": fetch([], 200, ZIP[:-1])}, ["negative"]),
        ("pack-location-long-body", "A body longer than size fails the fetch, even if its first size bytes are right.",
         {"granted": True, "want_hex": W, "frame_hex": L, "fetch": fetch([], 200, ZIP + b"\x00")},
         ["negative", "security"]),
        ("pack-location-wrong-hash", "A body of the right length with another hash fails the fetch.",
         {"granted": True, "want_hex": W, "frame_hex": L, "fetch": fetch([], 200, ZIP[:-1] + b"\x01")},
         ["negative", "security"]),
    ]
    out = []
    for cid, desc, inp, tags in rows:
        c = {"id": cid, "description": desc, "section": SECTION, "op": "pack_location", "input": inp,
             "expect": {"ok": pack_location(inp)}}
        if tags:
            c["tags"] = tags
        out.append(c)
    return out


def document() -> dict:
    return {
        "$schema": "../../schema/vectors.schema.json",
        "spec": "extension-packet",
        "spec_version": SPEC_VERSION,
        "description": "PACK_LOCATION (0.21.0): what a client does with a frame after its PACK_WANT and, when "
                       "given, with its fetch of the mirror URL.",
        "cases": cases(),
    }


def outputs() -> dict[Path, str]:
    return {OUT: json.dumps(document(), indent=2, ensure_ascii=False) + "\n"}


if __name__ == "__main__":
    sys.exit(genargs.run(outputs, "gen_extension_packet_pack_location.py"))
