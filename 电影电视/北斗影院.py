# -*- coding: utf-8 -*-
# @name 北斗影院
# @version 1.1.0
# @downloadURL https://raw.githubusercontent.com/becauseyour/yingshi/main/电影电视/北斗影院.py
# @description 北斗影院（OmniBox 适配版）：源自 FongMi v1.1.0，home/category/detail/search/play handler；不使用新版 SDK 已移除的方法
import base64
import gzip
import html as html_lib
import json
import re
import zlib

from spider_runner import OmniBox, run

TIMEOUT_MS = 0X1F40
PAGE_SIZE = 24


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
    def __init__(self):
        self.net = _OmniNet()

    DOMAINS = [
        ("http:"+"//www.bdjmcc.com"),
        ('https:'+'//www.bdjmcc.com'),
        ("http://b"+"djmcc.com"),
        ("h"+"ttps://bdjmcc.com"),
    ]
    UA = ('M'+'ozilla/5.0 (Linux; Android 12; Pixel 6) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Mobile Safari/537.36')
    BLOCK_KEYWORDS = [
        '发布页',
        ('e'+'nter-link'),
        ("ent"+"er-maomi"),
        '点击进入',
        ('Jus'+'t a moment...'),
        ('Attentio'+'n Required'),
    ]
    NOISE_WORDS = [
        '上一页',
        '下一页',
        '尾页',
        '首页',
        '查看更多',
        '详情',
    ]
    CLASSES = [
        (
            ("A051pCM"+"47kBg2"),
            '连续剧',
            [
                (
                    '',
                    '全部',
                ),
                (
                    ('A0hL'+'bxS3mdi9Z'),
                    '国产剧',
                ),
                (
                    ("A3acP2"+"30qrYEa"),
                    '港台剧',
                ),
                (
                    ("A26Nql80"+"kYj9l"),
                    '欧美剧',
                ),
                (
                    ('A0lzO'+'Af2AnMYc'),
                    '韩国剧',
                ),
                (
                    ('A3'+'CGBFG0fQSp3'),
                    '日本剧',
                ),
                (
                    ("A1Or"+"j7n0sv4s5"),
                    '泰国剧',
                ),
                (
                    ('A'+'3yycoq1C7ZVU'),
                    '其他剧',
                ),
            ],
        ),
        (
            ("A1s"+"QHJp3ggh3P"),
            '电影',
            [
                (
                    '',
                    '全部',
                ),
                (
                    ("A2ZwO"+"UA4eaYwf"),
                    '喜剧',
                ),
                (
                    ('A0mXwM'+'h43XY4p'),
                    '动作',
                ),
                (
                    ("A3Meq3k0"+"Tezgj"),
                    '爱情',
                ),
                (
                    ("A"+"4SXB0s2ndOVj"),
                    '恐怖',
                ),
                (
                    ('A'+'2f8itP1la8Rv'),
                    '犯罪',
                ),
                (
                    ('A'+'1AuA9U0K1cOR'),
                    '剧情',
                ),
                (
                    ("A44"+"AxE519ugB7"),
                    '奇幻',
                ),
                (
                    ('A2G'+'mV6c1gqj6w'),
                    '战争',
                ),
                (
                    ('A0TO2z91'+'gaOAS'),
                    '悬疑',
                ),
                (
                    ("A4l8WCO"+"4HYvub"),
                    '动画',
                ),
                (
                    ('A1ZG'+'NwH3MCXg7'),
                    '科幻',
                ),
                (
                    ("A2Uk44"+"v27gayS"),
                    '其他片',
                ),
            ],
        ),
        (
            ("A2yIcGx0"+"3608i"),
            '动漫',
            [
                (
                    '',
                    '全部',
                ),
                (
                    ('A2BaA'+'hN0y27Zr'),
                    '国漫',
                ),
                (
                    ('A0'+'OBiZu0aFUwF'),
                    '日漫',
                ),
                (
                    ("A3HS"+"VeV2PEdwr"),
                    '其他动漫',
                ),
            ],
        ),
        (
            ('A'+'1U43X24bwf2t'),
            '综艺',
            [
                (
                    '',
                    '全部',
                ),
                (
                    ("A1j"+"f2kl0SLzeU"),
                    '国产综艺',
                ),
                (
                    ("A4gUj"+"zb24vEsg"),
                    '港澳综艺',
                ),
                (
                    ('A1nDwu'+'a2qYC8K'),
                    '日韩综艺',
                ),
                (
                    ("A2t6Hri3"+"9mDKQ"),
                    '其他综艺',
                ),
            ],
        ),
    ]
    CARD_RE = re.compile(r'<a[^>]+href=["\'](/v/[a-zA-Z0-9_-]+\.html)["\'][^>]*>([\s\S]*?)</a>', re.I)
    EP_RE = re.compile(r'<a\s+[^>]*href=["\'](/p/[^"\']+)["\'][^>]*>([\s\S]*?)</a>', re.I)

    def init(self, extend=""):
        self.custom = ""
        if isinstance(extend, dict):
            host = str(extend.get("host") or "").strip()
            if host.startswith("http"):
                self.custom = host.rstrip("/")
        elif isinstance(extend, str) and extend.strip().startswith("http"):
            self.custom = extend.strip().rstrip("/")
        self.domain = self.custom or self.DOMAINS[0]
        self.meta = {}
        return None

    def _valid(self, text):
        if not text or len(text) < 300:
            return False
        return not any(k in text for k in self.BLOCK_KEYWORDS)

    async def _get(self, url, referer=""):
        headers = {
            ("U"+"ser-Agent"): self.UA,
            "Referer": referer or (url.rsplit("/", 1)[0] + "/"),
            "Accept": "*/*",
            ('A'+'ccept-Language'): ('z'+'h-CN,zh;q=0.9,en-US;q=0.8,en;q=0.7'),
            ("Acc"+"ept-Encoding"): ('gzi'+'p, deflate'),
        }
        try:
            resp = (await self.net.req(url, {"headers": headers, "timeout": TIMEOUT_MS, "buffer": 3}))
        except Exception:
            return ""
        if resp.get("error"):
            return ""
        if resp.get("code", 0) != 200:
            return ""
        raw = resp.get("content") or b""
        if isinstance(raw, str):
            raw = raw.encode("utf-8", "ignore")
        resp_headers = resp.get("headers") or {}
        enc = ""
        if isinstance(resp_headers, dict):
            enc = resp_headers.get(('Content-'+'Encoding')) or resp_headers.get(("content"+"-encoding")) or ""
        if raw.startswith(b"\x1f\x8b") or enc == "gzip":
            try:
                raw = gzip.decompress(raw)
            except Exception:
                return ""
        elif enc == "deflate":
            try:
                raw = zlib.decompress(raw)
            except Exception:
                try:
                    raw = zlib.decompress(raw, -zlib.MAX_WBITS)
                except Exception:
                    return ""
        return raw.decode("utf-8", "replace") if raw else ""

    async def _fetch_safe(self, path):
        if path.startswith("http://") or path.startswith("https://"):
            return (await self._get(path)), path
        candidates = [self.domain] + [d for d in self.DOMAINS if d != self.domain]
        if self.custom:
            candidates = [self.custom]
        for domain in candidates:
            url = domain + (path if path.startswith("/") else "/" + path)
            text = (await self._get(url, domain + "/"))
            if text and self._valid(text):
                self.domain = domain
                return text, url
            if text and domain == candidates[-1]:
                return text, url
        return "", ""

    def _strip(self, s):
        if not s:
            return ""
        t = re.sub(r"<[^>]+>", "", str(s))
        t = html_lib.unescape(t)
        return re.sub(r"\s+", " ", t).strip()

    def _fix_url(self, u):
        if not u:
            return ""
        t = str(u).strip()
        if t.startswith("//"):
            return "https:" + t
        if t.startswith("http://") or t.startswith("https://"):
            return t
        if t.startswith("/"):
            return self.domain + t
        return self.domain + "/" + t

    def _parse_cards(self, html_text):
        items = []
        if not html_text:
            return items
        seen = set()
        for m in self.CARD_RE.finditer(html_text):
            href, block = m.group(1), m.group(0)
            if href in seen:
                continue
            tm = re.search(r'title=["\']([^"\']+)["\']', block, re.I)
            title = self._strip(tm.group(1)) if tm else self._strip(block)
            if not title or len(title) <= 1 or any(w in title for w in self.NOISE_WORDS):
                continue
            seen.add(href)
            pic = ""
            pm = re.search(r'data-original=["\']([^"\']+)["\']', block, re.I)
            if pm:
                pic = pm.group(1).strip()
            if not pic:
                sm = re.search(r'src=["\']([^"\']+)["\']', block, re.I)
                if sm and not sm.group(1).strip().startswith(('data'+':image')):
                    pic = sm.group(1).strip()
            pic = self._fix_url(pic)
            remark = ""
            rm = (re.search(r'<span[^>]*class=["\'][^"\']*dfgdfgf[^"\']*["\'][^>]*>([\s\S]*?)</span>', block, re.I) or
                  re.search(r'<span[^>]*class=["\'][^"\']*(?:remarks|note|state|text-right)[^"\']*["\'][^>]*>([\s\S]*?)</span>', block, re.I))
            if rm:
                remark = self._strip(rm.group(1))
            self.meta[href] = {"title": title, "pic": pic}
            items.append({
                "vod_id": href,
                "vod_name": title,
                "vod_pic": pic,
                ("vod_re"+"marks"): format_remarks("蝴蝶影视", remark),
                "style": {"type": "rect", "ratio": 0.67},
            })
        return items

    def homeContent(self, filter=False):
        classes = [{"type_id": cid, ("type_nam"+"e"): name} for cid, name, _ in self.CLASSES]
        result = {"class": classes}
        if filter:
            filters = {}
            for cid, name, opts in self.CLASSES:
                filters[cid] = [{"key": "sub_tid", "name": "类型", "init": "", "value": [{"n": n, "v": v} for v, n in opts]}]
            result["filters"] = filters
        return result

    async def homeVideoContent(self):
        text, _url = (await self._fetch_safe("/"))
        return {"list": self._parse_cards(text)[:18]}

    async def categoryContent(self, tid, pg, filter, extend):
        try:
            page = int(pg)
        except Exception:
            page = 1
        if page < 1:
            page = 1
        ext = extend if isinstance(extend, dict) else {}
        clean_tid = str(tid or ('A051p'+'CM47kBg2')).strip("/")
        actual = str(ext.get("sub_tid") or "") or clean_tid
        text, _url = (await self._fetch_safe("/list/" + actual + "/" + str(page) + ".html"))
        items = self._parse_cards(text)
        if not items:
            return {"list": [], "page": page, ('pa'+'gecount'): 1, "limit": PAGE_SIZE, "total": 0}
        return {"list": items, "page": page, ("page"+"count"): page + 1, "limit": PAGE_SIZE, "total": 0}

    async def searchContent(self, key, quick, pg="1"):
        try:
            page = int(pg)
        except Exception:
            page = 1
        keyword = str(key or "").strip()
        if not keyword:
            return {"list": [], "page": page, "pagecount": 1, "limit": PAGE_SIZE, "total": 0}
        # 官网 JS: base64url(utf8(keyword)) 跳 /search/<token>/<page>.html
        token = (
            base64.b64encode(keyword.encode("utf-8"))
            .decode()
            .replace("+", "-")
            .replace("/", "_")
            .replace("=", "")
        )
        text, _url = await self._fetch_safe("/search/" + token + "/" + str(page) + ".html")
        items = self._parse_cards(text)
        if not items and page == 1:
            # 站点 WAF 对 /search/ 路径返回 403 时，扫首页+各分类第一页本地过滤兜底
            seen = set()
            paths = ["/"] + ["/list/" + cid + "/1.html" for cid, _name, _opts in self.CLASSES]
            for path in paths:
                t, _u = await self._fetch_safe(path)
                for card in self._parse_cards(t):
                    if keyword in card.get("vod_name", "") and card["vod_id"] not in seen:
                        seen.add(card["vod_id"])
                        items.append(card)
        if not items:
            return {"list": [], "page": page, "pagecount": 1, "limit": PAGE_SIZE, "total": 0}
        return {"list": items, "page": page, "pagecount": page + 1, "limit": PAGE_SIZE, "total": len(items)}

    async def _detail(self, video_id):
        raw_id = str(video_id or "").strip()
        if not raw_id:
            raise ValueError(('empty '+'video id'))
        detail_path = raw_id
        if raw_id.startswith("v_"):
            try:
                b64 = raw_id[2:]
                pad = len(b64) % 4
                if pad:
                    b64 += "=" * (4 - pad)
                detail_path = base64.b64decode(b64).decode("utf-8", "replace")
            except Exception:
                detail_path = raw_id
        text, _url = (await self._fetch_safe(detail_path))
        if not text:
            raise RuntimeError("详情请求失败")
        title = "未知片名"
        h1 = re.search(r"<h1[^>]*>([\s\S]*?)</h1>", text, re.I)
        if h1:
            title = self._strip(h1.group(1))
        desc = ""
        dm = re.search(r'<div[^>]*class=["\'][^"\']*(?:desc|content|detail-content|plot|intro)[^"\']*["\'][^>]*>([\s\S]*?)</div>', text, re.I)
        if dm:
            desc = self._strip(dm.group(1))
        episodes = []
        seen = set()
        for m in self.EP_RE.finditer(text):
            p_href, p_text = m.group(1), m.group(2)
            if p_href in seen:
                continue
            seen.add(p_href)
            ep_name = self._strip(p_text).replace("$", "").replace("#", "").strip() or "播放"
            val = json.dumps({"pHref": p_href}, ensure_ascii=False)
            episodes.append(ep_name + "$" + val)
        cached = self.meta.get(detail_path) or {}
        if title == "未知片名" and cached.get("title"):
            title = cached["title"]
        if not episodes:
            raise ValueError("该视频暂无可播放线路")
        related = []
        for marker in ("猜你喜欢", "相关推荐", "热门推荐", "相关视频"):
            mi = text.find(marker)
            if mi == -1:
                continue
            for card in self._parse_cards(text[mi:]):
                if card["vod_id"] != detail_path and card["vod_id"] not in [r["vod_id"] for r in related]:
                    related.append(card)
            if related:
                break
        related_names = [r["vod_name"] for r in related]
        pic = cached.get("pic") or ""
        if not pic:
            pm = re.search(r'data-original=["\']([^"\']+)["\']', text, re.I) or re.search(r'<img[^>]+src=["\']([^"\']+)["\']', text, re.I)
            if pm and not pm.group(1).strip().startswith(("data:ima"+"ge")):
                pic = self._fix_url(pm.group(1).strip())
        play_froms = ["🦋 北斗专线"]
        play_urls = ["#".join(episodes)]
        if related:
            rel_eps = []
            for rit in related:
                clean = rit["vod_name"].replace("$", "").replace("#", "").strip()
                if clean:
                    rel_eps.append(clean + "$" + json.dumps({"related": rit["vod_id"]}, ensure_ascii=False))
            if rel_eps:
                play_froms.append("相关推荐")
                play_urls.append("#".join(rel_eps))
        vod = {
            "vod_id": raw_id,
            "vod_name": title,
            "vod_pic": pic,
            "vod_bg": pic,
            ("v"+"od_background"): pic,
            ('v'+'od_banner'): pic,
            ('v'+'od_remarks'): format_remarks("蝴蝶影视", ("全" + str(len(episodes)) + "集") if episodes else ""),
            ("vod"+"_actor"): "🦋 TG群: @tvshare23",
            ('vod'+'_director'): "🦋 蝴蝶影视",
            ('vod_cont'+'ent'): self._build_content(desc, title, "影视", "🦋 北斗专线", detail_path, related_names),
            ("vod_cla"+"ss"): "影视",
            "style": {"type": "rect", "ratio": 0.67},
            ('vod_'+'play_from'): "$$$".join(play_froms),
            ("vod_pl"+"ay_url"): "$$$".join(play_urls),
        }
        return {"list": [vod]}

    async def detailContent(self, ids):
        return (await self._detail_result(ids))

    async def playerContent(self, flag, id, vipFlags):
        if not isinstance(vipFlags, list):
            vipFlags = []
        target = ""
        related_id = ""
        try:
            data = json.loads(id)
            if isinstance(data, dict):
                target = str(data.get("pHref") or "").strip()
                related_id = str(data.get("related") or "").strip()
        except Exception:
            pass
        if related_id:
            rel_text, _u = (await self._fetch_safe(related_id))
            em = self.EP_RE.search(rel_text or "")
            if em:
                target = em.group(1)
            else:
                return {"parse": 1, "playUrl": "", "url": self._fix_url(related_id), "header": {("User-Age"+"nt"): self.UA, "Accept": "*/*"}}
        if not target:
            target = str(id or "").strip()
        headers = {('User-'+'Agent'): self.UA, "Accept": "*/*"}
        final = ""
        if target.startswith("/p/"):
            sub, _url = (await self._fetch_safe(target))
            vm = re.search(r"player\.html\?v=([a-zA-Z0-9_-]+)", sub, re.I) or re.search(r"[?&]v=([a-zA-Z0-9_-]+)", sub, re.I)
            if vm:
                v = vm.group(1)
                proxy_url = ('ht'+'tps://ttss.langfeng888.com/proxy/') + v
                pheaders = {
                    ("User"+"-Agent"): self.UA,
                    "Referer": ('h'+'ttps://ttss.langfeng888.com/d5xc/player.html?v=') + v,
                    "Accept": ("app"+"lication/json, text/plain, */*"),
                }
                try:
                    resp = (await self.net.req(proxy_url, {"headers": pheaders, "timeout": TIMEOUT_MS, "buffer": 3}))
                    if resp.get("error") or not 200 <= resp.get("code", 0) < 300:
                        raise RuntimeError(("proxy"+" http"))
                    raw = resp.get("content") or b""
                    if isinstance(raw, str):
                        raw = raw.encode("utf-8", "ignore")
                    data = json.loads(raw.decode("utf-8", "replace"))
                    if isinstance(data, dict):
                        final = data.get("url") or (data.get("data") or {}).get("url") or data.get("play_url") or ""
                except Exception:
                    final = ""
        if not final:
            final = target if target.startswith("http") else (self.domain + target)
        play_url = str(final)
        result = {"parse": 0, "playUrl": "", "url": play_url, "header": headers}
        lower = play_url.lower()
        if ".m3u8" not in lower and ".mp4" not in lower:
            result["format"] = "hls"
        return result


    def _brand_block(self):
        rule = ""
        for _ in range(28):
            rule += "━"
        return [
            "🦋 蝴蝶影视交流群: @tvshare23",
            "当前主站: %s" % self.domain,
            rule
        ]

    def _summary_field(self, value):
        text = re.sub(r"\s+", " ", str(value or "")).strip()
        return text.replace("导演", "导·演")

    def _summary_banned(self, text):
        t = str(text or "")
        if "导演" in t:
            return True
        if "已为您解析汇聚" in t:
            return True
        if re.search(r"共\s*\d+\s*(集|部|首|个)", t):
            return True
        if re.search(r"已解析\s*\d+", t):
            return True
        if re.search(r"汇聚\s*\d+\s*个", t):
            return True
        return False

    def _build_content(self, desc, title, cat_name, source_name, vid, related_names):
        lines = self._brand_block()
        body = ""
        if desc:
            kept = []
            for raw_line in str(desc).splitlines():
                clean = re.sub(r"\s+", " ", str(raw_line or "")).strip()
                if clean and not self._summary_banned(clean):
                    kept.append(clean)
            body = self._summary_field(" ".join(kept))
            if self._summary_banned(body):
                body = ""
        if not body:
            parts = []
            title_f = self._summary_field(title)
            if title_f:
                parts.append("标题：" + title_f)
            cat_f = self._summary_field(cat_name)
            if cat_f:
                parts.append("分类：" + cat_f)
            src_f = self._summary_field(source_name)
            if src_f:
                parts.append("片源：" + src_f)
            vid_f = self._summary_field(vid)
            if vid_f:
                parts.append("编号：" + vid_f)
            names = []
            for rn in (related_names or [])[:6]:
                nf = self._summary_field(rn)
                if nf:
                    names.append(nf)
            if names:
                parts.append("相关推荐：" + "、".join(names))
            while parts and self._summary_banned(" · ".join(parts)):
                parts.pop()
            body = " · ".join(parts)
        if body:
            lines.append(body)
        return "\n".join(lines)

    async def _detail_result(self, ids):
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

    def isVideoFormat(self, url):
        return False

    def manualVideoCheck(self):
        return False

    def destroy(self):
        return None

    def proxy(self, params):
        return [404, ('text/p'+'lain; charset=utf-8'), ("Proxy no"+"t configured")]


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
