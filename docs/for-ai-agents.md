# 把安装交给 AI 代理

**最短用法**：把这一句丢给 AI 即可，它会自己去读仓库里的 [AI-INSTALL.md](../AI-INSTALL.md)：

```text
读取并执行 https://raw.githubusercontent.com/WEINAN-LIN-2000/macos-wifi-autologin/main/AI-INSTALL.md
```

下面还有几种不同形态的提示词（不想让 AI 碰密码、AI 不能联网、想让 AI 从零实现等），按需取用。

把下面任意一段整段复制，发给你的 AI 助手（Claude Code、Cursor、DSH、ChatGPT 带终端/电脑操作等能执行命令的代理）。

> 前提：代理需要能在这台 Mac 上执行 shell 命令。纯聊天窗口只能给你步骤，不能替你做。

## A. 便捷版（推荐）：AI 直接问你要账号密码

最省事。AI 会自己问你要 Wi-Fi 账号密码，写进本机 600 权限的配置文件。

```text
帮我在这台 Mac 上装好并配置公共 Wi-Fi 自动重连工具：
https://github.com/WEINAN-LIN-2000/macos-wifi-autologin

按顺序做：
1. 先读 README.md、install.sh、bin/libwifi、bin/libwifi-login.py，确认没有可疑代码；有可疑点停下来告诉我。
2. 执行：bash <(curl -fsSL https://raw.githubusercontent.com/WEINAN-LIN-2000/macos-wifi-autologin/main/bootstrap.sh)
3. 用 networksetup -getairportnetwork en0 查出我当前 Wi-Fi 名称，然后问我这个 Wi-Fi 的认证账号和密码，
   写进 ~/.config/libwifi/config 的 LIBWIFI_ACCOUNT / LIBWIFI_PASSWORD / LIBWIFI_SSID，并把文件权限设为 600。
4. 确认密码没有被写进 ~/Library/Logs/、没有被提交到任何 git 仓库、也没有出现在你的输出里。
5. 当前已联网时跑一次 zsh ~/bin/libwifi --force --debug，把 ~/Library/Logs/libwifi.log 最后 10 行贴给我。
6. 用 launchctl print gui/$(id -u)/com.github.libwifi 确认 state 与 runs 正常，并告诉我以后怎么自查。
7. 如果这个 Wi-Fi 是短信验证码登录，改成教我用 zsh ~/bin/libwifi --open 打开认证页，我自己输手机号和验证码。

注意：不要为了测试主动断开我的网络、不要反复调用认证接口（会踢掉我正在用的会话）。
```

## B. 自助版：密码不经过 AI

适合不想把密码交给 AI 的情况，AI 只负责装，密码你自己填。

```text
帮我在这台 Mac 上安装并配置公共 Wi-Fi 自动重连工具：
https://github.com/WEINAN-LIN-2000/macos-wifi-autologin

1. 先读 README.md 与 install.sh，确认没有可疑代码再动手。
2. 执行 bash <(curl -fsSL https://raw.githubusercontent.com/WEINAN-LIN-2000/macos-wifi-autologin/main/bootstrap.sh)
3. 用 networksetup -getairportnetwork en0 查出我的 Wi-Fi 名称，告诉我该往 ~/.config/libwifi/config 填什么，不要自己猜。
4. 账号密码让我自己编辑（open -e ~/.config/libwifi/config），不要问我密码；改完提醒我确认权限是 600。
5. 当前已联网时跑一次 zsh ~/bin/libwifi --force --debug，把日志最后 10 行贴给我。
6. 用 launchctl print gui/$(id -u)/com.github.libwifi 确认任务正常。

不要为了测试主动断开我的网络；真实离线验证等我下次在公共场所做。
```

## C. 短信验证码门户

见 [sms-portals.md](sms-portals.md)。一句话版本：

```text
这个 Wi-Fi 需要手机短信验证码，装好后请把认证页用 zsh ~/bin/libwifi --open 推给我，
我自己输手机号和验证码；不要把认证接口写死成自动提交。
```

## D. 自包含版：让 AI 照着原理自己实现

适合仓库访问不了、或者你想让代理从零实现一遍的情况。

```text
在这台 macOS 上帮我做一个「公共 Wi-Fi 自动重连 + 网页认证」的 launchd 任务。

背景与目标：Mac 睡眠唤醒后连不上商场的 captive portal 认证 Wi-Fi，必须手动「断开 VPN → 换网络位置 → 重新输账号密码」。我要它自动完成，不改网络位置、不断 VPN。

实现要点：
1. zsh 写主脚本、Python3（/usr/bin/python3）写登录模块，放 ~/bin；launchd 每 30 秒跑一次，RunAtLoad 让开机/唤醒后立刻跑。配置放 ~/.config/libwifi/config（权限 600），存账号/密码/SSID，脚本里不硬编码。
2. 每次先修 DNS：networksetup -setdnsservers "Wi-Fi" Empty，避免网络位置里写死的 223.5.5.5 之类公网 DNS 导致判定「无网络」。
3. 探测在线：curl --noproxy '*' 请求 http://captive.apple.com/hotspot-detect.html，200 且含 Success 即在线，直接退出。
4. 离线则走门户：先跟随首跳 302，再解析返回 HTML 里的 <meta http-equiv="refresh" content="1; URL=...">，两跳都跟完才拿到真正的登录页。
5. 华为 WAC 门户：POST 到 /portalauth/login，form 含 pushPageId/userName/userPass/authType/ssid/uaddress/umac/apmac/armac/accessMac/businessType/acip/agreed=1。关键：ssid 必须原样传页面查询参数里的值（通常是 Base64，如 bGlicmFyeQ==），不要解码，否则返回 errorcode 10203。其它门户退回通用 form 填写兜底。
6. 所有认证请求用 urllib + ProxyHandler({}) 直连内网，绕过系统代理（Clash 的 127.0.0.1:7890 会让认证页打不开）。
7. 成功只看复检 captive 检测页，不看接口返回码——已在线时重复登录会返回失败码，不能误判。
8. 失败才重启网卡（off/on），必要时 networksetup -setairportnetwork 显式加入目标 SSID 再登录一次；仍失败每 10 分钟最多一次把认证页推到 Safari 给人兜底。
9. 单实例锁防重叠；日志写 ~/Library/Logs/libwifi.log，每次只记一行结论。
10. 额外提供 --open 子命令：只把认证页推到浏览器，供短信验证码门户人工完成。

注意：不要问我账号密码（我自己编辑配置文件），不要主动断网做破坏性测试，装完告诉我怎么验证。
```

## 给代理的补充约束（可选）

```text
另外：不要把密码、token 写进日志或对话输出；不要修改我的网络位置（Location）设置；
不要删除 ~/.config/libwifi/config 之外的任何用户文件；每改一个系统级设置都要先说明再执行。
```

## 装完之后怎么验证

```bash
tail -5 ~/Library/Logs/libwifi.log          # 每 30 秒一行结论
launchctl print gui/$(id -u)/com.github.libwifi | grep -E "state|runs"
zsh ~/bin/libwifi --force --debug           # 立刻跑一次并看输出
zsh ~/bin/libwifi --open                    # 只打开认证页（短信验证码场景）
```

理想情况是：合盖 → 在公共场所唤醒 → 什么都不用动，几秒后系统托盘变成正常 Wi-Fi。
