# -*- coding: utf-8 -*-
# @name 追光影视
# @version 1.0.4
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
    import gzip as _gzip
    import zlib as _zlib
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
    def _maybe_decompress(body, headers):
        # 服务端/中间代理可能无视 identity 仍返回 gzip/deflate，垫片必须解压（同 ASMR吧 v1.0.3）
        if not body:
            return body
        try:
            enc = ""
            try:
                enc = (headers.get("Content-Encoding") or headers.get("content-encoding") or "").lower()
            except Exception:
                pass
            if "gzip" in enc or body[:2] == b"\x1f\x8b":
                return _gzip.decompress(body)
            if "deflate" in enc:
                try:
                    return _zlib.decompress(body)
                except Exception:
                    return _zlib.decompress(body, -_zlib.MAX_WBITS)
        except Exception:
            pass
        return body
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
                return _Resp(resp.status, _maybe_decompress(body, resp.headers), resp.headers, resp.geturl())
        except _urlerr.HTTPError as e:
            return _Resp(e.code, _maybe_decompress(e.read(), e.headers), e.headers, url)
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
            self._opener_insecure = _urlreq.build_opener(
                _urlreq.HTTPCookieProcessor(self._jar),
                _urlreq.HTTPSHandler(context=_ssl._create_unverified_context()))
        def _merge(self, headers):
            h = dict(self.headers); h.update(headers or {})
            return h
        def get(self, url, headers=None, timeout=15, **kw):
            kw.setdefault("verify", self.verify)
            return _do("GET", url, self._merge(headers), timeout=timeout,
                       opener=(self._opener_insecure if kw.get("verify") is False else self._opener), **kw)
        def post(self, url, data=None, headers=None, timeout=15, **kw):
            kw.setdefault("verify", self.verify)
            return _do("POST", url, self._merge(headers), data=data,
                       timeout=timeout, opener=(self._opener_insecure if kw.get("verify") is False else self._opener), **kw)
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
top3.zgtv.online (追光影视) 爬虫 - 新版站点路由
- 旧 MacCMS 路径 /vodshow//vodsearch//voddetail//vodplay/ 已被 Cloudflare
  Managed Challenge 拦截 (403 Just a moment / Cf-Mitigated: challenge),
  与 UA/Referer/Cookie 无关; 首页与新版路径不受影响。
- 新版: 分类 /show?kind=电影&sort=updated&page=N
        详情 /work/{id} (选集) + /play/{id} 内嵌 JSON (全部线路/集名)
        播放 /play/{workId}/{lineId}/{epNo} 内嵌 JSON playback.raw_url
        搜索 /search?q={keyword} (需先访首页拿 qh_vid Cookie, 否则安全验证页)
"""
import sys
import re
import json
rq = _rq
from urllib.parse import quote


def _(x): return x

HOST = "https://top3.zgtv.online"
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36")
HEADERS = {
    "User-Agent": UA,
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,*/*;q=0.8",
    "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
    "Referer": HOST + "/",
    "Sec-Fetch-Dest": "document",
    "Sec-Fetch-Mode": "navigate",
    "Sec-Fetch-Site": "same-origin",
    "Sec-Fetch-User": "?1",
    "Upgrade-Insecure-Requests": "1",
}

# 主分类: 旧 type_id -> 新版 kind (电视剧, 非连续剧)
CLASS_MAP = {
    "20": "电影",
    "37": "电视剧",
    "43": "动漫",
    "45": "综艺",
}
CLASS_NAMES = {"电影": "电影", "电视剧": "电视剧", "连续剧": "电视剧",
               "动漫": "动漫", "综艺": "综艺"}


class _SpiderImpl(Spider):

    def init(self, extend=""):
        self._session = rq.Session()
        self._session.headers.update(HEADERS)
        self._warm()

    def _warm(self):
        # 先访首页拿 qh_vid Cookie (搜索页无此 Cookie 返回安全验证页)
        try:
            self._session.get(HOST + "/", timeout=10)
        except Exception:
            pass

    def getName(self):
        return "zgtv"

    def isVideoFormat(self, url):
        return ".m3u8" in url or ".mp4" in url

    def manualVideoCheck(self):
        return False

    def homeContent(self, filter=False):
        classes = [{"type_id": tid, "type_name": name if name != "电视剧" else "连续剧"}
                   for tid, name in CLASS_MAP.items()]
        return {"class": classes}

    def homeVideoContent(self):
        try:
            return {"list": self._fetch_list(
                f"{HOST}/show?kind={quote('电影')}&sort=updated&page=1")}
        except Exception:
            return {"list": []}

    def categoryContent(self, tid, pg=1, filter=False, extend=None):
        try:
            pn = max(int(str(pg)), 1)
            kind = CLASS_MAP.get(str(tid)) or CLASS_NAMES.get(str(tid)) or "电影"
            url = f"{HOST}/show?kind={quote(kind)}&sort=updated&page={pn}"
            items = self._fetch_list(url)
            return {"list": items, "page": pn, "pagecount": pn + 10,
                    "limit": 30, "total": 0}
        except Exception:
            return {"list": [], "page": pg, "pagecount": 1, "limit": 30, "total": 0}

    def detailContent(self, ids):
        try:
            vid = str(ids[0]) if ids else ""
            vid = re.sub(r"\D", "", vid)
            if not vid:
                return {"list": []}
            # /play/{id} 内嵌 JSON 含全部线路与集名; /work/{id} 补标题/封面
            data = self._play_json(f"{HOST}/play/{vid}")
            if not data:
                return {"list": []}
            work = data.get("work") or {}
            title = work.get("title") or ""
            cover = work.get("cover_url") or ""
            pf_list, pu_list = [], []
            # 直链源 (自营/资源站) 排前, 官采源 (腾讯/奇艺等需解析) 排后
            lines = sorted(data.get("lines") or [],
                           key=lambda l: bool(l.get("official")))
            for line in lines:
                # ep_runs: 集名列表, 或 [[前缀,起,止,后缀]] 区间压缩
                eps = []
                # 新版 lines[].episodes = [{idx,name,no}]; 旧版 ep_runs 区间压缩
                for ep in line.get("episodes") or []:
                    if isinstance(ep, dict):
                        eps.append(str(ep.get("name") or ("第%s集" % ep.get("no", len(eps) + 1))))
                    else:
                        eps.append(str(ep))
                for run_ in (line.get("ep_runs") or []) if not eps else []:
                    if isinstance(run_, (list, tuple)) and len(run_) == 4:
                        pre, lo, hi, suf = run_
                        eps += [f"{pre}{n}{suf}" for n in range(int(lo), int(hi) + 1)]
                    else:
                        eps.append(str(run_))
                line_id = line.get("line_id")
                if not eps or not line_id:
                    continue
                ep_list = [f"{name}$/play/{vid}/{line_id}/{i + 1}"
                           for i, name in enumerate(eps)]
                pf_list.append(line.get("label") or "小七专线")
                pu_list.append("#".join(ep_list))
            if not title or not pf_list:
                return {"list": []}
            vod = {
                "vod_id": vid,
                "vod_name": title,
                "vod_pic": cover,
                "vod_remarks": work.get("remarks") or "",
                "vod_year": str(work.get("year") or ""),
                "vod_play_from": "$$$".join(pf_list),
                "vod_play_url": "$$$".join(pu_list),
            }
            return {"list": [vod]}
        except Exception:
            return {"list": []}

    def searchContent(self, key, quick=False, pg=1):
        try:
            pn = max(int(str(pg)), 1)
            url = f"{HOST}/search?q={quote(key)}&mode=any&kind=&page={pn}"
            items = self._fetch_list(url)
            return {"list": items, "page": pn}
        except Exception:
            return {"list": [], "page": 1}

    def playerContent(self, flag, id, vipFlags=None):
        url = str(id) if id else str(flag)
        if not url:
            return {"url": ""}
        if "$" in url:
            url = url.split("$", 1)[1]
        url = url.split("|")[0]
        if url.startswith("http") and (".m3u8" in url or ".mp4" in url):
            return {"url": url}
        if url.startswith("/play/"):
            # 新版播放走 /api/xg-play/{work}/{line}/{no} (旧 playback.raw_url 已变相对路径)
            m = re.match(r"/play/(\d+)/(\d+)/(\d+)", url)
            if m:
                try:
                    api = "%s/api/xg-play/%s/%s/%s" % (HOST, m.group(1), m.group(2), m.group(3))
                    r = self._session.get(api, headers={
                        "User-Agent": UA, "Referer": HOST + url,
                        "X-Xigua-Work": m.group(1), "X-QH-Parser": "0",
                    }, timeout=15)
                    data = json.loads(r.text or "{}")
                    mode = data.get("mode") or ""
                    u = data.get("url") or ""
                    if u and mode in ("video", "hls"):
                        return {"url": u, "header": {"User-Agent": UA}}
                    if u and mode == "iframe":
                        # 解析器 iframe 里常嵌直链 m3u8, 抽出来直播
                        from urllib.parse import unquote as _uq
                        mm = re.search(r"https?://[^\s\"']+\.m3u8[^\s\"']*", _uq(u))
                        if mm:
                            return {"url": mm.group(0), "header": {"User-Agent": UA}}
                        return {"url": u, "parse": 1, "header": {"User-Agent": UA}}
                    if u and mode == "lx":
                        return {"url": u, "parse": 1, "header": {"User-Agent": UA}}
                except Exception:
                    pass
            data = self._play_json(HOST + url)
            pb = (data or {}).get("playback") or {}
            raw = pb.get("raw_url") or ""
            play_url = pb.get("play_url") or ""
            if raw and (".m3u8" in raw or ".mp4" in raw) and raw.startswith("http"):
                return {"url": raw, "header": {"User-Agent": UA}}
            if raw and raw.startswith("http"):
                return {"url": raw, "parse": 1, "header": {"User-Agent": UA}}
            if play_url and play_url.startswith("http"):
                return {"url": play_url, "parse": 1, "header": {"User-Agent": UA}}
            # 官采 external 等无直链: 网页兜底
            return {"url": HOST + url, "parse": 1, "header": {"User-Agent": UA}}
        return {"url": url}

    def _get(self, url, timeout=20):
        r = self._session.get(url, timeout=min(timeout / 1000 if timeout > 100 else timeout, 20))
        text = r.text or ""
        # 安全验证页 / Cloudflare 挑战: 重新访首页拿 Cookie 后重试一次
        if "安全验证" in text[:2000] or "Just a moment" in text[:2000]:
            self._warm()
            r = self._session.get(url, timeout=15)
        enc = getattr(r, "apparent_encoding", None)
        if enc:
            try:
                r.encoding = enc
            except Exception:
                pass
        return r

    def _play_json(self, url):
        r = self._get(url, timeout=15000)
        for m in re.finditer(r'<script(?![^>]+src=)[^>]*>([\s\S]*?)</script>', r.text):
            s = m.group(1).strip()
            if s.startswith("{") and '"work"' in s[:2000] and '"lines"' in s:
                try:
                    data = json.loads(s)
                    if isinstance(data, dict) and data.get("work"):
                        return data
                except Exception:
                    continue
        return None

    def _abs(self, u):
        if not u:
            return ""
        return HOST + u if u.startswith("/") else u

    def _fetch_list(self, url):
        r = self._get(url, timeout=15000)
        html = r.text or ""
        items, seen = [], set()
        # 分类/首页卡片: <a class="vod-card" href="/work/{id}" title="名称">
        for vid, title, block in re.findall(
                r'<a class="vod-card" href="/work/(\d+)" title="([^"]+)">([\s\S]*?)</a>', html):
            if vid in seen:
                continue
            seen.add(vid)
            img = re.search(r'<img[^>]+src="([^"]+)"', block)
            badge = re.search(r'class="vod-badge-(?:br|tl)">([^<]+)</span>', block)
            items.append({
                "vod_id": vid,
                "vod_name": title.strip(),
                "vod_pic": self._abs(img.group(1) if img else ""),
                "vod_remarks": badge.group(1).strip() if badge else "",
            })
        # 搜索卡片: <a class="search-card-title" href="/work/{id}">名称</a>
        if not items:
            for block in re.findall(r'<article class="search-card">([\s\S]*?)</article>', html):
                m = re.search(r'class="search-card-title" href="/work/(\d+)">([^<]+)</a>', block)
                if not m or m.group(1) in seen:
                    continue
                seen.add(m.group(1))
                img = re.search(r'<img[^>]+src="([^"]+)"', block)
                badge = re.search(r'class="vod-badge-br">([^<]+)</span>', block)
                items.append({
                    "vod_id": m.group(1),
                    "vod_name": m.group(2).strip(),
                    "vod_pic": self._abs(img.group(1) if img else ""),
                    "vod_remarks": badge.group(1).strip() if badge else "",
                })
        return items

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
