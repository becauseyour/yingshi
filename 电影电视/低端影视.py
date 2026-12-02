# -*- coding: utf-8 -*-
# @name 低端影视
# @version 2.0.0
# @description 低端影视（OmniBox）：基于新站公开 REST API（ddys.cloud / ddys.io / ddys.fyi /api/v1），支持分类筛选、搜索、详情、多线路 m3u8 直链播放
# @downloadURL https://raw.githubusercontent.com/becauseyour/yingshi/main/%E7%94%B5%E5%BD%B1%E7%94%B5%E8%A7%86/低端影视.py

from spider_runner import OmniBox, run

# 公开 API 基址（优先环境变量，否则按顺序尝试）
API_BASES = [
    "https://ddys.cloud/api/v1",
    "https://ddys.io/api/v1",
    "https://ddys.fyi/api/v1",
]
API_BASE = None  # 运行时选定

UA = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
)

# 默认分类（API /types 也会动态获取）
DEFAULT_CLASSES = [
    {"type_id": "movie", "type_name": "电影"},
    {"type_id": "series", "type_name": "剧集"},
    {"type_id": "variety", "type_name": "综艺"},
    {"type_id": "anime", "type_name": "动漫"},
]


async def _request(path, params=None):
    """请求 API，自动切换可用基址"""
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
        out.append(
            {
                "vod_id": slug,
                "vod_name": it.get("title") or "",
                "vod_pic": it.get("poster") or "",
                "vod_remarks": f"{it.get('year') or ''} {it.get('rating') or ''}".strip(),
                "vod_year": str(it.get("year") or ""),
            }
        )
    return out


async def home():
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

    # 首页给一些热门
    list_ = []
    try:
        hot = await _request("/hot")
        list_ = _format_list(hot.get("data"))
    except Exception:
        pass

    return {"class": classes, "list": list_, "filters": {}}


async def category(extend):
    extend = extend or {}
    tid = str(extend.get("type_id") or extend.get("tid") or "movie")
    page = _page(extend.get("page") or extend.get("pg"))
    per_page = 20

    params = {
        "type": tid,
        "page": page,
        "per_page": per_page,
        "sort": extend.get("sort") or "latest",
    }
    # 可选筛选
    for k in ("genre", "region", "year"):
        v = extend.get(k)
        if v:
            params[k] = v

    data = await _request("/movies", params)
    items = data.get("data") or []
    meta = data.get("meta") or {}

    return {
        "list": _format_list(items),
        "page": meta.get("page") or page,
        "pagecount": meta.get("total_pages") or 1,
        "total": meta.get("total") or len(items),
    }


async def search(extend):
    extend = extend or {}
    wd = (extend.get("wd") or extend.get("keyword") or "").strip()
    page = _page(extend.get("page") or extend.get("pg"))
    if not wd:
        return {"list": [], "page": page, "pagecount": 1, "total": 0}

    data = await _request("/search", {"q": wd, "type": "movie", "page": page, "per_page": 20})
    items = data.get("data") or []
    meta = data.get("meta") or {}

    return {
        "list": _format_list(items),
        "page": meta.get("page") or page,
        "pagecount": meta.get("total_pages") or 1,
        "total": meta.get("total") or len(items),
    }


async def detail(extend):
    extend = extend or {}
    slug = str(extend.get("vod_id") or extend.get("id") or "").strip()
    if not slug:
        return {"vod_play_sources": []}

    info = await _request(f"/movies/{slug}")
    d = info.get("data") or {}

    sources_data = await _request(f"/movies/{slug}/sources")
    src = sources_data.get("data") or {}
    online = src.get("online") or []

    # 构建播放源
    play_from = []
    play_url = []
    for i, s in enumerate(online, 1):
        name = s.get("name") or f"线路{i}"
        url = s.get("url") or ""
        if url:
            play_from.append(name)
            play_url.append(f"{name}${url}")

    # 也把下载源作为可选线路（网盘链接）
    downloads = src.get("download") or []
    for i, s in enumerate(downloads, 1):
        name = s.get("name") or s.get("download_type") or f"下载{i}"
        url = s.get("url") or ""
        if url:
            play_from.append(name)
            play_url.append(f"{name}${url}")

    return {
        "vod_id": slug,
        "vod_name": d.get("title") or "",
        "vod_pic": d.get("poster") or "",
        "vod_year": str(d.get("year") or ""),
        "vod_area": d.get("region") or "",
        "vod_actor": ", ".join(d.get("actors") or []),
        "vod_director": ", ".join(d.get("director") or []) if isinstance(d.get("director"), list) else (d.get("director") or ""),
        "vod_content": d.get("intro") or "",
        "vod_remarks": f"{d.get('rating') or ''} {d.get('type') or ''}".strip(),
        "vod_play_from": "$$$".join(play_from) if play_from else "默认",
        "vod_play_url": "$$$".join(play_url) if play_url else "",
        "vod_play_sources": [
            {"name": n, "url": u.split("$", 1)[-1]} for n, u in zip(play_from, play_url)
        ],
    }


async def play(extend):
    extend = extend or {}
    # 优先从 flag/url 或直接 url
    url = extend.get("url") or ""
    if not url and extend.get("flag"):
        # 兼容某些调用方式
        url = extend.get("flag")
    if not url:
        # 如果只给了 vod_id，尝试取第一条在线源
        slug = extend.get("vod_id") or ""
        if slug:
            try:
                src = await _request(f"/movies/{slug}/sources")
                online = (src.get("data") or {}).get("online") or []
                if online:
                    url = online[0].get("url") or ""
            except Exception:
                pass

    if not url:
        return {"urls": [], "parse": 0}

    # m3u8 直链
    return {
        "urls": [{"name": "播放", "url": url}],
        "parse": 0,
        "header": {"User-Agent": UA, "Referer": "https://ddys.cloud/"},
    }


if __name__ == "__main__":
    run(
        {
            "home": home,
            "category": category,
            "search": search,
            "detail": detail,
            "play": play,
        }
    )
