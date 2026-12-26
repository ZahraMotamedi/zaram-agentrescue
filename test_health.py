import json
from pathlib import Path
import struct
import tempfile
import unittest
import zlib

import health


def png_chunk(kind, data):
    return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))


class HealthTests(unittest.TestCase):
    def test_public_report_distinguishes_structural_damage_without_private_paths(self):
        with tempfile.TemporaryDirectory(prefix="agentrescue-health-") as temporary:
            root = Path(temporary)
            (root / "HANDOFF.md").write_text("synthetic handoff", encoding="utf-8")
            (root / "CLAUDE.md").write_text("synthetic private note", encoding="utf-8")
            (root / "session.jsonl").write_text('{"type":"user"}\n{broken\n', encoding="utf-8")
            (root / ".env.local").write_text("SYNTHETIC_SECRET_MARKER", encoding="utf-8")
            png = (b"\x89PNG\r\n\x1a\n" + png_chunk(b"IHDR", struct.pack(">IIBBBBB", 1, 1, 8, 2, 0, 0, 0))
                   + png_chunk(b"IDAT", zlib.compress(b"\x00\x00\x00\x00")) + png_chunk(b"IEND", b""))
            (root / "valid.png").write_bytes(png)
            (root / "broken.png").write_bytes(png[:-4])
            report = health.scan_project(root)
            self.assertEqual(report["status_counts"]["damaged"], 2)
            self.assertEqual(report["status_counts"]["readable"], 3)
            self.assertTrue(report["handoff_present"])
            self.assertEqual(report["session_files_supplied"], 1)
            self.assertNotIn("files", report)
            self.assertNotIn("SYNTHETIC_SECRET_MARKER", json.dumps(report))


if __name__ == "__main__":
    unittest.main()
