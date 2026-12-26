# Roadmap

## v0.2 Research · safe bidirectional Claude Code ↔ Codex handoff

OpenAI already provides a native path from Claude Code to Codex through [codex-plugin-cc](https://github.com/openai/codex-plugin-cc). Rather than reinventing that capability, ZARAM AgentRescue will explore how existing session-transfer tools can complement safe project recovery.

Research planned:

- Reverse Codex-to-Claude transfer.
- Bidirectional context fidelity.
- Synthetic round-trip validation.
- Explicit user approval.
- Unchanged source sessions.
- Privacy limits.

This work is research planned, not implemented in v0.1.0. No session conversion or transfer feature is included in the current Preview.

| Milestone | Outcome | Evidence required |
| --- | --- | --- |
| Recovery inventory preview | Report which selected sources can inform a handoff | Reproducible command examples, synthetic tests, and an aggregate path-only trial on an authorized internal project |
| Handoff guidance for incomplete evidence | Distinguish files that were not supplied from supplied evidence that is incomplete, and ask for the last verified state when the handoff is absent | Test the draft with a partial Claude Code session and no Codex input. Repeat the workflow on a sanitized project copy. |
| Deployment reference recovery | Find an address for a selected project and domain, show the lines and dates, and draft a handoff for review | Recover a known preview from real local records and corroborate it with an independent source. Test mixed workspace rejection and safe output. |
| Decisions and unfinished work | Surface source-backed candidates for maintainer review | Compare candidates with an independently reviewed handoff. Measure omissions and false attribution. |
| Native session portability | Evaluate upstream adapters in isolated profiles and report exactly what transfers | Test the supported client versions in both directions. Keep existing session stores unchanged and verify resume separately. |
| Traceable recovery options | Help a maintainer match findings to specific evidence within a private local report | Source references, explicit confidence and status, and tests for contradictory evidence |
| Restore preview | Show the planned changes to a new local destination before copying anything | Explicit file selection, limits, and reproducible tests of damaged and incomplete inputs |
| Assisted recovery | Apply an approved restore plan into a new destination | Verified output, unchanged sources, and independently reviewed privacy and archive handling |

Evaluate the preview by comparing the time and accuracy of a maintainer identifying a justified next action with and without the report. Record missed evidence and unsafe restore suggestions alongside time. Dates and further packaging depend on trial results.
