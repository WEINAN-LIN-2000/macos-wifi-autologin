# 排查手册

先看日志：

```bash
tail -30 ~/Library/Logs/libwifi.log
```

## 按日志判断

| 日志 | 含义 | 处理 |
| --- | --- | --- |
| 什么都没有 | 定时任务没跑 | `launchctl print gui/$(id -u)/com.github.libwifi \| grep -E 'state\|runs\|last exit'`，`runs` 不涨就重新 `bash install.sh` |
| `在线，无需处理` | 一切正常 | 无 |
| `未发现认证页（无线或 DNS 可能未就绪）` | 探测失败 | 看 `networksetup -getdnsservers Wi-Fi` 是否又被写成公网 DNS；看是否真的关联上了 AP |
| `login rc=2 ... errorcode=xxxx` | 门户拒绝登录 | 按错误码查；常见是账号密码错、门户改版、需要验证码 |
| `login rc=3` | 找不到门户 | 同上“未发现认证页” |
| `结束：仍未在线` | 这一轮没修好 | 看前面几行定位到哪一步 |

## 常见原因

**DNS 被代理软件写死**
`networksetup -getdnsservers Wi-Fi` 返回 `223.5.5.5` 之类公网 DNS。脚本会改回 DHCP，但代理软件可能在下一次运行前又写回去。彻底解决：关掉代理软件的“DNS 覆写/自定义 DNS”，或把网络位置里的 DNS 设为自动。

**手动测试正常、唤醒后不跑**
确认任务已加载：

```bash
launchctl print gui/$(id -u)/com.github.libwifi | head -20
```

`state = not running` 且 `runs` 在增长是正常的（每次跑完就退）。

**`networksetup -getairportnetwork` 说没连网**
macOS 对调用方有“定位服务”权限要求，没有权限时即使连着也会返回 `You are not associated with an AirPort network.`。脚本对它做了容错：读不到 SSID 就跳过“是否目标网络”的判断，不影响重连认证。想让它准确读到 SSID，可在 系统设置 → 隐私与安全 → 定位服务 里给终端/脚本宿主授权。

**门户改版了**
`~/Library/Logs/libwifi-portal/` 里有每次抓到的登录页快照。页面结构一变，`huawei_login()` 或通用表单识别就可能失效。对照快照改 `bin/libwifi-login.py` 即可（记得同步到 `~/bin/`）。

**认证页推到了 Safari，但打不开**
这一步是人工兜底：请临时关闭代理软件再打开，或直接在浏览器里访问日志里的 URL。

**登录成功但很快就掉线**
门户 session 有超时（常见 30 分钟~数小时）。任务每 30 秒探测一次，掉线后会自动重新认证；若日志显示反复 `login rc=2`，按错误码排查。

## 想手动验证门户链路

```bash
# 看当前是不是已经在线
curl --noproxy '*' -s http://captive.apple.com/hotspot-detect.html | head -3

# 看门户跳转到哪
curl --noproxy '*' -s -D - -o /dev/null http://captive.apple.com/hotspot-detect.html | grep -i location

# 单独跑认证脚本
/usr/bin/python3 ~/bin/libwifi-login.py --debug
```
