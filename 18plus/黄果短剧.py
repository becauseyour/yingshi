# -*- coding: utf-8 -*-
# @name 黄果短剧
# @version 1.0.0
# @downloadURL https://raw.githubusercontent.com/becauseyour/yingshi/main/18plus/黄果短剧.py
# @description 黄果短剧（OmniBox 适配版）：源自 FongMi v1.1.0，home/category/detail/search/play handler；不使用新版 SDK 已移除的方法
import re
import os
import json
import hmac
import base64
import hashlib
import gzip
import zlib
import urllib.parse
from urllib.parse import urlsplit

from spider_runner import OmniBox, run

TIMEOUT_MS = 0X1F40
PAGE_SIZE = 50
COUNT_RE = re.compile(r"共\s*\d+\s*(?:集|首|部|个|条|话|片段)|解析汇聚")


DX_P = 0xffffffff00000001000000000000000000000000ffffffffffffffffffffffff
DX_A = DX_P - 3
DX_GX = 0x6b17d1f2e12c4247f8bce6e563a440f277037d812deb33a0f4a13945d898c296
DX_GY = 0x4fe342e2fe1a7f9b8ee7eb4a7c0f9e162bce33576b315ececbb6406837bf51f5
DX_N = 0xffffffff00000000ffffffffffffffffbce6faada7179e84f3b9cac2fc632551
DX_SBOX = None


def dx_b64u(raw):
    encoded = base64.urlsafe_b64encode(raw)
    return encoded.rstrip(b"=").decode("utf-8")


def dx_ub64u(text):
    value = str(text or "")
    padded = value + "=" * (-len(value) % 4)
    return base64.urlsafe_b64decode(padded.encode("utf-8"))


def dx_point_add(p1, p2):
    if p1 is None:
        return p2
    if p2 is None:
        return p1
    x1 = p1[0]
    y1 = p1[1]
    x2 = p2[0]
    y2 = p2[1]
    if x1 == x2 and (y1 + y2) % DX_P == 0:
        return None
    if p1 == p2:
        slope = (3 * x1 * x1 + DX_A) * pow(2 * y1, DX_P - 2, DX_P) % DX_P
    else:
        slope = (y2 - y1) * pow((x2 - x1) % DX_P, DX_P - 2, DX_P) % DX_P
    x3 = (slope * slope - x1 - x2) % DX_P
    y3 = (slope * (x1 - x3) - y1) % DX_P
    return (x3, y3)


def dx_point_mul(scalar, point):
    result = None
    addend = point
    value = scalar
    while value:
        if value & 1:
            result = dx_point_add(result, addend)
        addend = dx_point_add(addend, addend)
        value >>= 1
    return result


def dx_gf_mul(a, b):
    result = 0
    left = a
    right = b
    while right:
        if right & 1:
            result ^= left
        if left & 0x80:
            left = ((left << 1) ^ 0x11b) & 0xff
        else:
            left = left << 1
        right >>= 1
    return result


def dx_sbox():
    global DX_SBOX
    if DX_SBOX is not None:
        return DX_SBOX
    exp_table = [0] * 512
    log_table = [0] * 256
    value = 1
    for i in range(255):
        exp_table[i] = value
        log_table[value] = i
        value = dx_gf_mul(value, 3)
    for i in range(255, 512):
        exp_table[i] = exp_table[i - 255]
    table = []
    for i in range(256):
        if i == 0:
            inverse = 0
        else:
            inverse = exp_table[255 - log_table[i]]
        mixed = inverse
        for shift in (1, 2, 3, 4):
            rotated = ((inverse << shift) | (inverse >> (8 - shift))) & 0xff
            mixed ^= rotated
        table.append((mixed ^ 0x63) & 0xff)
    DX_SBOX = table
    return table


def dx_aes_expand(key):
    sbox = dx_sbox()
    rcon = [1, 2, 4, 8, 16, 32, 64, 128, 27, 54, 108, 216, 171, 77]
    nk = len(key) // 4
    nr = nk + 6
    words = []
    for i in range(nk):
        words.append(list(key[4 * i:4 * i + 4]))
    for i in range(nk, 4 * (nr + 1)):
        temp = list(words[i - 1])
        if i % nk == 0:
            temp = [
                sbox[temp[1]] ^ rcon[i // nk - 1],
                sbox[temp[2]],
                sbox[temp[3]],
                sbox[temp[0]]
            ]
        elif nk > 6 and i % nk == 4:
            temp = [sbox[c] for c in temp]
        previous = words[i - nk]
        words.append([
            previous[0] ^ temp[0],
            previous[1] ^ temp[1],
            previous[2] ^ temp[2],
            previous[3] ^ temp[3]
        ])
    return words, nr


def dx_aes_block(words, nr, block):
    sbox = dx_sbox()
    state = []
    for r in range(4):
        row = []
        for c in range(4):
            row.append(block[4 * c + r])
        state.append(row)
    for c in range(4):
        for r in range(4):
            state[r][c] ^= words[c][r]
    for rnd in range(1, nr + 1):
        for r in range(4):
            for c in range(4):
                state[r][c] = sbox[state[r][c]]
        for r in range(4):
            state[r] = state[r][r:] + state[r][:r]
        if rnd < nr:
            for c in range(4):
                a0 = state[0][c]
                a1 = state[1][c]
                a2 = state[2][c]
                a3 = state[3][c]
                state[0][c] = dx_gf_mul(a0, 2) ^ dx_gf_mul(a1, 3) ^ a2 ^ a3
                state[1][c] = a0 ^ dx_gf_mul(a1, 2) ^ dx_gf_mul(a2, 3) ^ a3
                state[2][c] = a0 ^ a1 ^ dx_gf_mul(a2, 2) ^ dx_gf_mul(a3, 3)
                state[3][c] = dx_gf_mul(a0, 3) ^ a1 ^ a2 ^ dx_gf_mul(a3, 2)
        for c in range(4):
            for r in range(4):
                state[r][c] ^= words[rnd * 4 + c][r]
    out = bytearray()
    for c in range(4):
        for r in range(4):
            out.append(state[r][c])
    return bytes(out)


def dx_ghash(h_block, data):
    h_int = int.from_bytes(h_block, "big")
    y = 0
    for offset in range(0, len(data), 16):
        block = data[offset:offset + 16].ljust(16, b"\x00")
        y ^= int.from_bytes(block, "big")
        z = 0
        v = h_int
        for bit in range(128):
            if (y >> (127 - bit)) & 1:
                z ^= v
            if v & 1:
                v = (v >> 1) ^ 0xe1000000000000000000000000000000
            else:
                v >>= 1
        y = z
    return y.to_bytes(16, "big")


def dx_pad16(raw):
    return raw + b"\x00" * ((-len(raw)) % 16)


def dx_gcm_crypt(key, nonce, data):
    words, nr = dx_aes_expand(key)
    out = bytearray()
    counter = 2
    for offset in range(0, len(data), 16):
        counter_block = nonce + counter.to_bytes(4, "big")
        keystream = dx_aes_block(words, nr, counter_block)
        chunk = data[offset:offset + 16]
        for i in range(len(chunk)):
            out.append(chunk[i] ^ keystream[i])
        counter += 1
    return bytes(out), words, nr


def dx_gcm_tag(words, nr, nonce, ciphertext, aad):
    h_block = dx_aes_block(words, nr, b"\x00" * 16)
    lengths = (len(aad) * 8).to_bytes(8, "big") + (len(ciphertext) * 8).to_bytes(8, "big")
    hashed = dx_ghash(h_block, dx_pad16(aad) + dx_pad16(ciphertext) + lengths)
    j0 = nonce + b"\x00\x00\x00\x01"
    mask = dx_aes_block(words, nr, j0)
    tag = bytearray()
    for i in range(16):
        tag.append(hashed[i] ^ mask[i])
    return bytes(tag)


def dx_gcm_encrypt(key, nonce, plain, aad):
    ciphertext, words, nr = dx_gcm_crypt(key, nonce, plain)
    tag = dx_gcm_tag(words, nr, nonce, ciphertext, aad)
    return ciphertext + tag


def dx_gcm_decrypt(key, nonce, sealed, aad):
    ciphertext = sealed[:-16]
    tag = sealed[-16:]
    plain, words, nr = dx_gcm_crypt(key, nonce, ciphertext)
    expected = dx_gcm_tag(words, nr, nonce, ciphertext, aad)
    if not hmac.compare_digest(expected, tag):
        raise ValueError(("dx gc"+"m tag mismatch"))
    return plain


def dx_hkdf(ikm, salt, info):
    prk = hmac.new(salt, ikm, hashlib.sha256).digest()
    block = hmac.new(prk, info + b"\x01", hashlib.sha256).digest()
    return block[:32]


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
        self.siteName = "黄果短剧"
        self.siteUrl = ('https:'+'//huangguo-parser.yishengheqiu7679.workers.dev')
        self.siteHost = ("https://"+"huangguoai.io")
        self.hgKey = ("8"+"8f1f4f88de7eaf666233b1f4779dbab")
        self.brandName = "小七影视"
        self.brandActor = "小七 TG群: @tvshare23"
        self.brandDirector = "小七影视"
        self.lineName = "小七专线"
        self._ua = ('M'+'ozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/120 Safari/537.36')
        self.options = {}
        self.classesCache = None
        self.homeCache = None
        self.metaCache = {}
        self.sortFilter = [
            {
                "key": "sort",
                "name": "排序",
                "init": "latest",
                "value": [
                    {"n": "最新更新", "v": "latest"},
                    {"n": "当前热播", "v": "hot"},
                    {"n": "独家原创", "v": "original"},
                    {"n": "随机推荐", "v": "random"}
                ]
            }
        ]
        self.baseClasses = [
            (('a'+'i-duanju'), "AI短剧"),
            ("ai-manju", "AI漫剧"),
            ("rank:hot", "热播榜"),
            (("ran"+"k:recommend"), "推荐榜"),
            (('ran'+'k:potential'), "潜力榜"),
            ("chigua", "吃瓜·全部"),
            (('chigua:r'+'emen'), "吃瓜·热门"),
            (("chigua:"+"yuanchuang"), "吃瓜·AI原创")
        ]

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
        self.classesCache = None
        self.homeCache = None
        self.metaCache = {}
        return None

    def isVideoFormat(self, url):
        path = urlsplit(str(url or "")).path.lower()
        return path.endswith((".m3u8", ".mp4", ".flv", ".ts", ".mkv", ".mpd"))

    def manualVideoCheck(self):
        return False

    def destroy(self):
        self.options = {}
        self.classesCache = None
        self.homeCache = None
        self.metaCache = {}
        return None

    def _headers(self):
        return {
            ('User'+'-Agent'): self._ua,
            "Referer": self.siteUrl + "/",
            "Accept": ("applic"+"ation/json"),
            "X-HG-Key": self.hgKey
        }

    def _decode_body(self, resp):
        raw = resp.get("content") or b""
        if isinstance(raw, str):
            raw = raw.encode("utf-8", "ignore")
        resp_headers = resp.get("headers") or {}
        enc = ""
        if isinstance(resp_headers, dict):
            enc = resp_headers.get(("Content-"+"Encoding")) or resp_headers.get(('conte'+'nt-encoding')) or ""
            if isinstance(enc, list):
                enc = enc[0] if enc else ""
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
        return raw.decode("utf-8", errors="replace")

    async def _fetch(self, url, method="GET", body=None):
        for attempt in range(3):
            options = {"headers": self._headers(), "timeout": TIMEOUT_MS, "buffer": 3}
            if method == "POST":
                options["method"] = "POST"
                options["postType"] = "json"
                options["data"] = body or {}
            try:
                resp = (await self.net.req(url, options))
            except Exception:
                resp = None
            if resp is not None and not resp.get("error"):
                if int(resp.get("code") or 0) != 200:
                    return ""
                text = self._decode_body(resp)
                if text.strip():
                    return text
            if attempt < 2:
                try:
                    (await self.net.sleep(500))
                except Exception:
                    pass
        return ""

    async def _api(self, path, method="GET", body=None):
        text = (await self._fetch(self.siteUrl + path, method=method, body=body))
        if not text:
            return {}
        try:
            data = json.loads(text)
        except Exception:
            return {}
        if not isinstance(data, dict) or data.get("error"):
            return {}
        return data

    def _clean(self, s):
        if s is None:
            return ""
        out = re.sub(r"<[^>]+>", "", str(s))
        out = out.replace("&amp;", "&").replace("&quot;", '"').replace("&lt;", "<").replace("&gt;", ">")
        return re.sub(r"\s+", " ", out).strip()

    def _pic(self, u):
        u = str(u or "")
        if not u:
            return ""
        if re.match(r"^https?://", u, re.I):
            return self.siteUrl + ('/m'+'edia?url=') + urllib.parse.quote(u, safe="")
        if u.startswith("/"):
            return self.siteUrl + u
        return self.siteUrl + "/" + u

    def _tags(self, x, key):
        out = []
        val = x.get(key)
        if isinstance(val, list):
            for t in val:
                if isinstance(t, str) and t:
                    out.append(t)
        return out

    def _vod_card(self, x, cat_name):
        if not isinstance(x, dict):
            return None
        vid = str(x.get("vod_id") or x.get("id") or "")
        title = self._clean(x.get("vod_name") or x.get("title") or "")
        if not vid or not title:
            return None
        poster = self._pic(x.get("vod_pic") or x.get("cover") or "")
        self.metaCache[vid] = {"pic": poster, "cat": cat_name or ""}
        return {
            "vod_id": vid,
            "vod_name": title,
            "vod_pic": poster,
            ("vod_"+"remarks"): format_remarks(self.brandName, self._clean(x.get(('v'+'od_remarks')) or "")),
            "style": {"type": "rect", "ratio": 0.75}
        }

    def _site_card(self, x):
        if not isinstance(x, dict):
            return None
        vid = str(x.get("id") or "")
        title = self._clean(x.get("title") or "")
        if not vid or not title:
            return None
        poster = self._pic(x.get("cover") or "")
        try:
            eps = int(x.get(("epi"+"sode_count")) or 0)
        except Exception:
            eps = 0
        remarks = ""
        if eps > 0:
            remarks = ("全" + str(eps) + "集") if x.get(("is_fi"+"nished")) else ("更新至" + str(eps) + "集")
        if x.get("score"):
            remarks = (remarks + " · " + str(x.get("score")) + "分") if remarks else (str(x.get("score")) + "分")
        self.metaCache[vid] = {"pic": poster, "cat": ""}
        return {
            "vod_id": vid,
            "vod_name": title,
            "vod_pic": poster,
            ('vod_re'+'marks'): format_remarks(self.brandName, remarks),
            "style": {"type": "rect", "ratio": 0.75}
        }

    def _post_card(self, x):
        if not isinstance(x, dict):
            return None
        pid = str(x.get("id") or "")
        title = self._clean(x.get("title") or "")
        if not pid or not title:
            return None
        poster = self._pic(x.get("cover") or "")
        created = self._clean(x.get(("created_"+"at")) or "")
        self.metaCache[("a"+"rchives_") + pid] = {"pic": poster, "created": created}
        return {
            "vod_id": ('a'+'rchives_') + pid,
            "vod_name": title,
            "vod_pic": poster,
            ('v'+'od_remarks'): format_remarks(self.brandName, created if created else "吃瓜"),
            "style": {"type": "rect", "ratio": 2.03}
        }

    def _topic_short(self, title):
        t = str(title or "")
        for suf in ("AI成人短剧专辑", "AI短剧专辑", "AI成人漫剧专辑", "AI漫剧专辑", "专辑", "专题"):
            if t.endswith(suf):
                t = t[: -len(suf)]
                break
        t = t.replace("AI", "").replace("成人", "")
        t = re.sub(r"短剧|漫剧", "", t)
        if not t:
            t = str(title or "").replace("AI", "")
        return t[:10]

    async def _classes(self):
        if self.classesCache is not None:
            return self.classesCache
        classes = [{"type_id": cid, ("typ"+"e_name"): name} for cid, name in self.baseClasses]
        filters = {('ai-'+'duanju'): self.sortFilter, "ai-manju": self.sortFilter}
        data = (await self._api(('/api/top'+'ics')))
        topics = data.get("list") if isinstance(data.get("list"), list) else []
        for it in topics:
            if not isinstance(it, dict) or not it.get("vod_id"):
                continue
            vid = str(it["vod_id"])
            if not vid.startswith("topic_"):
                continue
            slug = vid[6:]
            if not slug:
                continue
            tid = "topic:" + slug
            classes.append({"type_id": tid, ("type_na"+"me"): "专题·" + self._topic_short(it.get("vod_name") or "")})
        self.classesCache = (classes, filters)
        return self.classesCache

    def _page_num(self, pg):
        try:
            page = int(pg)
        except Exception:
            page = 1
        return page if page >= 1 else 1

    def _empty(self, page):
        return {"list": [], "page": page, ('page'+'count'): 1, "limit": PAGE_SIZE, "total": 0}

    def _exact_result(self, items, page, pagecount, total):
        if not items:
            return self._empty(page)
        try:
            pc = int(pagecount or 0)
        except Exception:
            pc = 0
        try:
            tt = int(total or 0)
        except Exception:
            tt = 0
        if pc < page:
            pc = page
        return {"list": items, "page": page, ("pageco"+"unt"): pc, "limit": PAGE_SIZE, "total": tt}

    async def homeContent(self, filter=False):
        classes, filters = (await self._classes())
        result = {"class": classes}
        if filter:
            result["filters"] = filters
        return result

    async def homeVideoContent(self):
        if self.homeCache is not None:
            return {"list": self.homeCache}
        cards = []
        data = (await self._api("/api/all"))
        secs = data.get("sections") if isinstance(data.get("sections"), dict) else {}
        rec = secs.get(("recommen"+"d")) if isinstance(secs.get(('recom'+'mend')), dict) else {}
        if isinstance(rec.get("list"), list):
            cards = rec["list"]
        if not cards:
            f = (await self._api(('/a'+'pi/category/ai-duanju?page=1&size=') + str(PAGE_SIZE) + ("&sor"+"t=latest")))
            if isinstance(f.get("list"), list):
                cards = f["list"]
        items = []
        seen = set()
        for raw in cards:
            card = self._vod_card(raw, "")
            if card and card["vod_id"] not in seen:
                seen.add(card["vod_id"])
                items.append(card)
        self.homeCache = items
        return {"list": items}

    async def categoryContent(self, tid, pg, filter, extend):
        page = self._page_num(pg)
        cid = str(tid or "")
        items = []
        pagecount = 1
        total = 0
        if cid in (('a'+'i-duanju'), "ai-manju"):
            sort = "latest"
            if isinstance(extend, dict):
                raw = str(extend.get("sort") or "")
                if raw in ("latest", "hot", "original", "random"):
                    sort = raw
            cat_name = "AI短剧" if cid == ("ai-"+"duanju") else "AI漫剧"
            d = (await self._api(("/api/"+"category/") + cid + "?page=" + str(page) + "&size=" + str(PAGE_SIZE) + "&sort=" + sort))
            for raw in d.get("list") or []:
                card = self._vod_card(raw, cat_name)
                if card:
                    items.append(card)
            pagecount = d.get(('pageco'+'unt'))
            total = d.get("total")
        elif cid.startswith("rank:"):
            kind = cid[5:]
            if kind in ("hot", ("recommen"+"d"), ("p"+"otential")) and page <= 1:
                r = (await self._api(('/'+'api/ranks/') + kind + ('?'+'page=1&size=') + str(PAGE_SIZE)))
                for raw in r.get("list") or []:
                    card = self._vod_card(raw, "")
                    if card:
                        items.append(card)
                pagecount = 1
                total = r.get("total")
        elif cid.startswith("topic:"):
            slug = cid[6:]
            if slug and page <= 1:
                t = (await self._api(("/ap"+"i/topics?slug=") + urllib.parse.quote(slug, safe="") + ('&pa'+'ge=1&size=') + str(PAGE_SIZE)))
                for raw in t.get("list") or []:
                    card = self._vod_card(raw, "")
                    if card:
                        items.append(card)
                pagecount = 1
                total = t.get("total")
        elif cid.startswith("chigua"):
            cate = "all"
            if cid == ('chigua:r'+'emen'):
                cate = "remen"
            elif cid == ("chigua:"+"yuanchuang"):
                cate = ('yuan'+'chuang')
            elif cid != "chigua":
                cate = ""
            if cate:
                p = (await self._api(("/api/s"+"ite/posts?cate=") + cate + "&page=" + str(page) + "&size=" + str(PAGE_SIZE)))
                pdata = p.get("data") if isinstance(p.get("data"), dict) else {}
                for raw in pdata.get("items") or []:
                    card = self._post_card(raw)
                    if card:
                        items.append(card)
                pagination = pdata.get(("paginati"+"on")) if isinstance(pdata.get(('pagin'+'ation')), dict) else {}
                pagecount = pagination.get("pages")
                total = pagination.get("total")
        return self._exact_result(items, page, pagecount, total)

    async def searchContent(self, key, quick, pg="1"):
        page = self._page_num(pg)
        keyword = self._clean(key or "")
        if not keyword:
            return self._empty(page)
        items = []
        pagecount = 1
        total = 0
        s = (await self._api(('/a'+'pi/site/search?q=') + urllib.parse.quote(keyword, safe="") + "&page=" + str(page) + "&size=" + str(PAGE_SIZE)))
        sdata = s.get("data") if isinstance(s.get("data"), dict) else {}
        for raw in sdata.get("items") or []:
            card = self._site_card(raw)
            if card:
                items.append(card)
        pagination = sdata.get(("pagi"+"nation")) if isinstance(sdata.get(('p'+'agination')), dict) else {}
        pagecount = pagination.get("pages")
        total = pagination.get("total")
        if not items and page == 1:
            w = (await self._api(("/ap"+"i/search/") + urllib.parse.quote(keyword, safe="") + ("?page"+"=1&size=") + str(PAGE_SIZE)))
            for raw in w.get("list") or []:
                card = self._vod_card(raw, "")
                if card:
                    items.append(card)
            pagecount = w.get(('pageco'+'unt'))
            total = w.get("total")
        return self._exact_result(items, page, pagecount, total)

    def _brand_block(self):
        rule = ""
        for _ in range(28):
            rule += "━"
        return [
            "小七影视交流群: @tvshare23",
            "当前主站: %s" % self.siteUrl,
            rule
        ]

    def _summary_field(self, value):
        text = re.sub(r"\s+", " ", str(value or "")).strip()
        return text.replace("导演", "导·演")

    def _clean_intro(self, raw):
        lines = []
        for line in str(raw or "").splitlines():
            t = re.sub(r"\s+", " ", line).strip()
            if not t:
                continue
            if "导演" in t:
                continue
            if COUNT_RE.search(t):
                continue
            lines.append(t)
        body = re.sub(r"\s+", " ", " ".join(lines)).strip()
        if not body:
            return ""
        if "导演" in body or COUNT_RE.search(body):
            return ""
        return body

    def _structured_body(self, parts):
        clean = []
        for p in parts:
            t = self._summary_field(p)
            if t:
                clean.append(t)
        body = " · ".join(clean)
        while body and ("导演" in body or COUNT_RE.search(body)):
            segs = body.split(" · ")
            kept = [s for s in segs if "导演" not in s and not COUNT_RE.search(s)]
            if len(kept) == len(segs):
                break
            body = " · ".join(kept)
        if "导演" in body or COUNT_RE.search(body):
            return ""
        return body

    def _content(self, intro_raw, parts):
        lines = self._brand_block()
        body = self._clean_intro(intro_raw)
        if not body:
            body = self._structured_body(parts)
        if body:
            lines.append(body)
        return "\n".join(lines)


    async def _dx_post(self, payload):
        headers = {
            ("User-Age"+"nt"): self._ua,
            "Referer": self.siteHost + "/",
            "Origin": self.siteHost,
            ("C"+"ontent-Type"): ('a'+'pplication/json'),
            "Accept": ('a'+'pplication/json')
        }
        options = {
            "headers": headers,
            "timeout": TIMEOUT_MS,
            "buffer": 3,
            "method": "POST",
            "postType": "json",
            "data": payload
        }
        resp = (await self.net.req(self.siteHost + ("/ap"+"i/playback/request"), options))
        if resp is None or resp.get("error"):
            return {}
        if int(resp.get("code") or 0) != 200:
            return {}
        text = self._decode_body(resp)
        try:
            data = json.loads(text)
        except Exception:
            return {}
        return data if isinstance(data, dict) else {}

    async def _dx_call(self, path):
        private = int.from_bytes(os.urandom(32), "big") % (DX_N - 1) + 1
        public = dx_point_mul(private, (DX_GX, DX_GY))
        public_raw = b"\x04" + public[0].to_bytes(32, "big") + public[1].to_bytes(32, "big")
        hello = (await self._dx_post({
            "v": 1,
            "type": "hello",
            ('cli'+'ent_pub'): dx_b64u(public_raw)
        }))
        if hello.get("v") != 1 or hello.get("type") != "hello":
            return {}
        server_raw = dx_ub64u(hello.get(('server_p'+'ub')) or "")
        if len(server_raw) != 65 or server_raw[0] != 4:
            return {}
        server_point = (
            int.from_bytes(server_raw[1:33], "big"),
            int.from_bytes(server_raw[33:65], "big")
        )
        shared_point = dx_point_mul(private, server_point)
        if shared_point is None:
            return {}
        shared = shared_point[0].to_bytes(32, "big")
        salt = dx_ub64u(hello.get("salt") or "")
        info = "\n".join([
            ("dx150-e"+"dge-v1"),
            "playback",
            str(hello.get("site") or ""),
            str(hello.get("kid") or ""),
            str(hello.get("sid") or "")
        ])
        request_key = dx_hkdf(shared, salt, (info + "\nreq").encode("utf-8"))
        response_key = dx_hkdf(shared, salt, (info + "\nres").encode("utf-8"))
        seq = 1
        ts = int(hello.get(('serv'+'er_time')) or 0)
        packet = {
            "method": "POST",
            "path": path,
            "body": base64.b64encode(b"{}").decode("utf-8"),
            ("conten"+"t_type"): ("applicat"+"ion/json"),
            ('visit'+'or_id'): ""
        }
        plain = json.dumps({"request": packet}).encode("utf-8")
        nonce = b"\x00" * 8 + seq.to_bytes(4, "big")
        aad_request = ("%s\nreq\n%d\n%d" % (info, seq, ts)).encode("utf-8")
        sealed = dx_gcm_encrypt(request_key, nonce, plain, aad_request)
        response = (await self._dx_post({
            "v": 1,
            "type": "call",
            "kid": hello.get("kid"),
            "sid": hello.get("sid"),
            "seq": seq,
            "ts": ts,
            ('ci'+'phertext'): dx_b64u(sealed)
        }))
        if not response.get(("ciph"+"ertext")):
            return {}
        aad_response = ("%s\nres\n%d\n%d" % (info, seq, ts)).encode("utf-8")
        inner_raw = dx_gcm_decrypt(
            response_key,
            nonce,
            dx_ub64u(response.get(('c'+'iphertext')) or ""),
            aad_response
        )
        inner = json.loads(inner_raw.decode("utf-8"))
        if int(inner.get("status") or 0) != 200:
            return {}
        body = base64.b64decode(str(inner.get("body") or "")).decode("utf-8")
        data = json.loads(body)
        return data if isinstance(data, dict) else {}

    async def _dx_data(self, path):
        try:
            result = (await self._dx_call(path))
        except Exception:
            return {}
        data = result.get("data")
        return data if isinstance(data, dict) else {}

    def _dx_cdn_headers(self, data):
        headers = {}
        cdn = data.get("cdn") if isinstance(data.get("cdn"), dict) else {}
        auth_key = str(cdn.get("authKey") or "")
        auth_value = str(cdn.get(("aut"+"hValue")) or "")
        if auth_key and auth_value:
            headers[auth_key] = auth_value
        return headers

    async def _dx_play_drama(self, vid, ep):
        path = ("/api/"+"videos/") + urllib.parse.quote(str(vid), safe="")
        path += ('/episo'+'des/') + urllib.parse.quote(str(ep), safe="") + ("/playbac"+"k")
        data = (await self._dx_data(path))
        streams = data.get("streams") if isinstance(data.get("streams"), dict) else {}
        url = str(streams.get("main") or streams.get("preview") or "")
        if url.startswith("http"):
            return url, self._dx_cdn_headers(data)
        return "", {}

    async def _dx_post_videos(self, pid):
        path = ("/"+"api/posts/") + urllib.parse.quote(str(pid), safe="") + ('/'+'playback')
        data = (await self._dx_data(path))
        out = []
        vids = data.get("videos") if isinstance(data.get("videos"), list) else []
        for i, v in enumerate(vids):
            if not isinstance(v, dict) or not v.get("url"):
                continue
            try:
                idx = int(v.get("index")) if v.get("index") is not None else i
            except Exception:
                idx = i
            out.append({
                "index": idx,
                "url": str(v["url"]),
                "headers": self._dx_cdn_headers(data)
            })
        return out

    async def _post_videos(self, pid):
        direct = (await self._dx_post_videos(pid))
        if direct:
            return direct
        d = (await self._api(('/'+'api/site/posts/') + urllib.parse.quote(str(pid), safe="") + ("/pl"+"ayback"), method="POST", body={}))
        data = d.get("data") if isinstance(d.get("data"), dict) else {}
        out = []
        vids = data.get("videos") if isinstance(data.get("videos"), list) else []
        for i, v in enumerate(vids):
            if not isinstance(v, dict) or not v.get("url"):
                continue
            try:
                idx = int(v.get("index")) if v.get("index") is not None else i
            except Exception:
                idx = i
            out.append({"index": idx, "url": str(v["url"])})
        return out

    async def _post_detail(self, pid):
        d = (await self._api(('/ap'+'i/site/posts/') + urllib.parse.quote(str(pid), safe="")))
        data = d.get("data")
        if isinstance(data, dict):
            return data, ""
        return None, str(d.get("msg") or "")

    async def _detail_post(self, item_id):
        pid = item_id[9:]
        data = (await self._api(('/api/det'+'ail/') + urllib.parse.quote(item_id, safe="")))
        lst = data.get("list") if isinstance(data.get("list"), list) else []
        x = lst[0] if lst else None
        if not isinstance(x, dict):
            raise RuntimeError("黄果短剧吃瓜详情接口异常")
        title = self._clean(x.get("vod_name") or "")
        if not title:
            raise RuntimeError("黄果短剧吃瓜详情无标题，接口异常")
        meta = self.metaCache.get(item_id) or {}
        poster = self._pic(x.get("vod_pic") or "") or meta.get("pic") or ""
        episodes = []
        vids = (await self._post_videos(pid))
        for i, v in enumerate(vids):
            val = json.dumps({"pid": pid, "idx": v["index"]}, ensure_ascii=False)
            episodes.append("视频" + str(i + 1) + "$" + val)
        if not episodes:
            pd, pd_msg = (await self._post_detail(pid))
            if pd is None and "不存在" in pd_msg:
                raise ValueError("未找到该视频")
            if pd:
                own = str(pd.get(("video_u"+"rl")) or "")
                if re.match(r"^https?:", own, re.I):
                    val = json.dumps({"pid": pid, "idx": 0, "via": ('vide'+'o_url')}, ensure_ascii=False)
                    episodes.append("第1集$" + val)
                else:
                    m = re.search(r"/video/(\d+)/", str(pd.get("content") or ""))
                    if m:
                        val = json.dumps({"vid": m.group(1), "ep": "1", "via": "bridge"}, ensure_ascii=False)
                        episodes.append("第1集$" + val)
        if not episodes:
            raise RuntimeError("黄果短剧吃瓜帖无可播视频，接口异常")
        created = meta.get("created") or ""
        status_text = created or self._clean(x.get(("vod_re"+"marks")) or "") or "吃瓜"
        parts = [
            "标题：%s" % title,
            "分类：吃瓜",
            "片源：%s" % self.lineName,
            "编号：%s" % item_id
        ]
        vod = {
            "vod_id": item_id,
            "vod_name": title,
            "vod_pic": poster,
            "vod_bg": poster,
            ("vod_back"+"ground"): poster,
            ('vod_b'+'anner'): poster,
            ('vo'+'d_remarks'): format_remarks(self.brandName, status_text),
            ("vod_"+"actor"): self.brandActor,
            ('v'+'od_director'): self.brandDirector,
            ("vod"+"_content"): self._content("", parts),
            ("vod_p"+"lay_from"): self.lineName,
            ('vod_pl'+'ay_url'): "#".join(episodes),
            "style": {"type": "rect", "ratio": 2.03}
        }
        return {"list": [vod]}

    async def _detail(self, video_id):
        item_id = str(video_id or "")
        if not item_id:
            raise ValueError("未找到该视频")
        if item_id.startswith(("archives"+"_")):
            return (await self._detail_post(item_id))
        data = (await self._api(("/"+"api/detail/") + urllib.parse.quote(item_id, safe="")))
        lst = data.get("list") if isinstance(data.get("list"), list) else []
        x = lst[0] if lst else None
        if not isinstance(x, dict):
            raise RuntimeError("黄果短剧详情接口异常")
        title = self._clean(x.get("vod_name") or "")
        if not title:
            raise RuntimeError("黄果短剧详情无标题，接口异常")
        meta = self.metaCache.get(item_id) or {}
        poster = self._pic(x.get("vod_pic") or "") or meta.get("pic") or ""
        if title == item_id and not poster:
            raise ValueError("未找到该视频")
        remarks = self._clean(x.get(('v'+'od_remarks')) or "")
        desc = x.get("vod_desc") or x.get(('d'+'escription')) or ""
        cat_name = meta.get("cat") or ""
        genres = self._tags(x, "vod_tags")
        episodes = []
        eps = x.get("episodes") if isinstance(x.get("episodes"), list) else []
        for i, ep in enumerate(eps):
            if not isinstance(ep, dict):
                continue
            num = str(ep.get("ep") or (i + 1))
            name = self._clean(ep.get("title") or ("第" + num + "集"))
            name = name.replace("$", "").replace("#", "").strip() or ("第" + num + "集")
            val = json.dumps({"vid": item_id, "ep": num}, ensure_ascii=False)
            episodes.append(name + "$" + val)
        if not episodes:
            raise RuntimeError("黄果短剧详情无选集，接口异常")
        parts = ["标题：%s" % title]
        if cat_name:
            parts.append("分类：%s" % cat_name)
        parts.append("片源：%s" % self.lineName)
        parts.append("编号：%s" % item_id)
        vod = {
            "vod_id": item_id,
            "vod_name": title,
            "vod_pic": poster,
            "vod_bg": poster,
            ("vod"+"_background"): poster,
            ('vod'+'_banner'): poster,
            ('vod_rema'+'rks'): format_remarks(self.brandName, remarks),
            ("vod_act"+"or"): self.brandActor,
            ('vod_'+'director'): self.brandDirector,
            ("vod_co"+"ntent"): self._content(desc, parts),
            ("vod_play"+"_from"): self.lineName,
            ('vod_p'+'lay_url'): "#".join(episodes),
            "style": {"type": "rect", "ratio": 0.75}
        }
        if genres:
            vod[('vo'+'d_class')] = ",".join(genres)
        if x.get("vod_year"):
            vod["vod_year"] = str(x["vod_year"])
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

    async def _resolve_post(self, pid, idx):
        vids = (await self._post_videos(pid))
        picked = None
        for v in vids:
            if v["index"] == idx:
                picked = v
                break
        if picked is None and vids:
            picked = vids[idx] if 0 <= idx < len(vids) else vids[0]
        if picked and picked.get("url"):
            return picked["url"], picked.get("headers") or {}
        pd, pd_msg = (await self._post_detail(pid))
        if pd:
            own = str(pd.get(("vide"+"o_url")) or "")
            if re.match(r"^https?:", own, re.I):
                return own, {}
            m = re.search(r"/video/(\d+)/", str(pd.get("content") or ""))
            if m:
                d = (await self._api(('/'+'api/play?url=') + urllib.parse.quote(m.group(1), safe="") + "&ep=1"))
                if d.get("url"):
                    return str(d["url"]), {}
        return "", {}

    def _play_result(self, url, headers):
        path = urlsplit(str(url or "")).path.lower()
        result = {"parse": 0, "url": url, "header": headers}
        if not path.endswith((".m3u8", ".mp4", ".flv", ".ts")):
            result["format"] = "hls"
        return result

    async def playerContent(self, flag, id, vipFlags):
        if not isinstance(vipFlags, list):
            vipFlags = []
        vid = ""
        ep = ""
        pid = ""
        idx = 0
        try:
            data = json.loads(id)
            if isinstance(data, dict):
                vid = str(data.get("vid") or "")
                ep = str(data.get("ep") or "")
                pid = str(data.get("pid") or "")
                try:
                    idx = int(data.get("idx") or 0)
                except Exception:
                    idx = 0
        except Exception:
            pass
        headers = {("Use"+"r-Agent"): self._ua, "Referer": self.siteHost + "/"}
        url = ""
        extra_headers = {}
        if vid and ep:
            url, extra_headers = (await self._dx_play_drama(vid, ep))
            if not url:
                d = (await self._api(("/api/"+"play?url=") + urllib.parse.quote(vid, safe="") + "&ep=" + urllib.parse.quote(ep, safe="")))
                url = str(d.get("url") or "")
        elif pid:
            url, extra_headers = (await self._resolve_post(pid, idx))
        headers.update(extra_headers)
        if url.startswith("http"):
            return self._play_result(url, headers)
        return {"parse": 1, "playUrl": "", "url": "", "header": headers, "msg": "播放地址解析失败"}

    def action(self, action):
        return {"msg": "ok"}

    def liveContent(self, url=""):
        return ""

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
        await _log("info", "[huangguo] [home] from=%s" % (context or {}).get("from", "web"))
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
        await _log("error", "[huangguo] [home] 失败: %s" % e)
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
        await _log("info", "[huangguo] [category] categoryId=%s, page=%s" % (tid, page))
        result = await _maybe_await(sp.categoryContent(tid, str(page), True, _filters(p)))
        return _normalize_page(result, page)
    except Exception as e:
        await _log("error", "[huangguo] [category] 失败: %s" % e)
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
        await _log("info", "[huangguo] [detail] videoId=%s" % ids[0])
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
        await _log("error", "[huangguo] [detail] 失败: %s" % e)
        return {"list": []}


async def search(params, context):
    page = _page(params)
    try:
        sp = _get_spider()
        p = params or {}
        keyword = str(p.get("keyword") or p.get("wd") or p.get("key") or "").strip()
        if not keyword:
            return {"list": [], "page": page, "pagecount": 0, "total": 0}
        await _log("info", "[huangguo] [search] keyword=%s, page=%s" % (keyword, page))
        result = await _maybe_await(sp.searchContent(keyword, False, str(page)))
        return _normalize_page(result, page)
    except Exception as e:
        await _log("error", "[huangguo] [search] 失败: %s" % e)
        return {"list": [], "page": page, "pagecount": 0, "total": 0}


async def play(params, context):
    p = params or {}
    flag = str(p.get("flag") or p.get("source") or "play")
    try:
        sp = _get_spider()
        play_id = str(p.get("playId") or p.get("id") or p.get("url") or "")
        if not play_id:
            raise ValueError("playId 不能为空")
        await _log("info", "[huangguo] [play] playId=%s, flag=%s" % (play_id[:80], flag))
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
        await _log("error", "[huangguo] [play] 失败: %s" % e)
        return {"urls": [], "flag": flag, "header": {}, "parse": 0}


if __name__ == "__main__":
    run({"home": home, "category": category, "detail": detail, "search": search, "play": play})
