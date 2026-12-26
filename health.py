"""Bounded local structural checks; public output contains counts only."""
import argparse
from collections import Counter
import json
import os
from pathlib import Path
import re
import struct
import zlib

from scan import is_link

MAX_FILES = 10000
MAX_FILE = 256 * 1024 * 1024
MAX_TOTAL = 512 * 1024 * 1024
MAX_TEXT = 16 * 1024 * 1024
CHUNK = 1024 * 1024
TEXT = {".md", ".txt", ".py", ".js", ".jsx", ".ts", ".tsx", ".css", ".html", ".yml", ".yaml"}
SOURCE = {".py", ".js", ".jsx", ".ts", ".tsx", ".css", ".html"}
IGNORED = {".git", "node_modules", ".venv", "__pycache__", ".next", "dist", "build"}
PRIVATE = re.compile(r"(?:^\.env|credential|secret|token|api[-_]?key|private[-_]?key|auth)", re.I)


def _png(path: Path) -> str:
    with path.open("rb") as handle:
        if handle.read(8) != b"\x89PNG\r\n\x1a\n":
            return "damaged"
        first = True
        seen_image_data = False
        while True:
            header = handle.read(8)
            if len(header) != 8:
                return "damaged"
            size, kind = struct.unpack(">I4s", header)
            if size > MAX_FILE or (first and (kind != b"IHDR" or size != 13)):
                return "damaged"
            remaining = size
            checksum = zlib.crc32(kind)
            while remaining:
                data = handle.read(min(CHUNK, remaining))
                if not data:
                    return "damaged"
                checksum = zlib.crc32(data, checksum)
                remaining -= len(data)
            check = handle.read(4)
            if len(check) != 4:
                return "damaged"
            if checksum != struct.unpack(">I", check)[0]:
                return "damaged"
            first = False
            if kind == b"IDAT":
                seen_image_data = True
            if kind == b"IEND":
                return "readable" if size == 0 and seen_image_data and handle.read(1) == b"" else "damaged"


def _jsonl(path: Path) -> str:
    valid = 0
    with path.open("rb") as handle:
        while line := handle.readline(1024 * 1024 + 1):
            if len(line) > 1024 * 1024:
                return "damaged"
            if not line.strip():
                continue
            try:
                json.loads(line.decode("utf-8-sig"))
            except (UnicodeError, ValueError):
                return "damaged"
            valid += 1
    return "readable" if valid else "empty"


def check_file(path: Path) -> str:
    try:
        size = path.stat().st_size
        if size == 0:
            return "empty"
        if size > MAX_FILE:
            return "unchecked_limit"
        suffix = path.suffix.casefold()
        if suffix == ".png":
            return _png(path)
        if suffix in {".jpg", ".jpeg"}:
            with path.open("rb") as handle:
                start = handle.read(2)
                handle.seek(-2, os.SEEK_END)
                end = handle.read(2)
            return "header_ok" if start == b"\xff\xd8" and end == b"\xff\xd9" else "damaged"
        if suffix == ".webp":
            with path.open("rb") as handle:
                head = handle.read(12)
            return ("header_ok" if len(head) == 12 and head[:4] == b"RIFF"
                    and head[8:] == b"WEBP" and struct.unpack("<I", head[4:8])[0] + 8 == size
                    else "damaged")
        if suffix == ".jsonl":
            return _jsonl(path)
        if suffix == ".json":
            if size > MAX_TEXT:
                return "unchecked_limit"
            json.loads(path.read_text(encoding="utf-8-sig"))
            return "readable"
        if suffix in TEXT:
            if size > MAX_TEXT:
                return "unchecked_limit"
            path.read_text(encoding="utf-8-sig")
            return "readable"
        return "unchecked_format"
    except (OSError, UnicodeError, ValueError, RecursionError, struct.error):
        return "damaged"


def scan_project(root: Path, *, public: bool = True) -> dict:
    root = Path(root)
    if is_link(root) or not root.is_dir():
        raise ValueError("Choose an existing project directory without links.")
    rows = []
    count = Counter()
    total = source_count = sessions = 0
    for current, dirs, names in os.walk(root, followlinks=False):
        base = Path(current)
        dirs[:] = [name for name in dirs if name.casefold() not in IGNORED
                   and not PRIVATE.search(name) and not is_link(base / name)]
        for name in names:
            path = base / name
            if PRIVATE.search(name) or is_link(path) or not path.is_file():
                count["excluded"] += 1
                continue
            if len(rows) >= MAX_FILES:
                raise ValueError("Project exceeds the file-count limit.")
            total += path.stat().st_size
            status = "unchecked_limit" if total > MAX_TOTAL else check_file(path)
            count[status] += 1
            source_count += path.suffix.casefold() in SOURCE
            sessions += path.suffix.casefold() == ".jsonl"
            if not public:
                rows.append({"path": path.relative_to(root).as_posix(), "status": status})
            else:
                rows.append(None)
    report = {"schema_version": 1, "files_checked": len(rows), "status_counts": dict(count),
              "handoff_present": (root / "HANDOFF.md").is_file() and not is_link(root / "HANDOFF.md"),
              "claude_instructions_present": (root / "CLAUDE.md").is_file() and not is_link(root / "CLAUDE.md"),
              "codex_instructions_present": (root / "AGENTS.md").is_file() and not is_link(root / "AGENTS.md"),
              "session_files_supplied": sessions, "source_files_supplied": source_count,
              "limits": "Structural checks cannot prove semantic completeness or infer absent files."}
    if not public:
        report["files"] = rows
    return report


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("project", type=Path)
    parser.add_argument("--details", action="store_true", help="include local filenames; keep private")
    args = parser.parse_args()
    try:
        print(json.dumps(scan_project(args.project, public=not args.details), indent=2))
    except (OSError, ValueError) as error:
        parser.exit(2, f"AgentRescue: {error}\n")


if __name__ == "__main__":
    main()
