"""One module per group of website pages. Each returns plain dicts; every number comes from app/lib."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "app"))
