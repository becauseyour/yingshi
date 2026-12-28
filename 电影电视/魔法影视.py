# -*- coding: utf-8 -*-
# @name 魔法影视
# @version 1.1.0
# @downloadURL https://raw.githubusercontent.com/becauseyour/yingshi/main/电影电视/魔法影视.py
# @description 魔法影视（OmniBox 适配版）：源自 FongMi v1.1.0，home/category/detail/search/play handler；不使用新版 SDK 已移除的方法
import re
import json
import gzip
import zlib
import time
import urllib.parse
from urllib.parse import quote, urlsplit

from spider_runner import OmniBox, run

TIMEOUT_MS = 0X1F40
PAGE_SIZE = 20
COUNT_RE = re.compile(r"共\s*\d+\s*(?:集|首|部|个|条|话|片段)|解析汇聚")


def format_remarks(brand="蝴蝶影视", meta=""):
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

    async def req(self, url, options=None):
        options = options or {}
        headers = {}
        for k, v in (options.get("headers") or {}).items():
            # 交给宿主处理压缩/连接，避免 body 已解码但头里还写着 gzip
            if str(k).lower() in ("accept-encoding", "connection", "content-length", "host"):
                continue
            headers[k] = v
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
            if isinstance(data, dict):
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


class Spider:
    def __init__(self):
        self.net = _OmniNet()
        self.siteName = "魔法影视"
        self.siteUrl = "https://movie.mofaxi.cn"
        self.cmsApi = ('https:'+'//api.wsyzy.net/api.php/provide/vod')
        self.mfSalt = ("mfys-api"+"-guard-v1")
        self.mfClient = "web"
        self.referer = "https://movie.mofaxi.cn/"
        self.brandName = "蝴蝶影视"
        self.brandActor = "🦋 TG群: @tvshare23"
        self.brandDirector = "🦋 蝴蝶影视"
        self.lineName = "🦋 蝴蝶专线"
        self._ua = ('M'+'ozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36')
        self.options = {}
        self.classes = [
            (('6'+',7,8,9,10,11,12'), "电影"),
            (("13,"+"14,15,16,17,18,23"), "电视剧"),
            (('25,'+'26,27,28'), "综艺"),
            (('29,30,31'+',44,45'), "动漫"),
            ("39", "动画片"),
            (("54,64,6"+"5,66,67,68,69,73"), "短剧"),
            ("62", "4K电影"),
            ("70", "邵氏电影"),
            ("71", "Netflix电影"),
            ("72", "Netflix剧集")
        ]
        # 官方站 search_api 配置的直连采集接口（l98.cn 聚合搜索已 502）
        self.searchSources = [
            "https://api.ffzyapi.com/api.php/provide/vod/from/ffm3u8/",
            "https://caiji.xgzyapi.com/api.php/provide/vod/from/xiguam3u8/",
            "https://caiji.dyttzyapi.com/api.php/provide/vod/from/dyttm3u8/",
            "https://cj.rycjapi.com/api.php/provide/vod/from/rym3u8/",
            "https://bf.xoxowin86cisyap.com/api.php/provide/vod/",
        ]
        self.adRe = re.compile(r"(访问新站|请访问|新站|广告|公告)")

    def init(self, extend=""):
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
        return None

    def isVideoFormat(self, url):
        path = urlsplit(str(url or "")).path.lower()
        return path.endswith((".m3u8", ".mpd", ".mp4", ".mkv", ".flv", ".mp3", ".m4a", ".aac"))

    def manualVideoCheck(self):
        return False

    def destroy(self):
        self.options = {}
        return None

    def _decode_body(self, resp):
        raw = resp.get("content") or b""
        if isinstance(raw, str):
            raw = raw.encode("utf-8", "ignore")
        resp_headers = resp.get("headers") or {}
        enc = ""
        if isinstance(resp_headers, dict):
            enc = resp_headers.get(('C'+'ontent-Encoding')) or resp_headers.get(("con"+"tent-encoding")) or ""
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
        return raw

    async def _fetch(self, url, headers=None, data=None):
        h = {("User-"+"Agent"): self._ua, ('Accept'+'-Encoding'): ("gzip, de"+"flate")}
        if headers:
            h.update(headers)
        options = {"headers": h, "timeout": TIMEOUT_MS, "buffer": 3, "cookie": True}
        if data is not None:
            options["method"] = "POST"
            options["body"] = list(data)
        try:
            resp = (await self.net.req(url, options))
        except Exception:
            return ""
        if resp.get("error"):
            return ""
        if int(resp.get("code") or 0) != 200:
            return ""
        return self._decode_body(resp).decode("utf-8", errors="ignore")

    async def _fetch_json(self, url, headers=None, data=None):
        for attempt in range(2):
            text = (await self._fetch(url, headers=headers, data=data))
            if not text:
                continue
            try:
                parsed = json.loads(text)
                if isinstance(parsed, dict):
                    return parsed
            except Exception:
                pass
        return {}

    def _mf_sign(self, method, path, ts):
        s = self.mfSalt + "|" + str(method).upper() + "|" + path + "|" + str(ts)
        h = 0X811C9DC5
        for ch in s:
            h ^= ord(ch)
            h = (h * 16777619) & 4294967295
        if h == 0:
            return "0"
        digits = ('0'+'123456789abcdefghijklmnopqrstuvwxyz')
        out = ""
        n = h
        while n > 0:
            out = digits[n % 36] + out
            n //= 36
        return out

    async def _api_signed(self, method, path_qs, body_obj=None):
        qpos = path_qs.find("?")
        pathname = path_qs[:qpos] if qpos >= 0 else path_qs
        ts = int(time.time() * 1000)
        headers = {
            ("Use"+"r-Agent"): self._ua,
            "Referer": self.referer,
            "Accept": ('app'+'lication/json, text/plain, */*'),
            "X-MF-TS": str(ts),
            ('X-MF-Sig'+'n'): self._mf_sign(method, pathname, ts),
            ("X-MF-Cl"+"ient"): self.mfClient
        }
        if method == "GET":
            return (await self._fetch_json(self.siteUrl + path_qs, headers=headers))
        headers[('Cont'+'ent-Type')] = ("applic"+"ation/json")
        data = json.dumps(body_obj or {}).encode("utf-8")
        return (await self._fetch_json(self.siteUrl + path_qs, headers=headers, data=data))

    async def _cms_query(self, params):
        qs = urllib.parse.urlencode(params, quote_via=quote)
        return (await self._fetch_json(self.cmsApi + "/?" + qs, headers={"Referer": self.referer}))

    def _pic_fix(self, u):
        s = str(u or "")
        if s.startswith("//"):
            return "https:" + s
        return s

    def _card(self, v, api, ratio):
        if not isinstance(v, dict):
            return None
        vid = str(v.get("vod_id")) if v.get("vod_id") is not None else ""
        title = str(v.get("vod_name") or "")
        if not vid or not title:
            return None
        return {
            "vod_id": (api + "|" + vid) if api else vid,
            "vod_name": title,
            "vod_pic": self._pic_fix(v.get("vod_pic") or ""),
            ("vod_rema"+"rks"): format_remarks(self.brandName, v.get(('vod_r'+'emarks')) or ""),
            "style": {"type": "rect", "ratio": ratio}
        }

    def _cards(self, data, api, ratio):
        out = []
        if isinstance(data, dict) and isinstance(data.get("list"), list):
            for row in data["list"]:
                card = self._card(row, api, ratio)
                if card:
                    out.append(card)
        return out

    def homeContent(self, filter):
        classes = []
        for cid, name in self.classes:
            classes.append({"type_id": cid, ('ty'+'pe_name'): name})
        return {"class": classes}

    async def homeVideoContent(self):
        data = (await self._cms_query({"ac": "detail", "pg": 1}))
        return {"list": self._cards(data, "", 0.7)}

    def _page_num(self, pg):
        try:
            page = int(pg)
        except Exception:
            page = 1
        return page if page >= 1 else 1

    def _empty(self, page):
        return {"list": [], "page": page, ("page"+"count"): 1, "limit": PAGE_SIZE, "total": 0}

    def _listing(self, data, page, api, ratio):
        cards = self._cards(data, api, ratio)
        if not cards:
            return self._empty(page)
        try:
            pagecount = int(data.get(('p'+'agecount')) or 0)
        except Exception:
            pagecount = 0
        try:
            total = int(data.get("total") or 0)
        except Exception:
            total = 0
        if pagecount < page:
            pagecount = page
        return {"list": cards, "page": page, ("pag"+"ecount"): pagecount, "limit": PAGE_SIZE, "total": total}

    async def categoryContent(self, tid, pg, filter, extend):
        page = self._page_num(pg)
        data = (await self._cms_query({"ac": "detail", "t": str(tid or ""), "pg": page}))
        return self._listing(data, page, "", 0.7)

    async def _search_one(self, api, kw, page):
        qs = urllib.parse.urlencode(
            {"ac": "detail", "wd": kw, "pg": page}, quote_via=quote
        )
        j = await self._fetch_json(api + "?" + qs, headers={"Referer": self.referer})
        data = j.get("list") if isinstance(j, dict) else None
        return data if isinstance(data, list) else []

    async def searchContent(self, key, quick, pg="1"):
        page = self._page_num(pg)
        kw = str(key or "").strip()
        if not kw:
            return self._empty(page)
        seen = set()
        merged = []
        for api in self.searchSources:
            data = (await self._search_one(api, kw, page))
            for v in data:
                if not isinstance(v, dict):
                    continue
                name = str(v.get("vod_name") or "").strip()
                raw_vid = str(v.get("vod_id")) if v.get("vod_id") is not None else ""
                if not raw_vid or not name:
                    continue
                if kw not in name:
                    continue
                if self.adRe.search(name):
                    continue
                dedupe = name + "|" + raw_vid.split("|")[-1]
                if dedupe in seen:
                    continue
                seen.add(dedupe)
                merged.append((0 if name == kw else 1, v, api))
        merged.sort(key=lambda x: x[0])
        items = []
        for _, v, api in merged:
            card = self._card(v, api, 0.71)
            if card:
                items.append(card)
        if not items:
            return self._empty(page)
        return {"list": items, "page": page, ('pageco'+'unt'): page + 1, "limit": PAGE_SIZE, "total": 0}

    def _strip_html(self, text):
        t = str(text or "")
        t = re.sub(r"<[^>]+>", "", t)
        t = t.replace("&nbsp;", " ").replace("&amp;", "&").replace("&lt;", "<").replace("&gt;", ">").replace("&quot;", '"')
        return t.strip()

    def _brand_block(self):
        rule = ""
        for _ in range(28):
            rule += "━"
        return [
            "🦋 蝴蝶影视交流群: @tvshare23",
            "当前主站: %s" % self.siteUrl,
            rule
        ]

    def _summary_field(self, value):
        text = re.sub(r"\s+", " ", str(value or "")).strip()
        return text.replace("导演", "导·演")

    def _clean_intro(self, raw):
        lines = []
        for line in str(raw or "").splitlines():
            t = re.sub(r"\s+", " ", line).strip()
            if not t:
                continue
            if "导演" in t:
                continue
            if COUNT_RE.search(t):
                continue
            lines.append(t)
        body = re.sub(r"\s+", " ", " ".join(lines)).strip()
        if not body:
            return ""
        if "导演" in body or COUNT_RE.search(body):
            return ""
        return body

    def _structured_body(self, parts):
        clean = []
        for p in parts:
            t = self._summary_field(p)
            if t:
                clean.append(t)
        body = " · ".join(clean)
        while body and ("导演" in body or COUNT_RE.search(body)):
            segs = body.split(" · ")
            kept = [s for s in segs if "导演" not in s and not COUNT_RE.search(s)]
            if len(kept) == len(segs):
                break
            body = " · ".join(kept)
        if "导演" in body or COUNT_RE.search(body):
            return ""
        return body

    def _content(self, intro_raw, parts):
        lines = self._brand_block()
        body = self._clean_intro(intro_raw)
        if not body:
            body = self._structured_body(parts)
        if body:
            lines.append(body)
        return "\n".join(lines)

    async def _detail(self, video_id):
        raw = str(video_id or "").strip()
        if not raw:
            raise ValueError("未找到该视频")
        api = ""
        vid = raw
        cut = raw.find("|")
        if cut >= 0:
            api = raw[:cut]
            vid = raw[cut + 1:]
        v = None
        if api and api.startswith("http"):
            qs = urllib.parse.urlencode({"ac": "detail", "ids": vid}, quote_via=quote)
            data = await self._fetch_json(api + "?" + qs, headers={"Referer": self.referer})
            lst = data.get("list") if isinstance(data, dict) else None
            if isinstance(lst, list) and lst:
                v = lst[0]
            if not v:
                raise RuntimeError("魔法影视搜索源详情无数据")
        elif api:
            last_msg = ""
            for attempt in range(2):
                if v:
                    break
                j = (await self._api_signed("POST", ("/api/det"+"ail"), {"api": api, "ids": vid}))
                d = j.get("data") if isinstance(j, dict) else None
                if isinstance(d, dict) and d.get("vod_name"):
                    v = d
                elif isinstance(j, dict) and j.get("message"):
                    last_msg = str(j.get("message"))
            if not v:
                raise RuntimeError("魔法影视签名详情接口异常：%s" % (last_msg[:120] if last_msg else "无数据"))
        else:
            data = (await self._cms_query({"ac": "detail", "ids": vid}))
            lst = data.get("list") if isinstance(data, dict) else None
            if not isinstance(lst, list):
                raise RuntimeError("魔法影视 CMS 详情接口异常")
            if not lst:
                raise ValueError("未找到该视频")
            v = lst[0]
        if not str(v.get("vod_name") or ""):
            raise RuntimeError("魔法影视详情无标题，接口异常")
        is4k = (not api) and v.get("type_id") is not None and str(v.get("type_id")) == "62"
        froms = str(v.get(("v"+"od_play_from")) or "").split("$$$")
        groups = str(v.get(('v'+'od_play_url')) or "").split("$$$")
        play_from = []
        play_url = []
        for si, group in enumerate(groups):
            if not group:
                continue
            sname = froms[si] if si < len(froms) and froms[si] else ("线路%s" % (si + 1))
            parts = []
            for ei, seg in enumerate(group.split("#")):
                if not seg:
                    continue
                di = seg.find("$")
                if di >= 0:
                    ename = seg[:di]
                    eurl = seg[di + 1:]
                else:
                    ename = str(ei + 1)
                    eurl = seg
                if not eurl:
                    continue
                ename = ename.replace("$", "").replace("#", "").strip() or str(ei + 1)
                value = json.dumps({"u": eurl, "k4": 1 if is4k else 0}, separators=(",", ":"))
                parts.append("%s$%s" % (ename, value))
            if parts:
                play_from.append(sname)
                play_url.append("#".join(parts))
        if not play_from:
            raise RuntimeError("魔法影视详情无播放线路，接口异常")
        syn = self._strip_html(v.get(('v'+'od_blurb')) or v.get(("vod"+"_content")) or "")
        cls = str(v.get(('typ'+'e_name')) or v.get(('vod_clas'+'s')) or "")
        parts = ["标题：%s" % str(v.get("vod_name") or "")]
        if cls:
            parts.append("分类：%s" % cls)
        froms_clean = [f for f in froms if f]
        if froms_clean:
            parts.append("片源：%s" % " / ".join(froms_clean))
        parts.append("编号：%s" % vid)
        poster = self._pic_fix(v.get("vod_pic") or "")
        vod = {
            "vod_id": raw,
            "vod_name": str(v.get("vod_name") or ""),
            "vod_pic": poster,
            "vod_bg": poster,
            ("vod_bac"+"kground"): poster,
            ('vod_'+'banner'): poster,
            "vod_year": str(v.get("vod_year") or ""),
            ("vod_ac"+"tor"): self.brandActor,
            ("vod_dire"+"ctor"): self.brandDirector,
            ('vod_r'+'emarks'): format_remarks(self.brandName, v.get(('vo'+'d_remarks')) or ""),
            ("vod_"+"content"): self._content(syn, parts),
            ('v'+'od_play_from'): "$$$".join(play_from),
            ("vod"+"_play_url"): "$$$".join(play_url),
            ("type_"+"name"): cls
        }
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

    async def _probe_head(self, url):
        headers = {
            ('User-A'+'gent'): self._ua,
            "Referer": self.referer,
            ("Accept-E"+"ncoding"): "identity",
            "Range": ("b"+"ytes=0-65535")
        }
        try:
            resp = (await self.net.req(url, {"headers": headers, "timeout": TIMEOUT_MS, "buffer": 3, "cookie": True}))
        except Exception:
            return b""
        if resp.get("error"):
            return b""
        if int(resp.get("code") or 0) not in (200, 206):
            return b""
        return self._decode_body(resp)[:65536]

    def _play_result(self, url, headers, proven_mp4=False):
        path = urlsplit(str(url or "")).path.lower()
        result = {"parse": 0, "url": url, "header": headers}
        if not proven_mp4 and not path.endswith((".m3u8", ".mp4", ".flv", ".ts", ".mkv", ".avi", ".mov", ".m4v", ".mpd")):
            result["format"] = "hls"
        return result

    async def playerContent(self, flag, id, vipFlags):
        if not isinstance(vipFlags, list):
            vipFlags = []
        text = str(id or "")
        url = text
        if text.startswith("{"):
            try:
                parsed = json.loads(text)
                if isinstance(parsed, dict):
                    url = str(parsed.get("u") or "")
            except Exception:
                url = text
        else:
            di = url.find("$")
            if di >= 0 and "://" not in url[:di]:
                url = url[di + 1:]
        full = url
        if full.startswith("/"):
            full = self.siteUrl + full
        headers = {('U'+'ser-Agent'): self._ua, "Referer": self.referer}
        if not full.startswith("http"):
            return {"parse": 0, "url": full, "header": headers, "msg": "播放地址无效"}
        path = urlsplit(full).path.lower()
        if path.endswith(".m3u8"):
            return self._play_result(full, headers)
        if re.search(r"\.(mp4|flv|mkv|avi|ts|mov|m4v)$", path):
            return self._play_result(full, headers)
        head = (await self._probe_head(full))
        if head:
            text_head = head.decode("utf-8", errors="ignore")
            stripped = text_head.lstrip()
            if stripped.startswith("#EXTM3U"):
                for line in stripped.split("\n"):
                    t = line.strip()
                    if t and not t.startswith("#"):
                        if t.startswith("http") or t.startswith("/"):
                            return self._play_result(full, headers)
                        return {"parse": 0, "url": "", "header": headers, "msg": "播放列表分片为相对地址，无法直连"}
                return {"parse": 0, "url": "", "header": headers, "msg": "播放列表为空"}
            if b"ftyp" in head[:32]:
                token = full.rstrip("/").split("/")[-1]
                j = (await self._api_signed("GET", ('/ap'+'i/tvbox/resolve/') + token, None))
                real = str(j.get("url") or "") if isinstance(j, dict) else ""
                if real:
                    if real.startswith("/"):
                        real = self.siteUrl + real
                    return self._play_result(real, headers)
                return self._play_result(full, headers, proven_mp4=True)
        return self._play_result(full, headers)

    def action(self, action):
        return {"msg": "ok"}

    def liveContent(self, url=""):
        return ""

    def proxy(self, params):
        return [404, ("t"+"ext/plain; charset=utf-8"), ("Pr"+"oxy not configured")]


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
        await _log("info", "[home] from=%s" % (context or {}).get("from", "web"))
        result = sp.homeContent(True)
        if not isinstance(result, dict):
            result = {"class": []}
        videos = await sp.homeVideoContent()
        if isinstance(videos, dict) and videos.get("list"):
            result["list"] = videos["list"]
        else:
            result.setdefault("list", [])
        result.setdefault("filters", {})
        return result
    except Exception as e:
        await _log("error", "[home] 失败: %s" % e)
        return {"class": [], "list": [], "filters": {}}


async def category(params, context):
    page = _page(params)
    try:
        sp = _get_spider()
        p = params or {}
        tid = str(p.get("categoryId") or p.get("tid") or p.get("type_id") or "").strip()
        if not tid:
            classes = (sp.homeContent(False) or {}).get("class") or []
            if classes:
                tid = str(classes[0].get("type_id") or "")
        await _log("info", "[category] categoryId=%s, page=%s" % (tid, page))
        result = await sp.categoryContent(tid, str(page), True, _filters(p))
        return _normalize_page(result, page)
    except Exception as e:
        await _log("error", "[category] 失败: %s" % e)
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
        await _log("info", "[detail] videoId=%s" % ids[0])
        raw = await sp.detailContent(ids)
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
        await _log("error", "[detail] 失败: %s" % e)
        return {"list": []}


async def search(params, context):
    page = _page(params)
    try:
        sp = _get_spider()
        p = params or {}
        keyword = str(p.get("keyword") or p.get("wd") or p.get("key") or "").strip()
        if not keyword:
            return {"list": [], "page": page, "pagecount": 0, "total": 0}
        await _log("info", "[search] keyword=%s, page=%s" % (keyword, page))
        result = await sp.searchContent(keyword, False, str(page))
        return _normalize_page(result, page)
    except Exception as e:
        await _log("error", "[search] 失败: %s" % e)
        return {"list": [], "page": page, "pagecount": 0, "total": 0}


async def play(params, context):
    p = params or {}
    flag = str(p.get("flag") or p.get("source") or "play")
    try:
        sp = _get_spider()
        play_id = str(p.get("playId") or p.get("id") or p.get("url") or "")
        if not play_id:
            raise ValueError("playId 不能为空")
        await _log("info", "[play] playId=%s, flag=%s" % (play_id[:80], flag))
        raw = await sp.playerContent(flag, play_id, [])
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
        await _log("error", "[play] 失败: %s" % e)
        return {"urls": [], "flag": flag, "header": {}, "parse": 0}


if __name__ == "__main__":
    run({"home": home, "category": category, "detail": detail, "search": search, "play": play})
