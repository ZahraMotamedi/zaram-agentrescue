"""Read-only local recovery inventory. Reports observations without source contents."""
import argparse
from collections import defaultdict
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import re
import shutil
import stat
import subprocess
import zipfile
import zlib

from scan import is_link, scan

MAX_LINE = 1024 * 1024
MAX_INPUT = 256 * 1024 * 1024
DATED_DOCUMENT = re.compile(r"^(\d{4}(?:-\d{2}-\d{2})?)[-_. ](.+)\.md$", re.I)


def regular_input(path, maximum=MAX_INPUT):
    return not is_link(path) and path.is_file() and path.stat().st_size <= maximum


def session_file(path, provider):
    row = {"provider": provider, "recognized": 0, "unrecognized": 0, "malformed": 0}
    allowed = {
        "claude": {"user", "assistant", "system", "summary", "progress"},
        "codex": {"session_meta", "response_item", "event_msg", "turn_context"},
    }[provider]
    try:
        if not regular_input(path):
            return {**row, "status": "unavailable"}
        with path.open("rb") as source:
            bytes_read = 0
            discarding = False
            while line := source.readline(MAX_LINE + 1):
                bytes_read += len(line)
                if bytes_read > MAX_INPUT:
                    return {**row, "status": "limit"}
                if discarding:
                    discarding = not line.endswith(b"\n")
                    continue
                if len(line) > MAX_LINE:
                    row["malformed"] += 1
                    discarding = not line.endswith(b"\n")
                    continue
                if not line.strip():
                    continue
                try:
                    value = json.loads(line.decode("utf-8-sig"))
                except (ValueError, RecursionError):
                    row["malformed"] += 1
                    continue
                kind = value.get("type") if isinstance(value, dict) else None
                if isinstance(kind, str) and kind in allowed:
                    row["recognized"] += 1
                else:
                    row["unrecognized"] += 1
    except OSError:
        return {**row, "status": "unavailable"}
    if row["recognized"]:
        status = "partial" if row["malformed"] or row["unrecognized"] else "readable"
    else:
        status = "unrecognized"
    return {**row, "status": status}


def zip_file(path):
    try:
        if not regular_input(path):
            return {"status": "unavailable"}
        with zipfile.ZipFile(path) as archive:
            entries = archive.infolist()
            if len(entries) > 10000 or sum(item.file_size for item in entries) > MAX_INPUT:
                return {"status": "limit"}
            for entry in entries:
                name = entry.filename.replace("\\", "/")
                parts = PurePosixPath(name).parts
                mode = entry.external_attr >> 16
                if name.startswith("/") or ".." in parts or ":" in name or stat.S_ISLNK(mode):
                    return {"status": "unsafe_entries"}
                if entry.flag_bits & 1:
                    return {"status": "encrypted"}
            return {"status": "healthy" if archive.testzip() is None else "damaged",
                    "entries": len(entries)}
    except zipfile.BadZipFile:
        return {"status": "damaged"}
    except zlib.error:
        return {"status": "damaged"}
    except (OSError, EOFError, NotImplementedError, RuntimeError):
        return {"status": "unavailable"}


def git_evidence(project, bundles):
    executable = shutil.which("git")
    if not executable:
        return {"worktree": "git_unavailable", "bundles": ["unchecked"] * len(bundles)}
    env = {key: value for key, value in os.environ.items() if not key.startswith("GIT_")}
    env.update(GIT_OPTIONAL_LOCKS="0", GIT_TERMINAL_PROMPT="0", GIT_CONFIG_NOSYSTEM="1",
               GIT_CONFIG_GLOBAL=os.devnull)
    base = [executable, "-c", "core.fsmonitor=false", "-c", "protocol.allow=never",
            "-C", str(project)]

    def invoke(*args):
        try:
            return subprocess.run(base + list(args), env=env, capture_output=True,
                                  check=False, timeout=20)
        except (OSError, subprocess.TimeoutExpired):
            return None

    known = invoke("rev-parse", "--show-toplevel")
    if known is None or known.returncode or Path(os.fsdecode(known.stdout.rstrip())).resolve() != project:
        worktree = "unavailable"
    else:
        changes = invoke("status", "--porcelain=v1", "--untracked-files=normal",
                         "--ignore-submodules=all")
        worktree = ("unavailable" if changes is None or changes.returncode else
                    "dirty" if changes.stdout else "clean")
    checks = []
    for path in bundles:
        if not regular_input(path):
            checks.append("unavailable")
            continue
        heads = invoke("bundle", "list-heads", str(path.resolve()))
        if heads is None:
            checks.append("unavailable")
        elif heads.returncode:
            checks.append("invalid")
        elif worktree == "unavailable":
            checks.append("heads_readable")
        else:
            verified = invoke("bundle", "verify", str(path.resolve()))
            checks.append("verified" if verified is not None and not verified.returncode
                          else "prerequisites_unconfirmed")
    return {"worktree": worktree, "bundles": checks}


def document_versions(project, inventory):
    groups = defaultdict(list)
    for name in inventory["files"]:
        relative = PurePosixPath(name)
        match = DATED_DOCUMENT.fullmatch(relative.name)
        if relative.parts[0] != "docs" or not match:
            continue
        path = project / relative
        try:
            if regular_input(path, MAX_LINE):
                with path.open("rb") as source:
                    value = source.read(MAX_LINE + 1)
                if len(value) <= MAX_LINE:
                    groups[(relative.parent, match[2].casefold())].append(
                        (match[1], hashlib.sha256(value).digest())
                    )
        except OSError:
            continue
    return sum(len({version for version, _ in items}) > 1 and
               len({digest for _, digest in items}) > 1 for items in groups.values())


def inspect(project, sessions, archives, bundles, *, check_git=True):
    if is_link(project) or not project.is_dir():
        raise ValueError("Choose an existing project directory.")
    project = project.resolve()
    inventory = scan(project)
    git = (git_evidence(project, bundles) if check_git else
           {"worktree": "unchecked", "bundles": ["unchecked"] * len(bundles)})
    return {
        "schema_version": 1,
        "handoff_present": any(regular_input(project / name, MAX_LINE)
                               for name in ("HANDOFF.md", ".handoff/HANDOFF.md")),
        "git": git,
        "archives": [zip_file(path) for path in archives],
        "sessions": [session_file(path, provider) for provider, path in sessions],
        "documents": {"markdown_count": len(inventory["files"]),
                      "changed_version_groups": document_versions(project, inventory)},
        "skills": {"manifests": len(inventory["skills"]),
                   "duplicate_names": len(inventory["duplicates"]),
                   "different_manifests": sum(d["different_manifests"] for d in inventory["duplicates"])},
    }


def markdown(report):
    rows = ["# Project recovery inventory", "", f"- Handoff present: {report['handoff_present']}",
            f"- Git worktree: {report['git']['worktree']}",
            f"- Bundle checks: {', '.join(report['git']['bundles']) or 'none'}",
            f"- Version groups with changed documents: {report['documents']['changed_version_groups']}",
            f"- Duplicate Skills with different manifests: {report['skills']['different_manifests']}", ""]
    for i, archive in enumerate(report["archives"], 1):
        rows.append(f"- Archive {i}: {archive['status']}")
    for i, session in enumerate(report["sessions"], 1):
        rows.append(f"- Session {i} ({session['provider']}): {session['status']}, "
                    f"{session['recognized']} recognized records")
    return "\n".join(rows)


def handoff_draft(report):
    lines = ["# Recovery handoff draft", "", "Generated from observations requiring human review.", "",
             "## Continued work", "", "- Confirm the project goal and the owner of the next change."]
    if report["git"]["worktree"] == "dirty":
        lines.append("- Preserve unstaged, staged, and untracked work before attempting a restore.")
    if report["documents"]["changed_version_groups"]:
        lines.append("- Compare the dated document versions and confirm which decisions still apply.")
    if report["skills"]["different_manifests"]:
        lines.append("- Review the differing Skill manifests before selecting a version.")
    if any(item["status"] != "healthy" for item in report["archives"]):
        lines.append("- Keep the original archive and obtain another copy for incomplete backup evidence.")
    if not report["handoff_present"]:
        lines.append("- Ask a maintainer to document the last verified state and next action.")
    providers = {session["provider"] for session in report["sessions"]}
    for provider, label in (("claude", "Claude Code"), ("codex", "Codex")):
        if provider not in providers:
            lines.append(f"- No {label} session was supplied. Check with the maintainer if one is expected.")
    if any(session["status"] != "readable" for session in report["sessions"]):
        lines.append("- Review incomplete session evidence locally before relying on it. "
                     "Record counts alone cannot recover decisions or resume a session.")
    return "\n".join(lines) + "\n\n## Observations\n\n" + markdown(report).split("\n", 1)[1].lstrip()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("project", type=Path)
    for option in ("claude-jsonl", "codex-jsonl", "zip", "bundle"):
        parser.add_argument("--" + option, action="append", default=[], type=Path)
    parser.add_argument("--no-git", action="store_true", help="skip Git subprocesses and report Git evidence as unchecked")
    parser.add_argument("--format", choices=("json", "markdown", "handoff"), default="json")
    args = parser.parse_args()
    sessions = [("claude", f) for f in args.claude_jsonl] + [("codex", f) for f in args.codex_jsonl]
    try:
        report = inspect(args.project, sessions, args.zip, args.bundle, check_git=not args.no_git)
    except (ValueError, OSError):
        parser.error("Choose an existing readable project directory.")
    if args.format == "json":
        print(json.dumps(report, indent=2))
    else:
        print(handoff_draft(report) if args.format == "handoff" else markdown(report))


if __name__ == "__main__":
    main()
