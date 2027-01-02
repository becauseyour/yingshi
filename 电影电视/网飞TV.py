# -*- coding: utf-8 -*-
# @name 网飞TV
# @version 1.1.1
# @downloadURL https://raw.githubusercontent.com/becauseyour/yingshi/main/电影电视/网飞TV.py
# @description 网飞TV/冰峰剧场（OmniBox）

import re
import json
import time
import gzip
import zlib
from urllib.parse import quote, urljoin, urlparse
from spider_runner import OmniBox, run

# 域名池（顺序即优先级）：
# 1. www.wangfeitv.org —— 站点页脚友情域名现行指向「网飞TV wangfeitv.org」，
#    详情 /voddetail/{id}.html、播放 /vodplay/{id}-{线路}-{集}.html（搜索索引实证）。
# 2. www.wangfei.tv —— bfjc.cc「关于」页自述官方网址 WangFei.tv（VM 出口被拦，未实测）。
# 3. www.bfjc.cc —— 冰峰剧场，同库姊妹站，路由前缀为 bf（/bfdetail/、/bfplay/，索引实证）。
# VM 网络下 wangfeitv.org / bfjc.cc 均被 Cloudflare 挑战页拦截（403 Just a moment），
# 失败域名进负缓存短期跳过；用户 OmniBox 网络若能过盾，任一域名通即可用。
HOSTS = [
    ("https://www.wangfeitv.org", "vod"),
    ("https://www.wangfei.tv", "vod"),
    ("https://www.bfjc.cc", "bf"),
]
UA = "Mozilla/5.0 (Linux; Android 10; K) AppleWebKit/537.36 Chrome/131.0.0.0 Mobile Safari/537.36"
TIMEOUT = 8          # 单请求超时（秒）
NEG_TTL = 300        # 失败域名负缓存时长（秒）
_neg = {}            # host -> 负缓存到期时间戳（进程内，不缓存空列表结果本身）

CLASSES = [
    {"type_id": "1", "type_name": "电影"},
    {"type_id": "2", "type_name": "剧集"},
    {"type_id": "3", "type_name": "综艺"},
    {"type_id": "4", "type_name": "动漫"},
    {"type_id": "5", "type_name": "纪录"},
    {"type_id": "47", "type_name": "短剧"},
]


async def _log(msg):
    try:
        await OmniBox.log("error", msg)
    except Exception:
        pass


def _decode_body(body):
    """OmniBox.request 正常返回 str；若返回压缩 bytes，按魔数解压 gzip/deflate 兜底。"""
    if body is None:
        return ""
    if isinstance(body, str):
        return body
    raw = bytes(body)
    try:
        if raw[:2] == b"\x1f\x8b":
            raw = gzip.decompress(raw)
        elif raw[:1] == b"\x78":
            raw = zlib.decompress(raw)
    except Exception:
        pass
    return raw.decode("utf-8", "replace")


def _is_challenge(status, html):
    if status in (403, 429, 503):
        return True
    h = (html or "")[:4000].lower()
    return ("just a moment" in h or "challenges.cloudflare.com" in h
            or "cf-challenge" in h or "attention required" in h)


def _hosts_in_order():
    now = time.time()
    ok = [(h, p) for h, p in HOSTS if _neg.get(h, 0) <= now]
    # 全部在负缓存内时仍按原顺序试一遍，避免永久空转
    return ok or list(HOSTS)


async def _fetch(host, path):
    """返回 (html, ok)。ok=False 表示挑战页/网络失败，该域名进负缓存。"""
    url = host + path if path.startswith("/") else urljoin(host + "/", path)
    try:
        res = await OmniBox.request(url, {
            "method": "GET",
            "headers": {"User-Agent": UA, "Referer": host + "/",
                        "Accept-Language": "zh-CN,zh;q=0.9"},
            "timeout": TIMEOUT,
        }) or {}
        status = int(res.get("statusCode") or res.get("status") or 0)
        html = _decode_body(res.get("body"))
        if _is_challenge(status, html) or not html:
            _neg[host] = time.time() + NEG_TTL
            await _log(f"[wangfei] fail url={url} status={status} len={len(html)} "
                       f"challenge={_is_challenge(status, html)}")
            return "", False
        if status >= 400:
            # 路径不对（如 bf 域名无 bfshow）：不负缓存域名，换下一条路径再试
            await _log(f"[wangfei] fail url={url} status={status} len={len(html)} challenge=False")
            return "", False
        _neg.pop(host, None)
        return html, True
    except Exception as e:
        _neg[host] = time.time() + NEG_TTL
        await _log(f"[wangfei] fail url={url} exc={type(e).__name__}: {e}")
        return "", False


async def _fetch_any(paths_for):
    """按域名池顺序尝试，paths_for(host, prefix) 给出该域名要试的路径列表。
    返回 (html, host)；全失败返回 ('', HOSTS[0][0])。总请求数有界。"""
    for host, prefix in _hosts_in_order():
        for path in paths_for(host, prefix):
            html, ok = await _fetch(host, path)
            if ok:
                return html, host
            if host in _neg:
                break  # 该域名被拦/挂了，不再试它的其他路径
    return "", HOSTS[0][0]


def _clean(s):
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", "", s or "")).strip()


def _parse_list(html, host):
    items, seen = [], set()
    for m in re.finditer(r'<a[^>]+href="([^"]*/(?:voddetail|bfdetail)/(\d+)\.html)"[^>]*>(.*?)</a>',
                         html or "", re.S):
        vid = m.group(2)
        if vid in seen:
            continue
        snippet = html[m.start():m.start() + 1200]
        title = ""
        tm = re.search(r'(?:title|alt)="([^"]+)"', snippet)
        if tm:
            title = _clean(tm.group(1))
        if not title:
            title = _clean(m.group(3))
        if not title or title.lower() in {"play", "detail", "more"}:
            continue
        seen.add(vid)
        pic = ""
        pm = re.search(r'(?:data-original|data-src|src)="([^"]+)"', snippet)
        if pm:
            pic = pm.group(1)
            if pic.startswith("//"):
                pic = "https:" + pic
            elif pic.startswith("/"):
                pic = host + pic
        items.append({"vod_id": vid, "vod_name": title, "vod_pic": pic, "vod_remarks": ""})
    return items


async def home(params, context):
    try:
        html, host = await _fetch_any(lambda h, p: ["/", "/label/new.html"])
        items = _parse_list(html, host)
        if html and not items:
            # 首页通了但解析为空，再试今日更新页（不缓存空结果）
            html2, ok = await _fetch(host, "/label/new.html")
            if ok:
                items = _parse_list(html2, host)
        if not items:
            await _log("[wangfei] home empty (all hosts blocked or unparsable)")
        return {"class": CLASSES, "list": items[:40], "filters": {}}
    except Exception as e:
        await _log(f"[wangfei] home exc={type(e).__name__}: {e}")
        return {"class": CLASSES, "list": [], "filters": {}}


async def category(params, context):
    try:
        p = params or {}
        tid = str(p.get("categoryId") or p.get("tid") or p.get("type_id") or p.get("id") or "1")
        page = max(1, int(p.get("page") or 1))

        def paths(host, prefix):
            if page == 1:
                return [f"/{prefix}show/id/{tid}.html", f"/vodshow/id/{tid}.html"]
            return [f"/{prefix}show/page/{page}/id/{tid}.html",
                    f"/vodshow/page/{page}/id/{tid}.html"]

        html, host = await _fetch_any(paths)
        items = _parse_list(html, host)
        if not items:
            await _log(f"[wangfei] category empty tid={tid} page={page}")
        return {"list": items, "page": page,
                "pagecount": page + (1 if items else 0), "total": len(items)}
    except Exception as e:
        await _log(f"[wangfei] category exc={type(e).__name__}: {e}")
        return {"list": [], "page": 1, "pagecount": 0, "total": 0}


async def search(params, context):
    try:
        p = params or {}
        keyword = str(p.get("keyword") or p.get("wd") or "").strip()
        page = max(1, int(p.get("page") or 1))
        if not keyword:
            return {"list": [], "page": 1, "pagecount": 0, "total": 0}
        q = quote(keyword)
        suffix = f"&page={page}" if page > 1 else ""

        def paths(host, prefix):
            return [f"/vod/search?wd={q}{suffix}",
                    f"/index.php/vod/search.html?wd={q}{suffix}"]

        html, host = await _fetch_any(paths)
        items = _parse_list(html, host)
        if not items:
            await _log(f"[wangfei] search empty keyword={keyword} page={page}")
        return {"list": items, "page": page,
                "pagecount": page + (1 if items else 0), "total": len(items)}
    except Exception as e:
        await _log(f"[wangfei] search exc={type(e).__name__}: {e}")
        return {"list": [], "page": 1, "pagecount": 0, "total": 0}


async def detail(params, context):
    try:
        p = params or {}
        vid = str(p.get("videoId") or p.get("id") or "").strip()
        m = re.search(r"(?:voddetail|bfdetail)/(\d+)", vid)
        if m:
            vid = m.group(1)
        if not vid.isdigit():
            return {"list": []}
        html, host = await _fetch_any(
            lambda h, prefix: [f"/{prefix}detail/{vid}.html"])
        if not html:
            await _log(f"[wangfei] detail empty vid={vid}")
            return {"list": []}
        title = ""
        m = re.search(r'og:title"[^>]*content="([^"]+)"', html)
        if m:
            title = _clean(re.sub(r"[-_].*$", "", m.group(1)))
            title = re.sub(r"^(?:全集|高清)?《|》.*$", "", title).strip() or title
        if not title:
            m = re.search(r"<h1[^>]*>(.*?)</h1>", html, re.S)
            if m:
                title = _clean(m.group(1))
        pic = ""
        m = re.search(r'og:image"[^>]*content="([^"]+)"', html)
        if m:
            pic = m.group(1)
            if pic.startswith("/"):
                pic = host + pic
        # 按线路分组：/vodplay/{id}-{线路}-{集}.html（bf 域名为 /bfplay/）
        sources, order = {}, []
        for em in re.finditer(
                r'<a[^>]+href="([^"]*/(?:vodplay|bfplay)/\d+-(\d+)-\d+\.html)"[^>]*>(.*?)</a>',
                html, re.S):
            href, src_idx = em.group(1), em.group(2)
            name = _clean(em.group(3)) or "播放"
            if len(name) >= 30:
                continue
            if src_idx not in sources:
                sources[src_idx] = []
                order.append(src_idx)
            sources[src_idx].append(
                {"name": name, "playId": urljoin(host + "/", href)})
        play_sources = [{"name": f"线路{idx}", "episodes": sources[idx][:200]}
                        for idx in order]
        if not play_sources:
            play_sources = [{"name": "网飞TV", "episodes": [
                {"name": "播放", "playId": f"{host}/voddetail/{vid}.html"}]}]
        return {"list": [{"vod_id": vid, "vod_name": title or vid, "vod_pic": pic,
                          "vod_play_sources": play_sources}]}
    except Exception as e:
        await _log(f"[wangfei] detail exc={type(e).__name__}: {e}")
        return {"list": []}


def _extract_stream(html):
    html = (html or "").replace("\\/", "/")
    m = re.search(r'player_(?:aaaa|data)\s*=\s*(\{.*?\})\s*;?\s*</script>', html, re.S)
    if m:
        try:
            pd = json.loads(m.group(1))
            real = str(pd.get("url") or "").replace("\\/", "/")
            if real:
                return real
        except Exception:
            pass
    m = re.search(r'(https?://[^"\'\s]+\.(?:m3u8|mp4)[^"\'\s]*)', html or "")
    if m:
        return m.group(1).replace("\\/", "/")
    return ""


async def play(params, context):
    try:
        p = params or {}
        url = str(p.get("playId") or p.get("url") or "").strip()
        headers = {"User-Agent": UA, "Referer": HOSTS[0][0] + "/"}
        if not url:
            return {"urls": [], "parse": 0, "header": headers}
        if re.search(r"\.(m3u8|mp4)(\?|$)", url, re.I):
            return {"urls": [{"name": "播放", "url": url}], "parse": 0, "header": headers}
        path = urlparse(url).path if url.startswith("http") else url
        if not path.startswith("/"):
            path = "/" + path

        def paths(host, prefix):
            # 把 vodplay/bfplay 前缀换成该域名自己的路由前缀，跨域名重试同一集
            return [re.sub(r"/(?:vodplay|bfplay)/", f"/{prefix}play/", path)]

        html, host = await _fetch_any(paths)
        real = _extract_stream(html)
        if real:
            headers["Referer"] = host + "/"
            return {"urls": [{"name": "播放", "url": real}], "parse": 0, "header": headers}
        await _log(f"[wangfei] play no stream url={url} len={len(html)}")
        return {"urls": [{"name": "播放", "url": url}], "parse": 1, "header": headers}
    except Exception as e:
        await _log(f"[wangfei] play exc={type(e).__name__}: {e}")
        return {"urls": [], "parse": 0, "header": {}}


if __name__ == "__main__":
    run({"home": home, "category": category, "detail": detail, "search": search, "play": play})
