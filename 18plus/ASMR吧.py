# -*- coding: utf-8 -*-
# @name ASMR吧
# @version 1.0.4
# @downloadURL https://raw.githubusercontent.com/becauseyour/yingshi/main/18plus/ASMR吧.py
# @description ASMR吧（OmniBox 适配版）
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
        # 服务端/中间代理可能无视 identity 仍返回 gzip/deflate，垫片必须解压
        if not body:
            return body
        try:
            enc = ""
            try:
                enc = (headers.get("Content-Encoding") or "").lower()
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
        for _i in range(2):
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
            # verify=False 时 opener 也要带未验证 HTTPSHandler，否则证书问题直接失败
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
==================================================
@Spider Name : ASMR吧 (ufov8.com)
@Description : ASMR吧 - WordPress Modown主题 ASMR视频站
              数据源：WP REST API (/wp-json/wp/v2/)
              视频源：B站嵌入 (Bilibili iframe)
              分类：视频/国内ASMR/韩国ASMR/国外ASMR/女性向/精剪合集/白噪音
              备注：原 asmrba.com DNS 已失效（SERVFAIL/lame delegation），改用 ufov8.com
==================================================
"""
import sys
import re
import json
import time
from urllib.parse import quote

requests = _rq



UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"


class _SpiderImpl(Spider):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.host = "https://www.ufov8.com"
        self.api_base = f"{self.host}/wp-json/wp/v2"
        self.session = None
        # 分类缓存: {id: name}
        self._cat_cache = None
        # 标签缓存: {id: name}
        self._tag_cache = {}
        # 文章详情缓存
        self._post_cache = {}

    def getName(self):
        return "ASMR吧"

    def init(self, extend=""):
        self.setExtendInfo(extend)
        if requests:
            self.session = requests.Session()
            self.session.headers.update({
                "User-Agent": UA,
                "Accept": "application/json, text/plain, */*",
                "Accept-Language": "zh-CN,zh;q=0.9",
                "Referer": self.host + "/",
            })
            self.session.verify = False

    def setExtendInfo(self, extend=""):
        if isinstance(extend, dict):
            self.extend_cfg = extend
        elif extend and isinstance(extend, str):
            try:
                self.extend_cfg = json.loads(extend)
            except Exception:
                self.extend_cfg = {}
        else:
            self.extend_cfg = {}
        self.host = str(self.extend_cfg.get("host") or self.host).rstrip("/")
        self.api_base = f"{self.host}/wp-json/wp/v2"

    def destroy(self):
        if self.session:
            try:
                self.session.close()
            except Exception:
                pass

    def isVideoFormat(self, url):
        return bool(re.search(r"\.(?:mp4|m3u8|mp3|m4a|flv|mkv|ts)(?:\?|$)", str(url), re.I))

    def manualVideoCheck(self):
        return False

    # ==================== 网络请求 ====================

    _STATIC_CATS = [
        {"type_id": "2", "type_name": "视频", "slug": "asmrsp", "count": 133},
        {"type_id": "11", "type_name": "韩国ASMR", "slug": "rhsp", "count": 104},
        {"type_id": "18", "type_name": "国内ASMR", "slug": "gnasmr", "count": 45},
        {"type_id": "12", "type_name": "国外ASMR", "slug": "omasmr", "count": 39},
        {"type_id": "14", "type_name": "女性向", "slug": "nxxasmr", "count": 13},
        {"type_id": "37", "type_name": "精剪合集", "slug": "jinjianspheji", "count": 8},
        {"type_id": "56", "type_name": "白噪音", "slug": "bzy", "count": 1},
    ]

    def _diag(self, msg):
        try:
            print("[asmr] " + str(msg), flush=True)
        except Exception:
            pass

    def _fetch_json(self, path, params=None):
        """调用 WP REST API：wp-json 与 rest_route 双路径兜底，失败打诊断日志"""
        from urllib.parse import urlencode
        params = dict(params or {})
        urls = []
        q = ("?" + urlencode(params)) if params else ""
        urls.append(self.api_base + path + q)
        # 部分主机/WAF 拦 /wp-json/ 路径，rest_route 形式等价
        rp = dict(params); rp["rest_route"] = "/wp/v2" + path
        urls.append(self.host + "/?" + urlencode(rp))
        last = ""
        for url in urls:
            try:
                if self.session:
                    r = self.session.get(url, timeout=8)
                    status, text = r.status_code, (r.text or "")
                    headers = r.headers
                else:
                    r = requests.get(url, headers={
                        "User-Agent": UA, "Referer": self.host + "/",
                        "Accept": "application/json"}, timeout=8, verify=False)
                    status, text, headers = r.status_code, (r.text or ""), r.headers
                if status == 200 and text.strip()[:1] in "[{":
                    data = json.loads(text)
                    total = headers.get("X-WP-Total") if headers else None
                    total_pages = headers.get("X-WP-TotalPages") if headers else None
                    return data, {
                        "total": int(total) if total else None,
                        "total_pages": int(total_pages) if total_pages else None,
                    }
                last = "status=%s len=%s head=%r" % (status, len(text), text[:200])
            except Exception as e:
                last = "err=%s:%s" % (type(e).__name__, e)
            self._diag("fetch_json fail url=%s %s" % (url, last))
        return None, {}

    def _html_list(self, url):
        """HTML 兜底：解析列表页文章链接（REST 全挂时用）"""
        html = self._fetch_text(url)
        if not html:
            self._diag("html_list empty url=%s" % url)
            return []
        items, seen = [], set()
        # 先收集封面图：post id -> img src
        pics = {}
        for m in re.finditer(r'href="[^"]*/(\d+)\.html"[^>]*>\s*<img[^>]+src="([^"]+)"', html):
            pics.setdefault(m.group(1), m.group(2))
        for m in re.finditer(r'href="[^"]*/(\d+)\.html"[^>]*>(.*?)</a>', html, re.S):
            pid, inner = m.group(1), m.group(2)
            title = re.sub(r"<[^>]+>", " ", inner)
            title = re.sub(r"\s+", " ", title).strip()
            if not title or pid in seen:
                continue
            seen.add(pid)
            items.append({"vod_id": pid, "vod_name": title[:80],
                          "vod_pic": pics.get(pid, ""), "vod_remarks": ""})
        self._diag("html_list url=%s items=%s" % (url, len(items)))
        return items

    def _fetch_text(self, url):
        """抓取 HTML 页面（详情页 B站 iframe 不在 WP REST 正文里，需回源详情页）"""
        try:
            headers = {
                "User-Agent": UA,
                "Referer": self.host + "/",
                "Accept": "text/html,application/xhtml+xml,*/*",
            }
            if self.session:
                r = self.session.get(url, headers=headers, timeout=15)
                if r.status_code == 200:
                    try:
                        r.encoding = "utf-8"
                    except Exception:
                        pass
                    return r.text or ""
            elif requests:
                r = requests.get(url, headers=headers, timeout=15, verify=False)
                if r.status_code == 200:
                    return r.text or ""
        except Exception:
            pass
        return ""

    # ==================== 分类 ====================

    def _load_categories(self):
        """加载分类列表（带缓存）"""
        if self._cat_cache is not None:
            return self._cat_cache

        cats = []
        try:
            data, _ = self._fetch_json("/categories", {"per_page": 100, "orderby": "count", "order": "desc"})
            if isinstance(data, list):
                for cat in data:
                    if cat.get("count", 0) == 0:
                        continue
                    cats.append({
                        "type_id": str(cat["id"]),
                        "type_name": cat["name"],
                        "slug": cat.get("slug", ""),
                        "count": cat.get("count", 0),
                    })
        except Exception as e:
            self._diag("load_categories err=%s" % e)
        if cats:
            self._cat_cache = cats
            return cats
        # 失败不缓存空结果（旧版单例缓存空分类导致一直为空），用静态分类兜底
        self._diag("load_categories fallback static")
        return list(self._STATIC_CATS)

    def homeContent(self, filter=False):
        classes = []
        filters = {}

        cats = self._load_categories()
        for cat in cats:
            classes.append({
                "type_id": cat["type_id"],
                "type_name": cat["type_name"],
            })

        # 最新更新放第一个
        classes.insert(0, {"type_id": "latest", "type_name": "最新更新"})

        return {"class": classes, "filters": filters}

    def homeVideoContent(self):
        """首页推荐 = 最新文章"""
        result = self._get_post_list({"per_page": 24, "orderby": "date", "order": "desc"})
        return {"list": result.get("list", [])}

    # ==================== 分类列表 ====================

    def categoryContent(self, tid, pg, filter=False, extend=None):
        page = max(1, self._page(pg))

        if tid == "latest":
            result = self._get_post_list({
                "per_page": 20,
                "page": page,
                "orderby": "date",
                "order": "desc",
            })
        else:
            result = self._get_post_list({
                "categories": tid,
                "per_page": 20,
                "page": page,
                "orderby": "date",
                "order": "desc",
            })

        return result

    def _get_post_list(self, params):
        """获取文章列表并转为VOD格式"""
        params["_embed"] = "1"
        data, meta = self._fetch_json("/posts", params)
        if not isinstance(data, list):
            # REST 失败走 HTML 兜底
            page = params.get("page") or 1
            cat = params.get("categories")
            if cat:
                url = "%s/%s%s" % (self.host, self._cat_slug(cat), ("/page/%s" % page) if page > 1 else "")
            else:
                url = self.host + ("/page/%s" % page if page > 1 else "/")
            items = self._html_list(url)
            return {"list": items, "page": page, "pagecount": page + (1 if len(items) >= 10 else 0), "total": len(items)}
        items = []
        for post in data:
            vod = self._post_to_vod(post)
            if vod:
                items.append(vod)
        total = meta.get("total") or len(items)
        pagecount = meta.get("total_pages") or 1
        return {"list": items, "page": params.get("page") or 1, "pagecount": pagecount, "total": total}

    def _cat_slug(self, cat_id):
        for c in self._load_categories():
            if str(c.get("type_id")) == str(cat_id):
                return c.get("slug") or ""
        return ""

    def _post_to_vod(self, post):
        try:
            post_id = str(post.get("id", ""))
            title = post.get("title", {}).get("rendered", "")
            title = re.sub(r"<[^>]+>", "", title).strip()
            cover = ""
            embeds = post.get("_embedded", {})
            featured = embeds.get("wp:featuredmedia", [])
            if featured and isinstance(featured[0], dict):
                cover = featured[0].get("source_url", "")
            return {"vod_id": post_id, "vod_name": title, "vod_pic": cover, "vod_remarks": ""}
        except Exception:
            return None

    # ==================== 详情 ====================

    def detailContent(self, ids):
        if not ids:
            return {"list": []}
        post_id = ids[0] if isinstance(ids, (list, tuple)) else str(ids)

        # 缓存查找
        if post_id in self._post_cache:
            return {"list": [self._post_cache[post_id]]}

        data, _ = self._fetch_json(f"/posts/{post_id}", {"_embed": "1"})
        if not isinstance(data, dict):
            html = self._fetch_text("%s/%s.html" % (self.host, post_id))
            if html:
                tm = re.search(r"<title>(.*?)</title>", html, re.I | re.S)
                title = re.sub(r"<[^>]+>", "", tm.group(1)).strip() if tm else str(post_id)
                title = re.split(r"[-_|]", title)[0].strip() or str(post_id)
                videos = self._extract_videos(html)
                if videos:
                    vod = {"vod_id": str(post_id), "vod_name": title, "vod_pic": "",
                           "vod_content": title, "vod_remarks": "",
                           "vod_play_from": "$$$".join(v[0] for v in videos),
                           "vod_play_url": "$$$".join("%s$%s" % (v[2] or title, v[1]) for v in videos)}
                    self._post_cache[post_id] = vod
                    return {"list": [vod]}
            return {"list": []}

        vod = self._post_to_vod_detail(data)
        if vod:
            self._post_cache[post_id] = vod
            return {"list": [vod]}

        return {"list": []}

    def _post_to_vod_detail(self, post):
        """WP post 转 VOD 详情"""
        try:
            post_id = str(post.get("id", ""))
            title = post.get("title", {}).get("rendered", "")
            title = re.sub(r"<[^>]+>", "", title).strip()

            content = post.get("content", {}).get("rendered", "")
            excerpt = post.get("excerpt", {}).get("rendered", "")
            excerpt = re.sub(r"<[^>]+>", "", excerpt).strip()

            # 封面
            cover = ""
            embeds = post.get("_embedded", {})
            featured = embeds.get("wp:featuredmedia", [])
            if featured and isinstance(featured[0], dict):
                cover = featured[0].get("source_url", "")

            # 分类名
            cat_names = []
            cats = post.get("categories", [])
            cat_cache = self._load_categories()
            for c in cat_cache:
                if int(c["type_id"]) in cats:
                    cat_names.append(c["type_name"])

            # 标签
            tag_names = []
            tags = post.get("tags", [])
            if tags:
                tag_data, _ = self._fetch_json("/tags", {"include": ",".join(str(t) for t in tags), "per_page": 50})
                if isinstance(tag_data, list):
                    tag_names = [t.get("name", "") for t in tag_data if t.get("name")]

            # 发布时间
            date_str = post.get("date", "")[:10] if post.get("date") else ""

            # 视频提取
            play_from_list = []
            play_url_list = []
            videos = self._extract_videos(content)
            if not videos:
                # ufov8 的 B站 iframe 由主题模板渲染，不在 REST content 中，回源详情页提取
                link = post.get("link") or f"{self.host}/{post_id}.html"
                html = self._fetch_text(link)
                if html:
                    videos = self._extract_videos(html)

            for idx, (source_name, video_url, video_title) in enumerate(videos):
                ep_title = video_title or title
                play_from_list.append(source_name)
                play_url_list.append(f"{ep_title}${video_url}")

            # 如果没有视频，也返回详情（图文）
            if not play_from_list:
                play_from_list.append("图文")
                play_url_list.append(f"{title}$")

            # 描述
            description = excerpt or title
            if len(description) < 50:
                # 从内容中提取纯文本
                text = re.sub(r"<[^>]+>", " ", content)
                text = re.sub(r"\s+", " ", text).strip()
                if len(text) > 200:
                    description = text[:300] + "..."

            vod = {
                "vod_id": post_id,
                "vod_name": title,
                "vod_pic": cover,
                "vod_director": "",
                "vod_actor": ",".join(tag_names) if tag_names else "",
                "vod_year": date_str,
                "vod_area": ",".join(cat_names) if cat_names else "",
                "vod_content": description,
                "vod_remarks": ",".join(cat_names) if cat_names else "",
                "vod_play_from": "$$$".join(play_from_list),
                "vod_play_url": "$$$".join(play_url_list),
                "vod_tag": ",".join(tag_names),
            }
            return vod
        except Exception:
            return None

    def _extract_videos(self, content):
        """从内容中提取视频链接"""
        videos = []
        if not content:
            return videos
        # B站 iframe
        bilibili_pattern = re.compile(
            r'<iframe[^>]+src=["\']([^"\']*bilibili[^"\']*)["\'][^>]*>',
            re.I,
        )
        for match in bilibili_pattern.finditer(content):
            src = match.group(1)
            if src.startswith("//"):
                src = "https:" + src
            videos.append(("Bilibili", src, ""))
        # 直链
        for m in re.finditer(r'https?://[^"\'\s]+\.(?:mp4|m3u8|mp3)[^"\'\s]*', content):
            u = m.group(0)
            videos.append(("直链", u, ""))
        return videos

    # ==================== 播放 ====================

    def playerContent(self, flag, id, vipFlags):
        safe = {"parse": 1, "playUrl": "", "url": "", "header": ""}
        try:
            play_url = str(id or "")
            if "bilibili" in play_url.lower():
                return self._parse_bilibili_video(play_url)
            if re.search(r"\.(?:mp4|m3u8|mp3)", play_url, re.I):
                return {"parse": 0, "playUrl": "", "url": play_url, "header": ""}
            return {"parse": 1, "playUrl": "", "url": play_url, "header": ""}
        except Exception:
            return safe

    def _parse_bilibili_video(self, iframe_url):
        """从B站嵌入页/API解析真实视频地址"""
        try:
            # 提取 bvid / aid
            bvid = ""
            aid = ""
            m = re.search(r'bvid=([^&]+)', iframe_url)
            if m:
                bvid = m.group(1)
            m = re.search(r'aid=(\d+)', iframe_url)
            if m:
                aid = m.group(1)
            if not bvid and not aid:
                return {"parse": 1, "playUrl": "", "url": iframe_url, "header": ""}
            # 获取 cid
            cid = self._get_bilibili_cid(bvid, aid)
            if not cid:
                return {"parse": 1, "playUrl": "", "url": iframe_url, "header": ""}
            # 调用 B站播放地址 API
            api_url = "https://api.bilibili.com/x/player/playurl"
            params = {"bvid": bvid, "cid": cid, "qn": 80, "fnval": 16}
            headers = {
                "User-Agent": UA,
                "Referer": "https://www.bilibili.com/",
                "Origin": "https://www.bilibili.com",
            }
            try:
                r = requests.get(api_url, params=params, headers=headers, timeout=10)
                if r.status_code == 200:
                    j = r.json()
                    if j.get("code") == 0:
                        durl = j.get("data", {}).get("durl", [])
                        if durl:
                            return {"parse": 0, "playUrl": "", "url": durl[0].get("url", ""), "header": headers}
            except Exception:
                pass
            return {"parse": 1, "playUrl": "", "url": iframe_url, "header": headers}
        except Exception:
            return {"parse": 1, "playUrl": "", "url": iframe_url, "header": ""}

    def _get_bilibili_cid(self, bvid="", aid=""):
        try:
            if bvid:
                url = f"https://api.bilibili.com/x/web-interface/view?bvid={bvid}"
            elif aid:
                url = f"https://api.bilibili.com/x/web-interface/view?aid={aid}"
            else:
                return ""
            r = requests.get(url, headers={"User-Agent": UA, "Referer": "https://www.bilibili.com/"}, timeout=8)
            if r.status_code == 200:
                j = r.json()
                if j.get("code") == 0:
                    pages = j.get("data", {}).get("pages", [])
                    if pages:
                        return str(pages[0].get("cid", ""))
        except Exception:
            pass
        return ""

    def searchContent(self, key, quick, pg="1"):
        page = max(1, self._page(pg))
        result = self._get_post_list({"search": key, "per_page": 20, "page": page})
        return result

    # ==================== 本地代理 ====================

    def localProxy(self, param):
        url = param.get("url") or param.get("pic") or ""
        if isinstance(url, list):
            url = url[0] if url else ""
        if not url:
            return [404, "text/plain", b""]
        try:
            if not url.startswith("http"):
                if not url.startswith("/"):
                    url = "/" + url
                url = self.host + url
            if self.session:
                r = self.session.get(url, headers={
                    "User-Agent": UA,
                    "Referer": self.host + "/",
                    "Accept": "image/avif,image/webp,image/apng,image/*,*/*;q=0.8",
                }, timeout=15)
                if r.status_code == 200 and r.content:
                    ct = r.headers.get("Content-Type", "image/jpeg")
                    return [200, ct, r.content]
        except Exception:
            pass
        return [404, "text/plain", b""]

    # ==================== 辅助方法 ====================

    @staticmethod
    def _page(pg):
        try:
            v = int(str(pg or "").strip())
            return v if v > 0 else 1
        except (ValueError, TypeError):
            return 1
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
    try:
        result=await _call(_get_singleton().categoryContent,tid,page,True,p.get("filters") or {}) or {}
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
                        eps.append({"name":n                        n,"playId":pid})
                    if eps: sources.append({"name":froms[i] if i<len(froms) and froms[i] else "Bilibili","episodes":eps})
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
    flag=str(p.get("flag") or p.get("source") or "Bilibili")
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
