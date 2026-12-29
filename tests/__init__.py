"""Unit tests for PRP; make research modules importable during discovery."""
import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
for directory in ('src', 'verification'):
    path = str(ROOT / directory)
    if path not in sys.path:
        sys.path.insert(0, path)
