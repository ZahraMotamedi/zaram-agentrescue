import hashlib
import json
from pathlib import Path
import struct
import subprocess
import sys
import tempfile
import unittest
import warnings
import zipfile

import restore


class RestoreTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="agentrescue-restore-")
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.project = self.root / "project"
        self.project.mkdir()
        (self.project / "kept.txt").write_text("original", encoding="utf-8")
        self.backup = self.root / "backup.zip"
        with zipfile.ZipFile(self.backup, "w", zipfile.ZIP_DEFLATED) as archive:
            archive.writestr("src/restored.py", "synthetic recovered file\n")
            archive.writestr(".env", "SYNTHETIC_SECRET_MARKER")

    def test_preview_approval_restore_and_hash_verification(self):
        before = hashlib.sha256((self.project / "kept.txt").read_bytes()).hexdigest()
        plan = restore.preview(self.backup, self.project)
        self.assertEqual([row["status"] for row in plan["entries"]], ["missing_in_project", "unsafe_or_excluded"])
        output = self.root / "recovered"
        with self.assertRaises(ValueError):
            restore.recover(plan, [], output)
        result = restore.recover(plan, ["src/restored.py"], output)
        self.assertEqual(hashlib.sha256((output / "src/restored.py").read_bytes()).hexdigest(),
                         result["files"][0]["sha256"])
        self.assertEqual(hashlib.sha256((self.project / "kept.txt").read_bytes()).hexdigest(), before)
        self.assertFalse((output / ".env").exists())
        self.assertTrue(result["source_project_unchanged"])
        self.assertTrue(Path(result["handoff"]).is_file())
        self.assertIn("source-project file hashes match", result["verification"])

    def test_existing_destination_is_rejected(self):
        plan = restore.preview(self.backup, self.project)
        with self.assertRaises(ValueError):
            restore.recover(plan, ["src/restored.py"], self.project)

    def test_output_inside_source_project_is_rejected(self):
        plan = restore.preview(self.backup, self.project)
        with self.assertRaises(ValueError):
            restore.recover(plan, ["src/restored.py"], self.project / "new-recovery")
        self.assertFalse((self.project / "new-recovery").exists())

    def test_parent_alias_into_source_is_rejected_before_any_write(self):
        (self.project / "existing").mkdir()
        before = {path.relative_to(self.project).as_posix(): hashlib.sha256(path.read_bytes()).hexdigest()
                  for path in self.project.rglob("*") if path.is_file()}
        plan = restore.preview(self.backup, self.project)
        aliased = self.project / "existing" / ".." / "forbidden-output"
        with self.assertRaisesRegex(ValueError, "parent traversal"):
            restore.recover(plan, ["src/restored.py"], aliased)
        self.assertFalse((self.project / "forbidden-output").exists())
        after = {path.relative_to(self.project).as_posix(): hashlib.sha256(path.read_bytes()).hexdigest()
                 for path in self.project.rglob("*") if path.is_file()}
        self.assertEqual(after, before)

    def test_healthy_entry_can_be_recovered_from_zip_with_damaged_entry(self):
        backup = self.root / "partly-damaged.zip"
        with zipfile.ZipFile(backup, "w", zipfile.ZIP_DEFLATED) as archive:
            archive.writestr("healthy.txt", "verified synthetic source")
            archive.writestr("damaged.txt", "broken payload " * 1000)
        with zipfile.ZipFile(backup) as archive:
            damaged = archive.getinfo("damaged.txt")
        payload = bytearray(backup.read_bytes())
        name_size, extra_size = struct.unpack_from("<HH", payload, damaged.header_offset + 26)
        payload[damaged.header_offset + 30 + name_size + extra_size] ^= 0xFF
        backup.write_bytes(payload)
        plan = restore.preview(backup, self.project)
        self.assertEqual([row["status"] for row in plan["entries"]],
                         ["missing_in_project", "unreadable_entry"])
        result = restore.recover(plan, ["healthy.txt"], self.root / "safe-output")
        self.assertEqual(len(result["files"]), 1)
        self.assertFalse((self.root / "safe-output" / "damaged.txt").exists())

    def test_changed_backup_is_refused_before_output_is_created(self):
        plan = restore.preview(self.backup, self.project)
        with self.backup.open("ab") as handle:
            handle.write(b"changed after preview")
        output = self.root / "refused-output"
        with self.assertRaisesRegex(ValueError, "changed after preview"):
            restore.recover(plan, ["src/restored.py"], output)
        self.assertFalse(output.exists())

    def test_windows_unsafe_and_case_colliding_names_are_excluded(self):
        backup = self.root / "unsafe-names.zip"
        with zipfile.ZipFile(backup, "w") as archive:
            for name in ("CON.txt", "src/a.py", "src/A.py", "src/trailing. ", "../escape.txt"):
                archive.writestr(name, "synthetic")
        plan = restore.preview(backup, self.project)
        self.assertEqual([row["status"] for row in plan["entries"]],
                         ["unsafe_or_excluded", "conflicting_archive_path", "conflicting_archive_path",
                          "unsafe_or_excluded", "unsafe_or_excluded"])

    def test_duplicate_prefix_and_report_name_conflicts_are_all_ineligible(self):
        backup = self.root / "conflicts.zip"
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", UserWarning)
            with zipfile.ZipFile(backup, "w") as archive:
                for name, body in (("same.txt", "first"), ("same.txt", "second"),
                                   ("file", "parent"), ("file/child.txt", "child"),
                                   ("RECOVERY-HANDOFF.md", "collision"), ("good.txt", "safe")):
                    archive.writestr(name, body)
        plan = restore.preview(backup, self.project)
        self.assertEqual([row["status"] for row in plan["entries"][:5]],
                         ["conflicting_archive_path"] * 5)
        self.assertEqual(plan["entries"][5]["status"], "missing_in_project")
        refused = self.root / "refused-conflict"
        with self.assertRaises(ValueError):
            restore.recover(plan, ["same.txt"], refused)
        self.assertFalse(refused.exists())
        output = self.root / "safe-only"
        result = restore.recover(plan, ["good.txt"], output)
        self.assertEqual(len(result["files"]), 1)
        self.assertFalse((output / "file").exists())

    def test_project_difference_is_reported_without_claiming_corruption(self):
        target = self.project / "src" / "restored.py"
        target.parent.mkdir()
        target.write_text("different valid work\n", encoding="utf-8")
        plan = restore.preview(self.backup, self.project)
        self.assertEqual(plan["entries"][0]["status"], "different_from_project")
        self.assertTrue(plan["entries"][0]["recoverable"])
        self.assertEqual(target.read_text(encoding="utf-8"), "different valid work\n")

    def test_cli_preview_then_approved_recovery(self):
        script = Path(restore.__file__).resolve()
        command = [sys.executable, "-B", str(script)]
        preview = subprocess.run(command + ["preview", "--project", str(self.project), "--zip", str(self.backup)],
                                 capture_output=True, text=True, check=True)
        plan = json.loads(preview.stdout)
        output = self.root / "cli-output"
        result = subprocess.run(command + ["recover", "--project", str(self.project), "--zip", str(self.backup),
                                        "--select", "src/restored.py", "--output", str(output),
                                        "--expected-sha256", plan["archive_sha256"]],
                                capture_output=True, text=True, check=True)
        self.assertEqual(len(json.loads(result.stdout)["files"]), 1)
        self.assertTrue((output / "src" / "restored.py").is_file())

    def test_local_header_salvages_verified_file_when_zip_directory_is_missing(self):
        backup = self.root / "missing-directory.zip"
        with zipfile.ZipFile(backup, "w", zipfile.ZIP_DEFLATED) as archive:
            archive.writestr("src/survived.py", "synthetic verified source\n")
        with zipfile.ZipFile(backup) as archive:
            directory_start = archive.start_dir
        backup.write_bytes(backup.read_bytes()[:directory_start])
        with self.assertRaises(zipfile.BadZipFile):
            zipfile.ZipFile(backup)
        plan = restore.preview(backup, self.project)
        self.assertEqual(plan["source_type"], "verified_local_headers")
        self.assertEqual(plan["entries"][0]["status"], "missing_in_project")
        result = restore.recover(plan, ["src/survived.py"], self.root / "salvaged-output")
        self.assertEqual(len(result["files"]), 1)
        self.assertEqual((self.root / "salvaged-output" / "src" / "survived.py").read_text(),
                         "synthetic verified source\n")

    def test_truncated_tail_keeps_only_earlier_verified_entry(self):
        backup = self.root / "truncated-tail.zip"
        with zipfile.ZipFile(backup, "w", zipfile.ZIP_DEFLATED) as archive:
            archive.writestr("first.txt", "verified earlier file")
            archive.writestr("second.txt", "later file " * 1000)
        with zipfile.ZipFile(backup) as archive:
            second = archive.getinfo("second.txt")
        payload = backup.read_bytes()
        name_size, extra_size = struct.unpack_from("<HH", payload, second.header_offset + 26)
        data_start = second.header_offset + 30 + name_size + extra_size
        backup.write_bytes(payload[:data_start + second.compress_size // 2])
        plan = restore.preview(backup, self.project)
        self.assertEqual(plan["archive_issue"], "truncated_tail_data")
        self.assertEqual([row["source"] for row in plan["entries"]], ["first.txt"])
        result = restore.recover(plan, ["first.txt"], self.root / "first-only")
        self.assertEqual(len(result["files"]), 1)


if __name__ == "__main__":
    unittest.main()
