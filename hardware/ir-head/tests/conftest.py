"""Make `scripts` importable when pytest runs from the repository root or from hardware/ir-head."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
