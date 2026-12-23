"""Shared helpers for zone-link arena_content answers in vector files.

Since zone-link 0.19.0 an arena_content answer always has npc_pack. Generators that replay a case written
before 0.19.0 into a later file give its answers npc_pack null with `with_npc_pack`, and a test checks with
`missing_npc_pack` that no answer in a 0.19.0+ file lacks it.
"""

# Every member an arena_content answer written before 0.19.0 has. with_npc_pack fills only answers with all
# of them, so it never touches another result that merely shares a few.
CONTENT_KEYS = frozenset({"arena", "settings", "map", "pending_map", "files", "pack", "features"})

# The members that mark an object as an arena_content answer: no other zone-link result has pending_map
# beside arena and settings. The guard keys on these, not on CONTENT_KEYS, so an answer that also lacks
# another member is still found.
CONTENT_SIGNATURE = frozenset({"arena", "settings", "pending_map"})


def is_content_answer(x):
    return isinstance(x, dict) and CONTENT_SIGNATURE <= set(x)


def with_npc_pack(x):
    """Give each pre-0.19.0 arena_content answer under x npc_pack null, placed after pack. Changes x."""
    if isinstance(x, dict):
        for v in x.values():
            with_npc_pack(v)
        if CONTENT_KEYS <= set(x) and "npc_pack" not in x:
            items = list(x.items())
            x.clear()
            for k, v in items:
                x[k] = v
                if k == "pack":
                    x["npc_pack"] = None
    elif isinstance(x, list):
        for v in x:
            with_npc_pack(v)


def missing_npc_pack(x, path=""):
    """Paths of the arena_content answers under x that lack npc_pack."""
    out = []
    if isinstance(x, dict):
        if is_content_answer(x) and "npc_pack" not in x:
            out.append(path or "/")
        for k, v in x.items():
            out += missing_npc_pack(v, f"{path}/{k}")
    elif isinstance(x, list):
        for i, v in enumerate(x):
            out += missing_npc_pack(v, f"{path}/{i}")
    return out
