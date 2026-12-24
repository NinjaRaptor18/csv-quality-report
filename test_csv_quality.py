import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path

from csv_quality import CsvQualityError, format_text, main, summarize_csv


class CsvQualityTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(dir=Path(__file__).resolve().parent)
        self.addCleanup(self.temp.cleanup)
        self.path = Path(self.temp.name) / "input.csv"

    def report(self, text):
        self.path.write_text(text, encoding="utf-8", newline="")
        return summarize_csv(self.path)

    def test_normal_data(self):
        report = self.report("name,score\nAlice,10\nBob,20\nAlice,10\n")
        self.assertEqual(report, {
            "rows": 3,
            "columns": [
                {"name": "name", "missing": 0, "distinct": 2},
                {"name": "score", "missing": 0, "distinct": 2},
            ],
        })

    def test_quoted_commas_escaped_quotes_and_multiline_values(self):
        report = self.report('name,note\r\n"Lee, Jo","said ""hello"""\r\n"Lee, Jo","two\r\nlines"\r\n')
        self.assertEqual(report["rows"], 2)
        self.assertEqual([c["distinct"] for c in report["columns"]], [1, 2])
        self.assertEqual([c["missing"] for c in report["columns"]], [0, 0])

    def test_missing_values(self):
        report = self.report('a,b,c\n, ,""\nx,\t,NA\nx,y,null\n')
        self.assertEqual([c["missing"] for c in report["columns"]], [1, 2, 1])
        self.assertEqual([c["distinct"] for c in report["columns"]], [1, 1, 2])

    def test_distinct_values_preserve_case_whitespace_and_numeric_text(self):
        report = self.report('value\nAlice\nalice\n Alice \n01\n1\n1\n')
        self.assertEqual(report["columns"][0]["distinct"], 5)

    def test_header_only(self):
        report = self.report("a,b\n")
        self.assertEqual(report["rows"], 0)
        self.assertTrue(all(c["missing"] == c["distinct"] == 0 for c in report["columns"]))

    def test_utf8_bom_and_unicode(self):
        report = self.report("\ufeffcafé\n東京\n東京\n")
        self.assertEqual(report["columns"], [{"name": "café", "missing": 0, "distinct": 1}])

    def test_invalid_inputs(self):
        cases = [
            ("", "file is empty"),
            ("\n", "header names must be nonempty"),
            ("a, \n1,2\n", "header names must be nonempty"),
            ("a,a\n1,2\n", "header names must be unique"),
            ("a,b\n1\n", "expected 2 fields, found 1"),
            ("a,b\n1,2,3\n", "expected 2 fields, found 3"),
            ("a,b\n\n", "expected 2 fields, found 0"),
            ('a,b\n"unterminated,2\n', "invalid CSV"),
            ('a,b\n"closed"junk,2\n', "unexpected character after closing quote"),
            ('a,b\nbad"quote,2\n', "quote inside unquoted field"),
            ("a,b\n1,\0\n", "NUL character"),
        ]
        for text, message in cases:
            with self.subTest(text=text):
                with self.assertRaisesRegex(CsvQualityError, message):
                    self.report(text)

    def test_invalid_encoding(self):
        self.path.write_bytes(b"a\n\xff\n")
        with self.assertRaisesRegex(CsvQualityError, "must be UTF-8"):
            summarize_csv(self.path)

    def test_missing_file_and_directory(self):
        for path in (self.path, Path(self.temp.name)):
            with self.subTest(path=path):
                with self.assertRaisesRegex(CsvQualityError, "cannot read"):
                    summarize_csv(path)

    def test_json_cli(self):
        expected = self.report("a,b\n1,\n1,2\n")
        stdout, stderr = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
            status = main([str(self.path), "--format", "json"])
        self.assertEqual(status, 0)
        self.assertEqual(json.loads(stdout.getvalue()), expected)
        self.assertEqual(stderr.getvalue(), "")

    def test_text_cli(self):
        report = self.report("a,b\n1,\n")
        stdout = io.StringIO()
        with contextlib.redirect_stdout(stdout):
            status = main([str(self.path)])
        self.assertEqual(status, 0)
        self.assertEqual(stdout.getvalue(), format_text(report) + "\n")
        self.assertIn("Rows: 1", stdout.getvalue())
        self.assertIn("Missing", stdout.getvalue())
        self.assertIn("Distinct", stdout.getvalue())

    def test_cli_data_error_has_no_partial_report(self):
        self.path.write_text("a,b\n1\n", encoding="utf-8")
        stdout, stderr = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
            status = main([str(self.path), "--format", "json"])
        self.assertEqual(status, 1)
        self.assertEqual(stdout.getvalue(), "")
        self.assertIn("csv-quality: error: line 2", stderr.getvalue())
        self.assertNotIn("Traceback", stderr.getvalue())

    def test_cli_usage_errors(self):
        for arguments in ([], ["example.csv", "--format", "yaml"]):
            with self.subTest(arguments=arguments):
                stderr = io.StringIO()
                with contextlib.redirect_stderr(stderr), self.assertRaises(SystemExit) as caught:
                    main(arguments)
                self.assertEqual(caught.exception.code, 2)
                self.assertIn("usage:", stderr.getvalue())

    def test_text_escapes_header_newlines(self):
        report = self.report('"two\nlines"\nvalue\n')
        text = format_text(report)
        self.assertIn('"two\\nlines"', text)
        self.assertEqual(len(text.splitlines()), 6)


if __name__ == "__main__":
    unittest.main()
