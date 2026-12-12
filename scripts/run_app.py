"""Start the app from any folder: `python scripts/run_app.py` (extra args go to Streamlit)."""
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

if __name__ == "__main__":
    os.chdir(ROOT)
    raise SystemExit(subprocess.call([sys.executable, "-m", "streamlit", "run", "app/streamlit_app.py", *sys.argv[1:]]))
