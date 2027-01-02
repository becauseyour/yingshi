# -*- coding: utf-8 -*-
# @name 快感研究所
# @version 1.0.1
# @downloadURL https://raw.githubusercontent.com/becauseyour/yingshi/main/18plus/快感研究所.py
# @description 快感研究所（OmniBox）

import json
import re
import urllib.parse
from spider_runner import OmniBox, run

SITE = "https://www.kuaigan47.top"
API = SITE + "/factory/api/category.php"
SEARCH_API = SITE + "/factory/api/search.php"
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/120.0.0.0 Safari/537.36"
LIMIT = 12

CATS = [
    ("454", "国产传媒"), ("455", "探花交友"), ("456", "网曝黑料"),
    ("457", "绿帽出轨"), ("458", "国产乱伦"), ("460", "主播自拍"),
    ("461", "户外露出"), ("490", "福利姬"), ("462", "中文字幕"),
    ("463", "无码破解"), ("464", "熟女人妻"), ("465", "巨乳美乳"),
    ("468", "强奸乱伦"), ("469", "SM调教"),  # 2027-01-02 巡检删除未成年编码分类 466
    ("489", "VR视角"), ("459", "剧情演绎"), ("467", "制服诱惑"),
    ("483", "欧美视频"), ("484", "成人动漫"), ("485", "三级伦理"),
    ("486", "AI换脸"), ("487", "AV解说"), ("488", "女同性恋"),
]
ALL_IDS = ",".join([c[0] for c in CATS])

async def _get(url):
    try:
        res = await OmniBox.request(url, {"method": "GET", "headers": {
            "User-Agent": UA, "Referer": SITE + "/",
            "Accept": "application/json, text/html, */*"
        }, "timeout": 15})
        return res.get("body") or ""
    except Exception:
        return ""

def _abs(url):
    if not url:
        return ""
    if url.startswith("http"):
        return url
    if url.startswith("//"):
        return "https:" + url
    return urllib.parse.urljoin(SITE, url)

def _item(it):
    vid = it.get("url") or ""
    title = (it.get("title") or "").strip()
    if not vid or not title:
        return None
    pic = _abs(it.get("cover_image_url") or "")
    remarks = it.get("category") or ""
    tags = it.get("tags") or []
    if tags:
        remarks = ",".join(tags[:3])
    return {"vod_id": vid, "vod_name": title, "vod_pic": pic, "vod_remarks": remarks}

def _parse_list(data):
    out, seen = [], set()
    for it in data.get("data") or []:
        v = _item(it)
        if not v or v["vod_id"] in seen:
            continue
        seen.add(v["vod_id"])
        out.append(v)
    pg = data.get("pagination") or {}
    total = int(pg.get("totalHits") or 0)
    pagecount = (total + LIMIT - 1) // LIMIT if total > 0 else 1
    return out, pagecount, total

async def home(params, context):
    classes = [{"type_id": cid, "type_name": name} for cid, name in CATS]
    try:
        url = API + "?" + urllib.parse.urlencode({"id": ALL_IDS, "field": "category_id", "sort": "latest", "page": 1})
        txt = await _get(url)
        data = json.loads(txt) if txt else {}
        items, _, _ = _parse_list(data)
        return {"class": classes, "list": items[:30], "filters": {}}
    except Exception as e:
        await OmniBox.log("error", f"[home] {e}")
        return {"class": classes, "list": [], "filters": {}}

async def category(params, context):
    try:
        p = params or {}
        tid = str(p.get("categoryId") or p.get("type_id") or "454")
        page = int(p.get("page") or 1)
        sort = "latest"
        url = API + "?" + urllib.parse.urlencode({"id": tid, "field": "category_id", "sort": sort, "page": page})
        txt = await _get(url)
        data = json.loads(txt) if txt else {}
        items, pagecount, total = _parse_list(data)
        return {"list": items, "page": page, "pagecount": pagecount, "total": total}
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
        url = SEARCH_API + "?" + urllib.parse.urlencode({"q": key, "type": "video", "page": page})
        txt = await _get(url)
        data = json.loads(txt) if txt else {}
        items, pagecount, total = _parse_list(data)
        return {"list": items, "page": page, "pagecount": pagecount, "total": total}
    except Exception as e:
        await OmniBox.log("error", f"[search] {e}")
        return {"list": [], "page": 1, "pagecount": 0, "total": 0}

async def detail(params, context):
    try:
        p = params or {}
        vid = str(p.get("videoId") or p.get("id") or "").strip()
        if not vid:
            return {"list": []}
        url = _abs(vid)
        html = await _get(url)
        title = re.search(r"<h1[^>]*>([^<]+)</h1>", html or "")
        title = title.group(1).strip() if title else vid
        pic = re.search(r'og:image"\s+content="([^"]+)"', html or "")
        pic = _abs(pic.group(1)) if pic else ""
        m3u8 = re.search(r'data-m3u8="([^"]+)"', html or "")
        m3u8 = m3u8.group(1) if m3u8 else ""
        eps = [{"name": "正片", "playId": m3u8 or url}]
        return {"list": [{"vod_id": vid, "vod_name": title, "vod_pic": pic,
                          "vod_play_sources": [{"name": "超清正片", "episodes": eps}]}]}
    except Exception as e:
        await OmniBox.log("error", f"[detail] {e}")
        return {"list": []}

async def play(params, context):
    try:
        p = params or {}
        pid = str(p.get("playId") or "").strip()
        headers = {"User-Agent": UA, "Referer": SITE + "/"}
        if ".m3u8" in pid or ".mp4" in pid:
            return {"urls": [{"name": "播放", "url": pid}], "parse": 0, "header": headers}
        html = await _get(_abs(pid))
        m3u8 = re.search(r'data-m3u8="([^"]+)"', html or "")
        if m3u8:
            return {"urls": [{"name": "播放", "url": m3u8.group(1)}], "parse": 0, "header": headers}
        mp4 = re.search(r'(https?://[^\s"\'<>]+\.mp4[^\s"\'<>]*)', html or "")
        if mp4:
            return {"urls": [{"name": "播放", "url": mp4.group(1)}], "parse": 0, "header": headers}
        return {"urls": [{"name": "播放", "url": pid}], "parse": 1, "header": headers}
    except Exception as e:
        await OmniBox.log("error", f"[play] {e}")
        return {"urls": [], "parse": 0, "header": {}}

if __name__ == "__main__":
    run({"home": home, "category": category, "detail": detail, "search": search, "play": play})
