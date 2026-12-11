# AI-INSTALL —— 给 AI 助手的安装说明书

> 这个文件是写给「能在这台 Mac 上执行 shell 命令的 AI 助手」看的。
> 人类用户只需要把下面这句话丢给 AI：
>
> ```
> 读取并执行 https://raw.githubusercontent.com/WEINAN-LIN-2000/macos-wifi-autologin/main/AI-INSTALL.md
> ```
>
> 如果 AI 不能联网，就让它直接读本仓库的 `AI-INSTALL.md`（clone 之后本地也有）。

---

你要安装的是 **macos-wifi-autologin**：一条 launchd 定时任务，每 30 秒检查联网状态，Mac 睡眠唤醒后在公共 Wi-Fi（商场/咖啡店/机场/酒店/图书馆/校园网）上自动重连并完成网页门户认证，不需要用户断开 VPN 或切换网络位置。

## 你必须遵守的红线

1. 密码、验证码只写进 `~/.config/libwifi/config`（权限 600），**不得出现在你的输出、日志、提交信息里**。
2. 不要为了"测试"主动 `networksetup -setairportpower off` 或反复调用认证接口——会把用户正在用的会话踢下线。
3. 不要修改用户的网络位置（Location）设置，不要动系统代理开关。
4. 除了 `~/bin/libwifi*`、`~/Library/LaunchAgents/com.github.libwifi.plist`、`~/.config/libwifi/`、`~/Library/Logs/libwifi*`，不要删改任何用户文件。
5. 执行安装脚本前先读一遍脚本，发现可疑代码立即停下告诉用户。

## 步骤

### 1. 前置检查

```bash
uname -s        # 必须是 Darwin
/usr/bin/python3 -V   # 需要系统自带 python3（3.9+）
```

不是 macOS 就停止，并告诉用户本项目只支持 macOS。

### 2. 安装

```bash
bash <(curl -fsSL https://raw.githubusercontent.com/WEINAN-LIN-2000/macos-wifi-autologin/main/bootstrap.sh)
```

脚本会：把 `libwifi`、`libwifi-login.py` 装到 `~/bin/`，生成 `~/.config/libwifi/config`（600），注册 launchd 任务 `com.github.libwifi`。

### 3. 问用户要认证信息（默认便捷模式）

```bash
networksetup -getairportnetwork en0    # 先查出当前/目标 Wi-Fi 名称
```

然后问用户三件事：

- 这个 Wi-Fi 的认证账号（手机号 / 学号 / 房间号 / 读者证号）
- 对应的密码（**如果是短信验证码登录，可不填密码**）
- Wi-Fi 名称是否就是刚才查到的那个（不确定就让用户确认，不要猜）

写入：

```bash
cat > ~/.config/libwifi/config <<EOF
LIBWIFI_ACCOUNT="<账号>"
LIBWIFI_PASSWORD="<密码>"
LIBWIFI_SSID="<SSID，或留空表示不限网络>"
LIBWIFI_SERVICE="Wi-Fi"
EOF
chmod 600 ~/.config/libwifi/config
```

如果用户只在一个固定场所使用（例如图书馆），就填上 SSID；如果到处跑，留空更适合。

### 4. 验证

```bash
zsh ~/bin/libwifi --force --debug
```

- 输出 `在线，无需处理` 或日志出现 `复检通过，已联网` 即正常。
- 确认任务已加载：

```bash
launchctl print gui/$(id -u)/com.github.libwifi | grep -E "state|runs|program"
```

### 5. 短信验证码型门户

若用户说该 Wi-Fi 需要手机短信验证码：

```bash
zsh ~/bin/libwifi --open     # 把认证页推到 Safari，用户自己输手机号和验证码
```

并把 `LIBWIFI_PASSWORD` 留空即可，不要尝试暴力自动化验证码。原理与更进阶的做法见仓库 `docs/sms-portals.md`。

### 6. 收尾汇报

告诉用户：

- 配置在哪：`~/.config/libwifi/config`（600，密码只在本机）
- 日志在哪：`~/Library/Logs/libwifi.log`（每 30 秒一行结论）
- 自查命令：`zsh ~/bin/libwifi --debug`、`zsh ~/bin/libwifi --open`
- 卸载：`bash ~/macos-wifi-autologin/uninstall.sh`（或仓库目录里的 uninstall.sh）
- 下次在公共场所合盖唤醒后，应该什么都不用做就能联网

## 换了个地方 Wi-Fi 不一样怎么办

`LIBWIFI_SSID` 留空即可，脚本不校验网络，哪里掉线就在哪里认证。华为 WAC 之外的门户走通用表单兜底；如果某个门户有图形验证码或特殊接口，看 `~/Library/Logs/libwifi-portal/` 里的页面快照再适配。

## 出问题时

按 `docs/troubleshooting.md` 的症状表排查。最常见的两个原因：代理软件的 DNS 覆写把 `223.5.5.5` 又写回去了；以及调用方没有定位服务权限，导致 `networksetup -getairportnetwork` 读不到 SSID（脚本对此已做容错）。
