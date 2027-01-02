# -*- coding: utf-8 -*-
# @name 可可追剧
# @version 1.0.0
# @downloadURL https://raw.githubusercontent.com/becauseyour/yingshi/main/电影电视/可可追剧.py
# @description 可可追剧（OmniBox 适配版）：源自 FongMi v1.1.0，home/category/detail/search/play handler；不使用新版 SDK 已移除的方法
import gzip
import re
import urllib.parse
import zlib

from spider_runner import OmniBox, run

HOST = ("http"+"s://www.kkys20.com")
IMAGE_HOST = ('ht'+'tps://vres.jzxjlj.com')
WORKER = ('https://'+'huangguo-parser.yishengheqiu7679.workers.dev')
UA = ("Mozilla"+"/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0 Safari/537.36")
PAGE_SIZE = 18
HOME_SIZE = 40
TIMEOUT_MS = 8000
BRAND_NAME = "小七影视"
BRAND_ACTOR = "小七 TG群: @tvshare23"
BRAND_DIRECTOR = "小七影视"
PLAY_FROM = "小七专线"

TYPES = {
    "1": [
        "剧情",
        "喜剧",
        "动作",
        "爱情",
        "恐怖",
        "惊悚",
        "犯罪",
        "科幻",
        "悬疑",
        "奇幻",
        "冒险",
        "战争",
        "历史",
        "古装",
        "家庭",
        "传记",
        "武侠",
        "歌舞",
        "短片",
        "动画",
        "儿童",
        "职场",
    ],
    "2": [
        "剧情",
        "爱情",
        "喜剧",
        "犯罪",
        "悬疑",
        "古装",
        "动作",
        "家庭",
        "惊悚",
        "奇幻",
        "美剧",
        "科幻",
        "历史",
        "战争",
        "韩剧",
        "武侠",
        "言情",
        "恐怖",
        "冒险",
        "都市",
        "职场",
    ],
    "3": [
        "动态漫画",
        "剧情",
        "动画",
        "喜剧",
        "冒险",
        "动作",
        "奇幻",
        "科幻",
        "儿童",
        "搞笑",
        "爱情",
        "家庭",
        "短片",
        "热血",
        "益智",
        "悬疑",
        "经典",
        "校园",
        "Anime",
        "运动",
        "亲子",
        "青春",
        "恋爱",
        "武侠",
        "惊悚",
    ],
    "4": [
        "纪录",
        "真人秀",
        "记录",
        "脱口秀",
        "剧情",
        "历史",
        "喜剧",
        "传记",
        "相声",
        "节目",
        "歌舞",
        "冒险",
        "运动",
        "Season",
        "犯罪",
        "短片",
        "搞笑",
        "晚会",
    ],
    "6": [
        "王爷太子",
        "霸道总裁",
        "屌丝逆袭",
        "赘婿系列",
        "重生系列",
        "穿越短剧",
        "美女总裁",
        "娇妻系列",
        "龙王系列",
        "都市言情",
        "逆袭",
        "甜宠",
        "虐恋",
        "穿越",
        "重生",
        "剧情",
        "科幻",
        "武侠",
        "爱情",
        "动作",
        "战争",
        "冒险",
        "其它",
    ],
}

AREAS = {
    "1": [
        ["大陆", "中国大陆"],
        ["香港", "中国香港"],
        ["台湾", "中国台湾"],
        ["美国", "美国"],
        ["日本", "日本"],
        ["韩国", "韩国"],
        ["英国", "英国"],
        ["法国", "法国"],
        ["德国", "德国"],
        ["印度", "印度"],
        ["泰国", "泰国"],
        ["丹麦", "丹麦"],
        ["瑞典", "瑞典"],
        ["巴西", "巴西"],
        ["加拿大", "加拿大"],
        ["俄罗斯", "俄罗斯"],
        ["意大利", "意大利"],
        ["比利时", "比利时"],
        ["爱尔兰", "爱尔兰"],
        ["西班牙", "西班牙"],
        ["澳大利亚", "澳大利亚"],
        ["其他", "其他"],
    ],
    "2": [
        ["大陆", "中国大陆"],
        ["香港", "中国香港"],
        ["韩国", "韩国"],
        ["美国", "美国"],
        ["日本", "日本"],
        ["法国", "法国"],
        ["英国", "英国"],
        ["德国", "德国"],
        ["台湾", "中国台湾"],
        ["泰国", "泰国"],
        ["印度", "印度"],
        ["其他", "其他"],
    ],
    "3": [
        ["日本", "日本"],
        ["大陆", "中国大陆"],
        ["台湾", "中国台湾"],
        ["美国", "美国"],
        ["香港", "中国香港"],
        ["韩国", "韩国"],
        ["英国", "英国"],
        ["法国", "法国"],
        ["德国", "德国"],
        ["印度", "印度"],
        ["泰国", "泰国"],
        ["丹麦", "丹麦"],
        ["瑞典", "瑞典"],
        ["巴西", "巴西"],
        ["加拿大", "加拿大"],
        ["俄罗斯", "俄罗斯"],
        ["意大利", "意大利"],
        ["比利时", "比利时"],
        ["爱尔兰", "爱尔兰"],
        ["西班牙", "西班牙"],
        ["澳大利亚", "澳大利亚"],
        ["其他", "其他"],
    ],
    "4": [
        ["大陆", "中国大陆"],
        ["香港", "中国香港"],
        ["台湾", "中国台湾"],
        ["美国", "美国"],
        ["日本", "日本"],
        ["韩国", "韩国"],
        ["其他", "其他"],
    ],
}

LANGS = [
    "国语",
    "粤语",
    "英语",
    "日语",
    "韩语",
    "法语",
    "其他",
]
YEARS = [
    ["2026", "2026"],
    ["2025", "2025"],
    ["2024", "2024"],
    ["2023", "2023"],
    ["2022", "2022"],
    ["2021", "2021"],
    ["2020", "2020"],
    ["10年代", ('2'+'010_2019')],
    ["00年代", ('2'+'000_2009')],
    ["90年代", ("199"+"0_1999")],
    ["80年代", ('198'+'0_1989')],
    ["更早", "0_1979"],
]
SORTS = [
    ["综合", "1"],
    ["最新", "2"],
    ["最热", "3"],
    ["评分", "4"],
]
SORTS_SHORT = [
    ["综合", "1"],
    ["最新", "2"],
    ["最热", "3"],
]

CLASSES = [
    {
        "type_id": "1",
        ('type_nam'+'e'): "电影",
    },
    {
        "type_id": "2",
        ("type_na"+"me"): "连续剧",
    },
    {
        "type_id": "3",
        ('type'+'_name'): "动漫",
    },
    {
        "type_id": "4",
        ("type_n"+"ame"): "综艺",
    },
    {
        "type_id": "6",
        ("type_nam"+"e"): "短剧",
    },
]
CLASS_IDS = [
    "1",
    "2",
    "3",
    "4",
    "6",
]


def _filter_options(values):
    opts = [{
        "n": "全部",
        "v": "",
    }]
    for v in values:
        opts.append({
            "n": v,
            "v": v,
        })
    return opts


def _pair_options(pairs):
    opts = [{
        "n": "全部",
        "v": "",
    }]
    for p in pairs:
        opts.append({
            "n": p[0],
            "v": p[1],
        })
    return opts


def _sort_options(pairs):
    opts = []
    for p in pairs:
        opts.append({
            "n": p[0],
            "v": p[1],
        })
    return opts


def _category_filters(tid):
    filters = [{
        "key": "type",
        "name": "类型",
        "init": "",
        "value": _filter_options(TYPES.get(tid, [])),
    }]
    if tid != "6":
        filters.append({
            "key": "area",
            "name": "地区",
            "init": "",
            "value": _pair_options(AREAS.get(tid, [])),
        })
        filters.append({
            "key": "lang",
            "name": "语言",
            "init": "",
            "value": _filter_options(LANGS),
        })
        filters.append({
            "key": "year",
            "name": "年份",
            "init": "",
            "value": _pair_options(YEARS),
        })
    sort_pairs = SORTS_SHORT if tid == "6" else SORTS
    filters.append({
        "key": "sort",
        "name": "排序",
        "init": "",
        "value": _sort_options(sort_pairs),
    })
    return filters


def _pair_values(pairs):
    return [p[1] for p in pairs]


def _clean_episode_name(name):
    text = str(name or "")
    text = text.replace("$", "＄")
    text = text.replace("#", "＃")
    return text.strip()


def _brand_content(lines):
    block = []
    block.append("小七影视官方交流群：@tvshare23")
    block.append("当前主站：" + HOST)
    block.append("━" * 28)
    block.append("━" * 7)
    block.extend(lines)
    return "\n".join(block)


def _clean_synopsis(text):
    kept = []
    for line in str(text or "").split("\n"):
        cleaned = re.sub(r"导演[:：][^\n，。；]*", "", line)
        if "导演" in cleaned:
            continue
        kept.append(cleaned)
    return "\n".join(kept).strip()


def _strip_tags(s):
    text = re.sub(r"<[^>]*>", "", str(s or ""))
    text = text.replace("&nbsp;", " ").replace("&amp;", "&")
    return re.sub(r"\s+", " ", text).strip()


def _grab(text, pattern):
    m = re.search(pattern, text)
    return m.group(1).strip() if m else ""


def _fix_pic(pic):
    if not pic:
        return ""
    u = str(pic).strip()
    if not u or ('logo_'+'placeholder') in u.lower():
        return ""
    if u.startswith("//"):
        u = "https:" + u
    abs_url = ""
    if u.startswith("http"):
        m = re.match(r"^https?://[^/]+(/.*)$", u)
        if m and ("vres." in u or ":51050" in u):
            abs_url = IMAGE_HOST + m.group(1)
        else:
            abs_url = u
    elif u.startswith("/"):
        abs_url = IMAGE_HOST + u
    else:
        abs_url = IMAGE_HOST + "/" + u
    return abs_url


def _first_real_pic(block):
    for m in re.finditer(r'data-original="([^"]+)"', block):
        if ('lo'+'go_placeholder') not in m.group(1).lower():
            return m.group(1)
    return ""


def _empty_page(page):
    return {
        "list": [],
        "page": page,
        ("page"+"count"): 1,
        "limit": PAGE_SIZE,
        "total": 0,
    }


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


class Spider:
    def __init__(self):
        self.net = _OmniNet()
        self.siteUrl = HOST
        self.siteName = "可可追剧"
        self.extend = ""
        self._ua = UA

    def init(self, extend=""):
        self.extend = extend or ""
        return None

    def isVideoFormat(self, url):
        low = str(url or "").lower()
        bad_marks = (
            ('p'+'review.mp4'),
            ("sam"+"ple.mp4"),
            ("trail"+"er.mp4"),
            ('native'+'-ad'),
        )
        for bad in bad_marks:
            if bad in low:
                return False
        good_marks = (
            ".m3u8",
            ".mp4",
            ".flv",
            ".mkv",
            ".webm",
            ".ts",
            ".mpd",
        )
        for mark in good_marks:
            if mark in low:
                return True
        return False

    def manualVideoCheck(self):
        return False

    def destroy(self):
        return None

    async def _fetch(self, url):
        headers = {
            ("User-Age"+"nt"): self._ua,
            "Referer": HOST + "/",
            "Accept": ("t"+"ext/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8"),
            ('A'+'ccept-Language'): ('z'+'h-CN,zh;q=0.9,en;q=0.8'),
            ("Acc"+"ept-Encoding"): ('gzi'+'p, deflate'),
            ('Connecti'+'on'): ("keep-al"+"ive"),
        }
        last_code = 0
        last_text = ""
        for attempt in range(2):
            try:
                resp = (await self.net.req(url, {
                    "headers": headers,
                    "timeout": TIMEOUT_MS,
                    "buffer": 3,
                    "cookie": True,
                }))
            except Exception:
                if attempt == 0:
                    continue
                return {
                    "code": 0,
                    "text": "",
                }
            if resp.get("error"):
                if attempt == 0:
                    continue
                return {
                    "code": 0,
                    "text": "",
                }
            code = resp.get("code", 0)
            raw = resp.get("content", b"")
            if isinstance(raw, str):
                raw = raw.encode("utf-8")
            headers_out = resp.get("headers") or {}
            enc = ""
            if isinstance(headers_out, dict):
                enc = headers_out.get(('Cont'+'ent-Encoding'), "") or ""
                if isinstance(enc, list):
                    enc = enc[0] if enc else ""
                enc = enc.lower()
            if raw[:2] == b"\x1f\x8b" or "gzip" in enc:
                try:
                    raw = gzip.decompress(raw)
                except Exception:
                    try:
                        raw = zlib.decompress(raw, 31)
                    except Exception:
                        pass
            elif "deflate" in enc:
                try:
                    raw = zlib.decompress(raw)
                except Exception:
                    try:
                        raw = zlib.decompress(raw, -zlib.MAX_WBITS)
                    except Exception:
                        pass
            text = raw.decode("utf-8", "ignore")
            if code == 200:
                return {
                    "code": code,
                    "text": text,
                }
            last_code = code
            last_text = text
            if attempt == 0:
                continue
        return {
            "code": last_code,
            "text": last_text,
        }

    def _parse_cards(self, html):
        videos = []
        seen = set()
        pattern = r'<a href="/detail/(\d+)\.html" class="v-item">([\s\S]*?)</a>'
        for m in re.finditer(pattern, html):
            vid = m.group(1)
            if vid in seen:
                continue
            seen.add(vid)
            block = m.group(2)
            title = _grab(block, r'class="v-item-title">([^<]*)')
            if not title:
                continue
            pic = _fix_pic(_first_real_pic(block))
            if not pic:
                continue
            remarks = ""
            rm = re.search(r'class="v-item-bottom">([\s\S]*?)</div>', block)
            if rm:
                remarks = _strip_tags(rm.group(1))
            videos.append({
                "vid": vid,
                "title": title,
                "pic": pic,
                "remarks": remarks,
            })
        return videos

    def _parse_search_cards(self, html):
        videos = []
        seen = set()
        pattern = r'<a href="/detail/(\d+)\.html" class="search-result-item">([\s\S]*?)</a>'
        for m in re.finditer(pattern, html):
            vid = m.group(1)
            if vid in seen:
                continue
            seen.add(vid)
            block = m.group(2)
            title = _grab(block, r'class="title">([^<]*)')
            if not title:
                continue
            pic = _fix_pic(_first_real_pic(block))
            if not pic:
                continue
            videos.append({
                "vid": vid,
                "title": title,
                "pic": pic,
                "remarks": "",
            })
        return videos

    def _to_item(self, card):
        if card.get("remarks"):
            remarks = BRAND_NAME + " | " + card["remarks"]
        else:
            remarks = BRAND_NAME
        return {
            "vod_id": card["vid"],
            "vod_name": card["title"],
            "vod_pic": card["pic"],
            ("vod_re"+"marks"): remarks,
            "style": {
                "type": "rect",
                "ratio": 0.7,
            },
        }

    def _page_out(self, items, page):
        if not items:
            return _empty_page(page)
        if len(items) >= PAGE_SIZE:
            return {
                "list": items,
                "page": page,
                ("pagecoun"+"t"): page + 1,
                "limit": PAGE_SIZE,
                "total": 0,
            }
        return {
            "list": items,
            "page": page,
            ('pagec'+'ount'): page,
            "limit": PAGE_SIZE,
            "total": 0,
        }

    def homeContent(self, filter=False):
        result = {
            "class": CLASSES,
        }
        if filter:
            filters = {}
            for c in CLASSES:
                filters[c["type_id"]] = _category_filters(c["type_id"])
            result["filters"] = filters
        return result

    async def homeVideoContent(self):
        res = (await self._fetch(HOST + "/"))
        if res["code"] != 200:
            return {"list": []}
        cards = self._parse_cards(res["text"])[:HOME_SIZE]
        return {
            "list": [self._to_item(c) for c in cards],
        }

    async def categoryContent(self, tid, pg, filter=False, extend=None):
        try:
            page = int(pg)
        except Exception:
            page = 1
        if page < 1:
            page = 1
        tid = str(tid or "")
        if tid not in CLASS_IDS:
            return _empty_page(page)
        ext = extend if isinstance(extend, dict) else {}
        type_v = self._valid_filter(str(ext.get("type") or ""), TYPES.get(tid, []))
        area_v = ""
        lang_v = ""
        year_v = ""
        if tid != "6":
            area_v = self._valid_filter(str(ext.get("area") or ""), _pair_values(AREAS.get(tid, [])))
            lang_v = self._valid_filter(str(ext.get("lang") or ""), LANGS)
            year_v = self._valid_filter(str(ext.get("year") or ""), _pair_values(YEARS))
        sort_list = _pair_values(SORTS_SHORT if tid == "6" else SORTS)
        sort_v = self._valid_filter(str(ext.get("sort") or ""), sort_list)
        if not sort_v:
            sort_v = "3"
        segs = [
            tid,
            type_v,
            area_v,
            lang_v,
            year_v,
            sort_v,
            str(page),
        ]
        enc = [urllib.parse.quote(s, safe="") if s else "" for s in segs]
        url = HOST + "/show/" + "-".join(enc) + ".html"
        res = (await self._fetch(url))
        if res["code"] != 200:
            return _empty_page(page)
        cards = self._parse_cards(res["text"])
        return self._page_out([self._to_item(c) for c in cards], page)

    def _valid_filter(self, value, allowed):
        if not value:
            return ""
        for v in allowed:
            if v == value:
                return value
        return ""

    async def searchContent(self, key, quick=False, pg="1"):
        try:
            page = int(pg)
        except Exception:
            page = 1
        if page < 1:
            page = 1
        kw = str(key or "").strip()
        if not kw:
            return _empty_page(1)
        step1 = (await self._fetch(HOST + ('/s'+'earch?k=') + urllib.parse.quote(kw, safe="")))
        if step1["code"] != 200:
            return _empty_page(page)
        token = _grab(step1["text"], r'name="t"\s+value="([^"]+)"')
        if not token:
            return _empty_page(page)
        url = HOST + ("/sea"+"rch?k=") + urllib.parse.quote(kw, safe="") + "&t=" + urllib.parse.quote(token, safe="")
        if page > 1:
            url += "&page=" + str(page)
        res = (await self._fetch(url))
        if res["code"] != 200:
            return _empty_page(page)
        cards = self._parse_search_cards(res["text"])
        return self._page_out([self._to_item(c) for c in cards], page)

    def _parse_detail(self, html, vid):
        title = ""
        title_block = _grab(html, r'<div class="detail-title">([\s\S]*?)</div>')
        if title_block:
            strongs = [s.strip() for s in re.findall(r"<strong>([^<]*)</strong>", title_block) if s.strip()]
            if len(strongs) >= 2:
                title = strongs[1]
            elif len(strongs) == 1:
                title = strongs[0]
        pic = ""
        pic_at = html.find(('d'+'etail-pic'))
        if pic_at != -1:
            pic = _fix_pic(_first_real_pic(html[pic_at:pic_at + 0XBB8]))
        desc = ""
        dm = re.search(r'<div class="detail-desc">([\s\S]*?)</div>', html)
        if dm:
            desc = _strip_tags(dm.group(1))
        rows = {}
        row_pattern = r'<div class="detail-info-row-side">([^<]*)</div>[\s\S]*?<div class="detail-info-row-main">([\s\S]*?)</div>'
        for rm in re.finditer(row_pattern, html):
            k = re.sub(r"[:：]$", "", rm.group(1)).strip()
            v = _strip_tags(rm.group(2))
            if k and v:
                rows[k] = v
        tags = []
        for tm in re.finditer(r'class="detail-tags-item"[^>]*>([\s\S]*?)</a>', html):
            t = _strip_tags(tm.group(1))
            if t:
                tags.append(t)
        sources = []
        for lm in re.finditer(r'<span class="source-item-label">([^<]*)</span>', html):
            nm = lm.group(1).strip()
            if nm:
                sources.append(nm)
        line_lists = []
        for em in re.finditer(r'<div class="episode-list"[^>]*>([\s\S]*?)</div>', html):
            eps = []
            for am in re.finditer(r'<a href="(/play/[^"]+)"[^>]*><span>([^<]*)</span></a>', em.group(1)):
                label = am.group(2).strip() or "播放"
                eps.append({
                    "name": label,
                    "play": am.group(1),
                })
            if eps:
                line_lists.append(eps)
        while len(sources) < len(line_lists):
            sources.append("线路" + str(len(sources) + 1))
        lines = []
        for i, eps in enumerate(line_lists):
            line_name = sources[i] if i < len(sources) else ("线路" + str(i + 1))
            if "4k" in line_name.lower():
                continue
            lines.append({
                "name": line_name,
                "episodes": eps,
            })
        related = []
        rel_at = html.find("好片推荐")
        if rel_at != -1:
            for rc in self._parse_cards(html[rel_at:]):
                if rc["vid"] != vid:
                    related.append(rc)
        year = ""
        if rows.get("首映"):
            ym = re.search(r"((?:19|20)\d{2})", rows["首映"])
            if ym:
                year = ym.group(1)
        if not year and tags:
            ym2 = re.search(r"((?:19|20)\d{2})", tags[0])
            if ym2:
                year = ym2.group(1)
        genres = tags[2:] if len(tags) > 2 else []
        return {
            "title": title,
            "pic": pic,
            "desc": desc,
            "rows": rows,
            "tags": tags,
            "year": year,
            "genres": genres,
            "lines": lines,
            "related": related,
        }

    def _brand_summary(self, det, vid, first_line_name):
        desc = _clean_synopsis(det["desc"])
        if desc:
            return _brand_content([desc])
        out = ["标题：" + det["title"]]
        out.append("分类：" + "/".join(det["genres"]))
        out.append("片源：" + first_line_name)
        out.append("编号：" + vid)
        out.append("相关推荐：")
        for i, rel in enumerate(det["related"][:6]):
            out.append(str(i + 1) + ". " + rel["title"])
        return _brand_content(out)

    async def _detail(self, video_id):
        raw = str(video_id)
        if not raw:
            return None, "缺少影片 ID"
        res = (await self._fetch(HOST + "/detail/" + raw + ".html"))
        if res["code"] != 200:
            return None, "详情加载失败，请稍后重试"
        det = self._parse_detail(res["text"], raw)
        if not det["title"]:
            return None, "未找到该影片"
        first_line_name = det["lines"][0]["name"] if det["lines"] else ""
        single_ep = len(det["lines"]) > 0 and len(det["lines"][0]["episodes"]) == 1
        lines_out = []
        froms = []
        for i, line in enumerate(det["lines"]):
            eps = []
            for j, ep in enumerate(line["episodes"]):
                ep_name = _clean_episode_name(ep["name"])
                if i == 0 and j == 0 and single_ep and det["related"]:
                    ep_name = _clean_episode_name(det["title"])
                eps.append(ep_name + "$" + ep["play"])
            if i == 0 and single_ep and det["related"]:
                for rel in det["related"]:
                    eps.append(_clean_episode_name(rel["title"]) + "$rel@@" + rel["vid"])
            lines_out.append("#".join(eps))
            froms.append(line["name"])
        if not single_ep and det["related"]:
            rel_eps = []
            for rel in det["related"]:
                rel_eps.append(_clean_episode_name(rel["title"]) + "$rel@@" + rel["vid"])
            lines_out.append("#".join(rel_eps))
            froms.append("相关推荐")
        if not lines_out:
            lines_out = ["暂无可播剧集$play@@empty"]
            froms = [PLAY_FROM]
        else:
            froms[0] = PLAY_FROM
        actors = []
        if det["rows"].get("演员"):
            for part in det["rows"]["演员"].split("/"):
                nm = part.strip()
                if nm:
                    actors.append(nm)
        actors.append(BRAND_ACTOR)
        remarks = det["rows"].get("备注", "")
        if remarks:
            detail_remarks = BRAND_NAME + " | " + remarks
        else:
            detail_remarks = BRAND_NAME
        vod = {}
        vod["vod_id"] = raw
        vod["vod_name"] = det["title"]
        vod["vod_pic"] = det["pic"]
        vod["vod_bg"] = det["pic"]
        vod[("vod_"+"background")] = det["pic"]
        vod[('vo'+'d_banner')] = det["pic"]
        vod[('type_nam'+'e')] = "/".join(det["genres"])
        vod["vod_year"] = det["year"]
        vod["vod_area"] = det["tags"][1] if len(det["tags"]) > 1 else ""
        vod[("vod_rem"+"arks")] = detail_remarks
        vod[('v'+'od_actor')] = " / ".join(actors)
        vod[('v'+'od_director')] = BRAND_DIRECTOR
        vod[('vod'+'_content')] = self._brand_summary(det, raw, first_line_name)
        vod[("v"+"od_play_from")] = "$$$".join(froms)
        vod[("vo"+"d_play_url")] = "$$$".join(lines_out)
        vod["style"] = {
            "type": "rect",
            "ratio": 0.7,
        }
        return vod, ""

    async def detailContent(self, ids):
        if not ids:
            return {"list": []}
        vods = []
        for video_id in ids:
            vod, msg = (await self._detail(video_id))
            if vod is None:
                return {
                    "list": [],
                    "msg": msg,
                }
            vods.append(vod)
        return {"list": vods}

    async def _resolve_play_page(self, play_path):
        res = (await self._fetch(HOST + play_path))
        if res["code"] != 200:
            return {
                "parse": 0,
                "msg": "播放页加载失败",
            }
        html = res["text"]
        url = ""
        m = re.search(r'playSource\s*=\s*\{[^}]*?src:\s*"([^"]+)"', html)
        if m:
            url = m.group(1)
        if not url:
            m2 = re.search(r'(https?://[^\s"\'<>]+\.m3u8[^\s"\'<>]*)', html)
            if m2:
                url = m2.group(1)
        if not url:
            m3 = re.search(r'(https?://[^\s"\'<>]+\.(?:mp4|flv|mkv|webm)[^\s"\'<>]*)', html)
            if m3:
                url = m3.group(1)
        headers = {
            ("User-Age"+"nt"): self._ua,
            "Referer": HOST + "/",
            "Origin": HOST,
        }
        if not url:
            return {
                "parse": 0,
                "msg": "播放地址解析失败",
            }
        if url.startswith("//"):
            url = "https:" + url
        elif not url.startswith("http"):
            url = HOST + ("" if url.startswith("/") else "/") + url
        result = {
            "parse": 0,
            "url": url,
            "header": headers,
        }
        path = url.split("?")[0].lower()
        suffixes = (
            ".m3u8",
            ".mp4",
            ".flv",
            ".mkv",
            ".webm",
            ".ts",
            ".mpd",
            ".avi",
            ".mov",
        )
        has_suffix = False
        for suffix in suffixes:
            if path.endswith(suffix) or ".m3u8" in path:
                has_suffix = True
                break
        if not has_suffix:
            result["format"] = "hls"
        return result

    async def playerContent(self, flag, id, vipFlags=None):
        pid = str(id or "").strip()
        if pid == ("p"+"lay@@empty"):
            return {
                "parse": 0,
                "msg": "暂无可播剧集",
            }
        if pid.startswith("rel@@"):
            vid = pid[5:]
            if not vid.isdigit():
                return {
                    "parse": 0,
                    "msg": "播放地址无效",
                }
            res = (await self._fetch(HOST + "/detail/" + vid + ".html"))
            if res["code"] != 200:
                return {
                    "parse": 0,
                    "msg": "未找到该影片",
                }
            det = self._parse_detail(res["text"], vid)
            if not det["lines"] or not det["lines"][0]["episodes"]:
                return {
                    "parse": 0,
                    "msg": "暂无可播剧集",
                }
            return (await self._resolve_play_page(det["lines"][0]["episodes"][0]["play"]))
        if pid.startswith("/play/"):
            return (await self._resolve_play_page(pid))
        return {
            "parse": 0,
            "msg": "播放地址无效",
        }

    def action(self, action):
        return {"msg": "ok"}

    def liveContent(self, url=""):
        return ""

    def proxy(self, params):
        return [
            404,
            ("text/pla"+"in; charset=utf-8"),
            ('Proxy no'+'t configured'),
        ]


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
