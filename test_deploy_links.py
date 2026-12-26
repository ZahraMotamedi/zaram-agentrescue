import json
from pathlib import Path
import tempfile
import unittest

import deploy_links


class DeploymentLinkTests(unittest.TestCase):
    def test_scoped_search_keeps_provenance_without_secrets_or_foreign_session_text(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary).resolve()
            project = root / "store"
            claude = root / "claude"
            codex = root / "codex"
            for path in (project, claude, codex):
                path.mkdir()
            date = "2026-01-02T03:04:05Z"
            good = "https://shop.example.net/preview"
            follow = "https://shop.example.net/staging"
            text = (f"Preview: {good}; https://shop.example.net/admin/PRIVATE_PATH. "
                    "https://secret-user:secret-password@shop.example.net/ "
                    "https://shop.example.net/?token=PRIVATE_QUERY https://decoy.example.net.evil.org/")
            assistant = {"type": "assistant", "timestamp": date, "cwd": str(project),
                         "message": {"role": "assistant", "content": [{"type": "text", "text": text}]}}
            mixed = {**assistant, "cwd": str(root / "store-other")}
            (claude / "one.jsonl").write_text(json.dumps(assistant) + "\n{bad\n", encoding="utf-8")
            (claude / "two.jsonl").write_text("\n".join(map(json.dumps, (assistant, mixed))), encoding="utf-8")
            metadata = {"type": "session_meta", "payload": {"cwd": str(project)}}
            response = {"type": "response_item", "timestamp": date,
                        "payload": {"type": "message", "role": "user",
                                    "content": [{"type": "input_text", "text": follow}]}}
            (codex / "rollout-example.jsonl").write_text("\n".join(map(json.dumps, (metadata, response))), encoding="utf-8")
            remote = {"type": "session_meta", "payload": {"cwd": str(root / "store-other")}}
            (codex / "rollout-foreign.jsonl").write_text("\n".join(map(json.dumps, (remote, response))), encoding="utf-8")
            note = project / "notes.md"
            note.write_text(f"Deployment: {good}", encoding="utf-8")

            args = (project, "example.net", [claude], [codex], [note])
            public = deploy_links.search(*args)
            private = deploy_links.search(*args, include_links=True)
            self.assertEqual([item["status"] for item in public["sources"]],
                             ["partial", "outside_or_mixed_workspace", "scanned", "outside_workspace", "scanned"])
            self.assertEqual({row["url"] for row in private["findings"]},
                             {good, follow, "https://shop.example.net/"})
            self.assertEqual({row["source"] for row in public["findings"]}, {1, 3, 5})
            self.assertEqual(public["findings"][0]["date"], "2026-01-02")
            self.assertEqual(public["findings"][0]["line"], 1)
            self.assertEqual(public["findings"][1]["scope"], "origin_only")
            self.assertIn("Reachability was not checked", deploy_links.handoff(public))
            for value in ("PRIVATE_", "secret-user", "secret-password", "evil.org", str(project)):
                self.assertNotIn(value, str(public) + str(private))
            self.assertNotIn("shop.example.net", deploy_links.handoff(public))
