"""Prepare a persistent, entirely synthetic project and ZIP for the Windows UI."""
import argparse
from pathlib import Path
import zipfile


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path, help="new directory that does not exist")
    args = parser.parse_args()
    root = args.output.absolute()
    if root.exists() or not root.parent.is_dir():
        parser.error("Choose a new directory under an existing parent.")
    project = root / "project"
    project.mkdir(parents=True)
    (project / "README.md").write_text(
        "# Synthetic unfinished project\n\nThe application file is missing. Restore it from backup.zip.\n",
        encoding="utf-8")
    (project / "HANDOFF.md").write_text(
        "# Synthetic handoff\n\nNext: recover src/hello.py from the supplied backup.\n",
        encoding="utf-8")
    backup = root / "backup.zip"
    with zipfile.ZipFile(backup, "w", zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("src/hello.py", 'print("Synthetic AgentRescue demo")\n')
    print(f"Project: {project}")
    print(f"Backup: {backup}")
    print("Choose these two paths in app.ps1; select src/hello.py; approve the new output folder.")


if __name__ == "__main__":
    main()
