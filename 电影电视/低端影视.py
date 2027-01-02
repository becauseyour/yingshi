# -*- coding: utf-8 -*-
# @name 低端影视
# @version 2.0.2
# @description 低端影视（OmniBox）：基于新站公开 REST API（ddys.cloud / ddys.io / ddys.fyi /api/v1），支持分类筛选、搜索、详情、多线路 m3u8 直链播放
# @downloadURL https://raw.githubusercontent.com/becauseyour/yingshi/main/%E7%94%B5%E5%BD%B1%E7%94%B5%E8%A7%86/%E4%BD%8E%E7%AB%AF%E5%BD%B1%E8%A7%86.py

import re

from spider_runner import OmniBox, run

API_BASES = [
    "https://ddys.io/api/v1",
    "https://ddys.cloud/api/v1",
    "https://ddys.fyi/api/v1",
]
API_BASE = None

UA = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
)

DEFAULT_CLASSES = [
    {"type_id": "movie", "type_name": "电影"},
    {"type_id": "series", "type_name": "剧集"},
    {"type_id": "variety", "type_name": "综艺"},
    {"type_id": "anime", "type_name": "动漫"},
]


async def _request(path, params=None):
    global API_BASE
    bases = [API_BASE] if API_BASE else API_BASES
    last_err = None
    for base in bases:
        if not base:
            continue
        url = base.rstrip("/") + path
        if params:
            from urllib.parse import urlencode
            qs = urlencode({k: v for k, v in params.items() if v not in (None, "")})
            if qs:
                url += "?" + qs
        try:
            res = await OmniBox.request(
                url,
                {
                    "method": "GET",
                    "headers": {"User-Agent": UA, "Accept": "application/json"},
                    "timeout": 15,
                },
            )
            status = res.get("statusCode")
            body = res.get("body") or ""
            if status == 200 and body.strip().startswith("{"):
                data = __import__("json").loads(body)
                if data.get("success"):
                    if not API_BASE:
                        API_BASE = base
                    return data
        except Exception as e:
            last_err = e
            continue
    raise Exception(f"API 请求失败: {path} ({last_err})")


def _page(value):
    try:
        return max(1, int(value or 1))
    except (ValueError, TypeError):
        return 1


def _format_list(items):
    out = []
    for it in items or []:
        slug = it.get("slug") or ""
        if not slug:
            continue
        out.append({
            "vod_id": slug,
            "vod_name": it.get("title") or "",
            "vod_pic": it.get("poster") or "",
            "vod_year": str(it.get("year") or ""),
            "vod_remarks": it.get("type") or "",
            "vod_area": it.get("region") or "",
        })
    return out


async def home(params, context):
    try:
        types_data = await _request("/types")
        classes = [
            {"type_id": t["code"], "type_name": t["name"]}
            for t in (types_data.get("data") or [])
            if t.get("code")
        ]
        if not classes:
            classes = DEFAULT_CLASSES
    except Exception:
        classes = DEFAULT_CLASSES

    list_ = []
    try:
        hot = await _request("/hot")
        list_ = _format_list(hot.get("data"))
    except Exception:
        pass

    return {"class": classes, "list": list_, "filters": {}}


async def category(params, context):
    params = params or {}
    tid = str(params.get("categoryId") or params.get("type_id") or params.get("tid") or "movie")
    page = _page(params.get("page") or params.get("pg"))
    per_page = 20

    req = {
        "type": tid,
        "page": page,
        "per_page": per_page,
        "sort": params.get("sort") or "latest",
    }
    for k in ("genre", "region", "year"):
        v = params.get(k)
        if v:
            req[k] = v

    try:
        data = await _request("/movies", req)
        items = data.get("data") or []
        meta = data.get("meta") or {}
        return {
            "list": _format_list(items),
            "page": meta.get("page") or page,
            "pagecount": meta.get("total_pages") or 1,
            "total": meta.get("total") or len(items),
        }
    except Exception as e:
        await OmniBox.log("error", f"[category] {e}")
        return {"list": [], "page": page, "pagecount": 0, "total": 0}


async def search(params, context):
    params = params or {}
    wd = (params.get("keyword") or params.get("wd") or "").strip()
    page = _page(params.get("page") or params.get("pg"))
    if not wd:
        return {"list": [], "page": page, "pagecount": 1, "total": 0}

    try:
        data = await _request("/search", {"q": wd, "type": "movie", "page": page, "per_page": 20})
        items = data.get("data") or []
        meta = data.get("meta") or {}
        return {
            "list": _format_list(items),
            "page": meta.get("page") or page,
            "pagecount": meta.get("total_pages") or 1,
            "total": meta.get("total") or len(items),
        }
    except Exception as e:
        await OmniBox.log("error", f"[search] {e}")
        return {"list": [], "page": page, "pagecount": 0, "total": 0}


async def detail(params, context):
    params = params or {}
    slug = str(params.get("videoId") or params.get("vod_id") or params.get("id") or "").strip()
    if not slug:
        return {"list": []}

    try:
        info = await _request(f"/movies/{slug}")
        d = info.get("data") or {}

        sources_data = await _request(f"/movies/{slug}/sources")
        src = sources_data.get("data") or {}
        online = src.get("online") or []

        episodes = []
        for i, s in enumerate(online, 1):
            name = s.get("name") or f"线路{i}"
            url = s.get("url") or ""
            # url 可能是打包串: 第1集$https://...m3u8#第2集$https://...
            if "#" in url or "$http" in url:
                for part in url.split("#"):
                    part = part.strip()
                    if not part:
                        continue
                    if "$" in part:
                        ep_name, ep_url = part.split("$", 1)
                    else:
                        ep_name, ep_url = name, part
                    if ep_url.startswith("http"):
                        episodes.append({"name": ep_name.strip() or name, "playId": ep_url.strip()})
            elif url:
                episodes.append({"name": name, "playId": url})

        # 下载源也作为可选集
        downloads = src.get("download") or []
        for i, s in enumerate(downloads, 1):
            name = s.get("name") or s.get("download_type") or f"下载{i}"
            url = s.get("url") or ""
            if url:
                episodes.append({"name": name, "playId": url})

        if not episodes:
            episodes = [{"name": "正片", "playId": slug}]

        vod = {
            "vod_id": slug,
            "vod_name": d.get("title") or "",
            "vod_pic": d.get("poster") or "",
            "vod_year": str(d.get("year") or ""),
            "vod_area": d.get("region") or "",
            "vod_actor": ", ".join(d.get("actors") or []),
            "vod_director": ", ".join(d.get("director") or []) if isinstance(d.get("director"), list) else (d.get("director") or ""),
            "vod_content": d.get("intro") or "",
            "vod_remarks": f"{d.get('rating') or ''} {d.get('type') or ''}".strip(),
            "vod_play_sources": [{"name": "在线", "episodes": episodes}],
        }
        return {"list": [vod]}
    except Exception as e:
        await OmniBox.log("error", f"[detail] {e}")
        return {"list": []}


async def play(params, context):
    params = params or {}
    raw = str(params.get("playId") or "").strip()
    flag = str(params.get("flag") or "play")

    if not raw:
        return {"urls": [], "flag": flag, "header": {}, "parse": 0}

    # playId 是直链则直接返回，否则当 slug 取第一条源
    url = raw
    if "$http" in raw or "#" in raw:
        m = re.search(r"https?://[^#\s]+", raw)
        url = m.group(0) if m else ""
    if url and not url.startswith("http"):
        try:
            src = await _request(f"/movies/{raw}/sources")
            online = (src.get("data") or {}).get("online") or []
            if online:
                url = online[0].get("url") or ""
        except Exception:
            url = ""

    if not url or not url.startswith("http"):
        return {"urls": [], "flag": flag, "header": {}, "parse": 0}

    return {
        "urls": [{"name": "播放", "url": url}],
        "flag": flag,
        "parse": 0,
        "header": {"User-Agent": UA, "Referer": "https://ddys.cloud/"},
    }


if __name__ == "__main__":
    run({
        "home": home,
        "category": category,
        "search": search,
        "detail": detail,
        "play": play,
    })
