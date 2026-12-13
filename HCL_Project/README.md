# File-Integrity Verification (Project 14)

Records SHA-256 hashes of a folder, compares them later, and lets you document each change.

## Setup (Windows)

1. Install Python 3 from python.org. Tick "Add python.exe to PATH". Keep "tcl/tk" selected.
2. Unzip the project, open the HCL\_Project folder, type `cmd` in the address bar and press Enter.
3. Check: `python --version`

No other packages are needed.

## Run

&#x20;   python -m unittest discover -s tests -v
    python src\\app.py


## Sample run (synthetic files)

1. `python demo\\make\_demo.py`
2. In the app, choose `demo\\synthetic\_files`, then Create baseline.
3. `python demo\\make\_demo.py change`
4. Click Verify. Expect: marks.txt modified, notes.txt missing, extra.txt new, readme.txt unchanged.
5. Select a changed row, type a reason and reviewer, click Mark expected or Mark unexpected.
6. Export CSV, saving it outside the scanned folder.

## Cross-check a hash (PowerShell)

&#x20;   Get-FileHash demo\\synthetic\_files\\readme.txt -Algorithm SHA256

Compare with current\_hash in the CSV (capital letters do not matter).

## Limitations

* A rename appears as one missing and one new file.
* A changed hash shows the content differs, not who changed it or why.
* No real-time monitoring; changes are found only when you click Verify.
* The local database is not protected against tampering.
* Symbolic links are skipped.
* Each Verify creates fresh results, so export after adding review notes.

Author: Jatin Devgan

GitHub: https://github.com/JatinDevgan

