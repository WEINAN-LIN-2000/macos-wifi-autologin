#!/bin/bash
# 卸载 libwifi：停掉定时任务、删除脚本与 plist。配置文件默认保留。
set -uo pipefail

LABEL="com.github.libwifi"
BIN_DIR="$HOME/bin"
LA_DIR="$HOME/Library/LaunchAgents"
PLIST="$LA_DIR/$LABEL.plist"
CONFIG_DIR="$HOME/.config/libwifi"

launchctl bootout "gui/$(id -u)/$LABEL" 2>/dev/null || true
rm -f "$PLIST"
rm -f "$BIN_DIR/libwifi" "$BIN_DIR/libwifi-login.py"
rm -rf "$HOME/Library/Logs/libwifi-portal"
rm -f "$HOME/Library/Logs/.libwifi.lock" "$HOME/Library/Logs/.libwifi.browser"

echo "已停止定时任务并删除脚本。"
echo "日志保留在 ~/Library/Logs/libwifi.log"
echo "配置保留在 $CONFIG_DIR（含账号密码，如果不再需要请手动删除）："
echo "    rm -rf $CONFIG_DIR"
