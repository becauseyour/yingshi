# -*- coding: utf-8 -*-
# @name 熊猫直播
# @version 2.0.0
# @downloadURL https://raw.githubusercontent.com/becauseyour/yingshi/main/%E7%9B%B4%E6%92%AD%E5%B9%B3%E5%8F%B0/熊猫直播.py
# @description PandaLive 直播源（OmniBox 重写版）：只用官方接口 api.pandalive.co.kr，列表 /v1/live，播放 /v1/live/play

"""
熊猫直播 (PandaLive) — OmniBox v2.0.0 重写版

只用一个官方接口域名: https://api.pandalive.co.kr
  列表: POST /v1/live        form: orderBy=user|hot|new & onlyNewBj=N|Y & limit & offset
  播放: POST /v1/live/play   form: action=watch & userId=<主播ID> & password= & shareLinkType=
        返回 PlayList.hls[0].url 即 m3u8 直链（AWS IVS）
会话: GET /v1/member/app_token 拿 Cookie，后续请求带上（OmniBox.request 不保存会话，脚本自己维护）
注意: IVS 直链校验 Origin 头，只带 Origin+UA 才 200，带 Referer 反而 403
"""

import json
import re
import time
from urllib.parse import quote

from spider_runner import OmniBox, run

BASE = "https://www.pandalive.co.kr"
API = "https://api.pandalive.co.kr"
UA = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/135.0.0.0 Safari/537.36"
)

_cookies = {}
_session_ready = False


def _headers(extra=None):
    h = {
        "User-Agent": UA,
        "Accept": "application/json, text/plain, */*",
        "Origin": BASE,
        "Referer": BASE + "/",
        "x-device-info": '{"t":"webPc","v":"1.0","ui":0}',
    }
    if _cookies:
        h["Cookie"] = "; ".join("%s=%s" % kv for kv in _cookies.items())
    if extra:
        h.update(extra)
    return h


def _capture_cookies(res):
    try:
        headers = (res or {}).get("headers") or {}
        if isinstance(headers, (list, tuple)):
            headers = {
                str(k): v
                for k, v in headers
                if isinstance(k, str)
            } if all(isinstance(i, (list, tuple)) and len(i) == 2 for i in headers) else {}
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


async def _request(url, opts):
    res = await OmniBox.request(url, opts)
    _capture_cookies(res)
    return res


def _json_body(res):
    body = (res or {}).get("body")
    if isinstance(body, dict):
        return body
    if isinstance(body, bytes):
        body = body.decode("utf-8", "ignore")
    text = str(body or "").strip()
    if text.startswith("{"):
        try:
            return json.loads(text)
        except Exception:
            return {}
    return {}


async def _ensure_session(force=False):
    global _session_ready
    if _session_ready and not force:
        return
    if force:
        _cookies.clear()
    try:
        await _request(
            API + "/v1/member/app_token",
            {"method": "GET", "headers": _headers(), "timeout": 8},
        )
    except Exception:
        pass
    _session_ready = True


async def _post(path, form, referer=None):
    """官方接口统一 POST，失败刷新会话重试一次。"""
    for attempt in range(2):
        await _ensure_session(force=attempt == 1)
        try:
            res = await _request(
                API + path,
                {
                    "method": "POST",
                    "headers": _headers(
                        {
                            "Content-Type": "application/x-www-form-urlencoded; charset=UTF-8",
                            "Referer": referer or (BASE + "/"),
                        }
                    ),
                    "body": form,
                    "timeout": 10,
                },
            )
            j = _json_body(res)
            if j:
                return j
            await OmniBox.log(
                "warn", "[panda] %s status=%s 空响应" % (path, res.get("statusCode"))
            )
        except Exception as e:
            await OmniBox.log("warn", "[panda] %s 失败: %s" % (path, e))
    return {}


async def _list_page(page, limit, order_by="user", only_new="N"):
    offset = max(0, (page - 1) * limit)
    form = "orderBy=%s&onlyNewBj=%s&limit=%s&offset=%s" % (
        quote(order_by),
        only_new,
        limit,
        offset,
    )
    j = await _post("/v1/live", form)
    lst = j.get("list") if isinstance(j.get("list"), list) else []
    total = 0
    try:
        total = int((j.get("page") or {}).get("total") or 0)
    except Exception:
        pass
    return lst, total


def _is_online(it):
    if not isinstance(it, dict) or it.get("isPw"):
        return False
    live = it.get("isLive")
    if live is False or live in (0, "0", "N", "false", "False"):
        return False
    return bool(str(it.get("userId") or "").strip())


def _to_vod(it):
    uid = str(it.get("userId") or "").strip()
    if not uid:
        return None
    title = str(it.get("title") or it.get("userNick") or uid).strip()
    pic = str(it.get("thumbUrl") or it.get("ivsThumbnail") or it.get("userImg") or "")
    viewers = it.get("user") or 0
    return {
        "vod_id": uid,
        "vod_name": title,
        "vod_pic": pic,
        "vod_remarks": "观众%s" % viewers,
    }


def _cards(items):
    seen, out = set(), []
    for it in items:
        if not _is_online(it):
            continue
        uid = str(it.get("userId")).strip()
        if uid in seen:
            continue
        seen.add(uid)
        v = _to_vod(it)
        if v:
            out.append(v)
    return out


CLASSES = [
    {"type_name": "人气", "type_id": "live"},
    {"type_name": "热门", "type_id": "live_hot"},
    {"type_name": "新秀", "type_id": "live_newbj"},
    {"type_name": "最新", "type_id": "live_new"},
]


def _tid_to_sort(tid):
    t = (tid or "").lower()
    if t in ("live_newbj", "newbj"):
        return "user", "Y"
    if t in ("live_hot", "hot"):
        return "hot", "N"
    if t in ("live_new", "new"):
        return "new", "N"
    return "user", "N"


async def home(params, context):
    try:
        lst, _ = await _list_page(1, 100)
        videos = _cards(lst)[:48]
        await OmniBox.log("info", "[panda][home] list=%s" % len(videos))
        return {"class": CLASSES, "list": videos, "filters": {}}
    except Exception as e:
        await OmniBox.log("error", "[panda][home] %s" % e)
        return {"class": CLASSES, "list": [], "filters": {}}


async def category(params, context):
    p = params or {}
    tid = str(p.get("categoryId") or p.get("tid") or p.get("type_id") or "live")
    try:
        page = max(1, int(p.get("page") or p.get("pg") or 1))
    except Exception:
        page = 1
    try:
        order_by, only_new = _tid_to_sort(tid)
        page_size = 60
        need = page * page_size
        items, total, api_page = [], 0, 1
        while len(items) < need and api_page <= 6:
            lst, total = await _list_page(api_page, 100, order_by, only_new)
            if not lst:
                break
            items.extend(lst)
            if len(lst) < 100:
                break
            api_page += 1
        cards = _cards(items)
        if not total:
            total = len(cards)
        pagecount = max(1, (total + page_size - 1) // page_size)
        page = min(page, pagecount)
        videos = cards[(page - 1) * page_size: page * page_size]
        await OmniBox.log(
            "info", "[panda][category] %s page=%s list=%s total=%s" % (tid, page, len(videos), total)
        )
        return {
            "list": videos,
            "page": page,
            "pagecount": pagecount,
            "limit": page_size,
            "total": total,
        }
    except Exception as e:
        await OmniBox.log("error", "[panda][category] %s" % e)
        return {"list": [], "page": page, "pagecount": page, "total": 0, "limit": 60}


async def detail(params, context):
    p = params or {}
    uid = str(p.get("videoId") or p.get("id") or p.get("vod_id") or "").strip().split("|")[0]
    if not uid:
        return {"list": []}
    # 不预检播放接口：详情直接给播放集，取流交给 play，避免预检失败导致没集可点
    return {
        "list": [
            {
                "vod_id": uid,
                "vod_name": uid,
                "vod_pic": "",
                "vod_remarks": "直播中",
                "vod_play_sources": [
                    {
                        "name": "PandaLive",
                        "episodes": [{"name": "直播", "playId": uid}],
                    }
                ],
            }
        ]
    }


async def search(params, context):
    p = params or {}
    key = str(p.get("keyword") or p.get("wd") or p.get("key") or "").strip()
    if not key:
        return {"list": [], "page": 1, "pagecount": 1, "total": 0, "limit": 60}
    try:
        items = []
        for api_page in range(1, 4):
            lst, _ = await _list_page(api_page, 100)
            if not lst:
                break
            items.extend(lst)
        key_l = key.lower()
        result = [
            v
            for v in _cards(items)
            if key_l in v["vod_name"].lower() or key_l in v["vod_id"].lower()
        ]
        if not result and re.match(r"^[\w.-]+$", key):
            result = [
                {
                    "vod_id": key,
                    "vod_name": key,
                    "vod_pic": "",
                    "vod_remarks": "直播间",
                }
            ]
        return {
            "list": result,
            "page": 1,
            "pagecount": 1,
            "limit": 60,
            "total": len(result),
        }
    except Exception as e:
        await OmniBox.log("error", "[panda][search] %s" % e)
        return {"list": [], "page": 1, "pagecount": 1, "total": 0, "limit": 60}


async def play(params, context):
    p = params or {}
    uid = str(p.get("playId") or p.get("id") or p.get("url") or "").strip().split("|")[0]
    flag = str(p.get("flag") or p.get("source") or "PandaLive")
    # IVS 直链只认 Origin，带 Referer 返回 403
    headers = {"User-Agent": UA, "Origin": BASE}
    if not uid:
        return {"urls": [], "flag": flag, "header": headers, "parse": 0}
    try:
        form = "action=watch&userId=%s&password=&shareLinkType=" % quote(uid)
        j = await _post("/v1/live/play", form, referer="%s/play/%s" % (BASE, quote(uid)))
        urls = []
        playlist = j.get("PlayList") or {}
        for key in ("hls", "hls2", "hls3"):
            arr = playlist.get(key)
            if isinstance(arr, list):
                for item in arr:
                    u = item.get("url") if isinstance(item, dict) else item
                    if isinstance(u, str) and u.startswith("http") and u not in urls:
                        urls.append(u.strip())
            elif isinstance(arr, str) and arr.startswith("http") and arr not in urls:
                urls.append(arr.strip())
        if urls:
            await OmniBox.log("info", "[panda][play] %s 直链 %s 条" % (uid, len(urls)))
            return {
                "urls": [
                    {"name": "直播" if i == 0 else "备选%s" % i, "url": u}
                    for i, u in enumerate(urls)
                ],
                "flag": flag,
                "header": headers,
                "parse": 0,
            }
        err = j.get("message") or (j.get("errorData") or {}).get("code") or "无直链"
        await OmniBox.log("warn", "[panda][play] %s 失败: %s" % (uid, str(err)[:120]))
    except Exception as e:
        await OmniBox.log("error", "[panda][play] %s" % e)
    return {
        "urls": [{"name": "直播", "url": "%s/play/%s" % (BASE, quote(uid))}],
        "flag": flag,
        "header": headers,
        "parse": 1,
    }


if __name__ == "__main__":
    run(
        {
            "home": home,
            "category": category,
            "detail": detail,
            "search": search,
            "play": play,
        }
    )
