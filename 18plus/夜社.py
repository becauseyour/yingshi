# -*- coding: utf-8 -*-
# @name 夜社
# @version 1.0.5
# @downloadURL https://raw.githubusercontent.com/becauseyour/yingshi/main/18plus/夜社.py
# @description 夜社（OmniBox）

import json
import re
import base64
from urllib.parse import quote, unquote
from spider_runner import OmniBox, run

SHORT_URL = "https://ysurl.win/755WwN"
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/120.0.0.0 Safari/537.36"

CLASSES = [
    {"type_id": "13", "type_name": "AI短剧"},
    {"type_id": "2", "type_name": "视频"},
    {"type_id": "11", "type_name": "国产视频"},
    {"type_id": "12", "type_name": "日本AV"},
    {"type_id": "14", "type_name": "欧美无码"},
    {"type_id": "1", "type_name": "动漫"},
]

_domain = ""

async def _get_domain():
    global _domain
    if _domain:
        return _domain
    try:
        res = await OmniBox.request(SHORT_URL, {"method": "GET", "headers": {"User-Agent": UA}, "timeout": 15})
        final = res.get("url") or ""
        body = res.get("body") or ""
        # 从最终 URL 提取
        m = re.match(r"(https?://[^/?]+)", final)
        if m:
            d = m.group(1)
            if "ysurl" not in d:
                _domain = d
                return _domain
        # 从 body 里找域名
        for pat in [r'https?://[^"\'\s<>]+dongsengames[^"\'\s<>]*', r'https?://[^"\'\s<>]+solar[^"\'\s<>]*']:
            m2 = re.search(pat, body)
            if m2:
                dm = re.match(r"(https?://[^/?]+)", m2.group(0))
                if dm:
                    _domain = dm.group(1)
                    return _domain
    except Exception:
        pass
    return ""

async def _fetch(path):
    domain = await _get_domain()
    if not domain:
        # 直接请求短链拿内容
        try:
            res = await OmniBox.request(SHORT_URL, {"method": "GET", "headers": {"User-Agent": UA}, "timeout": 15})
            return res.get("body") or ""
        except Exception:
            return ""
    url = domain + path if not path.startswith("http") else path
    try:
        res = await OmniBox.request(url, {"method": "GET", "headers": {"User-Agent": UA, "Referer": domain + "/"}, "timeout": 15})
        return res.get("body") or ""
    except Exception:
        return ""

def _decode(text):
    if not text:
        return ""
    start = text.find('var a="')
    if start < 0:
        return text
    start += 7
    end = text.find('"', start)
    if end <= start:
        return text
    try:
        return base64.b64decode(text[start:end]).decode("utf-8", "ignore")
    except Exception:
        return text

def _cards(html):
    out, seen = [], set()
    if not html:
        return out
    for m in re.finditer(r'href="/play/(\d+)/\d+/\d+\.html"[^>]*title="([^"]*)"', html):
        vid, name = m.group(1), m.group(2)
        if vid in seen or not name.strip():
            continue
        seen.add(vid)
        chunk = html[m.start():m.end()+800]
        pic_m = re.search(r'src="(https://[^"]+\.(?:webp|avif|png|jpg|jpeg))"', chunk)
        pic = pic_m.group(1) if pic_m else ""
        out.append({"vod_id": vid, "vod_name": name.strip(), "vod_pic": pic, "vod_remarks": ""})
    return out

async def home(params, context):
    try:
        raw = await _fetch("/type/13.html")
        html = _decode(raw)
        items = _cards(html)
        return {"class": CLASSES, "list": items[:30], "filters": {}}
    except Exception:
        return {"class": CLASSES, "list": [], "filters": {}}

async def category(params, context):
    try:
        p = params or {}
        tid = str(p.get("categoryId") or "13")
        page = int(p.get("page") or 1)
        path = f"/type/{tid}-{page}.html" if page > 1 else f"/type/{tid}.html"
        raw = await _fetch(path)
        html = _decode(raw)
        items = _cards(html)
        return {"list": items, "page": page, "pagecount": page + (1 if len(items) >= 15 else 0), "total": len(items)}
    except Exception:
        return {"list": [], "page": 1, "pagecount": 0, "total": 0}

async def search(params, context):
    try:
        p = params or {}
        key = (p.get("keyword") or "").strip()
        page = int(p.get("page") or 1)
        if not key:
            return {"list": [], "page": 1, "pagecount": 0, "total": 0}
        path = f"/vod/search/wd/{quote(key)}.html" if page == 1 else f"/vod/search/wd/{quote(key)}-{page}.html"
        raw = await _fetch(path)
        html = _decode(raw)
        items = _cards(html)
        return {"list": items, "page": page, "pagecount": 1, "total": len(items)}
    except Exception:
        return {"list": [], "page": 1, "pagecount": 0, "total": 0}

async def detail(params, context):
    try:
        p = params or {}
        vid = str(p.get("videoId") or p.get("id") or "").strip()
        if not vid:
            return {"list": []}
        raw = await _fetch(f"/play/{vid}/1/1.html")
        html = _decode(raw)
        title_m = re.search(r"<title>([^<]+)</title>", html or "")
        title = title_m.group(1).split(" - ")[0].strip() if title_m else vid
        return {"list": [{"vod_id": vid, "vod_name": title, "vod_pic": "",
                          "vod_play_sources": [{"name": "夜社", "episodes": [{"name": "播放", "playId": f"/play/{vid}/1/1.html"}]}]}]}
    except Exception:
        return {"list": []}

async def play(params, context):
    try:
        p = params or {}
        pid = str(p.get("playId") or "").strip()
        domain = await _get_domain() or "https://yeshe.tv"
        headers = {"User-Agent": UA, "Referer": domain + "/"}
        if pid.startswith("http") and re.search(r"\.(m3u8|mp4)", pid, re.I):
            return {"urls": [{"name": "播放", "url": pid}], "parse": 0, "header": headers}
        raw = await _fetch(pid if pid.startswith("/") else "/" + pid)
        html = _decode(raw)
        m = re.search(r"player_aaaa\s*=\s*(\{[^}]+\})", html or "")
        if m:
            try:
                cfg = json.loads(m.group(1))
                url = cfg.get("url", "")
                enc = str(cfg.get("encrypt", "0"))
                if enc == "1":
                    url = unquote(url)
                elif enc == "2":
                    url = base64.b64decode(url).decode("utf-8", "ignore")
                if url:
                    return {"urls": [{"name": "播放", "url": url}], "parse": 0, "header": headers}
            except Exception:
                pass
        return {"urls": [{"name": "播放", "url": pid}], "parse": 1, "header": headers}
    except Exception:
        return {"urls": [], "parse": 0, "header": {}}

if __name__ == "__main__":
    run({"home": home, "category": category, "detail": detail, "search": search, "play": play})
