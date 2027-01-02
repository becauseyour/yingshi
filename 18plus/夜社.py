# -*- coding: utf-8 -*-
# @name 夜社
# @version 1.0.9
# @downloadURL https://raw.githubusercontent.com/becauseyour/yingshi/main/18plus/夜社.py
# @description 夜社（OmniBox）

import json
import re
import base64
import gzip
from urllib.parse import quote, unquote
from spider_runner import OmniBox, run

SHORT = "https://ysurl.win/755WwN"
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/120.0.0.0 Safari/537.36"

FALLBACK_CLASSES = [
    {"type_id": "13", "type_name": "AI短剧"},
    {"type_id": "36", "type_name": "擦边短剧"},
    {"type_id": "11", "type_name": "国产视频"},
    {"type_id": "12", "type_name": "日本AV"},
    {"type_id": "14", "type_name": "欧美无码"},
    {"type_id": "35", "type_name": "韩国BJ"},
    {"type_id": "2", "type_name": "视频"},
    {"type_id": "1", "type_name": "动漫"},
]

_dom = ""

async def _req(url):
    try:
        res = await OmniBox.request(url, {"method": "GET", "headers": {"User-Agent": UA}, "timeout": 20})
        return res.get("url") or "", res.get("body") or ""
    except Exception:
        return "", ""

async def _domain():
    global _dom
    if _dom:
        return _dom
    final, body = await _req(SHORT)
    m = re.match(r"(https?://[^/?]+)", final)
    if m and "ysurl" not in m.group(1):
        _dom = m.group(1)
        return _dom
    # 从 body 找
    for pat in [r'https?://[^"\'\s<>]*dongsengames[^"\'\s<>]*', r'https?://[^"\'\s<>]*solar[^"\'\s<>]*']:
        m2 = re.search(pat, body)
        if m2:
            dm = re.match(r"(https?://[^/?]+)", m2.group(0))
            if dm:
                _dom = dm.group(1)
                return _dom
    # 短链跳转后 URL 拿不到时用随机线路子域，服务端会 302 到有效子域
    import random, string
    _dom = "https://" + "".join(random.choices(string.ascii_lowercase + string.digits, k=13)) + ".zengsuji365.com"
    return _dom

def _decode(text):
    if not text:
        return ""
    # 新版混淆：atob("<base64 gzip>") + pako inflate
    m = re.search(r'atob\("([A-Za-z0-9+/=]{100,})"\)', text)
    if m:
        try:
            return gzip.decompress(base64.b64decode(m.group(1))).decode("utf-8", "ignore")
        except Exception:
            pass
    if 'var a="' not in text:
        return text
    s = text.find('var a="') + 7
    e = text.find('"', s)
    if e <= s:
        return text
    try:
        return base64.b64decode(text[s:e]).decode("utf-8", "ignore")
    except Exception:
        return text

def _cards(html):
    out, seen = [], set()
    if not html:
        return out
    for m in re.finditer(r'href="/play/(\d+)/\d+/\d+\.html"[^>]*title="([^"]*)"', html):
        vid, name = m.group(1), m.group(2).strip()
        if not name or vid in seen:
            continue
        seen.add(vid)
        chunk = html[m.start():m.end() + 1000]
        pm = re.search(r'src="(https://[^"]+\.(?:webp|avif|png|jpg|jpeg))"', chunk)
        out.append({"vod_id": vid, "vod_name": name, "vod_pic": pm.group(1) if pm else "", "vod_remarks": ""})
    return out

def _classes(html):
    out, seen = [], set()
    for m in re.finditer(r'href="/type/(\d+)\.html"[^>]*>([^<]+)', html or ""):
        tid, name = m.group(1), m.group(2).strip()
        if tid in seen or not name or len(name) > 20:
            continue
        seen.add(tid)
        out.append({"type_id": tid, "type_name": name})
    return out if out else FALLBACK_CLASSES

async def home(params, context):
    try:
        final, body = await _req(SHORT)
        html = _decode(body)
        items = _cards(html)
        classes = _classes(html)
        global _dom
        m = re.match(r"(https?://[^/?]+)", final)
        if m and "ysurl" not in m.group(1):
            _dom = m.group(1)
        if not items:
            await OmniBox.log("warn", "[yeshe] home empty final=%s body_len=%s" % (final, len(body or "")))
        return {"class": classes, "list": items[:30], "filters": {}}
    except Exception:
        return {"class": FALLBACK_CLASSES, "list": [], "filters": {}}

async def category(params, context):
    try:
        p = params or {}
        tid = str(p.get("categoryId") or p.get("tid") or p.get("type_id") or "13")
        page = int(p.get("page") or 1)
        dom = await _domain()
        if not dom:
            return {"list": [], "page": 1, "pagecount": 0, "total": 0}
        path = f"/type/{tid}-{page}.html" if page > 1 else f"/type/{tid}.html"
        _, body = await _req(dom + path)
        items = _cards(_decode(body))
        if not items:
            await OmniBox.log("warn", "[yeshe] category empty tid=%s page=%s body_len=%s" % (tid, page, len(body or "")))
        return {"list": items, "page": page, "pagecount": page + (1 if len(items) >= 15 else 0), "total": len(items)}
    except Exception:
        return {"list": [], "page": 1, "pagecount": 0, "total": 0}

async def search(params, context):
    try:
        p = params or {}
        key = (p.get("keyword") or p.get("wd") or p.get("key") or "").strip()
        page = int(p.get("page") or 1)
        if not key:
            return {"list": [], "page": 1, "pagecount": 0, "total": 0}
        dom = await _domain()
        if not dom:
            return {"list": [], "page": 1, "pagecount": 0, "total": 0}
        path = f"/vod/search/wd/{quote(key)}.html" if page == 1 else f"/vod/search/wd/{quote(key)}-{page}.html"
        _, body = await _req(dom + path)
        items = _cards(_decode(body))
        return {"list": items, "page": page, "pagecount": 1, "total": len(items)}
    except Exception:
        return {"list": [], "page": 1, "pagecount": 0, "total": 0}

async def detail(params, context):
    try:
        p = params or {}
        vid = str(p.get("videoId") or p.get("id") or "").strip()
        if not vid:
            return {"list": []}
        dom = await _domain()
        if not dom:
            return {"list": []}
        _, body = await _req(f"{dom}/play/{vid}/1/1.html")
        html = _decode(body)
        tm = re.search(r"<title>([^<]+)</title>", html or "")
        title = tm.group(1).split(" - ")[0].strip() if tm else vid
        return {"list": [{"vod_id": vid, "vod_name": title, "vod_pic": "",
                          "vod_play_sources": [{"name": "小七专线", "episodes": [{"name": "播放", "playId": f"/play/{vid}/1/1.html"}]}]}]}
    except Exception:
        return {"list": []}

async def play(params, context):
    try:
        p = params or {}
        pid = str(p.get("playId") or p.get("id") or p.get("url") or "").strip()
        dom = await _domain() or "https://yeshe.tv"
        headers = {"User-Agent": UA, "Referer": dom + "/"}
        if pid.startswith("http") and re.search(r"\.(m3u8|mp4)", pid, re.I):
            return {"urls": [{"name": "播放", "url": pid}], "parse": 0, "header": headers}
        path = pid if pid.startswith("/") else "/" + pid
        _, body = await _req(dom + path)
        html = _decode(body)
        m = re.search(r"player_aaaa\s*=\s*", html or "")
        if m:
            try:
                # player_aaaa 含嵌套 vod_data，[^}]+ 会截断，用 raw_decode 取完整 JSON
                cfg, _ = json.JSONDecoder().raw_decode(html[m.end():])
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
        return {"urls": [{"name": "播放", "url": dom + path}], "parse": 1, "header": headers}
    except Exception:
        return {"urls": [], "parse": 0, "header": {}}

if __name__ == "__main__":
    run({"home": home, "category": category, "detail": detail, "search": search, "play": play})
