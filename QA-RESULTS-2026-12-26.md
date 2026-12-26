# v0.1.0 Preview QA evidence

## Independent Linux review

The founder supplied an independent final review of the then-current source and portable ZIPs: Linux/Python 3.12.16, **27/27 tests passed**, the four documented Quick Start commands passed, and the Recovery Demo passed. Both archive hashes matched `SHA256SUMS`; all 23 files in that reviewed Portable ZIP were byte-identical to files in the source ZIP. The reviewed ZIP SHA-256 values were `dc95f3966e23675b549f14f6d820f6f3f181a8df01a26011c06b74b16dbf2698` (source) and `a5598095229338b16080fc58f509cc2ebc88aab67290c54dad9d4f6f473318a6` (portable).

The independent Linux report predates the later documentation and demo-asset refresh; it was not rerun against these exact archives. The updated source archive contains 35 files and Portable contains 26 files selected from the source allowlist. Both include docs/demo.gif so the README image works in each package. The edited MP4 is a separate Release asset and is not included in either ZIP.

## Code and CLI

- Windows, Python 3.12.10: 27/27 unit tests passed; WinForms initialization and selection-identity smoke passed.
- Independent Linux report, Python 3.12.16: 27/27 unit tests and all four documented CLI Quick Start commands passed. Its input was the 31-file predecessor ZIP with SHA-256 `95b02ac4de1a503fe41cdc51d70e68067b277e0843194d4e6d2b68183c80ee80`. That archive contained the same recovery engine but predates the Windows pasted-path dialog and portable launcher in this package. The report also tested synthetic duplicate/path/symlink conflicts, source hashes and output digest.
- The current package uses the same tested Python modules. Linux has not run against this exact repackaged archive, and hosted CI has not run.

## Synthetic Windows GUI run

- Project: two synthetic text files, `README.md` and `HANDOFF.md`.
- Backup: a synthetic ZIP containing only `src/hello.py`.
- Cancel path: after selecting the missing file, choosing **No** created no recovery directory. The source contained the same two files afterward. Their SHA-256 values matched the recorded pre-run values.
- Approve path: selecting the same row, choosing **Yes**, and choosing a separate output parent produced `src/hello.py` and `RECOVERY-HANDOFF.md`. The recovered file SHA-256 was `177e812f13449cffa68a565a138aa4c1e937f5f534af732ab4e4639bd6eb5c6d`; it matched the ZIP entry. Both source SHA-256 values remained unchanged.
- The actual run used the Windows UI with pasted-path dialogs and a path containing spaces in the extracted application location. The founder-supplied edited Windows MP4 and GIF show the synthetic project and ZIP scan, selected-file approval, Recovery verified, then **Open Recovery Folder** opening the output. Explorer shows src and RECOVERY-HANDOFF.md; src contains hello.py.
- Before this documentation-and-demo-asset refresh, Windows/Python 3.12.10 passed 27/27 tests on the previous source ZIP; the Portable app passed smoke, all four CLI Quick Start commands, synthetic recovery demo, and GUI demo preparation. The launcher opened the WinForms window from a spaced path.
- The updated source/Portable archives must preserve those results because no executable code changed; these exact doc-refresh archives have not had the unit suite repeated. The final refreshed ZIP hashes are listed in SHA256SUMS; all 26 Portable files are sourced byte-for-byte from the source allowlist.
- A bounded scan of both extracted archives for common API-key, GitHub-token, AWS-key, bearer-token, private-key, and local Windows user-path shapes found no matches. This is not a comprehensive secret audit.
- Expected hashes for the deterministic generated fixture: `HANDOFF.md` `6e390120fa9f8f2b62c0a7da5818af9007c720876a3dc237ef2c1d04ac97ef52`; `README.md` `e0a1d793e18a4fc469c1c5b8f5873eb8b6fa363ea90eb8563f0ba7ca41329395`. Both values were observed in the exercised GUI project after Cancel and after approved recovery. The unit suite separately compares the source inventory before and after recovery.

## Boundaries

The demo is synthetic and does not prove recovery of a real customer project. The founder-supplied edited Windows recording now documents **Open Recovery Folder** opening the verified output folder. This assistant did not repeat the GUI run. No Linux GUI, clean Windows-machine or no-Python test is claimed. GitHub Actions status is reported from the pushed workflow; no installer or EXE build is claimed. The portable ZIP requires Python 3.12+ and Windows PowerShell 5.1. The Python embeddable distribution was considered but not included because this environment could not download its official archive for a package test.
