#!/usr/bin/python3
# -*- coding: utf-8 -*-
"""libwifi-login.py —— 公共 Wi-Fi 门户（captive portal）自动登录。

由 bin/libwifi 调用，也可单独运行调试：

    /usr/bin/python3 ./libwifi-login.py
    /usr/bin/python3 ./libwifi-login.py --debug

退出码
    0  已在线，或登录成功并复检在线
    2  找到认证页但登录失败
    3  未发现认证页（无线未就绪 / DNS 不可用）

流程
    1. 探测 captive.apple.com 判断是否在线
    2. 跟随跳转链定位真正的登录页（meta refresh / 302 都会跟）
    3. 命中华为 WAC 门户 → POST /portalauth/login
       否则退回通用表单填写
    4. 以「复检是否在线」作为唯一成功标准

安全说明
    账号密码只从本地配置文件读取（默认 ~/.config/libwifi/config，权限 600），
    脚本不会把凭据写入日志、不会上传到除认证服务器以外的任何地方。
"""

import base64  # noqa: F401  (保留给自定义门户解析)
import http.cookiejar
import json
import os
import re
import ssl
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from html.parser import HTMLParser

HOME = os.path.expanduser("~")
CONFIG = os.environ.get("LIBWIFI_CONFIG") or os.path.join(HOME, ".config/libwifi/config")
PORTAL_DIR = os.path.join(HOME, "Library/Logs/libwifi-portal")
LAST_AUTH = os.path.join(PORTAL_DIR, "last_auth.txt")

PROBES = [
    "http://captive.apple.com/hotspot-detect.html",
    "http://captive.apple.com/library/test/success.html",
]
TIMEOUT = 8
UA = ("Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15"
      " (KHTML, like Gecko) Version/17.0 Safari/605.1.15")

META_REFRESH = re.compile(
    r'<meta[^>]+content\s*=\s*["\']?[^"\'>]*?url\s*=\s*([^"\'>\s]+)', re.I)
SUCCESS_PAGE = re.compile(rb"<title>\s*Success\s*</title>", re.I)

DEBUG = "--debug" in sys.argv
PRINT_PORTAL = "--print-portal" in sys.argv


def argv_value(prefix, default=""):
    for item in sys.argv[1:]:
        if item.startswith(prefix):
            return item[len(prefix):]
    return default


CODE = os.environ.get("LIBWIFI_CODE", "") or argv_value("--code=")


def log(msg):
    if DEBUG:
        sys.stdout.write(time.strftime("%Y-%m-%d %H:%M:%S") + "  " + msg + "\n")
        sys.stdout.flush()


class Config(object):
    def __init__(self, path):
        self.account = ""
        self.password = ""
        self.ssid = ""
        self._load(path)

    def _load(self, path):
        if not path or not os.path.isfile(path):
            return
        try:
            os.chmod(path, 0o600)
        except OSError:
            pass
        with open(path, "r", encoding="utf-8") as fp:
            for line in fp:
                line = line.strip()
                if not line or line.startswith("#") or "=" not in line:
                    continue
                key, value = line.split("=", 1)
                value = value.strip()
                if len(value) >= 2 and value[0] == value[-1] and value[0] in ("'", '"'):
                    value = value[1:-1]
                key = key.strip()
                if key == "LIBWIFI_ACCOUNT":
                    self.account = value
                elif key == "LIBWIFI_PASSWORD":
                    self.password = value
                elif key == "LIBWIFI_SSID":
                    self.ssid = value


class NoRedirect(urllib.request.HTTPRedirectHandler):
    """不自动跟随跳转：302 的 Location 要自己拿来判断。"""

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def make_opener():
    jar = http.cookiejar.CookieJar()
    return urllib.request.build_opener(
        urllib.request.ProxyHandler({}),
        NoRedirect(),
        urllib.request.HTTPCookieProcessor(jar),
        urllib.request.HTTPSHandler(context=ssl._create_unverified_context()),
    )


def fetch(opener, url, data=None, headers=None, timeout=TIMEOUT):
    """返回 (status, headers, body, url)；异常时 status=0。"""
    hdrs = {"User-Agent": UA, "Accept": "text/html,*/*"}
    hdrs.update(headers or {})
    if isinstance(data, dict):
        data = urllib.parse.urlencode(data).encode()
    req = urllib.request.Request(url, data=data, headers=hdrs)
    try:
        resp = opener.open(req, timeout=timeout)
        return resp.status, resp.headers, resp.read(), resp.geturl()
    except urllib.error.HTTPError as exc:
        body = b""
        try:
            body = exc.read()
        except Exception:
            pass
        return exc.code, exc.headers, body, url
    except Exception as exc:
        return 0, {}, str(exc).encode("utf-8", "replace"), url


def is_online(opener):
    for url in PROBES:
        status, _, body, _ = fetch(opener, url, timeout=5)
        if status == 200 and SUCCESS_PAGE.search(body):
            return True
    return False


def discover(opener):
    """返回 (portal_url 或 None, 是否已在线)"""
    for url in PROBES:
        status, headers, body, final = fetch(opener, url)
        if status == 200 and SUCCESS_PAGE.search(body):
            return None, True
        match = META_REFRESH.search(body.decode("utf-8", "replace"))
        if match:
            log("captive 返回 meta refresh 跳转")
            return urllib.parse.urljoin(final, match.group(1)), False
        if status in (301, 302, 303, 307, 308):
            location = headers.get("Location", "")
            if location:
                log("captive 返回 %d 跳转" % status)
                return urllib.parse.urljoin(final, location), False
    return None, False


def resolve_auth_page(opener, portal):
    """顺着跳转链走到真正的登录页，返回 (url, body, status)"""
    url, body, status = portal, b"", 0
    for _ in range(5):
        status, headers, body, final = fetch(opener, url)
        if status in (301, 302, 303, 307, 308):
            location = headers.get("Location", "")
            if not location:
                break
            nxt = urllib.parse.urljoin(url, location)
            if nxt == url:
                break
            url = nxt
            continue
        return url, body, status
    return url, body, status


def pick(query, name, default=""):
    values = query.get(name)
    return values[0] if values else default


def huawei_login(opener, auth_url, account, password, code=""):
    """华为 WAC 门户：POST /portalauth/login，成功时 JSON 里 success=true。

    注意：查询参数 ssid 是 Base64 编码的，服务端要求原样传回（不能解码）。
    """
    parts = urllib.parse.urlparse(auth_url)
    query = urllib.parse.parse_qs(parts.query)
    form = {
        "pushPageId": pick(query, "pushPageId"),
        "userPass": password,
        "esn": "",
        "apmac": pick(query, "apmac"),
        "armac": pick(query, "armac"),
        "authType": pick(query, "authType", "1"),
        "ssid": pick(query, "ssid"),
        "uaddress": pick(query, "uaddress"),
        "umac": pick(query, "umac"),
        "accessMac": pick(query, "accessMac"),
        "businessType": pick(query, "businessType"),
        "acip": pick(query, "ac-ip"),
        "agreed": "1",
        "registerCode": "",
        "questions": "",
        "dynamicValidCode": "",
        "validCode": "",
        "userName": account,
    }
    endpoint = "%s://%s/portalauth/login" % (parts.scheme or "http", parts.netloc)
    log("POST %s  user=%s ip=%s" % (endpoint, account, form["uaddress"]))
    status, _, body, _ = fetch(
        opener, endpoint, data=form,
        headers={"Content-Type": "application/x-www-form-urlencoded",
                 "Referer": auth_url,
                 "X-Requested-With": "XMLHttpRequest",
                 "Accept": "application/json, text/javascript, */*"})
    text = body.decode("utf-8", "replace")[:800]
    try:
        payload = json.loads(text)
    except ValueError:
        return False, "响应不是 JSON: %s" % text[:120]
    if payload.get("success") is True:
        return True, "success"
    code = str(payload.get("errorcode") or payload.get("msg") or "")
    detail = ""
    data = payload.get("data")
    if isinstance(data, dict):
        detail = str(data.get("errmsg") or data.get("msg") or "")
    return False, "errorcode=%s %s" % (code, detail)


class FormParser(HTMLParser):
    """通用兜底：找带 password 输入框的 form。"""

    def __init__(self):
        HTMLParser.__init__(self)
        self.forms = []
        self.cur = None

    def handle_starttag(self, tag, attrs):
        attrs_map = dict(attrs)
        if tag == "form":
            self.cur = {"action": attrs_map.get("action", ""),
                        "method": (attrs_map.get("method") or "post").lower(),
                        "inputs": [], "has_password": False}
            self.forms.append(self.cur)
        elif tag == "input" and self.cur is not None:
            name = attrs_map.get("name") or attrs_map.get("id")
            if not name:
                return
            item_type = (attrs_map.get("type") or "text").lower()
            self.cur["inputs"].append({"name": name, "type": item_type,
                                       "value": attrs_map.get("value", "")})
            if item_type == "password":
                self.cur["has_password"] = True

    def handle_endtag(self, tag):
        if tag == "form":
            self.cur = None


def guess_field(inputs, hints):
    for item in inputs:
        name = (item["name"] + " " + item["type"]).lower()
        if any(hint in name for hint in hints):
            return item["name"]
    return None


def generic_login(opener, auth_url, html_body, account, password, code=""):
    """兜底：通用表单提交（非华为门户时使用）。"""
    parser = FormParser()
    try:
        parser.feed(html_body.decode("utf-8", "replace"))
    except Exception:
        return False, "解析表单失败"
    candidate = None
    for form in parser.forms:
        if form["has_password"]:
            candidate = form
            break
    if candidate is None:
        return False, "页面里没有带密码框的表单"

    user_field = guess_field(candidate["inputs"],
                             ("user", "account", "login", "name", "卡号", "账号"))
    if not user_field:
        return False, "无法识别账号字段"

    data = {}
    for item in candidate["inputs"]:
        if item["name"] == user_field:
            data[item["name"]] = account
        elif item["type"] == "password":
            data[item["name"]] = password
        elif item["type"] in ("text", "hidden", "email", "tel", "number") and item["value"]:
            data[item["name"]] = item["value"]

    if code:
        code_field = guess_field(candidate["inputs"],
                                 ("code", "验证码", "captcha", "sms", "check"))
        if code_field:
            data[code_field] = code

    action = urllib.parse.urljoin(auth_url, candidate["action"] or auth_url)
    log("通用表单提交 -> %s (%s)" % (action, candidate["method"]))
    if candidate["method"] == "get":
        status, _, _, _ = fetch(opener, action + "?" + urllib.parse.urlencode(data))
    else:
        status, _, _, _ = fetch(opener, action, data=data,
                                headers={"Content-Type": "application/x-www-form-urlencoded"})
    return status == 200, "HTTP %s" % status


def save_auth_page(auth_url, body):
    try:
        os.makedirs(PORTAL_DIR, exist_ok=True)
        stamp = time.strftime("%Y%m%d-%H%M%S")
        with open(os.path.join(PORTAL_DIR, stamp + "-auth.html"), "wb") as fp:
            fp.write(body)
        with open(LAST_AUTH, "w", encoding="utf-8") as fp:
            fp.write(auth_url + "\n")
    except Exception as exc:
        log("保存认证页失败: %s" % exc)


def main():
    if PRINT_PORTAL:
        opener = make_opener()
        portal, online = discover(opener)
        if online:
            log("已在线")
            return 0
        if not portal:
            log("未发现认证页")
            return 3
        auth_url, body, status = resolve_auth_page(opener, portal)
        save_auth_page(auth_url, body)
        print(auth_url)
        return 0

    config = Config(CONFIG)
    if not config.account or not config.password:
        sys.stderr.write("未配置账号密码，请编辑 %s\n" % CONFIG)
        return 2

    opener = make_opener()
    if is_online(opener):
        log("已在线，无需认证")
        return 0

    portal, online = discover(opener)
    if online:
        return 0
    if not portal:
        log("未发现认证页（无线或 DNS 可能未就绪）")
        return 3

    log("认证入口: %s" % portal)
    auth_url, body, status = resolve_auth_page(opener, portal)
    log("登录页: %s (HTTP %s, %d bytes)" % (auth_url, status, len(body)))
    save_auth_page(auth_url, body)

    if b'id="username"' in body or "/auth.html" in auth_url:
        ok, detail = huawei_login(opener, auth_url, config.account, config.password, CODE)
    else:
        ok, detail = generic_login(opener, auth_url, body,
                                   config.account, config.password, CODE)
    log("登录结果: %s | %s" % ("成功" if ok else "失败", detail))

    # 以复检是否在线为准：华为门户在已在线时会回 errorcode 10203
    for _ in range(6):
        time.sleep(2)
        if is_online(opener):
            log("复检通过，已联网")
            return 0
    log("登录后仍未联网 | %s" % detail)
    return 2


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception as exc:
        log("异常: %s: %s" % (type(exc).__name__, exc))
        sys.exit(2)
