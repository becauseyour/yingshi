# -*- coding: utf-8 -*-
# @name EcoHub影视
# @version 1.1.0
# @downloadURL https://raw.githubusercontent.com/becauseyour/yingshi/main/电影电视/EcoHub影视.py
# @description EcoHub影视（OmniBox）：站点改版后旧 /api/index 等接口 404，改用站内公开 TVBox provide 接口 /api/provide/vod

import re
import json
from urllib.parse import urlencode
from spider_runner import OmniBox, run

HOST = "https://eco.fe-spark.cn"
API = HOST + "/api/provide/vod"
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/120.0.0.0 Safari/537.36"

FALLBACK_CATS = [
    {"type_id": "1", "type_name": "电影"},
    {"type_id": "2", "type_name": "电视剧"},
    {"type_id": "3", "type_name": "动漫"},
    {"type_id": "4", "type_name": "综艺"},
    {"type_id": "5", "type_name": "纪录片"},
    {"type_id": "23", "type_name": "体育赛事"},
    {"type_id": "27", "type_name": "短剧"},
]


async def _api(params):
    try:
        url = API + "?" + urlencode({k: v for k, v in params.items() if v not in (None, "")})
        res = await OmniBox.request(url, {
            "method": "GET",
            "headers": {"User-Agent": UA, "Referer": HOST + "/", "Origin": HOST},
            "timeout": 15,
        })
        body = res.get("body") or ""
        if body.strip().startswith("{"):
            return json.loads(body)
        return {}
    except Exception:
        return {}


def _cards(arr):
    out, seen = [], set()
    for it in arr or []:
        vid = str(it.get("vod_id") or "")
        if not vid or vid in seen:
            continue
        seen.add(vid)
        out.append({
            "vod_id": vid,
            "vod_name": str(it.get("vod_name") or ""),
            "vod_pic": str(it.get("vod_pic") or ""),
            "vod_remarks": str(it.get("vod_remarks") or ""),
        })
    return out


def _classes(data):
    cats = []
    for c in data.get("class") or []:
        if str(c.get("type_pid") or "0") not in ("0", ""):
            continue
        cats.append({"type_id": str(c.get("type_id")), "type_name": str(c.get("type_name") or "")})
    return cats or FALLBACK_CATS


async def home(params, context):
    try:
        data = await _api({"ac": "detail", "pg": 1})
        return {"class": _classes(data), "list": _cards(data.get("list"))[:40], "filters": {}}
    except Exception as e:
        await OmniBox.log("error", f"[home] {e}")
        return {"class": FALLBACK_CATS, "list": [], "filters": {}}


async def category(params, context):
    try:
        p = params or {}
        tid = str(p.get("categoryId") or p.get("tid") or p.get("type_id") or "1")
        page = int(p.get("page") or 1)
        data = await _api({"ac": "detail", "t": tid, "pg": page})
        items = _cards(data.get("list"))
        pc = int(data.get("pagecount") or page)
        return {"list": items, "page": page, "pagecount": pc,
                "total": int(data.get("total") or len(items))}
    except Exception as e:
        await OmniBox.log("error", f"[category] {e}")
        return {"list": [], "page": 1, "pagecount": 0, "total": 0}


async def search(params, context):
    try:
        p = params or {}
        key = (p.get("keyword") or p.get("wd") or "").strip()
        page = int(p.get("page") or 1)
        if not key:
            return {"list": [], "page": 1, "pagecount": 0, "total": 0}
        data = await _api({"ac": "detail", "wd": key, "pg": page})
        items = _cards(data.get("list"))
        return {"list": items, "page": page,
                "pagecount": int(data.get("pagecount") or 1),
                "total": int(data.get("total") or len(items))}
    except Exception as e:
        await OmniBox.log("error", f"[search] {e}")
        return {"list": [], "page": 1, "pagecount": 0, "total": 0}


async def detail(params, context):
    try:
        p = params or {}
        vid = str(p.get("videoId") or p.get("id") or "").strip()
        if not vid:
            return {"list": []}
        data = await _api({"ac": "detail", "ids": vid})
        arr = data.get("list") or []
        if not arr:
            return {"list": []}
        it = arr[0]
        froms = str(it.get("vod_play_from") or "").split("$$$")
        groups = str(it.get("vod_play_url") or "").split("$$$")
        play_sources = []
        for i, group in enumerate(groups):
            eps = []
            for part in group.split("#"):
                part = part.strip()
                if not part:
                    continue
                if "$" in part:
                    name, link = part.split("$", 1)
                else:
                    name, link = "播放", part
                if link.strip():
                    eps.append({"name": name.strip() or "播放", "playId": link.strip()})
            if eps:
                play_sources.append({
                    "name": froms[i].strip() if i < len(froms) and froms[i].strip() else f"线路{i + 1}",
                    "episodes": eps,
                })
        return {"list": [{
            "vod_id": vid,
            "vod_name": str(it.get("vod_name") or vid),
            "vod_pic": str(it.get("vod_pic") or ""),
            "vod_content": str(it.get("vod_content") or it.get("vod_blurb") or ""),
            "vod_actor": str(it.get("vod_actor") or ""),
            "vod_director": str(it.get("vod_director") or ""),
            "vod_year": str(it.get("vod_year") or ""),
            "vod_remarks": str(it.get("vod_remarks") or ""),
            "vod_play_sources": play_sources,
        }]}
    except Exception as e:
        await OmniBox.log("error", f"[detail] {e}")
        return {"list": []}


async def play(params, context):
    try:
        p = params or {}
        pid = str(p.get("playId") or p.get("url") or "").strip()
        flag = str(p.get("flag") or "")
        headers = {"User-Agent": UA, "Referer": HOST + "/"}
        if not pid:
            return {"urls": [], "flag": flag, "parse": 0, "header": headers}
        is_direct = bool(re.search(r"\.(m3u8|mp4|flv)(\?|$)", pid, re.I))
        return {"urls": [{"name": "播放", "url": pid}], "flag": flag,
                "parse": 0 if is_direct else 1, "header": headers}
    except Exception as e:
        await OmniBox.log("error", f"[play] {e}")
        return {"urls": [], "parse": 0, "header": {}}


if __name__ == "__main__":
    run({"home": home, "category": category, "detail": detail, "search": search, "play": play})
