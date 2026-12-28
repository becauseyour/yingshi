// @name 熊猫直播
// @version 4.5.0
// @downloadURL https://raw.githubusercontent.com/becauseyour/yingshi/main/%E7%9B%B4%E6%92%AD%E5%B9%B3%E5%8F%B0/熊猫直播.js
// @description PandaLive 直播源（OmniBox JS 版）：只用官方接口 api.pandalive.co.kr，列表 /v1/live，播放 /v1/live/play

/**
 * 熊猫直播 (PandaLive) — OmniBox JS v4.5.0
 * Python 版在部分 OmniBox 环境下 OmniBox.request 不通，改 JS 版用 https 直连（同斗鱼.js）。
 * 列表: POST https://api.pandalive.co.kr/v1/live
 * 播放: POST https://api.pandalive.co.kr/v1/live/play  action=watch&userId=
 * 会话: GET /v1/member/app_token 拿 Cookie
 * 注意: IVS 直链只认 Origin 头，带 Referer 返回 403
 */

const https = require("https");
const crypto = require("crypto");
const OmniBox = require("omnibox_sdk");
const runner = require("spider_runner");

const BASE = "https://www.pandalive.co.kr";
const API = "https://api.pandalive.co.kr";
const UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/135.0.0.0 Safari/537.36";

// 参考熊猫聚合：官方 IVS 直链常 403，代理拼接 m3u8 更稳
const PROXIES = [
  "https://hubu.515355.xyz/proxy/?",
  "https://pol.515355.xyz/proxy/",
  "https://f00.515355.xyz/proxy/",
  "https://ce2.515355.xyz/proxy/?",
];
function proxyUrl(proxy, stream) {
  if (!stream) return "";
  if (stream.includes("515355.xyz/proxy")) return stream;
  return proxy + encodeURI(stream);
}

const CLASSES = [
  { type_name: "人气", type_id: "live" },
  { type_name: "热门", type_id: "live_hot" },
  { type_name: "新秀", type_id: "live_newbj" },
  { type_name: "最新", type_id: "live_new" },
];

let cookies = {};
// 登录 Cookie 从环境变量 PANDA_COOKIE 读取，切勿写死在脚本里（仓库公开会泄露账号）
try {
  const envCookie = (typeof process !== "undefined" && process.env && process.env.PANDA_COOKIE) || "";
  for (const part of String(envCookie).split(";")) {
    const i = part.indexOf("=");
    if (i > 0) cookies[part.slice(0, i).trim()] = part.slice(i + 1).trim();
  }
} catch (e) {}
let sessionReady = false;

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
      "Origin": BASE,
      "Referer": opts.referer || BASE + "/",
      "x-device-info": '{"t":"webPc","v":"1.0","ui":0}',
    }, opts.headers || {});
    if (cookies.sessKey) {
      // 环境变量提供的登录 Cookie
      headers.Cookie = Object.entries(cookies).map(([k, v]) => `${k}=${v}`).join("; ");
    } else {
      // 每次请求随机游客 Cookie（实测服务端接受随机 sessKey）
      headers.Cookie = [
        "sessKey=" + crypto.randomUUID(),
        "partner=pandatv",
        "userLoginYN=N",
        "appInstallPopUpYN=Y",
        "canary_id=" + crypto.randomBytes(16).toString("hex"),
        "pl_locale=ko",
        "tk_id=" + crypto.randomUUID(),
      ].join("; ");
    }
    const req = https.request({
      hostname: u.hostname,
      path: u.pathname + u.search,
      method: opts.method || "GET",
      headers,
      timeout: opts.timeout || 6000,
    }, (res) => {
      captureCookies(res.headers);
      const chunks = [];
      res.on("data", (c) => chunks.push(c));
      res.on("end", () => resolve({
        status: res.statusCode,
        body: Buffer.concat(chunks).toString("utf-8"),
      }));
    });
    req.on("timeout", () => req.destroy(new Error("timeout")));
    req.on("error", reject);
    if (opts.body) req.write(opts.body);
    req.end();
  });
}

async function ensureSession(force) {
  if (sessionReady && !force) return;
  if (force && !cookies.sessKey) cookies = {};
  try { await request(API + "/v1/member/app_token", { timeout: 4000 }); } catch (e) {}
  sessionReady = true;
}

async function post(path, form, referer, attempts = 2) {
  for (let attempt = 0; attempt < attempts; attempt++) {
    await ensureSession(attempt === 1);
    try {
      const res = await request(API + path, {
        method: "POST",
        body: form,
        referer,
        headers: { "Content-Type": "application/x-www-form-urlencoded; charset=UTF-8" },
      });
      const j = JSON.parse(res.body || "{}");
      if (j && Object.keys(j).length) return j;
      await OmniBox.log("warn", `[panda] ${path} status=${res.status} 空响应`);
    } catch (e) {
      await OmniBox.log("warn", `[panda] ${path} 失败: ${e.message}`);
    }
  }
  return {};
}

async function getJson(url) {
  await ensureSession(false);
  const res = await request(url, { method: "GET" });
  const j = JSON.parse(res.body || "{}");
  await OmniBox.log("info", `[panda] GET ${url.split("/")[2]} status=${res.status} list=${(j.list || []).length}`);
  return j;
}

function guestWatchable(it) {
  // 游客能看：非成人房、无密码、在播。成人房需韩国实名，游客一律过滤。
  return it && !it.isAdult && !it.isPw && it.isLive !== false;
}

async function listPage(page, limit, orderBy = "user", onlyNew = "N") {
  const offset = Math.max(0, (page - 1) * limit);
  const form = `orderBy=${encodeURIComponent(orderBy)}&onlyNewBj=${onlyNew}&limit=${limit}&offset=${offset}`;
  // 记住上次能通的接口，下次直接用它，避免每次都从慢/不通的接口试起导致首页超时
  let preferred = "";
  try { preferred = (await OmniBox.getCache("panda_endpoint")) || ""; } catch (e) {}
  const order = ["api", "index", "cache"].sort((a, b) => (a === preferred ? -1 : b === preferred ? 1 : 0));
  for (const ep of order) {
    try {
      if (ep === "cache") {
        const pages = await Promise.all([0, 100, 200, 300, 400].map((off) =>
          getJson(`https://cache-api.pandalive.co.kr/v1/live/index?orderBy=${encodeURIComponent(orderBy)}&onlyNewBj=${onlyNew}&limit=100&offset=${off}&viewerType=GUEST`)
            .catch(() => ({ list: [] }))
        ));
        const all = pages.flatMap((cj) => (Array.isArray(cj.list) ? cj.list : [])).filter(guestWatchable);
        if (all.length) {
          try { await OmniBox.setCache("panda_endpoint", "cache", 86400); } catch (e) {}
          return { list: all.slice(offset, offset + limit), total: all.length };
        }
      } else {
        const j = await post(ep === "api" ? "/v1/live" : "/v1/live/index", form, undefined, 1);
        if (Array.isArray(j.list) && j.list.length) {
          try { await OmniBox.setCache("panda_endpoint", ep, 86400); } catch (e) {}
          return { list: j.list.filter(guestWatchable), total: Number((j.page || {}).total || 0) };
        }
      }
    } catch (e) {
      await OmniBox.log("warn", `[panda] 接口 ${ep} 失败: ${e.message}`);
    }
  }
  return { list: [], total: 0 };
}

function isOnline(it) {
  if (!it || typeof it !== "object" || it.isPw) return false;
  const live = it.isLive;
  if (live === false || live === 0 || live === "0" || live === "N" || live === "false") return false;
  return Boolean(String(it.userId || "").trim());
}

function cards(items) {
  const seen = new Set();
  const out = [];
  for (const it of items) {
    if (!isOnline(it)) continue;
    const uid = String(it.userId).trim();
    if (seen.has(uid)) continue;
    seen.add(uid);
    out.push({
      vod_id: uid + "|" + String(it.code || uid),
      vod_name: String(it.title || it.userNick || uid).trim(),
      vod_pic: String(it.thumbUrl || it.ivsThumbnail || it.userImg || ""),
      vod_remarks: "观众" + (it.user || 0),
    });
  }
  return out;
}

function tidToSort(tid) {
  const t = String(tid || "").toLowerCase();
  if (t === "live_newbj" || t === "newbj") return ["user", "Y"];
  if (t === "live_hot" || t === "hot") return ["hot", "N"];
  if (t === "live_new" || t === "new") return ["new", "N"];
  return ["user", "N"];
}

async function home(params, context) {
  try {
    const { list } = await listPage(1, 100);
    const videos = cards(list).slice(0, 48);
    await OmniBox.log("info", "[panda][home] list=" + videos.length);
    return { class: CLASSES, list: videos, filters: {} };
  } catch (e) {
    await OmniBox.log("error", "[panda][home] " + e.message);
    return { class: CLASSES, list: [], filters: {} };
  }
}

async function category(params, context) {
  const p = params || {};
  const tid = String(p.categoryId || p.tid || p.type_id || "live");
  const page = Math.max(1, parseInt(p.page || p.pg || 1, 10) || 1);
  try {
    const [orderBy, onlyNew] = tidToSort(tid);
    const pageSize = 60;
    const need = page * pageSize;
    let items = [];
    let total = 0;
    for (let apiPage = 1; apiPage <= 6 && items.length < need; apiPage++) {
      const r = await listPage(apiPage, 100, orderBy, onlyNew);
      if (!r.list.length) break;
      total = r.total || total;
      items = items.concat(r.list);
      if (r.list.length < 100) break;
    }
    const all = cards(items);
    if (!total) total = all.length;
    const pagecount = Math.max(1, Math.ceil(total / pageSize));
    const cur = Math.min(page, pagecount);
    const videos = all.slice((cur - 1) * pageSize, cur * pageSize);
    await OmniBox.log("info", `[panda][category] ${tid} page=${cur} list=${videos.length} total=${total}`);
    return { list: videos, page: cur, pagecount, limit: pageSize, total };
  } catch (e) {
    await OmniBox.log("error", "[panda][category] " + e.message);
    return { list: [], page, pagecount: page, total: 0, limit: 60 };
  }
}

async function detail(params, context) {
  const p = params || {};
  const vid = String(p.videoId || p.id || p.vod_id || "").trim();
  if (!vid) return { list: [] };
  const parts = vid.split("|");
  const uid = (parts[0] || "").trim();
  const code = (parts[1] || "").trim();
  // 原版逻辑：detail 先预检播放接口，在播才给播放集
  const form = `action=watch&userId=${encodeURIComponent(uid)}&password=&shareLinkType=`;
  const j = await post("/v1/live/play", form, `${BASE}/play/${encodeURIComponent(uid)}`);
  const media = j.media || {};
  const online = !media.isAdult && !media.isPw && (media.isLive === true || Boolean((j.PlayList || {}).hls));
  return {
    list: [{
      vod_id: vid,
      vod_name: String(media.title || media.userNick || uid),
      vod_pic: String(media.thumbUrl || media.ivsThumbnail || ""),
      vod_remarks: online ? "直播中" : (media.isPw ? "密码房" : "未开播"),
      vod_actor: String(media.userNick || uid),
      vod_content: "userId: " + uid,
      vod_play_sources: [{
        name: "PandaLive",
        episodes: [
          { name: "官网网页", playId: "web|" + uid + "|" + (code || uid) },
          ...PROXIES.map((_, i) => ({ name: "代理" + (i + 1), playId: "p" + i + "|" + uid + "|" + (code || uid) })),
          { name: "直链", playId: "direct|" + uid + "|" + (code || uid) },
        ],
      }],
    }],
  };
}

async function search(params, context) {
  const p = params || {};
  const key = String(p.keyword || p.wd || p.key || "").trim();
  if (!key) return { list: [], page: 1, pagecount: 1, total: 0, limit: 60 };
  try {
    let items = [];
    for (let apiPage = 1; apiPage <= 3; apiPage++) {
      const r = await listPage(apiPage, 100);
      if (!r.list.length) break;
      items = items.concat(r.list);
    }
    const keyL = key.toLowerCase();
    let result = cards(items).filter(
      (v) => v.vod_name.toLowerCase().includes(keyL) || v.vod_id.toLowerCase().includes(keyL)
    );
    if (!result.length && /^[\w.-]+$/.test(key)) {
      result = [{ vod_id: key, vod_name: key, vod_pic: "", vod_remarks: "直播间" }];
    }
    return { list: result, page: 1, pagecount: 1, limit: 60, total: result.length };
  } catch (e) {
    await OmniBox.log("error", "[panda][search] " + e.message);
    return { list: [], page: 1, pagecount: 1, total: 0, limit: 60 };
  }
}

async function play(params, context) {
  const p = params || {};
  const rawId = String(p.playId || p.id || p.url || "").trim();
  const flag = String(p.flag || p.source || "PandaLive");
  const parts = rawId.split("|");
  let kind = "auto";
  let uid = parts[0];
  if (parts.length >= 2 && (parts[0] === "direct" || parts[0] === "web" || /^p\d+$/.test(parts[0]))) {
    kind = parts[0];
    uid = parts[1];
  }
  // 原版播放头：Referer + Origin
  const headers = { "User-Agent": UA, "Referer": BASE + "/", "Origin": BASE };
  if (kind === "web") {
    return { urls: [{ name: "官网网页", url: `${BASE}/play/${encodeURIComponent(uid)}` }], flag, header: headers, parse: 1 };
  }
  if (!uid) return { urls: [], flag, header: headers, parse: 0 };
  try {
    const form = `action=watch&userId=${encodeURIComponent(uid)}&password=&shareLinkType=`;
    const j = await post("/v1/live/play", form, `${BASE}/play/${encodeURIComponent(uid)}`);
    const urls = [];
    const playlist = j.PlayList || {};
    for (const key of ["hls", "hls2", "hls3"]) {
      const arr = playlist[key];
      if (Array.isArray(arr)) {
        for (const item of arr) {
          const u = item && typeof item === "object" ? item.url : item;
          if (typeof u === "string" && u.startsWith("http") && !urls.includes(u)) urls.push(u.trim());
        }
      } else if (typeof arr === "string" && arr.startsWith("http") && !urls.includes(arr)) {
        urls.push(arr.trim());
      }
    }
    if (urls.length) {
      await OmniBox.log("info", `[panda][play] ${uid} 直链 ${urls.length} 条`);
      const stream = urls[0];
      const out = [];
      if (kind === "direct") {
        out.push({ name: "直链", url: stream });
        PROXIES.forEach((pxy, i) => out.push({ name: "代理" + (i + 1), url: proxyUrl(pxy, stream) }));
      } else {
        let ordered = PROXIES.map((_, i) => i);
        const idx = kind.startsWith("p") ? parseInt(kind.slice(1), 10) : -1;
        if (idx >= 0 && idx < PROXIES.length) ordered = [idx, ...ordered.filter((i) => i !== idx)];
        ordered.forEach((i) => out.push({ name: "代理" + (i + 1), url: proxyUrl(PROXIES[i], stream) }));
        out.push({ name: "直链", url: stream });
      }
      return { urls: out, flag, header: headers, parse: 0, extra: { live: true } };
    }
    const err = j.message || (j.errorData || {}).code || "无直链";
    await OmniBox.log("warn", `[panda][play] ${uid} 失败: ${String(err).slice(0, 120)}`);
  } catch (e) {
    await OmniBox.log("error", "[panda][play] " + e.message);
  }
  return {
    urls: [{ name: "直播", url: `${BASE}/play/${encodeURIComponent(uid)}` }],
    flag,
    header: headers,
    parse: 1,
  };
}

module.exports = { home, category, detail, search, play };
runner.run(module.exports);
