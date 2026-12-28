# -*- coding: utf-8 -*-
# @name SOOP直播
# @version 1.2.0
# @downloadURL https://raw.githubusercontent.com/becauseyour/yingshi/main/%E7%9B%B4%E6%92%AD%E5%B9%B3%E5%8F%B0/SOOP直播.py
# @description SOOP(原 AfreecaTV) 直播源（OmniBox）：实时同步全部在线直播间（真分页）；官方搜索；player_live_api 取 m3u8 多 CDN

"""
SOOP Live — OmniBox v1.2.0
官网: https://www.sooplive.com
列表: POST https://api.m.sooplive.com/broad/a/items2 (theme_id=all&current_page=N，真分页)
搜索: POST https://sch.sooplive.com/api.php (m=bjList)
播放: live.sooplive.com/afreeca/player_live_api.php + broad_stream_assign
vod_id 格式: {user_id}|{broad_no}
说明: 列表/搜索/详情均只保留当前在播房间
"""

import json
import re
import time
from urllib.parse import quote, urlencode

from spider_runner import OmniBox, run

HOST = "https://www.sooplive.com"
API_LIST = "https://api.m.sooplive.com/broad/a/items2"
API_SEARCH = "https://sch.sooplive.com/api.php"
PLAYER_API = "https://live.sooplive.com/afreeca/player_live_api.php"
STREAM_MGR = "https://livestream-manager.sooplive.com"
PLAY_HOST = "https://play.sooplive.com"

UA = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
)
UA_MOBILE = (
    "Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) "
    "AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1"
)

# 简单分类（接口分页/分类参数不稳定，主推热门列表）
CLASSES = [
    {"type_id": "hot", "type_name": "热门直播"},
    {"type_id": "all", "type_name": "全部直播"},
]

_cookies = {}


def _capture_cookies(res):
    """收集 Set-Cookie，后续请求带上会话（OmniBox.request 不自动保存）。"""
    try:
        headers = (res or {}).get("headers") or {}
        if isinstance(headers, (list, tuple)):
            headers = {
                str(k): v
                for k, v in (i for i in headers if isinstance(i, (list, tuple)) and len(i) == 2)
            }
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
    headers = dict(opts.get("headers") or {})
    if _cookies and "Cookie" not in headers:
        headers["Cookie"] = "; ".join("%s=%s" % kv for kv in _cookies.items())
    headers.setdefault("Accept-Encoding", "identity")
    headers.setdefault("Connection", "close")
    opts = dict(opts, headers=headers)
    res = await OmniBox.request(url, opts)
    _capture_cookies(res)
    return res


def _to_int(v, default=0):
    try:
        return int(float(v)) if isinstance(v, str) else int(v)
    except (ValueError, TypeError):
        return default


def _card(it):
    """仅在线房间：必须有 user_id + broad_no，并排除明确下播标记。"""
    if not isinstance(it, dict):
        return None
    uid = str(it.get("user_id") or "").strip()
    bno = str(it.get("broad_no") or "").strip()
    if not uid or not bno:
        return None
    # 常见下播/无效标记
    if it.get("is_password") in (True, 1, "1", "Y", "y"):
        return None
    broad_status = str(it.get("broad_status") or it.get("status") or "").lower()
    if broad_status in ("off", "end", "close", "0", "offline"):
        return None
    if it.get("is_live") in (False, 0, "0", "N", "n"):
        return None
    nick = str(it.get("user_nick") or uid).strip()
    title = str(it.get("title") or nick).strip()
    views = it.get("view_cnt") or 0
    try:
        views = int(views)
    except Exception:
        views = 0
    if views >= 10000:
        remark = "%.1f万观看" % (views / 10000.0)
    else:
        remark = "%s观看" % views
    pic = str(it.get("thumbnail") or "")
    if not pic:
        pic = "https://liveimg.sooplive.com/m/%s" % bno
    return {
        "vod_id": "%s|%s" % (uid, bno),
        "vod_name": "[%s] %s" % (nick, title),
        "vod_pic": pic,
        "vod_remarks": remark,
    }


def _parse_list(payload):
    data = (payload or {}).get("data") or {}
    items = []
    for g in data.get("groups") or []:
        if g.get("content_type") not in (None, "live"):
            continue
        for it in g.get("contents") or []:
            c = _card(it)
            if c:
                items.append(c)
    return items, bool(data.get("has_more_list"))

async def _list_page(page=1, theme="all"):
    """实时分页列表：items2 theme_id=all&current_page=N（每页约 20，has_more_list 表示还有）。
    缓存 20 秒且校验过期，避免列表冻住。"""
    cache_key = "soop_list_v2_%s_%s" % (theme, page)
    try:
        cached = await OmniBox.getCache(cache_key)
        if (
            isinstance(cached, dict)
            and isinstance(cached.get("list"), list)
            and int(cached.get("expiresAt") or 0) > int(time.time())
        ):
            return cached["list"], bool(cached.get("has_more"))
    except Exception:
        pass
    data = await _post_form(
        API_LIST,
        {"theme_id": theme, "group_id": "", "category_no": "", "current_page": page},
        mobile=True,
    )
    videos, has_more = _parse_list(data)
    # 按观看数排序（接口首位常有推广位）
    def _views(v):
        m = re.search(r"([\d.]+)万观看", v.get("vod_remarks") or "")
        if m:
            return float(m.group(1)) * 10000
        m = re.search(r"(\d+)观看", v.get("vod_remarks") or "")
        return int(m.group(1)) if m else 0
    videos.sort(key=_views, reverse=True)
    try:
        await OmniBox.setCache(
            cache_key,
            {"expiresAt": int(time.time()) + 20, "list": videos, "has_more": has_more},
        )
    except Exception:
        pass
    return videos, has_more


async def _top_live(pages=3):
    seen, out = set(), []
    for page in range(1, pages + 1):
        videos, has_more = await _list_page(page=page, theme="all")
        for v in videos:
            if v["vod_id"] not in seen:
                seen.add(v["vod_id"])
                out.append(v)
        if not has_more:
            break
    return out


async def _get_json(url, mobile=True, timeout=12):
    headers = {
        "User-Agent": UA_MOBILE if mobile else UA,
        "Accept": "application/json, text/plain, */*",
        "Referer": "https://m.sooplive.com/" if mobile else HOST + "/",
        "Origin": "https://m.sooplive.com" if mobile else HOST,
    }
    res = await _request(url, {"method": "GET", "headers": headers, "timeout": timeout})
    body = res.get("body") or ""
    text = (body.decode("utf-8", "ignore") if isinstance(body, bytes) else str(body)).strip()
    if not text:
        return {}
    try:
        return json.loads(text)
    except Exception:
        return {}


async def _post_form(url, form, timeout=12, mobile=False):
    headers = {
        "User-Agent": UA_MOBILE if mobile else UA,
        "Accept": "application/json, text/plain, */*" if mobile else "*/*",
        "Referer": "https://m.sooplive.com/" if mobile else PLAY_HOST + "/",
        "Origin": "https://m.sooplive.com" if mobile else PLAY_HOST,
        "Content-Type": "application/x-www-form-urlencoded",
    }
    res = await _request(
        url,
        {"method": "POST", "headers": headers, "body": urlencode(form), "timeout": timeout},
    )
    body = res.get("body") or ""
    text = (body.decode("utf-8", "ignore") if isinstance(body, bytes) else str(body)).strip()
    if not text:
        return {}
    try:
        return json.loads(text)
    except Exception:
        return {}


async def _player_channel(user_id, broad_no, req_type="live", quality="original"):
    form = {
        "bid": user_id,
        "bno": str(broad_no),
        "from_api": "0",
        "mode": "landing",
        "player_type": "html5",
        "pwd": "",
        "stream_type": "common",
        "type": req_type,
    }
    if req_type == "aid":
        form["quality"] = quality
    data = await _post_form(PLAYER_API, form)
    return (data or {}).get("CHANNEL") or {}


async def _resolve_m3u8(user_id, broad_no):
    """取 AID + CDN view_url，拼可播 m3u8。"""
    ch = await _player_channel(user_id, broad_no, "live")
    if not ch or str(ch.get("RESULT")) not in ("1", "1.0", "True"):
        # RESULT 有时缺失但有 BNO
        if not ch.get("BNO") and not ch.get("TS"):
            return [], ch
    aid_ch = await _player_channel(user_id, broad_no, "aid", "original")
    aid = (aid_ch.get("AID") or "").strip()
    rmd = (ch.get("RMD") or STREAM_MGR).rstrip("/")
    bno = str(ch.get("BNO") or broad_no)

    view_urls = []
    for cdn in ("gcp_cdn", "gs_cdn_pc_web", "gs_cdn_mobile_web"):
        try:
            assign = "%s/broad_stream_assign.html?return_type=%s&broad_key=%s-common-master-hls" % (
                rmd,
                cdn,
                bno,
            )
            res = await _request(
                assign,
                {
                    "method": "GET",
                    "headers": {
                        "User-Agent": UA,
                        "Referer": PLAY_HOST + "/",
                        "Accept": "application/json,*/*",
                    },
                    "timeout": 10,
                },
            )
            _b = res.get("body") or ""
            text = (_b.decode("utf-8", "ignore") if isinstance(_b, bytes) else str(_b)).strip()
            if not text.startswith("{"):
                continue
            info = json.loads(text)
            view_url = (info.get("view_url") or info.get("viewurl") or "").strip()
            if view_url and view_url not in view_urls:
                view_urls.append(view_url)
        except Exception:
            continue

    if not view_urls:
        # 退化：TS 字段（部分地区可能 403）
        ts = (ch.get("TS") or "").strip()
        if ts:
            view_urls.append(ts)

    if aid:
        view_urls = [
            u + ("&" if "?" in u else "?") + "aid=" + aid for u in view_urls
        ]
    return view_urls, ch


async def home(params, context):
    try:
        await OmniBox.log("info", "[home] from=%s" % (context or {}).get("from", "web"))
        videos = await _top_live(pages=3)
        return {"class": CLASSES, "list": videos[:48], "filters": {}}
    except Exception as e:
        await OmniBox.log("error", "[home] 失败: %s" % e)
        return {"class": CLASSES, "list": [], "filters": {}}

async def category(params, context):
    try:
        tid = str((params or {}).get("categoryId") or (params or {}).get("tid") or (params or {}).get("type_id") or "hot")
        page = _to_int((params or {}).get("page") or (params or {}).get("pg"), 1) or 1
        await OmniBox.log("info", "[category] %s page=%s" % (tid, page))
        if tid == "hot" and page == 1:
            videos, _ = await _list_page(page=1, theme="hot")
            if not videos:
                videos, _ = await _list_page(page=1, theme="all")
            return {"list": videos, "page": 1, "pagecount": 1, "limit": len(videos), "total": len(videos)}
        # 全部直播：真分页，每页约 20 个实时在线房间
        videos, has_more = await _list_page(page=page, theme="all")
        return {
            "list": videos,
            "page": page,
            "pagecount": page + 1 if has_more else page,
            "limit": 20,
            "total": (page + 1) * 20 if has_more else page * 20,
        }
    except Exception as e:
        await OmniBox.log("error", "[category] 失败: %s" % e)
        return {"list": [], "page": 1, "pagecount": 0, "total": 0, "limit": 20}

async def detail(params, context):
    try:
        raw = str((params or {}).get("videoId") or (params or {}).get("id") or (params or {}).get("vod_id") or "").strip()
        if not raw:
            return {"list": []}
        await OmniBox.log("info", "[detail] %s" % raw)
        if "|" in raw:
            user_id, broad_no = raw.split("|", 1)
        else:
            # 仅 BJ id：从列表里找当前直播
            user_id, broad_no = raw, ""
        if not user_id:
            return {"list": []}

        # bno 为空或已过期时，player 接口按 bid 自动返回当前直播
        ch = await _player_channel(user_id, broad_no, "live")
        if str(ch.get("RESULT")) in ("-1", "0", "False") and broad_no:
            ch = await _player_channel(user_id, "", "live")
        title = str(ch.get("TITLE") or ch.get("BTITLE") or user_id).strip()
        nick = str(ch.get("BJNICK") or user_id).strip()
        bno = str(ch.get("BNO") or broad_no or "").strip()
        pic = "https://liveimg.sooplive.com/m/%s" % bno if bno else ""
        vod_id = "%s|%s" % (user_id, bno) if bno else user_id

        # RESULT 表示频道是否可播；无 BNO 视为未开播
        result_ok = str(ch.get("RESULT") or "") in ("1", "1.0", "True", "")
        online = bool(bno) and result_ok and not str(ch.get("PASSWORD") or "")
        # 若 RESULT 明确失败且无有效 BNO，当作未开播
        if str(ch.get("RESULT")) in ("-1", "0", "False") and not ch.get("BNO"):
            online = False

        vod = {
            "vod_id": vod_id,
            "vod_name": "[%s] %s" % (nick, title),
            "vod_pic": pic,
            "vod_remarks": "直播中" if online else "未开播",
            "vod_content": "BJ: %s / broad: %s" % (user_id, bno),
            "vod_actor": nick,
        }
        if online:
            vod["vod_play_sources"] = [
                {
                    "name": "SOOP",
                    "episodes": [
                        {"name": "直播", "playId": "%s|%s" % (user_id, bno)},
                    ],
                }
            ]
        else:
            vod["vod_play_sources"] = []
        return {"list": [vod]}
    except Exception as e:
        await OmniBox.log("error", "[detail] 失败: %s" % e)
        return {"list": []}


async def search(params, context):
    try:
        key = str((params or {}).get("keyword") or (params or {}).get("wd") or (params or {}).get("key") or "").strip()
        page = _to_int((params or {}).get("page") or (params or {}).get("pg"), 1) or 1
        if not key:
            return {"list": [], "page": 1, "pagecount": 0, "total": 0, "limit": 15}
        await OmniBox.log("info", "[search] %s page=%s" % (key, page))
        # 官方 BJ 搜索（sch.sooplive.com/api.php m=bjList）
        data = await _post_form(
            API_SEARCH,
            {
                "m": "bjList",
                "v": "2.0",
                "w": "webm",
                "szKeyword": key,
                "nPageNo": page,
                "nListCnt": 15,
                "isMobile": 1,
            },
            mobile=True,
        )
        result = []
        groups = ((data or {}).get("data") or {}).get("groups") or []
        for g in groups:
            for it in g.get("contents") or []:
                uid = str(it.get("user_id") or "").strip()
                if not uid:
                    continue
                nick = str(it.get("user_nick") or uid).strip()
                station = str(it.get("station_name") or "").strip()
                result.append({
                    "vod_id": uid,
                    "vod_name": "[%s] %s" % (nick, station or uid),
                    "vod_pic": str(it.get("thumbnail") or ""),
                    "vod_remarks": "BJ搜索",
                })
        if not result and page == 1:
            # 兜底：当前热门列表本地过滤
            key_l = key.lower()
            result = [
                v for v in await _top_live(pages=3)
                if key_l in (v.get("vod_name") or "").lower()
                or key_l in (v.get("vod_id") or "").lower()
            ]
        return {
            "list": result,
            "page": page,
            "pagecount": page + 1 if len(result) >= 15 else page,
            "limit": 15,
            "total": len(result),
        }
    except Exception as e:
        await OmniBox.log("error", "[search] 失败: %s" % e)
        return {"list": [], "page": 1, "pagecount": 0, "total": 0, "limit": 15}

async def play(params, context):
    try:
        play_id = str((params or {}).get("playId") or (params or {}).get("id") or (params or {}).get("url") or "").strip()
        flag = str((params or {}).get("flag") or (params or {}).get("source") or "play")
        if not play_id:
            raise ValueError("playId 为空")
        await OmniBox.log("info", "[play] %s" % play_id)

        if "|" in play_id:
            user_id, broad_no = play_id.split("|", 1)
        else:
            user_id, broad_no = play_id, ""

        urls = []
        if user_id:
            urls, _ch = await _resolve_m3u8(user_id, broad_no)
            if not urls and broad_no:
                # broad_no 可能已过期（主播重开播），按 bid 取当前直播重试
                urls, _ch = await _resolve_m3u8(user_id, "")
        url = urls[0] if urls else ""

        headers = {
            "User-Agent": UA,
            "Referer": PLAY_HOST + "/",
            "Origin": PLAY_HOST,
        }
        return {
            "urls": [
                {"name": "直播" if i == 0 else "备选%s" % i, "url": u}
                for i, u in enumerate(urls)
            ],
            "flag": flag,
            "header": headers,
            "parse": 0 if url else 1,
        }
    except Exception as e:
        await OmniBox.log("error", "[play] 失败: %s" % e)
        return {"urls": [], "flag": (params or {}).get("flag", "play"), "header": {}, "parse": 0}


if __name__ == "__main__":
    run({"home": home, "category": category, "detail": detail, "search": search, "play": play})
