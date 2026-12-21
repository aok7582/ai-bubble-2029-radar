"""AI Bubble 2029 Radar 命令列主程式。"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from radar.config import DEFAULT_CONFIG_PATH, DEFAULT_DB_PATH, load_config
from radar.cycle_engine import CycleEngine
from radar.data_fetcher import fetch_all_sources, seed_baseline_data
from radar.db import RadarDB
from radar.fact_checker import FactChecker
from radar.knowledge_graph import query_company_dossier, seed_knowledge_graph
from radar.qa_engine import answer_question
from radar.self_check import SelfChecker
from radar.static_exporter import export_static_site
from radar.web_server import run_server


def _print_assessment(a: dict) -> None:
    print("\n================ 2029 AI 泡沫週期評估報告 ================")
    print(f"評估時間：{a['assessed_at']}｜系統自檢：{a['system_health_status']}")
    print(f"目前階段：{a['phase_label']}")
    print(f"🔥 泡沫過熱指數：{a['bubble_heat_score']} / 100")
    print(f"💎 黃金抄底指數：{a['bottom_fishing_score']} / 100")
    print(f"📈 建議風險資產：{a['suggested_equity_pct']}｜💵 建議現金防禦：{a['suggested_cash_pct']}")
    print(f"🛡️ 已採用已證實事件：{a['verified_events_used']} 則｜已隔離未證實事件：{a['blocked_unverified_events']} 則")
    print(f"行動建議：{a['action_summary']}")
    print("客觀依據：")
    for t in a["triggers"]:
        print(f"  - {t}")
    print("==========================================================\n")


def _print_self_check(sc: dict) -> None:
    print("\n================ 系統自我檢測報告 ================")
    print(f"檢測時間：{sc['run_at']}｜總狀態：{sc['overall_status']} ({sc['health_score']}/100)")
    for c in sc["checks"]:
        icon = {"PASS": "✅", "WARN": "⚠️", "FAIL": "❌"}.get(c["status"], "•")
        print(f"  {icon} [{c['status']}] {c['name']}：{c['detail']}")
    print("建議處置：")
    for r in sc["recommendations"]:
        print(f"  - {r}")
    print("==================================================\n")


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="radar",
        description="AI Bubble 2029 Radar：長週期泡沫預警、5 層訊息真偽查核與系統自我檢測工具",
    )
    p.add_argument("--config", default=str(DEFAULT_CONFIG_PATH), help="設定檔路徑")
    p.add_argument("--db", default=str(DEFAULT_DB_PATH), help="SQLite 資料庫路徑")

    sub = p.add_subparsers(dest="command", required=True)
    sub.add_parser("init", help="初始化資料庫、基準產業指標與初始自檢/評估")
    sub.add_parser("fetch", help="抓取最新市場報價與 RSS 新聞（自動經 5 層真偽查核）")

    p_verify = sub.add_parser("verify", help="手動提交一則訊息執行 5 層真偽查核")
    p_verify.add_argument("--title", required=True, help="訊息標題")
    p_verify.add_argument("--url", required=True, help="來源網址")
    p_verify.add_argument("--summary", default="", help="摘要內容")

    sub.add_parser("assess", help="執行週期階段與雙核心指數評估")
    sub.add_parser("self-check", help="執行 8 大自我檢測與資料庫滾動備份")
    sub.add_parser("run-daily", help="一鍵執行每日巡檢（抓取 → 真偽查核 → 自我檢測 → 週期評估）")

    p_serve = sub.add_parser("serve", help="啟動本機視覺化監控儀表板")
    p_serve.add_argument("--host", default="127.0.0.1")
    p_serve.add_argument("--port", type=int, default=8789)

    p_query = sub.add_parser("query", help="一鍵查詢任一企業的上下游供應鏈、已簽合約年限、最新報價與新聞")
    p_query.add_argument("company", help="企業名稱或代號（例：海力士、NVDA、微軟、CoreWeave、台積電）")

    p_exp = sub.add_parser("export-web", help="匯出手機響應式靜態網頁與 JSON 快照至 docs/（供 GitHub Pages 部署）")
    p_exp.add_argument("--out-dir", default=None, help="輸出目錄（預設為專案 docs/）")

    p_ask = sub.add_parser("ask", help="綜合所有數據直接提問並取得有數據出處的回答")
    p_ask.add_argument("question", help="您想問的問題（例：現在可以買嗎？海力士合約簽到幾年？）")
    return p


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    config = load_config(args.config)
    db = RadarDB(args.db)

    if args.command == "init":
        seed_baseline_data(db, config)
        sc = SelfChecker(db, config).run_all_checks(perform_backup=True)
        assessment = CycleEngine(db, config).run_assessment(sc["overall_status"])
        print("✅ 系統初始化完成！")
        _print_self_check(sc)
        _print_assessment(assessment)
        return 0

    if args.command == "fetch":
        summary = fetch_all_sources(db, config)
        print("📡 資料抓取完成：", json.dumps(summary, ensure_ascii=False))
        return 0

    if args.command == "verify":
        res = FactChecker(db, config).ingest_and_verify(
            title=args.title,
            url=args.url,
            summary=args.summary,
        )
        print("\n================ 5 層訊息真偽查核結果 ================")
        print(f"判定結果：{res['verdict']}（信心分：{res['confidence_score']}/100）")
        print(f"決策隔離牆：{'✅ 放行（可影響評分）' if res['decision_firewall_pass'] else '🛑 隔離（禁止影響評分）'}")
        print(f"來源分級：{res['domain']} ({res['source_tier']})｜獨立印證來源數：{res['independent_source_count']}")
        print(f"偵測實體：{res['entities']}｜分類：{res['category']}｜方向：{res['sentiment']}")
        print(f"查核理由：{res['reasoning']}")
        print("======================================================\n")
        return 0

    if args.command == "self-check":
        sc = SelfChecker(db, config).run_all_checks(perform_backup=True)
        _print_self_check(sc)
        return 0 if sc["overall_status"] != "CRITICAL" else 2

    if args.command == "assess":
        a = CycleEngine(db, config).run_assessment()
        _print_assessment(a)
        return 0

    if args.command == "run-daily":
        seed_baseline_data(db, config)
        summary = fetch_all_sources(db, config)
        print("📡 每日抓取摘要：", json.dumps(summary, ensure_ascii=False))
        sc = SelfChecker(db, config).run_all_checks(perform_backup=True)
        _print_self_check(sc)
        a = CycleEngine(db, config).run_assessment(sc["overall_status"])
        _print_assessment(a)
        exp = export_static_site(db, config)
        print("🌐 已同步匯出手機網頁快照：", json.dumps(exp, ensure_ascii=False))
        return 0 if sc["overall_status"] != "CRITICAL" else 2

    if args.command == "export-web":
        seed_baseline_data(db, config)
        exp = export_static_site(db, config, out_dir=args.out_dir)
        print("🌐 手機網頁快照匯出完成：", json.dumps(exp, ensure_ascii=False))
        return 0

    if args.command == "ask":
        seed_baseline_data(db, config)
        res = answer_question(db, args.question)
        print("\n" + res["answer"])
        if res["data_sources"]:
            print("\n📎 數據引用來源：" + "、".join(res["data_sources"]))
        print()
        return 0

    if args.command == "query":
        seed_knowledge_graph(db)
        d = query_company_dossier(db, args.company)
        if not d["found"]:
            print(f"❌ {d['message']}")
            return 1
        ent = d["entity"]
        print(f"\n================ 🔎 企業全情報檔案：{ent['name']} ({ent['symbol']}) ================")
        print(f"國家：{ent['country']}｜定位：{ent['role']}")
        if d["market_snapshot"]:
            m = d["market_snapshot"]
            print(f"📊 最新報價：{m['price']}｜200日均線：{m.get('ma200')}｜距52週高點：{m.get('drawdown_from_high_pct')}%")
        print("\n⬆️ 上游供應商（誰供貨給它）：")
        for s in d["suppliers"] or []:
            print(f"  - {s['supplier_name']} → 供應：{s['component']} [{s['criticality']}]（{s['notes']}）")
        if not d["suppliers"]:
            print("  （尚無紀錄）")
        print("\n⬇️ 下游客戶（誰買它的晶片/服務）：")
        for c in d["customers"] or []:
            print(f"  - {c['customer_name']} ← 採購：{c['component']} [{c['criticality']}]（{c['notes']}）")
        if not d["customers"]:
            print("  （尚無紀錄）")
        print("\n📜 已知重大合約與效期（簽到哪一年）：")
        for ct in d["contracts"] or []:
            print(f"  - [{ct['start_year']} → {ct['end_year']}] {ct['party_a_name']} × {ct['party_b_name']}｜{ct['contract_title']}")
            print(f"    規模：{ct['estimated_value']}｜核對狀態：{ct['verification_status']}")
            print(f"    內容：{ct['contract_scope']}")
        if not d["contracts"]:
            print("  （尚無合約紀錄）")
        print(f"\n📰 相關收錄新聞數：{len(d['related_events'])} 則｜👔 相關 CEO 決策數：{len(d['ceo_decisions'])} 則")
        print("=========================================================================\n")
        return 0

    if args.command == "serve":
        seed_baseline_data(db, config)
        if not db.get_latest_self_check():
            sc = SelfChecker(db, config).run_all_checks(perform_backup=True)
            CycleEngine(db, config).run_assessment(sc["overall_status"])
        run_server(db, config, host=args.host, port=args.port)
        return 0

    return 1


if __name__ == "__main__":
    raise SystemExit(main())
