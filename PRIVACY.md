# Privacy

The CLI processes files on the machine where you run it. It has no account, telemetry, upload, or network integration. When Git checks are enabled, it invokes installed Git locally to inspect repository status or verify a bundle.

Start with `scan.py PROJECT --paths-only --public` to count eligible paths and skill manifests without reading file contents. Detailed scan output can disclose relative paths and skill names. The recovery command reads the project records and evidence you point it at and emits a summary. Keep its reports private until you review them for sensitive context.

Use the bundled synthetic fixtures for public reports and issue reproduction. Leave conversation logs, credentials, customer files, private repository metadata, and identifying paths out of issues and pull requests. The CLI writes to standard output. Saving or sharing any output is under your control.

See [Security](SECURITY.md) for reporting and trust boundaries.
