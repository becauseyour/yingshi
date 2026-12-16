# -*- coding: utf-8 -*-
# @name 51黑料
# @version 1.0.0
# @downloadURL https://raw.githubusercontent.com/becauseyour/yingshi/main/18plus/51黑料.py
# @description 51黑料（OmniBox）：黑料/吃瓜类站，dplayer 直链

import json
import re
from urllib.parse import quote

from spider_runner import OmniBox, run

HOSTS = [
    "https://jetyz1.gpffpmvp.cc",
    "https://jetyz1.wqbxlomb.cc",
]
UA = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/128.0.0.0 Safari/537.36"
)
CATS = [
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

_host = ""


async def _req(url, referer=""):
    headers = {
        "User-Agent": UA,
        "Referer": referer or (url.rsplit("/", 1)[0] + "/"),
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
        "Accept-Language": "zh-CN,zh;q=0.9",
    }
    try:
        res = await OmniBox.request(url, {"method": "GET", "headers": headers, "timeout": 15})
        body = res.get("body") or ""
        if isinstance(body, bytes):
            body = body.decode("utf-8", "ignore")
        status = int(res.get("statusCode") or 0)
        final = res.get("url") or url
        if status and status >= 400:
            return "", final
        return str(body), final
    except Exception:
        return "", url


async def _host():
    global _host
    if _host:
        return _host
    for h in HOSTS:
        body, final = await _req(h + "/")
        if body and "/archives/" in body:
            m = re.match(r"(https?://[^/]+)", final or h)
            _host = (m.group(1) if m else h).rstrip("/")
            return _host
    _host = HOSTS[0]
    return _host


def _clean(text):
    if not text:
        return ""
    text = re.sub(r"<[^>]+>", "", str(text))
    return text.replace("&amp;", "&").replace("&quot;", '"').replace("&#39;", "'").strip()


def _cards(html):
    out, seen = [], set()
    if not html:
        return out
    for m in re.finditer(r"<article[^>]*>(.*?)</article>", html, re.S | re.I):
        inner = m.group(1)
        am = re.search(r'href="(?:https?://[^"/]+)?/archives/(\d+)/"', inner)
        if not am:
            continue
        vid = am.group(1)
        if vid in seen:
            continue
        tm = re.search(r'alt="([^"]*)"', inner)
        title = _clean(tm.group(1)) if tm else ""
        if not title:
            continue
        seen.add(vid)
        pm = re.search(r'z-image-loader-url="([^"]+)"', inner)
        pic = pm.group(1).strip() if pm else ""
        out.append({
            "vod_id": vid,
            "vod_name": title,
            "vod_pic": pic,
            "vod_remarks": "",
        })
    return out


def _players(html):
    players = []
    if not html:
        return players
    for m in re.finditer(r'<div class="dplayer"[^>]*>', html, re.I):
        tag = m.group(0)
        tm = re.search(r'data-video_title="([^"]*)"', tag)
        cm = re.search(r"data-config='([^']*)'", tag)
        if not cm:
            cm = re.search(r'data-config="([^"]*)"', tag)
        if not cm:
            continue
        try:
            cfg = json.loads(cm.group(1).replace("\\/", "/").replace("&quot;", '"'))
        except Exception:
            continue
        video = cfg.get("video") if isinstance(cfg, dict) else None
        if not isinstance(video, dict):
            continue
        url = str(video.get("url") or "").strip()
        if not url:
            continue
        title = _clean(tm.group(1)) if tm else ""
        players.append((title, url))
    return players


async def home(params, context):
    host = await _host()
    classes = [{"type_id": tid, "type_name": name} for tid, name in CATS]
    body, _ = await _req(host + "/")
    items = _cards(body)[:30]
    return {"class": classes, "list": items, "filters": {}}


async def category(params, context):
    p = params or {}
    tid = str(p.get("categoryId") or p.get("tid") or "").strip()
    try:
        page = max(1, int(p.get("page") or 1))
    except Exception:
        page = 1
    host = await _host()
    if not tid:
        path = "/" if page <= 1 else "/page/%d/" % page
    else:
        path = "/category/%s/" % tid if page <= 1 else "/category/%s/%d/" % (tid, page)
    body, _ = await _req(host + path)
    items = _cards(body)
    return {
        "list": items,
        "page": page,
        "pagecount": page + (1 if len(items) >= 15 else 0),
        "total": len(items),
    }


async def search(params, context):
    p = params or {}
    key = str(p.get("keyword") or "").strip()
    try:
        page = max(1, int(p.get("page") or 1))
    except Exception:
        page = 1
    if not key:
        return {"list": [], "page": 1, "pagecount": 0, "total": 0}
    host = await _host()
    kw = quote(key)
    path = "/search/%s/" % kw if page <= 1 else "/search/%s/%d/" % (kw, page)
    body, _ = await _req(host + path)
    items = _cards(body)
    return {"list": items, "page": page, "pagecount": 1, "total": len(items)}


async def detail(params, context):
    p = params or {}
    vid = str(p.get("videoId") or p.get("id") or p.get("vod_id") or "").strip()
    if vid.startswith("vod/"):
        vid = vid[4:]
    if not vid:
        return {"list": []}
    host = await _host()
    body, _ = await _req("%s/archives/%s/" % (host, vid), host + "/")
    if not body:
        return {"list": []}
    title = ""
    tm = re.search(r'"headline":\s*"([^"]+)"', body)
    if tm:
        title = _clean(tm.group(1))
    if not title:
        tm = re.search(r"<title>([^<]+)</title>", body, re.I)
        if tm:
            title = _clean(tm.group(1)).split(" - ")[0].strip()
    pic = ""
    pm = re.search(r'<meta itemprop="image" content="([^"]+)"', body)
    if pm:
        pic = pm.group(1).strip()
    players = _players(body)
    episodes = []
    for i, (ptitle, purl) in enumerate(players):
        name = ptitle or ("P%d" % (i + 1) if len(players) > 1 else "正片")
        episodes.append({"name": name, "playId": purl})
    if not episodes:
        episodes.append({"name": "正片", "playId": "%s/archives/%s/" % (host, vid)})
    return {
        "list": [{
            "vod_id": vid,
            "vod_name": title or vid,
            "vod_pic": pic,
            "vod_remarks": "",
            "vod_play_sources": [{"name": "51黑料", "episodes": episodes}],
        }]
    }


async def play(params, context):
    p = params or {}
    pid = str(p.get("playId") or p.get("id") or "").strip()
    host = await _host()
    headers = {"User-Agent": UA, "Referer": host + "/", "Origin": host}
    if pid.startswith("http") and re.search(r"\.(m3u8|mp4)(\?|$)", pid, re.I):
        return {"urls": [{"name": "播放", "url": pid}], "parse": 0, "header": headers}
    if "/archives/" in pid:
        return {"urls": [{"name": "播放", "url": pid}], "parse": 1, "header": headers}
    if re.match(r"^\d+$", pid):
        body, _ = await _req("%s/archives/%s/" % (host, pid), host + "/")
        players = _players(body)
        if players:
            return {"urls": [{"name": "播放", "url": players[0][1]}], "parse": 0, "header": headers}
    return {"urls": [{"name": "播放", "url": pid}], "parse": 1, "header": headers}


if __name__ == "__main__":
    run({"home": home, "category": category, "detail": detail, "search": search, "play": play})
