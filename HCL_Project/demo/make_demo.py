"""Creates SYNTHETIC practice files. Run once, then again with 'change'."""
import sys
from pathlib import Path

folder = Path(__file__).parent / "synthetic_files"
if len(sys.argv) > 1 and sys.argv[1] == "change":
    (folder / "marks.txt").write_text("SYNTHETIC: marks edited\n")
    (folder / "notes.txt").unlink(missing_ok=True)
    (folder / "extra.txt").write_text("SYNTHETIC: a new file\n")
    print("Changed: 1 modified, 1 removed, 1 added.")
else:
    folder.mkdir(exist_ok=True)
    (folder / "extra.txt").unlink(missing_ok=True)
    for name in ("marks.txt", "notes.txt", "readme.txt"):
        (folder / name).write_text(f"SYNTHETIC sample file: {name}\n")
    print("Created 3 synthetic files in", folder)
