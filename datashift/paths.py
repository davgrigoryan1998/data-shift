"""Where things live on disk."""
import os
from pathlib import Path

# The game package lives in <repo>/datashift, so the repo root is one level up.
# DATASHIFT_ROOT points the game at another folder instead (the test suite uses a temporary one).
ROOT = Path(os.environ["DATASHIFT_ROOT"]).resolve() if os.environ.get("DATASHIFT_ROOT") else Path(__file__).resolve().parent.parent
WEB = Path(__file__).resolve().parent / "web"
SAVE_DIR = ROOT / ".datashift"
SAVE_FILE = SAVE_DIR / "save.json"
BACKUP_DIR = SAVE_DIR / "backups"   # your progress before each reset
