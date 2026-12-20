# AI Bubble 2029 Radar｜2029 AI 泡沫長週期預警、訊息真偽查核與自我檢測系統

- **📱 手機／線上隨時查看網址**：https://aok7582.github.io/ai-bubble-2029-radar/ （每天 07:00 雲端自動更新，支援手機加入主畫面、查詢海力士等供應鏈合約、玩指揮官學院）
- **💻 GitHub 專案倉庫**：https://github.com/aok7582/ai-bubble-2029-radar

本專案是專為**長達兩年以上（2026–2030+）週期投資追蹤**所打造的本機監控、真偽查核與風險預警系統，核心追蹤架構源自 YouTube 訪談：
- 參考影片：[《2029泡沫，8個月後我更堅定了｜王欽文對話王煜全》](https://www.youtube.com/watch?v=B1IqqyGrIp4)

> **核心設計哲學**：
> 1. **不迷信單一日曆年份（防刻舟求劍）**：2029 僅是技術革命週期推估錨點，系統綜合評估 **市場量化（均線乖離/回撤/VIX）＋ 債市利率與信用（美債10年殖利率/高收益債）＋ 能源電力與台股供應鏈 ＋ 產業底層（Capex/FCF、Neocloud 算力債、Token 成本）＋ 政治政策（川普關稅/出口管制/聯準會干預/台海地緣）＋ 10 大科技巨頭 CEO 關鍵決策**。
> 2. **零外部套件相依**：全程使用 Python 標準函式庫 + SQLite，確保未來兩年以上不會因為第三方套件升級或失效而無法運行。
> 3. **五層訊息真偽查核與決策隔離牆**：無論是一般新聞、政治傳聞（如社群截圖）或 CEO 言論，未經官方一級來源（SEC / 白宮 / 商務部 / 聯準會）或至少 2 個獨立高可信媒體印證者，一律強制隔離，**絕不允許汙染投資週期評分**。
> 4. **九大自動化自我檢測與 Fail-Safe 安全鎖**：每次巡檢皆會自我檢查資料庫完整性、數據異常、API 漂移、隔離牆漏洞與演算法回歸測試；若自檢出現 `CRITICAL`，系統會**自動鎖定投資建議**。

---

## 一、系統完整評估維度（v2.0 全方位模型）

1. **市場基準、利率與信用壓力**：`QQQ`、`^VIX`、`^TNX`（美國 10 年期公債殖利率）、`HYG`（美國高收益債 ETF，反映 Neocloud 再融資環境）
2. **算力賣水人與台股先行供應鏈**：`NVDA`、`TSM`、`AVGO`、`2317.TW`（鴻海）、`2382.TW`（廣達）
3. **AI 能源與核電瓶頸**：`CEG`（Constellation Energy）、`VST`（Vistra Energy）
4. **雲端巨頭與泡沫後終極抄底候選**：`MSFT`、`GOOGL`、`AMZN`、`META`、`AAPL`、`TSLA`、`PLTR`
5. **Neocloud 高槓桿風險風向標**：`CRWV`、`NBIS`、`SMCI`、`ORCL`
6. **四大產業與政策底層指標**：`Capex/FCF 比`、`Neocloud 算力債風險指數`、`Token 推理成本年降幅`、`政治與政策衝擊指數`
7. **政治與地緣政策專區**：川普關稅與晶片出口管制、聯準會利率與獨立性干預、美國 AI 鬆綁與反壟斷、台海與美韓半導體政策風險（自動抓取 CNBC Politics RSS，並強制走 5 層真偽查核）
8. **10 大科技巨頭 CEO 關鍵決策專區**：黃仁勳 (`NVDA`)、Satya Nadella (`MSFT`)、Sundar Pichai (`GOOGL`)、Mark Zuckerberg (`META`)、Andy Jassy (`AMZN`)、Tim Cook (`AAPL`)、Elon Musk (`TSLA/xAI`)、Sam Altman (`OpenAI`)、Dario Amodei (`Anthropic`)、Larry Ellison (`ORCL`) — 追蹤加碼/縮減 Capex、取消資料中心租約、高管減持、商業化閉環突破（自動走 5 層真偽查核）
9. **🇰🇷 韓國傳導與全球情緒指標（美韓連動）**：`000660.KS`（SK 海力士 HBM）、`005930.KS`（三星電子）、`042700.KS`（韓美半導體）、`267260.KS`（HD 現代電氣輸美變壓器）、`298040.KS`（曉星重工業）、`EWY`（韓國 ETF）、`KRW=X`（美元兌韓元外資提款機警報）與 `韓國 HBM 與西學螞蟻美股槓桿狂熱指數`
10. **🤖 美國機構 AI 量化羊群踩踏共振偵測**：監控 `ai_algo_herding_index` 以及美韓核心 AI 股同日齊挫逾 4% 的毫秒級演算法同步踩踏訊號
11. **🎮 2029 投資指揮官學院（遊戲化實戰學習）**：內建 **Lv.1～Lv.5 等級與經驗值 (XP)**、**每日／每 10 天／每週／每季實戰偵察任務**（附官方來源直達連結）、**7 大數據白話百科（這是什麼／去哪裡找／紅黃綠燈怎麼讀／代表什麼意義）** 與 **4 道實戰情境模擬測驗**，不排除任何訊息，帶您邊玩邊練出獨立判斷力！

> 完整 9 大產業層級與美・台・韓・日歐核心公司清單，請參閱 **[`docs/INDUSTRY_MAP.md`](docs/INDUSTRY_MAP.md)**。

---

## 一、系統架構與核心模組

| 模組檔案 | 功能說明 |
| :--- | :--- |
| `config/radar_config.json` | 監控標的清單（算力基建／雲端巨頭／Neocloud 槓桿風向標／泡沫後抄底候選）、四級信源白名單與黑名單、週期閾值、自檢參數 |
| `src/radar/db.py` | SQLite 持久化資料庫管理與自動滾動備份（保留最新 14 份備份於 `data/backups/`） |
| `src/radar/fact_checker.py` | **五層訊息真偽查核引擎**：信源分級、72 小時跨源獨立交叉驗證、中英文煽動/標題黨偵測、正反矛盾衝突偵測 (`DISPUTED`)、決策隔離牆 |
| `src/radar/data_fetcher.py` | 免費公開資料抓取器（Yahoo Finance 1 年期日線計算 50/200 日均線與 52 週回撤 + 主流科技財經 RSS），並記錄每次抓取延遲與成功率 |
| `src/radar/cycle_engine.py` | **四階段週期狀態機**與雙核心指數（泡沫過熱指數 0–100、黃金抄底指數 0–100） |
| `src/radar/self_check.py` | **自我檢測引擎**：DB 完整性、規則一致性、報價/宏觀新鮮度 SLA、離群值偵測、資料源漂移偵測、隔離牆審計、4 情境回歸自測、滾動備份 |
| `src/radar/web_server.py` & `dashboard.html` | 本機繁體中文互動式儀表板（含即時「訊息真偽查核台」、產業指標更新、論點修正日誌） |
| `run_radar.py` | 一鍵命令列入口（免設 `PYTHONPATH`） |

---

## 二、四階段投資週期邏輯（如何達成先佈局 → 泡沫前賣出 → 泡沫後抄底）

1. **第一階段：應用擴散與佈局乘浪期 (`PHASE_1_ACCUMULATE`)**
   - 特徵：AI 從 AIGC 走向 Agent 擴散，估值尚未全面過熱。
   - 策略：順勢分批佈局核心 AI 算力與應用領袖，保留 20%–35% 機動現金。
2. **第二階段：泡沫加速／極度狂熱逃頂期 (`PHASE_2_EUPHORIA`)**
   - 觸發條件：泡沫過熱指數 ≥ 68（警戒）或 ≥ 82（極端）——例如 QQQ/NVDA 遠超 200 日均線、VIX 極度自滿、巨頭 Capex/FCF 嚴重惡化、Neocloud 高槓桿風險升溫。
   - 策略：啟動「越漲越賣」分批鎖利撤退，將現金／短債比例拉高至 40%–75%，準備抄底彈藥。
3. **第三階段：泡沫破裂與風險出清期 (`PHASE_3_CRASH`)**
   - 觸發條件：QQQ 距高點回撤逾 22% 或經證實的違約/砍單連環爆且 VIX ≥ 32。
   - 策略：**嚴格防守、現金為王（70%–85%）**，嚴禁在恐慌高峰盲目接飛刀。
4. **第四階段：泡沫出清與黃金抄底期 (`PHASE_4_BOTTOM_FISHING`)**
   - 觸發條件：深度回撤出清 + 恐慌 VIX 回落企穩 + Token 推理成本大幅下降（≥ 60%）使應用閉環毛利反轉 + 抄底指數 ≥ 65。
   - 策略：分 4–6 批抄底具備**「大模型 + 終端入口 + 服務閉環」**的終極贏家候選（如 GOOGL、AAPL、MSFT、TSLA、PLTR）。

---

## 三、環境需求

- macOS / Linux / Windows
- **Python 3.10 以上**（本機已驗證 Python 3.14，**無需安裝任何 pip 套件**）

---

## 四、如何執行（完整步驟）

請先打開終端機並進入本專案目錄：

```bash
cd /Users/jooyoun/.gemini/antigravity/scratch/ai-bubble-2029-radar
```

### 步驟 1：初始化系統（首次使用執行一次）
建立 SQLite 資料庫、初始化 3 項產業基準指標，並執行第一次自我檢測與週期評估：

```bash
python3 run_radar.py init
```

### 步驟 2：抓取最新市場報價與新聞，並自動執行每日巡檢
（需要連網；會抓取 QQQ、NVDA、MSFT、GOOGL、AMZN、META、AAPL、TSLA、CRWV、NBIS、SMCI、^VIX 等報價與 RSS 新聞，並自動跑 5 層真偽查核、自我檢測、滾動備份與週期評估）

```bash
python3 run_radar.py run-daily
```

### 步驟 3：啟動本機視覺化監控儀表板（推薦日常使用）

```bash
python3 run_radar.py serve --port 8789
```

啟動後，請用瀏覽器開啟：
- **http://127.0.0.1:8789**

在網頁介面中您可以：
- 查看當前階段、泡沫過熱指數與黃金抄底指數
- 在**「訊息真偽查核台」**直接貼上任何新聞標題與網址，立即進行 5 層真偽查核
- 查看 9 項系統自我檢測燈號（`HEALTHY` / `DEGRADED` / `CRITICAL`）
- 每季財報後直接更新 Capex/FCF、Neocloud 槓桿指數與 Token 成本降幅
- 記錄 2026–2030+ 的論點里程碑、操作紀錄與反證日誌

### 步驟 4：單獨使用命令列功能

```bash
# 一鍵查詢任一企業的上游供應商、下游客戶、已簽合約到期年份與相關新聞
python3 run_radar.py query "海力士"
python3 run_radar.py query "NVDA"
python3 run_radar.py query "微軟"

# 單獨查核一則網路消息或新聞的真偽
python3 run_radar.py verify \
  --title "CoreWeave faces rising GPU debt refinancing pressure" \
  --url "https://www.reuters.com/technology/coreweave-debt/" \
  --summary "Neocloud leverage draws scrutiny"

# 單獨執行系統 9 大自我檢測與資料庫備份
python3 run_radar.py self-check

# 單獨重新計算週期評估
python3 run_radar.py assess

# 執行完整自動化測試套件（確認程式邏輯 100% 正常）
python3 -m unittest discover -s tests -v
```

---

## 五、兩年以上「每天自動更新＋先核對再入庫」排程設定（macOS 推薦）

系統每次執行 `run-daily` 都會嚴格執行 **五段式自動流水線**：
1. 搜集最新美・台・韓市場報價與科技／政治 RSS 新聞
2. **入庫前核對關卡 (`PreIngestionGate`)**：先檢查價格合理性、時間戳、是否異常跳空（±60% 疑似拆股或 API 錯亂）與網址完整度，**異常資料直接攔截並寫入 `ingestion_audit`，絕不汙染正式資料庫**
3. **五層訊息真偽查核**：通過格式核對的新聞送交信源分級＋跨源交叉驗證＋矛盾偵測
4. **九大系統自我檢測＋SQLite 滾動備份**
5. **重新計算雙核心指數與週期階段**

### 一鍵安裝 macOS 原生每日排程（`launchd`，休眠喚醒自動補跑）

```bash
cd /Users/jooyoun/.gemini/antigravity/scratch/ai-bubble-2029-radar
bash scripts/install_daily_schedule.sh
```

- 預設於**每天早上 07:00** 自動執行；若電腦當時在休眠，**喚醒後會自動補跑**，確保兩年以上不漏任何一天！
- 立即手動測試排程：`launchctl start com.jooyoun.aibubble2029.daily`
- 隨時移除排程：`bash scripts/uninstall_daily_schedule.sh`
- 也可以在網頁儀表板右上角直接點擊 **「📡 立即抓取並核對入庫」**，並在頁面下方查看完整的 **「入庫前資料核對稽核紀錄」**。

> 您也可以在 Antigravity 對話中使用 `/schedule` 建立額外的定期巡檢提醒。

---

## 六、免責聲明

本系統屬於**個人數據監控、訊息防偽查核與風險預警輔助工具**，不構成任何財務或投資建議。金融市場存在高度不確定性，任何模型皆無法保證精準預測最高點或最低點，請務必分批操作並嚴格控管個人風險。
