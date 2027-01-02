#!/usr/bin/env python3
"""Vectors for extension-packet 0.21.0: PACK_LOCATION, a pack archive fetched from a mirror over HTTPS.

Writes conformance/vectors/extension-packet/pack-location.json, the `pack_location` operation, and
mirror-hold.json, the `mirror_hold` operation (the server counting a mirrored pack for arena entry). The first
is what a client does with a frame that arrives after its PACK_WANT, granted `pack_http` or not, and, when
the case gives one, with its fetch of the mirror URL. The frames and the archive are built here, so every host and byte is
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
PACK_HAVE = 0x23
HOLD_OUT = ROOT / "conformance" / "vectors" / "extension-packet" / "mirror-hold.json"
MIRROR_HOLD = 150  # seconds a server waits after PACK_LOCATION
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
    if msg not in (MSG, PACK_WANT, PACK_HAVE):
        return msg, None
    if pack_idx != 0xFFFF:
        raise Bad("bad_pack_idx")
    if len(b) < 32:
        raise Bad("truncated")
    if msg == PACK_HAVE:
        return msg, {"sha256_hex": b[:32].hex()}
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
    sha = bytes.fromhex(loc["sha256_hex"])
    fall_back = {"action": "fall_back", "want_hex": want(sha, 1).hex()}
    redirects = fetch["redirects"]
    client = inp.get("client", "native")
    if client == "native":
        if len(redirects) > MAX_REDIRECTS:
            return fall_back
        if not all(url_ok(r.encode("latin-1"), REDIRECT_URL_MAX) for r in redirects):
            return fall_back
    elif client == "browser":
        if redirects and not url_ok(redirects[-1].encode("latin-1"), REDIRECT_URL_MAX):
            return fall_back
    elif redirects:  # no_redirects
        return fall_back
    body = bytes.fromhex(fetch["body_hex"])
    if fetch["status"] != 200 or len(body) != loc["size"]:
        return fall_back
    if hashlib.sha256(body).hexdigest() != loc["sha256_hex"]:
        return fall_back
    return {"action": "store", "have_hex": have(sha).hex()}


def have(sha256: bytes) -> bytes:
    return frame(sha256, msg=PACK_HAVE)


def mirror_hold(inp: dict) -> dict:
    """The `mirror_hold` operation: the server's side of Arena entry."""
    held, loc_at, fell_back = False, None, False
    for step in inp["steps"]:
        if step.get("sent") == "pack_blob":
            held = True
        elif step.get("sent") == "pack_location":
            loc_at, fell_back = step["at"], False
        elif "frame_hex" in step:
            try:
                msg, body = decode(bytes.fromhex(step["frame_hex"]))
            except Bad:
                continue
            if body is None or body["sha256_hex"] != inp["sha256_hex"] or loc_at is None or not inp["granted"]:
                continue
            if msg == PACK_HAVE:
                held = True
            elif msg == PACK_WANT and body.get("no_location"):
                fell_back = True
    waiting = not held and loc_at is not None and not fell_back and inp["at"] - loc_at < MIRROR_HOLD
    return {"held": held, "waiting": waiting}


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
         {"granted": True, "want_hex": W, "frame_hex": L, "client": "native", "fetch": fetch(R3, 200, ZIP)}, []),
        ("pack-location-redirect-2048", "A redirect URL may be up to 2048 bytes.",
         {"granted": True, "want_hex": W, "frame_hex": L, "client": "native", "fetch": fetch([R2048], 200, ZIP)}, []),
        ("pack-location-redirect-2049", "A redirect URL of 2049 bytes fails the fetch.",
         {"granted": True, "want_hex": W, "frame_hex": L, "client": "native", "fetch": fetch([R2048 + "b"], 200, ZIP)},
         ["negative", "security"]),
        ("pack-location-four-redirects", "A fourth redirect fails the fetch.",
         {"granted": True, "want_hex": W, "frame_hex": L,
          "client": "native", "fetch": fetch(R3 + ["https://cdn4.example.net/a.zip"], 200, ZIP)}, ["negative", "security"]),
        ("pack-location-redirect-http", "A redirect to http fails the fetch, whatever came after it.",
         {"granted": True, "want_hex": W, "frame_hex": L,
          "client": "native", "fetch": fetch(["http://cdn.example.net/a.zip"], 200, ZIP)}, ["negative", "security"]),
        ("pack-location-redirect-userinfo", "A redirect carrying credentials fails the fetch.",
         {"granted": True, "want_hex": W, "frame_hex": L,
          "client": "native", "fetch": fetch(["https://u:p@cdn.example.net/a.zip"], 200, ZIP)}, ["negative", "security"]),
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
        ("pack-location-browser-many-redirects",
         "A browser client follows redirects by the browser's rules: four, with an https final URL, succeed.",
         {"granted": True, "want_hex": W, "frame_hex": L, "client": "browser",
          "fetch": fetch(R3 + ["https://cdn4.example.net/a.zip"], 200, ZIP)}, ["browser"]),
        ("pack-location-browser-final-checked",
         "A browser client checks only the final URL: an http hop it cannot see does not count.",
         {"granted": True, "want_hex": W, "frame_hex": L, "client": "browser",
          "fetch": fetch(["http://cdn.example.net/a.zip", "https://cdn.example.net/a.zip"], 200, ZIP)},
         ["browser"]),
        ("pack-location-browser-final-http", "A browser client whose final URL is http fails the fetch.",
         {"granted": True, "want_hex": W, "frame_hex": L, "client": "browser",
          "fetch": fetch(["http://cdn.example.net/a.zip"], 200, ZIP)}, ["browser", "negative", "security"]),
        ("pack-location-no-redirects-refused",
         "A client that refuses every redirect fails the fetch on the first one.",
         {"granted": True, "want_hex": W, "frame_hex": L, "client": "no_redirects",
          "fetch": fetch(["https://cdn1.example.net/a.zip"], 200, ZIP)}, ["browser", "negative"]),
        ("pack-location-no-redirects-direct", "A client that refuses redirects still succeeds without one.",
         {"granted": True, "want_hex": W, "frame_hex": L, "client": "no_redirects",
          "fetch": fetch([], 200, ZIP)}, ["browser"]),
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


def hold_cases() -> list[dict]:
    z = ZSHA.hex()
    loc = {"at": 0, "sent": "pack_location"}
    rows = [
        ("mirror-hold-have", "PACK_HAVE after PACK_LOCATION: the server counts the pack.",
         True, [loc, {"at": 12, "frame_hex": have(ZSHA).hex()}], 12, []),
        ("mirror-hold-waiting", "No word yet, 149 seconds after PACK_LOCATION: the server still waits.",
         True, [loc], 149, []),
        ("mirror-hold-expired", "150 seconds after PACK_LOCATION with no word, the server may refuse entry.",
         True, [loc], 150, ["negative"]),
        ("mirror-hold-restarts", "The hold counts from the PACK_LOCATION (at 20), not from the request or the start of the entry wait.",
         True, [{"at": 20, "sent": "pack_location"}], 160, []),
        ("mirror-hold-location-alone", "A PACK_LOCATION alone never counts as held.",
         True, [loc], 5, ["security"]),
        ("mirror-hold-have-unasked", "A PACK_HAVE with no PACK_LOCATION before it is ignored.",
         True, [{"at": 3, "frame_hex": have(ZSHA).hex()}], 3, ["negative", "security"]),
        ("mirror-hold-have-other-hash", "A PACK_HAVE for another hash is ignored.",
         True, [loc, {"at": 4, "frame_hex": have(OTHER).hex()}], 4, ["negative", "security"]),
        ("mirror-hold-not-granted", "Deliberately hostile: a server that sent PACK_LOCATION without granting pack_http, which the page "
         "forbids, still ignores the PACK_HAVE.",
         False, [loc, {"at": 4, "frame_hex": have(ZSHA).hex()}], 4, ["negative"]),
        ("mirror-hold-fallback", "After the fallback request the mirror hold ends; the server's own wait applies.",
         True, [loc, {"at": 30, "frame_hex": want(ZSHA, 1).hex()}], 31, []),
        ("mirror-hold-fallback-blob", "Once the server sends PACK_BLOB after the fallback, the pack counts.",
         True, [loc, {"at": 30, "frame_hex": want(ZSHA, 1).hex()}, {"at": 31, "sent": "pack_blob"}], 40, []),
        ("mirror-hold-bad-frame", "A PACK_HAVE that does not decode changes nothing.",
         True, [loc, {"at": 4, "frame_hex": frame(ZSHA[:31], msg=PACK_HAVE).hex()}], 4, ["negative"]),
    ]
    out = []
    for cid, desc, granted, steps, at, tags in rows:
        inp = {"granted": granted, "sha256_hex": z, "steps": steps, "at": at}
        c = {"id": cid, "description": desc, "section": SECTION, "op": "mirror_hold", "input": inp,
             "expect": {"ok": mirror_hold(inp)}}
        if tags:
            c["tags"] = tags
        out.append(c)
    return out


def hold_document() -> dict:
    return {
        "$schema": "../../schema/vectors.schema.json",
        "spec": "extension-packet",
        "spec_version": SPEC_VERSION,
        "description": "PACK_LOCATION and PACK_HAVE (0.21.0), the server's side: whether it counts a mirrored "
                       "required pack as held, and whether the mirror hold still has it wait.",
        "cases": hold_cases(),
    }


def outputs() -> dict[Path, str]:
    return {OUT: json.dumps(document(), indent=2, ensure_ascii=False) + "\n",
            HOLD_OUT: json.dumps(hold_document(), indent=2, ensure_ascii=False) + "\n"}


if __name__ == "__main__":
    sys.exit(genargs.run(outputs, "gen_extension_packet_pack_location.py"))
