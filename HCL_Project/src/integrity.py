"""Core logic: hash files, save a baseline, compare later scans, store reviews.
Scanned files are only ever opened for reading."""
import csv
import hashlib
import os
import sqlite3
from datetime import datetime
from pathlib import Path


def now():
    return datetime.now().astimezone().isoformat(timespec="seconds")


def hash_file(path):
    """Return the SHA-256 of a file, reading in 64 KB blocks."""
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        for block in iter(lambda: handle.read(65536), b""):
            digest.update(block)
    return digest.hexdigest()


def scan_folder(folder, ignore=()):
    """Return (files, bad_folders). files maps relative path -> details."""
    root = Path(folder).resolve()
    if not root.is_dir():
        raise ValueError(f"Not a folder: {folder}")
    ignored = {Path(p).resolve() for p in ignore}
    files, bad_folders = {}, []

    def on_error(error):
        bad_folders.append(Path(error.filename).relative_to(root).as_posix())

    for current, _, names in os.walk(root, onerror=on_error):
        for name in names:
            path = Path(current) / name
            if path.is_symlink() or path.resolve() in ignored:
                continue
            relative = path.relative_to(root).as_posix()
            try:
                files[relative] = {"size": path.stat().st_size,
                                   "sha256": hash_file(path), "error": None}
            except OSError as error:
                files[relative] = {"size": None, "sha256": None,
                                   "error": error.strerror or str(error)}
    return files, bad_folders


class Store:
    def __init__(self, db_path):
        self.db_path = Path(db_path).resolve()
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self.db = sqlite3.connect(self.db_path)
        self.db.row_factory = sqlite3.Row
        self.db.executescript("""
        CREATE TABLE IF NOT EXISTS baselines(
            id INTEGER PRIMARY KEY, folder TEXT, created_at TEXT);
        CREATE TABLE IF NOT EXISTS files(
            baseline_id INTEGER, path TEXT, size INTEGER, sha256 TEXT, error TEXT);
        CREATE TABLE IF NOT EXISTS verifications(
            id INTEGER PRIMARY KEY, baseline_id INTEGER, scanned_at TEXT);
        CREATE TABLE IF NOT EXISTS results(
            id INTEGER PRIMARY KEY, verification_id INTEGER, path TEXT, status TEXT,
            baseline_hash TEXT, current_hash TEXT, size INTEGER,
            decision TEXT DEFAULT '', reason TEXT DEFAULT '',
            reviewer TEXT DEFAULT '', reviewed_at TEXT DEFAULT '');
        """)

    def close(self):
        self.db.close()

    def _scan(self, folder):
        return scan_folder(folder, ignore=[self.db_path])

    def create_baseline(self, folder):
        folder = str(Path(folder).resolve())
        files, bad_folders = self._scan(folder)
        if not files and not bad_folders:
            raise ValueError("The folder has no files, so no baseline was saved.")
        with self.db:
            baseline_id = self.db.execute(
                "INSERT INTO baselines(folder, created_at) VALUES(?,?)",
                (folder, now())).lastrowid
            self.db.executemany(
                "INSERT INTO files VALUES(?,?,?,?,?)",
                [(baseline_id, p, f["size"], f["sha256"], f["error"])
                 for p, f in files.items()])
        unreadable = sum(1 for f in files.values() if f["error"]) + len(bad_folders)
        return len(files), unreadable

    def verify(self, folder):
        folder = str(Path(folder).resolve())
        baseline = self.db.execute(
            "SELECT id FROM baselines WHERE folder=? ORDER BY id DESC LIMIT 1",
            (folder,)).fetchone()
        if baseline is None:
            raise ValueError("No baseline for this folder. Create one first.")
        old = {r["path"]: r for r in self.db.execute(
            "SELECT * FROM files WHERE baseline_id=?", (baseline["id"],))}
        new, bad_folders = self._scan(folder)
        rows = []
        for path in sorted(set(old) | set(new)):
            before, after = old.get(path), new.get(path)
            hidden = any(b == "." or path.startswith(b + "/") for b in bad_folders)
            if after is None:
                status = "unreadable" if hidden else "missing"
            elif after["error"] or (before and before["error"]):
                status = "unreadable"
            elif before is None:
                status = "new"
            elif before["sha256"] == after["sha256"]:
                status = "unchanged"
            else:
                status = "modified"
            rows.append((path, status,
                         before["sha256"] if before else None,
                         after["sha256"] if after else None,
                         after["size"] if after else None))
        rows += [(b + "/", "unreadable", None, None, None) for b in bad_folders]
        with self.db:
            vid = self.db.execute(
                "INSERT INTO verifications(baseline_id, scanned_at) VALUES(?,?)",
                (baseline["id"], now())).lastrowid
            self.db.executemany(
                "INSERT INTO results(verification_id,path,status,baseline_hash,"
                "current_hash,size) VALUES(?,?,?,?,?,?)",
                [(vid, *row) for row in rows])
        return vid

    def results(self, verification_id):
        return [dict(r) for r in self.db.execute(
            "SELECT * FROM results WHERE verification_id=? ORDER BY path",
            (verification_id,))]

    def review(self, result_id, decision, reason, reviewer):
        if decision not in ("expected", "unexpected"):
            raise ValueError("Decision must be 'expected' or 'unexpected'.")
        if not reason.strip() or not reviewer.strip():
            raise ValueError("Reason and reviewer are both required.")
        row = self.db.execute("SELECT status FROM results WHERE id=?",
                              (result_id,)).fetchone()
        if row is None or row["status"] == "unchanged":
            raise ValueError("Only a detected difference can be reviewed.")
        with self.db:
            self.db.execute(
                "UPDATE results SET decision=?, reason=?, reviewer=?, reviewed_at=? "
                "WHERE id=?",
                (decision, reason.strip(), reviewer.strip(), now(), result_id))

    def export_csv(self, verification_id, out_path):
        info = self.db.execute(
            "SELECT b.folder, b.created_at, v.scanned_at FROM verifications v "
            "JOIN baselines b ON b.id=v.baseline_id WHERE v.id=?",
            (verification_id,)).fetchone()
        columns = ["path", "status", "baseline_hash", "current_hash", "size",
                   "decision", "reason", "reviewer", "reviewed_at"]

        def safe(value):
            # Stop spreadsheet programs treating text as a formula.
            text = "" if value is None else str(value)
            return "'" + text if text.startswith(("=", "+", "-", "@")) else text

        with open(out_path, "w", newline="", encoding="utf-8-sig") as handle:
            writer = csv.writer(handle)
            writer.writerow(["folder", safe(info["folder"])])
            writer.writerow(["baseline_time", info["created_at"]])
            writer.writerow(["verification_time", info["scanned_at"]])
            writer.writerow([])
            writer.writerow(columns)
            for row in self.results(verification_id):
                writer.writerow([safe(row[c]) for c in columns])
