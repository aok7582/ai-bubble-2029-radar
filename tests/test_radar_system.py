"""AI Bubble 2029 Radar 全面自動化測試套件。"""

from __future__ import annotations

import io
import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from radar.config import load_config  # noqa: E402
from radar.cycle_engine import CycleEngine, evaluate_cycle_from_inputs  # noqa: E402
from radar.data_fetcher import seed_baseline_data  # noqa: E402
from radar.db import RadarDB, utc_now_iso  # noqa: E402
from radar.fact_checker import FactChecker  # noqa: E402
from radar.ingestion_gate import PreIngestionGate  # noqa: E402
from radar.knowledge_graph import query_company_dossier, seed_knowledge_graph  # noqa: E402
from radar.self_check import SelfChecker  # noqa: E402
from radar.web_server import make_handler  # noqa: E402


class TestRadarSystem(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.db_path = Path(self.tmp.name) / "test_radar.db"
        self.backup_dir = Path(self.tmp.name) / "backups"
        self.config = load_config()
        self.db = RadarDB(self.db_path)
        self.checker = FactChecker(self.db, self.config)
        self.engine = CycleEngine(self.db, self.config)
        self.self_checker = SelfChecker(self.db, self.config, backup_dir=self.backup_dir)

    def tearDown(self) -> None:
        self.tmp.cleanup()

    # --- 1. 訊息真偽查核引擎測試 ---
    def test_fact_checker_blocks_blacklist_and_social_rumor(self) -> None:
        fake = self.checker.ingest_and_verify(
            title="震驚！內部消息曝光 Nvidia 明天崩盤 100%確定！！！",
            url="https://clickbait-finance.example/nvda-crash",
        )
        self.assertEqual(fake["verdict"], "LIKELY_FAKE")
        self.assertFalse(fake["decision_firewall_pass"])

        rumor = self.checker.ingest_and_verify(
            title="震驚！獨家爆料 CoreWeave 明天馬上歸零！！！",
            url="https://x.com/random_trader/status/12345",
        )
        self.assertEqual(rumor["verdict"], "LIKELY_FAKE")
        self.assertFalse(rumor["decision_firewall_pass"])

    def test_fact_checker_requires_cross_source_corroboration(self) -> None:
        # 單一 Tier 2 媒體無法單獨通過隔離牆
        e1 = self.checker.ingest_and_verify(
            title="CoreWeave faces rising GPU debt refinancing pressure",
            url="https://www.cnbc.com/2027/05/01/coreweave-debt.html",
            summary="Neocloud leverage and GPU loan collateral draw investor scrutiny.",
        )
        self.assertEqual(e1["verdict"], "UNVERIFIED")
        self.assertFalse(e1["decision_firewall_pass"])

        # 第二個獨立高可信來源（Reuters）報導同事件 -> 雙方交叉印證升級為 VERIFIED
        e2 = self.checker.ingest_and_verify(
            title="CoreWeave GPU debt refinancing costs surge amid Neocloud scrutiny",
            url="https://www.reuters.com/technology/coreweave-debt-refinancing-2027-05-01/",
            summary="Neocloud credit spreads widen as GPU collateral values face pressure.",
        )
        self.assertEqual(e2["verdict"], "VERIFIED")
        self.assertTrue(e2["decision_firewall_pass"])
        self.assertGreaterEqual(e2["independent_source_count"], 2)

    def test_fact_checker_official_sec_filing_passes(self) -> None:
        sec = self.checker.ingest_and_verify(
            title="Microsoft Form 10-Q reports record AI data center capital expenditure",
            url="https://www.sec.gov/Archives/edgar/data/789019/msft-10q.htm",
            summary="Capital expenditure rose sharply as cloud AI infrastructure expanded.",
        )
        self.assertEqual(sec["verdict"], "VERIFIED")
        self.assertTrue(sec["has_official_primary_source"])
        self.assertTrue(sec["decision_firewall_pass"])

    def test_fact_checker_detects_contradiction_as_disputed(self) -> None:
        self.checker.ingest_and_verify(
            title="Nvidia faces massive order cancel and oversupply crash warning",
            url="https://www.reuters.com/tech/nvda-oversupply-warning/",
            category_hint="CAPEX",
            sentiment_hint="CRASH_RISK",
        )
        e2 = self.checker.ingest_and_verify(
            title="Nvidia sees record capex demand and double capex expansion",
            url="https://www.bloomberg.com/news/nvda-record-capex/",
            category_hint="CAPEX",
            sentiment_hint="BULLISH_BUBBLE",
        )
        self.assertEqual(e2["verdict"], "DISPUTED")
        self.assertFalse(e2["decision_firewall_pass"])
        self.assertTrue(len(e2["conflict_event_ids"]) >= 1)

    # --- 2. 週期引擎與決策隔離牆測試 ---
    def test_unverified_rumors_do_not_affect_cycle_score(self) -> None:
        snaps = {"QQQ": {"price": 520, "ma200": 500, "drawdown_from_high_pct": -2.0}, "^VIX": {"price": 17.0}}
        base = evaluate_cycle_from_inputs(snaps, {}, [], self.config, "HEALTHY")
        with_fake = evaluate_cycle_from_inputs(
            snaps,
            {},
            [
                {"decision_firewall_pass": 0, "sentiment": "BULLISH_BUBBLE", "category": "VALUATION_BUBBLE"},
                {"decision_firewall_pass": 0, "sentiment": "CRASH_RISK", "category": "NEOCLOUD_DEBT"},
            ],
            self.config,
            "HEALTHY",
        )
        self.assertEqual(base["bubble_heat_score"], with_fake["bubble_heat_score"])
        self.assertEqual(base["phase"], with_fake["phase"])
        self.assertEqual(with_fake["blocked_unverified_events"], 2)

    def test_critical_health_locks_investment_advice(self) -> None:
        res = evaluate_cycle_from_inputs({}, {}, [], self.config, "CRITICAL")
        self.assertIn("系統自檢異常已鎖定建議", res["action_summary"])

    # --- 3. 自我檢測引擎測試 ---
    def test_self_checker_healthy_and_backup(self) -> None:
        seed_baseline_data(self.db, self.config)
        self.db.insert_market_snapshot(
            {
                "symbol": "QQQ",
                "as_of": utc_now_iso(),
                "price": 525.0,
                "prev_close": 520.0,
                "change_pct": 0.96,
                "ma50": 510.0,
                "ma200": 480.0,
                "high_52w": 535.0,
                "drawdown_from_high_pct": -1.87,
                "source": "test",
            }
        )
        sc = self.self_checker.run_all_checks(perform_backup=True)
        self.assertEqual(sc["overall_status"], "HEALTHY")
        self.assertEqual(sc["health_score"], 100)
        self.assertTrue(len(list(self.backup_dir.glob("radar_backup_*.db"))) == 1)

    def test_self_checker_catches_price_anomaly_and_firewall_leak(self) -> None:
        seed_baseline_data(self.db, self.config)
        # 注入異常價格（單日變動 +95%）
        self.db.insert_market_snapshot(
            {
                "symbol": "NVDA",
                "as_of": utc_now_iso(),
                "price": 300.0,
                "prev_close": 153.8,
                "change_pct": 95.0,
                "source": "bad_api",
            }
        )
        # 故意繞過正常邏輯，直接寫入一筆違規放行的 UNVERIFIED 紀錄測試審計功能
        ev_id, _ = self.db.upsert_news_event(
            {
                "content_hash": "leak_test_hash",
                "title": "Unverified leak test",
                "summary": "",
                "url": "https://x.com/leak",
                "domain": "x.com",
                "source_tier": "tier_3_social_and_unverified",
                "category": "GENERAL",
                "sentiment": "NEUTRAL",
                "entities": [],
                "published_at": utc_now_iso(),
                "ingested_at": utc_now_iso(),
            }
        )
        self.db.save_fact_check(
            {
                "event_id": ev_id,
                "verdict": "UNVERIFIED",
                "confidence_score": 15,
                "independent_source_count": 1,
                "has_official_primary_source": False,
                "sensational_flags": [],
                "conflict_event_ids": [],
                "decision_firewall_pass": True,  # 違規放行！
                "reasoning": "simulated leak",
            }
        )
        sc = self.self_checker.run_all_checks(perform_backup=False)
        self.assertEqual(sc["overall_status"], "CRITICAL")
        failed_ids = {c["id"] for c in sc["checks"] if c["status"] == "FAIL"}
        self.assertIn("market_anomalies", failed_ids)
        self.assertIn("fact_check_firewall", failed_ids)

    # --- 4. Web 儀表板與 REST API 端對端測試（記憶體內 HTTP 模擬，無需開啟網路埠） ---
    def test_web_dashboard_and_api_endpoints(self) -> None:
        seed_baseline_data(self.db, self.config)
        self.self_checker.run_all_checks(perform_backup=False)
        self.engine.run_assessment("HEALTHY")

        handler_cls = make_handler(self.db, self.config)

        class _FakeSocket:
            def __init__(self, raw_request: bytes):
                self._in = io.BytesIO(raw_request)
                self._out = io.BytesIO()

            def makefile(self, mode: str, *args, **kwargs):
                return self._in if "r" in mode else self._out

            def sendall(self, data: bytes) -> None:
                self._out.write(data)

            def response_bytes(self) -> bytes:
                return self._out.getvalue()

        def call_http(method: str, path: str, body_dict: dict | None = None) -> tuple[int, bytes]:
            body = json.dumps(body_dict).encode("utf-8") if body_dict is not None else b""
            headers = f"{method} {path} HTTP/1.1\r\nHost: 127.0.0.1\r\n"
            if body:
                headers += f"Content-Type: application/json\r\nContent-Length: {len(body)}\r\n"
            raw_req = headers.encode("utf-8") + b"\r\n" + body
            sock = _FakeSocket(raw_req)
            handler_cls(sock, ("127.0.0.1", 0), None)
            raw_resp = sock.response_bytes()
            head, _, payload = raw_resp.partition(b"\r\n\r\n")
            status_code = int(head.splitlines()[0].split()[1])
            return status_code, payload

        # 1) HTML 首頁
        status, html_bytes = call_http("GET", "/")
        self.assertEqual(status, 200)
        self.assertIn("AI Bubble 2029 Radar", html_bytes.decode("utf-8"))

        # 2) POST /api/fact-check
        status, fc_bytes = call_http(
            "POST",
            "/api/fact-check",
            {
                "title": "SEC filing confirms hyperscaler AI capex surge",
                "url": "https://www.sec.gov/Archives/edgar/data/1/test.htm",
                "summary": "Capital expenditure guidance raised.",
            },
        )
        self.assertEqual(status, 200)
        fc = json.loads(fc_bytes.decode("utf-8"))
        self.assertEqual(fc["verdict"], "VERIFIED")
        self.assertTrue(fc["decision_firewall_pass"])

        # 3) GET /api/overview
        status, ov_bytes = call_http("GET", "/api/overview")
        self.assertEqual(status, 200)
        ov = json.loads(ov_bytes.decode("utf-8"))
        self.assertIsNotNone(ov["assessment"])
        self.assertIsNotNone(ov["self_check"])
        self.assertEqual(len(ov["events"]), 1)
        self.assertGreaterEqual(len(ov["ceo_profiles"]), 10)
        self.assertGreaterEqual(len(ov["political_factors"]), 4)

        # 4) POST /api/political-event (社群謠言應被隔離，白宮官方應放行)
        status, pol_fake_bytes = call_http(
            "POST",
            "/api/political-event",
            {
                "factor_key": "TRUMP_TARIFF_CHIP_POLICY",
                "policy_type": "TARIFF",
                "severity": 5,
                "impact_direction": "CRASH_RISK",
                "title": "Rumor: 100% chip tariff tomorrow",
                "source_url": "https://truthsocial.com/@unverified/123",
            },
        )
        self.assertEqual(status, 200)
        pol_fake = json.loads(pol_fake_bytes.decode("utf-8"))
        self.assertFalse(pol_fake["fact_check"]["decision_firewall_pass"])

        status, pol_ok_bytes = call_http(
            "POST",
            "/api/political-event",
            {
                "factor_key": "TRUMP_TARIFF_CHIP_POLICY",
                "policy_type": "EXPORT_CONTROL",
                "severity": 5,
                "impact_direction": "CRASH_RISK",
                "title": "White House issues new AI chip export control order",
                "source_url": "https://www.whitehouse.gov/briefing-room/ai-chip-order/",
            },
        )
        self.assertEqual(status, 200)
        pol_ok = json.loads(pol_ok_bytes.decode("utf-8"))
        self.assertTrue(pol_ok["fact_check"]["decision_firewall_pass"])

        # 5) POST /api/ceo-decision (SEC 官方文件佐證 CEO 決策)
        status, ceo_bytes = call_http(
            "POST",
            "/api/ceo-decision",
            {
                "ceo_key": "SATYA_NADELLA",
                "decision_type": "CAPEX_CUT",
                "impact_direction": "CRASH_RISK",
                "title": "Microsoft SEC filing notes pause in new US data center leases",
                "source_url": "https://www.sec.gov/Archives/edgar/data/789019/msft-8k.htm",
            },
        )
        self.assertEqual(status, 200)
        ceo_res = json.loads(ceo_bytes.decode("utf-8"))
        self.assertTrue(ceo_res["fact_check"]["decision_firewall_pass"])

        # 6) POST /api/academy/complete (遊戲化任務、百科與情境測驗)
        status, q_bytes = call_http(
            "POST",
            "/api/academy/complete",
            {"item_type": "QUEST", "item_key": "quest_daily_self_check"},
        )
        self.assertEqual(status, 200)
        q_res = json.loads(q_bytes.decode("utf-8"))
        self.assertEqual(q_res["xp_awarded"], 20)

        # 測驗答錯不得分但有解析
        status, bad_qz = call_http(
            "POST",
            "/api/academy/complete",
            {"item_type": "QUIZ", "item_key": "quiz_ai_herding_crash", "selected_index": 0},
        )
        self.assertEqual(status, 200)
        self.assertFalse(json.loads(bad_qz.decode("utf-8"))["correct"])

        # 測驗答對得分
        status, good_qz = call_http(
            "POST",
            "/api/academy/complete",
            {"item_type": "QUIZ", "item_key": "quiz_ai_herding_crash", "selected_index": 1},
        )
        self.assertEqual(status, 200)
        good_res = json.loads(good_qz.decode("utf-8"))
        self.assertTrue(good_res["correct"])
        self.assertEqual(good_res["xp_awarded"], 40)

        # 確認 overview 回傳累積 XP = 60
        status, ov2 = call_http("GET", "/api/overview")
        self.assertEqual(status, 200)
        self.assertEqual(json.loads(ov2.decode("utf-8"))["academy"]["total_xp"], 60)

        # 7) GET /api/company?q=SK_HYNIX 查詢海力士供應鏈與合約
        status, comp_bytes = call_http("GET", "/api/company?q=SK_HYNIX")
        self.assertEqual(status, 200)
        comp = json.loads(comp_bytes.decode("utf-8"))
        self.assertTrue(comp["found"])
        self.assertGreaterEqual(len(comp["suppliers"]), 4)
        self.assertGreaterEqual(len(comp["customers"]), 4)
        self.assertGreaterEqual(len(comp["contracts"]), 2)

        # 8) POST /api/ask 全數據綜合問答測試
        status, ask_bytes = call_http(
            "POST",
            "/api/ask",
            {"question": "比較海力士跟 NVDA，還有現在適合買還是賣？"},
        )
        self.assertEqual(status, 200)
        ask_res = json.loads(ask_bytes.decode("utf-8"))
        self.assertIn("SK 海力士", ask_res["answer"])
        self.assertIn("Nvidia", ask_res["answer"])
        self.assertIn("泡沫過熱指數", ask_res["answer"])
        self.assertGreaterEqual(len(ask_res["data_sources"]), 2)

    def test_knowledge_graph_query_sk_hynix_aliases(self) -> None:
        seed_knowledge_graph(self.db)
        # 支援俗稱/同音字「海力克」「海力士」「000660.KS」
        for q in ("海力克", "海力士", "000660.KS", "SK Hynix"):
            d = query_company_dossier(self.db, q)
            self.assertTrue(d["found"], f"查詢 {q} 失敗")
            self.assertEqual(d["entity"]["key"], "SK_HYNIX")
            sup_keys = {s["supplier_key"] for s in d["suppliers"]}
            cus_keys = {c["customer_key"] for c in d["customers"]}
            self.assertIn("HANMI_SEMI", sup_keys)
            self.assertIn("TSM", sup_keys)
            self.assertIn("NVDA", cus_keys)
            self.assertTrue(any("2028" in ct["end_year"] for ct in d["contracts"]))

    def test_politics_ceo_and_rates_affect_cycle_engine(self) -> None:
        base = evaluate_cycle_from_inputs(
            snapshots={"QQQ": {"price": 520, "ma200": 500, "drawdown_from_high_pct": -2.0}, "^VIX": {"price": 17.0}},
            macros={},
            events=[],
            config=self.config,
            system_health_status="HEALTHY",
        )
        stressed = evaluate_cycle_from_inputs(
            snapshots={
                "QQQ": {"price": 520, "ma200": 500, "drawdown_from_high_pct": -2.0},
                "^VIX": {"price": 17.0},
                "^TNX": {"price": 50.5},  # 5.05% 殖利率高壓
                "HYG": {"price": 72.0, "drawdown_from_high_pct": -9.5},
            },
            macros={"political_policy_shock_index": {"value": 75.0}},
            events=[],
            config=self.config,
            system_health_status="HEALTHY",
            ceo_decisions=[{"decision_firewall_pass": 1, "impact_direction": "BUBBLE_HEAT"}],
            political_events=[{"decision_firewall_pass": 1, "impact_direction": "BUBBLE_HEAT"}],
        )
        self.assertGreater(stressed["bubble_heat_score"], base["bubble_heat_score"] + 30.0)

    def test_korea_transmission_signals_affect_cycle_engine(self) -> None:
        base = evaluate_cycle_from_inputs(
            snapshots={"QQQ": {"price": 520, "ma200": 500, "drawdown_from_high_pct": -2.0}, "^VIX": {"price": 17.0}},
            macros={},
            events=[],
            config=self.config,
            system_health_status="HEALTHY",
        )
        kr_stressed = evaluate_cycle_from_inputs(
            snapshots={
                "QQQ": {"price": 520, "ma200": 500, "drawdown_from_high_pct": -2.0},
                "^VIX": {"price": 17.0},
                "000660.KS": {"price": 300000, "ma200": 200000, "drawdown_from_high_pct": -1.0},  # +50% above 200MA
                "KRW=X": {"price": 1480.0},  # 韓元急貶外資提款警報
            },
            macros={"korea_hbm_and_retail_heat_index": {"value": 82.0}},
            events=[],
            config=self.config,
            system_health_status="HEALTHY",
        )
        self.assertGreater(kr_stressed["bubble_heat_score"], base["bubble_heat_score"] + 20.0)
        self.assertTrue(any("SK 海力士" in t for t in kr_stressed["triggers"]))
        self.assertTrue(any("美元兌韓元" in t for t in kr_stressed["triggers"]))

    def test_ai_algo_herding_and_sync_drop_trigger(self) -> None:
        res = evaluate_cycle_from_inputs(
            snapshots={
                "QQQ": {"price": 500, "ma200": 510, "change_pct": -4.5, "drawdown_from_high_pct": -10.0},
                "NVDA": {"price": 120, "ma200": 130, "change_pct": -6.2, "drawdown_from_high_pct": -15.0},
                "MSFT": {"price": 400, "ma200": 410, "change_pct": -4.1, "drawdown_from_high_pct": -10.0},
                "TSLA": {"price": 250, "ma200": 260, "change_pct": -7.0, "drawdown_from_high_pct": -20.0},
                "^VIX": {"price": 29.0},
            },
            macros={"ai_algo_herding_index": {"value": 80.0}},
            events=[],
            config=self.config,
            system_health_status="HEALTHY",
        )
        self.assertTrue(any("AI 機構量化同步踩踏" in t for t in res["triggers"]))
        self.assertTrue(any("羊群共振指數" in t for t in res["triggers"]))

    def test_pre_ingestion_gate_blocks_bad_data_before_db_write(self) -> None:
        gate = PreIngestionGate(self.db, self.config, run_id="test_run_001")

        # 1) 正常報價應通過並寫入正式表
        ok = gate.verify_and_commit_market(
            {
                "symbol": "QQQ",
                "as_of": utc_now_iso(),
                "price": 520.0,
                "prev_close": 515.0,
                "change_pct": 0.97,
                "ma50": 510.0,
                "ma200": 480.0,
                "high_52w": 530.0,
                "drawdown_from_high_pct": -1.89,
                "source": "test",
            }
        )
        self.assertTrue(ok)
        self.assertEqual(self.db.get_latest_market_snapshots()["QQQ"]["price"], 520.0)

        # 2) 負價格、異常跳空 (+95%)、異常時間戳皆必須在入庫前攔截，不得覆蓋 QQQ=520.0
        bad_neg = gate.verify_and_commit_market(
            {"symbol": "QQQ", "as_of": utc_now_iso(), "price": -10.0, "source": "bad"}
        )
        bad_jump = gate.verify_and_commit_market(
            {"symbol": "QQQ", "as_of": utc_now_iso(), "price": 1050.0, "change_pct": 95.0, "source": "bad"}
        )
        bad_time = gate.verify_and_commit_market(
            {"symbol": "NVDA", "as_of": "1999-01-01T00:00:00+00:00", "price": 150.0, "source": "bad"}
        )
        self.assertFalse(bad_neg)
        self.assertFalse(bad_jump)
        self.assertFalse(bad_time)
        # 正式庫中 QQQ 仍維持 520.0，NVDA 未被寫入
        snaps = self.db.get_latest_market_snapshots()
        self.assertEqual(snaps["QQQ"]["price"], 520.0)
        self.assertNotIn("NVDA", snaps)

        # 3) 格式破損新聞應被攔截，正常新聞應通過
        self.assertFalse(gate.verify_news_before_fact_check({"title": "短", "url": "not-a-url"}))
        self.assertTrue(gate.verify_news_before_fact_check({"title": "Valid AI market report title", "url": "https://www.reuters.com/tech/1"}))

        # 確認稽核表完整記錄所有 ACCEPTED 與 REJECTED
        audits = self.db.get_recent_ingestion_audits(limit=10)
        self.assertEqual(len(audits), 6)
        self.assertEqual(gate.stats["market_accepted"], 1)
        self.assertEqual(gate.stats["market_rejected"], 3)


if __name__ == "__main__":
    unittest.main(verbosity=2)
