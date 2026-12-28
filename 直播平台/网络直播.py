# -*- coding: utf-8 -*-
# @name 网络直播
# @version 1.1.0
# @downloadURL https://raw.githubusercontent.com/becauseyour/yingshi/main/直播平台/网络直播.py
# @description 网络直播（OmniBox）：虎牙 / 斗鱼 / 网易CC / B站 直播聚合

import json
import re
from urllib.parse import quote

from spider_runner import OmniBox, run

UA = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36"
)
UA_D = "Dart/3.4 (dart:io)"
PAGE_SIZE = 60


_cookies = {}


def _capture_cookies(res):
    try:
        headers = (res or {}).get("headers") or {}
        if isinstance(headers, (list, tuple)):
            headers = {str(k): v for k, v in (i for i in headers if isinstance(i, (list, tuple)) and len(i) == 2)}
        if not isinstance(headers, dict):
            return
        for key, value in headers.items():
            if str(key).lower() != "set-cookie":
                continue
            for item in value if isinstance(value, (list, tuple)) else [value]:
                for part in re.split(r",(?=[^;,=]+?=)", str(item)):
                    m = re.match(r"\s*([^=;\s]+)=([^;]*)", part)
                    if m and m.group(2):
                        _cookies[m.group(1)] = m.group(2)
    except Exception:
        pass


async def _req(url, opts):
    headers = dict(opts.get("headers") or {})
    if _cookies and "Cookie" not in headers:
        headers["Cookie"] = "; ".join("%s=%s" % kv for kv in _cookies.items())
    headers.setdefault("Accept-Encoding", "identity")
    headers.setdefault("Connection", "close")
    res = await OmniBox.request(url, dict(opts, headers=headers))
    _capture_cookies(res)
    return res

CLASSES = [
    {"type_id": "huya", "type_name": "虎牙"},
    {"type_id": "douyu", "type_name": "斗鱼"},
    {"type_id": "wangyi", "type_name": "网易CC"},
    {"type_id": "bili", "type_name": "B站"},
]


async def _get(url, headers=None):
    h = {"User-Agent": UA, "Accept": "*/*"}
    if headers:
        h.update(headers)
    try:
        res = await _req(url, {"method": "GET", "headers": h, "timeout": 12})
        body = res.get("body") or ""
        if isinstance(body, bytes):
            body = body.decode("utf-8", "ignore")
        status = int(res.get("statusCode") or 0)
        if status and status >= 400:
            return ""
        return str(body)
    except Exception:
        return ""


async def _json(url, headers=None):
    text = await _get(url, headers)
    if not text:
        return None
    try:
        return json.loads(text)
    except Exception:
        return None


def _wan(n):
    try:
        v = float(n or 0)
    except Exception:
        return ""
    if v >= 10000:
        return "%.1f万" % (v / 10000)
    return str(int(v)) if v else ""


async def _huya(page):
    url = "https://www.huya.com/cache.php?m=LiveList&do=getLiveListByPage&tagAll=0&page=%d" % page
    data = await _json(url, {"User-Agent": UA_D})
    items = []
    datas = []
    if isinstance(data, dict) and isinstance(data.get("data"), dict):
        raw = data["data"].get("datas")
        if isinstance(raw, list):
            datas = raw
    for it in datas:
        if not isinstance(it, dict):
            continue
        rid = str(it.get("profileRoom") or "")
        if not rid:
            continue
        title = str(it.get("introduction") or it.get("roomName") or it.get("nick") or "").strip()
        if not title:
            continue
        items.append({
            "vod_id": "huya_" + rid,
            "vod_name": title[:60],
            "vod_pic": str(it.get("screenshot") or ""),
            "vod_remarks": _wan(it.get("totalCount")) + "人",
        })
    return items


async def _douyu(page):
    url = "https://www.douyu.com/japi/weblist/apinc/allpage/6/%d" % page
    data = await _json(url, {"User-Agent": UA_D})
    items = []
    rl = []
    if isinstance(data, dict) and isinstance(data.get("data"), dict):
        raw = data["data"].get("rl")
        if isinstance(raw, list):
            rl = raw
    for it in rl:
        if not isinstance(it, dict):
            continue
        rid = str(it.get("rid") or "")
        if not rid:
            continue
        title = str(it.get("rn") or "").strip()
        if not title:
            continue
        items.append({
            "vod_id": "douyu_" + rid,
            "vod_name": title[:60],
            "vod_pic": str(it.get("rs16") or ""),
            "vod_remarks": _wan(it.get("ol")) + "人",
        })
    return items


async def _wangyi(page):
    start = (page - 1) * 20
    url = "https://cc.163.com/api/category/live/?format=json&start=%d&size=20" % start
    data = await _json(url)
    items = []
    lives = data.get("lives") if isinstance(data, dict) else []
    if not isinstance(lives, list):
        lives = []
    for it in lives:
        if not isinstance(it, dict):
            continue
        rid = str(it.get("cuteid") or "")
        if not rid:
            continue
        title = str(it.get("title") or it.get("nickname") or "").strip()
        if not title:
            continue
        items.append({
            "vod_id": "wangyi_" + rid,
            "vod_name": title[:60],
            "vod_pic": str(it.get("cover") or ""),
            "vod_remarks": _wan(it.get("visitor")) + "人",
        })
    return items


async def _bili(page):
    url = "https://api.live.bilibili.com/room/v1/Area/getRoomList?parent_area_id=0&area_id=0&page=%d&sort_type=online" % page
    data = await _json(url)
    items = []
    if not isinstance(data, dict) or data.get("code") != 0:
        return items
    lst = data.get("data") or []
    if not isinstance(lst, list):
        return items
    for it in lst:
        if not isinstance(it, dict):
            continue
        rid = str(it.get("roomid") or "")
        if not rid:
            continue
        title = str(it.get("title") or "").strip()
        if not title:
            continue
        items.append({
            "vod_id": "bili_" + rid,
            "vod_name": title[:60],
            "vod_pic": str(it.get("user_cover") or it.get("keyframe") or ""),
            "vod_remarks": _wan(it.get("online")) + "人",
        })
    return items


async def home(params, context):
    items = await _huya(1)
    await OmniBox.log("info", "[home] huya=%s" % len(items))
    return {"class": CLASSES, "list": items[:20], "filters": {}}


async def category(params, context):
    p = params or {}
    tid = str(p.get("categoryId") or p.get("tid") or p.get("type_id") or "huya").strip()
    try:
        page = max(1, int(p.get("page") or p.get("pg") or 1))
    except Exception:
        page = 1
    if tid in ("huya", "douyu"):
        # 接口每页 120 个，按 60/页切片
        api_page = (page + 1) // 2
        items = await (_huya(api_page) if tid == "huya" else _douyu(api_page))
        half = 0 if page % 2 == 1 else 60
        page_items = items[half:half + 60]
        return {
            "list": page_items,
            "page": page,
            "pagecount": page + (1 if len(items) > half + 60 or len(items) >= 120 else 0),
            "limit": 60,
            "total": len(page_items),
        }
    items = await (_wangyi(page) if tid == "wangyi" else _bili(page))
    return {"list": items, "page": page, "pagecount": page + (1 if len(items) >= 20 else 0), "limit": 20, "total": len(items)}

async def search(params, context):
    p = params or {}
    key = str(p.get("keyword") or p.get("wd") or p.get("key") or "").strip()
    try:
        page = max(1, int(p.get("page") or p.get("pg") or 1))
    except Exception:
        page = 1
    if not key:
        return {"list": [], "page": 1, "pagecount": 0, "total": 0, "limit": 20}
    items = []
    # B站直播搜索
    data = await _json(
        "https://api.live.bilibili.com/xlive/web-interface/v1/search/search?search_type=live&keyword=%s&page=%s"
        % (quote(key), page),
        {"User-Agent": UA, "Referer": "https://live.bilibili.com/"},
    )
    lst = (((data or {}).get("data") or {}).get("list")) or []
    for it in lst:
        if not isinstance(it, dict):
            continue
        rid = str(it.get("roomid") or it.get("id") or "")
        if not rid:
            continue
        items.append({
            "vod_id": "bili_" + rid,
            "vod_name": re.sub(r"<[^>]+>", "", str(it.get("title") or rid))[:60],
            "vod_pic": str(it.get("cover") or it.get("user_cover") or ""),
            "vod_remarks": "B站 · " + _wan(it.get("online")) + "人",
        })
    if not items and page == 1:
        key_l = key.lower()
        for plat, fn in (("huya", _huya), ("douyu", _douyu)):
            for v in await fn(1):
                if key_l in (v.get("vod_name") or "").lower():
                    items.append(v)
    return {"list": items, "page": page, "pagecount": page + (1 if len(items) >= 20 else 0), "limit": 20, "total": len(items)}

async def detail(params, context):
    p = params or {}
    vid = str(p.get("videoId") or p.get("id") or p.get("vod_id") or "").strip()
    if "_" not in vid:
        return {"list": []}
    plat, rid = vid.split("_", 1)
    return {
        "list": [{
            "vod_id": vid,
            "vod_name": rid,
            "vod_pic": "",
            "vod_remarks": "直播中",
            "vod_play_sources": [{
                "name": plat,
                "episodes": [{"name": "直播", "playId": vid}],
            }],
        }]
    }


async def play(params, context):
    p = params or {}
    pid = str(p.get("playId") or p.get("id") or p.get("url") or "").strip()
    headers = {"User-Agent": UA}
    if "_" not in pid:
        return {"urls": [], "flag": str(p.get("flag") or "网络直播"), "parse": 0, "header": headers}
    plat, rid = pid.split("_", 1)
    flag = str(p.get("flag") or p.get("source") or plat)
    url = ""
    if plat == "huya":
        data = await _json(
            "https://mp.huya.com/cache.php?m=Live&do=profileRoom&t=100&roomid=%s" % rid,
            {"User-Agent": UA, "Referer": "https://www.huya.com/"},
        )
        d = (data or {}).get("data") or {}
        urls = []
        for info in ((d.get("stream") or {}).get("baseSteamInfoList")) or []:
            base = str(info.get("sHlsUrl") or "").rstrip("/")
            name = str(info.get("sStreamName") or "")
            suffix = str(info.get("sHlsUrlSuffix") or "m3u8")
            anti = str(info.get("sHlsAntiCode") or "")
            if base and name:
                u = "%s/%s.%s" % (base, name, suffix)
                if anti:
                    u += "?" + anti
                urls.append({"name": "虎牙%s" % (info.get("sCdnType") or ""), "url": u})
        if urls:
            return {"urls": urls, "flag": flag, "parse": 0, "header": headers}
        url = "https://www.huya.com/" + rid
        return {"urls": [{"name": "play", "url": url}], "flag": flag, "parse": 1, "header": headers}
    if plat == "douyu":
        url = "https://www.douyu.com/" + rid
        return {"urls": [{"name": "play", "url": url}], "flag": flag, "parse": 1, "header": headers}
    if plat == "wangyi":
        data = await _json("https://cc.163.com/api/v1/room/%s/?format=json" % rid)
        live = (data or {}).get("live") or {}
        url = str(live.get("m3u8") or live.get("sharefile") or "")
        if url:
            return {"urls": [{"name": "play", "url": url}], "flag": flag, "parse": 0, "header": headers}
    if plat == "bili":
        data = await _json(
            "https://api.live.bilibili.com/room/v1/Room/playUrl?cid=%s&qn=10000&platform=web" % rid,
            {"User-Agent": UA, "Referer": "https://live.bilibili.com/"},
        )
        if isinstance(data, dict) and data.get("code") == 0:
            durl = (data.get("data") or {}).get("durl") or []
            if durl and durl[0].get("url"):
                return {"urls": [{"name": "play", "url": durl[0]["url"]}], "flag": flag, "parse": 0, "header": headers}
    return {"urls": [], "flag": flag, "parse": 0, "header": headers}


if __name__ == "__main__":
    run({"home": home, "category": category, "detail": detail, "search": search, "play": play})
