# -*- coding: utf-8 -*-
# @name 草榴社区
# @version 1.0.7
# @downloadURL https://raw.githubusercontent.com/becauseyour/yingshi/main/18plus/草榴社区.py
# @description 草榴社区（国产传媒/剧情/黑料等），支持视频与图文，直连 m3u8 优先

import re
import json
import html
from urllib.parse import quote, unquote
from spider_runner import OmniBox, run

HOSTS = [
    "https://g3h4i5j6.caoliu28.cc",
    "https://g1h2i3j4.caoliu28.cc",
    "https://www.caoliu28.cc",
    "https://caoliu28.cc",
]
HOST = HOSTS[0]
UA = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
)
HEADERS = {
    "User-Agent": UA,
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Referer": HOST + "/",
}

CLASSES = [
    {"type_id": "1", "type_name": "国产传媒"},
    {"type_id": "2", "type_name": "国产剧情"},
    {"type_id": "58", "type_name": "网曝黑料"},
    {"type_id": "3", "type_name": "特色仓库"},
    {"type_id": "69", "type_name": "精品资源"},
    {"type_id": "78", "type_name": "热播片库"},
    {"type_id": "92", "type_name": "原创资源"},
    {"type_id": "6", "type_name": "偷拍自拍"},
    {"type_id": "7", "type_name": "国产大制作"},
    {"type_id": "8", "type_name": "乱伦毁三观"},
    {"type_id": "9", "type_name": "主播女网红"},
    {"type_id": "10", "type_name": "黑料网曝"},
    {"type_id": "11", "type_name": "会所技师"},
    {"type_id": "12", "type_name": "制服诱惑"},
    {"type_id": "20", "type_name": "淫乱学生妹"},
    {"type_id": "5", "type_name": "激情图区"},
    {"type_id": "38", "type_name": "情色小说"},
]

ARTICLE_IDS = {
    "5", "38", "25", "26", "27", "28", "29", "30", "31", "32",
    "33", "34", "35", "36", "37", "39", "40", "41",
}

_validator_cookie = ""


async def _get(url, timeout=18):
    global HOST
    path = url
    bases = [HOST] + [h for h in HOSTS if h != HOST]
    if url.startswith("http"):
        bases = [""]
        path = url
    for base in bases:
        try:
            full = path if path.startswith("http") else base.rstrip("/") + ("" if path.startswith("/") else "/") + path
            headers = dict(HEADERS)
            headers["Referer"] = (base or HOST) + "/"
            if _validator_cookie:
                headers["Cookie"] = _validator_cookie
            res = await OmniBox.request(
                full, {"method": "GET", "headers": headers, "timeout": timeout}
            )
            body = res.get("body") if isinstance(res, dict) else ""
            if isinstance(body, bytes):
                body = body.decode("utf-8", errors="ignore")
            body = str(body or "")
            status = int((res.get("statusCode") if isinstance(res, dict) else 0) or 0)
            # JS validator 挑战页：页面直接给出 cookie，带上同 IP 重请求即可过盾
            vm = re.search(r'document\.cookie\s*=\s*"([^";]+)', body)
            if vm and "ge_js_validator" in vm.group(1):
                globals()["_validator_cookie"] = vm.group(1)
                headers["Cookie"] = _validator_cookie
                res = await OmniBox.request(
                    full, {"method": "GET", "headers": headers, "timeout": timeout}
                )
                body = res.get("body") if isinstance(res, dict) else ""
                if isinstance(body, bytes):
                    body = body.decode("utf-8", errors="ignore")
                body = str(body or "")
                status = int((res.get("statusCode") if isinstance(res, dict) else 0) or 0)
                if "ge_js_validator" in body and len(body) < 1000:
                    await OmniBox.log("error", "[caoliu] validator still challenged @ %s" % full)
            if status and status >= 400:
                continue
            if "voddetail" in body or "preview-item" in body or "artdetail" in body or len(body) > 3000:
                if base and base != HOST:
                    HOST = base
                    HEADERS["Referer"] = HOST + "/"
                return body
        except Exception as e:
            await OmniBox.log("warn", "[request] %s %s" % (base or url, e))
            continue
    return ""

def _parse_list(text, is_article=False):
    items = []
    if not text:
        return items
    seen = set()
    if not is_article:
        pattern = re.compile(
            r'<dt class="preview-item">\s*'
            r'<a[^>]+href="/voddetail/(\d+)\.html"[^>]*>.*?'
            r'data-original="([^"]*)"[^>]*>.*?'
            r'</dt>\s*<dd>.*?<h3>(.*?)</h3>',
            re.S,
        )
        for m in pattern.finditer(text):
            vid, pic, title = m.groups()
            if vid in seen:
                continue
            seen.add(vid)
            title = html.unescape(title).strip()
            if pic and any(x in pic for x in ["loading", "blank", "logo", "icon", "load.png"]):
                pic = ""
            items.append({"vod_id": vid, "vod_name": title, "vod_pic": pic, "vod_remarks": ""})
    if is_article and not items:
        pattern_art = re.compile(
            r'<li><a[^>]+href="/artdetail-(\d+)\.html"[^>]*>.*?<h3>(.*?)</h3>.*?</a></li>',
            re.S,
        )
        for m in pattern_art.finditer(text):
            vid, title = m.groups()
            if vid in seen:
                continue
            seen.add(vid)
            items.append({"vod_id": "art_" + vid, "vod_name": html.unescape(title).strip(), "vod_pic": "", "vod_remarks": ""})
    if not items:
        detail_prefix = "artdetail" if is_article else "voddetail"
        pattern3 = re.compile(
            r'<a[^>]+href="/' + detail_prefix + r'/(\d+)\.html"[^>]*(?:title="([^"]*)")?[^>]*>'
            r'.*?<img[^>]*?(?:data-original|src|data-src)="([^"]*)"[^>]*>.*?</a>',
            re.S,
        )
        for m in pattern3.finditer(text):
            vid, title, pic = m.groups()
            if vid in seen:
                continue
            seen.add(vid)
            if not title:
                title = "未知标题" + vid
            items.append({
                "vod_id": ("art_" + vid) if is_article else vid,
                "vod_name": html.unescape(title).strip(),
                "vod_pic": pic if pic and "loading" not in pic else "",
                "vod_remarks": "",
            })
    if not items:
        detail_prefix = "artdetail" if is_article else "voddetail"
        for m in re.finditer(r'href="/' + detail_prefix + r'/(\d+)\.html"', text or ""):
            vid = m.group(1)
            if vid in seen:
                continue
            seen.add(vid)
            items.append({
                "vod_id": ("art_" + vid) if is_article else vid,
                "vod_name": "video-" + vid,
                "vod_pic": "",
                "vod_remarks": "",
            })
    return items

def extract_play_url(text):
    if not text:
        return ""
    import base64
    for var_name in ["player_aaaa", "player", "mac_player", "player_data", "cms_player"]:
        m = re.search(r"var\s+" + var_name + r"\s*=\s*", text)
        if not m:
            continue
        try:
            player, _ = json.JSONDecoder().raw_decode(text[m.end():])
        except Exception:
            continue
        if not isinstance(player, dict):
            continue
        raw = str(player.get("url") or "").strip()
        if not raw:
            continue
        enc = str(player.get("encrypt") or "")
        decoded = raw
        try:
            if enc == "2":
                decoded = unquote(base64.b64decode(raw).decode("utf-8", "ignore"))
            elif enc == "1":
                decoded = unquote(raw)
            elif re.match(r"^[A-Za-z0-9+/=]{20,}$", raw):
                cand = base64.b64decode(raw).decode("utf-8", "ignore")
                if cand.startswith("http"):
                    decoded = unquote(cand)
            elif "%" in raw:
                decoded = unquote(raw)
        except Exception:
            pass
        decoded = decoded.replace("\\/", "/")
        if decoded.startswith("http"):
            return decoded
    m = re.search(r'<(?:video|source)[^>]+src=["\'](https?://[^"\'<>]+)["\']', text, re.I)
    if m:
        return html.unescape(m.group(1))
    m = re.search(r'["\'](https?://[^\s"<>]+?\.(?:m3u8|mp4|flv)(?:\?[^"\'<>]*)?)["\']', text)
    if m:
        return m.group(1)
    return ""

async def home(params, context):
    try:
        list_items = []
        for c in CLASSES[:4]:
            text = await _get("/vodtype/%s.html" % c["type_id"])
            items = _parse_list(text, is_article=False)[:10] if text else []
            for it in items:
                it["vod_remarks"] = "[%s] %s" % (c["type_name"], it.get("vod_remarks") or "")
            list_items.extend(items)
            if len(list_items) >= 30:
                break
        await OmniBox.log("info", "[home] got %d items from %s" % (len(list_items), HOST))
        return {"class": CLASSES, "list": list_items, "filters": {}}
    except Exception as e:
        await OmniBox.log("error", "[home] %s" % e)
        return {"class": CLASSES, "list": [], "filters": {}}

async def category(params, context):
    p = params or {}
    tid = str(p.get("categoryId") or p.get("tid") or "").strip()
    page = 1
    try:
        page = max(1, int(p.get("page") or 1))
    except Exception:
        page = 1
    if not tid:
        return {"list": [], "page": 1, "pagecount": 0, "limit": 0, "total": 0}
    is_article = tid in ARTICLE_IDS
    if is_article:
        url = ("/arttype/%s-%s.html" % (tid, page) if page > 1 else "/arttype/%s.html" % tid)
    else:
        url = ("/vodtype/%s-%s.html" % (tid, page) if page > 1 else "/vodtype/%s.html" % tid)
    text = await _get(url)
    items = _parse_list(text, is_article=is_article) if text else []
    pagecount = page + 1 if items else page
    return {"list": items, "page": page, "pagecount": pagecount, "limit": len(items), "total": len(items)}

async def detail(params, context):
    p = params or {}
    vid = str(p.get("videoId") or p.get("id") or "").strip()
    if not vid:
        return {"list": []}
    if vid.startswith("art_"):
        real = vid[4:]
        url = "%s/artdetail-%s.html" % (HOST, real)
        text = await _get(url)
        title = ""
        m = re.search(r"<h1[^>]*>(.*?)</h1>", text or "", re.S)
        if m:
            title = html.unescape(re.sub(r"<[^>]+>", "", m.group(1))).strip()
        return {"list": [{"vod_id": vid, "vod_name": title or vid, "vod_pic": "", "vod_content": "", "vod_play_sources": [{"name": "图文", "episodes": [{"name": "查看", "playId": url}]}]}]}
    url = "%s/voddetail/%s.html" % (HOST, vid)
    text = await _get(url)
    title = ""
    m = re.search(r"<h1[^>]*>(.*?)</h1>", text or "", re.S)
    if m:
        title = html.unescape(re.sub(r"<[^>]+>", "", m.group(1))).strip()
    pic = ""
    m = re.search(r'data-original="([^"]+)"', text or "")
    if m:
        pic = m.group(1)
    play = extract_play_url(text)
    if play:
        sources = [{"name": "小七专线", "episodes": [{"name": "播放", "playId": play}]}]
    else:
        # MacCMS 播放页在 /vodplay/{id}-{sid}-{nid}.html，详情页只有播放按钮
        links = []
        for lm in re.finditer(r'href="(/vodplay/%s-(\d+)-(\d+)\.html)"' % re.escape(vid), text or ""):
            if lm.group(1) not in links:
                links.append(lm.group(1))
        if links:
            by_sid = {}
            for lk in links:
                sid = lk.split("-")[1]
                by_sid.setdefault(sid, []).append({"name": "第%s集" % lk.rsplit("-", 1)[1].replace(".html", ""), "playId": HOST + lk})
            sources = [{"name": "小七专线%s" % ("" if len(by_sid) == 1 else sid), "episodes": eps}
                       for sid, eps in sorted(by_sid.items())]
        else:
            # 详情页没解析到播放按钮时按 MacCMS 惯例构造首集播放页
            sources = [{"name": "小七专线", "episodes": [{"name": "播放", "playId": "%s/vodplay/%s-1-1.html" % (HOST, vid)}]}]
    return {"list": [{"vod_id": vid, "vod_name": title or vid, "vod_pic": pic, "vod_play_sources": sources}]}

async def play(params, context):
    p = params or {}
    play_id = str(p.get("playId") or p.get("url") or p.get("id") or "").strip()
    headers = {"User-Agent": UA, "Referer": HOST + "/"}
    if not play_id:
        return {"urls": [], "parse": 0, "header": headers}
    if play_id.startswith("http") and re.search(r"\.(m3u8|mp4|flv)", play_id, re.I):
        return {"urls": [{"name": "播放", "url": play_id}], "parse": 0, "header": headers}
    url = play_id if play_id.startswith("http") else HOST + ("" if play_id.startswith("/") else "/") + play_id
    text = await _get(url)
    real = extract_play_url(text)
    if real:
        await OmniBox.log("info", "[caoliu] play direct host=%s" % re.sub(r"^https?://([^/]+).*$", r"\1", real))
        return {"urls": [{"name": "播放", "url": real}], "parse": 0, "header": headers}
    await OmniBox.log("warn", "[caoliu] play no-direct parse=1 len=%d url=%s" % (len(text or ""), url))
    return {"urls": [{"name": "播放", "url": url}], "parse": 1, "header": headers}

async def search(params, context):
    p = params or {}
    key = (p.get("keyword") or p.get("wd") or "").strip()
    page = int(p.get("page") or 1)
    if not key:
        return {"list": [], "page": 1, "pagecount": 0, "total": 0}
    if page <= 1:
        url = "/vodsearch/-------------.html?wd=%s" % quote(key)
    else:
        url = "/vodsearch/%s----------%s---.html" % (quote(key), page)
    text = await _get(url)
    items = _parse_list(text, is_article=False) if text else []
    return {"list": items, "page": page, "pagecount": page + (1 if items else 0), "total": len(items)}

if __name__ == "__main__":
    run({"home": home, "category": category, "detail": detail, "search": search, "play": play})
