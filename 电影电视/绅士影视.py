# -*- coding: utf-8 -*-
# @name 绅士影视
# @version 1.0.0
# @downloadURL https://raw.githubusercontent.com/becauseyour/yingshi/main/电影电视/绅士影视.py
# @description 绅士影视（OmniBox 适配版）：源自 FongMi v1.1.0，home/category/detail/search/play handler；不使用新版 SDK 已移除的方法
import gzip
import json
import re
import zlib
from urllib.parse import quote, urlsplit

from spider_runner import OmniBox, run

TIMEOUT_MS = 0X1F40
PAGE_SIZE = 20

COUNT_PATTERN = re.compile(
    r"(共\s*\d+\s*(集|首|部|个|条|话|片段)|全\s*\d+\s*(集|部)|解析汇聚)"
)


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
    SOURCES = [
        {"name": "非凡", "q": "HD", "kind": "direct", "parser": "", "token": "",
         "api": ("https"+"://api.ffzyapi.com/api.php/provide/vod/from/ffm3u8?ac=detail&pg=[Page]&wd=[Query]"),
         "api2": ('https:'+'//api.ffzyapi.com/api.php/provide/vod/from/ffm3u8?ac=detail&ids=[ID]')},
        {"name": "极速", "q": "HD", "kind": "direct", "parser": "", "token": "",
         "api": ("https://"+"jszyapi.com/api.php/provide/vod/from/jsm3u8?ac=detail&pg=[Page]&wd=[Query]"),
         "api2": ("h"+"ttps://jszyapi.com/api.php/provide/vod/from/jsm3u8?ac=detail&ids=[ID]")},
        {"name": "豪华", "q": "HD", "kind": "direct", "parser": "", "token": "",
         "api": ('h'+'ttps://hhzyapi.com/api.php/provide/vod/from/hhm3u8?ac=detail&pg=[Page]&wd=[Query]'),
         "api2": ('h'+'ttps://hhzyapi.com/api.php/provide/vod/from/hhm3u8?ac=detail&ids=[ID]')},
        {"name": "速播", "q": "HD", "kind": "direct", "parser": "", "token": "",
         "api": ("htt"+"ps://subocaiji.com/api.php/provide/vod/from/subm3u8?ac=detail&pg=[Page]&wd=[Query]"),
         "api2": ('htt'+'ps://subocaiji.com/api.php/provide/vod/from/subm3u8?ac=detail&ids=[ID]')},
        {"name": "天堂", "q": "HD", "kind": "direct", "parser": "", "token": "",
         "api": ('http://c'+'aiji.dyttzyapi.com/api.php/provide/vod/from/dyttm3u8?ac=detail&pg=[Page]&wd=[Query]'),
         "api2": ("http://"+"caiji.dyttzyapi.com/api.php/provide/vod/from/dyttm3u8?ac=detail&ids=[ID]")},
        {"name": "极影4K", "q": "4K", "kind": "parse", "parser": ('175.'+'24.181.180'), "token": "JYY",
         "api": ("http:/"+"/101.201.171.207:802/api.php/provide/vod/?ac=detail&pg=[Page]&wd=[Query]"),
         "api2": ("http://1"+"01.201.171.207:802/api.php/provide/vod/?ac=detail&ids=[ID]")},
        {"name": "绅4K·P", "q": "4K", "kind": "parse", "parser": ('jx.me'+'ilinvps.com'), "token": "",
         "api": ('ht'+'tps://cms.meilinvps.com/api.php/provide/vod/?ac=detail&pg=[Page]&wd=[Query]'),
         "api2": ("http"+"s://cms.meilinvps.com/api.php/provide/vod/?ac=detail&ids=[ID]")},
        {"name": "绅4K·C", "q": "4K", "kind": "parse", "parser": ('1'+'23jx.vip'), "token": "zijian",
         "api": ("htt"+"ps://cms.123jx.vip/api.php/provide/vod/?ac=detail&pg=[Page]&wd=[Query]"),
         "api2": ("https"+"://cms.123jx.vip/api.php/provide/vod/?ac=detail&ids=[ID]")},
        {"name": "绅2K·P", "q": "2K", "kind": "parse", "parser": ('tvapp.'+'eu.org'), "token": "co",
         "api": ("http://d"+"own-hk1.1ljx.com:10800/c_api/co_cj/?ac=detail&pg=[Page]&wd=[Query]"),
         "api2": ("h"+"ttp://down-hk1.1ljx.com:10800/c_api/co_cj/?ac=detail&ids=[ID]")},
        {"name": "绅4K·E", "q": "4K", "kind": "parse", "parser": ('1'+'75.24.181.180'), "token": "CO4K",
         "api": ('h'+'ttps://co4k.1ljx.com:32010/c_api/co4k_cj?ac=detail&pg=[Page]&wd=[Query]'),
         "api2": ("htt"+"ps://co4k.1ljx.com:32010/c_api/co4k_cj?ac=detail&ids=[ID]")},
        {"name": "灵虎", "q": "HD", "kind": "parse", "parser": "", "token": "",
         "api": ('htt'+'ps://app7.555618.xyz/api.php/getappapi.index/searchList'),
         "api2": ""}
    ]
    PARSERS = [
        {"name": "组豪富英", "api": ('https://'+'coffee-5c93e1f751eb.edge.tvapp.eu.org:31000/api/?key=6f8622b2-8402-43c9-ae29-0adaa292bc71&url=')},
        {"name": "组4K·P", "api": ("https:/"+"/jx.meilinvps.com/api/?key=7dba17e4cc9b887faf7afaf9a20fd391&url=")},
        {"name": "组4K·C", "api": ('http'+'s://vip1.123jx.vip/api/?key=f60311e9bc7c1eac9dcaf5e336647b65&url=')},
        {"name": "组C4K·E", "api": ("http:/"+"/175.24.181.180:5000/api/jiexi/common?Key=Dg3tqWmzSgcKGlZY2c&url=")}
    ]
    RANK = {"4K": 5, "2K": 4, "1080P": 3, "720P": 2, "HD": 1, "": 0}
    TABS = [("movie", "电影"), ("tv", "电视剧"), ("va", "综艺"), ("ct", "动漫"), ("short", "短剧"), ("doc", "纪录片")]
    SUB_CLASSES = {
        "movie": ["全部", "动作片", "喜剧片", "爱情片", "科幻片", "恐怖片", "剧情片", "战争片", "惊悚片", "犯罪片", "悬疑片", "动画片"],
        "tv": ["全部", "国产剧", "香港剧", "台湾剧", "韩国剧", "日本剧", "欧美剧", "泰国剧", "海外剧"],
        "va": ["全部", "大陆综艺", "港台综艺", "日韩综艺", "欧美综艺", "真人秀", "脱口秀"],
        "ct": ["全部", "国产动漫", "日本动漫", "欧美动漫", "海外动漫", "热血", "科幻", "恋爱"],
        "short": ["全部", "微短剧", "爽剧", "古装短剧", "都市短剧", "反转短剧"],
        "doc": ["全部", "历史", "自然", "地理", "人物", "军事", "探索"]
    }
    AREAS = ["", "大陆", "香港", "台湾", "美国", "韩国", "日本", "泰国", "英国", "法国", "其它"]
    YEARS = ["", "2026", "2025", "2024", "2023", "2022", "2021", "2020", "2019", "2018", "2017", ("2010-201"+"6"), "更早"]
    SORTS = [("按更新", "time"), ("按热度", "hits"), ("按评分", "score")]
    SRC_RATIO = {"非凡": 0.7, "极速": 0.72, "豪华": 0.72, "速播": 0.72, "天堂": 0.73,
                 "极影4K": 0.56, "绅4K·P": 0.72, "绅4K·C": 0.71, "绅2K·P": 0.75, "绅4K·E": 0.75, "灵虎": 0.72}
    NO_COVER = ('https'+'://dummyimage.com/600x338/222222/ffffff.png&text=NO_COVER')
    TOKEN_PARSERS = [
        ("CO4K", ('17'+'5.24.181.180')),
        ("co_egg", ("tvap"+"p.eu.org")),
        ("co_", ('t'+'vapp.eu.org')),
        ("zijian", ("123"+"jx.vip")),
        ("JYY", ("175.2"+"4.181.180"))
    ]
    CLASS_SNAPSHOT = {
 "非凡": {
  "subMap": {
   "电影片": "1",
   "连续剧": "2",
   "综艺片": "3",
   "动漫片": "4",
   "动作片": "6",
   "喜剧片": "7",
   "爱情片": "8",
   "科幻片": "9",
   "恐怖片": "10",
   "剧情片": "11",
   "战争片": "12",
   "国产剧": "13",
   "香港剧": "14",
   "韩国剧": "15",
   "欧美剧": "16",
   "记录片": "20",
   "台湾剧": "21",
   "日本剧": "22",
   "海外剧": "23",
   "泰国剧": "24",
   "大陆综艺": "25",
   "港台综艺": "26",
   "日韩综艺": "27",
   "欧美综艺": "28",
   "国产动漫": "29",
   "日韩动漫": "30",
   "欧美动漫": "31",
   "港台动漫": "32",
   "海外动漫": "33",
   "伦理片": "34",
   "短剧": "36"
  },
  "tabToTid": {
   "movie": "1",
   "tv": "2",
   "va": "3",
   "ct": "4",
   "short": "36",
   "doc": "20"
  },
  ('tabToF'+'irstSub'): {
   "movie": "6",
   "tv": "13",
   "va": "25",
   "ct": "29"
  }
 },
 "极速": {
  "subMap": {
   "电视剧": "1",
   "电影": "2",
   "欧美剧": "3",
   "香港剧": "4",
   "韩剧": "5",
   "日剧": "6",
   "马泰剧": "7",
   "伦理片": "8",
   "动作片": "9",
   "爱情片": "10",
   "喜剧片": "11",
   "科幻片": "12",
   "恐怖片": "13",
   "剧情片": "14",
   "战争片": "15",
   "记录片": "16",
   "动漫": "17",
   "内地剧": "20",
   "动画片": "23",
   "中国动漫": "24",
   "日本动漫": "25",
   "欧美动漫": "26",
   "综艺": "27",
   "台湾剧": "28",
   "体育赛事": "29",
   "大陆综艺": "30",
   "日韩综艺": "31",
   "港台综艺": "32",
   "欧美综艺": "33",
   "灾难片": "34",
   "悬疑片": "35",
   "犯罪片": "36",
   "奇幻片": "37",
   "短剧": "38",
   "预告片": "39",
   "足球": "40",
   "篮球": "41",
   "台球": "42",
   "其他赛事": "43",
   "古装仙侠": "45",
   "现代都市": "46",
   "穿越年代": "47",
   "言情总裁": "48",
   "重生民国": "49",
   "反转爽剧": "50",
   "脑洞悬疑": "52",
   "擦边短剧": "53",
   "AI漫剧": "54"
  },
  "tabToTid": {
   "movie": "2",
   "tv": "1",
   "va": "27",
   "ct": "17",
   "short": "38",
   "doc": "16"
  },
  ("tabToFir"+"stSub"): {
   "movie": "9",
   "tv": "3",
   "va": "30",
   "ct": "25"
  }
 },
 "豪华": {
  "subMap": {
   "电视剧": "1",
   "电影": "2",
   "欧美剧": "3",
   "香港剧": "4",
   "韩剧": "5",
   "日剧": "6",
   "马泰剧": "7",
   "伦理片": "8",
   "动作片": "9",
   "爱情片": "10",
   "喜剧片": "11",
   "科幻片": "12",
   "恐怖片": "13",
   "剧情片": "14",
   "战争片": "15",
   "记录片": "16",
   "动漫": "17",
   "内地剧": "20",
   "动画片": "23",
   "中国动漫": "24",
   "日本动漫": "25",
   "欧美动漫": "26",
   "综艺": "27",
   "台湾剧": "28",
   "大陆综艺": "30",
   "日韩综艺": "31",
   "港台综艺": "32",
   "欧美综艺": "33",
   "灾难片": "34",
   "悬疑片": "35",
   "犯罪片": "36",
   "奇幻片": "37",
   "短剧": "38",
   "预告片": "39",
   "体育赛事": "40",
   "足球": "41",
   "篮球": "42",
   "台球": "43",
   "其他赛事": "44",
   "古装仙侠": "45",
   "现代都市": "46",
   "穿越年代": "47",
   "言情总裁": "48",
   "重生民国": "49",
   "反转爽剧": "50",
   "脑洞悬疑": "51",
   "擦边短剧": "52",
   "AI漫剧": "53"
  },
  "tabToTid": {
   "movie": "2",
   "tv": "1",
   "va": "27",
   "ct": "17",
   "short": "38",
   "doc": "16"
  },
  ("t"+"abToFirstSub"): {
   "movie": "9",
   "tv": "3",
   "va": "30",
   "ct": "25"
  }
 },
 "速播": {
  "subMap": {
   "电影": "1",
   "电视剧": "2",
   "动漫": "3",
   "综艺": "4",
   "纪录片": "5",
   "动作片": "6",
   "爱情片": "7",
   "科幻片": "8",
   "战争片": "9",
   "剧情片": "10",
   "恐怖片": "11",
   "喜剧片": "12",
   "动漫电影": "13",
   "大陆剧": "14",
   "台湾剧": "15",
   "韩剧": "16",
   "美剧": "17",
   "港澳剧": "18",
   "日剧": "20",
   "泰剧": "21",
   "伦理片": "22",
   "体育赛事": "23",
   "中国动漫": "24",
   "日本动漫": "25",
   "欧美动漫": "26",
   "短剧": "27",
   "预告片": "28",
   "足球": "29",
   "篮球": "30",
   "台球": "31",
   "其他赛事": "32",
   "大陆综艺": "33",
   "日韩综艺": "34",
   "港台综艺": "35",
   "欧美综艺": "36",
   "古装仙侠": "37",
   "现代都市": "38",
   "穿越年代": "39",
   "言情总裁": "40",
   "重生民国": "41",
   "反转爽剧": "42",
   "脑洞悬疑": "43",
   "擦边短剧": "44",
   "AI漫剧": "45"
  },
  "tabToTid": {
   "movie": "1",
   "tv": "2",
   "va": "4",
   "ct": "3",
   "short": "27",
   "doc": "5"
  },
  ('t'+'abToFirstSub'): {
   "movie": "6",
   "va": "33",
   "ct": "25"
  }
 },
 "天堂": {
  "subMap": {
   "电影片": "1",
   "连续剧": "2",
   "综艺片": "3",
   "动漫片": "4",
   "动作片": "6",
   "喜剧片": "7",
   "爱情片": "8",
   "科幻片": "9",
   "恐怖片": "10",
   "剧情片": "11",
   "战争片": "12",
   "国产剧": "13",
   "香港剧": "14",
   "韩国剧": "15",
   "欧美剧": "16",
   "记录片": "20",
   "台湾剧": "21",
   "日本剧": "22",
   "海外剧": "23",
   "泰国剧": "24",
   "大陆综艺": "25",
   "港台综艺": "26",
   "日韩综艺": "27",
   "欧美综艺": "28",
   "国产动漫": "29",
   "日韩动漫": "30",
   "欧美动漫": "31",
   "港台动漫": "32",
   "海外动漫": "33",
   "伦理片": "34",
   "短剧": "36",
   "动画片": "37"
  },
  "tabToTid": {
   "movie": "1",
   "tv": "2",
   "va": "3",
   "ct": "4",
   "short": "36",
   "doc": "20"
  },
  ('t'+'abToFirstSub'): {
   "movie": "6",
   "tv": "13",
   "va": "25",
   "ct": "29"
  }
 },
 "极影4K": {
  "subMap": {
   "01": "20",
   "02": "21",
   "03": "22",
   "04": "23",
   "测试6": "24",
   "测试5": "25",
   "测试4": "26",
   "❤️新4k综艺❤️": "27",
   "4k怀旧经典影片❤️": "28",
   "❤️4k欧美.韩.剧集": "29",
   "❤️邵氏经典4k修复臻彩": "30",
   "❤️新4k国外臻彩大片": "31",
   "❤️新4k动漫": "32",
   "❤️新4k电影": "33",
   "❤️新4k电视剧": "34"
  },
  "tabToTid": {},
  ("tab"+"ToFirstSub"): {}
 },
 "绅4K·P": {
  "subMap": {},
  "tabToTid": {},
  ('tab'+'ToFirstSub'): {}
 },
 "绅4K·C": {
  "subMap": {
   "动漫": "20",
   "国产剧": "21",
   "海外剧": "22",
   "纪录片": "23",
   "综艺": "24",
   "电影": "25",
   "漫剧": "26",
   "少儿": "27",
   "海外电影": "29",
   "番剧": "30",
   "短剧": "31",
   "真人剧": "32",
   "ai剧": "34",
   "小说": "35",
   "漫画": "37"
  },
  "tabToTid": {
   "movie": "25",
   "va": "24",
   "ct": "20",
   "short": "31",
   "doc": "23",
   "tv": "21"
  },
  ('tabToFir'+'stSub'): {
   "tv": "21",
   "ct": "30"
  }
 },
 "绅2K·P": {
  "subMap": {
   "电视剧": "1",
   "电影": "2",
   "动漫": "3",
   "综艺": "4",
   "少儿": "5",
   "纪录片": "6",
   "短剧": "14",
   "番剧": "15"
  },
  "tabToTid": {
   "movie": "2",
   "tv": "1",
   "va": "4",
   "ct": "3",
   "short": "14",
   "doc": "6"
  },
  ("tabToFi"+"rstSub"): {
   "ct": "15"
  }
 },
 "绅4K·E": {
  "subMap": {
   "电视剧": "1",
   "电影": "2",
   "动漫": "3",
   "综艺": "4",
   "少儿": "5",
   "纪录片": "6",
   "4K": "7",
   "系统通知": "8",
   "短剧": "9",
   "Netflix": "10",
   "番剧": "11",
   "哔哩": "12",
   "动漫演员": "13"
  },
  "tabToTid": {
   "movie": "2",
   "tv": "1",
   "va": "4",
   "ct": "3",
   "short": "9",
   "doc": "6"
  },
  ('tabT'+'oFirstSub'): {
   "ct": "11"
  }
 }
}


    def __init__(self):
        self.net = _OmniNet()
        self.siteName = "绅士影视"
        self.siteUrl = ("https:"+"//api.ffzyapi.com")
        self.brandName = "蝴蝶影视"
        self.brandActor = "🦋 TG群: @tvshare23"
        self.brandDirector = "🦋 蝴蝶影视"
        self.ua = ("Mozilla/"+"5.0 (Linux; Android 14) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120 Mobile Safari/537.36")
        self.options = {}
        self.srcMap = {}
        for src in self.SOURCES:
            self.srcMap[src["name"]] = src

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

    def _decode(self, raw, headers):
        if isinstance(raw, str):
            raw = raw.encode("utf-8", "ignore")
        raw = raw or b""
        enc = ""
        if isinstance(headers, dict):
            enc = headers.get(('Conte'+'nt-Encoding')) or headers.get(('co'+'ntent-encoding')) or ""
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
        return raw.decode("utf-8", errors="ignore")

    async def _fetch_text(self, url):
        h = {
            ("User"+"-Agent"): self.ua,
            "Accept": ('a'+'pplication/json, text/plain, */*'),
            ("Acc"+"ept-Encoding"): ("gzip,"+" deflate")
        }
        try:
            resp = (await self.net.req(url, {
                "headers": h,
                "timeout": TIMEOUT_MS,
                "buffer": 3,
            }))
        except Exception:
            return ""
        if not isinstance(resp, dict) or resp.get("error"):
            return ""
        if int(resp.get("code") or 0) != 200:
            return ""
        return self._decode(resp.get("content"), resp.get("headers"))

    async def _fetch_json(self, url):
        for attempt in range(2):
            text = (await self._fetch_text(url))
            if not text:
                continue
            try:
                data = json.loads(text)
                if isinstance(data, (dict, list)):
                    return data
            except Exception:
                pass
            m = re.search(r"\{[\s\S]*\}", text)
            if m:
                try:
                    return json.loads(m.group(0))
                except Exception:
                    pass
        return None

    def _swap_origin(self, url, host):
        s = str(url or "")
        p = s.find("://")
        if p < 0:
            return s
        slash = s.find("/", p + 3)
        if slash < 0:
            return host
        return host + s[slash:]

    def _origin(self, url):
        s = str(url or "")
        p = s.find("://")
        if p < 0:
            return s
        slash = s.find("/", p + 3)
        if slash < 0:
            return s
        return s[:slash]

    def _src_api(self, src):
        if src["name"] == self.SOURCES[0]["name"]:
            return self._swap_origin(src["api"], self.siteUrl)
        return src["api"]

    def _src_api2(self, src):
        if not src.get("api2"):
            return ""
        if src["name"] == self.SOURCES[0]["name"]:
            return self._swap_origin(src["api2"], self.siteUrl)
        return src["api2"]

    def _fill(self, tpl, page, query, tid=""):
        u = str(tpl or "").replace("[Page]", str(page))
        u = u.replace("[Query]", query or "")
        u = u.replace("[ID]", str(tid or ""))
        if "[Query]" not in str(tpl or "") and query:
            u += "&wd=" + query
        return u

    def _fix_pic(self, pic):
        p = str(pic or "").strip()
        if not p:
            return self.NO_COVER
        return p

    def _card(self, row, src):
        if not isinstance(row, dict):
            return None
        vid = row.get("vod_id")
        if vid is None or str(vid) == "":
            return None
        name = str(row.get("vod_name") or "").strip()
        if not name:
            return None
        year = str(row.get("vod_year") or "").strip()
        remarks = str(row.get(('vod_re'+'marks')) or "")
        meta = (year + " " + remarks).strip()
        return {
            "vod_id": src["name"] + "@" + str(vid),
            "vod_name": name,
            "vod_pic": self._fix_pic(row.get("vod_pic") or row.get(("vod_pic_"+"thumb")) or ""),
            ("v"+"od_remarks"): format_remarks(self.brandName, meta),
            "style": {"type": "rect", "ratio": self.SRC_RATIO.get(src["name"], 0.72)}
        }

    def _cards(self, data, src):
        out = []
        if isinstance(data, dict) and isinstance(data.get("list"), list):
            for row in data["list"]:
                card = self._card(row, src)
                if card:
                    out.append(card)
        return out

    def _page_fields(self, data, page, cards):
        total = 0
        pagecount = 0
        if isinstance(data, dict):
            try:
                total = int(data.get("total") or 0)
            except Exception:
                total = 0
            try:
                pagecount = int(data.get(('p'+'agecount')) or 0)
            except Exception:
                pagecount = 0
        if not cards:
            return 1, 0
        if pagecount >= 1:
            return pagecount, total
        if len(cards) >= PAGE_SIZE:
            return page + 1, total
        return page, total

    def homeContent(self, filter):
        classes = []
        for tab_id, tab_name in self.TABS:
            classes.append({"type_id": tab_id, ('t'+'ype_name'): tab_name})
        result = {"class": classes}
        if filter:
            result["filters"] = {}
            for tab_id, tab_name in self.TABS:
                rows = []
                sub_values = []
                for sub in self.SUB_CLASSES.get(tab_id, ["全部"]):
                    sub_values.append({"n": sub, "v": "" if sub == "全部" else sub})
                rows.append({"key": "sub", "name": "剧情", "init": "", "value": sub_values})
                site_values = [{"n": "默认最优", "v": ""}]
                for src in self.SOURCES:
                    site_values.append({"n": src["name"], "v": src["name"]})
                rows.append({"key": "site", "name": "线路", "init": "", "value": site_values})
                area_values = []
                for a in self.AREAS:
                    area_values.append({"n": a if a else "全部", "v": a})
                rows.append({"key": "area", "name": "地区", "init": "", "value": area_values})
                year_values = []
                for y in self.YEARS:
                    year_values.append({"n": y if y else "全部", "v": y})
                rows.append({"key": "year", "name": "年份", "init": "", "value": year_values})
                sort_values = []
                for n, v in self.SORTS:
                    sort_values.append({"n": n, "v": v})
                rows.append({"key": "by", "name": "排序", "init": "time", "value": sort_values})
                result["filters"][tab_id] = rows
        return result

    async def homeVideoContent(self):
        for src in self.SOURCES:
            data = (await self._fetch_json(self._fill(self._src_api(src), 1, "")))
            cards = self._cards(data, src)
            if cards:
                return {"list": cards[:20]}
        return {"list": []}

    def _page_num(self, pg):
        try:
            page = int(pg)
        except Exception:
            page = 1
        return page if page >= 1 else 1

    def _empty(self, page):
        return {"list": [], "page": page, ("pag"+"ecount"): 1, "limit": PAGE_SIZE, "total": 0}

    async def _fetch_category_page(self, src, page, target_t, sub_name, filters):
        u = self._fill(self._src_api(src), page, "")
        if target_t:
            u += "&t=" + str(target_t)
        elif sub_name:
            u += "&class=" + quote(sub_name)
        if filters.get("area"):
            u += "&area=" + quote(str(filters["area"]))
        if filters.get("year"):
            u += "&year=" + quote(str(filters["year"]))
        if filters.get("by"):
            u += "&by=" + quote(str(filters["by"]))
        return (await self._fetch_json(u))

    async def categoryContent(self, tid, pg, filter, extend):
        page = self._page_num(pg)
        tab_id = str(tid or "")
        filters = extend if isinstance(extend, dict) else {}
        src = self.SOURCES[0]
        want_site = str(filters.get("site") or "")
        if want_site and want_site in self.srcMap:
            src = self.srcMap[want_site]
        maps = self.CLASS_SNAPSHOT.get(src["name"]) or {"subMap": {}, "tabToTid": {}, ('tab'+'ToFirstSub'): {}}
        sub_map = maps.get("subMap") or {}
        sub_name = str(filters.get("sub") or "")
        real_t = ""
        if sub_name:
            if sub_name in sub_map:
                real_t = sub_map[sub_name]
            else:
                for k, v in sub_map.items():
                    if sub_name in k or k in sub_name:
                        real_t = v
                        break
        else:
            real_t = (maps.get("tabToTid") or {}).get(tab_id, "")
        data = (await self._fetch_category_page(src, page, real_t, sub_name, filters))
        cards = self._cards(data, src)
        if not cards:
            fb = (maps.get(('tabToFir'+'stSub')) or {}).get(tab_id, "")
            if fb and fb != real_t:
                data = (await self._fetch_category_page(src, page, fb, sub_name, filters))
                cards = self._cards(data, src)
        if not cards:
            data = (await self._fetch_json(self._fill(self._src_api(src), page, "")))
            cards = self._cards(data, src)
        if not cards:
            return self._empty(page)
        pagecount, total = self._page_fields(data, page, cards)
        return {"list": cards, "page": page, ("pagecou"+"nt"): pagecount, "limit": PAGE_SIZE, "total": total}

    async def searchContent(self, key, quick, pg="1"):
        page = self._page_num(pg)
        keyword = str(key or "").strip()
        if not keyword:
            return self._empty(page)
        targets = []
        for src in self.SOURCES:
            if src.get("api") and src.get("kind") == "direct" and len(targets) < 4:
                targets.append(src)
        out = []
        seen = set()
        for src in targets:
            data = (await self._fetch_json(self._fill(self._src_api(src), page, quote(keyword))))
            if isinstance(data, dict) and isinstance(data.get("list"), list):
                for row in data["list"]:
                    card = self._card(row, src)
                    if not card:
                        continue
                    dedupe_key = card["vod_name"] + "|" + str(row.get("vod_year") or "")
                    if dedupe_key in seen:
                        continue
                    seen.add(dedupe_key)
                    out.append(card)
        if not out:
            return self._empty(page)
        return {"list": out, "page": page, ('page'+'count'): page + 1, "limit": PAGE_SIZE, "total": 0}

    def _split_groups(self, from_s, url_s):
        fs = [x.strip() for x in str(from_s or "").split("$$$")]
        us = str(url_s or "").split("$$$")
        out = []
        for j, u in enumerate(us):
            if not (u or "").strip():
                continue
            out.append((fs[j] if j < len(fs) else "", u.strip()))
        if not out:
            out.append(("", str(url_s or "")))
        return out

    def _is_direct(self, s):
        path = urlsplit(str(s or "")).path.lower()
        return path.endswith((".m3u8", ".mp4", ".flv", ".ts", ".mkv"))

    def _tier_of(self, src, note, sample):
        best = src.get("q") or "HD"
        hay = ((note or "") + " " + (sample or "") + " " + (src.get("name") or "")).upper()
        checks = [("4K", "4K"), ("2160P", "4K"), ("2K", "2K"), ("1440P", "2K"), ("1080P", "1080P"), ("720P", "720P"), ("FHD", "1080P"), ("HD", "HD")]
        for marker, tier in checks:
            if marker in hay and self.RANK.get(tier, 0) > self.RANK.get(best, 0):
                best = tier
        return best

    def _mk_lines(self, src, item, score):
        lines = []
        groups = self._split_groups(item.get(("vod_pl"+"ay_from")) or "", item.get(("vod_play"+"_url")) or "")
        for note, grp in groups:
            m = re.search(r"\$([^$#]+)", grp)
            sample = m.group(1) if m else ""
            tier = self._tier_of(src, note, sample)
            lines.append({
                "name": tier + "·" + src["name"],
                "grp": grp,
                "tier": tier,
                "direct": self._is_direct(sample),
                "score": score,
                "src_name": src["name"]
            })
        return lines

    def _norm_text(self, t):
        return re.sub(r"[\s\-_\u00b7:\uff1a,\uff0c.\u3002()\uff08\uff09\[\]!\uff01?\uff1f'\x22]+", "", str(t or "")).lower()

    def _score_match(self, want, got, wy, gy):
        a = self._norm_text(want)
        b = self._norm_text(got)
        if not a or not b:
            return -1
        if a == b:
            s = 100
        elif b.startswith(a) or a.startswith(b):
            s = 85
        elif b in a or a in b:
            s = 70
        else:
            return -1
        if wy and gy:
            try:
                iw = int(str(wy)[:4])
                ig = int(str(gy)[:4])
                dy = abs(iw - ig)
                if dy == 0:
                    s += 8
                elif dy <= 1:
                    s += 4
                else:
                    s -= 25
            except Exception:
                pass
        return s

    async def _cross_source(self, src, name, year):
        try:
            r = (await self._fetch_json(self._fill(self._src_api(src), 1, quote(name))))
            if not isinstance(r, dict) or not isinstance(r.get("list"), list) or not r["list"]:
                return None
            best = None
            bs = 0
            for it in r["list"][:5]:
                sc = self._score_match(name, it.get("vod_name") or "", year, str(it.get("vod_year") or ""))
                if sc > bs:
                    bs = sc
                    best = it
            if not best or bs < 75:
                return None
            api2 = self._src_api2(src)
            if not api2:
                return None
            det = (await self._fetch_json(api2.replace("[ID]", str(best.get("vod_id")))))
            if not isinstance(det, dict) or not isinstance(det.get("list"), list) or not det["list"]:
                return None
            item0 = det["list"][0]
            if not item0.get(('vod_p'+'lay_url')):
                return None
            return {"score": bs, "src": src, "item": item0}
        except Exception:
            return None

    def _clean(self, value):
        text = str(value if value is not None else "")
        text = re.sub(r"<[^>]+>", "", text)
        return re.sub(r"\s+", " ", text).strip()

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
        vod_id = str(video_id or "")
        if not vod_id:
            raise ValueError(('em'+'pty video id'))
        src = self.SOURCES[0]
        vid = vod_id
        if "@" in vod_id:
            nm, rest = vod_id.split("@", 1)
            if nm in self.srcMap:
                src = self.srcMap[nm]
            vid = rest
        api2 = self._src_api2(src)
        if not api2:
            raise RuntimeError("该线路无详情接口")
        data = (await self._fetch_json(api2.replace("[ID]", vid)))
        if data is None:
            raise RuntimeError("详情接口异常")
        if not isinstance(data, dict) or not isinstance(data.get("list"), list) or not data["list"]:
            raise ValueError("未找到该视频")
        main = data["list"][0]
        name = str(main.get("vod_name") or "")
        year = str(main.get("vod_year") or "")
        lines = self._mk_lines(src, main, 100)
        cands = []
        for s0 in self.SOURCES:
            if s0["name"] != src["name"] and s0.get("api2") and s0.get("kind") == "direct" and len(cands) < 3:
                cands.append(s0)
        for cand in cands:
            got = (await self._cross_source(cand, name, year))
            if got:
                lines.extend(self._mk_lines(got["src"], got["item"], got["score"]))
        lines.sort(key=lambda x: (-self.RANK.get(x["tier"], 0), 0 if x["direct"] else 1, -x["score"]))
        lines = lines[:6]
        play_from = []
        play_url = []
        for line in lines:
            eps = []
            for seg in str(line["grp"] or "").split("#"):
                seg = seg.strip()
                if not seg:
                    continue
                t = "正片"
                u = seg
                di = seg.find("$")
                if di >= 0:
                    t = seg[:di]
                    u = seg[di + 1:]
                u = (u or "").strip()
                if not u:
                    continue
                u = u.replace("#", "%23").replace("$", "%24")
                ep_name = (t or "").strip().replace("$", "").replace("#", "") or "正片"
                eps.append("%s$%s" % (ep_name, u))
            if eps:
                play_from.append(line["name"])
                play_url.append("#".join(eps))
        if not play_from:
            raise RuntimeError("详情无播放线路，接口异常")
        remarks = str(main.get(("vod_"+"remarks")) or "")
        meta = (year + " " + remarks).strip()
        type_name = str(main.get(('t'+'ype_name')) or "").strip()
        if not type_name:
            tags = [t.strip() for t in re.split(r"[,，、]", str(main.get(("vod"+"_class")) or "")) if t.strip()]
            type_name = tags[0] if tags else ""
        cover = self._fix_pic(main.get("vod_pic") or "")
        content_lines = self._brand_block()
        body = self._clean_intro(self._clean(main.get(("vod_c"+"ontent")) or ""))
        if not body:
            body = self._structured_body(name, type_name, src["name"], vid, [])
        if body:
            content_lines.append(body)
        vod = {
            "vod_id": vod_id,
            "vod_name": name,
            "vod_pic": cover,
            "vod_bg": cover,
            ('vod_ba'+'ckground'): cover,
            ("vod_bann"+"er"): cover,
            "vod_year": year,
            ("v"+"od_actor"): self.brandActor,
            ('v'+'od_director'): self.brandDirector,
            ('v'+'od_remarks'): format_remarks(self.brandName, meta),
            ("vod"+"_content"): "\n".join(content_lines),
            ('vod'+'_play_from'): "$$$".join(play_from),
            ('vod_play'+'_url'): "$$$".join(play_url),
            ("type_na"+"me"): type_name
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

    async def _parse_url(self, token_url, prefer):
        if not token_url:
            return ""
        cands = []
        if prefer:
            for p in self.PARSERS:
                if prefer in p["api"]:
                    cands.append(p)
        for p in self.PARSERS:
            if p not in cands:
                cands.append(p)
        for p in cands:
            txt = (await self._fetch_text(p["api"] + token_url))
            if not txt:
                continue
            found = ""
            for m in re.finditer(r'"(url|Url|URL|play_url|data)"\s*:\s*"([^"]+)"', txt):
                v = m.group(2).replace("\\/", "/")
                if re.search(r"\.(m3u8|mp4)", v, re.I):
                    found = v
                    break
            if found:
                return found
            flat = txt.replace("\\/", "/")
            m2 = re.search(r"https?://[^\"'\s<>]+?\.(m3u8|mp4)[^\"'\s<>]*", flat)
            if m2:
                return m2.group(0)
        return ""

    def _play_result(self, url, headers):
        path = urlsplit(str(url or "")).path.lower()
        result = {"parse": 0, "url": url, "header": headers}
        if not path.endswith((".m3u8", ".mp4", ".flv", ".ts", ".mkv")):
            result["format"] = "hls"
        return result

    async def playerContent(self, flag, id, vipFlags):
        if not isinstance(vipFlags, list):
            vipFlags = []
        raw = str(id or "")
        src_name = ""
        flag_text = str(flag or "")
        if "·" in flag_text:
            src_name = flag_text.split("·", 1)[1]
        headers = {('User'+'-Agent'): self.ua}
        if raw:
            headers["Referer"] = self._origin(raw) + "/"
        if self._is_direct(raw):
            return self._play_result(raw, headers)
        prefer = ""
        src = self.srcMap.get(src_name)
        if src and src.get("parser"):
            prefer = src["parser"]
        if not prefer:
            for prefix, parser_host in self.TOKEN_PARSERS:
                if raw.startswith(prefix):
                    prefer = parser_host
                    break
        real = (await self._parse_url(raw, prefer))
        if real:
            return self._play_result(real, headers)
        return {"parse": 1, "playUrl": "", "url": raw, "header": headers}

    def action(self, action):
        return {"msg": "ok"}

    def liveContent(self, url=""):
        return ""

    def proxy(self, params):
        return [404, ("text/p"+"lain; charset=utf-8"), ("Proxy no"+"t configured")]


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
