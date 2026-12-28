# -*- coding: utf-8 -*-
# @name 我的直播源
# @version 1.0.0
# @downloadURL https://raw.githubusercontent.com/becauseyour/yingshi/main/直播平台/我的直播源.py
# @description 我的直播源（OmniBox 适配版）：央视/卫视直播频道，内置频道数据；不使用新版 SDK 已移除的方法

import base64
import re
import zlib

from spider_runner import OmniBox, run

UA = "Mozilla/5.0 (Linux; Android 13) AppleWebKit/537.36 Chrome/120.0 Mobile Safari/537.36"


def _decode(data):
    """解码隐藏数据：zlib + base64"""
    return zlib.decompress(base64.b64decode(data)).decode('utf-8')


def parse_raw(text):
    groups = []
    by_name = {}
    def get_group(gname):
        if gname not in by_name:
            g = {'name': gname, 'channels': []}
            by_name[gname] = g
            groups.append(g)
        return by_name[gname]
    current = None
    pending = None
    for line in text.splitlines():
        line = line.strip()
        if not line:
            continue
        if line.startswith('#EXTINF'):
            m = re.search(r'group-title="([^"]*)"', line)
            gname = m.group(1).strip() if m and m.group(1).strip() and m.group(1).strip() != '-' else '直播'
            name = line.rsplit(',', 1)[-1].strip() or '频道'
            pending = (gname, name)
            continue
        if line.startswith('#'):
            continue
        if '#genre#' in line:
            current = get_group(line.split(',')[0].strip() or '直播')
            continue
        if ',' in line and '://' in line.split(',', 1)[1]:
            name, url = line.split(',', 1)
            (current or get_group('直播'))['channels'].append({'name': name.strip(), 'url': url.strip()})
            continue
        if '://' in line:
            if pending:
                gname, name = pending
                get_group(gname)['channels'].append({'name': name, 'url': line})
                pending = None
            continue
        if ',' in line:
            name, url = line.split(',', 1)
            if url.strip():
                (current or get_group('直播'))['channels'].append({'name': name.strip(), 'url': url.strip()})
    return [g for g in groups if g['channels']]


# ========= 内置频道数据（原脚本隐藏数据，未改动） =========
_ENCODED = """
eNqNls9q20AQxu96jRwbJM2uVtr11Zc+QMgTxCSFNpQ2gVzbQiFpQiGE/KGmhdLSQhuDmjiOA65fxisrb1HRQuiuRjvjk8Hz08jz
zcw3UWS/jOpvb5cfrqvjy9WVzcH2i8FKFPX7a+uwurWz87yXJAAiNiIGYWKT94w2Otl6+jIBnTzZ3hjsxc/krv5LCIowPiEJQqQ+
kVEE+ISiCNEiHlGI9JGcIjKfKChC+YSmiNwnDEUUPgEphbRUB6pRREt2oDpFtnQHqlVkS3igekW2lAeqWWRLeaCkB6TKlPjSbZfH
fTsr6/lkeTJuvhCskj47urF3lw14f/GZeldvqBv44PtiNmQlBne+I3v0A1kt1aS0w6t/v1EPdBq6mp7aozMWKJ3ZWdwOq9MpD3Qy
2sOzxd1PHuhoXJWf6nfveaBTcDvat79nPND4xTnkFSdzZsuWZVMfHuhMWN285+gVD1R+cb7OeaBTnPp6bCcfeaBbnPFFk5QFqswF
J9yWy52ps9M59z/mbsZfV+yMTq8uT87r1294oPGmg5sRUnAHnHE7CIhVEWsdizTvPTyo+3JA40X33YDGy+6rAY3Pum8GNF512z8a
n3ebPxpfdFs/Gq+7jR+NNwHbxwVLA66PExAwfZwQAc/HCRmwfJzIAo6PEypg+DiRB+weJ4rABYoTmuO02NrD5ysl3QvnwFt6bSvB
OUH6M85J0oFwLiMtD+cUac44V5BnBM5pcjPjnCEPJXxPOjqglxnO/VfPqPn8AYmFj/M=
"""

RAW = _decode(_ENCODED)
CHANNELS = parse_raw(RAW)
CLASSES = [{"type_name": g["name"], "type_id": str(i)} for i, g in enumerate(CHANNELS)]


async def _log(level, msg):
    try:
        await OmniBox.log(level, msg)
    except Exception:
        pass


def _vod(tid, idx, ch):
    return {
        "vod_id": "%s_%s" % (tid, idx),
        "vod_name": ch["name"],
        "vod_pic": "",
        "vod_remarks": CHANNELS[tid]["name"],
    }


def _all_vods():
    out = []
    for tid, group in enumerate(CHANNELS):
        for idx, ch in enumerate(group["channels"]):
            out.append(_vod(tid, idx, ch))
    return out


def _group_index(tid):
    text = str(tid or "").strip()
    if text.isdigit() and int(text) < len(CHANNELS):
        return int(text)
    for i, group in enumerate(CHANNELS):
        if group["name"] == text:
            return i
    return 0


async def home(params, context):
    try:
        await _log("info", "[home] from=%s" % (context or {}).get("from", "web"))
        return {"class": CLASSES, "list": _all_vods(), "filters": {}}
    except Exception as e:
        await _log("error", "[home] 失败: %s" % e)
        return {"class": CLASSES, "list": [], "filters": {}}


async def category(params, context):
    p = params or {}
    tid = _group_index(p.get("categoryId") or p.get("tid") or p.get("type_id") or "0")
    try:
        page = max(1, int(p.get("page") or 1))
    except Exception:
        page = 1
    await _log("info", "[category] categoryId=%s, page=%s" % (tid, page))
    items = [_vod(tid, idx, ch) for idx, ch in enumerate(CHANNELS[tid]["channels"])]
    return {"list": items, "page": page, "pagecount": 1, "limit": len(items), "total": len(items)}


async def detail(params, context):
    p = params or {}
    vid = str(p.get("videoId") or p.get("id") or p.get("vod_id") or "").strip()
    try:
        tid_text, idx_text = vid.split("_", 1)
        tid, idx = int(tid_text), int(idx_text)
        ch = CHANNELS[tid]["channels"][idx]
    except Exception:
        return {"list": []}
    await _log("info", "[detail] videoId=%s" % vid)
    return {
        "list": [{
            "vod_id": vid,
            "vod_name": ch["name"],
            "vod_pic": "",
            "vod_remarks": CHANNELS[tid]["name"],
            "vod_content": ch["name"],
            "vod_play_sources": [{
                "name": "直播",
                "episodes": [{"name": ch["name"], "playId": ch["url"]}],
            }],
        }]
    }


async def search(params, context):
    p = params or {}
    keyword = str(p.get("keyword") or p.get("wd") or p.get("key") or "").strip()
    try:
        page = max(1, int(p.get("page") or 1))
    except Exception:
        page = 1
    if not keyword:
        return {"list": [], "page": page, "pagecount": 0, "total": 0}
    await _log("info", "[search] keyword=%s, page=%s" % (keyword, page))
    items = [v for v in _all_vods() if keyword in v["vod_name"] or keyword in v["vod_remarks"]]
    return {"list": items, "page": page, "pagecount": 1 if items else 0, "limit": len(items), "total": len(items)}


async def play(params, context):
    p = params or {}
    flag = str(p.get("flag") or p.get("source") or "直播")
    play_id = str(p.get("playId") or p.get("id") or p.get("url") or "").strip()
    await _log("info", "[play] playId=%s, flag=%s" % (play_id[:80], flag))
    if not play_id:
        return {"urls": [], "flag": flag, "header": {"User-Agent": UA}, "parse": 0}
    return {
        "urls": [{"name": "播放", "url": play_id}],
        "flag": flag,
        "header": {"User-Agent": UA},
        "parse": 0,
        "format": "hls",
    }


if __name__ == "__main__":
    run({"home": home, "category": category, "detail": detail, "search": search, "play": play})
