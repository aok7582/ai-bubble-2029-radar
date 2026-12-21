"""本機互動式儀表板與 REST API 伺服器（零第三方相依，使用 Python 標準函式庫）。"""

from __future__ import annotations

import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, urlparse

from radar.academy import complete_academy_action, get_academy_state
from radar.cycle_engine import CycleEngine
from radar.data_fetcher import fetch_all_sources
from radar.db import RadarDB
from radar.fact_checker import FactChecker
from radar.knowledge_graph import ENTITY_DIRECTORY, query_company_dossier, seed_knowledge_graph
from radar.qa_engine import answer_question
from radar.self_check import SelfChecker


DASHBOARD_HTML_PATH = Path(__file__).resolve().parent / "dashboard.html"

MACRO_META = {
    "hyperscaler_capex_to_fcf": ("四大雲端巨頭 AI 資本開支佔自由現金流比 (Capex/FCF)", "ratio", "BUBBLE_HEAT"),
    "neocloud_debt_stress_index": ("Neocloud（如 CoreWeave/Nebius）算力債槓桿風險指數", "0-100", "BUBBLE_HEAT"),
    "token_cost_yoy_drop_pct": ("主流大模型推理 Token 成本年降幅", "%", "BOTTOM_READY"),
    "political_policy_shock_index": ("政治與政策衝擊指數（川普關稅／晶片出口管制／聯準會干預）", "0-100", "BUBBLE_HEAT"),
    "korea_hbm_and_retail_heat_index": ("韓國 HBM 擴產與西學螞蟻美股槓桿狂熱指數", "0-100", "BUBBLE_HEAT"),
    "ai_algo_herding_index": ("美國機構 AI 量化同質化與羊群共振指數", "0-100", "BUBBLE_HEAT"),
}


def make_handler(db: RadarDB, config: dict[str, Any]):
    checker = FactChecker(db, config)
    engine = CycleEngine(db, config)
    self_checker = SelfChecker(db, config)

    class RadarHandler(BaseHTTPRequestHandler):
        def _send_json(self, payload: Any, status: int = 200) -> None:
            raw = json.dumps(payload, ensure_ascii=False).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(raw)))
            self.end_headers()
            self.wfile.write(raw)

        def _read_json(self) -> dict[str, Any]:
            length = int(self.headers.get("Content-Length", "0"))
            raw = self.rfile.read(length) if length > 0 else b"{}"
            return json.loads(raw.decode("utf-8"))

        def log_message(self, format: str, *args: Any) -> None:
            # 保持終端輸出簡潔
            return

        def do_GET(self) -> None:
            parsed = urlparse(self.path)
            path = parsed.path

            if path in ("/", "/index.html"):
                html = DASHBOARD_HTML_PATH.read_bytes()
                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Content-Length", str(len(html)))
                self.end_headers()
                self.wfile.write(html)
                return

            if path == "/api/company":
                seed_knowledge_graph(db)
                qs = parse_qs(parsed.query)
                q = (qs.get("q") or [""])[0]
                self._send_json(query_company_dossier(db, q))
                return

            if path == "/api/overview":
                seed_knowledge_graph(db)
                payload = {
                    "assessment": db.get_latest_cycle_assessment(),
                    "self_check": db.get_latest_self_check(),
                    "market": db.get_latest_market_snapshots(),
                    "macros": db.get_latest_macro_indicators(),
                    "events": db.get_recent_events_with_checks(limit=40),
                    "ceo_decisions": db.get_recent_ceo_decisions(limit=25),
                    "political_events": db.get_recent_political_events(limit=25),
                    "ceo_profiles": config.get("ceo_profiles", []),
                    "political_factors": config.get("political_factors", []),
                    "academy": get_academy_state(db),
                    "ingestion_audits": db.get_recent_ingestion_audits(limit=25),
                    "entity_directory": list(ENTITY_DIRECTORY.values()),
                    "journal": db.get_journal_entries(limit=20),
                }
                self._send_json(payload)
                return

            self._send_json({"error": "Not found"}, status=404)

        def do_POST(self) -> None:
            try:
                if self.path == "/api/ask":
                    body = self._read_json()
                    res = answer_question(db, body.get("question", ""))
                    self._send_json(res)
                    return

                if self.path == "/api/fact-check":
                    body = self._read_json()
                    res = checker.ingest_and_verify(
                        title=body["title"],
                        url=body["url"],
                        summary=body.get("summary", ""),
                        category_hint=body.get("category"),
                        sentiment_hint=body.get("sentiment"),
                    )
                    self._send_json(res)
                    return

                if self.path == "/api/self-check":
                    res = self_checker.run_all_checks(perform_backup=True)
                    self._send_json(res)
                    return

                if self.path == "/api/run-daily":
                    fetch_summary = fetch_all_sources(db, config)
                    sc = self_checker.run_all_checks(perform_backup=True)
                    assessment = engine.run_assessment(sc["overall_status"])
                    self._send_json({"ok": True, "fetch": fetch_summary, "self_check": sc, "assessment": assessment})
                    return

                if self.path == "/api/assess":
                    res = engine.run_assessment()
                    self._send_json(res)
                    return

                if self.path == "/api/macro":
                    body = self._read_json()
                    key = body["indicator_key"]
                    name, unit, direction = MACRO_META.get(key, (key, "value", "NEUTRAL"))
                    db.insert_macro_indicator(
                        indicator_key=key,
                        name=name,
                        value=float(body["value"]),
                        unit=unit,
                        signal_direction=direction,
                        notes=body.get("notes", ""),
                    )
                    self._send_json({"ok": True})
                    return

                if self.path == "/api/ceo-decision":
                    body = self._read_json()
                    profiles = {p["ceo_key"]: p for p in config.get("ceo_profiles", [])}
                    prof = profiles.get(body["ceo_key"], {"name": body["ceo_key"], "company": "UNKNOWN"})
                    impact = body.get("impact_direction", "NEUTRAL")
                    sent_map = {
                        "BUBBLE_HEAT": "BULLISH_BUBBLE",
                        "CRASH_RISK": "CRASH_RISK",
                        "BOTTOM_SIGNAL": "BOTTOM_SIGNAL",
                        "NEUTRAL": "NEUTRAL",
                    }
                    fc = checker.ingest_and_verify(
                        title=f"[{prof['name']}] {body['title']}",
                        url=body["source_url"],
                        summary=body.get("notes", ""),
                        category_hint="CEO_DECISION",
                        sentiment_hint=sent_map.get(impact, "NEUTRAL"),
                    )
                    dec_id = db.insert_ceo_decision(
                        {
                            "ceo_key": body["ceo_key"],
                            "ceo_name": prof["name"],
                            "company": prof["company"],
                            "decision_type": body["decision_type"],
                            "impact_direction": impact,
                            "title": body["title"],
                            "source_url": body["source_url"],
                            "verified_event_id": fc["id"],
                            "notes": body.get("notes", ""),
                        }
                    )
                    self._send_json({"ok": True, "id": dec_id, "fact_check": fc})
                    return

                if self.path == "/api/political-event":
                    body = self._read_json()
                    factors = {f["factor_key"]: f for f in config.get("political_factors", [])}
                    fac = factors.get(body["factor_key"], {"name": body["factor_key"]})
                    impact = body.get("impact_direction", "CRASH_RISK")
                    sent_map = {
                        "BUBBLE_HEAT": "BULLISH_BUBBLE",
                        "CRASH_RISK": "CRASH_RISK",
                        "BOTTOM_SIGNAL": "BOTTOM_SIGNAL",
                        "NEUTRAL": "NEUTRAL",
                    }
                    fc = checker.ingest_and_verify(
                        title=f"[{fac['name']}] {body['title']}",
                        url=body["source_url"],
                        summary=body.get("notes", ""),
                        category_hint="POLITICS_POLICY",
                        sentiment_hint=sent_map.get(impact, "CRASH_RISK"),
                    )
                    ev_id = db.insert_political_event(
                        {
                            "factor_key": body["factor_key"],
                            "factor_name": fac["name"],
                            "policy_type": body["policy_type"],
                            "severity": int(body.get("severity", 3)),
                            "impact_direction": impact,
                            "title": body["title"],
                            "source_url": body["source_url"],
                            "verified_event_id": fc["id"],
                            "notes": body.get("notes", ""),
                        }
                    )
                    self._send_json({"ok": True, "id": ev_id, "fact_check": fc})
                    return

                if self.path == "/api/contract":
                    body = self._read_json()
                    fc = checker.ingest_and_verify(
                        title=f"[合約] {body['party_a_name']} × {body['party_b_name']}：{body['contract_title']} (至 {body['end_year']})",
                        url=body["source_url"],
                        summary=body.get("contract_scope", ""),
                    )
                    db.upsert_contract(
                        {
                            "party_a_key": body["party_a_key"],
                            "party_a_name": body["party_a_name"],
                            "party_b_key": body["party_b_key"],
                            "party_b_name": body["party_b_name"],
                            "contract_title": body["contract_title"],
                            "contract_scope": body["contract_scope"],
                            "start_year": body.get("start_year", ""),
                            "end_year": body["end_year"],
                            "estimated_value": body.get("estimated_value", "未公開"),
                            "verification_status": fc["verdict"],
                            "source_url": body["source_url"],
                            "notes": body.get("notes", ""),
                        }
                    )
                    self._send_json({"ok": True, "fact_check": fc})
                    return

                if self.path == "/api/academy/complete":
                    body = self._read_json()
                    res = complete_academy_action(
                        db=db,
                        item_type=body["item_type"],
                        item_key=body["item_key"],
                        selected_index=body.get("selected_index"),
                    )
                    self._send_json(res)
                    return

                if self.path == "/api/journal":
                    body = self._read_json()
                    db.add_journal_entry(
                        entry_type=body.get("entry_type", "MILESTONE"),
                        title=body["title"],
                        content=body["content"],
                    )
                    self._send_json({"ok": True})
                    return

                self._send_json({"error": "Not found"}, status=404)
            except Exception as exc:
                self._send_json({"error": str(exc)}, status=400)

    return RadarHandler


class ReusableThreadingHTTPServer(ThreadingHTTPServer):
    allow_reuse_address = True


def run_server(db: RadarDB, config: dict[str, Any], host: str = "127.0.0.1", port: int = 8789) -> None:
    server = ReusableThreadingHTTPServer((host, port), make_handler(db, config))
    print(f"🚀 AI Bubble 2029 Radar 儀表板已啟動：http://{host}:{port}")
    print("按 Ctrl+C 停止伺服器。")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\n已停止儀表板伺服器。")
    finally:
        server.server_close()
