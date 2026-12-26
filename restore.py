"""Preview and restore selected regular files from a ZIP into a new directory."""
from __future__ import annotations

import argparse
from collections import defaultdict
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import re
import stat
import zipfile
import zlib

from scan import is_link
from salvage import LocalZipReader

SENSITIVE = re.compile(r"(?:^|/)(?:\.env[^/]*|[^/]*(?:credential|secret|token|api[-_]?key|private[-_]?key|auth)[^/]*|\.aws|\.ssh)(?:/|$)", re.I)
WINDOWS_RESERVED = re.compile(r"^(?:con|prn|aux|nul|com[1-9]|lpt[1-9])(?:\.|$)", re.I)
MAX_ENTRIES = 10000
MAX_EXPANDED = 256 * 1024 * 1024
MAX_SOURCE_HASH_BYTES = 512 * 1024 * 1024
CHUNK = 1024 * 1024


def _safe_name(info: zipfile.ZipInfo) -> str | None:
    raw = info.filename
    path = PurePosixPath(raw)
    mode = info.external_attr >> 16
    parts = raw.split("/")
    if (not raw or raw.startswith("/") or "\\" in raw
            or any(not part or part in {".", ".."} or part[-1] in {" ", "."}
                   or len(part) > 255 or WINDOWS_RESERVED.match(part)
                   or any(ord(char) < 32 or char in '<>:"|?*' for char in part)
                   for part in parts)
            or stat.S_ISLNK(mode) or info.is_dir() or info.flag_bits & 1 or SENSITIVE.search(raw)):
        return None
    return path.as_posix()


def _file_hash(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(CHUNK), b""):
            digest.update(block)
    return digest.hexdigest()


def _entry_hash(archive: zipfile.ZipFile, info: zipfile.ZipInfo) -> tuple[str, int]:
    digest = hashlib.sha256()
    count = 0
    with archive.open(info) as handle:
        for block in iter(lambda: handle.read(CHUNK), b""):
            count += len(block)
            if count > MAX_EXPANDED or count > info.file_size:
                raise ValueError("Entry exceeds its declared size or safety limit.")
            digest.update(block)
    if count != info.file_size:
        raise ValueError("Entry size differs from the ZIP directory.")
    return digest.hexdigest(), count


def preview(archive_path: Path, project_path: Path) -> dict:
    archive_path, project_path = Path(archive_path), Path(project_path)
    if is_link(archive_path) or not archive_path.is_file():
        raise ValueError("Select a regular backup file, not a link.")
    if is_link(project_path) or not project_path.is_dir():
        raise ValueError("Select an existing project directory, not a link.")
    project_path = project_path.resolve()
    rows = []
    archive_hash = _file_hash(archive_path)
    try:
        archive_reader = zipfile.ZipFile(archive_path)
        source_type = "zip_directory"
    except zipfile.BadZipFile:
        archive_reader = LocalZipReader(archive_path)
        source_type = "verified_local_headers"
    with archive_reader as archive:
        entries = archive.infolist()
        if len(entries) > MAX_ENTRIES or sum(item.file_size for item in entries) > MAX_EXPANDED:
            raise ValueError("Backup exceeds the safety limits.")
        names = [_safe_name(info) for info in entries]
        by_name = defaultdict(list)
        for index, name in enumerate(names):
            if name is not None:
                by_name[name.casefold()].append(index)
        conflicts = set()
        for key, indexes in by_name.items():
            if len(indexes) > 1 or key == "recovery-handoff.md":
                conflicts.update(indexes)
            parts = key.split("/")
            for position in range(1, len(parts)):
                parent = "/".join(parts[:position])
                if parent in by_name:
                    conflicts.update(indexes)
                    conflicts.update(by_name[parent])
                if parent == "recovery-handoff.md":
                    conflicts.update(indexes)
            temporary_name = key + ".agentrescue-partial"
            if temporary_name in by_name:
                conflicts.update(indexes)
                conflicts.update(by_name[temporary_name])
        for index, info in enumerate(entries):
            name = names[index]
            if name is None:
                rows.append({"source": info.filename, "destination": None, "status": "unsafe_or_excluded"})
                continue
            if index in conflicts:
                rows.append({"source": name, "destination": None, "status": "conflicting_archive_path",
                             "recoverable": False})
                continue
            destination = project_path / Path(*PurePosixPath(name).parts)
            try:
                destination.resolve(strict=False).relative_to(project_path)
            except (ValueError, OSError):
                current, digest, size = "unsafe_destination", None, None
            else:
                if any(is_link(part) for part in (destination, *destination.parents) if part != project_path.parent):
                    current, digest, size = "unsafe_destination", None, None
                elif destination.exists() and not destination.is_file():
                    current, digest, size = "unsafe_destination", None, None
                else:
                    try:
                        digest, size = _entry_hash(archive, info)
                        if not destination.exists():
                            current = "missing_in_project"
                        elif _file_hash(destination) == digest:
                            current = "matches_project"
                        else:
                            current = "different_from_project"
                    except (zipfile.BadZipFile, zlib.error, EOFError, RuntimeError, ValueError, OSError):
                        current, digest, size = "unreadable_entry", None, None
            rows.append({"source": name, "destination": str(destination), "status": current,
                         "recoverable": current in {"matches_project", "different_from_project", "missing_in_project"},
                         "sha256": digest, "size": size})
        return {"archive": str(archive_path.resolve()), "archive_sha256": archive_hash,
                "source_type": source_type,
                "archive_issue": getattr(archive, "trailing_issue", None),
                "project": str(project_path), "entries": rows}


def _digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _project_hashes(root: Path) -> dict[str, str]:
    result, total = {}, 0
    for current, dirs, names in os.walk(root, followlinks=False):
        base = Path(current)
        dirs[:] = [name for name in dirs if not is_link(base / name)]
        for name in names:
            path = base / name
            if is_link(path) or not path.is_file():
                continue
            total += path.stat().st_size
            if total > MAX_SOURCE_HASH_BYTES:
                raise ValueError("Project is too large for bounded source integrity verification.")
            digest = hashlib.sha256()
            with path.open("rb") as handle:
                for block in iter(lambda: handle.read(1024 * 1024), b""):
                    digest.update(block)
            result[path.relative_to(root).as_posix()] = digest.hexdigest()
    return result


def recover(plan: dict, selected: list[str], output_path: Path) -> dict:
    """Explicit selection is the approval boundary; output must not exist."""
    requested_output = Path(output_path)
    if ".." in requested_output.parts:
        raise ValueError("Recovery output path cannot contain parent traversal.")
    requested_output = requested_output.absolute()
    if any(is_link(part) for part in (requested_output, *requested_output.parents)):
        raise ValueError("Choose an output path without links or junctions.")
    output_path = requested_output.resolve(strict=False)
    if is_link(output_path) or output_path.exists():
        raise ValueError("Choose a new output directory that does not exist.")
    if not output_path.parent.is_dir() or any(is_link(part) for part in output_path.parents):
        raise ValueError("Choose an output under an existing directory without links.")
    approved = {row["source"] for row in plan["entries"]
                if row.get("recoverable") and row["source"] in set(selected)}
    if not approved or approved != set(selected):
        raise ValueError("Select one or more previewed, recoverable files.")
    project = Path(plan["project"])
    if is_link(project) or not project.is_dir():
        raise ValueError("The source project is no longer a safe directory.")
    project = project.resolve()
    try:
        output_path.relative_to(project)
    except ValueError:
        pass
    else:
        raise ValueError("Recovery output must be outside the source project.")
    try:
        project.relative_to(output_path)
    except ValueError:
        pass
    else:
        raise ValueError("Recovery output cannot contain the source project.")
    source_before = _project_hashes(project)
    if _file_hash(Path(plan["archive"])) != plan["archive_sha256"]:
        raise ValueError("Backup changed after preview; scan it again.")
    expected = {row["source"]: row for row in plan["entries"] if row.get("recoverable")}
    output_path.mkdir(parents=False)
    copied = []
    try:
        reader = (LocalZipReader(plan["archive"]) if plan.get("source_type") == "verified_local_headers"
                  else zipfile.ZipFile(plan["archive"]))
        with reader as archive:
            for name in sorted(approved):
                info = archive.getinfo(name)
                if _safe_name(info) != name:
                    raise ValueError("Archive entry changed after preview.")
                relative = Path(*PurePosixPath(name).parts)
                target = output_path / relative
                target.parent.mkdir(parents=True, exist_ok=True)
                if any(is_link(part) for part in [target.parent, *target.parents] if part != output_path.parent):
                    raise ValueError("A link appeared in the output path.")
                temporary = target.with_name(target.name + ".agentrescue-partial")
                digest = hashlib.sha256()
                count = 0
                try:
                    with archive.open(info) as source, temporary.open("xb") as handle:
                        for block in iter(lambda: source.read(CHUNK), b""):
                            count += len(block)
                            if count > MAX_EXPANDED or count > info.file_size:
                                raise ValueError("Entry exceeds its declared size or safety limit.")
                            digest.update(block)
                            handle.write(block)
                    if count != expected[name]["size"] or digest.hexdigest() != expected[name]["sha256"]:
                        raise ValueError("Backup entry changed or failed verification after preview.")
                    temporary.rename(target)
                except BaseException:
                    temporary.unlink(missing_ok=True)
                    raise
                copied.append({"source": name, "destination": str(target), "sha256": digest.hexdigest()})
    except (OSError, EOFError, RuntimeError, zipfile.BadZipFile, zlib.error, ValueError, KeyError) as error:
        raise RuntimeError(f"Recovery stopped. Inspect the isolated partial output at {output_path}. Cause: {error}") from error
    for row in copied:
        content = Path(row["destination"]).read_bytes()
        if _digest(content) != row["sha256"]:
            raise OSError("Recovered file failed SHA-256 verification.")
    if _project_hashes(project) != source_before:
        raise OSError("Source project hashes changed during recovery.")
    handoff = ["# AgentRescue recovery handoff", "", "Private local report. Review before sharing.",
               "", "- Recovery folder: this directory", "- Source project: user-selected local folder",
               f"- Backup SHA-256: `{plan['archive_sha256']}`",
               f"- Backup evidence: `{plan.get('source_type', 'zip_directory')}`",
               "- Source project file hashes: unchanged before and after recovery.", "",
               "## Recovered files", ""]
    handoff.extend(f"- `{row['source']}` · SHA-256 `{row['sha256']}`" for row in copied)
    unavailable = sum(not row.get("recoverable", False) for row in plan["entries"])
    handoff.extend(["", "## Limits", "", f"- {unavailable} backup entry or entries were not eligible for recovery.",
                    "- An absent file without a verified source cannot be reconstructed.",
                    "- Agent sessions were not imported into another application's private store."])
    if plan.get("archive_issue"):
        handoff.append(f"- Archive tail issue: `{plan['archive_issue']}`.")
    handoff_path = output_path / "RECOVERY-HANDOFF.md"
    if handoff_path.exists():
        raise ValueError("Backup selection conflicts with the generated recovery report name.")
    handoff_path.write_text("\n".join(handoff) + "\n", encoding="utf-8")
    return {"output": str(output_path), "files": copied,
            "source_project_unchanged": True,
            "verification": "Each output SHA-256 matches backup bytes; source-project file hashes match before and after.",
            "handoff": str(handoff_path)}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    for name in ("preview", "recover"):
        command = commands.add_parser(name)
        command.add_argument("--project", required=True, type=Path)
        command.add_argument("--zip", required=True, type=Path)
        if name == "recover":
            command.add_argument("--select", action="append", required=True)
            command.add_argument("--output", required=True, type=Path)
            command.add_argument("--expected-sha256", required=True)
    args = parser.parse_args()
    try:
        plan = preview(args.zip, args.project)
        if args.command == "preview":
            result = plan
        else:
            if plan["archive_sha256"] != args.expected_sha256:
                raise ValueError("Backup changed after preview; scan it again.")
            result = recover(plan, args.select, args.output)
    except (OSError, ValueError, zipfile.BadZipFile, zlib.error, RuntimeError) as error:
        parser.exit(2, f"AgentRescue: {error}\n")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
