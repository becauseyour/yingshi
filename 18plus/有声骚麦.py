# -*- coding: utf-8 -*-
# @name 有声骚麦
# @version 1.2.0
# @downloadURL https://raw.githubusercontent.com/becauseyour/yingshi/main/18plus/%E6%9C%89%E5%A3%B0%E9%AA%9A%E9%BA%A6.py
# @description 有声骚麦 yssm5.xyz（OmniBox）；站点改版适配：/read/ 详情、category slug、search.php?q=

"""
有声骚麦 v1.2.0
站点: https://www.yssm5.xyz （2027-01 改版为有声小说站，响应较慢约 10-20s）
路由: /novels.php?page=N 全部; /category.php?slug=..&page=N 分类;
      /read/<book>.html 详情(集列表 /read/<book>-<ep>.html, 音频 /uploads/audio/<book>/<ep>.mp3);
      /search.php?q= 搜索; /rank.php 热播; /author.php?name= 主播
"""

import re
from urllib.parse import quote, unquote, urljoin

from spider_runner import OmniBox, run

HOST = "https://www.yssm5.xyz"
UA = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
)
HEADERS = {
    "User-Agent": UA,
    "Referer": HOST + "/",
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "zh-CN,zh;q=0.9",
}

CLASSES = [
    {"type_id": "latest", "type_name": "最新更新"},
    {"type_id": "c1796985329", "type_name": "有声连载"},
    {"type_id": "c1796985340", "type_name": "单章小说"},
    {"type_id": "c1796985367", "type_name": "淫词艳曲"},
    {"type_id": "toplist", "type_name": "热播榜"},
    {"type_id": "author_list", "type_name": "主播列表"},
]


def _to_int(v, d=0):
    try:
        return int(float(v)) if isinstance(v, str) else int(v)
    except (ValueError, TypeError):
        return d


def _clean(text):
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", text or "")).strip()


def _abs(url):
    if not url:
        return ""
    if url.startswith("http"):
        return url
    if url.startswith("//"):
        return "https:" + url
    return urljoin(HOST + "/", url)


async def _get(path):
    url = path if str(path).startswith("http") else HOST + path
    # 站点响应慢（实测 10-20s），超时放宽到 30s
    res = await OmniBox.request(url, {"method": "GET", "headers": HEADERS, "timeout": 30})
    status = int(res.get("statusCode") or 0)
    body = str(res.get("body") or "")
    if status and (status < 200 or status >= 400):
        raise RuntimeError("HTTP %s @ %s" % (status, url))
    return body


def _pagecount(html):
    nums = [int(x) for x in re.findall(r"[?&](?:amp;)?page=(\d+)", html or "")]
    return max(nums) if nums else 1


def _parse_books(html):
    """新版卡片: <a href="/read/<id>.html" title="标题"> ... au-book-title/au-book-ep"""
    books, seen = [], set()
    for m in re.finditer(
        r'href="/read/(\d+)\.html"[^>]*title="([^"]+)"', html or ""
    ):
        vid, title = m.group(1), _clean(m.group(2))
        if vid in seen or not title:
            continue
        seen.add(vid)
        chunk = (html or "")[m.start(): m.start() + 2500]
        ep = re.search(r'class="au-book-ep"[^>]*>([^<]+)<', chunk)
        books.append({
            "vod_id": vid,
            "vod_name": title,
            "vod_pic": "",
            "vod_remarks": _clean(ep.group(1)) if ep else "",
        })
    return books


def _parse_authors(html):
    authors, seen = [], set()
    for name in re.findall(r'href="/author\.php\?name=([^"&]+)"', html or ""):
        name = unquote(name)
        if not name or name in seen:
            continue
        seen.add(name)
        authors.append({
            "vod_id": "author:" + name,
            "vod_name": name,
            "vod_pic": "",
            "vod_remarks": "主播",
        })
    return authors


def _extract_audio(html):
    m = re.search(r'["\'](/uploads?/audio/[^"\']+\.(?:mp3|m4a|aac))["\']', html or "", re.I)
    if m:
        return _abs(m.group(1))
    m = re.search(r'(https?://[^\s"\']+\.(?:mp3|m4a|aac)[^\s"\']*)', html or "", re.I)
    return m.group(1) if m else ""


async def home(params, context):
    try:
        html = await _get("/")
        items = _parse_books(html)[:24]
        await OmniBox.log("info", "[yssm][home] list=%s" % len(items))
        return {"class": CLASSES, "list": items, "filters": {}}
    except Exception as e:
        await OmniBox.log("error", "[yssm][home] %s" % e)
        return {"class": CLASSES, "list": [], "filters": {}}


async def category(params, context):
    try:
        p = params or {}
        tid = str(p.get("categoryId") or p.get("tid") or p.get("type_id") or "latest")
        page = _to_int(p.get("page") or p.get("pg"), 1) or 1
        if tid == "author_list":
            html = await _get("/author.php" + ("?page=%s" % page if page > 1 else ""))
            items = _parse_authors(html)
            pc = max(_pagecount(html), page)
        elif tid == "toplist":
            html = await _get("/rank.php?type=hot&range=all")
            items = _parse_books(html)
            pc = 1
        elif tid == "latest":
            html = await _get("/novels.php?page=%s" % page)
            items = _parse_books(html)
            pc = max(_pagecount(html), page)
        else:
            html = await _get("/category.php?slug=%s&page=%s" % (quote(tid), page))
            items = _parse_books(html)
            pc = max(_pagecount(html), page)
        await OmniBox.log(
            "info", "[yssm][category] tid=%s page=%s list=%s" % (tid, page, len(items))
        )
        return {
            "list": items,
            "page": page,
            "pagecount": pc,
            "limit": len(items) or 20,
            "total": pc * max(1, len(items)),
        }
    except Exception as e:
        await OmniBox.log("error", "[yssm][category] %s" % e)
        return {"list": [], "page": 1, "pagecount": 0, "limit": 20, "total": 0}


async def detail(params, context):
    try:
        p = params or {}
        vid = str(p.get("videoId") or p.get("id") or p.get("vod_id") or "").strip()
        if not vid:
            return {"list": []}
        if vid.startswith("author:"):
            name = vid[7:]
            html = await _get("/author.php?name=%s" % quote(name))
            works = _parse_books(html)
            eps = [{"name": w["vod_name"], "playId": w["vod_id"]} for w in works]
            return {"list": [{
                "vod_id": vid,
                "vod_name": "主播 %s 的作品" % name,
                "vod_pic": "",
                "vod_play_sources": [{"name": "有声骚麦", "episodes": eps}] if eps else [],
            }]}
        html = await _get("/read/%s.html" % quote(vid))
        title_m = re.search(r"<h1[^>]*>(.*?)</h1>", html, re.S)
        title = _clean(title_m.group(1) if title_m else "") or ("音频%s" % vid)
        eps = []
        for ep_id, ep_no, ep_name in re.findall(
            r'href="/read/(\d+-\d+)\.html"[^>]*>\s*<span class="au-ep-no">([^<]+)</span>'
            r'(?:\s*<span[^>]*>([^<]*)</span>)?',
            html,
        ):
            eps.append({
                "name": (_clean(ep_no) + " " + _clean(ep_name)).strip() or ep_id,
                "playId": ep_id,
            })
        if not eps:
            audio = _extract_audio(html)
            eps = [{"name": "播放", "playId": audio or vid}]
        return {"list": [{
            "vod_id": vid,
            "vod_name": title,
            "vod_pic": "",
            "vod_play_sources": [{"name": "有声骚麦", "episodes": eps}],
        }]}
    except Exception as e:
        await OmniBox.log("error", "[yssm][detail] %s" % e)
        return {"list": []}


async def search(params, context):
    try:
        p = params or {}
        key = str(p.get("keyword") or p.get("wd") or "").strip()
        page = _to_int(p.get("page") or p.get("pg"), 1) or 1
        if not key:
            return {"list": [], "page": 1, "pagecount": 0, "total": 0}
        html = await _get("/search.php?q=%s&page=%s" % (quote(key), page))
        books = _parse_books(html)
        pc = max(_pagecount(html), page)
        await OmniBox.log("info", "[yssm][search] kw=%s list=%s" % (key, len(books)))
        return {"list": books, "page": page, "pagecount": pc, "total": len(books)}
    except Exception as e:
        await OmniBox.log("error", "[yssm][search] %s" % e)
        return {"list": [], "page": 1, "pagecount": 0, "total": 0}


async def play(params, context):
    try:
        p = params or {}
        play_id = str(p.get("playId") or p.get("url") or p.get("id") or "").strip()
        headers = {"User-Agent": UA, "Referer": HOST + "/"}
        if not play_id:
            return {"urls": [], "parse": 0, "header": headers}
        if re.search(r"\.(mp3|m4a|aac)(\?|$)", play_id, re.I):
            return {"urls": [{"name": "播放", "url": _abs(play_id)}], "parse": 0, "header": headers}
        # 集 id "book-ep" 或书 id -> 拉详情页取音频直链
        if re.fullmatch(r"\d+(-\d+)?", play_id):
            html = await _get("/read/%s.html" % play_id)
            audio = _extract_audio(html)
            if audio:
                return {"urls": [{"name": "播放", "url": audio}], "parse": 0, "header": headers}
        return {"urls": [], "parse": 0, "header": headers}
    except Exception as e:
        await OmniBox.log("error", "[yssm][play] %s" % e)
        return {"urls": [], "parse": 0, "header": {}}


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
