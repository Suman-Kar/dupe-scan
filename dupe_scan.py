"""Find byte-identical files without changing them."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import stat
import sys
from collections import defaultdict
from typing import NamedTuple


CHUNK_SIZE = 1024 * 1024


class FileRecord(NamedTuple):
    path: Path
    info: os.stat_result


class DuplicateGroup(NamedTuple):
    size: int
    paths: tuple[Path, ...]


def fingerprint(info: os.stat_result) -> tuple[int, ...]:
    return (
        info.st_dev,
        info.st_ino,
        info.st_size,
        info.st_mtime_ns,
        info.st_ctime_ns,
    )


def read_digest(record: FileRecord) -> bytes:
    digest = hashlib.sha256()
    expected = fingerprint(record.info)
    with record.path.open("rb") as stream:
        if fingerprint(os.fstat(stream.fileno())) != expected:
            raise OSError("file changed before it could be read")
        while chunk := stream.read(CHUNK_SIZE):
            digest.update(chunk)
        if fingerprint(os.fstat(stream.fileno())) != expected:
            raise OSError("file changed while being read")
    if fingerprint(record.path.lstat()) != expected:
        raise OSError("file entry changed during the scan")
    return digest.digest()


def scan(root: Path) -> tuple[list[DuplicateGroup], list[str]]:
    """Return duplicate groups and any errors encountered during the scan."""
    candidates: dict[int, list[FileRecord]] = defaultdict(list)
    seen: set[tuple[int, int]] = set()
    errors: list[str] = []

    def record_walk_error(error: OSError) -> None:
        errors.append(str(error))

    for directory, folders, files in os.walk(root, onerror=record_walk_error):
        folders.sort()
        for filename in sorted(files):
            path = Path(directory) / filename
            try:
                info = path.lstat()
            except OSError as error:
                errors.append(str(error))
                continue
            if not stat.S_ISREG(info.st_mode):
                continue
            identity = (info.st_dev, info.st_ino)
            if info.st_ino and identity in seen:
                continue
            if info.st_ino:
                seen.add(identity)
            candidates[info.st_size].append(FileRecord(path, info))

    groups: list[DuplicateGroup] = []
    for size, records in candidates.items():
        if len(records) < 2:
            continue
        matches: dict[bytes, list[Path]] = defaultdict(list)
        for record in records:
            try:
                digest = read_digest(record)
            except OSError as error:
                errors.append(f"{record.path}: {error}")
                continue
            matches[digest].append(record.path.relative_to(root))
        groups.extend(
            DuplicateGroup(size, tuple(sorted(paths)))
            for paths in matches.values()
            if len(paths) > 1
        )
    return sorted(groups, key=lambda group: (-group.size, group.paths)), errors


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path, help="folder to scan recursively")
    parser.add_argument("--json", action="store_true", help="print a JSON report")
    args = parser.parse_args(argv)

    try:
        root = args.folder.resolve(strict=True)
        if not root.is_dir():
            raise NotADirectoryError(f"{args.folder} is not a directory")
    except (OSError, RuntimeError) as error:
        parser.error(str(error))

    groups, errors = scan(root)
    if args.json:
        report = [
            {"size_bytes": group.size, "files": [str(path) for path in group.paths]}
            for group in groups
        ]
        print(json.dumps(report, indent=2))
    else:
        if not groups:
            print("No duplicate groups found.")
        for group in groups:
            print(f"{group.size:,} bytes each ({len(group.paths)} files)")
            for path in group.paths:
                print(f"  {str(path)!r}")
    for error in errors:
        print(f"dupe-scan: {error}", file=sys.stderr)
    return 1 if errors else 0


if __name__ == "__main__":
    raise SystemExit(main())
