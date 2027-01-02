# -*- coding: utf-8 -*-
# @name 官方聚合
# @version 1.0.1
# @downloadURL https://raw.githubusercontent.com/becauseyour/yingshi/main/电影电视/官方聚合.py
# @description 官方聚合（OmniBox 适配版）：源自 FongMi v2.0.0，home/category/detail/search/play handler；不使用新版 SDK 已移除的方法
import base64
import gzip
import hashlib
import hmac
import json
import os
import re
import time
from html import unescape
from urllib.parse import quote
from urllib.parse import unquote
from urllib.parse import urljoin
from urllib.parse import urlparse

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


UA = (
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
    "AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/126.0.0.0 Safari/537.36"
)
TIMEOUT_MS = 0X1F40
PAGE_SIZE = 30



ENTRY_ORIGIN = ("https"+"://aibox.eu.org")
ENTRY_HOST = ('aibox.'+'eu.org')
RELAY_UA = (
    "Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) "
    "AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 "
    "Mobile/15E148 Safari/604.1"
)
DESKTOP_UA = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/131.0.0.0 Safari/537.36"
)
PREFIX_TTL = 600
PLAYLIST_TTL = 1_800
RESULT_TTL = 1_800
HEALTH_TTL = 0X708
MAIN_TIMEOUT_MS = 8000
AUX_TIMEOUT_MS = 4000
SEG_TIMEOUT_MS = 8000
LINE_ORDER = ["aibox", "789", "wsyzy"]


def _b64url(raw):
    text = base64.b64encode(raw).decode("ascii")
    return text.replace("+", "-").replace("/", "_").rstrip("=")


def _b64_decode_text(value):
    text = str(value or "").strip()
    text = text.replace("-", "+").replace("_", "/")
    pad = len(text) % 4
    if pad:
        text += "=" * (4 - pad)
    return base64.b64decode(text).decode("utf-8", "ignore")


def _hkdf_sha256(ikm, salt, info, length):
    if not salt:
        salt = bytes(32)
    prk = hmac.new(salt, ikm, hashlib.sha256).digest()
    out = b""
    block = b""
    counter = 1
    while len(out) < length:
        block = hmac.new(
            prk, block + info + bytes([counter]), hashlib.sha256
        ).digest()
        out += block
        counter += 1
    return out[:length]


_P256_P = int(
    ('f'+'fffffff00000001000000000000000000000000ffffffffffffffffffffffff'),
    16
)
_P256_A = _P256_P - 3
_P256_B = int(
    ("5ac"+"635d8aa3a93e7b3ebbd55769886bc651d06b0cc53b0f63bce3c3e27d2604b"),
    16
)
_P256_GX = int(
    ('6b1'+'7d1f2e12c4247f8bce6e563a440f277037d812deb33a0f4a13945d898c296'),
    16
)
_P256_GY = int(
    ('4fe342e2'+'fe1a7f9b8ee7eb4a7c0f9e162bce33576b315ececbb6406837bf51f5'),
    16
)
_P256_N = int(
    ("fffffff"+"f00000000ffffffffffffffffbce6faada7179e84f3b9cac2fc632551"),
    16
)


def _p256_jac_double(point):
    x, y, z = point
    if z == 0 or y == 0:
        return (0, 1, 0)
    y2 = y * y % _P256_P
    s = 4 * x * y2 % _P256_P
    z2 = z * z % _P256_P
    m = (3 * (x - z2) * (x + z2)) % _P256_P
    x3 = (m * m - 2 * s) % _P256_P
    y3 = (m * (s - x3) - 8 * y2 * y2) % _P256_P
    z3 = 2 * y * z % _P256_P
    return (x3, y3, z3)


def _p256_jac_add(p1, p2):
    x1, y1, z1 = p1
    x2, y2, z2 = p2
    if z1 == 0:
        return p2
    if z2 == 0:
        return p1
    z1z1 = z1 * z1 % _P256_P
    z2z2 = z2 * z2 % _P256_P
    u1 = x1 * z2z2 % _P256_P
    u2 = x2 * z1z1 % _P256_P
    s1 = y1 * z2 % _P256_P * z2z2 % _P256_P
    s2 = y2 * z1 % _P256_P * z1z1 % _P256_P
    if u1 == u2:
        if s1 != s2:
            return (0, 1, 0)
        return _p256_jac_double(p1)
    h = (u2 - u1) % _P256_P
    r = (s2 - s1) % _P256_P
    h2 = h * h % _P256_P
    h3 = h * h2 % _P256_P
    x3 = (r * r - h3 - 2 * u1 * h2) % _P256_P
    y3 = (r * (u1 * h2 - x3) - s1 * h3) % _P256_P
    z3 = h * z1 % _P256_P * z2 % _P256_P
    return (x3, y3, z3)


def _p256_mul(scalar, point):
    result = (0, 1, 0)
    addend = (point[0], point[1], 1)
    value = scalar
    while value:
        if value & 1:
            result = _p256_jac_add(result, addend)
        addend = _p256_jac_double(addend)
        value >>= 1
    if result[2] == 0:
        return None
    z_inv = pow(result[2], -1, _P256_P)
    z_inv2 = z_inv * z_inv % _P256_P
    x = result[0] * z_inv2 % _P256_P
    y = result[1] * z_inv2 % _P256_P * z_inv % _P256_P
    return (x, y)


def _p256_parse_pub(raw):
    data = bytes(raw)
    if len(data) != 65 or data[0] != 4:
        raise ValueError(('bad '+'public key'))
    x = int.from_bytes(data[1:33], "big")
    y = int.from_bytes(data[33:65], "big")
    if x >= _P256_P or y >= _P256_P:
        raise ValueError(("public"+" key coordinate out of range"))
    if (y * y - (x * x * x + _P256_A * x + _P256_B)) % _P256_P != 0:
        raise ValueError(("public k"+"ey not on curve"))
    return (x, y)


def _gen_keypair():
    while True:
        private = int.from_bytes(os.urandom(32), "big") % _P256_N
        if private:
            break
    point = _p256_mul(private, (_P256_GX, _P256_GY))
    public = b"\x04" + point[0].to_bytes(32, "big")
    public += point[1].to_bytes(32, "big")
    return (private, point, public)


def _derive_shared(keypair, server_public):
    point = _p256_mul(keypair[0], _p256_parse_pub(server_public))
    if point is None:
        raise ValueError(('share'+'d secret failed'))
    return point[0].to_bytes(32, "big")


def _gf_mul(a, b):
    result = 0
    while b:
        if b & 1:
            result ^= a
        a = ((a << 1) ^ 0x1B) & 0xFF if a & 0x80 else (a << 1) & 0xFF
        b >>= 1
    return result


def _build_sbox():
    table = []
    for value in range(256):
        inverse = 0
        if value:
            inverse = 1
            base = value
            exponent = 254
            while exponent:
                if exponent & 1:
                    inverse = _gf_mul(inverse, base)
                base = _gf_mul(base, base)
                exponent >>= 1
        mixed = inverse
        rotated = inverse
        for _round in range(4):
            rotated = ((rotated << 1) | (rotated >> 7)) & 0xFF
            mixed ^= rotated
        table.append(mixed ^ 0x63)
    return table


_SBOX = _build_sbox()
_RCON = [1, 2, 4, 8, 16, 32, 64, 128, 27, 54, 108, 216, 171, 77]


def _aes_expand_key(key):
    words = []
    for index in range(0, len(key), 4):
        words.append(list(key[index:index + 4]))
    total = 4 * (len(key) // 4 + 7)
    for index in range(len(words), total):
        temp = list(words[index - 1])
        if index % (len(key) // 4) == 0:
            temp = [
                _SBOX[temp[1]] ^ _RCON[index // (len(key) // 4) - 1],
                _SBOX[temp[2]],
                _SBOX[temp[3]],
                _SBOX[temp[0]]
            ]
        elif len(key) > 24 and index % (len(key) // 4) == 4:
            temp = [_SBOX[byte] for byte in temp]
        words.append([
            words[index - len(key) // 4][pos] ^ temp[pos]
            for pos in range(4)
        ])
    return words


def _aes_encrypt_block(key_words, block):
    state = [block[index] ^ key_words[index // 4][index % 4]
             for index in range(16)]
    rounds = len(key_words) // 4 - 1
    for round_index in range(1, rounds + 1):
        state = [_SBOX[byte] for byte in state]
        shifted = [0] * 16
        for row in range(4):
            for col in range(4):
                shifted[row + 4 * col] = state[
                    row + 4 * ((col + row) % 4)
                ]
        state = shifted
        if round_index < rounds:
            mixed = [0] * 16
            for col in range(4):
                base = 4 * col
                a0 = state[base]
                a1 = state[base + 1]
                a2 = state[base + 2]
                a3 = state[base + 3]
                mixed[base] = (
                    _gf_mul(a0, 2) ^ _gf_mul(a1, 3) ^ a2 ^ a3
                )
                mixed[base + 1] = (
                    a0 ^ _gf_mul(a1, 2) ^ _gf_mul(a2, 3) ^ a3
                )
                mixed[base + 2] = (
                    a0 ^ a1 ^ _gf_mul(a2, 2) ^ _gf_mul(a3, 3)
                )
                mixed[base + 3] = (
                    _gf_mul(a0, 3) ^ a1 ^ a2 ^ _gf_mul(a3, 2)
                )
            state = mixed
        state = [
            state[index] ^ key_words[4 * round_index + index // 4][
                index % 4
            ]
            for index in range(16)
        ]
    return bytes(state)


def _ghash_mul(x, y):
    result = 0
    value = y
    for index in range(128):
        if (x >> (127 - index)) & 1:
            result ^= value
        if value & 1:
            value = (value >> 1) ^ 0xE1000000000000000000000000000000
        else:
            value >>= 1
    return result


def _pad16(data):
    rest = len(data) % 16
    if rest:
        return data + bytes(16 - rest)
    return data


def _aes_gcm_decrypt(key, iv, aad, cipher_and_tag):
    if len(cipher_and_tag) < 16:
        raise ValueError(('ci'+'phertext too short'))
    cipher = cipher_and_tag[:-16]
    tag = cipher_and_tag[-16:]
    words = _aes_expand_key(key)
    hash_key = int.from_bytes(
        _aes_encrypt_block(words, bytes(16)), "big"
    )
    if len(iv) == 12:
        counter0 = iv + b"\x00\x00\x00\x01"
    else:
        padded = _pad16(iv)
        length_block = (len(iv) * 8).to_bytes(16, "big")
        acc = 0
        for index in range(0, len(padded), 16):
            block = int.from_bytes(padded[index:index + 16], "big")
            acc = _ghash_mul(acc ^ block, hash_key)
        acc = _ghash_mul(acc ^ int.from_bytes(length_block, "big"),
                         hash_key)
        counter0 = acc.to_bytes(16, "big")
    acc = 0
    for chunk in (_pad16(aad), _pad16(cipher)):
        for index in range(0, len(chunk), 16):
            block = int.from_bytes(chunk[index:index + 16], "big")
            acc = _ghash_mul(acc ^ block, hash_key)
    length_block = (len(aad) * 8).to_bytes(8, "big")
    length_block += (len(cipher) * 8).to_bytes(8, "big")
    acc = _ghash_mul(acc ^ int.from_bytes(length_block, "big"), hash_key)
    mask = _aes_encrypt_block(words, counter0)
    expected = bytes(
        acc.to_bytes(16, "big")[index] ^ mask[index]
        for index in range(16)
    )
    if not hmac.compare_digest(expected, tag):
        raise ValueError(("gcm "+"tag mismatch"))
    plain = bytearray()
    counter = int.from_bytes(counter0, "big")
    for index in range(0, len(cipher), 16):
        counter = (counter & ~4294967295) | ((counter + 1) & 4294967295)
        stream = _aes_encrypt_block(words, counter.to_bytes(16, "big"))
        chunk = cipher[index:index + 16]
        for pos in range(len(chunk)):
            plain.append(chunk[pos] ^ stream[pos])
    return bytes(plain)


def _gcm_decrypt(key, iv, aad, cipher_and_tag):
    return _aes_gcm_decrypt(key, iv, aad, cipher_and_tag)


_INV_SBOX = [0] * 256
for _idx, _val in enumerate(_SBOX):
    _INV_SBOX[_val] = _idx


def _aes_decrypt_block(key_words, block):
    rounds = len(key_words) // 4 - 1
    state = [block[index] ^ key_words[4 * rounds + index // 4][index % 4]
             for index in range(16)]
    for round_index in range(rounds - 1, 0, -1):
        shifted = [0] * 16
        for row in range(4):
            for col in range(4):
                shifted[row + 4 * col] = state[
                    row + 4 * ((col - row) % 4)
                ]
        state = [_INV_SBOX[byte] for byte in shifted]
        state = [
            state[index] ^ key_words[4 * round_index + index // 4][
                index % 4
            ]
            for index in range(16)
        ]
        mixed = [0] * 16
        for col in range(4):
            base = 4 * col
            a0 = state[base]
            a1 = state[base + 1]
            a2 = state[base + 2]
            a3 = state[base + 3]
            mixed[base] = (
                _gf_mul(a0, 14) ^ _gf_mul(a1, 11)
                ^ _gf_mul(a2, 13) ^ _gf_mul(a3, 9)
            )
            mixed[base + 1] = (
                _gf_mul(a0, 9) ^ _gf_mul(a1, 14)
                ^ _gf_mul(a2, 11) ^ _gf_mul(a3, 13)
            )
            mixed[base + 2] = (
                _gf_mul(a0, 13) ^ _gf_mul(a1, 9)
                ^ _gf_mul(a2, 14) ^ _gf_mul(a3, 11)
            )
            mixed[base + 3] = (
                _gf_mul(a0, 11) ^ _gf_mul(a1, 13)
                ^ _gf_mul(a2, 9) ^ _gf_mul(a3, 14)
            )
        state = mixed
    shifted = [0] * 16
    for row in range(4):
        for col in range(4):
            shifted[row + 4 * col] = state[row + 4 * ((col - row) % 4)]
    state = [_INV_SBOX[byte] for byte in shifted]
    return bytes(
        state[index] ^ key_words[index // 4][index % 4]
        for index in range(16)
    )


def _aes_cbc_decrypt(key, iv, cipher):
    if not cipher or len(cipher) % 16:
        raise ValueError("cbc ciphertext length invalid")
    words = _aes_expand_key(key)
    plain = bytearray()
    prev = bytes(iv)
    for index in range(0, len(cipher), 16):
        block = cipher[index:index + 16]
        decrypted = _aes_decrypt_block(words, block)
        plain.extend(decrypted[pos] ^ prev[pos] for pos in range(16))
        prev = block
    pad = plain[-1]
    if pad < 1 or pad > 16 or plain[-pad:] != bytes([pad]) * pad:
        raise ValueError("cbc pkcs7 padding invalid")
    return bytes(plain[:-pad])


def _registrable_domain(host):
    parts = str(host or "").lower().split(".")
    if len(parts) <= 2:
        return ".".join(parts)
    return ".".join(parts[-2:])


def _is_proxy_seg_host(host):
    domain = _registrable_domain(host)
    return domain == ("tyg"+"hyj.com")


def _detect_platform(page_url):
    host = (urlparse(str(page_url or "")).hostname or "").lower()
    if "mgtv.com" in host:
        return "mgtv"
    if ("iqiyi"+".com") in host:
        return "iqiyi"
    if "v.qq.com" in host:
        return "qq"
    if ('youku.'+'com') in host:
        return "youku"
    if ("bilibili"+".com") in host:
        return "bili"
    return ""


def _normalize_title(value):
    text = str(value or "").lower()
    text = re.sub(r"[\s\-_·:：,，.。!！?？'\"“”‘’()（）\[\]【】]", "", text)
    return text


def _title_candidates(title):
    text = str(title or "").strip()
    candidates = []
    if text:
        candidates.append(_normalize_title(text))
    stripped = re.sub(r"第[一二三四五六七八九十\d]+季.*$", "", text)
    stripped = stripped.strip()
    if stripped and _normalize_title(stripped) not in candidates:
        candidates.append(_normalize_title(stripped))
    return candidates


def _parse_episode_number(ep_name, ep_index):
    text = str(ep_name or "")
    match = re.search(r"第\s*(\d+)\s*[集话期]", text)
    if match:
        return int(match.group(1))
    match = re.search(r"(\d+)", text)
    if match:
        return int(match.group(1))
    try:
        return int(ep_index)
    except Exception:
        return None


def _parse_wsyzy_episodes(play_url):
    episodes = []
    for chunk in str(play_url or "").split("#"):
        if "$" not in chunk:
            continue
        name, uri = chunk.split("$", 1)
        name = name.strip()
        uri = uri.strip()
        if name and re.match(r"https?://", uri):
            episodes.append((name, uri))
    return episodes


_PL_CACHE = {}



CATEGORIES = [
    ["iqiyi_tv", "爱奇艺·电视剧"],
    [("i"+"qiyi_movie"), "爱奇艺·电影"],
    [('i'+'qiyi_variety'), "爱奇艺·综艺"],
    [('i'+'qiyi_anime'), "爱奇艺·动漫"],
    [("iqi"+"yi_docu"), "爱奇艺·纪录片"],
    [('iqi'+'yi_short'), "爱奇艺·短剧"],
    ["qq_tv", "腾讯·电视剧"],
    ["qq_movie", "腾讯·电影"],
    [('qq_varie'+'ty'), "腾讯·综艺"],
    ["qq_anime", "腾讯·动漫"],
    ["qq_docu", "腾讯·纪录片"],
    ["youku_tv", "优酷·电视剧"],
    [("youku_m"+"ovie"), "优酷·电影"],
    [('youk'+'u_variety'), "优酷·综艺"],
    [("youku_"+"anime"), "优酷·动漫"],
    [("youku_do"+"cu"), "优酷·纪录片"],
    [('mgtv_'+'variety'), "芒果·综艺"],
    ["mgtv_tv", "芒果·电视剧"],
    [('mg'+'tv_movie'), "芒果·电影"],
    [("bili"+"_anime"), "B站·番剧"],
    [('b'+'ili_guochuang'), "B站·国创"],
    ["bili_tv", "B站·电视剧"],
    [("bil"+"i_movie"), "B站·电影"],
    [("bili_"+"docu"), "B站·纪录片"],
    [('bili_v'+'ariety'), "B站·综艺"]
]
IQIYI_CHANNELS = {
    "iqiyi_tv": "2",
    ("iqiyi_mo"+"vie"): "1",
    ("i"+"qiyi_variety"): "6",
    ('i'+'qiyi_anime'): "4",
    ('i'+'qiyi_docu'): "3",
    ("iqi"+"yi_short"): "35"
}
MGTV_CHANNELS = {
    ('mgt'+'v_variety'): "1",
    "mgtv_tv": "2",
    ('mgtv_mov'+'ie'): "3"
}
BILI_TYPES = {
    ("bili_an"+"ime"): "1",
    ('bili'+'_guochuang'): "4",
    "bili_tv": "5",
    ("bili_m"+"ovie"): "2",
    ("bili_doc"+"u"): "3",
    ('bili_'+'variety'): "7"
}
QQ_CHANNELS = {
    "qq_tv": "100113",
    "qq_movie": "100173",
    ('qq'+'_variety'): "100109",
    "qq_anime": "100119",
    "qq_docu": "100105"
}
YOUKU_SLUGS = {
    "youku_tv": "webtv",
    ("youk"+"u_movie"): "webmovie",
    ('y'+'ouku_variety'): ("web"+"variety"),
    ("youku"+"_anime"): "webcomic",
    ('youku_'+'docu'): ("webdocum"+"entary")
}
QQ_OPTIONS = {
    "qq_tv": [
        ["sort", "排序", [
            ["最热", "75"],
            ["最新上架", "79"],
            ["高分好评", "85"],
        ]],
        ["itype", "类型", [
            ["类型", "-1"],
            ["爱情", "1"],
            ["都市", "2"],
            ["青春", "3"],
            ["奇幻", "4"],
            ["武侠", "5"],
            ["古装", "6"],
            ["科幻", "7"],
            ["猎奇", "8"],
            ["竞技", "9"],
            ["传奇", "10"],
            ["逆袭", "19"],
            ["军旅", "11"],
            ["家庭", "12"],
            ["喜剧", "13"],
            ["悬疑", "14"],
            ["权谋", "15"],
            ["革命", "16"],
            ["现实", "17"],
            ["刑侦", "18"],
            ["民国", "20"],
            ["IP改编", "21"],
        ]],
        ["ipay", "资费", [
            ["资费", "-1"],
            ["免费", "1"],
            ["限免", "2"],
            ["会员", "3"],
        ]],
        ["iarea", "地区", [
            ["地区", "-1"],
            ["内地", "0"],
            ["中国香港", "14"],
            ["中国台湾", "4"],
            ["美国", "8"],
            ["泰国", "9"],
            ["英国", "1"],
            ["韩国", "5"],
            ["日本", "10"],
            ["其他", "9999"],
        ]],
        ["iyear", "年份", [
            ["年份", "-1"],
            ["即将上线", "1"],
            ["2026", "2026"],
            ["2025", "2025"],
            ["2024", "2"],
            ["2023", "3"],
            ["2022", "4"],
            ["2021", "5"],
            [("2"+"020-2016"), "6"],
            [('2'+'015-2011'), "7"],
            [('2'+'010-2000'), "8"],
            ["更早", "9"],
        ]],
        ["theater", "剧场", [
            ["剧场", "-1"],
            ["X剧场", "1"],
            ["板凳单元", "2"],
            ["萤火单元", "3"],
            ["十分剧场", "4"],
        ]],
        ["award", "获奖", [
            ["奖项", "-1"],
            ["白玉兰奖", "1"],
            ["飞天奖", "2"],
            ["金鹰奖", "3"],
        ]],
    ],
    "qq_movie": [
        ["sort", "排序", [
            ["最热", "75"],
            ["最新", "83"],
            ["高分好评", "81"],
        ]],
        ["itype", "类型", [
            ["类型", "-1"],
            ["动作", "4"],
            ["喜剧", "3"],
            ["爱情", "5"],
            ["科幻", "12"],
            ["犯罪", "6"],
            ["冒险", "7"],
            ["恐怖", "11"],
            ["动画", "15"],
            ["战争", "8"],
            ["悬疑", "10"],
            ["灾难", "25"],
            ["青春", "26"],
        ]],
        ["ipay", "免费/VIP", [
            ["资费", "-1"],
            ["免费", "1"],
            ["会员", "8"],
            ["付费", "4"],
            ["限免", "3300"],
        ]],
        ["iarea", "地区", [
            ["地区", "-1"],
            ["内地", "100024"],
            ["中国香港", "100025"],
            ["中国台湾", "100026"],
            ["美国", "100029"],
            ["日本", "100027"],
            ["韩国", "100028"],
            ["泰国", "100031"],
            ["印度", "100030"],
            ["英国", "15"],
            ["法国", "16"],
            ["德国", "17"],
            ["加拿大", "18"],
            ["西班牙", "19"],
            ["意大利", "20"],
            ["澳大利亚", "21"],
            ["其他", "100033"],
        ]],
        ["iyear", "年份", [
            ["年份", "-1"],
            ["即将上线", "999"],
            ["2026", "2026"],
            ["2025", "2025"],
            ["2024", "2024"],
            ["2023", "2023"],
            ["2022", "2022"],
            ["2021", "2021"],
            ["2020", "2020"],
            ["2019", "20"],
            ["2018", "2018"],
            ["2017", "1"],
            ["2016", "2"],
            ["2015", "3"],
            ["2014", "4"],
            [("201"+"3-2011"), "5"],
            [('201'+'0-2006'), "6"],
            [('2005-200'+'0'), "7"],
            ["90年代", "8"],
            ["80年代", "9"],
            ["其他", "10"],
        ]],
        ["producer", "出品方", [
            ["出品", "-1"],
            ["腾讯出品", "1"],
            ["索尼", "2"],
            ["派拉蒙", "3"],
            ["迪士尼", "4"],
            ["环球", "5"],
            ["华谊", "6"],
            ["华纳", "7"],
            ["光线", "8"],
            ["BBC", "10"],
            ["20世纪影业", "11"],
            ["开心麻花", "12"],
        ]],
        [("charact"+"eristic"), "院线/网络", [
            ["其他", "-1"],
            ["院线电影", "1"],
            ["网络电影", "2"],
            ["独播", "5"],
            ["原声", "8"],
            ["粤语", "9"],
            ["获奖佳片", "6"],
        ]],
    ],
    ('qq_v'+'ariety'): [
        ["sort", "排序", [
            ["最热", "75"],
            ["最近更新", "23"],
            ["高分好评", "85"],
        ]],
        ["itype", "类型", [
            ["类型", "-1"],
            ["游戏", "10"],
            ["脱口秀", "2"],
            ["音乐舞台", "11"],
            ["情感", "12"],
            ["生活", "22"],
            ["职场", "20"],
            ["喜剧", "14"],
            ["美食", "19"],
            ["潮流运动", "21"],
            ["竞技", "24"],
            ["影视", "16"],
            ["电竞", "15"],
            ["推理", "25"],
            ["访谈", "3"],
            ["亲子", "17"],
            ["文化", "26"],
            ["互动", "23"],
            ["晚会", "6"],
            ["资讯", "7"],
        ]],
        ["ipay", "资费", [
            ["资费", "-1"],
            ["免费", "1"],
            ["会员", "6"],
        ]],
        [("exclus"+"ive"), "自制/独播", [
            ["出品", "-1"],
            ["腾讯自制", "1"],
            ["独播", "2"],
        ]],
        ["iarea", "地区", [
            ["地区", "-1"],
            ["国内", "1"],
            ["海外", "2"],
        ]],
        ["iyear", "年份", [
            ["年份", "-1"],
            ["2026", "2026"],
            ["2025", "2025"],
            ["2024", "2024"],
            ["2023", "2023"],
            ["2022", "2022"],
            ["2021", "2021"],
            ["2020", "50"],
            ["2019", "7"],
            ["2018", "1"],
            ["2017", "2"],
            ["2016", "3"],
            ["2015", "4"],
            ["2014", "5"],
            ["2013", "6"],
            ["2012", "2012"],
            ["2011", "2011"],
            ["2010", "2010"],
            ["更早", "99"],
        ]],
    ],
    "qq_anime": [
        ["sort", "排序", [
            ["最热", "75"],
            ["最近更新", "23"],
            ["高分好评", "85"],
        ]],
        ["iarea", "地区", [
            ["地区", "-1"],
            ["内地", "1"],
            ["日本", "2"],
            ["欧美", "3"],
            ["其他", "4"],
        ]],
        ["ipay", "免费/VIP", [
            ["资费", "-1"],
            ["免费", "867"],
            ["会员", "6"],
            ["限免", "3300"],
        ]],
        ["itype", "类型", [
            ["类型", "-1"],
            ["玄幻", "9"],
            ["科幻", "4"],
            ["奇幻", "21"],
            ["武侠", "13"],
            ["仙侠", "23"],
            ["都市", "24"],
            ["恋爱", "7"],
            ["搞笑", "1"],
            ["冒险", "2"],
            ["悬疑", "17"],
            ["竞技", "20"],
            ["日常", "15"],
            ["真人", "18"],
            ["治愈", "25"],
            ["游戏", "26"],
            ["异能", "27"],
            ["历史", "19"],
            ["古风", "28"],
            ["智斗", "29"],
            ["恐怖", "30"],
            ["美食", "31"],
            ["音乐", "32"],
            ["其他", "12"],
        ]],
        ["iyear", "年份", [
            ["年份", "-1"],
            ["2026", "2026"],
            ["2025", "2025"],
            ["2024", "2024"],
            ["2023", "2023"],
            ["2022", "2022"],
            ["2021", "2021"],
            ["2020", "50"],
            ["2019", "11"],
            ["2018", "2018"],
            ["2017", "2017"],
            ["2016", "1"],
            ["2015", "2"],
            ["2014", "3"],
            ["2013", "4"],
            ["2012", "5"],
            ["2011", "6"],
            ["00年代", "7"],
            ["90年代", "8"],
            ["80年代", "9"],
            ["更早", "10"],
        ]],
        [("anime_st"+"atus"), "连载/完结", [
            ["状态", "-1"],
            ["即将上线", "46"],
            ["更新中", "44"],
            ["已完结", "45"],
        ]],
        ["item", "3D/2D", [
            ["画风", "1"],
            ["3D动画", "2"],
            ["2D动画", "3"],
            ["特摄", "4"],
            ["其他", "5"],
        ]],
    ],
    "qq_docu": [
        ["sort", "排序", [
            ["最热", "75"],
            ["最新", "74"],
            ["高分好评", "85"],
        ]],
        ["itrailer", "出品机构", [
            ["出品", "-1"],
            ["腾讯出品", "15"],
            ["央视", "8"],
            ["BBC", "1"],
            ["国家地理", "4"],
            ["探索频道", "3174"],
            ["HBO", "3175"],
            ["NHK", "2"],
            ["ITV", "3530"],
            ["历史频道", "7"],
        ]],
        ["itype", "分类", [
            ["类型", "-1"],
            ["自然", "4"],
            ["美食", "10"],
            ["社会", "3"],
            ["人文", "6"],
            ["历史", "1"],
            ["军事", "2"],
            ["科技", "8"],
            ["财经", "14"],
            ["探险", "15"],
            ["罪案", "7"],
            ["竞技", "12"],
            ["旅游", "11"],
        ]],
        ["iregion", "地区", [
            ["地区", "0"],
            ["国内", "1"],
            ["国外", "2"],
        ]],
        ["pay", "资费", [
            ["资费", "-1"],
            ["免费", "1"],
            ["会员", "2"],
            ["限免", "3"],
        ]],
        ["iyear", "年份", [
            ["年份", "-1"],
            ["2026", "2026"],
            ["2025", "2025"],
            ["2024", "1"],
            ["2023", "2"],
            ["2022", "3"],
            ["2021", "4"],
            ["2020", "5"],
            [('2019-'+'2015'), "6"],
            [('20'+'14-2010'), "7"],
            [("2009"+"-2005"), "8"],
            ["更早", "9"],
        ]],
    ],
}


class _UpstreamError(RuntimeError):
    def __init__(self, message, status=0, payload=None):
        RuntimeError.__init__(self, message)
        self.status = status
        self.payload = payload


def _clean(value):
    text = str(value or "")
    text = re.sub(r"<[^>]*>", " ", text)
    text = unescape(text)
    return re.sub(r"\s+", " ", text).strip()


def _clean_name(value):
    text = _clean(value).replace("$", " ").replace("#", " ")
    return re.sub(r"\s+", " ", text).strip()


def _https_url(url):
    text = str(url or "").strip()
    if text.startswith("//"):
        text = "https:" + text
    if text.startswith("http://"):
        text = "https://" + text[7:]
    return text


def _make_id(platform, page_url, title, poster):
    parts = [
        platform,
        quote(str(page_url or ""), safe=""),
        quote(str(title or ""), safe=""),
        quote(str(poster or ""), safe="")
    ]
    return "@@".join(parts)


def _parse_id(video_id):
    parts = str(video_id or "").split("@@")
    if len(parts) < 2:
        return None
    try:
        url = unquote(parts[1] or "")
        title = unquote(parts[2]) if len(parts) > 2 else ""
        poster = unquote(parts[3]) if len(parts) > 3 else ""
    except Exception:
        return None
    if not url.startswith("http"):
        return None
    return {
        "platform": parts[0],
        "url": url,
        "title": title,
        "poster": poster
    }


def _platform_name(platform):
    names = {
        "iqiyi": "爱奇艺",
        "mgtv": "芒果TV",
        "bili": "B站",
        "youku": "优酷",
        "migu": "咪咕",
        "qq": "腾讯视频"
    }
    return names.get(platform) or "官方站"


def _play_lines(platform):
    lines = [
        ("aibox", "官方线"),
        ("789", "789备线"),
        ("wsyzy", "云库备线")
    ]
    if platform == "mgtv":
        return lines[1:]
    return lines


def _via_for_flag(flag, platform):
    for via, name in _play_lines(platform):
        if flag == name or flag == via:
            return via
    return "auto"


def _episode_value(ep_url, title, ep_index, ep_name):
    return "@@".join([
        quote(ep_url, safe=""),
        quote(title or "", safe=""),
        str(ep_index or 1),
        quote(ep_name or "", safe="")
    ])




def _card(platform, page_url, title, poster, remarks):
    return {
        "vod_id": _make_id(platform, page_url, title, poster),
        "vod_name": _clean(title),
        "vod_pic": _https_url(poster),
        ('v'+'od_remarks'): _clean(remarks),
        "style": {
            "type": "rect",
            "ratio": 0.75
        }
    }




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
        if options.get("buffer") is not None:
            # soplayer 加密响应是二进制，透传 buffer 让宿主尽量按字节返回
            opts["buffer"] = options.get("buffer")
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
        if isinstance(body, (list, tuple)):
            try:
                body = bytes(body)
            except Exception:
                body = ""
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

    async def map(self, items, fn, concurrency=4):
        """FongMi self.net.map 等价：限并发跑 async fn(item, index)，按原序返回。

        原调用点语义：run_line/run_route 自行捕获异常返回 {"error": ...}；
        run_detail 不捕获，detailContent 在 map 外层 try/except 兜底。
        故此处异常原样上抛（gather 默认），不吞、不填 None。
        """
        import asyncio

        items = list(items or [])
        if not items:
            return []
        try:
            limit = max(1, int(concurrency or 4))
        except Exception:
            limit = 4
        sem = asyncio.Semaphore(limit)

        async def _one(index, item):
            async with sem:
                return await fn(item, index)

        return list(await asyncio.gather(
            *(_one(i, item) for i, item in enumerate(items))
        ))

    async def stream(self, url, options=None):
        """OmniBox 无 FongMi 本地代理中继，stream 降级为普通 req。

        仅保留给已删除的 segment 中继路径做兼容；播放改走上游直链，
        不再依赖它。返回结构与原 net.stream 尽量对齐。
        """
        resp = await self.req(url, options)
        headers = resp.get("headers") or {}
        content_type = ""
        if isinstance(headers, dict):
            for k, v in headers.items():
                if str(k).lower() == "content-type":
                    content_type = str(v)
                    break
        return {
            "code": resp.get("code") or 0,
            "headers": headers,
            "contentType": content_type,
            "stream": None,
            "content": resp.get("content") or b"",
            "error": resp.get("error") or "",
        }



class _LocalStore:
    """FongMi self.local 等价：OmniBox 无持久本地存储，内存 dict 垫片。

    只存 soplayer_prefix 与 line_health（均带 TTL），进程重启后重新获取，
    不存任何账号 Cookie。
    """

    def __init__(self):
        self._data = {}

    def get(self, key, default=None):
        return self._data.get(key, default)

    def set(self, key, value):
        self._data[key] = value
        return None


class Spider:
    def proxyUrl(self, params):
        # OmniBox 无 FongMi 本地代理：图片/清单一律走直链，不生成中继地址
        if isinstance(params, dict) and params.get("url"):
            return str(params["url"])
        return ""

    def __init__(self):
        self.net = _OmniNet()
        self.local = _LocalStore()
        self.siteUrl = ENTRY_ORIGIN
        self.options = {}
        self.youku_cache = {}

    def init(self, extend=""):
        self.options = {}
        self.siteUrl = ENTRY_ORIGIN
        if isinstance(extend, dict):
            self.options = extend
        elif extend:
            text = str(extend).strip()
            if text and not text.startswith("http"):
                try:
                    parsed = json.loads(text)
                except Exception:
                    parsed = {}
                self.options = parsed if isinstance(parsed, dict) else {}
        return None




    def isVideoFormat(self, url):
        path = str(url or "").split("?")[0].lower()
        return path.endswith(
            (".m3u8", ".mp4", ".mpd", ".mkv", ".flv", ".ts")
        )

    def manualVideoCheck(self):
        return False

    def destroy(self):
        self.options = {}
        self.youku_cache = {}
        return None

    def _headers(self, accept):
        return {
            ("Use"+"r-Agent"): UA,
            "Accept": accept,
            ("Accep"+"t-Language"): ('zh-CN,'+'zh;q=0.9')
        }

    async def _request(self, url, accept, method="GET", body=None, extra=None,
                       timeout_ms=None):
        headers = self._headers(accept)
        if extra:
            headers.update(extra)
        timeout_ms = timeout_ms or TIMEOUT_MS
        options = {
            "headers": headers,
            "timeout": timeout_ms,
            ("callTime"+"out"): timeout_ms
        }
        if method == "POST":
            options["method"] = "POST"
            options["postType"] = "json"
            options["data"] = body
        resp = (await self.net.req(url, options))
        if resp.get("error"):
            raise RuntimeError(str(resp.get("error")))
        return resp

    def _content_text(self, resp):
        content = resp.get("content") or ""
        if isinstance(content, bytes):
            return content.decode("utf-8", "ignore")
        return str(content)

    async def _fetch_json(self, url, method="GET", body=None, extra=None):
        resp = (await self._request(
            url,
            ("a"+"pplication/json,text/plain,*/*"),
            method,
            body,
            extra
        ))
        return self._json_from_resp(resp, url)

    def _json_from_resp(self, resp, url):
        if resp.get("error"):
            raise RuntimeError(str(resp.get("error")))
        code = resp.get("code") or 0
        text = self._content_text(resp)
        try:
            data = json.loads(text)
        except Exception:
            data = None
        if code < 200 or code >= 300:
            message = ""
            if isinstance(data, dict):
                error = data.get("error")
                if isinstance(error, dict) and error.get("message"):
                    message = str(error.get("message"))
            raise _UpstreamError(
                message or ("请求失败 HTTP %s" % code),
                code,
                data
            )
        if not isinstance(data, dict):
            raise RuntimeError("响应不是 JSON: " + url)
        return data

    async def _fetch_text(self, url, timeout_ms=None):
        resp = (await self._request(
            url,
            ('t'+'ext/html,application/xhtml+xml,*/*'),
            timeout_ms=timeout_ms
        ))
        code = resp.get("code") or 0
        if code < 200 or code >= 300:
            raise _UpstreamError("请求失败 HTTP %s" % code, code)
        return self._content_text(resp)

    def _page_num(self, pg):
        try:
            page = int(pg)
        except Exception:
            page = 1
        if page < 1:
            page = 1
        return page

    def _page_result(self, items, page, raw_count, has_next, exact=0):
        if exact and exact > 0:
            pagecount = -(-exact // PAGE_SIZE)
            if pagecount < 1:
                pagecount = 1
            return {
                "list": items,
                "page": page,
                ('p'+'agecount'): pagecount,
                "limit": PAGE_SIZE,
                "total": exact
            }
        if not items:
            return {
                "list": [],
                "page": page,
                ("pag"+"ecount"): page if raw_count else 1,
                "limit": PAGE_SIZE,
                "total": 0
            }
        if has_next or (has_next is None and raw_count >= PAGE_SIZE):
            pagecount = page + 1
        else:
            pagecount = page
        return {
            "list": items,
            "page": page,
            ('pag'+'ecount'): pagecount,
            "limit": PAGE_SIZE,
            "total": len(items)
        }

    async def _iqiyi_category(self, channel_id, page):
        url = (
            "https://pcw-api.iqiyi.com/search/recommend/list"
            "?channel_id=%s&data_type=1&mode=24&page_id=%s&ret_num=30"
            % (channel_id, page)
        )
        data = (await self._fetch_json(url))
        if data.get("code") != "A00000":
            raise RuntimeError(
                "爱奇艺目录接口异常: %s"
                % (data.get("code") or "无业务码")
            )
        payload = data.get("data") or {}
        rows = payload.get("list") or []
        items = []
        for row in rows:
            row = row or {}
            play_url = _https_url(row.get("playUrl") or "")
            title = _clean(row.get("name") or row.get("title") or "")
            if not play_url or not title:
                continue
            remarks = "爱奇艺"
            if row.get(('latestOr'+'der')) and row.get(("videoCo"+"unt")):
                remarks += " · 更新至%s/%s集" % (
                    row.get(('late'+'stOrder')),
                    row.get(("videoC"+"ount"))
                )
            elif row.get("focus"):
                remarks += " · " + _clean(row.get("focus"))
            items.append(_card(
                "iqiyi",
                play_url,
                title,
                row.get("imageUrl") or "",
                remarks
            ))
        has_next = False
        try:
            has_next = int(payload.get("has_next") or 0) == 1
        except Exception:
            has_next = False
        return self._page_result(items, page, len(rows), has_next)

    async def _mgtv_category(self, channel_id, page):
        url = (
            "https://pianku.api.mgtv.com/rider/list/pcweb/v3"
            "?allowedRC=1&platform=pcweb&channelId=%s&pn=%s"
            "&pc=30&hudong=1&_support=10000000"
            % (channel_id, page)
        )
        data = (await self._fetch_json(url))
        try:
            code = int(data.get("code") or 0)
        except Exception:
            code = 0
        if code != 200:
            raise RuntimeError(
                "芒果目录接口异常: %s"
                % (data.get("code") or "无业务码")
            )
        payload = data.get("data") or {}
        rows = payload.get("hitDocs") or []
        items = []
        for row in rows:
            row = row or {}
            if not row.get("clipId") or not row.get(("playPart"+"Id")):
                continue
            play_url = ('https'+'://www.mgtv.com/b/%s/%s.html') % (
                row.get("clipId"),
                row.get(('pl'+'ayPartId'))
            )
            title = _clean(row.get("title") or "")
            if not title:
                continue
            remarks = "芒果TV"
            if row.get(("upda"+"teInfo")):
                remarks += " · " + _clean(row.get(('u'+'pdateInfo')))
            items.append(_card(
                "mgtv",
                play_url,
                title,
                row.get("img") or row.get("imgUrlH") or "",
                remarks
            ))
        return self._page_result(
            items,
            page,
            len(rows),
            bool(payload.get("hasMore"))
        )

    async def _bili_category(self, season_type, page):
        url = (
            "https://api.bilibili.com/pgc/season/index/result"
            "?season_type=%s&page=%s&pagesize=30&order=3"
            "&sort=0&st=1&type=1"
            % (season_type, page)
        )
        data = (await self._fetch_json(url))
        try:
            code = int(data.get("code"))
        except Exception:
            code = -1
        if code != 0:
            raise RuntimeError(
                "B站目录接口异常: %s"
                % (data.get("message") or "无业务码")
            )
        payload = data.get("data") or {}
        rows = payload.get("list") or []
        items = []
        for row in rows:
            row = row or {}
            link = _https_url(row.get("link") or "").split("?")[0]
            title = _clean(row.get("title") or "")
            if not link or not title:
                continue
            remarks = "B站"
            if row.get(("ind"+"ex_show")):
                remarks += " · " + _clean(row.get(("index"+"_show")))
            items.append(_card(
                "bili",
                link,
                title,
                row.get("cover") or "",
                remarks
            ))
        has_next = False
        try:
            has_next = int(payload.get("has_next") or 0) == 1
        except Exception:
            has_next = False
        try:
            total = int(payload.get("total") or 0)
        except Exception:
            total = 0
        return self._page_result(
            items,
            page,
            len(rows),
            has_next,
            total
        )

    async def _qq_category(self, channel_id, page, extend):
        pairs = []
        seen_sort = False
        if isinstance(extend, dict):
            for key in extend:
                raw = extend.get(key)
                value = str("" if raw is None else raw).strip()
                if not value:
                    continue
                if not re.match(r"^[A-Za-z0-9_]+$", str(key)):
                    continue
                if not re.match(r"^-?[A-Za-z0-9_]+$", value):
                    continue
                if key == "sort":
                    seen_sort = True
                pairs.append("%s=%s" % (key, value))
        if not seen_sort:
            pairs.insert(0, "sort=75")
        body = {
            ('page_p'+'arams'): {
                ("channel_"+"id"): channel_id,
                ("f"+"ilter_params"): "&".join(pairs),
                ('p'+'age_type'): ('o'+'peration'),
                "page_id": ("cha"+"nnel_list")
            },
            ('pag'+'e_context'): {
                ('_ds_cli_'+'6970df954e7a9803_poster_offset'): str(
                    (page - 1) * PAGE_SIZE
                ),
                ("_ds_cli"+"_6970df954e7a9803_poster_size"): str(PAGE_SIZE)
            }
        }
        url = (
            "https://pbaccess.video.qq.com/"
            "trpc.multi_vector_layout.mvl_controller."
            "MVLPageHTTPService/getMVLPage?&vversion_platform=2"
        )
        extra = {
            "Referer": ('http'+'s://v.qq.com/'),
            "Origin": ("https:"+"//v.qq.com")
        }
        data = (await self._fetch_json(url, "POST", body, extra))
        try:
            ret = int(data.get("ret"))
        except Exception:
            ret = -1
        if ret != 0 or not data.get("data"):
            raise RuntimeError(
                "腾讯目录接口异常: %s"
                % (data.get("msg") or "无业务码")
            )
        payload = data.get("data") or {}
        modules = payload.get("modules") or {}
        normal = modules.get("normal") or {}
        cards = normal.get("cards") or []
        rows = []
        for entry in cards:
            children = (entry or {}).get(("children"+"_list")) or {}
            poster_card = children.get(('poste'+'r_card')) or {}
            for row in poster_card.get("cards") or []:
                rows.append(row)
        items = []
        for row in rows:
            row = row or {}
            params = row.get("params") or {}
            cid = _clean(params.get("cid") or row.get("id") or "")
            title = _clean(params.get("title") or "")
            if not cid or not title:
                continue
            play_url = ('ht'+'tps://v.qq.com/x/cover/%s.html') % cid
            first_vid = _clean(params.get(("firs"+"t_vid_in_set")) or "")
            if first_vid:
                play_url = (
                    ('h'+'ttps://v.qq.com/x/cover/%s/%s.html')
                    % (cid, first_vid)
                )
            remarks = "腾讯视频"
            note = _clean(
                params.get("timelong") or params.get(("thi"+"rd_title")) or ""
            )
            if note:
                remarks += " · " + note
            items.append(_card(
                "qq",
                play_url,
                title,
                params.get(("new_p"+"ic_vt"))
                or params.get(('new_pi'+'c_hz'))
                or "",
                remarks
            ))
        if not items and page == 1:
            raise RuntimeError("腾讯目录接口未返回卡片")
        return self._page_result(
            items,
            page,
            len(rows),
            bool(payload.get(("has_next"+"_page")))
        )

    def _collect_youku_cards(self, node, out):
        if isinstance(node, list):
            for child in node:
                self._collect_youku_cards(child, out)
            return
        if not isinstance(node, dict):
            return
        preview = node.get(("p"+"reviewInfo"))
        if isinstance(preview, dict):
            if preview.get("videoId") and node.get("title"):
                out.append(node)
        for key in node:
            self._collect_youku_cards(node.get(key), out)

    def _youku_initial_data(self, html_text):
        root = etree.HTML(html_text) if html_text else None
        script_text = ""
        if root is not None:
            for script in root.xpath("//script"):
                text = "".join(script.itertext())
                if ('w'+'indow.__INITIAL_DATA__') in text:
                    script_text = text
                    break
        if not script_text:
            raise RuntimeError("优酷目录页结构异常")
        marker = script_text.find(('w'+'indow.__INITIAL_DATA__'))
        start = script_text.find("=", marker) + 1
        if start <= 0:
            raise RuntimeError("优酷目录页结构异常")
        text = script_text[start:].strip()
        if text.endswith(";"):
            text = text[:-1]
        try:
            return json.loads(text.replace(("und"+"efined"), "null"))
        except Exception:
            raise RuntimeError("优酷目录页解析失败")

    async def _youku_category(self, slug, page):
        cached = self.youku_cache.get(slug)
        items = None
        if cached and time.time() - cached.get("at", 0) < 600:
            items = cached.get("list")
        else:
            # 优酷目录页 0.9-1.5MB，8 秒超时易截断/超时，给 15 秒
            html_text = (await self._fetch_text(
                ('htt'+'ps://www.youku.com/ku/') + slug,
                timeout_ms=15000
            ))
            data = self._youku_initial_data(html_text)
            rows = []
            self._collect_youku_cards(data, rows)
            items = []
            seen = {}
            for row in rows:
                action_value = str(row.get(('action_v'+'alue')) or "")
                mark = row.get("mark") or {}
                mark_text = _clean(mark.get("text") or "")
                if not action_value or action_value in seen:
                    continue
                if mark_text == "广告" or mark_text == "预告":
                    continue
                if row.get(("action_"+"type")) == ('JUMP'+'_TO_SHOW'):
                    play_url = (
                        ("https:"+"//www.youku.com/show_page/id_z%s.html")
                        % action_value
                    )
                elif row.get(("action_t"+"ype")) == ('JUMP_'+'TO_VIDEO'):
                    play_url = (
                        ('ht'+'tps://v.youku.com/v_show/id_%s.html')
                        % action_value
                    )
                else:
                    continue
                seen[action_value] = True
                title = _clean(row.get("title") or "")
                if not title:
                    continue
                remarks = "优酷"
                note = _clean(row.get("lbTexts") or mark_text or "")
                if note:
                    remarks += " · " + note
                items.append(_card(
                    "youku",
                    play_url,
                    title,
                    row.get("img") or row.get("hImg") or "",
                    remarks
                ))
            if not items:
                raise RuntimeError("优酷目录页未返回卡片")
            self.youku_cache[slug] = {
                "at": time.time(),
                "list": items
            }
        pagecount = -(-len(items) // PAGE_SIZE)
        if pagecount < 1:
            pagecount = 1
        if page <= pagecount:
            page_items = items[
                (page - 1) * PAGE_SIZE:page * PAGE_SIZE
            ]
        else:
            page_items = []
        return {
            "list": page_items,
            "page": page,
            ("page"+"count"): pagecount,
            "limit": PAGE_SIZE,
            "total": len(items)
        }

    def _youku_search(self, data):
        if data.get("message") != "success":
            raise RuntimeError(
                "优酷搜索接口异常: %s"
                % (data.get("message") or "无业务码")
            )
        components = data.get(('p'+'ageComponentList')) or []
        items = []
        for component in components:
            common = (component or {}).get(("com"+"monData"))
            if not isinstance(common, dict):
                continue
            button = common.get(("leftB"+"uttonDTO")) or {}
            action = button.get("action") or {}
            play_url = _https_url(action.get("value") or "")
            title_dto = common.get("titleDTO") or {}
            title = _clean(title_dto.get(('displa'+'yName')) or "")
            if not play_url or not title:
                continue
            poster_dto = common.get(("posterDT"+"O")) or {}
            poster = poster_dto.get(("v"+"ThumbUrl")) or ""
            remarks = _clean(common.get(('s'+'ourceName')) or "优酷")
            notice = _clean(
                common.get(('s'+'tripeBottom'))
                or common.get(("upd"+"ateNotice"))
                or ""
            )
            if notice:
                remarks += " · " + notice
            platform = "official"
            if ('you'+'ku.com') in play_url:
                platform = "youku"
            elif ('miguvide'+'o.com') in play_url:
                platform = "migu"
            elif "v.qq.com" in play_url:
                platform = "qq"
            elif "mgtv.com" in play_url:
                platform = "mgtv"
            elif ("iqiyi.c"+"om") in play_url:
                platform = "iqiyi"
            elif ('bili'+'bili.com') in play_url:
                platform = "bili"
            items.append(_card(
                platform,
                play_url,
                title,
                poster,
                remarks
            ))
        return items, len(components)

    def _iqiyi_search(self, data, keyword):
        payload = data.get("data") or {}
        try:
            code = int(payload.get("code"))
        except Exception:
            code = -1
        if code != 0:
            raise RuntimeError("爱奇艺搜索接口异常")
        docs = payload.get("docinfos") or []
        raw_count = len(docs)
        items = []
        for doc in docs:
            info = (doc or {}).get(("albumD"+"ocInfo"))
            if not isinstance(info, dict):
                continue
            if info.get("siteId") != "iqiyi":
                continue
            videos = info.get(("videoinf"+"os")) or []
            play_url = ""
            if videos:
                play_url = _https_url(
                    (videos[0] or {}).get("itemLink") or ""
                )
            title = _clean(info.get(('album'+'Title')) or "")
            if not play_url or not title:
                continue
            if keyword not in title:
                continue
            remarks = "爱奇艺"
            if info.get(('it'+'emTotalNumber')):
                remarks += " · %s集" % info.get(("item"+"TotalNumber"))
            items.append(_card(
                "iqiyi",
                play_url,
                title,
                info.get(('a'+'lbumVImage'))
                or info.get(("alb"+"umHImage"))
                or "",
                remarks
            ))
        return items, raw_count

    def _bili_search(self, data, keyword):
        try:
            code = int(data.get("code"))
        except Exception:
            code = -1
        if code != 0:
            raise RuntimeError(
                "B站搜索接口异常: %s"
                % (data.get("message") or "无业务码")
            )
        payload = data.get("data") or {}
        groups = payload.get("result") or []
        raw_count = 0
        for group in groups:
            if isinstance(group, dict):
                raw_count += len(group.get("data") or [])
        items = []
        for group in groups:
            group = group or {}
            rows = group.get("data") or []
            result_type = group.get("result_type")
            for row in rows:
                row = row or {}
                if result_type in ("media_bangumi", "media_ft"):
                    season_id = row.get("season_id") or row.get("media_id")
                    title = _clean(row.get("title") or "")
                    if not season_id or not title:
                        continue
                    link = (
                        "https://www.bilibili.com/bangumi/play/ss%s"
                        % season_id
                    )
                    remarks = "B站"
                    eps = row.get("eps") or []
                    if eps:
                        remarks += " · %s集" % len(eps)
                    items.append(_card(
                        "bili",
                        link,
                        title,
                        row.get("cover") or "",
                        remarks
                    ))
                elif result_type == "video":
                    bvid = row.get("bvid") or ""
                    title = _clean(row.get("title") or "")
                    if not bvid or not title:
                        continue
                    if keyword not in title:
                        continue
                    link = "https://www.bilibili.com/video/" + str(bvid)
                    remarks = "B站 · " + _clean(row.get("author") or "")
                    items.append(_card(
                        "bili",
                        link,
                        title,
                        row.get("pic") or "",
                        remarks
                    ))
        return items, raw_count

    def _summary_element(self, value):
        text = _clean(value).replace("━", " ")
        text = text.replace("导演", "导·演")
        text = re.sub(r"已为您解析汇聚|已解析汇聚", " ", text)
        text = re.sub(
            r"共\s*\d+\s*(集|部|首|期|个片段)",
            " ",
            text
        )
        return re.sub(r"\s+", " ", text).strip()

    def _summary_banned(self, body):
        if re.search(
            r"已为您解析汇聚|已解析汇聚|共\s*\d+\s*(集|部|首|期|个片段)",
            body
        ):
            return True
        if re.match(r"^导演[:：]", body):
            return True
        if "━" in body:
            return True
        if "\r" in body or "\n" in body:
            return True
        return False

    def _build_summary(self, title, platform, page_url=""):
        separator = ""
        for _index in range(28):
            separator += "━"
        lines = [
            "小七影视 · 官方聚合",
            "当前主站: " + self.siteUrl,
            separator
        ]
        body_lines = []
        clean_title = self._summary_element(title)
        if clean_title:
            body_lines.append("标题：" + clean_title)
        platform_name = self._summary_element(_platform_name(platform))
        if platform_name:
            body_lines.append("分类：" + platform_name)
        line_names = []
        for _via, name in _play_lines(platform):
            line_names.append(name)
        if line_names:
            body_lines.append("片源：" + "、".join(line_names))
        code = self._summary_element(page_url)
        if code:
            body_lines.append("编号：" + code)
        for body_line in body_lines:
            if not self._summary_banned(body_line):
                lines.append(body_line)
        return "\n".join(lines)
    def homeContent(self, filter):
        classes = []
        for category in CATEGORIES:
            classes.append({
                "type_id": category[0],
                "type_name": category[1]
            })
        result = {"class": classes}
        if filter:
            filters = {}
            for tid in QQ_OPTIONS:
                items = []
                for group in QQ_OPTIONS[tid]:
                    values = []
                    for option in group[2]:
                        values.append({
                            "n": option[0],
                            "v": option[1]
                        })
                    items.append({
                        "key": group[0],
                        "name": group[1],
                        "value": values,
                        "init": values[0]["v"] if values else ""
                    })
                filters[tid] = items
            result["filters"] = filters
        return result

    async def homeVideoContent(self):
        result = (await self._iqiyi_category("2", 1))
        return {"list": result.get("list") or []}

    async def categoryContent(self, tid, pg, filter, extend):
        page = self._page_num(pg)
        tid = str(tid or "")
        if tid in IQIYI_CHANNELS:
            return (await self._iqiyi_category(IQIYI_CHANNELS[tid], page))
        if tid in MGTV_CHANNELS:
            return (await self._mgtv_category(MGTV_CHANNELS[tid], page))
        if tid in BILI_TYPES:
            return (await self._bili_category(BILI_TYPES[tid], page))
        if tid in QQ_CHANNELS:
            return (await self._qq_category(QQ_CHANNELS[tid], page, extend))
        if tid in YOUKU_SLUGS:
            return (await self._youku_category(YOUKU_SLUGS[tid], page))
        return {
            "list": [],
            "page": page,
            "pagecount": 1,
            "limit": 20,
            "total": 0,
            "msg": "未找到该分类"
        }

    async def _youku_show_first_video(self, page_url, deadline=None):
        resp = (await self._raw_request(
            page_url,
            headers=self._headers(
                "text/html,application/xhtml+xml,*/*"
            ),
            timeout_ms=AUX_TIMEOUT_MS,
            deadline=deadline
        ))
        code = resp.get("code") or 0
        if code < 200 or code >= 300:
            raise _UpstreamError("请求失败 HTTP %s" % code, code)
        html_text = self._content_text(resp)
        root = etree.HTML(html_text) if html_text else None
        found = ""
        if root is not None:
            for element in root.iter():
                texts = []
                for attr_value in element.attrib.values():
                    texts.append(str(attr_value))
                if element.text:
                    texts.append(str(element.text))
                if element.tail:
                    texts.append(str(element.tail))
                for text_value in texts:
                    match = re.search(
                        r"v_show/id_([A-Za-z0-9=_-]+)\.html",
                        text_value
                    )
                    if match:
                        found = match.group(1)
                        break
                if found:
                    break
        if not found:
            raise RuntimeError("优酷正片页解析失败")
        return "https://v.youku.com/v_show/id_%s.html" % found



    def _local_get(self, key, default=None):
        value = self.local.get(key, default)
        return default if value is None else value

    def _local_set(self, key, value):
        self.local.set(key, value)
        return None

    def _pl_cache_get(self, key):
        entry = _PL_CACHE.get(key)
        if not isinstance(entry, dict):
            return {}
        at = entry.get("at") or 0
        ttl = PLAYLIST_TTL if entry.get("kind") == "hls" else RESULT_TTL
        if time.time() - at >= ttl:
            _PL_CACHE.pop(key, None)
            return {}
        return entry

    def _pl_cache_set(self, key, entry):
        entry = dict(entry)
        entry["at"] = int(time.time())
        _PL_CACHE[key] = entry
        while len(_PL_CACHE) > 40:
            oldest = min(
                _PL_CACHE,
                key=lambda name: _PL_CACHE[name].get("at") or 0
            )
            _PL_CACHE.pop(oldest, None)
        return None

    def _check_budget(self, deadline):
        if deadline and time.time() > deadline:
            raise _UpstreamError("line budget exceeded", 502)
        return None

    def _clamped_timeout(self, timeout_ms, deadline):
        if not deadline:
            return timeout_ms
        remaining = int((deadline - time.time()) * 1000)
        if remaining < 500:
            raise _UpstreamError("line budget exceeded", 502)
        return min(timeout_ms, remaining)

    async def _raw_request(self, url, headers=None, method="GET", body=None,
                     timeout_ms=MAIN_TIMEOUT_MS, buffer_mode=None,
                     deadline=None):
        clamped = self._clamped_timeout(timeout_ms, deadline)
        options = {
            "headers": headers or {},
            "timeout": clamped,
            "callTimeout": clamped
        }
        if method == "POST":
            options["method"] = "POST"
            if isinstance(body, (dict, list)):
                options["postType"] = "json"
                options["data"] = body
            elif body is not None:
                options["body"] = body
        if buffer_mode is not None:
            options["buffer"] = buffer_mode
        resp = (await self.net.req(url, options))
        if resp.get("error"):
            raise RuntimeError(str(resp.get("error")))
        return resp

    async def _fetch_prefix(self, deadline=None):
        entry_url = ENTRY_ORIGIN + "/?url=" + quote(
            "https://v.qq.com/", safe=""
        )
        resp = (await self._raw_request(
            entry_url,
            headers={"User-Agent": RELAY_UA},
            timeout_ms=AUX_TIMEOUT_MS,
            deadline=deadline
        ))
        code = resp.get("code") or 0
        if code < 200 or code >= 300:
            raise RuntimeError("entry page http %s" % code)
        html_text = self._content_text(resp)
        encoded = None
        patterns = [
            r'<meta[^>]*name=["\']x-r2["\'][^>]*content=["\']([^"\']+)["\']',
            r'<meta[^>]*content=["\']([^"\']+)["\'][^>]*name=["\']x-r2["\']'
        ]
        for pattern in patterns:
            match = re.search(pattern, html_text, re.I)
            if match:
                encoded = match.group(1)
                break
        if not encoded:
            raise RuntimeError("x-r2 meta not found on entry page")
        prefix = _b64_decode_text(encoded).rstrip("/")
        if not prefix.startswith("https://"):
            raise RuntimeError("x-r2 prefix is not https")
        self._local_set("soplayer_prefix", {
            "prefix": prefix,
            "at": int(time.time())
        })
        return prefix

    async def _get_prefix(self, force_refresh=False, deadline=None):
        cached = self._local_get("soplayer_prefix", {})
        if isinstance(cached, dict) and not force_refresh:
            prefix = cached.get("prefix") or ""
            at = cached.get("at") or 0
            if prefix and time.time() - at < PREFIX_TTL:
                return prefix
        self._check_budget(deadline)
        return (await self._fetch_prefix(deadline))

    async def _soplayer_once(self, prefix, path, method="GET", body=None,
                       extra_headers=None, deadline=None):
        keypair = _gen_keypair()
        headers = {
            "Accept": "application/vnd.soplayer.v1;key=" + _b64url(
                keypair[2]
            ),
            "Origin": ENTRY_ORIGIN,
            "Referer": ENTRY_ORIGIN + "/",
            "User-Agent": RELAY_UA
        }
        if extra_headers:
            headers.update(extra_headers)
        resp = (await self._raw_request(
            prefix + path,
            headers=headers,
            method=method,
            body=body,
            timeout_ms=MAIN_TIMEOUT_MS,
            buffer_mode=3,
            deadline=deadline
        ))
        code = resp.get("code") or 0
        raw = resp.get("content") or b""
        if isinstance(raw, str):
            raw = raw.encode("utf-8", "ignore")
        resp_headers = resp.get("headers") or {}
        content_type = ""
        for name in resp_headers:
            if str(name).lower() == "content-type":
                content_type = str(resp_headers[name])
                break
        if content_type and "soplayer" not in content_type:
            snippet = raw[:200].decode("utf-8", "ignore")
            raise _UpstreamError(
                "upstream non-soplayer response http %s: %s"
                % (code, snippet),
                code
            )
        if len(raw) < 79:
            raise RuntimeError(
                "upstream encrypted body too short: %s" % len(raw)
            )
        shared = _derive_shared(keypair, raw[1:66])
        aes_key = _hkdf_sha256(shared, b"", b"SoPlayer response v1", 32)
        plain = _gcm_decrypt(aes_key, raw[66:78], raw[0:78], raw[78:])
        if plain[:2] == b"\x1f\x8b":
            plain = gzip.decompress(plain)
        text = plain.decode("utf-8", "ignore")
        try:
            data = json.loads(text)
        except Exception:
            raise RuntimeError(
                "upstream plaintext is not json: " + text[:200]
            )
        return code, data

    async def _soplayer_call(self, path, method="GET", body=None,
                       extra_headers=None, deadline=None):
        started = time.time()
        prefix = (await self._get_prefix(False, deadline=deadline))
        try:
            code, data = (await self._soplayer_once(
                prefix, path, method, body, extra_headers,
                deadline=deadline
            ))
        except Exception:
            if time.time() - started > 5:
                raise
            fresh = (await self._get_prefix(True, deadline=deadline))
            if fresh == prefix:
                raise
            self._check_budget(deadline)
            return (await self._soplayer_once(
                fresh, path, method, body, extra_headers,
                deadline=deadline
            ))
        if code in (403, 404, 406) and time.time() - started <= 5:
            fresh = (await self._get_prefix(True, deadline=deadline))
            if fresh != prefix:
                self._check_budget(deadline)
                return (await self._soplayer_once(
                    fresh, path, method, body, extra_headers,
                    deadline=deadline
                ))
        return code, data

    async def _episodes_direct(self, page_url, deadline=None):
        try:
            code, data = (await self._soplayer_call(
                "/public/episodes?url=" + quote(page_url, safe=""),
                method="GET",
                deadline=deadline
            ))
        except Exception as error:
            raise _UpstreamError(
                str(error),
                getattr(error, "status", 0),
                {"error": {
                    "code": "upstream_error",
                    "message": str(error)
                }}
            )
        if code != 200 or (isinstance(data, dict) and data.get("error")):
            upstream_error = {}
            if isinstance(data, dict):
                upstream_error = data.get("error") or {}
            raise _UpstreamError(
                str(upstream_error.get("message")
                    or "upstream episodes failed"),
                code,
                {"error": {
                    "code": upstream_error.get("code")
                    or "episodes_failed",
                    "message": upstream_error.get("message")
                    or "upstream episodes failed"
                }}
            )
        if isinstance(data, list):
            return {"episodes": data}
        return dict(data or {})

    async def _detail(self, video_id, deadline=None):
        detail_started = time.time()
        detail_deadline = detail_started + 11
        if deadline:
            detail_deadline = min(detail_deadline, deadline)
        parsed = _parse_id(video_id)
        if not parsed:
            raise ValueError("未找到该内容: " + str(video_id or ""))
        title = parsed.get("title") or _platform_name(
            parsed.get("platform")
        )
        poster = parsed.get("poster") or ""
        page_url = parsed.get("url") or ""
        if "youku.com/show_page/" in page_url:
            page_url = (await self._youku_show_first_video(
                page_url,
                deadline=min(detail_started + 4, detail_deadline)
            ))
        episodes = []
        episodes_error = None
        try:
            data = (await self._episodes_direct(
                page_url,
                deadline=min(detail_started + 7, detail_deadline)
            ))
            if data.get("title"):
                title = _clean(data.get("title")) or title
            if data.get("poster_url"):
                poster = _https_url(data.get("poster_url"))
            rows = data.get("episodes") or []
            for index in range(len(rows)):
                row = rows[index] or {}
                ep_url = _https_url(row.get("url") or "")
                if not ep_url:
                    continue
                ep_name = _clean_name(
                    row.get("label")
                    or row.get("title")
                    or ("第%s集" % (index + 1))
                )
                if not ep_name:
                    ep_name = "第%s集" % (index + 1)
                episodes.append(
                    ep_name + "$" + _episode_value(
                        ep_url,
                        title,
                        len(episodes) + 1,
                        ep_name
                    )
                )
        except Exception as error:
            episodes_error = error
        if not episodes:
            code = ""
            payload = getattr(episodes_error, "payload", None)
            if isinstance(payload, dict):
                error_data = payload.get("error")
                if isinstance(error_data, dict):
                    code = str(error_data.get("code") or "")
            if code in ("upstream_error", "invalid") or (
                episodes_error is None
                and parsed.get("platform") == "youku"
            ):
                probe = None
                if time.time() - detail_started < 4:
                    try:
                        probe = (await self._resolve_lines(
                            page_url,
                            "auto",
                            title,
                            "1",
                            _clean_name(title),
                            deadline=detail_deadline
                        ))
                    except Exception:
                        probe = None
                if not probe:
                    if episodes_error is not None:
                        raise episodes_error
                    raise RuntimeError("选集接口未返回剧集")
            elif episodes_error is None:
                raise RuntimeError("选集接口未返回剧集")
            else:
                raise episodes_error
            episodes.append(
                _clean_name(title) + "$" + _episode_value(
                    page_url,
                    title,
                    1,
                    _clean_name(title)
                )
            )
        poster = _https_url(poster)
        vod = {
            "vod_id": video_id,
            "vod_name": title,
            "vod_pic": poster,
            "vod_bg": poster,
            "vod_background": poster,
            "vod_banner": poster,
            "type_name": _platform_name(parsed.get("platform")),
            "vod_year": "",
            "vod_area": "",
            "vod_director": "",
            "vod_actor": "",
            "vod_remarks": _platform_name(parsed.get("platform")),
            "vod_content": self._build_summary(
                title,
                parsed.get("platform"),
                page_url
            ),
            "vod_play_from": "$$$".join(
                name for via, name in _play_lines(parsed.get("platform"))
            ),
            "vod_play_url": "$$$".join(
                "#".join(episodes)
                for via, name in _play_lines(parsed.get("platform"))
            ),
            "style": {
                "type": "rect",
                "ratio": 0.75
            }
        }
        return {"list": [vod]}

    async def _fetch_playlist_text(self, url, headers=None, deadline=None):
        resp = (await self._raw_request(
            url,
            headers=headers or {"User-Agent": RELAY_UA},
            timeout_ms=AUX_TIMEOUT_MS,
            buffer_mode=3,
            deadline=deadline
        ))
        code = resp.get("code") or 0
        raw = resp.get("content") or b""
        if isinstance(raw, str):
            raw = raw.encode("utf-8", "ignore")
        if code < 200 or code >= 300:
            raise _UpstreamError(
                "playlist http %s" % code, code
            )
        text = raw.decode("utf-8", "ignore")
        if "#EXTM3U" not in text[:200]:
            raise _UpstreamError("playlist body is not m3u8", code)
        return text

    async def _fetch_media_playlist(self, url, headers=None, deadline=None):
        text = (await self._fetch_playlist_text(url, headers, deadline))
        if "#EXT-X-STREAM-INF" in text:
            best_url = ""
            best_bandwidth = -1
            lines = text.splitlines()
            for index in range(len(lines)):
                line = lines[index].strip()
                if not line.startswith("#EXT-X-STREAM-INF"):
                    continue
                match = re.search(r"BANDWIDTH=(\d+)", line)
                bandwidth = int(match.group(1)) if match else 0
                for follow in range(index + 1, len(lines)):
                    candidate = lines[follow].strip()
                    if candidate and not candidate.startswith("#"):
                        if bandwidth >= best_bandwidth:
                            best_bandwidth = bandwidth
                            best_url = urljoin(url, candidate)
                        break
            if best_url:
                self._check_budget(deadline)
                return (await self._fetch_playlist_text(
                    best_url, headers, deadline
                )), best_url
        return text, url

    def _rewrite_playlist(self, text, base_url):
        ad_filter = str(self.options.get("ad_filter", "1")) not in (
            "0", "false", "False"
        )
        entries = []
        header_lines = []
        pending_tags = []
        seen_segment = False
        for raw_line in text.splitlines():
            line = raw_line.strip()
            if not line:
                continue
            if line.startswith("#"):
                if line.startswith("#EXTINF:"):
                    pending_tags.append(line)
                elif line.startswith((
                    "#EXT-X-DISCONTINUITY",
                    "#EXT-X-KEY",
                    "#EXT-X-MAP",
                    "#EXT-X-BYTERANGE",
                    "#EXT-X-PROGRAM-DATE-TIME"
                )):
                    if seen_segment or pending_tags:
                        pending_tags.append(line)
                    else:
                        header_lines.append(line)
                elif not seen_segment:
                    header_lines.append(line)
                else:
                    pending_tags.append(line)
                continue
            seen_segment = True
            absolute = urljoin(base_url, line)
            entries.append((list(pending_tags), absolute))
            pending_tags = []
        domains = {}
        for _tags, uri in entries:
            domain = _registrable_domain(urlparse(uri).hostname or "")
            domains[domain] = domains.get(domain, 0) + 1
        main_domain = ""
        main_count = -1
        for domain, count in domains.items():
            if count > main_count:
                main_count = count
                main_domain = domain
        out = []
        for line in header_lines:
            out.append(self._absolutize_tag_uri(line, base_url))
        kept = 0
        first_proxied = ""
        for tags, uri in entries:
            domain = _registrable_domain(urlparse(uri).hostname or "")
            if ad_filter and main_domain and domain != main_domain:
                continue
            for tag in tags:
                out.append(self._absolutize_tag_uri(tag, base_url))
            if _is_proxy_seg_host(urlparse(uri).hostname or ""):
                # OmniBox 无本地代理中继：分片直链下发，仅记录首个待探活
                if not first_proxied:
                    first_proxied = uri
            out.append(uri)
            kept += 1
        if pending_tags:
            for tag in pending_tags:
                out.append(self._absolutize_tag_uri(tag, base_url))
        if "#EXT-X-ENDLIST" not in "\n".join(out):
            out.append("#EXT-X-ENDLIST")
        return "\n".join(out) + "\n", first_proxied, kept

    def _absolutize_tag_uri(self, line, base_url):
        match = re.search(r'URI="([^"]+)"', line)
        if not match:
            return line
        absolute = urljoin(base_url, match.group(1))
        return line[:match.start(1)] + absolute + line[match.end(1):]

    async def _probe_uri(self, uri, deadline=None, headers=None):
        probe_headers = dict(headers or {})
        probe_headers.setdefault("User-Agent", RELAY_UA)
        probe_headers["Range"] = "bytes=0-1023"
        try:
            self._check_budget(deadline)
            resp = (await self._raw_request(
                uri,
                headers=probe_headers,
                timeout_ms=AUX_TIMEOUT_MS,
                buffer_mode=3,
                deadline=deadline
            ))
            return resp.get("code") or 0
        except Exception as error:
            if "budget exceeded" in str(error):
                return -1
            return 0

    async def _line_aibox(self, page_url, meta):
        deadline = meta.get("deadline")
        try:
            code, data = (await self._soplayer_call(
                "/public/resolve",
                method="POST",
                extra_headers={"Content-Type": "application/json"},
                body={
                    "page_url": page_url,
                    "generation": 1,
                    "line_id": 0,
                    "reason": "initial"
                },
                deadline=deadline
            ))
        except Exception as error:
            raise _UpstreamError(
                str(error),
                getattr(error, "status", 0),
                {"error": {
                    "code": "upstream_error",
                    "message": str(error)
                }}
            )
        if not isinstance(data, dict):
            data = {}
        line = data.get("line") or {}
        if code != 200 or data.get("error") or not line.get("url"):
            upstream_error = data.get("error") or {}
            raise _UpstreamError(
                str(upstream_error.get("message")
                    or "upstream resolve failed"),
                code,
                {"error": {
                    "code": upstream_error.get("code")
                    or "resolve_failed",
                    "message": upstream_error.get("message")
                    or "upstream resolve failed"
                }}
            )
        media = None
        if line.get("url_kind") == "hls":
            self._check_budget(deadline)
            media = (await self._fetch_media_playlist(line["url"], deadline=deadline))
        if line.get("url_kind") == "mp4":
            return {
                "kind": "mp4",
                "url": line["url"],
                "headers": {"User-Agent": RELAY_UA}
            }
        if line.get("url_kind") != "hls":
            raise _UpstreamError(
                "unknown url_kind: %s" % line.get("url_kind"), 502
            )
        media_text, media_url = media
        rewritten, first_proxied, kept = self._rewrite_playlist(
            media_text, media_url
        )
        if kept == 0:
            raise _UpstreamError("playlist has no segments", 502)
        if first_proxied:
            status = (await self._probe_uri(first_proxied, deadline))
            if status == -1:
                raise _UpstreamError("line budget exceeded", 502)
            if status not in (200, 206):
                raise _UpstreamError(
                    "proxied segment probe http %s" % status, 502
                )
        return {
            "kind": "hls",
            "playlist": rewritten,
            "url": media_url,
            "headers": {"User-Agent": RELAY_UA}
        }

    async def _backup_text(self, url, headers, method="GET", body=None,
                     deadline=None):
        resp = (await self._raw_request(
            url,
            headers=headers,
            method=method,
            body=body,
            timeout_ms=AUX_TIMEOUT_MS,
            deadline=deadline
        ))
        code = resp.get("code") or 0
        if code < 200 or code >= 300:
            raise _UpstreamError(
                "backup http %s %s"
                % (code, urlparse(url).hostname or ""),
                code
            )
        return self._content_text(resp)

    async def _backup_json(self, url, deadline=None):
        text = (await self._backup_text(url, {
            "User-Agent": DESKTOP_UA,
            "Accept": "application/json,text/plain,*/*"
        }, deadline=deadline))
        try:
            data = json.loads(text)
        except Exception:
            raise _UpstreamError("backup response is not json", 502)
        return data if isinstance(data, dict) else {}

    async def _line_789(self, page_url, meta):
        deadline = meta.get("deadline")
        shell_url = "https://jiexi.789jiexi.com/?url=" + page_url
        inner_url = "https://api-api.789jiexi.net/jiexi.php?url=" + page_url
        inner_html = None
        try:
            candidate = (await self._backup_text(inner_url, {
                "User-Agent": DESKTOP_UA,
                "Referer": shell_url,
                "Accept-Language": "zh-CN,zh;q=0.9"
            }, deadline=deadline))
            if '"key"' in candidate:
                inner_html = candidate
        except Exception:
            inner_html = None
        if not inner_html:
            self._check_budget(deadline)
            shell_html = (await self._backup_text(shell_url, {
                "User-Agent": DESKTOP_UA,
                "Referer": page_url,
                "Accept-Language": "zh-CN,zh;q=0.9"
            }, deadline=deadline))
            iframe = re.search(
                r"<iframe[^>]+src=[\"']([^\"']+)[\"']",
                shell_html,
                re.I
            )
            if not iframe:
                raise _UpstreamError("789 shell iframe not found", 502)
            inner_url = urljoin(
                shell_url, iframe.group(1).replace("&amp;", "&")
            )
            inner_html = (await self._backup_text(inner_url, {
                "User-Agent": DESKTOP_UA,
                "Referer": shell_url,
                "Accept-Language": "zh-CN,zh;q=0.9"
            }, deadline=deadline))
        config = {}
        for field in ("url", "time", "key"):
            match = re.search(
                r'"%s"\s*:\s*"([^"]*)"' % field, inner_html
            )
            if match:
                config[field] = match.group(1).replace("\\/", "/")
        if not (config.get("url") and config.get("time")
                and config.get("key")):
            raise _UpstreamError("789 inner config incomplete", 502)
        inner_origin = "%s://%s" % (
            urlparse(inner_url).scheme,
            urlparse(inner_url).hostname
        )
        self._check_budget(deadline)
        form = "url=%s&time=%s&key=%s" % (
            quote(config["url"], safe=""),
            quote(config["time"], safe=""),
            quote(config["key"], safe="")
        )
        api_text = (await self._backup_text(
            urljoin(inner_url, "api.php"),
            {
                "User-Agent": DESKTOP_UA,
                "Referer": inner_url,
                "Origin": inner_origin,
                "Content-Type": "application/x-www-form-urlencoded",
                "Accept": "application/json,text/plain,*/*"
            },
            method="POST",
            body=form,
            deadline=deadline
        ))
        try:
            data = json.loads(api_text)
        except Exception:
            raise _UpstreamError("789 api response is not json", 502)
        play_url = ""
        if isinstance(data, dict):
            play_url = str(data.get("url") or "")
        if not play_url:
            raise _UpstreamError("789 api returned no url", 502)
        if not play_url.startswith("http"):
            # 789 现返回 AES-128-CBC 加密的播放地址（其播放器 setting.js
            # 中 decrypt() 的公开 key/iv），解密后才是直链
            try:
                cipher = base64.b64decode(play_url)
                play_url = _aes_cbc_decrypt(
                    b"ARTPLAYERliUlanG",
                    b"ArtplayerliUlanG",
                    cipher
                ).decode("utf-8", "ignore").strip()
                play_url = play_url.replace("http://", "https://")
            except Exception:
                raise _UpstreamError("789 url decrypt failed", 502)
            if not play_url.startswith("http"):
                raise _UpstreamError("789 url decrypt failed", 502)
        headers = {
            "User-Agent": DESKTOP_UA,
            "Referer": inner_origin + "/"
        }
        path = play_url.split("?")[0].lower()
        if path.endswith(".mp4"):
            return {
                "kind": "mp4",
                "url": play_url,
                "headers": headers
            }
        self._check_budget(deadline)
        media_text, media_url = (await self._fetch_media_playlist(
            play_url, headers, deadline
        ))
        rewritten, first_proxied, kept = self._rewrite_playlist(
            media_text, media_url
        )
        if kept == 0:
            raise _UpstreamError("789 playlist has no segments", 502)
        if first_proxied:
            status = (await self._probe_uri(
                first_proxied, deadline, headers=headers
            ))
            if status == -1:
                raise _UpstreamError("line budget exceeded", 502)
            if status not in (200, 206):
                raise _UpstreamError(
                    "proxied segment probe http %s" % status, 502
                )
        return {
            "kind": "hls",
            "playlist": rewritten,
            "url": media_url,
            "headers": headers
        }

    async def _line_wsyzy(self, page_url, meta):
        deadline = meta.get("deadline")
        title = str(meta.get("title") or "").strip()
        if not title:
            raise _UpstreamError("wsyzy line needs title", 502)
        candidates = _title_candidates(title)
        search_title = re.sub(
            r"第[一二三四五六七八九十\d]+季.*$", "", title
        ).strip()
        suggest = (await self._backup_json(
            "https://wsyzy.cc/index.php/ajax/suggest?mid=1&limit=100&wd="
            + quote(search_title or title, safe=""),
            deadline=deadline
        ))
        rows = suggest.get("list") or []
        if not isinstance(rows, list):
            rows = []
        exact = []
        for row in rows:
            if isinstance(row, dict) and _normalize_title(
                row.get("name")
            ) in candidates:
                exact.append(row)
        if not exact:
            raise _UpstreamError(
                "wsyzy no exact title match for %s" % title, 502
            )
        self._check_budget(deadline)
        ids = ",".join(str(row.get("id")) for row in exact[:20])
        detail = (await self._backup_json(
            "https://api.wsyzy.net/api.php/provide/vod/?ac=detail&ids="
            + ids,
            deadline=deadline
        ))
        items = detail.get("list") or []
        if not isinstance(items, list) or not items:
            raise _UpstreamError("wsyzy detail empty", 502)
        wanted = _parse_episode_number(
            meta.get("ep_name"), meta.get("ep_index")
        )
        part_mark = ""
        trimmed = str(meta.get("ep_name") or "").strip()
        if re.search(r"[上下中]\s*$", trimmed):
            part_mark = trimmed[-1]
        best = None
        best_score = -1
        for item in items:
            if not isinstance(item, dict):
                continue
            episodes = _parse_wsyzy_episodes(item.get("vod_play_url"))
            if not episodes:
                continue
            chosen = None
            if len(episodes) == 1:
                chosen = episodes[0]
            elif wanted is not None:
                for name, uri in episodes:
                    number = _parse_episode_number(name, None)
                    if number != wanted:
                        continue
                    if part_mark and not name.rstrip().endswith(
                        part_mark
                    ):
                        continue
                    chosen = (name, uri)
                    break
            if chosen is None:
                continue
            score = 0
            if _normalize_title(item.get("vod_name")) in candidates:
                score += 2
            if len(episodes) > 1:
                score += 1
            if score > best_score:
                best_score = score
                best = chosen
        if best is None:
            raise _UpstreamError("wsyzy episode not matched", 502)
        play_url = best[1]
        headers = {"User-Agent": DESKTOP_UA}
        path = play_url.split("?")[0].lower()
        if path.endswith(".mp4"):
            return {
                "kind": "mp4",
                "url": play_url,
                "headers": headers
            }
        self._check_budget(deadline)
        media_text, media_url = (await self._fetch_media_playlist(
            play_url, headers, deadline
        ))
        rewritten, first_proxied, kept = self._rewrite_playlist(
            media_text, media_url
        )
        if kept == 0:
            raise _UpstreamError("wsyzy playlist has no segments", 502)
        if first_proxied:
            status = (await self._probe_uri(
                first_proxied, deadline, headers=headers
            ))
            if status == -1:
                raise _UpstreamError("line budget exceeded", 502)
            if status not in (200, 206):
                raise _UpstreamError(
                    "proxied segment probe http %s" % status, 502
                )
        return {
            "kind": "hls",
            "playlist": rewritten,
            "url": media_url,
            "headers": headers
        }

    def _line_health(self):
        health = self._local_get("line_health", {})
        return health if isinstance(health, dict) else {}

    def _mark_line(self, line_name, ok):
        health = self._line_health()
        health[line_name] = {
            "ok": bool(ok),
            "at": int(time.time())
        }
        self._local_set("line_health", health)
        return None

    def _line_dead(self, line_name):
        entry = self._line_health().get(line_name) or {}
        if entry.get("ok"):
            return False
        at = entry.get("at") or 0
        return bool(at) and time.time() - at < HEALTH_TTL

    async def _resolve_lines(self, page_url, via, title, ep_index, ep_name,
                       deadline=None):
        platform = _detect_platform(page_url)
        via_param = str(via or "auto").lower()
        order = list(LINE_ORDER)
        if platform == "mgtv":
            order = ["789", "wsyzy"]
        if via_param in order:
            start = order.index(via_param)
            order = order[start:] + order[:start]
        meta = {
            "title": title,
            "ep_index": ep_index,
            "ep_name": ep_name
        }
        live_lines = []
        for line_name in order:
            if not self._line_dead(line_name):
                live_lines.append(line_name)
        if not live_lines:
            live_lines = order

        async def run_line(line_name, _index):
            line_meta = dict(meta)
            line_deadline = time.time() + 10.0
            if deadline:
                line_deadline = min(line_deadline, deadline)
            line_meta["deadline"] = line_deadline
            try:
                if line_name == "aibox":
                    result = await self._line_aibox(page_url, line_meta)
                elif line_name == "789":
                    result = await self._line_789(page_url, line_meta)
                else:
                    result = await self._line_wsyzy(page_url, line_meta)
                result["via"] = line_name
                return result
            except Exception as error:
                return {
                    "via": line_name,
                    "error": str(error)
                }

        results = await self.net.map(live_lines, run_line, 3)
        errors = []
        for line_name in order:
            for result in results or []:
                if not isinstance(result, dict):
                    continue
                if result.get("via") != line_name:
                    continue
                if result.get("error"):
                    errors.append(
                        "%s: %s" % (line_name, result.get("error"))
                    )
                    if "budget exceeded" not in str(
                        result.get("error")
                    ):
                        self._mark_line(line_name, False)
                    continue
                self._mark_line(line_name, True)
                try:
                    await OmniBox.log(
                        "info",
                        "[guanfang][play] via=%s kind=%s host=%s" % (
                            line_name,
                            result.get("kind") or "",
                            urlparse(result.get("url") or "").hostname or "",
                        ),
                    )
                except Exception:
                    pass
                return result
        try:
            await OmniBox.log(
                "error",
                "[guanfang][play] 解析失败: %s" % "；".join(errors),
            )
        except Exception:
            pass
        raise RuntimeError(
            "解析失败，该片源当前不可播（%s）" % "；".join(errors)
        )

    def _playlist_key(self, page_url, via, title, ep_index, ep_name):
        raw = "\n".join([
            str(page_url or ""),
            str(via or ""),
            str(title or ""),
            str(ep_index or ""),
            str(ep_name or ""),
            str(self.options.get("ad_filter", "1"))
        ])
        return hashlib.sha256(raw.encode("utf-8")).hexdigest()

    def _mp4_url(self, url):
        text = str(url or "")
        path = text.split("?")[0].lower()
        if path.endswith(".mp4"):
            return text
        separator = "&" if "?" in text else "?"
        return text + separator + "format=.mp4"

    async def playerContent(self, flag, id, vipFlags):
        if not isinstance(vipFlags, list):
            vipFlags = []
        parts = str(id or "").split("@@")
        try:
            page_url = unquote(parts[0] if parts else "")
            title = unquote(parts[1]) if len(parts) > 1 else ""
            ep_index = parts[2] if len(parts) > 2 else ""
            ep_name = unquote(parts[3]) if len(parts) > 3 else ""
        except Exception:
            page_url = str(id or "")
            title = ""
            ep_index = ""
            ep_name = ""
        if not page_url.startswith("http"):
            raise RuntimeError("播放地址无效")
        platform = "mgtv" if "mgtv.com" in page_url else ""
        via = _via_for_flag(str(flag or ""), platform)
        key = self._playlist_key(page_url, via, title, ep_index, ep_name)
        cached = self._pl_cache_get(key)
        if cached.get("kind") == "mp4" and cached.get("url"):
            return {
                "parse": 0,
                "url": self._mp4_url(cached.get("url")),
                "header": cached.get("headers") or {
                    "User-Agent": UA
                }
            }
        if cached.get("kind") == "hls" and cached.get("url"):
            return {
                "parse": 0,
                "url": cached.get("url"),
                "format": "m3u8",
                "header": cached.get("headers") or {
                    "User-Agent": UA
                }
            }
        if not cached.get("url"):
            try:
                result = (await self._resolve_lines(
                    page_url, via, title, ep_index, ep_name
                ))
            except Exception as error:
                return {
                    "parse": 0,
                    "url": "",
                    "header": {"User-Agent": UA},
                    "msg": str(error)
                }
            if result.get("kind") == "mp4":
                self._pl_cache_set(key, {
                    "kind": "mp4",
                    "url": result.get("url"),
                    "headers": result.get("headers") or {}
                })
                return {
                    "parse": 0,
                    "url": self._mp4_url(result.get("url")),
                    "header": result.get("headers") or {
                        "User-Agent": UA
                    }
                }
            cached = {
                "kind": "hls",
                "playlist": result.get("playlist") or "",
                "url": result.get("url") or "",
                "headers": result.get("headers") or {}
            }
            if not cached["playlist"] or not cached["url"]:
                return {
                    "parse": 0,
                    "url": "",
                    "header": {"User-Agent": UA},
                    "msg": "解析失败，该片源当前不可播"
                }
            self._pl_cache_set(key, cached)
        # OmniBox 无 FongMi 本地代理：下发上游 m3u8 直链（已在解析时
        # 拉取并校验清单/首分片），分片由播放器带 header 直连。
        # 代价：原代理的广告分片过滤不再生效。
        return {
            "parse": 0,
            "url": cached.get("url") or "",
            "format": "m3u8",
            "header": cached.get("headers") or {
                "User-Agent": UA
            }
        }

    async def detailContent(self, ids):
        if not ids:
            return {"list": []}
        batch_deadline = time.time() + 11

        async def run_detail(video_id, _index):
            return await self._detail(video_id, deadline=batch_deadline)

        try:
            responses = await self.net.map(ids, run_detail, 4)
        except Exception as error:
            return {"list": [], "msg": str(error)}
        if not responses:
            return {"list": [], "msg": "详情接口未返回结果"}
        merged = []
        for response in responses:
            merged.extend(response.get("list") or [])
        result = dict(responses[0])
        result["list"] = merged
        return result
    async def searchContent(self, key, quick, pg="1"):
        keyword = _clean(key)
        page = self._page_num(pg)
        if not keyword:
            return {
                "list": [],
                "page": page,
                "pagecount": 1,
                "limit": 20,
                "total": 0,
                "msg": "未找到相关内容"
            }
        urls = [
            "https://search.youku.com/api/search?keyword=%s&pg=%s"
            % (quote(keyword, safe=""), page),
            "https://search.video.iqiyi.com/o?if=html5&key=%s"
            "&pageNum=%s&pageSize=20"
            % (quote(keyword, safe=""), page),
            "https://api.bilibili.com/x/web-interface/search/all/v2"
            "?keyword=%s&page=%s"
            % (quote(keyword, safe=""), page)
        ]
        parsers = [
            lambda data: self._youku_search(data),
            lambda data: self._iqiyi_search(data, keyword),
            lambda data: self._bili_search(data, keyword)
        ]
        search_deadline = time.time() + 11

        async def run_route(url, index):
            try:
                resp = await self._raw_request(
                    url,
                    headers=self._headers(
                        "application/json,text/plain,*/*"
                    ),
                    timeout_ms=8000,
                    deadline=search_deadline
                )
                data = self._json_from_resp(resp, url)
                rows, raw_count = parsers[index](data)
                return {"rows": rows, "raw": raw_count}
            except Exception as error:
                return {"error": str(error)}

        route_results = await self.net.map(urls, run_route, 3)
        merged = []
        seen = {}
        failures = 0
        last_error = None
        raw_full = False
        for index in range(len(urls)):
            outcome = {}
            if route_results and index < len(route_results):
                outcome = route_results[index]
            if not isinstance(outcome, dict) or outcome.get("error"):
                failures += 1
                if isinstance(outcome, dict) and outcome.get("error"):
                    last_error = outcome.get("error")
                continue
            rows = outcome.get("rows") or []
            if (outcome.get("raw") or 0) >= 20:
                raw_full = True
            for row in rows:
                vod_id = row.get("vod_id")
                if vod_id in seen:
                    continue
                seen[vod_id] = True
                merged.append(row)
        if not merged and failures:
            raise RuntimeError(
                last_error or "搜索接口未返回结果"
            )
        if merged:
            result = {
                "list": merged,
                "page": page,
                "pagecount": page + 1 if raw_full else page,
                "limit": 20,
                "total": len(merged)
            }
        else:
            result = {
                "list": [],
                "page": page,
                "pagecount": 1,
                "limit": 20,
                "total": 0,
                "msg": "未找到相关内容"
            }
        return result



    def liveContent(self, url=""):
        return ""

    def action(self, action):
        return {"msg": "ok"}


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
        await _log("info", "[guanfang][home] from=%s" % (context or {}).get("from", "web"))
        result = await _maybe_await(sp.homeContent(True))
        if not isinstance(result, dict):
            result = {"class": []}
        try:
            videos = await _maybe_await(sp.homeVideoContent())
        except Exception as e:
            await _log("error", "[guanfang][home] homeVideo 失败: %s" % e)
            videos = {}
        if isinstance(videos, dict) and videos.get("list"):
            result["list"] = videos["list"]
        else:
            result.setdefault("list", [])
        result.setdefault("filters", {})
        return result
    except Exception as e:
        await _log("error", "[guanfang][home] 失败: %s" % e)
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
        await _log("info", "[guanfang][category] categoryId=%s, page=%s" % (tid, page))
        result = await _maybe_await(sp.categoryContent(tid, str(page), True, _filters(p)))
        return _normalize_page(result, page)
    except Exception as e:
        await _log("error", "[guanfang][category] 失败: %s" % e)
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
        await _log("info", "[guanfang][detail] videoId=%s" % ids[0])
        raw = await _maybe_await(sp.detailContent(ids))
        if isinstance(raw, dict) and not (raw.get("list") or []):
            await _log("error", "[guanfang][detail] 失败: %s" % (raw.get("msg") or "empty"))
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
        await _log("error", "[guanfang][detail] 失败: %s" % e)
        return {"list": []}


async def search(params, context):
    page = _page(params)
    try:
        sp = _get_spider()
        p = params or {}
        keyword = str(p.get("keyword") or p.get("wd") or p.get("key") or "").strip()
        if not keyword:
            return {"list": [], "page": page, "pagecount": 0, "total": 0}
        await _log("info", "[guanfang][search] keyword=%s, page=%s" % (keyword, page))
        result = await _maybe_await(sp.searchContent(keyword, False, str(page)))
        return _normalize_page(result, page)
    except Exception as e:
        await _log("error", "[guanfang][search] 失败: %s" % e)
        return {"list": [], "page": page, "pagecount": 0, "total": 0}


async def play(params, context):
    p = params or {}
    flag = str(p.get("flag") or p.get("source") or "play")
    try:
        sp = _get_spider()
        play_id = str(p.get("playId") or p.get("id") or p.get("url") or "")
        if not play_id:
            raise ValueError("playId 不能为空")
        await _log("info", "[guanfang][play] playId=%s, flag=%s" % (play_id[:80], flag))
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
        await _log("error", "[guanfang][play] 失败: %s" % e)
        return {"urls": [], "flag": flag, "header": {}, "parse": 0}


if __name__ == "__main__":
    run({"home": home, "category": category, "detail": detail, "search": search, "play": play})
