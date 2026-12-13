import hashlib
import os
from pathlib import Path
from uuid import uuid4

from sync.constants import CONFLICT_INFIX, TMP_PREFIX

BLOCK = 1024 * 1024


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as fh:
        while True:
            block = fh.read(BLOCK)
            if not block:
                break
            digest.update(block)
    return digest.hexdigest()


def scan_folder(root: Path, ignore: set[str]) -> dict[str, tuple[int, int]]:
    found: dict[str, tuple[int, int]] = {}
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [d for d in dirnames if d not in ignore]
        for name in filenames:
            if name.startswith(TMP_PREFIX):
                continue
            full = Path(dirpath) / name
            try:
                stat = full.stat()
            except FileNotFoundError:
                continue
            rel = full.relative_to(root).as_posix()
            found[rel] = (stat.st_size, stat.st_mtime_ns)
    return found


def conflict_path(path: str, node_id: str, file_hash: str) -> str:
    return f"{path}{CONFLICT_INFIX}{node_id}-{file_hash[:12]}"


def safe_target(root: Path, rel_path: str) -> Path:
    normalized = rel_path.replace("\\", "/").strip()
    if not normalized or normalized in (".", ".."):
        raise ValueError(f"empty or root path refused: {rel_path!r}")
    if normalized.startswith("/") or (len(normalized) > 1 and normalized[1] == ":"):
        raise ValueError(f"absolute path refused: {rel_path}")
    root_resolved = root.resolve()
    target = (root / normalized).resolve()
    if target == root_resolved or not target.is_relative_to(root_resolved):
        raise ValueError(f"path escapes the sync folder: {rel_path}")
    if target.is_dir():
        raise ValueError(f"target is a directory: {rel_path}")
    return target


def temp_path(target: Path) -> Path:
    return target.parent / f"{TMP_PREFIX}{uuid4().hex}"


def write_temp_chunk(temp: Path, data: bytes, first: bool) -> None:
    temp.parent.mkdir(parents=True, exist_ok=True)
    mode = "wb" if first else "ab"
    with open(temp, mode) as fh:
        fh.write(data)
