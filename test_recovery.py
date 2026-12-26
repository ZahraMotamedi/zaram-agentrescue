import hashlib
import json
import os
from pathlib import Path
import shutil
import struct
import subprocess
import sys
import tempfile
import unittest
from unittest import mock
import zipfile

import recovery


FIXTURE_MARKER = "SYNTHETIC_PRIVATE_SENTINEL"
SCRIPT = Path(recovery.__file__).resolve()


class RecoveryTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory(prefix="agentrescue-test-")
        self.addCleanup(temporary.cleanup)
        self.directory = Path(temporary.name)
        self.project = self.directory / "synthetic-project"
        self.project.mkdir()

    def test_jsonl_continues_after_an_overlong_or_malformed_record(self):
        path = self.directory / "session.jsonl"
        path.write_bytes(b"x" * (recovery.MAX_LINE * 2) + b'\n{bad\n{"type":"response_item"}\n')
        report = recovery.session_file(path, "codex")
        self.assertEqual(report, {
            "provider": "codex", "status": "partial", "recognized": 1, "unrecognized": 0, "malformed": 2,
        })

    def test_session_read_stops_if_file_grows_past_the_input_limit(self):
        path = self.directory / "session.jsonl"
        path.write_text('{"type":"user"}\n' * 3, encoding="utf-8")
        with (
            mock.patch.object(recovery, "MAX_INPUT", 20),
            mock.patch.object(recovery, "regular_input", return_value=True),
        ):
            report = recovery.session_file(path, "claude")
        self.assertEqual(report["status"], "limit")
        self.assertEqual(report["recognized"], 1)

    def test_zip_reports_unsafe_names_without_extracting_entries(self):
        archive = self.directory / "unsafe.zip"
        escaped = self.directory.with_suffix(".fixture.txt")
        with zipfile.ZipFile(archive, "w") as source:
            source.writestr(f"../{escaped.name}", FIXTURE_MARKER)
        self.assertEqual(recovery.zip_file(archive), {"status": "unsafe_entries"})
        self.assertFalse(escaped.exists())

    def test_corrupted_deflate_data_is_reported_and_next_archive_is_checked(self):
        damaged = self.directory / "damaged-deflate.zip"
        healthy = self.directory / "healthy.zip"
        for path in (damaged, healthy):
            with zipfile.ZipFile(path, "w", compression=zipfile.ZIP_DEFLATED) as archive:
                archive.writestr("fixture.txt", "synthetic payload" * 100)
        with zipfile.ZipFile(damaged) as archive:
            info = archive.infolist()[0]
        payload = bytearray(damaged.read_bytes())
        name_length, extra_length = struct.unpack_from("<HH", payload, info.header_offset + 26)
        compressed_start = info.header_offset + 30 + name_length + extra_length
        payload[compressed_start] ^= 0xFF
        damaged.write_bytes(payload)
        report = recovery.inspect(self.project, [], [damaged, healthy], [], check_git=False)
        self.assertEqual([item["status"] for item in report["archives"]], ["damaged", "healthy"])

    def test_explicit_no_git_leaves_worktree_and_bundle_checks_unchecked(self):
        bundles = [self.directory / "history.bundle"]
        with mock.patch.object(recovery, "git_evidence", side_effect=AssertionError("Git unexpectedly invoked")):
            report = recovery.inspect(self.project, [], [], bundles, check_git=False)
        self.assertEqual(report["git"], {"worktree": "unchecked", "bundles": ["unchecked"]})

    def test_handoff_draft_separates_missing_input_from_incomplete_session_evidence(self):
        claude = self.directory / "session.jsonl"
        claude.write_text('{"type":"user"}\n{bad\n', encoding="utf-8")
        report = recovery.inspect(self.project, [("claude", claude)], [], [], check_git=False)
        draft = recovery.handoff_draft(report)
        self.assertIn("No Codex session was supplied.", draft)
        self.assertNotIn("No Claude Code session was supplied.", draft)
        self.assertIn("Review incomplete session evidence", draft)
        self.assertIn("Ask a maintainer to document", draft)

    @unittest.skipUnless(shutil.which("git"), "Git is required for the bundle fixture")
    def test_cli_classifies_synthetic_recovery_evidence_without_modifying_inputs(self):
        docs = self.project / "docs"
        docs.mkdir()
        (docs / "2026-01-01-plan.md").write_text("First plan", encoding="utf-8")
        (docs / "2026-01-02-plan.md").write_text(FIXTURE_MARKER, encoding="utf-8")
        for folder, body in (("a", "First variant"), ("b", FIXTURE_MARKER)):
            skill = self.project / folder
            skill.mkdir()
            (skill / "SKILL.md").write_text(f"---\nname: demo\n---\n{body}\n", encoding="utf-8")

        env = {key: value for key, value in os.environ.items() if not key.startswith("GIT_")}
        env.update(GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull, GIT_TERMINAL_PROMPT="0")

        def git(*args):
            subprocess.run(["git", "-C", str(self.project), *args], check=True,
                           env=env, capture_output=True, timeout=15)

        git("init", "--template=")
        git("add", ".")
        git("-c", "user.name=Fixture", "-c", "user.email=fixture@example.invalid", "commit", "-m", "Synthetic fixture")
        bundle = self.directory / "history.bundle"
        git("bundle", "create", str(bundle), "--all")
        (docs / "untracked.md").write_text("Untracked synthetic state", encoding="utf-8")

        claude = self.directory / "claude.jsonl"
        claude.write_text(json.dumps({"type": "user", "text": FIXTURE_MARKER}) + "\n{bad\n", encoding="utf-8")
        codex = self.directory / "codex.jsonl"
        codex.write_text('{"type":"response_item"}\n', encoding="utf-8")
        healthy = self.directory / "healthy.zip"
        with zipfile.ZipFile(healthy, "w") as archive:
            archive.writestr("fixture.md", FIXTURE_MARKER)
        damaged = self.directory / "damaged.zip"
        damaged.write_bytes(b"incomplete synthetic archive")

        def hashes():
            return {path: hashlib.sha256(path.read_bytes()).digest()
                    for path in self.directory.rglob("*") if path.is_file()}

        before = hashes()
        command = [sys.executable, "-B", str(SCRIPT), str(self.project), "--claude-jsonl", str(claude),
                   "--codex-jsonl", str(codex), "--zip", str(healthy), "--zip", str(damaged),
                   "--bundle", str(bundle)]
        output = subprocess.run(command, check=True, capture_output=True, text=True, timeout=30).stdout
        handoff = subprocess.run(command + ["--format", "handoff"], check=True, capture_output=True,
                                 text=True, timeout=30).stdout
        report = json.loads(output)
        self.assertEqual(report["git"], {"worktree": "dirty", "bundles": ["verified"]})
        self.assertEqual([row["status"] for row in report["archives"]], ["healthy", "damaged"])
        self.assertEqual([row["status"] for row in report["sessions"]], ["partial", "readable"])
        self.assertEqual(report["documents"]["changed_version_groups"], 1)
        self.assertEqual(report["skills"]["different_manifests"], 1)
        self.assertFalse(report["handoff_present"])
        self.assertIn("Recovery handoff draft", handoff)
        for value in (FIXTURE_MARKER, self.project.name, claude.name, healthy.name):
            self.assertNotIn(value, output + handoff)
        self.assertEqual(hashes(), before)
