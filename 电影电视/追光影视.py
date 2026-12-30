# -*- coding: utf-8 -*-
# @name 追光影视
# @version 1.0.1
# @downloadURL https://raw.githubusercontent.com/becauseyour/yingshi/main/电影电视/追光影视.py
# @description 追光影视（OmniBox 适配版）
from spider_runner import OmniBox, run

# ---- OmniBox 宿主 stub（原框架基类等价物） ----
try:
    import requests as _rq
except Exception:
    # OmniBox 环境无 requests，用 urllib 垫片（Session/get/post/cookies/verify/params/stream）
    import json as _json
    import ssl as _ssl
    import urllib.request as _urlreq
    import urllib.error as _urlerr
    import urllib.parse as _urlparse
    import http.cookiejar as _cookiejar
    class _Resp:
        def __init__(self, status, body, headers=None, url=""):
            self.status_code = status
            self.content = body or b""
            self.headers = headers or {}
            self.url = url
            self.encoding = "utf-8"
            self.cookies = {}
        @property
        def text(self):
            enc = self.encoding or "utf-8"
            try:
                return self.content.decode(enc, "ignore")
            except Exception:
                return self.content.decode("utf-8", "ignore")
        def json(self):
            return _json.loads(self.text)
        def raise_for_status(self):
            if self.status_code >= 400:
                raise Exception("HTTP %s" % self.status_code)
        def iter_content(self, chunk_size=8192):
            for i in range(0, len(self.content), chunk_size or 8192):
                yield self.content[i:i + (chunk_size or 8192)]
        def close(self):
            pass
    def _do_once(method, url, headers=None, data=None, timeout=15, params=None,
            json=None, verify=True, allow_redirects=True, opener=None, **kw):
        if isinstance(timeout, (tuple, list)):
            timeout = timeout[-1]
        if params:
            sep = "&" if "?" in url else "?"
            url = url + sep + _urlparse.urlencode(params, doseq=True)
        body = None
        hdrs = dict(headers or {})
        hdrs.setdefault("Accept-Encoding", "identity")
        if json is not None:
            body = _json.dumps(json).encode()
            hdrs.setdefault("Content-Type", "application/json")
        elif data is not None:
            if isinstance(data, dict):
                body = _urlparse.urlencode(data, doseq=True).encode()
                hdrs.setdefault("Content-Type", "application/x-www-form-urlencoded")
            elif isinstance(data, str):
                body = data.encode()
            else:
                body = data
        req = _urlreq.Request(url, data=body, headers=hdrs, method=method)
        ctx = None
        if verify is False:
            ctx = _ssl._create_unverified_context()
        try:
            if opener is not None:
                resp = opener.open(req, timeout=timeout)
            elif ctx is not None:
                resp = _urlreq.urlopen(req, timeout=timeout, context=ctx)
            else:
                resp = _urlreq.urlopen(req, timeout=timeout)
            with resp:
                try:
                    body = resp.read()
                except Exception as _e:
                    body = getattr(_e, "partial", b"") or b""
                    if not body:
                        raise
                return _Resp(resp.status, body, resp.headers, resp.geturl())
        except _urlerr.HTTPError as e:
            return _Resp(e.code, e.read(), e.headers, url)
    def _do(method, url, headers=None, data=None, timeout=15, params=None,
            json=None, verify=True, allow_redirects=True, opener=None, **kw):
        last = None
        for _i in range(3):
            try:
                return _do_once(method, url, headers, data, timeout, params,
                                json, verify, allow_redirects, opener, **kw)
            except Exception as e:
                last = e
        raise last
    class _Session:
        def __init__(self):
            self.headers = {}
            self.verify = True
            self.cookies = {}
            self._jar = _cookiejar.CookieJar()
            self._opener = _urlreq.build_opener(_urlreq.HTTPCookieProcessor(self._jar))
        def _merge(self, headers):
            h = dict(self.headers); h.update(headers or {})
            return h
        def get(self, url, headers=None, timeout=15, **kw):
            kw.setdefault("verify", self.verify)
            return _do("GET", url, self._merge(headers), timeout=timeout,
                       opener=self._opener, **kw)
        def post(self, url, data=None, headers=None, timeout=15, **kw):
            kw.setdefault("verify", self.verify)
            return _do("POST", url, self._merge(headers), data=data,
                       timeout=timeout, opener=self._opener, **kw)
        def close(self):
            pass
    class _RequestsShim:
        Session = _Session
        @staticmethod
        def get(url, headers=None, timeout=15, **kw):
            return _do("GET", url, headers, timeout=timeout, **kw)
        @staticmethod
        def post(url, data=None, headers=None, timeout=15, **kw):
            return _do("POST", url, headers, data=data, timeout=timeout, **kw)
    _rq = _RequestsShim()
class Spider:
    def __init__(self,*a,**k):
        self.extend=""; self._cache={}
    def init(self,extend=""): self.extend=extend
    def getName(self): return ""
    def fetch(self,url,headers=None,**kw):
        kw.pop("timeout",None)
        r=_rq.get(url,headers=headers or {},timeout=15,**kw)
        try: r.encoding="utf-8"
        except Exception: pass
        return r
    def post(self,url,data=None,headers=None,**kw):
        kw.pop("timeout",None)
        return _rq.post(url,data=data,headers=headers or {},timeout=15,**kw)
    def getCache(self,key):
        import time as _t
        v=self._cache.get(key)
        if isinstance(v,dict) and v.get("expiresAt") and v["expiresAt"]<_t.time(): return None
        return v
    def setCache(self,key,value,*a,**k): self._cache[key]=value
    def setExtendInfo(self,extend): self.extend=extend
    def log(self,*a): pass

"""
top3.zgtv.online (追光影视) 爬虫
- MX Pro CMS模板
- 分类: /vodshow/{catId}---{area}--{letter}----{page}---.html
- 详情: /voddetail/{id}.html
- 播放: /vodplay/{id}-{sid}-{nid}.html -> player_aaaa JS变量
- 搜索: /vodsearch/{keyword}-------------.html
- 播放链接是视频站原始URL(芒果/爱奇艺等), 需要解析线路
"""
import sys
import re
import json
from collections import defaultdict
rq = _rq
from urllib.parse import quote


def _(x): return x

HOST = "https://top3.zgtv.online"
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"

# 播放源 -> 解析接口映射 (from playerconfig.js) - 仅供参考, 当前不使用
_PARSE_MAP = {
    "wsym3u8": "https://wsyzy.vip/m3u8/?url=",
    "bfzym3u8": "https://free.maccms.xyz/?url=",
    "360zy":   "https://free.maccms.xyz/?url=",
    "mtm3u8":  "https://free.maccms.xyz/?url=",
    "qq":      "https://z01.zgtv.online/player/?url=",
    "qiyi":    "https://z01.zgtv.online/player/?url=",
    "youku":   "https://z01.zgtv.online/player/?url=",
    "mgtv":    "https://z01.zgtv.online/player/?url=",
    "bilibili": "https://z01.zgtv.online/player/?url=",
    "mjzy":    "https://svip.qlplayer.cyou/?url=",
}

# 备用解析接口 (仅保留供参考)
_BACKUP_PARSERS = [
    ("极速", "https://jx.2s0.cn/player/?url="),
    ("super", "https://super.playr.top/?url="),
    ("fongmi", "https://json.fongmi.cc/web?url="),
    ("Jn1", "https://yparse.jn1.cc/index.php?url="),
    ("PlayerJY", "https://jx.playerjy.com/?url="),
    ("冰豆", "https://bd.jx.cn/?url="),
    ("剖元", "https://www.pouyun.com/?url="),
    ("七哥", "https://jx.nnxv.cn/tv.php?url="),
    ("夜幕", "https://www.yemu.xyz/?url="),
    ("Yparse", "https://jx.yparse.com/index.php?url="),
    ("ik9", "https://yparse.ik9.cc/index.php?url="),
    ("花旗", "https://www.huaqi.live/?url="),
    ("网站z01", "https://z01.zgtv.online/player/?url="),
    ("svip2", "https://svip.qlplayer.cyou/?url="),
    ("maccms", "https://free.maccms.xyz/?url="),
    ("wsyzy", "https://wsyzy.vip/m3u8/?url="),
]

# from字段 -> 中文显示名
FROM_NAMES = {
    "qq": "腾讯",
    "qiyi": "奇艺",
    "youku": "优酷",
    "mgtv": "芒果",
    "bilibili": "B站",
    "wsym3u8": "自营线路",
    "bfzym3u8": "暴风资源",
    "360zy": "无广告",
    "mtm3u8": "芒果资源",
    "mjzy": "自营蓝光",
    "dplayer": "DPlayer",
    "videojs": "VideoJS",
}

# 需要解析的from类型 (视频站链接, 需要通过第三方解析接口)
NEED_PARSE_FROM = {"qq", "qiyi", "youku", "mgtv", "bilibili"}

# 主分类
CLASS_MAP = {
    "20": "电影",
    "37": "连续剧",
    "43": "动漫",
    "45": "综艺",
}


class _SpiderImpl(Spider):

    def init(self, extend=""):
        self._session = rq.Session()
        self._session.headers.update({"User-Agent": UA})
        try:
            self._session.get(HOST, timeout=10)
        except:
            pass

    def getName(self):
        return "zgtv"

    def isVideoFormat(self, url):
        return ".m3u8" in url or ".mp4" in url

    def manualVideoCheck(self):
        return False

    def homeContent(self, filter=False):
        classes = []
        for tid, name in CLASS_MAP.items():
            classes.append({"type_id": tid, "type_name": name})
        return {"class": classes}

    def homeVideoContent(self):
        try:
            items = self._fetch_list(f"{HOST}/vodtype/20.html")
            return {"list": items}
        except:
            return {"list": []}

    def categoryContent(self, tid, pg=1, filter=False, extend=None):
        try:
            pn = max(int(str(pg)), 1)
            # /vodshow/{catId}--------{page}---.html
            url = f"{HOST}/vodshow/{tid}--------{pn}---.html"
            items = self._fetch_list(url)
            return {"list": items, "page": pn, "pagecount": pn + 10, "limit": 24, "total": 0}
        except:
            return {"list": [], "page": pg, "pagecount": 1, "limit": 24, "total": 0}

    def detailContent(self, ids):
        try:
            vid = str(ids[0]) if ids else ""
            if not vid:
                return {"list": []}

            url = f"{HOST}/voddetail/{vid}.html"
            r = self._get(url, timeout=15000)
            html = r.text

            # 标题
            title = self._extract(html, r'<h1[^>]*class="page-title"[^>]*>([^<]+)</h1>') or ""
            if not title:
                title = self._extract(html, r'<h1[^>]*>([^<]+)</h1>') or ""

            # 封面
            cover = self._extract(html, r'data-original="([^"]+\.(?:jpg|png|webp))"') or ""

            if not title:
                return {"list": []}

            # 播放列表 - 只匹配剧集链接(module-play-list-link类)
            all_links = re.findall(
                r'class="module-play-list-link"[^>]+href="(/vodplay/(\d+)-(\d+)-(\d+)\.html)"[^>]*>[\s\S]*?<span>([^<]+)</span>',
                html
            )
            # Fallback: 宽松匹配
            if not all_links:
                all_links = re.findall(
                    r'href="(/vodplay/(\d+)-(\d+)-(\d+)\.html)"[^>]*>[\s\S]*?<span>([^<]+)</span>',
                    html
                )

            # 按sid分组 (同一播放源)
            by_sid = defaultdict(list)
            for match in all_links:
                if len(match) == 5:
                    href, v, sid, nid, name = match
                    if v == vid:
                        by_sid[sid].append((int(nid), name.strip(), href))

            # 播放源标签
            heading = re.search(
                r'id="y-playList"[^>]*>([\s\S]*?)</div>\s*</div>\s*</div>', html
            )
            source_names = []
            if heading:
                source_names = re.findall(r'data-dropdown-value="([^"]+)">\s*<span>([^<]+)</span>', heading.group(1))

            pf_list = []
            pu_list = []
            src_idx = 0

            for sid in sorted(by_sid.keys()):
                eps = sorted(by_sid[sid])
                src_idx += 1

                # 获取该源的from字段(只请求第一集)
                sid_from = self._get_from_source(vid, sid)

                # 跳过需要解析的视频站源 (qq/qiyi/youku/mgtv/bilibili)
                if sid_from in NEED_PARSE_FROM:
                    continue

                # 直链源: 优先用网站的source_names, 否则用from映射名
                if src_idx - 1 < len(source_names):
                    friendly_name = source_names[src_idx - 1][1]
                else:
                    friendly_name = FROM_NAMES.get(sid_from, f"线路{src_idx}")

                # 直链源
                ep_list = []
                for nid, name, href in eps:
                    ep_list.append(f"{name}${href}|{sid_from}")
                if ep_list:
                    pf_list.append(friendly_name)
                    pu_list.append("#".join(ep_list))

            if not pf_list:
                return {"list": []}

            vod = {
                "vod_id": vid,
                "vod_name": title,
                "vod_pic": cover,
                "vod_play_from": "$$$".join(pf_list),
                "vod_play_url": "$$$".join(pu_list),
            }
            return {"list": [vod]}
        except:
            return {"list": []}

    def searchContent(self, key, quick=False, pg=1):
        try:
            pn = max(int(str(pg)), 1)
            url = f"{HOST}/vodsearch/{quote(key)}-------------.html"
            items = self._fetch_list(url)
            return {"list": items, "page": pn}
        except:
            return {"list": [], "page": 1}

    def playerContent(self, flag, id, vipFlags=None):
        url = str(id) if id else str(flag)
        if not url:
            return {"url": ""}
        if "$" in url:
            parts = url.split("$", 1)
            url = parts[1]

        # m3u8/mp4直链直接播
        if url.startswith("http") and (".m3u8" in url or ".mp4" in url):
            return {"url": url}

        # 播放页路径 /vodplay/{vid}-{sid}-{nid}.html|from
        from_src = ""
        parts = url.split("|")
        if len(parts) == 2:
            url = parts[0]
            from_src = parts[1]

        if url.startswith("/vodplay/"):
            play_data = self._extract_player_data(url)
            if play_data:
                raw_url = play_data.get("url", "")

                # 如果已经是m3u8/mp4直链, 直接播放
                if raw_url and (".m3u8" in raw_url or ".mp4" in raw_url):
                    return {"url": raw_url}

                # 如果是视频站链接(qq/youku等), 返回原始URL让壳子解析
                if raw_url and raw_url.startswith("http"):
                    return {"url": raw_url, "parse": 1, "header": {"User-Agent": UA}}
            return {"url": ""}

        return {"url": url}

    def _get(self, url, timeout=20):
        r = self._session.get(url, timeout=min(timeout/1000 if timeout>100 else timeout,20))
        # MX Pro CMS可能返回不同编码
        if r.apparent_encoding:
            r.encoding = r.apparent_encoding
        return r

    def _extract(self, text, pattern):
        m = re.search(pattern, text)
        return m.group(1) if m else ""

    def _fetch_list(self, url):
        """从HTML抓取影片列表"""
        r = self._get(url, timeout=15000)
        html = r.text if hasattr(r, 'text') else str(r)

        items = []
        seen = set()

        # Pattern1: MX Pro - <a href="/voddetail/{id}.html" title="名称">...<img data-original="封面">
        pattern1 = re.compile(
            r'<a\s+href="/voddetail/(\d+)\.html"[^>]+title="([^"]+)"'
            r'[\s\S]*?'
            r'<img[^>]+data-original="([^"]+\.(?:jpg|png|webp))"'
        )
        for vid, title, cover in pattern1.findall(html):
            if vid in seen:
                continue
            seen.add(vid)
            items.append({
                "vod_id": vid,
                "vod_name": title.strip(),
                "vod_pic": cover,
                "vod_remarks": "",
            })

        # Pattern1b: 搜索结果 - data-original在alt前面
        if not items:
            pattern1b = re.compile(
                r'<a\s+href="/voddetail/(\d+)\.html"[^>]*>'
                r'[\s\S]*?'
                r'<img[^>]+data-original="([^"]+\.(?:jpg|png|webp))"[^>]+alt="([^"]+)"'
            )
            for vid, cover, title in pattern1b.findall(html):
                if vid in seen:
                    continue
                seen.add(vid)
                items.append({
                    "vod_id": vid,
                    "vod_name": title.strip(),
                    "vod_pic": cover,
                    "vod_remarks": "",
                })

        # Pattern1c: alt在data-original前面
        if not items:
            pattern1c = re.compile(
                r'<a\s+href="/voddetail/(\d+)\.html"[^>]*>'
                r'[\s\S]*?'
                r'<img[^>]+alt="([^"]+)"[^>]+data-original="([^"]+\.(?:jpg|png|webp))"'
            )
            for vid, title, cover in pattern1c.findall(html):
                if vid in seen:
                    continue
                seen.add(vid)
                items.append({
                    "vod_id": vid,
                    "vod_name": title.strip(),
                    "vod_pic": cover,
                    "vod_remarks": "",
                })

        # Pattern2: 首页/推荐页 - <a href="/vodplay/{id}-1-1.html" title="名称">...<img data-original="封面">
        if not items:
            pattern2 = re.compile(
                r'<a\s+href="/vodplay/(\d+)-\d+-\d+\.html"[^>]+title="([^"]+)"'
                r'[\s\S]*?'
                r'<img[^>]+data-original="([^"]+\.(?:jpg|png|webp))"'
            )
            for vid, title, cover in pattern2.findall(html):
                if vid in seen:
                    continue
                seen.add(vid)
                items.append({
                    "vod_id": vid,
                    "vod_name": title.strip(),
                    "vod_pic": cover,
                    "vod_remarks": "",
                })

        # Pattern3: 备用 - 任何含title和data-original的a标签
        if not items:
            pattern3 = re.compile(
                r'<a[^>]+title="([^"]+)"[^>]*>'
                r'[\s\S]*?'
                r'<img[^>]+data-original="([^"]+\.(?:jpg|png|webp))"'
            )
            for title, cover in pattern3.findall(html):
                items.append({
                    "vod_id": "",
                    "vod_name": title.strip(),
                    "vod_pic": cover,
                    "vod_remarks": "",
                })
        return items

    def _extract_player_url_from_path(self, path):
        """从播放页路径提取真实m3u8 URL"""
        try:
            url = f"{HOST}{path}"
            r = self._get(url, timeout=15000)
            html = r.text
            m = re.search(r'player_aaaa\s*=\s*(\{[^}]+\})', html)
            if m:
                data = json.loads(m.group(1))
                return data.get("url", "")
        except:
            pass
        return ""

    def _extract_player_data(self, path):
        """从播放页路径提取完整播放数据(url, from等)"""
        try:
            url = f"{HOST}{path}"
            r = self._get(url, timeout=15000)
            html = r.text
            m = re.search(r'player_aaaa\s*=\s*(\{[^}]+\})', html)
            if m:
                data = json.loads(m.group(1))
                return data
        except:
            pass
        return None

    def _get_from_source(self, vid, sid):
        """获取某播放源的from字段(播放源类型)"""
        try:
            url = f"{HOST}/vodplay/{vid}-{sid}-1.html"
            r = self._get(url, timeout=10000)
            html = r.text
            m = re.search(r'player_aaaa\s*=\s*(\{[^}]+\})', html)
            if m:
                data = json.loads(m.group(1))
                return data.get("from", "")
        except:
            pass
        return ""

    def _extract_player_url(self, vid, sid, nid):
        """从播放页提取player_aaaa中的URL"""
        try:
            url = f"{HOST}/vodplay/{vid}-{sid}-{nid}.html"
            r = self._get(url, timeout=15000)
            html = r.text

            # 匹配 player_aaaa={"url":"..."}
            m = re.search(r'player_aaaa\s*=\s*(\{[^}]+\})', html, re.DOTALL)
            if m:
                data = json.loads(m.group(1))
                play_url = data.get("url", "")
                return play_url
        except:
            pass
        return ""

    def localProxy(self, param):
        pass
Spider=_SpiderImpl

# ============================================================
# OmniBox 入口：同步逻辑放线程跑，避免阻塞事件循环
# ============================================================
import asyncio as _asyncio
_SINGLETON=None
def _get_singleton():
    global _SINGLETON
    if _SINGLETON is None:
        _SINGLETON=Spider()
        try: _SINGLETON.init("")
        except Exception: pass
    return _SINGLETON
async def _call(fn,*args):
    return await _asyncio.to_thread(fn,*args)
def _page(p):
    try: return max(1,int((p or {}).get("page") or (p or {}).get("pg") or 1))
    except Exception: return 1
async def home(params,context):
    try:
        sp=_get_singleton()
        try: result=await _call(sp.homeContent,True)
        except TypeError: result=await _call(sp.homeContent)
        result=result or {}
        items=result.get("list") or []
        if not items and hasattr(sp,"homeVideoContent"):
            try: items=(await _call(sp.homeVideoContent) or {}).get("list") or []
            except Exception: items=[]
        return {"class":result.get("class") or [],"list":items,"filters":result.get("filters") or {}}
    except Exception as e:
        await OmniBox.log("error","[home] 失败: %s"%e); return {"class":[],"list":[],"filters":{}}
async def category(params,context):
    p=params or {}; tid=str(p.get("categoryId") or p.get("tid") or p.get("type_id") or "").strip(); page=_page(p)
    extend=p.get("filters") or p.get("extend") or {}
    try:
        result=await _call(_get_singleton().categoryContent,tid,page,True,extend) or {}
        return {"list":result.get("list") or [],"page":page,"pagecount":result.get("pagecount") or page,"limit":result.get("limit") or 20,"total":result.get("total") or 0}
    except Exception as e:
        await OmniBox.log("error","[category] 失败: %s"%e); return {"list":[],"page":page,"pagecount":page,"total":0}
async def detail(params,context):
    p=params or {}; vid=str(p.get("videoId") or p.get("id") or p.get("vod_id") or "").strip()
    if not vid: return {"list":[]}
    try:
        result=await _call(_get_singleton().detailContent,[vid]) or {}
        out=[]
        for vod in result.get("list") or []:
            vod=dict(vod)
            if "vod_play_sources" not in vod:
                froms=str(vod.pop("vod_play_from","") or "").split("$$$")
                blocks=str(vod.pop("vod_play_url","") or "").split("$$$")
                sources=[]
                for i,block in enumerate(blocks):
                    eps=[]
                    for ep in block.split("#"):
                        if not ep: continue
                        if "$" in ep: n,pid=ep.split("$",1)
                        else: n,pid=ep,ep
                        eps.append({"name":n,"playId":pid})
                    if eps: sources.append({"name":froms[i] if i<len(froms) and froms[i] else "小七专线","episodes":eps})
                vod["vod_play_sources"]=sources
            out.append(vod)
        return {"list":out}
    except Exception as e:
        await OmniBox.log("error","[detail] 失败: %s"%e); return {"list":[]}
async def search(params,context):
    p=params or {}; kw=str(p.get("keyword") or p.get("wd") or p.get("key") or "").strip(); page=_page(p)
    if not kw: return {"list":[],"page":page,"pagecount":1,"total":0}
    try:
        result=await _call(_get_singleton().searchContent,kw,False,page) or {}
        items=result.get("list") or []
        return {"list":items,"page":page,"pagecount":result.get("pagecount") or (page+(1 if len(items)>=20 else 0)),"total":result.get("total") or len(items)}
    except Exception as e:
        await OmniBox.log("error","[search] 失败: %s"%e); return {"list":[],"page":page,"pagecount":page,"total":0}
async def play(params,context):
    p=params or {}; pid=str(p.get("playId") or p.get("id") or p.get("url") or "").strip()
    flag=str(p.get("flag") or p.get("source") or "小七专线")
    if not pid: return {"urls":[],"flag":flag,"parse":0,"header":{}}
    try:
        raw=await _call(_get_singleton().playerContent,flag,pid,[]) or {}
        url=str(raw.get("url") or ""); header=raw.get("header") or {}
        if isinstance(header,str):
            try: header=json.loads(header)
            except Exception: header={}
        return {"urls":[{"name":"播放","url":url}] if url else [],"flag":flag,"parse":int(raw.get("parse") or 0),"header":header if isinstance(header,dict) else {}}
    except Exception as e:
        await OmniBox.log("error","[play] 失败: %s"%e); return {"urls":[],"flag":flag,"parse":0,"header":{}}
if __name__=="__main__":
    run({"home":home,"category":category,"detail":detail,"search":search,"play":play})
