# 工作原理

这里记录实现时踩到的几个坑，便于把项目移植到你自己的门户上。

## 1. 怎么判断“已联网”

macOS 自己也是靠这个判断的：请求 `http://captive.apple.com/hotspot-detect.html`。

- 正常联网：HTTP 200，正文是 `<TITLE>Success</TITLE>`（少数系统是 `.../library/test/success.html`）
- 需要认证：HTTP 302，或返回一个“跳转中”的 HTML

脚本复检时用同一个地址，所以它的结论和系统托盘图标一致。

## 2. 门户的跳转链往往有两跳

第一跳是接入设备（AC）伪造的 `captive.apple.com` 响应，里面是一段 **meta refresh**：

```html
<HTML><HEAD><TITLE>Web Authentication Redirect</TITLE>
<META http-equiv="refresh"
      content="1; URL=http://10.x.x.x:8445/portal?wac-mac=...&redirect-url=...&ssid=...&uaddress=...&umac=...">
</HEAD></HTML>
```

第二跳是门户服务器本身，通常再 302 到真正的登录页：

```
http://10.x.x.x:8445/portal?...  →  302  →
http://10.x.x.x:8445/portalpage/<页面包id>/<日期>/pc/auth.html?apmac=...&uaddress=...&umac=...&authType=1&ssid=...&successUrl=...&pushPageId=...
```

只抓第一跳、只找 `<form>` 是找不到登录框的 —— 第一跳页面里根本没有表单。`libwifi-login.py` 里 `discover()` + `resolve_auth_page()` 就是把这两跳走完。

## 3. 华为 WAC 门户的登录接口

登录页的 `登录` 按钮调用 `login()`，最终是：

```
POST http://<门户地址>/portalauth/login
Content-Type: application/x-www-form-urlencoded

pushPageId=<来自 auth.html 的查询参数>
userName=<账号>
userPass=<密码>
authType=1
ssid=<auth.html 里 ssid 的原始值，见下>
uaddress=<客户端 IP，来自查询参数>
umac=<客户端 MAC，来自查询参数>
apmac=<AP MAC>
armac= / accessMac= / businessType= / acip=
agreed=1
registerCode= / questions= / dynamicValidCode= / validCode=
```

响应是 JSON：

```json
{"success":true,"token":"...","psessionid":"...","data":{}}
```

失败时是 `{"success":false,"errorcode":"10203",...}`，错误码含义见华为 iMaster NCE-Campus 的“终端认证日志管理”文档（10201/10203 对应 SSID 不存在、SSID 类型错误等）。

### 两个关键细节

**(1) `ssid` 必须原样传 Base64。** `auth.html` 的查询参数里 `ssid=bGlicmFyeQ==`（这是 `library` 的 Base64），前端 JS 取了参数直接塞进 POST 体，**没有解码**。如果“好心”解码成 `library` 再发，服务端会认为 SSID 不存在，返回 `10203`。同一个请求，只改这一个字段：

```
ssid=library            → {"success":false,"errorcode":"10203"}
ssid=bGlicmFyeQ==      → {"success":true,"token":"..."}
```

**(2) 已在线时也会返回失败码。** 已经认证过的客户端再发一次登录，拿到的是 `errorcode 10203` 之类，不是 `success`。所以脚本不拿接口返回值当结论，而是**复检 `captive.apple.com`**：能拿到 `Success` 就算成功。这样“已在线”“重复认证”“刚好自动重连成功”都不会被误判成失败。

## 4. 为什么“改网络位置”能治好

认证前的网络里，公网 DNS 通常是不通的。如果某个网络位置（Location）把 DNS 写死成 `223.5.5.5`、`8.8.8.8` 这类地址：

- 域名解析全部失败 → `captive.apple.com` 解析不出来 → 系统判定“无网络”
- 打开认证页也失败，于是只能靠“换位置”把 DNS 换回自动获取

脚本的做法是每次运行先把 Wi-Fi 的 DNS 交回 DHCP（`networksetup -setdnsservers Wi-Fi Empty`），用接入设备下发的 DNS 完成认证；认证后再用原来的网络位置即可，不需要切换。

## 5. 为什么认证请求要绕过系统代理

Clash / FlClash 一类软件把系统代理指向 `127.0.0.1:7890`。浏览器打开认证页时请求会进代理，而代理此时没有可用出口（认证前本来就没网），于是页面打不开 —— 这就是“必须先断 VPN”的现象。

认证服务器是内网地址，直接 TCP 可达；脚本用 `urllib.request.ProxyHandler({})` 显式禁用代理，因此完全不依赖 VPN 状态。

## 6. 唤醒后的处理顺序

```
DNS 纠正 → 探测在线 → 在线则退出
         → 直连门户并登录（多数情况到此为止）
         → 仍失败：重启 Wi-Fi 网卡 → 必要时 setairportnetwork 显式加入 SSID → 再登录一次
         → 仍失败：每 10 分钟最多一次把登录页推到 Safari（人工兜底）
```

先认证、后重连，是因为唤醒后绝大多数情况只是“认证掉了”，此时断开重连只会白等 20 秒。
