# -*- coding: utf-8 -*-
# @name 色猫视频
# @version 1.0.0
# @downloadURL https://raw.githubusercontent.com/becauseyour/yingshi/main/18plus/色猫视频.py
# @description 色猫视频（OmniBox）：苹果CMS网页解析，player_aaaa m3u8 直链

import re
import json
from html import unescape
from urllib.parse import quote

from spider_runner import OmniBox, run

HOST = "https://www.semao473.xyz"
UA = (
    "Mozilla/5.0 (Linux; Android 13; Pixel 7) "
    "AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/120.0.0.0 Mobile Safari/537.36"
)
PAGE_SIZE = 12

CLASSES = [
    {"type_id": "0", "type_name": "全部"},
    {"type_id": "96", "type_name": "国产精品"},
    {"type_id": "97", "type_name": "网曝黑料"},
    {"type_id": "103", "type_name": "真实乱伦"},
    {"type_id": "135", "type_name": "直播裸聊"},
    {"type_id": "106", "type_name": "国产传媒"},
    {"type_id": "132", "type_name": "糖心vlog"},
    {"type_id": "123", "type_name": "国产自拍"},
    {"type_id": "114", "type_name": "日韩中字"},
    {"type_id": "113", "type_name": "日韩无码"},
    {"type_id": "121", "type_name": "欧美视频"},
]


async def _get(path, referer=None):
    url = path if path.startswith("http") else (HOST + path)
    headers = {
        "User-Agent": UA,
        "Referer": referer or (HOST + "/"),
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
        "Accept-Language": "zh-CN,zh;q=0.9",
    }
    try:
        res = await OmniBox.request(url, {"method": "GET", "headers": headers, "timeout": 15})
        body = res.get("body") or ""
        if isinstance(body, bytes):
            body = body.decode("utf-8", "ignore")
        status = int(res.get("statusCode") or 0)
        if status and status >= 400:
            return ""
        return str(body)
    except Exception:
        return ""


def _clean(s):
    if not s:
        return ""
    s = re.sub(r"<[^>]+>", "", s)
    s = unescape(s)
    return re.sub(r"\s+", " ", s).strip()


def _parse_list(html):
    out, seen = [], set()
    if not html:
        return out
    blocks = re.findall(
        r'<li[^>]*class="[^"]*content-item[^"]*"[^>]*>(.*?)</li>',
        html, re.S,
    )
    for b in blocks:
        m = re.search(r'/index\.php/vod/detail/id/(\d+)\.html', b)
        if not m:
            continue
        vid = m.group(1)
        if vid in seen:
            continue
        pic = ""
        mp = re.search(r'(?:data-src|data-original|src)="([^"]+\.(?:jpg|jpeg|png|webp)[^"]*)"', b)
        if mp:
            pic = unescape(mp.group(1)).strip()
            if pic.startswith("//"):
                pic = "https:" + pic
            elif pic.startswith("/"):
                pic = HOST + pic
        name = ""
        mn = re.search(r'<h5[^>]*>(.*?)</h5>', b, re.S)
        if mn:
            name = _clean(mn.group(1))
        if not name:
            mt = re.search(r'title="([^"]+)"', b)
            if mt:
                name = _clean(mt.group(1))
        if not name:
            name = "视频 " + vid
        note = ""
        mnot = re.search(r'<span[^>]*class="[^"]*note[^"]*"[^>]*>(.*?)</span>', b, re.S)
        if mnot:
            note = _clean(mnot.group(1))
        seen.add(vid)
        out.append({
            "vod_id": vid,
            "vod_name": name[:80],
            "vod_pic": pic,
            "vod_remarks": note[:40],
        })
    return out


async def home(params, context):
    html = await _get("/")
    items = _parse_list(html)[:24]
    await OmniBox.log("info", "[home] cards=%s" % len(items))
    return {"class": CLASSES, "list": items, "filters": {}}


async def category(params, context):
    p = params or {}
    tid = str(p.get("categoryId") or p.get("tid") or p.get("type_id") or "96").strip()
    try:
        page = max(1, int(p.get("page") or 1))
    except Exception:
        page = 1
    url = "/index.php/vod/type/id/%s/page/%d.html" % (tid, page)
    html = await _get(url)
    items = _parse_list(html)
    if not items and page == 1:
        html = await _get("/index.php/vod/type/id/%s.html" % tid)
        items = _parse_list(html)
    pagecount = page + (1 if len(items) >= PAGE_SIZE else 0)
    return {"list": items, "page": page, "pagecount": pagecount, "total": len(items)}


async def search(params, context):
    p = params or {}
    key = str(p.get("keyword") or p.get("wd") or p.get("key") or "").strip()
    try:
        page = max(1, int(p.get("page") or 1))
    except Exception:
        page = 1
    if not key:
        return {"list": [], "page": page, "pagecount": 1, "total": 0}
    if page <= 1:
        path = "/index.php/vod/search/wd/%s.html" % quote(key)
    else:
        path = "/index.php/vod/search/page/%d/wd/%s.html" % (page, quote(key))
    html = await _get(path)
    items = _parse_list(html)
    return {"list": items, "page": page, "pagecount": page + (1 if len(items) >= PAGE_SIZE else 0), "total": len(items)}


async def detail(params, context):
    p = params or {}
    vid = str(p.get("videoId") or p.get("id") or p.get("vod_id") or "").strip()
    m = re.search(r"(\d+)", vid)
    if not m:
        return {"list": []}
    vid = m.group(1)
    html = await _get("/index.php/vod/detail/id/%s.html" % vid)
    if not html:
        return {"list": []}
    name = ""
    tm = re.search(r'<h[1-5][^>]*>(.*?)</h[1-5]>', html, re.S)
    if tm:
        name = _clean(tm.group(1))
    if not name:
        tm = re.search(r"<title>(.*?)</title>", html, re.S)
        if tm:
            name = _clean(tm.group(1)).split("-")[0].strip()
    pic = ""
    mp = re.search(r'data-src="([^"]+\.(?:jpg|jpeg|png|webp)[^"]*)"', html)
    if mp:
        pic = unescape(mp.group(1)).strip()
        if pic.startswith("//"):
            pic = "https:" + pic
        elif pic.startswith("/"):
            pic = HOST + pic
    plays = []
    seen = set()
    for m in re.finditer(r'href="(/index\.php/vod/play/id/\d+/sid/\d+/nid/\d+\.html)"', html):
        u = m.group(1)
        if u not in seen:
            seen.add(u)
            plays.append(u)
    episodes = []
    for i, u in enumerate(plays):
        nm = "正片" if len(plays) == 1 else ("第%d集" % (i + 1))
        episodes.append({"name": nm, "playId": u})
    if not episodes:
        episodes.append({"name": "正片", "playId": "/index.php/vod/play/id/%s/sid/1/nid/1.html" % vid})
    return {
        "list": [{
            "vod_id": vid,
            "vod_name": name or ("视频 " + vid),
            "vod_pic": pic,
            "vod_remarks": "",
            "vod_play_sources": [{"name": "色猫", "episodes": episodes}],
        }]
    }


async def play(params, context):
    p = params or {}
    pid = str(p.get("playId") or p.get("id") or p.get("url") or "").strip()
    headers = {"User-Agent": UA, "Referer": HOST + "/"}
    if not pid:
        return {"urls": [], "parse": 0, "header": headers}
    if pid.startswith("http") and re.search(r"\.(m3u8|mp4)(\?|$)", pid, re.I):
        return {"urls": [{"name": "play", "url": pid}], "parse": 0, "header": headers}
    if not pid.startswith("http"):
        if not pid.startswith("/"):
            pid = "/" + pid
        url = HOST + pid
    else:
        url = pid
    html = await _get(url)
    if not html:
        return {"urls": [], "parse": 0, "header": headers}
    i = html.find("player_aaaa")
    if i < 0:
        return {"urls": [], "parse": 0, "header": headers}
    j = html.find("{", i)
    if j < 0:
        return {"urls": [], "parse": 0, "header": headers}
    try:
        obj, _ = json.JSONDecoder().raw_decode(html[j:])
        u = str(obj.get("url") or "").strip()
        if u.startswith("//"):
            u = "https:" + u
        if u:
            return {"urls": [{"name": "play", "url": u}], "parse": 0, "header": headers}
    except Exception:
        pass
    m = re.search(r'"url"\s*:\s*"([^"]+)"', html[j:j + 2000])
    if m:
        u = m.group(1).replace("\\/", "/")
        if u.startswith("//"):
            u = "https:" + u
        if u:
            return {"urls": [{"name": "play", "url": u}], "parse": 0, "header": headers}
    return {"urls": [], "parse": 0, "header": headers}


if __name__ == "__main__":
    run({"home": home, "category": category, "detail": detail, "search": search, "play": play})
