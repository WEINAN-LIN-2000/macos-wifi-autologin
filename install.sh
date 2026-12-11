#!/bin/bash
# 安装 libwifi：脚本装到 ~/bin，配置装到 ~/.config/libwifi，
# 并注册 launchd 定时任务（每 30 秒检查一次，唤醒后立即检查一次）。
set -euo pipefail

LABEL="com.github.libwifi"
REPO_DIR="$(cd "$(dirname "$0")" && pwd)"
BIN_DIR="$HOME/bin"
CONFIG_DIR="$HOME/.config/libwifi"
CONFIG="$CONFIG_DIR/config"
LA_DIR="$HOME/Library/LaunchAgents"
PLIST="$LA_DIR/$LABEL.plist"
LOG_DIR="$HOME/Library/Logs"

if [[ "$(uname -s)" != "Darwin" ]]; then
  echo "这个脚本只支持 macOS。" >&2
  exit 1
fi
if [[ ! -x /usr/bin/python3 ]]; then
  echo "找不到 /usr/bin/python3（需要系统自带 python3）。" >&2
  exit 1
fi

mkdir -p "$BIN_DIR" "$CONFIG_DIR" "$LA_DIR" "$LOG_DIR"

install -m 700 "$REPO_DIR/bin/libwifi" "$BIN_DIR/libwifi"
install -m 700 "$REPO_DIR/bin/libwifi-login.py" "$BIN_DIR/libwifi-login.py"

if [[ ! -f "$CONFIG" ]]; then
  cp "$REPO_DIR/config.example" "$CONFIG"
  chmod 600 "$CONFIG"
  echo "已生成配置文件：$CONFIG"
  echo "请先填写账号密码，再启用定时任务。"
else
  chmod 600 "$CONFIG" || true
  echo "沿用已有配置：$CONFIG"
fi

cat > "$PLIST" <<EOF
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
    <key>Label</key>
    <string>$LABEL</string>
    <key>ProgramArguments</key>
    <array>
        <string>/bin/zsh</string>
        <string>$BIN_DIR/libwifi</string>
    </array>
    <key>RunAtLoad</key>
    <true/>
    <key>StartInterval</key>
    <integer>30</integer>
    <key>ProcessType</key>
    <string>Background</string>
    <key>StandardOutPath</key>
    <string>$LOG_DIR/libwifi.job.out</string>
    <key>StandardErrorPath</key>
    <string>$LOG_DIR/libwifi.job.err</string>
</dict>
</plist>
EOF

launchctl bootout "gui/$(id -u)/$LABEL" 2>/dev/null || true
launchctl bootstrap "gui/$(id -u)" "$PLIST"
launchctl enable "gui/$(id -u)/$LABEL"

cat <<EOF

安装完成。

  配置：$CONFIG
  脚本：$BIN_DIR/libwifi、$BIN_DIR/libwifi-login.py
  日志：$LOG_DIR/libwifi.log

下一步：
  1. 编辑配置填好账号密码：open -e $CONFIG
  2. 手动试跑一次：zsh $BIN_DIR/libwifi --debug
  3. 看日志：tail -f $LOG_DIR/libwifi.log

卸载：bash "$REPO_DIR/uninstall.sh"
EOF
