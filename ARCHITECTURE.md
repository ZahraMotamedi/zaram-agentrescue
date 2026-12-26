# Architecture

AgentRescue is a local Python tool that classifies recovery evidence, scans common file formats, and restores approved backup files to an isolated directory. The Windows window uses built-in PowerShell WinForms and calls the same Python engine as the CLI.

```mermaid
flowchart LR
    Paths[Directory metadata] --> Scan[Path inventory]
    Scan --> Counts[Aggregate path counts]
    Scan --> Review[Selected skill and document review]
    Inputs[Explicit JSONL, ZIP and bundle paths] --> Checks[Evidence checks]
    Review --> Report[Recovery report]
    Checks --> Report
    Report --> Handoff[Handoff draft]
    Paths --> Health[Structural health scan]
    Inputs --> Preview[Per-entry ZIP preview]
    Preview --> Approval[User file selection and approval]
    Approval --> Restore[New recovery directory]
    Restore --> Verify[Source/output SHA-256 and recovery handoff]
```

| Component | Responsibility |
| --- | --- |
| `scan.py` | Inventories candidate paths and optionally reads bounded skill manifests. `--public` projects the inventory to aggregate counts. |
| `recovery.py` | Counts recognized JSONL records, checks ZIP integrity, compares selected dated documents, and optionally uses Git for worktree and bundle checks. |
| `health.py` | Performs bounded structural checks of selected project files; public mode emits counts without filenames. |
| `restore.py` | Builds a per-entry plan, compares backup hashes with project files, requires explicit selection and copies verified bytes to a new directory. |
| `salvage.py` | Reads only unambiguous ZIP local headers when the central directory is missing; verifies CRC and size. |
| `app.ps1` | Windows four-stage WinForms interface for project scan, preview, approval and recovery. |
| Output | JSON schema version 1 for recovery observations, Markdown for review, or a handoff draft suggesting next actions. |
| Tests | Isolated synthetic projects, sessions, archives, and a Git repository exercise supported and failed input combinations. |

Each explicit evidence input yields its own status so an unreadable source does not hide a successful check of another source. A valid bundle can coexist with a dirty Git worktree. A partial session means recognized records survived alongside records the parser could not classify. A healthy ZIP passed integrity checks within the archive limits.

Use the metadata-only aggregate mode when sharing inventory totals. Use detailed recovery on authorized stable inputs and add `--no-git` to exclude repository-local Git behavior. Backup selection and recovery approval remain with the user. SHA-256 comparison verifies copied bytes and unchanged source files; it cannot prove that a missing file once existed. [Security policy](SECURITY.md)
