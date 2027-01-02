# -*- coding: utf-8 -*-
# @name 吃瓜全家桶
# @version 1.0.1
# @downloadURL https://raw.githubusercontent.com/becauseyour/yingshi/main/18plus/吃瓜全家桶.py
# @description 吃瓜全家桶（OmniBox）：多平台吃瓜聚合（吃瓜网/51吃瓜/91吃瓜/718吃瓜）。品牌统一为小七影视。

import re
from urllib.parse import quote
from spider_runner import OmniBox, run

UA = "Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1"

PLATFORMS = [
    ("cgw", "吃瓜网", "https://cgw666.com"),
    ("cg51", "51吃瓜", "https://51cg1.com"),
    ("cg91", "91吃瓜", "https://www.91cg1.com"),
    ("cg718", "718吃瓜", "https://www.718yule.com"),
]


async def _get(url, referer="", timeout=12):
    res = await OmniBox.request(url, {
        "method": "GET",
        "headers": {"User-Agent": UA, "Referer": referer or url},
        "timeout": timeout,
    })
    body = res.get("body") or ""
    if isinstance(body, bytes):
        body = body.decode("utf-8", errors="ignore")
    return str(body)


def _clean(s):
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", "", s or "")).strip()


def _parse_cards(html, host):
    items, seen = [], set()
    for m in re.finditer(r'href="(?:https?://[^/]+)?/(?:archives|events)/(\d+)/?[^"]*"[^>]*>(.*?)</a>', html or "", re.S):
        aid = m.group(1)
        if aid in seen:
            continue
        seen.add(aid)
        title = _clean(m.group(2))
        if len(title) < 4:
            continue
        items.append({"vod_id": f"{host}|{aid}", "vod_name": title, "vod_pic": "", "vod_remarks": ""})
    return items


async def home(params, context):
    classes = [{"type_id": pid, "type_name": name} for pid, name, _ in PLATFORMS]
    try:
        _, _, host = PLATFORMS[0]
        html = await _get(host + "/", host)
        return {"class": classes, "list": _parse_cards(html, host)[:20], "filters": {}}
    except Exception as e:
        await OmniBox.log("error", f"[home] {e}")
        return {"class": classes, "list": [], "filters": {}}


async def category(params, context):
    try:
        p = params or {}
        pid = str(p.get("categoryId") or p.get("type_id") or "cgw")
        page = int(p.get("page") or 1)
        host = next((h for i, n, h in PLATFORMS if i == pid), PLATFORMS[0][2])
        path = f"/page/{page}/" if page > 1 else "/"
        html = await _get(host + path, host)
        items = _parse_cards(html, host)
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
        items = []
        for pid, name, host in PLATFORMS:
            html = await _get(f"{host}/search/{quote(keyword)}/", host)
            items.extend(_parse_cards(html, host))
        return {"list": items[:40], "page": 1, "pagecount": 1, "total": len(items)}
    except Exception as e:
        await OmniBox.log("error", f"[search] {e}")
        return {"list": [], "page": 1, "pagecount": 0, "total": 0}


async def detail(params, context):
    try:
        p = params or {}
        vid = str(p.get("videoId") or p.get("id") or "").strip()
        if "|" not in vid:
            return {"list": []}
        host, aid = vid.split("|", 1)
        html = await _get(f"{host}/archives/{aid}/", host)
        title = ""
        m = re.search(r"<h1[^>]*>([^<]+)</h1>", html)
        if m:
            title = _clean(m.group(1))
        # extract video urls（dplayer data-config 里是转义斜杠 https:\/\/...，先还原）
        urls = []
        for u in re.findall(r'(https?://[^"\'\s]+\.(?:m3u8|mp4)[^"\'\s]*)',
                            re.sub(r"\\u00([0-9a-fA-F]{2})",
                                   lambda m: chr(int(m.group(1), 16)),
                                   (html or "").replace("\\/", "/").replace("&amp;", "&"))):
            if u not in urls:
                urls.append(u)
        eps = [{"name": f"播放{i+1}", "playId": u} for i, u in enumerate(urls[:5])]
        if not eps:
            eps = [{"name": "网页播放", "playId": f"{host}/archives/{aid}/"}]
        return {"list": [{
            "vod_id": vid,
            "vod_name": title or aid,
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
        if ".m3u8" in url or ".mp4" in url:
            return {"urls": [{"name": "播放", "url": url}], "parse": 0, "header": {"User-Agent": UA}}
        return {"urls": [{"name": "网页播放", "url": url}], "parse": 1, "header": {"User-Agent": UA}}
    except Exception as e:
        await OmniBox.log("error", f"[play] {e}")
        return {"urls": [], "parse": 0, "header": {}}


if __name__ == "__main__":
    run({"home": home, "category": category, "detail": detail, "search": search, "play": play})
