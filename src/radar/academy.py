"""🎮 遊戲化投資指揮官學院 (Gamified Learning, Quests, Field Guide & Scenario Simulator)。

設計目標：
不排除任何訊息，而是把系統變成一套「邊玩邊學」的實戰教練：
1. 玩家等級、經驗值 (XP) 與進度條
2. 每日／每週／每季實戰偵察任務（明確告訴您去哪找資料、檢查什麼）
3. 10 大核心數據白話百科（這是什麼／去哪裡找／怎麼讀／代表什麼）
4. 實戰情境模擬測驗（模擬 2027-2029 真實市場陷阱，練出獨立判斷力）
"""

from __future__ import annotations

from typing import Any

from radar.db import RadarDB


LEVELS = [
    (0, "Lv.1 市場學徒", "剛踏入 2029 週期追蹤，先學會分辨真假消息與看懂基礎指標。"),
    (100, "Lv.2 訊號偵察兵", "已掌握基本資料來源，開始建立每日/每週巡檢紀律。"),
    (250, "Lv.3 產業鏈分析師", "能串聯美國大廠 Capex、台韓供應鏈與政治政策。"),
    (450, "Lv.4 週期獵人", "能識破 AI 機構羊群踩踏與市場情緒陷阱，嚴守隔離牆。"),
    (700, "Lv.5 2029 泡沫總指揮官", "具備完整獨立判斷力，能冷靜執行「佈局→逃頂→抄底」全週期計畫。"),
]

GUIDED_QUESTS: list[dict[str, Any]] = [
    {
        "key": "quest_daily_self_check",
        "cadence": "每日任務",
        "title": "確認系統自檢燈號與雙核心指數",
        "where": "本儀表板頂部「系統自檢燈號」與「泡沫過熱／黃金抄底指數」",
        "url": "",
        "how": "檢查健康狀態是否為 HEALTHY/DEGRADED（非 CRITICAL），並看今日是否出現新觸發依據。",
        "xp": 20,
    },
    {
        "key": "quest_verify_one_rumor",
        "cadence": "每日任務",
        "title": "親手查核一則網路消息或 YouTube 觀點",
        "where": "本頁「訊息真偽查核台」＋ Reuters / SEC EDGAR",
        "url": "https://www.reuters.com/technology/",
        "how": "把今天看到最聳動的 AI 新聞貼進查核台，觀察它為何被放行或被隔離，訓練抗雜訊直覺。",
        "xp": 30,
    },
    {
        "key": "quest_weekly_korea_10day",
        "cadence": "每 10 天任務",
        "title": "追蹤韓國海關「每 10 天半導體出口快報」",
        "where": "韓國關稅廳 / 路透社「South Korea exports semiconductors」",
        "url": "https://www.reuters.com/search/news?query=South+Korea+exports+semiconductors",
        "how": "每月 11 日、21 日、次月 1 日公布。若半導體出口年增率連續下滑，往往比美股財報早 1-2 個月預告算力見頂！",
        "xp": 45,
    },
    {
        "key": "quest_weekly_us_rates_krw",
        "cadence": "每週任務",
        "title": "巡檢美債 10 年殖利率、HYG 高收益債與韓元匯率",
        "where": "本頁市場監控表（^TNX、HYG、KRW=X）與 FRED 信用利差",
        "url": "https://fred.stlouisfed.org/series/BAMLH0A0HYM2",
        "how": "檢查 10Y 殖利率是否逼近 4.8%、HYG 是否破底、韓元是否貶破 1,450（外資提款機警報）。",
        "xp": 40,
    },
    {
        "key": "quest_weekly_trump_policy",
        "cadence": "每週任務",
        "title": "核對白宮／美國商務部最新關稅與晶片出口管制",
        "where": "白宮官網 / 美國商務部工業與安全局 (BIS)",
        "url": "https://www.whitehouse.gov/presidential-actions/",
        "how": "不聽社群二手轉傳，直接看白宮與 BIS 正式公告；有實質關稅或禁令才登錄到「政治政策追蹤」。",
        "xp": 45,
    },
    {
        "key": "quest_quarterly_capex_fcf",
        "cadence": "每季財報任務",
        "title": "查閱四大雲端巨頭 10-Q 財報，更新 Capex/FCF 比值",
        "where": "美國證監會 SEC EDGAR（MSFT / GOOGL / AMZN / META）",
        "url": "https://www.sec.gov/edgar/searchedgar/companysearch",
        "how": "打開最新 10-Q 現金流量表：找到 Capital Expenditures ÷ Free Cash Flow。若超過 0.85 代表現金流嚴重透支！",
        "xp": 70,
    },
    {
        "key": "quest_quarterly_ceo_form4",
        "cadence": "每季任務",
        "title": "檢查 10 大 AI CEO 的真實動作（言行一致度）",
        "where": "SEC Form 4（高管內部人交易申報）與財報電話會議逐字稿",
        "url": "https://www.sec.gov/edgar/searchedgar/companysearch",
        "how": "比對 CEO 嘴上喊多與實際動作：有沒有大規模賣股？有沒有偷偷取消資料中心租約？記錄進 CEO 追蹤區。",
        "xp": 60,
    },
    {
        "key": "quest_anti_thesis_journal",
        "cadence": "每月思考任務",
        "title": "寫下一筆「反證思考」（防止確認偏誤）",
        "where": "本頁底部「論點追蹤與反證日誌」選擇 `COUNTER_EVIDENCE`",
        "url": "",
        "how": "強迫自己寫出 1 個「為什麼 2029 可能不會崩盤」或「泡沫可能提前在 2027 破裂」的客觀證據。",
        "xp": 50,
    },
]

DATA_FIELD_GUIDE: list[dict[str, Any]] = [
    {
        "key": "guide_qqq_ma200",
        "title": "1. QQQ 200 日均線乖離率與 52 週回撤",
        "category": "市場量化",
        "what": "衡量納斯達克 100 科技股目前比過去一年平均成本「貴了多少」，以及從最高點跌了多少。",
        "where": "系統自動抓取 Yahoo Finance；您也可在 TradingView 打開 QQQ 加上 SMA(200) 線查看。",
        "url": "https://finance.yahoo.com/quote/QQQ/",
        "how_to_read": "🟢 0%～+12%（健康多頭）｜🟡 +12%～+22%（加速升溫）｜🔴 ≥ +22%（嚴重過熱，啟動分批減碼）｜💎 回撤 ≤ -22%～-35%（進入泡沫破裂／出清區）",
        "why_it_matters": "歷史上任何大泡沫頂部，價格都會遠遠脫離 200 日均線（地心引力）；而泡沫出清時回撤通常超過 25%–40%。",
        "xp": 25,
    },
    {
        "key": "guide_vix_algo_herding",
        "title": "2. VIX 恐慌指數 ＋ 美國機構 AI 羊群踩踏共振",
        "category": "機構微結構",
        "what": "VIX 反映市場對未來 30 天波動的恐慌程度；AI 羊群共振則衡量華爾街量化/AI 模型是否過度同質化擁擠。",
        "where": "系統自動抓取 ^VIX；同步觀察本頁科技股是否「同日齊跌逾 4%」，以及 CBOE 官網。",
        "url": "https://www.cboe.com/tradable_products/vix/",
        "how_to_read": "🔴 VIX ≤ 13.5（極度自滿，AI 量化自動加槓桿吹泡泡）｜⚠️ VIX ≥ 32 或多股同日暴跌 >4%（AI 演算法同步止損踩踏，嚴禁接飛刀！）｜💎 大跌後 VIX 回落至 18–28（踩踏結束，適合分批抄底）",
        "why_it_matters": "美國機構高度使用相似的 AI/量化風控，上漲時同步推高、下跌時毫秒級同步止損。懂這點才能「在平靜時提前賣，在恐慌退潮後再買」。",
        "xp": 30,
    },
    {
        "key": "guide_capex_fcf",
        "title": "3. 科技巨頭 AI 資本開支佔自由現金流比 (Capex / FCF)",
        "category": "產業底層",
        "what": "衡量微軟、谷歌、亞馬遜、Meta 賺進來的真金白銀，有多少比例全部砸去買 GPU 與蓋資料中心。",
        "where": "每季財報後到 SEC EDGAR 搜尋 MSFT/GOOGL/AMZN/META 的 10-Q 現金流量表。",
        "url": "https://www.sec.gov/edgar/searchedgar/companysearch",
        "how_to_read": "🟢 < 0.65（健康擴張）｜🟡 0.65～0.85（軍備競賽白熱化）｜🔴 ≥ 0.85（現金流吃緊，若 AI 營收跟不上折舊，股價必殺估值）",
        "why_it_matters": "這是王煜全「2029 泡沫」最底層的財務邏輯：算力基建是重資產折舊，一旦變現跟不上，巨頭被迫砍單就是泡沫破裂點。",
        "xp": 35,
    },
    {
        "key": "guide_neocloud_hyg",
        "title": "4. Neocloud 算力債（CoreWeave/Nebius）與 HYG 高收益債",
        "category": "信用與次貸風險",
        "what": "追蹤靠借高息短債買 GPU 再出租的新興算力雲（AI 界次貸）與美國垃圾債市場健康度。",
        "where": "本頁自動監控 CRWV、NBIS、SMCI、HYG；搭配 FRED 美國高收益債利差圖表。",
        "url": "https://fred.stlouisfed.org/series/BAMLH0A0HYM2",
        "how_to_read": "🟢 HYG 穩定、無債務違約｜🔴 HYG 距高點跌逾 8% 或 Neocloud 傳出高息再融資困難/違約（泡沫即將引爆的導火線！）",
        "why_it_matters": "泡沫不會因為「貴」就馬上破，通常是因為「高槓桿資金鏈斷裂」才破。Neocloud 就是最脆弱的那一環。",
        "xp": 35,
    },
    {
        "key": "guide_korea_hbm_krw",
        "title": "5. 韓國傳導鏈（SK 海力士 HBM、輸美變壓器、韓元、西學螞蟻）",
        "category": "美韓先行指標",
        "what": "韓國掌握全球 90%+ HBM 記憶體與美國資料中心變壓器，同時韓股是外資提款機、韓國散戶是全球槓桿情緒極端代表。",
        "where": "本頁自動追蹤 000660.KS、005930.KS、267260.KS、KRW=X；每 10 天看韓國海關半導體出口快報。",
        "url": "https://finance.yahoo.com/quote/000660.KS/",
        "how_to_read": "🔴 SK 海力士高於 200MA > +35% ＋ 西學螞蟻瘋買美股槓桿 ETF（頂部狂熱）｜⚠️ 美元兌韓元貶破 1,450（外資撤退警訊）｜💎 韓國 HBM 鏈大跌逾 40%（強週期洗盤）",
        "why_it_matters": "透過觀察美國大廠下單給韓國的真實拉貨力道，能比美股軟體財報早 1–2 個月嗅到算力需求見頂或復甦。",
        "xp": 35,
    },
    {
        "key": "guide_token_cost",
        "title": "6. 主流大模型推理 Token 成本年降幅（黃金抄底開關）",
        "category": "抄底核心",
        "what": "衡量每百萬 Token 的 AI 推理價格一年內掉了多少百分比。",
        "where": "追蹤 OpenAI / Anthropic / Google Gemini 官方 API 定價頁與 Artificial Analysis 排行榜。",
        "url": "https://artificialanalysis.ai/",
        "how_to_read": "🟡 年降 35%～60%（算力逐步普及）｜💎 年降 ≥ 60% 且伴隨市場深跌（代表算力已白菜價，應用層 Agent 準備迎來暴利十年！）",
        "why_it_matters": "就像 2000 年後廉價光纖催生了 Google 與 Facebook，泡沫後廉價算力將讓真正具備「入口＋服務閉環」的巨頭進入黃金抄底期。",
        "xp": 30,
    },
    {
        "key": "guide_politics_ceo",
        "title": "7. 政治政策衝擊（川普關稅/聯準會）與 10 大 CEO 決策",
        "category": "催化與黑天鵝",
        "what": "追蹤白宮關稅、對中晶片出口管制、聯準會利率干預，以及黃仁勳、Nadella、Zuckerberg、Altman 等人的真實動作。",
        "where": "白宮官網、商務部 BIS、SEC Form 4 高管交易申報、Reuters / Bloomberg。",
        "url": "https://www.whitehouse.gov/presidential-actions/",
        "how_to_read": "🛑 社群截圖一律先隔離｜✅ 只有官方公告或兩家主流通訊社確認才計分；若多位 CEO 同時出現「減持＋取消資料中心租約」，是極強逃頂訊號。",
        "why_it_matters": "政策與 CEO 資本轉向往往是刺破泡沫的「最後一根針」，看他們「做什麼」永遠比聽他們「說什麼」準確。",
        "xp": 30,
    },
]

SCENARIO_QUIZZES: list[dict[str, Any]] = [
    {
        "key": "quiz_social_rumor",
        "title": "情境一：社群瘋傳「CoreWeave 明天宣布破產」",
        "scenario": "你在 X 和 YouTube 看到 5 位財經網紅同時發片，標題寫著「震驚！內部消息曝光 CoreWeave 資金鏈斷裂，明天美股崩盤！」，但你查了 Reuters、Bloomberg 和 SEC EDGAR 都沒有任何公告。你應該怎麼做？",
        "options": [
            "立刻把手上所有 NVDA 和 QQQ 全部市價賣出避險",
            "貼進本系統「訊息真偽查核台」記錄，因未達雙源主流/官方門檻而被隔離牆擋下，保持冷靜並持續觀察 HYG 與官方公告",
            "趁大家恐慌立刻全倉加槓桿抄底",
        ],
        "correct_index": 1,
        "explanation": "完全正確！社群網紅互相轉載屬於「單一未證實來源迴音室」，絕不能觸發交易。這正是我們建立 5 層真偽查核與決策隔離牆的意義。",
        "xp": 35,
    },
    {
        "key": "quiz_ai_herding_crash",
        "title": "情境二：AI 機構同步踩踏，QQQ 剛跌 24% 但 VIX 飆到 42",
        "scenario": "2029 年某週，QQQ 距高點已經回撤 -24%，NVDA、MSFT、TSLA、SK 海力士同日齊跌超過 5%，VIX 恐慌指數飆到 42。你想「既然跌這麼多了，現在一把抄底吧！」。這樣做對嗎？",
        "options": [
            "對，跌超過 20% 就是千載難逢的抄底點，直接 All-in",
            "錯！VIX ≥ 32 且多檔核心股同日齊挫，代表華爾街 AI 量化模型正在強制止損踩踏，應嚴守第三階段防守紀律，等 VIX 回落至 18-28 企穩再分批抄底",
            "馬上借錢開 3 倍槓桿買進 Neocloud 算力股",
        ],
        "correct_index": 1,
        "explanation": "漂亮！在 AI 機構交易時代，第一波止損踩踏會「無差別跌過頭」。在 VIX > 32 時接飛刀風險極高，等踩踏結束、恐慌退潮再分批買進閉環贏家才是高勝率做法。",
        "xp": 40,
    },
    {
        "key": "quiz_korea_signal",
        "title": "情境三：美國大廠嘴上喊多，但韓國傳來三個異常訊號",
        "scenario": "美股科技股仍在歷史新高附近，但你發現：(1) 韓國海關連續兩期 10 天半導體出口年增率急降；(2) SK 海力士 HBM 報價鬆動；(3) 美元兌韓元急貶突破 1,465 且外資連賣韓股。這代表什麼？",
        "options": [
            "只是韓國自己的問題，跟美國 AI 巨頭完全無關",
            "這是極強的「美韓供應鏈與外資流動性領先預警」，暗示美國大廠實際拉貨可能正在放緩、外資開始撤退，應提高警覺並檢查是否啟動左側分批減碼",
            "代表應該立刻重壓韓國 HBM 設備股",
        ],
        "correct_index": 1,
        "explanation": "精準判斷！韓國掌握 90%+ HBM 咽喉且是外資高流動性提款機，這三個訊號共振往往比美國軟體財報早 1–2 個月預告算力週期轉折。",
        "xp": 45,
    },
    {
        "key": "quiz_bottom_winners",
        "title": "情境四：泡沫破裂一年後，哪一類公司最符合「黃金抄底」標準？",
        "scenario": "假設泡沫已經深度出清（QQQ 回撤 -36%、VIX 回落至 21），而且主流大模型推理 Token 成本一年暴跌 75%。這時候你應該優先分批抄底哪一類公司？",
        "options": [
            "背負巨額高息債、快要重組的二線 Neocloud 租賃商",
            "具備「大模型 + 終端入口 + 服務閉環」且現金流雄厚的終極贏家（如 GOOGL / AAPL / MSFT / TSLA 等），因為廉價算力將直接拉高它們的應用毛利",
            "只會發 AI 概念新聞稿、沒有任何真實付費用戶的小型題材股",
        ],
        "correct_index": 1,
        "explanation": "滿分！泡沫洗掉的是高槓桿與偽需求，留下的是極便宜的算力基建。當算力變便宜，擁有入口與商業服務閉環的巨頭會迎來長達十年的黃金利潤爆發期。",
        "xp": 40,
    },
]


def get_academy_state(db: RadarDB) -> dict[str, Any]:
    progress_rows = db.get_learning_progress()
    completed_keys = {r["item_key"] for r in progress_rows}
    total_xp = sum(int(r["xp_earned"]) for r in progress_rows)

    current_level = LEVELS[0]
    next_level_xp = LEVELS[1][0]
    for idx, lvl in enumerate(LEVELS):
        if total_xp >= lvl[0]:
            current_level = lvl
            next_level_xp = LEVELS[idx + 1][0] if idx + 1 < len(LEVELS) else lvl[0]

    quests = [{**q, "completed": q["key"] in completed_keys} for q in GUIDED_QUESTS]
    guides = [{**g, "completed": g["key"] in completed_keys} for g in DATA_FIELD_GUIDE]
    quizzes = [{**qz, "completed": qz["key"] in completed_keys} for qz in SCENARIO_QUIZZES]

    return {
        "total_xp": total_xp,
        "level_name": current_level[1],
        "level_desc": current_level[2],
        "current_level_min_xp": current_level[0],
        "next_level_xp": next_level_xp,
        "completed_count": len(completed_keys),
        "total_items": len(GUIDED_QUESTS) + len(DATA_FIELD_GUIDE) + len(SCENARIO_QUIZZES),
        "quests": quests,
        "guides": guides,
        "quizzes": quizzes,
    }


def complete_academy_action(db: RadarDB, item_type: str, item_key: str, selected_index: int | None = None) -> dict[str, Any]:
    """完成任務、學會某項數據百科，或回答實戰情境測驗。"""
    if item_type == "QUEST":
        item = next((q for q in GUIDED_QUESTS if q["key"] == item_key), None)
        if not item:
            raise ValueError(f"找不到任務：{item_key}")
        first = db.complete_learning_item("QUEST", item_key, item["xp"])
        return {
            "ok": True,
            "first_time": first,
            "xp_awarded": item["xp"] if first else 0,
            "message": f"🎉 任務完成！獲得 +{item['xp']} XP" if first else "此任務已完成過，繼續保持巡檢紀律！",
        }

    if item_type == "GUIDE":
        item = next((g for g in DATA_FIELD_GUIDE if g["key"] == item_key), None)
        if not item:
            raise ValueError(f"找不到數據百科：{item_key}")
        first = db.complete_learning_item("GUIDE", item_key, item["xp"])
        return {
            "ok": True,
            "first_time": first,
            "xp_awarded": item["xp"] if first else 0,
            "message": f"📘 已解鎖指標知識！獲得 +{item['xp']} XP" if first else "此指標百科已掌握！",
        }

    if item_type == "QUIZ":
        item = next((q for q in SCENARIO_QUIZZES if q["key"] == item_key), None)
        if not item:
            raise ValueError(f"找不到測驗：{item_key}")
        is_correct = selected_index == item["correct_index"]
        if is_correct:
            first = db.complete_learning_item("QUIZ", item_key, item["xp"])
            return {
                "ok": True,
                "correct": True,
                "first_time": first,
                "xp_awarded": item["xp"] if first else 0,
                "explanation": item["explanation"],
                "message": f"🏆 判斷正確！獲得 +{item['xp']} XP" if first else "🏆 判斷正確！（此題 XP 已領取過）",
            }
        return {
            "ok": True,
            "correct": False,
            "first_time": False,
            "xp_awarded": 0,
            "explanation": item["explanation"],
            "message": "⚠️ 這個操作在實戰中非常危險！請看下方教練解析再試一次。",
        }

    raise ValueError(f"不支援的學習項目類型：{item_type}")
