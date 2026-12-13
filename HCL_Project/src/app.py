"""Desktop window for the File-Integrity Verification project."""
import sqlite3
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

from integrity import Store

DB_PATH = Path(__file__).resolve().parent.parent / "data" / "integrity.db"


class App:
    def __init__(self, root, db_path=DB_PATH):
        self.root = root
        self.store = Store(db_path)
        self.vid = None
        self.folder = tk.StringVar()
        self.reason = tk.StringVar()
        self.reviewer = tk.StringVar()
        self.summary = tk.StringVar(value="Choose a folder to begin.")
        root.title("File-Integrity Verification")
        root.geometry("900x500")

        top = ttk.Frame(root, padding=8)
        top.pack(fill="x")
        ttk.Button(top, text="Choose folder", command=self.choose).pack(side="left")
        ttk.Label(top, textvariable=self.folder).pack(side="left", padx=8)

        bar = ttk.Frame(root, padding=(8, 0))
        bar.pack(fill="x")
        for text, command in (("Create baseline", self.baseline),
                              ("Verify", self.verify),
                              ("Export CSV", self.export)):
            ttk.Button(bar, text=text, command=command).pack(side="left", padx=(0, 6))
        ttk.Label(root, textvariable=self.summary, padding=8).pack(anchor="w")

        review = ttk.Frame(root, padding=8)
        review.pack(side="bottom", fill="x")
        ttk.Label(review, text="Reason").pack(side="left")
        ttk.Entry(review, textvariable=self.reason, width=35).pack(side="left", padx=4)
        ttk.Label(review, text="Reviewer").pack(side="left")
        ttk.Entry(review, textvariable=self.reviewer, width=15).pack(side="left", padx=4)
        for decision in ("expected", "unexpected"):
            ttk.Button(review, text=f"Mark {decision}",
                       command=lambda d=decision: self.mark(d)).pack(side="left", padx=2)

        columns = ("path", "status", "decision", "reason")
        self.table = ttk.Treeview(root, columns=columns, show="headings")
        for name, width in zip(columns, (400, 100, 100, 250)):
            self.table.heading(name, text=name.title())
            self.table.column(name, width=width)
        self.table.pack(fill="both", expand=True, padx=8)

    def safely(self, action):
        try:
            action()
        except (ValueError, OSError, sqlite3.Error) as error:
            messagebox.showerror("Problem", str(error))

    def need_folder(self):
        if not self.folder.get():
            raise ValueError("Choose a folder first.")
        return self.folder.get()

    def choose(self):
        chosen = filedialog.askdirectory()
        if chosen:
            self.folder.set(chosen)
            self.vid = None
            self.table.delete(*self.table.get_children())
            self.summary.set("Folder selected.")

    def baseline(self):
        def action():
            total, unreadable = self.store.create_baseline(self.need_folder())
            self.vid = None
            self.table.delete(*self.table.get_children())
            self.summary.set(f"Baseline saved: {total} files, {unreadable} unreadable.")
        self.safely(action)

    def verify(self):
        def action():
            self.vid = self.store.verify(self.need_folder())
            self.refresh()
        self.safely(action)

    def refresh(self):
        self.table.delete(*self.table.get_children())
        counts = {}
        for row in self.store.results(self.vid):
            counts[row["status"]] = counts.get(row["status"], 0) + 1
            self.table.insert("", "end", iid=str(row["id"]), values=(
                row["path"], row["status"], row["decision"], row["reason"]))
        self.summary.set(", ".join(f"{k}: {v}" for k, v in sorted(counts.items())))

    def mark(self, decision):
        def action():
            selected = self.table.selection()
            if not selected:
                raise ValueError("Select a row first.")
            self.store.review(int(selected[0]), decision,
                              self.reason.get(), self.reviewer.get())
            self.refresh()
            self.reason.set("")
        self.safely(action)

    def export(self):
        def action():
            if self.vid is None:
                raise ValueError("Run Verify first.")
            path = filedialog.asksaveasfilename(
                defaultextension=".csv", filetypes=[("CSV", "*.csv")])
            if not path:
                return
            inside = Path(self.folder.get()).resolve() in Path(path).resolve().parents
            if inside:
                raise ValueError("Save the report outside the scanned folder.")
            self.store.export_csv(self.vid, path)
            self.summary.set(f"Report saved: {path}")
        self.safely(action)


if __name__ == "__main__":
    window = tk.Tk()
    App(window)
    window.mainloop()
