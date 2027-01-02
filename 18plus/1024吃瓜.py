# -*- coding: utf-8 -*-
# @name 1024吃瓜
# @version 1.0.5
# @downloadURL https://raw.githubusercontent.com/becauseyour/yingshi/main/18plus/1024吃瓜.py
# @description 1024吃瓜（OmniBox）：地址发布页解析线路域名 + PoW 验证 + HTML 卡片解析 + DPlayer m3u8 直链

import hashlib
import html as _html
import json
import re
from urllib.parse import quote, unquote

from spider_runner import OmniBox, run

# 地址发布页（只做线路跳转，本身没有内容）；真实线路是随机子域名，域名会轮换
LANDING_HOSTS = [
    "https://1024cg50.com",
    "https://1024cg51.com",
    "https://1024cg49.com",
    "https://1024cgw.com",
]
# 发布页解析失败时的兜底线路域名（2026-12-28 实测）
FALLBACK_LINE_DOMAINS = ["qnfbcnaov.cc", "mxsgjcobl.cc"]
HOST = "https://able." + FALLBACK_LINE_DOMAINS[0]
_line_hosts = []
_cookies = {}
UA = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/128.0.0.0 Safari/537.36"
)
PAGE_SIZE = 20

CLASSES = [
    {"type_id": "root_home", "type_name": "全部最新"},
    {"type_id": "cgkx", "type_name": "吃瓜日报"},
    {"type_id": "mrds", "type_name": "每日大赛"},
    {"type_id": "aidj", "type_name": "AI短剧"},
    {"type_id": "hjll", "type_name": "海角乱伦"},
    {"type_id": "crxs", "type_name": "AV剧场"},
    {"type_id": "xsxy", "type_name": "校园大瓜"},
    {"type_id": "mrdg", "type_name": "热门事件"},
    {"type_id": "whmx", "type_name": "网红明星"},
    {"type_id": "hwcg", "type_name": "反差黑料"},
    {"type_id": "wyfl", "type_name": "原创大神"},
    {"type_id": "jxdg", "type_name": "吃瓜精选"},
    {"type_id": "crdm", "type_name": "成人动漫"},
    {"type_id": "kpjx", "type_name": "看片精选"},
]
AD_KW = ("重金求稿", "变现", "高价收购", "商务合作", "吃瓜导航", "我要投稿", "关于我们", "求瓜")


async def _request(url, headers):
    res = await OmniBox.request(url, {"method": "GET", "headers": headers, "timeout": 12})
    body = res.get("body") or ""
    if isinstance(body, bytes):
        body = body.decode("utf-8", "ignore")
    try:
        status = int(res.get("statusCode") or 0)
    except Exception:
        status = 0
    return status, str(body)


def _solve_pow(body):
    """站点 PoW 验证：找 n 使 sha256(c:n) 以 000 开头，拼验证 Cookie。"""
    m = re.search(r'var c="([^"]+)",s="([^"]+)"', body)
    cm = re.search(r'document\.cookie="([^"=]+)="\+s', body)
    if not m or not cm:
        return ""
    c, s_val = m.group(1), m.group(2)
    for n in range(5000000):
        if hashlib.sha256(("%s:%s" % (c, n)).encode()).hexdigest().startswith("000"):
            return "%s=%s.%s" % (cm.group(1), s_val, n)
    return ""


async def _resolve_hosts():
    """从地址发布页解析当前线路域名，拼随机子域名线路。"""
    global _line_hosts, HOST
    if _line_hosts:
        return _line_hosts
    domains = []
    headers = {"User-Agent": UA, "Accept-Language": "zh-CN,zh;q=0.9"}
    for landing in LANDING_HOSTS:
        try:
            status, body = await _request(landing + "/", headers)
        except Exception:
            continue
        if status and status >= 400:
            continue
        for d in re.findall(r'words\.random\(\)\s*\+\s*"\.([a-z0-9.-]+)"', body):
            if d not in domains:
                domains.append(d)
        if domains:
            break
    if not domains:
        domains = list(FALLBACK_LINE_DOMAINS)
    _line_hosts = ["https://able." + d for d in domains]
    HOST = _line_hosts[0]
    return _line_hosts


async def _get(path, referer=None):
    if path.startswith("http"):
        candidates = [path]
    else:
        candidates = [h + path for h in await _resolve_hosts()]
    headers_base = {
        "User-Agent": UA,
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
        "Accept-Language": "zh-CN,zh;q=0.9",
    }
    for url in candidates:
        host = re.match(r"(https?://[^/]+)", url).group(1)
        headers = dict(headers_base)
        headers["Referer"] = referer or (host + "/")
        if _cookies.get(host):
            headers["Cookie"] = _cookies[host]
        try:
            status, body = await _request(url, headers)
            # PoW 验证页：解题后带 Cookie 重试一次
            if status == 403 and "sha256" in body and "document.cookie" in body:
                cookie = _solve_pow(body)
                if cookie:
                    _cookies[host] = cookie
                    headers["Cookie"] = cookie
                    status, body = await _request(url, headers)
            if status and status >= 400:
                continue
            # 只接受内容页（发布页/验证页没有 post-card 和 h1），否则换下一条线路
            if body and len(body) > 200 and ("post-card" in body or "<h1" in body):
                return body
        except Exception:
            continue
    return ""

def _clean(s):
    if not s:
        return ""
    s = re.sub(r"<[^>]+>", "", s)
    s = _html.unescape(s)
    return re.sub(r"\s+", " ", s).strip()


def _parse_cards(html):
    out, seen = [], set()
    if not html:
        return out
    # 当前主题结构：<a href="/archives/ID/"><div class="post-card" id="post-card-ID">…
    # 标题在 h2.post-card-title，封面在 loadBanner('…') 里
    starts = [(m.start(), m.group(1)) for m in re.finditer(r'id="post-card-(\d+)"', html)]
    for i, (pos, aid) in enumerate(starts):
        if aid in seen:
            continue
        chunk = html[pos:starts[i + 1][0] if i + 1 < len(starts) else pos + 8000]
        tm = re.search(r"<h[234][^>]*>([\s\S]*?)</h[234]>", chunk, re.I)
        name = _clean(tm.group(1)) if tm else ""
        if not name:
            name = "热点 " + aid
        if any(k in name for k in AD_KW):
            continue
        pic = ""
        pm = re.search(r"load(?:Banner|Image)\w*\(\s*['\"]([^'\"]+)['\"]", chunk)
        if not pm:
            pm = re.search(r'(?:data-original|data-src|data-banner|src)=["\']([^"\']+)["\']', chunk, re.I)
        if pm:
            pic = pm.group(1).strip()
            if pic.startswith("//"):
                pic = "https:" + pic
            elif pic.startswith("/"):
                pic = HOST + pic
        seen.add(aid)
        out.append({"vod_id": aid, "vod_name": name[:80], "vod_pic": pic, "vod_remarks": ""})
    if out:
        return out
    # 兜底：旧主题的 archives 锚点
    for aid, inner in re.findall(
        r'<a[^>]+href=["\'](?:https?://[^/]+)?/archives/(\d+)/?["\'][^>]*>([\s\S]*?)</a>',
        html, re.I,
    ):
        if aid in seen:
            continue
        name = _clean(inner)[:60] or ("热点 " + aid)
        if any(k in name for k in AD_KW):
            continue
        seen.add(aid)
        out.append({"vod_id": aid, "vod_name": name, "vod_pic": "", "vod_remarks": ""})
    return out

def _extract_streams(html):
    if not html:
        return []
    clean = html.replace("\\/", "/")
    seen, out = set(), []
    # video.url in config
    for m in re.finditer(r'"url"\s*:\s*"([^"]+\.m3u8[^"]*)"', clean, re.I):
        u = m.group(1).strip()
        if u.startswith("//"):
            u = "https:" + u
        if u and u not in seen:
            seen.add(u)
            out.append(u)
    # fallback quoted
    for m in re.finditer(r'["\'](https?://[^"\'\s]+\.m3u8[^"\'\s]*)["\']', clean, re.I):
        u = m.group(1).strip()
        if u not in seen:
            seen.add(u)
            out.append(u)
    return out


async def home(params, context):
    html = await _get("/")
    items = _parse_cards(html)[:24]
    await OmniBox.log("info", "[home] cards=%s" % len(items))
    return {"class": CLASSES, "list": items, "filters": {}}


async def category(params, context):
    p = params or {}
    tid = str(p.get("categoryId") or p.get("tid") or p.get("type_id") or "root_home").strip()
    try:
        page = max(1, int(p.get("page") or 1))
    except Exception:
        page = 1
    if tid in ("root_home", "index", "home", ""):
        path = ("/page/%d/" % page) if page > 1 else "/"
    else:
        path = ("/category/%s/%d/" % (tid, page)) if page > 1 else ("/category/%s/" % tid)
    html = await _get(path)
    items = _parse_cards(html)
    return {"list": items, "page": page, "pagecount": page + (1 if len(items) >= PAGE_SIZE else 0), "limit": PAGE_SIZE, "total": len(items)}


async def search(params, context):
    p = params or {}
    key = str(p.get("keyword") or p.get("wd") or p.get("key") or "").strip()
    try:
        page = max(1, int(p.get("page") or 1))
    except Exception:
        page = 1
    if not key:
        return {"list": [], "page": page, "pagecount": 1, "total": 0}
    # /search/ 路由被 WAF 403，WP 原生 ?s= 可用（2027-01-02 巡检实测）
    path = ("/?s=%s&paged=%d" % (quote(key), page)) if page > 1 else ("/?s=%s" % quote(key))
    html = await _get(path)
    items = _parse_cards(html)
    if not items:
        path = ("/search/%s/%d/" % (quote(key), page)) if page > 1 else ("/search/%s/" % quote(key))
        items = _parse_cards(await _get(path))
    return {"list": items, "page": page, "pagecount": page + (1 if len(items) >= PAGE_SIZE else 0), "total": len(items)}


async def detail(params, context):
    p = params or {}
    aid = str(p.get("videoId") or p.get("id") or p.get("vod_id") or "").strip()
    m = re.search(r"(\d+)", aid)
    if not m:
        return {"list": []}
    aid = m.group(1)
    html = await _get("/archives/%s/" % aid)
    if not html:
        return {"list": []}
    title = "热点 " + aid
    tm = re.search(r"<h1[^>]*>([\s\S]*?)</h1>", html, re.I)
    if tm:
        title = _clean(tm.group(1)) or title
    pic = ""
    om = re.search(r'<meta[^>]+property=["\']og:image["\'][^>]+content=["\']([^"\']+)', html, re.I)
    if om:
        pic = om.group(1).strip()
        if pic.startswith("//"):
            pic = "https:" + pic
    streams = _extract_streams(html)
    episodes = []
    for i, u in enumerate(streams):
        nm = "正片" if len(streams) == 1 else ("片段 %02d" % (i + 1))
        episodes.append({"name": nm, "playId": u})
    if not episodes:
        episodes.append({"name": "正片", "playId": "fetch@@" + aid})
    return {
        "list": [{
            "vod_id": aid,
            "vod_name": title[:80],
            "vod_pic": pic,
            "vod_remarks": "",
            "vod_play_sources": [{"name": "小七专线", "episodes": episodes}],
        }]
    }


async def play(params, context):
    p = params or {}
    pid = str(p.get("playId") or p.get("id") or p.get("url") or "").strip()
    flag = str(p.get("flag") or p.get("source") or "小七专线")
    headers = {"User-Agent": UA, "Referer": HOST + "/"}
    if not pid:
        return {"urls": [], "flag": flag, "parse": 0, "header": headers}
    if pid.startswith("http") and re.search(r"\.(m3u8|mp4)(\?|$)", pid, re.I):
        return {"urls": [{"name": "play", "url": pid}], "flag": flag, "parse": 0, "header": headers}
    if pid.startswith("fetch@@"):
        aid = pid.split("@@", 1)[-1]
        html = await _get("/archives/%s/" % aid)
        streams = _extract_streams(html)
        if streams:
            return {"urls": [{"name": "play", "url": streams[0]}], "flag": flag, "parse": 0, "header": headers}
    return {"urls": [], "flag": flag, "parse": 0, "header": headers}


if __name__ == "__main__":
    run({"home": home, "category": category, "detail": detail, "search": search, "play": play})
