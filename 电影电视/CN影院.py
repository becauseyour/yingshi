# -*- coding: utf-8 -*-
# @name CN影院
# @version 1.0.0
# @downloadURL https://raw.githubusercontent.com/becauseyour/yingshi/main/电影电视/CN影院.py
# @description CN影院（OmniBox 适配版）：源自 FongMi 爬虫，home/category/detail/search/play handler；不使用新版 SDK 已移除的方法
import re
import json
import gzip
import zlib
import html as html_lib
import urllib.parse

TIMEOUT_MS = 0X1F40
PAGE_SIZE = 10
UA = (
    "Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) "
    "AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1"
)

CATS = [
    ("1", "电影"),
    ("2", "电视剧"),
    ("3", "综艺"),
    ("4", "动漫"),
    ("39", "短剧"),
]

SUBTYPES = {
    "1": [
        ("6", "剧情片"), ("7", "动作片"), ("9", "喜剧片"), ("11", "恐怖片"),
        ("20", "爱情片"), ("21", "科幻片"), ("22", "动画片"), ("23", "战争片"),
    ],
    "2": [
        ("13", "国产剧"), ("14", "欧美剧"), ("15", "日本剧"),
        ("16", "韩国剧"), ("24", "海外剧"),
    ],
    "3": [
        ("25", "大陆综艺"), ("26", "欧美综艺"), ("27", "日韩综艺"),
    ],
    "4": [
        ("28", "国产动漫"), ("29", "日韩动漫"), ("30", "欧美动漫"), ("31", "海外动漫"),
    ],
    "39": [
        ("47", "穿越短剧"), ("44", "神豪短剧"), ("45", "重生短剧"), ("46", "复仇短剧"),
    ],
}

AREAS = ["中国大陆", "香港", "台湾", "美国", "日本", "韩国", "英国", "法国", "泰国", "印度", "加拿大", "德国", "澳大利亚", "其它"]
YEARS = ["2026", "2025", "2024", "2023", "2022", "2021", "2020", "2019", "2018", "2017", "2016", "2015", "2014", "2013", "2012", "2011", "2010"]
LANGS = ["国语", "普通话", "汉语普通话", "粤语", "英语", "日语", "韩语", "其它"]
MOVIE_CLASS = {
    "6": "剧情", "7": "动作", "9": "喜剧", "11": "恐怖",
    "20": "爱情", "21": "科幻", "22": "动画", "23": "战争",
}

from spider_runner import OmniBox, run


class NotFoundError(Exception):
    pass


def clean_text(s):
    t = html_lib.unescape(str(s or ""))
    t = re.sub(r"<[^>]+>", " ", t)
    return re.sub(r"\s+", " ", t).strip()


def is_clean_text(s):
    t = str(s or "")
    return bool(t) and "导演" not in t and "導演" not in t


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
    def __init__(self):
        self.net = _OmniNet()
        self.siteUrl = ("https"+"://www.csxyy.com")
        self.brandActor = "小七影视"
        self.brandDirector = "小七影视"
        self.options = {}

    def init(self, extend=""):
        if isinstance(extend, dict):
            self.options = extend
        elif extend:
            try:
                self.options = json.loads(extend)
            except Exception:
                self.options = {}
        host = str(self.options.get("host") or "").strip().rstrip("/")
        if host.startswith("http://") or host.startswith("https://"):
            self.siteUrl = host
        return None

    def isVideoFormat(self, url):
        low = (url or "").lower()
        return any(k in low for k in (".m3u8", ".mp4", ".flv", ".mkv", ".avi", ".ts", ".mpd"))

    def manualVideoCheck(self):
        return False

    def destroy(self):
        self.options = {}

    def _headers(self, referer=""):
        return {
            ('User-A'+'gent'): UA,
            "Accept": ("text/htm"+"l,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8"),
            ("A"+"ccept-Language"): ('z'+'h-CN,zh;q=0.9,en;q=0.8'),
            ('A'+'ccept-Encoding'): ("gzi"+"p, deflate"),
            "Referer": referer if referer else (self.siteUrl + "/"),
            ('Con'+'nection'): ('keep-ali'+'ve'),
        }

    async def _cn_log(self, msg):
        try:
            await OmniBox.log("error", msg)
        except Exception:
            pass

    async def _fetch(self, target_url, referer=""):
        if target_url.startswith("//"):
            target_url = "https:" + target_url
        elif target_url.startswith("/"):
            target_url = self.siteUrl + target_url
        options = {"headers": self._headers(referer), "timeout": TIMEOUT_MS, "buffer": 3}
        last_err = ""
        for attempt in range(2):
            try:
                resp = (await self.net.req(target_url, options))
            except Exception as e:
                last_err = str(e)
                if attempt == 0:
                    continue
                await self._cn_log("[cn][fetch] url=%s status=-1 len=0 err=%s" % (target_url, last_err))
                return {"code": -1, "text": "", "err": last_err}
            if resp.get("error"):
                last_err = str(resp.get("error"))
                if attempt == 0:
                    continue
                await self._cn_log("[cn][fetch] url=%s status=-1 len=0 err=%s" % (target_url, last_err))
                return {"code": -1, "text": "", "err": last_err}
            code = resp.get("code", 0)
            raw = resp.get("content", b"")
            if isinstance(raw, str):
                raw = raw.encode("utf-8")
            headers_out = resp.get("headers") or {}
            enc = ""
            if isinstance(headers_out, dict):
                enc = headers_out.get(("Content"+"-Encoding"), "") or ""
                if isinstance(enc, list):
                    enc = enc[0] if enc else ""
            if raw.startswith(b"\x1f\x8b") or enc == "gzip":
                try:
                    raw = gzip.decompress(raw)
                except Exception:
                    pass
            elif enc == "deflate":
                try:
                    raw = zlib.decompress(raw)
                except Exception:
                    try:
                        raw = zlib.decompress(raw, -zlib.MAX_WBITS)
                    except Exception:
                        pass
            try:
                text = raw.decode("utf-8")
            except Exception:
                text = raw.decode("latin1", errors="ignore")
            err = "" if 200 <= code < 300 else "HTTP %s" % code
            if err:
                await self._cn_log("[cn][fetch] url=%s status=%s len=%s" % (target_url, code, len(text)))
            return {"code": code, "text": text, "err": err}
        return {"code": -1, "text": "", "err": last_err}

    async def _fetch_text(self, url, referer=""):
        res = (await self._fetch(url, referer))
        code = res.get("code", 0)
        if code == -1:
            raise RuntimeError("请求失败：" + str(res.get("err") or "网络错误"))
        if not 200 <= code < 300:
            raise RuntimeError("请求暂时不可用（HTTP %s）" % code)
        return res.get("text", "")

    def _full_url(self, url):
        s = str(url or "").strip()
        if not s:
            return ""
        if s.startswith("//"):
            return "https:" + s
        if s.startswith("http://") or s.startswith("https://"):
            return s
        return urllib.parse.urljoin(self.siteUrl + "/", s)

    def _parse_cards(self, html_text):
        items = []
        seen = set()
        for m in re.finditer(r'<a([^>]*href="/movie/(\d+)"[^>]*)>([\s\S]*?)</a>', html_text or ""):
            attrs, vid, block = m.group(1), m.group(2), m.group(3)
            if ('publ'+'ic-list-exp') not in attrs or vid in seen:
                continue
            title = ""
            tm = re.search(r'title="([^"]*)"', attrs)
            if tm:
                title = clean_text(tm.group(1))
            if not title:
                am = re.search(r'alt="([^"]*)"', block)
                if am:
                    title = clean_text(am.group(1))
                    if title.endswith("封面图"):
                        title = title[:-3]
            if not title:
                continue
            pm = re.search(r'data-src="([^"]+)"', block)
            poster = self._full_url(pm.group(1)) if pm else ""
            if not poster:
                continue
            nm = re.search(r'<span class="public-list-prb[^>]*>([\s\S]*?)</span>', block)
            remarks = clean_text(nm.group(1)) if nm else ""
            seen.add(vid)
            items.append({
                "vod_id": vid,
                "vod_name": title,
                "vod_pic": poster,
                ("vod_re"+"marks"): remarks,
            })
        return items

    def _ajax_items(self, lst):
        items = []
        seen = set()
        for x in lst or []:
            if not isinstance(x, dict):
                continue
            vid = str(x.get("vod_id") or "").strip()
            title = clean_text(str(x.get("vod_name") or ""))
            raw_pic = str(x.get("vod_pic") or "").strip()
            poster = self._full_url(raw_pic) if len(raw_pic) > 8 else ""
            if not vid or not title or not poster or vid in seen:
                continue
            remarks = clean_text(str(x.get(("vod_rema"+"rks")) or ""))
            if not remarks:
                bits = [clean_text(str(x.get("vod_year") or "")), clean_text(str(x.get("vod_area") or ""))]
                remarks = " ".join([b for b in bits if b])
            seen.add(vid)
            items.append({
                "vod_id": vid,
                "vod_name": title,
                "vod_pic": poster,
                ('vod_r'+'emarks'): remarks,
                "vod_year": str(x.get("vod_year") or ""),
                "vod_area": str(x.get("vod_area") or ""),
            })
        return items

    def _filters(self):
        def opts(values):
            return [{"n": "全部", "v": ""}] + [{"n": v, "v": v} for v in values]
        filters = {}
        for tid, _name in CATS:
            sub_opts = [{"n": "全部", "v": ""}] + [{"n": n, "v": v} for v, n in SUBTYPES[tid]]
            filters[tid] = [
                {"key": "type", "name": "分类", "value": sub_opts},
                {"key": "area", "name": "地区", "value": opts(AREAS)},
                {"key": "year", "name": "年份", "value": opts(YEARS)},
                {"key": "lang", "name": "语言", "value": opts(LANGS)},
                {"key": "by", "name": "排序", "value": [
                    {"n": "最新", "v": ""}, {"n": "最热", "v": "hits"}, {"n": "评分", "v": "score"},
                ]},
            ]
        return filters

    def homeContent(self, filter):
        result = {"class": [{"type_id": tid, ('ty'+'pe_name'): name} for tid, name in CATS]}
        if filter:
            result["filters"] = self._filters()
        return result

    async def homeVideoContent(self):
        text = (await self._fetch_text(self.siteUrl + "/"))
        return {"list": self._parse_cards(text)}

    def _extend_dict(self, extend):
        if isinstance(extend, dict):
            return extend
        if extend:
            try:
                parsed = json.loads(extend)
                return parsed if isinstance(parsed, dict) else {}
            except Exception:
                return {}
        return {}

    async def _search_page(self, segments, page):
        url = self.siteUrl + "/search/" + "/".join(segments)
        if page > 1:
            url += "/page/" + str(page)
        text = (await self._fetch_text(url))
        items = self._parse_cards(text)
        m = re.search(r"共(\d+)条数据,当前\d+/(\d+)页", text)
        if m:
            total = int(m.group(1))
            pagecount = int(m.group(2))
            if page > pagecount:
                items = []
        elif page == 1:
            total = len(items)
            pagecount = 1
        else:
            total = 0
            pagecount = 1
            items = []
        return {"list": items, "page": page, ("page"+"count"): pagecount, "limit": PAGE_SIZE, "total": total}

    async def categoryContent(self, tid, pg, filter, extend):
        try:
            page = int(pg)
        except Exception:
            page = 1
        if page < 1:
            page = 1
        tid = str(tid or "").strip()
        if tid not in SUBTYPES:
            raise RuntimeError(('U'+'nknown category'))
        ext = self._extend_dict(extend)
        wanted = str(ext.get("type") or "").strip()
        area = str(ext.get("area") or "").strip()
        year = str(ext.get("year") or "").strip()
        lang = str(ext.get("lang") or "").strip()
        by = str(ext.get("by") or "").strip()
        if area or year or lang or by:
            segments = []
            if tid == "1" and wanted in MOVIE_CLASS:
                segments.append("class/" + urllib.parse.quote(MOVIE_CLASS[wanted]))
            if area:
                segments.append("area/" + urllib.parse.quote(area))
            if year:
                segments.append("year/" + urllib.parse.quote(year))
            if lang:
                segments.append("lang/" + urllib.parse.quote(lang))
            if by:
                segments.append("by/" + urllib.parse.quote(by))
            return (await self._search_page(segments, page))
        use_tid = tid
        if wanted and any(v == wanted for v, _n in SUBTYPES[tid]):
            use_tid = wanted
        url = ("%s/"+"index.php/ajax/data?mid=1&tid=%s&page=%s&limit=10") % (self.siteUrl, use_tid, page)
        text = (await self._fetch_text(url))
        try:
            data = json.loads(text)
        except Exception:
            raise RuntimeError("列表数据解析失败")
        if not isinstance(data, dict) or int(data.get("code") or 0) != 1:
            raise RuntimeError("列表数据异常（code=%s）" % (data.get("code") if isinstance(data, dict) else "?"))
        pagecount = int(data.get(("pagec"+"ount")) or 0)
        total = int(data.get("total") or 0)
        items = self._ajax_items(data.get("list"))
        if pagecount > 0 and page > pagecount:
            items = []
        return {"list": items, "page": page, ('pageco'+'unt'): pagecount if pagecount > 0 else 1, "limit": PAGE_SIZE, "total": total}

    async def searchContent(self, key, quick, pg="1"):
        try:
            page = int(pg)
        except Exception:
            page = 1
        if page < 1:
            page = 1
        keyword = str(key or "").strip()
        if not keyword:
            return {"list": [], "page": page, ("pagecoun"+"t"): 1, "limit": PAGE_SIZE, "total": 0}
        if page == 1:
            url = self.siteUrl + ("/"+"search/wd/") + urllib.parse.quote(keyword)
        else:
            url = self.siteUrl + ('/'+'search/page/') + str(page) + "/wd/" + urllib.parse.quote(keyword)
        text = (await self._fetch_text(url))
        items = self._parse_cards(text)
        m = re.search(r"共(\d+)条数据,当前\d+/(\d+)页", text)
        if m:
            total = int(m.group(1))
            pagecount = int(m.group(2))
            if page > pagecount:
                items = []
        elif page == 1:
            total = len(items)
            pagecount = 1
        else:
            total = 0
            pagecount = 1
            items = []
        return {"list": items, "page": page, ('p'+'agecount'): pagecount, "limit": PAGE_SIZE, "total": total}

    def _brand_block(self):
        return [
            "小七影视",
            "当前主站: " + self.siteUrl,
            "━" * 28,
        ]

    def _meta_li(self, html_text, label):
        m = re.search(r"<li[^>]*><em class=\"cor4\">" + label + r"：</em>([\s\S]*?)</li>", html_text or "")
        return clean_text(m.group(1)) if m else ""

    def _parse_sources(self, html_text, vid):
        tabs = []
        tab_idx = html_text.find(("ant"+"hology-tab"))
        tab_end = html_text.find(('ant'+'hology-list'), tab_idx) if tab_idx != -1 else -1
        tab_slice = ""
        if tab_idx != -1 and tab_end != -1:
            tab_slice = html_text[tab_idx:tab_end]
        elif tab_idx != -1:
            tab_slice = html_text[tab_idx:tab_idx + 0xbb8]
        for tm in re.finditer(r'<a class="swiper-slide">([\s\S]*?)</a>', tab_slice):
            text = clean_text(tm.group(1))
            name = text
            oi = text.find("【")
            ci = text.find("】")
            if oi != -1 and ci > oi:
                name = text[oi + 1:ci]
            elif "badge" in tm.group(1):
                name = re.sub(r"[0-9]+$", "", name).strip()
            if name:
                tabs.append(name)
        boxes = []
        for bm in re.finditer(r'<div class="anthology-list-box[^"]*">([\s\S]*?)</ul>', html_text):
            episodes = []
            for em in re.finditer(r'data-play-sid="(\d+)"[^>]*href="/movie-play/(\d+)-(\d+)"[^>]*>([^<]*)<', bm.group(1)):
                sid, nid = em.group(1), em.group(3)
                ep_name = clean_text(em.group(4)) or ("第" + nid + "集")
                episodes.append((ep_name, "%s-%s-%s" % (vid, sid, nid)))
            if episodes:
                boxes.append(episodes)
        sources = []
        for i, episodes in enumerate(boxes):
            name = tabs[i] if i < len(tabs) else ("线路" + str(i + 1))
            sources.append((name, episodes))
        return sources

    def _parse_related(self, html_text, self_vid):
        idx = html_text.find("相关影片")
        if idx == -1:
            return []
        end_idx = html_text.find('<div class="info-parameter', idx)
        if end_idx == -1:
            end_idx = html_text.find("<footer", idx)
        slice_text = html_text[idx:end_idx] if end_idx != -1 else html_text[idx:]
        related = []
        for c in self._parse_cards(slice_text):
            if c["vod_id"] != self_vid:
                related.append((c["vod_name"], c["vod_id"]))
        return related

    async def _detail(self, video_id):
        vid = str(video_id or "").strip()
        if not vid:
            raise NotFoundError("未找到该影片")
        url = self.siteUrl + "/movie/" + vid
        res = (await self._fetch(url))
        status = res.get("code", 0)
        if status == -1:
            raise RuntimeError("详情请求失败：" + str(res.get("err") or "网络错误"))
        text = res.get("text", "")
        if status == 404:
            if "<title>" in text and not re.search(r"<h1[^>]*>[^<]+</h1>", text):
                raise NotFoundError("未找到该影片")
            raise RuntimeError("详情暂时不可用（HTTP 404）")
        if not 200 <= status < 300:
            raise RuntimeError("详情暂时不可用（HTTP %s）" % status)
        h1m = re.search(r"<h1[^>]*>([^<]*)</h1>", text)
        title = clean_text(h1m.group(1)) if h1m else ""
        sources = self._parse_sources(text, vid)
        if not title and not sources:
            raise NotFoundError("未找到该影片")
        if not title:
            tm = re.search(r"<title>([^<]*)</title>", text)
            if tm:
                raw = clean_text(tm.group(1))
                ob, cb = raw.find("《"), raw.find("》")
                if ob != -1 and cb > ob:
                    title = raw[ob + 1:cb]
        if not title:
            title = vid
        pm = re.search(r'data-src="([^"]+)"', text)
        poster = self._full_url(pm.group(1)) if pm else ""
        year = self._meta_li(text, "年份")
        area = self._meta_li(text, "地区")
        type_text = self._meta_li(text, "类型")
        lang = self._meta_li(text, "语言")
        status_text = self._meta_li(text, "状态")
        synopsis = self._meta_li(text, "简介")
        if not synopsis:
            dm = re.search(r'<meta name="description"[^>]*content="([^"]*)"', text)
            if dm:
                synopsis = clean_text(dm.group(1))
        actors = []
        for am in re.finditer(r'<a[^>]*href="/search/actor/[^"]*"[^>]*>([^<]+)</a>', text):
            an = clean_text(am.group(1))
            if an and an not in actors:
                actors.append(an)
        related = self._parse_related(text, vid)
        lines = self._brand_block()
        body = clean_text(synopsis)
        if not is_clean_text(body):
            parts = []
            if is_clean_text(title):
                parts.append("标题：" + title)
            if type_text and is_clean_text(type_text):
                parts.append("分类：" + type_text)
            if sources and is_clean_text(sources[0][0]):
                parts.append("片源：" + sources[0][0])
            parts.append("编号：" + vid)
            body = " · ".join(parts)
            rel_names = [n for n, _i in related if is_clean_text(n)][:6]
            if rel_names:
                body = body + " · 相关推荐：" + "、".join(rel_names)
            if "导演" in body or "導演" in body:
                body = " · ".join(parts)
        if body:
            lines.append(body)
        play_from = []
        play_url = []
        if sources and related:
            rel_eps = [(name, "rel-" + rid) for name, rid in related]
            if len(sources[0][1]) == 1:
                first_name, first_id = sources[0][1][0]
                sources[0] = (sources[0][0], [(title, first_id)] + rel_eps)
            else:
                sources.append(("相关推荐", rel_eps))
        for name, episodes in sources:
            play_from.append(name)
            play_url.append("#".join("%s$%s" % (n, i) for n, i in episodes))
        vod = {
            "vod_id": vid,
            "vod_name": title,
            "vod_pic": poster,
            "vod_year": year,
            "vod_area": area,
            "vod_lang": lang,
            ("vod_acto"+"r"): ",".join(actors + [self.brandActor]),
            ("v"+"od_director"): self.brandDirector,
            ("vod_rema"+"rks"): status_text,
            ('vod_cont'+'ent'): "\n".join(lines),
            ("vod_pl"+"ay_from"): "$$$".join(play_from),
            ('v'+'od_play_url'): "$$$".join(play_url),
        }
        if type_text:
            vod[('vod_cla'+'ss')] = type_text
        return vod

    async def detailContent(self, ids):
        if not ids:
            return {"list": []}
        vods = []
        for video_id in ids:
            try:
                vods.append((await self._detail(video_id)))
            except NotFoundError:
                if len(ids) == 1:
                    return {"list": []}
                return {"list": [], "msg": "未找到该影片"}
            except Exception as e:
                return {"list": [], "msg": str(e)}
        return {"list": vods}

    async def playerContent(self, flag, id, vipFlags):
        pid = str(id or "").strip()
        if pid.startswith("rel-"):
            vid = pid[4:]
            vod = (await self._detail(vid))
            first_url = (vod.get(("vod_p"+"lay_url")) or "").split("$$$")[0]
            first_ep = first_url.split("#")[0] if first_url else ""
            if "$" not in first_ep:
                raise RuntimeError("未找到可播放线路")
            pid = first_ep.split("$", 1)[1]
        m = re.match(r"^(\d+)-(\d+)-(\d+)$", pid)
        if not m:
            raise RuntimeError("未找到可播放线路")
        vid, sid, nid = m.group(1), m.group(2), m.group(3)
        play_url = ('%s/'+'movie-play/%s-%s-%s') % (self.siteUrl, vid, sid, nid)
        text = (await self._fetch_text(play_url, self.siteUrl + "/movie/" + vid))
        um = re.search(r'player_aaaa=[\s\S]*?"url":"((?:\\.|[^"\\])*)"', text)
        if not um or not um.group(1):
            raise RuntimeError("未获取到有效播放地址")
        try:
            # player_aaaa 的 url 是 JSON 字符串，含 \uXXXX 转义（中文路径段），须完整解码
            video_url = json.loads('"' + um.group(1) + '"')
        except Exception:
            video_url = um.group(1).replace("\\/", "/")
        return {
            "parse": 0,
            "url": video_url,
            "header": {("User"+"-Agent"): UA, "Referer": play_url},
        }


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
        await _log("info", "[cn][home] from=%s" % (context or {}).get("from", "web"))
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
        await _log("error", "[cn][home] 失败: %s" % e)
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
        await _log("info", "[cn][category] categoryId=%s, page=%s" % (tid, page))
        result = await _maybe_await(sp.categoryContent(tid, str(page), True, _filters(p)))
        return _normalize_page(result, page)
    except Exception as e:
        await _log("error", "[cn][category] 失败: %s" % e)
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
        await _log("info", "[cn][detail] videoId=%s" % ids[0])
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
        await _log("error", "[cn][detail] 失败: %s" % e)
        return {"list": []}


async def search(params, context):
    page = _page(params)
    try:
        sp = _get_spider()
        p = params or {}
        keyword = str(p.get("keyword") or p.get("wd") or p.get("key") or "").strip()
        if not keyword:
            return {"list": [], "page": page, "pagecount": 0, "total": 0}
        await _log("info", "[cn][search] keyword=%s, page=%s" % (keyword, page))
        result = await _maybe_await(sp.searchContent(keyword, False, str(page)))
        return _normalize_page(result, page)
    except Exception as e:
        await _log("error", "[cn][search] 失败: %s" % e)
        return {"list": [], "page": page, "pagecount": 0, "total": 0}


async def play(params, context):
    p = params or {}
    flag = str(p.get("flag") or p.get("source") or "play")
    try:
        sp = _get_spider()
        play_id = str(p.get("playId") or p.get("id") or p.get("url") or "")
        if not play_id:
            raise ValueError("playId 不能为空")
        await _log("info", "[cn][play] playId=%s, flag=%s" % (play_id[:80], flag))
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
        await _log("error", "[cn][play] 失败: %s" % e)
        return {"urls": [], "flag": flag, "header": {}, "parse": 0}


if __name__ == "__main__":
    run({"home": home, "category": category, "detail": detail, "search": search, "play": play})
