#!/bin/bash
# 安裝 macOS launchd 每日自動更新排程（每天早上 07:00 自動執行：搜集 → 入庫前核對 → 五層真偽查核 → 九大自檢 → 週期評估）
# 優點：若 Mac 在 07:00 處於休眠狀態，喚醒後會自動補跑，不會漏掉任何一天！

set -euo pipefail

PROJECT_DIR="$(cd "$(dirname "$0")/.." && pwd)"
PYTHON_BIN="$(which python3)"
PLIST_NAME="com.jooyoun.aibubble2029.daily"
PLIST_PATH="$HOME/Library/LaunchAgents/${PLIST_NAME}.plist"
LOG_OUT="${PROJECT_DIR}/logs/daily_stdout.log"
LOG_ERR="${PROJECT_DIR}/logs/daily_stderr.log"

mkdir -p "$HOME/Library/LaunchAgents" "${PROJECT_DIR}/logs"

cat > "$PLIST_PATH" <<EOF
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
  <key>Label</key>
  <string>${PLIST_NAME}</string>

  <key>ProgramArguments</key>
  <array>
    <string>${PYTHON_BIN}</string>
    <string>${PROJECT_DIR}/run_radar.py</string>
    <string>run-daily</string>
  </array>

  <key>WorkingDirectory</key>
  <string>${PROJECT_DIR}</string>

  <key>StartCalendarInterval</key>
  <dict>
    <key>Hour</key>
    <integer>7</integer>
    <key>Minute</key>
    <integer>0</integer>
  </dict>

  <key>StandardOutPath</key>
  <string>${LOG_OUT}</string>
  <key>StandardErrorPath</key>
  <string>${LOG_ERR}</string>

  <key>RunAtLoad</key>
  <false/>
</dict>
</plist>
EOF

launchctl unload "$PLIST_PATH" 2>/dev/null || true
launchctl load "$PLIST_PATH"

echo "✅ 已安裝 macOS 每日自動更新排程：${PLIST_NAME}"
echo "   執行時間：每天 07:00（若休眠則於喚醒後自動補跑）"
echo "   紀錄檔案：${LOG_OUT}"
echo "   立即測試執行一次：launchctl start ${PLIST_NAME}"
