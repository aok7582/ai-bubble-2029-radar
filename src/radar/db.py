"""SQLite 資料庫管理層：負責 2 年以上歷史數據、真偽查核紀錄、週期評估與自檢紀錄的持久化。"""

from __future__ import annotations

import json
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterator


SCHEMA_SQL = """
PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS market_snapshots (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    symbol TEXT NOT NULL,
    as_of TEXT NOT NULL,
    price REAL NOT NULL,
    prev_close REAL,
    change_pct REAL,
    ma50 REAL,
    ma200 REAL,
    high_52w REAL,
    drawdown_from_high_pct REAL,
    source TEXT NOT NULL,
    fetched_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_market_symbol_time ON market_snapshots(symbol, fetched_at DESC);

CREATE TABLE IF NOT EXISTS macro_indicators (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    indicator_key TEXT NOT NULL,
    name TEXT NOT NULL,
    value REAL NOT NULL,
    unit TEXT NOT NULL,
    signal_direction TEXT NOT NULL, -- 'BUBBLE_HEAT', 'BOTTOM_READY', 'NEUTRAL'
    source_url TEXT,
    notes TEXT,
    recorded_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_macro_key_time ON macro_indicators(indicator_key, recorded_at DESC);

CREATE TABLE IF NOT EXISTS news_events (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    content_hash TEXT UNIQUE NOT NULL,
    title TEXT NOT NULL,
    summary TEXT,
    url TEXT NOT NULL,
    domain TEXT NOT NULL,
    source_tier TEXT NOT NULL,
    category TEXT NOT NULL,        -- CAPEX, NEOCLOUD_DEBT, AGENT_ADOPTION, AUTONOMOUS_DRIVING, VALUATION_BUBBLE, COMPUTE_COST, MACRO_SHOCK, GENERAL
    sentiment TEXT NOT NULL,       -- BULLISH_BUBBLE, CRASH_RISK, BOTTOM_SIGNAL, NEUTRAL
    entities_json TEXT NOT NULL,
    published_at TEXT NOT NULL,
    ingested_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_news_published ON news_events(published_at DESC);
CREATE INDEX IF NOT EXISTS idx_news_category ON news_events(category);

CREATE TABLE IF NOT EXISTS fact_checks (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    event_id INTEGER NOT NULL UNIQUE REFERENCES news_events(id) ON DELETE CASCADE,
    verdict TEXT NOT NULL,          -- VERIFIED, PROBABLE, UNVERIFIED, DISPUTED, LIKELY_FAKE
    confidence_score INTEGER NOT NULL,
    independent_source_count INTEGER NOT NULL,
    has_official_primary_source INTEGER NOT NULL DEFAULT 0,
    sensational_flags_json TEXT NOT NULL,
    conflict_event_ids_json TEXT NOT NULL,
    decision_firewall_pass INTEGER NOT NULL DEFAULT 0,
    reasoning TEXT NOT NULL,
    checked_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_fact_verdict ON fact_checks(verdict);

CREATE TABLE IF NOT EXISTS cycle_assessments (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    assessed_at TEXT NOT NULL,
    phase TEXT NOT NULL,            -- PHASE_1_ACCUMULATE, PHASE_2_EUPHORIA, PHASE_3_CRASH, PHASE_4_BOTTOM_FISHING
    phase_label TEXT NOT NULL,
    bubble_heat_score REAL NOT NULL,
    bottom_fishing_score REAL NOT NULL,
    suggested_equity_pct TEXT NOT NULL,
    suggested_cash_pct TEXT NOT NULL,
    action_summary TEXT NOT NULL,
    triggers_json TEXT NOT NULL,
    verified_events_used INTEGER NOT NULL,
    blocked_unverified_events INTEGER NOT NULL,
    system_health_status TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_cycle_time ON cycle_assessments(assessed_at DESC);

CREATE TABLE IF NOT EXISTS fetch_logs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    source_name TEXT NOT NULL,
    source_type TEXT NOT NULL,      -- MARKET_API, RSS_FEED
    success INTEGER NOT NULL,
    http_status INTEGER,
    latency_ms INTEGER,
    error_message TEXT,
    checked_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_fetch_source_time ON fetch_logs(source_name, checked_at DESC);

CREATE TABLE IF NOT EXISTS self_check_runs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    run_at TEXT NOT NULL,
    overall_status TEXT NOT NULL,   -- HEALTHY, DEGRADED, CRITICAL
    health_score INTEGER NOT NULL,
    checks_json TEXT NOT NULL,
    recommendations_json TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_self_check_time ON self_check_runs(run_at DESC);

CREATE TABLE IF NOT EXISTS thesis_journal (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    entry_date TEXT NOT NULL,
    entry_type TEXT NOT NULL,       -- MILESTONE, THESIS_UPDATE, COUNTER_EVIDENCE, ACTION_LOG
    title TEXT NOT NULL,
    content TEXT NOT NULL,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS ceo_decisions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    ceo_key TEXT NOT NULL,
    ceo_name TEXT NOT NULL,
    company TEXT NOT NULL,
    decision_type TEXT NOT NULL,    -- CAPEX_SURGE, CAPEX_CUT, INSIDER_SELL, DEBT_EXPANSION, COMMERCIAL_BREAKTHROUGH, STRATEGIC_PIVOT
    impact_direction TEXT NOT NULL, -- BUBBLE_HEAT, CRASH_RISK, BOTTOM_SIGNAL, NEUTRAL
    title TEXT NOT NULL,
    source_url TEXT NOT NULL,
    verified_event_id INTEGER REFERENCES news_events(id) ON DELETE SET NULL,
    decision_date TEXT NOT NULL,
    notes TEXT,
    created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_ceo_date ON ceo_decisions(decision_date DESC);

CREATE TABLE IF NOT EXISTS political_events (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    factor_key TEXT NOT NULL,
    factor_name TEXT NOT NULL,
    policy_type TEXT NOT NULL,      -- TARIFF, EXPORT_CONTROL, FED_PRESSURE, ANTITRUST, ENERGY_DEREG, GEOPOLITICAL
    severity INTEGER NOT NULL,      -- 1 to 5
    impact_direction TEXT NOT NULL, -- BUBBLE_HEAT, CRASH_RISK, BOTTOM_SIGNAL, NEUTRAL
    title TEXT NOT NULL,
    source_url TEXT NOT NULL,
    verified_event_id INTEGER REFERENCES news_events(id) ON DELETE SET NULL,
    event_date TEXT NOT NULL,
    notes TEXT,
    created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_political_date ON political_events(event_date DESC);

CREATE TABLE IF NOT EXISTS learning_progress (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    item_type TEXT NOT NULL,        -- QUEST, GUIDE, QUIZ
    item_key TEXT NOT NULL UNIQUE,
    xp_earned INTEGER NOT NULL DEFAULT 0,
    completed_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS ingestion_audit (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    run_id TEXT NOT NULL,
    data_type TEXT NOT NULL,        -- MARKET_QUOTE, NEWS_EVENT
    item_key TEXT NOT NULL,         -- symbol or url
    status TEXT NOT NULL,           -- ACCEPTED, REJECTED, DUPLICATE
    reason TEXT NOT NULL,
    checked_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_audit_time ON ingestion_audit(checked_at DESC);

CREATE TABLE IF NOT EXISTS supply_chain_links (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    supplier_key TEXT NOT NULL,
    supplier_name TEXT NOT NULL,
    customer_key TEXT NOT NULL,
    customer_name TEXT NOT NULL,
    component TEXT NOT NULL,        -- 供應什麼關鍵產品/服務
    criticality TEXT NOT NULL,      -- MONOPOLY, CORE, SECONDARY
    notes TEXT,
    UNIQUE(supplier_key, customer_key, component)
);
CREATE INDEX IF NOT EXISTS idx_sc_supplier ON supply_chain_links(supplier_key);
CREATE INDEX IF NOT EXISTS idx_sc_customer ON supply_chain_links(customer_key);

CREATE TABLE IF NOT EXISTS contracts (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    party_a_key TEXT NOT NULL,
    party_a_name TEXT NOT NULL,
    party_b_key TEXT NOT NULL,
    party_b_name TEXT NOT NULL,
    contract_title TEXT NOT NULL,
    contract_scope TEXT NOT NULL,
    start_year TEXT,
    end_year TEXT NOT NULL,         -- 簽到哪一年（例如 2028、2029、2047）
    estimated_value TEXT,
    verification_status TEXT NOT NULL, -- VERIFIED_PUBLIC, PROBABLE, UNVERIFIED
    source_url TEXT NOT NULL,
    notes TEXT,
    updated_at TEXT NOT NULL,
    UNIQUE(party_a_key, party_b_key, contract_title)
);
CREATE INDEX IF NOT EXISTS idx_contract_a ON contracts(party_a_key);
CREATE INDEX IF NOT EXISTS idx_contract_b ON contracts(party_b_key);
"""


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


class RadarDB:
    def __init__(self, db_path: Path | str):
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_schema()

    @contextmanager
    def connect(self) -> Iterator[sqlite3.Connection]:
        conn = sqlite3.connect(str(self.db_path))
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON;")
        try:
            yield conn
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    def _init_schema(self) -> None:
        with self.connect() as conn:
            conn.executescript(SCHEMA_SQL)

    def create_backup(self, backup_dir: Path | str, retention: int = 14) -> Path:
        bdir = Path(backup_dir)
        bdir.mkdir(parents=True, exist_ok=True)
        stamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
        target = bdir / f"radar_backup_{stamp}.db"
        with self.connect() as src_conn:
            dst_conn = sqlite3.connect(str(target))
            try:
                src_conn.backup(dst_conn)
            finally:
                dst_conn.close()

        # 清理過舊備份，保留最新 retention 份
        backups = sorted(bdir.glob("radar_backup_*.db"))
        if len(backups) > retention:
            for old in backups[: len(backups) - retention]:
                old.unlink(missing_ok=True)
        return target

    # --- Market Snapshots ---
    def insert_market_snapshot(self, row: dict[str, Any]) -> int:
        with self.connect() as conn:
            cur = conn.execute(
                """
                INSERT INTO market_snapshots
                (symbol, as_of, price, prev_close, change_pct, ma50, ma200, high_52w, drawdown_from_high_pct, source, fetched_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    row["symbol"],
                    row["as_of"],
                    row["price"],
                    row.get("prev_close"),
                    row.get("change_pct"),
                    row.get("ma50"),
                    row.get("ma200"),
                    row.get("high_52w"),
                    row.get("drawdown_from_high_pct"),
                    row["source"],
                    row.get("fetched_at", utc_now_iso()),
                ),
            )
            return int(cur.lastrowid)

    def get_latest_market_snapshots(self) -> dict[str, dict[str, Any]]:
        with self.connect() as conn:
            rows = conn.execute(
                """
                SELECT m.*
                FROM market_snapshots m
                INNER JOIN (
                    SELECT symbol, MAX(id) AS max_id
                    FROM market_snapshots
                    GROUP BY symbol
                ) latest ON m.id = latest.max_id
                ORDER BY m.symbol ASC
                """
            ).fetchall()
            return {r["symbol"]: dict(r) for r in rows}

    # --- Macro Indicators ---
    def insert_macro_indicator(
        self,
        indicator_key: str,
        name: str,
        value: float,
        unit: str,
        signal_direction: str,
        source_url: str = "",
        notes: str = "",
        recorded_at: str | None = None,
    ) -> int:
        with self.connect() as conn:
            cur = conn.execute(
                """
                INSERT INTO macro_indicators
                (indicator_key, name, value, unit, signal_direction, source_url, notes, recorded_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    indicator_key,
                    name,
                    value,
                    unit,
                    signal_direction,
                    source_url,
                    notes,
                    recorded_at or utc_now_iso(),
                ),
            )
            return int(cur.lastrowid)

    def get_latest_macro_indicators(self) -> dict[str, dict[str, Any]]:
        with self.connect() as conn:
            rows = conn.execute(
                """
                SELECT m.*
                FROM macro_indicators m
                INNER JOIN (
                    SELECT indicator_key, MAX(id) AS max_id
                    FROM macro_indicators
                    GROUP BY indicator_key
                ) latest ON m.id = latest.max_id
                ORDER BY m.indicator_key ASC
                """
            ).fetchall()
            return {r["indicator_key"]: dict(r) for r in rows}

    # --- News Events & Fact Checks ---
    def upsert_news_event(self, event: dict[str, Any]) -> tuple[int, bool]:
        """插入新聞事件；若 content_hash 已存在則回傳 (現有 id, False)。"""
        with self.connect() as conn:
            existing = conn.execute(
                "SELECT id FROM news_events WHERE content_hash = ?",
                (event["content_hash"],),
            ).fetchone()
            if existing:
                return int(existing["id"]), False
            cur = conn.execute(
                """
                INSERT INTO news_events
                (content_hash, title, summary, url, domain, source_tier, category, sentiment, entities_json, published_at, ingested_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    event["content_hash"],
                    event["title"],
                    event.get("summary", ""),
                    event["url"],
                    event["domain"],
                    event["source_tier"],
                    event["category"],
                    event["sentiment"],
                    json.dumps(event.get("entities", []), ensure_ascii=False),
                    event.get("published_at", utc_now_iso()),
                    event.get("ingested_at", utc_now_iso()),
                ),
            )
            return int(cur.lastrowid), True

    def save_fact_check(self, check: dict[str, Any]) -> None:
        with self.connect() as conn:
            conn.execute(
                """
                INSERT INTO fact_checks
                (event_id, verdict, confidence_score, independent_source_count, has_official_primary_source,
                 sensational_flags_json, conflict_event_ids_json, decision_firewall_pass, reasoning, checked_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(event_id) DO UPDATE SET
                    verdict = excluded.verdict,
                    confidence_score = excluded.confidence_score,
                    independent_source_count = excluded.independent_source_count,
                    has_official_primary_source = excluded.has_official_primary_source,
                    sensational_flags_json = excluded.sensational_flags_json,
                    conflict_event_ids_json = excluded.conflict_event_ids_json,
                    decision_firewall_pass = excluded.decision_firewall_pass,
                    reasoning = excluded.reasoning,
                    checked_at = excluded.checked_at
                """,
                (
                    check["event_id"],
                    check["verdict"],
                    check["confidence_score"],
                    check["independent_source_count"],
                    1 if check["has_official_primary_source"] else 0,
                    json.dumps(check.get("sensational_flags", []), ensure_ascii=False),
                    json.dumps(check.get("conflict_event_ids", []), ensure_ascii=False),
                    1 if check["decision_firewall_pass"] else 0,
                    check["reasoning"],
                    check.get("checked_at", utc_now_iso()),
                ),
            )

    def get_recent_events_with_checks(self, limit: int = 50) -> list[dict[str, Any]]:
        with self.connect() as conn:
            rows = conn.execute(
                """
                SELECT e.*, f.verdict, f.confidence_score, f.independent_source_count,
                       f.has_official_primary_source, f.sensational_flags_json,
                       f.conflict_event_ids_json, f.decision_firewall_pass, f.reasoning, f.checked_at
                FROM news_events e
                LEFT JOIN fact_checks f ON e.id = f.event_id
                ORDER BY e.published_at DESC, e.id DESC
                LIMIT ?
                """,
                (limit,),
            ).fetchall()
            result = []
            for r in rows:
                d = dict(r)
                d["entities"] = json.loads(d.pop("entities_json", "[]"))
                d["sensational_flags"] = json.loads(d.pop("sensational_flags_json", "[]") or "[]")
                d["conflict_event_ids"] = json.loads(d.pop("conflict_event_ids_json", "[]") or "[]")
                result.append(d)
            return result

    # --- Cycle Assessments ---
    def insert_cycle_assessment(self, item: dict[str, Any]) -> int:
        with self.connect() as conn:
            cur = conn.execute(
                """
                INSERT INTO cycle_assessments
                (assessed_at, phase, phase_label, bubble_heat_score, bottom_fishing_score,
                 suggested_equity_pct, suggested_cash_pct, action_summary, triggers_json,
                 verified_events_used, blocked_unverified_events, system_health_status)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    item.get("assessed_at", utc_now_iso()),
                    item["phase"],
                    item["phase_label"],
                    item["bubble_heat_score"],
                    item["bottom_fishing_score"],
                    item["suggested_equity_pct"],
                    item["suggested_cash_pct"],
                    item["action_summary"],
                    json.dumps(item.get("triggers", []), ensure_ascii=False),
                    item["verified_events_used"],
                    item["blocked_unverified_events"],
                    item["system_health_status"],
                ),
            )
            return int(cur.lastrowid)

    def get_latest_cycle_assessment(self) -> dict[str, Any] | None:
        with self.connect() as conn:
            row = conn.execute(
                "SELECT * FROM cycle_assessments ORDER BY id DESC LIMIT 1"
            ).fetchone()
            if not row:
                return None
            d = dict(row)
            d["triggers"] = json.loads(d.pop("triggers_json", "[]"))
            return d

    def get_cycle_history(self, limit: int = 30) -> list[dict[str, Any]]:
        with self.connect() as conn:
            rows = conn.execute(
                "SELECT * FROM cycle_assessments ORDER BY id DESC LIMIT ?",
                (limit,),
            ).fetchall()
            items = []
            for r in reversed(rows):
                d = dict(r)
                d["triggers"] = json.loads(d.pop("triggers_json", "[]"))
                items.append(d)
            return items

    # --- Fetch Logs & Self Check ---
    def log_fetch(
        self,
        source_name: str,
        source_type: str,
        success: bool,
        http_status: int | None = None,
        latency_ms: int | None = None,
        error_message: str | None = None,
    ) -> None:
        with self.connect() as conn:
            conn.execute(
                """
                INSERT INTO fetch_logs
                (source_name, source_type, success, http_status, latency_ms, error_message, checked_at)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    source_name,
                    source_type,
                    1 if success else 0,
                    http_status,
                    latency_ms,
                    error_message,
                    utc_now_iso(),
                ),
            )

    def insert_self_check_run(self, run: dict[str, Any]) -> int:
        with self.connect() as conn:
            cur = conn.execute(
                """
                INSERT INTO self_check_runs
                (run_at, overall_status, health_score, checks_json, recommendations_json)
                VALUES (?, ?, ?, ?, ?)
                """,
                (
                    run.get("run_at", utc_now_iso()),
                    run["overall_status"],
                    run["health_score"],
                    json.dumps(run["checks"], ensure_ascii=False),
                    json.dumps(run["recommendations"], ensure_ascii=False),
                ),
            )
            return int(cur.lastrowid)

    def get_latest_self_check(self) -> dict[str, Any] | None:
        with self.connect() as conn:
            row = conn.execute(
                "SELECT * FROM self_check_runs ORDER BY id DESC LIMIT 1"
            ).fetchone()
            if not row:
                return None
            d = dict(row)
            d["checks"] = json.loads(d.pop("checks_json", "[]"))
            d["recommendations"] = json.loads(d.pop("recommendations_json", "[]"))
            return d

    # --- Thesis Journal ---
    def add_journal_entry(self, entry_type: str, title: str, content: str, entry_date: str | None = None) -> int:
        with self.connect() as conn:
            now = utc_now_iso()
            cur = conn.execute(
                """
                INSERT INTO thesis_journal (entry_date, entry_type, title, content, created_at)
                VALUES (?, ?, ?, ?, ?)
                """,
                (entry_date or now[:10], entry_type, title, content, now),
            )
            return int(cur.lastrowid)

    def get_journal_entries(self, limit: int = 30) -> list[dict[str, Any]]:
        with self.connect() as conn:
            rows = conn.execute(
                "SELECT * FROM thesis_journal ORDER BY entry_date DESC, id DESC LIMIT ?",
                (limit,),
            ).fetchall()
            return [dict(r) for r in rows]

    # --- CEO Decisions ---
    def insert_ceo_decision(self, item: dict[str, Any]) -> int:
        with self.connect() as conn:
            now = utc_now_iso()
            cur = conn.execute(
                """
                INSERT INTO ceo_decisions
                (ceo_key, ceo_name, company, decision_type, impact_direction, title, source_url,
                 verified_event_id, decision_date, notes, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    item["ceo_key"],
                    item["ceo_name"],
                    item["company"],
                    item["decision_type"],
                    item["impact_direction"],
                    item["title"],
                    item["source_url"],
                    item.get("verified_event_id"),
                    item.get("decision_date") or now[:10],
                    item.get("notes", ""),
                    now,
                ),
            )
            return int(cur.lastrowid)

    def get_recent_ceo_decisions(self, limit: int = 30) -> list[dict[str, Any]]:
        with self.connect() as conn:
            rows = conn.execute(
                """
                SELECT c.*, f.verdict, f.confidence_score, f.decision_firewall_pass
                FROM ceo_decisions c
                LEFT JOIN fact_checks f ON c.verified_event_id = f.event_id
                ORDER BY c.decision_date DESC, c.id DESC
                LIMIT ?
                """,
                (limit,),
            ).fetchall()
            return [dict(r) for r in rows]

    # --- Political & Policy Events ---
    def insert_political_event(self, item: dict[str, Any]) -> int:
        with self.connect() as conn:
            now = utc_now_iso()
            cur = conn.execute(
                """
                INSERT INTO political_events
                (factor_key, factor_name, policy_type, severity, impact_direction, title, source_url,
                 verified_event_id, event_date, notes, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    item["factor_key"],
                    item["factor_name"],
                    item["policy_type"],
                    int(item.get("severity", 3)),
                    item["impact_direction"],
                    item["title"],
                    item["source_url"],
                    item.get("verified_event_id"),
                    item.get("event_date") or now[:10],
                    item.get("notes", ""),
                    now,
                ),
            )
            return int(cur.lastrowid)

    def get_recent_political_events(self, limit: int = 30) -> list[dict[str, Any]]:
        with self.connect() as conn:
            rows = conn.execute(
                """
                SELECT p.*, f.verdict, f.confidence_score, f.decision_firewall_pass
                FROM political_events p
                LEFT JOIN fact_checks f ON p.verified_event_id = f.event_id
                ORDER BY p.event_date DESC, p.id DESC
                LIMIT ?
                """,
                (limit,),
            ).fetchall()
            return [dict(r) for r in rows]

    # --- Learning & Gamification Progress ---
    def complete_learning_item(self, item_type: str, item_key: str, xp: int) -> bool:
        """記錄完成的任務/百科/測驗；若首次完成回傳 True，已存在回傳 False。"""
        with self.connect() as conn:
            existing = conn.execute(
                "SELECT id FROM learning_progress WHERE item_key = ?",
                (item_key,),
            ).fetchone()
            if existing:
                return False
            conn.execute(
                """
                INSERT INTO learning_progress (item_type, item_key, xp_earned, completed_at)
                VALUES (?, ?, ?, ?)
                """,
                (item_type, item_key, int(xp), utc_now_iso()),
            )
            return True

    def get_learning_progress(self) -> list[dict[str, Any]]:
        with self.connect() as conn:
            rows = conn.execute(
                "SELECT * FROM learning_progress ORDER BY completed_at DESC"
            ).fetchall()
            return [dict(r) for r in rows]

    # --- Pre-Ingestion Audit Log ---
    def log_ingestion_audit(
        self,
        run_id: str,
        data_type: str,
        item_key: str,
        status: str,
        reason: str,
    ) -> None:
        with self.connect() as conn:
            conn.execute(
                """
                INSERT INTO ingestion_audit (run_id, data_type, item_key, status, reason, checked_at)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (run_id, data_type, item_key, status, reason, utc_now_iso()),
            )

    def get_recent_ingestion_audits(self, limit: int = 30) -> list[dict[str, Any]]:
        with self.connect() as conn:
            rows = conn.execute(
                "SELECT * FROM ingestion_audit ORDER BY id DESC LIMIT ?",
                (limit,),
            ).fetchall()
            return [dict(r) for r in rows]

    # --- Supply Chain & Contracts Knowledge Graph ---
    def upsert_supply_chain_link(self, link: dict[str, Any]) -> None:
        with self.connect() as conn:
            conn.execute(
                """
                INSERT INTO supply_chain_links
                (supplier_key, supplier_name, customer_key, customer_name, component, criticality, notes)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(supplier_key, customer_key, component) DO UPDATE SET
                    criticality = excluded.criticality,
                    notes = excluded.notes
                """,
                (
                    link["supplier_key"],
                    link["supplier_name"],
                    link["customer_key"],
                    link["customer_name"],
                    link["component"],
                    link.get("criticality", "CORE"),
                    link.get("notes", ""),
                ),
            )

    def upsert_contract(self, c: dict[str, Any]) -> None:
        with self.connect() as conn:
            conn.execute(
                """
                INSERT INTO contracts
                (party_a_key, party_a_name, party_b_key, party_b_name, contract_title, contract_scope,
                 start_year, end_year, estimated_value, verification_status, source_url, notes, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(party_a_key, party_b_key, contract_title) DO UPDATE SET
                    contract_scope = excluded.contract_scope,
                    end_year = excluded.end_year,
                    estimated_value = excluded.estimated_value,
                    verification_status = excluded.verification_status,
                    source_url = excluded.source_url,
                    notes = excluded.notes,
                    updated_at = excluded.updated_at
                """,
                (
                    c["party_a_key"],
                    c["party_a_name"],
                    c["party_b_key"],
                    c["party_b_name"],
                    c["contract_title"],
                    c["contract_scope"],
                    c.get("start_year", ""),
                    c["end_year"],
                    c.get("estimated_value", "未公開"),
                    c.get("verification_status", "VERIFIED_PUBLIC"),
                    c["source_url"],
                    c.get("notes", ""),
                    utc_now_iso(),
                ),
            )

    def get_supply_links_for_entity(self, entity_key: str) -> dict[str, list[dict[str, Any]]]:
        with self.connect() as conn:
            suppliers = [
                dict(r)
                for r in conn.execute(
                    "SELECT * FROM supply_chain_links WHERE customer_key = ? ORDER BY criticality, supplier_name",
                    (entity_key,),
                ).fetchall()
            ]
            customers = [
                dict(r)
                for r in conn.execute(
                    "SELECT * FROM supply_chain_links WHERE supplier_key = ? ORDER BY criticality, customer_name",
                    (entity_key,),
                ).fetchall()
            ]
            return {"suppliers": suppliers, "customers": customers}

    def get_contracts_for_entity(self, entity_key: str) -> list[dict[str, Any]]:
        with self.connect() as conn:
            rows = conn.execute(
                """
                SELECT * FROM contracts
                WHERE party_a_key = ? OR party_b_key = ?
                ORDER BY end_year DESC, id DESC
                """,
                (entity_key, entity_key),
            ).fetchall()
            return [dict(r) for r in rows]

    def list_all_contracts(self, limit: int = 50) -> list[dict[str, Any]]:
        with self.connect() as conn:
            rows = conn.execute(
                "SELECT * FROM contracts ORDER BY end_year DESC, id DESC LIMIT ?",
                (limit,),
            ).fetchall()
            return [dict(r) for r in rows]
