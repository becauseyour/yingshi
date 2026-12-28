# -*- coding: utf-8 -*-
# @name 奇优影院
# @version 1.0.0
# @downloadURL https://raw.githubusercontent.com/becauseyour/yingshi/main/电影电视/奇优影院.py
# @description 奇优影院（OmniBox 适配版）：源自 FongMi v1.1.0，home/category/detail/search/play handler；不使用新版 SDK 已移除的方法
import re
import json
import gzip
import zlib
import urllib.parse
from urllib.parse import quote, urlsplit

from spider_runner import OmniBox, run

TIMEOUT_MS = 0X1F40
PAGE_SIZE = 24
RELATED_CAP = 20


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
        self.siteName = "奇优影院"
        self.siteUrl = ("https"+"://www.qyvod.com")
        self.brandName = "蝴蝶影视"
        self.brandActor = "🦋 TG群: @tvshare23"
        self.brandDirector = "🦋 蝴蝶影视"
        self.lineName = "🦋 蝴蝶专线"
        self.posterRatio = 0.67
        self._ua = ('Mozill'+'a/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36')
        self.options = {}
        self.meta_cache = {}
        self.fp_store = {}
        self.classTable = {
            "1": [
                ("", "全部"),
                ("动作", "动作片"),
                ("喜剧", "喜剧片"),
                ("爱情", "爱情片"),
                ("科幻", "科幻片"),
                ("恐怖", "恐怖片"),
                ("剧情", "剧情片"),
                ("战争", "战争片"),
                ("纪录", "纪录片"),
                ("动画", "动画片")
            ],
            "2": [
                ("", "全部"),
                ("国产", "国产剧"),
                ("香港", "香港剧"),
                ("台湾", "台湾剧"),
                ("日本", "日本剧"),
                ("韩国", "韩国剧"),
                ("欧美", "欧美剧"),
                ("海外", "海外剧"),
                ("短剧", "短剧")
            ],
            "3": [
                ("", "全部"),
                ("大陆", "大陆综艺"),
                ("港台", "港台综艺"),
                ("日韩", "日韩综艺"),
                ("欧美", "欧美综艺")
            ],
            "4": [
                ("", "全部"),
                ("国产", "国产动漫"),
                ("日韩", "日韩动漫"),
                ("欧美", "欧美动漫"),
                ("港台", "港台动漫"),
                ("海外", "海外动漫")
            ],
            "5": [
                ("", "全部")
            ]
        }
        self.areas = [
            "",
            "大陆",
            "香港",
            "台湾",
            "美国",
            "韩国",
            "日本",
            "泰国",
            "新加坡",
            "印度",
            "英国",
            "法国",
            "加拿大",
            "西班牙",
            "俄罗斯",
            "其它"
        ]
        self.defs = [
            ("1", "电影"),
            ("2", "连续剧"),
            ("3", "综艺"),
            ("4", "动漫"),
            ("5", "理论片"),
            ("map", "最新更新"),
            ("rank", "热播排行")
        ]
        self.cardPrimaryRe = re.compile(r'<a[^>]+class=["\'][^"\']*(?:vodlist_thumb|ranklist_img|ranklist_thumb)[^"\']*["\'][\s\S]*?</a>', re.I)
        self.cardFallbackRe = re.compile(r'<a[^>]+href=["\']/qyvod/\d+\.html["\'][\s\S]*?</a>', re.I)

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
        self.meta_cache = {}
        self.fp_store = {}
        return None

    def isVideoFormat(self, url):
        path = urlsplit(str(url or "")).path.lower()
        return path.endswith((".m3u8", ".mpd", ".mp4", ".mkv", ".flv", ".ts", ".mp3", ".m4a", ".aac"))

    def manualVideoCheck(self):
        return False

    def destroy(self):
        self.options = {}
        self.meta_cache = {}
        self.fp_store = {}
        return None

    def _headers(self, referer=""):
        return {
            ("User-Age"+"nt"): self._ua,
            "Referer": referer if referer else (self.siteUrl + "/"),
            "Accept": "*/*",
            ("A"+"ccept-Encoding"): ('g'+'zip, deflate')
        }

    def _decode_body(self, resp):
        raw = resp.get("content") or b""
        if isinstance(raw, str):
            raw = raw.encode("utf-8", "ignore")
        resp_headers = resp.get("headers") or {}
        enc = ""
        if isinstance(resp_headers, dict):
            enc = resp_headers.get(('C'+'ontent-Encoding')) or resp_headers.get(("con"+"tent-encoding")) or ""
            if isinstance(enc, list):
                enc = enc[0] if enc else ""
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
        try:
            return raw.decode("utf-8")
        except Exception:
            return raw.decode("utf-8", errors="ignore")

    async def _fetch(self, target_url, referer=""):
        if not target_url:
            return ""
        full = target_url if str(target_url).startswith("http") else self.siteUrl + "/" + str(target_url).lstrip("/")
        for attempt in range(2):
            try:
                resp = (await self.net.req(full, {"headers": self._headers(referer), "timeout": TIMEOUT_MS, "buffer": 3}))
            except Exception:
                if attempt == 0:
                    continue
                return ""
            if resp.get("error"):
                if attempt == 0:
                    continue
                return ""
            if not 200 <= resp.get("code", 0) < 300:
                if attempt == 0:
                    continue
                return ""
            text = self._decode_body(resp)
            if not text and attempt == 0:
                continue
            return text
        return ""

    async def _fetch_post_search(self, keyword):
        url = self.siteUrl + ('/se'+'arch.php')
        options = {
            "method": "POST",
            "postType": "form",
            "data": {('searchwo'+'rd'): keyword},
            "headers": self._headers(),
            "timeout": TIMEOUT_MS,
            "buffer": 3
        }
        for attempt in range(2):
            try:
                resp = (await self.net.req(url, options))
            except Exception:
                if attempt == 0:
                    continue
                return ""
            if resp.get("error"):
                if attempt == 0:
                    continue
                return ""
            if not 200 <= resp.get("code", 0) < 300:
                if attempt == 0:
                    continue
                return ""
            text = self._decode_body(resp)
            if not text and attempt == 0:
                continue
            return text
        return ""

    def _clean(self, raw):
        if not raw:
            return ""
        t = str(raw)
        t = re.sub(r"<[^>]+>", "", t)
        t = t.replace("&nbsp;", " ").replace("&amp;", "&").replace("&quot;", '"').replace("&#39;", "'").replace("&lt;", "<").replace("&gt;", ">")
        t = re.sub(r"[\r\n\t]+", " ", t)
        return re.sub(r"\s+", " ", t).strip()

    def _fix_pic(self, path):
        if not path:
            return ""
        p = str(path).strip()
        if p.startswith("//"):
            return "https:" + p
        if p.startswith("/"):
            return self.siteUrl + p
        return p

    def _parse_cards(self, html_text):
        text = str(html_text or "")
        blocks = self.cardPrimaryRe.findall(text)
        if not blocks:
            blocks = self.cardFallbackRe.findall(text)
        items = []
        seen = set()
        for blk in blocks:
            hm = re.search(r'href=["\'](/qyvod/\d+\.html)["\']', blk)
            if not hm:
                continue
            href = hm.group(1)
            if href in seen:
                continue
            seen.add(href)
            title = ""
            tm = re.search(r'title=["\']([^"\']+)["\']', blk)
            if tm:
                title = tm.group(1).strip()
            pic = ""
            pm = re.search(r'data-original=["\']([^"\']+)["\']', blk) or re.search(r'src=["\']([^"\']+)["\']', blk)
            if pm:
                pic = self._fix_pic(pm.group(1).strip())
            remark = ""
            rm = re.search(r'<span[^>]+class=["\'][^"\']*pic_text[^"\']*["\'][^>]*>([^<]+)</span>', blk)
            if rm:
                remark = rm.group(1).strip()
            if not title:
                pos = text.find(href)
                if pos >= 0:
                    sm = re.search(r'title=["\']([^"\']+)["\']', text[pos:pos + 200])
                    if sm:
                        title = sm.group(1).strip()
            if not title:
                continue
            items.append({
                "vod_id": href,
                "vod_name": title,
                "vod_pic": pic,
                ("vod_rem"+"arks"): format_remarks(self.brandName, remark),
                "style": {"type": "rect", "ratio": self.posterRatio}
            })
            self.meta_cache[href] = {"remark": remark}
        return items

    def _filter_rows(self, tid):
        rows = []
        cls = self.classTable.get(tid) or []
        if len(cls) > 1:
            rows.append({
                "key": "class",
                "name": "分类",
                "init": "",
                "value": [{"n": n, "v": v} for v, n in cls]
            })
        rows.append({
            "key": "area",
            "name": "地区",
            "init": "",
            "value": [{"n": (v if v else "全部"), "v": v} for v in self.areas]
        })
        years = [""] + [str(y) for y in range(2026, 2_012, -1)]
        rows.append({
            "key": "year",
            "name": "年份",
            "init": "",
            "value": [{"n": (v if v else "全部"), "v": v} for v in years]
        })
        rows.append({
            "key": "by",
            "name": "排序",
            "init": "time",
            "value": [
                {"n": "按最新", "v": "time"},
                {"n": "按最热", "v": "hits"},
                {"n": "按评分", "v": "score"}
            ]
        })
        return rows

    def _page_num(self, pg):
        try:
            page = int(pg)
        except Exception:
            page = 1
        if page < 1:
            page = 1
        return page

    def _empty(self, page):
        return {"list": [], "page": page, ("pageco"+"unt"): 1, "limit": PAGE_SIZE, "total": 0}

    def homeContent(self, filter):
        classes = [{"type_id": cid, ("type_nam"+"e"): name} for cid, name in self.defs]
        result = {"class": classes}
        if filter:
            result["filters"] = {cid: self._filter_rows(cid) for cid, _name in self.defs if cid not in ("map", "rank")}
        return result

    async def homeVideoContent(self):
        html_text = (await self._fetch(self.siteUrl + "/"))
        items = self._parse_cards(html_text) if html_text else []
        return {"list": items[:PAGE_SIZE]}

    async def categoryContent(self, tid, pg, filter, extend):
        page = self._page_num(pg)
        ext = extend if isinstance(extend, dict) else {}
        cls_val = str(ext.get("class") or "")
        area_val = str(ext.get("area") or "")
        year_val = str(ext.get("year") or "")
        by_val = str(ext.get("by") or "")
        cid = str(tid)
        if cid == "map":
            url = self.siteUrl + (('/qysh'+'ow/1--time---------.html') if page <= 1 else ('/q'+'yshow/1--time--------') + str(page) + "---.html")
        elif cid == "rank":
            url = self.siteUrl + (("/qys"+"how/1--hits---------.html") if page <= 1 else ('/'+'qyshow/1--hits--------') + str(page) + "---.html")
        else:
            has_sub = bool(cls_val or area_val or year_val or by_val or page > 1)
            if has_sub:
                url = self.siteUrl + "/qyshow/" + cid + "-" + quote(area_val, safe="") + "-" + by_val + "-" + quote(cls_val, safe="") + "-----" + str(page) + "---" + year_val + ".html"
            else:
                url = self.siteUrl + "/qylist/" + cid + ".html"
        html_text = (await self._fetch(url))
        items = self._parse_cards(html_text) if html_text else []
        cat_name = dict(self.defs).get(cid) or ""
        if cat_name:
            for it in items:
                entry = self.meta_cache.get(it["vod_id"]) or {}
                entry["catName"] = cat_name
                self.meta_cache[it["vod_id"]] = entry
        if not items:
            return self._empty(page)
        if page > 1:
            fp = items[0]["vod_id"] + "|" + items[-1]["vod_id"] + "|" + str(len(items))
            key = ("qiy"+"ou_fp_") + cid + "_" + cls_val + "_" + area_val + "_" + year_val + "_" + by_val
            store = self.fp_store.setdefault(key, {})
            prev = store.get("p" + str(page - 1))
            mine = store.get("p" + str(page))
            if prev and prev == fp and mine != fp:
                return self._empty(page)
            store["p" + str(page)] = fp
        return {"list": items, "page": page, ("pagec"+"ount"): page + 1, "limit": PAGE_SIZE, "total": 0}

    async def searchContent(self, key, quick, pg="1"):
        page = self._page_num(pg)
        keyword = str(key or "")
        if page > 1 or not keyword:
            return self._empty(page)
        html_text = (await self._fetch_post_search(keyword))
        items = self._parse_cards(html_text) if html_text else []
        if not items:
            return self._empty(page)
        return {"list": items, "page": page, ('pageco'+'unt'): 1, "limit": PAGE_SIZE, "total": 0}

    def _row_anchors(self, html_text, label):
        values = []
        lm = re.search(re.escape(label) + r"[：:]\s*</span>", html_text)
        if not lm:
            return values
        start = lm.end()
        seg = html_text[start:start + 4_000]
        cut = len(seg)
        for mark in ('<span class="split_line"', "</li>", '<li class="data"'):
            ix = seg.find(mark)
            if 0 <= ix < cut:
                cut = ix
        seg = seg[:cut]
        for am in re.finditer(r"<a[^>]*>([^<]+)</a>", seg, re.I):
            v = self._clean(am.group(1))
            if v:
                values.append(v)
        return values

    def _row_value(self, html_text, label):
        vals = self._row_anchors(html_text, label)
        return vals[0] if vals else ""

    def _synopsis(self, html_text):
        og = re.search(r'<meta[^>]+property=["\']og:description["\'][^>]+content=["\']([^"\']+)["\']', html_text)
        if og and og.group(1).strip():
            return self._clean(og.group(1))
        bm = re.search(r'<div[^>]+class=["\'][^"\']*content_desc[^"\']*["\'][^>]*>\s*<span>([\s\S]*?)</span>', html_text)
        if bm and bm.group(1).strip():
            return self._clean(bm.group(1))
        mm = re.search(r'<meta[^>]+name=["\']description["\'][^>]+content=["\']([^"\']+)["\']', html_text)
        if mm:
            raw = mm.group(1)
            marker = raw.find("剧情：")
            if marker < 0:
                marker = raw.find("剧情:")
            if marker >= 0:
                tail = self._clean(raw[marker + 3:])
                tail = re.sub(r"\.+$", "", tail)
                tail = re.sub(r"。+$", "。", tail)
                if tail:
                    return tail
        return ""

    def _banned(self, text):
        if "导演" in text:
            return True
        if "解析汇聚" in text:
            return True
        if re.search(r"共\s*\d+\s*(集|首|部|个|条|话|片段)", text):
            return True
        return False

    def _clean_desc(self, value):
        raw = re.sub(r"<br\s*/?>", "\n", str(value or ""), flags=re.I)
        kept = []
        for line in re.split(r"[\r\n]+", raw):
            text = self._clean(line)
            if text and not self._banned(text):
                kept.append(text)
        text = re.sub(r"\s+", " ", " ".join(kept)).strip()
        if text in ("暂无剧情简介", "暂无简介，敬请期待", "暂无简介"):
            return ""
        if self._banned(text):
            return ""
        return text

    def _summary_field(self, value):
        text = self._clean(value)
        text = text.replace("导演", "导·演")
        return re.sub(r"\s+", " ", text).strip()

    def _structured_body(self, parts):
        clean_parts = []
        for part in parts:
            text = self._summary_field(part)
            if text and not self._banned(text):
                clean_parts.append(text)
        while clean_parts:
            body = " · ".join(clean_parts)
            if not self._banned(body):
                return body
            clean_parts = clean_parts[:-1]
        return ""

    def _brand_block(self):
        rule = ""
        for _i in range(28):
            rule += "━"
        return [
            "🦋 蝴蝶影视交流群: @tvshare23",
            "当前主站: %s" % self.siteUrl,
            rule
        ]

    def _play_sources(self, html_text, detail_path):
        sources = []
        blocks = re.findall(r'<ul[^>]+class=["\'][^"\']*(?:playlist|content_playlist)[^"\']*["\'][^>]*>([\s\S]*?)</ul>', html_text, re.I)
        if not blocks:
            blocks = re.findall(r'<ul[^>]+class=["\'][^"\']*clearfix[^"\']*["\'][^>]*>([\s\S]*?)</ul>', html_text, re.I)
        for b, body in enumerate(blocks):
            episodes = []
            for em in re.finditer(r'<a[^>]+href=["\']([^"\']*(?:qyplay|\.html)[^"\']*)["\'][^>]*>([\s\S]*?)</a>', body, re.I):
                ep_href = em.group(1)
                ep_name = self._clean(em.group(2))
                if not ep_name:
                    nm = re.search(r"-(\d+)-(\d+)\.html", ep_href)
                    ep_name = ("第" + nm.group(2) + "集") if nm else "正片"
                if ("javascr"+"ipt") in ep_href or ep_href.startswith("#"):
                    continue
                if "qyplay" not in ep_href:
                    continue
                clean_name = ep_name.replace("$", "").replace("#", "").strip() or "正片"
                episodes.append(clean_name + "$" + json.dumps({"play": ep_href}, ensure_ascii=False))
            if episodes:
                sources.append(("播放线路 " + str(b + 1), episodes))
        if not sources:
            seen_qp = set()
            eps = []
            for qm in re.finditer(r'href=["\'](/qyplay/[^"\']+)["\']', html_text, re.I):
                qp = qm.group(1)
                if qp in seen_qp:
                    continue
                seen_qp.add(qp)
                eps.append("第" + str(len(eps) + 1) + "集$" + json.dumps({"play": qp}, ensure_ascii=False))
            if eps:
                sources.append(("默认线路", eps))
        if not sources:
            sources.append(("奇优播放", ["正片$" + json.dumps({"play": detail_path}, ensure_ascii=False)]))
        return sources

    def _related(self, html_text):
        idx = html_text.find("相关推荐")
        if idx < 0:
            idx = html_text.find("猜你喜欢")
        if idx < 0:
            return []
        seg = html_text[idx:idx + 30000]
        ulm = re.search(r"<ul[^>]*>([\s\S]*?)</ul>", seg, re.I)
        scope = ulm.group(0) if ulm else seg
        return self._parse_cards(scope)

    def _first_play_path(self, html_text):
        for _name, eps in self._play_sources(html_text, ""):
            for ep in eps:
                try:
                    val = json.loads(ep.split("$", 1)[1])
                except Exception:
                    continue
                play = str(val.get("play") or "")
                if "qyplay" in play:
                    return play
        return ""

    async def _detail(self, video_id):
        path = str(video_id or "").strip()
        if not path:
            raise ValueError(('e'+'mpty video id'))
        page_url = path if path.startswith("http") else self.siteUrl + "/" + path.lstrip("/")
        html_text = (await self._fetch(page_url))
        if not html_text:
            raise RuntimeError("详情请求失败")
        title = ""
        h1 = re.search(r"<h1[^>]*>([^<]+)</h1>", html_text, re.I)
        if h1:
            title = self._clean(h1.group(1))
        if not title:
            tm = re.search(r"<title>《?(.*?)》?-", html_text, re.I)
            if tm:
                title = tm.group(1).strip()
        pic = ""
        ogp = re.search(r'<meta[^>]+property=["\']og:image["\'][^>]+content=["\']([^"\']+)["\']', html_text)
        if ogp:
            pic = ogp.group(1).strip()
        if not pic:
            dm = re.search(r'data-original=["\']([^"\']+)["\']', html_text) or re.search(r'src=["\']([^"\']+)["\']', html_text)
            if dm:
                pic = dm.group(1).strip()
        pic = self._fix_pic(pic)
        area = ""
        oga = re.search(r'<meta[^>]+property=["\']og:video:area["\'][^>]+content=["\']([^"\']+)["\']', html_text)
        if oga:
            area = oga.group(1).strip()
        if not area:
            area = self._row_value(html_text, "地区")
        year = ""
        ym = re.search(r"年份[：:]\s*</span>\s*(\d{4})", html_text)
        if not ym:
            ym = re.search(r"年份[：:]\s*</span>[\s\S]{0,160}?(\d{4})", html_text)
        if not ym:
            ym = re.search(r"(\d{4})", html_text)
        if ym:
            year = ym.group(1).strip()
        genres = self._row_anchors(html_text, "类型")
        cached = self.meta_cache.get(path) or {}
        status = ""
        sm = re.search(r"状态[：:]\s*</span>\s*<span[^>]*>([^<]+)</span>", html_text)
        if sm and sm.group(1).strip():
            status = format_remarks(self.brandName, sm.group(1))
        elif cached.get("remark"):
            status = format_remarks(self.brandName, cached["remark"])
        else:
            status = self.brandName
        desc = self._clean_desc(self._synopsis(html_text))
        sources = self._play_sources(html_text, path)
        related = self._related(html_text)
        related_titles = [r["vod_name"] for r in related]
        froms = []
        play_urls = []
        for idx, (_name, eps) in enumerate(sources):
            if idx == 0:
                froms.append(self.lineName)
            else:
                froms.append("线路%s" % (idx + 1))
            play_urls.append("#".join(eps))
        if related:
            rel_eps = []
            for rit in related[:RELATED_CAP]:
                clean = rit["vod_name"].replace("$", "").replace("#", "").strip()
                if clean:
                    rel_eps.append(clean + "$" + json.dumps({"related": rit["vod_id"]}, ensure_ascii=False))
            if rel_eps:
                froms.append("相关推荐")
                play_urls.append("#".join(rel_eps))
        content_lines = self._brand_block()
        if desc:
            content_lines.append(desc)
        else:
            parts = ["标题：%s" % title]
            cls_line = "、".join(genres) if genres else (cached.get("catName") or area)
            if cls_line:
                parts.append("分类：%s" % cls_line)
            parts.append("片源：%s" % self.siteName)
            idm = re.search(r"/qyvod/(\d+)\.html", path)
            if idm:
                parts.append("编号：%s" % idm.group(1))
            if related_titles:
                clean_names = []
                for rname in related_titles:
                    cname = self._summary_field(rname)
                    if cname and not self._banned(cname):
                        clean_names.append(cname)
                if clean_names:
                    parts.append("相关推荐：%s" % "、".join(clean_names[:6]))
            body = self._structured_body(parts)
            if body:
                content_lines.append(body)
        vod = {
            "vod_id": path,
            "vod_name": title,
            "vod_pic": pic,
            "vod_bg": pic,
            ('v'+'od_background'): pic,
            ("vod"+"_banner"): pic,
            ('vod'+'_remarks'): status,
            "vod_year": year,
            ('vod_clas'+'s'): "、".join(genres),
            ("vod_act"+"or"): self.brandActor,
            ('vod_'+'director'): self.brandDirector,
            ("vod_co"+"ntent"): "\n".join(content_lines),
            ("vod_play"+"_from"): "$$$".join(froms),
            ('vod_p'+'lay_url'): "$$$".join(play_urls),
            "style": {"type": "rect", "ratio": self.posterRatio}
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

    def _resolve_url(self, raw, base):
        u = str(raw or "").strip()
        if not u:
            return ""
        if u.startswith("http://") or u.startswith("https://"):
            return u
        if u.startswith("//"):
            return "https:" + u
        om = re.match(r"^https?://[^/]+", str(base))
        origin = om.group(0) if om else ""
        if u.startswith("/"):
            return origin + u
        base_path = str(base)
        cut = base_path.rfind("/")
        if cut > 0:
            return base_path[:cut + 1] + u
        return origin + "/" + u

    def _direct_result(self, url, headers):
        path = urlsplit(str(url or "")).path.lower()
        if path.endswith((".m3u8", ".mp4", ".flv", ".ts", ".mkv", ".mpd")):
            return {"parse": 0, "url": url, "header": headers}
        if str(url).startswith("http") and not path.endswith(".html"):
            return {"parse": 0, "url": url, "header": headers, "format": "hls"}
        return None

    async def playerContent(self, flag, id, vipFlags):
        if not isinstance(vipFlags, list):
            vipFlags = []
        play_path = ""
        related_path = ""
        try:
            data = json.loads(id)
            if isinstance(data, dict):
                play_path = str(data.get("play") or "").strip()
                related_path = str(data.get("related") or "").strip()
        except Exception:
            pass
        if not play_path and not related_path:
            play_path = str(id or "").strip()
        site_headers = {
            ('Us'+'er-Agent'): self._ua,
            "Referer": self.siteUrl + "/",
            "Origin": self.siteUrl
        }
        if related_path:
            rel_url = related_path if related_path.startswith("http") else self.siteUrl + "/" + related_path.lstrip("/")
            rel_html = (await self._fetch(rel_url))
            play_path = self._first_play_path(rel_html) if rel_html else ""
            if not play_path:
                return {"parse": 1, "playUrl": "", "url": rel_url, "header": site_headers}
        if not play_path:
            return {"parse": 1, "playUrl": "", "url": self.siteUrl + "/", "header": site_headers}
        full_url = play_path if play_path.startswith("http") else self.siteUrl + "/" + play_path.lstrip("/")
        om = re.match(r"^https?://[^/]+", full_url)
        origin = om.group(0) if om else self.siteUrl
        headers = {
            ("User"+"-Agent"): self._ua,
            "Referer": full_url,
            "Origin": origin
        }
        html_text = (await self._fetch(full_url))
        if html_text:
            jm = re.search(r"var\s+player_aaaa\s*=\s*(\{[\s\S]*?\});?", html_text) or re.search(r"player_data\s*=\s*(\{[\s\S]*?\});?", html_text)
            if jm:
                try:
                    pobj = json.loads(jm.group(1))
                    real = str(pobj.get("url") or "")
                    if real:
                        direct = self._direct_result(real.replace("\\/", "/"), headers)
                        if direct is not None:
                            return direct
                except Exception:
                    pass
            m3 = re.search(r"https?://[^\s\"'<>]+\.m3u8[^\s\"'<>]*", html_text)
            if m3:
                direct = self._direct_result(m3.group(0), headers)
                if direct is not None:
                    return direct
            for im in re.finditer(r'<iframe[^>]+src=["\']([^"\']+)["\']', html_text, re.I):
                ifr_url = self._resolve_url(im.group(1), full_url)
                if not ifr_url:
                    continue
                ifr_html = (await self._fetch(ifr_url, referer=full_url))
                if ifr_html:
                    im3 = re.search(r"https?://[^\s\"'<>]+\.m3u8[^\s\"'<>]*", ifr_html)
                    if im3:
                        direct = self._direct_result(im3.group(0), headers)
                        if direct is not None:
                            return direct
        return {"parse": 1, "playUrl": "", "url": full_url, "header": headers}

    def action(self, action):
        return {"msg": "ok"}

    def liveContent(self, url=""):
        return ""

    def proxy(self, params):
        return [404, ('t'+'ext/plain; charset=utf-8'), ("Pro"+"xy not configured")]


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
