"""Where things live on disk."""
from pathlib import Path

# The game package lives in <repo>/kingdom, so the repo root is one level up.
ROOT = Path(__file__).resolve().parent.parent
WEB = Path(__file__).resolve().parent / "web"
SAVE_DIR = ROOT / ".kingdom"
SAVE_FILE = SAVE_DIR / "save.json"
