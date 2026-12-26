# Third-party notices

## Reviewed sources

These repositories were reviewed as references for this version. No source code was copied or adapted from them.

| Source | Revision | Paths reviewed | Use | Changes |
|---|---|---|---|---|
| [aurora/aibackup](https://github.com/aurora/aibackup) | `ae2099547f8e6001b5e43d7a29ab0cb5ae043023` | `src/aibackup/archive.py`, `src/aibackup/restore.py` in the existing local research copy | Code review only; MIT license noted in prior research | None; no code imported. Its DEFLATE verification error was not copied. |
| [Gurucyy/codex-recall](https://github.com/Gurucyy/codex-recall) | `fcdec05f16e773b2aa6f10982b968c9c828e681a` | `apps/desktop/src/components/RepairCenter.tsx`, `crates/codex-vault-core/src/repair/plan.rs` identified in the prior review | Workflow inspiration only, based on the prior review | No Rust/Tauri code or dependencies imported. The remote source was not fetched in this work session. |

The current implementation uses Python's standard library. The preview, explicit approval, isolated output, source/output SHA-256 checks and generated handoff are native code in this project. The references above are not runtime dependencies.

## Runtime packaging decision

The official [CPython 3.12.10 Windows x64 embeddable distribution](https://www.python.org/downloads/release/python-31210/) was evaluated as a packaging option. Python software is licensed under the [Python Software Foundation License Version 2](https://docs.python.org/3.12/license.html). No CPython binaries are included in these Preview archives: the official download endpoint could not be reached in the packaging environment, so redistribution and no-Python execution could not be tested. The Windows portable archive therefore requires a separately installed Python 3.12+ runtime. If a future archive redistributes CPython, it must include the matching upstream license and notices with the exact runtime version and checksums.
