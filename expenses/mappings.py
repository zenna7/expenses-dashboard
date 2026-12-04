"""Load TOML mapping files (e.g. merchant groupings).

Format:
    [groups]    group name -> list of exact raw names (case-insensitive)
    [patterns]  group name -> list of regexes (case-insensitive)
"""
import tomllib
from pathlib import Path

EMPTY = {"groups": {}, "patterns": {}}


def load_mapping(path):
    """Return {"groups": ..., "patterns": ...}; empty if the file doesn't exist."""
    path = Path(path)
    if not path.exists():
        return {"groups": {}, "patterns": {}}
    with open(path, "rb") as f:
        data = tomllib.load(f)
    return {"groups": data.get("groups", {}), "patterns": data.get("patterns", {})}
