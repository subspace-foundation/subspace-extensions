#!/usr/bin/env python3
"""Vectors for extension-packet 0.19.0: LEVEL_FILE, the live swap of an arena's graphics file.

Writes conformance/vectors/extension-packet/level-files.json, the `level_files` operation: what a client
granted (or not granted) `level_file_swap` wears after a sequence of arena entries and frames. The frames are
built here, with level files built here too, so every name, picture and file is invented. The decode and
encode cases for the message itself are in decode.json and encode.json, written from the same encoder.

    python3 tools/gen_extension_packet_level_files.py [--check]
"""

from __future__ import annotations

import hashlib
import json
import re
import struct
import sys
import zlib
from pathlib import Path

import genargs  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "conformance" / "vectors" / "extension-packet" / "level-files.json"
SPEC_VERSION = "0.19.0"
SECTION = "level_file-s2c-0x20"
MSG = 0x20
MAX_FILE = 8388608
NAME_RE = re.compile(rb"zlgfx-[0-9a-f]{16}\.lvz")


# ------------------------------------------------------------------------------------------------- level files

def lvz(*sections: tuple[str, bytes]) -> bytes:
    """A level file: CONT, the section count, then each section with its header and zlib-packed bytes."""
    out = b"CONT" + struct.pack("<I", len(sections))
    for name, data in sections:
        packed = zlib.compress(data, 9)
        out += b"CONT" + struct.pack("<III", len(data), 0, len(packed)) + name.encode() + b"\0" + packed
    return out


def lvz_passes(data: bytes) -> bool:
    """zone-link's level file check."""
    if len(data) < 8 or data[:4] != b"CONT":
        return False
    count = struct.unpack_from("<I", data, 4)[0]
    if not 1 <= count <= 1024:
        return False
    pos, total, sections = 8, 0, []
    for _ in range(count):
        if data[pos:pos + 4] != b"CONT" or pos + 16 > len(data):
            return False
        unpacked, _time, packed = struct.unpack_from("<III", data, pos + 4)
        pos += 16
        end = data.find(b"\0", pos, pos + 256)
        if end < 0:
            return False
        name = data[pos:end]
        if b"/" in name or b"\\" in name or b":" in name or name in (b".", b"..") or any(c < 0x20 for c in name):
            return False
        pos = end + 1
        if pos + packed > len(data):
            return False
        sections.append((data[pos:pos + packed], unpacked))
        total += unpacked
        pos += packed
    if pos != len(data) or total > 16777216:
        return False
    for packed, unpacked in sections:
        d = zlib.decompressobj()
        try:
            out = d.decompress(packed, unpacked + 1)
        except zlib.error:
            return False
        if len(out) != unpacked or not d.eof or d.unused_data:
            return False
    return True


# --------------------------------------------------------------------------------------------------- the frame

def name_of(feature_id: str) -> str:
    return "zlgfx-" + hashlib.sha256(feature_id.lower().encode()).hexdigest()[:16] + ".lvz"


def body(stay: int, seq: int, name: str, file: bytes | None = None, sha256: bytes | None = None,
         version: int = 0, action: int | None = None, size: int | None = None) -> bytes:
    """A LEVEL_FILE body. A swap when `file` is given; `sha256` defaults to the file's own."""
    if action is None:
        action = 1 if file is not None else 2
    n = name.encode()
    out = struct.pack("<BIIBB", version, stay, seq, action, len(n)) + n
    if file is not None:
        out += (sha256 if sha256 is not None else hashlib.sha256(file).digest())
        out += struct.pack("<I", len(file) if size is None else size) + file
    return out


def frame(b: bytes, msg: int = MSG, pack_idx: int = 0xFFFF) -> bytes:
    return bytes([0x40, 0x01, msg, 0x00]) + struct.pack("<HH", pack_idx, len(b)) + b


def level_file(stay, seq, name, file=None, **kw) -> str:
    return frame(body(stay, seq, name, file, **kw)).hex()


class Bad(Exception):
    pass


def decode_level_file(data: bytes, via: str, max_frame: int = 480):
    """The LEVEL_FILE body of a frame, or None for any other message; Bad(error) for a frame that does not
    decode. Only what a client needs here: the header, then the body as the page reads it."""
    if len(data) < 8:
        raise Bad("truncated")
    if data[0] != 0x40:
        raise Bad("wrong_type")
    if data[1] != 0x01:
        raise Bad("unknown_proto")
    msg, flags = data[2], data[3]
    pack_idx, ln = struct.unpack_from("<HH", data, 4)
    long = bool(flags & 1)
    if via == "datagram" and (long or len(data) > max_frame):
        raise Bad("malformed" if long else "oversize")
    payload = data[8:] if long else data[8:8 + ln]
    if not long and len(data) - 8 < ln:
        raise Bad("truncated")
    if not long and len(data) - 8 > ln:
        raise Bad("length_mismatch")
    if msg != MSG:
        return None
    if pack_idx != 0xFFFF:
        raise Bad("bad_pack_idx")
    p = payload

    def take(n):
        nonlocal p
        if len(p) < n:
            raise Bad("truncated")
        v, p = p[:n], p[n:]
        return v

    version = take(1)[0]
    if version != 0:
        raise Bad("malformed")
    stay = struct.unpack("<I", take(4))[0]
    if stay == 0:
        raise Bad("malformed")
    seq = struct.unpack("<I", take(4))[0]
    if seq == 0:
        raise Bad("malformed")
    action = take(1)[0]
    if action not in (1, 2):
        raise Bad("malformed")
    if take(1)[0] != 26:
        raise Bad("malformed")
    name = take(26)
    if not NAME_RE.fullmatch(name):
        raise Bad("malformed")
    out = {"version": 0, "stay": stay, "seq": seq, "action": "swap" if action == 1 else "remove",
           "name": name.decode()}
    if action == 1:
        sha = take(32)
        size = struct.unpack("<I", take(4))[0]
        if not 1 <= size <= MAX_FILE:
            raise Bad("malformed")
        out["sha256_hex"] = sha.hex()
        out["file_hex"] = take(size).hex()
    return out


# ------------------------------------------------------------------------------------------------- the client

def level_files(inp: dict) -> dict:
    """The `level_files` operation, as the page's client does it."""
    granted, stay, files, seqs, log = inp["granted"], 0, {}, {}, 0
    for step in inp["steps"]:
        if "enter" in step:
            stay, files, seqs = stay + 1, dict(step["enter"]), {}
            continue
        if not granted or stay == 0:
            continue
        try:
            f = decode_level_file(bytes.fromhex(step["frame"]), step["via"])
        except Bad:
            continue
        if f is None or f["stay"] != stay or f["seq"] <= seqs.get(f["name"], 0):
            continue
        name = f["name"]
        if f["action"] == "remove":
            files.pop(name, None)
            seqs[name] = f["seq"]
            continue
        if files.get(name) == f["sha256_hex"]:
            seqs[name] = f["seq"]
            continue
        data = bytes.fromhex(f["file_hex"])
        if hashlib.sha256(data).hexdigest() != f["sha256_hex"] or not lvz_passes(data):
            log += 1
            continue
        files[name] = f["sha256_hex"]
        seqs[name] = f["seq"]
    return {"files": dict(sorted(files.items())), "log": log}


# -------------------------------------------------------------------------------------------------- the cases

FLAG = name_of("example.flag-duel")
BEACON = name_of("example.beacon-run")
A = lvz(("flag.png", b"invented flag picture, first pick"))
B = lvz(("flag.png", b"invented flag picture, second pick"))
C = lvz(("beacon.png", b"invented beacon picture"), ("beacon.obj", b"invented map object 7000, hidden"))
NOISE = b"".join(hashlib.sha256(bytes([i])).digest() for i in range(20))  # 640 bytes zlib cannot shrink
NOT_LVZ = b"CONT" + struct.pack("<I", 0)  # a section count of 0 fails the level file check
SHA = {k: hashlib.sha256(v).hexdigest() for k, v in {"A": A, "B": B, "C": C, "NOT_LVZ": NOT_LVZ}.items()}


def enter(files=None):
    return {"enter": dict(files or {})}


def sized(stay, seq, name, file=None, **kw):
    return {"frame": level_file(stay, seq, name, file, **kw), "via": "sized"}


def datagram(stay, seq, name, file=None, **kw):
    return {"frame": level_file(stay, seq, name, file, **kw), "via": "datagram"}


def cases() -> list[dict]:
    staff_levels = frame(bytes.fromhex("000102000500032a0001"), msg=0x1F).hex()
    rows = [
        ("level-files-swap", "A swap in the current stay, the zone's first for the file: the client wears it.",
         True, [enter(), sized(1, 1, FLAG, A)], None),
        ("level-files-swap-replaces", "A swap replaces the file of that name that the client got on entry.",
         True, [enter({FLAG: SHA["A"]}), sized(1, 1, FLAG, B)], None),
        ("level-files-remove", "A removal takes the file away: back to the stock sheets and the map's own "
         "object images.", True, [enter({FLAG: SHA["A"]}), datagram(1, 1, FLAG)], None),
        ("level-files-not-granted", "Without level_file_swap every LEVEL_FILE is ignored: the client wears "
         "what it got on entry.", False, [enter({FLAG: SHA["A"]}), sized(1, 1, FLAG, B), datagram(1, 2, FLAG)],
         None),
        ("level-files-before-entry", "A frame before the first entry changes nothing.", True,
         [sized(1, 1, FLAG, A), enter()], None),
        ("level-files-old-stay", "A swap sent in the client's first stay, overtaken by its second entry, is "
         "dropped.", True, [enter(), enter({FLAG: SHA["A"]}), sized(1, 1, FLAG, B)], None),
        ("level-files-overtaken", "A removal with seq 2 overtakes the swap with seq 1, as a datagram may "
         "overtake a sized transfer: the older swap is dropped.", True,
         [enter({FLAG: SHA["A"]}), datagram(1, 2, FLAG), sized(1, 1, FLAG, B)], None),
        ("level-files-same-seq", "A frame whose seq is not greater than the one applied is dropped, even a "
         "different file.", True, [enter(), sized(1, 3, FLAG, A), sized(1, 3, FLAG, B)], None),
        ("level-files-same-file", "A swap of the file the client already holds changes nothing and keeps its "
         "seq, so an older one after it is dropped.", True,
         [enter({FLAG: SHA["A"]}), sized(1, 2, FLAG, A), sized(1, 1, FLAG, B)], None),
        ("level-files-bad-hash", "A file whose SHA-256 is not the frame's is refused and logged; the client "
         "keeps what it had.", True, [enter({FLAG: SHA["A"]}), sized(1, 1, FLAG, B, sha256=bytes(32))], None),
        ("level-files-bad-level-file", "A file that fails the level file check is refused and logged; the "
         "client keeps what it had.", True, [enter({FLAG: SHA["A"]}), sized(1, 1, FLAG, NOT_LVZ)], None),
        ("level-files-refused-then-newer", "A refused swap keeps no seq: a newer one after it is worn.", True,
         [enter(), sized(1, 1, FLAG, NOT_LVZ), sized(1, 2, FLAG, B)], None),
        ("level-files-remove-unknown", "A removal of a file the client does not hold changes nothing but its "
         "seq: an older swap after it is dropped.", True, [enter(), datagram(1, 2, FLAG), sized(1, 1, FLAG, A)],
         None),
        ("level-files-two-files", "Each file has its own seq: the beacon's seq 1 is worn after the flag's "
         "seq 4.", True, [enter(), sized(1, 4, FLAG, A), sized(1, 1, BEACON, C)], None),
        ("level-files-new-stay", "Each entry starts the seqs again: in the second stay seq 1 is worn, though "
         "seq 3 was applied in the first.", True,
         [enter(), sized(1, 3, FLAG, A), enter({FLAG: SHA["A"]}), sized(2, 1, FLAG, B)], None),
        ("level-files-oversize-datagram", "A swap larger than the frame limit sent as a datagram does not "
         "decode and changes nothing.", True,
         [enter(), datagram(1, 1, FLAG, lvz(("flag.png", NOISE)))], None),
        ("level-files-other-message", "A frame that is not a LEVEL_FILE changes nothing.", True,
         [enter({FLAG: SHA["A"]}), {"frame": staff_levels, "via": "datagram"}], None),
    ]
    out = []
    for cid, desc, granted, steps, tags in rows:
        inp = {"granted": granted, "steps": steps}
        c = {"id": cid, "description": desc, "section": SECTION, "op": "level_files", "input": inp,
             "expect": {"ok": level_files(inp)}}
        if tags:
            c["tags"] = tags
        out.append(c)
    return out


def document() -> dict:
    return {
        "$schema": "../../schema/vectors.schema.json",
        "spec": "extension-packet",
        "spec_version": SPEC_VERSION,
        "description": "LEVEL_FILE (0.19.0): the graphics files a client wears after arena entries and live "
                       "swaps, with and without level_file_swap.",
        "cases": cases(),
    }


def outputs() -> dict[Path, str]:
    return {OUT: json.dumps(document(), indent=2, ensure_ascii=False) + "\n"}


if __name__ == "__main__":
    sys.exit(genargs.run(outputs, "gen_extension_packet_level_files.py"))
