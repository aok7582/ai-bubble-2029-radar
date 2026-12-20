"""企業全情報、供應鏈上下游與合約年限查詢引擎 (Supply Chain & Contract Knowledge Graph)。

讓使用者輸入任何中英文公司名、代號或俗稱（例如：海力士 / SK Hynix / 000660.KS / NVDA / 微軟 / CoreWeave），
一鍵調出該公司的：
1. ⬆️ 所有上游供應商（誰賣關鍵零組件/設備給它）
2. ⬇️ 所有下游客戶（誰買它的晶片/算力/電力）
3. 📜 已簽重大合約與到期年份（跟誰簽、簽什麼、簽到幾年、來源與核對狀態）
4. 📊 最新市場報價、👔 相關 CEO 決策、📰 相關新聞（含已證實與隔離學習紀錄）
"""

from __future__ import annotations

from typing import Any

from radar.db import RadarDB


ENTITY_DIRECTORY: dict[str, dict[str, Any]] = {
    "SK_HYNIX": {
        "key": "SK_HYNIX",
        "name": "SK 海力士 (SK Hynix)",
        "symbol": "000660.KS",
        "country": "韓國",
        "role": "全球 HBM 高頻寬記憶體絕對龍頭（AI GPU/ASIC 必備咽喉）",
        "aliases": ["sk hynix", "hynix", "海力士", "海力克", "sk海力士", "000660", "000660.ks", "hbm"],
    },
    "NVDA": {
        "key": "NVDA",
        "name": "Nvidia 英偉達 (輝達)",
        "symbol": "NVDA",
        "country": "美國",
        "role": "全球 AI 算力晶片與 CUDA 生態絕對霸主",
        "aliases": ["nvidia", "nvda", "英偉達", "英伟达", "輝達", "黄仁勋", "黃仁勳"],
    },
    "TSM": {
        "key": "TSM",
        "name": "TSMC 台積電",
        "symbol": "TSM",
        "country": "台灣",
        "role": "全球先進製程晶圓代工與 CoWoS 先進封裝壟斷龍頭",
        "aliases": ["tsmc", "tsm", "台積電", "台积电", "2330", "2330.tw"],
    },
    "HANMI_SEMI": {
        "key": "HANMI_SEMI",
        "name": "韓美半導體 (Hanmi Semiconductor)",
        "symbol": "042700.KS",
        "country": "韓國",
        "role": "HBM 關鍵堆疊設備 TC Bonder 龍頭供應商",
        "aliases": ["hanmi", "韓美半導體", "韩美半导体", "042700", "042700.ks", "tc bonder"],
    },
    "SAMSUNG": {
        "key": "SAMSUNG",
        "name": "三星電子 (Samsung Electronics)",
        "symbol": "005930.KS",
        "country": "韓國",
        "role": "全球記憶體與晶圓代工巨頭（HBM 擴產與價格戰關鍵變數）",
        "aliases": ["samsung", "三星", "三星電子", "005930", "005930.ks"],
    },
    "MSFT": {
        "key": "MSFT",
        "name": "Microsoft 微軟",
        "symbol": "MSFT",
        "country": "美國",
        "role": "Azure 雲端巨頭 / OpenAI 核心盟友 / 企業 Agent 閉環領袖",
        "aliases": ["microsoft", "msft", "微軟", "微软", "azure"],
    },
    "GOOGL": {
        "key": "GOOGL",
        "name": "Alphabet 谷歌 (Google)",
        "symbol": "GOOGL",
        "country": "美國",
        "role": "全棧 TPU + Gemini 大模型 + 搜尋入口 + Waymo 自動駕駛",
        "aliases": ["google", "alphabet", "googl", "谷歌", "waymo", "gemini"],
    },
    "AMZN": {
        "key": "AMZN",
        "name": "Amazon 亞馬遜",
        "symbol": "AMZN",
        "country": "美國",
        "role": "AWS 雲端霸主 + 自研 Trainium 晶片 + 全球電商物流閉環",
        "aliases": ["amazon", "amzn", "亞馬遜", "亚马逊", "aws"],
    },
    "META": {
        "key": "META",
        "name": "Meta",
        "symbol": "META",
        "country": "美國",
        "role": "開源大模型 Llama + 激進 AI 資本開支領頭羊",
        "aliases": ["meta", "facebook", "祖克柏", "扎克伯格"],
    },
    "CRWV": {
        "key": "CRWV",
        "name": "CoreWeave",
        "symbol": "CRWV",
        "country": "美國",
        "role": "Neocloud 高息 GPU 抵押貸款算力雲（泡沫次貸風險風向標）",
        "aliases": ["coreweave", "crwv", "neocloud"],
    },
    "OPENAI": {
        "key": "OPENAI",
        "name": "OpenAI",
        "symbol": "OPENAI",
        "country": "美國",
        "role": "ChatGPT / Stargate 核心大模型獨角獸",
        "aliases": ["openai", "chatgpt", "altman", "奧特曼", "stargate"],
    },
    "CEG": {
        "key": "CEG",
        "name": "Constellation Energy",
        "symbol": "CEG",
        "country": "美國",
        "role": "美國最大核能發電營運商（AI 資料中心基載電力龍頭）",
        "aliases": ["constellation", "ceg", "核電", "三哩島"],
    },
    "KOREA_POWER": {
        "key": "KOREA_POWER",
        "name": "HD 現代電氣 (HD Hyundai Electric)",
        "symbol": "267260.KS",
        "country": "韓國",
        "role": "韓國輸美超高壓變壓器龍頭（美國資料中心電網建置先行指標）",
        "aliases": ["hd hyundai", "現代電氣", "现代电气", "267260", "267260.ks", "變壓器"],
    },
    "FOXCONN": {
        "key": "FOXCONN",
        "name": "鴻海 (Foxconn)",
        "symbol": "2317.TW",
        "country": "台灣",
        "role": "Nvidia AI 伺服器機櫃最大組裝合作夥伴",
        "aliases": ["foxconn", "鴻海", "鸿海", "2317", "2317.tw"],
    },
    "ASML": {
        "key": "ASML",
        "name": "ASML 艾司摩爾",
        "symbol": "ASML",
        "country": "荷蘭",
        "role": "全球 EUV 極紫外光刻機唯一壟斷供應商",
        "aliases": ["asml", "艾司摩爾", "阿斯麦", "光刻機"],
    },
    "AVGO": {
        "key": "AVGO",
        "name": "Broadcom 博通",
        "symbol": "AVGO",
        "country": "美國",
        "role": "客製化 AI ASIC（Google TPU / Meta）與高速網路晶片龍頭",
        "aliases": ["broadcom", "avgo", "博通"],
    },
}

INITIAL_SUPPLY_LINKS: list[dict[str, str]] = [
    # --- SK 海力士 上游供應商 ---
    {"supplier_key": "HANMI_SEMI", "supplier_name": "韓美半導體 (042700.KS)", "customer_key": "SK_HYNIX", "customer_name": "SK 海力士 (000660.KS)", "component": "HBM 關鍵堆疊設備 TC Bonder", "criticality": "MONOPOLY", "notes": "HBM3E/HBM4 12層與16層堆疊核心設備，SK 海力士擴產必備"},
    {"supplier_key": "TSM", "supplier_name": "TSMC 台積電 (TSM)", "customer_key": "SK_HYNIX", "customer_name": "SK 海力士 (000660.KS)", "component": "HBM4 邏輯基底晶片 (Base Die) 代工與 CoWoS 整合", "criticality": "MONOPOLY", "notes": "進入 HBM4 世代，基底晶片改採台積電先進邏輯製程代工"},
    {"supplier_key": "ASML", "supplier_name": "ASML 艾司摩爾 (ASML)", "customer_key": "SK_HYNIX", "customer_name": "SK 海力士 (000660.KS)", "component": "EUV 極紫外光刻機（先進 DRAM 製程）", "criticality": "MONOPOLY", "notes": "1b/1c nm 先進 DRAM 與 HBM 裸晶製造必備"},
    {"supplier_key": "ADVANTEST", "supplier_name": "Advantest 愛德萬 (6857.T)", "customer_key": "SK_HYNIX", "customer_name": "SK 海力士 (000660.KS)", "component": "HBM 高速記憶體測試機台", "criticality": "CORE", "notes": "HBM 堆疊良率檢測關鍵設備"},
    {"supplier_key": "TEL", "supplier_name": "Tokyo Electron 東京威力科創 (8035.T)", "customer_key": "SK_HYNIX", "customer_name": "SK 海力士 (000660.KS)", "component": "蝕刻與沉積設備", "criticality": "CORE", "notes": "TSV 矽穿孔與晶圓製程核心設備"},
    # --- SK 海力士 下游客戶（誰買 SK 海力士晶片） ---
    {"supplier_key": "SK_HYNIX", "supplier_name": "SK 海力士 (000660.KS)", "customer_key": "NVDA", "customer_name": "Nvidia 英偉達 (NVDA)", "component": "HBM3 / HBM3E / HBM4（用於 Hopper / Blackwell / Vera Rubin）", "criticality": "MONOPOLY", "notes": "最大核心客戶，長期綁定旗艦 GPU 算力路線圖"},
    {"supplier_key": "SK_HYNIX", "supplier_name": "SK 海力士 (000660.KS)", "customer_key": "MSFT", "customer_name": "Microsoft 微軟 (MSFT)", "component": "高階 HBM 與企業級 AI 伺服器 DRAM / eSSD", "criticality": "CORE", "notes": "用於 Azure AI 資料中心與自研 Maia 晶片"},
    {"supplier_key": "SK_HYNIX", "supplier_name": "SK 海力士 (000660.KS)", "customer_key": "GOOGL", "customer_name": "Alphabet 谷歌 (GOOGL)", "component": "HBM3E / HBM4（用於 Google TPU）", "criticality": "CORE", "notes": "透過博通與谷歌合作供應 TPU 所需高頻寬記憶體"},
    {"supplier_key": "SK_HYNIX", "supplier_name": "SK 海力士 (000660.KS)", "customer_key": "AMZN", "customer_name": "Amazon 亞馬遜 (AMZN)", "component": "HBM 與雲端 eSSD（用於 AWS Trainium）", "criticality": "CORE", "notes": "AWS 自研 AI 訓練晶片與雲端機房記憶體供應"},
    {"supplier_key": "SK_HYNIX", "supplier_name": "SK 海力士 (000660.KS)", "customer_key": "AVGO", "customer_name": "Broadcom 博通 (AVGO)", "component": "客製化 AI ASIC 配套 HBM", "criticality": "CORE", "notes": "配合博通為美系雲端巨頭設計之客製化 AI 晶片"},
    # --- Nvidia 上下游核心 ---
    {"supplier_key": "TSM", "supplier_name": "TSMC 台積電 (TSM)", "customer_key": "NVDA", "customer_name": "Nvidia 英偉達 (NVDA)", "component": "先進製程晶圓代工 (4nm/3nm) 與 CoWoS 封裝", "criticality": "MONOPOLY", "notes": "GPU 出貨量最終物理瓶頸"},
    {"supplier_key": "FOXCONN", "supplier_name": "鴻海 (2317.TW)", "customer_key": "NVDA", "customer_name": "Nvidia 英偉達 (NVDA)", "component": "GB200 / Blackwell / Rubin AI 伺服器機櫃組裝", "criticality": "CORE", "notes": "台灣硬體出貨先行指標"},
    {"supplier_key": "NVDA", "supplier_name": "Nvidia 英偉達 (NVDA)", "customer_key": "MSFT", "customer_name": "Microsoft 微軟 (MSFT)", "component": "AI GPU 算力叢集", "criticality": "CORE", "notes": "最大雲端採購方之一"},
    {"supplier_key": "NVDA", "supplier_name": "Nvidia 英偉達 (NVDA)", "customer_key": "CRWV", "customer_name": "CoreWeave (CRWV)", "component": "GPU 算力採購＋股權策略投資", "criticality": "CORE", "notes": "Neocloud 高槓桿算力循環核心節點"},
    # --- 電力與雲端算力 ---
    {"supplier_key": "CEG", "supplier_name": "Constellation Energy (CEG)", "customer_key": "MSFT", "customer_name": "Microsoft 微軟 (MSFT)", "component": "835MW 無碳核能基載電力（Crane 核電廠）", "criticality": "CORE", "notes": "美國 AI 核電長約指標"},
    {"supplier_key": "CRWV", "supplier_name": "CoreWeave (CRWV)", "customer_key": "OPENAI", "customer_name": "OpenAI", "component": "大規模 AI 訓練與推理雲端算力租賃", "criticality": "CORE", "notes": "高資本密集算力長約"},
    {"supplier_key": "CRWV", "supplier_name": "CoreWeave (CRWV)", "customer_key": "MSFT", "customer_name": "Microsoft 微軟 (MSFT)", "component": "雲端 GPU 算力承租", "criticality": "CORE", "notes": "微軟為 CoreWeave 最大客戶之一，若縮減租約將直接衝擊 Neocloud"},
    {"supplier_key": "KOREA_POWER", "supplier_name": "HD 現代電氣 (267260.KS)", "customer_key": "MSFT", "customer_name": "Microsoft / 美國電力公司", "component": "超高壓變壓器與資料中心電力設備", "criticality": "CORE", "notes": "反映美國資料中心實際電網擴建交期"},
]

INITIAL_CONTRACTS: list[dict[str, str]] = [
    {
        "party_a_key": "SK_HYNIX",
        "party_a_name": "SK 海力士 (000660.KS)",
        "party_b_key": "NVDA",
        "party_b_name": "Nvidia 英偉達 (NVDA)",
        "contract_title": "HBM3E / HBM4 跨世代長約與 Vera Rubin 產能鎖定協議 (LTA)",
        "contract_scope": "SK 海力士與 Nvidia 擴大多年期技術與供貨合作，將 HBM4 產能深度綁定至 Nvidia Vera Rubin 平台；SK 海力士公開指出其高階 DRAM/HBM 產能已獲多年期預訂覆蓋至 2028–2029 年。",
        "start_year": "2024",
        "end_year": "2028-2029",
        "estimated_value": "數百億美元級別（多年期產能預付與 LTA）",
        "verification_status": "VERIFIED_PUBLIC",
        "source_url": "https://www.reuters.com/technology/",
        "notes": "關鍵觀察點：若 2027-2028 傳出 LTA 展延停滯或預付款縮水，即為 2029 算力泡沫見頂領先訊號。",
    },
    {
        "party_a_key": "SK_HYNIX",
        "party_a_name": "SK 海力士 (000660.KS)",
        "party_b_key": "TSM",
        "party_b_name": "TSMC 台積電 (TSM)",
        "contract_title": "HBM4 邏輯基底晶片 (Base Die) 與先進封裝技術聯盟 MOU",
        "contract_scope": "雙方合作開發 HBM4，由台積電以先進邏輯製程代工 HBM4 基底晶片並整合 CoWoS 封裝。",
        "start_year": "2024",
        "end_year": "2028+",
        "estimated_value": "戰略聯盟（隨 HBM4 出貨量計價）",
        "verification_status": "VERIFIED_PUBLIC",
        "source_url": "https://news.skhynix.com/",
        "notes": "強化 SK 海力士＋台積電＋Nvidia 三角同盟壁壘。",
    },
    {
        "party_a_key": "HANMI_SEMI",
        "party_a_name": "韓美半導體 (042700.KS)",
        "party_b_key": "SK_HYNIX",
        "party_b_name": "SK 海力士 (000660.KS)",
        "contract_title": "HBM 製造用 Dual TC Bonder 設備連續採購合約",
        "contract_scope": "持續供應 HBM3E / HBM4 產線擴充所需之高階熱壓鍵合機台。",
        "start_year": "2023",
        "end_year": "2027+",
        "estimated_value": "累計逾數千億韓元（逐季公告新訂單）",
        "verification_status": "VERIFIED_PUBLIC",
        "source_url": "https://www.reuters.com/technology/",
        "notes": "若韓美半導體新訂單公告頻率驟降，代表韓國 HBM 擴產週期進入尾聲。",
    },
    {
        "party_a_key": "CEG",
        "party_a_name": "Constellation Energy (CEG)",
        "party_b_key": "MSFT",
        "party_b_name": "Microsoft 微軟 (MSFT)",
        "contract_title": "三哩島核電一號機 (Crane Clean Energy Center) 20 年購電協議 (PPA)",
        "contract_scope": "重啟賓州 835MW 核電機組，專供微軟 AI 資料中心無碳基載電力（預計 2027 年重啟供電）。",
        "start_year": "2027",
        "end_year": "2047",
        "estimated_value": "約 160 億美元級別（20 年期 PPA）",
        "verification_status": "VERIFIED_PUBLIC",
        "source_url": "https://www.constellationenergy.com/",
        "notes": "證明微軟對 AI 算力電力需求是 20 年超長週期布局，非短期炒作。",
    },
    {
        "party_a_key": "CRWV",
        "party_a_name": "CoreWeave (CRWV)",
        "party_b_key": "OPENAI",
        "party_b_name": "OpenAI",
        "contract_title": "多年期 AI 雲端算力基礎設施合約",
        "contract_scope": "CoreWeave 為 OpenAI 提供大規模 GPU 算力叢集支援模型訓練與推理。",
        "start_year": "2025",
        "end_year": "2030",
        "estimated_value": "逾 119 億美元（5 年期級別）",
        "verification_status": "VERIFIED_PUBLIC",
        "source_url": "https://www.sec.gov/edgar/searchedgar/companysearch",
        "notes": "泡沫核心觀察指標：需追蹤 CoreWeave 高息債融資成本與履約現金流。",
    },
    {
        "party_a_key": "KOREA_POWER",
        "party_a_name": "HD 現代電氣 (267260.KS)",
        "party_b_key": "MSFT",
        "party_b_name": "北美電力公用事業與資料中心客戶",
        "contract_title": "北美超高壓變壓器與配電設備長期在手訂單 (Backlog)",
        "contract_scope": "供應美國電網升級與 AI 資料中心變電站所需之超高壓變壓器，交期排至 2028–2029。",
        "start_year": "2024",
        "end_year": "2028-2029",
        "estimated_value": "數十億美元級別在手訂單",
        "verification_status": "VERIFIED_PUBLIC",
        "source_url": "https://www.reuters.com/",
        "notes": "美國資料中心是否「真建廠」的硬體交叉驗證指標。",
    },
]


def seed_knowledge_graph(db: RadarDB) -> None:
    """初始化供應鏈上下游與已知合約知識圖譜（重複執行安全無副作用）。"""
    for link in INITIAL_SUPPLY_LINKS:
        db.upsert_supply_chain_link(link)
    for contract in INITIAL_CONTRACTS:
        db.upsert_contract(contract)


def resolve_entity(query: str) -> dict[str, Any] | None:
    q = query.strip().lower()
    if not q:
        return None
    # 精確或別名比對
    for key, info in ENTITY_DIRECTORY.items():
        if q == key.lower() or q == info["symbol"].lower():
            return info
        for alias in info["aliases"]:
            if q == alias or q in alias or alias in q:
                return info
    return None


def query_company_dossier(db: RadarDB, query: str) -> dict[str, Any]:
    """一鍵調出指定企業的完整 360 度情報：上下游供應鏈 + 已簽合約年限 + 最新報價 + CEO 決策 + 相關新聞。"""
    entity = resolve_entity(query)
    if not entity:
        return {
            "found": False,
            "query": query,
            "available_entities": [
                {"key": v["key"], "name": v["name"], "symbol": v["symbol"]}
                for v in ENTITY_DIRECTORY.values()
            ],
            "message": f"找不到與「{query}」匹配的企業，請試試：海力士、NVDA、台積電、微軟、CoreWeave、OpenAI、韓美半導體、HD 現代電氣。",
        }

    ekey = entity["key"]
    symbol = entity["symbol"]
    links = db.get_supply_links_for_entity(ekey)
    contracts = db.get_contracts_for_entity(ekey)
    snapshots = db.get_latest_market_snapshots()
    market_snap = snapshots.get(symbol)

    # 關聯 CEO 決策
    all_ceo = db.get_recent_ceo_decisions(limit=50)
    related_ceo = [
        c for c in all_ceo
        if symbol.upper() in (c.get("company") or "").upper() or ekey in (c.get("company") or "").upper()
    ]

    # 關聯新聞（含已證實與隔離學習紀錄，不排除任何訊息！）
    all_events = db.get_recent_events_with_checks(limit=100)
    aliases = [a.lower() for a in entity["aliases"]]
    related_events = []
    for ev in all_events:
        ev_entities = set(ev.get("entities", []))
        text_l = f"{ev.get('title', '')} {ev.get('summary', '')}".lower()
        if ekey in ev_entities or symbol in ev_entities or any(a in text_l for a in aliases):
            related_events.append(ev)

    return {
        "found": True,
        "entity": entity,
        "market_snapshot": market_snap,
        "suppliers": links["suppliers"],
        "customers": links["customers"],
        "contracts": contracts,
        "ceo_decisions": related_ceo[:10],
        "related_events": related_events[:15],
    }
