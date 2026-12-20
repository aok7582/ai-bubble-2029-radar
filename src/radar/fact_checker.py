"""五層訊息真偽查核引擎 (Multi-Layer Fact-Checking & Decision Firewall)。

設計目標：
1. 信源分級檢定（Tier 1 官方/權威通訊社 > Tier 2 主流財經 > Tier 3 社群自媒體 > 黑名單）
2. 跨源獨立交叉驗證（72 小時內獨立高可信域名數量比對）
3. 煽動/標題黨/謠言特徵偵測（中英文關鍵詞 + 異常標點）
4. 矛盾訊息衝突偵測（同標的同類別出現相反論點時標記 DISPUTED）
5. 決策隔離牆（未達門檻的訊息嚴格禁止影響投資週期評分）
"""

from __future__ import annotations

import hashlib
import json
import re
from datetime import datetime, timedelta, timezone
from typing import Any
from urllib.parse import urlparse

from radar.db import RadarDB, utc_now_iso


ENTITY_PATTERNS: dict[str, list[str]] = {
    "NVDA": ["nvidia", "nvda", "英偉達", "英伟达", "輝達"],
    "MSFT": ["microsoft", "msft", "微軟", "微软", "azure"],
    "GOOGL": ["google", "alphabet", "googl", "谷歌", "waymo", "gemini"],
    "AMZN": ["amazon", "amzn", "亞馬遜", "亚马逊", "aws"],
    "META": ["meta", "facebook", "llama"],
    "AAPL": ["apple", "aapl", "蘋果", "苹果"],
    "TSLA": ["tesla", "tsla", "特斯拉", "robotaxi", "fsd", "spacex", "xai"],
    "TSM": ["tsmc", "tsm", "台積電", "台积电"],
    "AVGO": ["broadcom", "avgo", "博通"],
    "ORCL": ["oracle", "orcl", "甲骨文"],
    "SMCI": ["supermicro", "smci", "美超微"],
    "CRWV": ["coreweave", "crwv", "neocloud", "新雲", "新云"],
    "NBIS": ["nebius", "nbis"],
    "PLTR": ["palantir", "pltr"],
    "OPENAI": ["openai", "chatgpt", "stargate"],
    "ANTHROPIC": ["anthropic", "claude"],
    "QQQ": ["nasdaq", "qqq", "納斯達克", "纳斯达克", "納指", "纳指"],
    # 政治與政策核心實體
    "TRUMP": ["trump", "川普", "特朗普", "white house", "白宮", "白宫", "tariff", "關稅", "关税"],
    "FED": ["federal reserve", "fed", "powell", "聯準會", "美联储", "鮑威爾", "鲍威尔"],
    # 核心 CEO 實體
    "JENSEN_HUANG": ["jensen huang", "黃仁勳", "黄仁勋"],
    "SATYA_NADELLA": ["satya nadella", "nadella", "納德拉", "纳德拉"],
    "SUNDAR_PICHAI": ["sundar pichai", "pichai", "皮查伊"],
    "MARK_ZUCKERBERG": ["zuckerberg", "祖克柏", "扎克伯格"],
    "ANDY_JASSY": ["andy jassy", "jassy"],
    "TIM_COOK": ["tim cook", "庫克", "库克"],
    "ELON_MUSK": ["elon musk", "musk", "馬斯克", "马斯克"],
    "SAM_ALTMAN": ["sam altman", "altman", "奧特曼", "奥特曼"],
    "DARIO_AMODEI": ["dario amodei", "amodei"],
    "LARRY_ELLISON": ["larry ellison", "ellison", "艾里森"],
    # 韓國 AI 供應鏈與總經實體
    "SK_HYNIX": ["sk hynix", "hynix", "海力士", "hbm3e", "hbm4", "000660"],
    "SAMSUNG": ["samsung", "三星", "005930"],
    "HANMI_SEMI": ["hanmi semiconductor", "韓美半導體", "韩美半导体", "tc bonder"],
    "KOREA_POWER": ["hd hyundai electric", "hyosung heavy", "ls electric", "現代電氣", "曉星重工", "變壓器"],
    "KOREA_MACRO": ["kospi", "south korea", "韓國", "韩国", "韓元", "韩元", "西學螞蟻", "seohak"],
}

CATEGORY_KEYWORDS: dict[str, list[str]] = {
    "POLITICS_POLICY": [
        "trump", "川普", "特朗普", "tariff", "關稅", "关税", "export control", "chip ban",
        "晶片禁令", "芯片禁令", "出口管制", "white house", "白宮", "antitrust", "反壟斷", "反垄断",
        "taiwan strait", "台海", "sanction", "制裁", "executive order", "行政命令", "chips act",
        "deregulation", "核能審批", "聯準會獨立", "fed independence",
    ],
    "CEO_DECISION": [
        "ceo", "insider selling", "stock sale", "sold shares", "減持", "减持", "套現", "套现",
        "cancel lease", "pause data center", "cut spending", "縮減開支", "缩减开支", "取消租約",
        "stargate", "acquisition", "併購", "并购", "layoff", "裁員", "裁员", "strategic pivot",
        "jensen huang", "nadella", "zuckerberg", "altman", "musk", "pichai", "tim cook",
    ],
    "NEOCLOUD_DEBT": [
        "neocloud", "coreweave", "nebius", "debt", "default", "credit", "leverage",
        "collateral", "gpu loan", "算力債", "算力债", "槓桿", "杠杆", "違約", "违约", "高息債",
    ],
    "CAPEX": [
        "capex", "capital expenditure", "data center", "free cash flow", "fcf", "depreciation",
        "資本開支", "资本开支", "資料中心", "数据中心", "折舊", "折旧", "自由現金流", "自由现金流",
    ],
    "COMPUTE_COST": [
        "token price", "inference cost", "compute cost", "gpu rental", "h100 price", "price cut",
        "推理成本", "算力成本", "token 成本", "算力降價", "算力降价", "算力過剩", "算力过剩",
    ],
    "AGENT_ADOPTION": [
        "ai agent", "agentic", "autonomous coding", "enterprise adoption", "smart service",
        "智能體", "智能体", "ai 編程", "ai编程", "智能服務", "智能服务", "商業化閉環", "商业化闭环",
    ],
    "AUTONOMOUS_DRIVING": [
        "robotaxi", "autonomous driving", "self-driving", "waymo", "fsd", "自動駕駛", "自动驾驶",
    ],
    "VALUATION_BUBBLE": [
        "bubble", "overvalued", "euphoria", "irrational", "dot-com", "ipo mania", "crash",
        "泡沫", "狂熱", "狂热", "估值過高", "估值过高", "互聯網泡沫", "互联网泡沫", "崩盤", "崩盘",
    ],
    "MACRO_SHOCK": [
        "fed", "interest rate", "recession", "inflation", "credit crunch", "treasury yield",
        "聯準會", "美联储", "利率", "衰退", "通膨", "通胀", "流動性危機", "美債殖利率",
    ],
}

SENTIMENT_KEYWORDS: dict[str, list[str]] = {
    "CRASH_RISK": [
        "default", "bankruptcy", "cut capex", "slash", "cancel order", "oversupply",
        "write-down", "probe", "accounting", "plunge", "crash", "burst", "warning",
        "違約", "违约", "砍單", "砍单", "削減開支", "削减开支", "算力過剩", "暴跌", "破裂", "爆雷", "危機",
    ],
    "BULLISH_BUBBLE": [
        "record capex", "soar", "trillion", "mania", "frenzy", "all-time high",
        "massive fundraising", "unprecedented valuation", "double capex",
        "狂熱", "狂热", "天價融資", "天价融资", "歷史新高", "历史新高", "泡沫", "搶購", "翻倍支出",
    ],
    "BOTTOM_SIGNAL": [
        "inference cost plunges", "token cost drops", "profitability", "margin expansion",
        "mass adoption", "bottom", "rebound", "restructuring complete", "cheap compute",
        "推理成本大降", "算力成本暴跌", "實現盈利", "实现盈利", "毛利反轉", "止跌反彈", "商業化跑通", "閉環",
    ],
}

OFFICIAL_PRIMARY_DOMAINS = {
    "sec.gov",
    "federalreserve.gov",
    "whitehouse.gov",
    "commerce.gov",
    "bis.gov",
    "ustr.gov",
    "bls.gov",
    "bea.gov",
    "investor.nvidia.com",
    "abc.xyz",
    "openai.com",
    "anthropic.com",
    "microsoft.com",
    "apple.com",
    "tesla.com",
}


def extract_domain(url: str) -> str:
    try:
        parsed = urlparse(url.strip())
        host = (parsed.netloc or "").lower()
        if host.startswith("www."):
            host = host[4:]
        return host or "unknown"
    except Exception:
        return "unknown"


def classify_source_tier(domain: str, config: dict[str, Any]) -> tuple[str, int, float]:
    """回傳 (tier_name, base_score, weight)。"""
    tiers = config.get("source_tiers", {})
    for tier_key in (
        "tier_0_blacklist",
        "tier_1_official_and_wire",
        "tier_2_mainstream_finance_tech",
        "tier_3_social_and_unverified",
    ):
        spec = tiers.get(tier_key, {})
        for d in spec.get("domains", []):
            if domain == d or domain.endswith("." + d):
                return tier_key, int(spec.get("base_score", 0)), float(spec.get("weight", 0.0))
    return "tier_unknown", 20, 0.4


def extract_entities(text: str) -> list[str]:
    lower = text.lower()
    found = []
    for symbol, patterns in ENTITY_PATTERNS.items():
        for p in patterns:
            if p in lower:
                found.append(symbol)
                break
    return sorted(set(found))


def classify_category(text: str, hint: str | None = None) -> str:
    if hint and hint in CATEGORY_KEYWORDS:
        return hint
    lower = text.lower()
    scores: dict[str, int] = {}
    for cat, kws in CATEGORY_KEYWORDS.items():
        hits = sum(1 for kw in kws if kw in lower)
        if hits > 0:
            scores[cat] = hits
    if not scores:
        return "GENERAL"
    return max(scores.items(), key=lambda x: x[1])[0]


def classify_sentiment(text: str, hint: str | None = None) -> str:
    if hint and hint in ("BULLISH_BUBBLE", "CRASH_RISK", "BOTTOM_SIGNAL", "NEUTRAL"):
        return hint
    lower = text.lower()
    scores: dict[str, int] = {}
    for sent, kws in SENTIMENT_KEYWORDS.items():
        hits = sum(1 for kw in kws if kw in lower)
        if hits > 0:
            scores[sent] = hits
    if not scores:
        return "NEUTRAL"
    return max(scores.items(), key=lambda x: x[1])[0]


def detect_sensationalism(title: str, summary: str, config: dict[str, Any]) -> list[str]:
    flags: list[str] = []
    combined = f"{title} {summary}".lower()
    for kw in config.get("fact_check_policy", {}).get("sensational_keywords", []):
        if kw.lower() in combined:
            flags.append(f"煽動關鍵詞:{kw}")
    if title.count("!") >= 2 or title.count("！") >= 2:
        flags.append("過多驚嘆號")
    if title.count("?") >= 2 or title.count("？") >= 2:
        flags.append("誘導性反問標點")
    ascii_letters = [c for c in title if c.isascii() and c.isalpha()]
    if len(ascii_letters) >= 12 and sum(1 for c in ascii_letters if c.isupper()) / len(ascii_letters) > 0.75:
        flags.append("全大寫標題黨")
    return flags


def _tokenize(text: str) -> set[str]:
    # 支援英文單詞與中文雙字詞切分，用於跨源相似度比對
    lower = text.lower()
    eng = set(re.findall(r"[a-z0-9]{3,}", lower))
    cjk_chars = re.findall(r"[\u4e00-\u9fff]", lower)
    cjk_bigrams = {cjk_chars[i] + cjk_chars[i + 1] for i in range(len(cjk_chars) - 1)}
    return eng | cjk_bigrams


def _jaccard(a: set[str], b: set[str]) -> float:
    if not a or not b:
        return 0.0
    return len(a & b) / len(a | b)


def _is_official_primary(domain: str) -> bool:
    return any(domain == d or domain.endswith("." + d) for d in OFFICIAL_PRIMARY_DOMAINS)


def compute_content_hash(title: str, url: str) -> str:
    raw = f"{title.strip().lower()}|{url.strip().lower()}"
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()[:24]


class FactChecker:
    def __init__(self, db: RadarDB, config: dict[str, Any]):
        self.db = db
        self.config = config
        self.policy = config.get("fact_check_policy", {})

    def ingest_and_verify(
        self,
        title: str,
        url: str,
        summary: str = "",
        category_hint: str | None = None,
        sentiment_hint: str | None = None,
        published_at: str | None = None,
    ) -> dict[str, Any]:
        """將一則訊息入庫並執行完整 5 層真偽查核，回傳完整查核結果。"""
        domain = extract_domain(url)
        source_tier, _, _ = classify_source_tier(domain, self.config)
        combined_text = f"{title} {summary}"
        entities = extract_entities(combined_text)
        category = classify_category(combined_text, category_hint)
        sentiment = classify_sentiment(combined_text, sentiment_hint)
        pub_time = published_at or utc_now_iso()

        event = {
            "content_hash": compute_content_hash(title, url),
            "title": title.strip(),
            "summary": summary.strip(),
            "url": url.strip(),
            "domain": domain,
            "source_tier": source_tier,
            "category": category,
            "sentiment": sentiment,
            "entities": entities,
            "published_at": pub_time,
            "ingested_at": utc_now_iso(),
        }
        event_id, _ = self.db.upsert_news_event(event)
        event["id"] = event_id

        result = self.verify_event(event)
        # 若新訊息與先前事件形成跨源印證或衝突，回頭重算相關近期事件
        self._reverify_related_events(event)
        return result

    def _reverify_related_events(self, current_event: dict[str, Any]) -> None:
        recent = self.db.get_recent_events_with_checks(limit=60)
        curr_entities = set(current_event.get("entities", []))
        for other in recent:
            if other["id"] == current_event["id"]:
                continue
            if other["category"] == current_event["category"] and (
                not curr_entities or curr_entities & set(other.get("entities", []))
            ):
                self.verify_event(other)

    def verify_event(self, event: dict[str, Any]) -> dict[str, Any]:
        domain = event["domain"]
        tier, base_score, _ = classify_source_tier(domain, self.config)
        sensational_flags = detect_sensationalism(event["title"], event.get("summary", ""), self.config)
        has_official = _is_official_primary(domain)

        # Layer 1: 黑名單立即攔截
        if tier == "tier_0_blacklist":
            check = {
                "event_id": event["id"],
                "verdict": "LIKELY_FAKE",
                "confidence_score": 5,
                "independent_source_count": 1,
                "has_official_primary_source": False,
                "sensational_flags": sensational_flags + ["黑名單來源"],
                "conflict_event_ids": [],
                "decision_firewall_pass": False,
                "reasoning": f"來源域名 {domain} 位於黑名單，直接隔離，禁止影響任何投資評估。",
                "checked_at": utc_now_iso(),
            }
            self.db.save_fact_check(check)
            return {**event, **check}

        # 讀取 72 小時視窗內的近期事件做跨源交叉比對 & 衝突偵測
        window_hours = int(self.policy.get("corroboration_window_hours", 72))
        try:
            ref_dt = datetime.fromisoformat(event["published_at"].replace("Z", "+00:00"))
        except Exception:
            ref_dt = datetime.now(timezone.utc)

        recent = self.db.get_recent_events_with_checks(limit=120)
        curr_tokens = _tokenize(f"{event['title']} {event.get('summary', '')}")
        curr_entities = set(event.get("entities", []))

        corroborating_domains: set[str] = {domain}
        high_trust_domains: set[str] = set()
        if tier in ("tier_1_official_and_wire", "tier_2_mainstream_finance_tech"):
            high_trust_domains.add(domain)

        conflict_ids: list[int] = []
        for other in recent:
            if other["id"] == event["id"]:
                continue
            if other["source_tier"] == "tier_0_blacklist":
                continue
            try:
                other_dt = datetime.fromisoformat(other["published_at"].replace("Z", "+00:00"))
                if abs((ref_dt - other_dt).total_seconds()) > window_hours * 3600:
                    continue
            except Exception:
                pass

            other_entities = set(other.get("entities", []))
            shared_entities = curr_entities & other_entities
            same_category = other["category"] == event["category"] and event["category"] != "GENERAL"
            other_tokens = _tokenize(f"{other['title']} {other.get('summary', '')}")
            sim = _jaccard(curr_tokens, other_tokens)

            is_same_topic = (same_category and bool(shared_entities)) or (sim >= 0.22 and bool(shared_entities)) or (sim >= 0.35)
            if not is_same_topic:
                continue

            # 檢查方向是否衝突（例如同標的同主題一邊說 CRASH_RISK 一邊說 BOTTOM_SIGNAL / BULLISH_BUBBLE）
            opposite_pairs = {
                ("CRASH_RISK", "BOTTOM_SIGNAL"),
                ("BOTTOM_SIGNAL", "CRASH_RISK"),
                ("CRASH_RISK", "BULLISH_BUBBLE"),
                ("BULLISH_BUBBLE", "CRASH_RISK"),
            }
            if (event["sentiment"], other["sentiment"]) in opposite_pairs:
                if other["source_tier"] in ("tier_1_official_and_wire", "tier_2_mainstream_finance_tech"):
                    conflict_ids.append(other["id"])
                continue

            # 獨立域名跨源印證
            if other["domain"] != domain:
                corroborating_domains.add(other["domain"])
                if other["source_tier"] in ("tier_1_official_and_wire", "tier_2_mainstream_finance_tech"):
                    high_trust_domains.add(other["domain"])
                if _is_official_primary(other["domain"]):
                    has_official = True

        # 計分計算 (0 - 100)
        score = base_score
        reasons: list[str] = [f"來源 {domain} 分級為 {tier}（基礎分 {base_score}）"]

        if has_official:
            score += 25
            reasons.append("具備一級官方/監管原始文件佐證（+25）")

        extra_high_trust = max(0, len(high_trust_domains) - (1 if tier in ("tier_1_official_and_wire", "tier_2_mainstream_finance_tech") else 0))
        if extra_high_trust > 0:
            bonus = min(30, extra_high_trust * 20)
            score += bonus
            reasons.append(f"獲 {len(high_trust_domains)} 個獨立高可信媒體/機構交叉印證（+{bonus}）")

        if sensational_flags:
            penalty = min(35, len(sensational_flags) * 15)
            score -= penalty
            reasons.append(f"偵測到標題黨/煽動特徵 {', '.join(sensational_flags)}（-{penalty}）")

        if conflict_ids:
            score -= 30
            reasons.append(f"與近期高可信事件 #{conflict_ids} 存在方向矛盾（-30），需人工複核")

        score = max(0, min(100, score))

        # 判定 Verdict 與決策隔離牆
        min_firewall = int(self.policy.get("min_score_for_decision_firewall", 70))
        min_sources = int(self.policy.get("min_independent_sources_for_verified", 2))

        if conflict_ids:
            verdict = "DISPUTED"
            firewall_pass = False
        elif len(sensational_flags) >= 2 and tier in ("tier_3_social_and_unverified", "tier_unknown"):
            verdict = "LIKELY_FAKE"
            firewall_pass = False
        elif score >= min_firewall and (has_official or len(high_trust_domains) >= min_sources):
            verdict = "VERIFIED"
            firewall_pass = True
        elif score >= min_firewall and tier == "tier_1_official_and_wire":
            verdict = "PROBABLE"
            firewall_pass = True
        elif tier == "tier_3_social_and_unverified" and len(high_trust_domains) < min_sources:
            verdict = "UNVERIFIED"
            firewall_pass = False
            reasons.append("硬性規則：社群/自媒體來源未獲至少 2 個獨立主流/官方來源證實，強制隔離")
        else:
            verdict = "UNVERIFIED"
            firewall_pass = False
            reasons.append("尚未達雙源交叉驗證或官方文件門檻，暫不計入投資決策")

        check = {
            "event_id": event["id"],
            "verdict": verdict,
            "confidence_score": score,
            "independent_source_count": len(corroborating_domains),
            "has_official_primary_source": has_official,
            "sensational_flags": sensational_flags,
            "conflict_event_ids": conflict_ids,
            "decision_firewall_pass": firewall_pass,
            "reasoning": "；".join(reasons),
            "checked_at": utc_now_iso(),
        }
        self.db.save_fact_check(check)
        return {**event, **check}
