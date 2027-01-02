# -*- coding: utf-8 -*-
# @name 有料视频
# @version 1.0.3
# @downloadURL https://raw.githubusercontent.com/becauseyour/yingshi/main/18plus/有料视频.py
# @description 有料视频（OmniBox）游客态 + AES解密

import base64
import hashlib
import json
import time
import urllib.parse
from spider_runner import OmniBox, run

UA = "Mozilla/5.0 (Linux; Android 13; Pixel 7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Mobile Safari/537.36"
SALT = "a2ef62227536ab01"
INIT_HOSTS = [
    "https://init.ylapi2028.com/api",
    "https://wyinit.al.akqgmf.com/api",
    "https://wyinit.ylapi9527.com/api",
]
FALLBACK_CATS = [
    ("0", "最新更新"),
    ("348", "18岁"),
    ("44", "乱伦禁忌"), ("320", "热点爆料"),
    ("359", "SM调教"), ("38", "国产精选"), ("48", "极致稀缺"),
    ("41", "福利博主"), ("37", "成人厂牌"), ("39", "日韩AV"),
    ("40", "欧美性爱"), ("262", "性爱课堂"), ("43", "二次元"),
]

# AES-128-CBC 解密（纯 Python）
_SBOX = [
    0x63,0x7c,0x77,0x7b,0xf2,0x6b,0x6f,0xc5,0x30,0x01,0x67,0x2b,0xfe,0xd7,0xab,0x76,
    0xca,0x82,0xc9,0x7d,0xfa,0x59,0x47,0xf0,0xad,0xd4,0xa2,0xaf,0x9c,0xa4,0x72,0xc0,
    0xb7,0xfd,0x93,0x26,0x36,0x3f,0xf7,0xcc,0x34,0xa5,0xe5,0xf1,0x71,0xd8,0x31,0x15,
    0x04,0xc7,0x23,0xc3,0x18,0x96,0x05,0x9a,0x07,0x12,0x80,0xe2,0xeb,0x27,0xb2,0x75,
    0x09,0x83,0x2c,0x1a,0x1b,0x6e,0x5a,0xa0,0x52,0x3b,0xd6,0xb3,0x29,0xe3,0x2f,0x84,
    0x53,0xd1,0x00,0xed,0x20,0xfc,0xb1,0x5b,0x6a,0xcb,0xbe,0x39,0x4a,0x4c,0x58,0xcf,
    0xd0,0xef,0xaa,0xfb,0x43,0x4d,0x33,0x85,0x45,0xf9,0x02,0x7f,0x50,0x3c,0x9f,0xa8,
    0x51,0xa3,0x40,0x8f,0x92,0x9d,0x38,0xf5,0xbc,0xb6,0xda,0x21,0x10,0xff,0xf3,0xd2,
    0xcd,0x0c,0x13,0xec,0x5f,0x97,0x44,0x17,0xc4,0xa7,0x7e,0x3d,0x64,0x5d,0x19,0x73,
    0x60,0x81,0x4f,0xdc,0x22,0x2a,0x90,0x88,0x46,0xee,0xb8,0x14,0xde,0x5e,0x0b,0xdb,
    0xe0,0x32,0x3a,0x0a,0x49,0x06,0x24,0x5c,0xc2,0xd3,0xac,0x62,0x91,0x95,0xe4,0x79,
    0xe7,0xc8,0x37,0x6d,0x8d,0xd5,0x4e,0xa9,0x6c,0x56,0xf4,0xea,0x65,0x7a,0xae,0x08,
    0xba,0x78,0x25,0x2e,0x1c,0xa6,0xb4,0xc6,0xe8,0xdd,0x74,0x1f,0x4b,0xbd,0x8b,0x8a,
    0x70,0x3e,0xb5,0x66,0x48,0x03,0xf6,0x0e,0x61,0x35,0x57,0xb9,0x86,0xc1,0x1d,0x9e,
    0xe1,0xf8,0x98,0x11,0x69,0xd9,0x8e,0x94,0x9b,0x1e,0x87,0xe9,0xce,0x55,0x28,0xdf,
    0x8c,0xa1,0x89,0x0d,0xbf,0xe6,0x42,0x68,0x41,0x99,0x2d,0x0f,0xb0,0x54,0xbb,0x16]
_RCON = [0x01,0x02,0x04,0x08,0x10,0x20,0x40,0x80,0x1b,0x36,0x6c,0xd8,0xab,0x4d]
_INV_SBOX = [0]*256
for _i,_v in enumerate(_SBOX):
    _INV_SBOX[_v] = _i

def _xtime(a):
    return ((a<<1)^0x1b)&0xff if a&0x80 else (a<<1)&0xff

def _gmul(a,b):
    r=0
    while b:
        if b&1: r^=a
        a=_xtime(a); b>>=1
    return r

_MUL9=[_gmul(i,9) for i in range(256)]
_MUL11=[_gmul(i,11) for i in range(256)]
_MUL13=[_gmul(i,13) for i in range(256)]
_MUL14=[_gmul(i,14) for i in range(256)]

def _expand_key128(key):
    Nk,Nr=4,10
    w=[list(key[4*i:4*i+4]) for i in range(Nk)]
    for i in range(Nk,4*(Nr+1)):
        t=list(w[i-1])
        if i%Nk==0:
            t=[_SBOX[t[1]]^_RCON[i//Nk-1],_SBOX[t[2]],_SBOX[t[3]],_SBOX[t[0]]]
        w.append([w[i-Nk][j]^t[j] for j in range(4)])
    return [bytes(sum(w[4*r:4*r+4],[])) for r in range(Nr+1)]

def _inv_shift_rows(s):
    out=[0]*16
    for r in range(4):
        for c in range(4):
            out[4*c+r]=s[4*((c-r)%4)+r]
    return out

def _inv_mix_columns(s):
    out=[0]*16
    for c in range(4):
        a0,a1,a2,a3=s[4*c:4*c+4]
        out[4*c+0]=_MUL14[a0]^_MUL11[a1]^_MUL13[a2]^_MUL9[a3]
        out[4*c+1]=_MUL9[a0]^_MUL14[a1]^_MUL11[a2]^_MUL13[a3]
        out[4*c+2]=_MUL13[a0]^_MUL9[a1]^_MUL14[a2]^_MUL11[a3]
        out[4*c+3]=_MUL11[a0]^_MUL13[a1]^_MUL9[a2]^_MUL14[a3]
    return out

def _aes128_decrypt_block(block,rkeys):
    s=[b^k for b,k in zip(block,rkeys[10])]
    for rnd in range(9,0,-1):
        s=[_INV_SBOX[b] for b in s]
        s=_inv_shift_rows(s)
        s=[b^k for b,k in zip(s,rkeys[rnd])]
        s=_inv_mix_columns(s)
    s=[_INV_SBOX[b] for b in s]
    s=_inv_shift_rows(s)
    s=[b^k for b,k in zip(s,rkeys[0])]
    return bytes(s)

_AES_KEY=b"ec5279154d05ac2c"
_AES_IV=b"515cd1587d7cfbdd"
_AES_RKEYS=None

def _aes_cbc_decrypt(b64text):
    global _AES_RKEYS
    if _AES_RKEYS is None:
        _AES_RKEYS=_expand_key128(_AES_KEY)
    if isinstance(b64text,bytes):
        b64text=b64text.decode("ascii","ignore")
    b64text="".join(b64text.split())
    try:
        raw=base64.b64decode(b64text)
    except Exception:
        return b""
    if not raw or len(raw)%16:
        return b""
    out=bytearray()
    prev=_AES_IV
    for i in range(0,len(raw),16):
        blk=raw[i:i+16]
        dec=_aes128_decrypt_block(blk,_AES_RKEYS)
        out.extend(bytes(a^b for a,b in zip(dec,prev)))
        prev=blk
    if out:
        pad=out[-1]
        if 1<=pad<=16 and len(out)>=pad:
            out=out[:-pad]
    return bytes(out)

def _parse_resp(raw):
    if not raw:
        return None
    try:
        return json.loads(raw if isinstance(raw,str) else raw.decode("utf-8","ignore"))
    except Exception:
        pass
    dec=_aes_cbc_decrypt(raw if isinstance(raw,str) else raw)
    if not dec:
        return None
    try:
        return json.loads(dec.decode("utf-8","ignore"))
    except Exception:
        return None

_api_base=""
_token=""
_uid=""

async def _post(url,body):
    t=int(time.time())
    pathname=urllib.parse.urlparse(url).path
    sign=hashlib.md5(f"{pathname}?time={t}&{SALT}".encode()).hexdigest()
    data=urllib.parse.urlencode(body or {}).encode()
    headers={
        "User-Agent":UA,
        "Content-Type":"application/x-www-form-urlencoded",
        "X-App-Version":"12",
        "time":str(t),
        "sign":sign,
    }
    if _token:
        headers["Access-Token"]=_token
    if _uid:
        headers["uid"]=str(_uid)
    try:
        res=await OmniBox.request(url,{"method":"POST","headers":headers,"body":data.decode(),"timeout":15})
        return res.get("body") or ""
    except Exception:
        return ""

async def _init():
    global _api_base,_token,_uid
    if _api_base:
        return True
    body={"system":"3","mobile_model":"unknown","system_version":"unknown","new_live":"1"}
    for host in INIT_HOSTS:
        url=host.rstrip("/")+"/player/do_init_h5"
        raw=await _post(url,body)
        env=_parse_resp(raw)
        if env and env.get("code")==1 and isinstance(env.get("data"),dict):
            d=env["data"]
            api=(d.get("api_url") or "").rstrip("/")
            if api:
                if urllib.parse.urlparse(api).path in ("", "/"):
                    api+="/api"
                _api_base=api
                pi=d.get("player_info") or {}
                _token=str(pi.get("token") or "")
                _uid=str(pi.get("uid") or "")
                return True
        else:
            await OmniBox.log("warn",f"[youliao] init fail host={host} resp={str(env)[:120]}")
    return False

async def _call(path,body=None):
    if not await _init():
        if not await _init():
            return None
    url=_api_base.rstrip("/")+"/"+path.lstrip("/")
    raw=await _post(url,body or {})
    env=_parse_resp(raw)
    if env and env.get("code")==1:
        return env.get("data")
    return None

def _vod(x):
    if not isinstance(x,dict):
        return None
    vid=x.get("video_id") or x.get("id")
    if vid is None:
        return None
    title=(x.get("title") or x.get("video_title") or "").strip()
    if not title:
        return None
    pic=x.get("img") or x.get("video_img") or ""
    remarks=(x.get("video_time") or "").strip()
    return {"vod_id":str(vid),"vod_name":title,"vod_pic":pic,"vod_remarks":remarks}

async def home(params,context):
    classes=[{"type_id":i,"type_name":n} for i,n in FALLBACK_CATS]
    items=[]
    try:
        data=await _call("/video/new_update_list",{"page":1})
        if isinstance(data,dict):
            for g in data.get("list") or []:
                if isinstance(g,dict):
                    for x in g.get("list") or []:
                        v=_vod(x)
                        if v: items.append(v)
            if not items:
                for x in data.get("list") or []:
                    v=_vod(x)
                    if v: items.append(v)
        elif isinstance(data,list):
            for x in data:
                v=_vod(x)
                if v: items.append(v)
    except Exception as e:
        await OmniBox.log("error",f"[youliao] home {type(e).__name__}: {e}")
    if not items:
        await OmniBox.log("warn","[youliao] home empty (init/captcha?)")
    return {"class":classes,"list":items[:30],"filters":{}}

async def category(params,context):
    try:
        p=params or {}
        tid=str(p.get("categoryId") or p.get("tid") or p.get("type_id") or "0")
        page=int(p.get("page") or 1)
        if tid=="0":
            data=await _call("/video/new_update_list",{"page":page})
        else:
            data=await _call("/video/cate_list",{"cate_id":int(tid),"page":page})
        items=[]
        if isinstance(data,dict):
            for g in data.get("list") or []:
                if isinstance(g,dict):
                    for x in g.get("list") or []:
                        v=_vod(x)
                        if v:
                            items.append(v)
            if not items:
                for x in data.get("list") or []:
                    v=_vod(x)
                    if v:
                        items.append(v)
        elif isinstance(data,list):
            for x in data:
                v=_vod(x)
                if v:
                    items.append(v)
        return {"list":items,"page":page,"pagecount":page+(1 if len(items)>=20 else 0),"total":len(items)}
    except Exception as e:
        await OmniBox.log("error",f"[youliao] category {type(e).__name__}: {e}")
        return {"list":[],"page":1,"pagecount":0,"total":0}

async def search(params,context):
    try:
        p=params or {}
        key=(p.get("keyword") or p.get("wd") or p.get("key") or "").strip()
        page=int(p.get("page") or 1)
        if not key:
            return {"list":[],"page":1,"pagecount":0,"total":0}
        data=await _call("/video/search_list",{"keyword":key,"page":page})
        items=[]
        rows=data if isinstance(data,list) else (data.get("list") or [] if isinstance(data,dict) else [])
        if True:
            for x in rows:
                v=_vod(x)
                if v:
                    items.append(v)
        return {"list":items,"page":page,"pagecount":1,"total":len(items)}
    except Exception as e:
        await OmniBox.log("error",f"[youliao] search {type(e).__name__}: {e}")
        return {"list":[],"page":1,"pagecount":0,"total":0}

async def detail(params,context):
    try:
        p=params or {}
        vid=str(p.get("videoId") or p.get("id") or "").strip()
        if not vid:
            return {"list":[]}
        d=await _call("/video/video_info",{"video_id":vid,"is_h5":1,"system":3})
        if not isinstance(d,dict):
            return {"list":[]}
        vi=d.get("video_info") or {}
        title=(vi.get("title") or "").strip() or vid
        pic=vi.get("img") or ""
        url=vi.get("url") or ""
        # index2 -> index
        if "index2.m3u8" in url:
            url=url.replace("index2.m3u8","index.m3u8")
        eps=[{"name":"播放","playId":url}] if url else []
        return {"list":[{"vod_id":vid,"vod_name":title,"vod_pic":pic,
                          "vod_play_sources":[{"name":"小七专线","episodes":eps}]}]}
    except Exception as e:
        await OmniBox.log("error",f"[youliao] detail {type(e).__name__}: {e}")
        return {"list":[]}

async def play(params,context):
    try:
        p=params or {}
        pid=str(p.get("playId") or p.get("id") or p.get("url") or "").strip()
        headers={"User-Agent":UA,"Referer":"https://fbslur.tazitev.cn/"}
        if pid.startswith("http"):
            return {"urls":[{"name":"播放","url":pid}],"parse":0,"header":headers}
        return {"urls":[],"parse":0,"header":{}}
    except Exception as e:
        await OmniBox.log("error",f"[youliao] play {type(e).__name__}: {e}")
        return {"urls":[],"parse":0,"header":{}}

if __name__=="__main__":
    run({"home":home,"category":category,"detail":detail,"search":search,"play":play})
