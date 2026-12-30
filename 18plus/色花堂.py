# -*- coding: utf-8 -*-
# @name 色花堂
# @version 1.0.2
# @downloadURL https://raw.githubusercontent.com/becauseyour/yingshi/main/18plus/%E8%89%B2%E8%8A%B1%E5%A0%82.py
# @description 色花堂/98堂（OmniBox）。多域名池 + SITE_HOST 环境变量覆盖。DC/服务器 IP 常被 CF 拦（Just a moment），家宽可用。空列表时看日志。

import os
import re
from urllib.parse import quote
from spider_runner import OmniBox, run

# 永久域名优先，免翻域名作备。98tang 系会 301 到 dmn12.vip 等。旧 host ifxn.bwa09.com 已失效（验证页）。
HOSTS = [
    "https://sehuatang.net",
    "https://www.sehuatang.net",
    "https://sehuatang.org",
    "https://www.sehuatang.org",
    "https://98tang.com",
    "https://www.98tang.com",
    "https://www.98t.la",
    "https://98tang.net",
    "https://dmn12.vip",
    "https://www.dmn12.vip",
]
UA = "Mozilla/5.0 (iPhone; CPU iPhone OS 16_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/16.0 Mobile/15E148 Safari/604.1"

BOARDS = [
    ("41", "国产自拍"),
    ("109", "中文字幕"),
    ("42", "日韩无码"),
    ("43", "日韩有码"),
    ("44", "欧美风情"),
]


def _hosts():
    env = (os.environ.get("SITE_HOST") or "").strip().rstrip("/")
    if env:
        if not env.startswith("http"):
            env = "https://" + env
        return [env] + [h for h in HOSTS if h != env]
    return list(HOSTS)


async def _get(path, timeout=15):
    """多域名尝试。path 以 / 开头或完整 URL。返回 (body, used_host) 或 ("", "")。"""
    hosts = _hosts()
    last_err = ""
    for base in hosts:
        try:
            if path.startswith("http"):
                url = path
                ref = base + "/"
            else:
                url = base.rstrip("/") + (path if path.startswith("/") else "/" + path)
                ref = base + "/"
            res = await OmniBox.request(url, {
                "method": "GET",
                "headers": {
                    "User-Agent": UA,
                    "Referer": ref,
                    "Accept-Language": "zh-CN,zh;q=0.9",
                    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
                },
                "timeout": timeout,
            })
            body = res.get("body") or ""
            if isinstance(body, bytes):
                body = body.decode("utf-8", errors="ignore")
            body = str(body or "")
            status = int((res.get("statusCode") or 0))
            # CF 挑战 / 验证页直接跳过
            low = body.lower()
            if status in (403, 503) or "just a moment" in low or "cf-browser-verification" in low or "safeid=" in low or "performing security verification" in low:
                last_err = "%s status=%s CF-challenge" % (base, status)
                await OmniBox.log("warn", "[色花堂] %s" % last_err)
                continue
            # 有帖子列表或足够长的页面即认为可用
            if "forum.php" in body or "tid=" in body or "viewthread" in body or "threadlist" in body or len(body) > 8000:
                await OmniBox.log("info", "[色花堂] ok host=%s len=%d" % (base, len(body)))
                return body, base
            last_err = "%s short/empty len=%d" % (base, len(body))
        except Exception as e:
            last_err = "%s %s" % (base, e)
            continue
    await OmniBox.log("warn", "[色花堂] all hosts failed: %s" % last_err)
    return "", ""


def _clean(s):
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", "", s or "")).strip()


def _parse_list(html):
    items, seen = [], set()
    if not html:
        return items
    for m in re.finditer(r'href=["\'][^"\']*tid=(\d+)[^"\']*["\'][^>]*>(.*?)</a>', html, re.I | re.S):
        tid = m.group(1)
        if tid in seen:
            continue
        title = _clean(m.group(2))
        if len(title) < 4 or title.startswith("http"):
            continue
        if any(k in title for k in ("招聘", "邀请码", "公告", "版规", "置顶", "签到")):
            continue
        seen.add(tid)
        items.append({"vod_id": tid, "vod_name": title, "vod_pic": "", "vod_remarks": ""})
    return items


async def home(params, context):
    classes = [{"type_id": fid, "type_name": name} for fid, name in BOARDS]
    try:
        html, host = await _get("/forum.php?mod=forumdisplay&fid=41&mobile=2")
        await OmniBox.log("info", "[home] host=%s items=%d" % (host or "none", len(_parse_list(html))))
        return {"class": classes, "list": _parse_list(html), "filters": {}}
    except Exception as e:
        await OmniBox.log("error", f"[home] {e}")
        return {"class": classes, "list": [], "filters": {}}


async def category(params, context):
    try:
        p = params or {}
        tid = str(p.get("categoryId") or p.get("type_id") or "41")
        page = int(p.get("page") or 1)
        path = f"/forum.php?mod=forumdisplay&fid={tid}&mobile=2"
        if page > 1:
            path += f"&page={page}"
        html, _ = await _get(path)
        items = _parse_list(html)
        return {"list": items, "page": page, "pagecount": page + (1 if len(items) >= 10 else 0), "total": len(items)}
    except Exception as e:
        await OmniBox.log("error", f"[category] {e}")
        return {"list": [], "page": 1, "pagecount": 0, "total": 0}


async def search(params, context):
    try:
        p = params or {}
        keyword = (p.get("keyword") or "").strip()
        if not keyword:
            return {"list": [], "page": 1, "pagecount": 0, "total": 0}
        path = f"/search.php?mod=forum&srchtxt={quote(keyword)}&searchsubmit=yes&mobile=2"
        html, _ = await _get(path)
        return {"list": _parse_list(html), "page": 1, "pagecount": 1, "total": 0}
    except Exception as e:
        await OmniBox.log("error", f"[search] {e}")
        return {"list": [], "page": 1, "pagecount": 0, "total": 0}


async def detail(params, context):
    try:
        p = params or {}
        tid = str(p.get("videoId") or p.get("id") or "").strip()
        if not tid:
            return {"list": []}
        path = f"/forum.php?mod=viewthread&tid={tid}&mobile=2"
        html, host = await _get(path)
        title = ""
        m = re.search(r"<title>([^<]+)</title>", html or "")
        if m:
            title = _clean(m.group(1)).split(" - ")[0]
        play_url = (host or HOSTS[0]).rstrip("/") + path if host else path
        return {
            "list": [{
                "vod_id": tid,
                "vod_name": title or tid,
                "vod_pic": "",
                "vod_remarks": "",
                "vod_play_sources": [{"name": "色花堂", "episodes": [{"name": "播放", "playId": play_url}]}],
            }]
        }
    except Exception as e:
        await OmniBox.log("error", f"[detail] {e}")
        return {"list": []}


async def play(params, context):
    try:
        p = params or {}
        url = str(p.get("playId") or "").strip()
        hosts = _hosts()
        headers = {"User-Agent": UA, "Referer": (hosts[0] if hosts else "") + "/"}
        if not url:
            return {"urls": [], "parse": 0, "header": headers}
        html, _ = await _get(url)
        m = re.search(r'(https?://[^"\'\s]+\.m3u8[^"\'\s]*)', html or "")
        if m:
            return {"urls": [{"name": "播放", "url": m.group(1)}], "parse": 0, "header": headers}
        return {"urls": [{"name": "网页播放", "url": url}], "parse": 1, "header": headers}
    except Exception as e:
        await OmniBox.log("error", f"[play] {e}")
        return {"urls": [], "parse": 0, "header": {}}


if __name__ == "__main__":
    run({"home": home, "category": category, "detail": detail, "search": search, "play": play})
