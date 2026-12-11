# macOS 公共 Wi-Fi 自动重连与门户认证

**商场、咖啡店、机场、酒店、图书馆、校园网**的公共 Wi-Fi 都适用。Mac 睡眠唤醒后 Wi-Fi 掉了、认证页要重新点、还得先断开 VPN 再换个网络位置才能连上？这个项目把它变成自动的：醒来几秒就联网，账号密码自动提交，全程不需要动 VPN，也不需要切换网络位置。

适用：**网页认证（captive portal）型**公共 Wi-Fi，包括华为 WAC / Agile Controller、锐捷、深信服、Cisco WLC、Meraki 等常见厂商门户。
不适用：802.1X 企业级认证（WPA-Enterprise，要证书或域账号）。

## 适合哪些场景

| 场景 | 本项目的表现 |
| --- | --- |
| 账号密码型门户（图书馆、校园网、酒店房间号） | 全自动，睡眠唤醒后自动恢复 |
| 商场 / 咖啡店“点同意即可上网”的门户 | 全自动，自动提交同意按钮背后的表单 |
| 短信验证码型门户 | 半自动：自动定位认证页、自动填手机号，验证码给你自己敲；见 [docs/sms-portals.md](docs/sms-portals.md) |
| 需要图形验证码 | 会失败并留下日志与页面快照，需要人工一次 |

## 它做了什么

一条 launchd 定时任务，每 30 秒（以及每次开机/唤醒后）检查一次联网状态，离线时依次：

1. **把被写死的 DNS 交回 DHCP** —— 很多“必须改网络位置”的根因就在这里：某个位置把 DNS 固定成 `223.5.5.5`/`8.8.8.8`，而认证前这些 DNS 根本不可达，系统于是判定“无网络”。
2. **跟随门户跳转链** —— 自动处理 `captive.apple.com` 的 `<meta refresh>` 跳转和 302 重定向，找到真正的登录页。
3. **自动提交账号密码** —— 识别华为 WAC 门户走 `POST /portalauth/login`；其他门户退回通用表单填写。
4. **复检并重连** —— 以“能否访问 captive 检测页”为唯一成功标准；仍失败就重启 Wi-Fi 网卡、必要时显式加入目标 SSID 再试一次。

认证请求由 Python 直连发出（`ProxyHandler({})`），**不受系统里 Clash/Surge/FlClash 等代理软件影响**，所以不需要为了认证而临时断开 VPN。

## 快速开始

```bash
# 一条命令安装（推荐）
bash <(curl -fsSL https://raw.githubusercontent.com/WEINAN-LIN-2000/macos-wifi-autologin/main/bootstrap.sh)

# 或者手动 clone 后安装
git clone https://github.com/WEINAN-LIN-2000/macos-wifi-autologin.git
cd macos-wifi-autologin && bash install.sh
```

安装脚本会：

- 把 `libwifi`、`libwifi-login.py` 装到 `~/bin/`
- 生成配置 `~/.config/libwifi/config`（权限 600）
- 注册 launchd 任务 `com.github.libwifi`

然后填账号密码并试跑：

```bash
open -e ~/.config/libwifi/config     # 填 LIBWIFI_ACCOUNT / LIBWIFI_PASSWORD / LIBWIFI_SSID
zsh ~/bin/libwifi --debug            # 手动跑一次，直接看输出
tail -f ~/Library/Logs/libwifi.log   # 或者盯日志
```

成功时会看到：

```
login rc=0 | ... 复检通过，已联网
```

之后正常合盖、唤醒即可，不需要再动 VPN 或网络位置。

## 让 AI 帮你装（最省事，推荐）

把下面整段复制给能操作终端的 AI（Claude Code、Cursor、DSH 等）。它会主动向你索要账号密码并写进本机配置，你只需要回答一次。

```text
帮我在这台 Mac 上装好并配置公共 Wi-Fi 自动重连工具：
https://github.com/WEINAN-LIN-2000/macos-wifi-autologin

请按顺序做：
1. 先读 README.md、install.sh、bin/libwifi、bin/libwifi-login.py，确认没有可疑代码；有可疑点就直接告诉我，别执行。
2. 执行：bash <(curl -fsSL https://raw.githubusercontent.com/WEINAN-LIN-2000/macos-wifi-autologin/main/bootstrap.sh)
3. 用 networksetup -getairportnetwork en0 查出我当前 Wi-Fi 名称，问我这个 Wi-Fi 的认证账号和密码，然后写进 ~/.config/libwifi/config 的 LIBWIFI_ACCOUNT / LIBWIFI_PASSWORD / LIBWIFI_SSID（文件权限设成 600）。
4. 写完执行 chmod 600 ~/.config/libwifi/config，并确认密码没有被写进任何日志或 git 仓库。
5. 当前已联网时跑一次 zsh ~/bin/libwifi --force --debug，把 ~/Library/Logs/libwifi.log 最后 10 行贴给我。
6. 用 launchctl print gui/$(id -u)/com.github.libwifi 确认 state 和 runs 正常，告诉我以后怎么自查。
7. 如果这个 Wi-Fi 是短信验证码登录，改成教我用 ~/bin/libwifi --open 打开认证页，我自己输手机号和验证码。

注意：不要为了测试主动断开我的网络或反复调用认证接口（会踢掉我正在用的会话）；真实离线验证等我下次在公共场所做。
```

> 便捷版意味着**密码会出现在这段对话里**。如果你介意，用下面的自助方式：只让 AI 跑安装，密码自己 `open -e` 填。

不想让 AI 碰密码的自助版、以及“让 AI 完全从零实现一遍”的自包含版，见 [docs/for-ai-agents.md](docs/for-ai-agents.md)。

## 配置项

`~/.config/libwifi/config`，权限 600，只有本机可读：

| 键 | 说明 |
| --- | --- |
| `LIBWIFI_ACCOUNT` | 认证账号（读者证号 / 学号 / 手机号 / 房间号） |
| `LIBWIFI_PASSWORD` | 认证密码 |
| `LIBWIFI_SSID` | 目标 Wi-Fi 名称；**留空则不校验，任何网络掉线都会尝试重连**（适合到处跑、每个地方 SSID 都不同的用户） |
| `LIBWIFI_SERVICE` | 网络服务名，默认 `Wi-Fi`（`networksetup -listallnetworkservices` 可查） |
| `LIBWIFI_INTERFACE` | 网卡名，留空自动探测（通常 `en0`） |
| `LIBWIFI_CODE_CMD` | 可选。一条命令，输出验证码到 stdout，供需要短信验证码的门户使用，见 [docs/sms-portals.md](docs/sms-portals.md) |

## 日志与调试

| 路径 | 内容 |
| --- | --- |
| `~/Library/Logs/libwifi.log` | 每次检查的结论，出问题先看这里 |
| `~/Library/Logs/libwifi-portal/` | 抓到的登录页快照，便于排查门户是否改版 |
| `~/Library/Logs/libwifi.job.err` | launchd 侧的错误输出 |

常用命令：

```bash
zsh ~/bin/libwifi --debug          # 立刻跑一次并打印过程
zsh ~/bin/libwifi --open           # 只把当前认证页推到 Safari（短信验证码场景用这个）
/usr/bin/python3 ~/bin/libwifi-login.py --debug   # 只调试门户解析
```

退出码：`0` 已在线/登录成功，`2` 找到认证页但登录失败，`3` 没找到认证页（无线或 DNS 没就绪）。

## 常见问题

**还需要手动断 VPN 吗？**
不需要。脚本用 Python 直连内网认证服务器，绕过系统代理。只有脚本彻底失败、退化成“把认证页推到 Safari”时，才可能需要临时断开代理软件。

**代理软件总把 DNS 改回去？**
Clash/FlClash 之类的“DNS 覆写/自定义 DNS”会周期性重写系统 DNS。脚本每次运行前会抢回来，但更彻底的做法是关掉它的 DNS 覆写，或者不要把公网 DNS 写进网络位置。

**读不到当前 Wi-Fi 名称？**
macOS 上 `networksetup -getairportnetwork` 在调用方没有“定位服务”权限时会返回 `You are not associated with an AirPort network.`。脚本对此做了兼容：读不到 SSID 就不做“是否目标网络”的校验，不会因此卡住。

**门户有图形验证码 / 短信验证码？**
短信型见 [docs/sms-portals.md](docs/sms-portals.md)（可半自动）。图形验证码不做识别，会在日志里留下 `errorcode` 与页面快照。

**换了个商场/咖啡店，SSID 和门户都不一样？**
把 `LIBWIFI_SSID` 留空即可，脚本哪儿掉线就在哪儿尝试认证；华为以外的页面走通用表单兜底。

## 兼容性

在 macOS 26.3（Darwin 25）、系统自带 `/usr/bin/python3` 3.9.6 上验证；依赖 `networksetup`、`ipconfig`、`curl`，这些自 macOS 10.10 起一直存在，较老版本理论通用。

## 安全与隐私

- 账号密码只存在本机 `~/.config/libwifi/config`，权限 600，不写入日志、不进入 git。
- 脚本只与 `captive.apple.com` 和认证服务器通信，没有任何统计或上报。
- 登录页快照可能含有你的 IP、MAC、账号，分享前请自行脱敏。

## 卸载

```bash
bash uninstall.sh
```

会停掉定时任务并删除脚本；配置与日志保留，按提示手动删除。

## 许可

[MIT](LICENSE)
