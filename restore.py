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
import uuid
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


def shareable_status(result: dict, recovery_id: str | None = None) -> dict:
    """Only the measured, path-free fields of one recovery attempt."""
    identifier = recovery_id or result.get("recovery_id")
    outcome = result.get("outcome")
    recovered = result.get("recovered_count")
    failed = result.get("failed_count")
    integrity = result.get("source_project_unchanged")
    if (not isinstance(identifier, str) or not identifier
            or outcome not in {"completed", "partial", "failed", "unknown"}
            or type(recovered) not in (int, type(None))
            or type(failed) not in (int, type(None))
            or (recovered is not None and recovered < 0)
            or (failed is not None and failed < 0)
            or type(integrity) not in (bool, type(None))):
        raise ValueError("A measured recovery result is required.")
    if ((outcome == "completed" and (recovered is None or recovered == 0 or failed != 0))
            or (outcome == "partial" and (recovered is None or recovered == 0
                                            or failed is None or failed == 0))
            or (outcome == "failed" and (recovered != 0 or failed is None or failed == 0))
            or (outcome == "unknown" and (recovered is not None or failed is not None))):
        raise ValueError("Recovery outcome and measured counts disagree.")
    return {"recovery_id": identifier, "outcome": outcome,
            "recovered_count": recovered, "failed_count": failed,
            "source_integrity": "unknown" if integrity is None else
            ("unchanged" if integrity else "changed")}


def recover(plan: dict, selected: list[str], output_path: Path, *, share_status: bool = False) -> dict:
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
    if share_status and any(name.casefold() == "shareable-status.json"
                            or name.casefold().startswith("shareable-status.json/") for name in approved):
        raise ValueError("Selection conflicts with the optional status report name.")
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
    recovery_id = uuid.uuid4().hex
    selected_names = sorted(approved)
    states = {name: "not_started" for name in selected_names}
    problem = None
    try:
        reader = (LocalZipReader(plan["archive"]) if plan.get("source_type") == "verified_local_headers"
                  else zipfile.ZipFile(plan["archive"]))
        with reader as archive:
            for name in selected_names:
                states[name] = "failed"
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
                    had_partial = temporary.exists()
                    temporary.unlink(missing_ok=True)
                    if had_partial:
                        states[name] = "rolled_back"
                    raise
                states[name] = "copied"
    except (OSError, EOFError, RuntimeError, zipfile.BadZipFile, zlib.error, ValueError, KeyError) as error:
        problem = f"{type(error).__name__}: {error}"
    copied = []
    for name in selected_names:
        if states[name] != "copied":
            continue
        target = output_path / Path(*PurePosixPath(name).parts)
        try:
            if (is_link(target) or not target.is_file()
                    or target.stat().st_size != expected[name]["size"]
                    or _file_hash(target) != expected[name]["sha256"]):
                raise OSError("Recovered file failed final SHA-256 verification.")
        except (OSError, ValueError) as error:
            states[name] = "failed"
            if problem is None:
                problem = f"{type(error).__name__}: {error}"
        else:
            states[name] = "recovered_verified"
            copied.append({"source": name, "destination": str(target),
                           "sha256": expected[name]["sha256"]})
    try:
        source_unchanged = _project_hashes(project) == source_before
    except (OSError, ValueError):
        source_unchanged = None
    recovered_count = len(copied)
    failed_count = len(selected_names) - recovered_count
    outcome = ("completed" if failed_count == 0 else
               "failed" if recovered_count == 0 else "partial")
    differed_at_preview = sum(
        row.get("status") == "different_from_project" and row.get("source") in approved
        for row in plan["entries"]
    )
    tick = chr(96)
    source_integrity = ("unchanged" if source_unchanged is True else
                        "changed" if source_unchanged is False else "unknown")
    handoff = ["# AgentRescue recovery handoff", "", "Private local report. Review before sharing.",
               "", f"- Recovery ID: {tick}{recovery_id}{tick}",
               f"- Outcome: {tick}{outcome}{tick}",
               "- Recovery folder: this directory",
               f"- Source project: {tick}{project}{tick}",
               f"- Backup SHA-256: {tick}{plan['archive_sha256']}{tick}",
               f"- Backup evidence: {tick}{plan.get('source_type', 'zip_directory')}{tick}",
               f"- Source project file hashes: {source_integrity} after recovery.",
               f"- {differed_at_preview} selected {'file' if differed_at_preview == 1 else 'files'} differed at preview.",
               f"- Selected: {len(selected_names)}; recovered and verified: {recovered_count}; not successfully recovered: {failed_count}.",
               "- Failed count includes failed, not started and rolled back selections.",
               "", "## Selected file results", ""]
    for name in selected_names:
        detail = f"- {tick}{name}{tick}: {tick}{states[name]}{tick}"
        if states[name] == "recovered_verified":
            detail += f"; SHA-256 {tick}{expected[name]['sha256']}{tick}"
        handoff.append(detail)
    if problem:
        handoff.extend(["", "## Recovery issue", "", problem])
    unavailable = sum(not row.get("recoverable", False) for row in plan["entries"])
    handoff.extend(["", "## Limits", "", f"- {unavailable} backup entry or entries were not eligible for recovery.",
                    "- An absent file without a verified source cannot be reconstructed.",
                    "- Agent sessions were not imported into another application's private store."])
    if plan.get("archive_issue"):
        handoff.append(f"- Archive tail issue: {tick}{plan['archive_issue']}{tick}.")
    handoff_path = output_path / "RECOVERY-HANDOFF.md"
    if handoff_path.exists():
        raise ValueError("Backup selection conflicts with the generated recovery report name.")
    handoff_path.write_text("\n".join(handoff) + "\n", encoding="utf-8")
    result = {"output": str(output_path), "files": copied,
              "file_results": [{"source": name, "status": states[name]} for name in selected_names],
              "recovery_id": recovery_id, "outcome": outcome,
              "recovered_count": recovered_count, "failed_count": failed_count,
              "source_project_unchanged": source_unchanged,
              "verification": "Only recovered_verified files remain and match preview SHA-256; source-project integrity is reported separately.",
              "handoff": str(handoff_path)}
    if share_status:
        status_path = output_path / "SHAREABLE-STATUS.json"
        status = shareable_status(result)
        with status_path.open("x", encoding="utf-8") as handle:
            json.dump(status, handle, indent=2)
            handle.write("\n")
        result["shareable_status"] = str(status_path)
    return result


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
            command.add_argument("--shareable-status", action="store_true")
    args = parser.parse_args()
    try:
        plan = preview(args.zip, args.project)
        if args.command == "preview":
            result = plan
        else:
            if plan["archive_sha256"] != args.expected_sha256:
                raise ValueError("Backup changed after preview; scan it again.")
            result = recover(plan, args.select, args.output, share_status=args.shareable_status)
    except (OSError, ValueError, zipfile.BadZipFile, zlib.error, RuntimeError) as error:
        parser.exit(2, f"AgentRescue: {error}\n")
    print(json.dumps(result, indent=2))
    if args.command == "recover" and (result["outcome"] != "completed"
                                      or result["source_project_unchanged"] is not True):
        parser.exit(2, f"AgentRescue: review the recovery report at {result['handoff']}\n")


if __name__ == "__main__":
    main()
