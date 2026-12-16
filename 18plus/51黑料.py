# -*- coding: utf-8 -*-
# @name 51黑料
# @version 1.0.1
# @downloadURL https://raw.githubusercontent.com/becauseyour/yingshi/main/18plus/51黑料.py
# @description 51黑料（OmniBox）：多域名探测 + article/dplayer 解析

import json
import re
from urllib.parse import quote

from spider_runner import OmniBox, run

HOSTS = [
    "https://jetyz1.gpffpmvp.cc",
    "https://jetyz1.wqbxlomb.cc",
    "https://x91hl.cc",
]
UA = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/128.0.0.0 Safari/537.36"
)
FALLBACK_CATS = [
    ("jinriheiliao", "今日黑料"),
    ("wanghongheiliao", "明星网红"),
    ("shenghuoheiliao", "素人私拍"),
    ("toupaixiemi", "偷拍泄密"),
    ("xiaoyuanyinluan", "校园淫乱"),
    ("luanlunshequ", "乱伦社区"),
    ("lieqizhongkou", "猎奇重口"),
    ("jingxuanheji", "探花精选"),
    ("gouxueduanju", "AI短剧"),
    ("bilujingping", "网黄专区"),
    ("AVnvyou", "AV女优"),
    ("AIfuli", "精选动漫"),
    ("bichiregua", "必吃热瓜"),
    ("zhutidasai", "主题大赛"),
]

_site = ""
_headers = {}


def _base_headers(host=""):
    h = {
        "User-Agent": UA,
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,*/*;q=0.8",
        "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
        "Connection": "keep-alive",
    }
    if host:
        h["Referer"] = host.rstrip("/") + "/"
        h["Origin"] = host.rstrip("/")
    return h


async def _http(url, host_hint=""):
    headers = _headers or _base_headers(host_hint)
    try:
        res = await OmniBox.request(
            url, {"method": "GET", "headers": headers, "timeout": 15}
        )
        body = res.get("body") or ""
        if isinstance(body, bytes):
            body = body.decode("utf-8", "ignore")
        body = str(body)
        status = int(res.get("statusCode") or 0)
        final = (res.get("url") or url or "").strip()
        return status, body, final
    except Exception as e:
        await OmniBox.log("warn", "[http] %s %s" % (url, e))
        return 0, "", url


async def _ensure_host():
    global _site, _headers
    if _site:
        return _site
    for h in HOSTS:
        try:
            status, body, final = await _http(h + "/", h)
            ok = len(body) > 2000 and ("/archives/" in body or "<article" in body)
            if ok:
                m = re.match(r"(https?://[^/?#]+)", final or h)
                _site = (m.group(1) if m else h).rstrip("/")
                _headers = _base_headers(_site)
                await OmniBox.log(
                    "info",
                    "[init] host=%s size=%s status=%s" % (_site, len(body), status),
                )
                return _site
        except Exception as e:
            await OmniBox.log("warn", "[init] skip %s: %s" % (h, e))
    _site = HOSTS[0]
    _headers = _base_headers(_site)
    await OmniBox.log("info", "[init] fallback %s" % _site)
    return _site


def _clean(text):
    if not text:
        return ""
    text = re.sub(r"<[^>]+>", "", str(text))
    text = (
        text.replace("&", "&")
        .replace(""", '"')
        .replace("&#39;", "'")
        .replace("<", "<")
        .replace(">", ">")
        .replace("&raquo;", "")
    )
    return re.sub(r"\s+", " ", text).strip()


def _parse_cats(html):
    classes, seen = [], set()
    for href, name in re.findall(
        r'href="(/category/([^/"]+)/)"[^>]*>([^<]{2,30})</a>',
        html or "",
    ):
        slug = href.strip("/").split("/")[-1]
        name = name.strip()
        if not slug or not name or slug in seen:
            continue
        if name in ("首页", "分类", "更多"):
            continue
        seen.add(slug)
        classes.append({"type_id": slug, "type_name": name})
    if not classes:
        classes = [{"type_id": t, "type_name": n} for t, n in FALLBACK_CATS]
    return classes


def _cards(html):
    out, seen = [], set()
    if not html:
        return out
    articles = re.findall(r"<article[\s\S]*?</article>", html, re.I)
    chunks = articles if articles else []
    if not chunks:
        for m in re.finditer(
            r'<a[^>]+href="(?:https?://[^"/]+)?(/archives/\d+/)"[^>]*>([\s\S]{0,800}?)</a>',
            html,
            re.I,
        ):
            chunks.append(m.group(0))
    for art in chunks:
        am = re.search(r'href="(?:https?://[^"/]+)?/archives/(\d+)/?"', art)
        if not am:
            continue
        vid = am.group(1)
        if vid in seen:
            continue
        title = ""
        for pat in [
            r'alt="([^"]{4,200})"',
            r"<h[123][^>]*>([\s\S]*?)</h[123]>",
            r'title="([^"]{4,200})"',
            r'class="[^"]*(?:entry-title|post-title)[^"]*"[^>]*>([\s\S]*?)</',
        ]:
            tm = re.search(pat, art, re.I)
            if tm:
                title = _clean(tm.group(1))
                if title and "主屏幕" not in title and "RSS" not in title:
                    break
                title = ""
        if not title:
            continue
        seen.add(vid)
        pic = ""
        for pat in [
            r'z-image-loader-url="([^"]+)"',
            r"loadBannerDirect\('([^']+)'",
            r"loadImage\('([^']+)'",
            r'(https?://[^"\'\s)]+\.(?:jpg|jpeg|png|webp)[^"\'\s)]*)',
        ]:
            pm = re.search(pat, art, re.I)
            if pm:
                cand = pm.group(1).strip()
                if cand and "logo" not in cand.lower() and ".svg" not in cand:
                    pic = cand
                    break
        if pic.startswith("//"):
            pic = "https:" + pic
        out.append({
            "vod_id": vid,
            "vod_name": title[:120],
            "vod_pic": pic,
            "vod_remarks": "",
        })
    return out


def _players(html):
    players = []
    if not html:
        return players
    configs = re.findall(r"data-config\s*=\s*'([^']*)'", html)
    configs += re.findall(r'data-config\s*=\s*"([^"]*)"', html)
    for i, raw in enumerate(configs):
        try:
            cfg = json.loads(raw.replace("\\/", "/").replace(""", '"'))
        except Exception:
            continue
        video = cfg.get("video") if isinstance(cfg, dict) else None
        if not isinstance(video, dict):
            continue
        url = str(video.get("url") or "").strip()
        if not url:
            continue
        players.append(("P%d" % (i + 1), url))
    if not players:
        for m in re.finditer(
            r'https?://[^"\'\s<>\\]+\.m3u8[^"\'\s<>\\]*',
            html.replace("\\/", "/"),
        ):
            players.append(("正片", m.group(0)))
            break
    return players


async def home(params, context):
    try:
        host = await _ensure_host()
        status, body, _ = await _http(host + "/", host)
        classes = _parse_cats(body)
        items = _cards(body)[:30]
        await OmniBox.log(
            "info",
            "[home] host=%s status=%s size=%s cards=%s cats=%s"
            % (host, status, len(body), len(items), len(classes)),
        )
        return {"class": classes, "list": items, "filters": {}}
    except Exception as e:
        await OmniBox.log("error", "[home] %s" % e)
        return {
            "class": [{"type_id": t, "type_name": n} for t, n in FALLBACK_CATS],
            "list": [],
            "filters": {},
        }


async def category(params, context):
    p = params or {}
    tid = str(p.get("categoryId") or p.get("tid") or p.get("type_id") or "").strip()
    try:
        page = max(1, int(p.get("page") or 1))
    except Exception:
        page = 1
    try:
        host = await _ensure_host()
        if tid.startswith("/category/"):
            slug = tid.strip("/").split("/")[-1]
        else:
            slug = tid
        if not slug:
            path = "/" if page <= 1 else "/page/%d/" % page
        else:
            path = (
                "/category/%s/" % slug
                if page <= 1
                else "/category/%s/%d/" % (slug, page)
            )
        status, body, _ = await _http(host + path, host)
        items = _cards(body)
        await OmniBox.log(
            "info",
            "[category] %s page=%s status=%s cards=%s"
            % (path, page, status, len(items)),
        )
        return {
            "list": items,
            "page": page,
            "pagecount": page + (1 if len(items) >= 12 else 0),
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
        host = await _ensure_host()
        kw = quote(key)
        path = "/search/%s/" % kw if page <= 1 else "/search/%s/%d/" % (kw, page)
        status, body, _ = await _http(host + path, host)
        items = _cards(body)
        return {"list": items, "page": page, "pagecount": 1, "total": len(items)}
    except Exception as e:
        await OmniBox.log("error", "[search] %s" % e)
        return {"list": [], "page": page, "pagecount": 0, "total": 0}


async def detail(params, context):
    p = params or {}
    vid = str(p.get("videoId") or p.get("id") or p.get("vod_id") or "").strip()
    if vid.startswith("vod/"):
        vid = vid[4:]
    if vid.startswith("/archives/"):
        m = re.search(r"/archives/(\d+)", vid)
        vid = m.group(1) if m else vid
    if not vid:
        return {"list": []}
    try:
        host = await _ensure_host()
        status, body, _ = await _http("%s/archives/%s/" % (host, vid), host)
        if not body:
            return {"list": []}
        title = ""
        tm = re.search(r'"headline":\s*"([^"]+)"', body)
        if tm:
            title = _clean(tm.group(1))
        if not title:
            tm = re.search(r"<h1[^>]*>([\s\S]*?)</h1>", body, re.I)
            if tm:
                title = _clean(tm.group(1))
        if not title:
            tm = re.search(r"<title>([^<]+)</title>", body, re.I)
            if tm:
                title = _clean(tm.group(1)).split(" - ")[0].split(" | ")[0]
        pic = ""
        for pat in [
            r'<meta itemprop="image" content="([^"]+)"',
            r'<meta[^>]+property="og:image"[^>]+content="([^"]+)"',
            r'z-image-loader-url="([^"]+)"',
        ]:
            pm = re.search(pat, body, re.I)
            if pm:
                pic = pm.group(1).strip()
                break
        players = _players(body)
        episodes = []
        for i, (name, url) in enumerate(players):
            episodes.append({"name": name or ("P%d" % (i + 1)), "playId": url})
        if not episodes:
            episodes.append({
                "name": "正片",
                "playId": "%s/archives/%s/" % (host, vid),
            })
        return {
            "list": [{
                "vod_id": vid,
                "vod_name": title or vid,
                "vod_pic": pic,
                "vod_remarks": "",
                "vod_play_sources": [{"name": "51黑料", "episodes": episodes}],
            }]
        }
    except Exception as e:
        await OmniBox.log("error", "[detail] %s" % e)
        return {"list": []}


async def play(params, context):
    p = params or {}
    pid = str(p.get("playId") or p.get("id") or p.get("url") or "").strip()
    host = _site or HOSTS[0]
    headers = {
        "User-Agent": UA,
        "Referer": host.rstrip("/") + "/",
        "Origin": host.rstrip("/"),
    }
    if pid.startswith("http") and re.search(r"\.(m3u8|mp4)(\?|$)", pid, re.I):
        return {"urls": [{"name": "播放", "url": pid}], "parse": 0, "header": headers}
    if re.match(r"^\d+$", pid):
        try:
            status, body, _ = await _http("%s/archives/%s/" % (host, pid), host)
            players = _players(body)
            if players:
                return {
                    "urls": [{"name": "播放", "url": players[0][1]}],
                    "parse": 0,
                    "header": headers,
                }
        except Exception:
            pass
    if pid.startswith("http"):
        return {"urls": [{"name": "播放", "url": pid}], "parse": 1, "header": headers}
    return {"urls": [], "parse": 0, "header": headers}


if __name__ == "__main__":
    run({
        "home": home,
        "category": category,
        "detail": detail,
        "search": search,
        "play": play,
    })
