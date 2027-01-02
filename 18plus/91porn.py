# -*- coding: utf-8 -*-
# @name 91porn
# @version 1.0.4
# @description 91porn OmniBox 源：域名池自愈 / strencode2 解码 / 未成年人标题过滤 / 新视频登录墙识别（游客仅 30 天前视频出直链）
# @downloadURL https://raw.githubusercontent.com/becauseyour/yingshi/main/18plus/91porn.py
import asyncio
import base64
import gzip
import html as html_lib
import re
import time
import urllib.parse
import zlib

from spider_runner import OmniBox, run

_TITLE_BLOCKLIST = ("萝莉", "幼女", "幼齒", "幼齿", "小学生", "初中生", "中学生", "儿童", "孩童", "正太")
_AD_TITLE_KEYWORDS = ("广告", "sponsor", "推广", "赞助")

HOSTS = [
    "https://sp2026.com/",
    "https://716.sol148.com/",
    "https://a.26702.app/",
    "https://91porn.com/",
    "https://a.91kp.net/",
    "https://9p234.com/",
    "https://btc620.com/",
    "https://91porn.fun/",
    "https://0708.fs708.com/",
]

UA = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36"
)

CLASS_MAP = {
    "watch": "最新",
    "ori": "91原创",
    "hot": "当前最热",
    "top": "本月最热",
    "long": "10分钟以上",
    "longer": "20分钟以上",
    "tf": "本月收藏",
    "rf": "最近加精",
    "hd": "高清",
    "top_m": "每月最热",
    "md": "本月讨论",
    "mf": "收藏最多",
}

_state = {"host": HOSTS[0], "checked": False}


def _strencode_decode(arg0, arg1, arg2):
    if not arg0 or not arg1:
        return ""
    try:
        if len(arg2) > 0 and arg2[-1] == "2":
            data_b64, key = arg1, arg0
        else:
            data_b64, key = arg0, arg1
        data = base64.b64decode(data_b64 + "=" * (-len(data_b64) % 4))
        key_bytes = key.encode("latin-1", errors="ignore") or b"\x00"
        xored = bytes(b ^ key_bytes[i % len(key_bytes)] for i, b in enumerate(data))
        return base64.b64decode(xored + b"=" * (-len(xored) % 4)).decode("utf-8", errors="replace")
    except Exception:
        return ""


def _clean_text(s):
    if not s:
        return ""
    s = re.sub(r"<[^>]+>", "", s)
    return html_lib.unescape(s).strip()


def _abs_href(href, host=None):
    host = host or _state["host"]
    if not href:
        return ""
    href = _clean_text(href)
    if href.startswith("http"):
        return href
    if href.startswith("//"):
        return "https:" + href
    return host.rstrip("/") + "/" + href.lstrip("/")


def _is_video_format(url):
    low = (url or "").lower()
    return any(ext in low for ext in (".m3u8", ".mp4", ".ts"))


def _content_ok(text):
    if not text:
        return False
    t = text.strip()
    if len(t) < 300:
        return False
    # 好标记优先：正常页也带 CF JSD 信标 challenge-platform/scripts/jsd，
    # 先查坏标记会误杀 716.sol148.com/91porn.com 等可用域名（2027-01-02 实测）
    for good in ("view_video.php", "viewkey=", "strencode2", "strencode(", "player_one", "是真的"):
        if good in t:
            return True
    return False
    # 不能只看长度：ev.php 垃圾页 3.3k 也 >3000，会把主机切到坏域名连带搜索全空
    return False


async def _request_once(url, referer="", timeout=12):
    headers = {
        "User-Agent": UA,
        "Referer": referer or _state["host"],
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
        "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
        "Cookie": "language=cn_CN; over18=1; CLIPSHARE=1",
    }
    try:
        res = await OmniBox.request(url, {"method": "GET", "headers": headers, "timeout": timeout})
        status = int(res.get("statusCode") or 0)
        body = res.get("body")
        if isinstance(body, bytes):
            if body[:2] == b"\x1f\x8b":
                try:
                    body = gzip.decompress(body)
                except Exception:
                    pass
            elif body[:1] == b"\x78":
                try:
                    body = zlib.decompress(body)
                except Exception:
                    pass
            try:
                text = body.decode("utf-8")
            except Exception:
                text = body.decode("latin1", errors="ignore")
        else:
            text = str(body or "")
            if text[:2] == "\x1f\x8b" or text[:1] == "\x78":
                try:
                    raw = text.encode("latin1", errors="ignore")
                    text = (gzip.decompress(raw) if raw[:2] == b"\x1f\x8b" else zlib.decompress(raw)).decode("utf-8", errors="replace")
                except Exception:
                    pass
        return status, text
    except Exception as e:
        return -1, str(e)


async def _fetch(url, referer="", timeout=8):
    # 域名并行竞速：串行逐个试 9 域名×2 探测在用户网络慢/被拦时总耗时过百秒，
    # handler 超时即列表为空。并行首个内容合格者胜出，总预算约 timeout 秒。
    order = [_state["host"]] + [h for h in HOSTS if h != _state["host"]]
    targets = []
    for host in order:
        target = url
        replaced = False
        for old in HOSTS:
            if old in target:
                target = target.replace(old, host)
                replaced = True
                break
        if not replaced and not target.startswith("http"):
            target = host.rstrip("/") + "/" + target.lstrip("/")
        if target not in [t for _, t in targets]:
            targets.append((host, target))

    async def _one(host, target):
        code, text = await _request_once(target, referer=referer or host, timeout=timeout)
        return host, target, code, text

    tasks = [asyncio.ensure_future(_one(h, t)) for h, t in targets]
    try:
        pending = set(tasks)
        while pending:
            done, pending = await asyncio.wait(pending, return_when=asyncio.FIRST_COMPLETED)
            for task in done:
                try:
                    host, target, code, text = task.result()
                except Exception as e:
                    await OmniBox.log("warn", "[91porn][fetch] exc=%s" % type(e).__name__)
                    continue
                if code == 200 and _content_ok(text):
                    if host != _state["host"]:
                        _state["host"] = host
                        try:
                            await OmniBox.setCache("91porn_valid_host", host, 3600)
                        except Exception:
                            pass
                    _state["checked"] = True
                    return 200, text
                await OmniBox.log(
                    "warn",
                    "[91porn][fetch] url=%s status=%s len=%s" % (target[:90], code, len(text or "")),
                )
    finally:
        for task in tasks:
            if not task.done():
                task.cancel()
    return 404, ""


def _parse_video_items(html_text, host=None):
    vlist = []
    if not html_text:
        return vlist
    blocks = re.findall(
        r'<a[^>]*href=["\']([^"\']*view_video[^"\']*viewkey=[^"\']*)["\'][^>]*>(.*?)</a>',
        html_text,
        re.I | re.S,
    )
    seen = set()
    for href, inner in blocks:
        try:
            href = html_lib.unescape(href).strip()
            url = _abs_href(href, host)
            vk_m = re.search(r"viewkey=([a-zA-Z0-9]+)", url)
            v_id = vk_m.group(1) if vk_m else url
            if v_id in seen:
                continue
            title = ""
            t_m = re.search(
                r'<span[^>]*class=["\'][^"\']*video-title[^"\']*["\'][^>]*>(.*?)</span>',
                inner,
                re.I | re.S,
            )
            if t_m:
                title = _clean_text(t_m.group(1))
            if not title:
                t_m = re.search(r'(?:title|alt)=["\']([^"\']+)["\']', inner, re.I)
                if t_m:
                    title = _clean_text(t_m.group(1))
            if not title:
                # 2027-01-02 改版：分类页标题在 <div><bdi>标题</bdi></div>，无 video-title/alt
                t_m = re.search(r"<bdi[^>]*>(.*?)</bdi>", inner, re.I | re.S)
                if t_m:
                    title = _clean_text(t_m.group(1))
            if title:
                # 字体混淆的私用区字符不可读，去掉后为空则用占位名
                readable = re.sub(r"[\ue000-\uf8ff]", "", title).strip()
                title = readable if len(readable) >= 2 else ""
            if not title:
                title = "视频 %s" % v_id[:12]
            if any(kw in title.lower() for kw in _AD_TITLE_KEYWORDS):
                continue
            if any(kw in title for kw in _TITLE_BLOCKLIST):
                continue
            pic = ""
            p_m = re.search(r'<img[^>]*?\s(?:data-src|src)=["\']([^"\']+)["\']', inner, re.I)
            if p_m:
                pic = p_m.group(1)
            if pic and any(k in pic for k in ("loading", "blank", "default")):
                pic = ""
            pic = _abs_href(pic, host) if pic else ""
            duration = "未知"
            d_m = re.search(
                r'<span[^>]*class=["\'][^"\']*duration[^"\']*["\'][^>]*>(.*?)</span>',
                inner,
                re.I | re.S,
            )
            if d_m:
                duration = _clean_text(d_m.group(1)) or "未知"
            seen.add(v_id)
            vlist.append(
                {
                    "vod_id": url,
                    "vod_name": title,
                    "vod_pic": pic,
                    "vod_remarks": duration,
                }
            )
        except Exception:
            continue
    return vlist


def _parse_pagecount(html_text):
    try:
        nums = [int(x) for x in re.findall(r"(?:[?&]|&amp;)page=(\d+)", html_text or "")]
        if nums:
            return max(nums)
        return 1
    except Exception:
        return 1


def _extract_video_url_from_html(html):
    if not html:
        return None
    page_vid = None
    # 数字 VID 在 <div id=VID>1271751</div> / show_comments2.php?VID=1271751；
    # id=VID 的 value 是混淆 token，不能拿来匹配 mp4 路径里的数字 id
    vid_m = (
        re.search(r'id=["\']VID["\'][^>]*>\s*(\d+)\s*<', html)
        or re.search(r"show_comments2\.php\?VID=(\d+)", html)
        or re.search(r"thumb/(\d+)\.(?:jpg|png)", html)
    )
    if vid_m:
        page_vid = vid_m.group(1)

    for enc_str in re.findall(r'strencode2\((?:["\'])(.*?)(?:["\'])\)', html):
        try:
            decoded_tag = urllib.parse.unquote(enc_str)
        except Exception:
            continue
        src_m = re.search(r"src=['\"]([^'\"]+)['\"]", decoded_tag, re.I)
        if src_m:
            real_url = src_m.group(1).replace("&amp;", "&").strip()
            if _is_video_format(real_url):
                return real_url

    for m in re.finditer(
        r'strencode\(\s*(["\'])(.*?)\1\s*,\s*(["\'])(.*?)\3\s*,\s*(["\'])(.*?)\5\s*\)',
        html,
        re.S,
    ):
        decoded = _strencode_decode(m.group(2), m.group(4), m.group(6))
        src_m = re.search(r"src=['\"]([^'\"]+)['\"]", decoded, re.I)
        if src_m and _is_video_format(src_m.group(1)):
            return src_m.group(1).replace("&amp;", "&").strip()

    # 非注释的 <source src> 直出（注释里的旧线路域名多已失效，剔除）
    no_comment = re.sub(r"<!--.*?-->", "", html, flags=re.S)
    for src_m in re.finditer(r"<source[^>]+src=['\"]([^'\"]+)['\"]", no_comment, re.I):
        cand = src_m.group(1).replace("&amp;", "&").strip()
        if _is_video_format(cand):
            return cand

    ad_keywords = [
        "ad-i18n-dsp",
        "kwai.net",
        "googleads",
        "popads",
        "doubleclick",
        "analytics",
        "preview",
        "cover",
        "thumb",
        "poster",
    ]
    all_urls = re.findall(r'https?://[^\s"\'<>()]+\.(?:mp4|m3u8)[^\s"\'<>]*', html, re.I)
    clean_urls = []
    for u in all_urls:
        u_clean = u.replace("&amp;", "&").strip()
        if any(ad in u_clean.lower() for ad in ad_keywords):
            continue
        clean_urls.append(u_clean)

    for u_clean in clean_urls:
        low = u_clean.lower()
        if any(kw in low for kw in ("st=", "secure=", "token=", "get_file", "mp43")) or "e=" in low:
            if page_vid and page_vid not in u_clean:
                continue
            return u_clean
    for u_clean in clean_urls:
        if page_vid and page_vid in u_clean:
            return u_clean
    if not page_vid and clean_urls:
        return clean_urls[0]
    return None




def _is_login_gated(html):
    # 站点明示：最新视频仅限登录用户观看，游客可以观看 30 天前的视频。
    # 命中时详情页不下发 player/strencode2，换域名/UA/游客 cookie 都一样（2027-01-02 实测）。
    if not html:
        return False
    return "仅限登录用户观看" in html or "logged-in members only" in html


async def home(params, context):
    classes = [{"type_id": k, "type_name": v} for k, v in CLASS_MAP.items()]
    try:
        code, html = await _fetch(_state["host"] + "index.php")
        lst = _parse_video_items(html, _state["host"])
        if not lst:
            code, html = await _fetch(_state["host"] + "v.php?category=watch&viewtype=basic&page=1")
            lst = _parse_video_items(html, _state["host"])
        await OmniBox.log("info", "[91porn][home] host=%s list=%s" % (_state["host"], len(lst)))
        return {"class": classes, "list": lst}
    except Exception as e:
        await OmniBox.log("error", "[91porn][home] %s" % e)
        return {"class": classes, "list": []}


async def category(params, context):
    tid = str(params.get("categoryId") or params.get("tid") or "watch")
    pg = int(params.get("page") or params.get("pg") or 1)
    try:
        if tid == "top_m":
            url = "%sv.php?category=top&m=-1&viewtype=basic&page=%s" % (_state["host"], pg)
        else:
            url = "%sv.php?category=%s&viewtype=basic&page=%s" % (_state["host"], tid, pg)
        code, html = await _fetch(url)
        lst = _parse_video_items(html, _state["host"])
        pagecount = _parse_pagecount(html) or (pg + 1 if len(lst) >= 18 else pg)
        await OmniBox.log("info", "[91porn][category] tid=%s page=%s list=%s" % (tid, pg, len(lst)))
        return {"list": lst, "page": pg, "pagecount": pagecount, "total": pagecount * max(1, len(lst))}
    except Exception as e:
        await OmniBox.log("error", "[91porn][category] %s" % e)
        return {"list": [], "page": pg, "pagecount": 1, "total": 0}


async def search(params, context):
    key = str(params.get("keyword") or params.get("wd") or params.get("key") or "").strip()
    pg = int(params.get("page") or params.get("pg") or 1)
    if not key:
        return {"list": [], "page": pg, "pagecount": 0, "total": 0}
    try:
        encoded = urllib.parse.quote(key)
        url = (
            "%ssearch_result.php?search_id=%s&search_type=search_videos&min_duration=&page=%s"
            % (_state["host"], encoded, pg)
        )
        code, html = await _fetch(url)
        lst = _parse_video_items(html, _state["host"])
        pagecount = _parse_pagecount(html) or (pg + 1 if lst else pg)
        await OmniBox.log("info", "[91porn][search] kw=%s list=%s" % (key, len(lst)))
        return {"list": lst, "page": pg, "pagecount": pagecount, "total": pagecount * max(1, len(lst))}
    except Exception as e:
        await OmniBox.log("error", "[91porn][search] %s" % e)
        return {"list": [], "page": pg, "pagecount": 0, "total": 0}


async def detail(params, context):
    raw_id = params.get("videoId") or params.get("id") or params.get("ids") or ""
    if isinstance(raw_id, list):
        raw_id = raw_id[0] if raw_id else ""
    vod_id = str(raw_id).strip()
    if not vod_id:
        return {"list": []}
    detail_url = vod_id if vod_id.startswith("http") else _abs_href(vod_id)
    try:
        code, html = await _fetch(detail_url, referer=_state["host"])
        video_url = _extract_video_url_from_html(html)

        gated = _is_login_gated(html)
        if not video_url and not gated:
            # ev.php 拼凑地址现已 404（2027-01-02 实测数字 VID/viewkey 均 404），
            # 只在页面真给出 textarea 嵌入地址时试一次当前域名，不再全域名池盲试拖慢详情
            ev_m = re.search(r"<textarea[^>]*>\s*(https?://[^<]+/ev\.php\?VID=[^<\s]+)", html, re.I)
            if ev_m:
                try:
                    code, ev_html = await _request_once(
                        ev_m.group(1).strip(), referer=detail_url, timeout=10
                    )
                    if code == 200:
                        video_url = _extract_video_url_from_html(ev_html)
                except Exception:
                    pass

        if not video_url:
            video_url = detail_url
            await OmniBox.log(
                "warn",
                "[91porn][detail] 无直链 login_gated=%s len=%s url=%s"
                % (gated, len(html or ""), detail_url[:100]),
            )

        title = "未知标题"
        t_m = re.search(r"<title>(.*?)</title>", html, re.I | re.S)
        if t_m:
            title = _clean_text(t_m.group(1)).split("- 91porn")[0].strip() or "未知标题"

        pic = ""
        p_m = (
            re.search(
                r'<meta[^>]*property=["\']og:image["\'][^>]*content=["\']([^"\']+)["\']',
                html,
                re.I,
            )
            or re.search(r'poster=["\']([^"\']+)["\']', html, re.I)
        )
        if p_m:
            pic = _abs_href(p_m.group(1))

        duration = "未知"
        if m_dur := re.search(r"\d{2}:\d{2}:\d{2}|\d{2}:\d{2}", html):
            duration = m_dur.group(0)

        await OmniBox.log(
            "info",
            "[91porn][detail] direct=%s url=%s"
            % (_is_video_format(video_url), (video_url or "")[:80]),
        )
        return {
            "list": [
                {
                    "vod_id": vod_id,
                    "vod_name": title,
                    "vod_pic": pic,
                    "vod_remarks": duration,
                    "vod_content": title,
                    "vod_play_sources": [
                        {
                            "name": "91Porn",
                            "episodes": [
                                {
                                    "name": "网页（需登录）"
                                    if video_url == detail_url and gated
                                    else "高清",
                                    "playId": video_url,
                                }
                            ],
                        }
                    ],
                }
            ]
        }
    except Exception as e:
        await OmniBox.log("error", "[91porn][detail] %s" % e)
        return {"list": []}


async def play(params, context):
    play_id = str(params.get("playId") or params.get("url") or "").strip()
    if not play_id:
        return {"urls": [], "parse": 0, "header": {}}
    base = _state["host"].rstrip("/")
    headers = {"User-Agent": UA, "Referer": base + "/", "Origin": base}
    if _is_video_format(play_id):
        return {"urls": [{"name": "高清", "url": play_id}], "parse": 0, "header": headers}
    # 可能是详情页：再解析一次
    try:
        code, html = await _fetch(play_id, referer=base + "/")
        video_url = _extract_video_url_from_html(html)
        if video_url and _is_video_format(video_url):
            return {"urls": [{"name": "高清", "url": video_url}], "parse": 0, "header": headers}
        await OmniBox.log(
            "warn",
            "[91porn][play] 无直链网页兜底 login_gated=%s len=%s url=%s"
            % (_is_login_gated(html), len(html or ""), play_id[:100]),
        )
    except Exception as e:
        await OmniBox.log("warn", "[91porn][play] 解析异常 %s url=%s" % (e, play_id[:100]))
    return {"urls": [{"name": "网页", "url": play_id}], "parse": 1, "header": headers}


if __name__ == "__main__":
    run({"home": home, "category": category, "detail": detail, "search": search, "play": play})
