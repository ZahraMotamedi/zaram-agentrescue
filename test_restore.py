import hashlib
import io
from contextlib import redirect_stdout, redirect_stderr
import shutil
import json
from pathlib import Path
import struct
import subprocess
import sys
import tempfile
import unittest
from unittest import mock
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
        self.assertFalse((output / "SHAREABLE-STATUS.json").exists())
        self.assertEqual((result["outcome"], result["recovered_count"], result["failed_count"]),
                         ("completed", 1, 0))
        self.assertEqual(result["file_results"],
                         [{"source": "src/restored.py", "status": "recovered_verified"}])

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
                                        "--expected-sha256", plan["archive_sha256"],
                                        "--shareable-status"],
                                capture_output=True, text=True, check=True)
        self.assertEqual(len(json.loads(result.stdout)["files"]), 1)
        self.assertTrue((output / "src" / "restored.py").is_file())
        self.assertEqual(json.loads((output / "SHAREABLE-STATUS.json").read_text())["recovered_count"], 1)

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


    def test_handoff_reports_zero_selected_preview_differences(self):
        same = self.project / "same.txt"
        same.write_bytes(b"synthetic unchanged")
        backup = self.root / "same.zip"
        with zipfile.ZipFile(backup, "w") as archive:
            archive.writestr("same.txt", b"synthetic unchanged")
        plan = restore.preview(backup, self.project)
        self.assertEqual(plan["entries"][0]["status"], "matches_project")
        before = {path.relative_to(self.project).as_posix(): hashlib.sha256(path.read_bytes()).hexdigest()
                  for path in self.project.rglob("*") if path.is_file()}
        output = self.root / "same-output"
        result = restore.recover(plan, ["same.txt"], output)
        handoff = Path(result["handoff"]).read_text(encoding="utf-8")
        self.assertIn("0 selected files differed at preview.", handoff)
        self.assertTrue(result["source_project_unchanged"])
        self.assertEqual((output / "same.txt").read_bytes(), b"synthetic unchanged")
        after = {path.relative_to(self.project).as_posix(): hashlib.sha256(path.read_bytes()).hexdigest()
                 for path in self.project.rglob("*") if path.is_file()}
        self.assertEqual(after, before)

    @unittest.skipUnless(shutil.which("git"), "Git is optional")
    def test_handoff_counts_selected_staged_and_unstaged_same_size_edits(self):
        originals = {"staged.txt": b"chart 10x20\n", "unstaged.txt": b"limit 10x20\n"}
        changes = {"staged.txt": b"chart 12x22\n", "unstaged.txt": b"limit 12x22\n"}
        for name, body in originals.items():
            (self.project / name).write_bytes(body)
        subprocess.run(["git", "init", "-q"], cwd=self.project, check=True, capture_output=True)
        subprocess.run(["git", "add", "."], cwd=self.project, check=True, capture_output=True)
        subprocess.run(["git", "-c", "user.name=AgentRescue Demo", "-c", "user.email=demo@example.invalid",
                        "-c", "commit.gpgsign=false", "commit", "-qm", "synthetic baseline"],
                       cwd=self.project, check=True, capture_output=True)
        for name, body in changes.items():
            self.assertEqual(len(body), len(originals[name]))
            (self.project / name).write_bytes(body)
        subprocess.run(["git", "add", "staged.txt"], cwd=self.project, check=True, capture_output=True)
        status = subprocess.run(["git", "status", "--porcelain", "--", "staged.txt", "unstaged.txt"],
                                cwd=self.project, check=True, capture_output=True, text=True)
        states = {line[3:]: line[:2] for line in status.stdout.splitlines()}
        self.assertEqual(states, {"staged.txt": "M ", "unstaged.txt": " M"})
        backup = self.root / "differences.zip"
        with zipfile.ZipFile(backup, "w") as archive:
            for name, body in originals.items():
                archive.writestr(name, body)
        plan = restore.preview(backup, self.project)
        self.assertEqual({row["source"]: row["status"] for row in plan["entries"]},
                         {name: "different_from_project" for name in originals})
        before = {path.relative_to(self.project).as_posix(): hashlib.sha256(path.read_bytes()).hexdigest()
                  for path in self.project.rglob("*") if path.is_file()}
        subset = restore.recover(plan, ["staged.txt"], self.root / "subset-output")
        self.assertEqual((subset["recovered_count"], subset["failed_count"]), (1, 0))
        self.assertEqual([row["source"] for row in subset["file_results"]], ["staged.txt"])
        subset_handoff = Path(subset["handoff"]).read_text(encoding="utf-8")
        self.assertIn("1 selected file differed at preview.", subset_handoff)
        self.assertNotIn("2 selected files differed at preview.", subset_handoff)
        self.assertFalse((self.root / "subset-output" / "unstaged.txt").exists())
        self.assertEqual((self.root / "subset-output" / "staged.txt").read_bytes(), originals["staged.txt"])
        full = restore.recover(plan, list(originals), self.root / "both-output")
        full_handoff = Path(full["handoff"]).read_text(encoding="utf-8")
        self.assertIn("2 selected files differed at preview.", full_handoff)
        self.assertTrue(subset["source_project_unchanged"])
        self.assertTrue(full["source_project_unchanged"])
        for name, body in originals.items():
            self.assertEqual((self.root / "both-output" / name).read_bytes(), body)
        after = {path.relative_to(self.project).as_posix(): hashlib.sha256(path.read_bytes()).hexdigest()
                 for path in self.project.rglob("*") if path.is_file()}
        self.assertEqual(after, before)


    def test_optional_shareable_status_is_private_data_free_and_stable(self):
        plan = restore.preview(self.backup, self.project)
        before = hashlib.sha256((self.project / "kept.txt").read_bytes()).hexdigest()
        output = self.root / "shared-output"
        result = restore.recover(plan, ["src/restored.py"], output, share_status=True)
        status_file = Path(result["shareable_status"])
        first = json.loads(status_file.read_text(encoding="utf-8"))
        self.assertEqual(set(first), {"recovery_id", "outcome", "recovered_count",
                                      "failed_count", "source_integrity"})
        self.assertEqual((first["outcome"], first["recovered_count"], first["failed_count"],
                          first["source_integrity"]), ("completed", 1, 0, "unchanged"))
        self.assertTrue(first["recovery_id"])
        self.assertNotIn(str(self.project), status_file.read_text(encoding="utf-8"))
        self.assertNotIn("src/restored.py", status_file.read_text(encoding="utf-8"))
        self.assertNotIn("sha256", status_file.read_text(encoding="utf-8").lower())
        self.assertEqual(first, json.loads(status_file.read_text(encoding="utf-8")))
        with self.assertRaises(ValueError):
            restore.recover(plan, ["src/restored.py"], output, share_status=True)
        self.assertEqual(first, json.loads(status_file.read_text(encoding="utf-8")))
        self.assertEqual(before, hashlib.sha256((self.project / "kept.txt").read_bytes()).hexdigest())
        self.assertTrue(Path(result["handoff"]).is_file())

    def test_shareable_status_unknown_requires_explicit_result_state(self):
        synthetic_result = {"outcome": "completed", "recovered_count": 12,
                            "failed_count": 0, "source_project_unchanged": None,
                            "output": "private path", "sha256": "private digest"}
        status = restore.shareable_status(synthetic_result, "demo-002")
        self.assertEqual(status, {"recovery_id": "demo-002", "outcome": "completed",
                                  "recovered_count": 12, "failed_count": 0,
                                  "source_integrity": "unknown"})
        with self.assertRaises(ValueError):
            restore.shareable_status({"outcome": "completed", "recovered_count": 1,
                                      "failed_count": 0, "source_project_unchanged": "guessed"}, "x")
        with self.assertRaisesRegex(ValueError, "disagree"):
            restore.shareable_status({"outcome": "completed", "recovered_count": 1,
                                      "failed_count": 1, "source_project_unchanged": True}, "x")

    def test_partial_failure_reports_verified_first_and_unstarted_remaining(self):
        backup = self.root / "two-files.zip"
        with zipfile.ZipFile(backup, "w") as archive:
            archive.writestr("first.txt", "synthetic first")
            archive.writestr("second.txt", "synthetic second")
            archive.writestr("third.txt", "synthetic third")
        plan = restore.preview(backup, self.project)
        before = hashlib.sha256((self.project / "kept.txt").read_bytes()).hexdigest()
        original_open = zipfile.ZipFile.open
        def fail_second(archive, member, *args, **kwargs):
            if getattr(member, "filename", member) == "second.txt":
                raise OSError("synthetic read failure")
            return original_open(archive, member, *args, **kwargs)
        output = self.root / "partial-output"
        with mock.patch.object(zipfile.ZipFile, "open", fail_second):
            result = restore.recover(plan, ["first.txt", "second.txt", "third.txt"], output,
                                     share_status=True)
        self.assertTrue((output / "first.txt").is_file())
        self.assertFalse((output / "third.txt").exists())
        self.assertEqual([(r["source"], r["status"]) for r in result["file_results"]],
                         [("first.txt", "recovered_verified"), ("second.txt", "failed"),
                          ("third.txt", "not_started")])
        self.assertEqual((result["outcome"], result["recovered_count"], result["failed_count"]),
                         ("partial", 1, 2))
        status_text = (output / "SHAREABLE-STATUS.json").read_text()
        self.assertEqual(json.loads(status_text), restore.shareable_status(result))
        self.assertNotIn(str(self.project), status_text)
        self.assertNotIn("first.txt", status_text)
        self.assertNotIn(plan["archive_sha256"], status_text)
        self.assertIn(result["recovery_id"], (output / "RECOVERY-HANDOFF.md").read_text())
        self.assertEqual(before, hashlib.sha256((self.project / "kept.txt").read_bytes()).hexdigest())

    def test_first_file_failure_has_zero_recovered_and_report(self):
        backup = self.root / "first-failure.zip"
        with zipfile.ZipFile(backup, "w") as archive:
            archive.writestr("a.txt", "synthetic first")
            archive.writestr("b.txt", "synthetic second")
        plan = restore.preview(backup, self.project)
        original_open = zipfile.ZipFile.open
        def fail_first(archive, member, *args, **kwargs):
            if getattr(member, "filename", member) == "a.txt":
                raise OSError("synthetic first read failure")
            return original_open(archive, member, *args, **kwargs)
        before = restore._project_hashes(self.project)
        output = self.root / "failed-output"
        with mock.patch.object(zipfile.ZipFile, "open", fail_first):
            result = restore.recover(plan, ["a.txt", "b.txt"], output, share_status=True)
        self.assertEqual((result["outcome"], result["recovered_count"], result["failed_count"]),
                         ("failed", 0, 2))
        self.assertEqual([row["status"] for row in result["file_results"]], ["failed", "not_started"])
        self.assertEqual(json.loads((output / "SHAREABLE-STATUS.json").read_text())["outcome"], "failed")
        self.assertEqual(restore._project_hashes(self.project), before)

    def test_partial_temporary_file_is_rolled_back_and_not_counted(self):
        plan = restore.preview(self.backup, self.project)
        class BrokenStream(io.BytesIO):
            def read(self, size=-1):
                if self.tell():
                    raise OSError("synthetic interrupted stream")
                return super().read(4)
        original_open = zipfile.ZipFile.open
        def interrupted(archive, member, *args, **kwargs):
            if getattr(member, "filename", member) == "src/restored.py":
                return BrokenStream(b"synthetic recovered file\n")
            return original_open(archive, member, *args, **kwargs)
        output = self.root / "rolled-back-output"
        before = restore._project_hashes(self.project)
        with mock.patch.object(zipfile.ZipFile, "open", interrupted):
            result = restore.recover(plan, ["src/restored.py"], output, share_status=True)
        self.assertEqual((result["outcome"], result["recovered_count"], result["failed_count"]),
                         ("failed", 0, 1))
        self.assertEqual(result["file_results"][0]["status"], "rolled_back")
        self.assertFalse((output / "src/restored.py.agentrescue-partial").exists())
        self.assertFalse((output / "src/restored.py").exists())
        self.assertEqual(restore._project_hashes(self.project), before)

    def test_final_hash_mismatch_is_not_counted_as_recovered(self):
        plan = restore.preview(self.backup, self.project)
        output = self.root / "hash-mismatch-output"
        original_hash = restore._file_hash
        def mismatched(path):
            if Path(path).resolve() == (output / "src/restored.py").resolve():
                return "0" * 64
            return original_hash(path)
        before = restore._project_hashes(self.project)
        with mock.patch.object(restore, "_file_hash", mismatched):
            result = restore.recover(plan, ["src/restored.py"], output, share_status=True)
        self.assertEqual((result["outcome"], result["recovered_count"], result["failed_count"]),
                         ("failed", 0, 1))
        self.assertEqual(result["file_results"][0]["status"], "failed")
        self.assertEqual(restore._project_hashes(self.project), before)

    def test_unknown_source_integrity_is_independent_of_recovery_outcome(self):
        plan = restore.preview(self.backup, self.project)
        original_hashes = restore._project_hashes
        calls = 0
        def hashes_then_unavailable(root):
            nonlocal calls
            calls += 1
            if calls == 2:
                raise OSError("synthetic integrity read failure")
            return original_hashes(root)
        output = self.root / "unknown-integrity-output"
        with mock.patch.object(restore, "_project_hashes", hashes_then_unavailable):
            result = restore.recover(plan, ["src/restored.py"], output, share_status=True)
        status_text = (output / "SHAREABLE-STATUS.json").read_text()
        self.assertEqual((result["outcome"], result["source_project_unchanged"]),
                         ("completed", None))
        self.assertEqual(json.loads(status_text)["source_integrity"], "unknown")
        self.assertNotIn(str(self.project), status_text)
        self.assertNotIn("restored.py", status_text)
        self.assertEqual(original_hashes(self.project), {"kept.txt": hashlib.sha256(b"original").hexdigest()})

    def test_changed_source_integrity_flag_is_independent_of_file_count(self):
        plan = restore.preview(self.backup, self.project)
        original_hashes = restore._project_hashes
        calls = 0
        def hashes_then_changed(root):
            nonlocal calls
            calls += 1
            hashes = original_hashes(root)
            return {**hashes, "kept.txt": "0" * 64} if calls == 2 else hashes
        output = self.root / "changed-integrity-output"
        with mock.patch.object(restore, "_project_hashes", hashes_then_changed):
            result = restore.recover(plan, ["src/restored.py"], output, share_status=True)
        self.assertEqual((result["outcome"], result["recovered_count"],
                          result["source_project_unchanged"]), ("completed", 1, False))
        self.assertEqual(json.loads((output / "SHAREABLE-STATUS.json").read_text())["source_integrity"],
                         "changed")
        self.assertEqual(original_hashes(self.project)["kept.txt"], hashlib.sha256(b"original").hexdigest())

    def test_unknown_counts_are_null_not_invented(self):
        status = restore.shareable_status({"outcome": "unknown", "recovered_count": None,
                                           "failed_count": None, "source_project_unchanged": None}, "unknown-id")
        self.assertEqual((status["outcome"], status["recovered_count"], status["failed_count"],
                          status["source_integrity"]), ("unknown", None, None, "unknown"))

    def test_cli_prints_failed_result_and_exits_nonzero(self):
        plan = restore.preview(self.backup, self.project)
        output = self.root / "cli-failed-output"
        stdout, stderr = io.StringIO(), io.StringIO()
        original_open = zipfile.ZipFile.open
        def fail_read(archive, member, *args, **kwargs):
            if getattr(member, "filename", member) == "src/restored.py":
                raise OSError("synthetic CLI read failure")
            return original_open(archive, member, *args, **kwargs)
        argv = ["restore.py", "recover", "--project", str(self.project), "--zip", str(self.backup),
                "--select", "src/restored.py", "--output", str(output),
                "--expected-sha256", plan["archive_sha256"], "--shareable-status"]
        with mock.patch.object(sys, "argv", argv), mock.patch.object(restore, "preview", return_value=plan), \
             mock.patch.object(zipfile.ZipFile, "open", fail_read), redirect_stdout(stdout), redirect_stderr(stderr):
            with self.assertRaises(SystemExit) as stopped:
                restore.main()
        self.assertEqual(stopped.exception.code, 2)
        self.assertEqual(json.loads(stdout.getvalue())["outcome"], "failed")
        self.assertIn("review the recovery report", stderr.getvalue())
        self.assertEqual(json.loads((output / "SHAREABLE-STATUS.json").read_text())["failed_count"], 1)


if __name__ == "__main__":
    unittest.main()
