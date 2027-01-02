# -*- coding: utf-8 -*-
# @name TikTok
# @version 1.0.1
# @downloadURL https://raw.githubusercontent.com/becauseyour/yingshi/main/18plus/TikTok.py
# @description TikTok（OmniBox 适配版）：源自 FongMi v1.1.0，home/category/detail/search/play handler；不使用新版 SDK 已移除的方法
import gzip
import json
import re
import zlib
from urllib.parse import quote, unquote

from spider_runner import OmniBox, run

DEFAULT_HOST = ("http"+"s://porntok.io")
UA = ('Mo'+'zilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/128.0.0.0 Safari/537.36')
TIMEOUT_MS = 0x1f40
SOURCE_NAME = "正片"
HOME_PAGE_SIZE = 38

CLASSES = [
    ("all", "🔥 热门推荐"),
    ("big-tits", "🍑 巨乳大翘臀"),
    ("amateur", "🎀 业余自拍"),
    ("asian", "🌸 亚洲精选"),
    ("milf", "💄 熟女人妻"),
    ("anal", "🍑 极品后庭"),
    (("h"+"entai-animated"), "✨ 动漫二次元"),
    ("latina", "💃 拉丁热舞"),
    ("ebony", "🖤 黑人珍珠"),
    ("indian", "👳 印度风情"),
]

VIDEO_RE = re.compile(r"(https?://(?:media\.porntok\.io|[^\s\"'<>]+\.r2\.dev)/videos/[^\s\"'<>]+\.mp4)", re.I)
TAG_RE = re.compile(r"/videos/([^/]+)/", re.I)
FILE_RE = re.compile(r"/([^/]+)\.mp4", re.I)


def _page_num(pg):
    try:
        n = int(pg)
    except (TypeError, ValueError):
        n = 1
    return n if n > 0 else 1


def _extract_videos(text):
    if not text:
        return []
    clean = text.replace('\\"', '"').replace('\\/', '/').replace('\\\\', '')
    videos = []
    seen = set()
    for raw in VIDEO_RE.findall(clean):
        path = raw.strip().replace("\\", "").replace("'", "").replace('"', "")
        if path in seen:
            continue
        seen.add(path)
        base = path[:path.rfind(".")]
        m = FILE_RE.search(path)
        vid = m.group(1) if m else str(len(seen))
        videos.append({
            "id": vid,
            "path": path,
            "thumb": base + ('_'+'thumb.webp'),
        })
    return videos


def _tag_display(path):
    m = TAG_RE.search(path)
    if m:
        return "#" + m.group(1).replace("_", " ")
    return ""


def _card_title(tag, idx):
    head = tag if tag else "PornTok"
    return head + " 短视频 " + str(idx + 1).zfill(2)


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


class Spider:
    def __init__(self):
        self.net = _OmniNet()

    host = DEFAULT_HOST

    def init(self, extend=""):
        self.host = DEFAULT_HOST
        custom = ""
        if isinstance(extend, dict):
            custom = str(extend.get("host") or "")
        elif extend:
            s = str(extend).strip()
            if s.startswith("{"):
                try:
                    obj = json.loads(s)
                except ValueError:
                    obj = None
                if isinstance(obj, dict):
                    custom = str(obj.get("host") or "")
            else:
                custom = s
        custom = custom.strip()
        if custom.startswith("http"):
            self.host = custom.rstrip("/")
        return None

    async def _fetch(self, url):
        headers = {
            ('U'+'ser-Agent'): UA,
            "Referer": self.host + "/",
            "Accept": ("tex"+"t/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,*/*;q=0.8"),
            ('Acc'+'ept-Language'): ('en-US,en'+';q=0.9,zh-CN;q=0.8'),
        }
        resp = None
        for _attempt in range(2):  # 站点偶发空响应，重试一次
            try:
                resp = (await self.net.req(url, {
                    "headers": headers,
                    "timeout": TIMEOUT_MS,
                    "buffer": 3,
                }))
            except Exception:
                resp = None
            if resp and not resp.get("error") and resp.get("content"):
                break
        if not resp:
            return ""
        if resp.get("error"):
            return ""
        code = resp.get("code", 0)
        if not 200 <= code < 400:
            return ""
        raw = resp.get("content", b"")
        if isinstance(raw, str):
            return raw
        headers_out = resp.get("headers") or {}
        enc = ""
        if isinstance(headers_out, dict):
            enc = headers_out.get(("Content"+"-Encoding"), "") or ""
            if isinstance(enc, list):
                enc = enc[0] if enc else ""
            enc = str(enc).lower()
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
            return raw.decode("utf-8")
        except Exception:
            return raw.decode("latin1", errors="ignore")

    def _cat_url(self, tid):
        if not tid or tid == "all":
            return self.host + "/"
        return self.host + ('/cat'+'egory/') + quote(str(tid), safe="")

    def _card(self, video, tid, idx):
        tag = _tag_display(video["path"])
        title = _card_title(tag, idx)
        remarks = "小七影视 | " + (tag if tag else "高清秒开")
        vod_id = (
            video["id"]
            + "@@"
            + quote(video["path"], safe="")
            + "@@"
            + str(tid)
            + "@@"
            + quote(title, safe="")
        )
        return {
            "vod_id": vod_id,
            "vod_name": title,
            "vod_pic": video["thumb"],
            ("vod_re"+"marks"): remarks,
        }

    async def _list_page(self, tid, page):
        videos = _extract_videos((await self._fetch(self._cat_url(tid))))
        if not videos:
            return {"list": [], "page": page, "pagecount": 1,
                    "limit": HOME_PAGE_SIZE, "total": 0}
        # 站点一页直出全部视频，本地按 30/页切片翻页
        size = 30
        pagecount = max(1, (len(videos) + size - 1) // size)
        page = min(max(1, page), pagecount)
        chunk = videos[(page - 1) * size: page * size]
        items = [self._card(v, tid, (page - 1) * size + i) for i, v in enumerate(chunk)]
        return {"list": items, "page": page, "pagecount": pagecount,
                "limit": size, "total": len(videos)}

    def homeContent(self, filter=False):
        classes = []
        for cid, name in CLASSES:
            classes.append({
                "type_id": cid,
                ('ty'+'pe_name'): name,
            })
        return {"class": classes}

    async def homeVideoContent(self):
        videos = _extract_videos((await self._fetch(self.host + "/")))
        items = []
        for i, v in enumerate(videos[:20]):
            items.append(self._card(v, "all", i))
        return {"list": items}

    async def categoryContent(self, tid, pg, filter, extend):
        page = _page_num(pg)
        raw_tid = str(tid or "all").strip() or "all"
        return (await self._list_page(raw_tid, page))

    async def searchContent(self, key, quick, pg="1"):
        # 原为恒空桩。站点 /discover?q= 无服务端视频数据，改走分类页 + 标签过滤
        page = _page_num(pg)
        kw = str(key or "").strip().lower()
        if not kw:
            return {"list": [], "page": page, "pagecount": 1,
                    "limit": HOME_PAGE_SIZE, "total": 0}
        slug = re.sub(r"[^a-z0-9]+", "-", kw).strip("-")
        tids = []
        if slug and slug == kw.replace(" ", "-"):
            tids.append(slug)
        for cid, _name in CLASSES:
            if cid not in tids:
                tids.append(cid)
        found, seen = [], set()
        for tid in tids:
            videos = _extract_videos(await self._fetch(self._cat_url(tid)))
            for v in videos:
                if v["path"] in seen:
                    continue
                if tid == slug or kw in v["path"].lower():
                    seen.add(v["path"])
                    found.append(self._card(v, tid, len(found)))
            if found and tid == slug:
                break
            if len(found) >= 30:
                break
        return {"list": found[:30], "page": page, "pagecount": 1,
                "limit": HOME_PAGE_SIZE, "total": len(found)}

    async def _detail(self, video_id):
        raw_id = str(video_id)
        parts = raw_id.split("@@")
        link = unquote(parts[1]) if len(parts) > 1 else ""
        if not link.lower().startswith("http"):
            raise ValueError("未找到该影片")
        tid = parts[2] if len(parts) > 2 and parts[2] else "all"
        title = unquote(parts[3]) if len(parts) > 3 and parts[3] else "PornTok 短视频"
        screen = link[:link.rfind(".")] + ('_'+'thumb.webp')

        videos = _extract_videos((await self._fetch(self._cat_url(tid))))
        stream = []
        seen = set()
        stream.append({
            "name": title,
            "url": link,
            "still": screen,
        })
        seen.add(link)
        for i, v in enumerate(videos):
            p = v["path"]
            if p in seen:
                continue
            seen.add(p)
            tag = _tag_display(p)
            tag_name = tag[1:] if tag else "推荐"
            stream.append({
                "name": "#" + tag_name + " 短视频 " + str(i + 1).zfill(2),
                "url": p,
                "still": v["thumb"],
            })

        ep_strs = []
        for i, item in enumerate(stream):
            prefix = "" if i == 0 else str(i).zfill(2) + ". "
            name = (prefix + item["name"]).replace("$", "").replace("#", "")
            ep_strs.append(name + "$" + item["url"])

        separator = ""
        for _i in range(28):
            separator += "━"
        lines = [
            "小七影视",
            "当前主站: " + self.host,
            separator,
            "【💡 温馨提示：PornTok 竖屏流媒体短视频，支持全屏连刷自适应。】",
            "小七专线直连 | 4K高清原生极速画质",
        ]
        vod = {
            "vod_id": raw_id,
            "vod_name": title,
            "vod_pic": screen,
            "vod_bg": screen,
            ("vod"+"_background"): screen,
            ("vod_b"+"anner"): screen,
            ('vod_ac'+'tor'): "",
            ("vod_clas"+"s"): "短视频,TikTok",
            ("v"+"od_remarks"): "小七影视 | 直链秒开",
            ('v'+'od_content'): "\n".join(lines),
            ('v'+'od_play_from'): SOURCE_NAME,
            ("vod"+"_play_url"): "#".join(ep_strs),
        }
        return {"list": [vod]}

    async def detailContent(self, ids):
        if not ids:
            return {"list": []}
        try:
            responses = []
            for video_id in ids:
                responses.append((await self._detail(video_id)))
        except Exception as e:
            msg = str(e) or "未找到该影片"
            return {
                "list": [],
                "msg": msg,
            }
        merged = []
        for response in responses:
            for item in response["list"]:
                merged.append(item)
        result = dict(responses[0])
        result["list"] = merged
        return result

    def playerContent(self, flag, id, vipFlags):
        if not isinstance(vipFlags, list):
            vipFlags = []
        play_url = str(id or "").strip()
        if not play_url or play_url.startswith("ep_"):
            return {
                "parse": 0,
                "msg": "未获取到有效的短视频媒体直链",
            }
        return {
            "parse": 0,
            "url": play_url,
            "header": {
                ('Use'+'r-Agent'): UA,
                "Referer": self.host + "/",
            },
        }

    def liveContent(self, url=""):
        return ""

    def proxy(self, params):
        return [
            404,
            ('text/pla'+'in; charset=utf-8'),
            b"Proxy not configured",
            {},
        ]

    def destroy(self):
        return None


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
        await _log("info", "[home] from=%s" % (context or {}).get("from", "web"))
        result = sp.homeContent(True)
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
        result = await _maybe_await(sp.categoryContent(tid, str(page), True, _filters(p)))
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
        result = await _maybe_await(sp.searchContent(keyword, False, str(page)))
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
        await _log("error", "[play] 失败: %s" % e)
        return {"urls": [], "flag": flag, "header": {}, "parse": 0}


if __name__ == "__main__":
    run({"home": home, "category": category, "detail": detail, "search": search, "play": play})
