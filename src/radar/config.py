"""設定檔載入與專案路徑管理。"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any


PROJECT_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_CONFIG_PATH = PROJECT_ROOT / "config" / "radar_config.json"
DEFAULT_DB_PATH = PROJECT_ROOT / "data" / "radar.db"
DEFAULT_BACKUP_DIR = PROJECT_ROOT / "data" / "backups"
DEFAULT_LOG_DIR = PROJECT_ROOT / "logs"


def load_config(config_path: Path | str | None = None) -> dict[str, Any]:
    path = Path(config_path) if config_path else DEFAULT_CONFIG_PATH
    with path.open("r", encoding="utf-8") as f:
        return json.load(f)


def all_watchlist_symbols(config: dict[str, Any]) -> list[dict[str, str]]:
    """回傳去重後的所有監控標的清單（保留所屬分組）。"""
    seen: dict[str, dict[str, str]] = {}
    for group_name, items in config.get("watchlist", {}).items():
        for item in items:
            sym = item["symbol"]
            if sym not in seen:
                seen[sym] = {
                    "symbol": sym,
                    "name": item["name"],
                    "role": item["role"],
                    "groups": group_name,
                }
            else:
                seen[sym]["groups"] += f",{group_name}"
    return list(seen.values())
