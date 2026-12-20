"""Evidence validation and subprocess integration with a simulated NOCA CLI."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import Mock, patch

import agentproof as ap


class EvidenceTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        self.evidence = self.root / "output"
        self.evidence.mkdir()
        self.file = self.evidence / "data"
        self.file.write_text('{"value":42}')
        self.rule = dict(path="data", kind="json", key="value", equals=42)

    def test_invalid_document(self):
        for raw in ("{", '{"value":0,"value":42}', '{"value":42,"x":NaN}'):
            with self.subTest(raw=raw):
                self.file.write_text(raw)
                self.assertFalse(ap.check(self.evidence, self.rule)["passed"])

    def test_ambiguous_state(self):
        for raw in ['{"status":"running","status":"completed"}',
                    '{"state":"succeeded","status":"running"}', '{\nStatus: completed\n}']:
            self.assertEqual(ap.state(raw), "unknown")

    def test_digest_format(self):
        with self.assertRaises(ValueError):
            ap.check(self.evidence, dict(kind="sha256", path="data", digest="abcd"))

    def test_digest_mismatch(self):
        rule = dict(kind="sha256", path="data", digest="0" * 64)
        self.assertFalse(ap.check(self.evidence, rule)["passed"])

    def test_unknown_fields(self):
        with self.assertRaises(ValueError):
            ap.check(self.evidence, self.rule | {"unexpected": True})

    def test_limit(self):
        with self.file.open("wb") as f:
            f.truncate(16 * 1024**2 + 1)
        with self.assertRaises(ValueError):
            ap.check(self.evidence, self.rule)

    @unittest.skipIf(os.name == "nt", "Requires symbolic link permission")
    def test_link_outside_evidence(self):
        self.file.unlink()
        self.file.symlink_to(self.root / "private")
        with self.assertRaises(ValueError):
            ap.check(self.evidence, self.rule)

    @patch("agentproof.subprocess.run")
    def test_no_result(self, call):
        for value in ("", "null", "{}", "[]"):
            call.side_effect = [Mock(stdout='{"state":"completed"}'), Mock(stdout=value)]
            with self.assertRaises(ValueError):
                ap.collect("demo", "run-1")

    @patch("agentproof.subprocess.run")
    def test_invalid_id(self, call):
        with self.assertRaises(ValueError):
            ap.collect("demo", "--help")
        call.assert_not_called()

    @unittest.skipIf(os.name == "nt", "Uses a POSIX executable fixture")
    def test_cli_end_to_end(self):
        stub = self.root / "noca"
        stub.write_text("""#!/bin/sh
case "$2" in
status) echo '{"state":"completed"}' ;;
result) echo '{"answer":"Finished"}' ;;
events) echo '[]' ;;
*) exit 3 ;;
esac
""")
        stub.chmod(0o700)
        rules = self.root / "rules.json"
        rules.write_text(json.dumps([self.rule]))
        env = dict(os.environ, PATH=str(self.root) + os.pathsep + os.environ["PATH"])

        def run(name):
            cmd = [sys.executable, ap.__file__, "noca", "--sandbox", "demo",
                   "--task-id", "run-1", "--rules", str(rules), "--root",
                   str(self.evidence), "--out", str(self.root / name)]
            return subprocess.run(cmd, capture_output=True, env=env, timeout=10).returncode

        self.assertEqual(run("success"), 0)
        self.file.unlink()
        self.assertEqual(run("missing"), 1)
        self.assertEqual(run("success"), 2)
        original = (self.root / "success/report.json").read_text()
        self.assertTrue(json.loads(original)["verified"])
