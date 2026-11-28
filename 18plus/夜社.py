# -*- coding: utf-8 -*-
# @name 夜社
# @version 1.0.3
# @downloadURL https://raw.githubusercontent.com/becauseyour/yingshi/main/18plus/夜社.py
# @description 夜社（OmniBox）短链跳转

import json
import re
import base64
from urllib.parse import quote, unquote
from spider_runner import OmniBox, run

SHORT_URL = "https://ysurl.win/755WwN"
FALLBACK = "https://yeshe.tv"
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/120.0.0.0 Safari/537.36"

CLASSES = [
    {"type_id": "2", "type_name": "视频"},
    {"type_id": "13", "type_name": "AI短剧"},
    {"type_id": "36", "type_name": "擦边短剧"},
    {"type_id": "11", "type_name": "国产视频"},
    {"type_id": "12", "type_name": "日本AV"},
    {"type_id": "14", "type_name": "欧美无码"},
    {"type_id": "35", "type_name": "韩国BJ"},
    {"type_id": "1", "type_name": "动漫"},
]

_domain = ""

async def _resolve():
    global _domain
    if _domain:
        return _domain
    try:
        res = await OmniBox.request(SHORT_URL, {"method": "GET", "headers": {"User-Agent": UA}, "timeout": 15})
        # 优先用最终 URL
        final = res.get("url") or ""
        m = re.match(r"(https?://[^/]+)", final)
        if m and "dongsengames" in final or "solar" in final:
            _domain = m.group(1).rstrip("/")
            return _domain
        # 从 body 里找跳转
        body = res.get("body") or ""
        m2 = re.search(r'(https?://[^"\s]+dongsengames[^"\s]*)', body)
        if m2:
            dm = re.match(r"(https?://[^/]+)", m2.group(1))
            if dm:
                _domain = dm.group(1).rstrip("/")
                return _domain
    except Exception:
        pass
    _domain = FALLBACK
    return _domain

async def _get(path):
    domain = await _resolve()
    url = path if path.startswith("http") else domain + path
    try:
        res = await OmniBox.request(url, {"method": "GET", "headers": {
            "User-Agent": UA, "Referer": domain + "/"
        }, "timeout": 20})
        text = res.get("body") or ""
        # base64 混淆（可能很长）
        start = text.find('var a="')
        if start > 0:
            start += 7
            end = text.find('"', start)
            if end > start:
                try:
                    dec = base64.b64decode(text[start:end]).decode("utf-8", "ignore")
                    if len(dec) > 1000:
                        return dec
                except Exception:
                    pass
        return text
    except Exception:
        return ""

def _cards(html):
    out, seen = [], set()
    # 属性间可能没有空格
    for m in re.finditer(r'href="/play/(\d+)/\d+/\d+\.html"[^>]*title="([^"]*)"', html or ""):
        vid, name = m.group(1), m.group(2)
        if vid in seen:
            continue
        seen.add(vid)
        # 找附近的图片
        chunk = html[m.start():m.end()+500] if html else ""
        pic = re.search(r'src="(https://[^"]+\.(?:webp|avif|png|jpg|jpeg))"', chunk)
        pic = pic.group(1) if pic else ""
        out.append({"vod_id": vid, "vod_name": name.strip(), "vod_pic": pic, "vod_remarks": ""})
    return out

async def home(params, context):
    try:
        html = await _get("/type/13.html")
        return {"class": CLASSES, "list": _cards(html)[:30], "filters": {}}
    except Exception as e:
        await OmniBox.log("error", f"[home] {e}")
        return {"class": CLASSES, "list": [], "filters": {}}

async def category(params, context):
    try:
        p = params or {}
        tid = str(p.get("categoryId") or p.get("type_id") or "13")
        page = int(p.get("page") or 1)
        url = f"/type/{tid}-{page}.html" if page > 1 else f"/type/{tid}.html"
        html = await _get(url)
        items = _cards(html)
        return {"list": items, "page": page, "pagecount": page + (1 if len(items) >= 20 else 0), "total": len(items)}
    except Exception as e:
        await OmniBox.log("error", f"[category] {e}")
        return {"list": [], "page": 1, "pagecount": 0, "total": 0}

async def search(params, context):
    try:
        p = params or {}
        key = (p.get("keyword") or "").strip()
        page = int(p.get("page") or 1)
        if not key:
            return {"list": [], "page": 1, "pagecount": 0, "total": 0}
        url = f"/vod/search/wd/{quote(key)}.html" if page == 1 else f"/vod/search/wd/{quote(key)}-{page}.html"
        html = await _get(url)
        return {"list": _cards(html), "page": page, "pagecount": 1, "total": 0}
    except Exception as e:
        await OmniBox.log("error", f"[search] {e}")
        return {"list": [], "page": 1, "pagecount": 0, "total": 0}

async def detail(params, context):
    try:
        p = params or {}
        vid = str(p.get("videoId") or p.get("id") or "").strip()
        if not vid:
            return {"list": []}
        html = await _get(f"/play/{vid}/1/1.html")
        # 简单取标题
        title = re.search(r"<title>([^<]+)</title>", html or "")
        title = title.group(1).split(" - ")[0].strip() if title else vid
        eps = [{"name": "播放", "playId": f"/play/{vid}/1/1.html"}]
        return {"list": [{"vod_id": vid, "vod_name": title, "vod_pic": "",
                          "vod_play_sources": [{"name": "夜社", "episodes": eps}]}]}
    except Exception as e:
        await OmniBox.log("error", f"[detail] {e}")
        return {"list": []}

async def play(params, context):
    try:
        p = params or {}
        pid = str(p.get("playId") or "").strip()
        domain = await _resolve()
        headers = {"User-Agent": UA, "Referer": domain + "/"}
        if pid.startswith("http") and re.search(r"\.(m3u8|mp4)", pid, re.I):
            return {"urls": [{"name": "播放", "url": pid}], "parse": 0, "header": headers}
        html = await _get(pid if pid.startswith("/") else "/" + pid)
        # 找 player_aaaa
        m = re.search(r"player_aaaa\s*=\s*(\{.*?\})", html or "", re.S)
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
    except Exception as e:
        await OmniBox.log("error", f"[play] {e}")
        return {"urls": [], "parse": 0, "header": {}}

if __name__ == "__main__":
    run({"home": home, "category": category, "detail": detail, "search": search, "play": play})
