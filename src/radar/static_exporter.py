"""靜態網頁與 JSON 快照匯出器（專為 GitHub Pages 手機隨時查看而設計）。

將 SQLite 資料庫中所有經過「入庫前核對」與「五層真偽查核」的數據匯出為：
- docs/data/overview.json（週期評估、九大自檢、29 檔美台韓報價、60 則新聞、政治/CEO 紀錄、入庫稽核、遊戲學院資料）
- docs/data/companies.json（全部 16 家核心企業的完整 360° 供應鏈上下游與合約年限檔案）
- docs/index.html（手機優先響應式介面：支援手機端玩指揮官學院存 localStorage、一鍵查海力士等供應鏈合約、手機即時真偽快篩）
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from radar.academy import get_academy_state
from radar.config import PROJECT_ROOT
from radar.db import RadarDB, utc_now_iso
from radar.knowledge_graph import ENTITY_DIRECTORY, query_company_dossier, seed_knowledge_graph


MOBILE_HTML_TEMPLATE = r"""<!DOCTYPE html>
<html lang="zh-Hant">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0, viewport-fit=cover" />
  <meta name="theme-color" content="#0b101b" />
  <meta name="apple-mobile-web-app-capable" content="yes" />
  <title>AI Bubble 2029 Radar｜手機監控與指揮官學院</title>
  <style>
    :root {
      --bg: #0b101b;
      --card: #121a2a;
      --card-2: #182235;
      --border: #24324d;
      --text: #e6edf7;
      --muted: #93a4c3;
      --green: #22c55e;
      --yellow: #f59e0b;
      --red: #ef4444;
      --blue: #3b82f6;
      --cyan: #06b6d4;
      --purple: #a855f7;
    }
    * { box-sizing: border-box; -webkit-tap-highlight-color: transparent; }
    body {
      margin: 0;
      font-family: -apple-system, BlinkMacSystemFont, "Noto Sans TC", "PingFang TC", "Segoe UI", sans-serif;
      background: var(--bg);
      color: var(--text);
      line-height: 1.55;
      padding-bottom: 72px;
    }
    header {
      background: rgba(15, 23, 38, 0.96);
      backdrop-filter: blur(8px);
      border-bottom: 1px solid var(--border);
      padding: 12px 16px;
      position: sticky;
      top: 0;
      z-index: 20;
      display: flex;
      justify-content: space-between;
      align-items: center;
      gap: 10px;
      flex-wrap: wrap;
    }
    header h1 { margin: 0; font-size: 1.08rem; }
    header .sub { font-size: 0.75rem; color: var(--muted); }
    .badge {
      display: inline-block;
      padding: 3px 9px;
      border-radius: 999px;
      font-size: 0.74rem;
      font-weight: 700;
      white-space: nowrap;
    }
    .badge.HEALTHY, .badge.PASS, .badge.VERIFIED, .badge.VERIFIED_PUBLIC { background: rgba(34,197,94,0.18); color: #4ade80; border: 1px solid rgba(34,197,94,0.4); }
    .badge.DEGRADED, .badge.WARN, .badge.PROBABLE, .badge.UNVERIFIED { background: rgba(245,158,11,0.18); color: #fbbf24; border: 1px solid rgba(245,158,11,0.4); }
    .badge.CRITICAL, .badge.FAIL, .badge.DISPUTED, .badge.LIKELY_FAKE { background: rgba(239,68,68,0.18); color: #f87171; border: 1px solid rgba(239,68,68,0.4); }

    main { max-width: 1120px; margin: 0 auto; padding: 14px; display: grid; gap: 16px; }
    .card {
      background: var(--card);
      border: 1px solid var(--border);
      border-radius: 14px;
      padding: 16px;
    }
    .card h2 { margin: 0 0 10px; font-size: 1rem; display: flex; justify-content: space-between; align-items: center; flex-wrap: wrap; gap: 6px; }
    .phase-banner { border-left: 4px solid var(--cyan); background: linear-gradient(135deg, #131d31, #0f1726); }
    .academy-card { border-left: 4px solid var(--purple); background: linear-gradient(135deg, #161830, #111827); }
    .phase-title { font-size: 1.2rem; font-weight: 800; margin: 4px 0 8px; }
    .grid-2 { display: grid; grid-template-columns: repeat(auto-fit, minmax(290px, 1fr)); gap: 14px; }
    .pill-row { display: flex; gap: 8px; flex-wrap: wrap; margin: 10px 0; }
    .pill { background: var(--card-2); border: 1px solid var(--border); padding: 7px 11px; border-radius: 9px; font-size: 0.83rem; }

    .meter-wrap { margin: 10px 0; }
    .meter-label { display: flex; justify-content: space-between; font-size: 0.85rem; margin-bottom: 5px; }
    .meter-bar { height: 12px; background: #1e293b; border-radius: 999px; overflow: hidden; }
    .meter-fill { height: 100%; transition: width 0.4s ease; }
    .fill-heat { background: linear-gradient(90deg, #22c55e, #f59e0b, #ef4444); }
    .fill-bottom { background: linear-gradient(90deg, #64748b, #06b6d4, #22c55e); }
    .fill-xp { background: linear-gradient(90deg, #8b5cf6, #06b6d4); }

    button {
      background: var(--blue);
      color: #fff;
      border: none;
      padding: 8px 13px;
      border-radius: 8px;
      cursor: pointer;
      font-size: 0.84rem;
      font-weight: 600;
    }
    button.secondary { background: var(--card-2); border: 1px solid var(--border); color: var(--text); }
    input, textarea {
      width: 100%;
      background: #0d1422;
      border: 1px solid var(--border);
      color: var(--text);
      padding: 10px 12px;
      border-radius: 9px;
      font-size: 0.9rem;
      font-family: inherit;
    }
    .table-wrap { overflow-x: auto; -webkit-overflow-scrolling: touch; }
    table { width: 100%; border-collapse: collapse; font-size: 0.83rem; min-width: 480px; }
    th, td { text-align: left; padding: 8px 9px; border-bottom: 1px solid var(--border); vertical-align: top; }
    th { color: var(--muted); font-size: 0.76rem; }
    .num { text-align: right; font-variant-numeric: tabular-nums; white-space: nowrap; }
    .pos { color: #4ade80; }
    .neg { color: #f87171; }
    .muted { color: var(--muted); font-size: 0.8rem; }
    ul.triggers { margin: 6px 0 0; padding-left: 18px; font-size: 0.86rem; color: #cbd5e1; }
    ul.triggers li { margin-bottom: 5px; }

    .tabs { display: flex; gap: 6px; flex-wrap: wrap; margin-bottom: 12px; }
    .tab-btn { background: var(--card-2); border: 1px solid var(--border); color: var(--muted); padding: 7px 11px; border-radius: 8px; font-size: 0.8rem; }
    .tab-btn.active { background: #6366f1; color: #fff; border-color: #818cf8; }
    .tab-panel { display: none; }
    .tab-panel.active { display: grid; gap: 10px; }
    .item-box { background: #0d1422; border: 1px solid var(--border); border-radius: 10px; padding: 12px; }
    .item-box.done { border-color: rgba(34,197,94,0.45); }
    .guide-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(200px, 1fr)); gap: 8px; margin-top: 8px; font-size: 0.82rem; }
    .guide-cell { background: #121b2e; padding: 8px 10px; border-radius: 8px; border: 1px solid #1e2c47; }
    .quiz-opt { display: block; width: 100%; text-align: left; margin-top: 6px; background: #152036; border: 1px solid var(--border); color: var(--text); padding: 9px 11px; border-radius: 8px; font-weight: 500; }
    .quiz-fb { margin-top: 8px; padding: 9px 11px; border-radius: 8px; font-size: 0.84rem; display: none; }

    /* 手機底部快速導覽列 */
    nav.bottom-nav {
      position: fixed;
      bottom: 0;
      left: 0;
      right: 0;
      background: rgba(15, 23, 38, 0.98);
      border-top: 1px solid var(--border);
      display: flex;
      justify-content: space-around;
      padding: 8px 4px calc(8px + env(safe-area-inset-bottom));
      z-index: 30;
    }
    nav.bottom-nav a {
      color: var(--muted);
      text-decoration: none;
      font-size: 0.72rem;
      text-align: center;
      display: flex;
      flex-direction: column;
      align-items: center;
      gap: 2px;
    }
    nav.bottom-nav a:active { color: #fff; }
  </style>
</head>
<body>
  <header>
    <div>
      <h1>📡 AI Bubble 2029 Radar</h1>
      <div class="sub" id="syncTime">雲端快照載入中...</div>
    </div>
    <span id="healthBadge" class="badge">自檢載入中</span>
  </header>

  <main>
    <!-- 0. 💬 手機全數據問答顧問（直接問問題，即時綜合所有數據給答案） -->
    <section id="sec-ask" class="card" style="border-left:4px solid var(--green);">
      <h2>💬 2029 全數據問答顧問（直接問、秒給數據答案）</h2>
      <div class="muted" style="margin:-4px 0 8px;">綜合 29 檔報價、週期指數、供應鏈合約、真偽查核與自檢報告作答，免 API Key、不憑空編造。</div>
      <div style="display:flex;gap:6px;flex-wrap:wrap;margin-bottom:9px;">
        <button type="button" class="secondary" style="padding:5px 9px;font-size:0.76rem;" onclick="askMobile('現在適合買還是賣？泡沫到哪了？')">現在買還是賣？</button>
        <button type="button" class="secondary" style="padding:5px 9px;font-size:0.76rem;" onclick="askMobile('海力士的供應商、客戶與合約簽到幾年？')">海力士供應商與合約</button>
        <button type="button" class="secondary" style="padding:5px 9px;font-size:0.76rem;" onclick="askMobile('韓國現在有什麼警訊？韓元跟 HBM 怎麼樣？')">韓國與韓元警訊</button>
        <button type="button" class="secondary" style="padding:5px 9px;font-size:0.76rem;" onclick="askMobile('現在最大的風險是什麼？利率與信用債如何？')">目前最大風險</button>
        <button type="button" class="secondary" style="padding:5px 9px;font-size:0.76rem;" onclick="askMobile('比較海力士跟 NVDA')">比較海力士 vs NVDA</button>
        <button type="button" class="secondary" style="padding:5px 9px;font-size:0.76rem;" onclick="askMobile('最近有哪些新聞？系統健康嗎？')">新聞與系統健康</button>
      </div>
      <form onsubmit="submitMobileAsk(event)" style="display:flex;gap:8px;">
        <input id="mobileAskInput" type="text" placeholder="問任何問題（如：微軟合約到幾年？現在可以抄底嗎？）" required />
        <button type="submit" style="white-space:nowrap;background:#16a34a;">提問</button>
      </form>
      <div id="mobileAskHistory" style="display:grid;gap:8px;margin-top:10px;"></div>
    </section>

    <!-- 1. 週期狀態總覽 -->
    <section id="sec-cycle" class="card phase-banner">
      <div class="muted" id="assessedAt">最後評估：--</div>
      <div class="phase-title" id="phaseLabel">載入中...</div>
      <div id="actionSummary" style="font-size:0.9rem;margin-bottom:8px;"></div>
      <div class="pill-row">
        <div class="pill">📈 風險資產：<strong id="equityPct">--</strong></div>
        <div class="pill">💵 現金防禦：<strong id="cashPct">--</strong></div>
        <div class="pill">🛡️ 放行：<strong id="verifiedCnt">0</strong>｜隔離：<strong id="blockedCnt">0</strong></div>
      </div>
      <div class="grid-2">
        <div class="meter-wrap">
          <div class="meter-label"><span>🔥 泡沫過熱指數（逃頂 ≥ 68 / 82）</span><strong id="heatVal">0</strong></div>
          <div class="meter-bar"><div id="heatBar" class="meter-fill fill-heat" style="width:0%"></div></div>
        </div>
        <div class="meter-wrap">
          <div class="meter-label"><span>💎 黃金抄底指數（啟動 ≥ 65）</span><strong id="bottomVal">0</strong></div>
          <div class="meter-bar"><div id="bottomBar" class="meter-fill fill-bottom" style="width:0%"></div></div>
        </div>
      </div>
      <div style="margin-top:8px;">
        <strong style="font-size:0.84rem;">今日觸發的客觀依據：</strong>
        <ul id="triggersList" class="triggers"></ul>
      </div>
    </section>

    <!-- 2. 企業全情報・供應鏈上下游與合約年限查詢 -->
    <section id="sec-company" class="card" style="border-left:4px solid var(--cyan);">
      <h2>🔎 企業全情報・供應鏈與合約年限查詢</h2>
      <div class="muted" style="margin:-4px 0 10px;">點下方按鈕或輸入公司名（如：海力士、NVDA、台積電、微軟、CoreWeave），秒查上游供應商、下游客戶與合約簽到哪一年。</div>
      <form onsubmit="searchCompany(event)" style="display:flex;gap:8px;margin-bottom:10px;">
        <input id="companyInput" type="text" placeholder="輸入海力士、NVDA、CoreWeave..." />
        <button type="submit" style="white-space:nowrap;">查詢</button>
      </form>
      <div id="companyPills" style="display:flex;gap:6px;flex-wrap:wrap;margin-bottom:10px;"></div>
      <div id="companyResult" style="display:none;background:#0d1422;border:1px solid var(--border);border-radius:10px;padding:13px;"></div>
    </section>

    <!-- 3. 科學動機引擎 2.0｜2029 投資指揮官學院（結合 Sal Khan + 行為科學 + 多巴胺預測誤差） -->
    <section id="sec-academy" class="card academy-card">
      <div style="display:flex;justify-content:space-between;align-items:center;gap:8px;flex-wrap:wrap;">
        <div>
          <h2 style="margin:0;">🎮 2029 投資指揮官學院 2.0（防放棄動機引擎）</h2>
          <div id="academyDesc" class="muted">結合可汗學院 Sal Khan 論點＋行為科學，每天只需 3 分鐘</div>
        </div>
        <div style="display:flex;gap:6px;align-items:center;flex-wrap:wrap;">
          <span id="streakBadge" class="badge DEGRADED">🔥 連續 0 天</span>
          <span id="academyLevel" class="badge HEALTHY">Lv.1</span>
          <strong id="academyXp" style="font-size:0.86rem;">0 XP</strong>
        </div>
      </div>
      <div class="meter-bar" style="margin:8px 0;"><div id="academyXpBar" class="meter-fill fill-xp" style="width:0%"></div></div>

      <!-- ① 我的 2029 戰略契約 (SDT 內在意義 + 身分認同) -->
      <div class="item-box" style="margin-bottom:10px;border-left:3px solid #f59e0b;">
        <div style="display:flex;justify-content:space-between;align-items:center;gap:8px;">
          <strong style="font-size:0.86rem;">🎯 我的 2029 戰略契約（提醒自己為何花這 3 分鐘）</strong>
          <button type="button" class="secondary" style="padding:4px 9px;font-size:0.75rem;" onclick="editMyWhy()">✏️ 設定目標</button>
        </div>
        <div id="myWhyText" style="font-size:0.86rem;margin-top:5px;color:#fde68a;">尚未設定：點右上角寫下你透過 2029 週期想達成的人生目標（研究顯示：有個人意義的人，堅持率高 3 倍）。</div>
      </div>

      <!-- ② 今日 3 分鐘極微啟動 (BJ Fogg Tiny Habits) + 真人分享 (Sal Khan 責任夥伴) -->
      <div class="item-box" style="margin-bottom:10px;border-left:3px solid #06b6d4;">
        <div style="display:flex;justify-content:space-between;align-items:center;gap:8px;flex-wrap:wrap;">
          <strong style="font-size:0.86rem;">⚡ 今日 3 分鐘微儀式（零摩擦打卡）</strong>
          <div style="display:flex;gap:6px;">
            <button type="button" style="padding:5px 10px;font-size:0.78rem;" onclick="dailyCheckIn()">🔥 完成今日 3 分鐘打卡 (+15XP)</button>
            <button type="button" class="secondary" style="padding:5px 10px;font-size:0.78rem;" onclick="copyShareBrief()">📤 複製 3 句白話戰報給朋友</button>
          </div>
        </div>
        <div id="todayMicroPrompt" class="muted" style="margin-top:6px;">載入今日專屬蘇格拉底提問中...</div>
      </div>

      <div id="academyToast" class="muted" style="color:#c4b5fd;min-height:18px;margin-bottom:8px;"></div>
      <div class="tabs">
        <button class="tab-btn active" onclick="switchTab('predict', this)">🎲 市場預測押注（練準度）</button>
        <button class="tab-btn" onclick="switchTab('quests', this)">🗺️ 偵察任務</button>
        <button class="tab-btn" onclick="switchTab('guides', this)">📖 數據百科</button>
        <button class="tab-btn" onclick="switchTab('quizzes', this)">🧪 情境測驗</button>
      </div>

      <!-- ③ 實戰預測押注本 (多巴胺預測誤差 + 超級預測者復盤) -->
      <div id="tab-predict" class="tab-panel active">
        <div class="item-box">
          <div class="muted" style="margin-bottom:8px;">🧠 <strong>神經科學原理（多巴胺預測誤差）</strong>：被動看新聞 7 天忘 80%；先「押注預測」再等市場開獎復盤，大腦會自動進入高動機策略遊戲狀態！</div>
          <form onsubmit="addPrediction(event)" style="display:grid;gap:8px;">
            <input id="predClaim" type="text" placeholder="寫下你的預測（例：未來30天 SK 海力士跌幅會小於 NVDA）" required />
            <div style="display:flex;gap:8px;">
              <input id="predReason" type="text" placeholder="核心理由（1句話）" style="flex:1;" required />
              <input id="predConf" type="number" min="50" max="99" value="70" style="width:90px;" title="信心度%" />
            </div>
            <button type="submit">🎲 記錄預測押注 (+20 XP)</button>
          </form>
        </div>
        <div id="predList" style="display:grid;gap:8px;"></div>
      </div>

      <div id="tab-quests" class="tab-panel"></div>
      <div id="tab-guides" class="tab-panel"></div>
      <div id="tab-quizzes" class="tab-panel"></div>
    </section>

    <!-- 4. 美・台・韓 29 檔即時市場監控 & 產業底層指標 -->
    <section id="sec-market" class="card">
      <h2>📊 美・台・韓 29 檔關鍵標的報價</h2>
      <div class="table-wrap">
        <table>
          <thead><tr><th>代號</th><th class="num">現價</th><th class="num">日漲跌</th><th class="num">距 200MA</th><th class="num">距 52 週高點</th></tr></thead>
          <tbody id="marketTable"></tbody>
        </table>
      </div>
    </section>

    <section class="card">
      <h2>🏭 產業底層指標（Capex / Neocloud / 政治 / 韓國 / AI 踩踏）</h2>
      <div class="table-wrap">
        <table>
          <thead><tr><th>指標</th><th class="num">數值</th><th>更新</th></tr></thead>
          <tbody id="macroTable"></tbody>
        </table>
      </div>
    </section>

    <!-- 5. 手機即時 5 層訊息真偽快篩 + 最新收錄新聞 -->
    <section id="sec-news" class="card">
      <h2>🔍 手機即時真偽快篩（貼網址與標題馬上驗）</h2>
      <form onsubmit="quickFactCheck(event)" style="display:grid;gap:8px;margin-bottom:10px;">
        <input id="qTitle" type="text" placeholder="貼上新聞標題或傳聞..." required />
        <input id="qUrl" type="url" placeholder="貼上來源網址 (https://...)" required />
        <button type="submit">🛡️ 立即檢查信源等級與風險</button>
      </form>
      <div id="qResult" style="display:none;background:#0d1422;border:1px solid var(--border);border-radius:8px;padding:10px;margin-bottom:12px;font-size:0.85rem;"></div>

      <h2 style="margin-top:14px;">📰 最新收錄與查核新聞（全量保留供學習）</h2>
      <div class="table-wrap">
        <table>
          <thead><tr><th>判定</th><th class="num">信心</th><th>來源</th><th>標題與理由</th></tr></thead>
          <tbody id="newsTable"></tbody>
        </table>
      </div>
    </section>

    <!-- 6. 系統九大自我檢測 & 入庫前稽核 -->
    <section id="sec-health" class="card">
      <h2>🩺 九大系統自我檢測報告</h2>
      <div class="table-wrap">
        <table>
          <thead><tr><th>項目</th><th>狀態</th><th>說明</th></tr></thead>
          <tbody id="selfCheckTable"></tbody>
        </table>
      </div>
    </section>

    <div class="muted" style="text-align:center;padding:8px 0;">
      每日 07:00 (Europe/Paris) 自動由雲端更新並經過入庫前核對｜僅供個人研究與學習，不構成投資建議
    </div>
  </main>

  <nav class="bottom-nav">
    <a href="#sec-ask"><span>💬</span><span>問答</span></a>
    <a href="#sec-cycle"><span>📊</span><span>總覽</span></a>
    <a href="#sec-company"><span>🔎</span><span>供應鏈</span></a>
    <a href="#sec-academy"><span>🎮</span><span>學院</span></a>
    <a href="#sec-market"><span>📈</span><span>報價</span></a>
    <a href="#sec-news"><span>📰</span><span>新聞</span></a>
  </nav>

  <script>
    let OVERVIEW = null;
    let COMPANIES = null;
    const LS_KEY = 'ai_bubble_2029_academy_done_v1';
    const LS_WHY = 'ai_bubble_2029_my_why_v1';
    const LS_STREAK = 'ai_bubble_2029_streak_v1';
    const LS_PREDS = 'ai_bubble_2029_preds_v1';
    const SOCRATIC_PROMPTS = [
      '今天花 1 分鐘問自己：如果明天 QQQ 突然大跌 8%，我會恐慌賣出，還是能冷靜檢查 VIX 與 HYG？',
      '看看 SK 海力士與 NVDA 的 200MA 乖離：目前市場是在反映真實利潤，還是透支 2029 的想像？',
      '找一則今天最聳動的 AI 新聞，先別信它：有沒有兩家獨立主流媒體或 SEC 官方文件證實？',
      '反證思考：萬一 AI Agent 在 2027 就讓微軟與谷歌賺回所有資本開支，我的策略該如何調整？',
      '檢查 10 大 CEO 動作：最近有沒有 CEO 嘴上喊 AI 革命，私下卻大量賣股或放緩資料中心租約？'
    ];
    const LEVELS = [
      [0, 'Lv.1 市場學徒', '剛踏入 2029 週期追蹤，先學會分辨真假消息與看懂基礎指標。'],
      [100, 'Lv.2 訊號偵察兵', '已掌握基本資料來源，開始建立每日/每週巡檢紀律。'],
      [250, 'Lv.3 產業鏈分析師', '能串聯美國大廠 Capex、台韓供應鏈與政治政策。'],
      [450, 'Lv.4 週期獵人', '能識破 AI 機構羊群踩踏與市場情緒陷阱，嚴守隔離牆。'],
      [700, 'Lv.5 2029 泡沫總指揮官', '具備完整獨立判斷力，冷靜執行「佈局→逃頂→抄底」。']
    ];
    const T1_DOMAINS = ['sec.gov','federalreserve.gov','whitehouse.gov','commerce.gov','bis.gov','reuters.com','bloomberg.com','wsj.com','ft.com','apnews.com','openai.com','anthropic.com','microsoft.com','apple.com','tesla.com'];
    const T2_DOMAINS = ['cnbc.com','politico.com','axios.com','theinformation.com','techcrunch.com','finance.yahoo.com','yahoo.com','barrons.com','marketwatch.com','seekingalpha.com','cnyes.com','36kr.com'];
    const T3_DOMAINS = ['x.com','twitter.com','truthsocial.com','reddit.com','youtube.com','youtu.be','substack.com','threads.net','ptt.cc'];
    const CLICKBAIT = ['震驚','內部消息','保證暴漲','明天崩盤','100%確定','馬上歸零','獨家爆料','財富密碼','guaranteed','crash tomorrow','secret leak','100% certain'];

    function esc(s) {
      return String(s ?? '').replace(/[&<>"']/g, m => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[m]));
    }

    function getLocalDone() {
      try { return new Set(JSON.parse(localStorage.getItem(LS_KEY) || '[]')); } catch { return new Set(); }
    }
    function saveLocalDone(setObj) {
      try { localStorage.setItem(LS_KEY, JSON.stringify([...setObj])); } catch {}
    }

    async function init() {
      const [ovRes, coRes] = await Promise.all([
        fetch('./data/overview.json?t=' + Date.now()),
        fetch('./data/companies.json?t=' + Date.now())
      ]);
      OVERVIEW = await ovRes.json();
      COMPANIES = await coRes.json();
      renderAll();
    }

    function renderAll() {
      document.getElementById('syncTime').textContent = '最後同步：' + (OVERVIEW.exported_at || '').replace('T', ' ').slice(0, 19) + ' UTC';

      // Self-Check
      const sc = OVERVIEW.self_check;
      if (sc) {
        const hb = document.getElementById('healthBadge');
        hb.className = 'badge ' + sc.overall_status;
        hb.textContent = `自檢 ${sc.health_score}/100`;
        document.getElementById('selfCheckTable').innerHTML = sc.checks.map(c => `
          <tr><td><strong>${esc(c.name)}</strong></td><td><span class="badge ${esc(c.status)}">${esc(c.status)}</span></td><td class="muted">${esc(c.detail)}</td></tr>`).join('');
      }

      // Cycle
      const cy = OVERVIEW.assessment;
      if (cy) {
        document.getElementById('assessedAt').textContent = `評估時間：${cy.assessed_at}｜健康：${cy.system_health_status}`;
        document.getElementById('phaseLabel').textContent = cy.phase_label;
        document.getElementById('actionSummary').textContent = cy.action_summary;
        document.getElementById('equityPct').textContent = cy.suggested_equity_pct;
        document.getElementById('cashPct').textContent = cy.suggested_cash_pct;
        document.getElementById('verifiedCnt').textContent = cy.verified_events_used;
        document.getElementById('blockedCnt').textContent = cy.blocked_unverified_events;
        document.getElementById('heatVal').textContent = `${cy.bubble_heat_score} / 100`;
        document.getElementById('heatBar').style.width = `${cy.bubble_heat_score}%`;
        document.getElementById('bottomVal').textContent = `${cy.bottom_fishing_score} / 100`;
        document.getElementById('bottomBar').style.width = `${cy.bottom_fishing_score}%`;
        document.getElementById('triggersList').innerHTML = (cy.triggers || []).map(t => `<li>${esc(t)}</li>`).join('');
      }

      // Company Quick Pills
      const pills = document.getElementById('companyPills');
      pills.innerHTML = Object.values(COMPANIES.dossiers || {}).slice(0, 12).map(d => `
        <button type="button" class="secondary" style="padding:5px 9px;font-size:0.78rem;" onclick="showCompany('${esc(d.entity.key)}')">${esc(d.entity.name.split(' ')[0])}</button>`).join('');

      // Market
      const mk = Object.values(OVERVIEW.market || {});
      document.getElementById('marketTable').innerHTML = mk.map(m => {
        const gap = m.ma200 ? (((m.price - m.ma200) / m.ma200) * 100).toFixed(1) + '%' : '-';
        const chgCls = (m.change_pct || 0) >= 0 ? 'pos' : 'neg';
        const ddCls = (m.drawdown_from_high_pct || 0) <= -20 ? 'neg' : '';
        return `<tr>
          <td><strong>${esc(m.symbol)}</strong></td>
          <td class="num">${m.price}</td>
          <td class="num ${chgCls}">${m.change_pct ?? '-'}%</td>
          <td class="num">${gap}</td>
          <td class="num ${ddCls}">${m.drawdown_from_high_pct ?? '-'}%</td>
        </tr>`;
      }).join('');

      // Macros
      document.getElementById('macroTable').innerHTML = Object.values(OVERVIEW.macros || {}).map(m => `
        <tr><td><strong>${esc(m.name)}</strong><div class="muted">${esc(m.notes || '')}</div></td><td class="num"><strong>${m.value}</strong> ${esc(m.unit)}</td><td class="muted">${esc((m.recorded_at||'').slice(0,10))}</td></tr>`).join('');

      // News
      document.getElementById('newsTable').innerHTML = (OVERVIEW.events || []).slice(0, 30).map(e => `
        <tr>
          <td><span class="badge ${esc(e.verdict)}">${esc(e.verdict)}</span></td>
          <td class="num">${e.confidence_score ?? '-'}</td>
          <td class="muted">${esc(e.domain)}</td>
          <td><a href="${esc(e.url)}" target="_blank" style="color:#93c5fd;text-decoration:none;font-weight:600;">${esc(e.title)}</a><div class="muted">${esc(e.reasoning || '')}</div></td>
        </tr>`).join('');

      renderAcademy();
      renderMotivationTools();
    }

    function getStreakState() {
      try { return JSON.parse(localStorage.getItem(LS_STREAK) || '{"days":0,"lastDate":"","bonusXp":0}'); }
      catch { return { days: 0, lastDate: '', bonusXp: 0 }; }
    }
    function getPreds() {
      try { return JSON.parse(localStorage.getItem(LS_PREDS) || '[]'); } catch { return []; }
    }
    function savePreds(arr) {
      try { localStorage.setItem(LS_PREDS, JSON.stringify(arr)); } catch {}
    }

    function renderMotivationTools() {
      // 1. My Why
      const why = localStorage.getItem(LS_WHY);
      if (why) document.getElementById('myWhyText').textContent = '「' + why + '」';

      // 2. Streak & Today's Socratic Prompt
      const st = getStreakState();
      document.getElementById('streakBadge').textContent = `🔥 連續 ${st.days} 天`;
      const dayIdx = new Date().getDate() % SOCRATIC_PROMPTS.length;
      document.getElementById('todayMicroPrompt').innerHTML = `💡 <strong>今日蘇格拉底提問</strong>：${esc(SOCRATIC_PROMPTS[dayIdx])}`;

      // 3. Prediction Bet List
      const preds = getPreds();
      const settled = preds.filter(p => p.outcome === 'WIN' || p.outcome === 'LOSS');
      const wins = settled.filter(p => p.outcome === 'WIN').length;
      const accText = settled.length ? `（目前開獎勝率：${Math.round((wins / settled.length) * 100)}%｜${wins}/${settled.length}）` : '';
      document.getElementById('predList').innerHTML = preds.length ?
        `<div class="muted">我的預測帳本 ${accText}</div>` + preds.map((p, idx) => `
          <div class="item-box ${p.outcome === 'WIN' ? 'done' : ''}">
            <div style="display:flex;justify-content:space-between;align-items:center;gap:6px;flex-wrap:wrap;">
              <div>
                <span class="badge ${p.outcome === 'WIN' ? 'PASS' : (p.outcome === 'LOSS' ? 'FAIL' : 'DEGRADED')}">${p.outcome === 'OPEN' ? '⏳ 待開獎' : (p.outcome === 'WIN' ? '🏆 預測命中' : '📘 復盤學習')}</span>
                <strong style="margin-left:5px;">${esc(p.claim)}</strong>
              </div>
              <span class="muted">${esc(p.date)}｜信心 ${p.conf}%</span>
            </div>
            <div class="muted" style="margin-top:4px;">理由：${esc(p.reason)}</div>
            ${p.outcome === 'OPEN' ? `<div style="display:flex;gap:6px;margin-top:7px;">
              <button type="button" style="padding:4px 9px;font-size:0.76rem;background:#16a34a;" onclick="settlePred(${idx}, 'WIN')">✅ 開獎命中 (+30XP)</button>
              <button type="button" class="secondary" style="padding:4px 9px;font-size:0.76rem;" onclick="settlePred(${idx}, 'LOSS')">📘 猜錯復盤 (+15XP)</button>
            </div>` : ''}
          </div>`).join('')
        : '<div class="muted" style="padding:6px;">尚未建立預測押注。寫下你的第一個 30 天市場預測，讓大腦進入主動思考模式！</div>';
    }

    function editMyWhy() {
      const cur = localStorage.getItem(LS_WHY) || '';
      const val = prompt('寫下你願意花兩年學習並追蹤 2029 週期的個人目標（例如：為自己賺到第一桶退休金、看懂全球科技財富轉移）：', cur);
      if (val !== null && val.trim()) {
        localStorage.setItem(LS_WHY, val.trim());
        document.getElementById('academyToast').textContent = '🎯 已鎖定你的 2029 戰略契約！每次打開都會提醒你為何而戰。';
        renderMotivationTools();
      }
    }

    function dailyCheckIn() {
      const today = new Date().toISOString().slice(0, 10);
      const st = getStreakState();
      if (st.lastDate === today) {
        document.getElementById('academyToast').textContent = '🔥 今天已經完成 3 分鐘打卡囉！明天見（不用勉強看太多，保持長跑節奏）。';
        return;
      }
      st.days += 1;
      st.lastDate = today;
      st.bonusXp = (st.bonusXp || 0) + 15;
      localStorage.setItem(LS_STREAK, JSON.stringify(st));
      document.getElementById('academyToast').textContent = `🔥 打卡成功！已連續堅持 ${st.days} 天（+15 XP）。`;
      renderAcademy();
      renderMotivationTools();
    }

    function addPrediction(e) {
      e.preventDefault();
      const claim = document.getElementById('predClaim').value.trim();
      const reason = document.getElementById('predReason').value.trim();
      const conf = parseInt(document.getElementById('predConf').value || '70', 10);
      const preds = getPreds();
      preds.unshift({ claim, reason, conf, date: new Date().toISOString().slice(0, 10), outcome: 'OPEN' });
      savePreds(preds);
      const st = getStreakState();
      st.bonusXp = (st.bonusXp || 0) + 20;
      localStorage.setItem(LS_STREAK, JSON.stringify(st));
      document.getElementById('predClaim').value = '';
      document.getElementById('predReason').value = '';
      document.getElementById('academyToast').textContent = '🎲 預測已入帳 (+20 XP)！記得 1-4 週後回來開獎復盤，猜錯復盤也有經驗值！';
      renderAcademy();
      renderMotivationTools();
    }

    function settlePred(idx, outcome) {
      const preds = getPreds();
      if (!preds[idx] || preds[idx].outcome !== 'OPEN') return;
      preds[idx].outcome = outcome;
      savePreds(preds);
      const gain = outcome === 'WIN' ? 30 : 15;
      const st = getStreakState();
      st.bonusXp = (st.bonusXp || 0) + gain;
      localStorage.setItem(LS_STREAK, JSON.stringify(st));
      document.getElementById('academyToast').textContent = outcome === 'WIN' ? `🏆 預測命中 (+${gain} XP)！你的市場直覺正在升級！` : `📘 誠實復盤錯誤是最快的成長 (+${gain} XP)！`;
      renderAcademy();
      renderMotivationTools();
    }

    async function copyShareBrief() {
      const cy = OVERVIEW && OVERVIEW.assessment;
      const msg = cy ?
        `📡【AI 2029 週期今日 3 句戰報】\n1. 目前階段：${cy.phase_label}\n2. 泡沫過熱指數 ${cy.bubble_heat_score}/100｜黃金抄底指數 ${cy.bottom_fishing_score}/100\n3. 今日核心依據：${(cy.triggers || ['常態觀察'])[0]}\n（你怎麼看這波 AI 週期？歡迎一起討論！）`
        : 'AI Bubble 2029 Radar 今日戰報';
      try {
        await navigator.clipboard.writeText(msg);
        document.getElementById('academyToast').textContent = '📤 已複製「3 句白話戰報」！貼給朋友或群組討論，用真人互動把動機放大 3 倍！';
      } catch {
        prompt('請複製以下 3 句戰報分享給朋友：', msg);
      }
    }

    function renderAcademy() {
      const ac = OVERVIEW.academy;
      if (!ac) return;
      const done = getLocalDone();
      // 合併後端已完成項目
      [...ac.quests, ...ac.guides, ...ac.quizzes].forEach(it => { if (it.completed) done.add(it.key); });

      let xp = (getStreakState().bonusXp || 0);
      [...ac.quests, ...ac.guides, ...ac.quizzes].forEach(it => { if (done.has(it.key)) xp += it.xp; });
      let cur = LEVELS[0], nextXp = LEVELS[1][0];
      LEVELS.forEach((l, i) => { if (xp >= l[0]) { cur = l; nextXp = LEVELS[i+1] ? LEVELS[i+1][0] : Math.max(xp, 700); } });

      document.getElementById('academyLevel').textContent = cur[1];
      document.getElementById('academyDesc').textContent = `${cur[2]}（已解鎖 ${done.size}/${ac.total_items}）`;
      document.getElementById('academyXp').textContent = `${xp} / ${nextXp} XP`;
      document.getElementById('academyXpBar').style.width = `${Math.min(100, Math.round((xp / nextXp) * 100))}%`;

      document.getElementById('tab-quests').innerHTML = ac.quests.map(q => {
        const ok = done.has(q.key);
        return `<div class="item-box ${ok ? 'done' : ''}">
          <div style="display:flex;justify-content:space-between;align-items:center;gap:8px;flex-wrap:wrap;">
            <div><span class="badge ${ok ? 'PASS' : 'DEGRADED'}">${esc(q.cadence)}</span> <strong style="margin-left:4px;">${esc(q.title)}</strong> <span class="muted">(+${q.xp}XP)</span></div>
            <div style="display:flex;gap:6px;align-items:center;">
              ${q.url ? `<a href="${esc(q.url)}" target="_blank" style="color:#93c5fd;font-size:0.8rem;text-decoration:none;">🔗 查資料</a>` : ''}
              <button class="${ok ? 'secondary' : ''}" onclick="markDone('${esc(q.key)}', ${q.xp})">${ok ? '✅ 已完成' : '完成領 XP'}</button>
            </div>
          </div>
          <div class="muted" style="margin-top:5px;">去哪找：${esc(q.where)}</div>
          <div style="font-size:0.84rem;margin-top:3px;">怎麼查：${esc(q.how)}</div>
        </div>`;
      }).join('');

      document.getElementById('tab-guides').innerHTML = ac.guides.map(g => {
        const ok = done.has(g.key);
        return `<div class="item-box ${ok ? 'done' : ''}">
          <div style="display:flex;justify-content:space-between;align-items:center;gap:8px;flex-wrap:wrap;">
            <div><span class="badge ${ok ? 'PASS' : 'DEGRADED'}">${esc(g.category)}</span> <strong style="margin-left:4px;">${esc(g.title)}</strong></div>
            <button class="${ok ? 'secondary' : ''}" onclick="markDone('${esc(g.key)}', ${g.xp})">${ok ? '✅ 已學會' : `我學會了 +${g.xp}XP`}</button>
          </div>
          <div class="guide-grid">
            <div class="guide-cell"><strong>📌 這是什麼？</strong><br>${esc(g.what)}</div>
            <div class="guide-cell"><strong>🔍 去哪裡找？</strong><br>${esc(g.where)}</div>
            <div class="guide-cell"><strong>🚦 怎麼讀？</strong><br>${esc(g.how_to_read)}</div>
            <div class="guide-cell"><strong>💡 代表什麼？</strong><br>${esc(g.why_it_matters)}</div>
          </div>
        </div>`;
      }).join('');

      document.getElementById('tab-quizzes').innerHTML = ac.quizzes.map(qz => {
        const ok = done.has(qz.key);
        return `<div class="item-box ${ok ? 'done' : ''}">
          <div><span class="badge ${ok ? 'PASS' : 'DEGRADED'}">${ok ? '✅ 已通關' : `實戰測驗 +${qz.xp}XP`}</span> <strong style="margin-left:4px;">${esc(qz.title)}</strong></div>
          <p style="margin:7px 0;font-size:0.86rem;">${esc(qz.scenario)}</p>
          ${qz.options.map((opt, idx) => `<button class="quiz-opt" onclick="tryQuiz('${esc(qz.key)}', ${idx})">${String.fromCharCode(65+idx)}. ${esc(opt)}</button>`).join('')}
          <div id="fb-${esc(qz.key)}" class="quiz-fb"></div>
        </div>`;
      }).join('');
    }

    function markDone(key, xp) {
      const done = getLocalDone();
      const isNew = !done.has(key);
      done.add(key);
      saveLocalDone(done);
      document.getElementById('academyToast').textContent = isNew ? `🎉 已解鎖並儲存進度！獲得 +${xp} XP` : '✅ 此項目已完成過！';
      renderAcademy();
    }

    function tryQuiz(key, idx) {
      const qz = OVERVIEW.academy.quizzes.find(q => q.key === key);
      if (!qz) return;
      const correct = idx === qz.correct_index;
      if (correct) {
        const done = getLocalDone();
        done.add(key);
        saveLocalDone(done);
        document.getElementById('academyToast').textContent = `🏆 判斷正確！獲得 +${qz.xp} XP`;
        renderAcademy();
      } else {
        document.getElementById('academyToast').textContent = '⚠️ 這個操作風險太高，看看下方解析再試一次！';
      }
      const fb = document.getElementById('fb-' + key);
      if (fb) {
        fb.style.display = 'block';
        fb.style.background = correct ? 'rgba(34,197,94,0.16)' : 'rgba(239,68,68,0.16)';
        fb.style.border = correct ? '1px solid rgba(34,197,94,0.45)' : '1px solid rgba(239,68,68,0.45)';
        fb.innerHTML = `<strong>${correct ? '🏆 判斷正確！' : '❌ 危險操作！'}</strong><div style="margin-top:4px;">${esc(qz.explanation)}</div>`;
      }
    }

    function switchTab(name, btn) {
      document.querySelectorAll('.tab-panel').forEach(p => p.classList.remove('active'));
      document.querySelectorAll('.tab-btn').forEach(b => b.classList.remove('active'));
      document.getElementById('tab-' + name).classList.add('active');
      if (btn) btn.classList.add('active');
    }

    function searchCompany(e) {
      e.preventDefault();
      const q = document.getElementById('companyInput').value.trim().toLowerCase();
      if (!q) return;
      const all = Object.values(COMPANIES.dossiers || {});
      const hit = all.find(d => {
        const ent = d.entity;
        return ent.key.toLowerCase() === q || ent.symbol.toLowerCase() === q ||
          (ent.aliases || []).some(a => a.includes(q) || q.includes(a)) ||
          ent.name.toLowerCase().includes(q);
      });
      if (hit) showCompany(hit.entity.key);
      else {
        const box = document.getElementById('companyResult');
        box.style.display = 'block';
        box.innerHTML = '<div class="neg">找不到符合的企業，請試試：海力士、NVDA、台積電、微軟、CoreWeave、OpenAI、韓美半導體、HD 現代電氣。</div>';
      }
    }

    function showCompany(key) {
      const d = COMPANIES.dossiers[key];
      if (!d) return;
      const ent = d.entity;
      document.getElementById('companyInput').value = ent.name;
      const m = d.market_snapshot;
      const supHtml = (d.suppliers || []).length ? d.suppliers.map(s => `<li><strong>${esc(s.supplier_name)}</strong> → ${esc(s.component)} <span class="badge DEGRADED">${esc(s.criticality)}</span></li>`).join('') : '<li class="muted">尚無紀錄</li>';
      const cusHtml = (d.customers || []).length ? d.customers.map(c => `<li><strong>${esc(c.customer_name)}</strong> ← ${esc(c.component)} <span class="badge HEALTHY">${esc(c.criticality)}</span></li>`).join('') : '<li class="muted">尚無紀錄</li>';
      const ctHtml = (d.contracts || []).length ? d.contracts.map(ct => `
        <div style="background:#121b2e;border:1px solid #1e2c47;border-radius:8px;padding:9px;margin-top:7px;">
          <span class="badge PASS">效期：${esc(ct.start_year || '?')} → ${esc(ct.end_year)}</span>
          <strong style="margin-left:4px;">${esc(ct.party_a_name)} × ${esc(ct.party_b_name)}｜${esc(ct.contract_title)}</strong>
          <div class="muted" style="margin-top:3px;">規模：${esc(ct.estimated_value)}</div>
          <div style="font-size:0.84rem;margin-top:3px;">${esc(ct.contract_scope)}</div>
        </div>`).join('') : '<div class="muted">尚無合約紀錄</div>';
      const box = document.getElementById('companyResult');
      box.style.display = 'block';
      box.innerHTML = `
        <div style="border-bottom:1px solid var(--border);padding-bottom:8px;margin-bottom:10px;">
          <strong style="font-size:1.05rem;">${esc(ent.name)}</strong> <span class="muted">(${esc(ent.symbol)}｜${esc(ent.country)})</span>
          <div class="muted">${esc(ent.role)}</div>
          <div style="margin-top:4px;font-size:0.85rem;">${m ? `📊 現價 <strong>${m.price}</strong>｜200MA ${m.ma200 ?? '-'}｜距52週高點 <strong>${m.drawdown_from_high_pct ?? '-'}%</strong>` : ''}</div>
        </div>
        <div class="grid-2">
          <div><strong>⬆️ 上游供應商</strong><ul class="triggers">${supHtml}</ul></div>
          <div><strong>⬇️ 下游客戶</strong><ul class="triggers">${cusHtml}</ul></div>
        </div>
        <div style="margin-top:12px;"><strong>📜 已簽合約與到期年份</strong>${ctHtml}</div>
      `;
    }

    function fmtMarketLine(sym) {
      const m = OVERVIEW && OVERVIEW.market && OVERVIEW.market[sym];
      if (!m) return `• ${sym}：尚無最新報價`;
      const gap = m.ma200 ? (((m.price - m.ma200) / m.ma200) * 100).toFixed(1) + '%' : 'N/A';
      const chg = m.change_pct != null ? (m.change_pct >= 0 ? '+' : '') + m.change_pct + '%' : '-';
      return `• ${sym}：現價 ${m.price}（日 ${chg}｜距 200MA ${gap}｜距 52 週高點 ${m.drawdown_from_high_pct ?? '-'}%）`;
    }

    function submitMobileAsk(e) {
      e.preventDefault();
      const q = document.getElementById('mobileAskInput').value.trim();
      if (!q) return;
      askMobile(q);
      document.getElementById('mobileAskInput').value = '';
    }

    function askMobile(q) {
      if (!OVERVIEW || !COMPANIES) return;
      const ql = q.toLowerCase();
      const sections = [];
      const sources = [];
      const cy = OVERVIEW.assessment;
      const sc = OVERVIEW.self_check;
      const mk = OVERVIEW.market || {};
      const mc = OVERVIEW.macros || {};
      const evs = OVERVIEW.events || [];

      if (sc && sc.overall_status === 'CRITICAL') {
        sections.push('⚠️【系統自檢警戒】目前自檢為 CRITICAL，以下數據僅供參考，請先修復系統異常。');
      }

      // 1. 偵測提及的企業（支援同時問多家）
      const allDossiers = Object.values(COMPANIES.dossiers || {});
      const matched = allDossiers.filter(d => {
        const ent = d.entity;
        return ql.includes(ent.key.toLowerCase()) || ql.includes(ent.symbol.toLowerCase()) ||
          (ent.aliases || []).some(a => ql.includes(a));
      });
      if (matched.length) {
        sources.push('企業供應鏈合約圖譜 + 即時報價');
        matched.slice(0, 3).forEach(d => {
          const ent = d.entity;
          const lines = [`【🔎 ${ent.name} (${ent.symbol}｜${ent.country})】`, `定位：${ent.role}`, fmtMarketLine(ent.symbol)];
          if (d.suppliers && d.suppliers.length) {
            lines.push('⬆️ 上游供應商：' + d.suppliers.slice(0, 5).map(s => `${s.supplier_name}(${s.component})`).join('；'));
          }
          if (d.customers && d.customers.length) {
            lines.push('⬇️ 下游客戶：' + d.customers.slice(0, 5).map(c => `${c.customer_name}(${c.component})`).join('；'));
          }
          if (d.contracts && d.contracts.length) {
            lines.push('📜 已簽合約與到期年份：');
            d.contracts.slice(0, 4).forEach(ct => {
              lines.push(`  - [${ct.start_year || '?'} → ${ct.end_year}] ${ct.party_a_name} × ${ct.party_b_name}：${ct.contract_title}（${ct.estimated_value}）`);
            });
          }
          sections.push(lines.join('\n'));
        });
      }

      // 2. 買賣／階段／泡沫／抄底
      if (['買','賣','抄底','逃頂','泡沫','階段','倉位','怎麼做','建議','現在','現況','buy','sell','bubble'].some(k => ql.includes(k))) {
        sources.push('四階段週期評估引擎');
        if (cy) {
          sections.push([
            `【📊 當前週期定位：${cy.phase_label}】`,
            `• 泡沫過熱指數：${cy.bubble_heat_score} / 100（≥68 警戒減碼、≥82 極端逃頂）`,
            `• 黃金抄底指數：${cy.bottom_fishing_score} / 100（≥65 且深跌＋恐慌退潮啟動）`,
            `• 建議倉位：風險資產 ${cy.suggested_equity_pct}｜現金 ${cy.suggested_cash_pct}`,
            `• 行動建議：${cy.action_summary}`,
            `• 客觀依據：${(cy.triggers || []).slice(0, 4).join('；')}`
          ].join('\n'));
        }
      }

      // 3. 韓國與韓元
      if (['韓','korea','krw','hbm','西學螞蟻','變壓器'].some(k => ql.includes(k))) {
        sources.push('美韓傳導鏈監控組');
        const lines = ['【🇰🇷 韓國傳導鏈即時判讀】'];
        ['000660.KS','005930.KS','042700.KS','267260.KS','EWY','KRW=X'].forEach(s => lines.push(fmtMarketLine(s)));
        if (mc.korea_hbm_and_retail_heat_index) lines.push(`• 韓國 HBM／西學螞蟻狂熱指數：${mc.korea_hbm_and_retail_heat_index.value}/100`);
        if (mk['KRW=X']) lines.push(`• 韓元防線判定：${mk['KRW=X'].price}（${mk['KRW=X'].price >= 1450 ? '⚠️ 已貶破 1450 外資提款警訊' : '✅ 尚在 1450 防線內'}）`);
        sections.push(lines.join('\n'));
      }

      // 4. 風險／利率／信用／政治／CEO
      if (['風險','危險','利率','債','vix','踩踏','羊群','政治','川普','trump','ceo','關稅','risk'].some(k => ql.includes(k))) {
        sources.push('利率/信用/AI羊群/政治風險雷達');
        const lines = ['【⚠️ 當前核心風險雷達】'];
        ['QQQ','^VIX','^TNX','HYG','CRWV'].forEach(s => lines.push(fmtMarketLine(s)));
        ['hyperscaler_capex_to_fcf','neocloud_debt_stress_index','political_policy_shock_index','ai_algo_herding_index'].forEach(k => {
          if (mc[k]) lines.push(`• ${mc[k].name}：${mc[k].value} ${mc[k].unit}`);
        });
        sections.push(lines.join('\n'));
      }

      // 5. 新聞／真假／健康／自檢
      if (['新聞','消息','真假','謠言','健康','自檢','核對','news','health'].some(k => ql.includes(k))) {
        sources.push('五層真偽查核 + 九大自檢');
        const okEvs = evs.filter(e => e.decision_firewall_pass);
        const blkEvs = evs.filter(e => !e.decision_firewall_pass);
        const lines = [
          '【🛡️ 新聞真偽查核與系統健康】',
          `• 收錄新聞 ${evs.length} 則：✅ 放行 ${okEvs.length} 則｜🛑 隔離觀察 ${blkEvs.length} 則`,
          sc ? `• 系統自檢：${sc.overall_status}（${sc.health_score}/100）` : ''
        ].filter(Boolean);
        if (okEvs.length) lines.push('• 已證實重點：' + okEvs.slice(0, 3).map(e => e.title).join('；'));
        else if (evs.length) lines.push('• 最新收錄（待交叉驗證）：' + evs.slice(0, 3).map(e => e.title).join('；'));
        sections.push(lines.join('\n'));
      }

      // 兜底綜合簡報
      if (!sections.length) {
        sources.push('全系統綜合即時簡報');
        const lines = ['【📡 全系統綜合即時簡報】'];
        if (cy) lines.push(`• 階段：${cy.phase_label}（過熱 ${cy.bubble_heat_score}/100｜抄底 ${cy.bottom_fishing_score}/100）`);
        ['QQQ','NVDA','^VIX','^TNX','000660.KS','KRW=X'].forEach(s => { if (mk[s]) lines.push(fmtMarketLine(s)); });
        lines.push('💡 可試著問更具體的問題：例如「海力士合約簽到幾年？」、「現在最大風險是什麼？」、「韓國現在怎麼樣？」');
        sections.push(lines.join('\n'));
      }

      const hist = document.getElementById('mobileAskHistory');
      const card = document.createElement('div');
      card.className = 'item-box';
      card.innerHTML = `
        <div style="font-weight:700;color:#86efac;margin-bottom:5px;">🙋 ${esc(q)}</div>
        <pre style="margin:0;white-space:pre-wrap;font-family:inherit;font-size:0.84rem;line-height:1.55;color:var(--text);">${esc(sections.join('\n\n'))}</pre>
        <div class="muted" style="margin-top:6px;">📎 數據來源：${esc([...new Set(sources)].join('、'))}</div>
      `;
      hist.prepend(card);
    }

    function quickFactCheck(e) {
      e.preventDefault();
      const title = document.getElementById('qTitle').value.trim();
      const url = document.getElementById('qUrl').value.trim();
      let host = 'unknown';
      try { host = new URL(url).hostname.replace(/^www\./, '').toLowerCase(); } catch {}
      const match = arr => arr.some(d => host === d || host.endsWith('.' + d));
      const flags = CLICKBAIT.filter(k => title.toLowerCase().includes(k.toLowerCase()));
      let tier = '未知來源', score = 20, verdict = 'UNVERIFIED', pass = false;
      if (match(T1_DOMAINS)) { tier = 'Tier 1 官方／一級權威'; score = 80; verdict = 'VERIFIED'; pass = true; }
      else if (match(T2_DOMAINS)) { tier = 'Tier 2 主流財經（需第二來源印證）'; score = 45; verdict = 'UNVERIFIED'; }
      else if (match(T3_DOMAINS)) { tier = 'Tier 3 社群／自媒體（強制隔離）'; score = 15; verdict = flags.length ? 'LIKELY_FAKE' : 'UNVERIFIED'; }
      score = Math.max(0, score - flags.length * 15);
      if (flags.length >= 2 && !match(T1_DOMAINS)) { verdict = 'LIKELY_FAKE'; pass = false; }
      const box = document.getElementById('qResult');
      box.style.display = 'block';
      box.innerHTML = `
        <div><strong>快篩結果：</strong><span class="badge ${verdict}">${verdict}</span>　信心分 <strong>${score}/100</strong>　${pass ? '<span class="pos">✅ 可信官方來源</span>' : '<span class="neg">🛑 隔離觀察，切勿單憑此消息操作</span>'}</div>
        <div class="muted" style="margin-top:4px;">網域：${esc(host)}（${tier}）${flags.length ? '｜⚠️ 偵測煽動詞：' + esc(flags.join(', ')) : ''}</div>
      `;
    }

    init().catch(err => {
      document.getElementById('syncTime').textContent = '載入失敗：' + err;
    });
  </script>
</body>
</html>
"""


def export_static_site(db: RadarDB, config: dict[str, Any], out_dir: Path | str | None = None) -> dict[str, Any]:
    """將完整資料庫匯出為手機響應式靜態網站 (docs/index.html + docs/data/*.json)。"""
    target_dir = Path(out_dir) if out_dir else (PROJECT_ROOT / "docs")
    data_dir = target_dir / "data"
    data_dir.mkdir(parents=True, exist_ok=True)

    seed_knowledge_graph(db)

    overview = {
        "exported_at": utc_now_iso(),
        "assessment": db.get_latest_cycle_assessment(),
        "self_check": db.get_latest_self_check(),
        "market": db.get_latest_market_snapshots(),
        "macros": db.get_latest_macro_indicators(),
        "events": db.get_recent_events_with_checks(limit=60),
        "ceo_decisions": db.get_recent_ceo_decisions(limit=25),
        "political_events": db.get_recent_political_events(limit=25),
        "academy": get_academy_state(db),
        "ingestion_audits": db.get_recent_ingestion_audits(limit=25),
        "journal": db.get_journal_entries(limit=20),
    }

    dossiers = {}
    for key in ENTITY_DIRECTORY:
        dossiers[key] = query_company_dossier(db, key)
    companies = {
        "exported_at": utc_now_iso(),
        "dossiers": dossiers,
    }

    (data_dir / "overview.json").write_text(
        json.dumps(overview, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    (data_dir / "companies.json").write_text(
        json.dumps(companies, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    (target_dir / "index.html").write_text(MOBILE_HTML_TEMPLATE, encoding="utf-8")

    return {
        "out_dir": str(target_dir),
        "market_count": len(overview["market"]),
        "events_count": len(overview["events"]),
        "companies_count": len(dossiers),
    }
