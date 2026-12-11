# 把安装交给 AI 代理

把下面任意一段整段复制，发给你的 AI 助手（Claude Code、Cursor、ChatGPT 带终端、DSH 等能执行命令的代理）。

> 前提：代理需要能在这台 Mac 上执行 shell 命令（也就是「电脑操作 / 终端」权限）。纯聊天窗口只能给你步骤，不能替你做。

## A. 最短版（仓库已公开）

```text
帮我在这台 Mac 上装好并配置这个工具：https://github.com/WEINAN-LIN-2000/library-wifi-autologin

按顺序做，每步简短汇报：
1. 先读 README.md、install.sh、bin/libwifi 再动手，发现有可疑代码就停下问我。
2. 执行：bash <(curl -fsSL https://raw.githubusercontent.com/WEINAN-LIN-2000/library-wifi-autologin/main/bootstrap.sh)
3. 用 networksetup -getairportnetwork en0 查出我的 Wi-Fi 名称，告诉我该往 ~/.config/libwifi/config 的 LIBWIFI_SSID 填什么，别猜。
4. 账号密码让我自己编辑，不要问我密码、不要让我把密码发到对话里；改完确认权限是 600。
5. 当前已联网时再跑 zsh ~/bin/libwifi --force --debug，把 ~/Library/Logs/libwifi.log 最后 10 行贴给我。
6. 用 launchctl print gui/$(id -u)/com.github.libwifi 确认 state 与 runs 正常，并告诉我以后怎么自查。

注意：不要为了测试主动断开我的网络或踢掉认证会话；真实离线验证等我下次在图书馆做。
```

## B. 不依赖仓库的自包含版

适合仓库不能访问、或者你想让代理「照原理自己实现一遍」的情况。

```text
在这台 macOS 上帮我做一个「公共 Wi-Fi 自动重连 + 网页认证」的 launchd 任务。

背景与目标：Mac 睡眠唤醒后连不上图书馆的 captive portal 认证 Wi-Fi，必须手动「断开 VPN → 换网络位置 → 重新输账号密码」。我要它自动完成，不改网络位置、不断 VPN。

实现要点：
1. zsh 写主脚本、Python3（/usr/bin/python3）写登录模块，放 ~/bin；launchd 每 30 秒跑一次，RunAtLoad 让开机/唤醒后立刻跑。配置放 ~/.config/libwifi/config（权限 600），存账号/密码/SSID，脚本里不硬编码。
2. 每次先修 DNS：networksetup -setdnsservers "Wi-Fi" Empty，避免网络位置里写死的 223.5.5.5 之类公网 DNS 导致判定「无网络」。
3. 探测在线：curl --noproxy '*' 请求 http://captive.apple.com/hotspot-detect.html，200 且含 Success 即在线，直接退出。
4. 离线则走门户：先跟随首跳 302，再解析返回 HTML 里的 <meta http-equiv="refresh" content="1; URL=...">，两跳都跟完才拿到真正的登录页。
5.  Huawei WAC 门户：POST 到 /portalauth/login，form 含 pushPageId/userName/userPass/authType/ssid/uaddress/umac/apmac/armac/accessMac/businessType/acip/agreed=1。关键：ssid 必须原样传页面查询参数里的值（通常是 Base64，如 cmVhZGVy），不要解码，否则返回 errorcode 10203。其它门户退回通用 form 填写兜底。
6. 所有认证请求用 urllib + ProxyHandler({}) 直连内网，绕过系统代理（Clash 的 127.0.0.1:7890 会让认证页打不开）。
7. 成功只看复检 captive 检测页，不看接口返回码——已在线时重复登录会返回失败码，不能误判。
8. 失败才重启网卡（off/on），必要时 networksetup -setairportnetwork 显式加入目标 SSID 再登录一次；仍失败每 10 分钟最多一次把认证页推到 Safari 给人兜底。
9. 单实例锁防重叠；日志写 ~/Library/Logs/libwifi.log，每次只记一行结论。

注意：不要问我账号密码（我自己编辑配置文件），不要主动断网做破坏性测试，装完告诉我怎么验证。
```

## 给代理的补充约束（可选，贴在同一段后面）

```text
另外：任何情况下都不要把密码、token 写进文件、日志或对话；不要修改我的网络位置（Location）设置；
不要删除 ~/.config/libwifi/config 之外的任何用户文件；每改一个系统级设置都要先说明再执行。
```

## 装完之后怎么验证

```bash
tail -5 ~/Library/Logs/libwifi.log          # 每 30 秒一行结论
launchctl print gui/$(id -u)/com.github.libwifi | grep -E "state|runs"
zsh ~/bin/libwifi --force --debug           # 立刻跑一次并看输出
```

理想情况是：合盖 → 在图书馆唤醒 → 什么都不用动，几秒后系统托盘变成正常 Wi-Fi。
