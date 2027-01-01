# -*- coding: utf-8 -*-
# @name 色直播聚合
# @version 1.0.0
# @downloadURL https://raw.githubusercontent.com/becauseyour/yingshi/main/18plus/色直播聚合.py
# @description 色直播聚合（OmniBox 适配版）：源自 FongMi v1.1.0，home/category/detail/search/play handler；不使用新版 SDK 已移除的方法
from spider_runner import OmniBox, run

TIMEOUT_MS = 0X1F40

import re
import json


def format_remarks(brand="小七影视", meta=""):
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
        self.siteName = "色播聚合"
        self.siteUrl = ("http:"+"//api.hclyz.com:81/mf")
        self.tgGroup = ('https:'+'//t.me/tvshare23')
        self.brandName = "小七影视"
        self.brandActor = "小七 TG群: @tvshare23"
        self.brandDirector = "小七影视"
        self.lineName = "小七专线"
        self.feedLineName = "小七专线"
        self.cacheKeyPlatforms = ("lytvs_se"+"bo_platforms_py_v1")
        self._ua = ("M"+"ozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/128.0.0.0 Safari/537.36")
        self.options = {}

        self.feedChannels = [
            {
                "id": "feed_hot",
                "name": "🔥 全网聚合·热门直播连刷",
                ('f'+'allbackPoster'): ('h'+'ttps://dummyimage.com/600x340/ff0844/ffffff.png&text=HOT_LIVE_FEED')
            },
            {
                "id": ("fee"+"d_top_platforms"),
                "name": "✨ 精选大台·多平台全连刷",
                ('fal'+'lbackPoster'): ('https://'+'dummyimage.com/600x340/6a11cb/ffffff.png&text=TOP_PLATFORMS_FEED')
            }
        ]

    def init(self, extend=""):
        if isinstance(extend, dict):
            self.options = extend
        elif isinstance(extend, str) and extend.strip():
            ext_str = extend.strip()
            if ext_str.startswith("http"):
                self.siteUrl = ext_str.rstrip("/")
            else:
                try:
                    self.options = json.loads(ext_str)
                except Exception:
                    self.options = {}
        host = self.options.get("host", "") if isinstance(self.options, dict) else ""
        if isinstance(host, str) and host.strip().startswith("http"):
            self.siteUrl = host.strip().rstrip("/")
        return None

    def isVideoFormat(self, url):
        if not url:
            return False
        low = str(url).lower()
        return any(ext in low for ext in (".m3u8", ".mp4", ".flv", ".mkv", ".ts", ".mpd"))

    def manualVideoCheck(self):
        return False

    def destroy(self):
        self.options = {}

    def _clean_text(self, val):
        if val is None:
            return ""
        s = re.sub(r"<[^>]+>", "", str(val))
        s = s.replace("&amp;", "&").replace("&lt;", "<").replace("&gt;", ">")
        s = s.replace("&quot;", '"').replace("&#039;", "'").replace("&#39;", "'").replace("&nbsp;", " ")
        s = re.sub(r"[\$#\r\n\t]+", " ", s)
        return re.sub(r"\s+", " ", s).strip()

    def _abs_url(self, u):
        if not u:
            return ""
        s = str(u).strip().replace("\\/", "/")
        if s.startswith("http"):
            return s
        if s.startswith("//"):
            return "http:" + s
        if s.startswith("/"):
            return "%s%s" % (self.siteUrl, s)
        return "%s/%s" % (self.siteUrl, s)

    async def _fetch_json(self, path):
        raw_p = str(path or "")
        if raw_p.startswith("http"):
            url = raw_p
        else:
            clean_p = raw_p if raw_p.startswith("/") else ("/%s" % raw_p)
            url = "%s%s" % (self.siteUrl, clean_p)

        headers = {
            ("User-Ag"+"ent"): self._ua,
            "Referer": "%s/" % self.siteUrl,
            "Accept": ('appl'+'ication/json, text/plain, */*'),
            ("Connec"+"tion"): ("keep-ali"+"ve")
        }
        for attempt in range(2):
            try:
                data = (await self.net.json(
                    url,
                    {
                        "headers": headers,
                        "timeout": TIMEOUT_MS
                    }
                ))
                if isinstance(data, dict):
                    return data
            except Exception:
                if attempt == 0:
                    continue
                break
        return {}

    async def _platform_list(self):
        try:
            cached = self.local.get(self.cacheKeyPlatforms)
            if isinstance(cached, list) and cached:
                return cached
        except Exception:
            pass

        data = (await self._fetch_json(('/json'+'.txt')))
        raw_list = data.get("pingtai", []) if isinstance(data, dict) else []
        plats = []
        seen = set()

        if isinstance(raw_list, list):
            for item in raw_list:
                if not isinstance(item, dict):
                    continue
                raw_addr = str(item.get("address") or "").strip().lstrip("/")
                title = self._clean_text(item.get("title"))
                if not raw_addr or not title:
                    continue
                addr = "/%s" % raw_addr
                if addr in seen:
                    continue
                seen.add(addr)
                num_str = str(item.get("Number") or "0")
                try:
                    num_val = int(re.sub(r"\D+", "", num_str) or "0")
                except Exception:
                    num_val = 0
                plats.append({
                    "addr": addr,
                    "title": title,
                    "img": self._abs_url(item.get("xinimg") or item.get("img") or ""),
                    "num": num_val
                })

        plats.sort(key=lambda x: x.get("num", 0), reverse=True)

        if plats:
            try:
                self.local.set(self.cacheKeyPlatforms, plats)
            except Exception:
                pass
        return plats

    async def _fetch_anchor_rooms(self, path):
        data = (await self._fetch_json(path))
        zhubo = data.get("zhubo", []) if isinstance(data, dict) else []
        rooms = []
        if isinstance(zhubo, list):
            for idx, v in enumerate(zhubo):
                if not isinstance(v, dict):
                    continue
                play_url = str(v.get("address") or "").strip()
                if not play_url or "rtmp" in play_url.lower():
                    continue
                title = self._clean_text(v.get("title")) or ("主播 %d" % (idx + 1))
                poster = self._abs_url(v.get("img") or "")
                rooms.append({
                    "title": title,
                    "playUrl": play_url,
                    "poster": poster
                })
        return rooms

    async def _build_feed_items(self):
        plats = (await self._platform_list())
        feed_items = []
        for idx, ch in enumerate(self.feedChannels):
            cover = ""
            if plats:
                target_pt = plats[0] if idx == 0 else (plats[1] if len(plats) > 1 else plats[0])
                sample_rooms = (await self._fetch_anchor_rooms(target_pt["addr"]))
                if sample_rooms and sample_rooms[0].get("poster"):
                    cover = sample_rooms[0]["poster"]
            feed_items.append({
                "vod_id": ch["id"],
                "vod_name": ch["name"],
                "vod_pic": cover if cover else ch[('fa'+'llbackPoster')],
                ("vod_"+"remarks"): format_remarks(self.brandName, "自动切台"),
                "style": {"type": "rect", "ratio": 1.78}
            })
        return feed_items

    async def homeContent(self, filter):
        categories = [{"type_id": ('c'+'ontinuous_feed'), ("typ"+"e_name"): "📺 连刷模式"}]
        plats = (await self._platform_list())
        for pt in plats:
            if len(categories) >= 100:
                break
            categories.append({
                "type_id": pt["addr"],
                ("type_"+"name"): pt["title"]
            })
        result = {"class": categories}
        if filter:
            result["filters"] = {}
        return result

    async def homeVideoContent(self):
        items = (await self._build_feed_items())
        return {"list": items}

    async def categoryContent(self, tid, pg, filter, extend):
        try:
            page = int(pg)
        except Exception:
            page = 1
        if page < 1:
            page = 1

        cid = str(tid or ('contin'+'uous_feed')).strip()
        if page > 1:
            return {"list": [], "page": page, ("pagecoun"+"t"): 1, "limit": 20, "total": 0}

        if cid == ("c"+"ontinuous_feed"):
            feed_cards = (await self._build_feed_items())
            return {
                "list": feed_cards,
                "page": 1,
                ('p'+'agecount'): 1,
                "limit": len(feed_cards),
                "total": len(feed_cards)
            }

        rooms = (await self._fetch_anchor_rooms(cid))
        if not rooms:
            return {"list": [], "page": 1, ('p'+'agecount'): 1, "limit": 20, "total": 0}

        items = []
        for idx, rm in enumerate(rooms):
            raw_id = "%s#%d" % (cid, idx)
            items.append({
                "vod_id": raw_id,
                "vod_name": rm["title"],
                "vod_pic": rm["poster"],
                ("vod"+"_remarks"): format_remarks(self.brandName, "直播中"),
                "style": {"type": "rect", "ratio": 1.78}
            })

        return {
            "list": items,
            "page": 1,
            ('pag'+'ecount'): 1,
            "limit": len(items),
            "total": len(items)
        }

    async def searchContent(self, key, quick, pg="1"):
        try:
            page = int(pg)
        except Exception:
            page = 1
        keyword = self._clean_text(key).lower()
        if not keyword or page > 1:
            return {"list": [], "page": page, ('pagecoun'+'t'): 1, "limit": 20, "total": 0}

        plats = (await self._platform_list())
        matched = []
        for pt in plats[:8]:
            rooms = (await self._fetch_anchor_rooms(pt["addr"]))
            for idx, r in enumerate(rooms):
                if keyword in r["title"].lower():
                    matched.append({
                        "vod_id": "%s#%d" % (pt["addr"], idx),
                        "vod_name": r["title"],
                        "vod_pic": r["poster"],
                        ("vod_rem"+"arks"): format_remarks(self.brandName, pt["title"]),
                        "style": {"type": "rect", "ratio": 1.78}
                    })

        return {
            "list": matched,
            "page": 1,
            ('page'+'count'): 1,
            "limit": len(matched) if matched else 20,
            "total": len(matched)
        }

    async def _detail(self, video_id):
        item_id = str(video_id or "").strip()
        if not item_id:
            raise ValueError("缺少视频编号")

        brand_lines = [
            "小七影视官方交流群：@tvshare23",
            "当前主站：" + self.siteUrl,
            "━" * 28,
            "━" * 7,
        ]

        if item_id.startswith("feed_"):
            ch = self.feedChannels[0]
            for c in self.feedChannels:
                if c["id"] == item_id:
                    ch = c
                    break

            plats = (await self._platform_list())
            target_pts = plats[:4] if item_id == "feed_hot" else plats[4:9]
            if not target_pts:
                target_pts = plats[:3]

            all_rooms = []
            for pt in target_pts:
                all_rooms.extend((await self._fetch_anchor_rooms(pt["addr"])))

            episodes = []
            seen_urls = set()
            first_poster = ""
            idx = 1
            for room in all_rooms:
                p_url = room.get("playUrl", "")
                if not p_url or p_url in seen_urls:
                    continue
                seen_urls.add(p_url)
                if not first_poster and room.get("poster"):
                    first_poster = room["poster"]
                ep_name = ("%d. %s" % (idx, room["title"])).replace("$", "").replace("#", "")
                episodes.append("%s$%s" % (ep_name, p_url))
                idx += 1

            if not episodes:
                raise ValueError("未找到该影片")

            cover_img = first_poster if first_poster else ch[("fallba"+"ckPoster")]
            vod_content = "\n".join(brand_lines) + "\n" + "\n".join(
                [
                    "标题：" + ch["name"],
                    "分类：色播聚合",
                    "片源：" + self.siteUrl,
                    "编号：" + item_id,
                ]
            )

            vod = {
                "vod_id": item_id,
                "vod_name": ch["name"],
                "vod_pic": cover_img,
                "vod_bg": cover_img,
                ("vod_back"+"ground"): cover_img,
                ('vod_b'+'anner'): cover_img,
                ('ty'+'pe_name'): "色播聚合",
                ("vod_"+"actor"): self.brandActor,
                ('v'+'od_director'): self.brandDirector,
                ("vod"+"_remarks"): format_remarks(self.brandName, "共%d位在线" % len(episodes)),
                ("vod_c"+"ontent"): vod_content,
                ('vod_pl'+'ay_from'): self.feedLineName,
                ("vod_play"+"_url"): "#".join(episodes)
            }
            return {"list": [vod]}

        if "#" in item_id:
            apath, idx_str = item_id.split("#", 1)
            try:
                aidx = int(idx_str)
            except Exception:
                aidx = 0
        else:
            apath = item_id
            aidx = 0

        if not apath.startswith("/"):
            apath = "/%s" % apath

        rooms = (await self._fetch_anchor_rooms(apath))
        if not rooms:
            raise ValueError("未找到该影片")

        start = aidx if (0 <= aidx < len(rooms)) else 0
        cur_room = rooms[start]
        title = cur_room.get("title") or "色播聚合"
        poster = cur_room.get("poster") or ""

        episodes_out = []
        for j in range(start, len(rooms)):
            rm = rooms[j]
            ep_name = (rm.get("title") or ("直播 %d" % (j + 1))).replace("$", "").replace("#", "")
            episodes_out.append("%s$%s" % (ep_name, rm["playUrl"]))

        if not episodes_out:
            raise ValueError("未找到该影片")

        vod_content = "\n".join(brand_lines) + "\n" + "\n".join(
            [
                "标题：" + title,
                "分类：色播聚合",
                "片源：" + self.siteUrl,
                "编号：" + item_id,
            ]
        )

        vod = {
            "vod_id": item_id,
            "vod_name": title,
            "vod_pic": poster,
            "vod_bg": poster,
            ("v"+"od_background"): poster,
            ('v'+'od_banner'): poster,
            ('t'+'ype_name'): "色播聚合",
            ("vod"+"_actor"): self.brandActor,
            ('vod'+'_director'): self.brandDirector,
            ('vod_rema'+'rks'): format_remarks(self.brandName, "直播中"),
            ("vod_con"+"tent"): vod_content,
            ('vod_'+'play_from'): self.lineName,
            ("vod_pl"+"ay_url"): "#".join(episodes_out)
        }
        return {"list": [vod]}

    async def detailContent(self, ids):
        if not ids:
            return {"list": []}
        responses = []
        for video_id in ids:
            try:
                response = (await self._detail(video_id))
            except Exception as e:
                return {
                    "list": [],
                    "msg": str(e) or "未找到该影片"
                }
            if not response.get("list"):
                return {
                    "list": [],
                    "msg": response.get("msg") or "未找到该影片"
                }
            responses.append(response)
        merged = []
        for response in responses:
            for item in response["list"]:
                merged.append(item)
        result = dict(responses[0])
        result["list"] = merged
        return result

    async def playerContent(self, flag, id, vipFlags):
        if not isinstance(vipFlags, list):
            vipFlags = []
        play_url = str(id or "").strip()
        if not play_url.startswith("http") and "#" in play_url:
            apath, idx_str = play_url.split("#", 1)
            try:
                aidx = int(idx_str)
            except Exception:
                aidx = 0
            rooms = (await self._fetch_anchor_rooms(apath))
            if 0 <= aidx < len(rooms):
                play_url = rooms[aidx].get("playUrl", "")

        if not play_url:
            return {
                "parse": 0,
                "msg": "未找到可播放地址"
            }

        headers = {
            ("User-Age"+"nt"): self._ua,
            "Referer": "%s/" % self.siteUrl,
            "Origin": self.siteUrl
        }
        result = {
            "parse": 0,
            "playUrl": "",
            "url": play_url,
            "header": headers
        }
        low = play_url.lower()
        known = (".m3u8", ".mp4", ".flv", ".mkv", ".ts", ".mpd")
        if not any(k in low for k in known):
            result["format"] = "hls"
        return result

    def action(self, action):
        return {"msg": "ok"}

    def liveContent(self, url=""):
        return ""

    def proxy(self, params):
        return [404, ('text/'+'plain'), b"Proxy not configured"]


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
        await _log("info", "[selive] [home] from=%s" % (context or {}).get("from", "web"))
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
        await _log("error", "[selive] [home] 失败: %s" % e)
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
        await _log("info", "[selive] [category] categoryId=%s, page=%s" % (tid, page))
        result = await _maybe_await(sp.categoryContent(tid, str(page), True, _filters(p)))
        return _normalize_page(result, page)
    except Exception as e:
        await _log("error", "[selive] [category] 失败: %s" % e)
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
        await _log("info", "[selive] [detail] videoId=%s" % ids[0])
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
        await _log("error", "[selive] [detail] 失败: %s" % e)
        return {"list": []}


async def search(params, context):
    page = _page(params)
    try:
        sp = _get_spider()
        p = params or {}
        keyword = str(p.get("keyword") or p.get("wd") or p.get("key") or "").strip()
        if not keyword:
            return {"list": [], "page": page, "pagecount": 0, "total": 0}
        await _log("info", "[selive] [search] keyword=%s, page=%s" % (keyword, page))
        result = await _maybe_await(sp.searchContent(keyword, False, str(page)))
        return _normalize_page(result, page)
    except Exception as e:
        await _log("error", "[selive] [search] 失败: %s" % e)
        return {"list": [], "page": page, "pagecount": 0, "total": 0}


async def play(params, context):
    p = params or {}
    flag = str(p.get("flag") or p.get("source") or "play")
    try:
        sp = _get_spider()
        play_id = str(p.get("playId") or p.get("id") or p.get("url") or "")
        if not play_id:
            raise ValueError("playId 不能为空")
        await _log("info", "[selive] [play] playId=%s, flag=%s" % (play_id[:80], flag))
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
        await _log("error", "[selive] [play] 失败: %s" % e)
        return {"urls": [], "flag": flag, "header": {}, "parse": 0}


if __name__ == "__main__":
    run({"home": home, "category": category, "detail": detail, "search": search, "play": play})
