# -*- coding: utf-8 -*-
# @name 看看鸭
# @version 1.0.3
# @downloadURL https://raw.githubusercontent.com/becauseyour/yingshi/main/电影电视/看看鸭.py
# @description 看看鸭（OmniBox 适配版）：源自 FongMi v1.1.0，home/category/detail/search/play handler；自生成会话标识过人机验证，不依赖宿主回传 Set-Cookie；不使用新版 SDK 已移除的方法
import base64
import json
import random
import re
import time
import urllib.parse
import uuid

from spider_runner import OmniBox, run

BRAND_NAME = "小七影视"
BRAND_ACTOR = "小七影视"
BRAND_DIRECTOR = "小七影视"
TG_GROUP = ""
BASE = ('ht'+'tps://www.kankanya.me')
HOST = ('www.kank'+'anya.me')
UA = ("Mozilla"+"/5.0 (iPhone; CPU iPhone OS 16_1_2 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/16.1 Mobile/15E148 Safari/604.1")
VERIFY_CHARS = ('P'+'Xhw7UT1B0a9kQDKZsjIASmOezxYG4CHo5Jyfg2b8FLpEvRr3WtVnlqMidu6cN')
PAGE_SIZE = 40
SEARCH_PAGE_SIZE = 16
TIMEOUT_MS = 8000

CLASSES = [
    {
        "type_id": "dianying",
        ('t'+'ype_name'): "电影"
    },
    {
        "type_id": "juji",
        ("typ"+"e_name"): "剧集"
    },
    {
        "type_id": "zongyi",
        ('typ'+'e_name'): "综艺"
    },
    {
        "type_id": "dongman",
        ('type_nam'+'e'): "动漫"
    },
]

FILTER_DATA = {
    "dianying": {
        "area": [
            "大陆",
            "香港",
            "台湾",
            "美国",
            "日本",
            "韩国",
            "英国",
            "法国",
            "德国",
            "泰国",
            "印度",
            "意大利",
            "西班牙",
            "加拿大",
            "其他"
        ],
        "class": [
            "剧情",
            "喜剧",
            "动作",
            "爱情",
            "科幻",
            "悬疑",
            "惊悚",
            "恐怖",
            "犯罪",
            "古装",
            "武侠",
            "战争",
            "历史",
            "奇幻",
            "动画",
            "冒险",
            "儿童",
            "文艺",
            "青春",
            "运动",
            "农村",
            "警匪",
            "枪战",
            "网络电影",
            "微电影",
            "经典"
        ],
        "lang": [
            "国语",
            "粤语",
            "英语",
            "日语",
            "韩语",
            "法语",
            "德语",
            "闽南语",
            "其它"
        ],
        "year": [
            "2026",
            "2025",
            "2024",
            "2023",
            "2022",
            "2021",
            "2020",
            "2019",
            "2018",
            "2017",
            "2016",
            "2015",
            "2014",
            "2013",
            "2012",
            "2011",
            "2010"
        ],
    },
    "juji": {
        "area": [
            "内地",
            "香港",
            "台湾",
            "日本",
            "韩国",
            "美国",
            "英国",
            "泰国",
            "新加坡",
            "其他"
        ],
        "class": [
            "剧情",
            "喜剧",
            "古装",
            "动作",
            "奇幻",
            "犯罪",
            "家庭",
            "战争",
            "历史",
            "商战",
            "情景",
            "乡村",
            "网剧",
            "青春偶像",
            "经典",
            "其他"
        ],
        "lang": [
            "国语",
            "粤语",
            "英语",
            "日语",
            "韩语",
            "闽南语",
            "其它"
        ],
        "year": [
            "2026",
            "2025",
            "2024",
            "2023",
            "2022",
            "2021",
            "2020",
            "2019",
            "2018",
            "2017",
            "2016",
            "2015",
            "2014",
            "2013",
            "2012",
            "2011",
            "2010",
            "2009",
            "2008",
            "2006",
            "2005",
            "2004"
        ],
    },
    "zongyi": {
        "area": [
            "内地",
            "港台",
            "日韩",
            "欧美"
        ],
        "class": [
            "音乐",
            "选秀",
            "访谈",
            "纪实",
            "美食",
            "旅游",
            "生活",
            "游戏互动",
            "求职",
            "情感",
            "财经",
            "曲艺",
            "播报"
        ],
        "lang": [
            "国语",
            "粤语",
            "英语",
            "日语",
            "韩语",
            "闽南语",
            "其它"
        ],
        "year": [
            "2026",
            "2025",
            "2024",
            "2023",
            "2022",
            "2021",
            "2020",
            "2019",
            "2018",
            "2017",
            "2016",
            "2015",
            "2014",
            "2013",
            "2012",
            "2011",
            "2010",
            "2009",
            "2008",
            "2007",
            "2006",
            "2005",
            "2004"
        ],
    },
    "dongman": {
        "area": [
            "国产",
            "日本",
            "欧美",
            "其他"
        ],
        "class": [
            "热血",
            "科幻",
            "搞笑",
            "校园",
            "少年",
            "少女",
            "冒险",
            "动作",
            "推理",
            "机战",
            "战争",
            "情感",
            "励志",
            "亲子",
            "益智",
            "运动",
            "社会",
            "原创",
            "萝莉",
            "其他"
        ],
        "lang": [
            "国语",
            "粤语",
            "英语",
            "日语",
            "韩语",
            "闽南语",
            "其它"
        ],
        "year": [
            "2026",
            "2025",
            "2024",
            "2023",
            "2022",
            "2021",
            "2020",
            "2019",
            "2018",
            "2017",
            "2016",
            "2015",
            "2014",
            "2013",
            "2012",
            "2011",
            "2010",
            "2009",
            "2008",
            "2007",
            "2006",
            "2005",
            "2004"
        ],
    },
}

SLOT_OF = {
    "area": 1,
    "by": 2,
    "class": 3,
    "lang": 4,
    "year": 11
}
FILTER_TITLES = {
    "class": "类型",
    "area": "地区",
    "lang": "语言",
    "year": "年份",
    "by": "排序"
}
BY_OPTIONS = [
    ("", "默认"),
    ("time", "最新"),
    ("hits", "人气"),
    ("score", "评分")
]


def _encrypt(text):
    out = []
    for ch in text:
        idx = VERIFY_CHARS.find(ch)
        code = VERIFY_CHARS[(idx + 3) % 62] if idx >= 0 else ch
        out.append(VERIFY_CHARS[random.randrange(62)] + code + VERIFY_CHARS[random.randrange(62)])
    return base64.b64encode("".join(out).encode("utf-8")).decode("utf-8")


def _clean(text):
    text = re.sub(r"<[^>]+>", " ", text or "")
    text = text.replace("&nbsp;", " ").replace("&amp;", "&").replace("&quot;", '"').replace("&#39;", "'")
    return re.sub(r"\s+", " ", text).strip()


def format_remarks(brand="小七影视", meta=""):
    clean_meta = str(meta or "").strip()
    clean_meta = re.sub(r"[\r\n\t]+", " ", clean_meta).strip()
    if clean_meta:
        return "%s | %s" % (brand, clean_meta)
    return brand


def _brand_content(site_url, body):
    lines = [
        "小七影视",
        "当前主站：" + site_url,
        "━" * 28,
        "━" * 7,
    ]
    if body:
        lines.append(body)
    return "\n".join(lines)


class _OmniNet:
    """原 FongMi self.net.req 的 OmniBox 等价实现。

    入参 options 沿用原脚本写法（headers/method/data/body/timeout 毫秒等），
    返回 {"code", "content", "headers", "error"}，与原脚本的解码逻辑兼容。
    """

    def __init__(self):
        self._cookies = {}
        # 自生成 PHPSESSID（仅内存）：站点采用客户端给的 session id，
        # robot.php 把已验证标记写进该 session；不依赖宿主回传 Set-Cookie
        # （宿主 fetch 常隐藏 set-cookie 头，靠回传存 cookie 会验证死循环）。
        self.session_id = uuid.uuid4().hex[:26]
        self.verified_at = 0

    def rotate_session(self):
        self.session_id = uuid.uuid4().hex[:26]
        self.verified_at = 0

    async def req(self, url, options=None):
        options = options or {}
        headers = {}
        for k, v in (options.get("headers") or {}).items():
            # 交给宿主处理压缩/连接，避免 body 已解码但头里还写着 gzip
            if str(k).lower() in ("accept-encoding", "connection", "content-length", "host"):
                continue
            headers[k] = v
        if not any(str(k).lower() == "cookie" for k in headers):
            jar = dict(self._cookies)
            jar["PHPSESSID"] = self.session_id
            headers["Cookie"] = "; ".join(
                "%s=%s" % (k, v) for k, v in jar.items()
            )
        method = str(options.get("method") or "GET").upper()
        try:
            timeout_ms = int(options.get("timeout") or 0)
        except Exception:
            timeout_ms = 0
        timeout = timeout_ms / 1000.0 if timeout_ms > 100 else (timeout_ms or 12)
        opts = {"method": method, "headers": headers, "timeout": max(8, min(20, timeout)), "cookie": True}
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
                            if ck.strip().upper() != "PHPSESSID":
                                self._cookies[ck.strip()] = cv.strip()
        if isinstance(body, (bytes, bytearray)) and body:
            enc = ""
            if isinstance(resp_headers, dict):
                for hk, hv in resp_headers.items():
                    if str(hk).lower() == "content-encoding":
                        enc = str(hv).lower()
            raw_b = bytes(body)
            try:
                if "gzip" in enc or raw_b[:2] == b"\x1f\x8b":
                    import gzip as _gz
                    body = _gz.decompress(raw_b)
                elif "deflate" in enc:
                    import zlib as _zl
                    try:
                        body = _zl.decompress(raw_b)
                    except Exception:
                        body = _zl.decompress(raw_b, -_zl.MAX_WBITS)
            except Exception:
                body = raw_b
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
        self._cache = {}

    def init(self, extend=""):
        self.extend = extend
        return None

    async def _cookie_header(self):
        try:
            return (await self.net.getCookie(BASE + "/"))
        except Exception:
            return ""

    async def _raw(self, url, data=None, referer=None):
        headers = {
            ("User-Ag"+"ent"): UA,
            "Accept": ('text'+'/html,application/xhtml+xml,*/*')
        }
        if referer:
            headers["Referer"] = referer
        options = {
            "headers": headers,
            "timeout": TIMEOUT_MS,
            "cookie": True
        }
        if data is not None:
            options["method"] = "POST"
            options["postType"] = "form"
            options["data"] = data
        resp = (await self.net.req(url, options))
        if resp.get("error"):
            raise RuntimeError(str(resp.get("error")))
        code = resp.get("code", 0)
        content = resp.get("content", "")
        if isinstance(content, bytes):
            content = content.decode("utf-8", "replace")
        return code, url, content

    def _is_verify(self, text):
        return ("robot."+"php") in text and bool(re.findall(r'encrypt\("([^"]+)"\)', text))

    async def _klog(self, msg):
        try:
            await OmniBox.log("info", "[kankanya] " + msg)
        except Exception:
            pass

    async def _cached(self, url, ttl):
        now = time.time()
        hit = self._cache.get(url)
        if hit and now - hit[1] < ttl:
            return hit[0], hit[2], hit[3]
        status, final, text = (await self._fetch(url))
        # 验证页/空壳不进缓存，避免空结果被缓存成成功
        if not self._is_verify(text) and len(text or "") > 2000:
            self._cache[url] = (status, now, final, text)
        return status, final, text

    async def _solve_verify(self, page_url, text):
        seeds = re.findall(r'encrypt\("([^"]+)"\)', text or "")
        if seeds:
            seed = seeds[-1]
        else:
            seed = base64.b64encode(str(int(time.time())).encode()).decode()
        payload = {"value": _encrypt(page_url), "token": _encrypt(seed)}
        code, _f, resp = await self._raw(BASE + "/robot.php", data=payload, referer=page_url)
        ok = '"ok"' in (resp or "")
        await self._klog("verify POST robot.php status=%s ok=%s" % (code, ok))
        return ok

    async def _fetch(self, url):
        last_err = None
        for attempt in range(2):
            try:
                status, final, text = await self._raw(url)
                break
            except Exception as e:
                last_err = e
                if attempt == 1:
                    raise
        await self._klog("GET %s status=%s len=%s verify=%s" % (url, status, len(text or ""), self._is_verify(text)))
        # 有界重试：同 session 解一次，仍验证则换新 session 再解一次
        for round_no in range(2):
            if not self._is_verify(text):
                self.net.verified_at = time.time()
                return status, final, text
            await self._solve_verify(final, text)
            status, final, text = await self._raw(url)
            await self._klog("after verify round=%s GET %s status=%s len=%s verify=%s" % (round_no, url, status, len(text or ""), self._is_verify(text)))
            if self._is_verify(text) and round_no == 0:
                self.net.rotate_session()
        if self._is_verify(text):
            raise RuntimeError("站点人机验证未通过")
        self.net.verified_at = time.time()
        return status, final, text

    def _parse_cards(self, text):
        items = []
        seen = set()
        for m in re.finditer(r'<a[^>]+href="(/detail/[^"]+\.html)"[^>]*>(.*?)</a>', text, re.S):
            path, block = m.group(1), m.group(2)
            if path in seen:
                continue
            img = re.search(r'data-original="([^"]+)"', block)
            if not img:
                continue
            seen.add(path)
            anchor = m.group(0)
            title = re.search(r'title="([^"]+)"', anchor)
            name = title.group(1) if title else ""
            if not name:
                alt = re.search(r'alt="([^"]+)"', block)
                name = alt.group(1) if alt else ""
            note = re.search(r'module-item-note">([^<]*)<', block)
            items.append({
                "vod_id": path,
                "vod_name": name,
                "vod_pic": img.group(1),
                ('vod_r'+'emarks'): format_remarks("小七影视", note.group(1).strip() if note else ""),
                "style": {
                    "type": "rect",
                    "ratio": 0.75
                }
            })
        return items

    def _filters_for(self, slug):
        data = FILTER_DATA.get(slug)
        if not data:
            return []
        groups = []
        for key in ("class", "area", "lang", "year"):
            values = [{"n": "全部", "v": ""}]
            for v in data[key]:
                values.append({"n": v, "v": v})
            groups.append({
                "key": key,
                "name": FILTER_TITLES[key],
                "value": values
            })
        by_values = [{"n": n, "v": v} for v, n in BY_OPTIONS]
        groups.append({
            "key": "by",
            "name": FILTER_TITLES["by"],
            "value": by_values
        })
        return groups

    def homeContent(self, filter):
        classes = [dict(c) for c in CLASSES]
        result = {"class": classes}
        if filter:
            filters = {}
            for cls in CLASSES:
                filters[cls["type_id"]] = self._filters_for(cls["type_id"])
            result["filters"] = filters
        return result

    async def homeVideoContent(self):
        try:
            status, final, text = (await self._fetch(BASE + "/"))
            items = self._parse_cards(text)[:36]
            if not items:
                # 首页空壳时用电影分类第 1 页兜底（不缓存空结果）
                _s, _f, ctext = await self._fetch(self._show_url("dianying", 1, {}))
                items = self._parse_cards(ctext)[:36]
            return {"list": items}
        except Exception as err:
            return {"list": [], "msg": "首页加载失败：%s" % err}

    def _clean_filter(self, slug, filt):
        data = FILTER_DATA.get(slug) or {}
        allowed = {}
        for key in ("class", "area", "lang", "year"):
            allowed[key] = set(data.get(key) or [])
        allowed["by"] = set(v for v, n in BY_OPTIONS)
        name2value = {}
        for key, values in allowed.items():
            for v in values:
                name2value[(key, v)] = v
        for v, n in BY_OPTIONS:
            name2value[("by", n)] = v
        clean = {}
        for key, value in (filt or {}).items():
            value = str(value or "")
            if not value:
                continue
            if value in allowed.get(key, set()):
                clean[key] = value
            elif (key, value) in name2value:
                clean[key] = name2value[(key, value)]
        return clean

    def _show_url(self, slug, page, filt):
        parts = [slug] + [""] * 11
        for key, slot in SLOT_OF.items():
            value = str((filt or {}).get(key) or "")
            if value:
                parts[slot] = value
        if int(page or 1) > 1:
            parts[8] = str(page)
        return BASE + "/show/" + "-".join(urllib.parse.quote(p, safe="") for p in parts) + ".html"

    def _pagecount(self, text, slug):
        best = 1
        for href in re.findall(r'href="(/show/[^"]+)"', text):
            parts = urllib.parse.unquote(href)[len("/show/"):-len(".html")].split("-")
            if len(parts) == 12 and parts[0] == slug and parts[8].isdigit():
                best = max(best, int(parts[8]))
        return best

    def _search_pagecount(self, text, keyword):
        best = 1
        enc = urllib.parse.quote(str(keyword or ""))
        prefix = "/search/" + enc + "-"
        for href in re.findall(r'href="(/search/[^"]+)"', text):
            if not href.startswith(prefix):
                continue
            m = re.search(r"-(\d+)-+\.html$", href)
            if m:
                best = max(best, int(m.group(1)))
        return best

    def _page_result(self, items, page, page_size, pagecount=0):
        count = len(items)
        if count == 0:
            return {
                "list": [],
                "page": page,
                ('pa'+'gecount'): 1,
                "limit": page_size,
                "total": 0
            }
        known = pagecount if pagecount and pagecount >= 1 else 0
        if count >= page_size:
            if known:
                pc = known
                total = 0
            else:
                pc = page + 1
                total = 0
        else:
            if known and known >= page:
                pc = known
            else:
                pc = page
            if pc == page:
                total = (page - 1) * page_size + count
            else:
                total = 0
        return {
            "list": items,
            "page": page,
            ("page"+"count"): pc,
            "limit": page_size,
            "total": total
        }

    async def categoryContent(self, tid, pg, filter, extend):
        slug = str(tid or "")
        try:
            page = int(pg)
        except Exception:
            page = 1
        if page < 1:
            page = 1
        try:
            ext = extend if isinstance(extend, dict) else {}
            merged = dict(ext) if ext else (filter if isinstance(filter, dict) else {})
            status, final, text = (await self._cached(self._show_url(slug, page, self._clean_filter(slug, merged)), 300))
            items = self._parse_cards(text)
            if not items:
                self._cache.pop(self._show_url(slug, page, self._clean_filter(slug, merged)), None)
            pagecount = self._pagecount(text, slug)
            if page > pagecount:
                pagecount = page
            return self._page_result(items, page, PAGE_SIZE, pagecount)
        except Exception as err:
            return {
                "list": [],
                "page": page,
                ('p'+'agecount'): 1,
                "limit": PAGE_SIZE,
                "total": 0,
                "msg": "分类加载失败：%s" % err
            }

    async def searchContent(self, key, quick, pg="1"):
        keyword = str(key or "").strip()
        try:
            page = int(str(pg))
        except Exception:
            page = 1
        if page < 1:
            page = 1
        if not keyword:
            return {
                "list": [],
                "page": page,
                ("pag"+"ecount"): 1,
                "limit": SEARCH_PAGE_SIZE,
                "total": 0
            }
        try:
            url = BASE + "/search/" + urllib.parse.quote(keyword) + "-" * 10 + str(page) + "-" * 3 + ".html"
            status, final, text = (await self._fetch(url))
            items = self._parse_cards(text)
            pagecount = self._search_pagecount(text, keyword)
            if page > pagecount:
                pagecount = page
            return self._page_result(items, page, SEARCH_PAGE_SIZE, pagecount)
        except Exception as err:
            return {
                "list": [],
                "page": page,
                ("pagec"+"ount"): 1,
                "limit": SEARCH_PAGE_SIZE,
                "total": 0,
                "msg": "搜索失败：%s" % err
            }

    async def _detail(self, video_id):
        cid = str(video_id or "").strip()
        if not cid:
            raise RuntimeError("内容标识无效")
        url = cid if cid.startswith("http") else BASE + (cid if cid.startswith("/") else "/" + cid)
        status, final, text = (await self._cached(url, 600))
        h1 = re.search(r"<h1[^>]*>([^<]+)</h1>", text)
        if h1:
            name = h1.group(1).strip()
        else:
            t = re.search(r"<title>([^<]+)</title>", text)
            name = re.split(r"详情介绍|在线观看|[-_]", t.group(1))[0].strip() if t else ""
        poster = ""
        pm = re.search(r'module-info-poster.*?<img[^>]+data-original="([^"]+)"', text, re.S)
        if pm:
            poster = pm.group(1)
        meta = {}
        for m in re.finditer(r'module-info-item-title">([^<]+)</span>\s*<div class="module-info-item-content">(.*?)</div>', text, re.S):
            meta[m.group(1).replace("：", "").strip()] = _clean(m.group(2)).rstrip("/").strip()
        synopsis = ""
        for m in re.finditer(r'<div class="module-info-content">(.*?)</div>', text, re.S):
            block = _clean(m.group(1))
            if len(block) > len(synopsis):
                synopsis = block
        groups = {}
        order = []
        for m in re.finditer(r'<a[^>]+href="(/play/[^"]+\.html)"[^>]*>(.*?)</a>', text, re.S):
            path, inner = m.group(1), m.group(2)
            seg = re.search(r'-(\d+)-(\d+)\.html$', path)
            if not seg:
                continue
            sid = seg.group(1)
            ep_name = _clean(inner) or ("第%s集" % seg.group(2))
            ep_name = re.sub(r"[$#]", "", ep_name).strip() or ("第%s集" % seg.group(2))
            if sid not in groups:
                groups[sid] = []
                order.append(sid)
            if not any(e["id"] == path for e in groups[sid]):
                groups[sid].append({"name": ep_name, "id": path})
        if not order:
            raise RuntimeError("详情页未找到播放地址")
        related = []
        rel_block = ""
        m = re.search(r'<h2 class="module-title">相关推荐</h2>(.*?)</div>\s*</div>\s*</div>', text, re.S)
        if m:
            rel_block = m.group(1)
        else:
            i = text.find("相关推荐")
            if i >= 0:
                rel_block = text[i:i + 0x1770]
        for path, title in re.findall(r'<a href="(/detail/[^"]+\.html)" title="([^"]+)"', rel_block):
            clean = re.sub(r"[$#]", "", title).strip()
            if not clean:
                clean = path.rsplit("/", 1)[-1]
            if not any(p == path for _t, p in related):
                related.append((clean, path))
        froms = []
        urls = []
        for sid in order:
            froms.append("小七专线")
            urls.append("#".join("%s$%s" % (e["name"], e["id"]) for e in groups[sid]))
        if related:
            froms.append("相关推荐")
            urls.append("#".join("%s$%s" % (title, path) for title, path in related))
        if synopsis:
            content = _brand_content(BASE, synopsis)
        else:
            body_lines = [
                "标题：" + name,
                "分类：" + str(meta.get("类型", "")),
                "片源：" + BASE,
                "编号：" + cid,
            ]
            for title, _path in related[:6]:
                body_lines.append(title)
            content = _brand_content(BASE, "\n".join(body_lines))
        vod = {
            "vod_id": cid,
            "vod_name": name,
            "vod_pic": poster,
            "vod_bg": poster,
            ('vod_back'+'ground'): poster,
            ("vod_ban"+"ner"): poster,
            ('v'+'od_remarks'): format_remarks("小七影视", meta.get("集数", "")),
            ('t'+'ype_name'): meta.get("类型", ""),
            ('vod'+'_actor'): BRAND_ACTOR,
            ("v"+"od_director"): BRAND_DIRECTOR,
            ("vo"+"d_content"): content,
            ("vod_play"+"_from"): "$$$".join(froms),
            ("v"+"od_play_url"): "$$$".join(urls),
            "style": {
                "type": "rect",
                "ratio": 0.75
            }
        }
        return {"list": [vod]}

    async def detailContent(self, ids):
        if not ids:
            return {"list": []}
        responses = []
        for video_id in ids:
            try:
                response = (await self._detail(video_id))
            except Exception as e:
                return {
                    "list": [],
                    "msg": str(e) or "详情获取失败"
                }
            responses.append(response)
        merged = []
        for response in responses:
            merged.extend(response.get("list") or [])
        return {**responses[0], "list": merged}

    async def playerContent(self, flag, id, vipFlags):
        if not isinstance(vipFlags, list):
            vipFlags = []
        pid = str(id or "").strip()
        if not pid:
            return {"parse": 0, "url": "", "msg": "播放标识无效"}
        if "/detail/" in pid:
            try:
                durl = pid if pid.startswith("http") else BASE + (pid if pid.startswith("/") else "/" + pid)
                _st, _fin, dtext = (await self._fetch(durl))
            except Exception as err:
                return {"parse": 0, "url": "", "msg": "详情加载失败：%s" % err}
            first = re.search(r'href="(/play/[^"]+\.html)"', dtext)
            if not first:
                return {"parse": 0, "url": "", "msg": "未找到播放地址"}
            pid = first.group(1)
        url = pid if pid.startswith("http") else BASE + (pid if pid.startswith("/") else "/" + pid)
        try:
            status, final, text = (await self._fetch(url))
        except Exception as err:
            return {"parse": 0, "url": "", "msg": "播放页加载失败：%s" % err}
        m = re.search(r"player_aaaa\s*=\s*(\{.*?\})\s*</script>", text, re.S)
        if not m:
            return {"parse": 0, "url": "", "msg": "未找到播放数据"}
        try:
            data = json.loads(m.group(1))
        except Exception as err:
            return {"parse": 0, "url": "", "msg": "播放数据解析失败：%s" % err}
        raw = str(data.get("url") or "")
        if not raw:
            return {"parse": 0, "url": "", "msg": "播放地址为空"}
        if raw.startswith("http") and (".m3u8" in raw or ".mp4" in raw):
            return {"parse": 0, "url": raw, "header": {("User-Age"+"nt"): UA, "Referer": BASE + "/"}}
        real = (await self._decode_vid(raw, final))
        if ('baidu.co'+'m/404') in real or real.endswith("/404.mp4"):
            real = ""
        if real.startswith("http") and ".m3u8" not in real.lower():
            return {"parse": 0, "url": real, "header": {("User-A"+"gent"): UA, "Referer": BASE + "/"}}
        if real.startswith("http"):
            tok = self._b64url(real)
            return {
                "parse": 0,
                "url": self.proxyUrl({
                    "act": "pl",
                    "u": tok
                }),
                "header": {('U'+'ser-Agent'): UA}
            }
        await self._klog("play direct decode failed, webpage fallback parse=1 play=%s" % url)
        relay = self._page_relay(raw)
        page_url = relay or (BASE + ('/kkypla'+'yer/index.php?vid=') + urllib.parse.quote(raw, safe=""))
        hdr = {("User-"+"Agent"): UA, "Referer": final}
        ck = (await self._cookie_header())
        if ck:
            hdr["Cookie"] = ck
        return {"parse": 1, "url": page_url, "header": hdr}

    def _page_relay(self, enc):
        return self.proxyUrl({
            "act": "kky",
            "vid": str(enc)
        })

    def _b64url(self, text):
        return base64.urlsafe_b64encode(str(text).encode("utf-8")).decode("ascii").rstrip("=")

    def _b64url_decode(self, token):
        pad = "=" * (-len(str(token)) % 4)
        return base64.urlsafe_b64decode(str(token) + pad).decode("utf-8", "replace")

    async def proxy(self, params):
        if not isinstance(params, dict):
            params = {}
        act = str(params.get("act", "") or "")
        if act == "pl":
            return (await self._proxy_pl(str(params.get("u", "") or "")))
        if act == "sg":
            return (await self._proxy_sg(str(params.get("u", "") or "")))
        if act == "kky":
            return (await self._proxy_kky(str(params.get("vid", "") or "")))
        return [404, ('tex'+'t/plain'), b""]

    async def _proxy_pl(self, token):
        if not token:
            return [400, ("text"+"/plain"), b"missing u"]
        try:
            target = self._b64url_decode(token)
        except Exception:
            return [400, ('te'+'xt/plain'), b"bad u"]
        if not target.startswith("http"):
            return [400, ('text/pla'+'in'), b"bad u"]
        headers = {
            ("User-Ag"+"ent"): UA,
            "Referer": BASE + "/"
        }
        try:
            resp = (await self.net.req(target, {
                "headers": headers,
                "timeout": TIMEOUT_MS,
                "cookie": True
            }))
        except Exception:
            return [502, ('t'+'ext/plain'), b"proxy fetch failed"]
        if resp.get("error"):
            return [502, ('t'+'ext/plain'), b"proxy fetch failed"]
        if not 200 <= resp.get("code", 0) < 300:
            return [502, ('tex'+'t/plain'), b"proxy upstream error"]
        text = resp.get("content", "")
        if isinstance(text, bytes):
            text = text.decode("utf-8", "replace")
        if "#EXTM3U" not in text:
            return [502, ("t"+"ext/plain"), b"not m3u8"]
        if ("#E"+"XT-X-STREAM-INF") in text:
            uris = [x for x in text.splitlines() if x and not x.startswith("#")]
            if uris:
                child = urllib.parse.urljoin(target, uris[0])
                try:
                    resp2 = (await self.net.req(child, {
                        "headers": headers,
                        "timeout": TIMEOUT_MS,
                        "cookie": True
                    }))
                    if resp2.get("code", 0) == 200 and not resp2.get("error"):
                        child_text = resp2.get("content", "")
                        if isinstance(child_text, bytes):
                            child_text = child_text.decode("utf-8", "replace")
                        if "#EXTM3U" in child_text:
                            text = child_text
                            target = child
                except Exception:
                    pass
        lines = []
        for ln in text.splitlines():
            if ln and not ln.startswith("#"):
                full = urllib.parse.urljoin(target, ln)
                tok = self._b64url(full)
                lines.append(self.proxyUrl({
                    "act": "sg",
                    "u": tok
                }))
            else:
                lines.append(ln)
        body = ("\n".join(lines) + "\n").encode("utf-8")
        return [200, ("applicat"+"ion/vnd.apple.mpegurl"), body]

    async def _proxy_sg(self, token):
        if not token:
            return [400, ("t"+"ext/plain"), b"missing u"]
        try:
            target = self._b64url_decode(token)
        except Exception:
            return [400, ("text/pla"+"in"), b"bad u"]
        if not target.startswith("http"):
            return [400, ('text/pla'+'in'), b"bad u"]
        headers = {
            ("User-A"+"gent"): UA,
            "Referer": BASE + "/"
        }
        try:
            resp = (await self.net.req(target, {
                "headers": headers,
                "timeout": TIMEOUT_MS,
                "buffer": 3,
                "cookie": True
            }))
        except Exception:
            return [502, ('t'+'ext/plain'), b"proxy fetch failed"]
        if resp.get("error"):
            return [502, ('text/pl'+'ain'), b"proxy fetch failed"]
        if not 200 <= resp.get("code", 0) < 300:
            return [502, ("text/"+"plain"), b"proxy upstream error"]
        raw = resp.get("content", b"")
        if isinstance(raw, str):
            raw = raw.encode("utf-8")
        if len(raw) > 20 * 1024 * 0X400:
            return [502, ("text"+"/plain"), b"body over 20MiB"]
        ctype = ('ap'+'plication/octet-stream')
        for key, value in (resp.get("headers") or {}).items():
            if str(key).lower() == ('content-'+'type'):
                if isinstance(value, list):
                    ctype = value[0] if value else ctype
                else:
                    ctype = str(value)
                break
        return [200, ctype, raw]

    async def _proxy_kky(self, enc):
        if not enc:
            return [404, ("text/pl"+"ain"), b""]
        try:
            _st, _fin, html = (await self._fetch(BASE + ('/'+'kkyplayer/index.php?vid=') + urllib.parse.quote(enc, safe="")))
        except Exception:
            return [502, ('t'+'ext/plain'), b"proxy fetch failed"]
        html = html.replace('src="/', 'src="%s/' % BASE).replace("src='/'", "")
        html = html.replace('href="/', 'href="%s/' % BASE)
        body = html.encode("utf-8")
        return [200, ('tex'+'t/html; charset=utf-8'), body]

    async def _decode_vid(self, enc, referer=None):
        # vid/直链短时效：每次 play 现取，绝不缓存旧直链
        for _attempt in range(2):
            real = (await self._decode_once(enc, referer))
            if real.startswith("http"):
                return real
            (await self.net.sleep(250))
        return ""

    async def _decode_once(self, enc, referer=None):
        try:
            resp = (await self.net.req(BASE + ("/"+"kkyplayer/api.php"), {
                "method": "POST",
                "postType": "form",
                "data": {"vid": enc},
                "headers": {
                    ("Us"+"er-Agent"): UA,
                    "Referer": referer or (BASE + "/")
                },
                "timeout": TIMEOUT_MS,
                "cookie": True
            }))
            if resp.get("error"):
                return ""
            data = json.loads(resp.get("content") or "")
            text = str((data.get("data") or {}).get("url") or "")
            if not text:
                return ""
            raw = base64.b64decode(text + "=" * (-len(text) % 4)).decode("utf-8", "replace")
            out = []
            for i in range(0, len(raw) - 2, 3):
                ch = raw[i + 1]
                idx = VERIFY_CHARS.find(ch)
                out.append(VERIFY_CHARS[(idx - 3) % 62] if idx >= 0 else ch)
            return "".join(out)
        except Exception:
            return ""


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
        await _log("info", "[home] from=%s" % (context or {}).get("from", "web"))
        result = sp.homeContent(True)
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
        result = await _maybe_await(sp.categoryContent(tid, str(page), True, _filters(p)))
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
        result = await _maybe_await(sp.searchContent(keyword, False, str(page)))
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
        await _log("error", "[play] 失败: %s" % e)
        return {"urls": [], "flag": flag, "header": {}, "parse": 0}


if __name__ == "__main__":
    run({"home": home, "category": category, "detail": detail, "search": search, "play": play})
