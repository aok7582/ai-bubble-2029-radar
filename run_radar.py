#!/usr/bin/env python3
"""AI Bubble 2029 Radar 快速啟動入口（自動載入 src 路徑，免設 PYTHONPATH）。"""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SRC = ROOT / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from radar.cli import main  # noqa: E402

if __name__ == "__main__":
    raise SystemExit(main())
