"""Tests for organize.py. Run with: py -m unittest"""

import contextlib
import io
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import organize


class OrganizeTest(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.dir = Path(temporary.name).resolve()
        self.log = self.dir / organize.LOG_NAME

    def add(self, *names):
        for name in names:
            path = self.dir / name
            path.parent.mkdir(exist_ok=True)
            path.write_text(name)

    def tree(self):
        """Every path in the folder except the log, with the contents of files."""
        return {
            path.relative_to(self.dir).as_posix(): path.read_text() if path.is_file() else None
            for path in self.dir.rglob("*") if path != self.log
        }

    def run_tool(self, *options):
        output = io.StringIO()
        with mock.patch("sys.argv", ["organize.py", str(self.dir), *options]), contextlib.redirect_stdout(output):
            organize.main()
        return output.getvalue()

    def test_undo_restores_everything(self):
        self.add("photo.jpg", "notes.txt", "café.pdf", "unknown.xyz")
        before = self.tree()
        self.run_tool()
        self.assertIn("Images/photo.jpg", self.tree())
        self.run_tool("--undo")
        self.assertEqual(self.tree(), before)
        self.assertFalse(self.log.exists())
        self.assertIn("Nothing to undo", self.run_tool("--undo"))

    def test_dry_runs_change_nothing(self):
        self.add("photo.jpg", "notes.txt")
        before = self.tree()
        self.run_tool("--dry-run")
        self.assertEqual(self.tree(), before)
        self.assertFalse(self.log.exists())

        self.run_tool()
        organized, log = self.tree(), self.log.read_bytes()
        output = self.run_tool("--undo", "--dry-run")
        self.assertIn("Would move back 2 file(s)", output)
        self.assertIn("[dry run] Removed empty folder Images", output)
        self.assertEqual(self.tree(), organized)
        self.assertEqual(self.log.read_bytes(), log)

    def test_undo_never_overwrites(self):
        self.add("photo.jpg")
        self.run_tool()
        (self.dir / "photo.jpg").write_text("newer")
        preview = self.run_tool("--undo", "--dry-run")
        self.assertIn("photo_1.jpg (photo.jpg already exists)", preview)
        self.run_tool("--undo")
        self.assertEqual(self.tree(), {"photo.jpg": "newer", "photo_1.jpg": "photo.jpg"})

    def test_undo_reports_missing_files(self):
        self.add("a.jpg", "b.jpg")
        self.run_tool()
        (self.dir / "Images" / "a.jpg").unlink()
        output = self.run_tool("--undo")
        self.assertIn("Not found, moved or deleted since", output)
        self.assertIn("Moved back 1 file(s). 1 not found.", output)
        self.assertEqual(self.tree(), {"b.jpg": "b.jpg"})

    def test_undo_keeps_folders_that_are_in_use_or_were_there_before(self):
        (self.dir / "Images").mkdir()
        self.add("photo.jpg", "notes.txt")
        self.run_tool()
        self.add("Text/mine.txt")
        output = self.run_tool("--undo")
        self.assertIn("Kept folder Text", output)
        self.assertEqual(self.tree(), {
            "Images": None, "Text": None, "Text/mine.txt": "Text/mine.txt",
            "photo.jpg": "photo.jpg", "notes.txt": "notes.txt",
        })

    def test_undo_goes_back_one_run_at_a_time(self):
        self.add("a.jpg")
        self.run_tool()
        first = self.tree()
        self.add("b.jpg")
        self.run_tool()
        self.run_tool()  # Nothing to move, so this must not hide the run before it
        self.run_tool("--undo")
        self.assertEqual(self.tree(), {**first, "b.jpg": "b.jpg"})
        self.run_tool("--undo")
        self.assertEqual(self.tree(), {"a.jpg": "a.jpg", "b.jpg": "b.jpg"})

    def test_file_named_like_a_category_folder(self):
        self.add("Images", "photo.jpg")
        before = self.tree()
        self.assertIn("Would move 2 file(s)", self.run_tool("--dry-run"))
        self.run_tool()
        self.assertIn("Other/Images", self.tree())
        self.assertIn("-> Images\n", self.run_tool("--undo", "--dry-run"))
        self.run_tool("--undo")
        self.assertEqual(self.tree(), before)

    def test_locked_file_can_be_undone_later(self):
        self.add("a.jpg", "b.jpg")
        before = self.tree()
        self.run_tool()
        move = organize.move_file

        def locked(src, dst):
            if src.name == "a.jpg":
                raise PermissionError("in use")
            move(src, dst)

        with mock.patch.object(organize, "move_file", locked):
            self.assertIn("Could not move back", self.run_tool("--undo"))
        self.assertIn("Images/a.jpg", self.tree())
        self.run_tool("--undo")
        self.assertEqual(self.tree(), before)

    def test_failed_move_is_not_recorded_as_moved(self):
        self.add("a.jpg")
        with mock.patch.object(organize, "move_file", side_effect=PermissionError("in use")):
            self.run_tool()
        self.assertEqual(self.tree(), {"a.jpg": "a.jpg"})
        self.assertIn("Nothing to undo", self.run_tool("--undo"))

    def test_interrupted_run_can_be_undone(self):
        self.add("a.jpg", "b.jpg")
        before = self.tree()
        move = organize.move_file

        def interrupted(src, dst):
            move(src, dst)
            raise KeyboardInterrupt

        with mock.patch.object(organize, "move_file", interrupted), self.assertRaises(KeyboardInterrupt):
            self.run_tool()
        with open(self.log, "a") as log:
            log.write('{"from": "b.j')  # A line cut short
        self.run_tool("--undo")
        self.assertEqual(self.tree(), before)

    def test_log_cannot_point_outside_the_folder(self):
        for entry in ('{"from": "../x", "to": "Images/x"}', '{"from": "x", "to": "../x"}', '{"created": ".."}'):
            self.assertIsNone(organize.parse_entry(entry))


if __name__ == "__main__":
    unittest.main()
