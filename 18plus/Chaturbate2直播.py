# -*- coding: utf-8 -*-
# @name Chaturbate2直播
# @version 1.0.0
# @downloadURL https://raw.githubusercontent.com/becauseyour/yingshi/main/18plus/Chaturbate2直播.py
# @description Chaturbate2直播（OmniBox）：room-list API + HLS 直链

import json
import re
from urllib.parse import quote

from spider_runner import OmniBox, run

HOST = "https://chaturbate.com"
UA = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
)
THUMB = "https://thumb.live.mmcdn.com/ri/"
PAGE_SIZE = 60
ROOMLIST = "/api/ts/roomlist/room-list/?enable_recommendations=false&limit=%d&offset=%d&require_fingerprint=false"

CATEGORIES = [
    ("female-cams", "女性", "&genders=f"),
    ("male-cams", "男性", "&genders=m"),
    ("couple-cams", "情侣", "&genders=c"),
    ("trans-cams", "变性", "&genders=t"),
    ("new-cams", "新人", "&new_cams=true"),
    ("gaming-cams", "游戏", "&gaming=true"),
    ("mature-cams", "熟女", "&from_age=50&to_age=100"),
    ("north-american-cams", "北美", "&regions=NA"),
    ("south-american-cams", "南美", "&regions=SA"),
    ("asian-cams", "亚洲", "&regions=AS"),
    ("euro-russian-cams", "欧洲/俄罗斯", "&regions=ER"),
    ("other-region-cams", "其他地区", "&regions=O"),
]
CAT_EXTRA = {tid: extra for tid, _n, extra in CATEGORIES}
QUALITIES = [
    ("1080P", "4"),
    ("720P", "3"),
    ("480P", "2"),
    ("360P", "1"),
    ("Auto", "all"),
]


async def _get_json(path):
    url = path if path.startswith("http") else (HOST + path)
    headers = {
        "User-Agent": UA,
        "Referer": HOST + "/",
        "Accept": "application/json, text/plain, */*",
        "X-Requested-With": "XMLHttpRequest",
    }
    try:
        res = await OmniBox.request(url, {"method": "GET", "headers": headers, "timeout": 15})
        body = res.get("body") or ""
        if isinstance(body, bytes):
            body = body.decode("utf-8", "ignore")
        status = int(res.get("statusCode") or 0)
        if status and status >= 400:
            return None, status
        return json.loads(body), status
    except Exception as e:
        await OmniBox.log("warn", "[json] %s %s" % (url, e))
        return None, 0


def _card(r):
    if not isinstance(r, dict):
        return None
    uname = str(r.get("username") or "").strip()
    if not uname:
        return None
    pic = str(r.get("img") or (THUMB + uname + ".jpg")).replace("&amp;", "&")
    if pic.startswith("//"):
        pic = "https:" + pic
    n = r.get("num_users")
    remarks = ("%s人在线" % n) if n is not None else "直播中"
    return {
        "vod_id": uname,
        "vod_name": uname,
        "vod_pic": pic,
        "vod_remarks": remarks,
    }


async def home(params, context):
    classes = [{"type_id": tid, "type_name": name} for tid, name, _ in CATEGORIES]
    path = (ROOMLIST % (PAGE_SIZE, 0)) + CAT_EXTRA["female-cams"]
    data, status = await _get_json(path)
    rooms = (data or {}).get("rooms") or []
    items = []
    for r in rooms[:24]:
        c = _card(r)
        if c:
            items.append(c)
    await OmniBox.log("info", "[home] status=%s rooms=%s" % (status, len(items)))
    return {"class": classes, "list": items, "filters": {}}


async def category(params, context):
    p = params or {}
    tid = str(p.get("categoryId") or p.get("tid") or p.get("type_id") or "female-cams").strip()
    try:
        page = max(1, int(p.get("page") or 1))
    except Exception:
        page = 1
    extra = CAT_EXTRA.get(tid, CAT_EXTRA["female-cams"])
    offset = (page - 1) * PAGE_SIZE
    path = (ROOMLIST % (PAGE_SIZE, offset)) + extra
    data, status = await _get_json(path)
    if not data:
        return {"list": [], "page": page, "pagecount": page, "total": 0}
    rooms = data.get("rooms") or []
    total = data.get("total_count")
    items = []
    for r in rooms:
        c = _card(r)
        if c:
            items.append(c)
    if isinstance(total, int) and total > 0:
        pagecount = max(page, (total + PAGE_SIZE - 1) // PAGE_SIZE)
    else:
        pagecount = page + (1 if len(items) >= PAGE_SIZE else 0)
        total = len(items)
    return {"list": items, "page": page, "pagecount": pagecount, "total": total}


async def search(params, context):
    p = params or {}
    key = str(p.get("keyword") or p.get("wd") or p.get("key") or "").strip().lower()
    try:
        page = max(1, int(p.get("page") or 1))
    except Exception:
        page = 1
    if not key or page > 1:
        return {"list": [], "page": page, "pagecount": 1, "total": 0}
    found, seen = [], set()
    for off in range(0, 300, PAGE_SIZE):
        path = ROOMLIST % (PAGE_SIZE, off)
        data, status = await _get_json(path)
        if not data:
            break
        rooms = data.get("rooms") or []
        if not rooms:
            break
        for r in rooms:
            if not isinstance(r, dict):
                continue
            uname = str(r.get("username") or "")
            if uname in seen:
                continue
            tags = r.get("tags")
            tag_str = " ".join(str(t) for t in tags) if isinstance(tags, list) else ""
            hay = (uname + " " + tag_str + " " + str(r.get("room_subject") or "")).lower()
            if key in hay:
                seen.add(uname)
                c = _card(r)
                if c:
                    found.append(c)
        if len(found) >= 80:
            break
    return {"list": found, "page": 1, "pagecount": 1, "total": len(found)}


async def detail(params, context):
    p = params or {}
    uname = str(p.get("videoId") or p.get("id") or p.get("vod_id") or "").strip()
    if not uname:
        return {"list": []}
    # optional existence check via page
    try:
        res = await OmniBox.request(
            HOST + "/" + quote(uname, safe="") + "/",
            {"method": "GET", "headers": {"User-Agent": UA, "Referer": HOST + "/"}, "timeout": 12},
        )
        body = res.get("body") or ""
        if isinstance(body, bytes):
            body = body.decode("utf-8", "ignore")
        status = int(res.get("statusCode") or 0)
        if status == 404 or "Page Not Found" in str(body):
            return {"list": []}
    except Exception:
        pass
    pic = THUMB + uname + ".jpg"
    episodes = [{"name": qn, "playId": "%s___%s" % (uname, qv)} for qn, qv in QUALITIES]
    return {
        "list": [{
            "vod_id": uname,
            "vod_name": uname,
            "vod_pic": pic,
            "vod_remarks": "直播中",
            "vod_play_sources": [{"name": "Chaturbate", "episodes": episodes}],
        }]
    }


async def play(params, context):
    p = params or {}
    pid = str(p.get("playId") or p.get("id") or p.get("url") or "").strip()
    headers = {"User-Agent": UA, "Referer": HOST + "/"}
    uname = pid.split("___")[0].strip() if "___" in pid else pid
    if not uname:
        return {"urls": [], "parse": 0, "header": headers}
    if uname.startswith("http") and re.search(r"\.(m3u8|mp4|flv)(\?|$)", uname, re.I):
        return {"urls": [{"name": "play", "url": uname}], "parse": 0, "header": headers}
    data, status = await _get_json("/api/chatvideocontext/" + quote(uname, safe="") + "/")
    if not data:
        return {"urls": [], "parse": 0, "header": headers}
    play_url = str(data.get("hls_source") or "").replace("\\/", "/")
    if play_url:
        return {"urls": [{"name": "play", "url": play_url}], "parse": 0, "header": headers}
    return {"urls": [], "parse": 0, "header": headers}


if __name__ == "__main__":
    run({"home": home, "category": category, "detail": detail, "search": search, "play": play})
