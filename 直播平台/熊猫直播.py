# -*- coding: utf-8 -*-
# @name 熊猫直播
# @version 1.1.0
# @downloadURL https://raw.githubusercontent.com/becauseyour/yingshi/main/直播平台/熊猫直播.py
# @description PandaLive 熊猫直播（OmniBox）。优先第三方聚合直链(5721004.xyz)，官方API兜底。支持连刷/成人/密码房筛选。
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
        # 不重试：超时重试会把单请求 8s 放大成 24s，服务端网络不通时 handler 直接卡死；
        # 容错交给上层多端点 fallback。
        for _i in range(1):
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
        r=_rq.get(url,headers=headers or {},timeout=min(kw.pop("timeout",8) or 8,8),**kw)
        try: r.encoding="utf-8"
        except Exception: pass
        return r
    def post(self,url,data=None,headers=None,**kw):
        return _rq.post(url,data=data,headers=headers or {},timeout=min(kw.pop("timeout",8) or 8,8),**kw)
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
import uuid
import threading
import concurrent.futures as _futures
requests = _rq
class _SpiderImpl(Spider):
    # 列表三端点（均 curl 实测 200）：api /v1/live、api /v1/live/index、
    # cache-api 游客接口（含约四成成人房，过滤后使用）。用户服务端网络下
    # 单用 api 域名曾列表为空，三接口容错的 JS 版曾被用户确认可用。
    CACHE_API = 'https://cache-api.pandalive.co.kr'
    AGG_HOST = 'https://5721004.xyz'
    def __init__(self):
        super().__init__()
        self.base = 'https://www.pandalive.co.kr'; self.api = 'https://api.pandalive.co.kr'; self.session = requests.Session()
        self.ua = 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/135.0.0.0 Safari/537.36'
        self.common_headers = {'User-Agent': self.ua, 'Accept': 'application/json, text/plain, */*', 'Origin': self.base, 'Referer': self.base + '/'}
        self.x_device_info = {"t": "webPc", "v": "1.0", "ui": 0}
        # 登录 Cookie 只从环境变量 PANDA_COOKIE 读，绝不写死（仓库公开）
        self.extra_cookie = os.environ.get('PANDA_COOKIE','')
        self._preferred_ep = ''          # 上次能通的列表端点，下次优先
        self._pending_logs = []          # 同步线程里攒日志，handler 里 flush 到 OmniBox.log
        self._log_lock = threading.Lock()
        self._cookie = self._make_cookie()
    def _guest_cookie(self):
        # 随机游客 Cookie（实测服务端接受随机 sessKey，无需真实账号）
        return ('sessKey=%s; partner=pandatv; userLoginYN=N; appInstallPopUpYN=Y; '
                'canary_id=%s; pl_locale=ko; tk_id=%s'
                % (uuid.uuid4(), uuid.uuid4().hex, uuid.uuid4()))
    def _make_cookie(self):
        extra = (self.extra_cookie or '').strip()
        if 'sessKey=' in extra:
            return extra
        guest = self._guest_cookie()
        return (extra + '; ' + guest) if extra else guest
    def _log(self, level, msg):
        with self._log_lock:
            self._pending_logs.append((level, '[panda] ' + str(msg)))
            del self._pending_logs[:-100]
    def drain_logs(self):
        with self._log_lock:
            logs, self._pending_logs = self._pending_logs, []
        return logs
    def _headers(self, extra=None):
        h = dict(self.common_headers)
        h['Cookie'] = self._cookie
        h = self._with_x_device_info(h)
        if extra: h.update(extra)
        return h
    def init(self, extend=""):
        try:
            if extend:
                cfg = extend if isinstance(extend, dict) else json.loads(extend)
                if isinstance(cfg, dict):
                    self.x_device_info = cfg.get('x_device_info', self.x_device_info)
                    if cfg.get('cookie'):
                        self.extra_cookie = cfg['cookie']; self._cookie = self._make_cookie()
        except Exception as e:
            self._log('warn', 'init extend 解析失败: %s' % e)
        # 不在 init 里发网络请求：旧版同步 GET 官网+app_token，服务端网络
        # 不通时阻塞事件循环数十秒，handler 超时表现为列表为空。
        try: self.session.headers.update(self.common_headers)
        except Exception: pass
        self._log('info', 'init ok cookie=%s' % ('env' if 'sessKey=' in (self.extra_cookie or '') else 'guest'))
        return self
    def getName(self): return 'PandaLive'
    def isVideoFormat(self, url): return url.endswith('.m3u8') or url.endswith('.mp4')
    def manualVideoCheck(self): return False
    def destroy(self):
        try: self.session.close()
        except Exception: pass
    def _app_token(self):
        try:
            r = self.session.get(f'{self.api}/v1/member/app_token', headers=self._headers(), timeout=4)
            self._log('info', 'app_token status=%s body=%s' % (r.status_code, (r.text or '')[:200].replace('\n', ' ')))
            return r
        except Exception as e:
            self._log('warn', 'app_token 失败: %r' % (e,))
            return None
    @staticmethod
    def _guest_watchable(it):
        # 游客能看：非成人（需韩国实名）、无密码、在播
        if not isinstance(it, dict) or not it.get('userId'):
            return False
        for k in ('isAdult', 'isPw'):
            v = it.get(k)
            if v is True or v == 1 or (isinstance(v, str) and v.upper() in ('Y', 'TRUE', '1')):
                return False
        live = it.get('isLive', True)
        if live is False or live == 0 or (isinstance(live, str) and live.upper() in ('N', 'FALSE', '0')):
            return False
        return True
    def _parse_list(self, ep, r):
        """解析列表响应并打日志（状态码+响应前200字）；返回 (过滤后list, total) 或 None。"""
        text = r.text or ''
        try:
            j = r.json()
        except Exception:
            j = None
        raw = j.get('list') if isinstance(j, dict) else None
        if not isinstance(raw, list):
            self._log('warn', '%s status=%s 无list body=%s' % (ep, r.status_code, text[:200].replace('\n', ' ')))
            return None
        items = [it for it in raw if self._guest_watchable(it)]
        total = 0
        try: total = int((j.get('page') or {}).get('total') or 0)
        except Exception: pass
        self._log('info', '%s status=%s raw=%d filtered=%d total=%d body=%s'
                  % (ep, r.status_code, len(raw), len(items), total, text[:200].replace('\n', ' ')))
        return items, total

    def _load_agg(self):
        """从第三方聚合站拉 list.m3u + list.json，返回带直链的房间列表。失败返回 []。"""
        try:
            m3u = self.session.get(self.AGG_HOST + "/player/list.m3u",
                                   headers={"User-Agent": self.ua, "Referer": self.AGG_HOST + "/"},
                                   timeout=8).text or ""
            jtxt = self.session.get(self.AGG_HOST + "/player/list.json",
                                    headers={"User-Agent": self.ua, "Referer": self.AGG_HOST + "/"},
                                    timeout=8).text or ""
        except Exception as e:
            self._log("warn", "agg fetch fail: %r" % (e,))
            return []
        # parse m3u
        meta = {}
        lines = m3u.split("\n")
        for i, line in enumerate(lines):
            if line.startswith("#EXTINF") and i + 1 < len(lines):
                parts = line.split(",")
                uid = parts[1].strip() if len(parts) >= 2 else ""
                nick_meta = ",".join(parts[2:]).strip() if len(parts) > 2 else ""
                tags = re.findall(r"\[([^\]]+)\]", nick_meta)
                nick = re.sub(r"\[[^\]]*\]", "", nick_meta).strip() or uid
                url = lines[i + 1].strip()
                if uid and url.startswith("http"):
                    meta[uid] = {"url": url, "tags": tags, "nick": nick,
                                 "isRecorded": "录" in tags, "isFan": "粉" in tags}
        # parse json
        try:
            obj = json.loads(jtxt)
            raw = obj.get("list") if isinstance(obj, dict) else None
        except Exception:
            raw = None
        if not isinstance(raw, list):
            raw = []
        by_uid = {str(it.get("userId") or ""): it for it in raw if isinstance(it, dict)}
        out = []
        for uid, mm in meta.items():
            m = by_uid.get(uid) or {}
            nick = m.get("userNick") or mm["nick"] or uid
            title = m.get("title") or nick
            out.append({
                "code": m.get("code") or "",
                "userId": uid,
                "userNick": nick,
                "title": title,
                "userImg": m.get("thumbUrl") or m.get("userImg") or "",
                "thumbUrl": m.get("thumbUrl") or "",
                "isAdult": bool(m.get("isAdult")),
                "isPw": bool(m.get("isPw")),
                "type": m.get("type") or "",
                "isRecorded": mm["isRecorded"],
                "isFan": mm["isFan"],
                "user": int(m.get("user") or 0),
                "streamUrl": mm["url"],
            })
        self._log("info", "agg loaded %d rooms" % len(out))
        return out

    def _leg_api(self, ep, path, form):
        headers = self._headers({'Content-Type': 'application/x-www-form-urlencoded; charset=UTF-8'})
        r = self.session.post(self.api + path, data=form, headers=headers, timeout=6)
        parsed = self._parse_list(ep, r)
        if not parsed or not parsed[0]:
            return None
        return {'list': parsed[0], 'total': parsed[1], 'endpoint': ep}
    def _leg_cache(self, form, offset, limit):
        # cache-api 含约四成成人房：并行拉 5 页(每页100)过滤去重后再切片，
        # 否则一页过滤完只剩一半、游客房被成人房挤掉（旧 JS 版同做法）。
        def fetch(off):
            q = dict(form); q.update({'limit': '100', 'offset': str(off), 'viewerType': 'GUEST'})
            url = self.CACHE_API + '/v1/live/index?' + '&'.join('%s=%s' % kv for kv in q.items())
            try:
                r = self.session.get(url, headers=self._headers(), timeout=6)
                return self._parse_list('cache@%d' % off, r)
            except Exception as e:
                self._log('warn', 'cache@%d 失败: %r' % (off, e))
                return None
        seen, all_items = set(), []
        with _futures.ThreadPoolExecutor(max_workers=5) as ex:
            for parsed in ex.map(fetch, (0, 100, 200, 300, 400)):
                if not parsed:
                    continue
                for it in parsed[0]:
                    uid = it.get('userId')
                    if uid and uid not in seen:
                        seen.add(uid); all_items.append(it)
        if not all_items:
            return None
        self._log('info', 'cache 过滤后共 %d 个' % len(all_items))
        return {'list': all_items[offset:offset + limit], 'total': len(all_items), 'endpoint': 'cache'}
    def _list_live(self, page=None, page_size=None, order_by='user', only_new='N'):
        limit = page_size or 60
        offset = 0 if page is None else max(0, (page - 1) * limit)
        form = {'orderBy': order_by, 'onlyNewBj': only_new, 'limit': str(limit), 'offset': str(offset)}
        legs = {
            'api': lambda: self._leg_api('api', '/v1/live', form),
            'index': lambda: self._leg_api('index', '/v1/live/index', form),
            'cache': lambda: self._leg_cache(form, offset, limit),
        }
        t0 = time.time()
        # 记住了能通的端点就先只试它，失败再并行试其余；首次三端点并行竞速，
        # 避免服务端某域名不通时串行等满每个超时（旧版最坏几十秒）。
        order = list(legs)
        if self._preferred_ep in legs:
            order.remove(self._preferred_ep); order.insert(0, self._preferred_ep)
            try:
                got = legs[order[0]]()
            except Exception as e:
                self._log('warn', '%s 失败: %r' % (order[0], e)); got = None
            if got and got['list']:
                self._log('info', 'list 用 %s 得 %d 条 耗时%.1fs' % (order[0], len(got['list']), time.time() - t0))
                return got
            self._log('warn', '优先端点 %s 无数据，试其余端点' % order[0])
            order = order[1:]
        result = None
        ex = _futures.ThreadPoolExecutor(max_workers=3)
        try:
            futs = {ex.submit(legs[name]): name for name in order}
            deadline = time.time() + 7
            pending = set(futs)
            cache_result, cache_deadline = None, None
            while pending and time.time() < deadline:
                wait = deadline - time.time()
                if cache_deadline:
                    wait = min(wait, max(0.05, cache_deadline - time.time()))
                done, pending = _futures.wait(pending, timeout=wait,
                                              return_when=_futures.FIRST_COMPLETED)
                for fut in done:
                    name = futs[fut]
                    try:
                        got = fut.result()
                    except Exception as e:
                        self._log('warn', '%s 失败: %r' % (name, e)); got = None
                    if got and got['list']:
                        if name == 'cache':
                            # cache 先到也给 api/index 1.5s 宽限（数据更新、total 更准）
                            cache_result = got
                            cache_deadline = time.time() + 1.5
                        else:
                            result = got; pending = set(); break
                if result or (cache_result and time.time() >= (cache_deadline or 0)):
                    break
            result = result or cache_result
        finally:
            ex.shutdown(wait=False)
        if result and result['list']:
            self._preferred_ep = result['endpoint']
            self._log('info', 'list 用 %s 得 %d 条 耗时%.1fs' % (result['endpoint'], len(result['list']), time.time() - t0))
            return result
        self._log('error', 'list 三端点全失败/空 order=%s 耗时%.1fs' % (order, time.time() - t0))
        return {'list': [], 'total': 0, 'endpoint': ''}
    def _list_live_page(self, page, page_size, order_by='user', only_new='N'):
        j = self._list_live(page=page, page_size=page_size, order_by=order_by, only_new=only_new)
        return j.get('list', []) if isinstance(j, dict) else []
    @staticmethod
    def _uid_of(vid):
        # vod_id 形如 code|userId|title；也兼容裸 userId / code
        parts = str(vid or '').split('|')
        if len(parts) > 1 and parts[1]:
            return parts[1]
        return parts[0].split('_')[0]
    def _live_play(self, vid):
        # 官方播放接口是 form: action=watch&userId=<主播ID>（curl 实测 200 带 m3u8）；
        # 旧版 JSON {play_id:...} 实测 400 result=false，直链从未通、一直兜底网页。
        uid = self._uid_of(vid)
        for attempt in (1, 2):
            headers = self._headers({'Content-Type': 'application/x-www-form-urlencoded; charset=UTF-8',
                                     'Referer': f'{self.base}/play/{uid}'})
            try:
                r = self.session.post(f'{self.api}/v1/live/play', headers=headers,
                                      data={'action': 'watch', 'userId': uid}, timeout=6)
            except Exception as e:
                self._log('warn', 'play 第%d次失败 uid=%s: %r' % (attempt, uid, e))
                r = None
            if r is not None:
                try: j = r.json()
                except Exception: j = None
                ok = isinstance(j, dict) and bool(self._find_first_m3u8(j))
                self._log('info', 'play 第%d次 uid=%s status=%s m3u8=%s body=%s'
                          % (attempt, uid, r.status_code, ok, (r.text or '')[:200].replace('\n', ' ')))
                if ok:
                    return j
                if attempt == 2:
                    return j if isinstance(j, dict) else {'result': False, 'status': r.status_code}
            if attempt == 1:
                # 刷新会话再试一次：app_token + 换随机游客 Cookie（有登录 Cookie 时不动）
                self._app_token()
                if 'sessKey=' not in (self.extra_cookie or ''):
                    self._cookie = self._make_cookie()
        return {'result': False}
    def _with_x_device_info(self, headers):
        try: headers['x-device-info'] = json.dumps(self.x_device_info, separators=(',', ':'))
        except Exception: headers['x-device-info'] = '{"t":"webPc","v":"1.0","ui":0}'
        return headers
    def homeContent(self, filter):
        classes = [
            {"type_name": "连刷", "type_id": "feed"},
            {"type_name": "LIVE", "type_id": "live"},
        ]
        if filter:
            filters = {
                "live": [
                    {"key": "type", "name": "类型", "value": [
                        {"n": "全部", "v": "all"}, {"n": "19+", "v": "adult"},
                        {"n": "密码房", "v": "pw"}, {"n": "粉丝房", "v": "fan"},
                        {"n": "录播", "v": "recorded"},
                    ]},
                    {"key": "sort", "name": "排序", "value": [
                        {"n": "观看次数", "v": "user-desc"}, {"n": "热门", "v": "hot-N"},
                        {"n": "最新", "v": "new-N"}, {"n": "新人", "v": "user-Y"},
                    ]},
                ]
            }
        else:
            filters = {}
        return {"class": classes, "filters": filters}
    def homeVideoContent(self):
        # 一次请求拉 60 条取 48（过滤留余量），不再多页聚合串行拉取
        items = self._list_live(page=1, page_size=60).get('list', [])
        self._log('info', 'home list=%d' % min(len(items), 48))
        return {"list": [self._to_vod(it) for it in items[:48]]}
    def categoryContent(self, tid, pg, filter, extend):
        # 优先聚合站直链列表
        try:
            agg = self._load_agg()
        except Exception:
            agg = []
        if agg:
            page_size = 24; p = 1
            try: p = max(1, int(pg))
            except Exception: pass
            cid = str(tid or "").lower()
            if cid == "feed":
                # 连刷：返回热门前几作为入口
                top = sorted(agg, key=lambda x: -int(x.get("user") or 0))[:3]
                cards = [{"vod_id": "feed_%s" % (x.get("userId") or ""),
                          "vod_name": "🔥 " + str(x.get("userNick") or x.get("title") or ""),
                          "vod_pic": x.get("thumbUrl") or x.get("userImg") or "",
                          "vod_remarks": "连刷 | %s人" % (x.get("user") or 0)} for x in top]
                return {"page": 1, "pagecount": 1, "limit": 3, "total": len(cards), "list": cards}
            ext = extend if isinstance(extend, dict) else {}
            ft = str(ext.get("type") or "all")
            if ft == "adult":
                agg = [x for x in agg if x.get("isAdult")]
            elif ft == "pw":
                agg = [x for x in agg if x.get("isPw")]
            elif ft == "fan":
                agg = [x for x in agg if x.get("isFan") or x.get("type") == "fan"]
            elif ft == "recorded":
                agg = [x for x in agg if x.get("isRecorded")]
            st = str(ext.get("sort") or "")
            if st.startswith("user"):
                agg.sort(key=lambda x: -int(x.get("user") or 0))
            start = (p - 1) * page_size
            page_items = agg[start:start + page_size]
            cards = [{"vod_id": "%s|%s|%s" % (x.get("code") or "", x.get("userId") or "", x.get("title") or ""),
                      "vod_name": str(x.get("title") or x.get("userNick") or ""),
                      "vod_pic": x.get("thumbUrl") or x.get("userImg") or "",
                      "vod_remarks": "LIVE | %s人" % (x.get("user") or 0)} for x in page_items]
            total = len(agg)
            pagecount = max(1, (total + page_size - 1) // page_size)
            self._log("info", "category agg tid=%s page=%d list=%d total=%d" % (tid, p, len(cards), total))
            return {"page": p, "pagecount": pagecount, "limit": page_size, "total": total, "list": cards}
        # 官方 API 兜底
        page_size = 24; p = 1
        try: p = max(1, int(pg))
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
        # 单页请求即可（端点内部已三路容错）；旧版不足一页就聚合拉 12 页，
        # 服务端网络慢时 handler 超时、列表为空。
        j = self._list_live(page=p, page_size=page_size, order_by=order_by, only_new=only_new)
        items = j.get('list', []); total = j.get('total') or 0
        pagecount = max(1, (total + page_size - 1) // page_size) if total else (p + 1 if len(items) >= page_size else p)
        self._log('info', 'category tid=%s page=%d list=%d total=%d ep=%s' % (tid, p, len(items), total, j.get('endpoint')))
        return {"page": p, "pagecount": pagecount, "limit": page_size,
                "total": total or len(items), "list": [self._to_vod(it) for it in items]}
    def _tid_to_sort(self, tid):
        t = (tid or '').lower()
        if t == 'live_newbj': return 'user', 'Y'
        if t == 'live_hot': return 'hot', 'N'
        if t == 'live_new': return 'new', 'N'
        return 'user', 'N'
    def detailContent(self, ids):
        vid = ids[0]; parts = vid.split('|'); play_id = parts[0]
        user_id = parts[1] if len(parts) > 1 else play_id.split('_')[0]
        title = '|'.join(parts[2:]) if len(parts) > 2 else user_id
        vod = {"vod_id": vid, "vod_name": title, "vod_pic": "", "type_name": "LIVE", "vod_year": "", "vod_area": "", "vod_remarks": "PandaLive", "vod_actor": "", "vod_director": "", "vod_content": title, "vod_play_from": "官网网页$$$直链", "vod_play_url": f"直播$web@{vid}$$$直播$direct@{vid}"}
        return {"list": [vod]}
    def searchContent(self, key, quick, pg="1"):
        items = self._list_live(page=1, page_size=100).get('list', [])
        key_l = key.lower(); result = []
        for it in items:
            title = str(it.get('title', '')); user_id = str(it.get('userId', '')); user_nick = str(it.get('userNick', ''))
            if key_l in title.lower() or key_l in user_id.lower() or key_l in user_nick.lower():
                result.append(self._to_vod(it))
        self._log('info', 'search key=%s pool=%d hit=%d' % (key, len(items), len(result)))
        return {"list": result, "page": 1}
    def playerContent(self, flag, id, vipFlags):
        try:
            # 优先从聚合站拿直链
            try:
                agg = self._load_agg()
            except Exception:
                agg = []
            uid = self._uid_of(str(id or ""))
            for x in agg:
                if str(x.get("userId") or "") == uid and x.get("streamUrl"):
                    self._log("info", "play use agg stream uid=%s" % uid)
                    return {"parse": 0, "playUrl": "", "url": x["streamUrl"],
                            "header": {"User-Agent": self.ua, "Referer": self.AGG_HOST + "/", "Origin": self.AGG_HOST}}
            # 官方 API 兜底
            mode='web'
            if '@' in str(id) and str(id).split('@',1)[0] in ('web','direct'):
                mode,vid=str(id).split('@',1)
            else:
                vid=id; mode='direct' if '直链' in str(flag) else 'web'
            if mode=='web':
                return {"parse":1,"playUrl":"","url":f"{self.base}/play/{uid}","header":self._play_headers()}
            j = self._live_play(vid); m3u8 = self._find_first_m3u8(j) if isinstance(j, dict) else ''
            if not m3u8: return {"parse": 1, "playUrl": "", "url": f"{self.base}/play/{uid}", "header": self._play_headers()}
            return {"parse": 0, "playUrl": "", "url": m3u8, "header": self._play_headers()}
        except Exception: return {"parse": 1, "playUrl": "", "url": f"{self.base}", "header": self._play_headers()}
    def liveContent(self, url):
        try:
            play_id = url; j = self._live_play(play_id)
            m3u8 = self._find_first_m3u8(j)
            if m3u8: return {"parse": 0, "url": m3u8, "header": self._play_headers()}
        except Exception: pass
        return {"parse": 1, "url": f"{self.base}/play/{self._uid_of(url)}", "header": self._play_headers()}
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
        user_id = it.get('userId', ''); play_id = it.get('code', user_id)
        # 标题进 vod_id 前去掉分隔符，避免 detail/play 解析错位
        safe_title = re.sub(r'[|#$]', ' ', str(title))
        vod_id = f"{play_id}|{user_id}|{safe_title}"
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
async def _drain_logs():
    # 同步逻辑在线程里攒的日志，统一经 OmniBox.log 输出（用户反馈时看这些行）
    try:
        for level,msg in _get_singleton().drain_logs():
            await OmniBox.log(level,msg)
    except Exception: pass
async def _call(fn,*args):
    try:
        return await _asyncio.to_thread(fn,*args)
    finally:
        await _drain_logs()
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
