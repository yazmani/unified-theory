"""Import paths for the tests: the scripts are plain files in bench/, sprint/ and tools/, not a package."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.dont_write_bytecode = True
for sub in ("sprint", "bench/bugfix", "tools"):
    path = str(ROOT / sub)
    if path not in sys.path:
        sys.path.insert(0, path)
