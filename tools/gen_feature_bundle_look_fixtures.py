"""Fixtures for feature-bundle 0.11.1: a bundle whose pack's [[setting]] the pack format refused.

Writes conformance/fixtures/feature-bundle/look-owner-setting-refused.feature.zip, the fixture the
look-owner-setting-refused case of conformance/vectors/feature-bundle/look.json names. The zip is
built byte for byte the same each run (stored entries and fixed times, as the base fixture), so
--check can compare them. The base is look-owner-valid.feature.zip, read as it is: the pack's
manifest gives its banner setting a `from` that names no variant set, which the pack format
refuses without refusing the pack (its Look section), leaving the pack no look settings, so each
look. key of the bundle's [owner] is owner_mismatch. Every name and number is invented.

    python3 tools/gen_feature_bundle_look_fixtures.py [--check]
"""

import hashlib
import io
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FIX = ROOT / "conformance" / "fixtures" / "feature-bundle"

BASE = "look-owner-valid.feature.zip"
OUT = "look-owner-setting-refused.feature.zip"
PACK = "pack/example.duel-hud-1.3.0.zip"

# The base pack's banner setting, with a `from` naming no variant set of the pack.
FROM_OLD = b'from = "banner"\n'
FROM_NEW = b'from = "grid"\n'


def build_zip(files):
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_STORED) as z:
        for path in files:
            data = files[path]
            if isinstance(data, str):
                data = data.encode()
            info = zipfile.ZipInfo(path, date_time=(1980, 1, 1, 0, 0, 0))
            info.compress_type = zipfile.ZIP_STORED
            info.external_attr = 0o644 << 16
            z.writestr(info, data)
    return buf.getvalue()


def build():
    base = zipfile.ZipFile(FIX / BASE)
    assert base.namelist() == ["feature.toml", PACK], base.namelist()
    feature = base.read("feature.toml")
    pack = zipfile.ZipFile(io.BytesIO(base.read(PACK)))
    files = {name: pack.read(name) for name in pack.namelist()}
    manifest = files["manifest.toml"]
    assert manifest.count(FROM_OLD) == 1
    files["manifest.toml"] = manifest.replace(FROM_OLD, FROM_NEW)
    new_pack = build_zip(files)
    old_sha = hashlib.sha256(base.read(PACK)).hexdigest().encode()
    new_sha = hashlib.sha256(new_pack).hexdigest().encode()
    assert feature.count(old_sha) == 1
    feature = feature.replace(old_sha, new_sha)
    return build_zip({"feature.toml": feature, PACK: new_pack})


if __name__ == "__main__":
    data = build()
    if "--check" in sys.argv:
        if not (FIX / OUT).exists() or (FIX / OUT).read_bytes() != data:
            sys.exit("feature-bundle look fixtures are out of date: "
                     "run python3 tools/gen_feature_bundle_look_fixtures.py")
        print("ok")
    else:
        (FIX / OUT).write_bytes(data)
        print(f"wrote {OUT}")
