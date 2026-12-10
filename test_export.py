import contextlib
import csv
import io
import os
import tempfile
import unittest
import unittest.mock

import export


def read_rows(path):
    with open(path, newline="", encoding="utf-8") as f:
        return list(csv.reader(f))


class ExportTests(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.dir.cleanup)
        self.out = os.path.join(self.dir.name, "open_requests.csv")

    def test_expected_csv(self):
        self.assertEqual(export.main(export.mock_api, self.out), 0)
        self.assertEqual(
            read_rows(self.out),
            [["id", "title"], ["R1", "Check meter"], ["R3", "Review pump, then log"]],
        )

    def test_filter_dedupe_and_quoting(self):
        pages = {
            "/requests": {
                "items": [
                    {"id": "A", "title": "closed first", "status": "closed"},
                    {"id": "A", "title": "open A", "status": "open"},
                    {"id": "B", "title": "Open caps", "status": "Open"},
                    {"id": "C", "title": "upper", "status": "OPEN"},
                    {"id": "D", "title": "padded", "status": " open"},
                    {"id": "E", "title": "no status"},
                    {"id": "F", "title": "first F", "status": "open"},
                    {"id": "G", "title": "comma, here", "status": "open"},
                    {"id": "H", "title": 'say "hi"', "status": "open"},
                ],
                "next": "/requests?page=2",
            },
            "/requests?page=2": {
                "items": [
                    {"id": "F", "title": "second F", "status": "open"},
                    {"id": "A", "title": "second A", "status": "open"},
                    {"id": "I", "title": "last", "status": "open"},
                ],
                "next": None,
            },
        }
        self.assertEqual(export.main(lambda path: (200, pages[path]), self.out), 0)
        # Round-tripping through csv.reader proves the comma and quote were escaped.
        self.assertEqual(
            read_rows(self.out),
            [
                ["id", "title"],
                ["A", "open A"],
                ["F", "first F"],
                ["G", "comma, here"],
                ["H", 'say "hi"'],
                ["I", "last"],
            ],
        )

    def run_with_old_csv(self, api):
        """Runs main over an existing CSV, returns (exit code, stderr, CSV text after)."""
        with open(self.out, "w", encoding="utf-8") as f:
            f.write("old contents\n")
        err = io.StringIO()
        with contextlib.redirect_stderr(err):
            code = export.main(api, self.out)
        with open(self.out, encoding="utf-8") as f:
            return code, err.getvalue(), f.read()

    def test_next_loop_fails_instead_of_hanging(self):
        page = {"items": [], "next": "/requests"}
        code, err, csv_after = self.run_with_old_csv(lambda path: (200, page))
        self.assertEqual(code, 1)
        self.assertIn("loop", err)
        self.assertEqual(csv_after, "old contents\n")

    def test_open_record_missing_title_fails_cleanly(self):
        page = {"items": [{"id": "R1", "status": "open"}], "next": None}
        code, err, csv_after = self.run_with_old_csv(lambda path: (200, page))
        self.assertEqual(code, 1)
        self.assertIn("malformed", err)
        self.assertEqual(csv_after, "old contents\n")

    def test_locked_csv_fails_cleanly(self):
        with unittest.mock.patch("export.os.replace", side_effect=PermissionError("locked")):
            code, err, csv_after = self.run_with_old_csv(export.mock_api)
        self.assertEqual(code, 1)
        self.assertIn("could not write", err)
        self.assertEqual(csv_after, "old contents\n")

    def test_page_2_503_leaves_existing_csv_untouched(self):
        def api(path):
            if path == "/requests?page=2":
                return 503, {}
            return export.mock_api(path)

        with open(self.out, "w", encoding="utf-8") as f:
            f.write("old contents\n")

        err = io.StringIO()
        with contextlib.redirect_stderr(err):
            code = export.main(api, self.out)

        self.assertEqual(code, 1)
        self.assertIn("/requests?page=2", err.getvalue())
        self.assertIn("503", err.getvalue())
        with open(self.out, encoding="utf-8") as f:
            self.assertEqual(f.read(), "old contents\n")


if __name__ == "__main__":
    unittest.main()
