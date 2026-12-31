# Recovery Status release QA — 2026-12-31

## v0.1.1 Preview candidate

- Final Windows 11 build 26300, Python 3.12.10: 39/39 unit tests and WinForms smoke passed in a fresh copy. The ordinary launcher opened the native form. Native window captures document synthetic completed (1/0), partial (1/1), and failed (0/2) outcomes. Controlled button tests exercised Cancel, output creation, report scrolling, and the two source and output integrity checks. Optional JSON and the shared recovery ID were checked.
- Interactive picker, hardware Ctrl/Shift and Escape input, Explorer and clipboard on this build, and scale above 96 DPI remain pending. The prior interactive result applies to the earlier dark build. The Windows/Ubuntu Python 3.12 matrix will run on the approved candidate commit. Captures and QA harness outputs remain outside the repository.

## Manual result and final UI polish

- The founder's desktop run of the previous dark UI showed 2 selected, 1 difference, and Partial with 1 verified / 1 not recovered. Open Recovery Folder opened Explorer with the recovered file and both reports. The local synthetic output contained exactly those files. Shareable status reported an unchanged source, and the synthetic source bytes still matched the fixture.
- The final polish changes only app.ps1. It adds rounded buttons with accessible states, native DWM caption attributes, a dark confirmation with Cancel as both default and Escape action, and Windows Common Item Dialog folder selection and ZIP OpenFileDialog. Native picker colors follow Windows.
- Windows PowerShell smoke passed. The isolated UI harness clicked Cancel on the real modal and checked that no output existed, then approved the real modal and verified Partial 1/1, both reports, correct output bytes and unchanged source SHA-256. It checked the result controls at the minimum window size at 96 DPI. Evidence: Polish-Approve.png and Polish-Partial-Result.png in the local UI Evidence folder.
- Still pending on the polished build: interactive Common Item Dialog navigation/search and selection/cancel, picker screenshot, native title-bar appearance, and non-100% display scaling. The harness supplied synthetic input paths instead of operating the native picker. Full tests are reserved for the final candidate in GitHub Actions after approval.
- Existing Before UI.zip preserved. Before Polish app.ps1 is the immediate rollback, SHA-256 af77a93bb5fd94f9e89e6586c256e9e5e9757dc376d88f045c1570abbc296022. Polished app.ps1 SHA-256: 863e0da1e3dd33b952a3a0057103548e9d8a7a906cde4e1e04cf0ce13246f711.

## Windows interface refresh

- The previous UI was rechecked with the same synthetic two-file selection before promotion. Its WinForms form reported partial, with one verified and one not recovered. Both reports were present and Open Recovery Folder was enabled.
- Rollback checkpoint: local `Before UI.zip`, 37 entries, SHA-256 `d73a0d3045cfabea5aad044bb3232ebf696ed97be959ce37582d061859ca5c64`. ZIP integrity and each file's bytes were verified against the working tree before changing it. The promoted version changed only `app.ps1` relative to the checkpoint.
- Windows / Python 3.12.10: 39/39 unit tests and WinForms smoke passed in the separate copy. A QA harness exercised the actual WinForms button handlers and Python CLI. It supplied synthetic input paths and approval in place of modal dialogs and injected read failures only in the QA process.
- Completed: selected one of two files, verified 1/0, and confirmed the JSON opt-out left no JSON. Partial: selected both, verified 1/1 and both reports. Failed: selected both, verified 0/2, no recovered files, and both reports. Each case kept the source hash unchanged and enabled the output button. The backed-up content was checked when a file was recovered.
- Before/after PNGs are kept outside the repository in the local QA evidence folder. They were rendered from the actual displayed WinForms forms with synthetic data. Interactive clicks on the user's desktop, Explorer opening, and physical high DPI display behavior have not been independently confirmed for this refresh. WSL remains unavailable.

This is local synthetic QA for the proposed update. It is not a customer recovery or a released build.

## Baseline and isolation

- Tested the current local working tree based on public commit `6993a1e`; the update remains uncommitted and unpublished.
- Copied the 35 tracked product files into separate clean and fault-injection test directories. Neither the independent source checkout nor prior demo/output folders were used as recovery destinations.
- The fault injector exists only in the private QA directory. It allows preview to verify both synthetic ZIP entries, then raises an `OSError` while the second selected file is read during recovery.

## Results

| Check | Result |
| --- | --- |
| Clean Windows copy, Python 3.12.10 unit suite | 39/39 passed |
| Clean copy synthetic recovery demo | Passed; output file SHA-256 verified |
| Clean copy WinForms smoke | Passed |
| Fault copy WinForms smoke after status-display fix | Passed |
| Clean copy ordinary double-click launcher path | Started the AgentRescue WinForms process from a path with spaces; interactive controls not exercised in this check |
| Fault-injected CLI partial recovery | Exit code 2; 1 recovered and verified, 1 not recovered |
| Fault-injected private handoff | Created; includes both selected files and the same recovery ID as JSON |
| Fault-injected shareable JSON | Created with exactly the five public fields; sample: `docs/qa-status-partial.json` |
| Synthetic source file hashes | Unchanged before and after the partial recovery |
| Existing app and demo directories | Final file inventories and SHA-256 hashes match the baseline exactly; the synthetic source also matches |
| Interactive WinForms partial-failure path | Pending: this automated session cannot target its own WinForms process on the user desktop |
| Linux / WSL for this working tree | Not tested: WSL is not installed; no environment was installed |

The local GUI now displays measured recovered/failed counts and the location of both reports after a started recovery. WinForms initialization was tested; the partial-failure message and Open Recovery Folder still need an interactive run on the user desktop before they are claimed as verified. No screenshot is included until that run can be captured without private information.

## Limits

- A failed selection before output creation produces no recovery report.
- A later file failure leaves earlier verified files in the isolated output; recovery is not atomic.
- The clean copy is a fresh folder on this Windows machine, not a clean Windows installation.
- The previous independent Linux 27/27 report covers an earlier source archive, not this update.
