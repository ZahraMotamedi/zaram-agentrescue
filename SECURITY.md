# Security and data handling

Run the inventory against a project directory you are authorized to inspect. Use a stable, read-only snapshot for evidence you did not create. Run on a local machine with access limited to the project and files you selected.

The scanner uses relative paths and skips common credential names, symlinks, and Windows junctions. Detailed output can include private names even when filenames pass these filters. `--paths-only --public` uses metadata and emits aggregate counts. `--public` alone still reads selected skill manifests to compute counts. Review the intended audience before sharing either type of output.

The read-only `recovery.py` command inspects supplied JSONL files for recognized record types and compares eligible dated documents by content hash. It emits observations without raw records, document contents, Git response text, or archive entry names. `health.py` reports counts by default; `--details` includes local filenames and must remain private. Structural readability does not prove that a project is complete.

`restore.py` and the Windows window inspect selected ZIP entries and can copy only selected verified regular files to a new directory after approval. They do not write into the original project. A damaged entry cannot be repaired without complete verified bytes. The local-header salvage path requires explicit sizes, supported compression, CRC and SHA-256 verification; it cannot reconstruct a lost tail or missing source file. Detailed plans, recovered filenames and generated handoffs can reveal private project information. Keep them out of public demos and bug reports. Treat bundles and archives as untrusted evidence. A verified Git bundle still requires an authorized restore plan, especially when working changes are present outside the bundle.

Use `--no-git` when you do not trust repository-local Git configuration or do not need worktree and bundle checks. The option skips every Git subprocess. When you need Git checks, use a trusted installation and an isolated snapshot whose local configuration you reviewed. Run the path-only inventory when you only need metadata.

The deployment search reads supported user and assistant message text from explicitly selected local session directories and notes. It checks workspace metadata before using a session and never executes messages or opens found URLs. Reports omit addresses by default. With `--include-links`, treat the output as private even when a URL contains only a host or a simple route. Review reports before sharing because source numbers, record positions and dates may still reveal internal activity.

Report concerns to the project maintainer through an existing private channel. Include the release revision, operating system, and a synthetic fixture where practical. Share sensitive evidence only through an agreed approved channel.
