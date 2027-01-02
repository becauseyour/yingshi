# -*- coding: utf-8 -*-
# @name 小七影视
# @version 1.0.2
# @downloadURL https://raw.githubusercontent.com/becauseyour/yingshi/main/电影电视/小七影视.py
# @description 影视 App 接口聚合（原名未确认，暂用小七影视）（OmniBox 适配版）
from spider_runner import OmniBox, run

# ---- OmniBox 宿主 stub（原框架基类等价物） ----
try:
    import requests as _rq
except Exception:
    _rq=None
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

import sys, re, json, base64, time, threading
from urllib.parse import quote
from concurrent.futures import ThreadPoolExecutor

try:
    import requests
except Exception:
    # OmniBox 环境可能无 requests，用 urllib 垫片（Session/get/post/text/json/status_code）
    import urllib.request as _urlreq
    import urllib.error as _urlerr
    import gzip as _gzip
    import zlib as _zlib
    class _Resp:
        def __init__(self, status, body, headers=None):
            self.status_code = status
            self.content = body or b""
            self.headers = headers or {}
            self.encoding = "utf-8"
        @property
        def text(self):
            return self.content.decode(self.encoding or "utf-8", "ignore")
        def json(self):
            return json.loads(self.text)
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
    def _do(method, url, headers=None, data=None, timeout=15, **kw):
        if isinstance(timeout, (tuple, list)):
            timeout = timeout[-1]
        body = None
        hdrs = dict(headers or {})
        if data is not None:
            if isinstance(data, dict):
                from urllib.parse import urlencode as _ue
                body = _ue(data).encode()
                hdrs.setdefault("Content-Type", "application/x-www-form-urlencoded")
            elif isinstance(data, str):
                body = data.encode()
            else:
                body = data
        req = _urlreq.Request(url, data=body, headers=hdrs, method=method)
        try:
            with _urlreq.urlopen(req, timeout=timeout) as r:
                return _Resp(r.status, _maybe_decompress(r.read(), r.headers), dict(r.headers))
        except _urlerr.HTTPError as e:
            return _Resp(e.code, _maybe_decompress(e.read(), e.headers), dict(e.headers or {}))
    class _Session:
        def __init__(self):
            self.headers = {}
        def get(self, url, headers=None, timeout=15, **kw):
            h = dict(self.headers); h.update(headers or {})
            return _do("GET", url, h, timeout=timeout, **kw)
        def post(self, url, data=None, headers=None, timeout=15, **kw):
            h = dict(self.headers); h.update(headers or {})
            return _do("POST", url, h, data=data, timeout=timeout, **kw)
    class _RequestsShim:
        Session = _Session
        @staticmethod
        def get(url, headers=None, timeout=15, **kw):
            return _do("GET", url, headers, timeout=timeout, **kw)
        @staticmethod
        def post(url, data=None, headers=None, timeout=15, **kw):
            return _do("POST", url, headers, data=data, timeout=timeout, **kw)
    requests = _RequestsShim()
if _rq is None:
    _rq = requests


APP_HOST = 'http://23.224.111.70:7788'
APP_HDR = {'user-agent': 'Dart/3.13 (dart:io)', 'version': '2.1.6', 'version-number': '2108',
           'pk-id': 'com.okbyrk.zjdr.dre', 'build-time': '1789369676921', 'platform': 'android',
           'platform-version': 'PJZ110_16.0.10.501(CN01)', 'content-type': 'text/plain',
           'accept-encoding': 'gzip'}
UA = 'Mozilla/5.0 (Linux; Android 13; PJZ110 Build/TP1A) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Mobile Safari/537.36'
TYPES = [('2', '剧集'), ('1', '电影'), ('4', '动漫'), ('3', '综艺'), ('27', '纪录'), ('28', '短剧'), ('29', '少儿')]
CAT_T = {'2': '13%2C14%2C15%2C16%2C21%2C22%2C23%2C24', '1': '6%2C7%2C8%2C9%2C10%2C11%2C12%2C45',
         '4': '29%2C30%2C31%2C32%2C33', '3': '25%2C26%2C27%2C28',
         '27': '20', '28': '46', '29': '49'}
S_CAT = 'https://cj.lziapi.com/api.php/provide/vod/at/json/?ac=detail&t=%s&pg=%s'
S_CAT2 = 'https://cj.ffzyapi.com/api.php/provide/vod/at/json/?ac=detail&t=%s&pg=%s'
PARSER = 'http://49.233.180.127:880'
TAG_PARSER = {'k4': PARSER + '/4kys.php?url='}
S_LZ = 'https://cj.lziapi.com/api.php/provide/vod/at/json/?ac=detail&wd='
S_FF = 'https://cj.ffzyapi.com/api.php/provide/vod/at/json/?ac=detail&wd='
S_ZUI = 'https://api.zuidapi.com/api.php/provide/vod/at/json/?ac=detail&wd='
S_JS = 'https://jszyapi.com/api.php/provide/vod/at/json/?ac=detail&wd='
S_HN = 'https://www.hongniuzy2.com/api.php/provide/vod/at/json/?ac=detail&wd='
S_MD = 'https://caiji.moduapi.cc/api.php/provide/vod/at/json/?ac=detail&wd='
S_YZ = 'https://api.yzzyapi.com/api.php/provide/vod/?ac=detail&wd='
S_YZI = 'https://api.yzzyapi.com/api.php/provide/vod/?ac=videolist&ids='
S_K4 = 'https://www.4kvm.top'
LINES = [('追剧1', 'lz', S_LZ), ('专线·飞速', 'ff', S_FF), ('专线·最大', 'zui', S_ZUI),
         ('专线·极速', 'js', S_JS), ('专线·红牛', 'hn', S_HN), ('专线·魔都', 'md', S_MD),
         ('专线·宇宙', 'yz', S_YZ), ('专线·4K', 'k4', S_K4)]
VIDEO_EXTS = 'm3u8|mp4|flv|mkv|avi|ts'
SITE_KEY = 'zhuijudaren'
TO = 10


class _SpiderImpl(Spider):
    def init(self, extend=''):
        self.base = APP_HOST
        self.ua = UA
        self._c = {}
        self.s = requests.Session()
        self.s.headers.update({'user-agent': UA})
        threading.Thread(target=self._warm, daemon=True).start()

    def _warm(self):
        for _, _, u in LINES:
            try:
                self.s.get(u + 'x', timeout=8)
            except Exception:
                pass
        for tid, _ in TYPES:
            t = CAT_T.get(tid)
            if t:
                try:
                    self._catlist(S_CAT % (t, 1))
                except Exception:
                    pass

    def _rq(self, url, headers=None, timeout=TO):
        for _ in range(2):
            try:
                return self.s.get(url, headers=headers or None, timeout=timeout)
            except Exception:
                pass
        return None

    def _app(self, path):
        if path in self._c:
            return self._c[path]
        r = self._rq(self.base + path, APP_HDR)
        d = None
        if r is not None and r.status_code == 200:
            try:
                d = r.json()
            except Exception:
                d = None
        self._c[path] = d
        return d

    def _applist(self, pg=1, limit=50):
        j = self._app('/index.php/ajax/data?mid=1&page=%d&limit=%d' % (pg, limit))
        return (j.get('list') or []) if isinstance(j, dict) else []

    def _wid(self, s):
        return 'z' + base64.urlsafe_b64encode((s or '').encode('utf-8')).decode().rstrip('=')

    def _unid(self, s):
        s = re.sub(r'^[zw]', '', str(s or ''))
        try:
            return base64.urlsafe_b64decode(s + '=' * (-len(s) % 4)).decode('utf-8', 'ignore')
        except Exception:
            return ''

    def _item(self, name, pic='', remark='', year=''):
        return {'vod_id': self._wid(name), 'vod_name': name or '', 'vod_pic': pic or '',
                'vod_remarks': remark or '', 'vod_year': year or ''}

    def _items(self, lst):
        return [self._item(v.get('vod_name'), v.get('vod_pic'), v.get('vod_remarks'), v.get('vod_year'))
                for v in lst if v.get('vod_name')]

    def homeContent(self, filter=False):
        items = self._items(self._applist(1, 20)[:20])
        if not items:
            # App 接口 IP 在服务端网络可能不通，用采集站分类列表兜底
            try:
                out, _pc = self._catlist(S_CAT % (CAT_T.get('2'), 1))
                items = out[:20]
            except Exception:
                items = []
        return {'class': [{'type_id': k, 'type_name': v} for k, v in TYPES],
                'list': items}

    def homeVideoContent(self):
        return {'list': self._items(self._applist(1, 20)[:20])}

    def _catfetch(self, url):
        try:
            r = requests.get(url, headers={'user-agent': UA}, timeout=(5, 8))
            if r.status_code != 200:
                return [], 9999
            j = r.json()
            L = j.get('list') or []
            return [self._item(v.get('vod_name'), v.get('vod_pic'), v.get('vod_remarks'), v.get('vod_year'))
                    for v in L if v.get('vod_name')], int(j.get('pagecount') or 9999)
        except Exception:
            return [], 9999

    def _catlist(self, url):
        key = 'c:' + url
        if key in self._c:
            return self._c[key]
        ex = ThreadPoolExecutor(max_workers=1)
        fu = ex.submit(self._catfetch, url)
        try:
            out, pc = fu.result(timeout=12)
        except Exception:
            out, pc = [], 9999
        ex.shutdown(wait=False)
        if out:
            self._c[key] = (out, pc)
        return out, pc

    def categoryContent(self, tid, pg=1, filter=False, extend=''):
        pn = max(int(str(pg) or 1), 1)
        t = CAT_T.get(str(tid))
        if not t:
            return {'list': [], 'page': pn, 'pagecount': 9999, 'limit': 20, 'total': 0}
        out, pc = self._catlist(S_CAT % (t, pn))
        if not out:
            alt = '36' if t == '46' else t
            o2, pc2 = self._catlist(S_CAT2 % (alt, pn))
            if o2:
                out, pc = o2, pc2
        return {'list': out, 'page': pn, 'pagecount': pc, 'limit': 20, 'total': 999999}

    def searchContent(self, key, quick=False, pg='1'):
        out = []
        j = self._app('/index.php/ajax/suggest?mid=1&wd=' + quote(key or ''))
        for v in ((j or {}).get('list') or []):
            out.append(self._item(v.get('name'), v.get('pic')))
        if not out:
            for v in self._applist(1, 50):
                if key and key in (v.get('vod_name') or ''):
                    out.append(self._item(v.get('vod_name'), v.get('vod_pic'), v.get('vod_remarks'), v.get('vod_year')))
        return {'list': out}

    def _pic(self, name):
        r = self._rq(S_LZ + quote(name), None, TO)
        if r is None or r.status_code != 200:
            return ''
        try:
            for v in (r.json().get('list') or []):
                if self._match(name, v.get('vod_name')) and v.get('vod_pic'):
                    return v.get('vod_pic')
        except Exception:
            pass
        return ''

    def _pick(self, groups):
        for g in groups:
            if 'm3u8' in g and '/share/' not in g:
                return g
        for g in groups:
            if 'm3u8' in g:
                return g
        for g in groups:
            if '/share/' not in g:
                return g
        return groups[0] if groups else ''

    def _norm(self, s):
        return re.sub(r'[^\u4e00-\u9fa5A-Za-z0-9]', '', s or '')

    def _match(self, want, got):
        a, b = self._norm(want), self._norm(got)
        return bool(a and b and (a == b or a in b or b in a))

    def _ep_from_json(self, tag, host_url, want=''):
        r = self._rq(host_url, None, TO)
        eps = []
        if r is None or r.status_code != 200:
            return eps
        try:
            L = (r.json().get('list') or [])
        except Exception:
            return eps
        for v in L:
            if want and not self._match(want, v.get('vod_name')):
                continue
            pu = v.get('vod_play_url') or ''
            if not pu:
                continue
            pick = self._pick([g for g in pu.split('$$$') if '$' in g])
            if not pick:
                continue
            for seg in pick.split('#'):
                if '$' not in seg:
                    continue
                nm, u = seg.split('$', 1)
                u = u.strip()
                if u.startswith('http') or u.startswith('//'):
                    eps.append((re.sub(r'[#$|]', '', nm).strip() or ('第%d集' % (len(eps) + 1)), '%s|%s' % (tag, u)))
            if eps:
                break
        return eps

    def _ep_yz(self, tag, name):
        r = self._rq(S_YZ + quote(name), None, TO)
        if r is None or r.status_code != 200:
            return []
        ids = []
        for blk in re.findall(r'<video>(.*?)</video>', r.text, re.S):
            mm = re.search(r'<name>(.*?)</name>', blk, re.S)
            nmv = re.sub(r'<!\[CDATA\[|\]\]>', '', mm.group(1)).strip() if mm else ''
            mi = re.search(r'<id>(\d+)</id>', blk)
            if mi and (not name or self._match(name, nmv)):
                ids.append(mi.group(1))
        eps = []
        for vid in ids[:2]:
            r2 = self._rq(S_YZI + vid, None, TO)
            if r2 is None or r2.status_code != 200:
                continue
            grp = [m.group(1) for m in re.finditer(r'<dd flag="[^"]*">(.*?)</dd>', r2.text, re.S)]
            if not grp:
                mu = re.search(r'<play_url>(.*?)</play_url>', r2.text, re.S)
                grp = [mu.group(1)] if mu else []
            pick = self._pick([re.sub(r'<!\[CDATA\[|\]\]>', '', g) for g in grp])
            for seg in pick.split('#'):
                if '$' not in seg:
                    continue
                nm, u = seg.split('$', 1)
                u = re.sub(r'<!\[CDATA\[|\]\]>', '', u).strip()
                if u.startswith('http') or u.startswith('//'):
                    eps.append((re.sub(r'[#$|]', '', nm).strip() or ('第%d集' % (len(eps) + 1)), '%s|%s' % (tag, u)))
            if eps:
                break
        return eps

    def _ep_4kvm(self, name):
        r = self._rq(S_K4 + '/search?q=' + quote(name), None, TO)
        if r is None or r.status_code != 200:
            return []
        hit = ''
        for m in re.finditer(r'href="(/play/[a-z0-9]+)"[^>]*>(.{0,200}?)</a>', r.text, re.S):
            if name and name in re.sub(r'<[^>]+>', '', m.group(2)):
                hit = m.group(1)
                break
        if not hit:
            m = re.search(r'href="(/play/[a-z0-9]+)"', r.text)
            hit = m.group(1) if m else ''
        if not hit:
            return []
        r2 = self._rq(S_K4 + hit, None, TO)
        if r2 is None or r2.status_code != 200:
            return []
        tm = re.search(r'<title>(.*?)</title>', r2.text, re.S)
        if name and tm and not self._match(name, re.sub(r'<[^>]+>', '', tm.group(1))):
            return []
        pre = hit[:7]
        seq = []
        for s2 in re.findall(r'href="(/play/[a-z0-9]+)"', r2.text):
            if s2.startswith(pre) and s2 not in seq:
                seq.append(s2)
        if len(seq) < 2:
            return []
        return [('第%02d集' % i, 'k4|' + S_K4 + s) for i, s in enumerate(seq, 1)]

    def _line_eps(self, nm, tag, src, name):
        try:
            if tag == 'k4':
                return self._ep_4kvm(name)
            if tag == 'yz':
                return self._ep_yz(tag, name)
            url = src + quote(name)
            return self._ep_from_json(tag, url, name)
        except Exception:
            return []

    def detailContent(self, ids, quick='1'):
        vid = str(ids[0] if isinstance(ids, list) else ids or '')
        name = self._unid(vid)
        if not name:
            return {'list': [{'vod_id': vid, 'vod_name': ''}]}
        key = 'd:' + name
        if key in self._c:
            return self._c[key]
        ex = ThreadPoolExecutor(max_workers=8)
        fus = [ex.submit(self._line_eps, nm, tag, src, name) for nm, tag, src in LINES]
        end = time.time() + 12
        got, miss = {}, []
        for i, fu in enumerate(fus):
            try:
                eps = fu.result(timeout=max(0.5, end - time.time()))
            except Exception:
                eps = []
            if eps:
                got[i] = eps
            else:
                miss.append(i)
        for i in miss:
            try:
                eps = fus[i].result(timeout=4)
            except Exception:
                eps = []
            if eps:
                got[i] = eps
        lines = [(LINES[i][0], got[i]) for i in range(len(LINES)) if i in got]
        ex.shutdown(wait=False)
        pic = ''
        j = self._app('/index.php/ajax/suggest?mid=1&wd=' + quote(name))
        for v in ((j or {}).get('list') or []):
            if (v.get('name') or '').strip() == name:
                pic = v.get('pic') or ''
                break
        if not pic:
            pic = self._pic(name)
        d = {'vod_id': vid, 'vod_name': name, 'vod_pic': pic, 'vod_content': name, 'vod_remarks': ''}
        if lines:
            d['vod_play_from'] = '$$$'.join(x[0] for x in lines)
            d['vod_play_url'] = '$$$'.join('#'.join('%s$%s' % (n, u) for n, u in x[1]) for x in lines)
        r = {'list': [d]}
        self._c[key] = r
        return r

    def _via_parser(self, url):
        r = self._rq(PARSER + '/ff.php?url=' + quote(url, safe=''),
                     {'user-agent': 'okhttp/3.12.0', 'accept-encoding': 'gzip'}, 12)
        if r is None:
            return ''
        try:
            j = r.json()
            if str(j.get('code')) == '200' and j.get('url'):
                return j.get('url')
        except Exception:
            pass
        return ''

    def playerContent(self, flag, id, vipFlags=None):
        raw = str(id or '')
        tag, _, payload = raw.partition('|')
        real = payload.strip()
        pre = TAG_PARSER.get(tag)
        if pre and real.startswith('http'):
            r = self._rq(pre + quote(real, safe=''), {'user-agent': 'okhttp/3.12.0', 'accept-encoding': 'gzip'}, 12)
            if r is not None:
                try:
                    j = r.json()
                    if str(j.get('code')) == '200' and j.get('url'):
                        real = j.get('url')
                except Exception:
                    m = re.search(r'https?://[^\s"\'<>\\]+\.(?:m3u8|mp4)[^\s"\'<>\\]*', r.text or '')
                    if m:
                        real = m.group(0)
        if real.startswith('//'):
            real = 'https:' + real
        if real.startswith('http') and '49.233.180.127' not in real:
            r = self._rq(real, {'user-agent': UA}, 6)
            if r is None or r.status_code != 200 or len(r.content) < 16:
                alt = self._via_parser(real)
                if alt:
                    real = alt
        return {'parse': 0, 'playUrl': '', 'url': real, 'header': {'User-Agent': UA}}

    def isVideoFormat(self, url):
        return bool(url) and bool(re.search(r'\.(?:%s)(?:\?|$)' % (VIDEO_EXTS or 'm3u8'), url, re.I))

    def manualVideoCheck(self):
        return False

    def getDependence(self):
        return ''

    def destroy(self):
        try:
            self._c.clear()
        except Exception:
            pass

    def progressVideo(self, speed, time, end):
        return False

    def setVideoFlags(self, siteKey, flags):
        return None

    def localProxy(self, param):
        return None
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
