"""Data Shift's test suite. Run it from the project folder:

    python -m unittest discover -s tests -v

Every test runs in a temporary folder (DATASHIFT_ROOT), so your files, database and progress are never touched.
Checks that need Postgres get an in-memory DuckDB stand-in with the same tables.
"""
import os
import tempfile

ROOT = os.path.join(tempfile.mkdtemp(prefix="datashift-tests-"), "data-shift")        # some tasks work in folders next to it
os.mkdir(ROOT)
os.environ["DATASHIFT_ROOT"] = ROOT
