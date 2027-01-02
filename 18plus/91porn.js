// @name 91porn
// @version 2.1.2
// @description 91porn OmniBox 源（JS 版）：https 直连 / 域名池竞速 / strencode2 解码 / 未成年人标题过滤 / 新视频登录墙识别（游客仅 30 天前视频出直链；服务端环境变量 COOKIE_91PORN 填登录 Cookie 可看新视频）
// @downloadURL https://raw.githubusercontent.com/becauseyour/yingshi/main/18plus/91porn.js

/**
 * 91porn — OmniBox JS v2.1.2
 * Python 版在用户 OmniBox 服务端列表一直为空（VM 通），改 Node https 直连，
 * 不依赖 OmniBox.request 抓站。功能与 py v1.0.6 对齐：
 * 域名池并行竞速、好标记优先判定、home 多路径兜底、登录墙标记、标题过滤。
 * 可选登录：服务端环境变量 COOKIE_91PORN 填 Cookie 字符串，不填=游客行为原样；
 * Cookie 只存使用者本地配置，绝不写死进仓库，日志只记 cookie=on/off。
 */

const https = require("https");
const http = require("http");
const zlib = require("zlib");
const OmniBox = require("omnibox_sdk");
const runner = require("spider_runner");

const TITLE_BLOCKLIST = ["萝莉", "幼女", "幼齒", "幼齿", "小学生", "初中生", "中学生", "儿童", "孩童", "正太"];
const AD_TITLE_KEYWORDS = ["广告", "sponsor", "推广", "赞助"];

const HOSTS = [
  "https://716.sol148.com/",
  "https://sp2026.com/",
  "https://a.26702.app/",
  "https://a.91kp.net/",
  "https://91porn.com/",
  "https://9p234.com/",
  "https://btc620.com/",
  "https://91porn.fun/",
  "https://0708.fs708.com/",
];

const UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36";

const CLASS_MAP = {
  watch: "最新",
  ori: "91原创",
  hot: "当前最热",
  top: "本月最热",
  long: "10分钟以上",
  longer: "20分钟以上",
  tf: "本月收藏",
  rf: "最近加精",
  hd: "高清",
  top_m: "每月最热",
  md: "本月讨论",
  mf: "收藏最多",
};

const state = { host: HOSTS[0], checked: false };
const cookies = {};
const userCookies = {}; // extend 填的登录 Cookie，优先级最高
let cookieLogged = false;

function parseCookieString(str) {
  const out = {};
  let text = String(str || "").trim();
  text = text.replace(/^cookie\s*:\s*/i, "").replace(/^["']|["']$/g, "");
  for (const part of text.split(";")) {
    const m = part.match(/^\s*([A-Za-z0-9_\-\.]+)\s*=\s*(.*?)\s*$/);
    if (m && m[2] && !/[\r\n]/.test(m[2])) out[m[1]] = m[2];
  }
  return out;
}

function extractCookieValue(value, depth = 0) {
  if (value == null || depth > 4) return "";
  if (typeof value === "object") {
    for (const key of ["cookie", "Cookie", "91porn_cookie", "91PORN_COOKIE", "extend", "ext", "token", "config", "source"]) {
      if (value[key] != null) {
        const found = extractCookieValue(value[key], depth + 1);
        if (found) return found;
      }
    }
    return "";
  }
  const text = String(value).trim();
  if (!text) return "";
  if (text.startsWith("{")) {
    try { return extractCookieValue(JSON.parse(text), depth + 1); } catch (e) { return ""; }
  }
  // TVBox ext 常见 base64(JSON)；解出来是 JSON 才采信，避免误吞普通 Cookie
  if (/^[A-Za-z0-9+/=_\-]+$/.test(text) && text.length >= 8 && !text.includes("=") === false) {
    try {
      const decoded = Buffer.from(text, "base64").toString("utf-8").trim();
      if (decoded.startsWith("{")) return extractCookieValue(JSON.parse(decoded), depth + 1);
    } catch (e) {}
  }
  // 裸 Cookie 字符串：至少一对 k=v
  if (/[A-Za-z0-9_\-\.]+\s*=/.test(text)) return text;
  return "";
}

function applyExtend(params, context) {
  // OmniBox 不把源 extend 传给 JS 源（2027-01-02 用户日志实测 params/context 无 extend），
  // 登录 Cookie 改走服务端环境变量 COOKIE_91PORN；extend 候选保留兼容其他宿主
  const candidates = [
    typeof process !== "undefined" && process.env ? process.env.COOKIE_91PORN : null,
    typeof params === "string" ? params : null,
    typeof context === "string" ? context : null,
    params && params.extend, params && params.cookie,
    context && context.extend, context && context.cookie,
    params && params.ext, context && context.ext,
    params && params.config, context && context.config,
    params && params.source, context && context.source,
    params && params.token, context && context.token,
  ];
  for (const cand of candidates) {
    const raw = extractCookieValue(cand);
    if (!raw) continue;
    const parsed = parseCookieString(raw);
    if (Object.keys(parsed).length) {
      Object.assign(userCookies, parsed);
      break;
    }
  }
  return Object.keys(userCookies).length > 0;
}

// 只记形状不记值：定位 extend 到底以什么形态传进脚本
function shapeOf(v) {
  if (v == null) return "null";
  if (typeof v === "string") return `str:${v.length}`;
  if (Array.isArray(v)) return `arr:${v.length}`;
  if (typeof v === "object") {
    const keys = Object.keys(v).slice(0, 12).join(",");
    const ext = v.extend != null ? ` extend=${shapeOf(v.extend)}`
      : v.ext != null ? ` ext=${shapeOf(v.ext)}`
      : v.cookie != null ? ` cookie=${shapeOf(v.cookie)}` : "";
    return `obj{${keys}}${ext}`;
  }
  return typeof v;
}

async function logCookieState(params, context) {
  if (cookieLogged) return;
  cookieLogged = true;
  await log("info",
    `[91porn][init] cookie=${Object.keys(userCookies).length ? "on" : "off"}` +
    ` params=${shapeOf(params)} context=${shapeOf(context)}`);
}

async function log(level, msg) {
  try { await OmniBox.log(level, msg); } catch (e) {}
}

function captureCookies(headers) {
  const sc = headers && headers["set-cookie"];
  if (!sc) return;
  for (const item of Array.isArray(sc) ? sc : [sc]) {
    const m = String(item).match(/^\s*([^=;\s]+)=([^;]*)/);
    if (m && m[2]) cookies[m[1]] = m[2];
  }
}

function cookieHeader() {
  const jar = Object.assign(
    { language: "cn_CN", over18: "1", CLIPSHARE: "1" },
    cookies,
    userCookies
  );
  return Object.entries(jar).map(([k, v]) => `${k}=${v}`).join("; ");
}

function decompress(buf, encoding) {
  return new Promise((resolve) => {
    const enc = String(encoding || "").toLowerCase();
    let fn = null;
    if (enc.includes("gzip") || (buf[0] === 0x1f && buf[1] === 0x8b)) fn = zlib.gunzip;
    else if (enc.includes("deflate") || buf[0] === 0x78) fn = zlib.inflate;
    else if (enc.includes("br")) fn = zlib.brotliDecompress;
    if (!fn) return resolve(buf);
    fn(buf, (err, out) => {
      if (!err && out) return resolve(out);
      // deflate 可能是 raw deflate，再试一次
      if (fn === zlib.inflate) {
        return zlib.inflateRaw(buf, (e2, o2) => resolve(!e2 && o2 ? o2 : buf));
      }
      resolve(buf);
    });
  });
}

function requestOnce(url, referer, timeout, race) {
  return new Promise((resolve) => {
    let redirects = 0;
    const deadline = Date.now() + (timeout || 8000);
    const go = (target) => {
      let u;
      try { u = new URL(target); } catch (e) { return resolve({ status: -1, body: "BadURL" }); }
      const lib = u.protocol === "http:" ? http : https;
      const remain = Math.max(500, deadline - Date.now());
      const req = lib.request({
        hostname: u.hostname,
        port: u.port || undefined,
        path: u.pathname + u.search,
        method: "GET",
        headers: {
          "User-Agent": UA,
          "Referer": referer || state.host,
          "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
          "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
          "Accept-Encoding": "gzip, deflate, br",
          "Cookie": cookieHeader(),
        },
        timeout: remain,
        rejectUnauthorized: false,
      }, (res) => {
        captureCookies(res.headers);
        const loc = res.headers.location;
        if ([301, 302, 303, 307, 308].includes(res.statusCode) && loc && redirects < 5) {
          redirects++;
          res.resume();
          let next;
          try { next = new URL(loc, target).href; } catch (e) { return resolve({ status: res.statusCode, body: "" }); }
          return go(next);
        }
        const chunks = [];
        res.on("data", (c) => chunks.push(c));
        res.on("end", async () => {
          const buf = await decompress(Buffer.concat(chunks), res.headers["content-encoding"]);
          resolve({ status: res.statusCode, body: buf.toString("utf-8") });
        });
        res.on("error", (e) => resolve({ status: -1, body: e.name || "Error" }));
      });
      if (race) race.reqs.add(req);
      req.on("timeout", () => { req.destroy(new Error("timeout")); });
      req.on("error", (e) => resolve({ status: -1, body: (e && e.name) || "Error" }));
      req.end();
    };
    go(url);
  });
}

function contentOk(text) {
  if (!text) return false;
  const t = String(text).trim();
  if (t.length < 300) return false;
  // 好标记优先：正常页也带 CF JSD 信标 challenge-platform，先查坏标记会误杀可用域名。
  if ((t.split("viewkey=").length - 1) >= 3 || t.includes("view_video.php")) return true;
  for (const good of ["strencode2", "strencode(", "player_one", "是真的"]) {
    if (t.includes(good)) return true;
  }
  return false;
}

// detail/ev 页校验放宽（v1.0.1 行为）：ev 页可能只有播放器、viewkey 不足 3 个，
function detailOk(text) {
  if (!text || String(text).trim().length < 300) return false;
  const t = String(text);
  if (/just a moment|attention required/i.test(t.slice(0, 4000))) return false;
  return t.includes("view_video.php") || t.includes("strencode")
    || t.includes("最新视频仅限登录") || /\.mp4|\.m3u8/i.test(t);
}

function hostOf(url) {
  try { return new URL(url).origin + "/"; } catch (e) { return state.host; }
}

function cleanText(s) {
  if (!s) return "";
  return String(s)
    .replace(/<[^>]+>/g, "")
    .replace(/&amp;/g, "&").replace(/&lt;/g, "<").replace(/&gt;/g, ">")
    .replace(/&quot;/g, '"').replace(/&#39;|&apos;/g, "'").replace(/&nbsp;/g, " ")
    .replace(/&#(\d+);/g, (m, n) => String.fromCharCode(Number(n)))
    .trim();
}

function titleSnippet(text) {
  const m = String(text || "").match(/<title>(.*?)<\/title>/is);
  return m ? cleanText(m[1]).slice(0, 40) : "";
}

async function fetchRace(url, referer, timeout = 8000, validator) {
  // 域名并行竞速，首个内容合格者胜出，总预算约 timeout 秒。
  const order = [state.host].concat(HOSTS.filter((h) => h !== state.host));
  const targets = [];
  for (const host of order) {
    let target = url;
    let replaced = false;
    for (const old of HOSTS) {
      if (target.includes(old)) { target = target.replace(old, host); replaced = true; break; }
    }
    if (!replaced && !target.startsWith("http")) {
      target = host.replace(/\/$/, "") + "/" + target.replace(/^\//, "");
    }
    if (!targets.some((t) => t.target === target)) targets.push({ host, target });
  }
  const race = { reqs: new Set() };
  return new Promise((resolve) => {
    let pending = targets.length;
    let done = false;
    const finish = (val) => {
      if (done) return;
      done = true;
      for (const r of race.reqs) { try { r.destroy(); } catch (e) {} }
      resolve(val);
    };
    const timer = setTimeout(() => finish({ status: 404, body: "" }), timeout + 1000);
    for (const { host, target } of targets) {
      requestOnce(target, referer || host, timeout, race).then(async (res) => {
        if (done) return;
        if (res.status === 200 && (validator ? validator(res.body) : contentOk(res.body))) {
          state.host = host;
          state.checked = true;
          clearTimeout(timer);
          return finish({ status: 200, body: res.body, host });
        }
        await log("warn",
          `[91porn][fetch] url=${target.slice(0, 90)} status=${res.status} len=${(res.body || "").length} title=${titleSnippet(res.body)}`);
        if (--pending <= 0) { clearTimeout(timer); finish({ status: 404, body: "" }); }
      }).catch(async (e) => {
        if (done) return;
        await log("warn", "[91porn][fetch] exc=" + ((e && e.name) || "Error"));
        if (--pending <= 0) { clearTimeout(timer); finish({ status: 404, body: "" }); }
      });
    }
  });
}

function absHref(href, host) {
  host = host || state.host;
  if (!href) return "";
  href = cleanText(href);
  if (href.startsWith("http")) return href;
  if (href.startsWith("//")) return "https:" + href;
  return host.replace(/\/$/, "") + "/" + href.replace(/^\//, "");
}

function isVideoFormat(url) {
  const low = String(url || "").toLowerCase();
  return [".m3u8", ".mp4", ".ts"].some((ext) => low.includes(ext));
}

function parseVideoItems(htmlText, host) {
  const vlist = [];
  if (!htmlText) return vlist;
  const pairs = [];
  const blockRe = /<article[^>]*class=["'][^"']*\bvitem\b[^"']*["'][^>]*>(.*?)<\/article>/gis;
  let bm;
  while ((bm = blockRe.exec(htmlText)) !== null) {
    const block = bm[1];
    const hm = block.match(/<a[^>]*href=["']([^"']*view_video[^"']*viewkey=[^"']*)["'][^>]*>(.*?)<\/a>/is);
    if (hm) pairs.push([hm[1], hm[2], block]);
  }
  if (!pairs.length) {
    const linkRe = /<a[^>]*href=["']([^"']*view_video[^"']*viewkey=[^"']*)["'][^>]*>(.*?)<\/a>/gis;
    let lm;
    while ((lm = linkRe.exec(htmlText)) !== null) pairs.push([lm[1], lm[2], lm[2]]);
  }
  const seen = new Set();
  for (const [hrefRaw, inner, block] of pairs) {
    try {
      const href = cleanText(hrefRaw);
      const url = absHref(href, host);
      const vkM = url.match(/viewkey=([a-zA-Z0-9]+)/);
      const vId = vkM ? vkM[1] : url;
      if (seen.has(vId)) continue;
      let title = "";
      let tM = block.match(/<span[^>]*class=["'][^"']*video-title[^"']*["'][^>]*>(.*?)<\/span>/is);
      if (tM) title = cleanText(tM[1]);
      if (!title) { tM = block.match(/<bdi>(.*?)<\/bdi>/is); if (tM) title = cleanText(tM[1]); }
      if (!title) { tM = block.match(/(?:title|alt)=["']([^"']+)["']/i); if (tM) title = cleanText(tM[1]); }
      if (!title) title = "视频 " + (vId ? vId.slice(0, 8) : "");
      if (AD_TITLE_KEYWORDS.some((kw) => title.toLowerCase().includes(kw))) continue;
      if (TITLE_BLOCKLIST.some((kw) => title.includes(kw))) continue;
      let pic = "";
      const pM = block.match(/<img[^>]*?\s(?:data-src|src)=["']([^"']+)["']/i);
      if (pM) pic = pM[1];
      if (pic && ["loading", "blank", "default", "hd.png"].some((k) => pic.includes(k))) pic = "";
      pic = pic ? absHref(pic, host) : "";
      let duration = "";
      const dM = block.match(/<span[^>]*class=["'][^"']*duration[^"']*["'][^>]*>(.*?)<\/span>/is);
      if (dM) duration = cleanText(dM[1]);
      seen.add(vId);
      vlist.push({ vod_id: url, vod_name: title, vod_pic: pic, vod_remarks: duration });
    } catch (e) { continue; }
  }
  return vlist;
}

function parsePagecount(htmlText) {
  const nums = [...String(htmlText || "").matchAll(/(?:[?&]|&amp;)page=(\d+)/g)].map((m) => Number(m[1]));
  return nums.length ? Math.max(...nums) : 1;
}

function strencodeDecode(arg0, arg1, arg2) {
  if (!arg0 || !arg1) return "";
  try {
    let dataB64, key;
    if (arg2 && arg2.length > 0 && arg2[arg2.length - 1] === "2") { dataB64 = arg1; key = arg0; }
    else { dataB64 = arg0; key = arg1; }
    const data = Buffer.from(dataB64, "base64");
    const keyBytes = Buffer.from(key, "latin1");
    const xored = Buffer.alloc(data.length);
    for (let i = 0; i < data.length; i++) {
      xored[i] = data[i] ^ (keyBytes.length ? keyBytes[i % keyBytes.length] : 0);
    }
    return Buffer.from(xored.toString("latin1"), "base64").toString("utf-8");
  } catch (e) { return ""; }
}

function extractVideoUrl(html) {
  if (!html) return null;
  let pageVid = null;
  const vidM = html.match(/id=["']VID["'][^>]*?value=["']([a-zA-Z0-9_-]+)["']/)
    || html.match(/id=["']VID["'][^>]*>\s*([a-zA-Z0-9_-]+)/);
  if (vidM) pageVid = vidM[1];

  for (const m of html.matchAll(/strencode2\((?:["'])(.*?)(?:["'])\)/g)) {
    let decodedTag;
    try { decodedTag = decodeURIComponent(m[1]); } catch (e) { continue; }
    const srcM = decodedTag.match(/src=['"]([^'"]+)['"]/i);
    if (srcM) {
      const realUrl = srcM[1].replace(/&amp;/g, "&").trim();
      if (isVideoFormat(realUrl)) return realUrl;
    }
  }

  for (const m of html.matchAll(/strencode\(\s*(["'])(.*?)\1\s*,\s*(["'])(.*?)\3\s*,\s*(["'])(.*?)\5\s*\)/gs)) {
    const decoded = strencodeDecode(m[2], m[4], m[6]);
    const srcM = decoded.match(/src=['"]([^'"]+)['"]/i);
    if (srcM && isVideoFormat(srcM[1])) return srcM[1].replace(/&amp;/g, "&").trim();
  }

  const adKeywords = ["ad-i18n-dsp", "kwai.net", "googleads", "popads", "doubleclick",
    "analytics", "preview", "cover", "thumb", "poster"];
  const cleanUrls = [];
  for (const m of html.matchAll(/https?:\/\/[^\s"'<>()]+\.(?:mp4|m3u8)[^\s"'<>]*/gi)) {
    const u = m[0].replace(/&amp;/g, "&").trim();
    if (adKeywords.some((ad) => u.toLowerCase().includes(ad))) continue;
    cleanUrls.push(u);
  }
  for (const u of cleanUrls) {
    const low = u.toLowerCase();
    if (["st=", "secure=", "token=", "get_file", "mp43"].some((kw) => low.includes(kw)) || low.includes("e=")) {
      if (pageVid && !u.includes(pageVid)) continue;
      return u;
    }
  }
  for (const u of cleanUrls) {
    if (pageVid && u.includes(pageVid)) return u;
  }
  if (!pageVid && cleanUrls.length) return cleanUrls[0];
  return null;
}

function getEvUrl(html, detailUrl, host) {
  let m = html.match(/<textarea[^>]*>\s*(https?:\/\/[^<]+\/ev\.php\?VID=[^<\s]+)/i);
  if (m) return m[1].trim();
  const matches = [...html.matchAll(/(https?:\/\/[^"'\s<>]+\/ev\.php\?VID=[a-zA-Z0-9_-]+)/gi)];
  if (matches.length) return matches[0][1];
  const vidM = html.match(/VID=([a-zA-Z0-9_-]+)/) || String(detailUrl || "").match(/viewkey=([a-zA-Z0-9]+)/);
  if (vidM) return host.replace(/\/$/, "") + "/ev.php?VID=" + vidM[1];
  return null;
}

async function home(params, context) {
  applyExtend(params, context); await logCookieState(params, context);
  const classes = Object.entries(CLASS_MAP).map(([k, v]) => ({ type_id: k, type_name: v }));
  try {
    let lst = [];
    for (const path of ["index.php",
      "v.php?category=watch&viewtype=basic&page=1",
      "v.php?category=hot&viewtype=basic&page=1"]) {
      const res = await fetchRace(state.host + path);
      lst = parseVideoItems(res.body, state.host);
      if (lst.length) break;
    }
    await log("info", `[91porn][home] host=${state.host} list=${lst.length}`);
    return { class: classes, list: lst, filters: {} };
  } catch (e) {
    await log("error", "[91porn][home] " + e.message);
    return { class: classes, list: [], filters: {} };
  }
}

async function category(params, context) {
  applyExtend(params, context); await logCookieState(params, context);
  const p = params || {};
  const tid = String(p.categoryId || p.tid || p.type_id || "watch");
  const pg = Math.max(1, parseInt(p.page || p.pg || 1, 10) || 1);
  try {
    let url;
    if (tid === "top_m") url = `${state.host}v.php?category=top&m=-1&viewtype=basic&page=${pg}`;
    else url = `${state.host}v.php?category=${encodeURIComponent(tid)}&viewtype=basic&page=${pg}`;
    let res = await fetchRace(url);
    let lst = parseVideoItems(res.body, state.host);
    if (!lst.length && pg === 1 && tid !== "watch") {
      res = await fetchRace(state.host + "v.php?category=watch&viewtype=basic&page=1");
      lst = parseVideoItems(res.body, state.host);
    }
    const pagecount = parsePagecount(res.body) || (lst.length >= 18 ? pg + 1 : pg);
    await log("info", `[91porn][category] tid=${tid} page=${pg} list=${lst.length}`);
    return { list: lst, page: pg, pagecount, total: pagecount * Math.max(1, lst.length) };
  } catch (e) {
    await log("error", "[91porn][category] " + e.message);
    return { list: [], page: pg, pagecount: 1, total: 0 };
  }
}

async function search(params, context) {
  applyExtend(params, context); await logCookieState(params, context);
  const p = params || {};
  const key = String(p.keyword || p.wd || p.key || "").trim();
  const pg = Math.max(1, parseInt(p.page || p.pg || 1, 10) || 1);
  if (!key) return { list: [], page: pg, pagecount: 0, total: 0 };
  try {
    const url = `${state.host}search_result.php?search_id=${encodeURIComponent(key)}&search_type=search_videos&min_duration=&page=${pg}`;
    const res = await fetchRace(url);
    const lst = parseVideoItems(res.body, state.host);
    const pagecount = parsePagecount(res.body) || (lst.length ? pg + 1 : pg);
    await log("info", `[91porn][search] kw=${key} list=${lst.length}`);
    return { list: lst, page: pg, pagecount, total: pagecount * Math.max(1, lst.length) };
  } catch (e) {
    await log("error", "[91porn][search] " + e.message);
    return { list: [], page: pg, pagecount: 0, total: 0 };
  }
}

async function resolveDirect(detailUrl) {
  // 返回 {videoUrl, loginWall, host, html}；登录墙也试 ev（v1.0.1 行为，不短路）。
  const res = await fetchRace(detailUrl, state.host, 8000, detailOk);
  const html = res.body || "";
  const host = res.host || state.host;
  let videoUrl = extractVideoUrl(html);
  const loginWall = ["最新视频仅限登录", "仅限登录用户", "登录后观看"]
    .some((k) => html.includes(k));
  if (!videoUrl) {
    const candidates = [];
    const evUrl = getEvUrl(html, detailUrl, host);
    if (evUrl) candidates.push(evUrl);
    const vidM = html.match(/VID=([a-zA-Z0-9_-]+)/);
    if (vidM) {
      const rebuilt = host.replace(/\/$/, "") + "/ev.php?VID=" + vidM[1];
      if (!candidates.includes(rebuilt)) candidates.push(rebuilt);
    }
    for (const cand of candidates) {
      try {
        const evRes = await fetchRace(cand, host, 10000, detailOk);
        const found = extractVideoUrl(evRes.body || "");
        await log("info", `[91porn][ev] host=${evRes.host || "-"} status=${evRes.status} direct=${!!found}`);
        if (found) { videoUrl = found; break; }
      } catch (e) { continue; }
    }
  }
  return { videoUrl, loginWall, host, html };
}

async function detail(params, context) {
  applyExtend(params, context); await logCookieState(params, context);
  const p = params || {};
  let vodId = p.videoId || p.id || p.ids || "";
  if (Array.isArray(vodId)) vodId = vodId[0] || "";
  vodId = String(vodId).trim();
  if (!vodId) return { list: [] };
  let detailUrl = vodId.startsWith("http") ? vodId : absHref(vodId);
  // 只留 viewkey：c= 令牌参数跨域名会 404/过期
  const vkM = detailUrl.match(/viewkey=([a-zA-Z0-9]+)/);
  if (vkM) detailUrl = hostOf(detailUrl) + "view_video.php?viewkey=" + vkM[1];
  try {
    const { videoUrl, loginWall, host, html } = await resolveDirect(detailUrl);
    const pageUrl = host + "view_video.php?viewkey=" + (vkM ? vkM[1] : "");
    let epName, playId;
    if (videoUrl) {
      epName = "高清";
      // play 时先按详情页重新取链（直链 st/e 令牌会过期），失败再用缓存直链
      playId = pageUrl + "#direct=" + encodeURIComponent(videoUrl);
    } else {
      epName = loginWall ? "网页（需登录）" : "网页";
      playId = pageUrl;
    }

    let title = "";
    const h4M = html.match(/<h4[^>]*class=["'][^"']*login_register_header[^"']*["'][^>]*>(.*?)<\/h4>/is);
    if (h4M && !cleanText(h4M[1]).includes("视频信息")) title = cleanText(h4M[1]);
    if (!title) {
      const tM = html.match(/<title>(.*?)<\/title>/is);
      if (tM) title = cleanText(tM[1]).split("- 91porn")[0].trim();
      if (title === "91porn") title = "";
    }
    if (!title) title = "未知标题";

    let pic = "";
    const pM = html.match(/<meta[^>]*property=["']og:image["'][^>]*content=["']([^"']+)["']/i)
      || html.match(/poster=["']([^"']+)["']/i);
    if (pM) pic = absHref(pM[1], host);

    let duration = loginWall && !videoUrl ? (Object.keys(userCookies).length ? "需登录（Cookie可能已失效）" : "需登录（30天内新视频）") : "未知";
    const dM = html.match(/\d{2}:\d{2}:\d{2}|\d{2}:\d{2}/);
    if (dM && duration === "未知") duration = dM[0];

    await log("info",
      `[91porn][detail] host=${host} direct=${!!videoUrl} loginWall=${loginWall} cookie=${Object.keys(userCookies).length ? "on" : "off"} directHost=${videoUrl ? hostOf(videoUrl) : "-"}`);
    return {
      list: [{
        vod_id: vodId,
        vod_name: title,
        vod_pic: pic,
        vod_remarks: duration,
        vod_content: title,
        vod_play_sources: [{ name: "小七专线", episodes: [{ name: epName, playId }] }],
      }],
    };
  } catch (e) {
    await log("error", "[91porn][detail] " + e.message);
    return { list: [] };
  }
}

async function play(params, context) {
  applyExtend(params, context); await logCookieState(params, context);
  const p = params || {};
  let playId = String(p.playId || p.url || p.id || "").trim();
  const flag = String(p.flag || p.source || "小七专线");
  if (!playId) return { urls: [], flag, parse: 0, header: {}, headers: {} };

  let cachedDirect = "";
  const hashM = playId.match(/#direct=(.+)$/);
  if (hashM) {
    try { cachedDirect = decodeURIComponent(hashM[1]); } catch (e) {}
    playId = playId.slice(0, hashM.index);
  }

  const pageHost = isVideoFormat(playId) ? state.host : hostOf(playId);
  const base = pageHost.replace(/\/$/, "");
  // 直链 CDN 必须带 Referer+UA，无 Referer 连接会被重置（VM 实测）
  const headers = { "User-Agent": UA, "Referer": base + "/", "Origin": base };
  const done = async (url, parse, step) => {
    await log("info",
      `[91porn][play] step=${step} parse=${parse} host=${hostOf(url)} referer=${base}/`);
    return { urls: [{ name: parse ? "网页" : "高清", url }], flag, parse, header: headers, headers };
  };

  if (isVideoFormat(playId)) return done(playId, 0, "direct-id");

  try {
    const { videoUrl, loginWall, host } = await resolveDirect(playId);
    if (videoUrl && isVideoFormat(videoUrl)) {
      headers.Referer = host;
      headers.Origin = host.replace(/\/$/, "");
      return done(videoUrl, 0, "fresh");
    }
    await log("warn", `[91porn][play] no-direct loginWall=${loginWall} host=${host}`);
  } catch (e) {
    await log("warn", "[91porn][play] resolve exc=" + ((e && e.name) || "Error"));
  }
  if (cachedDirect && isVideoFormat(cachedDirect)) return done(cachedDirect, 0, "cached");
  return done(playId, 1, "webpage");
}

async function init(params, context) {
  // extend 可为 Cookie 字符串 / {"cookie":"..."} / {"91porn_cookie":"..."}；不填=游客
  applyExtend(params, context);
  if (typeof params === "string") applyExtend({ extend: params }, context);
  await logCookieState(params, context);
  return {};
}

module.exports = { init, home, category, detail, search, play };
runner.run(module.exports);
