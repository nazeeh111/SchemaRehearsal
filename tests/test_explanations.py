"""Exercise redacted diagnostics through the actual SQLite and CLI paths."""

import json
import sqlite3
import tempfile
import unittest
from contextlib import closing
from pathlib import Path

from schema_rehearsal.cli import main
from schema_rehearsal.engine import rehearse, rehearse_sequence
from schema_rehearsal.report import render_html, render_sequence_html


class ExplanationTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.source = self.root / "source.sqlite"
        with closing(sqlite3.connect(self.source)) as db:
            db.executescript("""
                CREATE TABLE t(id INTEGER PRIMARY KEY, v);
                INSERT INTO t VALUES (1,'private data'),(2,3),(3,3);
            """)
        self.original = self.source.read_bytes()
        self.suite = {
            "format": "schema-rehearsal/v1",
            "scenarios": [
                {
                    "name": "Same shape",
                    "steps": [],
                    "observations": [
                        {"name": "Fields", "sql": "SELECT * FROM t ORDER BY id"},
                        {"name": "Bag", "sql": "SELECT v FROM t", "order": "multiset"},
                    ],
                }
            ],
        }
        self.sql = "UPDATE t SET v=CAST(v AS TEXT) WHERE id=2"

    def compare(self, sql):
        report = rehearse(self.source, sql, self.suite, explain=True)
        self.assertEqual(report["exit_code"], 1)
        self.assertEqual(self.source.read_bytes(), self.original)
        return report["scenarios"][0]["observations"]

    def test_type_and_multiplicity_with_unchanged_shape(self):
        fields, bag = self.compare(self.sql)
        self.assertEqual(
            fields["difference"],
            {
                "kind": "cell",
                "row": 2,
                "column": 2,
                "before_type": "integer",
                "after_type": "text",
            },
        )
        self.assertEqual(
            bag["difference"],
            {
                "kind": "multiset",
                "before_only": 1,
                "after_only": 1,
            },
        )
        report = rehearse(self.source, self.sql, self.suite)
        for obs in report["scenarios"][0]["observations"]:
            self.assertNotIn("difference", obs)
        self.assertEqual(
            rehearse(self.source, self.sql, self.suite, explain=1)["exit_code"], 2
        )

    def test_shape_prefix_and_duplicate_removal(self):
        fields, bag = self.compare("DELETE FROM t WHERE id=3")
        self.assertEqual(fields["difference"], {"kind": "length", "row": 3})
        self.assertEqual(
            bag["difference"],
            {
                "kind": "multiset",
                "before_only": 1,
                "after_only": 0,
            },
        )
        self.suite["scenarios"][0]["observations"][0]["sql"] = "SELECT * FROM t WHERE 0"
        fields, bag = self.compare("ALTER TABLE t ADD COLUMN other")
        self.assertEqual(fields["difference"], {"kind": "columns"})
        self.assertNotIn("difference", bag)

    def test_reordering_is_not_a_value_edit(self):
        self.suite["scenarios"][0]["observations"][0]["sql"] = (
            "SELECT v FROM t ORDER BY id"
        )
        fields, bag = self.compare("UPDATE t SET id=4 WHERE id=1")
        self.assertEqual(fields["difference"], {"kind": "order", "row": 1})
        self.assertTrue(bag["equal"])
        self.assertNotIn("difference", bag)

    def test_private_cells_stay_private_in_sequence_and_html(self):
        self.suite["scenarios"][0]["observations"][0]["name"] = "<Fields>"
        sql = "UPDATE t SET v='other secret' WHERE id=1"
        report = rehearse_sequence(
            self.source,
            [sql, "UPDATE t SET v='private data' WHERE id=1"],
            self.suite,
            explain=True,
        )
        self.assertEqual(
            (report["first_changed"], report["final_status"]), (1, "matched")
        )
        single = report["checkpoints"][0]["report"]
        for html in [render_sequence_html(report), render_html(single)]:
            self.assertIn("Row 1, column 2", html)
            self.assertIn("&lt;Fields&gt;", html)
            self.assertNotIn("<Fields>", html)
            for secret in (
                "other secret",
                "private data",
                "UPDATE t",
                str(self.source),
            ):
                self.assertNotIn(secret, html + json.dumps(report))

    def test_cli_check_and_sequence(self):
        migration, suite = self.root / "change.sql", self.root / "suite.json"
        migration.write_text(self.sql)
        suite.write_text(json.dumps(self.suite))
        for command in ["check", "sequence"]:
            output = self.root / command
            args = [
                command,
                "--explain",
                "--database",
                str(self.source),
                "--migration",
                str(migration),
                "--suite",
                str(suite),
                "--output",
                str(output),
            ]
            self.assertEqual(main(args), 1)
            html = (output / "report.html").read_text()
            self.assertIn("Row 2, column 2", html)
            self.assertIn("integer", html)
            self.assertIn("text", html)
            self.assertEqual(main(args), 2)
            self.assertEqual((output / "report.html").read_text(), html)
        self.assertEqual(self.source.read_bytes(), self.original)

    def test_same_type_and_other_storage_classes_with_redacted_output(self):
        for literal, storage in [
            ("3.0", "real"),
            ("NULL", "null"),
            ("x'00FE'", "blob"),
            ("9", "integer"),
        ]:
            fields, _ = self.compare(f"UPDATE t SET v={literal} WHERE id=2")
            self.assertEqual(
                fields["difference"],
                {
                    "kind": "cell",
                    "row": 2,
                    "column": 2,
                    "before_type": "integer",
                    "after_type": storage,
                },
            )
        _, bag = self.compare("DELETE FROM t WHERE id>1")
        self.assertEqual(
            bag["difference"], {"kind": "multiset", "before_only": 2, "after_only": 0}
        )

    def test_mismatch_does_not_disclose_the_result_beyond_explicit_metadata(self):
        from hashlib import sha256

        marker = "unique-private-annotation"
        sql = f"UPDATE t SET v='{marker}' WHERE id=1"
        report = rehearse(self.source, sql, self.suite, explain=True)
        rendered = render_html(report)
        self.assertIn("Row 1, column 2 has different text values", rendered)
        self.assertIn("Unmatched rows", rendered)
        for secret in (marker, sha256(marker.encode()).hexdigest(), "private data"):
            self.assertNotIn(secret, rendered + json.dumps(report))
        self.assertEqual(
            rehearse_sequence(self.source, [sql], self.suite, explain="yes")[
                "exit_code"
            ],
            2,
        )
