# -*- coding: utf-8 -*-
# @name 吃瓜网
# @version 1.0.1
# @downloadURL https://raw.githubusercontent.com/becauseyour/yingshi/main/18plus/吃瓜网.py
# @description 吃瓜网（OmniBox）：黑料吃瓜，dplayer/m3u8 直链

import json
import re
from urllib.parse import quote

from spider_runner import OmniBox, run

HOST = "https://cgw666.com"
UA = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/128.0.0.0 Safari/537.36"
)
CLASSES = [
    {"type_id": "jrxw1", "type_name": "今日吃瓜"},
    {"type_id": "mrcg", "type_name": "吃瓜排行榜"},
    {"type_id": "rsbl", "type_name": "热搜吃瓜"},
    {"type_id": "ztds", "type_name": "每日大赛"},
    {"type_id": "dycg", "type_name": "网红黑料"},
    {"type_id": "xyzt", "type_name": "反差校花"},
    {"type_id": "lljj", "type_name": "海角乱伦"},
    {"type_id": "bkrg", "type_name": "必看大瓜"},
    {"type_id": "meiritoupai", "type_name": "激情偷拍"},
    {"type_id": "guochanwanghuang", "type_name": "网黄达人"},
    {"type_id": "djbl", "type_name": "独家爆料"},
    {"type_id": "lpzq", "type_name": "AI剧场"},
    {"type_id": "tanhuazhuanchang", "type_name": "探花视频"},
    {"type_id": "chiyuan", "type_name": "动漫乐园"},
    {"type_id": "lqds", "type_name": "猎奇吃瓜"},
]

AD_KW = ("重金求稿", "变现", "高价收购", "商务合作", "吃瓜导航", "我要投稿", "关于我们", "求瓜")


async def _req(path):
    url = path if path.startswith("http") else (HOST + path)
    headers = {
        "User-Agent": UA,
        "Referer": HOST + "/",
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


def _clean(text):
    if not text:
        return ""
    text = re.sub(r"<[^>]+>", "", str(text))
    text = text.replace("&amp;", "&").replace("&quot;", '"').replace("&#39;", "'")
    text = re.sub(r"\s*(?:热搜\s*HOT|HOT|置顶|独家|NEW|吃瓜\s*HOT|爆料\s*HOT)\s*$", "", text, flags=re.I)
    return text.strip()


def _is_ad(text):
    t = str(text or "")
    return any(k in t for k in AD_KW)


def _cards(html):
    out, seen = [], set()
    if not html:
        return out
    clean = re.sub(r"<div[^>]+class=[\"'][^\"']*xqbj-recommand[^\"']*[\"'][\s\S]*?</div>\s*</div>\s*</div>", "", html, flags=re.I)
    clean = re.sub(r"<aside[\s\S]*?</aside>", "", clean, flags=re.I)
    blocks = re.findall(r"<div[^>]+class=[\"'][^\"']*post-card[^\"']*[\"'][^>]*>[\s\S]*?</div>\s*</div>", clean, flags=re.I)
    if not blocks:
        blocks = [m.group(0) for m in re.finditer(
            r"<a[^>]+href=[\"'](?:https?://[^/]+)?/archives/(\d+)/?[\"'][^>]*>([\s\S]*?)</a>", clean, re.I
        )]
    for inner in blocks:
        if "xqbj-recommand" in inner or "swiper-slide" in inner:
            continue
        idm = re.search(r'id=["\']post-card-(\d+)["\']', inner, re.I) or re.search(r"/archives/(\d+)/", inner)
        if not idm:
            continue
        aid = idm.group(1)
        if aid in seen or aid == "139553":
            continue
        tm = re.search(r"<h[234][^>]*>([\s\S]*?)</h[234]>", inner, re.I)
        title = _clean(tm.group(1)) if tm else ""
        if not title:
            title = _clean(re.sub(r"<[^>]+>", " ", inner)[:60])
        if not title or _is_ad(title):
            continue
        seen.add(aid)
        pic = ""
        for pat in [
            r"loadBannerDirect\(['\"]([^'\"]+)['\"]",
            r"loadImage\(['\"]([^'\"]+)['\"]",
            r"data-src=[\"']([^\"']+)[\"']",
            r"(?:data-banner|data-bg|data-original)=[\"']([^\"']+)[\"']",
            r"src=[\"'](https?://[^\"']+\.(?:jpg|jpeg|png|webp)[^\"']*)[\"']",
        ]:
            pm = re.search(pat, inner, re.I)
            if pm:
                cand = pm.group(1).strip()
                if cand and ".svg" not in cand and "logo" not in cand and "avatar" not in cand:
                    pic = cand
                    break
        if pic.startswith("//"):
            pic = "https:" + pic
        out.append({"vod_id": aid, "vod_name": title, "vod_pic": pic, "vod_remarks": ""})
    return out


def _episodes(html):
    eps, seen = [], set()
    if not html:
        return eps

    def push(url):
        url = str(url or "").replace("\\/", "/").strip()
        url = re.sub(r"\\u0068ttps?", "http", url)
        if url.startswith("//"):
            url = "https:" + url
        if not url or url in seen or "logo" in url:
            return
        seen.add(url)
        seq = len(eps) + 1
        eps.append(("片段 %02d" % seq, url))

    for m in re.finditer(r"data-config=([\"'])([\s\S]*?)\1", html, re.I):
        raw = m.group(2).replace("&quot;", '"').replace("&amp;", "&")
        v_url = ""
        try:
            cfg = json.loads(raw)
            if isinstance(cfg, dict):
                video = cfg.get("video")
                if isinstance(video, dict) and video.get("url"):
                    v_url = video["url"]
        except Exception:
            um = re.search(r"[\"']url[\"']\s*:\s*[\"']([^\"']+)[\"']", raw, re.I)
            if um:
                v_url = um.group(1)
        push(v_url)
    if not eps:
        for m in re.finditer(r"[\"'](https?:[\\/]+[^\"'\s]+\.(?:m3u8|mp4)[^\"'\s]*)[\"']", html, re.I):
            push(m.group(1))
    return eps


async def home(params, context):
    body = await _req("/")
    items = _cards(body)[:24]
    return {"class": CLASSES, "list": items, "filters": {}}


async def category(params, context):
    p = params or {}
    tid = str(p.get("categoryId") or p.get("tid") or p.get("type_id") or "").strip()
    try:
        page = max(1, int(p.get("page") or 1))
    except Exception:
        page = 1
    if not tid:
        path = "/" if page <= 1 else "/page/%d/" % page
    else:
        path = "/category/%s/" % tid if page <= 1 else "/category/%s/%d/" % (tid, page)
    body = await _req(path)
    items = _cards(body)
    return {
        "list": items,
        "page": page,
        "pagecount": page + (1 if len(items) >= 10 else 0),
        "total": len(items),
    }


async def search(params, context):
    p = params or {}
    key = str(p.get("keyword") or p.get("wd") or p.get("key") or "").strip()
    try:
        page = max(1, int(p.get("page") or 1))
    except Exception:
        page = 1
    if not key or _is_ad(key):
        return {"list": [], "page": 1, "pagecount": 0, "total": 0}
    enc = quote(key)
    path = "/search/%s/" % enc if page <= 1 else "/search/%s/%d/" % (enc, page)
    body = await _req(path)
    items = _cards(body)
    return {"list": items, "page": page, "pagecount": 1, "total": len(items)}


async def detail(params, context):
    p = params or {}
    vid = str(p.get("videoId") or p.get("id") or p.get("vod_id") or "").strip()
    if not vid:
        return {"list": []}
    body = await _req("/archives/%s/" % vid)
    if not body:
        return {"list": []}
    title = ""
    tm = re.search(r"<h1[^>]*>([\s\S]*?)</h1>", body, re.I)
    if tm:
        title = _clean(tm.group(1))
    if not title or title == "页面没有找到":
        return {"list": []}
    pic = ""
    for pat in [
        r"loadBannerDirect\(['\"]([^'\"]+)['\"]",
        r"loadImage\(['\"]([^'\"]+)['\"]",
        r'<meta[^>]+property=["\']og:image["\'][^>]+content=["\']([^"\']+)["\']',
    ]:
        pm = re.search(pat, body, re.I)
        if pm:
            pic = pm.group(1).strip()
            break
    eps = _episodes(body)
    episodes = []
    for name, url in eps:
        episodes.append({"name": name, "playId": url})
    if not episodes:
        episodes.append({"name": "网页", "playId": "%s/archives/%s/" % (HOST, vid)})
    return {
        "list": [{
            "vod_id": vid,
            "vod_name": title,
            "vod_pic": pic,
            "vod_remarks": "",
            "vod_play_sources": [{"name": "小七专线", "episodes": episodes}],
        }]
    }


async def play(params, context):
    p = params or {}
    pid = str(p.get("playId") or p.get("id") or p.get("url") or "").strip()
    flag = str(p.get("flag") or p.get("source") or "小七专线")
    headers = {"User-Agent": UA, "Referer": HOST + "/", "Origin": HOST}
    if pid.startswith("http") and re.search(r"\.(m3u8|mp4)(\?|$)", pid, re.I):
        return {"urls": [{"name": "播放", "url": pid}], "flag": flag, "parse": 0, "header": headers}
    if pid.startswith("http"):
        return {"urls": [{"name": "播放", "url": pid}], "flag": flag, "parse": 1, "header": headers}
    return {"urls": [], "flag": flag, "parse": 0, "header": headers}


if __name__ == "__main__":
    run({"home": home, "category": category, "detail": detail, "search": search, "play": play})
