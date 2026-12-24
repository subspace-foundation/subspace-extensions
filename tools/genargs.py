"""The command line every generator in tools/ shares: an optional --check, and nothing else.

A generator gives run() a function that returns what it writes, {path: bytes or text}, text being written as
UTF-8 with the newlines as given, so every platform writes the same bytes. Without arguments run() writes the
files; with --check it only compares them and never writes; any other argument is refused before anything is
built or written, so a mistyped --check cannot write.
"""

import sys
from pathlib import Path


def as_bytes(data):
    return data.encode("utf-8") if isinstance(data, str) else data


def run(outputs, script, argv=None):
    """Write outputs(), or with --check compare it. Returns the exit status: 0, or 1 with a message on stderr when
    an argument is unknown or (--check) a file is missing or differs."""
    argv = sys.argv[1:] if argv is None else argv
    unknown = [a for a in argv if a != "--check"]
    if unknown:
        print(f"unknown argument {unknown[0]!r}: the only one is --check", file=sys.stderr)
        return 1
    files = {Path(p): as_bytes(d) for p, d in outputs().items()}
    if "--check" in argv:
        stale = [p.name for p, d in files.items() if not p.exists() or p.read_bytes() != d]
        if stale:
            print(f"out of date: {', '.join(stale)} (run python3 tools/{script})", file=sys.stderr)
            return 1
        print("ok")
        return 0
    for p, d in files.items():
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(d)
    print(f"wrote {len(files)} file(s): {', '.join(p.name for p in files)}")
    return 0
