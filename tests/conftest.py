"""Make the scripts in src/ importable in the tests (they import each other by plain name, e.g. `from years import ...`)."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))
