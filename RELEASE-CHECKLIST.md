# Release checklist

| Gate | Candidate status |
| --- | --- |
| Problem and scope | Local ZIP recovery in a new directory, alongside read-only inventory and a synthetic demo |
| Installation | Runs directly on Python. Git enables bundle verification. No third-party Python packages are needed |
| Regression suite | Previous source package passed 27/27 Windows/Python 3.12.10. Independent Linux/Python 3.12.16 review: 27/27, all four CLI Quick Start commands, Recovery Demo, archive checksums, and 23/23 portable file equality passed. The current archives changed documentation and added the README's two Portable link targets; tests were not repeated |
| Windows interface | WinForms smoke passed. Manual synthetic GUI run exercised path entry, Cancel with no output, and Approve/Verify into a separate folder with expected source/output hashes. The packaged launcher opened the window from a path with spaces. Open Recovery Folder remains unverified on the final package |
| Portable package | Current Portable contains 25 source-identical files, including CONTRIBUTING and the linked bug report template. Launcher, smoke, CLI and demos passed on the prior 23-file package; the current package adds those two documents only. Requires PowerShell 5.1 and Python 3.12+ on PATH. CPython 3.12.10 embeddable (PSF License Version 2) is not bundled because it could not be downloaded here; no-Python execution is not claimed |
| Hosted CI | Workflow included, not executed on a hosted service |
| Name | `zaram-agentrescue` is the proposed repository identifier and `ZARAM AgentRescue` the package name. An existing AgentRescue project was identified in prior review; confirm namespace/name availability and any required clearance before creating a public repository |
| License | MIT and `Copyright (c) 2026 Zahra Motamedi` approved by the founder for this local candidate; `LICENSE` added. Publication requires a separate approval |
| Publish review | `gh auth status` reports the stored `ZahraMotamedi` token invalid; target repo could not be verified. Re-authenticate and confirm target account/repository before any push or Release. Review allowlist, synthetic demo, notices and name collision |

Build the standalone repository from the approved file allowlist. Keep internal workspaces, audit logs, customer materials, previous conversations, and real backup evidence outside the candidate.
