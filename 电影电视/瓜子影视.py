# -*- coding: utf-8 -*-
# @name 瓜子影视
# @version 1.0.0
# @downloadURL https://raw.githubusercontent.com/becauseyour/yingshi/main/电影电视/瓜子影视.py
# @description 瓜子影视（OmniBox 适配版）：源自 FongMi v1.1.0，home/category/detail/search/play handler；不使用新版 SDK 已移除的方法
import re
import json
import urllib.parse

from spider_runner import OmniBox, run


TIMEOUT_MS = 0X1F40
PAGE_SIZE = 30
EP_PAGE_SIZE = 200
POSTER_RATIO = 0.71


CATEGORIES = [
    (
        "0",
        "全部",
    ),
    (
        "1",
        "电影",
    ),
    (
        "74",
        "AI漫剧",
    ),
    (
        "2",
        "连续剧",
    ),
    (
        "3",
        "综艺",
    ),
    (
        "4",
        "动漫",
    ),
    (
        "39",
        "短剧解说",
    ),
    (
        "73",
        "电影解说",
    ),
    (
        "64",
        "短剧",
    ),
    (
        "70",
        "电竞解说",
    ),
    (
        "71",
        "体育解说",
    ),
    (
        "72",
        "音乐",
    ),
]


SORT_OPTIONS = [
    (
        "综合",
        "d_id",
    ),
    (
        "最新",
        ("d_add"+"time"),
    ),
    (
        "高分",
        "d_score",
    ),
]


AREA_OPTIONS = [
    (
        "地区",
        "0",
    ),
    (
        "大陆",
        "大陆",
    ),
    (
        "香港",
        "香港",
    ),
    (
        "台湾",
        "台湾",
    ),
    (
        "欧美",
        "俄罗斯,加拿大,德国,意大利,法国,欧美,美国,英国,西班牙",
    ),
    (
        "日本",
        "日本",
    ),
    (
        "韩国",
        "韩国",
    ),
    (
        "泰国",
        "泰国",
    ),
    (
        "其他",
        "其他,印度,新加坡,马来西亚",
    ),
]


YEAR_OPTIONS = [
    (
        "年份",
        "0",
    ),
    (
        "2026",
        "2026",
    ),
    (
        "2025",
        "2025",
    ),
    (
        "2024",
        "2024",
    ),
    (
        "2023",
        "2023",
    ),
    (
        "2022",
        "2022",
    ),
    (
        "2021",
        "2021",
    ),
    (
        "2020",
        "2020",
    ),
    (
        "2019",
        "2019",
    ),
    (
        "2018",
        "2018",
    ),
    (
        "2017",
        "2017",
    ),
    (
        "2016",
        "2016",
    ),
    (
        "10-15年",
        ('2015,2'+'014,2013,2012,2011,2010'),
    ),
    (
        "00年代",
        ("2000,200"+"1,2002,2003,2004,2005,2006,2007,2008,2009"),
    ),
    (
        "90年代",
        ("1"+"990,1991,1992,1993,1994,1995,1996,1997,1998,1999"),
    ),
    (
        "80年代",
        ('1'+'980,1981,1982,1983,1984,1985,1986,1987,1988,1989'),
    ),
    (
        "更早",
        "2",
    ),
]


CLASS_OPTIONS = {
    "1": [
        (
            "全部",
            "0",
        ),
        (
            "惊悚",
            "1",
        ),
        (
            "悬疑",
            "2",
        ),
        (
            "科幻",
            "3",
        ),
        (
            "罪案",
            "4",
        ),
        (
            "灾难",
            "5",
        ),
        (
            "动画",
            "6",
        ),
        (
            "古装",
            "7",
        ),
        (
            "青春",
            "8",
        ),
        (
            "恐怖",
            "9",
        ),
        (
            "文艺",
            "10",
        ),
        (
            "生活",
            "11",
        ),
        (
            "历史",
            "12",
        ),
        (
            "励志",
            "13",
        ),
        (
            "预告片",
            "14",
        ),
        (
            "情色",
            "67",
        ),
        (
            "喜剧",
            "66",
        ),
        (
            "冒险",
            "68",
        ),
        (
            "纪录片",
            "69",
        ),
        (
            "音乐",
            "70",
        ),
        (
            "爱情",
            "71",
        ),
        (
            "传记",
            "72",
        ),
        (
            "西部",
            "73",
        ),
        (
            "犯罪",
            "77",
        ),
        (
            "剧情",
            "82",
        ),
        (
            "家庭",
            "83",
        ),
        (
            "动作",
            "84",
        ),
        (
            "奇幻",
            "86",
        ),
        (
            "战争",
            "87",
        ),
        (
            "同性",
            "88",
        ),
        (
            "预告片",
            "89",
        ),
        (
            "运动",
            "90",
        ),
        (
            "武侠",
            "93",
        ),
    ],
    "2": [
        (
            "全部",
            "0",
        ),
        (
            "爱情",
            "15",
        ),
        (
            "都市",
            "16",
        ),
        (
            "家庭",
            "17",
        ),
        (
            "生活",
            "18",
        ),
        (
            "偶像",
            "19",
        ),
        (
            "喜剧",
            "20",
        ),
        (
            "历史",
            "21",
        ),
        (
            "古装",
            "22",
        ),
        (
            "武侠",
            "23",
        ),
        (
            "刑侦",
            "24",
        ),
        (
            "战争",
            "25",
        ),
        (
            "神话",
            "26",
        ),
        (
            "军旅",
            "27",
        ),
        (
            "谍战",
            "28",
        ),
        (
            "商战",
            "29",
        ),
        (
            "校园",
            "30",
        ),
        (
            "惊悚",
            "76",
        ),
        (
            "穿越",
            "31",
        ),
        (
            "悬疑",
            "32",
        ),
        (
            "犯罪",
            "33",
        ),
        (
            "科幻",
            "34",
        ),
        (
            "预告片",
            "35",
        ),
        (
            "纪录片",
            "74",
        ),
        (
            "同性",
            "75",
        ),
        (
            "奇幻",
            "78",
        ),
        (
            "冒险",
            "79",
        ),
        (
            "动作",
            "80",
        ),
        (
            "剧情",
            "81",
        ),
        (
            "动画",
            "91",
        ),
        (
            "西部",
            "92",
        ),
        (
            "运动",
            "99",
        ),
        (
            "恐怖",
            "100",
        ),
        (
            "传记",
            "102",
        ),
        (
            "音乐",
            "105",
        ),
    ],
    "3": [
        (
            "全部",
            "0",
        ),
        (
            "脱口秀",
            "36",
        ),
        (
            "真人秀",
            "37",
        ),
        (
            "选秀",
            "38",
        ),
        (
            "情感",
            "39",
        ),
        (
            "访谈",
            "40",
        ),
        (
            "时尚",
            "41",
        ),
        (
            "晚会",
            "42",
        ),
        (
            "财经",
            "43",
        ),
        (
            "益智",
            "44",
        ),
        (
            "音乐",
            "45",
        ),
        (
            "游戏",
            "46",
        ),
        (
            "职场",
            "47",
        ),
        (
            "美食",
            "48",
        ),
        (
            "旅游",
            "49",
        ),
        (
            "韩国真人秀",
            "59",
        ),
    ],
    "4": [
        (
            "全部",
            "0",
        ),
        (
            "冒险",
            "50",
        ),
        (
            "热血",
            "51",
        ),
        (
            "搞笑",
            "52",
        ),
        (
            "爱情",
            "53",
        ),
        (
            "推理",
            "54",
        ),
        (
            "竞技",
            "55",
        ),
        (
            "益智",
            "56",
        ),
        (
            "童话",
            "57",
        ),
        (
            "经典",
            "58",
        ),
        (
            "奇幻",
            "60",
        ),
        (
            "校园",
            "61",
        ),
        (
            "励志",
            "62",
        ),
        (
            "剧情",
            "63",
        ),
        (
            "后宫",
            "64",
        ),
        (
            "青春",
            "65",
        ),
        (
            "动作",
            "94",
        ),
        (
            "喜剧",
            "95",
        ),
        (
            "科幻",
            "96",
        ),
        (
            "悬疑",
            "97",
        ),
        (
            "动画",
            "98",
        ),
    ],
}


def format_remarks(brand, meta):
    clean_meta = str(meta or "").strip()
    clean_meta = re.sub(
        r"[\r\n\t]+",
        " ",
        clean_meta
    ).strip()
    if clean_meta:
        return "%s | %s" % (
            brand,
            clean_meta
        )
    return brand


def _filter_options(pairs):
    options = []
    for name, value in pairs:
        options.append(
            {
                "n": name,
                "v": value,
            }
        )
    return options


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
        self.siteUrl = ('h'+'ttps://gz360.tv/home')
        self.siteOrigin = ("htt"+"ps://gz360.tv")
        self.apiBase = ('htt'+'ps://haiwaiapi.1fc8ab0.com')
        self.tgGroup = ('https://'+'t.me/tvshare23')
        self.brandActor = "小七 TG群: @tvshare23"
        self.brandDirector = "小七影视"
        self._ua = ("Mozilla"+"/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/128.0.0.0 Safari/537.36")
        self.options = {}

    def init(self, extend=""):
        if isinstance(extend, dict):
            self.options = extend
        elif extend:
            try:
                self.options = json.loads(extend)
            except Exception:
                self.options = {}
        return None

    def isVideoFormat(self, url):
        if not url:
            return False
        low = url.lower()
        return any(
            key in low for key in (
                ".m3u8",
                ".mp4",
                ".flv",
                ".mkv",
                ".avi",
                ".ts",
                ".mpd",
                ('inde'+'x.png'),
            )
        )

    def manualVideoCheck(self):
        return False

    def destroy(self):
        self.options = {}

    async def _api(self, endpoint, payload):
        body = (await self.net.json(
            self.apiBase + endpoint,
            {
                "method": "POST",
                "postType": "json",
                "data": payload,
                "headers": {
                    ("Conten"+"t-Type"): ("applicat"+"ion/json"),
                    ('User-'+'Agent'): self._ua,
                },
                "timeout": TIMEOUT_MS,
            },
        ))
        if not isinstance(body, dict):
            raise RuntimeError("接口返回异常")
        if body.get("code") not in (200, None):
            raise RuntimeError(
                str(body.get("msg") or body.get("message") or body.get("code") or "接口返回异常")
            )
        data = body.get("data")
        if not isinstance(data, dict):
            raise RuntimeError("接口返回异常")
        return data

    def _pic(self, url):
        raw = str(url or "").strip()
        if not raw:
            return ""
        return self.proxyUrl(
            {
                "type": "img",
                "url": raw,
            }
        )

    def _meta_text(self, value):
        text = str(value or "").strip()
        if text in ("0", ""):
            return ""
        return text

    def _type_name(self, type_id):
        wanted = str(type_id or "").strip()
        for type_id_value, type_name in CATEGORIES:
            if type_id_value == wanted:
                return type_name
        return ""

    def _card(self, item):
        vod_id = str(item.get("vod_id") or "").strip()
        vod_name = str(item.get("vod_name") or "").strip()
        meta = self._meta_text(item.get(('ne'+'w_continue')))
        if not meta:
            meta = self._meta_text(item.get(("vod_"+"continu")))
        if not meta:
            score = self._meta_text(item.get(('v'+'od_scroe')))
            if score:
                meta = "评分 " + score
        if not meta:
            meta = self._meta_text(item.get("vod_year"))
        return {
            "vod_id": vod_id,
            "vod_name": vod_name,
            "vod_pic": self._pic(item.get("vod_pic")),
            ("vod"+"_remarks"): format_remarks(
                "小七影视",
                meta
            ),
            "style": {
                "type": "rect",
                "ratio": POSTER_RATIO,
            },
        }

    def _filters(self):
        filters = {}
        for type_id, type_name in CATEGORIES:
            rows = [
                {
                    "key": "sort",
                    "name": "排序",
                    "init": "d_id",
                    "value": _filter_options(SORT_OPTIONS),
                },
                {
                    "key": "area",
                    "name": "地区",
                    "init": "0",
                    "value": _filter_options(AREA_OPTIONS),
                },
                {
                    "key": "year",
                    "name": "年份",
                    "init": "0",
                    "value": _filter_options(YEAR_OPTIONS),
                },
            ]
            classes = CLASS_OPTIONS.get(type_id)
            if classes:
                rows.append(
                    {
                        "key": "class",
                        "name": "类型",
                        "init": "0",
                        "value": _filter_options(classes),
                    }
                )
            filters[type_id] = rows
        return filters

    def homeContent(self, filter):
        classes = []
        for type_id, type_name in CATEGORIES:
            classes.append(
                {
                    "type_id": type_id,
                    ("type_"+"name"): type_name,
                }
            )
        result = {
            "class": classes,
        }
        if filter:
            result["filters"] = self._filters()
        return result

    async def homeVideoContent(self):
        try:
            data = (await self._api(
                ('/Pc/In'+'dex/CategoryList'),
                {
                    ("phone_ty"+"pe"): 3,
                }
            ))
        except Exception:
            return {"list": []}
        modules = data.get("list") or []
        items = []
        if modules and isinstance(modules[0], dict):
            items = modules[0].get("list") or []
        cards = []
        for item in items:
            if not isinstance(item, dict):
                continue
            vod_id = str(item.get("vod_id") or "").strip()
            vod_name = str(item.get("c_name") or "").strip()
            if not vod_id or not vod_name:
                continue
            meta = self._meta_text(item.get(("v"+"od_continu")))
            if not meta:
                score = self._meta_text(item.get(('v'+'od_douban_score')))
                if score:
                    meta = "评分 " + score
            cards.append(
                {
                    "vod_id": vod_id,
                    "vod_name": vod_name,
                    "vod_pic": self._pic(item.get("c_pic")),
                    ('v'+'od_remarks'): format_remarks(
                        "小七影视",
                        meta
                    ),
                    "style": {
                        "type": "rect",
                        "ratio": POSTER_RATIO,
                    },
                }
            )
            if len(cards) >= 12:
                break
        return {"list": cards}

    def _tid_int(self, tid):
        try:
            return int(str(tid).strip())
        except Exception:
            return 0

    def _apply_filters(self, payload, extend):
        sort = str(extend.get("sort") or "").strip()
        if sort in ("d_id", ("d_a"+"ddtime"), "d_score"):
            payload["sort"] = sort
        area = str(extend.get("area") or "").strip()
        if area and area != "0":
            payload["area"] = area
        year = str(extend.get("year") or "").strip()
        if year and year != "0":
            payload["year"] = year
        cls = str(extend.get("class") or "").strip()
        if cls and cls != "0":
            payload["class"] = cls

    def _page_result(self, data, page):
        items = data.get("list") or []
        total = data.get("total")
        if not isinstance(total, int):
            try:
                total = int(total)
            except Exception:
                total = 0
        cards = []
        for item in items:
            if not isinstance(item, dict):
                continue
            cards.append(self._card(item))
        if not cards:
            return {
                "list": [],
                "page": page,
                ('pag'+'ecount'): 1,
                "limit": PAGE_SIZE,
                "total": 0,
            }
        pagecount = (total + PAGE_SIZE - 1) // PAGE_SIZE
        if pagecount < 1:
            pagecount = 1
        return {
            "list": cards,
            "page": page,
            ('pagecoun'+'t'): pagecount,
            "limit": PAGE_SIZE,
            "total": total,
        }

    async def categoryContent(self, tid, pg, filter, extend):
        page = 1
        try:
            page = int(pg)
        except Exception:
            page = 1
        if page < 1:
            page = 1
        payload = {
            ("phone_t"+"ype"): 3,
            "tid": self._tid_int(tid),
            "page": page,
            "pageSize": PAGE_SIZE,
        }
        if isinstance(extend, dict):
            self._apply_filters(payload, extend)
        data = (await self._api(
            ('/Pc/'+'Search/GetConditionList'),
            payload
        ))
        return self._page_result(data, page)

    async def searchContent(self, key, quick, pg="1"):
        page = 1
        try:
            page = int(pg)
        except Exception:
            page = 1
        if page < 1:
            page = 1
        keyword = str(key or "").strip()
        if not keyword:
            return {
                "list": [],
                "page": page,
                ("pageco"+"unt"): 1,
                "limit": PAGE_SIZE,
                "total": 0,
            }
        payload = {
            ("phone_ty"+"pe"): 3,
            "tid": 0,
            "area": 0,
            "year": 0,
            "sort": "d_id",
            "keywords": keyword,
            "page": page,
            "pageSize": PAGE_SIZE,
        }
        data = (await self._api(
            ('/Pc/S'+'earch/GetConditionList'),
            payload
        ))
        return self._page_result(data, page)

    async def _episodes(self, vid, vod):
        episodes = []
        page = 1
        total = 0
        while True:
            data = (await self._api(
                ('/P'+'c/Resource/GetOnePlayList'),
                {
                    ("phon"+"e_type"): 3,
                    "vod_id": vid,
                    "page": page,
                    "pageSize": EP_PAGE_SIZE,
                }
            ))
            if page == 1:
                try:
                    total = int(data.get(('t'+'otal_vod_vurl')))
                except Exception:
                    total = 0
            urls = data.get("urls") or []
            if not urls:
                break
            for entry in urls:
                if not isinstance(entry, dict):
                    continue
                name = str(entry.get("name") or "").strip()
                vurl_id = str(entry.get("vurl_id") or "").strip()
                sort = entry.get("sort")
                try:
                    sort_int = int(sort)
                except Exception:
                    continue
                if not name or not vurl_id or sort_int < 0:
                    continue
                clean_name = re.sub(
                    r"[$#]",
                    "",
                    name
                ).strip()
                if not clean_name:
                    continue
                value = "%s:%s:%s" % (
                    vid,
                    vurl_id,
                    sort_int
                )
                episodes.append(
                    "%s$%s" % (
                        clean_name,
                        value
                    )
                )
            if len(urls) < EP_PAGE_SIZE:
                break
            if total and len(episodes) >= total:
                break
            page += 1
            if page > 10:
                break
        if not episodes:
            play_url = str(vod.get("play_url") or "").strip()
            if play_url.startswith("http"):
                episodes.append(
                    "正片$%s" % play_url
                )
        return episodes

    async def _detail(self, video_id):
        raw_id = str(video_id or "").strip()
        if not raw_id:
            raise RuntimeError("未找到该影片")
        data = (await self._api(
            ("/Pc"+"/Resource/GetVodInfo"),
            {
                ("phone"+"_type"): 3,
                "vod_id": raw_id,
            }
        ))
        vod = data.get("vodInfo") or {}
        if not isinstance(vod, dict):
            raise RuntimeError("未找到该影片")
        vid = str(vod.get("vod_id") or "").strip()
        if not vid:
            raise RuntimeError("未找到该影片")
        vod_name = str(vod.get("vod_name") or "").strip()
        pic = self._pic(vod.get("pic"))
        episodes = (await self._episodes(vid, vod))
        if not episodes:
            raise RuntimeError("未找到可播放剧集")
        recs = data.get(('recomm'+'endVod')) or []
        rec_episodes = []
        rec_titles = []
        for rec in recs:
            if not isinstance(rec, dict):
                continue
            rec_id = str(rec.get("vod_id") or "").strip()
            rec_name = str(rec.get("vod_name") or "").strip()
            if not rec_id or not rec_name:
                continue
            if rec_id == vid:
                continue
            clean_name = re.sub(
                r"[$#]",
                "",
                rec_name
            ).strip()
            if not clean_name:
                continue
            rec_episodes.append(
                ("REC@@@%s"+"@@@%s") % (
                    rec_id,
                    urllib.parse.quote(clean_name),
                )
            )
            rec_titles.append(clean_name)
            if len(rec_episodes) >= 6:
                break
        play_from_items = []
        play_url_items = []
        play_from_items.append("小七专线")
        play_url_items.append("#".join(episodes))
        if rec_episodes:
            play_from_items.append("猜你喜欢")
            play_url_items.append("#".join(rec_episodes))
        actor_raw = str(vod.get(("v"+"od_actor")) or "").strip()
        names = []
        for name in actor_raw.split(","):
            clean = name.strip()
            if clean:
                names.append(clean)
        if names:
            actor = "，".join(names) + "，小七 TG群: @tvshare23"
        else:
            actor = self.brandActor
        meta = self._meta_text(vod.get(('v'+'od_continu')))
        if not meta:
            total_text = self._meta_text(vod.get(('v'+'od_total')))
            if total_text:
                meta = "全" + total_text + "集"
        if not meta:
            score = self._meta_text(vod.get(("vod"+"_scroe")))
            if score:
                meta = "评分 " + score
        brand_lines = [
            "小七影视官方交流群：@tvshare23",
            "当前主站：" + self.siteUrl,
            "━" * 28,
            "━" * 7,
        ]
        intro = str(vod.get(('vod'+'_use_content')) or "").strip()
        if intro:
            body = intro
        else:
            lines = []
            lines.append("标题：" + vod_name)
            lines.append("分类：" + self._type_name(vod.get("t_id")))
            lines.append("片源：" + self.siteUrl)
            lines.append("编号：" + vid)
            if rec_titles:
                lines.append("相关推荐：")
                for index, title in enumerate(rec_titles):
                    lines.append(
                        "%s. %s" % (
                            index + 1,
                            title
                        )
                    )
            body = "\n".join(lines)
        full = "\n".join(brand_lines) + "\n" + body
        vod_content = full
        for old, new in (
            (
                "&",
                "&amp;",
            ),
            (
                "<",
                "&lt;",
            ),
            (
                ">",
                "&gt;",
            ),
        ):
            vod_content = vod_content.replace(old, new)
        return {
            "list": [
                {
                    "vod_id": vid,
                    "vod_name": vod_name,
                    "vod_pic": pic,
                    "vod_bg": pic,
                    ('vod_back'+'ground'): pic,
                    ("vod_ban"+"ner"): pic,
                    ('vod_'+'actor'): actor,
                    ("vod_di"+"rector"): self.brandDirector,
                    ("vod_rema"+"rks"): format_remarks(
                        "小七影视",
                        meta
                    ),
                    ('vod_c'+'ontent'): vod_content,
                    ('vo'+'d_play_from'): "$$$".join(play_from_items),
                    ("vod_"+"play_url"): "$$$".join(play_url_items),
                },
            ],
        }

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
                    "msg": str(e) or "未找到该影片",
                }
            if not response.get("list"):
                return {
                    "list": [],
                    "msg": response.get("msg") or "未找到该影片",
                }
            responses.append(response)
        merged = []
        for response in responses:
            for item in response["list"]:
                merged.append(item)
        result = dict(responses[0])
        result["list"] = merged
        return result

    async def playerContent(self, flag, id, vipFlags=None):
        if not isinstance(vipFlags, list):
            vipFlags = []
        raw = str(id or "").strip()
        if raw.startswith("REC@@@"):
            parts = raw.split("@@@")
            if len(parts) < 2 or not parts[1]:
                return {
                    "parse": 0,
                    "msg": "播放地址无效",
                }
            rec_id = parts[1]
            try:
                data = (await self._api(
                    ('/'+'Pc/Resource/GetVodInfo'),
                    {
                        ("pho"+"ne_type"): 3,
                        "vod_id": rec_id,
                    }
                ))
            except Exception as e:
                return {
                    "parse": 0,
                    "msg": str(e) or "播放解析失败",
                }
            vod = data.get("vodInfo") or {}
            play_url = str(vod.get("play_url") or "").strip()
            if not play_url.startswith("http"):
                return {
                    "parse": 0,
                    "msg": "播放解析失败：未能取得直链",
                }
            return {
                "parse": 0,
                "url": play_url,
                "header": {
                    ("User-"+"Agent"): self._ua,
                },
            }
        if raw.startswith("http"):
            low = raw.lower()
            if ".m3u8" in low or ".mp4" in low:
                return {
                    "parse": 0,
                    "url": raw,
                    "header": {
                        ('User-A'+'gent'): self._ua,
                    },
                }
            return {
                "parse": 0,
                "msg": "播放地址无效",
            }
        parts = raw.split(":")
        if len(parts) != 3:
            return {
                "parse": 0,
                "msg": "播放地址无效",
            }
        vid = parts[0]
        vurl_id = parts[1]
        try:
            sort_int = int(parts[2])
        except Exception:
            return {
                "parse": 0,
                "msg": "播放地址无效",
            }
        if sort_int < 0:
            return {
                "parse": 0,
                "msg": "播放地址无效",
            }
        page = (max(sort_int, 1) - 1) // EP_PAGE_SIZE + 1
        try:
            data = (await self._api(
                ("/Pc/Reso"+"urce/GetOnePlayList"),
                {
                    ("p"+"hone_type"): 3,
                    "vod_id": vid,
                    "page": page,
                    "pageSize": EP_PAGE_SIZE,
                }
            ))
        except Exception as e:
            return {
                "parse": 0,
                "msg": str(e) or "播放解析失败",
            }
        urls = data.get("urls") or []
        for entry in urls:
            if not isinstance(entry, dict):
                continue
            if str(entry.get("vurl_id") or "") != vurl_id:
                continue
            play_url = str(entry.get("url") or "").strip()
            if not play_url.startswith("http"):
                continue
            return {
                "parse": 0,
                "url": play_url,
                "header": {
                    ('U'+'ser-Agent'): self._ua,
                },
            }
        return {
            "parse": 0,
            "msg": "播放解析失败：未能取得直链",
        }

    def liveContent(self, url=""):
        return ""

    def action(self, action):
        return {"msg": "ok"}

    async def proxy(self, params):
        if not isinstance(params, dict):
            return [
                400,
                ('t'+'ext/plain'),
                b"",
            ]
        target = str(params.get("url") or "").strip()
        if not target.startswith("http"):
            return [
                400,
                ("tex"+"t/plain"),
                b"",
            ]
        try:
            resp = (await self.net.req(
                target,
                {
                    "headers": {
                        ('Use'+'r-Agent'): self._ua,
                        "Referer": self.siteOrigin + "/",
                    },
                    "timeout": TIMEOUT_MS,
                    "buffer": 3,
                },
            ))
        except Exception:
            return [
                502,
                ('text/pla'+'in'),
                b"",
            ]
        if resp.get("error"):
            return [
                502,
                ("text/pl"+"ain"),
                b"",
            ]
        code = resp.get("code", 0)
        if not 200 <= code < 300:
            return [
                code,
                ('text'+'/plain'),
                b"",
            ]
        body = resp.get("content", b"")
        if isinstance(body, str):
            body = body.encode("utf-8")
        if len(body) > 20 * 1_024 * 0x400:
            return [
                413,
                ("text/pla"+"in"),
                b"",
            ]
        mime = self._image_mime(body)
        if not mime:
            return [
                502,
                ('text/'+'plain'),
                b"",
            ]
        return [
            200,
            mime,
            body,
        ]

    def _image_mime(self, body):
        if body[:3] == b"\xff\xd8\xff":
            return ('im'+'age/jpeg')
        if body[:8] == b"\x89PNG\r\n\x1a\n":
            return ("imag"+"e/png")
        if body[:6] in (b"GIF87a", b"GIF89a"):
            return ('i'+'mage/gif')
        if len(body) > 12 and body[:4] == b"RIFF":
            if body[8:12] == b"WEBP":
                return ("ima"+"ge/webp")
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
