# -*- coding: utf-8 -*-
# @name 有声骚麦
# @version 1.3.0
# @downloadURL https://raw.githubusercontent.com/becauseyour/yingshi/main/18plus/%E6%9C%89%E5%A3%B0%E9%AA%9A%E9%BA%A6.py
# @description 有声骚麦 yssm5.xyz（OmniBox）；双域名有界兜底+非空缓存+音频直链，诊断日志 [saomai]

"""
有声骚麦 v1.3.0
站点: https://www.yssm5.xyz （裸域 yssm5.xyz 同站，2027-01-02 实测均 200）
      改版为有声小说站；响应时快时慢（实测 0.6-7.9s，巡检期曾 13-20s 甚至挂起）
路由: /novels.php?page=N 全部; /category.php?slug=..&page=N 分类;
      /read/<book>.html 详情(集 /read/<book>-<ep>.html, 音频 /uploads/audio/<book>/<ep>.mp3);
      /search.php?q= 搜索; /rank.php 热播; /author.php?name= 主播
优化: 单 handler 总预算 25s 有界(www 失败/超时切裸域)；
      首页失败切 /novels.php 兜底；成功非空 HTML 短缓存，空结果不缓存；
      详情集 playId 直接给音频直链(规律 7/7 实测)，播放不再请求站点。
"""

import asyncio
import gzip
import re
import time
from urllib.parse import quote, unquote, urljoin

from spider_runner import OmniBox, run

HOSTS = ["https://www.yssm5.xyz", "https://yssm5.xyz"]
HOST = HOSTS[0]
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
TOTAL_BUDGET = 25.0  # 单 handler 网络总预算(秒)，含双域名兜底
ATTEMPT_TIMEOUT = 15.0  # 单次请求上限，剩余预算更少时取剩余

CLASSES = [
    {"type_id": "latest", "type_name": "最新更新"},
    {"type_id": "c1796985329", "type_name": "有声连载"},
    {"type_id": "c1796985340", "type_name": "单章小说"},
    {"type_id": "c1796985367", "type_name": "淫词艳曲"},
    {"type_id": "toplist", "type_name": "热播榜"},
    {"type_id": "author_list", "type_name": "主播列表"},
]

_CACHE = {}  # path -> (expire_ts, html)，只存校验通过的非空结果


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


async def _log(level, msg):
    try:
        await OmniBox.log(level, "[saomai] " + msg)
    except Exception:
        pass


def _maybe_decompress(body):
    """SDK 若把 gzip 原始字节按 latin1 塞进 body 字符串，这里兜底解压。"""
    if body and body[:2] == "\x1f\x8b":
        try:
            return gzip.decompress(body.encode("latin1")).decode("utf-8", "replace")
        except Exception:
            return body
    return body


async def _fetch(path, deadline, validator=None, cache_ttl=0):
    """双域名顺序兜底取 HTML；总耗时不超过 deadline；校验不过切下一域名。
    成功且校验通过才写缓存，空/失败不缓存。全部失败抛最后一个异常。"""
    now = time.time()
    if cache_ttl:
        hit = _CACHE.get(path)
        if hit and hit[0] > now and (validator is None or validator(hit[1])):
            await _log("info", "cache hit path=%s len=%s" % (path, len(hit[1])))
            return hit[1]
    last_err = None
    for host in HOSTS:
        remain = deadline - time.time()
        if remain <= 1.0:
            break
        timeout = max(1.0, min(ATTEMPT_TIMEOUT, remain))
        url = host + path
        t0 = time.time()
        try:
            res = await asyncio.wait_for(
                OmniBox.request(
                    url, {"method": "GET", "headers": HEADERS, "timeout": timeout}
                ),
                timeout=timeout + 2,
            )
            status = int(res.get("statusCode") or 0)
            body = _maybe_decompress(str(res.get("body") or ""))
            await _log(
                "info",
                "GET %s status=%s len=%s %.1fs"
                % (url, status, len(body), time.time() - t0),
            )
            if status and (status < 200 or status >= 400):
                raise RuntimeError("HTTP %s" % status)
            if not body.strip():
                raise RuntimeError("empty body status=%s" % status)
            if validator is not None and not validator(body):
                raise RuntimeError("parse empty status=%s len=%s" % (status, len(body)))
            if cache_ttl:
                _CACHE[path] = (time.time() + cache_ttl, body)
            return body
        except Exception as e:
            last_err = e
            await _log(
                "error",
                "GET %s fail %s: %s %.1fs"
                % (url, type(e).__name__, e, time.time() - t0),
            )
    raise last_err or RuntimeError("budget exhausted path=%s" % path)


def _pagecount(html):
    nums = [int(x) for x in re.findall(r"[?&](?:amp;)?page=(\d+)", html or "")]
    return max(nums) if nums else 1


def _parse_books(html):
    """卡片: <a href="/read/<id>.html" title="标题">；热播榜: rank-title 链接；
    再兜底任意 /read/<id>.html 锚文本。"""
    html = html or ""
    books, seen = [], set()
    for m in re.finditer(r'href="/read/(\d+)\.html"[^>]*title="([^"]+)"', html):
        vid, title = m.group(1), _clean(m.group(2))
        if vid in seen or not title:
            continue
        seen.add(vid)
        chunk = html[m.start(): m.start() + 2500]
        ep = re.search(r'class="au-book-ep"[^>]*>([^<]+)<', chunk)
        books.append({
            "vod_id": vid,
            "vod_name": title,
            "vod_pic": "",
            "vod_remarks": _clean(ep.group(1)) if ep else "",
        })
    if books:
        return books
    for m in re.finditer(
        r'class="rank-title" href="/read/(\d+)\.html"[^>]*>([^<]+)</a>'
        r'(?:\s*<span class="rank-sub">([^<]*)</span>)?'
        r'(?:\s*</div>\s*<div class="rank-num">\s*([^<]+?)\s*</div>)?',
        html,
    ):
        vid, title = m.group(1), _clean(m.group(2))
        if vid in seen or not title:
            continue
        seen.add(vid)
        remarks = " ".join(
            x for x in (_clean(m.group(3) or ""), _clean(m.group(4) or "")) if x
        )
        books.append({
            "vod_id": vid,
            "vod_name": title,
            "vod_pic": "",
            "vod_remarks": remarks,
        })
    if books:
        return books
    for m in re.finditer(r'href="/read/(\d+)\.html"[^>]*>([^<]{2,60})</a>', html):
        vid, title = m.group(1), _clean(m.group(2))
        if vid in seen or not title:
            continue
        seen.add(vid)
        books.append({
            "vod_id": vid,
            "vod_name": title,
            "vod_pic": "",
            "vod_remarks": "",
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


def _audio_url(book_id, ep_id):
    # 实测规律: /uploads/audio/<book>/<ep>.mp3（7 个详情页一致）
    return "%s/uploads/audio/%s/%s.mp3" % (HOST, book_id, ep_id)


async def home(params, context):
    deadline = time.time() + TOTAL_BUDGET
    items = []
    try:
        html = await _fetch(
            "/", deadline, validator=lambda h: bool(_parse_books(h)), cache_ttl=240
        )
        items = _parse_books(html)[:24]
    except Exception as e:
        await _log("error", "home / fail %s: %s, fallback novels" % (type(e).__name__, e))
        try:
            html = await _fetch(
                "/novels.php?page=1",
                deadline,
                validator=lambda h: bool(_parse_books(h)),
                cache_ttl=240,
            )
            items = _parse_books(html)[:24]
        except Exception as e2:
            await _log("error", "home fallback fail %s: %s" % (type(e2).__name__, e2))
    await _log("info", "home list=%s" % len(items))
    # 分类静态常驻：列表失败也不丢分类，空列表不缓存
    return {"class": CLASSES, "list": items, "filters": {}}


async def category(params, context):
    p = params or {}
    tid = str(p.get("categoryId") or p.get("tid") or p.get("type_id") or "latest")
    page = _to_int(p.get("page") or p.get("pg"), 1) or 1
    if tid == "author_list":
        path = "/author.php" + ("?page=%s" % page if page > 1 else "")
        parser = _parse_authors
    elif tid == "toplist":
        path = "/rank.php?type=hot&range=all"
        parser = _parse_books
    elif tid == "latest":
        path = "/novels.php?page=%s" % page
        parser = _parse_books
    else:
        path = "/category.php?slug=%s&page=%s" % (quote(tid), page)
        parser = _parse_books
    try:
        html = await _fetch(
            path,
            time.time() + TOTAL_BUDGET,
            validator=lambda h: bool(parser(h)),
            cache_ttl=240,
        )
        items = parser(html)
        pc = 1 if tid == "toplist" else max(_pagecount(html), page)
        await _log("info", "category tid=%s page=%s list=%s pc=%s" % (tid, page, len(items), pc))
        return {
            "list": items,
            "page": page,
            "pagecount": pc,
            "limit": len(items) or 20,
            "total": pc * max(1, len(items)),
        }
    except Exception as e:
        await _log("error", "category tid=%s page=%s %s: %s" % (tid, page, type(e).__name__, e))
        return {"list": [], "page": page, "pagecount": 0, "limit": 20, "total": 0}


async def detail(params, context):
    p = params or {}
    vid = str(p.get("videoId") or p.get("id") or p.get("vod_id") or "").strip()
    if not vid:
        return {"list": []}
    deadline = time.time() + TOTAL_BUDGET
    try:
        if vid.startswith("author:"):
            name = vid[7:]
            html = await _fetch(
                "/author.php?name=%s" % quote(name),
                deadline,
                validator=lambda h: bool(_parse_books(h)),
                cache_ttl=600,
            )
            works = _parse_books(html)[:300]
            eps = [{"name": w["vod_name"], "playId": w["vod_id"]} for w in works]
            await _log("info", "detail author=%s works=%s" % (name, len(eps)))
            return {"list": [{
                "vod_id": vid,
                "vod_name": "主播 %s 的作品" % name,
                "vod_pic": "",
                "vod_play_sources": [{"name": "有声骚麦", "episodes": eps}] if eps else [],
            }]}
        if not re.fullmatch(r"\d+", vid):
            await _log("error", "detail bad vid=%s" % vid)
            return {"list": []}
        html = await _fetch(
            "/read/%s.html" % vid,
            deadline,
            validator=lambda h: bool(_extract_audio(h) or "/read/%s-" % vid in h),
            cache_ttl=600,
        )
        title_m = re.search(r"<h1[^>]*>(.*?)</h1>", html, re.S)
        title = _clean(title_m.group(1) if title_m else "") or ("音频%s" % vid)
        eps, seen = [], set()
        for m in re.finditer(
            r'href="/read/(\d+)-(\d+)\.html"[^>]*>\s*<span class="au-ep-no">([^<]+)</span>'
            r'(?:\s*<span[^>]*>([^<]*)</span>)?',
            html,
        ):
            book_id, ep_num = m.group(1), m.group(2)
            if ep_num in seen:
                continue
            seen.add(ep_num)
            name = (_clean(m.group(3)) + " " + _clean(m.group(4) or "")).strip()
            eps.append({
                "name": name or ("第%s集" % ep_num),
                # 直链免二次请求站点，慢站播放不卡
                "playId": _audio_url(book_id, ep_num),
            })
        if not eps:
            audio = _extract_audio(html)
            eps = [{"name": "播放", "playId": audio or vid}]
        await _log("info", "detail vid=%s eps=%s" % (vid, len(eps)))
        return {"list": [{
            "vod_id": vid,
            "vod_name": title,
            "vod_pic": "",
            "vod_play_sources": [{"name": "有声骚麦", "episodes": eps}],
        }]}
    except Exception as e:
        await _log("error", "detail vid=%s %s: %s" % (vid, type(e).__name__, e))
        return {"list": []}


async def search(params, context):
    p = params or {}
    key = str(p.get("keyword") or p.get("wd") or "").strip()
    page = _to_int(p.get("page") or p.get("pg"), 1) or 1
    if not key:
        return {"list": [], "page": 1, "pagecount": 0, "total": 0}
    path = "/search.php?q=%s&page=%s" % (quote(key), page)
    try:
        # 搜索无结果也是合法空，不用 validator 强制非空(避免双域名重复慢查)
        html = await _fetch(path, time.time() + TOTAL_BUDGET, cache_ttl=120)
        books = _parse_books(html)
        if not books:
            _CACHE.pop(path, None)
        pc = max(_pagecount(html), page)
        await _log("info", "search kw=%s page=%s list=%s" % (key, page, len(books)))
        return {"list": books, "page": page, "pagecount": pc, "total": len(books)}
    except Exception as e:
        await _log("error", "search kw=%s %s: %s" % (key, type(e).__name__, e))
        return {"list": [], "page": page, "pagecount": 0, "total": 0}


async def play(params, context):
    p = params or {}
    play_id = str(p.get("playId") or p.get("url") or p.get("id") or "").strip()
    headers = {"User-Agent": UA, "Referer": HOST + "/"}
    if not play_id:
        return {"urls": [], "parse": 0, "header": headers}
    if re.search(r"\.(mp3|m4a|aac)(\?|$)", play_id, re.I):
        return {"urls": [{"name": "播放", "url": _abs(play_id)}], "parse": 0, "header": headers}
    m = re.fullmatch(r"(\d+)-(\d+)", play_id)
    if m:
        # 旧版集 id：按实测规律拼直链，不请求慢站
        url = _audio_url(m.group(1), m.group(2))
        await _log("info", "play ep=%s -> %s" % (play_id, url))
        return {"urls": [{"name": "播放", "url": url}], "parse": 0, "header": headers}
    if re.fullmatch(r"\d+", play_id):
        # 只有书 id：拉详情取当前集音频，失败不拼猜
        try:
            html = await _fetch(
                "/read/%s.html" % play_id,
                time.time() + TOTAL_BUDGET,
                validator=lambda h: bool(_extract_audio(h)),
                cache_ttl=600,
            )
            audio = _extract_audio(html)
            if audio:
                return {"urls": [{"name": "播放", "url": audio}], "parse": 0, "header": headers}
        except Exception as e:
            await _log("error", "play book=%s %s: %s" % (play_id, type(e).__name__, e))
    await _log("error", "play unresolvable playId=%s" % play_id)
    return {"urls": [], "parse": 0, "header": headers}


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
