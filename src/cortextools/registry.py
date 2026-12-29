"""Build or verify a trusted manifest. No import or execution of scripts."""

import hashlib
import re
from pathlib import Path


def fingerprint(root: Path, name: str) -> str:
    if not re.fullmatch(r"[a-z][a-z0-9_]{0,62}\.py", name):
        raise ValueError
    path = root / name
    if path.is_symlink() or not path.is_file() or path.stat().st_size > 262144:
        raise ValueError
    return hashlib.sha256(path.read_bytes()).hexdigest()


def verified(root: Path, name: str, manifest: dict[str, str]) -> bool:
    try:
        return name in manifest and fingerprint(root, name) == manifest[name]
    except (ValueError, OSError):
        return False
