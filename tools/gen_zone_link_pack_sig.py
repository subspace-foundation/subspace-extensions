#!/usr/bin/env python3
"""Fixtures and vectors for zone-link 0.42.1: the pack signature files that Applying, Rollback and remove_feature
keep beside the zone's pack archives, and which installed features vouch for each.

Writes conformance/fixtures/zone-link/psf-*.feature.zip and conformance/vectors/zone-link/pack-signature-files.json.
Each case is an existing case of the same op with the bundles changed, so its frames and `after` are that case's,
with the new bundles' hashes; only `pack_signature_files` is new. Those files come from the model below of
Applying's rules, not from the expected answers. The bundles are zone-link's beacon fixtures with a pack signature
added in pack/, made with pack-format's invented keys A and B (gen_pack_signature_vectors.py). The bundle signatures
are by the published test key, as in gen_zone_link_npc.py. Every name and number is invented.

    python3 tools/gen_zone_link_pack_sig.py [--check]
"""

from __future__ import annotations

import copy
import hashlib
import json
import sys
import tomllib
import zipfile
from io import BytesIO
from pathlib import Path

import genargs  # noqa: E402
from gen_feature_bundle_graphics import build_zip
from gen_pack_signature_vectors import KEY_A, KEY_B, SEED_A, SEED_B, pack_message, sign, signature_file, \
    verify_pack_signature

ROOT = Path(__file__).resolve().parents[1]
FIX = ROOT / "conformance" / "fixtures"
VEC = ROOT / "conformance" / "vectors" / "zone-link"
OUT = VEC / "pack-signature-files.json"
SPEC_VERSION = "0.42.1"
SITE = "https://subspacefoundation.com/features/"

# --------------------------------------------------------------------------------------------- bundle signatures

# Signatures by the published test key (conformance/test-keys/test-fixtures-look.key) over each archive's hash.
# Ed25519 signatures are deterministic, so they are kept here and made with openssl only for a new archive.
TEST_KEY = ROOT / "conformance" / "test-keys" / "test-fixtures-look.key"
TEST_PUB = "b35975e6bf4132db218df12e1f400b0fc4a522f281876a26b0ace680051da6be"
SIGS: dict[str, str] = {
    "1320fa5ef9664b896ee725d75c49fad8e27a541cf78bd83eb5b9c895e429f8e9":
        "4bb7bddf372d99b002a4efe65fd916ee83979156079069f52abcfea8cd790ff1"
        "78dee239ef7be0ec1789f4bedc3159d49d8ba358676644ab2bf4ceaf54fed500",
    "7c8056807553ad52e2604c025be74ffa5250a41f658c884d0abf4379266f5bc2":
        "31a8ad94765d062a701dfd9a6745fc9347d99072b415ce0e722a1cb2d5e9fb8f"
        "fd4533a0e8c0092f8504eb8ab365116eab53cf609a3a455c0d8792a8cdae5004",
    "7ccb9157368951b19d2f70a86eeeeb9e45c360d8701fd562ad7ebfe459dea3b2":
        "773bcd52424687a6ec022950b1abb87d3fb5dda27241ac9d0bfffdc0428917bc"
        "cdca4b3686af288b68fe37cdff3674546756722442e96f2c103b29d10e559400",
    "90cc53b4c8cb7736dd60b6509de20d6f3da7c14e5fdb78d62ee37d7f7bfe6a0e":
        "62129b6621d73892a73d0dd15383392b5172fe3474cd9c0554e7ce12ad2323aa"
        "b818ee2ecc524460a2a3f5f38dd0c18cee7871920abc2c8cd4ed6a09654edf0b",
    "c76eb57c8f300717955a02a68b70d7f10e06eff488997d74f5e9ec5609e7d0a3":
        "00846433d42c49b26b6b57aa5e5f2408e4cbc59d508bf35f1ffedc98070f2b5b"
        "7516add1c1c089f1b30b7c7d4ac99e90f088b88aa86a932854df2a9280d96a0f",
    "e237a9094889ce30fcca800b5f693260cabad5fd939e1b7dd38e85ff40ac63cb":
        "c5b92597a2e6c34325f528d36a214b027b95e6a74d510423d57142ac87907e70"
        "9cbf9365e2f04f98a09fd2d088df2ecfdbb9903602327dcdfc59ae4d5bb1e302",
    "ee09632e10564ae448558e4f7f61a33e440e2f6ce0c197a5a023746941ea579d":
        "29b0178ede76aae2b057f54222bd70d1c0650da2a8b4213069e520ead86af862"
        "e9a6dbde2e5269f7c65326f611e70ef34ce32b8a18489a8e3bb65829a4c81400",
}


def bundle_signature(sha: str) -> str:
    if sha not in SIGS:
        import subprocess
        import tempfile
        with tempfile.NamedTemporaryFile() as msg:
            msg.write(f"feature-bundle/1 sign\n{sha}\n".encode())
            msg.flush()
            SIGS[sha] = subprocess.run(["openssl", "pkeyutl", "-sign", "-rawin", "-inkey", str(TEST_KEY),
                                        "-in", msg.name], check=True, capture_output=True).stdout.hex()
        print(f"new signature for {sha}: add it to SIGS", file=sys.stderr)
    return f"feature-bundle-signature 1\nkey {TEST_PUB}\nsig {SIGS[sha]}\n"


# ------------------------------------------------------------------------------------------------------ bundles

ZIPS: dict[str, bytes] = {}


def read_zip(data: bytes) -> dict[str, bytes]:
    with zipfile.ZipFile(BytesIO(data)) as z:
        return {n: z.read(n) for n in z.namelist()}


def manifest(data: bytes) -> dict:
    return tomllib.loads(read_zip(data)["feature.toml"].decode("utf-8"))


def pack_of(data: bytes) -> tuple[str, bytes]:
    """The bundle's pack: its signature file's name, and its archive."""
    pack = manifest(data)["pack"]
    return f"{pack['id']}-{pack['version']}.pack.sig", read_zip(data)[f"pack/{pack['id']}-{pack['version']}.zip"]


def signed(name: str, source: str, seed: bytes, key: bytes, tamper: bool = False) -> str:
    """source (a zone-link fixture) with its pack's signature added in pack/; tamper flips a bit of the signature,
    so it fails as bad_signature."""
    files = read_zip((FIX / "zone-link" / source).read_bytes())
    sig_name, archive = pack_of((FIX / "zone-link" / source).read_bytes())
    sig = bytearray(sign(seed, pack_message(hashlib.sha256(archive).digest())))
    if tamper:
        sig[40] ^= 0x01
    files[f"pack/{sig_name}"] = signature_file(key, bytes(sig))
    ZIPS[f"psf-{name}.feature.zip"] = build_zip(files)
    return f"psf-{name}.feature.zip"


def data_of(fixture: str) -> bytes:
    return ZIPS[fixture] if fixture in ZIPS else (FIX / "zone-link" / fixture).read_bytes()


def sha_of(fixture: str) -> str:
    return hashlib.sha256(data_of(fixture)).hexdigest()


def carried(fixture: str) -> tuple[str, str | None]:
    """The bundle's pack signature file name, and its text when it verifies (None when it has none or it fails):
    feature-bundle's The pack's signature, with the key the file names as the one trusted key."""
    data = data_of(fixture)
    sig_name, archive = pack_of(data)
    text = read_zip(data).get(f"pack/{sig_name}")
    if text is None:
        return sig_name, None
    text = text.decode("utf-8")
    key = text.split("\n")[1].removeprefix("key ")
    return sig_name, text if verify_pack_signature(archive, text, [key])["valid"] else None


VOICE = "beacon-voice-1.0.0.feature.zip"  # example.beacon-voice 1.0.0, pack example.beacon-hud 1.0.0, no module
SKIN = "beacon-skin-1.0.0.feature.zip"  # example.beacon-skin 1.0.0, the same pack archive, no module
SKIN_11 = "beacon-skin-1.1.0.feature.zip"  # example.beacon-skin 1.1.0, pack example.beacon-hud 1.1.0
RUN = "beacon-run-0.2.0.feature.zip"  # example.beacon-run 0.2.0, a module, pack example.beacon-hud 0.2.0
VOICE_A = signed("voice-a", VOICE, SEED_A, KEY_A)
VOICE_B = signed("voice-b", VOICE, SEED_B, KEY_B)
VOICE_BAD = signed("voice-bad", VOICE, SEED_A, KEY_A, tamper=True)
SKIN_A = signed("skin-a", SKIN, SEED_A, KEY_A)
SKIN_11_A = signed("skin-1.1.0-a", SKIN_11, SEED_A, KEY_A)
RUN_A = signed("run-a", RUN, SEED_A, KEY_A)

HUD_10, HUD_11, HUD_02 = "example.beacon-hud-1.0.0.pack.sig", "example.beacon-hud-1.1.0.pack.sig", \
    "example.beacon-hud-0.2.0.pack.sig"
# A file the operator placed: well formed, by key B, over another archive. No feature vouches for it.
OPERATOR = signature_file(KEY_B, sign(SEED_B, pack_message(hashlib.sha256(b"an operator's own copy").digest())))

# -------------------------------------------------------------------------------------------------------- model


def apply_files(before: dict, op: str, fid: str, installed: list[tuple[str, str]], fixture: str | None,
                ok: bool) -> dict:
    """zone-link's Applying, Rollback and remove_feature for the signature files. installed: (feature id, bundle
    fixture) before the op; fixture: the bundle an install or update brings. A rolled-back op changes nothing."""
    files = copy.deepcopy(before)
    if not ok:
        return files
    uses = {f: pack_of(data_of(b))[0] for f, b in installed}

    def end_vouching(name):
        if name in files and fid in files[name]["vouchers"]:
            files[name]["vouchers"].remove(fid)

    def archive_goes(name, others):
        # The archive goes when no installed feature uses it; its signature file goes with it.
        if name in files and not any(uses[o] == name for o in others):
            del files[name]

    if op == "remove_feature":
        name = uses[fid]
        end_vouching(name)
        others = [f for f in uses if f != fid]
        archive_goes(name, others)
        return files
    if op == "install_arena_feature":  # an installed feature, one more arena, nothing fetched
        return files
    name, text = carried(fixture)
    if op == "update_feature" and uses[fid] != name:
        end_vouching(uses[fid])  # the old archive's file stays until that archive goes
        archive_goes(uses[fid], [f for f in uses if f != fid])
    end_vouching(name)
    if text is not None:
        vouchers = files[name]["vouchers"] if name in files else []
        files[name] = {"text": text, "vouchers": sorted(vouchers + [fid])}
    elif name in files and not files[name]["vouchers"]:
        del files[name]
    return dict(sorted(files.items()))


# -------------------------------------------------------------------------------------------------------- cases

CASES: list[dict] = []


def template(file: str, cid: str) -> dict:
    cases = json.loads((VEC / file).read_text(encoding="utf-8"))["cases"]
    return copy.deepcopy(next(c for c in cases if c["id"] == cid))


def resha(node, old: str, new: str):
    """The template's answer with one bundle's hash replaced by another's."""
    return json.loads(json.dumps(node).replace(old, new))


def installed_entry(fixture: str, arenas=("duel",)) -> dict:
    return {"bundle_file": f"zone-link/{fixture}", "scope": "arena", "arenas": list(arenas), "pack_required": True,
            "settings": {a: {} for a in arenas}}


def listed(case_file: str, cid: str, fid: str) -> dict:
    """A feature's list_features entry as a template case shows it after its op."""
    return next(f for f in template(case_file, cid)["expect"]["ok"]["after"]["features"] if f["id"] == fid)


def current_owner_answers(node):
    """An owner answer from a vector file written before 0.19.0, as this page's version writes it: arena_content
    with npc_pack (since 0.19.0), and each owner feature entry with graphics and graphics_name (since 0.29.0), as
    the Harness operations say such an answer compares."""
    if isinstance(node, list):
        for x in node:
            current_owner_answers(x)
    elif isinstance(node, dict):
        if "pending_map" in node and "npc_pack" not in node:
            items = list(node.items())
            at = [k for k, _ in items].index("pack") + 1
            node.clear()
            node.update(items[:at] + [("npc_pack", None)] + items[at:])
        if {"state", "error", "sha256", "settings"} <= set(node) and "status" not in node:
            node.setdefault("graphics", {})
            node.setdefault("graphics_name", None)
        for v in node.values():
            current_owner_answers(v)


def fid_of(fixture: str) -> str:
    return manifest(data_of(fixture))["id"]


def add(cid: str, description: str, case: dict, op: str, fid: str, installed: list[str], fixture: str | None,
        before: dict, ok: bool = True, tags: list[str] | None = None):
    inp = case["input"]
    inp["pack_signature_files"] = before
    after = case["expect"]["ok"]["after"]
    after["pack_signature_files"] = apply_files(before, op, fid, [(fid_of(b), b) for b in installed], fixture, ok)
    out = {"id": cid, "description": description, "section": case["section"], "op": case["op"],
           "input": inp, "expect": case["expect"]}
    if tags:
        out["tags"] = tags
    CASES.append(out)


def fetching(case: dict, fixture: str, old_sha: str):
    """Point the template's request at fixture, signed by the test key, with only that url to fetch."""
    inp = case["input"]
    args = inp["request"]["args"]
    url = SITE + fixture
    sha = sha_of(fixture)
    inp["keys"] = [TEST_PUB]
    inp["fetch"] = {url: {"archive_file": f"zone-link/{fixture}"}}
    args.update(url=url, sha256=sha, signature=bundle_signature(sha))
    case["expect"] = resha(case["expect"], old_sha, sha)
    for member in ("start_errors", "load_errors"):
        if member in inp:
            inp[member] = resha(inp[member], old_sha, sha)
    return case


VOICE_SHA, SKIN_SHA, SKIN_11_SHA, RUN_SHA = (sha_of(f) for f in (VOICE, SKIN, SKIN_11, RUN))


def install_voice(fixture: str, installed: list[str] = ()) -> dict:
    """install-pack-native-required (example.beacon-voice, Required, in duel) with fixture, after installed."""
    case = fetching(template("features.json", "install-pack-native-required"), fixture, VOICE_SHA)
    case["input"]["installed"] = [installed_entry(b) for b in installed]
    after = case["expect"]["ok"]["after"]
    after["features"] = [resha(listed("features.json", "update-pack-only", "example.beacon-skin"), SKIN_11_SHA,
                               sha_of(b)) | {"version": "1.0.0", "pack": SKIN_PACK} for b in installed] + \
        after["features"]
    return case


SKIN_PACK = {"id": "example.beacon-hud", "version": "1.0.0",
             "sha256": hashlib.sha256(pack_of(data_of(SKIN))[1]).hexdigest(), "required": True}


def voice_listed(fixture: str) -> dict:
    return resha(listed("features.json", "install-pack-native-required", "example.beacon-voice"), VOICE_SHA,
                 sha_of(fixture))


def build():
    CASES.clear()
    a10 = carried(VOICE_A)[1]
    b10 = carried(VOICE_B)[1]
    skin_a10 = carried(SKIN_A)[1]

    # --- install: the bundle's file is written, or none is ---
    add("psf-install-writes", "An install whose bundle's pack signature verifies writes the file beside the archive; "
        "the feature vouches for it.", install_voice(VOICE_A), "install_feature", "example.beacon-voice", [],
        VOICE_A, {})
    add("psf-install-replaces-operator", "A verified file replaces one the operator placed, which no feature "
        "vouches for.", install_voice(VOICE_A), "install_feature", "example.beacon-voice", [], VOICE_A,
        {HUD_10: {"text": OPERATOR, "vouchers": []}})
    add("psf-install-none-removes-operator", "An install whose bundle has no pack signature removes a file no "
        "feature vouches for.", install_voice(VOICE), "install_feature", "example.beacon-voice", [], VOICE,
        {HUD_10: {"text": OPERATOR, "vouchers": []}})
    add("psf-install-bad-removes-operator", "An install whose bundle's pack signature fails (bad_signature) writes "
        "none, installs the bundle as unsigned, and removes a file no feature vouches for.",
        install_voice(VOICE_BAD), "install_feature", "example.beacon-voice", [], VOICE_BAD,
        {HUD_10: {"text": OPERATOR, "vouchers": []}}, tags=["negative"])

    # --- a shared archive: the file stays while any installed feature using it vouches ---
    held = {HUD_10: {"text": skin_a10, "vouchers": ["example.beacon-skin"]}}
    add("psf-shared-bad-keeps", "Another installed feature using the same archive vouches for its file: an install "
        "whose pack signature fails leaves it, and its vouchers.", install_voice(VOICE_BAD, [SKIN_A]),
        "install_feature", "example.beacon-voice", [SKIN_A], VOICE_BAD, held, tags=["negative"])
    add("psf-shared-none-keeps", "Another installed feature using the same archive vouches for its file: an install "
        "with no pack signature leaves it.", install_voice(VOICE, [SKIN_A]), "install_feature",
        "example.beacon-voice", [SKIN_A], VOICE, held)
    add("psf-shared-valid-adds", "A verified file from a second feature using the same archive replaces the file "
        "there, and both features vouch for it.", install_voice(VOICE_B, [SKIN_A]), "install_feature",
        "example.beacon-voice", [SKIN_A], VOICE_B, held)

    # --- remove_feature: the vouching ends; the file goes with the archive ---
    both = {HUD_10: {"text": b10, "vouchers": ["example.beacon-skin", "example.beacon-voice"]}}
    case = template("features.json", "remove-pack-only")
    case["input"]["keys"] = [TEST_PUB]
    case["input"]["installed"] = [installed_entry(SKIN_A), installed_entry(VOICE_B)]
    case = resha(case, SKIN_SHA, sha_of(SKIN_A))
    case["expect"]["ok"]["after"]["features"] = [voice_listed(VOICE_B)]
    add("psf-remove-one-of-two", "Removing one of two features that vouch for a file leaves the file, with the "
        "other as its voucher.", case, "remove_feature", "example.beacon-skin", [SKIN_A, VOICE_B], None, both)

    case = template("features.json", "remove-pack-only")
    case["input"]["keys"] = [TEST_PUB]
    case["input"]["installed"] = [installed_entry(SKIN_A), installed_entry(VOICE)]
    case = resha(case, SKIN_SHA, sha_of(SKIN_A))
    case["expect"]["ok"]["after"]["features"] = [voice_listed(VOICE)]
    add("psf-remove-archive-stays", "Removing the only feature that vouches for a file ends its vouching; the "
        "archive stays, as another installed feature uses it, and so does the file, with no voucher.", case,
        "remove_feature", "example.beacon-skin", [SKIN_A, VOICE], None, held)

    case = template("features.json", "remove-pack-only")
    case["input"]["keys"] = [TEST_PUB]
    case["input"]["installed"] = [installed_entry(SKIN_A)]
    case = resha(case, SKIN_SHA, sha_of(SKIN_A))
    add("psf-remove-last", "Removing the last feature that uses the archive deletes the archive, and its signature "
        "file with it.", case, "remove_feature", "example.beacon-skin", [SKIN_A], None, held)

    # --- update_feature: a pack change, and an update that brings none ---
    case = fetching(template("features.json", "update-pack-only"), SKIN_11_A, SKIN_11_SHA)
    case["input"]["installed"] = [installed_entry(SKIN_A), installed_entry(VOICE)]
    case["expect"]["ok"]["after"]["features"].append(voice_listed(VOICE))
    case["expect"]["ok"]["after"]["audit"][0]["sha256"] = sha_of(SKIN_11_A)
    add("psf-update-pack-change", "An update to another pack writes the new archive's verified file, and ends the "
        "feature's vouching for the old archive's file, which stays while another installed feature uses that "
        "archive.", case, "update_feature", "example.beacon-skin", [SKIN_A, VOICE], SKIN_11_A, held)

    case = fetching(template("features.json", "update-pack-only"), SKIN_11, SKIN_11_SHA)
    case["input"]["installed"] = [installed_entry(SKIN)]
    add("psf-update-none-removes-operator", "An update whose bundle has no pack signature removes a file beside "
        "its archive that no feature vouches for, as an install does.", case, "update_feature",
        "example.beacon-skin", [SKIN], SKIN_11, {HUD_11: {"text": OPERATOR, "vouchers": []}})

    # --- rollback: the file as it was, or its absence ---
    for cid, before, description in (
            ("psf-rollback-absent", {}, "An install whose verified file was written, rolled back when its module "
             "does not start: the zone holds no file, as before."),
            ("psf-rollback-restores", {HUD_02: {"text": OPERATOR, "vouchers": []}}, "An install that replaced a "
             "file the operator placed, rolled back when its module does not start: the operator's file is back.")):
        case = fetching(template("features.json", "install-start-failed"), RUN_A, RUN_SHA)
        add(cid, description, case, "install_feature", "example.beacon-run", [], RUN_A, before, ok=False,
            tags=["negative"])

    # --- install_arena_feature of an installed feature: nothing fetched, the file left alone ---
    case = template("owner-features.json", "install-shared")
    current_owner_answers(case["expect"])
    add("psf-arena-install-leaves", "install_arena_feature of a feature already installed, in one more arena, "
        "fetches nothing and leaves the file beside its archive alone, though its bundle has none.", case,
        "install_arena_feature", "example.flag-duel", [c["bundle_file"].removeprefix("zone-link/")
                                                       for c in case["input"]["installed"]], None,
        {HUD_02: {"text": OPERATOR, "vouchers": []}})
    assert a10 == carried(VOICE_A)[1] and skin_a10 == a10, "keys A sign one archive the same way"


def document() -> dict:
    build()
    return {"$schema": "../../schema/vectors.schema.json", "spec": "zone-link", "spec_version": SPEC_VERSION,
            "description": "The pack signature files beside the zone's pack archives: which installs, updates and "
                           "removals write, keep or remove them, which features vouch for each, and rollback "
                           "putting each back.", "cases": CASES}


def outputs() -> dict[Path, str | bytes]:
    doc = document()
    out: dict[Path, str | bytes] = {FIX / "zone-link" / n: b for n, b in sorted(ZIPS.items())}
    out[OUT] = json.dumps(doc, indent=2, ensure_ascii=False) + "\n"
    return out


if __name__ == "__main__":
    sys.exit(genargs.run(outputs, "gen_zone_link_pack_sig.py"))
