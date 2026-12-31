# Release checklist

| Gate | Candidate status |
| --- | --- |
| Problem and scope | Local ZIP recovery in a new directory, alongside read-only inventory and a synthetic demo |
| Installation | Runs directly on Python. Git enables bundle verification. No third-party Python packages are needed |
| Regression suite | Local v0.1.1 candidate on Windows 11 / Python 3.12.10: 39/39 and smoke passed; synthetic complete/partial/failed runs passed. Independent Linux 27/27 applies to v0.1.0 only. Candidate source/Portable ZIPs and SHA256SUMS are not yet built or verified. GitHub Actions Windows/Ubuntu Python 3.12 passed 39/39 each for `60bac7c` (run 52977386933). |
| Windows interface | Bright Glass smoke and controlled synthetic outcomes passed locally at 96 DPI. Native Browse/Search, physical Ctrl/Shift and Esc, Explorer open/path copying, and higher-DPI behavior on the final candidate remain unconfirmed. |
| Portable package | No v0.1.1 Portable ZIP has been built yet. Planned requirements remain Windows PowerShell 5.1 and Python 3.12+ on PATH; no standalone EXE or no-Python execution is claimed. |
| Hosted CI | Windows and Ubuntu passed on GitHub Actions for `60bac7c` (run 52977386933) |
| Name | The public repository `ZahraMotamedi/zaram-agentrescue` and v0.1.0 Preview release already exist. Prepare v0.1.1 on an experimental branch; do not overwrite the existing release or publish before founder approval. |
| License | MIT and `Copyright (c) 2026 Zahra Motamedi` approved by the founder for this local candidate; `LICENSE` added. Publication requires a separate approval |
| Publish review | Candidate committed and pushed to `qa/v0.1.1-preview`. Read-only review found 37 candidate files and no scanned personal Windows paths or common credential patterns. Submitted case-study and promo assets are held out because they expose project-specific labels and metrics. The new candidate ZIP hashes do not exist yet. Commit/push and CI were approved and completed; final Release approval remains pending. |

Build the standalone repository from the approved file allowlist. Keep internal workspaces, audit logs, customer materials, previous conversations, and real backup evidence outside the candidate.
