#!/bin/bash
# 移除 macOS launchd 每日自動更新排程

set -euo pipefail

PLIST_NAME="com.jooyoun.aibubble2029.daily"
PLIST_PATH="$HOME/Library/LaunchAgents/${PLIST_NAME}.plist"

if [ -f "$PLIST_PATH" ]; then
  launchctl unload "$PLIST_PATH" 2>/dev/null || true
  rm -f "$PLIST_PATH"
  echo "✅ 已移除排程：${PLIST_NAME}"
else
  echo "ℹ️ 尚未安裝排程（找不到 ${PLIST_PATH}）。"
fi
