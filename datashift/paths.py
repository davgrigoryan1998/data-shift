"""Where things live on disk."""
from pathlib import Path

# The game package lives in <repo>/datashift, so the repo root is one level up.
ROOT = Path(__file__).resolve().parent.parent
WEB = Path(__file__).resolve().parent / "web"
SAVE_DIR = ROOT / ".datashift"
SAVE_FILE = SAVE_DIR / "save.json"
