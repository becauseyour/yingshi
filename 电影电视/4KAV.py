# -*- coding: utf-8 -*-
# @name 4KAV
# @version 1.0.0
# @downloadURL https://raw.githubusercontent.com/becauseyour/yingshi/main/电影电视/4KAV.py
# @description 4KAV（OmniBox 适配版）：源自 FongMi v1.0.2，home/category/detail/search/play handler；不使用新版 SDK 已移除的方法
import json
import re
import urllib.parse
from urllib.parse import quote
from urllib.parse import unquote

# --- lxml etree 最小垫片（OmniBox 服务端无 lxml）---
# 覆盖本批源实际用法：etree.HTML(text) -> root；root.iter([tag])、el.get(k[,d])、
# el.tag / el.text / el.tail / el.attrib、el.itertext()、root.xpath("//script")（仅 //tag 形式）
try:
    from lxml import etree
except Exception:
    from html.parser import HTMLParser as _HTMLParser

    _VOID_TAGS = {
        "area", "base", "br", "col", "embed", "hr", "img", "input",
        "link", "meta", "param", "source", "track", "wbr",
    }

    class _El:
        __slots__ = ("tag", "attrib", "text", "tail", "_children")

        def __init__(self, tag, attrib=None):
            self.tag = tag
            self.attrib = dict(attrib or {})
            self.text = None
            self.tail = None
            self._children = []

        def get(self, key, default=None):
            return self.attrib.get(key, default)

        def iter(self, tag=None):
            if tag is None or self.tag == tag:
                yield self
            for child in self._children:
                yield from child.iter(tag)

        def itertext(self):
            if self.text:
                yield self.text
            for child in self._children:
                yield from child.itertext()
                if child.tail:
                    yield child.tail

        def xpath(self, expr):
            expr = str(expr or "").strip()
            if expr.startswith("//"):
                tag = expr[2:].split("[")[0].strip().lower()
                if tag and tag != "*":
                    return [el for el in self.iter(tag) if el is not self]
                return [el for el in self.iter() if el is not self]
            return []

    class _TreeBuilder(_HTMLParser):
        def __init__(self):
            super().__init__(convert_charrefs=True)
            self.root = _El("html")
            self._stack = [self.root]

        def _add(self, tag, attrs):
            el = _El(tag, {k: (v if v is not None else "") for k, v in attrs})
            self._stack[-1]._children.append(el)
            return el

        def handle_starttag(self, tag, attrs):
            if tag == "html" and len(self._stack) == 1 and not self.root._children:
                self.root.attrib.update(
                    {k: (v if v is not None else "") for k, v in attrs})
                return
            el = self._add(tag, attrs)
            if tag not in _VOID_TAGS:
                self._stack.append(el)

        def handle_startendtag(self, tag, attrs):
            self._add(tag, attrs)

        def handle_endtag(self, tag):
            for i in range(len(self._stack) - 1, 0, -1):
                if self._stack[i].tag == tag:
                    del self._stack[i:]
                    return

        def handle_data(self, data):
            if not data:
                return
            cur = self._stack[-1]
            if cur._children:
                last = cur._children[-1]
                last.tail = (last.tail or "") + data
            else:
                cur.text = (cur.text or "") + data

    class _EtreeShim:
        @staticmethod
        def HTML(text):
            if not text:
                return None
            parser = _TreeBuilder()
            try:
                parser.feed(str(text))
                parser.close()
            except Exception:
                pass
            return parser.root

    etree = _EtreeShim()
# --- etree 垫片结束 ---

from spider_runner import OmniBox, run


def format_remarks(brand, info=""):
    text = str(info or "").strip()
    if not text:
        return str(brand or "")
    return "%s · %s" % (brand, text)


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
    def __init__(self):
        self.net = _OmniNet()
        self.site_url = ("http"+"s://4k-av.com")
        self._ua = (
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
            "AppleWebKit/537.36 (KHTML, like Gecko) "
            "Chrome/124.0.0.0 Safari/537.36"
        )
        self.header = {
            ('Us'+'er-Agent'): self._ua,
            "Accept": (
                "text/html,application/xhtml+xml,application/xml;"
                "q=0.9,image/avif,image/webp,*/*;q=0.8"
            ),
            ('Accept-L'+'anguage'): ("zh-CN,z"+"h;q=0.9,en;q=0.8"),
            ('C'+'onnection'): ('k'+'eep-alive'),
        }
        self.options = {}

    def init(self, extend=""):
        if isinstance(extend, dict):
            self.options = extend
        elif extend:
            try:
                self.options = json.loads(extend)
            except Exception:
                self.options = {}
        if isinstance(self.options, dict) and self.options.get("siteUrl"):
            self.site_url = str(self.options["siteUrl"]).rstrip("/")
        return None

    def isVideoFormat(self, url):
        low = (url or "").lower()
        return any(k in low for k in (".m3u8", ".mp4", ".flv", ".mkv", ".ts"))

    def manualVideoCheck(self):
        return False

    def isSearchable(self):
        return True

    def action(self, action):
        return {"msg": "ok"}

    def destroy(self):
        self.options = {}
        return None

    def liveContent(self, url=""):
        return ""

    def proxy(self, params):
        return [404, ('tex'+'t/plain'), b""]

    async def _diag(self, msg):
        try:
            await OmniBox.log("error", "[4kav] " + msg)
        except Exception:
            pass

    def _headers(self, referer=""):
        headers = dict(self.header)
        headers["Referer"] = referer if referer else (self.site_url + "/")
        return headers

    async def _get_html(self, url, referer=""):
        target = url
        if target.startswith("//"):
            target = "https:" + target
        elif target.startswith("/"):
            target = self.site_url + target
        response = (await self.net.req(target, {
            "headers": self._headers(referer),
            "timeout": 0X1F40,
        }))
        if response.get("error"):
            await self._diag("fetch error url=%s err=%s" % (target, response["error"]))
            raise RuntimeError(str(response["error"]))
        code = int(response.get("code") or 0)
        content = response.get("content") or ""
        if not 200 <= code < 300:
            await self._diag(
                "fetch http url=%s code=%s len=%d" % (target, code, len(content))
            )
            error = RuntimeError("HTTP %s" % code)
            error.code = code
            raise error
        if not content:
            await self._diag("fetch empty url=%s code=%s len=0" % (target, code))
        return content

    def _root(self, html_text):
        root = etree.HTML(html_text or "")
        if root is None:
            raise RuntimeError(('emp'+'ty html'))
        return root

    def _clean(self, text):
        value = str(text or "")
        value = re.sub(r"\s+", " ", value)
        return value.strip()

    def _page_of(self, pg):
        try:
            page = int(pg)
        except Exception:
            page = 1
        return page if page >= 1 else 1

    def _abs(self, url):
        value = str(url or "").strip()
        if value.startswith("//"):
            return "https:" + value
        if value.startswith("/"):
            return self.site_url + value
        return value

    def _image_of(self, anchor, href):
        for attr in ("data-src", ('data-ori'+'ginal'), ("data-la"+"zy"), "src"):
            for img in anchor.iter("img"):
                value = str(img.get(attr) or "").strip()
                if value and not value.startswith(('data'+':image')):
                    return self._abs(value)
        style = str(anchor.get("style") or "")
        match = re.search(r"url\(['\"]?([^'\")]+)", style)
        if match:
            return self._abs(match.group(1).strip())
        if href.startswith(("/tv/", "/movie/")):
            return ("%s%s/p"+"oster_nail.jpg") % (self.site_url, href.rstrip("/"))
        return ""

    def _cards(self, root, from_recomm, remarks):
        cards = {}
        ordered = []
        has_recomm = False
        for element in root.iter():
            if element.get("id") == "recomm":
                has_recomm = True
                break
        seen_recomm = not from_recomm or not has_recomm
        for element in root.iter():
            if from_recomm and element.get("id") == "recomm":
                seen_recomm = True
            if not seen_recomm or element.tag != "a":
                continue
            href = str(element.get("href") or "").strip()
            if href in ("/tv/", "/movie/", "/av/"):
                continue
            if not re.match(r"^/(tv|movie)/.+", href):
                continue
            if re.search(r"page-\d+\.html", href):
                continue
            if href not in cards:
                cards[href] = {
                    "vod_id": href,
                    "vod_name": "",
                    "vod_pic": "",
                    ("vod_rema"+"rks"): remarks,
                    "style": {"type": "rect", "ratio": 0.75},
                }
                ordered.append(href)
            card = cards[href]
            if not card["vod_pic"]:
                card["vod_pic"] = self._image_of(element, href)
            if not card["vod_name"]:
                candidate = ""
                for img in element.iter("img"):
                    if img.get("alt"):
                        candidate = self._clean(img.get("alt"))
                        break
                if not candidate:
                    candidate = self._clean(element.get("title"))
                candidate = re.sub(r"\s*(?:电影海报|电视剧海报|海报)$", "", candidate)
                if candidate:
                    card["vod_name"] = candidate.strip()
            if not card["vod_name"]:
                for heading in element.iter("h2"):
                    card["vod_name"] = self._clean("".join(heading.itertext()))
                    break
        items = []
        for href in ordered:
            item = cards[href]
            if not item["vod_name"]:
                slug = href.strip("/").split("/")[-1]
                parts = slug.split("-", 1)
                item["vod_name"] = parts[1] if len(parts) > 1 else slug
            if not item["vod_pic"]:
                item["vod_pic"] = ('%s%s/'+'poster_nail.jpg') % (
                    self.site_url,
                    href.rstrip("/"),
                )
            items.append(item)
        return items

    def _page_total(self, root):
        for element in root.iter():
            if ('pa'+'ge-number') in str(element.get("class") or ""):
                text = "".join(element.itertext())
                match = re.search(r"(\d+)\s*/\s*(\d+)", text)
                if match:
                    return int(match.group(2))
        return 0

    def _paged(self, items, page, pagecount, total=None):
        if not items:
            return {
                "list": [],
                "page": page,
                ("page"+"count"): pagecount if pagecount >= 1 else 1,
                "limit": 20,
                "total": int(total) if total is not None else 0,
            }
        limit = len(items)
        if pagecount < page:
            pagecount = page
        if total is None:
            if page < pagecount:
                total = page * limit
            else:
                total = (page - 1) * limit + len(items)
        return {
            "list": items,
            "page": page,
            ('p'+'agecount'): pagecount,
            "limit": limit,
            "total": int(total),
        }

    def homeContent(self, filter):
        classes = [
            {"type_id": "home", ("typ"+"e_name"): "4K精选"},
            {"type_id": "tv", ("type_"+"name"): "电视剧"},
            {"type_id": "movie", ('type_n'+'ame'): "电影"},
            {"type_id": ("tag_guoc"+"anju"), ("t"+"ype_name"): "国产剧"},
            {"type_id": ('t'+'ag_hanju'), ('t'+'ype_name'): "韩剧"},
            {"type_id": ("tag"+"_dongzuo"), ('typ'+'e_name'): "动作"},
            {"type_id": ('tag_juqi'+'ng'), ("type_na"+"me"): "剧情"},
            {"type_id": ('tag_'+'kehuan'), ("type_n"+"ame"): "科幻"},
            {"type_id": "tag_xiju", ("type_nam"+"e"): "喜剧"},
            {"type_id": ('tag_k'+'ongbu'), ('ty'+'pe_name'): "恐怖"},
            {"type_id": ("tag_"+"zhanzheng"), ('t'+'ype_name'): "战争"},
            {"type_id": ("tag"+"_maoxian"), ("type_"+"name"): "冒险"},
            {"type_id": ('tag_do'+'nghua'), ("type_nam"+"e"): "动画"},
            {"type_id": ("t"+"ag_fanzui"), ('t'+'ype_name'): "犯罪"},
            {"type_id": ('t'+'ag_jilupian'), ("typ"+"e_name"): "纪录片"},
        ]
        return {"class": classes, "filters": {}}

    async def homeVideoContent(self):
        # 原脚本首页列表为空，OmniBox 首页需有列表：用「4K精选」首屏填充，
        # 失败只返回空列表，不影响分类展示
        try:
            result = await self.categoryContent("home", "1", True, {})
            return {"list": (result or {}).get("list") or []}
        except Exception as error:
            await self._diag("home list failed err=%s" % error)
            return {"list": []}

    def _target_path(self, tid):
        tag_map = {
            "home": "/",
            "tv": "/tv/",
            "movie": "/movie/",
            ('tag'+'_guocanju'): "/tag/%s/" % quote("国产剧"),
            ('tag_hanj'+'u'): "/tag/%s/" % quote("韩剧"),
            ("tag_don"+"gzuo"): "/tag/%s/" % quote("动作"),
            ('tag_'+'juqing'): "/tag/%s/" % quote("剧情"),
            ("tag_ke"+"huan"): "/tag/%s/" % quote("科幻"),
            "tag_xiju": "/tag/%s/" % quote("喜剧"),
            ("tag_kong"+"bu"): "/tag/%s/" % quote("恐怖"),
            ('tag_z'+'hanzheng'): "/tag/%s/" % quote("战争"),
            ('ta'+'g_maoxian'): "/tag/%s/" % quote("冒险"),
            ("tag_"+"donghua"): "/tag/%s/" % quote("动画"),
            ('t'+'ag_fanzui'): "/tag/%s/" % quote("犯罪"),
            ("tag"+"_jilupian"): "/tag/%s/" % quote("纪录片"),
        }
        return tag_map.get(tid, "/tv/")

    async def categoryContent(self, tid, pg, filter, extend):
        page = self._page_of(pg)
        base_path = self._target_path(tid)
        remarks = format_remarks("小七影视", "4K超清")
        first_html = (await self._get_html(self.site_url + base_path))
        first_root = self._root(first_html)
        total_pages = self._page_total(first_root) or 1
        if page <= 1:
            items = self._cards(first_root, True, remarks)
            return self._paged(items, page, total_pages)
        site_page = total_pages - page + 1
        if site_page < 1:
            return {
                "list": [],
                "page": page,
                ("pagec"+"ount"): total_pages,
                "limit": 20,
                "total": 0,
            }
        url = ('%s%s/p'+'age-%d.html') % (
            self.site_url,
            base_path.rstrip("/"),
            site_page,
        )
        try:
            html_text = (await self._get_html(url))
        except RuntimeError as error:
            if getattr(error, "code", 0) == 404:
                return {
                    "list": [],
                    "page": page,
                    ("pagecoun"+"t"): total_pages,
                    "limit": 20,
                    "total": 0,
                }
            raise
        root = self._root(html_text)
        items = self._cards(root, True, remarks)
        return self._paged(items, page, total_pages)

    def _episodes(self, root, vod_id):
        current_slug = vod_id.strip("/").split("/")[-1]
        raw_core = re.sub(r"^\d+-", "", current_slug)
        core_slug = re.sub(
            r"-(?:s\d+)?(?:e\d+|ep\d+|p\d+).*$",
            "",
            raw_core,
            flags=re.I,
        ).strip("-")
        episodes = {}
        for block in root.iter("div"):
            if ("s"+"creenshot") not in str(block.get("class") or ""):
                continue
            anchor = None
            for node in block.iter("a"):
                if str(node.get("href") or "").startswith("/tv/"):
                    anchor = node
                    break
            if anchor is None:
                continue
            href = str(anchor.get("href")).strip()
            target_slug = href.strip("/").split("/")[-1]
            if core_slug and core_slug not in target_slug:
                continue
            raw_title = self._clean(anchor.get("title"))
            if not raw_title:
                for img in block.iter("img"):
                    if img.get("alt"):
                        raw_title = self._clean(img.get("alt"))
                        break
            raw_tag = ""
            for span in block.iter("span"):
                if "stitle" in str(span.get("class") or ""):
                    raw_tag = self._clean("".join(span.itertext()))
                    break
            if not raw_tag:
                for span in block.iter("span"):
                    raw_tag = self._clean("".join(span.itertext()))
                    break
            ep_num = 0
            match = re.search(r"ep(\d+)", target_slug, re.I)
            if match:
                ep_num = int(match.group(1))
            else:
                match = re.search(r"(\d+)", raw_tag)
                if match:
                    ep_num = int(match.group(1))
            sub_title = ""
            if raw_title:
                sub_clean = re.sub(r"^.*?第\s*\d+\s*集\s*", "", raw_title).strip()
                if sub_clean and sub_clean != raw_title:
                    sub_title = sub_clean
            if ep_num > 0:
                label = "第%02d集" % ep_num
            else:
                label = raw_tag if raw_tag else "正片"
            if sub_title:
                label = "%s · %s" % (label, sub_title)
            if href not in episodes:
                episodes[href] = {
                    "order": ep_num,
                    "label": label,
                    "href": href,
                }
        if not episodes:
            for anchor in root.iter("a"):
                href = str(anchor.get("href") or "").strip()
                if not href.startswith("/tv/"):
                    continue
                if href in ("/tv/", ('/'+'tv/page-1.html')) or "page-" in href:
                    continue
                target_slug = href.strip("/").split("/")[-1]
                if core_slug and core_slug in target_slug:
                    ep_num = 0
                    match = re.search(r"ep(\d+)", target_slug, re.I)
                    if match:
                        ep_num = int(match.group(1))
                    label = "第%02d集" % ep_num if ep_num > 0 else "正片"
                    if href not in episodes:
                        episodes[href] = {
                            "order": ep_num,
                            "label": label,
                            "href": href,
                        }
        if vod_id not in episodes:
            match = re.search(r"(?:s(\d+))?e(?:p)?(\d+)", current_slug, re.I)
            self_order = int(match.group(2)) if match else 1
            episodes[vod_id] = {
                "order": self_order,
                "label": "第%02d集" % self_order,
                "href": vod_id,
            }
        result = list(episodes.values())
        result.sort(key=lambda item: item["order"])
        return result

    def _recommendations(self, root, current_vod_id):
        result = []
        seen = set([current_vod_id, current_vod_id.rstrip("/")])
        sidebar = None
        for element in root.iter():
            if element.get("id") == ('M'+'ainContent_sidebar'):
                sidebar = element
                break
        if sidebar is None:
            for element in root.iter():
                if element.get("id") == ("rec"+"ommlist"):
                    sidebar = element
                    break
        if sidebar is None:
            return result
        for item in sidebar.iter("div"):
            if "RTMitem" not in str(item.get("class") or ""):
                continue
            href = ""
            raw_title = ""
            for node in item.iter("div"):
                if str(node.get("class") or "") == "title":
                    for anchor in node.iter("a"):
                        href = str(anchor.get("href") or "").strip()
                        for heading in anchor.iter("h2"):
                            raw_title = self._clean(
                                "".join(heading.itertext())
                            )
                            break
                        break
                    break
            if not href:
                for anchor in item.iter("a"):
                    if anchor.get("title"):
                        href = str(anchor.get("href") or "").strip()
                        raw_title = self._clean(anchor.get("title"))
                        break
            if not href or not raw_title or href in seen:
                continue
            raw_tag = ""
            for node in item.iter("div"):
                if str(node.get("class") or "") == "poster":
                    for span in node.iter("span"):
                        raw_tag = self._clean("".join(span.itertext()))
                        break
                    break
            clean_title = raw_title.replace("$", "_").replace("#", "_")
            label = clean_title
            if raw_tag:
                label = "%s (%s)" % (clean_title, raw_tag)
            result.append({
                "title": clean_title,
                "label": label[:24],
                "payload": "%s@@@%s" % (href, quote(raw_title)),
            })
            seen.add(href)
            if len(result) >= 24:
                break
        return result

    def _summary(self, vod_name, type_name, vod_id, desc, recommendations):
        brand_lines = [
            "当前主站: " + self.site_url,
            "".join("━" for _ in range(28)),
        ]
        body = self._clean(desc).replace("导演", "导·演")
        counting = re.search(
            r"共\s*\d+\s*(?:集|部|首|个片段)|已为您解析|解析汇聚",
            body,
        )
        if not body or counting or "━" in body:
            elements = [vod_name, type_name, self.site_url, vod_id]
            for item in recommendations[:6]:
                elements.append(item["title"])
            cleaned = []
            for element in elements:
                value = self._clean(element).replace("导演", "导·演")
                if value:
                    cleaned.append(value)
            body = " · ".join(cleaned)
            if re.search(r"共\s*\d+\s*(?:集|部|首)", body):
                body = " · ".join(cleaned[:4])
        return "\n".join(brand_lines + [body])

    async def _detail(self, raw_id):
        vod_id = str(raw_id).split("@@@")[0].strip()
        url = self.site_url + vod_id if vod_id.startswith("/") else vod_id
        html_text = (await self._get_html(url))
        root = self._root(html_text)
        vod_name = ""
        for heading in root.iter("h1"):
            vod_name = self._clean("".join(heading.itertext()))
            break
        if not vod_name:
            slug = vod_id.strip("/").split("/")[-1]
            parts = slug.split("-", 1)
            vod_name = parts[1] if len(parts) > 1 else slug
        vod_pic = ""
        for element in root.iter():
            if element.get("id") in (
                ('Mai'+'nContent_poster'),
                "poster",
                "cover",
                "pic",
            ):
                for img in element.iter("img"):
                    if img.get("src"):
                        vod_pic = self._abs(img.get("src"))
                        break
                break
        if not vod_pic:
            vod_pic = ('%s%s/pos'+'ter_nail.jpg') % (
                self.site_url,
                vod_id.rstrip("/"),
            )
        desc = ""
        for meta in root.iter("meta"):
            if meta.get("name") == ("descrip"+"tion") and meta.get("content"):
                desc = str(meta.get("content")).strip()
                break
        if not desc:
            for element in root.iter():
                if element.get("id") == ('Main'+'Content_videodesc'):
                    desc = self._clean("".join(element.itertext()))
                    break
        type_name = ""
        for element in root.iter():
            if element.get("id") == ("MainCo"+"ntent_tags"):
                tags = []
                for anchor in element.iter("a"):
                    value = self._clean("".join(anchor.itertext()))
                    if value:
                        tags.append(value)
                if tags:
                    type_name = tags[0]
                break
        vod_year = ""
        for element in root.iter():
            if element.get("id") == ("MainCont"+"ent_videodetail"):
                detail_text = self._clean("".join(element.itertext()))
                match = re.search(r"年份[:：]?\s*(\d{4})", detail_text)
                if match:
                    vod_year = match.group(1)
                break
        episodes = self._episodes(root, vod_id)
        recommendations = self._recommendations(root, vod_id)
        play_froms = []
        play_urls = []
        if len(episodes) <= 1:
            main_label = vod_name.replace("$", "_").replace("#", "_")
            main_href = episodes[0]["href"] if episodes else vod_id
            line = ["%s$%s" % (main_label, main_href)]
            for index, item in enumerate(recommendations):
                label = item["title"]
                line.append("%s$%s" % (label, item["payload"]))
            play_froms.append("正片")
            play_urls.append("#".join(line))
        else:
            line = []
            for item in episodes:
                label = item["label"].replace("$", "_").replace("#", "_")
                line.append("%s$%s" % (label, item["href"]))
            play_froms.append("正片")
            play_urls.append("#".join(line))
            if recommendations:
                rec_line = []
                for index, item in enumerate(recommendations):
                    label = "▶推荐%02d · %s" % (index + 1, item["label"])
                    rec_line.append("%s$%s" % (label, item["payload"]))
                play_froms.append("相关推荐")
                play_urls.append("#".join(rec_line))
        if len(episodes) > 1:
            remarks = format_remarks(
                "小七影视",
                "全%d集" % len(episodes),
            )
        else:
            remarks = format_remarks("小七影视", "4K超清")
        vod = {
            "vod_id": vod_id,
            "vod_name": vod_name,
            "vod_pic": vod_pic,
            "vod_bg": vod_pic,
            ('vod_b'+'ackground'): vod_pic,
            ('vo'+'d_banner'): vod_pic,
            ("type"+"_name"): type_name,
            "vod_year": vod_year,
            "vod_area": "",
            ('v'+'od_remarks'): remarks,
            ("vod"+"_actor"): "",
            ("vod_d"+"irector"): "",
            ('vod_co'+'ntent'): self._summary(
                vod_name,
                type_name,
                vod_id,
                desc,
                recommendations,
            ),
            ("vod_play"+"_from"): "$$$".join(play_froms),
            ("v"+"od_play_url"): "$$$".join(play_urls),
            "style": {"type": "rect", "ratio": 0.75},
        }
        return {"list": [vod]}

    async def detailContent(self, ids):
        if not ids:
            return {"list": []}
        try:
            responses = [(await self._detail(video_id)) for video_id in ids]
        except Exception as error:
            await self._diag("detail failed ids=%s err=%s" % (ids, error))
            return {"list": [], "msg": str(error)}
        merged = []
        for response in responses:
            merged.extend(response["list"])
        return {"list": merged}

    async def playerContent(self, flag, id, vipFlags):
        raw_value = str(id).strip()
        desc_title = ""
        if "@@@" in raw_value:
            target_path, encoded_title = raw_value.split("@@@", 1)
            target_url = self._abs(target_path)
            desc_title = unquote(encoded_title)
        else:
            target_url = self._abs(raw_value)
        html_text = (await self._get_html(target_url))
        root = self._root(html_text)
        play_url = ""
        for source in root.iter("source"):
            value = str(source.get("src") or "").strip()
            if ".m3u8" in value.lower():
                play_url = value
                break
        if not play_url:
            match = re.search(
                r"[\"'](https?://[^\"']+\.m3u8[^\"']*)[\"']",
                html_text,
                re.I,
            )
            if match:
                play_url = match.group(1).strip()
        play_url = self._abs(play_url)
        result = {
            "parse": 0,
            "playUrl": "",
            "url": play_url,
            "header": {
                ('U'+'ser-Agent'): self.header[('U'+'ser-Agent')],
                "Referer": target_url,
            },
        }
        if not play_url:
            await self._diag(
                "play no-stream url=%s html_len=%d" % (target_url, len(html_text or ""))
            )
            result["msg"] = "未找到播放地址"
        elif ".m3u8" not in play_url.lower():
            known = (".mp4", ".flv", ".mkv", ".ts")
            if not any(k in play_url.lower() for k in known):
                separator = "&" if "?" in play_url else "?"
                result["url"] = play_url + separator + ("for"+"mat=.m3u8")
        if desc_title:
            result["desc"] = desc_title
        return result

    async def searchContent(self, key, quick, pg="1"):
        page = self._page_of(pg)
        params = {"u": str(key)}
        if page > 1:
            params["page"] = str(page - 1)
        query = urllib.parse.urlencode(params)
        url = "%s/s?%s" % (self.site_url, query)
        try:
            html_text = (await self._get_html(url))
        except RuntimeError as error:
            if getattr(error, "code", 0) == 404 and page > 1:
                return {
                    "list": [],
                    "page": page,
                    ('pag'+'ecount'): page - 1,
                    "limit": 20,
                    "total": 0,
                }
            raise
        root = self._root(html_text)
        scope = None
        for element in root.iter():
            if element.get("id") == ('MainCont'+'ent_newestlist'):
                scope = element
                break
        if scope is None:
            await self._diag(
                "search no-list url=%s html_len=%d" % (url, len(html_text or ""))
            )
            raise RuntimeError(("search "+"result list not found"))
        remarks = format_remarks("小七影视")
        items = self._cards(scope, False, remarks)
        if not items:
            return {
                "list": [],
                "page": page,
                ('page'+'count'): 1,
                "limit": 20,
                "total": 0,
            }
        total = None
        for title in root.iter("title"):
            match = re.search(
                r"(\d+)\s*条搜索结果",
                "".join(title.itertext()),
            )
            if match:
                total = int(match.group(1))
                break
        pagecount = self._page_total(root) or page
        return self._paged(items, page, pagecount, total)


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
        await _log("info", "[4kav][home] from=%s" % (context or {}).get("from", "web"))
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
        await _log("error", "[4kav][home] 失败: %s" % e)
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
        await _log("info", "[4kav][category] categoryId=%s, page=%s" % (tid, page))
        result = await _maybe_await(sp.categoryContent(tid, str(page), True, _filters(p)))
        return _normalize_page(result, page)
    except Exception as e:
        await _log("error", "[4kav][category] 失败: %s" % e)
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
        await _log("info", "[4kav][detail] videoId=%s" % ids[0])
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
        await _log("error", "[4kav][detail] 失败: %s" % e)
        return {"list": []}


async def search(params, context):
    page = _page(params)
    try:
        sp = _get_spider()
        p = params or {}
        keyword = str(p.get("keyword") or p.get("wd") or p.get("key") or "").strip()
        if not keyword:
            return {"list": [], "page": page, "pagecount": 0, "total": 0}
        await _log("info", "[4kav][search] keyword=%s, page=%s" % (keyword, page))
        result = await _maybe_await(sp.searchContent(keyword, False, str(page)))
        return _normalize_page(result, page)
    except Exception as e:
        await _log("error", "[4kav][search] 失败: %s" % e)
        return {"list": [], "page": page, "pagecount": 0, "total": 0}


async def play(params, context):
    p = params or {}
    flag = str(p.get("flag") or p.get("source") or "play")
    try:
        sp = _get_spider()
        play_id = str(p.get("playId") or p.get("id") or p.get("url") or "")
        if not play_id:
            raise ValueError("playId 不能为空")
        await _log("info", "[4kav][play] playId=%s, flag=%s" % (play_id[:80], flag))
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
        await _log("error", "[4kav][play] 失败: %s" % e)
        return {"urls": [], "flag": flag, "header": {}, "parse": 0}


if __name__ == "__main__":
    run({"home": home, "category": category, "detail": detail, "search": search, "play": play})
