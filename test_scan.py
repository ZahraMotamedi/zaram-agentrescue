import hashlib
import json
from pathlib import Path
import tempfile
import unittest
from unittest import mock

from scan import markdown, public_summary, scan, scan_paths


class ScanTests(unittest.TestCase):
    def test_sources_unchanged_and_private_text_absent(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            (root / "docs").mkdir()
            (root / "docs" / "memory.md").write_text("SYNTHETIC_PRIVATE_BODY", encoding="utf-8")
            (root / ".env").write_text("SYNTHETIC_CREDENTIAL", encoding="utf-8")
            skill = root / "SKILL.md"
            skill.write_text("---\nname: alpha\ndescription: SYNTHETIC_PRIVATE_BODY\n---\nPython and MCP\n",
                             encoding="utf-8")
            before = hashlib.sha256(skill.read_bytes()).digest()
            result = scan(root)
            self.assertEqual(before, hashlib.sha256(skill.read_bytes()).digest())
            self.assertEqual(result["skills"][0]["tool_mentions"], ["python", "mcp"])
            for output in (json.dumps(result), markdown(result)):
                self.assertNotIn("SYNTHETIC", output)
                self.assertNotIn(".env", output)

    def test_conflicting_duplicates_and_host_conversion(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            for sub, body in (("a", "AskUserQuestion"), ("b", "Portable")):
                (root / sub).mkdir()
                (root / sub / "SKILL.md").write_text(
                    "---\nname: same\ndescription: Demo\n---\n" + body, encoding="utf-8")
            result = scan(root)
            self.assertTrue(result["duplicates"][0]["different_manifests"])
            self.assertTrue(result["skills"][0]["needs_review"])
            self.assertFalse(result["skills"][1]["needs_review"])

    def test_large_manifest_skipped(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            (root / "SKILL.md").write_text("a" * (256 * 1024 + 1), encoding="utf-8")
            self.assertEqual(scan(root)["skipped_manifests"], ["SKILL.md"])

    def test_missing_path(self):
        with tempfile.TemporaryDirectory() as folder:
            with self.assertRaises(ValueError):
                scan(Path(folder) / "missing")

    def test_path_only_keeps_candidate_names_local_without_opening_files(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            (root / "docs").mkdir()
            (root / "docs" / "synthetic-private-project.md").write_text("private body", encoding="utf-8")
            (root / "SKILL.md").write_text("manifest body", encoding="utf-8")
            (root / ".env").write_text("synthetic credential", encoding="utf-8")
            with mock.patch.object(Path, "open", side_effect=AssertionError("unexpected file read")):
                result = scan_paths(root)
            self.assertEqual(result["files"], ["SKILL.md", "docs/synthetic-private-project.md"])
            self.assertEqual(result["skill_manifests"], ["SKILL.md"])
            self.assertEqual(public_summary(result, paths_only=True), {
                "mode": "paths_only", "counts": {"candidate_files": 2, "skill_manifest_candidates": 1},
            })

    def test_public_summary_omits_custom_names_paths_and_capability_labels(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            private_name = "synthetic-project-name"
            for sub in ("sensitive-customer-a", "sensitive-customer-b"):
                directory = root / sub
                directory.mkdir()
                (directory / "SKILL.md").write_text(
                    f"---\nname: {private_name}\ndescription: private\n---\nAskUserQuestion\n",
                    encoding="utf-8",
                )
            result = scan(root)
            self.assertEqual(result["duplicates"][0]["name"], private_name)
            summary = public_summary(result, paths_only=False)
            self.assertEqual(summary["counts"]["duplicate_skill_names"], 1)
            rendered = json.dumps(summary)
            for value in (private_name, "sensitive-customer", "AskUserQuestion"):
                self.assertNotIn(value, rendered)


if __name__ == "__main__":
    unittest.main()
