# -*- coding: utf-8 -*-
# @name 半糖直播
# @version 1.0.0
# @downloadURL https://raw.githubusercontent.com/becauseyour/yingshi/main/18plus/半糖直播.py
# @description 半糖直播（OmniBox 精简）：probe map 列表 + CDN FLV 直链（完整加密 API 在 DC 侧不稳定）

import json
import re
import time

from spider_runner import OmniBox, run

MAP_URL = "https://btprobe.fengxue556.ccwu.cc/map"
CDN_HOST = "http://x.7kv5kqq7k77g.hebeisaixin.com"
UA = "Dart/3.3 (dart:io)"
PAGE_SIZE = 30

_map = None
_map_at = 0
MAP_TTL = 300


async def _load_map():
    global _map, _map_at
    now = time.time()
    if isinstance(_map, dict) and now - _map_at < MAP_TTL:
        return _map
    try:
        res = await OmniBox.request(
            MAP_URL,
            {"method": "GET", "headers": {"User-Agent": UA, "Accept": "application/json"}, "timeout": 12},
        )
        body = res.get("body") or ""
        if isinstance(body, bytes):
            body = body.decode("utf-8", "ignore")
        data = json.loads(body)
        if isinstance(data, dict):
            _map = data
            _map_at = now
            await OmniBox.log("info", "[map] rooms=%s" % len(data))
            return _map
    except Exception as e:
        await OmniBox.log("warn", "[map] %s" % e)
    return _map if isinstance(_map, dict) else {}


def _items_from_map(data):
    items = []
    for rid, ent in (data or {}).items():
        if not isinstance(ent, dict):
            continue
        real = str(ent.get("real") or "").strip()
        name = str(ent.get("name") or rid).strip()
        if not real.isdigit():
            continue
        items.append({
            "vod_id": str(rid),
            "vod_name": name[:40] or ("房间 %s" % rid),
            "vod_pic": "",
            "vod_remarks": "直播",
            "_real": real,
        })
    # newer ts first if present
    def key(it):
        ent = (data or {}).get(it["vod_id"]) or {}
        try:
            return -int(ent.get("ts") or 0)
        except Exception:
            return 0
    items.sort(key=key)
    return items


async def home(params, context):
    data = await _load_map()
    items = _items_from_map(data)[:PAGE_SIZE]
    classes = [
        {"type_id": "all", "type_name": "全部房间"},
        {"type_id": "public", "type_name": "公开房"},
    ]
    return {"class": classes, "list": items, "filters": {}}


async def category(params, context):
    p = params or {}
    try:
        page = max(1, int(p.get("page") or 1))
    except Exception:
        page = 1
    data = await _load_map()
    all_items = _items_from_map(data)
    start = (page - 1) * PAGE_SIZE
    page_items = all_items[start: start + PAGE_SIZE]
    pagecount = max(1, (len(all_items) + PAGE_SIZE - 1) // PAGE_SIZE)
    return {
        "list": page_items,
        "page": page,
        "pagecount": pagecount,
        "total": len(all_items),
    }


async def search(params, context):
    p = params or {}
    key = str(p.get("keyword") or p.get("wd") or p.get("key") or "").strip().lower()
    try:
        page = max(1, int(p.get("page") or 1))
    except Exception:
        page = 1
    if not key or page > 1:
        return {"list": [], "page": page, "pagecount": 1, "total": 0}
    data = await _load_map()
    out = []
    for it in _items_from_map(data):
        if key in it["vod_name"].lower() or key == it["vod_id"]:
            out.append(it)
    return {"list": out[:60], "page": 1, "pagecount": 1, "total": len(out)}


async def detail(params, context):
    p = params or {}
    rid = str(p.get("videoId") or p.get("id") or p.get("vod_id") or "").strip()
    if not rid:
        return {"list": []}
    data = await _load_map()
    ent = data.get(rid) if isinstance(data, dict) else None
    name = rid
    real = ""
    if isinstance(ent, dict):
        name = str(ent.get("name") or rid)
        real = str(ent.get("real") or "")
    play_id = real if real.isdigit() else rid
    return {
        "list": [{
            "vod_id": rid,
            "vod_name": name,
            "vod_pic": "",
            "vod_remarks": "直播中",
            "vod_play_sources": [{
                "name": "半糖",
                "episodes": [{"name": "直播", "playId": play_id}],
            }],
        }]
    }


async def play(params, context):
    p = params or {}
    pid = str(p.get("playId") or p.get("id") or p.get("url") or "").strip()
    headers = {"User-Agent": UA}
    if pid.startswith("http"):
        return {"urls": [{"name": "play", "url": pid}], "parse": 0, "header": headers}
    # map room id -> real if needed
    if pid.isdigit():
        data = await _load_map()
        ent = data.get(pid) if isinstance(data, dict) else None
        if isinstance(ent, dict) and str(ent.get("real") or "").isdigit():
            pid = str(ent["real"])
        url = CDN_HOST + "/live/" + pid + ".flv"
        return {"urls": [{"name": "play", "url": url}], "parse": 0, "header": headers}
    return {"urls": [], "parse": 0, "header": headers}


if __name__ == "__main__":
    run({"home": home, "category": category, "detail": detail, "search": search, "play": play})
