"""Find historical deployment addresses in explicitly selected local evidence."""
import argparse
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import re
from urllib.parse import urlsplit

from recovery import MAX_INPUT, MAX_LINE, regular_input
from scan import is_link


URL = re.compile(r"https?://[^\s<>\"'`\\\]\[)]+", re.I)
DOMAIN = re.compile(r"(?:[a-z0-9](?:[a-z0-9-]*[a-z0-9])?\.)+[a-z]{2,63}", re.ASCII)
SAFE_ROUTES = {"/", "/preview", "/staging"}
MAX_SESSIONS = 500
DEPLOYMENT = re.compile(r"deploy|hosting|preview|staging|woocommerce|مستقر|هاست|پیش.نمایش", re.I)


def parse_event(line):
    try:
        event = json.loads(line.decode("utf-8-sig"))
    except (ValueError, RecursionError):
        return None
    return event if isinstance(event, dict) else None


def date_only(value):
    if isinstance(value, str) and len(value) <= 40:
        try:
            return datetime.fromisoformat(value).date().isoformat()
        except ValueError:
            pass
    return None


def in_workspace(value, project):
    if not isinstance(value, str):
        return False
    path = Path(value)
    return path.is_absolute() and ".." not in path.parts and path.is_relative_to(project)


def session_events(stream, state):
    total = 0
    skipping = False
    number = 0
    while line := stream.readline(MAX_LINE + 1):
        total += len(line)
        if total > MAX_INPUT:
            state["status"] = "limit"
            break
        if skipping:
            skipping = not line.endswith(b"\n")
            continue
        number += 1
        if len(line) > MAX_LINE:
            state["omitted"] += 1
            skipping = not line.endswith(b"\n")
            continue
        event = parse_event(line)
        if event is None:
            state["omitted"] += bool(line.strip())
        else:
            yield number, event


def message_text(content):
    if isinstance(content, str):
        yield content
    elif isinstance(content, list):
        for item in content:
            if isinstance(item, dict) and item.get("type") in {"text", "input_text", "output_text"}:
                if isinstance(item.get("text"), str):
                    yield item["text"]


def observations(text, domain):
    for match in URL.finditer(text):
        try:
            address = urlsplit(match[0].rstrip(".,;:}،。"))
            host = address.hostname
            if not host or not DOMAIN.fullmatch(host) or not (host == domain or host.endswith("." + domain)):
                continue
            if address.username is not None or address.password is not None or address.query or address.fragment:
                continue
            if address.port not in (None, 443 if address.scheme == "https" else 80):
                continue
        except ValueError:
            continue
        route = address.path.rstrip("/") or "/"
        origin_only = route not in SAFE_ROUTES
        url = f"{address.scheme}://{host}{'/' if origin_only else route}"
        context = text[max(0, match.start() - 150):match.end() + 150]
        yield url, origin_only, bool(DEPLOYMENT.search(context))


def add_matches(found, text, domain, line, date, role):
    for url, origin_only, deployment_context in observations(text, domain):
        row = found.setdefault((url, origin_only, role), {"line": line, "date": date, "mentions": 0,
                                                        "deployment_context": False})
        row["mentions"] += 1
        row["deployment_context"] |= deployment_context


def inspect_session(path, provider, project, domain, state):
    pending = {}
    seen = False
    try:
        if not regular_input(path, MAX_INPUT):
            state["status"] = "unavailable"
            return {}
        with path.open("rb") as stream:
            if provider == "codex":
                head = stream.readline(MAX_LINE + 1)
                event = parse_event(head) if len(head) <= MAX_LINE else None
                metadata = event.get("payload") if event and event.get("type") == "session_meta" else None
                if not isinstance(metadata, dict) or not isinstance(metadata.get("cwd"), str):
                    state["status"] = "unknown_workspace"
                    return {}
                if not in_workspace(metadata["cwd"], project):
                    state["status"] = "outside_workspace"
                    return {}
                seen = True
                stream.seek(0)
            for number, event in session_events(stream, state):
                kind = event.get("type")
                if provider == "claude":
                    cwd = event.get("cwd")
                    message = event.get("message") if kind in ("user", "assistant") else None
                else:
                    payload = event.get("payload")
                    if not isinstance(payload, dict):
                        continue
                    cwd = payload.get("cwd") if kind == "turn_context" else None
                    message = payload if kind == "response_item" and payload.get("type") == "message" else None
                if isinstance(cwd, str):
                    if not in_workspace(cwd, project):
                        state["status"] = "outside_or_mixed_workspace"
                        return {}
                    seen = True
                if isinstance(message, dict) and message.get("role") in ("user", "assistant"):
                    for text in message_text(message.get("content")):
                        add_matches(pending, text, domain, number, date_only(event.get("timestamp")), message["role"])
    except OSError:
        state["status"] = "unavailable"
        return {}
    if state["status"] == "limit":
        return {}
    if not seen:
        state["status"] = "unknown_workspace"
        return {}
    return pending


def inspect_note(path, domain, state):
    found = {}
    try:
        if regular_input(path, MAX_LINE):
            with path.open("rb") as stream:
                raw = stream.read(MAX_LINE + 1)
                if len(raw) <= MAX_LINE:
                    date = datetime.fromtimestamp(os.fstat(stream.fileno()).st_mtime, timezone.utc).date().isoformat()
                    for number, line in enumerate(raw.decode("utf-8-sig").splitlines(), 1):
                        add_matches(found, line, domain, number, date, "note_mtime_utc")
                    return found
    except (OSError, UnicodeError):
        pass
    state["status"] = "unavailable"
    return {}


def scan_sessions(directory, provider):
    if is_link(directory) or not directory.is_dir():
        return
    for base, dirs, names in os.walk(directory, followlinks=False):
        folder = Path(base)
        dirs[:] = sorted(d for d in dirs if not is_link(folder / d))
        for name in sorted(names):
            if name.endswith(".jsonl") and (provider == "claude" or name.startswith("rollout-")):
                yield folder / name


def search(project, domain, claude_dirs=(), codex_dirs=(), notes=(), include_links=False):
    if not DOMAIN.fullmatch(domain):
        raise ValueError("Supply a plain DNS domain.")
    project = project.resolve(strict=True)
    if not project.is_dir():
        raise ValueError("Supply a project directory.")
    report = {"schema": 1, "connectivity": "not_checked", "sources": [], "findings": [],
              "unavailable_directories": 0, "source_limit_reached": False}
    urls = {}

    def record(path, kind):
        state = {"source": len(report["sources"]) + 1, "kind": kind, "status": "scanned", "omitted": 0}
        report["sources"].append(state)
        matches = (inspect_note(path, domain, state) if kind == "note" else
                   inspect_session(path, kind, project, domain, state))
        if state["status"] == "scanned" and state["omitted"]:
            state["status"] = "partial"
        for (url, origin_only, role), fields in matches.items():
            finding = {"address": urls.setdefault(url, len(urls) + 1), "source": state["source"],
                       "scope": "origin_only" if origin_only else "address", "role": role, **fields}
            if include_links:
                finding["url"] = url
            report["findings"].append(finding)

    for kind, directories in (("claude", claude_dirs), ("codex", codex_dirs)):
        for directory in directories:
            if is_link(directory) or not directory.is_dir():
                report["unavailable_directories"] += 1
                continue
            for path in scan_sessions(directory, kind):
                if len(report["sources"]) >= MAX_SESSIONS:
                    report["source_limit_reached"] = True
                    break
                record(path, kind)
    for path in notes:
        record(path, "note")
    return report


def handoff(report):
    rows = ["# Deployment evidence handoff", "", "## Recovered references", ""]
    kinds = {source["source"]: source["kind"] for source in report["sources"]}
    for finding in report["findings"]:
        number = finding["source"]
        label = finding.get("url", f"Address {finding['address']}")
        provenance = f"{kinds[number]} source {number}, line {finding['line']}"
        date = finding["date"] or "date unavailable"
        rows.append(f"- {label} ({finding['scope']}, {provenance}, {date}, {finding['role']}).")
    if not report["findings"]:
        rows.append("- No matching reference was found in the records examined.")
    skipped = sum(source["status"] not in ("scanned", "partial") for source in report["sources"])
    omitted = sum(source["omitted"] for source in report["sources"])
    rows.extend(["", "## Coverage and next action", "",
                 f"- Sources excluded or unavailable: {skipped}. Malformed or oversized records: {omitted}.",
                 f"- Unavailable directories: {report['unavailable_directories']}. "
                 f"Session limit reached: {report['source_limit_reached']}.",
                 "- Confirm which address is the project's intended preview. Reachability was not checked.",
                 "- Pass the verified address and its provenance to the next maintainer. Review privacy before sharing."])
    return "\n".join(rows)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("project", type=Path)
    parser.add_argument("--domain", required=True, help="Limit results to this DNS domain and its subdomains.")
    for option in ("claude-dir", "codex-dir", "note"):
        parser.add_argument("--" + option, action="append", default=[], type=Path)
    parser.add_argument("--include-links", action="store_true", help="Include addresses for private local review only.")
    parser.add_argument("--format", choices=("json", "handoff"), default="json")
    args = parser.parse_args()
    try:
        result = search(args.project, args.domain.lower(), args.claude_dir, args.codex_dir, args.note, args.include_links)
    except (OSError, ValueError):
        parser.error("Choose an existing project and supply a plain DNS domain.")
    print(handoff(result) if args.format == "handoff" else json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
