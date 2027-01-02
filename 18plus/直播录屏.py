# -*- coding: utf-8 -*-
# @name 直播录屏
# @version 1.0.1
# @downloadURL https://raw.githubusercontent.com/becauseyour/yingshi/main/18plus/直播录屏.py
# @description 直播录屏（OmniBox）：lubosp / lookluping，VIP直链 + 免费POST解析

import json
import re
from urllib.parse import quote
from html import unescape

from spider_runner import OmniBox, run

HOSTS = [
    "https://www.lubosp.com",
    "https://www.lookluping.xyz",
]
UA = (
    "Mozilla/5.0 (Linux; Android 13; Pixel 7) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/120.0.0.0 Mobile Safari/537.36"
)
CLASSES = [
    ("new", "最新视频"),
    ("hot", "热门精选"),
    ("zouguang", "走光合集"),
    ("free", "免费视频"),
    ("type01", "抖音快手"),
    ("type01c02", "百万粉丝博主"),
    ("type01c11", "十万粉丝博主"),
    ("type01c12", "高颜值女博主"),
    ("type27", "会议私播"),
    ("type28", "偷拍系列"),
]
VIP_CATS = {
    "type01": "type01",
    "type01c02": "type01/column02",
    "type01c11": "type01/column11",
    "type01c12": "type01/column12",
    "type27": "type27",
    "type28": "toupai/type28",
}
SIZE_PAGE = 24
SIZE_NEW = 48

_site = ""


def _clean(s):
    s = unescape(re.sub(r"<[^>]+>", "", s or ""))
    return re.sub(r"\s+", " ", s).strip()


def _wrap_pic(pic, host):
    pic = (pic or "").strip().strip("\"'")
    if not pic:
        return ""
    if pic.startswith("//"):
        return "https:" + pic
    if not re.match(r"https?://", pic, re.I):
        return host.rstrip("/") + (pic if pic.startswith("/") else "/" + pic)
    return pic


async def _http(url, method="GET", form=None, referer=""):
    headers = {
        "User-Agent": UA,
        "Referer": referer or (url.rsplit("/", 1)[0] + "/"),
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
        "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
    }
    opts = {"method": method, "headers": headers, "timeout": 15}
    if method == "POST" and form is not None:
        body = "&".join("%s=%s" % (quote(str(k)), quote(str(v))) for k, v in form.items())
        opts["body"] = body
        headers["Content-Type"] = "application/x-www-form-urlencoded"
    try:
        res = await OmniBox.request(url, opts)
        body = res.get("body") or ""
        if isinstance(body, bytes):
            body = body.decode("utf-8", "ignore")
        return int(res.get("statusCode") or 0), str(body), (res.get("url") or url)
    except Exception as e:
        await OmniBox.log("warn", "[http] %s %s" % (url, e))
        return 0, "", url


async def _ensure_host():
    global _site
    if _site:
        return _site
    for h in HOSTS:
        status, body, final = await _http(h + "/", referer=h + "/")
        if body and len(body) > 1000 and status < 400:
            m = re.match(r"(https?://[^/?#]+)", final or h)
            _site = (m.group(1) if m else h).rstrip("/")
            await OmniBox.log("info", "[init] host=%s size=%s" % (_site, len(body)))
            return _site
    _site = HOSTS[0]
    return _site


def _parse_vip(html):
    items, seen = [], set()
    for li in re.findall(r"<li[^>]*>[\s\S]*?</li>", html or "", re.I):
        im = re.search(r'<img[^>]+(?:data-original|src)="([^"]+)"', li, re.I)
        if not im or "vod.jpg" not in im.group(1):
            continue
        pic = im.group(1).strip()
        if pic in seen:
            continue
        name = ""
        hm = re.search(r"<h2[^>]*>([\s\S]*?)</h2>", li, re.I)
        if hm:
            name = _clean(hm.group(1))
        if not name:
            tm = re.search(r'<a[^>]+title="([^"]*)"', li, re.I) or re.search(
                r'<img[^>]+alt="([^"]*)"', li, re.I
            )
            if tm:
                name = tm.group(1).strip()
        if not name or len(name) > 100:
            continue
        am = re.search(r'<a[^>]+href="([^"]+\.html)"', li, re.I)
        path = ""
        if am:
            path = am.group(1).strip().lstrip("/").split("?")[0]
            if path.endswith(".html"):
                path = path[:-5]
            if not re.match(r"^(free/|type|toupai/)", path):
                path = ""
        rm = re.search(r"ico-left[^>]*>([^<]+)<", li, re.I)
        m3u8 = pic.replace("vod.jpg", "index.m3u8")
        seen.add(pic)
        items.append({
            "vod_id": "vip@" + m3u8 + "@@" + path,
            "vod_name": name[:50],
            "vod_pic": pic,
            "vod_remarks": rm.group(1).strip() if rm else "",
            "_path": path,
        })
    return items


def _parse_free(html, host):
    items, seen = [], set()
    text = html or ""
    for m in re.finditer(r'<a href="([^"]*?/(free/\d+)\.html)"([^>]*)>([\s\S]*?)</a>', text, re.I):
        path = m.group(2)
        vid = path.split("/")[-1]
        if vid in seen:
            continue
        tm = re.search(r'title="([^"]*)"', m.group(3), re.I)
        name = tm.group(1).strip() if tm else _clean(m.group(4))
        if not name or len(name) > 100:
            continue
        seen.add(vid)
        after = text[m.end(): m.end() + 800]
        img = re.search(r'<img[^>]+(?:data-original|original|src)="([^"]+)"', after, re.I)
        items.append({
            "vod_id": path,
            "vod_name": name[:50],
            "vod_pic": _wrap_pic(img.group(1) if img else "", host),
            "vod_remarks": "",
            "_path": path,
        })
    return items


def _parse_buy(html):
    b = re.search(r'buyvideo" classid="(\d+)" xxid="(\d+)"', html or "")
    if not b:
        b = re.search(r'classid="(\d+)"[^>]*xxid="(\d+)"', html or "")
    if b:
        return b.group(1), b.group(2)
    return "26", ""


async def home(params, context):
    try:
        host = await _ensure_host()
        status, body, _ = await _http(host + "/", referer=host + "/")
        items = _parse_vip(body)
        if not items:
            items = _parse_free(body, host)
        items = items[:SIZE_NEW]
        classes = [{"type_id": t, "type_name": n} for t, n in CLASSES]
        await OmniBox.log("info", "[home] cards=%s" % len(items))
        return {"class": classes, "list": items, "filters": {}}
    except Exception as e:
        await OmniBox.log("error", "[home] %s" % e)
        return {
            "class": [{"type_id": t, "type_name": n} for t, n in CLASSES],
            "list": [],
            "filters": {},
        }


async def category(params, context):
    p = params or {}
    tid = str(p.get("categoryId") or p.get("tid") or p.get("type_id") or "new").strip()
    try:
        page = max(1, int(p.get("page") or 1))
    except Exception:
        page = 1
    try:
        host = await _ensure_host()
        if tid == "new":
            if page > 1:
                return {"list": [], "page": page, "pagecount": 1, "total": 0}
            _, body, _ = await _http(host + "/", referer=host + "/")
            items = _parse_vip(body)[:SIZE_NEW]
            return {"list": items, "page": 1, "pagecount": 1, "total": len(items)}
        if tid == "hot":
            if page > 1:
                return {"list": [], "page": page, "pagecount": 1, "total": 0}
            _, body, _ = await _http(host + "/", referer=host + "/")
            hm = re.search(r'<div class="hide">\s*<ul[^>]*>([\s\S]*?)</ul>', body, re.I)
            if not hm:
                hm = re.search(r'class="hide"[^>]*>\s*<ul[^>]*>([\s\S]*?)</ul>', body, re.I)
            items = _parse_vip(hm.group(1) if hm else "")
            return {"list": items, "page": 1, "pagecount": 1, "total": len(items)}
        if tid == "zouguang":
            pool = []
            seen = set()
            for base in ("type01", "type01/column02", "type01/column11", "type01/column12", "type27", "toupai/type28"):
                url = host + "/" + base + "/"
                _, body, _ = await _http(url, referer=host + "/")
                for it in _parse_vip(body):
                    if "走光" in it["vod_name"] and it["vod_id"] not in seen:
                        seen.add(it["vod_id"])
                        pool.append(it)
            start = (page - 1) * SIZE_PAGE
            page_items = pool[start: start + SIZE_PAGE]
            pc = max(1, (len(pool) + SIZE_PAGE - 1) // SIZE_PAGE)
            return {"list": page_items, "page": page, "pagecount": pc, "total": len(pool)}
        base = VIP_CATS.get(tid)
        if base:
            # 分页后缀站点混用：type01 为 index_N.php，其余多为 index_N.html
            url = host + "/" + base + "/" if page == 1 else host + "/" + base + "/index_%d.php" % page
            _, body, _ = await _http(url, referer=host + "/")
            if page > 1 and not _parse_vip(body):
                url = host + "/" + base + "/index_%d.html" % page
                _, body, _ = await _http(url, referer=host + "/")
            if "信息提示" in (body or "")[:2000]:
                return {"list": [], "page": page, "pagecount": page, "total": 0}
            items = _parse_vip(body)
            return {
                "list": items,
                "page": page,
                "pagecount": page + (1 if len(items) >= SIZE_PAGE else 0),
                "total": len(items),
            }
        url = host + "/free/" if page == 1 else host + "/free/index_%d.html" % page
        _, body, _ = await _http(url, referer=host + "/")
        if "信息提示" in (body or "")[:2000]:
            return {"list": [], "page": page, "pagecount": page, "total": 0}
        items = _parse_free(body, host)
        return {
            "list": items,
            "page": page,
            "pagecount": page + (1 if len(items) >= SIZE_PAGE else 0),
            "total": len(items),
        }
    except Exception as e:
        await OmniBox.log("error", "[category] %s" % e)
        return {"list": [], "page": page, "pagecount": 0, "total": 0}


async def search(params, context):
    p = params or {}
    key = str(p.get("keyword") or p.get("wd") or p.get("key") or "").strip().lower()
    try:
        page = max(1, int(p.get("page") or 1))
    except Exception:
        page = 1
    if not key or page > 1:
        return {"list": [], "page": page, "pagecount": 1, "total": 0}
    try:
        host = await _ensure_host()
        items, seen = [], set()
        for i in range(1, 4):
            url = host + "/free/" if i == 1 else host + "/free/index_%d.html" % i
            _, body, _ = await _http(url, referer=host + "/")
            for it in _parse_free(body, host):
                if key in it["vod_name"].lower() and it["vod_id"] not in seen:
                    seen.add(it["vod_id"])
                    items.append(it)
            if len(items) >= 40:
                break
        if len(items) < 40:
            for base in ("type01", "type01/column02", "type27", "toupai/type28"):
                _, body, _ = await _http(host + "/" + base + "/", referer=host + "/")
                for it in _parse_vip(body):
                    if key in it["vod_name"].lower() and it["vod_id"] not in seen:
                        seen.add(it["vod_id"])
                        items.append(it)
                if len(items) >= 40:
                    break
        return {"list": items[:40], "page": 1, "pagecount": 1, "total": len(items)}
    except Exception as e:
        await OmniBox.log("error", "[search] %s" % e)
        return {"list": [], "page": 1, "pagecount": 0, "total": 0}


async def detail(params, context):
    p = params or {}
    vid = str(p.get("videoId") or p.get("id") or p.get("vod_id") or "").strip()
    if not vid:
        return {"list": []}
    try:
        host = await _ensure_host()
        if vid.startswith("vip@"):
            parts = vid[4:].split("@@")
            m3u8 = parts[0]
            path = parts[1] if len(parts) > 1 else ""
            name = "会员视频"
            pic = m3u8.replace("index.m3u8", "vod.jpg")
            if path:
                status, html, _ = await _http(host + "/" + path + ".html", referer=host + "/")
                hm = re.search(r"<h1[^>]*>([^<]+)</h1>", html or "", re.I)
                if hm and hm.group(1).strip():
                    name = hm.group(1).strip()
            return {
                "list": [{
                    "vod_id": vid,
                    "vod_name": name,
                    "vod_pic": pic,
                    "vod_remarks": "",
                    "vod_play_sources": [{
                        "name": "正片",
                        "episodes": [{"name": "正片", "playId": vid}],
                    }],
                }]
            }
        path = re.sub(r"\.html$", "", vid.lstrip("/"))
        status, html, _ = await _http(host + "/" + path + ".html", referer=host + "/")
        name = ""
        hm = re.search(r"<h1[^>]*>([^<]+)</h1>", html or "", re.I)
        if hm:
            name = hm.group(1).strip()
        if not name:
            tm = re.search(r"<title>([^<]+)</title>", html or "", re.I)
            name = _clean(tm.group(1)) if tm else path
        pic = ""
        for it in _parse_vip(html):
            if it.get("_path") == path:
                pic = it["vod_pic"]
                break
        cid, xid = _parse_buy(html)
        if not xid:
            am = re.search(r"(\d+)", path)
            xid = am.group(1) if am else ""
        play_id = "free@%s@@%s@@%s" % (path, cid, xid)
        return {
            "list": [{
                "vod_id": path,
                "vod_name": name,
                "vod_pic": pic,
                "vod_remarks": "",
                "vod_play_sources": [{
                    "name": "正片",
                    "episodes": [{"name": "正片", "playId": play_id}],
                }],
            }]
        }
    except Exception as e:
        await OmniBox.log("error", "[detail] %s" % e)
        return {"list": []}


async def play(params, context):
    p = params or {}
    pid = str(p.get("playId") or p.get("id") or p.get("url") or "").strip()
    host = _site or HOSTS[0]
    headers = {"User-Agent": UA, "Referer": host + "/", "Origin": host}
    try:
        if pid.startswith("vip@"):
            parts = pid[4:].split("@@")
            m3u8 = parts[0]
            if m3u8 and ".m3u8" in m3u8:
                return {"urls": [{"name": "play", "url": m3u8}], "parse": 0, "header": headers}
        if pid.startswith("free@"):
            rest = pid[5:].split("@@")
            path = rest[0]
            cid = rest[1] if len(rest) > 1 else "26"
            xid = rest[2] if len(rest) > 2 else ""
            if not xid:
                am = re.search(r"(\d+)", path)
                xid = am.group(1) if am else ""
            status, nr, _ = await _http(
                host + "/e/moyublog/bofang/",
                method="POST",
                form={"id": xid, "classid": cid},
                referer=host + "/",
            )
            try:
                obj = json.loads(nr)
                if isinstance(obj, dict) and obj.get("nr"):
                    nr = str(obj["nr"])
            except Exception:
                pass
            m = re.search(r"url:\s*[\"']([^\"']+)[\"']", nr or "")
            if m:
                return {"urls": [{"name": "play", "url": m.group(1).replace("\\/", "/")}], "parse": 0, "header": headers}
            sm = re.search(r"src\s*=\s*[\"']?\s*\\?(/e/DownSys/play/[^\"']+)", nr or "")
            if sm:
                page = host + sm.group(1).replace("\\/", "/").replace(" ", "")
                _, text, _ = await _http(page, referer=host + "/")
                m2 = re.search(r"url:\s*[\"']([^\"']+)[\"']", text or "")
                if m2:
                    return {"urls": [{"name": "play", "url": m2.group(1).replace("\\/", "/")}], "parse": 0, "header": headers}
        if pid.startswith("http") and ".m3u8" in pid:
            return {"urls": [{"name": "play", "url": pid}], "parse": 0, "header": headers}
        return {"urls": [], "parse": 0, "header": headers}
    except Exception as e:
        await OmniBox.log("error", "[play] %s" % e)
        return {"urls": [], "parse": 0, "header": headers}


if __name__ == "__main__":
    run({"home": home, "category": category, "detail": detail, "search": search, "play": play})
