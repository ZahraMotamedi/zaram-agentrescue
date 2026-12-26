"""Run a wholly synthetic before/after ZIP recovery in a temporary directory."""
from pathlib import Path
import sys
import tempfile
import zipfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import restore


with tempfile.TemporaryDirectory(prefix="agentrescue-public-demo-") as temporary:
    root = Path(temporary)
    project = root / "demo-project"
    project.mkdir()
    (project / "README.md").write_text("Synthetic demo project; one file is missing.\n", encoding="utf-8")
    backup = root / "demo-backup.zip"
    with zipfile.ZipFile(backup, "w", zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("src/hello.py", 'print("synthetic recovery demo")\n')
    plan = restore.preview(backup, project)
    print("BEFORE: src/hello.py is absent from the synthetic project")
    print("PREVIEW:", plan["entries"])
    result = restore.recover(plan, ["src/hello.py"], root / "demo-recovered")
    print("AFTER: src/hello.py restored and SHA-256 verified")
    print("OUTPUT:", result["output"])
    print("HANDOFF:", result["handoff"])
