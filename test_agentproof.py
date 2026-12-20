import json
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch, Mock

import agentproof as ap


class Verification(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.file = self.root / "data"
        self.file.write_text('{"ok":true}')
        self.rule = {"path":"data", "kind":"file"}
        self.out = self.root / "reports"

    def test_demo(self):
        self.assertEqual(ap.main(["demo","--out",str(self.out)]), 1)
        rows = json.loads((self.out / "report.json").read_text())["checks"]
        self.assertEqual([r["passed"] for r in rows], [True, True, True, False])

    def test_rules(self):
        digest = ap.check(self.root, self.rule)["sha256"]
        for options in [dict(kind="sha256", digest=digest), dict(kind="contains", text="ok"),
                        dict(kind="json", key="ok", equals=True)]:
            self.assertTrue(ap.check(self.root, self.rule | options)["passed"])
        self.assertFalse(ap.check(self.root, self.rule | dict(kind="json", key="ok", equals=1))["passed"])

    def test_empty(self):
        self.file.write_bytes(b"")
        self.assertFalse(ap.check(self.root, self.rule)["passed"])
        with self.assertRaises(ValueError):
            ap.verify({}, self.root, [])

    def test_escape(self):
        for path in ("../other","/etc/passwd"):
            with self.assertRaises(ValueError):
                ap.check(self.root, self.rule | dict(path=path))

    def test_unknown(self):
        for raw in ["not completed", "Status: completed\nState: running", '{"answer":"completed"}']:
            self.assertEqual(ap.state(raw),"unknown")
        self.assertEqual(ap.state('{"status":"succeeded"}'),"succeeded")

    @patch("agentproof.subprocess.run")
    def test_noca(self, call):
        call.side_effect = [Mock(stdout=x) for x in ["State: completed","<script>alert(1)</script>","saved"]]
        rules = self.root / "rules.json"
        rules.write_text(json.dumps([self.rule]))
        self.assertEqual(ap.main(["noca","--sandbox","demo","--task-id","test-1",
                                  "--root",str(self.root),"--rules",str(rules),"--out",str(self.out)]),0)
        self.assertNotIn("<script>",(self.out / "report.html").read_text())
        for index, action in enumerate(["status","result","events"]):
            expected = ["noca","task",action,"demo","--task-id","test-1"]
            if index == 2:
                expected.extend(["--limit","20"])
            self.assertEqual(call.call_args_list[index].args[0],expected)

    @patch("agentproof.subprocess.run")
    def test_pending(self, call):
        call.return_value.stdout = "Status: waiting"
        with self.assertRaises(ValueError):
            ap.collect("demo","t1")
        call.assert_called_once()

    @patch("agentproof.subprocess.run", side_effect=subprocess.TimeoutExpired("noca",60))
    def test_timeout(self, call):
        self.assertEqual(ap.main(["noca","--sandbox","demo","--task-id","t1",
                                  "--root",".","--rules","examples/rules.json"]),2)
        self.assertFalse(self.out.exists())
