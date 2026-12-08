import contextlib
import io
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from dupe_scan import main, scan


class DupeScanTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        (self.root / "nested").mkdir()
        (self.root / "photo.jpg").write_bytes(b"original")
        (self.root / "nested" / "renamed.png").write_bytes(b"original")
        (self.root / "different.jpg").write_bytes(b"differs!")

    def test_duplicates_have_same_content_regardless_of_name(self):
        groups, errors = scan(self.root)
        self.assertEqual(errors, [])
        self.assertEqual(len(groups), 1)
        self.assertEqual(groups[0].size, 8)
        self.assertEqual(
            groups[0].paths, (Path("nested/renamed.png"), Path("photo.jpg"))
        )

    def test_json_reports_relative_paths(self):
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            self.assertEqual(main([str(self.root), "--json"]), 0)
        self.assertEqual(
            json.loads(output.getvalue()),
            [{"size_bytes": 8, "files": [str(Path("nested/renamed.png")), "photo.jpg"]}],
        )

    def test_hard_link_aliases_are_not_reported_as_extra_copies(self):
        try:
            os.link(self.root / "photo.jpg", self.root / "z-alias.jpg")
        except OSError as error:
            self.skipTest(f"hard links unavailable: {error}")
        groups, errors = scan(self.root)
        self.assertEqual(errors, [])
        self.assertEqual(len(groups[0].paths), 2)

    def test_symlinks_inside_root_are_skipped(self):
        try:
            (self.root / "linked.jpg").symlink_to(self.root / "photo.jpg")
            (self.root / "linked-dir").symlink_to(
                self.root / "nested", target_is_directory=True
            )
        except OSError as error:
            self.skipTest(f"symbolic links unavailable: {error}")
        groups, errors = scan(self.root)
        self.assertEqual(errors, [])
        self.assertEqual(len(groups[0].paths), 2)

    def test_empty_folder_is_a_successful_scan(self):
        with tempfile.TemporaryDirectory() as folder:
            self.assertEqual(scan(Path(folder)), ([], []))

    def test_read_failure_makes_report_partial_and_exit_nonzero(self):
        output = io.StringIO()
        errors = io.StringIO()
        with (
            patch("dupe_scan.read_digest", side_effect=OSError("could not read")),
            contextlib.redirect_stdout(output),
            contextlib.redirect_stderr(errors),
        ):
            self.assertEqual(main([str(self.root), "--json"]), 1)
        self.assertEqual(json.loads(output.getvalue()), [])
        self.assertIn("could not read", errors.getvalue())

    def test_missing_folder_is_a_usage_error(self):
        errors = io.StringIO()
        with contextlib.redirect_stderr(errors), self.assertRaises(SystemExit) as error:
            main([str(self.root / "missing")])
        self.assertEqual(error.exception.code, 2)


if __name__ == "__main__":
    unittest.main()
