# -*- coding: utf-8 -*-
# @name 欲火聚合直播
# @version 1.0.0
# @downloadURL https://raw.githubusercontent.com/becauseyour/yingshi/main/18plus/欲火聚合直播.py
# @description 欲火/黄播类成人直播聚合（卡哇伊/咪狐/花蝴蝶等），FLV 直链

import json
import re

from spider_runner import OmniBox, run

HOSTS = [
    "http://api.hclyz.com:81/mf",
    "http://api.maiyoux.com:81/mf",
    "http://api.vipmisss.com:81/xcdsw",
]
UA = (
    "Mozilla/5.0 (Linux; Android 13; Pixel 7) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/126.0.0.0 Mobile Safari/537.36"
)
HEADERS = {
    "User-Agent": UA,
    "Accept": "application/json,*/*;q=0.8",
}

_site = ""
_plats = None


async def _get(url, timeout=12):
    try:
        res = await OmniBox.request(url, {"method": "GET", "headers": HEADERS, "timeout": timeout})
        body = res.get("body") or ""
        if isinstance(body, bytes):
            body = body.decode("utf-8", "ignore")
        status = int(res.get("statusCode") or 0)
        if status and status >= 400:
            return ""
        return str(body).strip()
    except Exception:
        return ""


async def _get_json(url):
    text = await _get(url)
    if not text or text[:1] not in ("{", "["):
        return {}
    try:
        return json.loads(text)
    except Exception:
        return {}


async def _site_base():
    global _site
    if _site:
        return _site
    for h in HOSTS:
        data = await _get_json(h.rstrip("/") + "/json.txt")
        if isinstance(data.get("pingtai"), list) and data["pingtai"]:
            _site = h.rstrip("/")
            return _site
    _site = HOSTS[0].rstrip("/")
    return _site


async def _platforms():
    global _plats
    if _plats is not None:
        return _plats
    base = await _site_base()
    data = await _get_json(base + "/json.txt")
    out = []
    for p in data.get("pingtai") or []:
        if not isinstance(p, dict):
            continue
        addr = re.sub(r"^/+", "", str(p.get("address") or "").strip())
        title = str(p.get("title") or "").strip()
        if not addr or not title:
            continue
        pic = str(p.get("xinimg") or p.get("img") or "").strip()
        out.append({"addr": addr, "title": title, "pic": pic})
    _plats = out
    return out


def _room_item(platform_addr, r, host):
    if not isinstance(r, dict):
        return None
    addr = str(r.get("address") or "").strip()
    title = str(r.get("title") or "").strip()
    if not addr or not title or re.search(r"rtmp", addr, re.I):
        return None
    if not addr.startswith("http"):
        return None
    pic = str(r.get("img") or "").strip()
    if pic.startswith("//"):
        pic = "http:" + pic
    elif pic.startswith("/") and host:
        pic = host + pic
    return {
        "vod_id": platform_addr + "@@" + addr,
        "vod_name": title,
        "vod_pic": pic,
        "vod_remarks": "🔴直播",
    }


async def home(params, context):
    plats = await _platforms()
    classes = [{"type_id": p["addr"], "type_name": p["title"]} for p in plats]
    list_items = []
    base = await _site_base()
    if plats:
        data = await _get_json(base + "/" + plats[0]["addr"])
        for r in (data.get("zhubo") or [])[:40]:
            it = _room_item(plats[0]["addr"], r, base)
            if it:
                list_items.append(it)
    return {"class": classes, "list": list_items, "filters": {}}


async def category(params, context):
    p = params or {}
    tid = str(p.get("categoryId") or p.get("tid") or "").strip()
    try:
        page = max(1, int(p.get("page") or 1))
    except Exception:
        page = 1
    if not tid:
        return {"list": [], "page": 1, "pagecount": 0, "total": 0}
    base = await _site_base()
    data = await _get_json(base + "/" + tid.lstrip("/"))
    items = []
    for r in data.get("zhubo") or []:
        it = _room_item(tid, r, base)
        if it:
            items.append(it)
    limit = 60
    start = (page - 1) * limit
    page_items = items[start : start + limit]
    total = len(items)
    pagecount = max(1, (total + limit - 1) // limit) if total else 1
    return {
        "list": page_items,
        "page": page,
        "pagecount": pagecount,
        "limit": limit,
        "total": total,
    }


async def search(params, context):
    p = params or {}
    key = str(p.get("keyword") or "").strip().lower()
    try:
        page = max(1, int(p.get("page") or 1))
    except Exception:
        page = 1
    if page > 1 or not key:
        return {"list": [], "page": page, "pagecount": 0, "total": 0}
    plats = await _platforms()
    base = await _site_base()
    hits = []
    seen = set()
    # 先匹配平台名
    matched = [x for x in plats if key in x["title"].lower()][:5]
    for plat in matched:
        data = await _get_json(base + "/" + plat["addr"])
        for r in data.get("zhubo") or []:
            it = _room_item(plat["addr"], r, base)
            if not it or it["vod_id"] in seen:
                continue
            seen.add(it["vod_id"])
            hits.append(it)
            if len(hits) >= 40:
                break
        if len(hits) >= 40:
            break
    # 再扫几个热门平台房间名
    if len(hits) < 20:
        for plat in plats[:8]:
            if plat in matched:
                continue
            data = await _get_json(base + "/" + plat["addr"])
            for r in data.get("zhubo") or []:
                title = str(r.get("title") or "").lower()
                if key not in title:
                    continue
                it = _room_item(plat["addr"], r, base)
                if not it or it["vod_id"] in seen:
                    continue
                seen.add(it["vod_id"])
                hits.append(it)
                if len(hits) >= 40:
                    break
            if len(hits) >= 40:
                break
    return {"list": hits, "page": 1, "pagecount": 1, "total": len(hits)}


async def detail(params, context):
    p = params or {}
    vid = str(p.get("videoId") or p.get("id") or p.get("vod_id") or "").strip()
    if not vid:
        return {"list": []}
    play_url = vid
    name = "直播"
    pic = ""
    if "@@" in vid:
        plat, play_url = vid.split("@@", 1)
        # 尝试从平台列表拿同房间队列
        base = await _site_base()
        data = await _get_json(base + "/" + plat.lstrip("/"))
        rooms = data.get("zhubo") or []
        episodes = []
        found = False
        for r in rooms:
            addr = str(r.get("address") or "").strip()
            title = str(r.get("title") or "直播").strip()
            if not addr.startswith("http"):
                continue
            if addr == play_url or (not found and play_url in addr):
                found = True
                name = title
                pic = str(r.get("img") or "")
            if found:
                episodes.append({"name": title, "playId": addr})
            if len(episodes) >= 40:
                break
        if not episodes:
            episodes = [{"name": "播放", "playId": play_url}]
        return {
            "list": [{
                "vod_id": vid,
                "vod_name": name,
                "vod_pic": pic,
                "vod_remarks": "🔴直播中",
                "vod_content": "成人直播直链（FLV），地址含时效鉴权，过期请返回分类刷新。",
                "vod_play_sources": [{"name": "直链", "episodes": episodes}],
            }]
        }
    return {
        "list": [{
            "vod_id": vid,
            "vod_name": name,
            "vod_pic": pic,
            "vod_remarks": "🔴直播中",
            "vod_play_sources": [{"name": "直链", "episodes": [{"name": "播放", "playId": play_url}]}],
        }]
    }


async def play(params, context):
    p = params or {}
    pid = str(p.get("playId") or p.get("id") or p.get("url") or "").strip()
    if "@@" in pid:
        pid = pid.split("@@", 1)[-1]
    if not pid.startswith("http"):
        return {"urls": [], "parse": 0, "header": {}}
    base = await _site_base()
    headers = {
        "User-Agent": UA,
        "Referer": base + "/",
    }
    result = {"urls": [{"name": "播放", "url": pid}], "parse": 0, "header": headers}
    low = pid.lower()
    if not any(low.split("?")[0].endswith(s) for s in (".m3u8", ".mp4", ".flv", ".ts")):
        result["format"] = "hls"
    return result


if __name__ == "__main__":
    run({"home": home, "category": category, "detail": detail, "search": search, "play": play})
