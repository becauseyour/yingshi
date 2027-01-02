# -*- coding: utf-8 -*-
# @name 油管直播
# @version 1.2.1
# @downloadURL https://raw.githubusercontent.com/becauseyour/yingshi/main/%E7%9B%B4%E6%92%AD%E5%B9%B3%E5%8F%B0/油管直播.py
# @description YouTube 直播；OmniBox vod_play_sources + hlsManifestUrl

import hashlib
import json
import re
import time
from urllib.parse import quote
from spider_runner import OmniBox, run

UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
HEADERS = {"User-Agent": UA, "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8", "Referer": "https://www.youtube.com/"}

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

LIVE_CLASSES = [
    {"type_id": "live", "type_name": "正在直播"},
    {"type_id": "news live", "type_name": "新闻直播"},
    {"type_id": "music live", "type_name": "音乐直播"},
    {"type_id": "lofi live", "type_name": "Lofi直播"},
    {"type_id": "space live", "type_name": "太空直播"},
    {"type_id": "nature live", "type_name": "自然直播"},
    {"type_id": "game live", "type_name": "游戏直播"},
    {"type_id": "sports live", "type_name": "体育直播"},
]


def _to_int(v, default=0):
    try:
        return int(float(v)) if isinstance(v, str) else int(v)
    except (ValueError, TypeError):
        return default


def _extract_json_after(text, marker):
    pos = (text or "").find(marker)
    if pos < 0:
        return None
    start = text.find("{", pos)
    if start < 0:
        return None
    depth, in_str, escape = 0, None, False
    for index in range(start, len(text)):
        char = text[index]
        if escape:
            escape = False
            continue
        if char == "\\":
            escape = True
            continue
        if in_str:
            if char == in_str:
                in_str = None
            continue
        if char in ('"', "'"):
            in_str = char
            continue
        if char == "{":
            depth += 1
        elif char == "}":
            depth -= 1
            if depth == 0:
                try:
                    return json.loads(text[start: index + 1])
                except Exception:
                    return None
    return None


def _parse_renderer(renderer):
    try:
        video_id = renderer.get("videoId")
        if not video_id:
            video_id = ((renderer.get("navigationEndpoint") or {}).get("watchEndpoint") or {}).get("videoId")
        if not video_id:
            return None
        title_obj = renderer.get("title") or renderer.get("headline") or {}
        title = title_obj.get("simpleText") or "".join([x.get("text", "") for x in title_obj.get("runs", [])]) or "YouTube Live"
        badges = json.dumps(renderer.get("badges") or [], ensure_ascii=False)
        overlays = json.dumps(renderer.get("thumbnailOverlays") or [], ensure_ascii=False)
        vt = renderer.get("viewCountText") or {}
        view = vt.get("simpleText") or "".join([x.get("text", "") for x in vt.get("runs", [])])
        meta = (" ".join([badges, overlays, view])).lower()
        is_live = "live" in meta or "直播" in meta or "watching" in view.lower()
        return {
            "vod_id": video_id,
            "vod_name": title,
            "vod_pic": "https://img.youtube.com/vi/%s/hqdefault.jpg" % video_id,
            "vod_remarks": "直播" if is_live else (view or "Live"),
        }
    except Exception:
        return None


def _extract_videos(data, limit=30):
    videos, seen = [], set()

    def scan(obj):
        if len(videos) >= limit:
            return
        if isinstance(obj, dict):
            for key in ("videoRenderer", "compactVideoRenderer", "gridVideoRenderer"):
                if key in obj:
                    item = _parse_renderer(obj[key])
                    if item and item["vod_id"] not in seen:
                        seen.add(item["vod_id"])
                        videos.append(item)
            for value in obj.values():
                scan(value)
        elif isinstance(obj, list):
            for value in obj:
                scan(value)

    scan(data)
    return videos[:limit]


def _normalize_vid(raw):
    raw = str(raw or "").strip()
    m = re.search(r"(?:v=|/v/|youtu\.be/)([0-9A-Za-z_-]{11})", raw)
    if m:
        return m.group(1)
    if re.match(r"^[0-9A-Za-z_-]{11}$", raw):
        return raw
    return raw


def _find_continuation(data):
    found = []
    def scan(obj):
        if found:
            return
        if isinstance(obj, dict):
            cont = obj.get("continuationItemRenderer")
            if isinstance(cont, dict):
                token = ((cont.get("continuationEndpoint") or {}).get("continuationCommand") or {}).get("token")
                if token:
                    found.append(token); return
            for v in obj.values():
                scan(v)
        elif isinstance(obj, list):
            for v in obj:
                scan(v)
    scan(data)
    return found[0] if found else ""


async def _search_first_page(keyword, cache_key):
    url = "https://www.youtube.com/results?search_query=%s&sp=EgJAAQ%%253D%%253D" % quote(str(keyword or "live"))
    res = await _req(url, {"method": "GET", "headers": HEADERS, "timeout": 15})
    page_text = res.get("body") or ""
    if isinstance(page_text, bytes):
        page_text = page_text.decode("utf-8", "ignore")
    data = _extract_json_after(page_text, "ytInitialData") or {}
    token = _find_continuation(data)
    m = re.search(r'"INNERTUBE_API_KEY":"([^"]+)"', page_text)
    if token and m:
        try:
            await OmniBox.setCache(cache_key, {
                "expiresAt": int(time.time()) + 600,
                "api_key": m.group(1),
                "tokens": {"1": token},
            })
        except Exception:
            pass
    return _extract_videos(data, 30)


async def _search_page(keyword, page=1):
    """第 1 页抓搜索页并缓存 continuation token，后续页走 youtubei 真分页。

    跳页（如直接请求第 3 页）时从第 2 页起逐页补 token，有界迭代；
    拿不到 token 时返回空，不再递归重抓第 1 页（旧版会无限递归）。
    缓存键用关键词哈希，避免中文关键词清洗后互相碰撞串页。
    """
    page = max(1, min(_to_int(page, 1) or 1, 50))
    cache_key = "yt_live_cont_" + hashlib.md5(str(keyword or "live").encode("utf-8")).hexdigest()
    if page == 1:
        return await _search_first_page(keyword, cache_key)
    videos = []
    for current in range(2, page + 1):
        try:
            cached = await OmniBox.getCache(cache_key)
        except Exception:
            cached = None
        if not (isinstance(cached, dict) and int(cached.get("expiresAt") or 0) > int(time.time())):
            if current != 2:
                break
            await _search_first_page(keyword, cache_key)
            try:
                cached = await OmniBox.getCache(cache_key)
            except Exception:
                cached = None
        token = ((cached or {}).get("tokens") or {}).get(str(current - 1))
        api_key = (cached or {}).get("api_key") or ""
        if not token or not api_key:
            await OmniBox.log("warn", "[youguan] no continuation token keyword=%s page=%s" % (keyword, current))
            return []
        payload = {
            "context": {"client": {"clientName": "WEB", "clientVersion": "2.20261228.00.00", "hl": "zh-CN", "gl": "US"}},
            "continuation": token,
        }
        headers = dict(HEADERS)
        headers.update({"Content-Type": "application/json", "Origin": "https://www.youtube.com"})
        r = await _req(
            "https://www.youtube.com/youtubei/v1/search?key=%s&prettyPrint=false" % quote(api_key),
            {"method": "POST", "headers": headers, "body": json.dumps(payload), "timeout": 15},
        )
        body = r.get("body") or ""
        data = json.loads(body if isinstance(body, str) else body.decode("utf-8", "ignore") or "{}")
        videos = _extract_videos(data, 30)
        next_token = _find_continuation(data)
        if next_token:
            cached.setdefault("tokens", {})[str(current)] = next_token
            cached["expiresAt"] = int(time.time()) + 600
            try:
                await OmniBox.setCache(cache_key, cached)
            except Exception:
                pass
        elif current < page:
            return []
    return videos

async def _extract_hls(video_id):
    video_id = _normalize_vid(video_id)
    watch = "https://www.youtube.com/watch?v=%s" % video_id
    res = await _req(watch, {"method": "GET", "headers": HEADERS, "timeout": 15})
    page = res.get("body") or ""
    if isinstance(page, bytes):
        page = page.decode("utf-8", "ignore")
    player = _extract_json_after(page, "ytInitialPlayerResponse") or {}
    streaming = player.get("streamingData") or {}
    hls = (streaming.get("hlsManifestUrl") or "").strip()
    details = player.get("videoDetails") or {}
    title = details.get("title") or video_id
    status = ((player.get("playabilityStatus") or {}).get("status") or "")
    reason = ((player.get("playabilityStatus") or {}).get("reason") or "")
    if not hls:
        m = re.search(r'"INNERTUBE_API_KEY":"([^"]+)"', page)
        api_key = m.group(1) if m else ""
        if api_key:
            clients = [
                {"clientName": "ANDROID", "clientVersion": "21.02.35", "androidSdkVersion": 30,
                 "userAgent": "com.google.android.youtube/21.02.35 (Linux; U; Android 11) gzip", "hl": "en", "gl": "US"},
                {"clientName": "IOS", "clientVersion": "21.02.3", "deviceMake": "Apple", "deviceModel": "iPhone16,2",
                 "userAgent": "com.google.ios.youtube/21.02.3 (iPhone16,2; U; CPU iOS 18_3_2 like Mac OS X;)", "hl": "en", "gl": "US"},
            ]
            for client in clients:
                try:
                    payload = {"context": {"client": client}, "videoId": video_id, "contentCheckOk": True, "racyCheckOk": True}
                    api_url = "https://www.youtube.com/youtubei/v1/player?key=%s&prettyPrint=false" % quote(api_key)
                    headers = dict(HEADERS)
                    headers.update({"Content-Type": "application/json", "Origin": "https://www.youtube.com", "User-Agent": client.get("userAgent") or UA})
                    r2 = await _req(api_url, {"method": "POST", "headers": headers, "body": json.dumps(payload), "timeout": 12})
                    data = json.loads((r2.get("body") or "{}"))
                    st = data.get("streamingData") or {}
                    if st.get("hlsManifestUrl"):
                        hls = st["hlsManifestUrl"]
                        details = data.get("videoDetails") or details
                        title = details.get("title") or title
                        break
                except Exception:
                    continue
    return {"id": video_id, "title": title, "hls_url": hls, "status": status, "reason": reason, "is_live": bool(details.get("isLiveContent") or hls)}


async def home(params, context):
    try:
        return {"class": LIVE_CLASSES, "list": await _search_page("live"), "filters": {}}
    except Exception as e:
        await OmniBox.log("error", "[home] %s" % e)
        return {"class": LIVE_CLASSES, "list": [], "filters": {}}


async def category(params, context):
    tid = str((params or {}).get("categoryId") or (params or {}).get("tid") or (params or {}).get("type_id") or "live")
    page = _to_int((params or {}).get("page") or (params or {}).get("pg"), 1) or 1
    try:
        keyword = tid if tid else "live"
        if "live" not in keyword.lower() and "直播" not in keyword:
            keyword = keyword + " live"
        videos = await _search_page(keyword, page)
        return {"list": videos, "page": page, "pagecount": page + (1 if len(videos) >= 20 else 0), "limit": 30, "total": len(videos)}
    except Exception as e:
        await OmniBox.log("error", "[category] %s" % e)
        return {"list": [], "page": 1, "pagecount": 0, "limit": 20, "total": 0}


async def detail(params, context):
    video_id = _normalize_vid((params or {}).get("videoId") or (params or {}).get("id") or (params or {}).get("vod_id") or "")
    if not video_id:
        return {"list": []}
    try:
        data = await _extract_hls(video_id)
        title = data.get("title") or video_id
        if data.get("hls_url"):
            status, episodes = "直播中", [{"name": "播放", "playId": video_id}]
        elif data.get("status") == "LIVE_STREAM_OFFLINE":
            status, episodes = (data.get("reason") or "未开播"), []
        else:
            status = data.get("reason") or data.get("status") or "无HLS"
            episodes = [{"name": "尝试播放", "playId": video_id}]
        return {"list": [{
            "vod_id": video_id,
            "vod_name": title,
            "vod_pic": "https://img.youtube.com/vi/%s/hqdefault.jpg" % video_id,
            "vod_remarks": status,
            "vod_play_sources": [{"name": "直播", "episodes": episodes}] if episodes else [],
        }]}
    except Exception as e:
        await OmniBox.log("error", "[detail] %s" % e)
        return {"list": [{
            "vod_id": video_id,
            "vod_name": video_id,
            "vod_pic": "https://img.youtube.com/vi/%s/hqdefault.jpg" % video_id,
            "vod_play_sources": [{"name": "直播", "episodes": [{"name": "播放", "playId": video_id}]}],
        }]}


async def search(params, context):
    key = str((params or {}).get("keyword") or (params or {}).get("wd") or (params or {}).get("key") or "").strip()
    if not key:
        return {"list": []}
    if "live" not in key.lower() and "直播" not in key:
        key = key + " live"
    try:
        page = _to_int((params or {}).get("page") or (params or {}).get("pg"), 1) or 1
        videos = await _search_page(key, page)
        return {"list": videos, "page": page, "pagecount": page + (1 if len(videos) >= 20 else 0), "limit": 30, "total": len(videos)}
    except Exception as e:
        await OmniBox.log("error", "[search] %s" % e)
        return {"list": []}


async def play(params, context):
    play_id = str((params or {}).get("playId") or (params or {}).get("url") or (params or {}).get("id") or "").strip()
    video_id = _normalize_vid(play_id)
    watch = "https://www.youtube.com/watch?v=%s" % video_id if video_id else ""
    mobile = "https://m.youtube.com/watch?v=%s" % video_id if video_id else ""
    flag = str((params or {}).get("flag") or (params or {}).get("source") or "油管直播")
    if not video_id:
        return {"urls": [], "flag": flag, "parse": 0, "header": HEADERS}
    try:
        data = await _extract_hls(video_id)
        hls = data.get("hls_url") or ""
        if hls:
            return {
                "urls": [{"name": "HLS直播", "url": hls}],
                "flag": flag,
                "parse": 0,
                "header": HEADERS,
            }
        # YouTube 风控 LOGIN_REQUIRED / bot 时无 HLS，回落网页给客户端解析
        await OmniBox.log(
            "warn",
            "[play] no hls %s status=%s reason=%s -> webpage"
            % (video_id, data.get("status"), data.get("reason")),
        )
        return {
            "urls": [
                {"name": "YouTube网页", "url": watch},
                {"name": "移动网页", "url": mobile},
            ],
            "flag": flag,
            "parse": 1,
            "header": HEADERS,
        }
    except Exception as e:
        await OmniBox.log("error", "[play] %s" % e)
        return {
            "urls": [{"name": "YouTube网页", "url": watch}] if watch else [],
            "flag": flag,
            "parse": 1,
            "header": HEADERS,
        }


if __name__ == "__main__":
    run({"home": home, "category": category, "detail": detail, "search": search, "play": play})
