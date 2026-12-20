"""免費公開資料抓取器：Yahoo Finance 報價（含 50/200 日均線與 52 週回撤）+ RSS 新聞流。

所有外部請求皆紀錄至 fetch_logs，供自我檢測引擎長期追蹤資料源穩定度與 Schema 漂移。
"""

from __future__ import annotations

import json
import ssl
import time
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from pathlib import Path
from statistics import mean
from typing import Any

from radar.config import all_watchlist_symbols
from radar.db import RadarDB, utc_now_iso
from radar.fact_checker import FactChecker, extract_entities
from radar.ingestion_gate import PreIngestionGate
from radar.knowledge_graph import seed_knowledge_graph


USER_AGENT = "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AI-Bubble-2029-Radar/1.0"


def _build_ssl_context() -> ssl.SSLContext:
    """建立完整驗證的 SSL Context，自動相容 macOS Python.org 缺少內建憑證鏈的情況。"""
    mac_ca = Path("/etc/ssl/cert.pem")
    if mac_ca.exists():
        return ssl.create_default_context(cafile=str(mac_ca))
    try:
        import certifi  # type: ignore

        return ssl.create_default_context(cafile=certifi.where())
    except Exception:
        return ssl.create_default_context()


SSL_CONTEXT = _build_ssl_context()


def _http_get(url: str, timeout: float = 12.0) -> tuple[bytes, int, int]:
    start = time.monotonic()
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT, "Accept": "*/*"})
    with urllib.request.urlopen(req, timeout=timeout, context=SSL_CONTEXT) as resp:
        data = resp.read()
        status = getattr(resp, "status", 200)
    elapsed_ms = int((time.monotonic() - start) * 1000)
    return data, int(status), elapsed_ms


def fetch_yahoo_symbol(
    symbol: str,
    db: RadarDB,
    gate: PreIngestionGate | None = None,
) -> dict[str, Any] | None:
    """從 Yahoo Finance 公開 Chart API 取得近一年日線，先經 PreIngestionGate 核對無誤才寫入正式表。"""
    encoded = urllib.parse.quote(symbol, safe="")
    url = f"https://query1.finance.yahoo.com/v8/finance/chart/{encoded}?range=1y&interval=1d"
    source_name = f"yahoo:{symbol}"
    try:
        raw, status, latency = _http_get(url)
        payload = json.loads(raw.decode("utf-8"))
        result = payload["chart"]["result"][0]
        meta = result["meta"]
        closes_raw = result["indicators"]["quote"][0].get("close", [])
        closes = [float(c) for c in closes_raw if c is not None and c > 0]
        if not closes:
            raise ValueError("回傳收盤價序列為空（可能 API Schema 漂移）")

        price = float(meta.get("regularMarketPrice") or closes[-1])
        prev_close = float(closes[-2]) if len(closes) >= 2 else float(meta.get("chartPreviousClose") or price)
        change_pct = ((price - prev_close) / prev_close) * 100.0 if prev_close > 0 else 0.0
        ma50 = mean(closes[-50:]) if len(closes) >= 20 else mean(closes)
        ma200 = mean(closes[-200:]) if len(closes) >= 60 else mean(closes)
        high_52w = max(max(closes), price)
        drawdown_pct = ((price - high_52w) / high_52w) * 100.0 if high_52w > 0 else 0.0

        ts = meta.get("regularMarketTime")
        as_of = (
            datetime.fromtimestamp(ts, tz=timezone.utc).replace(microsecond=0).isoformat()
            if ts
            else utc_now_iso()
        )
        snap = {
            "symbol": symbol,
            "as_of": as_of,
            "price": round(price, 2),
            "prev_close": round(prev_close, 2),
            "change_pct": round(change_pct, 2),
            "ma50": round(ma50, 2),
            "ma200": round(ma200, 2),
            "high_52w": round(high_52w, 2),
            "drawdown_from_high_pct": round(drawdown_pct, 2),
            "source": "yahoo_finance",
            "fetched_at": utc_now_iso(),
        }
        db.log_fetch(source_name, "MARKET_API", True, status, latency, None)
        if gate is not None:
            if not gate.verify_and_commit_market(snap):
                return None
        else:
            db.insert_market_snapshot(snap)
        return snap
    except urllib.error.HTTPError as exc:
        db.log_fetch(source_name, "MARKET_API", False, exc.code, None, str(exc))
        return None
    except Exception as exc:
        db.log_fetch(source_name, "MARKET_API", False, None, None, str(exc))
        return None


def fetch_rss_feed(
    feed: dict[str, Any],
    db: RadarDB,
    checker: FactChecker,
    gate: PreIngestionGate | None = None,
    max_items: int = 20,
) -> list[dict[str, Any]]:
    """抓取 RSS 新聞流，先經 PreIngestionGate 格式核對，再送交 5 層真偽查核後入庫。"""
    source_name = f"rss:{feed['name']}"
    url = feed["url"]
    ingested: list[dict[str, Any]] = []
    try:
        raw, status, latency = _http_get(url)
        root = ET.fromstring(raw)
        items = root.findall(".//item")
        if not items:
            # 嘗試 Atom 格式
            ns = {"atom": "http://www.w3.org/2005/Atom"}
            items = root.findall(".//atom:entry", ns)

        count = 0
        for item in items:
            if count >= max_items:
                break
            title = (item.findtext("title") or "").strip()
            link = (item.findtext("link") or "").strip()
            if not link:
                link_el = item.find("{http://www.w3.org/2005/Atom}link")
                if link_el is not None:
                    link = (link_el.attrib.get("href") or "").strip()
            desc = (item.findtext("description") or item.findtext("{http://www.w3.org/2005/Atom}summary") or "").strip()
            pub_raw = (item.findtext("pubDate") or item.findtext("{http://www.w3.org/2005/Atom}updated") or "").strip()

            if not title or not link:
                continue

            combined = f"{title} {desc}"
            entities = extract_entities(combined)
            ai_keywords = (
                "ai", "artificial intelligence", "gpu", "data center", "capex", "bubble",
                "agent", "robotaxi", "neocloud", "trump", "tariff", "chip ban", "export control",
                "federal reserve", "antitrust", "stargate", "nuclear",
                "hbm", "sk hynix", "samsung", "korea", "transformer", "memory chip",
            )
            if not entities and not any(k in combined.lower() for k in ai_keywords):
                continue

            pub_iso = utc_now_iso()
            if pub_raw:
                try:
                    pub_iso = parsedate_to_datetime(pub_raw).astimezone(timezone.utc).replace(microsecond=0).isoformat()
                except Exception:
                    pass

            if gate is not None and not gate.verify_news_before_fact_check({"title": title, "url": link}):
                continue

            checked = checker.ingest_and_verify(
                title=title,
                url=link,
                summary=desc[:500],
                published_at=pub_iso,
            )
            ingested.append(checked)
            count += 1

        db.log_fetch(source_name, "RSS_FEED", True, status, latency, None)
        return ingested
    except urllib.error.HTTPError as exc:
        db.log_fetch(source_name, "RSS_FEED", False, exc.code, None, str(exc))
        return []
    except Exception as exc:
        db.log_fetch(source_name, "RSS_FEED", False, None, None, str(exc))
        return []


def fetch_all_sources(db: RadarDB, config: dict[str, Any]) -> dict[str, Any]:
    """抓取所有監控標的報價與 RSS 新聞，強制先通過入庫前核對關卡 (PreIngestionGate) 才寫入資料庫。"""
    run_id = datetime.now(timezone.utc).strftime("daily_%Y%m%d_%H%M%S")
    gate = PreIngestionGate(db, config, run_id=run_id)
    checker = FactChecker(db, config)
    watchlist = all_watchlist_symbols(config)

    market_ok = 0
    market_fail = 0
    for item in watchlist:
        res = fetch_yahoo_symbol(item["symbol"], db, gate=gate)
        if res:
            market_ok += 1
        else:
            market_fail += 1

    news_ingested = 0
    feed_ok = 0
    feed_fail = 0
    for feed in config.get("rss_feeds", []):
        items = fetch_rss_feed(feed, db, checker, gate=gate)
        news_ingested += len(items)
        with db.connect() as conn:
            last = conn.execute(
                "SELECT success FROM fetch_logs WHERE source_name = ? ORDER BY id DESC LIMIT 1",
                (f"rss:{feed['name']}",),
            ).fetchone()
            if last and last["success"]:
                feed_ok += 1
            else:
                feed_fail += 1

    return {
        "run_id": run_id,
        "market_ok": market_ok,
        "market_fail": market_fail,
        "feed_ok": feed_ok,
        "feed_fail": feed_fail,
        "news_ingested": news_ingested,
        "pre_ingestion_gate": gate.stats,
    }


def seed_baseline_data(db: RadarDB, config: dict[str, Any]) -> None:
    """初始化系統基準產業指標與 2029 論點初始日誌（若資料庫尚未建立）。"""
    existing_macros = db.get_latest_macro_indicators()
    if "hyperscaler_capex_to_fcf" not in existing_macros:
        db.insert_macro_indicator(
            indicator_key="hyperscaler_capex_to_fcf",
            name="四大雲端巨頭 AI 資本開支佔自由現金流比 (Capex/FCF)",
            value=0.58,
            unit="ratio",
            signal_direction="BUBBLE_HEAT",
            source_url="https://www.sec.gov/edgar",
            notes="每季 MSFT/GOOGL/AMZN/META 財報後更新；>0.65 警戒、>0.85 過熱紅燈。",
        )
    if "neocloud_debt_stress_index" not in existing_macros:
        db.insert_macro_indicator(
            indicator_key="neocloud_debt_stress_index",
            name="Neocloud（如 CoreWeave/Nebius）算力債槓桿風險指數",
            value=42.0,
            unit="0-100",
            signal_direction="BUBBLE_HEAT",
            source_url="https://www.sec.gov/edgar",
            notes="追蹤高息 GPU 抵押貸款、租約違約或再融資壓力；>70 觸發次貸結構警報。",
        )
    if "token_cost_yoy_drop_pct" not in existing_macros:
        db.insert_macro_indicator(
            indicator_key="token_cost_yoy_drop_pct",
            name="主流大模型推理 Token 成本年降幅",
            value=45.0,
            unit="%",
            signal_direction="BOTTOM_READY",
            source_url="https://openai.com",
            notes="泡沫破裂後算力折價將使推理成本暴跌（>60%），成為應用閉環抄底的核心訊號。",
        )
    if "political_policy_shock_index" not in existing_macros:
        db.insert_macro_indicator(
            indicator_key="political_policy_shock_index",
            name="政治與政策衝擊指數（川普關稅／晶片出口管制／聯準會干預）",
            value=48.0,
            unit="0-100",
            signal_direction="BUBBLE_HEAT",
            source_url="https://www.whitehouse.gov",
            notes="綜合評估美國關稅、對中晶片管制、聯準會獨立性與台海風險；>=50 警戒、>=70 高度風險。",
        )
    if "korea_hbm_and_retail_heat_index" not in existing_macros:
        db.insert_macro_indicator(
            indicator_key="korea_hbm_and_retail_heat_index",
            name="韓國 HBM 擴產與西學螞蟻美股槓桿狂熱指數",
            value=50.0,
            unit="0-100",
            signal_direction="BUBBLE_HEAT",
            source_url="https://www.customs.go.kr",
            notes="追蹤韓國每 10 天半導體出口增速、HBM 報價與韓國散戶(西學螞蟻)買超美股槓桿 ETF 熱度；>=75 為頂部警戒。",
        )
    if "ai_algo_herding_index" not in existing_macros:
        db.insert_macro_indicator(
            indicator_key="ai_algo_herding_index",
            name="美國機構 AI 量化同質化與羊群共振指數",
            value=45.0,
            unit="0-100",
            signal_direction="BUBBLE_HEAT",
            source_url="https://www.cboe.com",
            notes="追蹤 CTA/波動率目標基金槓桿部位、科技股同漲同跌相關性；>=75 代表上漲極端擁擠、下跌易引發毫秒級 AI 踩踏。",
        )

    existing_journal = db.get_journal_entries(limit=1)
    if not existing_journal:
        thesis = config.get("reference_thesis", {})
        db.add_journal_entry(
            entry_type="MILESTONE",
            title="系統啟動：建立 2029 AI 泡沫長週期追蹤基準",
            content=(
                f"依據參考論點《{thesis.get('title', '2029泡沫')}》（{thesis.get('url', '')}）啟動兩年以上監控。"
                "核心原則：1) 不迷信單一日曆年份，一切看客觀指標；"
                "2) 所有訊息必須通過 5 層真偽查核與雙源驗證才允許影響評分；"
                "3) 系統自檢若亮紅燈，自動鎖定投資建議。"
            ),
        )
    seed_knowledge_graph(db)
