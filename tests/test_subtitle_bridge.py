import importlib
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
SCRIPT = REPO / "skills/subtitle-bridge/scripts/subtitle_bridge.py"
sys.path.insert(0, str(SCRIPT.parent))
app = importlib.import_module("subtitle_bridge")


class SubtitleTests(unittest.TestCase):
    def test_cli_demo_shows_localized_line_and_missing_cue(self):
        run = subprocess.run(
            [sys.executable, str(SCRIPT), "examples/source.srt", "examples/localized.srt", "--format", "json"],
            cwd=REPO, text=True, capture_output=True, check=False,
        )
        self.assertEqual(run.returncode, 1, run.stderr)
        drift, missing = json.loads(run.stdout)["findings"]
        self.assertEqual((drift["localized_line"], drift["start_delta_ms"]), (5, 250))
        self.assertEqual((missing["kind"], missing["cue"], missing["line"]), ("missing_cue", 3, 9))

    def test_renumbered_uniform_shift_and_inclusive_tolerance(self):
        before = {1: app.Cue(1, 1, 0, 1000), 2: app.Cue(2, 5, 1500, 2000)}
        after = {5: app.Cue(5, 1, 80, 1080), 6: app.Cue(6, 5, 1580, 2080)}
        report = app.compare(before, after, 80, "order")
        self.assertTrue(report["passed"])
        self.assertEqual(report["uniform_shift_ms"], 80)
        self.assertFalse(app.compare(before, after, 79, "order")["passed"])

    def test_overlap_detects_nonconsecutive_interval(self):
        cues = {1: app.Cue(1, 1, 0, 300), 2: app.Cue(2, 5, 10, 90), 3: app.Cue(3, 9, 95, 150)}
        overlaps = app.timeline_findings(cues, "source")
        self.assertEqual([item["other_cue"] for item in overlaps], [1, 1])
        self.assertEqual([item["overlap_ms"] for item in overlaps], [80, 55])

    def test_duplicate_ids_are_invalid_with_crlf_and_bom(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "duplicate.srt"
            data = "1\r\n00:00:01,000 --> 00:00:02,000\r\nHello\r\n"
            path.write_bytes((data + "\r\n" + data).encode("utf-8-sig"))
            with self.assertRaisesRegex(ValueError, r":5: duplicate cue ID"):
                app.read_srt(path)
