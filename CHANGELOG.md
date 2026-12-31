# Changelog

## Unreleased

- Complete opt-in local `SHAREABLE-STATUS.json` for measured completed, partial, and failed recoveries, including zero recovered files. Counts reflect final verified output, source integrity is independent, and the same recovery ID appears in both reports.
- Record each selected file as recovered and verified, failed, not started, or rolled back in the private handoff. Preserve isolated partial output and remove only an interrupted temporary copy.
- Let local windows surface the isolated output and private handoff when a started recovery needs review.
- Record how many selected files had a different_from_project status at preview in the private recovery handoff.
- Add synthetic regression coverage for zero differences, same-size staged and unstaged edits, subset selection, and unchanged source files.

## v0.1.0 Preview · 2026-12-26

- Added pasteable local path dialogs for the project, backup ZIP, and recovery output parent.
- Added `START_AGENTRESCUE.cmd` for double-click launch with an explicit Python 3.12+ preflight.
- Recorded independent Linux CLI QA and synthetic Windows Cancel/Approve/Verify evidence in `QA-RESULTS-2026-12-26.md`.
- Added copyable source and Windows x64 portable ZIPs with SHA-256 checksums. Portable launch still requires Python 3.12+ and Windows PowerShell 5.1.
- Added v0.2 handoff research notes and an issue draft. No session-transfer feature is implemented in v0.1.0.

## 0.1.0 release candidate

- Inventory eligible paths and identify duplicate skill manifests.
- Produce a local readiness report for supplied history files, ZIP backups and Git bundles, with an optional handoff draft.
- Add aggregate-only and metadata-only scanner modes, an opt-out for Git checks, synthetic fixtures and a CI test workflow.

See [release notes](RELEASE-NOTES.md) for reproducible examples and limits.
# Unreleased · v0.1.0 Preview work

- Catch DEFLATE `zlib.error` while checking ZIPs and continue to later archives.
- Add a standard-library preview/approve/restore flow for selected ZIP files into a new directory, with unsafe-entry filtering and SHA-256 verification.
- Add a small Tkinter desktop entry point and synthetic recovery demo.
- Add third-party review notices. No upstream source code was copied.
- Add bounded structural project scanning and a WinForms Windows interface that runs on this machine without Tk/Tcl.
- Verify ZIP entries separately and salvage complete small entries from local headers when the central directory is absent.
- Add a persistent synthetic fixture generator and a locally approved MIT license.
- Reject canonical or parent-aliased output paths inside the source project before creating any directory.
- Mark all ZIP name and file/directory prefix collisions ineligible during preview, including the generated report name.
- Bind Windows selections to immutable plan indexes, disable sorting, and clear stale plans/results when inputs change.
