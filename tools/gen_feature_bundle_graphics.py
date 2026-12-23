"""Fixtures and vectors for feature-bundle 0.12.1: graphics slots ([[graphics_slot]]) and their stock pictures.

Writes conformance/fixtures/feature-bundle/gs-*.feature.zip and conformance/vectors/feature-bundle/graphics.json.
Every expected answer is written by hand from the page's Graphics slots section and problem tables. The zips are
built byte for byte the same each run: fixed times, stored entries, and pictures whose image data is in stored
deflate blocks, so no zlib version changes a byte. The one oversize picture is in a deflate stream this file
writes itself. Every name and number is invented.

    python3 tools/gen_feature_bundle_graphics.py [--check]
"""

import hashlib
import json
import struct
import sys
import zlib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FIX = ROOT / "conformance" / "fixtures" / "feature-bundle"
OUT = ROOT / "conformance" / "vectors" / "feature-bundle" / "graphics.json"
SPEC_VERSION = "0.12.1"

FID = "example.beacon-run"
HEAD = ('id = "example.beacon-run"\nversion = "1.0.0"\nname = "Beacon run"\n'
        'summary = "Carry the beacon through every gate before time runs out."\nlicense = "MIT"\n')
REQ_MODULE = '\n[requires]\nserver_api = ">=0.12"\n'
FLAG = '\n[[graphics_slot]]\nid = "flag"\nlabel = "Flag"\nhint = "The flags on the map and on a carrier."\nsheet = "flag"\n'
BEACON = ('\n[[graphics_slot]]\nid = "beacon"\nlabel = "Beacon"\nhint = "The beacon the attackers push along the '
          'route."\nobject = 7000\nmax_width = 96\nmax_height = 96\nstock = "graphics/beacon.bmp"\n')
MODULE_TOML = 'id = "beacon_run"\nname = "Beacon run"\nversion = "1.0.0"\napi = "0.12.0"\n'


def toml(slots, module=True, top=""):
    """A manifest: top holds top-level keys, which must come before the first table."""
    return HEAD + top + ('module = "server/"\n' + REQ_MODULE if module else "") + slots


def slot_out(id, label, hint=None, sheet=None, object=None, max_width=None, max_height=None, stock=None):
    return {"id": id, "label": label, "hint": hint, "sheet": sheet, "object": object, "max_width": max_width,
            "max_height": max_height, "stock": stock}


FLAG_OUT = slot_out("flag", "Flag", hint="The flags on the map and on a carrier.", sheet="flag")
BEACON_OUT = slot_out("beacon", "Beacon", hint="The beacon the attackers push along the route.", object=7000,
                      max_width=96, max_height=96, stock="graphics/beacon.bmp")


def feature_out(slots, module=True):
    return {"id": FID, "version": "1.0.0", "name": "Beacon run",
            "summary": "Carry the beacon through every gate before time runs out.", "license": "MIT",
            "authors": [], "homepage": None, "module": "server/" if module else None, "pack": None,
            "requires": {"server_api": ">=0.12" if module else None, "client_api": None, "server": [],
                         "features": []},
            "uses": {"ledger": None, "store": "none", "scope": ["zone", "arena"], "banners": []},
            "migrate": {}, "owner": None, "pack_settings": {}, "kind": None, "graphics_slots": slots}


# --- pictures, written without zlib's compressor -------------------------------------------------------------

def _stored_zlib(raw):
    """A zlib stream of stored blocks: the same bytes from every zlib."""
    out = bytearray(b"\x78\x01")
    for at in range(0, max(len(raw), 1), 65535):
        part = raw[at:at + 65535]
        last = at + 65535 >= len(raw)
        out += bytes([1 if last else 0]) + struct.pack("<HH", len(part), 0xFFFF ^ len(part)) + part
    return bytes(out + struct.pack(">I", zlib.adler32(raw)))


def _chunk(kind, body):
    return struct.pack(">I", len(body)) + kind + body + struct.pack(">I", zlib.crc32(kind + body))


def png(w, h):
    """A grey 8-bit PNG of w by h."""
    raw = b"".join(b"\x00" + bytes([(x * 7 + y * 3) & 0xFF for x in range(w)]) for y in range(h))
    return (b"\x89PNG\r\n\x1a\n" + _chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 0, 0, 0, 0))
            + _chunk(b"IDAT", _stored_zlib(raw)) + _chunk(b"IEND", b""))


def bmp(w, h, header=40):
    """A 24-bit BMP of w by |h| (negative h: stored top row first), with a header of the given size."""
    row = (w * 3 + 3) // 4 * 4
    pixels = b"".join(bytes(b for x in range(w) for b in ((x * 5) & 0xFF, (y * 9) & 0xFF, 0x60))
                      + b"\x00" * (row - w * 3) for y in range(abs(h)))
    if header == 12:  # the old core header: 16-bit sizes
        info = struct.pack("<IhhHH", 12, w, h, 1, 24)
    else:
        info = struct.pack("<IiiHHIIiiII", header, w, h, 1, 24, 0, len(pixels), 2835, 2835, 0, 0)
    off = 14 + len(info)
    return b"BM" + struct.pack("<IHHI", off + len(pixels), 0, 0, off) + info + pixels


def png_head(w, h):
    """Only a PNG's signature and IHDR chunk, with any width and height."""
    return b"\x89PNG\r\n\x1a\n" + _chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 0, 0, 0, 0))


def bmp_head(header, w, h):
    """Only the 26 bytes a BMP's size is read from: BM, three fields, the header size, width and height."""
    return b"BM" + struct.pack("<IHHI", 26, 0, 0, 26) + struct.pack("<Iii", header, w, h)


def _zero_deflate(n):
    """A raw deflate stream of n zero bytes in one fixed-code block: a literal 0, then copies of 258 at
    distance 1, then literal zeros. Written here so that the fixture is the same with every zlib."""
    bits = []

    def code(value, length):  # Huffman codes go most significant bit first
        bits.extend((value >> (length - 1 - i)) & 1 for i in range(length))

    bits.extend([1, 1, 0])  # BFINAL = 1, BTYPE = 01 (fixed), each field least significant bit first
    code(0x30, 8)  # literal 0
    left = n - 1
    while left >= 258:
        code(0b11000101, 8)  # length symbol 285: 258, no extra bits
        code(0, 5)  # distance code 0: distance 1
        left -= 258
    for _ in range(left):
        code(0x30, 8)
    code(0, 7)  # end of block
    while len(bits) % 8:
        bits.append(0)
    out = bytes(sum(bits[i + k] << k for k in range(8)) for i in range(0, len(bits), 8))
    assert zlib.decompress(out, -15) == b"\x00" * n
    return out


# --- zips ----------------------------------------------------------------------------------------------------

def build_zip(files):
    """A zip with stored entries, except a value given as ("deflate", n): n zero bytes, deflated as above, or as
    ("link", target): an entry whose external attributes mark it as a symbolic link to target."""
    local = bytearray()
    central = bytearray()
    for name, data in files.items():
        if isinstance(data, str):
            data = data.encode()
        mode = 0o100644
        if isinstance(data, tuple) and data[0] == "link":
            mode, data = 0o120777, data[1].encode()
        if isinstance(data, tuple):
            size = data[1]
            body = _zero_deflate(size)
            crc, method = zlib.crc32(b"\x00" * size), 8
        else:
            size, body, crc, method = len(data), data, zlib.crc32(data), 0
        nb = name.encode()
        at = len(local)
        # version 20, no flags, method, time 0, date 1980-01-01 (0x21)
        local += struct.pack("<IHHHHHIIIHH", 0x04034B50, 20, 0, method, 0, 0x21, crc, len(body), size,
                             len(nb), 0) + nb + body
        central += struct.pack("<IHHHHHHIIIHHHHHII", 0x02014B50, 0x0314, 20, 0, method, 0, 0x21, crc, len(body),
                               size, len(nb), 0, 0, 0, 0, mode << 16, at) + nb
    end = struct.pack("<IHHHHIIH", 0x06054B50, 0, 0, len(files), len(files), len(central), len(local), 0)
    return bytes(local + central + end)


CASES = []
ZIPS = {}


def bad(code, where, message):
    return {"valid": False, "code": code, "where": where, "message": message}


def gbad(f, v):
    return bad("bad_graphics_slot", "graphics_slot", f'{f} "{v}" is not allowed in [[graphics_slot]].')


def parse_case(cid, description, text, expect, tags=None):
    c = {"id": cid, "description": description, "section": "graphics-slots", "op": "parse_feature",
         "input": {"feature_toml": text}, "expect": {"ok": expect}}
    if tags:
        c["tags"] = tags
    CASES.append(c)


def check_case(cid, description, files, expect, tags=None, section="graphics-slots"):
    data = build_zip(files)
    name = f"gs-{cid}.feature.zip"
    ZIPS[name] = data
    if expect.get("valid"):
        expect = dict(expect, archive_sha256_hex=hashlib.sha256(data).hexdigest())
        expect = {k: expect[k] for k in ("valid", "archive_sha256_hex", "feature", "module", "pack", "npc_pack")}
    c = {"id": cid, "description": description, "section": section, "op": "check_feature",
         "input": {"archive_file": f"feature-bundle/{name}"}, "expect": {"ok": expect}}
    if tags:
        c["tags"] = tags
    CASES.append(c)


def slot(**members):
    """One [[graphics_slot]] table, members written in the order given (text quoted, numbers bare)."""
    out = "\n[[graphics_slot]]\n"
    for k, v in members.items():
        out += f"{k} = {json.dumps(v) if isinstance(v, str) else v}\n"
    return out


N, S = ["negative"], ["negative", "security"]


def build():
    # --- parse_feature: what is read ---
    parse_case("parse-slots", "A sheet slot and an object slot with a stock picture, read in the manifest's order, "
               "each with every member (null where it gives none).", toml(FLAG + BEACON),
               {"valid": True, "feature": feature_out([FLAG_OUT, BEACON_OUT])})
    parse_case("parse-absent", "Without [[graphics_slot]], graphics_slots is [].", toml(""),
               {"valid": True, "feature": feature_out([])})
    parse_case("parse-hud-sheet", "A sheet slot may name a HUD sheet, from the second table; without hint or stock "
               "those are null.", toml(slot(id="icons", label="Item icons", sheet="icons")),
               {"valid": True, "feature": feature_out([slot_out("icons", "Item icons", sheet="icons")])})
    parse_case("parse-sheet-no-module", "A bundle with no module may have sheet slots (here one with a native "
               "server half).", HEAD + '\n[requires]\nserver = ["ledger>=1"]\n' + FLAG,
               {"valid": True, "feature": dict(feature_out([FLAG_OUT], module=False),
                                               requires={"server_api": None, "client_api": None,
                                                         "server": ["ledger>=1"], "features": []})})
    parse_case("parse-bounds", "The bounds themselves are allowed: object 0 and 32767, a 24-character id, sizes 1 "
               "and 2048, a 48-character label and a 200-character hint.",
               toml(slot(id="a" + "b" * 23, label="L" * 48, hint="h" * 200, object=0, max_width=1,
                         max_height=2048)
                    + slot(id="z9_", label="Z", object=32767, max_width=2048, max_height=1)),
               {"valid": True, "feature": feature_out([
                   slot_out("a" + "b" * 23, "L" * 48, hint="h" * 200, object=0, max_width=1, max_height=2048),
                   slot_out("z9_", "Z", object=32767, max_width=2048, max_height=1)])})
    sixteen = "".join(slot(id=f"s{i}", label="S", object=100 + i, max_width=8, max_height=8) for i in range(16))
    parse_case("parse-sixteen", "Sixteen slots are allowed.", toml(sixteen),
               {"valid": True, "feature": feature_out([slot_out(f"s{i}", "S", object=100 + i, max_width=8,
                                                                max_height=8) for i in range(16)])})

    # --- parse_feature: the table and the count ---
    parse_case("not-array", "graphics_slot must be an array of tables.", toml("", top='graphics_slot = "flag"\n'),
               gbad("graphics_slot", "graphics_slot"), N)
    parse_case("not-array-table", "A single [graphics_slot] table is not an array of tables.",
               toml('\n[graphics_slot]\nid = "flag"\nlabel = "Flag"\nsheet = "flag"\n'),
               gbad("graphics_slot", "graphics_slot"), N)
    parse_case("entry-not-table", "Each entry is a table; for one that is not, the entry's number is the value.",
               toml("", top='graphics_slot = [{ id = "flag", label = "Flag", sheet = "flag" }, "beacon"]\n'),
               gbad("graphics_slot", "2"), N)
    parse_case("too-many", "Seventeen slots: the value is the number of slots.",
               toml(sixteen + slot(id="s16", label="S", object=116, max_width=8, max_height=8)),
               gbad("graphics_slot", "17"), S)

    # --- each member, in order ---
    parse_case("id-missing", "id is required.", toml(slot(label="Flag", sheet="flag")),
               gbad("graphics_slot[1]", "id"), N)
    parse_case("id-type", "id of the wrong type gives the member's name.", toml(slot(id=5, label="Flag",
                                                                                     sheet="flag")),
               gbad("graphics_slot[1]", "id"), N)
    for cid, value, why in (("id-capital", "Flag", "capital letters"), ("id-digit-first", "1flag", "a digit first"),
                            ("id-long", "f" * 25, "25 characters"), ("id-empty", "", "an empty id"),
                            ("id-dash", "team-flag", "a dash")):
        parse_case(cid, f"An id with {why} breaks the rule; the value is reported.",
                   toml(slot(id=value, label="Flag", sheet="flag")), gbad("graphics_slot[1]", value), N)
    parse_case("id-repeat", "Two slots may not share an id; the later one is reported.",
               toml(FLAG + slot(id="flag", label="Flag 2", sheet="wall")), gbad("graphics_slot[2]", "flag"), N)
    parse_case("label-missing", "label is required, before the kind is looked at.", toml(slot(id="flag")),
               gbad("graphics_slot[1]", "label"), N)
    parse_case("label-long", "A label of 49 characters.", toml(slot(id="flag", label="L" * 49, sheet="flag")),
               gbad("graphics_slot[1]", "L" * 49), N)
    parse_case("hint-empty", "A hint given is 1 to 200 characters.", toml(slot(id="flag", label="Flag", hint="",
                                                                              sheet="flag")),
               gbad("graphics_slot[1]", ""), N)
    parse_case("hint-long", "A hint of 201 characters.",
               toml(slot(id="flag", label="Flag", hint="h" * 201, sheet="flag")),
               gbad("graphics_slot[1]", "h" * 201), N)
    parse_case("kind-neither", "A slot with neither sheet nor object reports sheet.",
               toml(slot(id="flag", label="Flag")), gbad("graphics_slot[1]", "sheet"), N)
    parse_case("kind-both", "A slot with both sheet and object reports object.",
               toml(slot(id="flag", label="Flag", sheet="flag", object=7000, max_width=8, max_height=8)),
               gbad("graphics_slot[1]", "object"), N)
    parse_case("sheet-unknown", "sheet names a stock sheet; flags is not one.",
               toml(slot(id="flag", label="Flag", sheet="flags")), gbad("graphics_slot[1]", "flags"), N)
    parse_case("sheet-case", "Sheet names are written in lower case.",
               toml(slot(id="flag", label="Flag", sheet="Flag")), gbad("graphics_slot[1]", "Flag"), N)
    parse_case("sheet-repeat", "Two slots may not replace the same sheet.",
               toml(FLAG + slot(id="flag2", label="Flag 2", sheet="flag")), gbad("graphics_slot[2]", "flag"), N)
    parse_case("sheet-type", "sheet of the wrong type gives the member's name.",
               toml(slot(id="flag", label="Flag", sheet=3)), gbad("graphics_slot[1]", "sheet"), N)
    for cid, value in (("object-over", 32768), ("object-negative", -1)):
        parse_case(cid, f"object {value} is outside 0 to 32767.",
                   toml(slot(id="beacon", label="Beacon", object=value, max_width=8, max_height=8)),
                   gbad("graphics_slot[1]", str(value)), N)
    parse_case("object-float", "object is a whole number: 7000.0 is of the wrong type.",
               toml(slot(id="beacon", label="Beacon", object=7000.0, max_width=8, max_height=8)),
               gbad("graphics_slot[1]", "object"), N)
    parse_case("object-text", "object written as text is of the wrong type.",
               toml(slot(id="beacon", label="Beacon", object="7000", max_width=8, max_height=8)),
               gbad("graphics_slot[1]", "object"), N)
    parse_case("object-repeat", "Two slots may not share an object number.",
               toml(BEACON + slot(id="beacon2", label="Beacon 2", object=7000, max_width=8, max_height=8)),
               gbad("graphics_slot[2]", "7000"), N)
    parse_case("object-no-module", "An object slot needs a module to drive it: bad_requires, at the object.",
               HEAD + '\n[requires]\nserver = ["ledger>=1"]\n' + slot(id="beacon", label="Beacon", object=7000),
               bad("bad_requires", "graphics_slot", "graphics_slot[1].object is only for a bundle with a module."),
               N)
    parse_case("max-missing", "An object slot needs max_width.",
               toml(slot(id="beacon", label="Beacon", object=7000, max_height=8)),
               gbad("graphics_slot[1]", "max_width"), N)
    parse_case("max-height-missing", "An object slot needs max_height.",
               toml(slot(id="beacon", label="Beacon", object=7000, max_width=8)),
               gbad("graphics_slot[1]", "max_height"), N)
    parse_case("max-on-sheet", "A sheet slot takes its size from the sheet: max_width is not allowed.",
               toml(slot(id="flag", label="Flag", sheet="flag", max_width=8)),
               gbad("graphics_slot[1]", "max_width"), N)
    for cid, w, h, v in (("max-zero", 0, 8, "0"), ("max-over", 8, 2049, "2049")):
        parse_case(cid, f"Sizes are 1 to 2048: {v} is outside.",
                   toml(slot(id="beacon", label="Beacon", object=7000, max_width=w, max_height=h)),
                   gbad("graphics_slot[1]", v), N)
    for cid, value, why in (("stock-outside", "assets/beacon.png", "outside graphics/"),
                            ("stock-ending", "graphics/beacon.gif", "with another ending"),
                            ("stock-nested", "graphics/art/beacon.png", "in a subfolder"),
                            ("stock-capital", "graphics/Beacon.png", "breaking the path rules"),
                            ("stock-dotdot", "graphics/../feature.toml", "climbing out")):
        parse_case(cid, f"A stock picture {why} is refused.",
                   toml(slot(id="beacon", label="Beacon", object=7000, max_width=8, max_height=8, stock=value)),
                   gbad("graphics_slot[1]", value), S if "dotdot" in cid else N)
    parse_case("unknown-member", "An unknown member is reported last, by name.",
               toml(slot(id="flag", label="Flag", sheet="flag", colour="red")),
               gbad("graphics_slot[1]", "colour"), N)
    parse_case("first-problem", "Checking stops at the first problem, in slot order: slot 1's unknown member "
               "before slot 2's bad id.",
               toml(slot(id="flag", label="Flag", sheet="flag", colour="red") + slot(id="Beacon", label="B",
                                                                                      sheet="wall")),
               gbad("graphics_slot[1]", "colour"), N)

    # --- check_feature: archives ---
    base = {"feature.toml": toml(FLAG + BEACON), "server/module.toml": MODULE_TOML, "server/main.lua": "-- run\n"}
    module_out = {"id": "beacon_run", "version": "1.0.0", "api": "0.12.0"}
    flag_png = slot(id="flag", label="Flag", hint="The flags on the map and on a carrier.", sheet="flag",
                    stock="graphics/flag.png")
    flag_png_out = dict(FLAG_OUT, stock="graphics/flag.png")
    check_case("archive-valid", "A mode with a flag sheet slot whose stock is a 160x32 PNG and a beacon object slot "
               "whose stock is a 96x96 BMP.",
               dict(base, **{"feature.toml": toml(flag_png + BEACON), "graphics/flag.png": png(160, 32),
                             "graphics/beacon.bmp": bmp(96, 96)}),
               {"valid": True, "feature": feature_out([flag_png_out, BEACON_OUT]), "module": module_out,
                "pack": None, "npc_pack": None})
    check_case("archive-smaller-top-down", "An object's picture may be smaller than its maximum, and a BMP stored "
               "top row first (negative height) counts its height's absolute value: 40x-96 fits 96x96.",
               dict(base, **{"feature.toml": toml(BEACON), "graphics/beacon.bmp": bmp(40, -96)}),
               {"valid": True, "feature": feature_out([BEACON_OUT]), "module": module_out, "pack": None,
                "npc_pack": None})
    check_case("archive-missing", "A slot's stock that is not in the bundle.", base,
               bad("graphics_missing", "graphics/beacon.bmp",
                   'graphics_slot "beacon" names graphics/beacon.bmp, but the bundle has no such file.'), N)
    check_case("archive-undeclared", "A file in graphics/ that no slot names.",
               dict(base, **{"graphics/beacon.bmp": bmp(8, 8), "graphics/spare.png": png(8, 8)}),
               bad("graphics_undeclared", "graphics/spare.png",
                   "graphics/spare.png is in graphics/, but no graphics slot names it."), N)
    check_case("archive-missing-first", "graphics_missing comes before graphics_undeclared.",
               dict(base, **{"graphics/spare.png": png(8, 8)}),
               bad("graphics_missing", "graphics/beacon.bmp",
                   'graphics_slot "beacon" names graphics/beacon.bmp, but the bundle has no such file.'), N)
    check_case("archive-sheet-size", "A sheet slot's picture is exactly its sheet's size: flag is 160x32.",
               dict(base, **{"feature.toml": toml(flag_png + BEACON), "graphics/flag.png": png(160, 33),
                             "graphics/beacon.bmp": bmp(96, 96)}),
               bad("graphics_size", "graphics/flag.png",
                   'graphics/flag.png is 160×33; graphics_slot "flag" takes exactly 160×32.'), N)
    check_case("archive-object-size", "An object slot's picture is at most its maximum.",
               dict(base, **{"graphics/beacon.bmp": bmp(97, 96)}),
               bad("graphics_size", "graphics/beacon.bmp",
                   'graphics/beacon.bmp is 97×96; graphics_slot "beacon" takes at most 96×96.'), N)
    check_case("archive-slot-order", "Pictures are checked in slot order, not zip order.",
               {"feature.toml": toml(flag_png + BEACON), "server/module.toml": MODULE_TOML,
                "server/main.lua": "-- run\n", "graphics/beacon.bmp": bmp(97, 96), "graphics/flag.png": png(1, 1)},
               bad("graphics_size", "graphics/flag.png",
                   'graphics/flag.png is 1×1; graphics_slot "flag" takes exactly 160×32.'), N)
    for cid, data, why in (("image-not-png", b"GIF89a" + bytes(40), "a GIF named .png"),
                           ("image-short", png(8, 8)[:20], "a PNG cut off inside its header"),
                           ("image-zero", png(0, 8), "a PNG 0 pixels wide")):
        check_case(cid, f"Stock pictures are read from their headers: {why} is not readable.",
                   dict(base, **{"feature.toml": toml(slot(id="beacon", label="Beacon", object=7000, max_width=96,
                                                           max_height=96, stock="graphics/beacon.png")),
                                 "graphics/beacon.png": data}),
                   bad("graphics_image", "graphics/beacon.png",
                       "graphics/beacon.png is not a PNG image whose size can be read."), S)
    for cid, data, why in (("bmp-core-header", bmp(8, 8, header=12), "a BMP with the old 12-byte header"),
                           ("bmp-not-bm", b"MB" + bmp(8, 8)[2:], "a BMP without BM"),
                           ("bmp-negative-width", bmp(-8, 8), "a BMP with a negative width")):
        check_case(cid, f"Stock pictures are read from their headers: {why} is not readable.",
                   dict(base, **{"graphics/beacon.bmp": data}),
                   bad("graphics_image", "graphics/beacon.bmp",
                       "graphics/beacon.bmp is not a BMP image whose size can be read."), S)
    png_slot = toml(slot(id="beacon", label="Beacon", object=7000, max_width=96, max_height=96,
                         stock="graphics/beacon.png"))
    png_slot_out = dict(BEACON_OUT, stock="graphics/beacon.png")
    check_case("png-exactly-24", "Exactly the 24 bytes a PNG's size is read from, and nothing after: the size is read "
               "(96x96) and fits.", dict(base, **{"feature.toml": png_slot, "graphics/beacon.png": png(96, 96)[:24]}),
               {"valid": True, "feature": feature_out([png_slot_out]), "module": module_out, "pack": None,
                "npc_pack": None}, ["security"])
    for cid, data, why in (("png-cut-23", png(96, 96)[:23], "a PNG cut at 23 bytes, one short of its height"),
                           ("png-height-zero", png(8, 0), "a PNG 0 pixels high")):
        check_case(cid, f"Stock pictures are read from their headers: {why} is not readable.",
                   dict(base, **{"feature.toml": png_slot, "graphics/beacon.png": data}),
                   bad("graphics_image", "graphics/beacon.png",
                       "graphics/beacon.png is not a PNG image whose size can be read."), S)
    check_case("png-width-max", "A PNG's width is unsigned: 0xFFFFFFFF is read as 4294967295, and does not fit.",
               dict(base, **{"feature.toml": png_slot, "graphics/beacon.png": png_head(0xFFFFFFFF, 8)}),
               bad("graphics_size", "graphics/beacon.png",
                   'graphics/beacon.png is 4294967295×8; graphics_slot "beacon" takes at most 96×96.'), S)
    for cid, data, why in (("bmp-cut-25", bmp(8, 8)[:25], "a BMP cut at 25 bytes, one short of its height"),
                           ("bmp-height-min", bmp_head(40, 8, -2147483648),
                            "a BMP of height -2147483648, which has no absolute value in 32 bits"),
                           ("bmp-height-zero", bmp_head(40, 8, 0), "a BMP of height 0")):
        check_case(cid, f"Stock pictures are read from their headers: {why} is not readable.",
                   dict(base, **{"graphics/beacon.bmp": data}),
                   bad("graphics_image", "graphics/beacon.bmp",
                       "graphics/beacon.bmp is not a BMP image whose size can be read."), S)
    check_case("bmp-header-huge", "A BMP header size of 0xFFFFFFFF is at least 40, and is never used to read further: "
               "the 26 bytes give 8x8, which fits.", dict(base, **{"graphics/beacon.bmp": bmp_head(0xFFFFFFFF, 8, 8)}),
               {"valid": True, "feature": feature_out([BEACON_OUT]), "module": module_out, "pack": None,
                "npc_pack": None}, ["security"])
    check_case("graphics-symlink", "A stock picture that is a symbolic link.",
               dict(base, **{"graphics/beacon.bmp": ("link", "../feature.toml")}),
               bad("symlink", "graphics/beacon.bmp",
                   "graphics/beacon.bmp is a symbolic link; bundles may not contain links."), S, "archive-problems")
    for cid, path, why in (("graphics-parent", "graphics/../beacon.bmp", "a parent reference"),
                           ("graphics-capital", "graphics/Beacon.bmp", "a capital letter")):
        check_case(cid, f"A graphics/ path with {why}.", dict(base, **{path: bmp(8, 8)}),
                   bad("unsafe_path", path, "{p} is not a valid bundle path: use relative paths with \"/\" and only lowercase letters, digits, \".\", \"_\" and \"-\".".format(p=path)), S, "paths")
    check_case("file-type", "Only PNG and BMP files in graphics/.", dict(base, **{"graphics/beacon.jpg": b"\xff\xd8"}),
               bad("file_type", "graphics/beacon.jpg",
                   "graphics/beacon.jpg has a file type bundles may not contain there."), N, "file-types")
    check_case("file-nested", "Nothing nested in graphics/.", dict(base, **{"graphics/art/beacon.bmp": bmp(8, 8)}),
               bad("file_type", "graphics/art/beacon.bmp",
                   "graphics/art/beacon.bmp has a file type bundles may not contain there."), N, "file-types")
    many = dict(base, **{f"graphics/p{i:02}.png": png(1, 1) for i in range(17)})
    check_case("too-many-files", "Seventeen files in graphics/.", many,
               bad("too_many_files", "graphics/",
                   "The bundle has 17 files in graphics/; bundles may have at most 16 there."), S, "limits")
    check_case("file-too-large", "A picture one byte over 1 MiB, by its declared size.",
               dict(base, **{"graphics/beacon.bmp": ("deflate", 1048577)}),
               bad("file_too_large", "graphics/beacon.bmp",
                   "graphics/beacon.bmp is 1048577 bytes; it may be at most 1048576 bytes."), S, "limits")


def render():
    CASES.clear()
    ZIPS.clear()
    build()
    doc = {"$schema": "../../schema/vectors.schema.json", "spec": "feature-bundle", "spec_version": SPEC_VERSION,
           "description": "Graphics slots (0.12.0, vectors 0.12.1): [[graphics_slot]] in feature.toml, and the stock pictures "
                          "in graphics/ that slots name.", "cases": CASES}
    return json.dumps(doc, indent=2, ensure_ascii=False) + "\n", dict(ZIPS)


if __name__ == "__main__":
    text, zips = render()
    if "--check" in sys.argv:
        stale = [n for n, d in zips.items() if not (FIX / n).exists() or (FIX / n).read_bytes() != d]
        if stale or not OUT.exists() or OUT.read_text() != text:
            sys.exit("feature-bundle graphics vectors are out of date: run python3 tools/gen_feature_bundle_graphics.py")
        print("ok")
    else:
        for n, d in zips.items():
            (FIX / n).write_bytes(d)
        OUT.write_text(text)
        print(f"wrote {OUT.name}, {len(CASES)} cases, {len(zips)} fixtures")
