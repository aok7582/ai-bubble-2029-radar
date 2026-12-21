"""全數據綜合問答引擎 (Data-Grounded Q&A Analyst)。

原則：
1. 嚴格基於資料庫中已入庫的客觀數據作答（不憑空編造數字）。
2. 自動綜合市場報價、宏觀指標、政治與 CEO 決策、美韓傳導鏈、企業供應鏈與合約年限、
   五層真偽查核結果與九大自我檢測狀態，產出結構化繁體中文回答與明確數據出處。
3. 零外部 API Key 即可 100% 離線/免費秒答。
"""

from __future__ import annotations

from typing import Any

from radar.db import RadarDB
from radar.knowledge_graph import ENTITY_DIRECTORY, query_company_dossier, seed_knowledge_graph


def _find_mentioned_entities(question: str) -> list[str]:
    q = question.lower()
    matched: list[str] = []
    for key, info in ENTITY_DIRECTORY.items():
        if key.lower() in q or info["symbol"].lower() in q:
            matched.append(key)
            continue
        for alias in info.get("aliases", []):
            if alias in q:
                matched.append(key)
                break
    return list(dict.fromkeys(matched))


def _format_market_line(symbol: str, snap: dict[str, Any] | None) -> str:
    if not snap:
        return f"• {symbol}：尚無最新報價"
    price = snap.get("price")
    chg = snap.get("change_pct")
    ma200 = snap.get("ma200")
    dd = snap.get("drawdown_from_high_pct")
    gap_str = f"{((price - ma200) / ma200) * 100:+.1f}%" if (ma200 and ma200 > 0) else "N/A"
    return f"• {symbol}：現價 {price}（日變動 {chg:+.2f}%｜距 200MA {gap_str}｜距 52 週高點 {dd:.1f}%）"


def answer_question(db: RadarDB, question: str) -> dict[str, Any]:
    """根據資料庫所有即時與歷史數據，綜合回答使用者的投資與產業問題。"""
    q = (question or "").strip()
    if not q:
        return {
            "question": q,
            "answer": "請輸入您想問的問題，例如：「現在適合買還是賣？」、「海力士的供應商與合約到幾年？」、「韓國現在有什麼風險警訊？」",
            "data_sources": [],
        }

    seed_knowledge_graph(db)
    ql = q.lower()

    assessment = db.get_latest_cycle_assessment()
    self_check = db.get_latest_self_check()
    market = db.get_latest_market_snapshots()
    macros = db.get_latest_macro_indicators()
    events = db.get_recent_events_with_checks(limit=60)
    ceo_decs = db.get_recent_ceo_decisions(limit=15)
    pol_evs = db.get_recent_political_events(limit=15)
    audits = db.get_recent_ingestion_audits(limit=30)

    sections: list[str] = []
    sources: list[str] = []

    # 系統健康防呆提醒
    if self_check and self_check.get("overall_status") == "CRITICAL":
        sections.append("⚠️【系統自檢警戒】目前自檢狀態為 CRITICAL，以下數據僅供除錯參考，建議先修復異常再做決策。")

    # 1. 偵測是否問到特定企業（如海力士、NVDA、微軟、CoreWeave、台積電等）
    mentioned = _find_mentioned_entities(q)
    if mentioned:
        sources.append("企業供應鏈與合約知識圖譜 + Yahoo Finance 即時報價")
        for ekey in mentioned[:3]:
            d = query_company_dossier(db, ekey)
            if not d.get("found"):
                continue
            ent = d["entity"]
            lines = [f"【🔎 {ent['name']} ({ent['symbol']}｜{ent['country']}) 綜合情報】"]
            lines.append(f"定位：{ent['role']}")
            lines.append(_format_market_line(ent["symbol"], d.get("market_snapshot")))
            if d["suppliers"]:
                sup_txt = "；".join(f"{s['supplier_name']}({s['component']})" for s in d["suppliers"][:5])
                lines.append(f"⬆️ 上游供應商：{sup_txt}")
            if d["customers"]:
                cus_txt = "；".join(f"{c['customer_name']}({c['component']})" for c in d["customers"][:5])
                lines.append(f"⬇️ 下游客戶：{cus_txt}")
            if d["contracts"]:
                lines.append("📜 已知重大合約與效期：")
                for ct in d["contracts"][:4]:
                    lines.append(
                        f"  - [{ct.get('start_year','?')} → {ct['end_year']}] {ct['party_a_name']} × {ct['party_b_name']}：{ct['contract_title']}（規模：{ct['estimated_value']}｜{ct['verification_status']}）"
                    )
            if d["related_events"]:
                lines.append(f"📰 近期收錄相關新聞（共 {len(d['related_events'])} 則，顯示最新 2 則）：")
                for ev in d["related_events"][:2]:
                    lines.append(f"  - [{ev.get('verdict')}] {ev['title']} ({ev['domain']})")
            sections.append("\n".join(lines))

    # 2. 偵測是否詢問「現在該買/賣/逃頂/抄底/階段/泡沫到哪了」
    if any(k in ql for k in ("買", "賣", "抄底", "逃頂", "泡沫", "階段", "倉位", "怎麼做", "建議", "現在", "現況", "buy", "sell", "bubble", "phase")):
        sources.append("四階段週期評估引擎")
        if assessment:
            lines = [
                f"【📊 目前 2029 週期定位：{assessment['phase_label']}】",
                f"• 泡沫過熱指數：{assessment['bubble_heat_score']} / 100（≥68 警戒減碼、≥82 極端逃頂）",
                f"• 黃金抄底指數：{assessment['bottom_fishing_score']} / 100（≥65 且深跌＋恐慌回落啟動抄底）",
                f"• 建議配置：風險資產 {assessment['suggested_equity_pct']}｜現金防禦 {assessment['suggested_cash_pct']}",
                f"• 行動建議：{assessment['action_summary']}",
                "• 關鍵客觀依據：" + "；".join(assessment.get("triggers", [])[:4]),
            ]
            sections.append("\n".join(lines))

    # 3. 偵測是否詢問「韓國 / HBM / 韓元 / 西學螞蟻」
    if any(k in ql for k in ("韓", "korea", "krw", "hbm", "西學螞蟻", "變壓器")):
        sources.append("美韓供應鏈與外資流動性監控組")
        kr_syms = ["000660.KS", "005930.KS", "042700.KS", "267260.KS", "EWY", "KRW=X"]
        lines = ["【🇰🇷 美韓傳導與韓國市場即時判讀】"]
        for sym in kr_syms:
            lines.append(_format_market_line(sym, market.get(sym)))
        kr_m = macros.get("korea_hbm_and_retail_heat_index")
        if kr_m:
            lines.append(f"• 韓國 HBM 與西學螞蟻狂熱指數：{kr_m['value']}/100（≥75 為全球散戶頂部警訊）")
        krw = market.get("KRW=X")
        if krw and krw.get("price"):
            status = "⚠️ 已貶破 1450 外資提款機警戒線" if krw["price"] >= 1450 else "✅ 尚在 1450 防線內"
            lines.append(f"• 韓元流動性判定：{krw['price']}（{status}）")
        sections.append("\n".join(lines))

    # 4. 偵測是否詢問「風險 / 利率 / 債 / 踩踏 / AI 交易 / 政治 / 川普 / CEO」
    if any(k in ql for k in ("風險", "危險", "利率", "債", "vix", "踩踏", "羊群", "政治", "川普", "trump", "ceo", "關稅", "risk")):
        sources.append("利率/信用/AI 羊群/政治與 CEO 風險指標")
        lines = ["【⚠️ 當前核心風險雷達總覽】"]
        for sym in ("QQQ", "^VIX", "^TNX", "HYG", "CRWV"):
            lines.append(_format_market_line(sym, market.get(sym)))
        for mkey in ("hyperscaler_capex_to_fcf", "neocloud_debt_stress_index", "political_policy_shock_index", "ai_algo_herding_index"):
            m = macros.get(mkey)
            if m:
                lines.append(f"• {m['name']}：{m['value']} {m['unit']}")
        if pol_evs:
            lines.append(f"• 近期政治政策紀錄：{len(pol_evs)} 筆（最新：{pol_evs[0]['title']} [{pol_evs[0].get('verdict')}]）")
        if ceo_decs:
            lines.append(f"• 近期 CEO 決策紀錄：{len(ceo_decs)} 筆（最新：{ceo_decs[0]['ceo_name']} - {ceo_decs[0]['title']}）")
        sections.append("\n".join(lines))

    # 5. 偵測是否詢問「新聞 / 假消息 / 查核 / 系統健康 / 自檢 / 核對」
    if any(k in ql for k in ("新聞", "消息", "真假", "謠言", "健康", "自檢", "核對", "news", "fake", "health")):
        sources.append("五層真偽查核隔離牆 + 九大自檢與入庫稽核")
        verified = [e for e in events if e.get("decision_firewall_pass")]
        blocked = [e for e in events if not e.get("decision_firewall_pass")]
        lines = [
            f"【🛡️ 訊息真偽查核與系統自檢現況】",
            f"• 近期收錄新聞共 {len(events)} 則：✅ 通過隔離牆 {len(verified)} 則｜🛑 隔離觀察 {len(blocked)} 則（全量保留供學習，未證實者嚴禁影響評分）",
        ]
        if self_check:
            lines.append(f"• 系統自我檢測：{self_check['overall_status']}（{self_check['health_score']}/100，檢測時間 {self_check['run_at']}）")
        if audits:
            acc = sum(1 for a in audits if a["status"] == "ACCEPTED")
            rej = sum(1 for a in audits if a["status"] == "REJECTED")
            lines.append(f"• 近 {len(audits)} 筆入庫前核對稽核：✅ 通過 {acc} 筆｜❌ 攔截異常 {rej} 筆")
        if verified:
            lines.append("• 最新通過查核重點新聞：" + "；".join(e["title"] for e in verified[:3]))
        elif events:
            lines.append("• 最新收錄（待交叉驗證）新聞：" + "；".join(e["title"] for e in events[:3]))
        sections.append("\n".join(lines))

    # 若問題非常開放、未命中上述特定關鍵詞，給出全面綜合摘要
    if not sections:
        sources.append("全系統綜合摘要（週期 + 市場 + 自檢 + 查核）")
        lines = ["【📡 全系統綜合即時簡報】"]
        if assessment:
            lines.append(f"• 週期階段：{assessment['phase_label']}（過熱 {assessment['bubble_heat_score']}/100｜抄底 {assessment['bottom_fishing_score']}/100）")
            lines.append(f"• 建議倉位：風險資產 {assessment['suggested_equity_pct']}｜現金 {assessment['suggested_cash_pct']}")
        for sym in ("QQQ", "NVDA", "^VIX", "^TNX", "000660.KS", "KRW=X"):
            if sym in market:
                lines.append(_format_market_line(sym, market.get(sym)))
        lines.append("💡 您可以更具體問我，例如：「海力士的供應商跟合約到幾年？」、「現在最大風險是什麼？」、「韓國跟韓元現在怎麼樣？」、「現在可以抄底嗎？」")
        sections.append("\n".join(lines))

    return {
        "question": q,
        "answer": "\n\n".join(sections),
        "data_sources": list(dict.fromkeys(sources)),
        "mentioned_entities": mentioned,
    }
