#!/bin/bash
# 一条命令完成安装：克隆仓库到 ~/.libwifi-src 并执行 install.sh。
# 用法：bash bootstrap.sh [目标目录]
set -euo pipefail

REPO_URL="${LIBWIFI_REPO_URL:-https://github.com/WEINAN-LIN-2000/library-wifi-autologin.git}"
DEST="${1:-$HOME/.libwifi-src}"

if [[ "$(uname -s)" != "Darwin" ]]; then
  echo "这个脚本只支持 macOS。" >&2
  exit 1
fi

if [[ -d "$DEST/.git" ]]; then
  echo "更新已有仓库：$DEST"
  git -C "$DEST" pull --ff-only
else
  echo "克隆仓库到：$DEST"
  git clone --depth 1 "$REPO_URL" "$DEST"
fi

exec bash "$DEST/install.sh"
