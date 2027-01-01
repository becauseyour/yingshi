# -*- coding: utf-8 -*-
# @name 百年直播18
# @version 1.0.0
# @downloadURL https://raw.githubusercontent.com/becauseyour/yingshi/main/18plus/百年直播18.py
# @description 百年直播18（OmniBox 适配版）：源自 FongMi v1.1.0，home/category/detail/search/play handler；不使用新版 SDK 已移除的方法
# -*- coding: utf-8 -*-

import gzip
import json
import re
import urllib.parse
import zlib

TIMEOUT_MS = 0X1F40

from spider_runner import OmniBox, run


def _format_remarks(brand, meta):
    clean_meta = str(meta or "").strip()
    clean_meta = re.sub(
        r"[\r\n\t]+",
        " ",
        clean_meta
    ).strip()
    if clean_meta:
        return "%s | %s" % (brand, clean_meta)
    return brand


PLATFORM_CLASSES = [
    {"type_id": ("jsonk"+"awayi.txt"), ('type_n'+'ame'): "卡哇伊"},
    {"type_id": ("jsonmihu"+".txt"), ("t"+"ype_name"): "咪狐"},
    {"type_id": ('j'+'sonhuahudie.txt'), ('t'+'ype_name'): "花蝴蝶"},
    {"type_id": ("jso"+"nmitao.txt"), ('typ'+'e_name'): "蜜桃"},
    {"type_id": ('jsonfanj'+'iashequ.txt'), ("type_na"+"me"): "番茄社区"},
    {"type_id": ('json'+'LOVE.txt'), ("type_n"+"ame"): "LOVE"},
    {"type_id": ("jsonxiao"+"daji.txt"), ('type_'+'name'): "小妲己"},
    {"type_id": ('js'+'on77zhibo.txt'), ("type"+"_name"): "77直播"},
    {"type_id": ('j'+'sonyiyi.txt'), ("typ"+"e_name"): "依依"},
    {"type_id": ("jsonr"+"ichu.txt"), ('type_n'+'ame'): "日出"},
    {"type_id": ("jsoncaih"+"ong.txt"), ("t"+"ype_name"): "彩虹"},
    {"type_id": ('j'+'sonjiujiu.txt'), ('t'+'ype_name'): "久久"},
    {"type_id": ("jso"+"nyami.txt"), ('typ'+'e_name'): "亚米"},
    {"type_id": ('jsondiel'+'ian.txt'), ("type_na"+"me"): "蝶恋"},
    {"type_id": ('json'+'yeyaoji.txt'), ("type_n"+"ame"): "夜妖姬"},
    {"type_id": ("jsontaol"+"u.txt"), ('type_'+'name'): "套路"},
    {"type_id": ('js'+'onyinghua.txt'), ("type"+"_name"): "樱花"},
    {"type_id": ('j'+'sonxiangse.txt'), ("typ"+"e_name"): "享色"},
    {"type_id": ("jsonh"+"onglangman.txt"), ('type_n'+'ame'): "红浪漫"},
    {"type_id": ("jsonjiny"+"u.txt"), ("t"+"ype_name"): "金鱼"},
    {"type_id": ('j'+'sontaohua.txt'), ('t'+'ype_name'): "桃花"},
    {"type_id": ("jso"+"nhuafang.txt"), ('typ'+'e_name'): "花房"},
    {"type_id": ('jsonxiao'+'xiannu.txt'), ("type_na"+"me"): "小仙女"},
    {"type_id": ('json'+'shijuexiu.txt'), ("type_n"+"ame"): "视觉秀"},
    {"type_id": ("jsonxiao"+"tianshi.txt"), ('type_'+'name'): "小天使"},
    {"type_id": ('js'+'onyizhibo.txt'), ("type"+"_name"): "一直播"},
    {"type_id": ('j'+'soncaiyun.txt'), ("typ"+"e_name"): "彩云"},
    {"type_id": ("jsona"+"nyu.txt"), ('type_n'+'ame'): "暗语"},
    {"type_id": ("jsonmimi"+".txt"), ("t"+"ype_name"): "咪咪"},
    {"type_id": ('j'+'sonjiaomei.txt'), ('t'+'ype_name'): "娇媚"},
    {"type_id": ("jso"+"nhuanggua.txt"), ('typ'+'e_name'): "黄瓜"},
    {"type_id": ('jsonsequ'+'.txt'), ("type_na"+"me"): "色趣"},
    {"type_id": ('json'+'nuomi.txt'), ("type_n"+"ame"): "糯米"},
    {"type_id": ("jsonxiao"+"mifeng.txt"), ('type_'+'name'): "小蜜蜂"},
    {"type_id": ('js'+'onxiaohongmao.txt'), ("type"+"_name"): "小红帽"},
    {"type_id": ('j'+'sontaohuayun.txt'), ("typ"+"e_name"): "桃花运"},
    {"type_id": ("jsonk"+"ugua.txt"), ('type_n'+'ame'): "苦瓜"},
    {"type_id": ("jsonaiai"+"ni.txt"), ("t"+"ype_name"): "爱爱你"},
    {"type_id": ('j'+'sonyinghuayui.txt'), ('t'+'ype_name'): "樱花雨i"},
    {"type_id": ("jso"+"npanta.txt"), ('typ'+'e_name'): "盘他"},
    {"type_id": ('jsonyese'+'.txt'), ("type_na"+"me"): "夜色"},
    {"type_id": ('json'+'hudie.txt'), ("type_n"+"ame"): "蝴蝶"},
    {"type_id": ("jsonxiao"+"tianxian.txt"), ('type_'+'name'): "小天仙"},
    {"type_id": ('js'+'onxingqu.txt'), ("type"+"_name"): "杏趣"},
    {"type_id": ('j'+'sonxiaohuaidan.txt'), ("typ"+"e_name"): "小坏蛋"},
    {"type_id": ("jsonp"+"iaoxue.txt"), ('type_n'+'ame'): "飘雪"},
    {"type_id": ("jsonying"+"tao.txt"), ("t"+"ype_name"): "樱桃"},
    {"type_id": ('j'+'sonaosika.txt'), ('t'+'ype_name'): "奥斯卡"},
    {"type_id": ("jso"+"nkaluli.txt"), ('typ'+'e_name'): "卡路里"},
    {"type_id": ('jsonhong'+'gaoliang.txt'), ("type_na"+"me"): "红高粱"},
    {"type_id": ('json'+'fubao.txt'), ("type_n"+"ame"): "付宝"},
    {"type_id": ("jsonxiao"+"huangshu.txt"), ('type_'+'name'): "小黄书"},
    {"type_id": ('js'+'onersao.txt'), ("type"+"_name"): "二嫂"},
    {"type_id": ('j'+'sonhuaguoshan.txt'), ("typ"+"e_name"): "花果山"},
    {"type_id": ("jsony"+"unlu.txt"), ('type_n'+'ame'): "云鹿"},
    {"type_id": ("jsonbolu"+"o.txt"), ("t"+"ype_name"): "菠萝"},
    {"type_id": ('j'+'sonxingbaobei.txt'), ('t'+'ype_name'): "星宝贝"},
    {"type_id": ("jso"+"nyeyan.txt"), ('typ'+'e_name'): "夜艳"},
    {"type_id": ('jsonqixi'+'annus.txt'), ("type_na"+"me"): "七仙女s"},
    {"type_id": ('json'+'yelaixiang.txt'), ("type_n"+"ame"): "夜来香"},
    {"type_id": ("jsonaili"+"ng.txt"), ('type_'+'name'): "爱零"},
    {"type_id": ('js'+'onshibajin.txt'), ("type"+"_name"): "十八禁"},
    {"type_id": ('j'+'sonlanguifang.txt'), ("typ"+"e_name"): "兰桂坊"},
    {"type_id": ("jsonD"+"ancelife.txt"), ('type_n'+'ame'): ("Dancelif"+"e")},
    {"type_id": ("j"+"sonxiaomengzhu.txt"), ('t'+'ype_name'): "小萌猪"},
    {"type_id": ('j'+'sonhudiefei.txt'), ("typ"+"e_name"): "蝴蝶飞"},
    {"type_id": ('jso'+'nyoumeng.txt'), ('type_nam'+'e'): "幽梦"},
    {"type_id": ("jsonlig"+"uiting.txt"), ('type'+'_name'): "丽柜厅"},
    {"type_id": ("jsonji"+"aolong.txt"), ("type_nam"+"e"): "蛟龙"},
    {"type_id": ('jsony'+'anruyu.txt'), ('ty'+'pe_name'): "颜如玉"},
    {"type_id": ("json"+"chengxiu.txt"), ('t'+'ype_name'): "橙秀"},
    {"type_id": ("jso"+"nbaoyul.txt"), "type_name": "豹娱l"},
    {"type_id": "jsonxiaohualuo.txt", "type_name": "小花螺"},
    {"type_id": "jsonhuanghou.txt", "type_name": "皇后"},
    {"type_id": "jsonxinzhilian.txt", "type_name": "心之恋"},
    {"type_id": "jsontaimeil.txt", "type_name": "台妹l"},
    {"type_id": "jsonailian.txt", "type_name": "爱恋"},
    {"type_id": "json903yule.txt", "type_name": "903娱乐"},
    {"type_id": "jsonjiuweihu.txt", "type_name": "九尾狐"},
    {"type_id": "jsonyouwudao.txt", "type_name": "尤物岛"},
    {"type_id": "jsontanke.txt", "type_name": "坦克"},
    {"type_id": "jsonhaojiyou.txt", "type_name": "好基友"},
    {"type_id": "jsonyenulang.txt", "type_name": "夜女郎"},
    {"type_id": "jsonjiaochuan.txt", "type_name": "娇喘"},
    {"type_id": "jsonmangguopai.txt", "type_name": "芒果派"},
    {"type_id": "jsonmeiyan.txt", "type_name": "媚颜"},
    {"type_id": "jsonfengliu.txt", "type_name": "风流"},
    {"type_id": "jsonyelu.txt", "type_name": "夜律"},
    {"type_id": "jsonlinglong.txt", "type_name": "玲珑"},
    {"type_id": "jsonyuhuo.txt", "type_name": "浴火"},
    {"type_id": "jsoncuiniao.txt", "type_name": "翠鸟"},
    {"type_id": "jsonxingyunxing.txt", "type_name": "幸运星"},
    {"type_id": "jsontaxiu.txt", "type_name": "她秀"},
    {"type_id": "jsonzhaocaimao.txt", "type_name": "招财猫"},
    {"type_id": "jsonshuangdie.txt", "type_name": "双碟"},
    {"type_id": "jsontangguo.txt", "type_name": "糖果"},
    {"type_id": "jsonmemeda.txt", "type_name": "么么哒"},
    {"type_id": "jsonxiaoxinggan.txt", "type_name": "小性感"},
    {"type_id": "jsonxiaomiaochong.txt", "type_name": "小喵宠"},
    {"type_id": "jsontunulang.txt", "type_name": "兔女郎"},
    {"type_id": "jsonshuimeiren.txt", "type_name": "睡美人"},
    {"type_id": "jsonjinbei.txt", "type_name": "金呗"},
    {"type_id": "jsonmeixi.txt", "type_name": "美夕"},
    {"type_id": "jsonxiaoyao.txt", "type_name": "小妖"},
    {"type_id": "jsonyuezhibo.txt", "type_name": "约直播"},
    {"type_id": "jsonhuaxianzi.txt", "type_name": "花仙子"},
    {"type_id": "jsontuhao.txt", "type_name": "土豪"},
    {"type_id": "jsonhongzhuang.txt", "type_name": "红妆"},
    {"type_id": "jsonniuniu.txt", "type_name": "妞妞"},
    {"type_id": "jsonyanhou.txt", "type_name": "艳后"},
    {"type_id": "jsonmoon.txt", "type_name": "moon"},
    {"type_id": "jsonlanmao.txt", "type_name": "蓝猫"},
    {"type_id": "jsonmeirenzhuang.txt", "type_name": "美人妆"},
    {"type_id": "jsonruxiang.txt", "type_name": "入巷"},
    {"type_id": "jsonchijiunan.txt", "type_name": "持久男"},
    {"type_id": "jsonqingxin.txt", "type_name": "倾心"},
    {"type_id": "jsonxiaojingling.txt", "type_name": "小精灵"},
    {"type_id": "jsonouyu.txt", "type_name": "偶遇"},
    {"type_id": "jsonhuihui.txt", "type_name": "灰灰"},
    {"type_id": "jsonmaotouying.txt", "type_name": "猫头鹰"},
    {"type_id": "jsonxihuanni.txt", "type_name": "喜欢你"},
    {"type_id": "jsonyechun.txt", "type_name": "夜纯"},
    {"type_id": "jsonxingbo.txt", "type_name": "杏播"},
    {"type_id": "jsonmingliu.txt", "type_name": "名流"},
    {"type_id": "jsonxiaolajiao.txt", "type_name": "小辣椒"},
    {"type_id": "jsonwenxiangshe.txt", "type_name": "蚊香社"},
    {"type_id": "jsonqianshou.txt", "type_name": "牵手"},
    {"type_id": "jsonqingqu.txt", "type_name": "情趣"},
    {"type_id": "jsonlanyueliang.txt", "type_name": "蓝月亮"},
    {"type_id": "jsonxiaomianao.txt", "type_name": "小棉袄"},
]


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
        self.siteName = "百年直播"
        self.siteUrl = "http://api.vipmisss.com:81/xcdsw"
        self.tgGroup = "https://t.me/tvshare23"
        self.brandName = "小七影视"
        self.brandActor = "小七 TG群: @tvshare23"
        self.brandDirector = "小七影视"
        self.cacheKeyPlatforms = "lytvs_bainian_platforms_py_v1"
        self._ua = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/128.0.0.0 Safari/537.36"
        self.options = {}
        self.feedChannels = [
            {
                "id": "feed_hot",
                "name": "🔥 全网聚合·热门直播连刷",
                "fallbackPoster": "https://dummyimage.com/600x340/ff0844/ffffff.png&text=HOT_LIVE_FEED"
            },
            {
                "id": "feed_top_platforms",
                "name": "✨ 精选大台·多平台全连刷",
                "fallbackPoster": "https://dummyimage.com/600x340/6a11cb/ffffff.png&text=TOP_PLATFORMS_FEED"
            }
        ]

    def init(self, extend=""):
        if isinstance(extend, dict):
            self.options = extend
        elif isinstance(extend, str) and extend.strip():
            ext_str = extend.strip()
            if ext_str.startswith("http"):
                self.siteUrl = ext_str.rstrip("/")
            else:
                try:
                    self.options = json.loads(ext_str)
                except Exception:
                    self.options = {}
        host = ""
        if isinstance(self.options, dict):
            host = self.options.get("host", "")
        if isinstance(host, str) and host.strip().startswith("http"):
            self.siteUrl = host.strip().rstrip("/")
        return None

    def isVideoFormat(self, url):
        if not url:
            return False
        low = str(url).lower()
        return any(
            ext in low
            for ext in (
                ".m3u8",
                ".mp4",
                ".flv",
                ".mkv",
                ".ts",
                ".mpd"
            )
        )

    def manualVideoCheck(self):
        return False

    def destroy(self):
        self.options = {}

    def _clean_text(self, val):
        if val is None:
            return ""
        s = re.sub(r"<[^>]+>", "", str(val))
        s = s.replace("&amp;", "&")
        s = s.replace("&lt;", "<")
        s = s.replace("&gt;", ">")
        s = s.replace("&quot;", '"')
        s = s.replace("&#039;", "'")
        s = s.replace("&#39;", "'")
        s = s.replace("&nbsp;", " ")
        s = re.sub(r"[\$#\r\n\t]+", " ", s)
        return re.sub(r"\s+", " ", s).strip()

    def _abs_img(self, img):
        if not img:
            return ""
        u = str(img).strip().replace("\\/", "/")
        if u.startswith("http"):
            return u
        if u.startswith("//"):
            return "http:" + u
        if u.startswith("/"):
            return "%s%s" % (self.siteUrl, u)
        return "%s/%s" % (self.siteUrl, u)

    async def _api_json(self, path):
        clean_path = path
        if not str(path).startswith("/"):
            clean_path = "/%s" % str(path)
        url = "%s%s" % (self.siteUrl, clean_path)
        headers = {
            "User-Agent": self._ua,
            "Referer": "%s/" % self.siteUrl,
            "Accept": "application/json, text/plain, */*",
            "Connection": "keep-alive"
        }
        for attempt in range(2):
            try:
                resp = (await self.net.req(
                    url,
                    {
                        "headers": headers,
                        "timeout": TIMEOUT_MS,
                        "buffer": 3
                    }
                ))
            except Exception:
                if attempt == 0:
                    continue
                break
            if resp.get("error"):
                if attempt == 0:
                    continue
                break
            code = resp.get("code", 0)
            if not 200 <= code < 300:
                if attempt == 0:
                    continue
                break
            raw = resp.get("content", b"")
            if isinstance(raw, str):
                raw = raw.encode("utf-8")
            headers_out = resp.get("headers") or {}
            enc = ""
            if isinstance(headers_out, dict):
                enc = headers_out.get("Content-Encoding", "")
                if isinstance(enc, list):
                    if enc:
                        enc = enc[0]
                    else:
                        enc = ""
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
            try:
                data = json.loads(text)
            except Exception:
                return {}
            if isinstance(data, dict):
                return data
            return {}
        return {}

    async def _load_platforms(self):
        data = (await self._api_json("/json.txt"))
        pts = []
        if isinstance(data, dict):
            pts = data.get("pingtai", [])
        out = []
        seen = set()
        if isinstance(pts, list):
            for pt in pts:
                if not isinstance(pt, dict):
                    continue
                raw_addr = str(pt.get("address") or "").strip().lstrip("/")
                name = self._clean_text(pt.get("title"))
                if not raw_addr:
                    continue
                if not name:
                    continue
                if raw_addr in seen:
                    continue
                seen.add(raw_addr)
                out.append(
                    {
                        "id": raw_addr,
                        "name": name,
                        "icon": self._abs_img(
                            pt.get("xinimg") or pt.get("img") or ""
                        )
                    }
                )
        return out

    async def _get_platforms(self):
        try:
            platforms = self.net.cached(
                self.cacheKeyPlatforms,
                {
                    "ttl": 600000,
                    "stale": False
                },
                self._load_platforms
            )
        except Exception:
            return (await self._load_platforms())
        if isinstance(platforms, list):
            return platforms
        return []

    async def _fetch_platform_rooms(self, platform_id):
        data = (await self._api_json("/%s" % str(platform_id).lstrip("/")))
        raw_list = []
        if isinstance(data, dict):
            raw_list = data.get("zhubo", [])
        rooms = []
        if isinstance(raw_list, list):
            for idx, zb in enumerate(raw_list):
                if not isinstance(zb, dict):
                    continue
                addr = str(zb.get("address") or "").strip()
                if not addr:
                    continue
                if "rtmp" in addr.lower():
                    continue
                title = self._clean_text(zb.get("title"))
                if not title:
                    title = "主播 %d" % (idx + 1)
                img = self._abs_img(zb.get("img") or "")
                rooms.append(
                    {
                        "title": title,
                        "playUrl": addr,
                        "poster": img
                    }
                )
        return rooms

    def _encode_room_id(self, title, play_url, poster, platform_id=""):
        payload = "%s|%s|%s|%s" % (title, play_url, poster, platform_id)
        return "room@@%s" % urllib.parse.quote(payload, safe="")

    def _decode_room_id(self, raw_id):
        s = str(raw_id or "")
        if s.startswith("room@@"):
            s = s[len("room@@"):]
        try:
            dec = urllib.parse.unquote(s)
            parts = dec.split("|")
            if len(parts) >= 2:
                return {
                    "title": parts[0],
                    "addr": parts[1],
                    "img": parts[2] if len(parts) >= 3 else "",
                    "platformId": parts[3] if len(parts) >= 4 else ""
                }
        except Exception:
            pass
        return {
            "title": "",
            "addr": s,
            "img": "",
            "platformId": ""
        }

    def _poster_url(self, raw_url):
        if not raw_url:
            return ""
        return self.proxyUrl(
            {
                "type": "img",
                "url": raw_url
            }
        )

    def _image_mime(self, raw):
        if raw.startswith(b"\xff\xd8\xff"):
            return "image/jpeg"
        if raw.startswith(b"\x89PNG\r\n\x1a\n"):
            return "image/png"
        if raw.startswith(b"GIF8"):
            return "image/gif"
        if raw.startswith(b"RIFF") and len(raw) >= 12:
            if raw[8:12] == b"WEBP":
                return "image/webp"
        return ""

    async def proxy(self, params):
        target = ""
        if isinstance(params, dict):
            target = str(params.get("url") or "")
        if not target:
            return [
                404,
                "text/plain",
                b"missing url"
            ]
        headers = {
            "User-Agent": self._ua,
            "Referer": "%s/" % self.siteUrl,
            "Accept": "image/*,*/*"
        }
        try:
            resp = (await self.net.req(
                target,
                {
                    "headers": headers,
                    "timeout": TIMEOUT_MS,
                    "buffer": 3
                }
            ))
        except Exception as exc:
            return [
                502,
                "text/plain",
                ("proxy fetch failed: %s" % str(exc)).encode("utf-8")
            ]
        if resp.get("error"):
            return [
                502,
                "text/plain",
                ("proxy fetch failed: %s" % str(resp.get("error"))).encode("utf-8")
            ]
        code = resp.get("code", 0)
        if not 200 <= code < 300:
            return [
                502,
                "text/plain",
                ("proxy upstream HTTP %s" % code).encode("utf-8")
            ]
        raw = resp.get("content", b"")
        if isinstance(raw, str):
            raw = raw.encode("utf-8")
        if len(raw) > 20971520:
            return [
                502,
                "text/plain",
                b"proxy body over 20 MiB"
            ]
        mime = self._image_mime(raw)
        if not mime:
            return [
                502,
                "text/plain",
                b"proxy unknown image magic"
            ]
        return [
            200,
            mime,
            raw
        ]

    def homeContent(self, filter):
        categories = [
            {
                "type_id": "continuous_feed",
                "type_name": "📺 连刷模式"
            }
        ]
        for pt in PLATFORM_CLASSES:
            if len(categories) >= 100:
                break
            categories.append(
                {
                    "type_id": pt["type_id"],
                    "type_name": pt["type_name"]
                }
            )
        result = {
            "class": categories
        }
        if filter:
            result["filters"] = {}
        return result

    async def homeVideoContent(self):
        platforms = (await self._get_platforms())
        if not platforms:
            return {"list": []}
        rooms = (await self._fetch_platform_rooms(platforms[0]["id"]))
        items = []
        for r in rooms[:20]:
            items.append(
                {
                    "vod_id": self._encode_room_id(
                        r["title"],
                        r["playUrl"],
                        r["poster"],
                        platforms[0]["id"]
                    ),
                    "vod_name": r["title"],
                    "vod_pic": self._poster_url(r["poster"]),
                    "vod_remarks": _format_remarks(
                        self.brandName,
                        "正在直播"
                    ),
                    "style": {
                        "type": "oval",
                        "ratio": 1.0
                    }
                }
            )
        return {"list": items}

    async def categoryContent(self, tid, pg, filter, extend):
        try:
            page = int(pg)
        except Exception:
            page = 1
        if page < 1:
            page = 1
        clean_tid = str(tid or "continuous_feed").strip()
        if page > 1:
            return {
                "list": [],
                "page": page,
                "pagecount": 1,
                "limit": 20,
                "total": 0
            }
        if clean_tid == "continuous_feed":
            platforms = (await self._get_platforms())
            feed_items = []
            for idx, ch in enumerate(self.feedChannels):
                cover = ""
                if platforms:
                    if idx == 0:
                        target_pt = platforms[0]
                    elif len(platforms) > 1:
                        target_pt = platforms[1]
                    else:
                        target_pt = platforms[0]
                    sample_rooms = (await self._fetch_platform_rooms(
                        target_pt["id"]
                    ))
                    if sample_rooms:
                        if sample_rooms[0].get("poster"):
                            cover = sample_rooms[0]["poster"]
                pic = cover
                if not pic:
                    pic = ch["fallbackPoster"]
                feed_items.append(
                    {
                        "vod_id": ch["id"],
                        "vod_name": ch["name"],
                        "vod_pic": self._poster_url(pic),
                        "vod_remarks": _format_remarks(
                            self.brandName,
                            "自动切台"
                        ),
                        "style": {
                            "type": "oval",
                            "ratio": 1.0
                        }
                    }
                )
            return {
                "list": feed_items,
                "page": 1,
                "pagecount": 1,
                "limit": len(feed_items),
                "total": len(feed_items)
            }
        rooms = (await self._fetch_platform_rooms(clean_tid))
        if not rooms:
            return {
                "list": [],
                "page": 1,
                "pagecount": 1,
                "limit": 20,
                "total": 0
            }
        items = []
        for rm in rooms:
            items.append(
                {
                    "vod_id": self._encode_room_id(
                        rm["title"],
                        rm["playUrl"],
                        rm["poster"],
                        clean_tid
                    ),
                    "vod_name": rm["title"],
                    "vod_pic": self._poster_url(rm["poster"]),
                    "vod_remarks": _format_remarks(
                        self.brandName,
                        "直播中"
                    ),
                    "style": {
                        "type": "oval",
                        "ratio": 1.0
                    }
                }
            )
        return {
            "list": items,
            "page": 1,
            "pagecount": 1,
            "limit": len(items),
            "total": len(items)
        }

    async def searchContent(self, key, quick, pg="1"):
        try:
            page = int(pg)
        except Exception:
            page = 1
        if page < 1:
            page = 1
        keyword = self._clean_text(key).lower()
        if not keyword:
            return {
                "list": [],
                "page": page,
                "pagecount": 1,
                "limit": 20,
                "total": 0
            }
        if page > 1:
            return {
                "list": [],
                "page": page,
                "pagecount": 1,
                "limit": 20,
                "total": 0
            }
        platforms = (await self._get_platforms())
        matched = []
        for pt in platforms[:8]:
            rooms = (await self._fetch_platform_rooms(pt["id"]))
            for r in rooms:
                if keyword in r["title"].lower():
                    matched.append(
                        {
                            "vod_id": self._encode_room_id(
                                r["title"],
                                r["playUrl"],
                                r["poster"],
                                pt["id"]
                            ),
                            "vod_name": r["title"],
                            "vod_pic": self._poster_url(r["poster"]),
                            "vod_remarks": _format_remarks(
                                self.brandName,
                                pt["name"]
                            ),
                            "style": {
                                "type": "oval",
                                "ratio": 1.0
                            }
                        }
                    )
        limit = len(matched)
        if not matched:
            limit = 20
        return {
            "list": matched,
            "page": 1,
            "pagecount": 1,
            "limit": limit,
            "total": len(matched)
        }

    def _build_content(self, title, platform_id, related_titles):
        brand_lines = [
            "小七影视官方交流群：@tvshare23",
            "当前主站：" + self.siteUrl,
            "━" * 28,
            "━" * 7
        ]
        lines = list(brand_lines)
        lines.append("标题：" + title)
        lines.append("分类：百年直播")
        lines.append("片源：" + self.siteUrl)
        lines.append("编号：" + platform_id)
        for rel_title in related_titles[:6]:
            lines.append(rel_title)
        return "\n".join(lines)

    async def _feed_detail(self, item_id):
        ch = self.feedChannels[0]
        for c in self.feedChannels:
            if c["id"] == item_id:
                ch = c
                break
        platforms = (await self._get_platforms())
        target_pts = []
        if item_id == "feed_hot":
            target_pts = platforms[:3]
        else:
            target_pts = platforms[2:6]
        if not target_pts:
            target_pts = platforms[:2]
        all_rooms = []
        for pt in target_pts:
            all_rooms.extend((await self._fetch_platform_rooms(pt["id"])))
        episodes = []
        seen_urls = set()
        first_poster = ""
        idx = 1
        for room in all_rooms:
            p_url = room.get("playUrl", "")
            if not p_url:
                continue
            if p_url in seen_urls:
                continue
            seen_urls.add(p_url)
            if not first_poster and room.get("poster"):
                first_poster = room["poster"]
            ep_name = ("%d. %s" % (idx, room["title"])).replace("$", "")
            ep_name = ep_name.replace("#", "")
            episodes.append("%s$%s" % (ep_name, p_url))
            idx += 1
        if not episodes:
            raise RuntimeError("no live rooms for " + item_id)
        cover_img = first_poster
        if not cover_img:
            cover_img = ch["fallbackPoster"]
        related_titles = []
        for room in all_rooms[:6]:
            related_titles.append(room.get("title", ""))
        content = self._build_content(ch["name"], item_id, related_titles)
        remarks = "%s · %d位在线" % (self.brandName, len(episodes))
        vod = {
            "vod_id": item_id,
            "vod_name": ch["name"],
            "vod_pic": self._poster_url(cover_img),
            "vod_bg": cover_img,
            "vod_background": cover_img,
            "vod_banner": cover_img,
            "type_name": "百年直播",
            "vod_actor": self.brandActor,
            "vod_director": self.brandDirector,
            "vod_remarks": remarks,
            "vod_content": content,
            "vod_play_from": "小七专线",
            "vod_play_url": "#".join(episodes)
        }
        return {"list": [vod]}

    async def _room_detail(self, item_id):
        info = self._decode_room_id(item_id)
        title = info.get("title") or "在线直播"
        addr = info.get("addr") or ""
        img = info.get("img") or ""
        platform_id = info.get("platformId") or ""
        if not addr:
            raise RuntimeError("room address missing: " + item_id)
        if not addr.startswith("http"):
            raise RuntimeError("room address not http: " + item_id)
        episodes_out = []
        ep_first_name = title.replace("$", "")
        ep_first_name = ep_first_name.replace("#", "")
        if not ep_first_name:
            ep_first_name = "直播房间 1"
        episodes_out.append("%s$%s" % (ep_first_name, addr))
        sibling_titles = []
        if platform_id:
            sibling_rooms = (await self._fetch_platform_rooms(platform_id))
            seen_addrs = set()
            seen_addrs.add(addr)
            for s_idx, s_rm in enumerate(sibling_rooms):
                s_url = s_rm.get("playUrl", "")
                if not s_url:
                    continue
                if s_url in seen_addrs:
                    continue
                seen_addrs.add(s_url)
                s_name = s_rm.get("title") or ("直播房间 %d" % (s_idx + 2))
                s_name = s_name.replace("$", "")
                s_name = s_name.replace("#", "")
                episodes_out.append("%s$%s" % (s_name, s_url))
                sibling_titles.append(s_rm.get("title") or s_name)
        number = platform_id
        if not number:
            number = item_id
        content = self._build_content(title, number, sibling_titles)
        vod = {
            "vod_id": item_id,
            "vod_name": title,
            "vod_pic": self._poster_url(img),
            "vod_bg": img,
            "vod_background": img,
            "vod_banner": img,
            "type_name": "百年直播",
            "vod_actor": self.brandActor,
            "vod_director": self.brandDirector,
            "vod_remarks": _format_remarks(
                self.brandName,
                "直播中"
            ),
            "vod_content": content,
            "vod_play_from": "小七专线",
            "vod_play_url": "#".join(episodes_out)
        }
        return {"list": [vod]}

    async def _detail(self, video_id):
        item_id = str(video_id).strip()
        if not item_id:
            raise RuntimeError("empty detail id")
        if item_id.startswith("feed_"):
            return (await self._feed_detail(item_id))
        return (await self._room_detail(item_id))

    async def detailContent(self, ids):
        if not ids:
            return {"list": []}
        try:
            responses = []
            for video_id in ids:
                responses.append((await self._detail(video_id)))
        except Exception as exc:
            msg = str(exc)
            if not msg:
                msg = "detail failed"
            return {
                "list": [],
                "msg": msg
            }
        merged = []
        for response in responses:
            merged.extend(response.get("list", []))
        return {"list": merged}

    def playerContent(self, flag, id, vipFlags):
        if not isinstance(vipFlags, list):
            vipFlags = []
        play_url = str(id or "").strip()
        if play_url.startswith("room@@"):
            info = self._decode_room_id(play_url)
            play_url = info.get("addr", "")
        headers = {
            "User-Agent": self._ua,
            "Referer": "%s/" % self.siteUrl,
            "Origin": self.siteUrl
        }
        if not play_url:
            return {
                "parse": 0,
                "url": "",
                "header": headers,
                "msg": "no playable url"
            }
        return {
            "parse": 0,
            "url": play_url,
            "header": headers
        }

    def action(self, action):
        return {"msg": "ok"}

    def liveContent(self, url=""):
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
        await _log("info", "[bainian] [home] from=%s" % (context or {}).get("from", "web"))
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
        await _log("error", "[bainian] [home] 失败: %s" % e)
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
        await _log("info", "[bainian] [category] categoryId=%s, page=%s" % (tid, page))
        result = await _maybe_await(sp.categoryContent(tid, str(page), True, _filters(p)))
        return _normalize_page(result, page)
    except Exception as e:
        await _log("error", "[bainian] [category] 失败: %s" % e)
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
        await _log("info", "[bainian] [detail] videoId=%s" % ids[0])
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
        await _log("error", "[bainian] [detail] 失败: %s" % e)
        return {"list": []}


async def search(params, context):
    page = _page(params)
    try:
        sp = _get_spider()
        p = params or {}
        keyword = str(p.get("keyword") or p.get("wd") or p.get("key") or "").strip()
        if not keyword:
            return {"list": [], "page": page, "pagecount": 0, "total": 0}
        await _log("info", "[bainian] [search] keyword=%s, page=%s" % (keyword, page))
        result = await _maybe_await(sp.searchContent(keyword, False, str(page)))
        return _normalize_page(result, page)
    except Exception as e:
        await _log("error", "[bainian] [search] 失败: %s" % e)
        return {"list": [], "page": page, "pagecount": 0, "total": 0}


async def play(params, context):
    p = params or {}
    flag = str(p.get("flag") or p.get("source") or "play")
    try:
        sp = _get_spider()
        play_id = str(p.get("playId") or p.get("id") or p.get("url") or "")
        if not play_id:
            raise ValueError("playId 不能为空")
        await _log("info", "[bainian] [play] playId=%s, flag=%s" % (play_id[:80], flag))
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
        await _log("error", "[bainian] [play] 失败: %s" % e)
        return {"urls": [], "flag": flag, "header": {}, "parse": 0}


if __name__ == "__main__":
    run({"home": home, "category": category, "detail": detail, "search": search, "play": play})
