"""Read-only migration inventory for synthetic or authorized local projects."""
import argparse
from collections import defaultdict
import hashlib
import json
import os
from pathlib import Path
import re

MANIFESTS = {"CLAUDE.md", "AGENTS.md", "SKILL.md"}
PUBLIC_FOLDERS = {"docs", "memory"}
IGNORED = {".git", ".env", "node_modules", "__pycache__", ".venv", "secrets", "credentials", "backups", ".aws", ".ssh", "sessions"}
PRIVATE_NAME = re.compile(
    r"(?:^\.env|credential|api[-_]?key|token|private[-_]?key|^sk-[a-z0-9_-]{20,}|^gh[pousr]_[a-z0-9_]{20,})",
    re.I,
)
SAFE_SKILL_NAME = re.compile(r"[a-z][a-z0-9]*(?:-[a-z0-9]+)*")
HOST_SIGNS = ("allowed-tools", "CLAUDE_PROJECT_DIR", "CLAUDE_PLUGIN_ROOT", "AskUserQuestion", "TodoWrite")
TOOLS = ("git", "python", "node", "npm", "ffmpeg", "docker", "playwright", "mcp")
MAX_MANIFEST = 256 * 1024


def is_link(path):
    return path.is_symlink() or getattr(path, "is_junction", lambda: False)()


def project_files(root):
    if not root.is_dir() or is_link(root):
        raise ValueError("Choose an existing directory that is not a link.")
    for current, dirs, filenames in os.walk(root, followlinks=False):
        base = Path(current)
        dirs[:] = [
            candidate for candidate in sorted(dirs)
            if candidate.casefold() not in IGNORED
            and not PRIVATE_NAME.search(candidate)
            and not is_link(base / candidate)
        ]
        for name in sorted(filenames):
            path = base / name
            if PRIVATE_NAME.search(name) or is_link(path):
                continue
            relative = path.relative_to(root)
            if name not in MANIFESTS and relative.parts[0] not in PUBLIC_FOLDERS:
                continue
            if name not in MANIFESTS and path.suffix.lower() != ".md":
                continue
            if path.is_file():
                yield path, relative.as_posix()


def scan_paths(root):
    """Inventory candidate paths without opening file contents."""
    files = []
    manifests = []
    for path, label in project_files(root):
        files.append(label)
        if path.name == "SKILL.md":
            manifests.append(label)
    return {"files": files, "skill_manifests": manifests}


def scan(root):
    """Return relative paths, fixed capability labels, and no document text."""
    skills = []
    files = []
    skipped = []
    names = defaultdict(list)
    for path, label in project_files(root):
        files.append(label)
        if path.name != "SKILL.md":
            continue
        try:
            with path.open("rb") as handle:
                content = handle.read(MAX_MANIFEST + 1)
            if len(content) > MAX_MANIFEST:
                skipped.append(label)
                continue
            text = content.decode("utf-8-sig").replace("\r\n", "\n")
        except (OSError, UnicodeError):
            skipped.append(label)
            continue
        front = re.match(r"\A---[ \t]*\n(.*?)\n---[ \t]*(?:\n|$)", text, re.S)
        metadata = front.group(1) if front else ""
        match = re.search(r"^name:[ \t]*([^\n]+)$", metadata, re.M)
        declared = match.group(1).strip().strip("\"'") if match else ""
        valid = len(declared) <= 64 and bool(SAFE_SKILL_NAME.fullmatch(declared))
        valid = valid and not PRIVATE_NAME.search(declared)
        display = declared if valid else None
        markers = [sign for sign in HOST_SIGNS if sign in text]
        row = {
            "path": label,
            "name": display,
            "has_description": bool(re.search(r"^description:[ \t]*\S", metadata, re.M)),
            "host_markers": markers,
            "tool_mentions": [tool for tool in TOOLS if re.search(rf"\b{tool}\b", text, re.I)],
        }
        row["needs_review"] = bool(markers or not valid or not row["has_description"])
        skills.append(row)
        if display:
            signature = hashlib.sha256(text.encode("utf-8")).digest()
            names[display].append((label, signature))
    duplicates = [
        {"name": name, "copies": [path for path, _ in variants],
         "different_manifests": len({signature for _, signature in variants}) > 1}
        for name, variants in sorted(names.items()) if len(variants) > 1
    ]
    return {"files": files, "skills": skills, "duplicates": duplicates, "skipped_manifests": skipped}


def public_summary(result, paths_only):
    counts = {"candidate_files": len(result["files"])}
    if paths_only:
        counts["skill_manifest_candidates"] = len(result["skill_manifests"])
    else:
        counts.update(
            skill_manifest_candidates=len(result["skills"]) + len(result["skipped_manifests"]),
            parsed_skill_manifests=len(result["skills"]),
            duplicate_skill_names=len(result["duplicates"]),
            skipped_skill_manifests=len(result["skipped_manifests"]),
        )
    return {"mode": "paths_only" if paths_only else "manifest_review", "counts": counts}


def markdown(result):
    lines = ["# Migration inventory", "", "The inventory uses relative paths and fixed compatibility labels.", "",
             "## Files", ""]
    lines.extend("- " + json.dumps(path, ensure_ascii=False) for path in result["files"])
    lines.extend(["", "## Skills", ""])
    for item in result["skills"]:
        name = item["name"] or "unnamed"
        status = "review required" if item["needs_review"] else "manifest candidate"
        lines.append(f"- {name} ({status}) at {json.dumps(item['path'], ensure_ascii=False)}")
    lines.extend(["", "## Duplicate names", ""])
    for item in result["duplicates"]:
        status = "variants" if item["different_manifests"] else "same manifest"
        lines.append(f"- {item['name']}: {len(item['copies'])} copies ({status})")
    lines.extend(["", "## Skipped manifests", ""])
    lines.extend("- " + json.dumps(path, ensure_ascii=False) for path in result["skipped_manifests"])
    return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    parser.add_argument("--format", choices=("json", "markdown"), default="json")
    parser.add_argument("--paths-only", action="store_true", help="list paths without opening file contents")
    parser.add_argument("--public", action="store_true", help="emit aggregate counts without paths or names")
    args = parser.parse_args()
    try:
        result = scan_paths(args.root) if args.paths_only else scan(args.root)
    except ValueError as error:
        parser.error(str(error))
    if args.public:
        result = public_summary(result, args.paths_only)
    if args.format == "json":
        print(json.dumps(result, ensure_ascii=False, indent=2))
    elif args.public:
        rows = [f"- {key.replace('_', ' ').capitalize()} ({count})" for key, count in result["counts"].items()]
        mode = "Path metadata only" if args.paths_only else "Skill manifest review"
        print("\n".join(["# Migration inventory summary", "", mode, "", *rows]))
    elif args.paths_only:
        rows = ["- " + json.dumps(path, ensure_ascii=False) for path in result["files"]]
        print("\n".join(["# Migration path inventory", "", *rows]))
    else:
        print(markdown(result))


if __name__ == "__main__":
    main()
