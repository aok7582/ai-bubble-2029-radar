"""2029 AI 泡沫週期狀態機與雙核心評分引擎。

核心邏輯源自《2029泡沫，8個月後我更堅定了｜王欽文對話王煜全》：
- 只採信通過 FactChecker 決策隔離牆（decision_firewall_pass = 1）的已證實訊息
- 綜合量化市場數據（QQQ/NVDA/Neocloud 回撤與 200日均線乖離、VIX）+ 宏觀產業指標（Capex/FCF、Token 推理成本）+ 已驗證事件
- 計算「泡沫過熱指數 (0-100)」與「黃金抄底指數 (0-100)」
- 判定四階段狀態：
  1. PHASE_1_ACCUMULATE (佈局與乘浪期)
  2. PHASE_2_EUPHORIA (狂熱泡沫期 -> 分批減碼 / 逃頂預警)
  3. PHASE_3_CRASH (泡沫破裂與出清期 -> 防守現金為王，禁止盲目接刀)
  4. PHASE_4_BOTTOM_FISHING (黃金抄底期 -> 分批買進大模型+入口+服務閉環贏家)
"""

from __future__ import annotations

from typing import Any

from radar.db import RadarDB, utc_now_iso


def evaluate_cycle_from_inputs(
    snapshots: dict[str, dict[str, Any]],
    macros: dict[str, dict[str, Any]],
    events: list[dict[str, Any]],
    config: dict[str, Any],
    system_health_status: str = "HEALTHY",
    ceo_decisions: list[dict[str, Any]] | None = None,
    political_events: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """純函數核心推演引擎（整合市場量化 + 利率信用 + 產業宏觀 + 政治政策 + CEO 決策 + 已驗證新聞）。"""
    thresholds = config.get("cycle_thresholds", {})
    euphoria_th = float(thresholds.get("bubble_heat_euphoria", 68))
    extreme_th = float(thresholds.get("bubble_heat_extreme", 82))
    crash_dd = float(thresholds.get("crash_drawdown_pct", -22.0))
    deep_crash_dd = float(thresholds.get("deep_crash_drawdown_pct", -35.0))
    bottom_th = float(thresholds.get("bottom_fishing_ready", 65))
    qqq_ma200_th = float(thresholds.get("qqq_overheated_ma200_pct", 22.0))
    vix_complacency = float(thresholds.get("vix_complacency", 13.5))
    vix_panic = float(thresholds.get("vix_panic", 32.0))
    tnx_high = float(thresholds.get("tnx_high_rate_pressure", 4.8))
    krw_stress = float(thresholds.get("krw_stress_level", 1450.0))

    triggers: list[str] = []

    # 決策隔離牆統計（涵蓋一般新聞、CEO 決策與政治事件）
    verified_events = [e for e in events if e.get("decision_firewall_pass")]
    blocked_events = [e for e in events if not e.get("decision_firewall_pass")]
    verified_ceo = [c for c in (ceo_decisions or []) if c.get("decision_firewall_pass")]
    verified_pol = [p for p in (political_events or []) if p.get("decision_firewall_pass")]

    # --- 1. 計算泡沫過熱指數 (0 - 100) ---
    heat = 20.0  # 基準值

    qqq = snapshots.get("QQQ")
    qqq_dd = 0.0
    qqq_ma200_gap = 0.0
    if qqq and qqq.get("price"):
        qqq_dd = float(qqq.get("drawdown_from_high_pct") or 0.0)
        ma200 = qqq.get("ma200")
        if ma200 and ma200 > 0:
            qqq_ma200_gap = ((qqq["price"] - ma200) / ma200) * 100.0
            if qqq_ma200_gap >= qqq_ma200_th:
                heat += 22.0
                triggers.append(f"QQQ 高於 200 日均線 +{qqq_ma200_gap:.1f}%，價格顯著過熱")
            elif qqq_ma200_gap >= 12.0:
                heat += 12.0
                triggers.append(f"QQQ 高於 200 日均線 +{qqq_ma200_gap:.1f}%，處於強勢多頭擴張")
            elif qqq_ma200_gap < -10.0:
                heat -= 15.0

    nvda = snapshots.get("NVDA")
    if nvda and nvda.get("ma200") and nvda["ma200"] > 0:
        nvda_gap = ((nvda["price"] - nvda["ma200"]) / nvda["ma200"]) * 100.0
        if nvda_gap >= 35.0:
            heat += 14.0
            triggers.append(f"NVDA 偏離 200 日均線 +{nvda_gap:.1f}%，算力硬體估值進入狂熱區")
        elif nvda_gap >= 18.0:
            heat += 7.0
        elif nvda_gap <= -20.0:
            heat -= 10.0

    # 利率與高收益債壓力（^TNX 為美債 10 年期殖利率 x10，例如 48.0 代表 4.8%）
    tnx = snapshots.get("^TNX")
    if tnx and tnx.get("price"):
        tnx_yield = float(tnx["price"]) / 10.0 if float(tnx["price"]) > 15 else float(tnx["price"])
        if tnx_yield >= tnx_high:
            heat += 8.0
            triggers.append(f"美國 10 年期公債殖利率升至 {tnx_yield:.2f}%，高估值科技股與算力債折現壓力升溫")

    hyg = snapshots.get("HYG")
    if hyg and (hyg.get("drawdown_from_high_pct") or 0.0) <= -8.0:
        heat += 8.0
        triggers.append(f"高收益債 ETF (HYG) 回撤 {hyg['drawdown_from_high_pct']:.1f}%，企業信用市場收緊")

    # 美韓傳導指標：SK 海力士 (HBM) 過熱 + 美元兌韓元 (外資流動性提款機警報)
    hynix = snapshots.get("000660.KS")
    if hynix and hynix.get("ma200") and hynix["ma200"] > 0:
        hynix_gap = ((hynix["price"] - hynix["ma200"]) / hynix["ma200"]) * 100.0
        if hynix_gap >= 35.0:
            heat += 8.0
            triggers.append(f"韓國 SK 海力士高於 200 日均線 +{hynix_gap:.1f}%，HBM 算力記憶體擴產進入狂熱區")

    krw = snapshots.get("KRW=X")
    if krw and krw.get("price") and float(krw["price"]) >= krw_stress:
        heat += 6.0
        triggers.append(f"美元兌韓元貶破 {krw['price']:.0f}（外資提款機警報，亞洲美元流動性收緊）")

    vix = snapshots.get("^VIX")
    vix_price = float(vix["price"]) if (vix and vix.get("price")) else 18.0
    if vix_price <= vix_complacency:
        heat += 10.0
        triggers.append(f"VIX 恐慌指數低至 {vix_price:.1f}，市場過度自滿")
    elif vix_price >= vix_panic:
        heat -= 12.0

    # 宏觀指標：Hyperscaler Capex/FCF、Neocloud 槓桿壓力、政治政策衝擊指數
    capex_ratio = macros.get("hyperscaler_capex_to_fcf")
    if capex_ratio:
        val = float(capex_ratio["value"])
        if val >= 0.85:
            heat += 18.0
            triggers.append(f"科技巨頭 Capex/FCF 比值達 {val:.2f}，自由現金流嚴重承壓")
        elif val >= 0.65:
            heat += 10.0
            triggers.append(f"科技巨頭 Capex/FCF 比值升至 {val:.2f}，資本開支軍備競賽加速")

    neocloud_stress = macros.get("neocloud_debt_stress_index")
    if neocloud_stress:
        val = float(neocloud_stress["value"])
        if val >= 70:
            heat += 14.0
            triggers.append(f"Neocloud 算力債風險指數達 {val:.0f}/100，高槓桿次貸結構警報")
        elif val >= 45:
            heat += 6.0

    pol_index = macros.get("political_policy_shock_index")
    if pol_index:
        val = float(pol_index["value"])
        if val >= 70:
            heat += 10.0
            triggers.append(f"政治與關稅/出口管制風險指數達 {val:.0f}/100（高度政策不確定性）")
        elif val >= 50:
            heat += 5.0

    kr_heat = macros.get("korea_hbm_and_retail_heat_index")
    if kr_heat:
        val = float(kr_heat["value"])
        if val >= 75:
            heat += 8.0
            triggers.append(f"韓國 HBM 擴產／西學螞蟻美股槓桿狂熱指數達 {val:.0f}/100（全球散戶與週期頂部警訊）")
        elif val >= 55:
            heat += 4.0

    # 機構 AI 交易同質化與羊群踩踏共振偵測
    algo_herd = macros.get("ai_algo_herding_index")
    if algo_herd:
        val = float(algo_herd["value"])
        if val >= 75:
            heat += 8.0
            triggers.append(f"美國機構 AI 量化羊群共振指數達 {val:.0f}/100，交易極度擁擠，反轉時易引發毫秒級踩踏")
        elif val >= 60:
            heat += 4.0

    # 市場微結構同步重挫偵測：多檔核心 AI 股同日齊跌超過 4% -> AI 量化踩踏警訊
    sync_drop_syms = [
        sym for sym in ("QQQ", "NVDA", "MSFT", "GOOGL", "META", "TSLA", "000660.KS")
        if snapshots.get(sym) and (snapshots[sym].get("change_pct") or 0.0) <= -4.0
    ]
    if len(sync_drop_syms) >= 4:
        triggers.append(f"⚠️ 偵測到 AI 機構量化同步踩踏訊號（{', '.join(sync_drop_syms)} 同日齊挫逾 4%），切勿急於接飛刀")

    # 已證實的 CEO 關鍵決策（例如激進加碼 Capex、大規模減持套現、或突然砍單/取消資料中心租約）
    ceo_heat_cnt = sum(1 for c in verified_ceo if c.get("impact_direction") == "BUBBLE_HEAT")
    ceo_crash_cnt = sum(1 for c in verified_ceo if c.get("impact_direction") == "CRASH_RISK")
    ceo_bottom_cnt = sum(1 for c in verified_ceo if c.get("impact_direction") == "BOTTOM_SIGNAL")
    if ceo_heat_cnt:
        heat += min(14.0, ceo_heat_cnt * 7.0)
        triggers.append(f"偵測到 {ceo_heat_cnt} 項經證實的 CEO 泡沫過熱行為（如極端 Capex 軍備競賽／高管大規模減持）")
    if ceo_crash_cnt:
        triggers.append(f"偵測到 {ceo_crash_cnt} 項經證實的 CEO 緊縮轉向（如縮減 Capex／取消資料中心租約）")

    # 已證實的政治與川普/聯準會政策事件
    pol_heat_cnt = sum(1 for p in verified_pol if p.get("impact_direction") == "BUBBLE_HEAT")
    pol_crash_cnt = sum(1 for p in verified_pol if p.get("impact_direction") == "CRASH_RISK")
    pol_bottom_cnt = sum(1 for p in verified_pol if p.get("impact_direction") == "BOTTOM_SIGNAL")
    if pol_heat_cnt:
        heat += min(12.0, pol_heat_cnt * 6.0)
        triggers.append(f"近期有 {pol_heat_cnt} 項經證實的政治/鬆綁政策催化市場過熱（如國家級 AI 基建/去監管）")
    if pol_crash_cnt:
        triggers.append(f"近期有 {pol_crash_cnt} 項經證實的政治衝擊事件（如關稅升級／晶片禁令／聯準會衝擊）")

    # 已證實一般新聞事件對過熱度的貢獻
    bubble_events = [
        e for e in verified_events
        if e.get("sentiment") == "BULLISH_BUBBLE"
        or (e.get("category") in ("VALUATION_BUBBLE", "NEOCLOUD_DEBT", "CAPEX") and e.get("sentiment") != "BOTTOM_SIGNAL")
    ]
    if bubble_events:
        add_heat = min(18.0, len(bubble_events) * 6.0)
        heat += add_heat
        triggers.append(f"近期有 {len(bubble_events)} 則經證實的泡沫過熱/槓桿/資本開支警訊")

    bubble_heat_score = round(max(0.0, min(100.0, heat)), 1)

    # --- 2. 計算黃金抄底指數 (0 - 100) ---
    bottom = 10.0

    # 回撤幅度越深，出清越充分（但必須配合止跌與成本下降，避免半山腰接刀）
    if qqq_dd <= deep_crash_dd:
        bottom += 32.0
        triggers.append(f"QQQ 距高點已深度回撤 {qqq_dd:.1f}%，泡沫估值大幅出清")
    elif qqq_dd <= crash_dd:
        bottom += 18.0
        triggers.append(f"QQQ 距高點回撤 {qqq_dd:.1f}%，進入泡沫破裂調整區")

    # 檢視 Neocloud / 算力核心與台韓 AI 供應鏈是否已大幅洗盤
    washout_symbols = []
    for sym in ("NVDA", "CRWV", "SMCI", "NBIS", "2317.TW", "2382.TW", "000660.KS", "042700.KS"):
        snap = snapshots.get(sym)
        if snap and (snap.get("drawdown_from_high_pct") or 0.0) <= -40.0:
            washout_symbols.append(sym)
    if washout_symbols:
        bottom += 15.0
        triggers.append(f"美台韓算力/HBM/Neocloud 標的 {', '.join(washout_symbols)} 距高點重挫逾 40%，槓桿與週期加速出清")

    # Token / 推理成本大降指標（王煜全核心抄底條件：算力廉價化釋放應用毛利）
    token_cost_drop = macros.get("token_cost_yoy_drop_pct")
    if token_cost_drop and float(token_cost_drop["value"]) >= 60.0:
        bottom += 18.0
        triggers.append(f"AI 推理/Token 成本年降幅達 {token_cost_drop['value']:.0f}%，應用層商業閉環條件成熟")
    elif token_cost_drop and float(token_cost_drop["value"]) >= 35.0:
        bottom += 8.0

    # 恐慌是否見頂回落（高波動釋放後企穩）
    if qqq_dd <= crash_dd and 18.0 <= vix_price <= 28.0:
        bottom += 12.0
        triggers.append(f"深度回撤後 VIX 回落至 {vix_price:.1f}，恐慌拋售趨於尾聲")
    elif vix_price >= vix_panic:
        bottom -= 12.0
        triggers.append(f"VIX 處於極端恐慌 {vix_price:.1f}，仍在墜落期，嚴禁盲目接刀")

    # 經證實的抄底訊號（含新聞 + CEO 商業化閉環突破 + 政策救市/降息轉向）
    bottom_events = [e for e in verified_events if e.get("sentiment") == "BOTTOM_SIGNAL"]
    total_bottom_signals = len(bottom_events) + ceo_bottom_cnt + pol_bottom_cnt
    if total_bottom_signals:
        add_b = min(22.0, total_bottom_signals * 8.0)
        bottom += add_b
        triggers.append(f"近期有 {total_bottom_signals} 則經證實的算力降價／CEO 應用盈利閉環／政策寬鬆止跌訊號")

    bottom_fishing_score = round(max(0.0, min(100.0, bottom)), 1)

    # --- 3. 判定四階段週期狀態機 ---
    crash_events = [e for e in verified_events if e.get("sentiment") == "CRASH_RISK"]
    total_crash_triggers = len(crash_events) + ceo_crash_cnt + pol_crash_cnt

    if qqq_dd <= crash_dd and bottom_fishing_score >= bottom_th and vix_price < vix_panic:
        phase = "PHASE_4_BOTTOM_FISHING"
        phase_label = "第四階段：泡沫出清與黃金抄底期"
        eq_pct = "60% → 85%（分 4-6 批逢低建倉）"
        cash_pct = "15% - 40%"
        action = (
            "泡沫已大幅出清且算力成本顯著下降、恐慌趨緩。建議啟動分批抄底計畫，"
            "優先聚焦具備「大模型 + 終端入口 + 服務閉環」的終極贏家候選（如 GOOGL/AAPL/MSFT/TSLA/PLTR），"
            "避開純高槓桿算力債公司。"
        )
    elif qqq_dd <= crash_dd or (total_crash_triggers >= 2 and vix_price >= vix_panic):
        phase = "PHASE_3_CRASH"
        phase_label = "第三階段：泡沫破裂與風險出清期（防守期）"
        eq_pct = "15% - 30%（僅保留核心底倉）"
        cash_pct = "70% - 85%（現金與短債為王）"
        action = (
            "市場正處於泡沫破裂、政治政策衝擊或 CEO 集體縮減資本開支的劇烈去槓桿過程，嚴格遵守防守紀律、保留大量現金彈藥，"
            "切勿在恐慌高峰（VIX > 32）盲目接飛刀，等待抄底指數突破 65 再分批進場。"
        )
    elif bubble_heat_score >= euphoria_th:
        phase = "PHASE_2_EUPHORIA"
        if bubble_heat_score >= extreme_th:
            phase_label = "第二階段（極度警戒）：全民狂熱與逃頂減碼期"
            eq_pct = "25% - 40%（強烈建議分批止盈撤退）"
            cash_pct = "60% - 75%"
            action = (
                "泡沫過熱指數突破極端警戒線！預期嚴重透支、資本開支壓力、政治風險或 CEO 減持信號同時閃燈。"
                "建議依紀律分批賣出高估值算力硬體與高槓桿標的，大幅拉高現金/美債比例，為泡沫破裂後抄底儲備彈藥。"
            )
        else:
            phase_label = "第二階段：泡沫加速與分批減碼預警期"
            eq_pct = "45% - 60%（開始逢高分批鎖利）"
            cash_pct = "40% - 55%"
            action = (
                "市場進入狂熱升溫區，開始啟動「越漲越賣」的分批減碼機制，逐步降低純算力硬體與 Neocloud 曝險，"
                "密切留意川普關稅/出口管制與科技巨頭 CEO 資本開支是否出現鬆動。"
            )
    else:
        phase = "PHASE_1_ACCUMULATE"
        phase_label = "第一階段：應用擴散與佈局乘浪期"
        eq_pct = "65% - 80%（順勢持有與分批佈局）"
        cash_pct = "20% - 35%（保留機動現金）"
        action = (
            "目前仍處於技術落地與 Agent 擴散的乘浪階段，估值尚未達極端狂熱。"
            "可依計畫分批佈局核心 AI 基礎設施與應用領袖，同時持續追蹤 Capex/FCF、Neocloud 槓桿、政治政策與 CEO 決策，"
            "切記設定停利紀律而非死等 2029 年單一日曆。"
        )

    # Fail-Safe 安全鎖：若系統自檢為 CRITICAL，強制附加鎖定警告
    if system_health_status == "CRITICAL":
        action = "【⚠️ 系統自檢異常已鎖定建議】資料源或資料庫健康度未達安全標準，請先修復自檢項目後再參考任何倉位建議！"

    return {
        "assessed_at": utc_now_iso(),
        "phase": phase,
        "phase_label": phase_label,
        "bubble_heat_score": bubble_heat_score,
        "bottom_fishing_score": bottom_fishing_score,
        "suggested_equity_pct": eq_pct,
        "suggested_cash_pct": cash_pct,
        "action_summary": action,
        "triggers": triggers or ["各項指標目前處於中性常態區間，持續每日追蹤中。"],
        "verified_events_used": len(verified_events) + len(verified_ceo) + len(verified_pol),
        "blocked_unverified_events": len(blocked_events),
        "system_health_status": system_health_status,
    }


class CycleEngine:
    def __init__(self, db: RadarDB, config: dict[str, Any]):
        self.db = db
        self.config = config

    def run_assessment(self, system_health_status: str | None = None) -> dict[str, Any]:
        if system_health_status is None:
            latest_sc = self.db.get_latest_self_check()
            system_health_status = latest_sc["overall_status"] if latest_sc else "HEALTHY"

        snapshots = self.db.get_latest_market_snapshots()
        macros = self.db.get_latest_macro_indicators()
        events = self.db.get_recent_events_with_checks(limit=100)
        ceo_decisions = self.db.get_recent_ceo_decisions(limit=30)
        political_events = self.db.get_recent_political_events(limit=30)

        result = evaluate_cycle_from_inputs(
            snapshots=snapshots,
            macros=macros,
            events=events,
            config=self.config,
            system_health_status=system_health_status,
            ceo_decisions=ceo_decisions,
            political_events=political_events,
        )
        self.db.insert_cycle_assessment(result)
        return result
