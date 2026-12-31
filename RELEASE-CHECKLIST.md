# Release checklist

| Gate | Candidate status |
| --- | --- |
| Problem and scope | Local ZIP recovery in a new directory, alongside read-only inventory and a synthetic demo |
| Installation | Runs directly on Python. Git enables bundle verification. No third-party Python packages are needed |
| Regression suite | Local v0.1.1 candidate on Windows 11 / Python 3.12.10: 39/39 and smoke passed; synthetic complete/partial/failed runs passed. Independent Linux 27/27 applies to v0.1.0 only. Prior candidate archives passed CRC and committed-blob equality checks. Final archives and SHA256SUMS must match the final media/documentation commit; record their exact hashes in the release receipt. GitHub Actions Windows/Ubuntu Python 3.12 passed 39/39 each for `c8e7557` (run 52977534746). Require success on the final media/documentation commit before approval. |
| Windows interface | Bright Glass smoke and controlled synthetic outcomes passed locally at 96 DPI. Existing desktop recordings show native picker interaction, file selection, a partial result and Explorer output. Search, physical Ctrl/Shift/Esc, path copying and higher-DPI behavior are not independently confirmed. |
| Portable package | The prior v0.1.1 Portable passed extracted-package smoke and the synthetic recovery demo. Rebuild the final Portable from the final commit and verify every member against the source. Requirements remain Windows PowerShell 5.1 and Python 3.12+ on PATH; no standalone EXE or no-Python execution is claimed. |
| Hosted CI | Windows and Ubuntu passed on GitHub Actions for `c8e7557` (run 52977534746); verify the exact final commit run in the release receipt |
| Name | The public repository `ZahraMotamedi/zaram-agentrescue` and v0.1.0 Preview release already exist. Prepare v0.1.1 on an experimental branch; do not overwrite the existing release or publish before founder approval. |
| License | MIT and `Copyright (c) 2026 Zahra Motamedi` approved by the founder for this local candidate; `LICENSE` added. Publication requires a separate approval |
| Publish review | Candidate committed and pushed to `qa/v0.1.1-preview`. Read-only review found 37 candidate files and no scanned personal Windows paths or common credential patterns. The founder approved the sanitized MP4 and new README GIF. Keep the original raw recordings, original unredacted MP4 and case-study PDF outside public assets. Final archive and asset hashes belong in SHA256SUMS and the release receipt. Commit/push and CI were approved and completed; final Release approval remains pending. |

Build the standalone repository from the approved file allowlist. Keep internal workspaces, audit logs, customer materials, previous conversations, and real backup evidence outside the candidate.
