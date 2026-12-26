# Contributing

This project uses Python 3.12 or later and the standard library. Install Git if you want to run the synthetic bundle integration test. Start in the repository root.

```console
python -B -m unittest -v
python -B scan.py examples/synthetic --paths-only --public
python -B recovery.py examples/synthetic --no-git --format handoff
```

For a bug report, include the project revision, operating system, Python version, command with fictional paths, and expected and observed behavior. Reproduce the issue with a minimal synthetic example. For a documentation or code change, describe who it helps and how you verified it. Changes to CLI flags, JSON fields, or status meanings should include corresponding documentation updates and a regression test when behavior changes.

Keep fixture contents fictional. Check public summaries for unexpected paths, identifiers, or raw input. For privacy or security issues, follow the private intake described in the security policy. [Security policy](SECURITY.md)
