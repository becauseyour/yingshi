# -*- coding: utf-8 -*-
# @name 韩小圈2
# @version 1.0.0
# @downloadURL https://raw.githubusercontent.com/becauseyour/yingshi/main/电影电视/韩小圈2.py
# @description 韩小圈（OmniBox）：韩剧/韩国电影/综艺/动漫。品牌已统一为小七影视。

import re
from urllib.parse import quote
from spider_runner import OmniBox, run

HOST = "https://www.jennyhow.com"
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"

CLASS_MAP = [
    ("/hxq/1.html", "最新韩剧"),
    ("/hxq/2.html", "韩国电影"),
    ("/hxq/3.html", "韩国综艺"),
    ("/hxq/4.html", "韩国动漫"),
]


async def _get(path, timeout=12):
    url = path if path.startswith("http") else HOST + path
    res = await OmniBox.request(url, {
        "method": "GET",
        "headers": {"User-Agent": UA, "Referer": HOST + "/"},
        "timeout": timeout,
    })
    body = res.get("body") or ""
    if isinstance(body, bytes):
        body = body.decode("utf-8", errors="ignore")
    return str(body)


def _clean(s):
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", "", s or "")).strip()


def _items(html):
    items, seen = [], set()
    for m in re.finditer(r'href="(/hanxiaoquan/(\d+)\.html)"[^>]*>([^<]{2,40})<', html or ""):
        vid = m.group(2)
        if vid in seen:
            continue
        seen.add(vid)
        title = _clean(m.group(3))
        if not title or len(title) < 2:
            continue
        items.append({"vod_id": vid, "vod_name": title, "vod_pic": "", "vod_remarks": ""})
    return items


async def home(params, context):
    classes = [{"type_id": tid, "type_name": name} for tid, name in CLASS_MAP]
    try:
        html = await _get("/")
        return {"class": classes, "list": _items(html)[:30], "filters": {}}
    except Exception as e:
        await OmniBox.log("error", f"[home] {e}")
        return {"class": classes, "list": [], "filters": {}}


async def category(params, context):
    try:
        p = params or {}
        tid = str(p.get("categoryId") or p.get("type_id") or "/hxq/1.html")
        page = int(p.get("page") or 1)
        path = tid
        if page > 1 and path.endswith(".html"):
            path = path.replace(".html", f"-{page}.html")
        html = await _get(path)
        items = _items(html)
        return {"list": items, "page": page, "pagecount": page + (1 if len(items) >= 10 else 0), "total": len(items)}
    except Exception as e:
        await OmniBox.log("error", f"[category] {e}")
        return {"list": [], "page": 1, "pagecount": 0, "total": 0}


async def search(params, context):
    try:
        p = params or {}
        keyword = (p.get("keyword") or "").strip()
        if not keyword:
            return {"list": [], "page": 1, "pagecount": 0, "total": 0}
        html = await _get(f"/vodsearch/{quote(keyword)}----------1---.html")
        return {"list": _items(html), "page": 1, "pagecount": 1, "total": 0}
    except Exception as e:
        await OmniBox.log("error", f"[search] {e}")
        return {"list": [], "page": 1, "pagecount": 0, "total": 0}


async def detail(params, context):
    try:
        p = params or {}
        vid = str(p.get("videoId") or p.get("id") or "").strip()
        if not vid:
            return {"list": []}
        html = await _get(f"/hanxiaoquan/{vid}.html")
        title = ""
        m = re.search(r"<h1[^>]*>([^<]+)</h1>", html)
        if m:
            title = _clean(m.group(1))
        if not title:
            m = re.search(r"<title>([^<]+)</title>", html)
            if m:
                title = _clean(m.group(1)).split("_")[0]
        # play sources
        eps = []
        for em in re.finditer(r'href="(/hanxiaoquan/\d+[^"]*play[^"]*)"[^>]*>([^<]+)<', html):
            eps.append({"name": _clean(em.group(2)) or "播放", "playId": HOST + em.group(1)})
        if not eps:
            eps = [{"name": "播放", "playId": f"{HOST}/hanxiaoquan/{vid}.html"}]
        return {"list": [{
            "vod_id": vid,
            "vod_name": title or vid,
            "vod_pic": "",
            "vod_remarks": "",
            "vod_play_sources": [{"name": "小七影视", "episodes": eps}],
        }]}
    except Exception as e:
        await OmniBox.log("error", f"[detail] {e}")
        return {"list": []}


async def play(params, context):
    try:
        p = params or {}
        url = str(p.get("playId") or "").strip()
        if not url:
            return {"urls": [], "parse": 0, "header": {}}
        html = await _get(url)
        # try extract m3u8 / player
        m = re.search(r'(https?://[^"\'\s]+\.m3u8[^"\'\s]*)', html)
        if m:
            return {"urls": [{"name": "播放", "url": m.group(1)}], "parse": 0, "header": {"User-Agent": UA, "Referer": HOST + "/"}}
        m = re.search(r'var now=["\']([^"\']+)["\']', html)
        if m:
            return {"urls": [{"name": "播放", "url": m.group(1)}], "parse": 0, "header": {"User-Agent": UA, "Referer": HOST + "/"}}
        m = re.search(r'player_aaaa\s*=\s*(\{[^}]+\})', html)
        if m:
            import json
            try:
                data = json.loads(m.group(1))
                u = data.get("url") or ""
                if u:
                    return {"urls": [{"name": "播放", "url": u}], "parse": 0, "header": {"User-Agent": UA, "Referer": HOST + "/"}}
            except Exception:
                pass
        return {"urls": [{"name": "网页播放", "url": url}], "parse": 1, "header": {"User-Agent": UA, "Referer": HOST + "/"}}
    except Exception as e:
        await OmniBox.log("error", f"[play] {e}")
        return {"urls": [], "parse": 0, "header": {}}


if __name__ == "__main__":
    run({"home": home, "category": category, "detail": detail, "search": search, "play": play})
