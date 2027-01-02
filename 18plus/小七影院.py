# -*- coding: utf-8 -*-
# @name 小七影院
# @version 1.0.4
# @downloadURL https://raw.githubusercontent.com/becauseyour/yingshi/main/18plus/小七影院.py
# @description 小七影院（OmniBox 18plus）：导航自动寻站 + 分类筛选 + m3u8 直链

import json
import os
import re
import base64
from urllib.parse import quote, urlparse, unquote
from html import unescape

from spider_runner import OmniBox, run

NAV_URLS = [
    "https://x99dh.net",
    "https://x99dh.lat",
    "https://x99dh.cc",
    "https://x99dh.one",
    "https://x99dh.com",
    "https://x99dh.top",
    "https://x99dh.vip",
]
DEFAULT_HOST = "https://ptt01.com"
# 本地可用时可用环境变量强制主站，例如 SITE_HOST=https://ptt01.com
HOST_CANDIDATES = [
    "https://ptt01.com",
    "https://www.ptt01.com",
    "https://m.ptt01.com",
    "https://ptt01.cc",
    "https://ptt01.net",
    "https://ptt01.me",
    "https://ptt01.xyz",
]
TARGET_NAMES = ("三级片资源", "稀缺资源")
UA = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/128.0.0.0 Safari/537.36"
)

CLASSES = [
    {"type_id": "1", "type_name": "电影"},
    {"type_id": "3", "type_name": "电视剧"},
    {"type_id": "4", "type_name": "动漫"},
    {"type_id": "2", "type_name": "综艺"},
    {"type_id": "66", "type_name": "短剧"},
    {"type_id": "53", "type_name": "体育"},
]

_site = ""


async def _http(url, referer=""):
    headers = {
        "User-Agent": UA,
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
        "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
        "Referer": referer or (url.rsplit("/", 1)[0] + "/"),
        "Connection": "keep-alive",
    }
    try:
        res = await OmniBox.request(url, {"method": "GET", "headers": headers, "timeout": 15})
        body = res.get("body") or ""
        if isinstance(body, bytes):
            body = body.decode("utf-8", "ignore")
        return int(res.get("statusCode") or 0), str(body), (res.get("url") or url)
    except Exception as e:
        await OmniBox.log("warn", "[http] %s %s" % (url, e))
        return 0, "", url


async def _discover_host():
    global _site
    if _site:
        return _site
    env_host = (os.environ.get("SITE_HOST") or os.environ.get("WEB_SITE") or "").strip().rstrip("/")
    if env_host.startswith("http"):
        _site = env_host
        await OmniBox.log("info", "[init] env SITE_HOST=%s" % _site)
        return _site
    for nav in NAV_URLS:
        status, html, _ = await _http(nav + "/")
        if not html or len(html) < 200:
            continue
        for b in re.findall(r'["\']([A-Za-z0-9+/=]{100,})["\']', html):
            try:
                dec = base64.b64decode(b).decode("utf-8", "ignore")
                unq = unquote(dec)
                if "[" not in unq or "{" not in unq:
                    continue
                if not any(n in unq for n in TARGET_NAMES):
                    continue
                site_list = json.loads(unq)
                if not isinstance(site_list, list):
                    continue
                for item in site_list:
                    name = str(item.get("name") or "")
                    url = str(item.get("url") or "").strip()
                    if not url:
                        continue
                    if any(n in name for n in TARGET_NAMES):
                        p = urlparse(url)
                        if p.scheme and p.netloc:
                            _site = "%s://%s" % (p.scheme, p.netloc)
                            await OmniBox.log("info", "[init] nav host=%s" % _site)
                            return _site
            except Exception:
                continue
    for h in HOST_CANDIDATES + [DEFAULT_HOST]:
        status, body, final = await _http(h + "/")
        if not body or len(body) < 3000:
            continue
        low = body.lower()
        if "redirecting" in low or "parklogic" in low or "domain is for sale" in low:
            continue
        if "/p/" in body or re.search(r'href=["\']/(\d+)["\']', body):
            m = re.match(r"(https?://[^/?#]+)", final or h)
            _site = (m.group(1) if m else h).rstrip("/")
            await OmniBox.log("info", "[init] probe host=%s" % _site)
            return _site
    _site = DEFAULT_HOST
    await OmniBox.log("warn", "[init] no live host; fallback %s" % _site)
    return _site


def _clean(s):
    return re.sub(r"\s+", " ", unescape(re.sub(r"<[^>]+>", "", s or ""))).strip()


def _cards(html, host):
    out, seen = [], set()
    if not html:
        return out
    blocks = re.findall(
        r'(<div[^>]+class=["\'][^"\']*item[^"\']*["\'][\s\S]*?</div>\s*</div>\s*</div>)',
        html, re.I,
    )
    if not blocks:
        blocks = re.findall(
            r'(<div[^>]+class=["\'][^"\']*card[^"\']*["\'][\s\S]*?</div>\s*</div>)',
            html, re.I,
        )
    for block in blocks:
        hm = re.search(r'href=["\'](/(\d+))["\']', block)
        if not hm:
            continue
        path, vid = hm.group(1), hm.group(2)
        if path in seen:
            continue
        title = ""
        for pat in [
            r'<img[^>]+alt=["\']([^"\']+)["\']',
            r'title=["\']([^"\']+)["\']',
        ]:
            m = re.search(pat, block, re.I)
            if m and m.group(1).strip():
                title = m.group(1).strip()
                break
        if not title:
            title = "视频 %s" % vid
        pic = ""
        im = re.search(r'(?:src|data-original|data-src)=["\']([^"\']+)["\']', block, re.I)
        if im:
            cand = im.group(1).strip()
            low = cand.lower()
            if not any(x in low for x in ("logo", "avatar", "icon", ".svg", "data:image")):
                if cand.startswith("//"):
                    pic = "https:" + cand
                elif cand.startswith("/"):
                    pic = host.rstrip("/") + cand
                else:
                    pic = cand
        remarks = ""
        for pat in [
            r'class=["\'][^"\']*imagelabel-bottom-(?:left|right)[^"\']*["\'][^>]*>([\s\S]*?)</div>',
            r'<span[^>]+class=["\'][^"\']*badge[^"\']*["\'][^>]*>([^<]+)</span>',
        ]:
            for m in re.finditer(pat, block, re.I):
                t = _clean(m.group(1))
                if t and not t.startswith("fa-"):
                    remarks = (remarks + " " + t).strip()
        seen.add(path)
        out.append({
            "vod_id": path,
            "vod_name": _clean(title)[:80],
            "vod_pic": pic,
            "vod_remarks": remarks[:40],
        })
    return out


async def home(params, context):
    try:
        host = await _discover_host()
        status, body, _ = await _http(host + "/")
        items = _cards(body, host)[:30]
        if not items:
            # 主站首页可能 500（如 ptt6.com），分类页正常时用首个分类兜底
            for cls in CLASSES:
                s2, b2, _ = await _http("%s/p/%s" % (host, cls["type_id"]), host + "/")
                items = _cards(b2, host)[:30]
                if items:
                    break
        await OmniBox.log("info", "[home] host=%s status=%s cards=%s" % (host, status, len(items)))
        return {"class": CLASSES, "list": items, "filters": {}}
    except Exception as e:
        await OmniBox.log("error", "[home] %s" % e)
        return {"class": CLASSES, "list": [], "filters": {}}


async def category(params, context):
    p = params or {}
    tid = str(p.get("categoryId") or p.get("tid") or p.get("type_id") or "1").strip()
    try:
        page = max(1, int(p.get("page") or 1))
    except Exception:
        page = 1
    c_val = str(p.get("c") or "").strip()
    area = str(p.get("area_id") or "").strip()
    year = str(p.get("year") or "").strip()
    try:
        host = await _discover_host()
        tid = tid.replace("/p/", "").strip("/")
        if c_val:
            path = "/p/%s/c/%s" % (tid, c_val)
        else:
            path = "/p/%s" % tid
        qs = []
        if area:
            qs.append("area_id=%s" % area)
        if year:
            qs.append("year=%s" % year)
        if page > 1:
            qs.append("page=%d" % page)
        url = host + path + (("?" + "&".join(qs)) if qs else "")
        status, body, _ = await _http(url, host + "/")
        items = _cards(body, host)
        return {
            "list": items,
            "page": page,
            "pagecount": page + (1 if len(items) >= 24 else 0),
            "total": len(items),
        }
    except Exception as e:
        await OmniBox.log("error", "[category] %s" % e)
        return {"list": [], "page": page, "pagecount": 0, "total": 0}


async def search(params, context):
    p = params or {}
    key = str(p.get("keyword") or p.get("wd") or p.get("key") or "").strip()
    try:
        page = max(1, int(p.get("page") or 1))
    except Exception:
        page = 1
    if not key:
        return {"list": [], "page": 1, "pagecount": 0, "total": 0}
    try:
        host = await _discover_host()
        # 站内搜索入口是 /node/search?keywords=（旧 /search/ 路由已 503）
        path = "/node/search?keywords=%s" % quote(key)
        if page > 1:
            path += "&page=%d" % page
        status, body, _ = await _http(host + path, host + "/")
        items = _cards(body, host)
        if not items:
            status, body, _ = await _http(host + "/search/" + quote(key), host + "/")
            items = _cards(body, host)
        if not items:
            await OmniBox.log("warn", "[xiaoqiyingyuan] search empty status=%s key=%s" % (status, key))
        return {"list": items, "page": page, "pagecount": page + (1 if len(items) >= 24 else 0), "total": len(items)}
    except Exception as e:
        await OmniBox.log("error", "[search] %s" % e)
        return {"list": [], "page": page, "pagecount": 0, "total": 0}


async def detail(params, context):
    p = params or {}
    vid = str(p.get("videoId") or p.get("id") or p.get("vod_id") or "").strip()
    m = re.search(r"(\d+)", vid)
    if not m:
        return {"list": []}
    vid = m.group(1)
    try:
        host = await _discover_host()
        status1, play_html, _ = await _http("%s/%s" % (host, vid), host + "/")
        status2, detail_html, _ = await _http("%s/v/%s" % (host, vid), host + "/")
        html = play_html or detail_html
        if not html:
            return {"list": []}
        title = ""
        tm = re.search(r"<title>(.*?)</title>", detail_html or play_html, re.I)
        if tm:
            title = _clean(tm.group(1).split("-")[0])
        pic = ""
        for src in (play_html, detail_html):
            om = re.search(r'<meta[^>]+property=["\']og:image["\'][^>]+content=["\']([^"\']+)', src or "", re.I)
            if om:
                pic = om.group(1).strip()
                break
        if pic.startswith("//"):
            pic = "https:" + pic
        elif pic.startswith("/"):
            pic = host + pic

        ep_numbers = []
        for full_h, ep_num, line_cd, text_num in re.findall(
            r'<a[^>]+class=["\'][^"\']*seq[^"\']*["\'][^>]+href=["\'](/%s/(\d+)(?:/(\d+))?)["\'][^>]*>([^<]+)</a>' % vid,
            (play_html or "") + (detail_html or ""),
            re.I,
        ):
            n = int(ep_num)
            if n not in ep_numbers:
                ep_numbers.append(n)
        if not ep_numbers:
            tm = re.search(r'"total":\s*(\d+)', (play_html or "") + (detail_html or ""))
            ep_numbers = list(range(1, int(tm.group(1)) + 1)) if tm else [1]
        else:
            ep_numbers.sort()

        lines = []
        tab = re.search(r'<ul[^>]+class=["\'][^"\']*nav-tabs[^"\']*["\'][^>]*>([\s\S]*?)</ul>', play_html or "", re.I)
        if tab:
            for href, line_code, tab_name in re.findall(
                r'<a[^>]+href=["\'](/%s/\d+/(\d+))["\'][^>]*>([\s\S]*?)</a>' % vid,
                tab.group(1), re.I,
            ):
                name = _clean(tab_name)
                if name and not any(x in name for x in ("排序", "选集", "快捷键")):
                    lines.append((name, line_code))
        if not lines:
            for l_code, l_name in re.findall(
                r'href=["\']/%s/1/(\d+)["\'][^>]*>([^<]+)</a>' % vid, play_html or "", re.I
            ):
                if l_name.strip():
                    lines.append((l_name.strip(), l_code))

        sources = []
        single = len(ep_numbers) <= 1
        if lines:
            for l_name, l_code in lines:
                eps = []
                for ep in ep_numbers:
                    eps.append({
                        "name": "正片" if single else ("第%d集" % ep),
                        "playId": "/%s/%d/%s" % (vid, ep, l_code),
                    })
                sources.append({"name": l_name, "episodes": eps})
        else:
            eps = []
            for ep in ep_numbers:
                eps.append({
                    "name": "正片" if single else ("第%d集" % ep),
                    "playId": "/%s/%d" % (vid, ep),
                })
            sources.append({"name": "默认", "episodes": eps})

        return {
            "list": [{
                "vod_id": vid,
                "vod_name": title or ("视频 %s" % vid),
                "vod_pic": pic,
                "vod_remarks": "",
                "vod_play_sources": sources,
            }]
        }
    except Exception as e:
        await OmniBox.log("error", "[detail] %s" % e)
        return {"list": []}


async def play(params, context):
    p = params or {}
    pid = str(p.get("playId") or p.get("id") or p.get("url") or "").strip()
    host = _site or DEFAULT_HOST
    headers = {"User-Agent": UA, "Referer": host + "/"}
    if pid.startswith("http") and re.search(r"\.(m3u8|mp4)(\?|$)", pid, re.I):
        return {"urls": [{"name": "play", "url": pid}], "parse": 0, "header": headers}
    try:
        if not pid.startswith("http"):
            if not pid.startswith("/"):
                pid = "/" + pid
            url = host + pid
        else:
            url = pid
        status, html, _ = await _http(url, host + "/")
        m3u8 = ""
        m = re.search(r'<source[^>]+src=["\']([^"\']+\.m3u8[^"\']*)["\']', html, re.I)
        if m:
            m3u8 = m.group(1).strip()
        if not m3u8:
            m = re.search(r'"contentUrl":\s*["\']([^"\']+\.m3u8[^"\']*)["\']', html, re.I)
            if m:
                m3u8 = m.group(1).replace("\\/", "/")
        if not m3u8:
            m = re.search(r'https?://[^"\'\s<>]+\.m3u8[^"\'\s<>]*', html)
            if m:
                m3u8 = m.group(0).replace("\\/", "/")
        if not m3u8:
            im = re.search(r'<iframe[^>]+src=["\']([^"\']+)["\']', html, re.I)
            if im:
                sub = im.group(1).strip()
                if sub.startswith("//"):
                    sub = "https:" + sub
                elif sub.startswith("/"):
                    sub = host + sub
                _, ifr, _ = await _http(sub, url)
                m = re.search(r'https?://[^"\'\s<>]+\.m3u8[^"\'\s<>]*', ifr or "")
                if m:
                    m3u8 = m.group(0).replace("\\/", "/")
        if m3u8:
            if m3u8.startswith("//"):
                m3u8 = "https:" + m3u8
            return {"urls": [{"name": "play", "url": m3u8}], "parse": 0, "header": headers}
        return {"urls": [{"name": "play", "url": url}], "parse": 1, "header": headers}
    except Exception as e:
        await OmniBox.log("error", "[play] %s" % e)
        return {"urls": [], "parse": 0, "header": headers}


if __name__ == "__main__":
    run({"home": home, "category": category, "detail": detail, "search": search, "play": play})
