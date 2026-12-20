"""入庫前強制資料核對關卡 (Pre-Ingestion Verification Gate)。

核心原則：
「先搜集 → 先暫存核對 → 全部欄位與邏輯檢查通過才准寫入正式資料庫」
任何異常價格、NaN/負數、單日異常跳空（疑似拆股或 API 錯誤）、過期/未來時間戳、
或格式破損/缺少網址的新聞，一律在入庫前攔截並寫入 ingestion_audit 稽核日誌，
絕不汙染正式資料庫。
"""

from __future__ import annotations

import math
from datetime import datetime, timedelta, timezone
from typing import Any
from urllib.parse import urlparse

from radar.db import RadarDB


def validate_market_candidate(
    candidate: dict[str, Any],
    last_known: dict[str, Any] | None,
    config: dict[str, Any],
) -> tuple[bool, str]:
    """核對單筆市場報價候選資料；回傳 (是否通過, 核對說明)。"""
    max_move = float(config.get("self_check_policy", {}).get("max_single_day_move_pct", 60.0))

    symbol = candidate.get("symbol")
    if not symbol or not isinstance(symbol, str):
        return False, "缺少有效標的代號 (symbol)"

    price = candidate.get("price")
    if price is None or not isinstance(price, (int, float)) or not math.isfinite(price) or price <= 0:
        return False, f"現價數值異常 ({price})，拒絕入庫"

    for field in ("prev_close", "ma50", "ma200", "high_52w"):
        val = candidate.get(field)
        if val is not None:
            if not isinstance(val, (int, float)) or not math.isfinite(val) or val <= 0:
                return False, f"技術欄位 {field} 數值異常 ({val})，拒絕入庫"

    change_pct = candidate.get("change_pct")
    if change_pct is not None:
        if not isinstance(change_pct, (int, float)) or not math.isfinite(change_pct):
            return False, f"漲跌幅數值異常 ({change_pct})"
        if abs(change_pct) > max_move:
            return False, f"單日漲跌幅 {change_pct:.1f}% 超過安全上限 ±{max_move:.0f}%（疑似拆股或資料源錯亂），已攔截"

    drawdown = candidate.get("drawdown_from_high_pct")
    if drawdown is not None and (drawdown > 1.0 or drawdown < -99.9):
        return False, f"距 52 週高點回撤邏輯矛盾 ({drawdown:.1f}%)，已攔截"

    # 時間戳合理性檢查（不能早於 2020 年，也不能超過未來 2 天）
    as_of = candidate.get("as_of")
    try:
        dt = datetime.fromisoformat(str(as_of).replace("Z", "+00:00"))
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        now = datetime.now(timezone.utc)
        if dt.year < 2020 or dt > now + timedelta(days=2):
            return False, f"報價時間戳異常 ({as_of})，已攔截"
    except Exception:
        return False, f"報價時間戳格式無法解析 ({as_of})，已攔截"

    # 與資料庫上一筆已知價格交叉比對（防止資料源突然少一位數或幣別錯亂）
    if last_known and last_known.get("price") and last_known["price"] > 0:
        prev_p = float(last_known["price"])
        jump_pct = abs((price - prev_p) / prev_p) * 100.0
        if jump_pct > max_move:
            return False, f"與前次入庫價 {prev_p} 相比跳動 {jump_pct:.1f}%（疑似拆股或 API 錯亂），已攔截待人工確認"

    return True, f"核對通過（price={price}, ma200={candidate.get('ma200')}, dd={drawdown}%）"


def validate_news_candidate(candidate: dict[str, Any]) -> tuple[bool, str]:
    """核對單筆新聞候選資料的格式、網址與基本完整度；回傳 (是否通過, 核對說明)。"""
    title = (candidate.get("title") or "").strip()
    url = (candidate.get("url") or "").strip()
    if len(title) < 6:
        return False, f"標題過短或為空（len={len(title)}），拒絕入庫"
    parsed = urlparse(url)
    if parsed.scheme not in ("http", "https") or not parsed.netloc:
        return False, f"來源網址無效 ({url})，拒絕入庫"
    return True, f"格式與來源網址核對通過（domain={parsed.netloc}）"


class PreIngestionGate:
    """集中管理所有候選資料的「先核對、再入庫」與稽核日誌寫入。"""

    def __init__(self, db: RadarDB, config: dict[str, Any], run_id: str):
        self.db = db
        self.config = config
        self.run_id = run_id
        self.latest_market = db.get_latest_market_snapshots()
        self.stats = {
            "market_accepted": 0,
            "market_rejected": 0,
            "news_accepted": 0,
            "news_rejected": 0,
        }

    def verify_and_commit_market(self, candidate: dict[str, Any]) -> bool:
        symbol = str(candidate.get("symbol", "UNKNOWN"))
        ok, reason = validate_market_candidate(candidate, self.latest_market.get(symbol), self.config)
        if not ok:
            self.db.log_ingestion_audit(self.run_id, "MARKET_QUOTE", symbol, "REJECTED", reason)
            self.stats["market_rejected"] += 1
            return False

        self.db.insert_market_snapshot(candidate)
        self.latest_market[symbol] = candidate
        self.db.log_ingestion_audit(self.run_id, "MARKET_QUOTE", symbol, "ACCEPTED", reason)
        self.stats["market_accepted"] += 1
        return True

    def verify_news_before_fact_check(self, candidate: dict[str, Any]) -> bool:
        key = str(candidate.get("url") or candidate.get("title") or "UNKNOWN")[:120]
        ok, reason = validate_news_candidate(candidate)
        if not ok:
            self.db.log_ingestion_audit(self.run_id, "NEWS_EVENT", key, "REJECTED", reason)
            self.stats["news_rejected"] += 1
            return False

        self.db.log_ingestion_audit(self.run_id, "NEWS_EVENT", key, "ACCEPTED", reason)
        self.stats["news_accepted"] += 1
        return True
