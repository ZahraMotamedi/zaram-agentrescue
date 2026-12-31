# ZARAM AgentRescue

**Version: v0.1.1 Preview candidate** · MIT · local, offline-first recovery review.

When a coding-agent session ends or a handoff goes missing, AgentRescue helps you inspect the local project and a backup you choose. It checks common file formats, session JSONL structure, ZIP entries and project evidence. After review and explicit approval, it can recover verified ZIP files into a new folder. It never writes into the selected project. It cannot invent missing bytes or import a Claude Code session into Codex's private session store.

## Community feedback

The v0.1.1 Preview candidate responds to two independent comments in the public OpenAI Codex discussion #70885:

- `mattbaconz` independently tested the original Windows release and reported that the private handoff did not show how many selected files differed from the project at preview. The candidate records that selected difference count.
- `joinwell52-AI` suggested an optional, minimal recovery status JSON with a stable recovery ID, outcome, counts, and separate source-integrity status. The candidate keeps that aggregate JSON separate from file-level handoff details.

These were independent community reports and suggestions. They do not imply collaboration, endorsement, or a tested integration. [Read the public discussion](https://github.com/openai/codex/discussions/70885).

## Demo
![Edited v0.1.1 synthetic Windows recovery demo](docs/demo.gif)

Earlier v0.1.0 video: [Download MP4 demo](https://github.com/ZahraMotamedi/zaram-agentrescue/releases/download/v0.1.0/ZARAM-AgentRescue-Demo.mp4)
## Quick start

### System requirements

- Windows x64 for the desktop window: Windows PowerShell 5.1 and Python 3.12 or later on `PATH`.
- The portable ZIP needs no installer, administrator access, or system configuration changes. It does require the Python prerequisite above. Git is optional and is only needed to verify Git bundles.
- CLI: Python 3.12 or later. No third-party Python packages are used.

The official CPython 3.12.10 Windows x64 embeddable distribution (PSF License Version 2) was evaluated for this package. It is designed to be embedded, but it was not bundled: downloading the official runtime was unavailable in this build environment, so a no-Python portable claim could not be tested. See the [official release](https://www.python.org/downloads/release/python-31210/) and [license documentation](https://docs.python.org/3.12/license.html), and [QA results](QA-RESULTS-2026-12-26.md).

### Quick Start

For the Windows portable package, extract the ZIP anywhere you can write files and double-click `START_AGENTRESCUE.cmd`. It checks the Python version and opens the local WinForms window. Use **Browse** under **Project folder** and **Backup ZIP** to navigate or paste a path into the Windows picker. After **Scan & preview**, select verified rows with Ctrl or Shift, approve, and choose a parent directory for a new recovery folder.

For direct launch from PowerShell:

```console
python -B scan.py examples/synthetic --paths-only --public
python -B scan.py examples/synthetic --public --format markdown
python -B recovery.py examples/synthetic --format handoff
python -B health.py examples/synthetic
```

Run the test suite only from the source ZIP, which includes the tests:

```console
python -B -m unittest -v
```

On Windows, start the local window with PowerShell and the Python already on your PATH:

```powershell
powershell -NoProfile -STA -ExecutionPolicy Bypass -File .\app.ps1
```

No install step is used. The script's execution-policy bypass applies to that process only.

For an optional local shareable summary, add `--shareable-status` to `restore.py recover`. Once a valid selection starts recovery and an output folder is created, `SHAREABLE-STATUS.json` is written for `completed`, `partial`, or `failed`, including zero recovered files. It contains exactly a recovery ID, outcome, recovered count, failed count, and source integrity (`unchanged`, `changed`, or `unknown`). Re-share the same JSON file to keep its ID; this does not rerun recovery. The private `RECOVERY-HANDOFF.md` holds the same ID, selected file results, names, hashes, and the preview difference count. Never publish that private report without review. If validation fails before output creation, no recovery starts and no report is written. If a report cannot be measured or written, do not infer counts; unknown counts are represented as `null` when available.

`recovered_count` counts only selected files still present in the new output folder and verified against their preview SHA-256. `failed_count` is the number of selected files not successfully recovered, including failed, not-started, and rolled-back temporary copies. A first-file failure gives `failed` with zero recovered; a later failure can give `partial`. Successfully copied earlier files remain in the isolated output folder, so recovery is not all-or-nothing. The source project is only read and checked separately. For partial, failed, changed, or unknown source integrity, the CLI prints the result but exits with code 2; inspect the private handoff before using the output.

For a fully synthetic end-to-end backup recovery:

```console
python -B examples/recovery_demo.py
```

For a persistent synthetic fixture suitable for a later screen recording, run `python -B examples/prepare_gui_demo.py NEW_DIRECTORY`, then choose the printed project and backup paths in the Windows window. The fixture contains no customer files.

### Support the project ⭐

If you find this project useful, consider giving it a star. It helps more people discover it and motivates me to keep building. Feedback and contributions are always welcome!

The Windows window uses built-in WinForms. Choose a project and scan it; a ZIP is optional for this first step. For recovery, choose an authorized ZIP, scan each entry, select verified rows, approve, and choose a parent for a new output folder. Canceling approval or the folder dialog performs no recovery. The result includes verified SHA-256 hashes and a generated `RECOVERY-HANDOFF.md`. If recovery needs review after output creation, the window shows the private handoff location and enables Open Recovery Folder. Run `powershell -NoProfile -STA -ExecutionPolicy Bypass -File .\app.ps1 -SmokeTest` to check that the window initializes without changing any project.

## Features

- Read-only inventory and structural checks for supported project files, agent-session JSONL, and Git evidence.
- ZIP preview with per-entry source, project comparison path, status, size, and SHA-256.
- Explicit selection and approval before copying recoverable files into a new isolated folder.
- Safe-path checks, collision rejection, corrupt-entry isolation, output verification, and a generated handoff report.
- Windows WinForms UI and a standard-library CLI. The synthetic fixtures are safe to run locally.

The demo contains two synthetic skill manifests with the same declared name. The path-only command counts both without opening either file. The manifest review detects one duplicate group. The handoff flags the duplicate variants and asks the maintainer to review them.

```text
Handoff present: False
Duplicate Skills with different manifests: 1
```

Use the [bug report template](.github/ISSUE_TEMPLATE/bug_report.md) to share a minimal synthetic example if the command fails on your operating system or the result is unclear.

## Select an output for your audience

| Command option | Reads | Reports |
| --- | --- | --- |
| `scan.py PROJECT --paths-only` | Directory entries and file metadata | Selected relative paths and, in JSON, which paths are skill manifest candidates |
| `scan.py PROJECT --paths-only --public` | Directory entries and file metadata | Candidate file and skill manifest counts |
| `scan.py PROJECT` | File metadata and selected `SKILL.md` contents | Relative paths, declared skill names, duplicate groups, and fixed compatibility markers |
| `scan.py PROJECT --public` | File metadata and selected `SKILL.md` contents | Aggregate counts, including duplicates and skipped manifests |
| `recovery.py PROJECT` | Selected project paths, dated documents, skill manifests, and explicitly supplied evidence | Counts, classifications, and an optional Markdown or handoff draft |
| `health.py PROJECT` | Project files, within documented size limits | Structural statuses and aggregate counts without filenames by default |
| `restore.py preview --project PROJECT --zip BACKUP.zip` | One selected ZIP and project | Per-entry source, comparison destination, status, size, and SHA-256 |
| `app.ps1` | Project folder and optional selected ZIP | Four-stage Windows window; approved recovery into a new folder |

Use `--paths-only --public` for a first inventory of a private workspace when you only need totals. Detailed path and manifest reports may contain private project names. Review aggregates before sharing. Demonstrations intended for publication should use the bundled synthetic files.

Pass optional recovery evidence by explicit path. Each evidence flag can repeat.

```console
python -B recovery.py PROJECT --claude-jsonl CLAUDE.jsonl --codex-jsonl CODEX.jsonl --zip BACKUP.zip --bundle HISTORY.bundle
```

`--format markdown` renders the observations for review. `--format handoff` adds next actions for the detected conditions. The report can distinguish a clean or dirty worktree from a bundle whose header and prerequisites Git verifies. With corrupt, encrypted, or unsafe ZIPs, the result records the archive status and the command continues to review other inputs. SQLite databases and third-party agent history formats require separate adapters.

ZIP restore currently handles regular unencrypted file entries only. It checks each entry independently, so a healthy entry can be recovered even when another entry's DEFLATE data is damaged. When the ZIP central directory is missing, a conservative local-header reader can recover entries with explicit 32-bit sizes and verified CRC. That fallback is limited to 16 MiB per entry and 64 MiB total; data descriptors, ZIP64, encryption and unknown compression are not supported. It never guesses an offset or missing bytes. It excludes paths that look sensitive, rejects links and unsafe destinations, caps ordinary archives at 10,000 entries/256 MiB expanded and source hash verification at 512 MiB. It does not merge files or recover sessions, databases, Git state, permissions, or symlinks. Differences from a backup are evidence for review, not proof that the project file is corrupt.

Before recovery, the tool rejects parent traversal and output paths that resolve inside the source project. Preview marks duplicate names, case-insensitive collisions, file/directory prefix conflicts and the generated report name as ineligible. An unexpected I/O failure after output creation is recorded per selected file in the isolated output report. Temporary file bytes are removed on copy failure; earlier verified files remain. Re-scan if a backup or project changes after preview.

Pass `--no-git` to skip Git subprocesses, including worktree and bundle checks. This leaves Git statuses marked `unchecked` while the remaining evidence is reviewed.

## Find the address of a previous deployment

Run this search locally with the project's working directory, its trusted hosting domain, and explicitly selected logs or notes. Directory flags can repeat. The Claude input is a selected project partition. For Codex you can pass the local sessions or archived-sessions directory.

```console
python -B deploy_links.py PROJECT --domain example.net --claude-dir CLAUDE_PROJECT_LOGS --codex-dir CODEX_SESSIONS --note DEPLOYMENT_NOTES.md --format handoff
```

By default the output shows numbered addresses, source and line references, and dates when known. Source numbers follow Claude files, Codex files, then note arguments. Notes use their modification date. Use `--include-links` only for private local review. The command keeps root, preview, and staging routes. It reports only the scheme and host for other paths, and skips URLs containing query strings, fragments, credentials, or nondefault ports. It reads supported message text and skips unrelated or mixed workspaces, tool payloads and unsupported records. Finding a reference does not test the host or confirm which deployment is current.

For a Claude Code to Codex handoff, run the inventory on a safe project copy and pass only the session files you intend to inspect. Use the draft to check which inputs were supplied and which need local review. Then write down the last verified state and next action in your own handoff. The command can classify session records and cannot import or resume the session.

## Limitations and evidence

For this v0.1.1 Preview candidate, the local Windows 11 / Python 3.12.10 suite passed 39/39 tests and the WinForms smoke check passed. Controlled synthetic complete (1/0), partial (1/1), and failed (0/2) recovery runs verified output hashes and unchanged source hashes. Interactive picker/search, physical Ctrl/Shift and Esc input, Explorer opening and path copying on this build, higher-DPI behavior, and the candidate's Windows/Ubuntu GitHub Actions run remain unconfirmed. The independent Linux 27/27 result applies to v0.1.0 and is not evidence for this candidate.

- The local regression suite covers a temporary Git repository and bundle, healthy/damaged/DEFLATE-error ZIPs, malformed and oversized JSONL records, missing handoff evidence, conflicting skill manifests, distinct dated document versions, approval/cancel behavior, isolated ZIP recovery, output hashes, and unchanged source-project hashes.
- The end-to-end fixture compares SHA-256 digests of all temporary source files before and after the JSON report and handoff commands. It checks that a planted private string, the source project name, and selected input filenames stay out of both outputs.
- The detailed scanner reads up to 256 KiB per skill manifest. Recovery limits individual JSONL records to 1 MiB, individual evidence files to 256 MiB, and ZIPs to 10,000 entries and 256 MiB declared expanded size.
- Dated document comparison detects byte-level differences. The inventory handoff is a draft based on observations; the restore handoff records selected output paths and hashes. Structural checks cannot prove semantic completeness. Native agent-session import and resume remain future work.
- The Windows portable ZIP still needs Python 3.12+ installed. It does not import history into Claude Code or Codex, reconstruct missing bytes, restore databases or Git state, or merge recovered files into a project. No security certification or real-customer recovery result is claimed.

## What's next

OpenAI already provides a native path from Claude Code to Codex through [codex-plugin-cc](https://github.com/openai/codex-plugin-cc). Rather than reinventing that capability, ZARAM AgentRescue will explore how existing session-transfer tools can complement safe project recovery. Research planned: reverse Codex-to-Claude transfer, bidirectional context fidelity, synthetic round-trip validation, explicit user approval, unchanged source sessions, and privacy limits. This is research planned for v0.2; it is not implemented in v0.1.0.
- The scanner skips links, common credential names, and non-regular files. Paths and eligibility checks use filesystem metadata, and the tool assumes stable inputs supplied by a trusted local user. [Security and data handling](SECURITY.md)

## Prior work and attribution

The design review considered [aibackup](https://github.com/aurora/aibackup) at `ae2099547f8e6001b5e43d7a29ab0cb5ae043023` for archive verification and safe restore, and [codex-recall](https://github.com/Gurucyy/codex-recall) at `fcdec05f16e773b2aa6f10982b968c9c828e681a` for operation preview and approval. Both were reported as MIT licensed in the existing research. No source code or Rust/Tauri dependency from either repository is included. AgentRescue's per-entry failure isolation, conservative local-header salvage, source integrity check and local handoff are implemented here. See [third-party notices](THIRD_PARTY_NOTICES.md) for the exact review scope.

## Release preparation

Run the tests from the project root and keep `examples/synthetic` with the source. The candidate is under [MIT](LICENSE) with [third-party review notices](THIRD_PARTY_NOTICES.md). No third-party source code is imported. GitHub Actions can run the included workflow from a standalone repository once enabled. [Architecture](ARCHITECTURE.md) · [Contributing](CONTRIBUTING.md) · [Roadmap](ROADMAP.md) · [Changelog](CHANGELOG.md) · [Release notes](RELEASE-NOTES.md) · [Privacy](PRIVACY.md)
