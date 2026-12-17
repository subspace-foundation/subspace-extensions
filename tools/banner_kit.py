#!/usr/bin/env python3
"""Banner kit: check, build and preview animated banner packs (spec/banners.md).

Standard library only. The game's palette is never part of this file or of a pack:
every command that needs colours reads it from a palette file you point to with
--palette (an 8-bit BMP such as the game's tiles.bm2, or an indexed PNG).

    python tools/banner_kit.py check   <pack dir> --palette <file>
    python tools/banner_kit.py strip   <frame.png>... -o <strip.png> --palette <file>
    python tools/banner_kit.py preview <pack dir> -o <preview.gif> --palette <file>

The module is also the reference for the spec's operations (decode, encode, assemble,
frame_at, check_banner_pack); tools/tests/test_banner_kit.py runs the conformance
vectors through it.
"""

from __future__ import annotations

import argparse
import math
import re
import struct
import sys
import zlib
from pathlib import Path

W, H = 12, 8                 # a banner frame, as the classic banner
FRAME_BYTES = W * H          # 96 palette indices
MAX_FRAMES = 16
MAX_PARTS = 4                # frames in one form-1 message
MIN_HOLD, MAX_HOLD = 10, 255 # in 10 ms units
MAX_BANNERS = 256
FLASH_STEP = 0.20            # a brightness swing bigger than this counts
FLASH_MAX = 3                # more swings than this in any second is flashing
NO_PID = 0xFFFF
MAX_PNG_SIDE = 2048         # the pack image limit (pack-format.md, Image limits)

FORMS = {0: "none", 1: "frames", 2: "pack", 3: "options"}
KEY_RE = re.compile(r"^[a-z0-9_-]{1,32}$")
PATH_RE = re.compile(r"^assets/[a-z0-9_./-]+\.png$")


class BannerError(Exception):
    """A spec error: .code is truncated, unknown_form or malformed."""

    def __init__(self, code: str, why: str = ""):
        super().__init__(f"{code}: {why}" if why else code)
        self.code = code


# --- messages ---------------------------------------------------------------


def _need(b: bytes, n: int, what: str) -> None:
    if len(b) < n:
        raise BannerError("truncated", what)


def _frames_part(b: bytes, at: int, out: dict) -> None:
    """Form 1 fields from offset `at`: hold, count, first, n, then n frames."""
    _need(b, at + 4, "form 1 fields")
    hold, count, first, n = b[at], b[at + 1], b[at + 2], b[at + 3]
    if not MIN_HOLD <= hold <= MAX_HOLD:
        raise BannerError("malformed", "hold out of range")
    if not 1 <= count <= MAX_FRAMES:
        raise BannerError("malformed", "count out of range")
    if not 1 <= n <= MAX_PARTS or first + n > count:
        raise BannerError("malformed", "part outside the sequence")
    at += 4
    _need(b, at + n * FRAME_BYTES, "frames")
    out.update(hold=hold, count=count, first=first,
               frames=[b[at + k * FRAME_BYTES:at + (k + 1) * FRAME_BYTES].hex() for k in range(n)])


def decode_seq(b: bytes) -> dict:
    """A BANNER_SEQ body (S2C)."""
    _need(b, 4, "pid, version, form")
    pid, version, form = struct.unpack_from("<HBB", b)
    if form not in FORMS:
        raise BannerError("unknown_form")
    if form == 3:
        if pid != NO_PID or version != 0:
            raise BannerError("malformed", "options carry pid 0xFFFF and version 0")
    elif pid == NO_PID:
        raise BannerError("malformed", "pid 0xFFFF")
    out = {"msg": "seq", "pid": pid, "version": version, "form": FORMS[form]}
    if form == 1:
        _frames_part(b, 4, out)
    elif form == 2:
        _need(b, 7, "pack_idx, banner_id")
        pack_idx, banner_id = struct.unpack_from("<BH", b, 4)
        if banner_id == 0:
            raise BannerError("malformed", "banner_id 0")
        out.update(pack_idx=pack_idx, banner_id=banner_id)
    elif form == 3:
        _need(b, 6, "max_frames, flags")
        max_frames, flags = b[4], b[5]
        if not 1 <= max_frames <= MAX_FRAMES:
            raise BannerError("malformed", "max_frames out of range")
        out.update(max_frames=max_frames, animated=bool(flags & 1),
                   chat=bool(flags & 2), over_ship=bool(flags & 4))
    return out


def decode_set(b: bytes) -> dict:
    """A BANNER_SEQ_SET body (C2S)."""
    _need(b, 2, "version, form")
    version, form = b[0], b[1]
    if form not in FORMS:
        raise BannerError("unknown_form")
    if form not in (0, 1):
        raise BannerError("malformed", "a player sets only none or frames")
    out = {"msg": "set", "version": version, "form": FORMS[form]}
    if form == 1:
        _frames_part(b, 2, out)
    return out


def decode(msg: str, b: bytes) -> dict:
    return decode_seq(b) if msg == "seq" else decode_set(b)


def _encode_frames(m: dict) -> bytes:
    frames = [bytes.fromhex(f) for f in m["frames"]]
    if any(len(f) != FRAME_BYTES for f in frames):
        raise BannerError("malformed", "a frame is 96 bytes")
    return bytes([m["hold"], m["count"], m["first"], len(frames)]) + b"".join(frames)


def encode(m: dict) -> bytes:
    """The body for a message in the shape decode returns. Refuses what decode refuses."""
    form = {v: k for k, v in FORMS.items()}.get(m.get("form"))
    if form is None:
        raise BannerError("unknown_form")
    if m["msg"] == "seq":
        if form == 3:
            flags = (1 if m["animated"] else 0) | (2 if m["chat"] else 0) | (4 if m["over_ship"] else 0)
            body = struct.pack("<HBB", m["pid"], m["version"], 3) + bytes([m["max_frames"], flags])
        else:
            body = struct.pack("<HBB", m["pid"], m["version"], form)
            if form == 1:
                body += _encode_frames(m)
            elif form == 2:
                body += struct.pack("<BH", m["pack_idx"], m["banner_id"])
    else:
        body = bytes([m["version"], form])
        if form == 1:
            body += _encode_frames(m)
    decode(m["msg"], body)  # the same checks
    return body


# --- assembling and animating -------------------------------------------------


def assemble(bodies: list[bytes]) -> dict:
    """What a client shows after these BANNER_SEQ bodies, received in order."""
    options = None
    players: dict[int, dict] = {}
    for b in bodies:
        m = decode_seq(b)
        if m["form"] == "options":
            options = {k: m[k] for k in ("max_frames", "animated", "chat", "over_ship")}
            continue
        p = players.setdefault(m["pid"], {"shown": {"form": "none"}, "pending": None})
        if m["form"] == "frames":
            pend = p["pending"]
            if pend is None or pend["version"] != m["version"]:
                pend = p["pending"] = {"version": m["version"], "hold": m["hold"],
                                       "count": m["count"], "frames": {}}
            elif (pend["hold"], pend["count"]) != (m["hold"], m["count"]):
                raise BannerError("malformed", "a part disagrees with its sequence")
            for k, f in enumerate(m["frames"]):
                pend["frames"][m["first"] + k] = f
            if len(pend["frames"]) == pend["count"]:
                p["shown"] = {"form": "frames", "hold": pend["hold"],
                              "frames": [pend["frames"][i] for i in range(pend["count"])]}
                p["pending"] = None
        else:
            p["pending"] = None
            p["shown"] = ({"form": "none"} if m["form"] == "none" else
                          {"form": "pack", "pack_idx": m["pack_idx"], "banner_id": m["banner_id"]})
    out = []
    for pid in sorted(players):
        p = players[pid]
        out.append({"pid": pid, **p["shown"], "pending": p["pending"] is not None})
    return {"options": options, "players": out}


def frame_at(hold: int, count: int, t_ms: int) -> int:
    """The frame shown t_ms into the client's clock."""
    if not MIN_HOLD <= hold <= MAX_HOLD or not 1 <= count <= MAX_FRAMES or t_ms < 0:
        raise BannerError("malformed")
    return (t_ms // (hold * 10)) % count


# --- checking a pack ----------------------------------------------------------


def _rgb(palette: list, i: int) -> tuple:
    return tuple(palette[i]) if i < len(palette) else (0, 0, 0)


def brightness(frame: bytes, palette: list) -> float:
    """Mean of (0.2126 R + 0.7152 G + 0.0722 B) / 255 over the opaque pixels; 0 if none."""
    vals = [frame[k] for k in range(FRAME_BYTES) if frame[k]]
    if not vals:
        return 0.0
    tot = 0.0
    for i in vals:
        r, g, b = _rgb(palette, i)
        tot += (0.2126 * r + 0.7152 * g + 0.0722 * b) / 255
    return tot / len(vals)


def swings_per_second(frames: list[bytes], hold: int, palette: list) -> int:
    """The most brightness swings over FLASH_STEP in any one second of the looping banner."""
    n = len(frames)
    if n < 2:
        return 0
    lum = [brightness(f, palette) for f in frames]
    swing = [abs(lum[(i + 1) % n] - lum[i]) > FLASH_STEP for i in range(n)]
    window = math.ceil(1000 / (hold * 10))
    return max(sum(swing[(k + j) % n] for j in range(window)) for k in range(n))


def _team_like(rgb: tuple) -> bool:
    r, g, b = (c / 255 for c in rgb)
    mx, mn = max(r, g, b), min(r, g, b)
    if mx < 0.7 or mx == 0 or (mx - mn) / mx < 0.6:
        return False
    d = mx - mn
    if mx == r:
        h = (60 * ((g - b) / d)) % 360
    elif mx == g:
        h = 60 * ((b - r) / d) + 120
    else:
        h = 60 * ((r - g) / d) + 240
    return abs(h - 60) <= 20 or abs(h - 240) <= 20


def _field_ok(t: dict) -> bool:
    ok_int = lambda v, lo, hi: isinstance(v, int) and not isinstance(v, bool) and lo <= v <= hi
    return (ok_int(t.get("id"), 1, 65535)
            and isinstance(t.get("key"), str) and KEY_RE.match(t["key"]) is not None
            and isinstance(t.get("name"), str) and 1 <= len(t["name"]) <= 32
            and isinstance(t.get("frames"), str) and PATH_RE.match(t["frames"]) is not None
            and ".." not in t["frames"].split("/") and len(t["frames"]) <= 128
            and ok_int(t.get("hold"), MIN_HOLD, MAX_HOLD))


def check_banner_pack(cosmetic: bool, banners: list, images: dict, palette: list) -> dict:
    """The check_banner_pack operation. images maps a pack path to
    {"width", "height", "indexed", "pixels_hex"} (indices row by row); palette is a list of
    [r, g, b]."""
    reasons: dict[int, str] = {}
    for i, t in enumerate(banners):
        if not cosmetic:
            reasons[i] = "not_cosmetic"
        elif i >= MAX_BANNERS:
            reasons[i] = "too_many"
        elif not isinstance(t, dict) or not _field_ok(t):
            reasons[i] = "bad_field"
    for field, reason in (("id", "duplicate_id"), ("key", "duplicate_key")):
        seen: dict = {}
        for i, t in enumerate(banners):
            if i not in reasons:
                seen.setdefault(t[field], []).append(i)
        for idxs in seen.values():
            if len(idxs) > 1:
                for i in idxs:
                    reasons.setdefault(i, reason)
    frames_of: dict[int, list[bytes]] = {}
    for i, t in enumerate(banners):
        if i in reasons:
            continue
        img = images.get(t["frames"])
        if img is None:
            reasons[i] = "missing_file"
            continue
        if not img.get("indexed"):
            reasons[i] = "not_indexed"
            continue
        w, h = img["width"], img["height"]
        if h != H or w <= 0 or w % W:
            reasons[i] = "frame_size"
            continue
        n = w // W
        if n > MAX_FRAMES:
            reasons[i] = "frame_count"
            continue
        px = bytes.fromhex(img["pixels_hex"])
        if len(px) != w * h:
            reasons[i] = "frame_size"
            continue
        frames = [bytes(px[y * w + f * W + x] for y in range(H) for x in range(W)) for f in range(n)]
        if swings_per_second(frames, t["hold"], palette) > FLASH_MAX:
            reasons[i] = "flashing"
            continue
        frames_of[i] = frames
    valid, invalid, warnings = [], [], []
    for i, t in enumerate(banners):
        if i in reasons:
            entry = {"index": i, "reason": reasons[i]}
            if isinstance(t, dict) and isinstance(t.get("id"), int) and not isinstance(t.get("id"), bool):
                entry["id"] = t["id"]
            invalid.append(entry)
            continue
        frames = frames_of[i]
        valid.append({"id": t["id"], "key": t["key"], "frames": len(frames), "hold": t["hold"]})
        opaque = [p for f in frames for p in f if p]
        if opaque and sum(_team_like(_rgb(palette, p)) for p in opaque) * 3 > len(opaque):
            warnings.append({"id": t["id"], "warning": "team_colour"})
    return {"valid": valid, "invalid": invalid, "warnings": warnings}


# --- PNG, BMP and GIF -----------------------------------------------------------


def read_png(data: bytes) -> dict:
    """Decode an 8-bit PNG: indexed (colour type 3) or RGB/RGBA (2, 6).
    Returns {"width", "height", "indexed", "pixels"} where pixels is indices for an indexed
    PNG and a list of (r, g, b, a) otherwise, plus "palette" for an indexed PNG."""
    if not data.startswith(b"\x89PNG\r\n\x1a\n"):
        raise ValueError("not a PNG")
    at, idat, plte, trns, hdr = 8, b"", None, b"", None
    while at + 8 <= len(data):
        n, kind = struct.unpack_from(">I4s", data, at)
        body = data[at + 8:at + 8 + n]
        at += 12 + n
        if kind == b"IHDR":
            hdr = struct.unpack(">IIBBBBB", body)
        elif kind == b"PLTE":
            plte = [tuple(body[k:k + 3]) for k in range(0, len(body), 3)]
        elif kind == b"tRNS":
            trns = body
        elif kind == b"IDAT":
            idat += body
        elif kind == b"IEND":
            break
    if hdr is None:
        raise ValueError("no IHDR")
    w, h, depth, ctype, _, _, interlace = hdr
    if depth != 8 or ctype not in (2, 3, 6) or interlace:
        raise ValueError("only 8-bit, non-interlaced indexed, RGB or RGBA PNGs")
    if not 1 <= w <= MAX_PNG_SIDE or not 1 <= h <= MAX_PNG_SIDE:
        raise ValueError(f"a {w}x{h} PNG is outside 1-{MAX_PNG_SIDE} pixels a side")
    bpp = {2: 3, 3: 1, 6: 4}[ctype]
    stride = w * bpp
    # Decompress no more than the image can hold, so a hostile file can't expand into memory.
    expected = h * (stride + 1)
    inflate = zlib.decompressobj()
    raw = inflate.decompress(idat, expected)
    if len(raw) < expected:
        raise ValueError("the image data doesn't match the PNG's size")
    # The zlib stream must end exactly here: one more byte of output, a stream with no end
    # (eof), or anything after its end (unused_data) is refused.
    more = inflate.decompress(inflate.unconsumed_tail, 1)
    if more or not inflate.eof or inflate.unused_data:
        raise ValueError("the image data doesn't match the PNG's size")
    rows, prev = [], bytearray(stride)
    for y in range(h):
        f = raw[y * (stride + 1)]
        line = bytearray(raw[y * (stride + 1) + 1:(y + 1) * (stride + 1)])
        for x in range(stride):
            a = line[x - bpp] if x >= bpp else 0
            b = prev[x]
            c = prev[x - bpp] if x >= bpp else 0
            if f == 1:
                line[x] = (line[x] + a) & 255
            elif f == 2:
                line[x] = (line[x] + b) & 255
            elif f == 3:
                line[x] = (line[x] + (a + b) // 2) & 255
            elif f == 4:
                p = a + b - c
                pa, pb, pc = abs(p - a), abs(p - b), abs(p - c)
                line[x] = (line[x] + (a if pa <= pb and pa <= pc else b if pb <= pc else c)) & 255
        rows.append(bytes(line))
        prev = line
    flat = b"".join(rows)
    if ctype == 3:
        return {"width": w, "height": h, "indexed": True, "pixels": flat, "palette": plte or []}
    px = []
    for k in range(0, len(flat), bpp):
        r, g, b = flat[k:k + 3]
        a = flat[k + 3] if bpp == 4 else 255
        px.append((r, g, b, a))
    return {"width": w, "height": h, "indexed": False, "pixels": px}


def _chunk(kind: bytes, body: bytes) -> bytes:
    return struct.pack(">I", len(body)) + kind + body + struct.pack(">I", zlib.crc32(kind + body))


def write_indexed_png(w: int, h: int, indices: bytes) -> bytes:
    """An indexed PNG whose colour table is a grey ramp (index i is grey i): readers use only
    the indices, so the game's palette is never copied into a pack."""
    raw = b"".join(b"\x00" + indices[y * w:(y + 1) * w] for y in range(h))
    ramp = b"".join(bytes([i, i, i]) for i in range(256))
    return (b"\x89PNG\r\n\x1a\n" + _chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 3, 0, 0, 0))
            + _chunk(b"PLTE", ramp) + _chunk(b"IDAT", zlib.compress(raw, 9)) + _chunk(b"IEND", b""))


def read_palette(path: Path) -> list:
    """The 256-colour palette of an 8-bit BMP (such as the game's tiles.bm2) or an indexed PNG."""
    data = path.read_bytes()
    if data.startswith(b"BM"):
        header = struct.unpack_from("<I", data, 14)[0]
        bits = struct.unpack_from("<H", data, 28)[0]
        if bits != 8:
            raise ValueError(f"{path} is a {bits}-bit BMP; an 8-bit one holds the palette")
        at = 14 + header
        return [[data[at + 4 * i + 2], data[at + 4 * i + 1], data[at + 4 * i]] for i in range(256)]
    png = read_png(data)
    if not png["indexed"]:
        raise ValueError(f"{path} has no palette")
    pal = [list(c) for c in png["palette"]]
    return pal + [[0, 0, 0]] * (256 - len(pal))


def nearest(palette: list, rgb: tuple) -> int:
    """The palette index nearest rgb, never 0 (0 is see-through); the lowest on a tie."""
    return min(range(1, len(palette)),
               key=lambda i: sum((a - b) ** 2 for a, b in zip(palette[i], rgb)))


def _lzw(indices: bytes, min_size: int = 8) -> bytes:
    clear, end = 1 << min_size, (1 << min_size) + 1
    out, acc, nbits = bytearray(), 0, 0
    size = min_size + 1

    def put(code):
        nonlocal acc, nbits
        acc |= code << nbits
        nbits += size
        while nbits >= 8:
            out.append(acc & 255)
            acc >>= 8
            nbits -= 8

    table = {bytes([i]): i for i in range(clear)}
    nxt = end + 1
    put(clear)
    w = b""
    for k in indices:
        wk = w + bytes([k])
        if wk in table:
            w = wk
            continue
        put(table[w])
        if nxt < 4096:
            table[wk] = nxt
            nxt += 1
            if nxt > (1 << size) and size < 12:
                size += 1
        else:
            put(clear)
            table = {bytes([i]): i for i in range(clear)}
            nxt, size = end + 1, min_size + 1
        w = bytes([k])
    if w:
        put(table[w])
    put(end)
    if nbits:
        out.append(acc & 255)
    blocks = bytearray([min_size])
    for k in range(0, len(out), 255):
        part = out[k:k + 255]
        blocks += bytes([len(part)]) + part
    return bytes(blocks + b"\x00")


def write_gif(w: int, h: int, frames: list[bytes], palette: list, delay_cs: int) -> bytes:
    """An animated, looping GIF of index frames in the given palette."""
    pal = b"".join(bytes(_rgb(palette, i)) for i in range(256))
    gif = bytearray(b"GIF89a" + struct.pack("<HHBBB", w, h, 0xF7, 0, 0) + pal)
    gif += b"\x21\xff\x0bNETSCAPE2.0\x03\x01\x00\x00\x00"
    for f in frames:
        gif += b"\x21\xf9\x04\x00" + struct.pack("<H", delay_cs) + b"\x00\x00"
        gif += b"\x2c" + struct.pack("<HHHHB", 0, 0, w, h, 0) + _lzw(f)
    return bytes(gif + b"\x3b")


# --- the commands -------------------------------------------------------------


def load_pack(folder: Path) -> tuple[bool, list, dict]:
    """A pack folder's cosmetic flag, [[banner]] tables and the images they name."""
    import tomllib
    man = tomllib.loads((folder / "manifest.toml").read_text(encoding="utf-8"))
    banners = man.get("banner", [])
    images = {}
    for t in banners:
        p = t.get("frames") if isinstance(t, dict) else None
        if isinstance(p, str) and PATH_RE.match(p) and ".." not in p.split("/") and (folder / p).is_file():
            try:
                png = read_png((folder / p).read_bytes())
            except ValueError:
                continue
            images[p] = {"width": png["width"], "height": png["height"], "indexed": png["indexed"],
                         "pixels_hex": png["pixels"].hex() if png["indexed"] else ""}
    return man.get("cosmetic") is True, banners, images


def split_frames(img: dict) -> list[bytes]:
    w, px = img["width"], bytes.fromhex(img["pixels_hex"])
    return [bytes(px[y * w + f * W + x] for y in range(H) for x in range(W)) for f in range(w // W)]


SAY = {
    "not_cosmetic": "the pack's manifest needs cosmetic = true",
    "too_many": f"a pack holds at most {MAX_BANNERS} banners",
    "bad_field": "check id (1-65535), key (a-z 0-9 - _, up to 32), name (1-32 characters), "
                 "frames (a .png under assets/) and hold (10-255)",
    "duplicate_id": "another banner has the same id",
    "duplicate_key": "another banner has the same key",
    "missing_file": "the frames file isn't in the pack (or isn't a PNG this kit can read)",
    "not_indexed": "the frames file must be an indexed PNG; build it with `banner_kit.py strip`",
    "frame_size": "the strip must be 8 pixels tall and a multiple of 12 wide",
    "frame_count": f"at most {MAX_FRAMES} frames",
    "flashing": f"the brightness swings more than {FLASH_MAX} times a second; "
                "slow it down (a bigger hold) or soften the change",
}


def cmd_check(a) -> int:
    palette = read_palette(Path(a.palette))
    cosmetic, banners, images = load_pack(Path(a.pack))
    r = check_banner_pack(cosmetic, banners, images, palette)
    for v in r["valid"]:
        print(f"ok      banner {v['id']} ({v['key']}): {v['frames']} frames, {v['hold'] * 10} ms each")
    for e in r["invalid"]:
        print(f"invalid banner #{e['index'] + 1}: {SAY[e['reason']]}")
    for wn in r["warnings"]:
        print(f"warning banner {wn['id']}: much of it is close to the team name colours (yellow or blue)")
    if not banners:
        print("no [[banner]] tables in manifest.toml")
    return 1 if r["invalid"] or not banners else 0


def cmd_strip(a) -> int:
    palette = read_palette(Path(a.palette))
    frames = []
    for name in a.frames:
        png = read_png(Path(name).read_bytes())
        if (png["width"], png["height"]) != (W, H):
            print(f"{name}: a frame is {W}x{H}; this is {png['width']}x{png['height']}")
            return 1
        if png["indexed"]:
            frames.append(png["pixels"])
        else:
            frames.append(bytes(0 if p[3] < 128 else nearest(palette, p[:3]) for p in png["pixels"]))
    if not 1 <= len(frames) <= MAX_FRAMES:
        print(f"1 to {MAX_FRAMES} frames, please")
        return 1
    n = len(frames)
    strip = bytes(frames[x // W][y * W + x % W] for y in range(H) for x in range(W * n))
    Path(a.output).write_bytes(write_indexed_png(W * n, H, strip))
    print(f"wrote {a.output}: {n} frames")
    return 0


def cmd_preview(a) -> int:
    """Every valid banner side by side at 1x and 4x, on the dark panel colour, animated."""
    palette = read_palette(Path(a.palette))
    cosmetic, banners, images = load_pack(Path(a.pack))
    r = check_banner_pack(cosmetic, banners, images, palette)
    if not r["valid"]:
        print("no valid banners to preview; run check")
        return 1
    seqs = []
    by_id = {t["id"]: t for t in banners if isinstance(t, dict)}
    for v in r["valid"]:
        seqs.append((split_frames(images[by_id[v["id"]]["frames"]]), v["hold"]))
    bg = nearest(palette, (10, 25, 10))
    z, pad = 4, 4
    cell_w = W + pad + W * z + pad
    gw, gh = pad + cell_w * len(seqs), pad + H * z + pad
    hold = min(h for _, h in seqs)
    loop = 1
    for fr, h in seqs:
        loop = math.lcm(loop, len(fr) * h)
    ticks = min(loop // hold, 240)
    out = []
    for t in range(ticks):
        canvas = bytearray([bg] * (gw * gh))
        for s, (fr, h) in enumerate(seqs):
            f = fr[frame_at(h, len(fr), t * hold * 10)]
            x0 = pad + s * cell_w
            for y in range(H):
                for x in range(W):
                    p = f[y * W + x]
                    if not p:
                        continue
                    canvas[(pad + y) * gw + x0 + x] = p
                    for dy in range(z):
                        row = (pad + y * z + dy) * gw + x0 + W + pad + x * z
                        canvas[row:row + z] = bytes([p]) * z
        out.append(bytes(canvas))
    Path(a.output).write_bytes(write_gif(gw, gh, out, palette, hold))
    print(f"wrote {a.output}: {len(seqs)} banners, {ticks} frames")
    return 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("check", help="check a banner pack folder")
    c.add_argument("pack")
    s = sub.add_parser("strip", help="build an indexed strip from 12x8 frame PNGs")
    s.add_argument("frames", nargs="+")
    s.add_argument("-o", "--output", required=True)
    p = sub.add_parser("preview", help="an animated GIF of a pack's banners")
    p.add_argument("pack")
    p.add_argument("-o", "--output", required=True)
    for x in (c, s, p):
        x.add_argument("--palette", required=True,
                       help="the game's palette: an 8-bit BMP such as tiles.bm2, or an indexed PNG")
    a = ap.parse_args(argv)
    return {"check": cmd_check, "strip": cmd_strip, "preview": cmd_preview}[a.cmd](a)


if __name__ == "__main__":
    sys.exit(main())
