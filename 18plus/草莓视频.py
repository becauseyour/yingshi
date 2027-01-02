# -*- coding: utf-8 -*-
# @name 草莓视频
# @version 1.0.2
# @downloadURL https://raw.githubusercontent.com/becauseyour/yingshi/main/18plus/%E8%8D%89%E8%8E%93%E8%A7%86%E9%A2%91.py
# @description 草莓视频（OmniBox，AES解密）

import re
import json
import base64
from urllib.parse import quote
from spider_runner import OmniBox, run

HOST = "https://scor.t2j8l5ixcm.cc"
UA = "Mozilla/5.0 (iPhone; CPU iPhone OS 16_6 like Mac OS X) AppleWebKit/605.1.15"
AES_KEY = b"NHboMHZerxFQ401E"
AES_IV = b"i7JeCEIMVrj2W9xN"

CLASSES = [
    {"type_id": "featured", "type_name": "精选"},
    {"type_id": "51", "type_name": "国产"},
    {"type_id": "76", "type_name": "日韩"},
    {"type_id": "127", "type_name": "欧美"},
    {"type_id": "93", "type_name": "吃瓜"},
    {"type_id": "60", "type_name": "传媒"},
    {"type_id": "137", "type_name": "AI视频"},
    {"type_id": "83", "type_name": "动漫"},
]

def _aes_decrypt(data):
    """AES-128-CBC 解密。OmniBox 服务端无 cryptography/Crypto，纯 Python 实现。"""
    try:
        from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes
        dec = Cipher(algorithms.AES(AES_KEY), modes.CBC(AES_IV)).decryptor()
        plain = dec.update(data) + dec.finalize()
    except Exception:
        try:
            plain = _aes_cbc_decrypt_py(data, AES_KEY, AES_IV)
        except Exception:
            return b""
    if plain:
        pad = plain[-1]
        if 1 <= pad <= 16:
            plain = plain[:-pad]
    return plain


# --- 纯 Python AES-128（仅解密）---
def _gf_mul(a, b):
    p = 0
    for _ in range(8):
        if b & 1:
            p ^= a
        hi = a & 0x80
        a = (a << 1) & 0xFF
        if hi:
            a ^= 0x1B
        b >>= 1
    return p


def _build_inv_sbox():
    sbox = [0] * 256
    for i in range(256):
        inv = 0
        if i:
            inv = 1
            base, exp = i, 254
            while exp:
                if exp & 1:
                    inv = _gf_mul(inv, base)
                base = _gf_mul(base, base)
                exp >>= 1
        x = inv
        for shift in (1, 2, 3, 4):
            x ^= ((inv << shift) | (inv >> (8 - shift))) & 0xFF
        sbox[i] = (x ^ 0x63) & 0xFF
    inv_sbox = [0] * 256
    for i, v in enumerate(sbox):
        inv_sbox[v] = i
    return sbox, inv_sbox


_SBOX, _INV_SBOX = _build_inv_sbox()
_RCON = [1, 2, 4, 8, 16, 32, 64, 128, 27, 54]


def _expand_key(key):
    w = list(key)
    for i in range(4, 44):
        temp = w[(i - 1) * 4: i * 4]
        if i % 4 == 0:
            temp = [_SBOX[temp[1]] ^ _RCON[i // 4 - 1], _SBOX[temp[2]],
                    _SBOX[temp[3]], _SBOX[temp[0]]]
        for j in range(4):
            w.append(w[(i - 4) * 4 + j] ^ temp[j])
    return [w[r * 16:(r + 1) * 16] for r in range(11)]


def _aes_block_decrypt(block, round_keys):
    # state 索引 i = r + 4*c（列主序）
    def inv_shift_sub(st):
        out = [0] * 16
        for r in range(4):
            for c in range(4):
                out[r + 4 * c] = _INV_SBOX[st[r + 4 * ((c - r) % 4)]]
        return out

    state = [block[i] ^ round_keys[10][i] for i in range(16)]
    for rnd in range(9, 0, -1):
        state = inv_shift_sub(state)
        state = [state[i] ^ round_keys[rnd][i] for i in range(16)]
        out = [0] * 16
        for c in range(4):
            a = state[c * 4:(c + 1) * 4]
            out[c * 4 + 0] = _gf_mul(a[0], 14) ^ _gf_mul(a[1], 11) ^ _gf_mul(a[2], 13) ^ _gf_mul(a[3], 9)
            out[c * 4 + 1] = _gf_mul(a[0], 9) ^ _gf_mul(a[1], 14) ^ _gf_mul(a[2], 11) ^ _gf_mul(a[3], 13)
            out[c * 4 + 2] = _gf_mul(a[0], 13) ^ _gf_mul(a[1], 9) ^ _gf_mul(a[2], 14) ^ _gf_mul(a[3], 11)
            out[c * 4 + 3] = _gf_mul(a[0], 11) ^ _gf_mul(a[1], 13) ^ _gf_mul(a[2], 9) ^ _gf_mul(a[3], 14)
        state = out
    state = inv_shift_sub(state)
    return bytes(state[i] ^ round_keys[0][i] for i in range(16))


def _aes_cbc_decrypt_py(data, key, iv):
    round_keys = _expand_key(key)
    out, prev = b"", iv
    for off in range(0, len(data) - 15, 16):
        block = data[off:off + 16]
        dec = _aes_block_decrypt(block, round_keys)
        out += bytes(dec[i] ^ prev[i] for i in range(16))
        prev = block
    return out


async def _api(path):
    try:
        url = HOST + path
        res = await OmniBox.request(url, {
            "method": "GET",
            "headers": {"User-Agent": UA, "Accept": "application/json, text/plain, */*", "platform": "9", "Referer": HOST + "/"},
            "timeout": 15,
        })
        body = res.get("body") or ""
        if isinstance(body, str):
            body = body.strip()
            if body.startswith("{") or body.startswith("["):
                return json.loads(body)
            try:
                pad = len(body) % 4
                if pad:
                    body += "=" * (4 - pad)
                raw = base64.b64decode(body)
                plain = _aes_decrypt(raw)
                if plain:
                    return json.loads(plain.decode("utf-8", "ignore"))
            except Exception:
                pass
        return None
    except Exception as e:
        await OmniBox.log("error", f"[草莓] api failed: {e}")
        return None

def _cards(records):
    out = []
    if not isinstance(records, list):
        return out
    for r in records:
        if not isinstance(r, dict) or not r.get("viewKey"):
            continue
        if any(k in str(r.get("title") or "") for k in ("萝莉", "幼女", "未成年")):
            continue
        out.append({"vod_id": str(r["viewKey"]), "vod_name": str(r.get("title") or "").strip(), "vod_pic": str(r.get("poster") or ""), "vod_remarks": str(r.get("duration") or "")})
    return out

async def home(params, context):
    try:
        data = await _api("/app/movie/getList?page=1&pageSize=18&sort=2")
        items = _cards((data or {}).get("records") or [])
        return {"class": CLASSES, "list": items, "filters": {}}
    except Exception as e:
        await OmniBox.log("error", f"[home] {e}")
        return {"class": CLASSES, "list": [], "filters": {}}

async def category(params, context):
    try:
        p = params or {}
        tid = str(p.get("categoryId") or p.get("type_id") or "featured")
        page = int(p.get("page") or 1)
        if tid == "featured":
            path = f"/app/movie/getList?page={page}&pageSize=18&sort=2"
        else:
            path = f"/app/movie/getList?page={page}&pageSize=18&cid={tid}&sort=1"
        data = await _api(path)
        items = _cards((data or {}).get("records") or [])
        pc = int((data or {}).get("pageCount") or page)
        return {"list": items, "page": page, "pagecount": pc, "total": int((data or {}).get("total") or 0)}
    except Exception as e:
        await OmniBox.log("error", f"[category] {e}")
        return {"list": [], "page": 1, "pagecount": 0, "total": 0}

async def search(params, context):
    try:
        p = params or {}
        keyword = (p.get("keyword") or "").strip()
        page = int(p.get("page") or 1)
        if not keyword:
            return {"list": [], "page": 1, "pagecount": 0, "total": 0}
        data = await _api(f"/app/movie/getList?keyword={quote(keyword)}&page={page}&pageSize=18")
        items = _cards((data or {}).get("records") or [])
        return {"list": items, "page": page, "pagecount": 1, "total": 0}
    except Exception as e:
        await OmniBox.log("error", f"[search] {e}")
        return {"list": [], "page": 1, "pagecount": 0, "total": 0}

async def detail(params, context):
    try:
        p = params or {}
        vk = str(p.get("videoId") or p.get("id") or "").strip()
        if not vk:
            return {"list": []}
        data = await _api(f"/app/movie/getDetail?viewKey={quote(vk)}")
        d = (data or {}).get("data") if isinstance(data, dict) else None
        if not isinstance(d, dict):
            return {"list": []}
        title = str(d.get("title") or "").strip()
        pic = str(d.get("poster") or "")
        return {"list": [{"vod_id": vk, "vod_name": title, "vod_pic": pic, "vod_remarks": str(d.get("duration") or ""), "vod_play_sources": [{"name": "草莓", "episodes": [{"name": "正片", "playId": vk}]}]}]}
    except Exception as e:
        await OmniBox.log("error", f"[detail] {e}")
        return {"list": []}

async def play(params, context):
    try:
        p = params or {}
        vk = str(p.get("playId") or "").strip()
        headers = {"User-Agent": UA, "Referer": HOST + "/"}
        if not vk:
            return {"urls": [], "parse": 0, "header": headers}
        data = await _api(f"/app/movie/getPlayUrl?viewKey={quote(vk)}")
        d = (data or {}).get("data") if isinstance(data, dict) else None
        if not isinstance(d, dict):
            return {"urls": [], "parse": 0, "header": headers}
        play_url = str(d.get("playUrl") or "")
        if not play_url:
            return {"urls": [], "parse": 0, "header": headers}
        if not play_url.startswith("http"):
            infos = d.get("sourceInfoListVO") or []
            if infos and isinstance(infos[0], dict):
                domain = str(infos[0].get("playDomain") or "").rstrip("/")
                if domain:
                    play_url = domain + play_url
        return {"urls": [{"name": "播放", "url": play_url}], "parse": 0, "header": headers}
    except Exception as e:
        await OmniBox.log("error", f"[play] {e}")
        return {"urls": [], "parse": 0, "header": {}}

if __name__ == "__main__":
    run({"home": home, "category": category, "detail": detail, "search": search, "play": play})
