import csv
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))
import integrity


class IntegrityTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.base = Path(temp.name)
        self.lab = self.base / "lab"
        self.lab.mkdir()
        self.store = integrity.Store(self.base / "db.sqlite")
        self.addCleanup(self.store.close)

    def write(self, name, text):
        path = self.lab / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)
        return path

    def statuses(self):
        vid = self.store.verify(self.lab)
        return {r["path"]: r["status"] for r in self.store.results(vid)}

    def test_known_sha256(self):
        # Published SHA-256 test value for the text "abc".
        self.assertEqual(
            integrity.hash_file(self.write("abc.txt", "abc")),
            "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad")

    def test_unchanged_modified_missing_new(self):
        for name in ("same.txt", "edit.txt", "gone.txt"):
            self.write(name, name)
        self.store.create_baseline(self.lab)
        self.write("edit.txt", "changed")
        (self.lab / "gone.txt").unlink()
        self.write("added.txt", "hello")
        self.assertEqual(self.statuses(), {
            "same.txt": "unchanged", "edit.txt": "modified",
            "gone.txt": "missing", "added.txt": "new"})

    def test_rename_is_missing_plus_new(self):
        self.write("a.txt", "x")
        self.store.create_baseline(self.lab)
        (self.lab / "a.txt").rename(self.lab / "b.txt")
        self.assertEqual(self.statuses(), {"a.txt": "missing", "b.txt": "new"})

    def test_same_name_in_different_folders(self):
        self.write("one/f.txt", "1")
        self.write("two/f.txt", "2")
        self.assertEqual(self.store.create_baseline(self.lab), (2, 0))

    def test_unreadable_file(self):
        self.write("locked.txt", "x")
        self.store.create_baseline(self.lab)
        # Simulated so the test behaves the same on every operating system.
        with mock.patch.object(integrity, "hash_file",
                               side_effect=PermissionError(13, "Permission denied")):
            self.assertEqual(self.statuses(), {"locked.txt": "unreadable"})

    def test_empty_folder_rejected(self):
        with self.assertRaises(ValueError):
            self.store.create_baseline(self.lab)

    def test_all_files_deleted(self):
        self.write("a.txt", "x")
        self.store.create_baseline(self.lab)
        (self.lab / "a.txt").unlink()
        self.assertEqual(self.statuses(), {"a.txt": "missing"})

    def test_verify_without_baseline(self):
        with self.assertRaises(ValueError):
            self.store.verify(self.lab)

    def test_review_and_export(self):
        self.write("a.txt", "1")
        self.store.create_baseline(self.lab)
        self.write("a.txt", "2")
        vid = self.store.verify(self.lab)
        row = self.store.results(vid)[0]
        self.store.review(row["id"], "expected", "Lab update", "Tester")
        report = self.base / "report.csv"
        self.store.export_csv(vid, report)
        with open(report, encoding="utf-8-sig", newline="") as handle:
            last = list(csv.reader(handle))[-1]
        self.assertEqual(last[0:2], ["a.txt", "modified"])
        self.assertEqual(last[5:8], ["expected", "Lab update", "Tester"])


if __name__ == "__main__":
    unittest.main()
