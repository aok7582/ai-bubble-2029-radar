"""兩年以上長週期自我檢測引擎 (Self-Diagnostics & Fail-Safe Engine)。

8 大自動化自我檢測項目：
1. 資料庫完整性檢查 (SQLite PRAGMA integrity_check & foreign_key_check)
2. 設定檔與規則邏輯一致性檢查 (閾值排序、黑名單與信源分級有效性)
3. 市場資料新鮮度檢查 (Freshness SLA)
4. 宏觀/產業指標新鮮度檢查 (避免長期未更新導致盲飛)
5. 市場數據異常與離群值偵測 (價格 <= 0、單日異常暴漲暴跌疑似拆股/API錯亂)
6. 外部資料源健康度與漂移檢查 (統計近期抓取成功率，偵測 API/RSS 失效)
7. 訊息查核決策隔離牆審計 (確保 0 筆未證實/黑名單訊息繞過隔離牆)
8. 週期引擎核心邏輯回歸自測 (現場用 4 套標準歷史情境驗證狀態機運算無漂移)
同時自動執行 SQLite 滾動備份，確保兩年以上歷史資料零遺失。
"""

from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from radar.config import DEFAULT_BACKUP_DIR
from radar.cycle_engine import evaluate_cycle_from_inputs
from radar.db import RadarDB, utc_now_iso


def _days_since(iso_ts: str) -> float:
    dt = datetime.fromisoformat(iso_ts.replace("Z", "+00:00"))
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return (datetime.now(timezone.utc) - dt).total_seconds() / 86400.0


class SelfChecker:
    def __init__(
        self,
        db: RadarDB,
        config: dict[str, Any],
        backup_dir: Path | str = DEFAULT_BACKUP_DIR,
    ):
        self.db = db
        self.config = config
        self.policy = config.get("self_check_policy", {})
        self.backup_dir = Path(backup_dir)

    def run_all_checks(self, perform_backup: bool = True) -> dict[str, Any]:
        checks: list[dict[str, Any]] = []
        recommendations: list[str] = []

        checks.append(self._check_db_integrity())
        checks.append(self._check_config_consistency())
        checks.append(self._check_market_freshness())
        checks.append(self._check_macro_freshness())
        checks.append(self._check_market_anomalies())
        checks.append(self._check_source_health())
        checks.append(self._check_fact_check_firewall())
        checks.append(self._check_engine_regression_scenarios())
        if perform_backup:
            checks.append(self._check_and_run_backup())

        # 計算綜合健康分數 (0-100)
        total_weight = len(checks)
        score_acc = 0.0
        has_critical_fail = False
        for c in checks:
            if c["status"] == "PASS":
                score_acc += 1.0
            elif c["status"] == "WARN":
                score_acc += 0.6
                if c.get("recommendation"):
                    recommendations.append(c["recommendation"])
            else:  # FAIL
                score_acc += 0.0
                if c.get("critical"):
                    has_critical_fail = True
                if c.get("recommendation"):
                    recommendations.append(c["recommendation"])

        health_score = round((score_acc / total_weight) * 100) if total_weight else 0
        crit_th = int(self.policy.get("critical_health_threshold", 60))

        if has_critical_fail or health_score < crit_th:
            overall = "CRITICAL"
        elif any(c["status"] in ("WARN", "FAIL") for c in checks):
            overall = "DEGRADED"
        else:
            overall = "HEALTHY"

        run = {
            "run_at": utc_now_iso(),
            "overall_status": overall,
            "health_score": health_score,
            "checks": checks,
            "recommendations": recommendations or ["所有自我檢測項目均通過，系統可正常提供決策輔助。"],
        }
        self.db.insert_self_check_run(run)
        return run

    def _check_db_integrity(self) -> dict[str, Any]:
        try:
            with self.db.connect() as conn:
                res = conn.execute("PRAGMA integrity_check;").fetchone()[0]
                fk = conn.execute("PRAGMA foreign_key_check;").fetchall()
            if res == "ok" and not fk:
                return {
                    "id": "db_integrity",
                    "name": "資料庫完整性檢查",
                    "status": "PASS",
                    "critical": True,
                    "detail": "SQLite PRAGMA integrity_check = ok，外鍵約束完全正常。",
                }
            return {
                "id": "db_integrity",
                "name": "資料庫完整性檢查",
                "status": "FAIL",
                "critical": True,
                "detail": f"資料庫異常：integrity={res}, fk_errors={len(fk)}",
                "recommendation": "請立即從 data/backups/ 還原最近一次健康備份。",
            }
        except Exception as exc:
            return {
                "id": "db_integrity",
                "name": "資料庫完整性檢查",
                "status": "FAIL",
                "critical": True,
                "detail": f"無法讀取資料庫：{exc}",
                "recommendation": "檢查 data/radar.db 權限或從備份還原。",
            }

    def _check_config_consistency(self) -> dict[str, Any]:
        th = self.config.get("cycle_thresholds", {})
        euph = th.get("bubble_heat_euphoria", 68)
        extr = th.get("bubble_heat_extreme", 82)
        c_dd = th.get("crash_drawdown_pct", -22.0)
        d_dd = th.get("deep_crash_drawdown_pct", -35.0)
        errors = []
        if not (0 < euph < extr <= 100):
            errors.append("泡沫過熱閾值設定矛盾（需滿足 0 < euphoria < extreme <= 100）")
        if not (d_dd < c_dd < 0):
            errors.append("回撤閾值設定矛盾（需滿足 deep_crash < crash < 0）")
        if not self.config.get("source_tiers", {}).get("tier_1_official_and_wire", {}).get("domains"):
            errors.append("Tier 1 官方信源白名單為空")

        if errors:
            return {
                "id": "config_consistency",
                "name": "設定檔與規則一致性",
                "status": "FAIL",
                "critical": True,
                "detail": "；".join(errors),
                "recommendation": "請修正 config/radar_config.json 中的閾值或信源設定。",
            }
        return {
            "id": "config_consistency",
            "name": "設定檔與規則一致性",
            "status": "PASS",
            "critical": True,
            "detail": "所有週期閾值與分級信源規則邏輯一致。",
        }

    def _check_market_freshness(self) -> dict[str, Any]:
        max_days = float(self.policy.get("market_data_max_age_days", 5))
        snaps = self.db.get_latest_market_snapshots()
        if not snaps:
            return {
                "id": "market_freshness",
                "name": "市場報價新鮮度 (SLA)",
                "status": "WARN",
                "critical": False,
                "detail": "資料庫尚無市場報價紀錄。",
                "recommendation": "請執行 python3 run_radar.py fetch 抓取最新市場報價。",
            }
        stale = []
        for sym, row in snaps.items():
            age = _days_since(row["fetched_at"])
            if age > max_days:
                stale.append(f"{sym}({age:.1f}天)")
        if stale:
            return {
                "id": "market_freshness",
                "name": "市場報價新鮮度 (SLA)",
                "status": "WARN",
                "critical": False,
                "detail": f"以下標的報價超過 {max_days:.0f} 天未更新：{', '.join(stale)}",
                "recommendation": "檢查網路連線並重新執行每日抓取排程。",
            }
        return {
            "id": "market_freshness",
            "name": "市場報價新鮮度 (SLA)",
            "status": "PASS",
            "critical": False,
            "detail": f"共 {len(snaps)} 檔監控標的報價皆在 {max_days:.0f} 天新鮮度標準內。",
        }

    def _check_macro_freshness(self) -> dict[str, Any]:
        max_days = float(self.policy.get("macro_data_max_age_days", 45))
        macros = self.db.get_latest_macro_indicators()
        if not macros:
            return {
                "id": "macro_freshness",
                "name": "宏觀與產業指標新鮮度",
                "status": "WARN",
                "critical": False,
                "detail": "尚未建立 Capex/FCF、Neocloud 風險或 Token 成本等產業基準指標。",
                "recommendation": "請執行 init 建立基準指標，並每季財報後更新一次。",
            }
        stale = [f"{k}({_days_since(v['recorded_at']):.0f}天)" for k, v in macros.items() if _days_since(v["recorded_at"]) > max_days]
        if stale:
            return {
                "id": "macro_freshness",
                "name": "宏觀與產業指標新鮮度",
                "status": "WARN",
                "critical": False,
                "detail": f"以下產業指標已逾 {max_days:.0f} 天未複核：{', '.join(stale)}",
                "recommendation": "每季巨頭財報公布後，請更新 Capex/FCF 與推理成本指標。",
            }
        return {
            "id": "macro_freshness",
            "name": "宏觀與產業指標新鮮度",
            "status": "PASS",
            "critical": False,
            "detail": f"共 {len(macros)} 項核心產業指標均在 {max_days:.0f} 天內更新。",
        }

    def _check_market_anomalies(self) -> dict[str, Any]:
        max_move = float(self.policy.get("max_single_day_move_pct", 60.0))
        snaps = self.db.get_latest_market_snapshots()
        bad = []
        for sym, row in snaps.items():
            price = row.get("price")
            chg = row.get("change_pct")
            if price is None or price <= 0:
                bad.append(f"{sym}:價格異常({price})")
            elif chg is not None and abs(float(chg)) > max_move:
                bad.append(f"{sym}:單日變動{chg:.1f}%疑似拆股或資料源錯亂")
        if bad:
            return {
                "id": "market_anomalies",
                "name": "數據異常與離群值偵測",
                "status": "FAIL",
                "critical": True,
                "detail": "偵測到異常報價：" + "、".join(bad),
                "recommendation": "請人工核對該標的近期是否拆股或切換備用報價來源。",
            }
        return {
            "id": "market_anomalies",
            "name": "數據異常與離群值偵測",
            "status": "PASS",
            "critical": True,
            "detail": "所有最新報價皆通過合理性與離群值邊界檢查。",
        }

    def _check_source_health(self) -> dict[str, Any]:
        min_rate = float(self.policy.get("min_source_success_rate", 0.5))
        with self.db.connect() as conn:
            rows = conn.execute(
                """
                SELECT source_name,
                       COUNT(*) AS total,
                       SUM(success) AS ok_cnt
                FROM (
                    SELECT source_name, success,
                           ROW_NUMBER() OVER (PARTITION BY source_name ORDER BY id DESC) AS rn
                    FROM fetch_logs
                )
                WHERE rn <= 7
                GROUP BY source_name
                """
            ).fetchall()
        if not rows:
            return {
                "id": "source_health",
                "name": "外部資料源健康度與漂移偵測",
                "status": "PASS",
                "critical": False,
                "detail": "尚無外部抓取紀錄（目前為初始化或離線模式）。",
            }
        failing = []
        for r in rows:
            rate = (r["ok_cnt"] or 0) / r["total"]
            if rate < min_rate:
                failing.append(f"{r['source_name']}({rate*100:.0f}%)")
        if failing:
            return {
                "id": "source_health",
                "name": "外部資料源健康度與漂移偵測",
                "status": "WARN",
                "critical": False,
                "detail": f"以下資料源近 7 次成功率低於 {min_rate*100:.0f}%：{', '.join(failing)}",
                "recommendation": "該網站 API 或 RSS 格式可能已改版（Schema Drift），請檢查 config/radar_config.json。",
            }
        return {
            "id": "source_health",
            "name": "外部資料源健康度與漂移偵測",
            "status": "PASS",
            "critical": False,
            "detail": f"已追蹤 {len(rows)} 個外部資料源，近期連線與解析成功率正常。",
        }

    def _check_fact_check_firewall(self) -> dict[str, Any]:
        with self.db.connect() as conn:
            leaks = conn.execute(
                """
                SELECT COUNT(*) FROM fact_checks
                WHERE decision_firewall_pass = 1
                  AND verdict IN ('UNVERIFIED', 'DISPUTED', 'LIKELY_FAKE')
                """
            ).fetchone()[0]
            unchecked = conn.execute(
                """
                SELECT COUNT(*) FROM news_events e
                LEFT JOIN fact_checks f ON e.id = f.event_id
                WHERE f.id IS NULL
                """
            ).fetchone()[0]
        if leaks > 0 or unchecked > 0:
            return {
                "id": "fact_check_firewall",
                "name": "訊息真偽隔離牆審計",
                "status": "FAIL",
                "critical": True,
                "detail": f"隔離牆異常：發現 {leaks} 筆未證實訊息繞過防火牆、{unchecked} 筆訊息未經查核。",
                "recommendation": "立即停用自動評估並重新執行全量查核。",
            }
        return {
            "id": "fact_check_firewall",
            "name": "訊息真偽隔離牆審計",
            "status": "PASS",
            "critical": True,
            "detail": "所有入庫訊息皆完成 5 層真偽查核，0 筆未證實或黑名單訊息洩漏至決策層。",
        }

    def _check_engine_regression_scenarios(self) -> dict[str, Any]:
        """用 4 個標準情境現場回歸測試週期狀態機，防止程式或參數被誤改造成邏輯漂移。"""
        scenarios = [
            (
                "正常佈局期",
                {"QQQ": {"price": 520, "ma200": 490, "drawdown_from_high_pct": -3.0}, "^VIX": {"price": 17.0}},
                {"hyperscaler_capex_to_fcf": {"value": 0.45}},
                [],
                "PHASE_1_ACCUMULATE",
            ),
            (
                "2028-2029泡沫極端狂熱期",
                {
                    "QQQ": {"price": 780, "ma200": 600, "drawdown_from_high_pct": -1.0},
                    "NVDA": {"price": 320, "ma200": 210, "drawdown_from_high_pct": -2.0},
                    "^VIX": {"price": 12.0},
                },
                {"hyperscaler_capex_to_fcf": {"value": 0.92}, "neocloud_debt_stress_index": {"value": 78}},
                [{"decision_firewall_pass": 1, "sentiment": "BULLISH_BUBBLE", "category": "VALUATION_BUBBLE"}],
                "PHASE_2_EUPHORIA",
            ),
            (
                "泡沫破裂崩盤恐慌期",
                {"QQQ": {"price": 480, "ma200": 620, "drawdown_from_high_pct": -32.0}, "^VIX": {"price": 42.0}},
                {},
                [
                    {"decision_firewall_pass": 1, "sentiment": "CRASH_RISK", "category": "NEOCLOUD_DEBT"},
                    {"decision_firewall_pass": 1, "sentiment": "CRASH_RISK", "category": "CAPEX"},
                ],
                "PHASE_3_CRASH",
            ),
            (
                "泡沫出清後黃金抄底期",
                {
                    "QQQ": {"price": 450, "ma200": 560, "drawdown_from_high_pct": -38.0},
                    "NVDA": {"price": 120, "ma200": 190, "drawdown_from_high_pct": -55.0},
                    "^VIX": {"price": 22.0},
                },
                {"token_cost_yoy_drop_pct": {"value": 75.0}},
                [{"decision_firewall_pass": 1, "sentiment": "BOTTOM_SIGNAL", "category": "COMPUTE_COST"}],
                "PHASE_4_BOTTOM_FISHING",
            ),
        ]

        failures = []
        for label, snaps, macros, evs, expected in scenarios:
            res = evaluate_cycle_from_inputs(snaps, macros, evs, self.config, "HEALTHY")
            if res["phase"] != expected:
                failures.append(f"{label}(預期 {expected}，實得 {res['phase']})")

        if failures:
            return {
                "id": "engine_regression",
                "name": "週期引擎核心邏輯回歸自測",
                "status": "FAIL",
                "critical": True,
                "detail": "標準情境測試失敗：" + "、".join(failures),
                "recommendation": "請檢查 config/radar_config.json 閾值或 cycle_engine.py 評分公式。",
            }
        return {
            "id": "engine_regression",
            "name": "週期引擎核心邏輯回歸自測",
            "status": "PASS",
            "critical": True,
            "detail": "4/4 標準歷史週期情境（佈局／狂熱逃頂／崩盤防守／黃金抄底）全數通過。",
        }

    def _check_and_run_backup(self) -> dict[str, Any]:
        retention = int(self.policy.get("backup_retention_count", 14))
        try:
            target = self.db.create_backup(self.backup_dir, retention=retention)
            return {
                "id": "rolling_backup",
                "name": "資料庫自動滾動備份",
                "status": "PASS",
                "critical": False,
                "detail": f"已建立最新備份 {target.name}（自動保留最近 {retention} 份）。",
            }
        except Exception as exc:
            return {
                "id": "rolling_backup",
                "name": "資料庫自動滾動備份",
                "status": "WARN",
                "critical": False,
                "detail": f"備份失敗：{exc}",
                "recommendation": "檢查磁碟空間與 data/backups 目錄寫入權限。",
            }
