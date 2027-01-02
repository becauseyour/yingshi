# -*- coding: utf-8 -*-
# @name 西瓜影视
# @version 1.0.0
# @downloadURL https://raw.githubusercontent.com/becauseyour/yingshi/main/电影电视/西瓜影视.py
# @description 西瓜影视（OmniBox 适配版）：源自 FongMi v1.0.0，home/category/detail/search/play handler；不使用新版 SDK 已移除的方法
import re
import json
import gzip
import zlib
import urllib.parse

TIMEOUT_MS = 0X1F40
PAGE_SIZE = 20
DESKTOP_UA = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
)

CATS = [
    ("movie", "电影"),
    ("drama", "电视剧"),
    ("anime", "动漫"),
    ("variety", "综艺"),
    ("cn-drama", "国产剧"),
    ("us-drama", "美剧"),
    ("jp-drama", "日剧"),
    ("kr-drama", "韩剧"),
    ("th-drama", "泰剧"),
    ("latest", "最近更新"),
    ("hot", "热门"),
]

SOURCES = [
    ("bfzy.tv", ("https"+"://bfzyapi.com/api.php/provide/vod")),
    (('jszyap'+'i.com'), ("https://"+"jszyapi.com/api.php/provide/vod")),
    (("3"+"60zy.com"), ('h'+'ttps://360zy.com/api.php/provide/vod')),
    (('w'+'ujinzy.com'), ("htt"+"ps://wujinzy.com/api.php/provide/vod")),
    (('www'+'.moduzy.net'), ('https://'+'www.moduzy.net/api.php/provide/vod')),
]

PRIMARY_SOURCES = 3

SOURCE_NAMES = {
    "bfzy.tv": "暴风资源",
    ("jszyapi"+".com"): "极速资源",
    ('wuji'+'nzy.com'): "无尽资源",
    ("360zy."+"com"): "360资源",
    ("www.modu"+"zy.net"): "魔都资源",
}

LEAF = {
    "movie": {
        "bfzy.tv": "21",
        ('jszya'+'pi.com'): "10",
        ('36'+'0zy.com'): "7",
        ("wuji"+"nzy.com"): "7",
        ('w'+'ww.moduzy.net'): "11",
    },
    "drama": {
        "bfzy.tv": "31",
        ("jsz"+"yapi.com"): "3",
        ("360zy"+".com"): "14",
        ('wujinz'+'y.com'): "14",
        ("www.modu"+"zy.net"): "26",
    },
    "anime": {
        "bfzy.tv": "40",
        ("j"+"szyapi.com"): "25",
        ('3'+'60zy.com'): "39",
        ('w'+'ujinzy.com'): "31",
        ("www"+".moduzy.net"): "1",
    },
    "variety": {
        "bfzy.tv": "46",
        ('jsz'+'yapi.com'): "32",
        ('360zy.co'+'m'): "35",
        ("wujinzy"+".com"): "26",
        ('www.'+'moduzy.net'): "34",
    },
    "cn-drama": {
        "bfzy.tv": "31",
        ("jszyap"+"i.com"): "20",
        ("wujinzy."+"com"): "13",
        ('360zy'+'.com'): "13",
        ('ww'+'w.moduzy.net'): "26",
    },
    "us-drama": {
        "bfzy.tv": "32",
        ("jszy"+"api.com"): "3",
        ('w'+'ujinzy.com'): "16",
        ("360"+"zy.com"): "16",
        ("www.m"+"oduzy.net"): "29",
    },
    "jp-drama": {
        "bfzy.tv": "36",
        ('jszyap'+'i.com'): "6",
        ("wujinzy."+"com"): "23",
        ("3"+"60zy.com"): "31",
        ('w'+'ww.moduzy.net'): "31",
    },
    "kr-drama": {
        "bfzy.tv": "34",
        ('j'+'szyapi.com'): "5",
        ("wuj"+"inzy.com"): "22",
        ('360'+'zy.com'): "15",
        ('www.modu'+'zy.net'): "28",
    },
    "th-drama": {
        "bfzy.tv": "38",
        ("jszyapi"+".com"): "7",
        ('wuji'+'nzy.com'): "37",
        ("360zy."+"com"): "33",
        ("www.modu"+"zy.net"): "33",
    },
}

BY_OPTS = [
    ("", "最新上线"),
    ("hits", "人气热度"),
    ("score", "口碑评分"),
]

AREAS = [
    "大陆",
    "香港",
    "台湾",
    "美国",
    "日本",
    "韩国",
    "泰国",
    "英国",
    "欧美",
]

YEARS = [
    "2026",
    "2025",
    "2024",
    "2023",
    "2022",
    "2021",
    "2020",
    "2019",
    "2018",
]

BRAND_REMARKS = "小七影视"
BRAND_DIRECTOR = "小七影视"
BRAND_ACTOR = "小七影视"


from spider_runner import OmniBox, run


def format_remarks(*parts):
    out = []
    for part in parts:
        if not part:
            continue
        text = str(part).strip()
        if not text:
            continue
        out.append(text)
    if not out:
        return BRAND_REMARKS
    if BRAND_REMARKS not in out[0]:
        out.insert(0, BRAND_REMARKS)
    return " | ".join(out)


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

    async def batch(self, reqs, limit=4):
        """FongMi self.net.batch(reqs, limit) 的 OmniBox 等价实现。

        reqs=[{"url":..., "options":...}]，返回与 reqs 对齐的 responses 列表，
        每条结构与 req() 相同 {code, content, headers, error}，供
        _decode_response 直接消费；单条失败返回带 error/code 的 dict，
        不整批抛异常（调用点按 code!=200 跳过该源）。
        """
        import asyncio

        reqs = list(reqs or [])
        if not reqs:
            return []
        try:
            limit = int(limit or 4)
        except Exception:
            limit = 4
        sem = asyncio.Semaphore(max(1, limit))

        async def _one(item):
            if isinstance(item, dict):
                url = item.get("url") or ""
                options = item.get("options") or {}
            else:
                url, options = str(item or ""), {}
            async with sem:
                try:
                    return await self.req(url, options)
                except Exception as e:
                    try:
                        await OmniBox.log(
                            "error",
                            "[xigua][batch] url=%s err=%s: %s"
                            % (str(url)[:120], type(e).__name__, e),
                        )
                    except Exception:
                        pass
                    return {"error": str(e), "code": 0, "content": b"", "headers": {}}

        return list(await asyncio.gather(*(_one(item) for item in reqs)))


class Spider:
    def proxyUrl(self, params):
        if isinstance(params, dict):
            if params.get("url"):
                return str(params["url"])
            tok = params.get("u")
            if tok:
                import base64 as _b64
                try:
                    pad = "=" * (-len(str(tok)) % 4)
                    return _b64.urlsafe_b64decode(str(tok) + pad).decode("utf-8", "replace")
                except Exception:
                    return ""
            return ""
        return str(params or "")

    def __init__(self):
        self.net = _OmniNet()
        self.siteUrl = ('https'+'://www.kanmovie.com.cn')
        self.siteName = "西瓜影视"
        self._ua = DESKTOP_UA
        self.brandRemarks = BRAND_REMARKS
        self.brandDirector = BRAND_DIRECTOR
        self.brandActor = BRAND_ACTOR
        self.options = {}

    def init(self, extend=""):
        if isinstance(extend, dict):
            self.options = extend
        elif isinstance(extend, str) and extend.strip():
            try:
                parsed = json.loads(extend)
                if isinstance(parsed, dict):
                    self.options = parsed
            except Exception:
                self.options = {}
        host = str(self.options.get("host", "")).strip().rstrip("/")
        if host.startswith("http://") or host.startswith("https://"):
            self.siteUrl = host
        return None

    def _full_url(self, url):
        if not url:
            return ""
        return urllib.parse.urljoin(self.siteUrl + "/", url)

    def _req_options(self, referer=""):
        headers = {
            ('Us'+'er-Agent'): self._ua,
            "Accept": (
                ("appl"+"ication/json, text/html, */*")
            ),
            ('A'+'ccept-Language'): ("zh-"+"CN,zh;q=0.9,en;q=0.8"),
            ("Conne"+"ction"): ('keep-a'+'live'),
        }
        if referer:
            headers["Referer"] = referer
        return {
            "headers": headers,
            "timeout": TIMEOUT_MS,
            "buffer": 3,
        }

    def _decode_response(self, resp):
        if not isinstance(resp, dict):
            return {"code": -1, "text": "", "bytes": b"", "err": ("bad resp"+"onse")}
        if resp.get("error"):
            return {
                "code": -1,
                "text": "",
                "bytes": b"",
                "err": str(resp.get("error")),
            }
        code = resp.get("code", 0)
        raw = resp.get("content", b"")
        if isinstance(raw, str):
            raw = raw.encode("utf-8")
        headers_out = resp.get("headers") or {}
        enc = ""
        if isinstance(headers_out, dict):
            enc = headers_out.get(("C"+"ontent-Encoding"), "") or ""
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
        return {"code": code, "text": text, "bytes": raw, "err": err}

    async def _fetch(self, url, referer="", follow=True, timeout_ms=None):
        target_url = str(url or "")
        if target_url.startswith("//"):
            target_url = "https:" + target_url
        elif target_url.startswith("/"):
            target_url = self.siteUrl + target_url
        options = self._req_options(referer)
        if timeout_ms:
            options["timeout"] = timeout_ms
        if not follow:
            options["redirect"] = 0
        last_err = ""
        for attempt in range(2):
            try:
                resp = (await self.net.req(target_url, options))
            except Exception as e:
                last_err = str(e)
                if attempt == 0:
                    continue
                return {"code": -1, "text": "", "bytes": b"", "err": last_err}
            decoded = self._decode_response(resp)
            if decoded.get("code", 0) == -1:
                last_err = decoded.get("err", "")
                if attempt == 0:
                    continue
                return decoded
            code = decoded.get("code", 0)
            if code in (451, 403, 429) and attempt == 0:
                continue
            return decoded
        return {"code": -1, "text": "", "bytes": b"", "err": last_err}

    def _api_proxy(self, target):
        return (
            self.siteUrl
            + ('/'+'api-proxy?url=')
            + urllib.parse.quote(str(target), safe="")
        )

    def _image_url(self, pic):
        raw = str(pic or "").strip()
        if not raw:
            return ""
        if "#" in raw:
            raw = raw.split("#", 1)[0]
        if raw.startswith(('/'+'api/image')):
            return self.siteUrl + raw
        if raw.startswith("/"):
            return self.siteUrl + raw
        if raw.startswith("http://") or raw.startswith("https://"):
            return (
                self.siteUrl
                + ("/ap"+"i/image?url=")
                + urllib.parse.quote(raw, safe="")
                + "&w=480"
            )
        return self.siteUrl + "/" + raw

    def _pic_url(self, url):
        if not url:
            return ""
        try:
            return self.proxyUrl({"type": "img", "url": url})
        except Exception:
            return url

    def _page_result(self, items, page, pagecount=None, total=None):
        if not items:
            return {
                "list": [],
                "page": page,
                ('pag'+'ecount'): 1,
                "limit": PAGE_SIZE,
                "total": 0,
            }
        if not pagecount:
            if len(items) >= PAGE_SIZE:
                pagecount = page + 1
            else:
                pagecount = page
        result = {
            "list": items,
            "page": page,
            ('pagecoun'+'t'): pagecount,
            "limit": PAGE_SIZE,
        }
        if total:
            result["total"] = total
        return result

    async def _videolist(self, api, params, page):
        query = dict(params)
        query["ac"] = ("videoli"+"st")
        query["pg"] = str(page)
        target = api + "?" + urllib.parse.urlencode(query)
        res = (await self._fetch(self._api_proxy(target), referer=self.siteUrl + "/"))
        code = res.get("code", 0)
        if code == -1:
            raise RuntimeError("列表请求失败：" + str(res.get("err") or "网络错误"))
        if not 200 <= code < 300:
            raise RuntimeError("列表暂时不可用（HTTP %s）" % code)
        try:
            data = json.loads(res.get("text", ""))
        except Exception:
            raise RuntimeError("列表解析失败")
        if not isinstance(data, dict) or data.get("code") != 1:
            return [], 0, 0
        items = data.get("list") or []
        total = data.get("total") or 0
        pagecount = data.get(('page'+'count')) or 0
        try:
            total = int(total)
        except Exception:
            total = 0
        try:
            pagecount = int(pagecount)
        except Exception:
            pagecount = 0
        return items, total, pagecount

    async def _videolist_batch(self, jobs, page):
        reqs = []
        for skey, api, params in jobs:
            query = dict(params)
            query["ac"] = ("videol"+"ist")
            query["pg"] = str(page)
            target = api + "?" + urllib.parse.urlencode(query)
            reqs.append({
                "url": self._api_proxy(target),
                "options": self._req_options(self.siteUrl + "/"),
            })
        responses = (await self.net.batch(reqs, 4))
        out = []
        for idx, resp in enumerate(responses):
            skey = jobs[idx][0]
            try:
                decoded = self._decode_response(resp)
            except Exception:
                out.append((skey, [], 0, 0, False))
                continue
            if decoded.get("code", 0) != 200:
                out.append((skey, [], 0, 0, False))
                continue
            try:
                data = json.loads(decoded.get("text", ""))
            except Exception:
                out.append((skey, [], 0, 0, False))
                continue
            if not isinstance(data, dict) or data.get("code") != 1:
                out.append((skey, [], 0, 0, True))
                continue
            items = data.get("list") or []
            try:
                total = int(data.get("total") or 0)
            except Exception:
                total = 0
            try:
                pagecount = int(data.get(("pagecoun"+"t")) or 0)
            except Exception:
                pagecount = 0
            out.append((skey, items, total, pagecount, True))
        return out

    async def _batch_or_sequential(self, jobs, page):
        try:
            return (await self._videolist_batch(jobs, page))
        except Exception:
            results = []
            for skey, api, params in jobs:
                try:
                    items, total, pc = (await self._videolist(api, params, page))
                    results.append((skey, items, total, pc, True))
                except Exception:
                    results.append((skey, [], 0, 0, False))
            return results

    def _sort_key(self, item, by):
        if by == "hits":
            try:
                return float(item.get("vod_hits") or 0)
            except Exception:
                return 0.0
        if by == "score":
            try:
                return float(item.get(('vod_s'+'core')) or 0)
            except Exception:
                return 0.0
        return str(item.get("vod_time") or "")

    def _card_from_video(self, item, source_key=""):
        if not isinstance(item, dict):
            return None
        api_id = str(item.get("apiId") or "").strip()
        if not api_id:
            vod_id = str(item.get("vod_id") or "").strip()
            if not vod_id:
                return None
            if source_key:
                api_id = source_key + "~" + vod_id
            else:
                api_id = vod_id
        title = str(item.get("name") or item.get("vod_name") or "").strip()
        if not title:
            return None
        if "[广告" in title or "[廣告" in title:
            return None
        pic = str(item.get("pic") or item.get("vod_pic") or "").strip()
        remarks = str(item.get("remarks") or item.get(('vo'+'d_remarks')) or "").strip()
        card = {
            "vod_id": api_id,
            "vod_name": title,
            "vod_pic": self._pic_url(self._image_url(pic)),
            ("vod_"+"remarks"): format_remarks(BRAND_REMARKS, remarks),
            "vod_year": str(item.get("year") or item.get("vod_year") or ""),
            "vod_area": str(item.get("area") or item.get("vod_area") or ""),
            ('v'+'od_class'): str(item.get("typeName") or item.get(("typ"+"e_name")) or ""),
            "style": {
                "type": "rect",
                "ratio": 0.75,
            },
        }
        return card

    def _filter_rows(self, tid):
        rows = []
        rows.append({
            "key": "by",
            "name": "排序",
            "init": "",
            "value": [
                {"n": n, "v": v} for v, n in BY_OPTS
            ],
        })
        rows.append({
            "key": "area",
            "name": "地区",
            "init": "",
            "value": [{"n": "全部", "v": ""}] + [
                {"n": a, "v": a} for a in AREAS
            ],
        })
        rows.append({
            "key": "year",
            "name": "年份",
            "init": "",
            "value": [{"n": "全部", "v": ""}] + [
                {"n": y, "v": y} for y in YEARS
            ],
        })
        return rows

    def homeContent(self, filter):
        result = {
            "class": [
                {"type_id": cid, ("type_"+"name"): name} for cid, name in CATS
            ],
        }
        if filter:
            filters = {}
            for cid, _name in CATS:
                filters[cid] = self._filter_rows(cid)
            result["filters"] = filters
        return result

    async def homeVideoContent(self):
        res = (await self._fetch(self.siteUrl + ('/api/h'+'ome'), referer=self.siteUrl + "/"))
        code = res.get("code", 0)
        if code == -1:
            raise RuntimeError("首页请求失败：" + str(res.get("err") or "网络错误"))
        if not 200 <= code < 300:
            raise RuntimeError("首页暂时不可用（HTTP %s）" % code)
        try:
            data = json.loads(res.get("text", ""))
        except Exception:
            raise RuntimeError("首页解析失败")
        videos = data.get("videos") or []
        cards = []
        for item in videos:
            card = self._card_from_video(item)
            if card:
                cards.append(card)
            if len(cards) >= PAGE_SIZE:
                break
        return {"list": cards}

    async def categoryContent(self, tid, pg, filter, extend):
        try:
            page = int(pg)
        except Exception:
            page = 1
        if page < 1:
            page = 1
        ext = extend if isinstance(extend, dict) else {}
        tid = str(tid or "movie")
        known = [cid for cid, _name in CATS]
        if tid not in known:
            tid = "movie"
        return (await self._list_category(tid, page, ext))

    async def _list_category(self, tid, page, ext):
        area = str(ext.get("area") or "")
        year = str(ext.get("year") or "")
        by = str(ext.get("by") or "")
        leaf_map = None
        if tid == "latest":
            if not by:
                by = "time"
        elif tid == "hot":
            if not by:
                by = "hits"
        else:
            leaf_map = LEAF.get(tid, {})
        merged = []
        seen_ids = set()
        pagecount = 0
        any_ok = False
        groups = [SOURCES[:PRIMARY_SOURCES], SOURCES[PRIMARY_SOURCES:]]
        for group in groups:
            if len(merged) >= PAGE_SIZE:
                break
            jobs = []
            for skey, api in group:
                params = {}
                if leaf_map:
                    leaf = leaf_map.get(skey, "")
                    if leaf:
                        params["t"] = leaf
                if area:
                    params["area"] = area
                if year:
                    params["year"] = year
                if by:
                    params["by"] = by
                jobs.append((skey, api, params))
            results = (await self._batch_or_sequential(jobs, page))
            for skey, items, _total, pc, ok in results:
                if ok:
                    any_ok = True
                if pc and pc > pagecount:
                    pagecount = pc
                for item in items:
                    card = self._card_from_video(item, skey)
                    if not card:
                        continue
                    if card["vod_id"] in seen_ids:
                        continue
                    seen_ids.add(card["vod_id"])
                    merged.append((item, card))
        if not any_ok:
            raise RuntimeError("列表请求失败")
        merged.sort(key=lambda pair: self._sort_key(pair[0], by), reverse=True)
        cards = [card for _item, card in merged[:PAGE_SIZE]]
        if not pagecount:
            if len(cards) >= PAGE_SIZE:
                pagecount = page + 1
            else:
                pagecount = page
        return self._page_result(cards, page, pagecount=pagecount)

    async def searchContent(self, key, quick, pg="1"):
        try:
            page = int(pg)
        except Exception:
            page = 1
        if page < 1:
            page = 1
        keyword = str(key or "").strip()
        if not keyword:
            return self._page_result([], page)
        lowered = keyword.lower()
        merged = []
        seen_ids = set()
        pagecount = 0
        any_ok = False
        groups = [SOURCES[:PRIMARY_SOURCES], SOURCES[PRIMARY_SOURCES:]]
        for group_idx, group in enumerate(groups):
            if len(merged) >= PAGE_SIZE:
                break
            if group_idx > 0 and len(merged) >= 5:
                break
            jobs = []
            for skey, api in group:
                jobs.append((skey, api, {"wd": keyword}))
            results = (await self._batch_or_sequential(jobs, page))
            for skey, items, _total, pc, ok in results:
                if ok:
                    any_ok = True
                if pc and pc > pagecount:
                    pagecount = pc
                for item in items:
                    title = str(item.get("vod_name") or item.get("name") or "")
                    if lowered not in title.lower():
                        continue
                    card = self._card_from_video(item, skey)
                    if not card:
                        continue
                    if card["vod_id"] in seen_ids:
                        continue
                    seen_ids.add(card["vod_id"])
                    merged.append(card)
        if not any_ok:
            raise RuntimeError("搜索请求失败")
        cards = merged[:PAGE_SIZE]
        if not pagecount:
            if len(cards) >= PAGE_SIZE:
                pagecount = page + 1
            else:
                pagecount = page
        return self._page_result(cards, page, pagecount=pagecount)

    async def detailContent(self, ids):
        if not ids:
            return {"list": []}
        try:
            home_videos = (await self._home_videos())
        except Exception:
            home_videos = []
        try:
            responses = []
            for video_id in ids:
                responses.append((await self._detail(video_id, home_videos)))
        except Exception as e:
            return {"list": [], "msg": str(e)}
        return {"list": [item for response in responses for item in response["list"]]}

    async def _home_videos(self):
        res = (await self._fetch(self.siteUrl + ("/api/hom"+"e"), referer=self.siteUrl + "/"))
        code = res.get("code", 0)
        if code == -1 or not 200 <= code < 300:
            return []
        try:
            data = json.loads(res.get("text", ""))
        except Exception:
            return []
        videos = data.get("videos")
        if not isinstance(videos, list):
            return []
        return videos

    async def _upstream_detail(self, source_key, vod_id):
        apis = dict(SOURCES)
        api = apis.get(source_key, "")
        if not api:
            return None
        target = (
            api
            + ("?"+"ac=detail&ids=")
            + urllib.parse.quote(str(vod_id), safe="")
        )
        res = (await self._fetch(self._api_proxy(target), referer=self.siteUrl + "/"))
        if res.get("code", 0) != 200:
            return None
        try:
            data = json.loads(res.get("text", ""))
        except Exception:
            return None
        if not isinstance(data, dict) or data.get("code") != 1:
            return None
        items = data.get("list") or []
        if not items or not isinstance(items[0], dict):
            return None
        return items[0]

    def _normalize_upstream(self, up, source_key, vid):
        name = str(up.get("vod_name") or "").strip()
        if not name:
            return None
        content = str(up.get(('v'+'od_content')) or "").strip()
        if content in ("暂无简介", "暂无介绍", "无"):
            content = ""
        video = {
            "apiId": vid,
            ('s'+'ourceKey'): source_key,
            ("sou"+"rceName"): SOURCE_NAMES.get(source_key, source_key),
            "vodId": str(up.get("vod_id") or ""),
            "name": name,
            "pic": str(up.get("vod_pic") or ""),
            "remarks": str(up.get(('vod'+'_remarks')) or ""),
            "area": str(up.get("vod_area") or ""),
            "year": str(up.get("vod_year") or ""),
            "typeName": str(up.get(('type_nam'+'e')) or ""),
            "class": str(up.get(("vod_cla"+"ss")) or ""),
            "actor": str(up.get(('vod_'+'actor')) or ""),
            "content": content,
            "playFrom": str(up.get(("vod_pl"+"ay_from")) or ""),
            "playUrl": str(up.get(("vod_play"+"_url")) or ""),
        }
        return video

    async def _video_for_id(self, vid):
        try:
            return (await self._snapshot(vid))
        except ValueError:
            pass
        source_key, _sep, vod_id = vid.partition("~")
        up = (await self._upstream_detail(source_key, vod_id))
        if up is None:
            raise ValueError("未找到该影片")
        video = self._normalize_upstream(up, source_key, vid)
        if video is None:
            raise ValueError("未找到该影片")
        return video

    async def _snapshot(self, api_id):
        url = (
            self.siteUrl
            + ('/api/'+'detail-snapshot?id=')
            + urllib.parse.quote(str(api_id), safe="")
        )
        res = (await self._fetch(url, referer=self.siteUrl + "/"))
        code = res.get("code", 0)
        if code == 404:
            raise ValueError("未找到该影片")
        if code == -1:
            raise RuntimeError("详情请求失败：" + str(res.get("err") or "网络错误"))
        if not 200 <= code < 300:
            raise RuntimeError("详情暂时不可用（HTTP %s）" % code)
        try:
            data = json.loads(res.get("text", ""))
        except Exception:
            raise ValueError("未找到该影片")
        video = data.get("video")
        if not isinstance(video, dict) or not video.get("name"):
            raise ValueError("未找到该影片")
        return video

    async def _lines(self, name):
        url = (
            self.siteUrl
            + ('/a'+'pi/detail-lines?name=')
            + urllib.parse.quote(str(name), safe="")
        )
        res = (await self._fetch(url, referer=self.siteUrl + "/"))
        code = res.get("code", 0)
        if code == -1 or not 200 <= code < 300:
            return []
        try:
            data = json.loads(res.get("text", ""))
        except Exception:
            return []
        items = data.get("items")
        if not isinstance(items, list):
            return []
        return items

    def _split_lines(self, play_from, play_url):
        froms = (play_from or "").split("$$$")
        urls = (play_url or "").split("$$$")
        out = []
        for idx, from_name in enumerate(froms):
            if idx >= len(urls):
                break
            eps = []
            for part in urls[idx].split("#"):
                if "$" not in part:
                    continue
                name, _sep, addr = part.partition("$")
                name = name.strip()
                addr = addr.strip()
                if not name or not addr:
                    continue
                eps.append((name, addr))
            if eps:
                out.append((from_name.strip(), eps))
        return out

    def _collect_lines(self, lines, seen, parsed, src_key, src_vod, prefix):
        for from_name, eps in parsed:
            key = (src_key, src_vod, from_name)
            if key in seen:
                continue
            seen.add(key)
            if prefix:
                display = prefix + " · " + from_name
            else:
                display = from_name
            lines.append((display, eps))

    async def _detail(self, api_id, home_videos):
        vid = str(api_id or "").strip()
        if not vid:
            raise ValueError("未找到该影片")
        video = (await self._video_for_id(vid))
        title = str(video.get("name") or "").strip()
        if not title:
            raise ValueError("未找到该影片")
        type_name = str(video.get("typeName") or "").strip()
        video_year = str(video.get("year") or "")
        lines = []
        seen = set()
        items = (await self._lines(title))
        for item in items:
            if not isinstance(item, dict):
                continue
            item_year = str(item.get("year") or "")
            if item_year and video_year and item_year != video_year:
                continue
            parsed_item = self._split_lines(item.get("playFrom"), item.get("playUrl"))
            if not parsed_item:
                continue
            source_name = str(item.get(("sour"+"ceName")) or "").strip()
            self._collect_lines(
                lines,
                seen,
                parsed_item,
                str(item.get(('s'+'ourceKey')) or ""),
                str(item.get("vodId") or ""),
                source_name,
            )
        parsed = self._split_lines(video.get("playFrom"), video.get("playUrl"))
        self._collect_lines(
            lines,
            seen,
            parsed,
            str(video.get(("sou"+"rceKey")) or ""),
            str(video.get("vodId") or ""),
            "",
        )
        play_from_parts = []
        play_url_parts = []
        for idx, line in enumerate(lines):
            display, eps = line
            if idx == 0:
                display = "小七专线"
            ep_texts = []
            for ep_name, ep_url in eps:
                ep_texts.append(ep_name + "$" + ep_url)
            play_from_parts.append(display)
            play_url_parts.append("#".join(ep_texts))
        related = []
        for cand in home_videos or []:
            if not isinstance(cand, dict):
                continue
            if str(cand.get("typeName") or "") != type_name:
                continue
            if str(cand.get("apiId") or "") == str(video.get("apiId") or ""):
                continue
            if str(cand.get("name") or "") == title:
                continue
            related.append(cand)
            if len(related) >= 8:
                break
        if related:
            rel_eps = []
            for cand in related:
                rel_eps.append(
                    str(cand.get("apiId") or "")
                    + "@@@"
                    + str(cand.get("name") or "")
                )
            play_from_parts.append("相关推荐")
            play_url_parts.append("#".join(rel_eps))
        if not play_url_parts:
            raise RuntimeError("该影片暂无播放线路")
        pic = str(video.get("pic") or "").strip()
        pic_url = self._pic_url(self._image_url(pic))
        actor_raw = str(video.get("actor") or "").strip()
        actor = self.brandActor
        if actor_raw:
            actor = actor_raw + " " + self.brandActor
        summary = str(video.get("content") or "").strip()
        if len(summary) > 600:
            summary = summary[:600]
        if "导演" in summary:
            summary = ""
        brand_lines = [
            "小七影视",
            "当前主站：" + self.siteUrl,
            "━" * 28,
            "━" * 7,
        ]
        body = summary
        if not body:
            parts = [title]
            if type_name:
                parts.append("分类：" + type_name)
            parts.append("片源：" + self.siteUrl)
            parts.append("编号：" + vid)
            for cand in related[:6]:
                parts.append(str(cand.get("name") or ""))
            body = "\n".join(parts)
        vod_content = "\n".join(brand_lines) + "\n" + body
        remarks = str(video.get("remarks") or "").strip()
        vod = {
            "vod_id": vid,
            "vod_name": title,
            "vod_pic": pic_url,
            "vod_bg": pic_url,
            ("vod_b"+"ackground"): pic_url,
            ('vod_ba'+'nner'): pic_url,
            "vod_year": video_year,
            "vod_area": str(video.get("area") or ""),
            ("vod_acto"+"r"): actor,
            ("v"+"od_director"): self.brandDirector,
            ('v'+'od_remarks'): format_remarks(BRAND_REMARKS, remarks),
            ('v'+'od_content'): vod_content,
            ("vod"+"_play_from"): "$$$".join(play_from_parts),
            ('vod'+'_play_url'): "$$$".join(play_url_parts),
        }
        if type_name:
            vod[('vod_clas'+'s')] = type_name
        return {"list": [vod]}

    def _extract_media(self, text, page_url):
        body = text or ""
        m = re.search(r"const\s+vid\s*=\s*['\"]([^'\"]+)['\"]", body)
        if m:
            return m.group(1).strip()
        m = re.search(
            r"['\"](https?://[^'\"\s<>]+\.(?:m3u8|mp4)[^'\"\s<>]*)['\"]",
            body,
        )
        if m:
            return m.group(1).strip()
        m = re.search(
            r"['\"](/[^'\"\s<>]+\.(?:m3u8|mp4)[^'\"\s<>]*)['\"]",
            body,
        )
        if m:
            parts = page_url.split("/", 3)
            if len(parts) > 2:
                origin = parts[0] + "//" + parts[2]
            else:
                origin = ""
            return origin + m.group(1).strip()
        return ""

    async def _resolve_playpage(self, url):
        for via_proxy in (True, False):
            if via_proxy:
                fetch_url = self._api_proxy(url)
                timeout_ms = None
            else:
                fetch_url = url
                timeout_ms = 5_000
            try:
                res = (await self._fetch(
                    fetch_url, referer=self.siteUrl + "/", timeout_ms=timeout_ms
                ))
            except Exception:
                continue
            if res.get("code", 0) != 200:
                continue
            media = self._extract_media(res.get("text", ""), url)
            if media:
                return (await self._resolve_media(media))
        return {"parse": 1, "url": url}

    async def _resolve_media(self, url):
        target = str(url or "").strip()
        if not target:
            return {"parse": 0, "url": "", "msg": "未找到播放地址"}
        if self.isVideoFormat(target):
            headers = {
                ("U"+"ser-Agent"): self._ua,
                "Referer": self.siteUrl + "/",
                "Origin": self.siteUrl,
            }
            result = {
                "parse": 0,
                "url": target,
                "header": headers,
            }
            lower = target.lower()
            if (
                ".m3u8" not in lower
                and ".mp4" not in lower
                and ".mkv" not in lower
                and ".avi" not in lower
                and ".flv" not in lower
                and ".mov" not in lower
                and ".ts" not in lower
            ):
                result["format"] = "hls"
            return result
        return (await self._resolve_playpage(target))

    async def playerContent(self, flag, id, vipFlags):
        if not isinstance(vipFlags, list):
            vipFlags = []
        raw = str(id or "").strip()
        if not raw:
            return {"parse": 0, "url": "", "msg": "选集编号无效"}
        if "@@@" in raw:
            api_id = raw.split("@@@", 1)[0].strip()
            try:
                video = (await self._video_for_id(api_id))
            except Exception:
                return {"parse": 0, "url": "", "msg": "相关影片暂无播放地址"}
            parsed = self._split_lines(video.get("playFrom"), video.get("playUrl"))
            if not parsed or not parsed[0][1]:
                return {"parse": 0, "url": "", "msg": "相关影片暂无播放地址"}
            return (await self._resolve_media(parsed[0][1][0][1]))
        if raw.startswith("http://") or raw.startswith("https://"):
            return (await self._resolve_media(raw))
        return {"parse": 0, "url": "", "msg": "选集地址无效"}

    async def proxy(self, params):
        ptype = str(params.get("type") or "")
        url = str(params.get("url") or "")
        if ptype != "img" or not url:
            return [404, ("text/pla"+"in"), b"not found"]
        res = (await self._fetch(url, referer=self.siteUrl + "/"))
        raw = res.get("bytes", b"")
        if res.get("code", 0) != 200 or not raw:
            return [502, ('text/pla'+'in'), b"upstream error"]
        if len(raw) > 20 * 1_024 * 0x400:
            return [502, ('t'+'ext/plain'), b"too large"]
        mime = ""
        if raw.startswith(b"\xff\xd8\xff"):
            mime = ('image/j'+'peg')
        elif raw.startswith(b"\x89PNG"):
            mime = ("image"+"/png")
        elif raw.startswith(b"GIF8"):
            mime = ('ima'+'ge/gif')
        elif raw[:4] == b"RIFF" and raw[8:12] == b"WEBP":
            mime = ("imag"+"e/webp")
        if not mime:
            return [502, ('te'+'xt/plain'), b"bad image"]
        return [200, mime, raw]

    def isVideoFormat(self, url):
        lower = str(url or "").lower()
        for ext in (".m3u8", ".mp4", ".mkv", ".avi", ".flv", ".mov", ".ts"):
            if ext in lower:
                return True
        return False

    def manualVideoCheck(self):
        return False

    def liveContent(self, url):
        return {"list": []}

    def destroy(self):
        self.options = {}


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
        await _log("info", "[xigua][home] from=%s" % (context or {}).get("from", "web"))
        result = await _maybe_await(sp.homeContent(True))
        if not isinstance(result, dict):
            result = {"class": []}
        try:
            videos = await _maybe_await(sp.homeVideoContent())
        except Exception as e:
            # 首页推荐拉不到时保留静态分类，不要整页变空
            await _log("error", "[xigua][home] 推荐失败（保留分类）: %s" % e)
            videos = {}
        if isinstance(videos, dict) and videos.get("list"):
            result["list"] = videos["list"]
        else:
            result.setdefault("list", [])
        result.setdefault("filters", {})
        return result
    except Exception as e:
        await _log("error", "[xigua][home] 失败: %s" % e)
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
        await _log("info", "[xigua][category] categoryId=%s, page=%s" % (tid, page))
        result = await _maybe_await(sp.categoryContent(tid, str(page), True, _filters(p)))
        return _normalize_page(result, page)
    except Exception as e:
        await _log("error", "[xigua][category] 失败: %s" % e)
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
        await _log("info", "[xigua][detail] videoId=%s" % ids[0])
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
        await _log("error", "[xigua][detail] 失败: %s" % e)
        return {"list": []}


async def search(params, context):
    page = _page(params)
    try:
        sp = _get_spider()
        p = params or {}
        keyword = str(p.get("keyword") or p.get("wd") or p.get("key") or "").strip()
        if not keyword:
            return {"list": [], "page": page, "pagecount": 0, "total": 0}
        await _log("info", "[xigua][search] keyword=%s, page=%s" % (keyword, page))
        result = await _maybe_await(sp.searchContent(keyword, False, str(page)))
        return _normalize_page(result, page)
    except Exception as e:
        await _log("error", "[xigua][search] 失败: %s" % e)
        return {"list": [], "page": page, "pagecount": 0, "total": 0}


async def play(params, context):
    p = params or {}
    flag = str(p.get("flag") or p.get("source") or "play")
    try:
        sp = _get_spider()
        play_id = str(p.get("playId") or p.get("id") or p.get("url") or "")
        if not play_id:
            raise ValueError("playId 不能为空")
        await _log("info", "[xigua][play] playId=%s, flag=%s" % (play_id[:80], flag))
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
        await _log("error", "[xigua][play] 失败: %s" % e)
        return {"urls": [], "flag": flag, "header": {}, "parse": 0}


if __name__ == "__main__":
    run({"home": home, "category": category, "detail": detail, "search": search, "play": play})
