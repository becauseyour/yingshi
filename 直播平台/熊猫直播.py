# -*- coding: utf-8 -*-
# @name 熊猫直播
# @version 1.0.1
# @downloadURL https://raw.githubusercontent.com/becauseyour/yingshi/main/直播平台/熊猫直播.py
# @description PandaLive 熊猫直播，游客可看房间，官网网页默认播放（OmniBox 适配版）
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

#Kyele
import sys
import json
import time
import re
import os
requests = _rq
class _SpiderImpl(Spider):
    def __init__(self):
        super().__init__()
        self.base = 'https://www.pandalive.co.kr'; self.api = 'https://api.pandalive.co.kr'; self.session = requests.Session()
        self.ua = 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/135.0.0.0 Safari/537.36'
        self.common_headers = {'User-Agent': self.ua, 'Accept': 'application/json, text/plain, */*', 'Origin': self.base, 'Referer': self.base + '/'}
        self.x_device_info = {"t": "webPc", "v": "1.0", "ui": "0", "ck": {"sessKeyAsp": ""}}; self.extra_cookie = os.environ.get('PANDA_COOKIE','')
    def init(self, extend=""):
        try:
            if extend:
                cfg = extend if isinstance(extend, dict) else json.loads(extend)
                self.x_device_info = cfg.get('x_device_info', self.x_device_info); self.extra_cookie = cfg.get('cookie', '')
        except Exception: pass
        try:
            self.session.headers.update(self.common_headers)
            if self.extra_cookie: self.session.headers['Cookie'] = self.extra_cookie
            self.session.get(self.base, timeout=8); self._app_token()
        except Exception: pass
        return self
    def getName(self): return 'PandaLive'
    def isVideoFormat(self, url): return url.endswith('.m3u8') or url.endswith('.mp4')
    def manualVideoCheck(self): return False
    def destroy(self):
        try: self.session.close()
        except Exception: pass
    def _app_token(self):
        headers = self._with_x_device_info(dict(self.session.headers))
        return self.session.get(f'{self.api}/v1/member/app_token', headers=headers, timeout=8)
    def _list_live(self, page=None, page_size=None, order_by='user', only_new='N'):
        if page_size is None: page_size = 60
        limit = page_size; offset = 0 if page is None else max(0, (page - 1) * limit)
        headers = self._with_x_device_info(dict(self.session.headers))
        headers['Content-Type'] = 'application/x-www-form-urlencoded; charset=UTF-8'
        data = {'orderBy': order_by, 'onlyNewBj': only_new, 'limit': str(limit), 'offset': str(offset)}
        try:
            r = self.session.post(f'{self.api}/v1/live', data=data, headers=headers, timeout=8)
            j = {}
            try: j = r.json()
            except Exception: pass
            if isinstance(j, dict) and isinstance(j.get('list'), list) and len(j['list']) > 0:
                j['list']=[it for it in j['list'] if not it.get('isAdult') and not it.get('isPw') and it.get('isLive',True)]
                return j
        except Exception: pass
        try:
            j=self.session.get(f'{self.api}/v1/live', timeout=8).json()
            if isinstance(j,dict) and isinstance(j.get('list'),list): j['list']=[it for it in j['list'] if not it.get('isAdult') and not it.get('isPw') and it.get('isLive',True)]
            return j
        except Exception: return {}
    def _list_live_page(self, page, page_size, order_by='user', only_new='N'):
        j = self._list_live(page=page, page_size=page_size, order_by=order_by, only_new=only_new)
        return j.get('list', []) if isinstance(j, dict) else []
    def _list_live_aggregate(self, max_pages=5, page_size=60, min_expect=60, order_by='user', only_new='N'):
        try:
            cache_key = f'pandalive_agg_v2_{order_by}_{only_new}'; cached = self.getCache(cache_key)
            if isinstance(cached, dict) and isinstance(cached.get('list'), list): return cached['list']
        except Exception: pass
        seen = set(); result = []
        first = self._list_live(page=None, page_size=page_size, order_by=order_by, only_new=only_new)
        items = first.get('list', []) if isinstance(first, dict) else []
        for it in items:
            code = it.get('code') or it.get('userId')
            if code and code not in seen: seen.add(code); result.append(it)
        p = 1
        while len(result) < min_expect and p <= max_pages:
            page_items = self._list_live_page(page=p, page_size=page_size, order_by=order_by, only_new=only_new)
            added = 0
            for it in page_items:
                code = it.get('code') or it.get('userId')
                if code and code not in seen: seen.add(code); result.append(it); added += 1
            if added == 0 and p > 1: break
            p += 1
        try:
            payload = {"expiresAt": int(time.time()) + 20, "list": result}
            self.setCache(f'pandalive_agg_v2_{order_by}_{only_new}', payload)
        except Exception: pass
        return result
    def _live_play(self, play_id):
        body = {'play_id': play_id, 'device': 'webPc', 'player': 'ivs'}
        headers = self._with_x_device_info(dict(self.session.headers))
        headers['Content-Type'] = 'application/json'; headers['Referer'] = f'{self.base}/play/{play_id.split("_")[0]}'
        r = self.session.post(f'{self.api}/v1/live/play', headers=headers, data=json.dumps(body), timeout=8)
        if r.status_code != 200:
            try: self._app_token()
            except Exception: pass
            r = self.session.post(f'{self.api}/v1/live/play', headers=headers, data=json.dumps(body), timeout=8)
        try: return r.json()
        except Exception: return {'result': False, 'status': r.status_code, 'text': r.text}
    def _with_x_device_info(self, headers):
        try: headers['x-device-info'] = json.dumps(self.x_device_info, separators=(',', ':'))
        except Exception: headers['x-device-info'] = '{"t":"webPc","v":"1.0","ui":"0","ck":{"sessKeyAsp":""}}'
        return headers
    def homeContent(self, filter):
        classes = [{"type_name": "LIVE", "type_id": "live"}]
        if filter:
            filters = {"live": [{"key": "sort", "value": [
                            {"n": "观看次数", "v": "user-N"}, {"n": "热门", "v": "hot-N"},
                            {"n": "最新", "v": "new-N"}, {"n": "新人", "v": "user-Y"}
                        ]}]}
        else: filters = {}
        return {"class": classes, "filters": filters}
    def homeVideoContent(self):
        items = self._list_live_aggregate(max_pages=3, page_size=60, min_expect=48, order_by='user', only_new='N')
        if not items:
            items = (self._list_live().get('list', []))
        return {"list": [self._to_vod(it) for it in items[:48]]}
    def categoryContent(self, tid, pg, filter, extend):
        page_size = 24; p = 1
        try: p = int(pg)
        except Exception: pass
        order_by, only_new = 'user', 'N'
        try:
            if isinstance(extend, str):
                try: extend = json.loads(extend) if extend.strip().startswith('{') else {}
                except Exception: extend = {}
            if isinstance(extend, dict):
                s = extend.get('sort')
                if isinstance(s, str) and '-' in s:
                    ab = s.split('-', 1)
                    if len(ab) == 2: order_by, only_new = (ab[0] or 'user'), (ab[1] or 'N')
            if (order_by, only_new) == ('user', 'N') and (tid or '').lower() != 'live':
                order_by, only_new = self._tid_to_sort(tid)
        except Exception: pass
        server_items = self._list_live_page(page=p, page_size=page_size, order_by=order_by, only_new=only_new)
        if len(server_items) >= page_size:
            return {"page": p, "pagecount": 99999, "limit": page_size, "total": 999999, "list": [self._to_vod(it) for it in server_items]}
        all_items = self._list_live_aggregate(max_pages=12, page_size=100, min_expect=120, order_by=order_by, only_new=only_new)
        total = len(all_items)
        if total <= 0:
            base_list = self._list_live().get('list', [])
            total = len(base_list)
            if total <= 0: return {"page": p, "pagecount": 1, "limit": page_size, "total": 0, "list": []}
            start = (p - 1) * page_size; end = start + page_size
            part = base_list[start:end]
            videos = [self._to_vod(it) for it in part]
            return {"page": p, "pagecount": (total + page_size - 1)//page_size, "limit": page_size, "total": total, "list": videos}
        start = ((p - 1) * page_size) % total; part = []
        for i in range(page_size): part.append(all_items[(start + i) % total])
        return {"page": p, "pagecount": 99999, "limit": page_size, "total": 999999, "list": [self._to_vod(it) for it in part]}
    def _tid_to_sort(self, tid):
        t = (tid or '').lower()
        if t == 'live_newbj': return 'user', 'Y'
        if t == 'live_hot': return 'hot', 'N'
        if t == 'live_new': return 'new', 'N'
        return 'user', 'N'
    def detailContent(self, ids):
        vid = ids[0]; parts = vid.split('|'); play_id = parts[0]
        user_id = parts[1] if len(parts) > 1 else play_id.split('_')[0]
        title = parts[2] if len(parts) > 2 else user_id
        vod = {"vod_id": vid, "vod_name": title, "vod_pic": "", "type_name": "LIVE", "vod_year": "", "vod_area": "", "vod_remarks": "PandaLive", "vod_actor": "", "vod_director": "", "vod_content": title, "vod_play_from": "官网网页$$$直链", "vod_play_url": f"直播$web@{vid}$$$直播$direct@{vid}"}
        return {"list": [vod]}
    def searchContent(self, key, quick, pg="1"):
        items = self._list_live().get('list', [])
        key_l = key.lower(); result = []
        for it in items:
            title = str(it.get('title', '')); user_id = str(it.get('userId', '')); user_nick = str(it.get('userNick', ''))
            if key_l in title.lower() or key_l in user_id.lower() or key_l in user_nick.lower():
                result.append(self._to_vod(it))
        return {"list": result, "page": 1}
    def playerContent(self, flag, id, vipFlags):
        try:
            mode='web'
            if '@' in str(id) and str(id).split('@',1)[0] in ('web','direct'):
                mode,vid=str(id).split('@',1)
            else:
                vid=id; mode='direct' if '直链' in str(flag) else 'web'
            if mode=='web':
                uid=vid.split('|')[1] if '|' in vid and len(vid.split('|'))>1 else vid.split('_')[0]
                return {"parse":1,"playUrl":"","url":f"{self.base}/play/{uid}","header":self._play_headers()}
            parts = vid.split('|'); play_id = parts[0]
            j = self._live_play(play_id); m3u8 = self._find_first_m3u8(j) if isinstance(j, dict) else ''
            if not m3u8: return {"parse": 1, "playUrl": "", "url": f"{self.base}/play/{play_id.split('_')[0]}", "header": self._play_headers()}
            return {"parse": 0, "playUrl": "", "url": m3u8, "header": self._play_headers()}
        except Exception: return {"parse": 1, "playUrl": "", "url": f"{self.base}", "header": self._play_headers()}
    def liveContent(self, url):
        try:
            play_id = url; j = self._live_play(play_id)
            m3u8 = self._find_first_m3u8(j)
            if m3u8: return {"parse": 0, "url": m3u8, "header": self._play_headers()}
        except Exception: pass
        return {"parse": 1, "url": f"{self.base}/play/{url}", "header": self._play_headers()}
    def localProxy(self, param):
        action = param.get('action') if isinstance(param, dict) else None
        if action == 'play':
            play_id = param.get('play_id', ''); j = self._live_play(play_id)
            m3u8 = self._find_first_m3u8(j)
            if m3u8: return self._redirect(m3u8)
        return None
    def _redirect(self, url):
        return {"code": 302, "headers": {"Location": url}}
    def _find_first_m3u8(self, obj):
        try:
            text = json.dumps(obj, ensure_ascii=False)
            m = re.search(r'https?://[^\s"\\]+\.m3u8[^\s"\\]*', text)
            if m: return m.group(0)
        except Exception: pass
        return ''
    def _play_headers(self):
        return {'User-Agent': self.ua, 'Referer': self.base + '/', 'Origin': self.base}
    def _to_vod(self, it):
        title = it.get('title') or it.get('userNick') or it.get('userId') or 'LIVE'
        pic = it.get('thumbUrl') or it.get('ivsThumbnail') or ''
        user_id = it.get('userId', ''); play_id = it.get('code', user_id); vod_id = f"{play_id}|{user_id}|{title}"
        remarks = f"观众 {it.get('user', 0)} | 点赞 {it.get('likeCnt', 0)}"
        return {'vod_id': vod_id, 'vod_name': title, 'vod_pic': pic, 'vod_remarks': remarks}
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
