# -*- coding: utf-8 -*-
# @name 禁果短剧
# @version 1.0.0
# @downloadURL https://raw.githubusercontent.com/becauseyour/yingshi/main/18plus/禁果短剧.py
# @description 禁果短剧（OmniBox 适配版）：源自 FongMi v1.1.0，home/category/detail/search/play handler；不使用新版 SDK 已移除的方法
import gzip
import json
import re
import secrets
import time
import urllib.parse
from urllib.parse import urlsplit

from spider_runner import OmniBox, run

TIMEOUT_MS = 0X1F40
PAGE_SIZE = 24

COUNT_PATTERN = re.compile(
    r"(共\s*\d+\s*(集|首|部|个|条|话|片段)|全\s*\d+\s*(集|部)|解析汇聚)"
)


def format_remarks(brand="小七影视", meta=""):
    clean_meta = str(meta or "").strip()
    clean_meta = re.sub(r"[\r\n\t]+", " ", clean_meta).strip()
    if clean_meta:
        return "%s | %s" % (brand, clean_meta)
    return brand


class _OmniNet:
    """原 FongMi self.net.req 的 OmniBox 等价实现。

    入参 options 沿用原脚本写法（headers/method/data/body/timeout 毫秒等），
    返回 {"code", "content", "headers", "error"}，与原脚本的解码逻辑兼容。
    """

    def __init__(self):
        self._cookies = {}

    async def req(self, url, options=None):
        options = options or {}
        headers = {}
        for k, v in (options.get("headers") or {}).items():
            # 交给宿主处理压缩/连接，避免 body 已解码但头里还写着 gzip
            if str(k).lower() in ("accept-encoding", "connection", "content-length", "host"):
                continue
            headers[k] = v
        if self._cookies and not any(str(k).lower() == "cookie" for k in headers):
            headers["Cookie"] = "; ".join(
                "%s=%s" % (k, v) for k, v in self._cookies.items()
            )
        method = str(options.get("method") or "GET").upper()
        try:
            timeout_ms = int(options.get("timeout") or 0)
        except Exception:
            timeout_ms = 0
        timeout = timeout_ms / 1000.0 if timeout_ms > 100 else (timeout_ms or 12)
        opts = {"method": method, "headers": headers, "timeout": max(8, min(20, timeout))}
        if "body" in options and options.get("body") is not None:
            raw_body = options.get("body")
            if isinstance(raw_body, (list, tuple)):
                raw_body = bytes(raw_body).decode("utf-8", "ignore")
            elif isinstance(raw_body, bytes):
                raw_body = raw_body.decode("utf-8", "ignore")
            opts["body"] = str(raw_body)
        elif options.get("data") is not None:
            data = options.get("data")
            if isinstance(data, dict) and str(options.get("postType") or "").lower() == "json":
                import json as _json

                opts["body"] = _json.dumps(data)
                if not any(str(k).lower() == "content-type" for k in headers):
                    headers["Content-Type"] = "application/json"
            elif isinstance(data, dict):
                from urllib.parse import urlencode

                opts["body"] = urlencode(data)
                if not any(str(k).lower() == "content-type" for k in headers):
                    headers["Content-Type"] = "application/x-www-form-urlencoded"
            elif isinstance(data, bytes):
                opts["body"] = data.decode("utf-8", "ignore")
            else:
                opts["body"] = str(data)
            if method == "GET":
                opts["method"] = "POST"
        try:
            res = await OmniBox.request(url, opts)
        except Exception as e:
            return {"error": str(e), "code": 0, "content": b"", "headers": {}}
        if not isinstance(res, dict):
            return {"error": "bad response", "code": 0, "content": b"", "headers": {}}
        body = res.get("body")
        if body is None:
            body = res.get("content") or ""
        resp_headers = res.get("headers") or {}
        if isinstance(body, str) and isinstance(resp_headers, dict):
            # body 已是文本时去掉 content-encoding，防止原脚本误判 gzip 再解一遍
            resp_headers = {
                k: v for k, v in resp_headers.items() if str(k).lower() != "content-encoding"
            }
        if isinstance(resp_headers, dict):
            for hk, hv in resp_headers.items():
                if str(hk).lower() == "set-cookie":
                    vals = hv if isinstance(hv, (list, tuple)) else [hv]
                    for val in vals:
                        pair = str(val).split(";", 1)[0].strip()
                        if "=" in pair:
                            ck, cv = pair.split("=", 1)
                            self._cookies[ck.strip()] = cv.strip()
        try:
            code = int(res.get("statusCode") or res.get("status") or res.get("code") or 0)
        except Exception:
            code = 0
        return {
            "error": res.get("error") or "",
            "code": code,
            "content": body,
            "headers": resp_headers,
            "url": res.get("url") or url,
        }

    async def json(self, url, options=None):
        import json as _json

        resp = await self.req(url, options)
        content = resp.get("content") or ""
        if isinstance(content, bytes):
            content = content.decode("utf-8", "replace")
        try:
            return _json.loads(content)
        except Exception:
            return {}

    async def getCookie(self, url):
        return "; ".join("%s=%s" % (k, v) for k, v in self._cookies.items())

    async def sleep(self, ms):
        import asyncio

        await asyncio.sleep(max(0, float(ms or 0)) / 1000.0)


class Spider:
    HOST = ("https"+"://jinguoduanju.app")
    UA = ('Mozill'+'a/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1')
    CLASSES = [
        ("latest", "最新上线"), ("heat", "热度排行"), ("landing", "精选推荐"), ("nav_2", "全部短剧"),
        ("nav_7", "原创精品"), ("nav_3", "单体作品"), ("nav_6", "动漫改编"), ("nav_5", "影视改编"),
    ]
    CLASS_FILTERS = [
        {"key": "sort", "name": "排序", "init": "", "value": [
            {"n": "最新", "v": "latest"}, {"n": "最热", "v": "heat"},
        ]},
        {"key": "length", "name": "集数", "init": "", "value": [
            {"n": "全部", "v": ""}, {"n": "多集", "v": "multi"}, {"n": "单集", "v": "single"},
        ]},
        {"key": "tag", "name": "题材标签", "init": "", "value": [
            {"n": "全部", "v": ""}, {"n": "魔改", "v": "魔改"}, {"n": "都市", "v": "都市"},
            {"n": "职场", "v": "职场"}, {"n": "奇幻", "v": "奇幻"}, {"n": "古装", "v": "古装"}, {"n": "动漫", "v": "动漫"},
        ]},
    ]

    def __init__(self):
        self.net = _OmniNet()
        self.siteName = "禁果短剧"
        self.siteUrl = self.HOST
        self.brandName = "小七影视"
        self.brandActor = "小七 TG群: @tvshare23"
        self.brandDirector = "小七影视"
        self.lineName = "小七专线"
        self.token = ""
        self.token_ts = 0
        self.device = ""
        self.landing_cache = None
        self.options = {}

    def init(self, extend=""):
        self.siteUrl = self.HOST
        if isinstance(extend, dict):
            self.options = extend
        elif extend:
            text = str(extend).strip()
            if text.startswith("http"):
                self.options = {"host": text}
            else:
                try:
                    parsed = json.loads(text)
                    self.options = parsed if isinstance(parsed, dict) else {}
                except Exception:
                    self.options = {}
        host = str(self.options.get("host") or "").strip()
        if host.startswith("http"):
            self.siteUrl = host.rstrip("/")
        self.token = ""
        self.token_ts = 0
        self.device = secrets.token_hex(16)
        self.landing_cache = None
        return None

    def isVideoFormat(self, url):
        path = urlsplit(str(url or "")).path.lower()
        return path.endswith((".m3u8", ".mpd", ".mp4", ".mkv", ".flv", ".mp3", ".m4a", ".aac"))

    def manualVideoCheck(self):
        return False

    def destroy(self):
        self.options = {}
        return None

    def _decode(self, raw, headers):
        if isinstance(raw, str):
            raw = raw.encode("utf-8", "ignore")
        raw = raw or b""
        enc = ""
        if isinstance(headers, dict):
            enc = headers.get(("Content-"+"Encoding")) or headers.get(("c"+"ontent-encoding")) or ""
            if isinstance(enc, list):
                enc = enc[0] if enc else ""
        if raw and (str(enc).lower() == "gzip" or raw[:2] == b"\x1f\x8b"):
            try:
                raw = gzip.decompress(raw)
            except Exception:
                pass
        return raw.decode("utf-8", "replace") if raw else ""

    async def _fetch(self, url, method="GET", body=None, token=""):
        headers = {
            ('U'+'ser-Agent'): self.UA,
            "Referer": self.siteUrl + "/",
            "Accept": ('t'+'ext/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8'),
            ("Acc"+"ept-Language"): ('zh-'+'CN,zh;q=0.9,en;q=0.8'),
            ('Accept-E'+'ncoding'): "gzip",
        }
        if token:
            headers[("Authori"+"zation")] = "Bearer " + token
        options = {
            "headers": headers,
            "timeout": TIMEOUT_MS,
            "buffer": 3,
        }
        if method == "POST":
            options["method"] = "POST"
            options["body"] = json.dumps(body or {})
            headers[('Cont'+'ent-Type')] = ("applic"+"ation/json;charset=UTF-8")
        for attempt in range(2):
            try:
                resp = (await self.net.req(url, options))
            except Exception:
                resp = None
            if isinstance(resp, dict) and not resp.get("error"):
                code = int(resp.get("code") or 0)
                return code, self._decode(resp.get("content"), resp.get("headers"))
            if attempt == 0:
                (await self.net.sleep(500))
        return 0, ""

    async def _ensure_token(self):
        now = time.time()
        if self.token and now - self.token_ts < 3_600:
            return self.token
        status, text = (await self._fetch(self.siteUrl + ("/api/v"+"1/auth/device"), method="POST",
                                   body={"deviceId": "h5:" + self.device, ('c'+'hannelCode'): "", ('attribu'+'tionToken'): ""}))
        tok = ""
        if text:
            try:
                d = json.loads(text)
                if isinstance(d, dict) and d.get("token"):
                    tok = str(d["token"]).strip()
            except Exception:
                pass
        if tok:
            self.token = tok
            self.token_ts = now
        return tok

    async def _api_get(self, path, query=None, retry=False):
        tok = (await self._ensure_token())
        parts = []
        if query:
            for k, v in query.items():
                if v is not None and str(v) != "":
                    parts.append(urllib.parse.quote(str(k), safe="") + "=" + urllib.parse.quote(str(v), safe=""))
        url = self.siteUrl + "/api/v1" + path + (("?" + "&".join(parts)) if parts else "")
        status, text = (await self._fetch(url, token=tok))
        if status == 401 and not retry:
            self.token = ""
            self.token_ts = 0
            return (await self._api_get(path, query, retry=True))
        if not text:
            return None
        try:
            return json.loads(text)
        except Exception:
            return None

    def _fix_cover(self, u):
        raw = str(u or "").strip()
        if not raw:
            return ""
        if re.match(r"^https?://", raw, re.I):
            return raw
        if raw.startswith("//"):
            return "https:" + raw
        return self.siteUrl + "/" + raw.lstrip("/")

    def _card(self, it):
        if not isinstance(it, dict):
            return None
        vid = str(it.get("id") or "").strip()
        if not vid:
            return None
        title = str(it.get("title") or vid).strip()
        cover = self._fix_cover(it.get("coverUrl") or it.get("cover"))
        parts = []
        if it.get(("episo"+"deCount")):
            parts.append("全" + str(it.get(('epi'+'sodeCount'))) + "集")
        tags = it.get("tags") if isinstance(it.get("tags"), list) else []
        if tags:
            parts.append(" · ".join(str(t) for t in tags[:2]))
        meta = " · ".join(parts) if parts else "连载中"
        return {
            "vod_id": vid,
            "vod_name": title,
            "vod_pic": cover,
            ("vod_"+"remarks"): format_remarks(self.brandName, meta),
            "style": {"type": "rect", "ratio": 0.56},
        }

    def _card_list(self, arr):
        out = []
        if isinstance(arr, list):
            for it in arr:
                card = self._card(it)
                if card:
                    out.append(card)
        return out

    async def _landing_all(self):
        if self.landing_cache is not None:
            return self.landing_cache
        data = (await self._api_get("/landing"))
        all_items = []
        if isinstance(data, dict):
            if isinstance(data.get("dramas"), list):
                all_items = data["dramas"]
        elif isinstance(data, list):
            all_items = data
        self.landing_cache = all_items
        return all_items

    def _page_num(self, pg):
        try:
            page = int(pg)
        except Exception:
            page = 1
        return page if page >= 1 else 1

    def _empty(self, page):
        return {"list": [], "page": page, ('pa'+'gecount'): 1, "limit": PAGE_SIZE, "total": 0}

    def _page_slice(self, all_items, page):
        total = len(all_items)
        if total == 0:
            return self._empty(page)
        start = (page - 1) * PAGE_SIZE
        items = self._card_list(all_items[start:start + PAGE_SIZE])
        if not items:
            return self._empty(page)
        pagecount = (total + PAGE_SIZE - 1) // PAGE_SIZE
        return {"list": items, "page": page, ('pagecoun'+'t'): pagecount, "limit": PAGE_SIZE, "total": total}

    def homeContent(self, filter):
        classes = [{"type_id": cid, ("type_na"+"me"): name} for cid, name in self.CLASSES]
        result = {"class": classes}
        if filter:
            result["filters"] = dict((cid, self.CLASS_FILTERS) for cid, _ in self.CLASSES)
        return result

    async def homeVideoContent(self):
        return {"list": self._card_list((await self._landing_all())[:PAGE_SIZE])}

    async def categoryContent(self, tid, pg, filter, extend):
        page = self._page_num(pg)
        slug = str(tid or "latest").strip()
        if slug == "landing":
            return self._page_slice((await self._landing_all()), page)
        ext = extend if isinstance(extend, dict) else {}
        q = {"sort": str(ext.get("sort") or ("heat" if slug == "heat" else "latest"))}
        if slug.startswith("nav_"):
            q[('n'+'avigationId')] = slug.split("_")[1]
        if ext.get("length"):
            q["length"] = str(ext["length"])
        data = (await self._api_get("/dramas", q))
        all_items = data if isinstance(data, list) else []
        tag_filter = str(ext.get("tag") or "").strip()
        if tag_filter:
            filtered = []
            for it in all_items:
                tags = it.get("tags") if isinstance(it, dict) and isinstance(it.get("tags"), list) else []
                if tag_filter in [str(t) for t in tags]:
                    filtered.append(it)
            all_items = filtered
        return self._page_slice(all_items, page)

    async def searchContent(self, key, quick, pg="1"):
        page = self._page_num(pg)
        if not str(key or "").strip():
            return self._empty(page)
        data = (await self._api_get("/dramas", {"sort": "latest", "q": str(key)}))
        all_items = data if isinstance(data, list) else []
        return self._page_slice(all_items, page)

    def _brand_block(self):
        rule = ""
        for _ in range(28):
            rule += "━"
        return [
            "小七影视交流群: @tvshare23",
            "当前主站: %s" % self.siteUrl,
            rule
        ]

    def _summary_field(self, value):
        text = re.sub(r"\s+", " ", str(value or "")).strip()
        return text.replace("导演", "导·演")

    def _clean_intro(self, raw):
        kept = []
        for line in str(raw or "").split("\n"):
            text = re.sub(r"\s+", " ", line).strip()
            if not text:
                continue
            if "导演" in text:
                continue
            if COUNT_PATTERN.search(text):
                continue
            kept.append(text)
        body = " ".join(kept).strip()
        if not body:
            return ""
        if "导演" in body or COUNT_PATTERN.search(body):
            return ""
        return body

    def _structured_body(self, title, category, source_name, number, related_names):
        segments = []
        segments.append("标题：" + self._summary_field(title))
        if category:
            segments.append("分类：" + self._summary_field(category))
        segments.append("片源：" + self._summary_field(source_name))
        segments.append("编号：" + self._summary_field(number))
        if related_names:
            names = [self._summary_field(name) for name in related_names[:6]]
            names = [name for name in names if name]
            if names:
                segments.append("相关推荐：" + "、".join(names))
        kept = []
        for seg in segments:
            if COUNT_PATTERN.search(seg):
                continue
            kept.append(seg)
        body = " · ".join(kept)
        if "导演" in body or COUNT_PATTERN.search(body):
            return ""
        return body

    async def _detail(self, video_id):
        vid = str(video_id or "").strip()
        if not vid:
            raise ValueError(('e'+'mpty video id'))
        tok = (await self._ensure_token())
        url = self.siteUrl + ('/ap'+'i/v1/dramas/') + urllib.parse.quote(vid, safe="")
        status, text = (await self._fetch(url, token=tok))
        if status == 401:
            self.token = ""
            self.token_ts = 0
            tok = (await self._ensure_token())
            status, text = (await self._fetch(url, token=tok))
        data = None
        if text:
            try:
                data = json.loads(text)
            except Exception:
                data = None
        if status == 404:
            raise ValueError("未找到该视频")
        if not isinstance(data, dict):
            raise RuntimeError("详情接口异常：HTTP %s" % status)
        drama = data.get("drama") if isinstance(data.get("drama"), dict) else {}
        if not drama:
            raise ValueError("未找到该视频")
        eps = data.get("episodes") if isinstance(data.get("episodes"), list) else []
        title = str(drama.get("title") or vid).strip()
        cover = self._fix_cover(drama.get("coverUrl") or drama.get("cover"))
        tags = [str(t) for t in drama.get("tags")] if isinstance(drama.get("tags"), list) else []
        desc = str(data.get(("d"+"escription")) or drama.get(("de"+"scription")) or "")
        episodes = []
        for i, ep in enumerate(eps):
            if not isinstance(ep, dict):
                continue
            n = str(ep.get("number") or (i + 1)).strip()
            ep_id = str(ep.get("id") or "").strip()
            t_name = str(ep.get("title") or ("第" + n + "集")).strip().replace("$", "").replace("#", "")
            if not t_name:
                t_name = "第" + n + "集"
            val = json.dumps({"dramaId": vid, "epNum": n, "epId": ep_id}, ensure_ascii=False)
            episodes.append(t_name + "$" + val)
        if not episodes:
            raise RuntimeError("详情无选集，接口异常")
        content_lines = self._brand_block()
        body = self._clean_intro(desc)
        if not body:
            body = self._structured_body(title, "、".join(tags[:3]) if tags else "", self.lineName, vid, [])
        if body:
            content_lines.append(body)
        vod = {
            "vod_id": vid,
            "vod_name": title,
            "vod_pic": cover,
            "vod_bg": cover,
            ("vod_back"+"ground"): cover,
            ("v"+"od_banner"): cover,
            ("vod_rema"+"rks"): format_remarks(self.brandName, "全" + str(len(episodes)) + "集"),
            ('vod_acto'+'r'): self.brandActor,
            ("vod_di"+"rector"): self.brandDirector,
            ('v'+'od_content'): "\n".join(content_lines),
            ('vod_pla'+'y_from'): self.lineName,
            ("vod_p"+"lay_url"): "#".join(episodes),
            "style": {"type": "rect", "ratio": 0.56},
        }
        if tags:
            vod[('typ'+'e_name')] = tags[0]
            vod["vod_tag"] = tags[0]
            vod[("vod_"+"class")] = ",".join(tags)
        return {"list": [vod]}

    async def detailContent(self, ids):
        if not ids:
            return {"list": []}
        try:
            responses = [(await self._detail(video_id)) for video_id in ids]
        except Exception as e:
            return {"list": [], "msg": str(e)}
        merged = []
        for response in responses:
            merged.extend(response.get("list", []))
        result = dict(responses[0])
        result["list"] = merged
        return result

    def _play_result(self, url, headers):
        path = urlsplit(str(url or "")).path.lower()
        result = {"parse": 0, "playUrl": "", "url": url, "header": headers}
        if not path.endswith((".m3u8", ".mp4", ".flv", ".ts")):
            result["format"] = "hls"
        return result

    async def playerContent(self, flag, id, vipFlags):
        if not isinstance(vipFlags, list):
            vipFlags = []
        drama_id = ""
        ep_num = "1"
        ep_id = ""
        try:
            data = json.loads(id)
            if isinstance(data, dict):
                drama_id = str(data.get("dramaId") or "").split(":")[0]
                ep_num = str(data.get("epNum") or "1")
                ep_id = str(data.get("epId") or "")
        except Exception:
            pass
        headers = {('Us'+'er-Agent'): self.UA, "Referer": self.siteUrl + "/", "Origin": self.siteUrl}
        if not drama_id:
            return {"parse": 1, "playUrl": "", "url": "", "header": headers}
        if not ep_id:
            data = (await self._api_get("/dramas/" + urllib.parse.quote(drama_id, safe="")))
            eps = data.get("episodes") if isinstance(data, dict) and isinstance(data.get("episodes"), list) else []
            for ep in eps:
                if isinstance(ep, dict) and (str(ep.get("number") or "") == ep_num or str(ep.get("id") or "") == ep_num):
                    ep_id = str(ep.get("id") or "")
                    break
            if not ep_id and eps and isinstance(eps[0], dict):
                ep_id = str(eps[0].get("id") or "")
        video_url = ""
        if ep_id:
            play = (await self._api_get(('/episode'+'s/') + urllib.parse.quote(ep_id, safe="") + "/play"))
            if isinstance(play, dict):
                video_url = str(play.get("videoUrl") or "").strip()
        if not video_url:
            return {"parse": 1, "playUrl": "", "url": "", "header": headers}
        if re.search(r"\.mp4($|\?)", video_url, re.I):
            return self._play_result(video_url, headers)
        return self._play_result(video_url, headers)

    def action(self, action):
        return {"msg": "ok"}

    def liveContent(self, url=""):
        return ""

    def proxy(self, params):
        return [404, ("text/pl"+"ain; charset=utf-8"), ('P'+'roxy not configured')]


# ============================================================
# OmniBox 入口：单例 + handler 包装
# ============================================================
_spider = None


def _get_spider():
    global _spider
    if _spider is None:
        _spider = Spider()
        _spider.init("")
    return _spider


async def _log(level, msg):
    try:
        await OmniBox.log(level, msg)
    except Exception:
        pass


async def _maybe_await(value):
    import inspect

    if inspect.isawaitable(value):
        return await value
    return value


def _page(params):
    try:
        return max(1, int((params or {}).get("page") or 1))
    except Exception:
        return 1


def _filters(params):
    raw = (params or {}).get("filters") or (params or {}).get("extend") or {}
    if isinstance(raw, str):
        try:
            raw = json.loads(raw)
        except Exception:
            raw = {}
    if not isinstance(raw, dict):
        return {}
    out = {}
    for k, v in raw.items():
        if v is None or isinstance(v, (dict, list)):
            continue
        out[str(k)] = str(v)
    return out


def _normalize_page(result, page):
    if not isinstance(result, dict):
        return {"list": [], "page": page, "pagecount": 0, "total": 0}
    items = result.get("list") or []
    result["list"] = items
    result.setdefault("page", page)
    try:
        pagecount = int(result.get("pagecount") or 0)
    except Exception:
        pagecount = 0
    if items and pagecount < page:
        pagecount = page
    result["pagecount"] = pagecount
    if items and not result.get("total"):
        result["total"] = 9999 if pagecount > page else len(items)
    result.setdefault("total", 0)
    return result


async def home(params, context):
    try:
        sp = _get_spider()
        await _log("info", "[jinguo] [home] from=%s" % (context or {}).get("from", "web"))
        result = await _maybe_await(sp.homeContent(True))
        if not isinstance(result, dict):
            result = {"class": []}
        videos = await _maybe_await(sp.homeVideoContent())
        if isinstance(videos, dict) and videos.get("list"):
            result["list"] = videos["list"]
        else:
            result.setdefault("list", [])
        result.setdefault("filters", {})
        return result
    except Exception as e:
        await _log("error", "[jinguo] [home] 失败: %s" % e)
        return {"class": [], "list": [], "filters": {}}


async def category(params, context):
    page = _page(params)
    try:
        sp = _get_spider()
        p = params or {}
        tid = str(p.get("categoryId") or p.get("tid") or p.get("type_id") or "").strip()
        if not tid:
            classes = ((await _maybe_await(sp.homeContent(False))) or {}).get("class") or []
            if classes:
                tid = str(classes[0].get("type_id") or "")
        await _log("info", "[jinguo] [category] categoryId=%s, page=%s" % (tid, page))
        result = await _maybe_await(sp.categoryContent(tid, str(page), True, _filters(p)))
        return _normalize_page(result, page)
    except Exception as e:
        await _log("error", "[jinguo] [category] 失败: %s" % e)
        return {"list": [], "page": page, "pagecount": 0, "total": 0}


async def detail(params, context):
    try:
        sp = _get_spider()
        p = params or {}
        video_id = p.get("videoId") or p.get("id") or p.get("vod_id") or ""
        if isinstance(video_id, (list, tuple)):
            ids = [str(x) for x in video_id if str(x).strip()]
        else:
            ids = [str(video_id)] if str(video_id).strip() else []
        if not ids:
            return {"list": []}
        await _log("info", "[jinguo] [detail] videoId=%s" % ids[0])
        raw = await _maybe_await(sp.detailContent(ids))
        out_list = []
        for item in (raw.get("list") or []) if isinstance(raw, dict) else []:
            if not isinstance(item, dict):
                continue
            item = dict(item)
            play_from = str(item.pop("vod_play_from", "") or "").split("$$$")
            play_url = str(item.pop("vod_play_url", "") or "").split("$$$")
            if not item.get("vod_play_sources"):
                sources = []
                for i, name in enumerate(play_from):
                    url_part = play_url[i] if i < len(play_url) else ""
                    episodes = []
                    if url_part:
                        for j, seg in enumerate(url_part.split("#")):
                            seg = seg.strip()
                            if not seg:
                                continue
                            parts = seg.split("$")
                            if len(parts) >= 2:
                                episodes.append({
                                    "name": parts[0].strip() or ("第%d集" % (j + 1)),
                                    "playId": "$".join(parts[1:]).strip(),
                                })
                            else:
                                episodes.append({"name": "第%d集" % (j + 1), "playId": seg})
                    if episodes:
                        sources.append({
                            "name": (name or ("线路%d" % (i + 1))).strip(),
                            "episodes": episodes,
                        })
                if sources:
                    item["vod_play_sources"] = sources
            out_list.append(item)
        return {"list": out_list}
    except Exception as e:
        await _log("error", "[jinguo] [detail] 失败: %s" % e)
        return {"list": []}


async def search(params, context):
    page = _page(params)
    try:
        sp = _get_spider()
        p = params or {}
        keyword = str(p.get("keyword") or p.get("wd") or p.get("key") or "").strip()
        if not keyword:
            return {"list": [], "page": page, "pagecount": 0, "total": 0}
        await _log("info", "[jinguo] [search] keyword=%s, page=%s" % (keyword, page))
        result = await _maybe_await(sp.searchContent(keyword, False, str(page)))
        return _normalize_page(result, page)
    except Exception as e:
        await _log("error", "[jinguo] [search] 失败: %s" % e)
        return {"list": [], "page": page, "pagecount": 0, "total": 0}


async def play(params, context):
    p = params or {}
    flag = str(p.get("flag") or p.get("source") or "play")
    try:
        sp = _get_spider()
        play_id = str(p.get("playId") or p.get("id") or p.get("url") or "")
        if not play_id:
            raise ValueError("playId 不能为空")
        await _log("info", "[jinguo] [play] playId=%s, flag=%s" % (play_id[:80], flag))
        raw = await _maybe_await(sp.playerContent(flag, play_id, []))
        if not isinstance(raw, dict):
            raw = {}
        url = raw.get("url") or ""
        header = raw.get("header") or {}
        if isinstance(header, str):
            try:
                header = json.loads(header)
            except Exception:
                header = {}
        try:
            parse = int(raw.get("parse") or 0)
        except Exception:
            parse = 0
        urls = []
        if isinstance(url, (list, tuple)):
            # FongMi 偶有 [名称, 地址, 名称, 地址] 形式
            flat = [str(x) for x in url]
            if len(flat) >= 2 and len(flat) % 2 == 0:
                urls = [
                    {"name": flat[i] or "播放", "url": flat[i + 1]}
                    for i in range(0, len(flat), 2) if flat[i + 1]
                ]
            elif flat:
                urls = [{"name": "播放", "url": flat[-1]}]
        elif url:
            urls = [{"name": "播放", "url": str(url)}]
        result = {"urls": urls, "flag": flag, "header": header, "parse": parse}
        if raw.get("format"):
            result["format"] = raw["format"]
        if raw.get("playUrl"):
            result["jx"] = raw["playUrl"]
            result["playUrl"] = raw["playUrl"]
        return result
    except Exception as e:
        await _log("error", "[jinguo] [play] 失败: %s" % e)
        return {"urls": [], "flag": flag, "header": {}, "parse": 0}


if __name__ == "__main__":
    run({"home": home, "category": category, "detail": detail, "search": search, "play": play})
