# -*- coding: utf-8 -*-
# @name 夜社
# @version 1.0.4
# @downloadURL https://raw.githubusercontent.com/becauseyour/yingshi/main/18plus/夜社.py
# @description 夜社（OmniBox）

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
    {"type_id": "11", "type_name": "国产视频"},
    {"type_id": "12", "type_name": "日本AV"},
    {"type_id": "14", "type_name": "欧美无码"},
    {"type_id": "1", "type_name": "动漫"},
]

_domain = ""

async def _log(msg):
    try:
        await OmniBox.log("info", f"[夜社] {msg}")
    except Exception:
        pass

async def _resolve():
    global _domain
    if _domain:
        return _domain
    await _log("开始解析域名")
    try:
        res = await OmniBox.request(SHORT_URL, {"method": "GET", "headers": {"User-Agent": UA}, "timeout": 15})
        final = res.get("url") or ""
        body = res.get("body") or ""
        await _log(f"短链返回 url={final[:80]} body_len={len(body)}")
        # 从最终 URL 取
        m = re.match(r"(https?://[^/?]+)", final)
        if m:
            cand = m.group(1).rstrip("/")
            if "dongsengames" in cand or "solar" in cand or "yeshe" not in cand:
                _domain = cand
                await _log(f"域名(url): {_domain}")
                return _domain
        # 从 body 找
        m2 = re.search(r'(https?://[^"\'\s<>]+)', body)
        if m2:
            cand = re.match(r"(https?://[^/?]+)", m2.group(1))
            if cand:
                _domain = cand.group(1).rstrip("/")
                await _log(f"域名(body): {_domain}")
                return _domain
    except Exception as e:
        await _log(f"解析失败: {e}")
    _domain = FALLBACK
    await _log(f"用兜底: {_domain}")
    return _domain

async def _get(path):
    domain = await _resolve()
    url = path if path.startswith("http") else domain + path
    await _log(f"请求: {url[:80]}")
    try:
        res = await OmniBox.request(url, {"method": "GET", "headers": {
            "User-Agent": UA, "Referer": domain + "/"
        }, "timeout": 20})
        text = res.get("body") or ""
        await _log(f"响应长度: {len(text)}")
        # 解码 base64
        start = text.find('var a="')
        if start > 0:
            start += 7
            end = text.find('"', start)
            if end > start:
                try:
                    dec = base64.b64decode(text[start:end]).decode("utf-8", "ignore")
                    await _log(f"解码成功: {len(dec)}")
                    if len(dec) > 1000:
                        return dec
                except Exception as e:
                    await _log(f"解码失败: {e}")
        return text
    except Exception as e:
        await _log(f"请求失败: {e}")
        return ""

def _cards(html):
    out, seen = [], set()
    if not html:
        return out
    for m in re.finditer(r'href="/play/(\d+)/\d+/\d+\.html"[^>]*title="([^"]*)"', html):
        vid, name = m.group(1), m.group(2)
        if vid in seen:
            continue
        seen.add(vid)
        chunk = html[m.start():m.end()+600]
        pic = re.search(r'src="(https://[^"]+\.(?:webp|avif|png|jpg|jpeg))"', chunk)
        pic = pic.group(1) if pic else ""
        out.append({"vod_id": vid, "vod_name": name.strip(), "vod_pic": pic, "vod_remarks": ""})
    return out

async def home(params, context):
    await _log("home 开始")
    try:
        html = await _get("/type/13.html")
        items = _cards(html)
        await _log(f"home 卡片数: {len(items)}")
        return {"class": CLASSES, "list": items[:30], "filters": {}}
    except Exception as e:
        await _log(f"home 异常: {e}")
        return {"class": CLASSES, "list": [], "filters": {}}

async def category(params, context):
    try:
        p = params or {}
        tid = str(p.get("categoryId") or p.get("type_id") or "13")
        page = int(p.get("page") or 1)
        url = f"/type/{tid}-{page}.html" if page > 1 else f"/type/{tid}.html"
        html = await _get(url)
        items = _cards(html)
        await _log(f"category 卡片数: {len(items)}")
        return {"list": items, "page": page, "pagecount": page + (1 if len(items) >= 15 else 0), "total": len(items)}
    except Exception as e:
        await _log(f"category 异常: {e}")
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
        items = _cards(html)
        return {"list": items, "page": page, "pagecount": 1, "total": len(items)}
    except Exception as e:
        await _log(f"search 异常: {e}")
        return {"list": [], "page": 1, "pagecount": 0, "total": 0}

async def detail(params, context):
    try:
        p = params or {}
        vid = str(p.get("videoId") or p.get("id") or "").strip()
        if not vid:
            return {"list": []}
        html = await _get(f"/play/{vid}/1/1.html")
        title = re.search(r"<title>([^<]+)</title>", html or "")
        title = title.group(1).split(" - ")[0].strip() if title else vid
        eps = [{"name": "播放", "playId": f"/play/{vid}/1/1.html"}]
        return {"list": [{"vod_id": vid, "vod_name": title, "vod_pic": "",
                          "vod_play_sources": [{"name": "夜社", "episodes": eps}]}]}
    except Exception as e:
        await _log(f"detail 异常: {e}")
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
        await _log(f"play 异常: {e}")
        return {"urls": [], "parse": 0, "header": {}}

if __name__ == "__main__":
    run({"home": home, "category": category, "detail": detail, "search": search, "play": play})
