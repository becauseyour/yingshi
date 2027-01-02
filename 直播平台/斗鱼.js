// @name 斗鱼直播
// @version 2.0.1
// @downloadURL https://raw.githubusercontent.com/becauseyour/yingshi/main/%E7%9B%B4%E6%92%AD%E5%B9%B3%E5%8F%B0/斗鱼.js
// @description 斗鱼直播 OmniBox 源（JS 版）：实时在线列表；执行官方签名 JS 取流直链

/**
 * 斗鱼直播 — OmniBox JS v2.0.1
 * 说明: 取流签名需执行斗鱼混淆 JS（ub98484234），Python 版无法执行，故改 JS 版。
 * 列表: /gapi/rkc/directory/mixList/{tid}/{page}（每页 120，客户端 60/页切片）
 * 取流: /swf_api/homeH5Enc 取签名函数 -> /lapi/live/getH5Play/{rid}
 */

const https = require("https");
const crypto = require("crypto");
const OmniBox = require("omnibox_sdk");
const runner = require("spider_runner");

const HOST = "https://www.douyu.com";
const UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36";

const CLASSES = [
  { type_id: "0_0", type_name: "全部热门" },
  { type_id: "2_1", type_name: "英雄联盟" },
  { type_id: "2_270", type_name: "王者荣耀" },
  { type_id: "2_181", type_name: "绝地求生" },
  { type_id: "2_174", type_name: "主机游戏" },
  { type_id: "2_201", type_name: "颜值" },
  { type_id: "2_33", type_name: "户外" },
  { type_id: "2_124", type_name: "音乐" },
  { type_id: "2_2", type_name: "游戏" },
  { type_id: "2_1008", type_name: "一起看" },
];

let cookies = {};

function captureCookies(headers) {
  const sc = headers && headers["set-cookie"];
  if (!sc) return;
  for (const item of Array.isArray(sc) ? sc : [sc]) {
    const m = String(item).match(/^\s*([^=;\s]+)=([^;]*)/);
    if (m && m[2]) cookies[m[1]] = m[2];
  }
}

function request(url, opts = {}) {
  return new Promise((resolve, reject) => {
    const u = new URL(url);
    const headers = Object.assign({
      "User-Agent": UA,
      "Accept": "application/json, text/plain, */*",
      "Accept-Language": "zh-CN,zh;q=0.9",
      "Accept-Encoding": "identity",
      "Referer": opts.referer || HOST + "/",
    }, opts.headers || {});
    const cookieStr = Object.entries(cookies).map(([k, v]) => `${k}=${v}`).join("; ");
    if (cookieStr && !headers.Cookie) headers.Cookie = cookieStr;
    const req = https.request({
      hostname: u.hostname,
      path: u.pathname + u.search,
      method: opts.method || "GET",
      headers,
      timeout: opts.timeout || 12000,
    }, (res) => {
      captureCookies(res.headers);
      const chunks = [];
      res.on("data", (c) => chunks.push(c));
      res.on("end", () => resolve({
        status: res.statusCode,
        body: Buffer.concat(chunks).toString("utf-8"),
        headers: res.headers,
      }));
    });
    req.on("timeout", () => { req.destroy(new Error("timeout")); });
    req.on("error", reject);
    if (opts.body) req.write(opts.body);
    req.end();
  });
}

async function getJson(url, referer) {
  const res = await request(url, { referer });
  if (!res.body || res.body[0] === "<") return {};
  try { return JSON.parse(res.body); } catch (e) { return {}; }
}

function fmtOnline(n) {
  n = Number(n) || 0;
  return n >= 10000 ? (n / 10000).toFixed(1) + "万" : String(n);
}

function roomItem(it) {
  const rid = String(it.rid || it.room_id || "").trim();
  if (!rid) return null;
  const title = String(it.rn || it.room_name || it.nn || rid).trim();
  let pic = String(it.rs16 || it.room_src || it.av || "");
  if (pic && !pic.startsWith("http")) pic = pic.startsWith("//") ? "https:" + pic : "https://rpic.douyucdn.cn/" + pic.replace(/^\//, "");
  const game = it.c2name || it.game_name || "";
  const online = fmtOnline(it.ol || it.online || 0);
  return {
    vod_id: rid,
    vod_name: title,
    vod_pic: pic,
    vod_remarks: game ? `${game} · ${online}` : online,
  };
}

async function roomInfo(rid) {
  let room = {};
  try {
    const data = await getJson(`${HOST}/betard/${rid}`, `${HOST}/${rid}`);
    if (data && typeof data.room === "object") room = data.room;
  } catch (e) {}
  if (!room.room_name && !room.show_status) {
    try {
      const data2 = await getJson(`https://open.douyucdn.cn/api/RoomApi/room/${rid}`);
      const d = (data2 && data2.data) || {};
      if (d.room_id) {
        room = {
          room_id: d.room_id, room_name: d.room_name, nickname: d.owner_name,
          room_src: d.room_thumb, online: d.online || d.hn,
          cate_name: d.cate_name, show_status: d.room_status || d.show_status,
        };
      }
    } catch (e) {}
  }
  return room;
}

function isLive(room) {
  if (!room || typeof room !== "object") return false;
  const st = String(room.show_status || room.room_status || room.status || "");
  if (st === "1" || st === "2") return true;
  return Number(room.online || room.hn || 0) > 0;
}

async function playStream(rid, rate = 0) {
  // 1) 取签名 JS 并执行
  const encData = await getJson(`${HOST}/swf_api/homeH5Enc?rids=${rid}`, `${HOST}/${rid}`);
  const enc = encData && encData.data && encData.data["room" + rid];
  if (!enc) return "";
  const did = crypto.randomUUID().replace(/-/g, "");
  const tt = Math.floor(Date.now() / 1000);
  const CryptoJS = {
    MD5: (s) => crypto.createHash("md5").update(String(s)).digest("hex"),
  };
  let signParams = "";
  try {
    const fn = new Function("CryptoJS", enc + "\nreturn ub98484234;");
    const ub98484234 = fn(CryptoJS);
    signParams = ub98484234(String(rid), did, tt);
  } catch (e) {
    await OmniBox.log("warn", "[斗鱼][play] 签名执行失败: " + e.message);
    return "";
  }
  if (!signParams || !signParams.includes("sign=")) return "";
  const body = signParams + `&cdn=&rate=${rate}&ver=Douyu_223061205&iar=1&ive=0&hevc=0&fa=0`;
  const res = await request(`${HOST}/lapi/live/getH5Play/${rid}`, {
    method: "POST",
    body,
    referer: `${HOST}/${rid}`,
    headers: { "Content-Type": "application/x-www-form-urlencoded" },
  });
  let data = {};
  try { data = JSON.parse(res.body); } catch (e) { return ""; }
  if (!data || Number(data.error) !== 0) {
    await OmniBox.log("warn", "[斗鱼][play] getH5Play error=" + (data && data.error) + " msg=" + (data && data.msg));
    return "";
  }
  const d = data.data || {};
  const rtmp = String(d.rtmp_url || "").replace(/\/$/, "");
  const live = String(d.rtmp_live || "");
  if (rtmp && live) return rtmp + "/" + live;
  for (const k of ["hls_url", "mixed_url", "url"]) {
    if (typeof d[k] === "string" && d[k].startsWith("http")) return d[k];
  }
  return "";
}

function ridOf(params) {
  const p = params || {};
  for (const k of ["videoId", "vodId", "vod_id", "playId", "id", "ids", "url"]) {
    const v = String(p[k] || "").trim();
    if (v) return v.split("|")[0].trim();
  }
  return "";
}

async function home(params, context) {
  try {
    const data = await getJson(HOST + "/gapi/rkc/directory/mixList/0_0/1");
    const rl = ((data.data || {}).rl) || [];
    const cards = [];
    for (const it of rl.slice(0, 60)) {
      if (Number(it.ol) <= 0) continue;
      const c = roomItem(it);
      if (c) cards.push(c);
    }
    await OmniBox.log("info", "[斗鱼][home] list=" + cards.length);
    return { class: CLASSES, list: cards.slice(0, 48), filters: {} };
  } catch (e) {
    await OmniBox.log("error", "[斗鱼][home] " + e.message);
    return { class: CLASSES, list: [], filters: {} };
  }
}

async function category(params, context) {
  const p = params || {};
  const tid = String(p.categoryId || p.type_id || p.tid || "0_0");
  const page = Math.max(1, parseInt(p.page || p.pg || 1, 10) || 1);
  try {
    const apiPage = Math.ceil(page / 2);
    const data = await getJson(`${HOST}/gapi/rkc/directory/mixList/${tid}/${apiPage}`);
    const d = data.data || {};
    const cards = [];
    for (const it of d.rl || []) {
      if (Number(it.ol) <= 0) continue;
      const c = roomItem(it);
      if (c) cards.push(c);
    }
    const pgcnt = parseInt(d.pgcnt || apiPage, 10) || apiPage;
    const half = page % 2 === 1 ? 0 : 60;
    const pageCards = cards.slice(half, half + 60);
    await OmniBox.log("info", `[斗鱼][category] tid=${tid} page=${page} list=${pageCards.length}`);
    return {
      list: pageCards,
      page,
      pagecount: Math.max(pgcnt * 2, page),
      limit: 60,
      total: pgcnt * 120,
    };
  } catch (e) {
    await OmniBox.log("error", "[斗鱼][category] " + e.message);
    return { list: [], page, pagecount: page, total: 0, limit: 60 };
  }
}

async function search(params, context) {
  const p = params || {};
  const keyword = String(p.keyword || p.wd || p.key || "").trim();
  const page = Math.max(1, parseInt(p.page || p.pg || 1, 10) || 1);
  if (!keyword) return { list: [], page, pagecount: page, total: 0, limit: 20 };
  try {
    // searchLiveInRoom 已下线(404)，改 searchShow（2027-01-02 实测 relateShow）
    const url = `${HOST}/japi/search/api/searchShow?kw=${encodeURIComponent(keyword)}&page=${page}&pageSize=20`;
    let data = await getJson(url);
    if (Number(data.error) === 9) {
      // 搜索限频：等 1.5s 重试一次
      await OmniBox.log("warn", "[斗鱼][search] 限频重试 kw=" + keyword);
      await new Promise((r) => setTimeout(r, 1500));
      data = await getJson(url);
    }
    if (Number(data.error) !== 0) {
      await OmniBox.log("warn", `[斗鱼][search] error=${data.error} msg=${data.msg || ""}`);
    }
    let relate = ((data.data || {}).relateShow) || ((data.data || {}).relateRoom) || ((data.data || {}).list) || [];
    const cards = [];
    for (const it of relate) {
      const room = it.roomInfo || it;
      if (room.isLive !== undefined && Number(room.isLive) !== 1) continue;
      const hot = String(room.hot || "");
      const online = hot.includes("万") ? Math.round(parseFloat(hot) * 10000) : (room.online || room.ol || 0);
      const c = roomItem({
        rid: room.rid || room.room_id,
        rn: room.roomName || room.room_name || room.rn,
        nn: room.nickName || room.nickname || room.nn,
        ol: online,
        av: room.roomSrc || room.avatar || room.room_src,
        c2name: room.cateName || room.c2name,
      });
      if (c) cards.push(c);
    }
    if (!cards.length && /^\d+$/.test(keyword)) {
      cards.push({ vod_id: keyword, vod_name: "斗鱼直播间 " + keyword, vod_pic: "", vod_remarks: "直达" });
    }
    return {
      list: cards,
      page,
      pagecount: page + (cards.length >= 15 ? 1 : 0),
      limit: 20,
      total: cards.length,
    };
  } catch (e) {
    await OmniBox.log("error", "[斗鱼][search] " + e.message);
    return { list: [], page, pagecount: page, total: 0, limit: 20 };
  }
}

async function detail(params, context) {
  const rid = ridOf(params);
  if (!rid) return { list: [] };
  try {
    const room = await roomInfo(rid);
    const title = room.room_name || room.rn || ("斗鱼直播间 " + rid);
    let pic = String(room.room_src || room.room_pic || "");
    if (pic.startsWith("//")) pic = "https:" + pic;
    const online = fmtOnline(room.online || room.hn || 0);
    const owner = room.nickname || room.owner_name || room.nn || "";
    const game = room.cate_name || room.game_name || "";
    let live = isLive(room);
    if (!Object.keys(room).length) live = true;
    const episodes = live ? [{ name: "直播中", playId: rid }] : [];
    await OmniBox.log("info", `[斗鱼][detail] rid=${rid} live=${live}`);
    return {
      list: [{
        vod_id: rid,
        vod_name: title,
        vod_pic: pic,
        vod_remarks: [game, online].filter(Boolean).join(" · "),
        vod_actor: owner,
        vod_content: `主播: ${owner}\n分区: ${game}\n人气: ${online}`,
        vod_play_sources: episodes.length ? [{ name: "斗鱼直播", episodes }] : [],
      }],
    };
  } catch (e) {
    await OmniBox.log("error", "[斗鱼][detail] " + e.message);
    return {
      list: [{
        vod_id: rid,
        vod_name: "斗鱼直播间 " + rid,
        vod_pic: "",
        vod_play_sources: [{ name: "斗鱼直播", episodes: [{ name: "直播", playId: rid }] }],
      }],
    };
  }
}

async function play(params, context) {
  const rid = ridOf(params);
  const flag = String((params || {}).flag || (params || {}).source || "斗鱼直播");
  const headers = { "User-Agent": UA, "Referer": HOST + "/" + rid };
  if (!rid) return { urls: [], flag, parse: 0, header: headers };
  try {
    const urls = [];
    const seen = new Set();
    for (const [name, rate] of [["蓝光", 0], ["超清", 3]]) {
      try {
        const u = await playStream(rid, rate);
        if (u && !seen.has(u)) { seen.add(u); urls.push({ name, url: u }); }
      } catch (e) {}
      if (urls.length) break;
    }
    if (urls.length) {
      await OmniBox.log("info", "[斗鱼][play] got stream rid=" + rid);
      return { urls, flag, parse: 0, header: headers };
    }
    await OmniBox.log("warn", "[斗鱼][play] no direct stream, fallback mobile rid=" + rid);
    return {
      urls: [
        { name: "移动网页", url: "https://m.douyu.com/" + rid },
        { name: "电脑网页", url: HOST + "/" + rid },
      ],
      flag,
      parse: 1,
      header: headers,
    };
  } catch (e) {
    await OmniBox.log("error", "[斗鱼][play] " + e.message);
    return {
      urls: [{ name: "移动网页", url: "https://m.douyu.com/" + rid }],
      flag,
      parse: 1,
      header: headers,
    };
  }
}

module.exports = { home, category, detail, search, play };
runner.run(module.exports);
