# -*- coding: utf-8 -*-
# @name 爱瓜TV
# @version 1.0.0
# @downloadURL https://raw.githubusercontent.com/becauseyour/yingshi/main/18plus/爱瓜TV.py
# @description 爱瓜TV（OmniBox 适配版）：分类/筛选/搜索/详情/三线路播放；不使用新版 SDK 已移除的方法

import html as _html
import json
import re
from urllib.parse import quote

from spider_runner import OmniBox, run

HOST = "https://aigua8.com"
UA = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/114.0.0.0 Safari/537.36"
)
HEADERS = {"User-Agent": UA, "Referer": HOST + "/"}
PAGE_SIZE = 28
# 播放线路：源名 -> play-url 接口 resource_url 的 key
SOURCE_KEYS = {"分享者在线1": "1", "分享者在线2": "16", "分享者在线3": "21"}

CLASSES = [{'type_id': '2', 'type_name': '电视剧'}, {'type_id': '1', 'type_name': '电影'}, {'type_id': '3', 'type_name': '综艺'}, {'type_id': '4', 'type_name': '动漫'}, {'type_id': '32', 'type_name': '纪录片'}]
FILTERS = {'1': [{'name': '剧情', 'key': 'class', 'value': [{'n': '全部', 'v': '0'}, {'n': '魔幻', 'v': '179'}, {'n': '动作', 'v': '154'}, {'n': '科幻', 'v': '159'}, {'n': '惊悚', 'v': '156'}, {'n': '犯罪', 'v': '157'}, {'n': '剧情', 'v': '161'}, {'n': '悬疑', 'v': '160'}, {'n': '奇幻', 'v': '226'}, {'n': '爱情', 'v': '155'}, {'n': '战争', 'v': '164'}, {'n': '恐怖', 'v': '169'}, {'n': '喜剧', 'v': '153'}, {'n': '冒险', 'v': '280'}, {'n': '灾难', 'v': '281'}, {'n': '歌舞', 'v': '282'}, {'n': '动画', 'v': '283'}, {'n': '经典', 'v': '284'}, {'n': '同性', 'v': '285'}, {'n': '网络电影', 'v': '286'}, {'n': '其他', 'v': '178'}]}, {'name': '地区', 'key': 'area', 'value': [{'n': '全部', 'v': '0'}, {'n': '大陆', 'v': '18'}, {'n': '日本', 'v': '24'}, {'n': '香港', 'v': '20'}, {'n': '韩国', 'v': '21'}, {'n': '台湾', 'v': '23'}, {'n': '英国', 'v': '22'}, {'n': '东南亚', 'v': '29'}, {'n': '欧美', 'v': '19'}, {'n': '其它', 'v': '30'}]}, {'name': '年份', 'key': 'year', 'value': [{'n': '全部', 'v': '0'}, {'n': '2025', 'v': '131'}, {'n': '2024', 'v': '130'}, {'n': '2023', 'v': '129'}, {'n': '2022', 'v': '21'}, {'n': '2021', 'v': '22'}, {'n': '2020', 'v': '23'}, {'n': '2019', 'v': '24'}, {'n': '2018', 'v': '25'}, {'n': '2017', 'v': '26'}, {'n': '2016', 'v': '27'}, {'n': '2015', 'v': '28'}, {'n': '2014', 'v': '29'}, {'n': '2013', 'v': '30'}, {'n': '2012', 'v': '31'}, {'n': '2011', 'v': '32'}, {'n': '2010', 'v': '33'}, {'n': '2009', 'v': '34'}, {'n': '2008', 'v': '35'}, {'n': '更早', 'v': '127'}]}, {'name': '状态', 'key': 'status', 'value': [{'n': '全部', 'v': '0'}, {'n': '完结', 'v': '1'}, {'n': '更新中', 'v': '2'}]}, {'name': '排序', 'key': 'by', 'value': [{'n': '添加时间', 'v': 'new'}, {'n': '人气高低', 'v': 'hot'}, {'n': '评分高低', 'v': 'score'}]}], '2': [{'name': '剧情', 'key': 'class', 'value': [{'n': '全部', 'v': '0'}, {'n': '短剧', 'v': '364'}, {'n': '偶像', 'v': '251'}, {'n': '爱情', 'v': '252'}, {'n': '言情', 'v': '253'}, {'n': '古装', 'v': '254'}, {'n': '历史', 'v': '255'}, {'n': '玄幻', 'v': '256'}, {'n': '谍战', 'v': '257'}, {'n': '历险', 'v': '258'}, {'n': '都市', 'v': '259'}, {'n': '科幻', 'v': '260'}, {'n': '军旅', 'v': '261'}, {'n': '喜剧', 'v': '262'}, {'n': '武侠', 'v': '263'}, {'n': '江湖', 'v': '264'}, {'n': '罪案', 'v': '265'}, {'n': '青春', 'v': '266'}, {'n': '家庭', 'v': '267'}, {'n': '战争', 'v': '268'}, {'n': '悬疑', 'v': '269'}, {'n': '穿越', 'v': '270'}, {'n': '宫廷', 'v': '271'}, {'n': '神话', 'v': '272'}, {'n': '商战', 'v': '273'}, {'n': '警匪', 'v': '274'}, {'n': '动作', 'v': '275'}, {'n': '惊悚', 'v': '276'}, {'n': '剧情', 'v': '277'}, {'n': '同性', 'v': '278'}, {'n': '奇幻', 'v': '279'}, {'n': '其他', 'v': '231'}]}, {'name': '地区', 'key': 'area', 'value': [{'n': '全部', 'v': '0'}, {'n': '大陆', 'v': '18'}, {'n': '日本', 'v': '24'}, {'n': '香港', 'v': '20'}, {'n': '韩国', 'v': '21'}, {'n': '台湾', 'v': '23'}, {'n': '英国', 'v': '22'}, {'n': '东南亚', 'v': '29'}, {'n': '欧美', 'v': '19'}, {'n': '其它', 'v': '30'}]}, {'name': '年份', 'key': 'year', 'value': [{'n': '全部', 'v': '0'}, {'n': '2025', 'v': '131'}, {'n': '2024', 'v': '130'}, {'n': '2023', 'v': '129'}, {'n': '2022', 'v': '21'}, {'n': '2021', 'v': '22'}, {'n': '2020', 'v': '23'}, {'n': '2019', 'v': '24'}, {'n': '2018', 'v': '25'}, {'n': '2017', 'v': '26'}, {'n': '2016', 'v': '27'}, {'n': '2015', 'v': '28'}, {'n': '2014', 'v': '29'}, {'n': '2013', 'v': '30'}, {'n': '2012', 'v': '31'}, {'n': '2011', 'v': '32'}, {'n': '2010', 'v': '33'}, {'n': '2009', 'v': '34'}, {'n': '2008', 'v': '35'}, {'n': '更早', 'v': '127'}]}, {'name': '状态', 'key': 'status', 'value': [{'n': '全部', 'v': '0'}, {'n': '完结', 'v': '1'}, {'n': '更新中', 'v': '2'}]}, {'name': '排序', 'key': 'by', 'value': [{'n': '添加时间', 'v': 'new'}, {'n': '人气高低', 'v': 'hot'}, {'n': '评分高低', 'v': 'score'}]}], '3': [{'name': '类型', 'key': 'class', 'value': [{'n': '全部', 'v': '0'}, {'n': '生活', 'v': '229'}, {'n': '脱口秀', 'v': '228'}, {'n': '真人秀', 'v': '227'}, {'n': '访谈', 'v': '168'}, {'n': '选秀', 'v': '287'}, {'n': '网综', 'v': '288'}, {'n': '搞笑', 'v': '289'}, {'n': '竞技', 'v': '290'}, {'n': '情感', 'v': '291'}, {'n': '演唱会', 'v': '292'}, {'n': '晚会', 'v': '293'}, {'n': '其他', 'v': '232'}]}, {'name': '地区', 'key': 'area', 'value': [{'n': '全部', 'v': '0'}, {'n': '大陆', 'v': '18'}, {'n': '日本', 'v': '24'}, {'n': '香港', 'v': '20'}, {'n': '韩国', 'v': '21'}, {'n': '台湾', 'v': '23'}, {'n': '东南亚', 'v': '29'}, {'n': '欧美', 'v': '19'}, {'n': '其它', 'v': '30'}]}, {'name': '年份', 'key': 'year', 'value': [{'n': '全部', 'v': '0'}, {'n': '2025', 'v': '131'}, {'n': '2024', 'v': '130'}, {'n': '2023', 'v': '129'}, {'n': '2022', 'v': '21'}, {'n': '2021', 'v': '22'}, {'n': '2020', 'v': '23'}, {'n': '2019', 'v': '24'}, {'n': '2018', 'v': '25'}, {'n': '2017', 'v': '26'}, {'n': '2016', 'v': '27'}, {'n': '2015', 'v': '28'}, {'n': '2014', 'v': '29'}, {'n': '2013', 'v': '30'}, {'n': '2012', 'v': '31'}, {'n': '2011', 'v': '32'}, {'n': '2010', 'v': '33'}, {'n': '2009', 'v': '34'}, {'n': '2008', 'v': '35'}, {'n': '更早', 'v': '127'}]}, {'name': '状态', 'key': 'status', 'value': [{'n': '全部', 'v': '0'}, {'n': '完结', 'v': '1'}, {'n': '更新中', 'v': '2'}]}, {'name': '排序', 'key': 'by', 'value': [{'n': '添加时间', 'v': 'new'}, {'n': '人气高低', 'v': 'hot'}, {'n': '评分高低', 'v': 'score'}]}], '4': [{'name': '类型', 'key': 'class', 'value': [{'n': '全部', 'v': '0'}, {'n': '儿童', 'v': '363'}, {'n': '格斗', 'v': '167'}, {'n': '热血', 'v': '165'}, {'n': '机战', 'v': '166'}, {'n': '少女', 'v': '294'}, {'n': '竞技', 'v': '295'}, {'n': '科幻', 'v': '296'}, {'n': '爆笑', 'v': '297'}, {'n': '推理', 'v': '298'}, {'n': '魔幻', 'v': '299'}, {'n': '冒险', 'v': '300'}, {'n': '恋爱', 'v': '301'}, {'n': '校园', 'v': '302'}, {'n': '治愈', 'v': '303'}, {'n': '泡面', 'v': '304'}, {'n': '穿越', 'v': '305'}, {'n': '灵异', 'v': '306'}, {'n': '耽美', 'v': '307'}, {'n': '剧场版', 'v': '308'}, {'n': '其他', 'v': '170'}]}, {'name': '地区', 'key': 'area', 'value': [{'n': '全部', 'v': '0'}, {'n': '大陆', 'v': '18'}, {'n': '日本', 'v': '24'}, {'n': '香港', 'v': '20'}, {'n': '韩国', 'v': '21'}, {'n': '台湾', 'v': '23'}, {'n': '英国', 'v': '22'}, {'n': '东南亚', 'v': '29'}, {'n': '欧美', 'v': '19'}, {'n': '其它', 'v': '30'}]}, {'name': '年份', 'key': 'year', 'value': [{'n': '全部', 'v': '0'}, {'n': '2025', 'v': '131'}, {'n': '2024', 'v': '130'}, {'n': '2023', 'v': '129'}, {'n': '2022', 'v': '21'}, {'n': '2021', 'v': '22'}, {'n': '2020', 'v': '23'}, {'n': '2019', 'v': '24'}, {'n': '2018', 'v': '25'}, {'n': '2017', 'v': '26'}, {'n': '2016', 'v': '27'}, {'n': '2015', 'v': '28'}, {'n': '2014', 'v': '29'}, {'n': '2013', 'v': '30'}, {'n': '2012', 'v': '31'}, {'n': '2011', 'v': '32'}, {'n': '2010', 'v': '33'}, {'n': '2009', 'v': '34'}, {'n': '2008', 'v': '35'}, {'n': '更早', 'v': '127'}]}, {'name': '状态', 'key': 'status', 'value': [{'n': '全部', 'v': '0'}, {'n': '完结', 'v': '1'}, {'n': '更新中', 'v': '2'}]}, {'name': '排序', 'key': 'by', 'value': [{'n': '添加时间', 'v': 'new'}, {'n': '人气高低', 'v': 'hot'}, {'n': '评分高低', 'v': 'score'}]}], '32': [{'name': '类型', 'key': 'class', 'value': [{'n': '全部', 'v': '0'}]}, {'name': '地区', 'key': 'area', 'value': [{'n': '全部', 'v': '0'}]}, {'name': '年份', 'key': 'year', 'value': [{'n': '全部', 'v': '0'}, {'n': '2025', 'v': '131'}, {'n': '2024', 'v': '130'}, {'n': '2023', 'v': '129'}, {'n': '2022', 'v': '21'}, {'n': '2021', 'v': '22'}, {'n': '2020', 'v': '23'}, {'n': '2019', 'v': '24'}, {'n': '2018', 'v': '25'}, {'n': '2017', 'v': '26'}, {'n': '2016', 'v': '27'}, {'n': '2015', 'v': '28'}, {'n': '2014', 'v': '29'}, {'n': '2013', 'v': '30'}, {'n': '2012', 'v': '31'}, {'n': '2011', 'v': '32'}, {'n': '2010', 'v': '33'}, {'n': '2009', 'v': '34'}, {'n': '2008', 'v': '35'}, {'n': '更早', 'v': '127'}]}, {'name': '状态', 'key': 'status', 'value': [{'n': '全部', 'v': '0'}, {'n': '完结', 'v': '1'}, {'n': '更新中', 'v': '2'}]}, {'name': '排序', 'key': 'by', 'value': [{'n': '添加时间', 'v': 'new'}, {'n': '人气高低', 'v': 'hot'}, {'n': '评分高低', 'v': 'score'}]}]}


async def _log(level, msg):
    try:
        await OmniBox.log(level, msg)
    except Exception:
        pass


async def _get(url):
    res = await OmniBox.request(url, {"method": "GET", "headers": HEADERS, "timeout": 15})
    body = res.get("body") or ""
    if isinstance(body, bytes):
        body = body.decode("utf-8", "ignore")
    try:
        status = int(res.get("statusCode") or 0)
    except Exception:
        status = 0
    return status, str(body)


def _clean(s):
    if not s:
        return ""
    s = re.sub(r"<[^>]+>", "", str(s))
    return re.sub(r"\s+", " ", _html.unescape(s)).strip()


def _page(v):
    try:
        return max(1, int(v))
    except Exception:
        return 1


def _parse_home_cards(html_text):
    out, seen = [], set()
    for chunk in html_text.split('<div class="Movie-list">')[1:]:
        m = re.search(r'href="[^"]*video_id=(\d+)"', chunk)
        if not m or m.group(1) in seen:
            continue
        vid = m.group(1)
        name_m = re.search(r'class="Movie-name01"[^>]*>([\s\S]*?)</div>', chunk)
        name = _clean(name_m.group(1)) if name_m else ""
        if not name:
            continue
        pic_m = re.search(r'originalSrc="([^"]+)"', chunk, re.I)
        pic = pic_m.group(1) if pic_m else ""
        if pic.startswith("//"):
            pic = "https:" + pic
        elif pic.startswith("/"):
            pic = HOST + pic
        rem_m = re.search(
            r'class="Movie-type02">[\s\S]*?<div[^>]*>[^<]*</div>\s*<div[^>]*>([^<]*)</div>',
            chunk,
        )
        seen.add(vid)
        out.append({
            "vod_id": vid,
            "vod_name": name,
            "vod_pic": pic,
            "vod_remarks": _clean(rem_m.group(1)) if rem_m else "",
        })
    return out


async def home(params, context):
    try:
        await _log("info", "[home] from=%s" % (context or {}).get("from", "web"))
        status, body = await _get(HOST)
        items = _parse_home_cards(body)[:48] if status < 400 else []
        return {"class": CLASSES, "list": items, "filters": FILTERS}
    except Exception as e:
        await _log("error", "[home] 失败: %s" % e)
        return {"class": CLASSES, "list": [], "filters": FILTERS}


async def category(params, context):
    p = params or {}
    cid = str(p.get("categoryId") or p.get("tid") or p.get("type_id") or "1")
    page = _page(p.get("page") or p.get("pg") or 1)
    url = (
        HOST
        + "/video/refresh-cate?page_num=%s&sorttype=desc&channel_id=%s&tag=%s&area=%s"
          "&year=%s&status=%s&sort=%s&page_size=%s"
        % (
            page,
            quote(cid),
            quote(str(p.get("class") or "0")),
            quote(str(p.get("area") or "0")),
            quote(str(p.get("year") or "0")),
            quote(str(p.get("status") or "0")),
            quote(str(p.get("by") or "new")),
            PAGE_SIZE,
        )
    )
    try:
        await _log("info", "[category] categoryId=%s page=%s" % (cid, page))
        status, body = await _get(url)
        data = json.loads(body) if status < 400 and body.strip().startswith("{") else {}
        raw = ((data.get("data") or {}).get("list")) or []
        items = [
            {
                "vod_id": str(i.get("video_id") or ""),
                "vod_name": str(i.get("video_name") or ""),
                "vod_pic": str(i.get("cover") or ""),
                "vod_remarks": str(i.get("flag") or ""),
            }
            for i in raw
            if isinstance(i, dict) and i.get("video_id")
        ]
        return {
            "list": items,
            "page": page,
            "pagecount": page + 1 if len(items) >= PAGE_SIZE else page,
            "limit": PAGE_SIZE,
            "total": len(items),
        }
    except Exception as e:
        await _log("error", "[category] 失败: %s" % e)
        return {"list": [], "page": page, "pagecount": page, "limit": PAGE_SIZE, "total": 0}


async def search(params, context):
    p = params or {}
    keyword = str(p.get("keyword") or p.get("wd") or p.get("key") or "").strip()
    page = _page(p.get("page") or p.get("pg") or 1)
    if not keyword:
        return {"list": [], "page": page, "pagecount": 0, "limit": PAGE_SIZE, "total": 0}
    url = (
        HOST
        + "/video/refresh-video?page_num=%s&sorttype=desc&page_size=%s&tvNum=7&sort=new&keyword=%s"
        % (page, PAGE_SIZE, quote(keyword))
    )
    try:
        await _log("info", "[search] keyword=%s page=%s" % (keyword, page))
        status, body = await _get(url)
        items, seen = [], set()
        if status < 400:
            for chunk in body.split('class="SSbox"')[1:]:
                m = re.search(r'href="[^"]*video_id=(\d+)"', chunk)
                if not m or m.group(1) in seen:
                    continue
                pic_m = re.search(r'originalSrc="([^"]+)"', chunk, re.I)
                rem_m = re.search(r'class="SSjgTitle"[^>]*>([^<]*)<', chunk)
                name = ""
                for span in re.findall(r"<span[^>]*>([^<]+)</span>", chunk):
                    name += _clean(span)
                seen.add(m.group(1))
                items.append({
                    "vod_id": m.group(1),
                    "vod_name": name or ("视频 " + m.group(1)),
                    "vod_pic": pic_m.group(1) if pic_m else "",
                    "vod_remarks": _clean(rem_m.group(1)) if rem_m else "",
                })
        return {
            "list": items,
            "page": page,
            "pagecount": page + 1 if len(items) >= PAGE_SIZE else page,
            "limit": PAGE_SIZE,
            "total": len(items),
        }
    except Exception as e:
        await _log("error", "[search] 失败: %s" % e)
        return {"list": [], "page": page, "pagecount": page, "limit": PAGE_SIZE, "total": 0}


def _parse_episodes(html_text, vid):
    episodes, seen = [], set()
    # 电视剧：li[data-chapter-id] > div.select-link；电影：span.title-link / li 文本
    for chapter_id, name in re.findall(
        r'data-chapter-id="(\d+)"[\s\S]{0,500}?class="(?:select-link|title-link)"[^>]*>([^<]+)<',
        html_text,
    ):
        name = _clean(name)
        if chapter_id in seen or not name:
            continue
        seen.add(chapter_id)
        episodes.append({"name": name, "playId": "%s-%s" % (vid, chapter_id)})
    if not episodes:
        for chapter_id in re.findall(r'data-chapter-id="(\d+)"', html_text):
            if chapter_id in seen:
                continue
            seen.add(chapter_id)
            episodes.append({
                "name": "第%s集" % (len(episodes) + 1),
                "playId": "%s-%s" % (vid, chapter_id),
            })
    return episodes


async def detail(params, context):
    p = params or {}
    vid = str(p.get("videoId") or p.get("id") or p.get("vod_id") or "").strip()
    m = re.search(r"(\d+)", vid)
    if not m:
        return {"list": []}
    vid = m.group(1)
    try:
        await _log("info", "[detail] videoId=%s" % vid)
        status, body = await _get(HOST + "/video/detail?video_id=" + vid)
        if status >= 400 or not body:
            return {"list": []}
        title = ""
        tm = re.search(r"<title>([^<]*)</title>", body)
        if tm:
            title = _clean(tm.group(1)).split(" - 爱瓜TV")[0].strip()
        pic_m = re.search(r'originalSrc="([^"]+)"', body, re.I)
        desc_m = re.search(r'name="description" content="([^"]*)"', body)
        episodes = _parse_episodes(body, vid)
        sources = [
            {"name": name, "episodes": episodes} for name in SOURCE_KEYS
        ] if episodes else []
        return {
            "list": [{
                "vod_id": vid,
                "vod_name": title or ("视频 " + vid),
                "vod_pic": pic_m.group(1) if pic_m else "",
                "vod_remarks": "",
                "vod_content": _clean(desc_m.group(1)) if desc_m else "",
                "vod_play_sources": sources,
            }]
        }
    except Exception as e:
        await _log("error", "[detail] 失败: %s" % e)
        return {"list": []}


async def play(params, context):
    p = params or {}
    flag = str(p.get("flag") or p.get("source") or "分享者在线1")
    pid = str(p.get("playId") or p.get("id") or p.get("url") or "").strip()
    if pid.startswith("http"):
        return {"urls": [{"name": "播放", "url": pid}], "flag": flag, "header": HEADERS, "parse": 0}
    parts = pid.split("-")
    if len(parts) < 2 or not parts[0].isdigit() or not parts[1].isdigit():
        return {"urls": [], "flag": flag, "header": HEADERS, "parse": 0}
    video_id, chapter_id = parts[0], parts[1]
    url = (
        HOST
        + "/video/play-url?videoId=%s&sourceId=0&citycode=HKG&chapterId=%s"
        % (video_id, chapter_id)
    )
    try:
        await _log("info", "[play] playId=%s flag=%s" % (pid, flag))
        status, body = await _get(url)
        data = json.loads(body) if status < 400 and body.strip().startswith("{") else {}
        resource = (((data.get("data") or {}).get("urlinfo") or {}).get("resource_url")) or {}
        if not isinstance(resource, dict):
            resource = {}
        # 选中的线路排第一，其余作备选
        order = [flag] + [n for n in SOURCE_KEYS if n != flag]
        urls = []
        for name in order:
            u = str(resource.get(SOURCE_KEYS.get(name, "")) or "")
            if u.startswith("http"):
                urls.append({"name": name, "url": u})
        return {"urls": urls, "flag": flag, "header": HEADERS, "parse": 0}
    except Exception as e:
        await _log("error", "[play] 失败: %s" % e)
        return {"urls": [], "flag": flag, "header": HEADERS, "parse": 0}


if __name__ == "__main__":
    run({"home": home, "category": category, "detail": detail, "search": search, "play": play})
