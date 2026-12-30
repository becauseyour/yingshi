// 小七网盘（TVBox / catvod JS 源，ok影视同款格式）
// 夸克 / UC / 百度 / 115 / 光鸭聚合：扫码登录后，搜索框贴分享链接即可看；UC 免登录直连。
// 源跑在使用者的 TVBox 本地，扫码得到的 Cookie 存使用者本机 local 存储，谁扫用谁，不上传、不写死在脚本里。
// 用法：TVBox 添加本源 -> 「扫码登录」分类 -> 点夸克/115/百度/光鸭 -> 用对应 App 扫详情页封面二维码并确认
//       -> 刷新详情页看到「已登录」-> 搜索框粘贴网盘分享链接（带提取码的分享文本也可以）-> 进详情选集播放。
// ext 可选配置（JSON 字符串或对象）：{"quarkck":"...","_115ck":"...","baiduck":"...","guangya_refresh_token":"..."}
//       手动配置的凭证同样只存本机 local；不配则走扫码。
// 二维码约 2-3 分钟过期，过期刷新详情页重新申请；百度用官方二维码图，夸克/115/光鸭二维码图由公共服务生成（只传登录链接，不含 Cookie）。
import "assets://js/lib/crypto-js.js";
if (typeof CryptoJS !== "undefined" && !globalThis.CryptoJS) globalThis.CryptoJS = CryptoJS;

function __xqLog(level, msg) { try { console.log("[小七网盘][" + level + "] " + msg); } catch (e) {} }

// ---------- Cookie 存储：使用者本机 local（谁扫用谁） ----------
const __xqLocalRule = "xiaoqi_pan";
let __xqCookieStore = {};
let __xqStoreLoaded = false;
function __xqLoadCookieStore() {
  try {
    const raw = local.get(__xqLocalRule, "pan_cookies");
    const obj = raw ? JSON.parse(raw) : {};
    __xqCookieStore = obj && typeof obj === "object" ? obj : {};
  } catch (e) { __xqCookieStore = {}; }
  __xqStoreLoaded = true;
  return __xqCookieStore;
}
function __xqSaveCookieStore() {
  try { local.set(__xqLocalRule, "pan_cookies", JSON.stringify(__xqCookieStore)); return true; }
  catch (e) { __xqLog("warn", "写 local 失败: " + e.message); return false; }
}
function __xqEnvCookie() { return {}; } // TVBox 无环境变量，凭证只来自扫码/ext，均存 local
function __xqBuildCkMap() {
  if (!__xqStoreLoaded) __xqLoadCookieStore();
  const pick = function (k) { return __xqCookieStore[k] || ""; };
  const gyRefresh = pick("guangya_refresh_token");
  const gyAccess = pick("guangya_access_token");
  return {
    quarkck: pick("quarkck"),
    quarkck_novip: pick("quarkck_novip"),
    _115ck: pick("_115ck"),
    _115pwd: pick("_115pwd"),
    baiduck: pick("baiduck"),
    guangya: (gyRefresh || gyAccess)
      ? JSON.stringify({ refresh_token: gyRefresh, access_token: gyAccess })
      : "",
  };
}
function __xqRefreshCkMap() {
  __xqLoadCookieStore();
  try {
    const map = __xqBuildCkMap();
    Object.keys(map).forEach(function (k) { ckMapConfig[k] = map[k]; });
  } catch (e) {}
}
// 扫码流程专用请求：走宿主 http，归一化 headers（小写键、set-cookie 数组），网络失败抛错
async function __xqReq(url, options) {
  const res = await http(String(url), options || {});
  const headers = {};
  const raw = (res && res.headers) || {};
  Object.keys(raw).forEach(function (k) { headers[k.toLowerCase()] = raw[k]; });
  let sc = headers["set-cookie"];
  if (sc && !Array.isArray(sc)) {
    // 宿主可能把多个 set-cookie 拼成一个字符串，按 ", 键=" 边界粗拆
    sc = String(sc).split(/,(?=\s*[A-Za-z0-9_\-\.]+=)/).map(function (s) { return s.trim(); });
    headers["set-cookie"] = sc;
  }
  const code = Number(res && (res.code !== undefined ? res.code : res.status)) || 0;
  if (!res || (code === 0 && !res.content)) throw new Error("网络请求失败: " + url);
  return { content: res.content || "", headers: headers, code: code, status: code };
}
function __xqSetCookieToString(setCookieArr) {
  const jar = {};
  (setCookieArr || []).forEach(function (sc) {
    const pair = String(sc).split(";")[0];
    const eq = pair.indexOf("=");
    if (eq > 0) {
      const k = pair.slice(0, eq).trim();
      const v = pair.slice(eq + 1).trim();
      if (v && v !== "deleted") jar[k] = v;
    }
  });
  return Object.keys(jar).map(function (k) { return k + "=" + jar[k]; }).join("; ");
}
function __xqQrImageUrl(content) {
  return "https://api.qrserver.com/v1/create-qr-code/?size=480x480&margin=10&data=" +
    encodeURIComponent(content);
}

// ===== 网盘聚合库（ok影视 chunk 合并版：基础工具+夸克+115/光鸭/百度+UC）=====
var ckMapConfig = {}; // init/入口时从 local 刷新


// ===== 基础工具 LocalCache/格式化/排序（chunk-TXWO7RHH_9_684o.js）=====
// ok影视js源/my/release/lib/localCache.js
var LocalCache = {
  // 默认命名空间
  _rule: "ftv",
  // 内存兜底字典（在无宿主注入 local 时确保不抛 ReferenceError 崩溃）
  _memoryFallback: {},
  get(key, defaultValue = "") {
    try {
      if (typeof local !== "undefined" && local && typeof local.get === "function") {
        const val = local.get(this._rule, key);
        return val !== null && val !== void 0 && val !== "" ? val : defaultValue;
      }
    } catch (_) {
    }
    return this._memoryFallback[key] !== void 0 ? this._memoryFallback[key] : defaultValue;
  },
  set(key, value) {
    const str = typeof value === "object" ? JSON.stringify(value) : String(value);
    try {
      if (typeof local !== "undefined" && local && typeof local.set === "function") {
        local.set(this._rule, key, str);
        return;
      }
    } catch (_) {
    }
    this._memoryFallback[key] = str;
  },
  getObject(key) {
    try {
      const val = this.get(key);
      return val ? JSON.parse(val) : null;
    } catch (e) {
      return null;
    }
  },
  remove(key) {
    try {
      if (typeof local !== "undefined" && local && typeof local.delete === "function") {
        local.delete(this._rule, key);
        return;
      }
    } catch (_) {
    }
    delete this._memoryFallback[key];
  }
};

// ok影视js源/my/release/lib/utils.js
var mylog = getMylog("util");
var VIDEO_REGEX = /(mp4|mkv|flv|avi|mov|m3u8|iso|ts|webm|flac|mp3|m4a|wav|aac|ts)/i;
function isVideoOrMusic(ico) {
  let index = (ico + "").lastIndexOf(".");
  if (index >= 0) {
    ico = ico.slice(index);
  }
  return VIDEO_REGEX.test(ico);
}
function formatSize(bytes) {
  if (!bytes || bytes <= 0) return "";
  const units = ["B", "KB", "MB", "GB", "TB"];
  const i = Math.floor(Math.log(bytes) / Math.log(1024));
  return (bytes / Math.pow(1024, i)).toFixed(i >= 3 ? 2 : 1) + units[i];
}
function formatVideoName(fileName, size) {
  if (!fileName) return "未知文件";
  let raw = fileName.replace(/\.(mkv|mp4|avi|flv|rmvb|ts|torrent|iso|m3u8|webm)$/i, "").trim();
  let sizeStr = formatSize(size);
  return sizeStr ? `${raw} [${sizeStr}]` : raw;
}
function sortVideoList(list) {
  if (!Array.isArray(list) || list.length <= 1) return list;
  function getEpOrder(item) {
    const name = item.file_name || item.fileName || item.n || "";
    const se = name.match(/S(\d{1,2})\s*E(\d{1,4})/i);
    if (se) {
      return parseInt(se[1], 10) * 1e5 + parseInt(se[2], 10);
    }
    const ep = name.match(/(?:第\s*(\d{1,4})\s*[集话期]|EP?\s*(\d{1,4})|\[(\d{1,3})\]|(?:\s+-\s+|\b)(\d{1,3})(?=\s+|$))/i);
    if (ep) {
      const num = parseInt(ep[1] || ep[2] || ep[3] || ep[4], 10);
      if (num < 1900 && num !== 720 && num !== 1080 && num !== 2160) {
        return num;
      }
    }
    return null;
  }
  return list.slice().sort((a, b) => {
    const orderA = getEpOrder(a);
    const orderB = getEpOrder(b);
    if (orderA !== null && orderB !== null) {
      return orderA - orderB;
    }
    if (orderA !== null && orderB === null) return -1;
    if (orderA === null && orderB !== null) return 1;
    const nameA = a.file_name || a.fileName || a.n || "";
    const nameB = b.file_name || b.fileName || b.n || "";
    return nameA.localeCompare(nameB, void 0, { numeric: true, sensitivity: "base" });
  });
}
function parseSourceFromStackLine(line) {
  const locMatch = line.match(/\(([^()]+?):\d+(?::\d+)?\)/) || line.match(/\s+([^\s()]+?):\d+(?::\d+)?$/);
  if (!locMatch || !locMatch[1]) return "";
  let filePath = locMatch[1];
  try {
    filePath = decodeURIComponent(filePath);
  } catch {
  }
  const base = filePath.split(/[\\/]/).pop() || "";
  return base.replace(/\.js$/i, "");
}
function getCallerInfo(skip = 1) {
  try {
    const atLines = (new Error().stack?.split("\n") || []).filter((line) => /^\s*at\s+/.test(line));
    const externalLine = atLines.slice(1 + skip).find((line) => {
      const src = parseSourceFromStackLine(line);
      return src && src !== "utils";
    });
    const targetLine = externalLine || atLines[1 + skip];
    if (targetLine) {
      const match = targetLine.match(/at\s+(?:async\s+)?([^\s(]+)/);
      return {
        fnName: match && match[1] ? match[1] : "anonymous",
        source: parseSourceFromStackLine(targetLine) || "unknown"
      };
    }
  } catch (e) {
  }
  return { fnName: "anonymous", source: "unknown" };
}
function getCallerFunctionName(skip = 1) {
  return getCallerInfo(skip + 1).fnName;
}
function backErr(err, pg = 1) {
  const { fnName: functionName, source: sourceName } = getCallerInfo();
  const targetUrl = err?.url || "";
  const errMsg = err?.message || err?.msg || (typeof err === "string" ? err : String(err));
  const curPg = parseInt(pg ?? err?.pg ?? err?.page, 10) || 1;
  const shortName = functionName.split(".").pop();
  console.log(`backErr in ${sourceName}.${functionName}${targetUrl ? ` (${targetUrl})` : ""} err:`, err);
  if (["category", "search"].includes(shortName)) {
    if (curPg > 1) {
      return JSON.stringify({ list: [] });
    }
    const detailLines = [
      `站源: ${sourceName}`,
      `方法: ${functionName}`,
      targetUrl ? `URL: ${targetUrl}` : "",
      `错误: ${errMsg}`
    ].filter(Boolean);
    const detailText = detailLines.join("\n");
    const summaryMsg2 = `[${sourceName}.${functionName}] ${errMsg}${targetUrl ? ` | ${targetUrl}` : ""}`;
    return JSON.stringify({
      list: [
        {
          vod_id: detailText,
          vod_name: `❌ ${errMsg}`,
          vod_pic: "",
          action: detailText,
          vod_remarks: `${sourceName} · ${functionName}`,
          vod_content: err?.stack ? `${detailText}

${err.stack}` : detailText,
          style: { type: "list" }
        }
      ],
      pagecount: 1,
      msg: summaryMsg2
    });
  }
  const summaryMsg = `[${sourceName}.${functionName}] ${errMsg}${targetUrl ? ` | ${targetUrl}` : ""}`;
  return JSON.stringify({ list: [], msg: summaryMsg });
}
async function defaultAction(args) {
  console.log("defaultAction:", args);
  let msg = "";
  if (typeof args === "string") {
    try {
      const parsed = JSON.parse(args);
      msg = parsed?.msg || parsed?.message || args;
    } catch {
      msg = args;
    }
  } else if (args && typeof args === "object") {
    msg = args.msg || args.message || JSON.stringify(args);
  }
  return JSON.stringify({ msg: msg || "未知错误" });
}
var PROXY_WORKER = "https://req.0256520.xyz/?url=";
function formatHttpOptions(options = {}) {
  if (!options || typeof options !== "object") return {};
  const opt = { ...options };
  if (opt.method) {
    const m = String(opt.method).trim().toLowerCase();
    if (m === "post") {
      opt.method = "post";
    } else if (m === "head" || m === "header") {
      opt.method = "header";
    } else {
      opt.method = "get";
    }
  } else {
    opt.method = "get";
  }
  const headers = { ...opt.headers || {} };
  opt.headers = headers;
  const ctKey = Object.keys(headers).find((k) => k.toLowerCase() === "content-type");
  if (opt.body !== void 0 && opt.body !== null) {
    opt.body = typeof opt.body === "string" ? opt.body : String(opt.body);
    delete opt.data;
    if (!ctKey) {
      headers["Content-Type"] = "application/x-www-form-urlencoded;charset=UTF-8";
    }
  } else if (opt.data !== void 0 && opt.data !== null) {
    if (typeof opt.data === "string") {
      opt.body = opt.data;
      delete opt.data;
      if (!ctKey) {
        headers["Content-Type"] = "application/x-www-form-urlencoded;charset=UTF-8";
      }
    } else if (typeof opt.data === "object") {
      if (!opt.postType) {
        const ctVal = ctKey ? String(headers[ctKey]).toLowerCase() : "";
        if (ctVal.includes("application/x-www-form-urlencoded")) {
          opt.postType = "form";
        } else if (ctVal.includes("multipart/form-data")) {
          opt.postType = "form-data";
        } else {
          opt.postType = "json";
        }
      }
    }
  }
  return opt;
}
function safeJsonParse(str) {
  if (!str) return str;
  if (typeof str === "object" && str.content !== void 0) {
    return safeJsonParse(str.content);
  }
  if (typeof str === "string") {
    const trimmed = str.trim();
    if (trimmed.startsWith("{") || trimmed.startsWith("[")) {
      try {
        return JSON.parse(trimmed);
      } catch (e) {
        return str;
      }
    }
  }
  return str;
}
function maskValue(val, keep = 4) {
  if (val === null || val === void 0) return val;
  const str = typeof val === "string" ? val : String(val);
  if (!str) return str;
  if (str.length <= keep) return "***" + str;
  return "***" + str.slice(-keep);
}
function maskCookieString(cookieStr, keep = 4) {
  if (typeof cookieStr !== "string") return cookieStr;
  const parts = cookieStr.split(";");
  const maskedParts = parts.map((part) => {
    const trimmed = part.trim();
    if (!trimmed) return part;
    const eqIdx = trimmed.indexOf("=");
    if (eqIdx === -1) {
      return maskValue(trimmed, keep);
    }
    const key = trimmed.slice(0, eqIdx);
    const val = trimmed.slice(eqIdx + 1);
    return `${key}=${maskValue(val, keep)}`;
  });
  return maskedParts.join("; ");
}
var SENSITIVE_KEY_REGEX = /^(cookie|ck|_?115ck|quarkck|ucck|baiduck|token|access_token|refresh_token|password|pwd|auth|authorization|userToken|stoken|bdstoken|share_fid_token)$/i;
function maskLogItem(item, keep = 4, depth = 0, seen = /* @__PURE__ */ new WeakSet()) {
  if (item === null || item === void 0 || depth > 5) return item;
  if (typeof item === "string") {
    if (item.length > 25 && item.includes("=")) {
      return maskCookieString(item, keep);
    }
    return item;
  }
  if (typeof item !== "object") return item;
  if (seen.has(item)) return "[Circular]";
  seen.add(item);
  if (Array.isArray(item)) {
    return item.map((sub) => maskLogItem(sub, keep, depth + 1, seen));
  }
  const res = {};
  for (const [k, v] of Object.entries(item)) {
    if (SENSITIVE_KEY_REGEX.test(k)) {
      if (typeof v === "string") {
        res[k] = v.includes("=") && v.includes(";") ? maskCookieString(v, keep) : maskValue(v, keep);
      } else if (typeof v === "object" && v !== null) {
        res[k] = maskLogItem(v, keep, depth + 1, seen);
      } else {
        res[k] = v ? maskValue(String(v), keep) : v;
      }
    } else if (typeof v === "object" && v !== null) {
      res[k] = maskLogItem(v, keep, depth + 1, seen);
    } else {
      res[k] = v;
    }
  }
  return res;
}
function getMylog(Tag) {
  return function mylog2(...args) {
    let functionName = getCallerFunctionName();
    const safeArgs = args.map((arg) => maskLogItem(arg));
    console.log(`【${Tag}】[${functionName}方法打印日志]`, ...safeArgs);
  };
}
function isErrorReq(data) {
  if (!data || typeof data !== "object") return [false, ""];
  if (data.error) {
    return [true, typeof data.error === "string" ? data.error : JSON.stringify(data.error)];
  }
  if (data.code !== void 0 && data.code !== 200 && data.code !== 0 && data.code !== "200" && data.code !== "0") {
    let msg = data.msg || data.message || `API error code: ${data.code}`;
    return [true, msg];
  }
  return [false, ""];
}
var getMyRequest = (customOptions) => {
  let reqfn = async (url, options) => {
    let finalOptions = {
      method: options?.method || "GET",
      ...options,
      headers: {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/154.0.0.0 Safari/537.36",
        ...options?.headers,
        ...customOptions?.headers
      }
    };
    let res = await http(url, formatHttpOptions(finalOptions));
    let data = safeJsonParse(res?.content);
    const [isErr, msg] = isErrorReq(data);
    if (isErr) {
      mylog(data);
      mylog(msg);
      const error = new Error(msg);
      error.url = url;
      throw error;
    }
    return data;
  };
  return reqfn;
};
function buildJsProxyUrl(queryObj = {}, fallbackSiteKey = "") {
  let base = "";
  if (typeof getProxy === "function") {
    try {
      base = getProxy(true) || getProxy(false) || getProxy() || "";
    } catch (_) {
      try {
        base = getProxy() || "";
      } catch (__) {
      }
    }
  }
  if (!base && typeof getPort === "function") {
    try {
      const p = getPort();
      if (p) base = `http://127.0.0.1:${p}/proxy?do=js`;
    } catch (_) {
    }
  }
  if (!base) base = "http://127.0.0.1:9978/proxy?do=js";
  if (fallbackSiteKey) {
    const enc = encodeURIComponent(fallbackSiteKey);
    base = /[?&]key=/.test(base) ? base.replace(/([?&]key=)[^&]*/, `$1${enc}`) : `${base}${base.includes("?") ? "&" : "?"}key=${enc}`;
    base = /[?&]siteKey=/.test(base) ? base.replace(/([?&]siteKey=)[^&]*/, `$1${enc}`) : `${base}&siteKey=${enc}`;
  }
  const qs = Object.entries(queryObj).filter(([, v]) => v !== void 0 && v !== null && String(v) !== "").map(([k, v]) => `${encodeURIComponent(k)}=${encodeURIComponent(String(v))}`).join("&");
  return qs ? `${base}${base.includes("?") ? "&" : "?"}${qs}` : base;
}
var _cachedSrcRoot = null;
function pickScriptPathFromStack(stack) {
  const known = stack.match(/((?:https?:\/\/|file:\/\/|\/|[a-zA-Z]:[\\/])[^\s)"'<>]+?[\\/]lib[\\/](?:utils|panCookieManager|PanUtils|localCache)\.js)/i);
  if (known && known[1]) return known[1];
  const anyJs = stack.match(/((?:https?:\/\/|file:\/\/|\/|[a-zA-Z]:[\\/])[^\s)"'<>]+?\.js)(?::\d+){1,2}/i);
  return anyJs && anyJs[1] ? anyJs[1] : "";
}
function rootFromScriptPath(scriptPath) {
  const clean = String(scriptPath).split(/[?#]/)[0].replace(/\\/g, "/");
  if (/\/lib\/[^/]+\.js$/i.test(clean)) return clean.replace(/\/lib\/[^/]+\.js$/i, "");
  if (/\/js\/[^/]+\.js$/i.test(clean)) return clean.replace(/\/js\/[^/]+\.js$/i, "");
  return clean.replace(/\/[^/]+$/, "");
}
function detectSrcRoot() {
  if (_cachedSrcRoot !== null) return _cachedSrcRoot;
  let selfUrl = "";
  try {
    const metaUrl = ""; // 合并版：去掉 import.meta，经典脚本环境下是语法错误，走下面 stack 兜底
    if (metaUrl && typeof metaUrl === "string") selfUrl = metaUrl;
  } catch (_) {
  }
  if (!selfUrl) {
    try {
      selfUrl = pickScriptPathFromStack(new Error().stack || "");
    } catch (_) {
    }
  }
  _cachedSrcRoot = selfUrl ? rootFromScriptPath(selfUrl) : "";
  return _cachedSrcRoot;
}
function resolveLocalAssetUrl(relPath, fallbackUrl = "") {
  const cleanRel = String(relPath || "").replace(/\\/g, "/").replace(/^\.?\//, "");
  if (!cleanRel) return fallbackUrl;
  const root = detectSrcRoot();
  if (!root) return fallbackUrl;
  const fullPath = `${root}/${cleanRel}`;
  if (/^https?:\/\//i.test(fullPath)) {
    return fullPath;
  }
  if (typeof js2Proxy === "function" && typeof getPort === "function") {
    try {
      const p = getPort();
      if (p) {
        return `http://127.0.0.1:${p}/file?path=${encodeURIComponent(fullPath)}`;
      }
    } catch (_) {
    }
  }
  const fsPath = fullPath.replace(/^file:\/\//i, "");
  const sdMatch = fsPath.match(/^\/(?:storage\/emulated\/\d+|sdcard)\/(.+)$/i);
  if (sdMatch && sdMatch[1]) {
    let origin = "";
    if (typeof getProxy === "function") {
      try {
        const pUrl = getProxy(true) || getProxy(false) || getProxy() || "";
        const m = String(pUrl).match(/^(https?:\/\/[^/]+)/i);
        if (m && m[1]) origin = m[1];
      } catch (_) {
      }
    }
    if (!origin && typeof getPort === "function") {
      try {
        const p = getPort();
        if (p) origin = `http://127.0.0.1:${p}`;
      } catch (_) {
      }
    }
    if (!origin) origin = "http://127.0.0.1:9978";
    return `${origin}/file/${sdMatch[1]}`;
  }
  return fallbackUrl;
}


// ===== 夸克网盘 API（chunk-P27DEOPF_6_bwk2.js）=====
// ok影视js源/my/release/lib/quarkUnlimitedApi.js
var mylog = getMylog("夸克无限API");
var QUARK_PC_UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) quark-cloud-drive/2.5.20 Chrome/100.0.4896.160 Electron/18.3.5.4-b478491100 Safari/537.36 Channel/pckk_other_ch";
var QUARK_REFERER = "https://pan.quark.cn";
function parseCookieMap(cookieStr) {
  const map = /* @__PURE__ */ new Map();
  if (!cookieStr || typeof cookieStr !== "string") return map;
  for (const part of cookieStr.split(";")) {
    const idx = part.indexOf("=");
    if (idx > 0) {
      const k = part.slice(0, idx).trim();
      const v = part.slice(idx + 1).trim();
      if (k) map.set(k, v);
    }
  }
  return map;
}
function stringifyCookieMap(map) {
  return Array.from(map.entries()).map(([k, v]) => `${k}=${v}`).join("; ");
}
function normalizeCookie(cookieStr) {
  const map = parseCookieMap(cookieStr);
  return map.size ? stringifyCookieMap(map) : String(cookieStr || "").trim();
}
function classifyQuarkError(statusCode, data) {
  const status = Number(statusCode) || 502;
  const code = data?.code;
  const bizStatus = Number(data?.status);
  if (status >= 200 && status < 300 && !(bizStatus >= 400) && (code === void 0 || Number(code) === 0)) {
    return null;
  }
  const msg = String(data?.message || data?.msg || "");
  const isShareTokenErr = /s[ _-]?token|share[ _-]?fid[ _-]?token|分享.*凭证/i.test(msg) && /expir|invalid|失效|过期|无效/i.test(msg);
  const isAuthErr = !isShareTokenErr && (status === 401 || bizStatus === 401 || Number(code) === 31001 || /need[ _-]?login|auth.*expir|未登录|登录.*失效/i.test(msg));
  const kind = isShareTokenErr ? "share-token" : isAuthErr ? "auth" : status === 429 ? "rate-limit" : "upstream";
  const errMsg = isShareTokenErr ? "夸克分享凭证已失效" : isAuthErr ? "夸克无限登录状态失效，请检查 quarkcookie_novip.txt" : msg || `夸克上游请求失败 (HTTP ${status})`;
  const err = new Error(errMsg);
  err.kind = kind;
  err.statusCode = status >= 400 ? status : isAuthErr ? 401 : 502;
  err.bizStatus = Number.isFinite(bizStatus) ? bizStatus : void 0;
  err.providerCode = Number.isFinite(Number(code)) ? Number(code) : void 0;
  return err;
}
var quarkUnlimitedApi = {
  _cookie: "",
  _refreshPromise: null,
  _refreshCooldownUntil: 0,
  _lastFailedCookie: "",
  setCookie(cookie) {
    if (!cookie || typeof cookie !== "string") return "";
    this._cookie = normalizeCookie(cookie);
    LocalCache.set("quarkcookie_novip", this._cookie);
    return this._cookie;
  },
  getCookie() {
    return this._cookie || LocalCache.get("quarkcookie_novip") || LocalCache.get("quarkcookie") || "";
  },
  _hasDedicatedNoVipCookie() {
    return Boolean(this._cookie || LocalCache.get("quarkcookie_novip"));
  },
  _mergeSetCookie(respHeaders, expectedCookie, reqHost) {
    if (!respHeaders || typeof respHeaders !== "object") return;
    const rawSetCookie = respHeaders["set-cookie"] || respHeaders["Set-Cookie"];
    if (!rawSetCookie) return;
    const updates = /* @__PURE__ */ new Map();
    const lines = Array.isArray(rawSetCookie) ? rawSetCookie : [rawSetCookie];
    for (const line of lines) {
      const parts = String(line).split(";");
      const kvMatch = /^(__(?:puus|pus))=([^;]*)$/.exec(parts[0].trim());
      if (!kvMatch || !kvMatch[2]) continue;
      const domainPart = parts.slice(1).map((seg) => /^\s*domain=(.+)$/i.exec(seg)?.[1]?.trim().replace(/^\./, "").toLowerCase()).find(Boolean);
      if (domainPart && domainPart !== reqHost && domainPart !== "quark.cn") continue;
      updates.set(kvMatch[1], kvMatch[2]);
    }
    if (!updates.size) return;
    const current = this.getCookie();
    if (current !== expectedCookie) return;
    const map = parseCookieMap(current);
    for (const [k, v] of updates) {
      map.set(k, v);
    }
    const merged = stringifyCookieMap(map);
    if (merged && merged !== current && this._hasDedicatedNoVipCookie()) {
      this._cookie = merged;
      LocalCache.set("quarkcookie_novip", merged);
      mylog("【夸克无限】已从 Set-Cookie 自动同步最新凭证");
    }
  },
  async _refreshCookie(failedCookie) {
    const current = this.getCookie();
    if (failedCookie !== void 0 && normalizeCookie(failedCookie) !== normalizeCookie(current) && current) {
      return true;
    }
    if (this._refreshPromise) {
      return this._refreshPromise;
    }
    if (!current || current === this._lastFailedCookie && Date.now() < this._refreshCooldownUntil) {
      return false;
    }
    const baseCookie = current;
    this._refreshPromise = (async () => {
      const map = parseCookieMap(baseCookie);
      const oldPuus = map.get("__puus") || "";
      map.delete("__puus");
      const refreshUrl = "https://drive.quark.cn/1/clouddrive/config?pr=ucpro&fr=pc";
      const resp = await http(refreshUrl, {
        method: "get",
        headers: {
          "User-Agent": QUARK_PC_UA,
          "Referer": QUARK_REFERER,
          "Cookie": stringifyCookieMap(map)
        },
        timeout: 8e3
      });
      const status = Number(resp?.code !== void 0 && resp?.code !== "" ? resp.code : resp?.status) || 502;
      const rawContent = resp?.content ?? resp?.data ?? resp;
      const data = typeof rawContent === "string" ? safeJsonParse(rawContent) : rawContent;
      this._mergeSetCookie(resp?.headers, baseCookie, "drive.quark.cn");
      const err = classifyQuarkError(status, data);
      if (err) {
        mylog(`【夸克无限】刷新凭证失败: ${err.message}`);
        return false;
      }
      const newPuus = parseCookieMap(this.getCookie()).get("__puus") || "";
      const changed = Boolean(newPuus && newPuus !== oldPuus);
      mylog(`【夸克无限】刷新凭证完成 changed=${changed}`);
      return changed;
    })().catch((e) => {
      mylog(`【夸克无限】刷新凭证异常: ${e?.message || e}`);
      return false;
    }).finally(() => {
      this._refreshPromise = null;
      this._refreshCooldownUntil = Date.now() + 3e4;
      this._lastFailedCookie = this.getCookie();
    });
    return this._refreshPromise;
  },
  async _request(url, { method = "get", data, headers = {}, timeout = 1e4, retryAuth = false, download = false } = {}) {
    const ck = this.getCookie();
    const hostMatch = /^https?:\/\/([^/]+)/i.exec(url);
    const reqHost = hostMatch ? hostMatch[1].toLowerCase() : "drive-pc.quark.cn";
    const reqHeaders = {
      "User-Agent": QUARK_PC_UA,
      "Referer": QUARK_REFERER,
      ...headers,
      "Cookie": ck
    };
    const httpOpts = {
      method,
      headers: reqHeaders,
      timeout
    };
    if (method.toLowerCase() === "post" && data !== void 0) {
      httpOpts.postType = "json";
      httpOpts.data = data;
      if (!reqHeaders["Content-Type"]) {
        reqHeaders["Content-Type"] = "application/json; charset=utf-8";
      }
    }
    const resp = await http(url, httpOpts);
    if (!resp) {
      const netErr = new Error(`夸克无限网络响应为空: ${url}`);
      netErr.kind = "transport";
      throw netErr;
    }
    const status = Number(resp?.code !== void 0 && resp?.code !== "" ? resp.code : resp?.status) || 502;
    const rawContent = resp?.content !== void 0 ? resp.content : resp;
    const parsed = typeof rawContent === "string" ? safeJsonParse(rawContent) : rawContent;
    this._mergeSetCookie(resp?.headers, ck, reqHost);
    const err = classifyQuarkError(status, parsed);
    if (!err) {
      return { status, data: parsed, headers: resp?.headers || {} };
    }
    const isDownload403Or412 = [status, err.bizStatus].some((s) => s === 403 || s === 412);
    if (retryAuth && (err.kind === "auth" || download && err.kind !== "share-token" && isDownload403Or412)) {
      const refreshed = await this._refreshCookie(ck);
      if (refreshed) {
        return this._request(url, { method, data, headers, timeout, retryAuth: false, download });
      }
    }
    throw err;
  },
  async _acquireDlToken() {
    const now = Date.now();
    try {
      const res = await this._request(
        "https://drive-social-api.quark.cn/1/clouddrive/chat/conv/file/acquire_dl_token?pr=ucpro&fr=pc&sys=darwin&ve=3.19",
        {
          method: "post",
          data: {
            conversation_id: `300000${now}`,
            conversation_type: 3,
            msg_id: `${now}000`
          },
          timeout: 6e3,
          retryAuth: true,
          download: true
        }
      );
      const token = res?.data?.data?.token || res?.data?.token || res?.data?.data?.dl_token || "";
      if (token) {
        mylog("【夸克无限】成功获取 dl_token");
      } else {
        mylog(`【夸克无限】acquire_dl_token 未返回 token: ${JSON.stringify(res?.data)}`);
      }
      return token;
    } catch (e) {
      mylog(`【夸克无限】获取 dl_token 异常: ${e?.message || e}`);
      return "";
    }
  },
  async _refreshShareToken(shareId, passcode = "") {
    if (!shareId) return "";
    try {
      const res = await this._request(
        "https://drive-pc.quark.cn/1/clouddrive/share/sharepage/token?pr=ucpro&fr=pc",
        {
          method: "post",
          data: {
            pwd_id: shareId,
            passcode: passcode || ""
          },
          timeout: 8e3,
          retryAuth: true
        }
      );
      return res?.data?.data?.stoken || "";
    } catch (e) {
      mylog(`【夸克无限】刷新分享 stoken 失败: ${e?.message || e}`);
      return "";
    }
  },
  async _fetchDownloadUrl(info, stoken, dlToken, allowRetryShare = true) {
    const postData = {
      fids: [info.fid],
      fids_token: [info.share_fid_token || ""],
      pwd_id: info.shareId || "",
      stoken: stoken || "",
      speedup_session: "",
      ...dlToken ? { token: dlToken } : {}
    };
    const downloadEndpoints = [
      "https://drive-pc.quark.cn/1/clouddrive/file/download?pr=ucpro&fr=pc",
      "https://drive-h.quark.cn/1/clouddrive/share/sharepage/download?pr=ucpro&fr=pc",
      "https://drive-pc.quark.cn/1/clouddrive/share/sharepage/download?pr=ucpro&fr=pc"
    ];
    let lastErrorMsg = "";
    for (const endpoint of downloadEndpoints) {
      try {
        mylog(`【夸克无限】请求免转存下载接口: ${endpoint}`);
        const res = await this._request(endpoint, {
          method: "post",
          data: postData,
          timeout: 1e4,
          retryAuth: true,
          download: true
        });
        const dlUrl = res?.data?.data?.[0]?.download_url || res?.data?.download_url || res?.data?.data?.download_url || "";
        if (/^https?:\/\//i.test(dlUrl)) {
          return dlUrl;
        }
        lastErrorMsg = res?.data?.message || res?.data?.msg || JSON.stringify(res?.data);
        mylog(`【夸克无限】接口 ${endpoint} 未返回有效 download_url: ${lastErrorMsg}`);
      } catch (err) {
        lastErrorMsg = err?.message || String(err);
        if (err?.kind === "share-token" && allowRetryShare && info.shareId) {
          mylog("【夸克无限】检测到分享 stoken 失效，尝试自动刷新 stoken 重试");
          const freshStoken = await this._refreshShareToken(info.shareId, info.passcode || "");
          if (freshStoken && freshStoken !== stoken) {
            return this._fetchDownloadUrl(info, freshStoken, dlToken, false);
          }
        }
        mylog(`【夸克无限】接口 ${endpoint} 请求失败: ${lastErrorMsg}`);
      }
    }
    throw new Error(`夸克无限线路：获取下载直链失败 (${lastErrorMsg || "所有候选接口响应异常"})`);
  },
  async play(videoInfo) {
    const info = typeof videoInfo === "string" ? JSON.parse(videoInfo) : videoInfo;
    const ck = this.getCookie();
    if (!ck) {
      throw new Error("夸克无限线路：未配置 quarkcookie_novip.txt 或 quarkcookie.txt");
    }
    if (!info?.fid || !info?.share_fid_token) {
      throw new Error("夸克无限线路：缺少 fid 或 share_fid_token");
    }
    mylog(`【夸克无限】开始获取免转存直链 fid=${info.fid}`);
    let stoken = info.stoken || "";
    if (!stoken && info.shareId) {
      stoken = await this._refreshShareToken(info.shareId, info.passcode || "");
    }
    const dlToken = await this._acquireDlToken();
    const dlUrl = await this._fetchDownloadUrl(info, stoken, dlToken, true);
    mylog("【夸克无限】成功获取免转存直链");
    const playHeader = {
      "User-Agent": QUARK_PC_UA,
      "Cookie": this.getCookie(),
      "Referer": QUARK_REFERER,
      "X-Multi-Thread": "16"
    };
    return JSON.stringify({ parse: 0, url: dlUrl, header: playHeader });
  }
};
var quarkUnlimitedApi_default = quarkUnlimitedApi;

// ok影视js源/my/release/lib/quarkApi.js
var CacheFolder = "ftv-cache";
var mylog2 = getMylog("夸克API");
var UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36";
function toQuery(obj) {
  let arr = [];
  for (let k in obj) {
    if (obj[k] !== void 0 && obj[k] !== null) {
      arr.push(k + "=" + encodeURIComponent(obj[k]));
    }
  }
  return arr.join("&");
}
async function safeReq(url, options = {}) {
  const response = await http(url, {
    method: "get",
    ...options,
    headers: {
      "User-Agent": UA,
      ...options.headers || {}
    }
  });
  if (!response) {
    throw new Error(`夸克网盘网络响应为空: ${url}`);
  }
  let content = safeJsonParse(response.content || response);
  const statusCode = response.code !== void 0 && response.code !== "" ? Number(response.code) || response.code : response.status || 200;
  if (statusCode === 401 || content?.status === 401 || content?.code === 401) {
    throw new Error("夸克网盘：Cookie 已失效 (401)，请重新登录");
  }
  return {
    status: statusCode,
    code: statusCode,
    headers: response.headers || {},
    data: content
  };
}
function getBestPlayUrl(videoList) {
  if (!Array.isArray(videoList) || videoList.length === 0) return null;
  const priority = ["4k", "2k", "super", "high", "normal", "low"];
  for (const res of priority) {
    const target = videoList.find((v) => v.resolution === res && v.video_info?.url);
    if (target) {
      return {
        resolution: target.resolution,
        url: target.video_info.url
      };
    }
  }
  const fallback = videoList.find((v) => v.video_info?.url);
  return fallback ? { resolution: fallback.resolution, url: fallback.video_info.url } : null;
}
function pruneQuarkCookie(cookieStr) {
  if (!cookieStr) return "";
  const keepKeys = ["__puus", "_UP_A4A_VT_", "ctoken", "tfstk"];
  const cookieMap = /* @__PURE__ */ new Map();
  const items = cookieStr.split(";");
  for (const item of items) {
    const [rawKey, ...valParts] = item.trim().split("=");
    if (!rawKey) continue;
    const key = rawKey.trim();
    const value = valParts.join("=").trim();
    const isAttribute = /^(path|domain|expires|max-age|samesite|secure|httponly)$/i.test(key);
    if (keepKeys.includes(key) || !isAttribute && value) {
      cookieMap.set(key, value);
    }
  }
  return Array.from(cookieMap.entries()).map(([k, v]) => `${k}=${v}`).join("; ");
}
async function refreshQuarkPuusDirectly(currentCookie) {
  if (!currentCookie) return "";
  const refreshUrl = `https://drive-pc.quark.cn/1/clouddrive/devices/ever_login?pr=ucpro&fr=pc&uc_param_str=&device_platform=PC_APP`;
  const resObj = await safeReq(refreshUrl, {
    method: "GET",
    headers: {
      "User-Agent": UA,
      "Cookie": currentCookie,
      "Referer": "https://pan.quark.cn/"
    }
  });
  if (!resObj) return pruneQuarkCookie(currentCookie);
  if (resObj.data && resObj.data.status === 401) {
    mylog2("❌ Cookie 已彻底失效 (401)");
    return "";
  }
  const resHeaders = resObj.headers || {};
  const setCookieHeader = resHeaders["set-cookie"] || resHeaders["Set-Cookie"] || "";
  let workingCookie = currentCookie;
  if (setCookieHeader) {
    const cookiesToProcess = Array.isArray(setCookieHeader) ? setCookieHeader : [setCookieHeader];
    cookiesToProcess.forEach((cookieLine) => {
      const match = cookieLine.match(/__puus=([^;]+)/);
      if (match && match[1]) {
        const newPuus = match[1];
        const currentPuusMatch = workingCookie.match(/__puus=([^;]+)/);
        const currentPuus = currentPuusMatch ? currentPuusMatch[1] : "";
        if (newPuus !== currentPuus) {
          mylog2(`🎉 成功换取新 __puus`);
          const regex = new RegExp(`(__puus=)[^;]*`);
          workingCookie = regex.test(workingCookie) ? workingCookie.replace(regex, `$1${newPuus}`) : `${workingCookie}; __puus=${newPuus}`;
        }
      }
    });
  }
  return pruneQuarkCookie(workingCookie);
}
var quarkApi = {
  // ---------------- 全局配置开关 ----------------
  // false: 默认值，只展示 4K/最高画质（线路简洁，加载速度快）
  // true : 开启全画质线路展示（4K, 2K, 1080P, 720P, 标清）
  ENABLE_ALL_RESOLUTIONS: false,
  // ----------------------------------------------
  _cookie: "",
  _lastRefreshTime: 0,
  _refreshInterval: 15 * 60 * 1e3,
  host: "https://pan.quark.cn/",
  ua: UA,
  resNameMap: {
    "4k": "4K",
    "super": "超清",
    "high": "高清",
    "low": "标清"
  },
  buildProxyImgUrl(imgUrl, siteKey = "我的网盘") {
    if (!imgUrl) return "";
    return buildJsProxyUrl({ url: imgUrl }, siteKey);
  },
  async proxyImg(params) {
    const targetUrl = params?.url || "";
    if (!targetUrl) return [400, "text/plain", "missing url"];
    try {
      const headers = await this.getHeaders();
      const res = await http(targetUrl, {
        method: "GET",
        headers,
        buffer: 2
      });
      const ct = res?.headers?.["content-type"] || "image/jpeg";
      return [res?.code || 200, ct, res?.content || "", {}, 1];
    } catch (e) {
      return [500, "text/plain", e.message || "proxy error"];
    }
  },
  isQuarkShareLink(url) {
    if (typeof url !== "string" || !url.trim()) return false;
    return /pan\.quark\.cn\/s\/[a-zA-Z0-9]+/i.test(url.trim());
  },
  isShareLink(url) {
    return this.isQuarkShareLink(url);
  },
  async pushDetail(quarkLinks, customVod = {}) {
    const links = Array.isArray(quarkLinks) ? quarkLinks : [quarkLinks];
    const playInfo = await this.detail_getVodPlayInfo_fromShareLinks(links);
    if (!playInfo) return JSON.stringify({ list: [] });
    const vod = {
      ...playInfo,
      ...customVod,
      vod_play_from: playInfo.vod_play_from || customVod.vod_play_from || "",
      vod_play_url: playInfo.vod_play_url || customVod.vod_play_url || "",
      vod_content: [customVod.vod_content, playInfo.vod_content].filter(Boolean).join("\n")
    };
    return JSON.stringify({ list: [vod] });
  },
  async setNoVipCookie(noVipCookie) {
    return quarkUnlimitedApi_default.setCookie(noVipCookie);
  },
  getNoVipCookie() {
    return quarkUnlimitedApi_default.getCookie();
  },
  async play(videoInfo, flag = "") {
    const info = typeof videoInfo === "string" ? JSON.parse(videoInfo) : videoInfo;
    if (info?.mode === "unlimited" || String(flag).includes("无限")) {
      try {
        return await quarkUnlimitedApi_default.play(info);
      } catch (e) {
        mylog2(`【夸克无限】免转存获取失败，自动回退转存播放: ${e?.message || e}`);
      }
    }
    return await this.playQuarkVideoFromDetailVideoInfo(videoInfo);
  },
  // 详情页
  async detail_getVodPlayInfo_fromShareLinks(quarkLinks) {
    let result = {
      vod_name: "",
      vod_play_from: "",
      vod_play_url: "",
      vod_content: ""
    };
    let playFromList = [];
    let playUrlList = [];
    let movieName = "";
    let linkandStokens = await this.batchCheckValidShareLinks(quarkLinks);
    mylog2({ linkandStokens });
    if (linkandStokens.length == 0) {
      return;
    }
    quarkLinks = linkandStokens.map((i) => i.link);
    mylog2("【详情页】开始并发处理有效quarkLinks:", JSON.stringify(quarkLinks));
    const shareResults = await Promise.all(
      quarkLinks.map(async (shareLink, i) => {
        mylog2(`【处理链接 ${i + 1}/${quarkLinks.length}】: ${shareLink}`);
        const { shareId } = extractQuarkShareInfo(shareLink);
        const stoken = linkandStokens?.[i]?.stoken;
        if (!shareId || !stoken) return null;
        try {
          const shareVideoInfo = await quarkApi.getShareDetail(shareId, stoken);
          return { i, shareLink, shareVideoInfo };
        } catch (e) {
          mylog2(`【处理链接 ${i + 1} 失败】: ${shareLink}`, e?.message || e);
          return null;
        }
      })
    );
    for (const item of shareResults) {
      if (!item) continue;
      const { i, shareLink, shareVideoInfo } = item;
      if (!movieName) {
        movieName = shareVideoInfo?.movieName || "未知视频";
      }
      const videos = shareVideoInfo?.list;
      if (videos && videos.length > 0) {
        result.vod_content += shareLink + "\n";
        const sortedVideos = sortVideoList(videos);
        const resolutions = this.ENABLE_ALL_RESOLUTIONS ? Object.keys(this.resNameMap) : ["4k"];
        for (const resKey of resolutions) {
          let currentResUrls = [];
          for (const v of sortedVideos) {
            let videoInfoObj = {
              fid: v.fid,
              share_fid_token: v.share_fid_token,
              pdir_fid: v.pdir_fid,
              shareId: v.shareId,
              stoken: v.stoken
            };
            if (this.ENABLE_ALL_RESOLUTIONS) {
              videoInfoObj.res = resKey;
            }
            let videoInfoStr = JSON.stringify(videoInfoObj);
            const videoName = formatVideoName(v.file_name, v.size);
            currentResUrls.push(`${videoName}$${videoInfoStr}`);
          }
          if (currentResUrls.length > 0) {
            playUrlList.push(currentResUrls.join("#"));
            const basePrefix = quarkLinks.length > 1 ? `夸克#${i + 1}` : "夸克";
            const countTag = `(${sortedVideos.length})`;
            const resLabel = this.ENABLE_ALL_RESOLUTIONS ? `-${this.resNameMap[resKey]}` : "";
            const playFromTag = `${basePrefix} ${countTag}${resLabel}`;
            playFromList.push(playFromTag);
            mylog2(`画质线路生成] 标签: "${playFromTag}", 包含资源数: ${currentResUrls.length}`);
            if (!this.ENABLE_ALL_RESOLUTIONS && this.getNoVipCookie()) {
              const unlimitedUrls = sortedVideos.map((v) => {
                const uObj = {
                  fid: v.fid,
                  share_fid_token: v.share_fid_token,
                  pdir_fid: v.pdir_fid,
                  shareId: v.shareId,
                  stoken: v.stoken,
                  mode: "unlimited"
                };
                return `${formatVideoName(v.file_name, v.size)}$${JSON.stringify(uObj)}`;
              });
              const unlimitedTag = `${quarkLinks.length > 1 ? `夸克(无限)#${i + 1}` : "夸克(无限)"} ${countTag}`;
              playFromList.push(unlimitedTag);
              playUrlList.push(unlimitedUrls.join("#"));
            }
          }
        }
      }
    }
    result = {
      ...result,
      vod_name: movieName || "夸克视频",
      vod_play_from: playFromList.join("$$$"),
      vod_play_url: playUrlList.join("$$$")
    };
    return result;
  },
  async playQuarkVideoFromDetailVideoInfo(videoInfo) {
    const info = typeof videoInfo === "string" ? JSON.parse(videoInfo) : videoInfo;
    if (info?.mode === "unlimited") {
      try {
        return await quarkUnlimitedApi_default.play(info);
      } catch (e) {
        mylog2(`【夸克无限】免转存获取失败，自动回退转存播放: ${e?.message || e}`);
      }
    }
    const finalResolution = info?.res || info?.resolution || info?.video_max_resolution || "4k";
    const cacheFolderFid = this._cacheFolderFid || (this._cacheFolderFid = await quarkApi.createFolder(CacheFolder));
    const newFid = await quarkApi.save({
      fid: info.fid,
      share_fid_token: info.share_fid_token,
      pdir_fid: info.pdir_fid || "0",
      shareId: info.shareId,
      stoken: info.stoken,
      to_pdir_fid: cacheFolderFid
    });
    mylog2(`【转存成功】新 FID: ${newFid} | 目标分辨率: ${finalResolution}`);
    const allUrls = await quarkApi.getPlayUrl(newFid);
    if (!allUrls || allUrls.length === 0) {
      throw new Error("夸克网盘：获取播放链接失败,allUrls 为空");
    }
    let targetVideo = allUrls?.find((v) => v.resolution === finalResolution && v.video_info?.url);
    let playUrl = targetVideo?.video_info?.url || allUrls[0]?.video_info?.url;
    if (!playUrl) {
      throw new Error("夸克网盘：直链获取失败");
    }
    const header = {
      "User-Agent": quarkApi.ua,
      "Cookie": await quarkApi.getCookie(),
      "Referer": "https://pan.quark.cn/"
    };
    return JSON.stringify({ parse: 0, url: playUrl, header });
  },
  async playQuarkVideoFromMyFid(myFid, useProxy = true) {
    if (!myFid || typeof myFid !== "string") {
      throw new Error("无效的 FID 参数");
    }
    const allUrls = await quarkApi.getPlayUrl(myFid);
    let targetVideo = getBestPlayUrl(allUrls);
    const playUrl = targetVideo?.url || "";
    if (!playUrl) {
      throw new Error("直连获取失败，可能是 Cookie 过期或网络问题");
    }
    const header = await quarkApi.getHeaders();
    mylog2("playQuarkVideoFromMyFid playUrl ", playUrl);
    if (!useProxy) return { url: playUrl, header };
    return JSON.stringify({ parse: 0, url: playUrl, header });
  },
  /**
      * 内部方法：统一更新内存与本地持久化缓存（仅保留必要字段）
      */
  setlocalCookie(updatedCookie) {
    const cleanCookie = pruneQuarkCookie(updatedCookie);
    this._cookie = cleanCookie;
    if (cleanCookie) {
      LocalCache.set("quarkcookie", cleanCookie);
      LocalCache.set("quarkcookie_at", String(this._lastRefreshTime || Date.now()));
    } else {
      LocalCache.set("quarkcookie", "");
      LocalCache.set("quarkcookie_at", "0");
      this._lastRefreshTime = 0;
      mylog2(`🧹 Cookie 已清空`);
    }
  },
  /**
   * 外部配置/更新入口：强制校验新配置并更新
   */
  async setCookie(configCookie) {
    mylog2("尝试设置/更新配置 Cookie...");
    let targetCookie = "";
    const cachedCk = LocalCache.get("quarkcookie");
    const cachedAt = Number(LocalCache.get("quarkcookie_at") || 0);
    if (configCookie && cachedCk && pruneQuarkCookie(configCookie) === cachedCk && Date.now() - cachedAt < this._refreshInterval) {
      this._cookie = cachedCk;
      this._lastRefreshTime = cachedAt;
      mylog2("⚡ 配置未变且本地缓存仍在有效窗口内，跳过 puus 刷新");
      return;
    }
    if (configCookie) {
      targetCookie = await refreshQuarkPuusDirectly(configCookie);
    }
    if (!targetCookie) {
      const localCk = LocalCache.get("quarkcookie");
      if (localCk && localCk !== configCookie) {
        mylog2("传入的 Cookie 无效，尝试回退使用本地缓存...");
        targetCookie = await refreshQuarkPuusDirectly(localCk);
      }
    }
    if (targetCookie) {
      this._lastRefreshTime = Date.now();
      this.setlocalCookie(targetCookie);
      mylog2("✅ Cookie 已成功配置并生效:", targetCookie);
    } else {
      this.setlocalCookie("");
      mylog2("❌ 警告：无法获取有效的 Cookie，请检查配置或重新登录！");
    }
  },
  /**
   * 获取最新可用 Cookie（带 15 分钟节流，防频繁发网络请求触发风控）
   */
  async getCookie() {
    let ck = this._cookie || LocalCache.get("quarkcookie");
    if (!ck) {
      mylog2("⚠️ 内存与本地缓存中均无 Cookie");
      return "";
    }
    const now = Date.now();
    if (this._cookie && now - this._lastRefreshTime < this._refreshInterval) {
      return this._cookie;
    }
    const cachedAt = Number(LocalCache.get("quarkcookie_at") || 0);
    if (!this._cookie && ck && now - cachedAt < this._refreshInterval) {
      this._cookie = ck;
      this._lastRefreshTime = cachedAt;
      mylog2("⚡ 命中本地 Cookie 快照，跳过 puus 刷新");
      return ck;
    }
    const validCk = await refreshQuarkPuusDirectly(ck);
    if (validCk) {
      this._lastRefreshTime = now;
      if (validCk !== this._cookie) {
        this.setlocalCookie(validCk);
      }
      return validCk;
    } else {
      this.setlocalCookie("");
      return "";
    }
  },
  async getHeaders() {
    return {
      "User-Agent": this.ua,
      "Cookie": await this.getCookie(),
      "Referer": `${this.host}`
    };
  },
  async checkCookie() {
    const ck = await this.getCookie();
    if (!ck) return { valid: false, msg: "未配置或 Cookie 已失效(401)" };
    try {
      const url = `https://drive-pc.quark.cn/1/clouddrive/member?pr=ucpro&fr=pc&uc_param_str=&fetch_subscribe=true&_ch=home&fetch_identity=true`;
      const resObj = await safeReq(url, { method: "GET", headers: await this.getHeaders() });
      if (resObj?.data?.status === 401 || resObj?.data?.code === 401) {
        return { valid: false, msg: "Cookie 已失效 (401)" };
      }
      return { valid: true, msg: "有效" };
    } catch (e) {
      return { valid: false, msg: e.message || "校验失败" };
    }
  },
  async getvip() {
    if (!quarkApi._cookie) return "";
    const url = `https://drive-pc.quark.cn/1/clouddrive/member?pr=ucpro&fr=pc&uc_param_str=&fetch_subscribe=true&_ch=home&fetch_identity=true`;
    const resObj = await safeReq(url, {
      method: "GET",
      headers: await quarkApi.getHeaders()
    });
    return resObj?.data?.data?.member_type || "";
  },
  async getstoken(shareLink) {
    const { shareId, password = "" } = extractQuarkShareInfo(shareLink);
    if (!shareId) return { stoken: "", msg: "未找到有效的 shareId" };
    let tokenUrl = `https://drive-h.quark.cn/1/clouddrive/share/sharepage/token?pr=ucpro&fr=pc&uc_param_str=`;
    const postData = { "pwd_id": shareId, "passcode": password };
    const headers = await quarkApi.getHeaders();
    let resObj = await safeReq(tokenUrl, {
      method: "POST",
      headers,
      data: postData
    });
    const tokenData = resObj?.data;
    let stoken = tokenData?.data?.stoken || "";
    return {
      stoken,
      msg: tokenData?.message || ""
    };
  },
  async checkIfExitTargetFolder(folderName = "ftv-cache", pdirFid = "0") {
    const url = `https://drive-pc.quark.cn/1/clouddrive/file/sort?pr=ucpro&fr=pc&uc_param_str=&pdir_fid=0&_page=1&_size=50&_fetch_total=1&_fetch_sub_dirs=0&_sort=file_type:asc,updated_at:desc&fetch_all_file=1&fetch_risk_file_name=1`;
    let resObj = await safeReq(url, { method: "GET", headers: await quarkApi.getHeaders() });
    const list = resObj?.data?.data?.list || [];
    const targetFolder = list.find((item) => item.dir && item.file_name === folderName);
    return targetFolder ? targetFolder.fid : "";
  },
  async createFolder(folderName, pdirFid = "0") {
    const fid = await quarkApi.checkIfExitTargetFolder(folderName, pdirFid);
    if (fid) {
      mylog2(` 删除已存在的文件夹: ${folderName}`);
      await this.delete([fid]);
    }
    let url = `https://drive-pc.quark.cn/1/clouddrive/file?pr=ucpro&fr=pc&uc_param_str=`;
    let postData = {
      "pdir_fid": pdirFid,
      "file_name": folderName,
      "dir_path": "",
      "dir_init_lock": false
    };
    let resObj = await safeReq(url, { method: "POST", headers: await quarkApi.getHeaders(), data: postData });
    const resData = resObj?.data;
    if (resData?.status === 200 && resData?.code === 0 && resData?.data) {
      return resData.data.fid;
    }
    throw new Error(`夸克网盘创建文件夹失败: ${resData?.message || "未知错误"}`);
  },
  async getFolderFilesFidList(folderName = "ftv-cache") {
    const folderFid = await quarkApi.checkIfExitTargetFolder(folderName);
    if (folderFid) {
      const url = `https://drive-pc.quark.cn/1/clouddrive/file/sort?pr=ucpro&fr=pc&uc_param_str=&pdir_fid=${folderFid}&_page=1&_size=50&_fetch_total=1&_fetch_sub_dirs=0&_sort=file_type:asc,updated_at:desc&fetch_all_file=1&fetch_risk_file_name=1`;
      let resObj = await safeReq(url, { method: "GET", headers: await quarkApi.getHeaders() });
      let list = resObj?.data?.data?.list || [];
      return list.map((i) => ({ file_name: i.file_name, fid: i.fid, dir: i.dir }));
    }
    return [];
  },
  async getMyRootQuarkFiles(folderFid = "0", page = 1, size = 50) {
    if (!folderFid) return [];
    const url = `https://drive-pc.quark.cn/1/clouddrive/file/sort?pr=ucpro&fr=pc&uc_param_str=&pdir_fid=${folderFid}&_page=${page}&_size=${size}&_fetch_total=1&_fetch_sub_dirs=0&_sort=file_type:asc,updated_at:desc&fetch_all_file=1&fetch_risk_file_name=1`;
    let resObj = await safeReq(url, { method: "GET", headers: await quarkApi.getHeaders() });
    const resData = resObj?.data;
    if (resData && resData.status !== 200 && resData.message) {
      throw new Error(`夸克网盘获取文件失败: ${resData.message}`);
    }
    return resData?.data?.list || [];
  },
  async delete(filelist) {
    if (!Array.isArray(filelist) || filelist.length === 0) return false;
    let url = `https://drive-pc.quark.cn/1/clouddrive/file/delete?pr=ucpro&fr=pc&uc_param_str=`;
    let postData = { "action_type": 2, "filelist": filelist, "exclude_fids": [] };
    let resObj = await safeReq(url, { method: "POST", headers: await quarkApi.getHeaders(), data: postData });
    const resData = resObj?.data;
    return resData?.status === 200 && resData?.code === 0;
  },
  async getShareDetail(shareId, stoken) {
    const back = { movieName: "", list: [] };
    const buildUrl = (targetFid) => {
      let params = {
        "pr": "ucpro",
        "fr": "pc",
        "uc_param_str": "",
        "ver": "2",
        "pwd_id": shareId,
        "stoken": stoken,
        "pdir_fid": targetFid,
        "force": "0",
        "_page": "1",
        "_size": "200",
        "_sort": "file_type:asc,file_name:asc"
      };
      return `https://drive-h.quark.cn/1/clouddrive/share/sharepage/detail?${toQuery(params)}`;
    };
    const folderWorker = async (currentFid, queue) => {
      let url = buildUrl(currentFid);
      let resObj = await safeReq(url, { method: "GET", headers: await quarkApi.getHeaders() });
      const resData = resObj?.data;
      if (!resData || resData.status !== 200 || resData.code !== 0) {
        throw new Error(resData?.message || resData?.msg || "获取分享详情失败");
      }
      let items = resData.data?.list || [];
      for (let item of items) {
        if (item.dir) {
          if (!back.movieName || currentFid === "0") {
            back.movieName = item.file_name;
          }
          queue.push(item.fid);
        } else {
          if (isVideoOrMusic(item.file_name)) {
            const videoItem = {
              fid: item.fid,
              file_name: item.file_name,
              pdir_fid: item.pdir_fid,
              size: item.size,
              share_fid_token: item.share_fid_token || "",
              video_max_resolution: item.video_max_resolution || "4k",
              dir: false,
              file: true,
              shareId,
              stoken
            };
            back.list.push(videoItem);
          }
        }
      }
      return false;
    };
    let folderQueue = ["0"];
    mylog2(`【getShareDetail】启动并发队列扫描...`);
    await limitConcurrencyQueue(folderQueue, folderWorker);
    if (back.movieName === "" && back.list.length > 0) {
      back.movieName = back.list[0].file_name.replace(/\.(mp4|mkv|flv|avi|mov|m3u8)$/i, "");
      mylog2(`【getShareDetail】未匹配到目录名，由首个视频名推导影片名: ${back.movieName}`);
    }
    mylog2(`【getShareDetail】扫描结束 | 推荐影片名: "${back.movieName}" | 提取视频总数: ${back.list.length}`);
    return back;
  },
  async save(options) {
    let url = `https://drive-h.quark.cn/1/clouddrive/share/sharepage/save?pr=ucpro&fr=pc&uc_param_str=`;
    const { fid, share_fid_token, pdir_fid, shareId, stoken, to_pdir_fid = "0" } = options;
    let postData = { "fid_list": [fid], "fid_token_list": [share_fid_token], "pdir_fid": pdir_fid, "pwd_id": shareId, "scene": "link", "stoken": stoken, "to_pdir_fid": to_pdir_fid };
    let resObj = await safeReq(url, { method: "POST", headers: await quarkApi.getHeaders(), data: postData });
    mylog2(`【save】转存响应: ${JSON.stringify(resObj)}`);
    const resData = resObj?.data;
    if (resData?.code === 0 && resData?.data) {
      let taskResp = resData.data.task_resp;
      if (taskResp?.code === 0 && taskResp?.data) {
        let innerData = taskResp.data;
        let saveAsFids = innerData.save_as?.save_as_top_fids || innerData.save_as?.save_as_select_top_fids || [];
        if (saveAsFids.length > 0) {
          return saveAsFids[0];
        }
      }
    }
    throw new Error(`夸克网盘转存失败: ${resData?.message || "未知错误"}`);
  },
  async getPlayUrl(myFid) {
    let url = `https://drive-pc.quark.cn/1/clouddrive/file/v2/play?pr=ucpro&fr=pc&uc_param_str=`;
    let postData = { fid: myFid, resolutions: "normal,low,high,super,2k,4k", supports: "fmp4" };
    let resObj = await safeReq(url, { method: "POST", headers: await quarkApi.getHeaders(), data: postData });
    const resData = resObj?.data;
    if (resData?.status === 200 && resData?.code === 0 && resData?.data) {
      const videoList = resData.data.video_list || [];
      return videoList.map((item) => ({ ...item, file_name: resData.data.file_name }));
    }
    throw new Error(resData?.message || "获取播放链接失败");
  },
  async checkIfExitVideosFromShareLink(shareLink) {
    const { shareId } = extractQuarkShareInfo(shareLink);
    if (!shareId) return false;
    const { stoken } = await quarkApi.getstoken(shareLink);
    if (!stoken) return false;
    const buildUrl = (targetFid) => {
      let params = {
        "pr": "ucpro",
        "fr": "pc",
        "uc_param_str": "",
        "ver": "2",
        "pwd_id": shareId,
        "stoken": stoken,
        "pdir_fid": targetFid,
        "force": "0",
        "_page": "1",
        "_size": "200",
        "_sort": "file_type:asc,file_name:asc"
      };
      return `https://drive-h.quark.cn/1/clouddrive/share/sharepage/detail?${toQuery(params)}`;
    };
    const folderWorker = async (currentFid, queue) => {
      let url = buildUrl(currentFid);
      let resObj = await safeReq(url, { method: "GET", headers: await quarkApi.getHeaders() });
      const resData = resObj?.data;
      if (!resData || resData.status !== 200 || resData.code !== 0) return false;
      let items = resData.data?.list || [];
      for (let item of items) {
        if (item.dir) {
          queue.push(item.fid);
        } else if ((item.file_type + "").includes("video") || item.obj_category === "video") {
          return true;
        }
      }
      return false;
    };
    let folderQueue = ["0"];
    return await limitConcurrencyQueue(folderQueue, folderWorker);
  },
  async batchCheckValidShareLinks(shareLinks) {
    const promises = shareLinks.map(async (link) => {
      const { stoken, msg } = await quarkApi.getstoken(link);
      return { link, stoken, msg };
    });
    const results = await Promise.all(promises);
    mylog2("batchCheckValidShareLinks", results);
    let res = results.filter((item) => item?.stoken);
    if (res.length === 0) {
      throw new Error(results.findLast((item) => !item?.stoken)?.msg || "无有效的分享链接");
    }
    return res;
  }
};
function extractQuarkShareInfo(shareurl) {
  if (!shareurl) return { shareId: "", password: "" };
  const idMatch = shareurl.match(/\/s\/([^/?#]+)/);
  const shareId = idMatch ? idMatch[1] : "";
  let password = "";
  const pwdParamMatch = shareurl.match(/[?&]pwd=([a-zA-Z0-9]{4,6})(?=[&#]|$)/);
  if (pwdParamMatch) {
    password = pwdParamMatch[1];
  }
  return { shareId, password };
}
async function limitConcurrencyQueue(queue, workerFn, batchSize = 10, delay = 50) {
  while (queue.length > 0) {
    const batch = [];
    while (batch.length < batchSize && queue.length > 0) {
      batch.push(queue.shift());
    }
    const results = await Promise.all(
      batch.map((item) => workerFn(item, queue))
    );
    if (results.includes(true)) {
      return true;
    }
    if (queue.length > 0 && delay > 0) {
      await new Promise((resolve) => setTimeout(resolve, delay));
    }
  }
  return false;
}
var quarkApi_default = quarkApi;


// ===== 115/光鸭/百度 + Cookie 管理（chunk-OUS5TJMS_7_9lze.js）=====
// ok影视js源/my/release/lib/api115.js
var mylog = getMylog("115api");
var request = async (url, options = {}) => {
  let res = await http(url, {
    method: "get",
    ...options,
    headers: api.getHeaders(options.headers || {})
  });
  let data = safeJsonParse(res?.content);
  if (!data) {
    throw new Error("115网盘：响应解析失败，未能获取有效 JSON 数据");
  }
  if (data?.state === false || data?.error) {
    mylog(data);
    throw new Error(data.error || "115网盘请求失败");
  }
  return data;
};
var DEFAULT_USER_AGENT = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/125.0.0.0 Safari/537.36 115Browser/36.0.1 Chromium/125.0";
var api = {
  _cookie: "",
  _password: "",
  setPassword(pwd) {
    this._password = (pwd || "").toString().replace(/[\r\n]/g, "").trim();
    LocalCache.set("api115_password", this._password);
    if (this._password) {
      mylog("✅ 115 回收站安全密码已配置生效");
    }
  },
  getPassword() {
    if (!this._password) {
      this._password = LocalCache.get("api115_password") || "";
    }
    return this._password;
  },
  setCookie(newCookie) {
    this._cookie = (newCookie || "").replace(/[\r\n]/g, "").trim();
    LocalCache.set("api115_cookie", this._cookie);
    if (this._cookie) {
      mylog("✅ 115 Cookie 已配置生效:", this._cookie);
    }
  },
  getCookie() {
    if (!this._cookie) {
      this._cookie = LocalCache.get("api115_cookie") || "";
    }
    return this._cookie;
  },
  async checkCookie() {
    const cookie = this.getCookie();
    if (!cookie) return { valid: false, msg: "未配置 Cookie" };
    try {
      const url = `https://webapi.115.com/files?aid=1&cid=0&limit=1&format=json`;
      const res = await request(url, { method: "GET" });
      if (res?.state === false || res?.error) {
        return { valid: false, msg: res.error || "登录超时，请重新登录。" };
      }
      return { valid: true, msg: "有效" };
    } catch (err) {
      return { valid: false, msg: err.message || "Cookie 校验失败" };
    }
  },
  getHeaders(extraHeaders = {}) {
    return {
      "User-Agent": DEFAULT_USER_AGENT,
      "cookie": this.getCookie(),
      ...extraHeaders
    };
  },
  // 判断是否为有效的 115 网盘分享链接
  is115ShareLink(url) {
    if (typeof url !== "string" || !url.trim()) return false;
    const pattern = /^https?:\/\/(?:[a-zA-Z0-9-]+\.)*(?:115\.com|115cdn\.com|anxia\.com)\/s\/[a-zA-Z0-9]+(?:\?.*)?$/i;
    return pattern.test(url.trim());
  },
  /**
   * 妥善处理缓存文件夹与回收站的清理逻辑
   * @param {boolean} forceRecreate 是否强制清理旧文件夹并新建
   */
  async purgeAndGetCacheFolder(forceRecreate = true) {
    const folderName = "ftv-cache";
    let cacheFolderCid = await this.getCacheFolder();
    if (cacheFolderCid && forceRecreate) {
      try {
        mylog("正在删除旧 ftv-cache 缓存文件夹, CID:", cacheFolderCid);
        await this.delete(cacheFolderCid, "0");
        cacheFolderCid = null;
      } catch (delErr) {
        mylog("删除旧缓存文件夹遇到异常，跳过并尝试复用或重建:", delErr?.message || delErr);
      }
    }
    if (!cacheFolderCid) {
      mylog("正在新建全新的 ftv-cache 缓存文件夹...");
      const url = "https://webapi.115.com/files/add";
      const body = `pid=0&cname=${encodeURIComponent(folderName)}`;
      const h = this.getHeaders({ "Content-Type": "application/x-www-form-urlencoded" });
      const resJson = await request(url, {
        method: "post",
        headers: h,
        body
      });
      if (resJson?.error) {
        throw new Error(`创建缓存文件夹失败: ${resJson.error}`);
      }
      cacheFolderCid = resJson?.cid || "";
      mylog("全新 ftv-cache 创建成功, CID:", cacheFolderCid);
    }
    try {
      await this.cleanRecycleBinTarget(folderName);
    } catch (cleanErr) {
      mylog("清理回收站异常，忽略:", cleanErr?.message || cleanErr);
    }
    return cacheFolderCid;
  },
  /**
   * 彻底清空回收站中包含 targetName 的所有记录
   */
  async cleanRecycleBinTarget(targetName = "ftv-cache") {
    const rids = await this.getRecycleBinTargetRids(targetName);
    if (rids && rids.length > 0) {
      mylog(`查找到回收站待清理的 ${targetName} 记录共 ${rids.length} 条，发起精清...`);
      await this.clean(rids);
    } else {
      mylog("回收站无符合条件的废弃缓存文件夹");
    }
  },
  async getRecycleBinTargetRids(targetName = "ftv-cache") {
    const url = "https://webapi.115.com/rb?aid=7&cid=0&offset=0&limit=100&source=&format=json";
    const resJson = await request(url, {
      method: "GET",
      headers: this.getHeaders()
    });
    const list = resJson?.data || [];
    return list.filter((item) => item.file_name && item.file_name.includes(targetName)).map((item) => item.id);
  },
  async clean(rids = []) {
    try {
      const ridArray = typeof rids === "string" ? [rids] : rids;
      if (!ridArray || ridArray.length === 0) return;
      const url = `https://webapi.115.com/rb/clean`;
      const pwd = this.getPassword();
      const bodyParams = [];
      if (pwd) {
        bodyParams.push(`password=${encodeURIComponent(pwd)}`);
      }
      ridArray.forEach((rid, index) => {
        bodyParams.push(`rid[${index}]=${encodeURIComponent(rid)}`);
      });
      const body = bodyParams.join("&");
      const resJson = await request(url, {
        method: "post",
        headers: this.getHeaders({ "Content-Type": "application/x-www-form-urlencoded;charset=UTF-8" }),
        body
      });
      mylog("回收站精准清理结果:", resJson?.state ? "成功" : resJson?.error || "失败");
    } catch (e) {
      backErr(e);
    }
  },
  async delete(fids = [], fromFolderCid = "0") {
    try {
      const fidArray = Array.isArray(fids) ? fids : [fids];
      if (fidArray.length === 0) return;
      const url = `https://webapi.115.com/rb/delete`;
      const bodyParams = [`pid=${fromFolderCid}`, "ignore_warn=1", "format=json"];
      fidArray.forEach((fid, index) => {
        bodyParams.push(`fid[${index}]=${encodeURIComponent(fid)}`);
      });
      if (fidArray.length === 1) {
        bodyParams.push(`fid=${encodeURIComponent(fidArray[0])}`);
      }
      const body = bodyParams.join("&");
      const resJson = await request(url, {
        method: "post",
        headers: this.getHeaders({ "Content-Type": "application/x-www-form-urlencoded;charset=UTF-8" }),
        body
      });
      mylog("移入回收站动作完毕, 结果:", resJson?.state ? "成功" : resJson?.error || "失败");
    } catch (e) {
      mylog("移入回收站动作异常:", e?.message || e);
    }
  },
  /**
   * 处理多个/单个磁链链接
   */
  async detail_getVodPlayInfo_fromClink(clink = "") {
    mylog("【详情页】处理磁链:", clink);
    let links = [];
    if (Array.isArray(clink)) {
      links = clink;
    } else if (typeof clink === "string" && clink.trim()) {
      links = clink.split(/[\n,\s]+/).map((item) => item.trim()).filter(Boolean);
    }
    links = [...new Set(links.filter((l) => typeof l === "string" && l.length > 0))];
    if (links.length === 0) {
      return JSON.stringify({ list: [] });
    }
    const results = await Promise.all(
      links.map(async (link) => {
        const videos = await this.getLiXianVideoList(link) || [];
        return { link, videos };
      })
    );
    const validResults = results.filter((r) => r.videos && r.videos.length > 0);
    if (validResults.length === 0) {
      return JSON.stringify({ list: [] });
    }
    const isSingle = validResults.length === 1;
    const vodList = [];
    validResults.forEach(({ link, videos }, index) => {
      videos.sort((a, b) => (b.s || 0) - (a.s || 0));
      const movieName = videos[0].n || videos[0].shareName || "磁力视频";
      const playUrl = videos.map((video) => {
        const formattedSize = formatSize(video.s);
        const titleWithSize = `[${formattedSize}] ${video.n}`;
        const vodItem = JSON.stringify({
          fid: video.fid,
          n: video.n,
          pc: video.pc
        });
        return `${titleWithSize}$${vodItem}`;
      }).join("#");
      vodList.push({
        vod_name: movieName,
        vod_play_from: isSingle ? `115磁链(${videos.length}集)` : `115磁链-${index + 1}(${videos.length}集)`,
        vod_play_url: playUrl,
        vod_pic: "https://img.icons8.com/color/480/video-playlist.png",
        vod_content: link
      });
    });
    mylog("【详情页】磁链解析生成的 vod 列表:", vodList);
    return JSON.stringify({ list: vodList });
  },
  isShareLink(url) {
    return this.is115ShareLink(url);
  },
  async pushDetail(links, customVod = {}) {
    const list = Array.isArray(links) ? links : [links];
    const vodList = await this.detail_getVodPlayInfo_fromShareLinks(list, false);
    if (!Array.isArray(vodList) || vodList.length === 0) return JSON.stringify({ list: [] });
    const primary = vodList[0];
    const vod = {
      ...primary,
      ...customVod,
      vod_play_from: vodList.map((v) => v.vod_play_from).filter(Boolean).join("$$$"),
      vod_play_url: vodList.map((v) => v.vod_play_url).filter(Boolean).join("$$$"),
      vod_content: [customVod.vod_content, ...vodList.map((v) => v.vod_content)].filter(Boolean).join("\n")
    };
    return JSON.stringify({ list: [vod] });
  },
  async play(videoInfo, flag = "") {
    if (flag && flag.includes("115磁")) {
      return await this.playVideoFromMyNewFile(videoInfo);
    }
    return await this.playVideoFromDetailVideoInfo(videoInfo);
  },
  /**
    * 处理多个/单个分享链接，解析 115 网盘中的视频列表并生成 TVBox 格式的视频详情结构。
    * 
    * @async
    * @function detail_getVodPlayInfo_fromShareLinks
    * @param {string|string[]} [shareLink=''] - 需要解析的 115 分享链接，支持单条字符串（空格/换行/逗号分隔）或链接数组。
    * @param {boolean} [isFinal=true] - 控制返回格式：true 时返回封装好带有 `list` 的 JSON 字符串；false 时返回纯 `vodList` 数组。
       * @returns {Promise<string|Object[]>} 返回 JSON 字符串（当 isFinal 为 true 时）或 vod 列表对象数组（当 isFinal 为 false 时）。
    * 
    * @example
    * // 示例 1: 直接返回符合 TVBox 标准的 JSON 字符串
    * const jsonResult = await api115.detail_getVodPlayInfo_fromShareLinks("https://115.com/s/123456");
    * 
    * // 示例 2: 作为子模块调用，仅获取数组用于上层聚合拼接
    * const listArray = await api115.detail_getVodPlayInfo_fromShareLinks(["link1", "link2"], false);
    */
  async detail_getVodPlayInfo_fromShareLinks(shareLink = "", isFinal = true) {
    mylog("【详情页】处理分享链接:", shareLink);
    let links = [];
    if (Array.isArray(shareLink)) {
      links = shareLink;
    } else if (typeof shareLink === "string" && shareLink.trim()) {
      links = shareLink.split(/[\n,\s]+/).map((item) => item.trim()).filter(Boolean);
    }
    const validLinks = [...new Set(links.filter((link) => this.is115ShareLink(link)))];
    if (validLinks.length === 0) {
      mylog("未识别到有效的 115 分享链接，跳过处理:", shareLink);
      return JSON.stringify({ list: [] });
    }
    const results = await Promise.all(
      validLinks.map(async (link) => {
        const videos = await this.getAllVideosFromShareLink(link) || [];
        return { link, videos };
      })
    );
    const validResults = results.filter((r) => r.videos && r.videos.length > 0);
    if (validResults.length === 0) {
      return JSON.stringify({ list: [] });
    }
    const isSingle = validResults.length === 1;
    const vodList = [];
    validResults.forEach(({ link, videos }, index) => {
      const movieName = videos[0].shareName || "推送视频";
      const playUrl = videos.map((video) => {
        const vodItem = JSON.stringify({
          fid: video.fid,
          shareId: video.shareId,
          password: video.password
        });
        return `${formatVideoName(video.n, video.s)}$${vodItem}`;
      }).join("#");
      vodList.push({
        vod_name: movieName,
        vod_play_from: isSingle ? `115网盘(${videos.length}集)` : `115网盘-${index + 1}(${videos.length}集)`,
        vod_play_url: playUrl,
        vod_pic: "https://img.icons8.com/color/480/video-playlist.png",
        vod_content: link
      });
    });
    mylog("【详情页】分享链接解析生成的 vod 列表:", vodList);
    if (isFinal) {
      return JSON.stringify({ list: vodList });
    } else {
      return vodList;
    }
  },
  async playVideoFromMyNewFile(myNewFile, useProxy = true) {
    const pc = myNewFile?.pc || "";
    if (!pc) {
      throw new Error("播放失败：PickCode 为空！");
    }
    const isMusic = myNewFile.class === "PLAY_MUS_MAP_ID";
    if (isMusic) {
      const musicUrl = `https://webapi.115.com/files/music?pickcode=${pc}&share_id=&download=2`;
      const header2 = {
        "User-Agent": DEFAULT_USER_AGENT,
        "Referer": "https://115.com/",
        "cookie": this.getCookie()
      };
      if (!useProxy) return { url: musicUrl, header: header2 };
      return JSON.stringify({ parse: 0, url: musicUrl, header: header2 });
    }
    const playUrl = `https://115vod.com/webapi/files/video?pickcode=${pc}&share_id=0&local=1`;
    let resJson = await request(playUrl, {
      method: "GET",
      headers: this.getHeaders({ referer: playUrl })
    });
    let finalPlayUrl = resJson?.origin_file_url || resJson?.download_url || "";
    const header = {
      "User-Agent": DEFAULT_USER_AGENT,
      "cookie": this.getCookie(),
      "Referer": "https://115vod.com/"
    };
    if (!useProxy) return { url: finalPlayUrl, header };
    return JSON.stringify({ parse: 0, url: finalPlayUrl, header });
  },
  async playVideoFromDetailVideoInfo(videoInfo) {
    const info = typeof videoInfo === "string" ? JSON.parse(videoInfo) : videoInfo;
    const { fid, shareId, password, pc } = info;
    if (!fid && !pc) {
      throw new Error("playVideoFromDetailVideoInfo err fid");
    }
    const myNewFile = await this.save(fid, shareId, password);
    return await this.playVideoFromMyNewFile(myNewFile);
  },
  async getShareDetail(shareLink, cid = "0") {
    const shareInfo = extractShareInfo(shareLink);
    if (!shareInfo) throw new Error("无效的 115 分享链接");
    const { shareId, password } = shareInfo;
    const url = `https://115cdn.com/webapi/share/snap?share_code=${shareId}&offset=0&limit=1000&asc=0&o=file_name&cid=${cid}&receive_code=${encodeURIComponent(password)}&format=json`;
    let headers = this.getHeaders({ referer: shareLink });
    mylog("getShareDetail headers：", headers);
    const res = await request(url, {
      method: "GET",
      headers
    });
    if (!res?.data?.list?.[0]) {
      mylog("getShareDetail res", res);
    }
    return {
      shareId,
      password,
      list: res?.data?.list || [],
      shareName: res?.data?.shareinfo?.share_title || ""
    };
  },
  async getAllVideosFromShareLink(shareLink = "") {
    const { shareId, password, list, shareName = "" } = await this.getShareDetail(shareLink);
    if (!shareId) return [];
    let currentFolders = [];
    const allVideoFiles = [];
    const processItem = (item) => {
      if (!item.fid) {
        currentFolders.push(item.cid);
      } else if (VIDEO_REGEX.test(item.n || item.ico) || item.class === "AVI") {
        allVideoFiles.push({
          ...item,
          shareId,
          password,
          shareName
        });
      }
    };
    for (const item of list || []) {
      processItem(item);
    }
    const buildUrl = (cid) => `https://115cdn.com/webapi/share/snap?share_code=${shareId}&offset=0&limit=1000&asc=0&o=file_name&cid=${cid}&receive_code=${encodeURIComponent(password)}&format=json`;
    while (currentFolders.length > 0) {
      const foldersToProcess = [...currentFolders];
      currentFolders = [];
      for (const cid of foldersToProcess) {
        const resData = await request(buildUrl(cid), { method: "GET", headers: this.getHeaders() });
        const items = resData?.data?.list || [];
        for (const item of items) {
          processItem(item);
        }
      }
    }
    mylog(`解析分享链视频成功，找到 ${allVideoFiles.length} 个视频文件`);
    allVideoFiles.sort(
      (a, b) => (a.n || "").localeCompare(b.n || "", void 0, { numeric: true, sensitivity: "base" })
    );
    return allVideoFiles;
  },
  async getNewCacheVideos() {
    const targetFolderCid = await this.getCacheFolder();
    if (!targetFolderCid) return null;
    const allFiles = await this.getAllFilesRecursive(targetFolderCid);
    if (!allFiles || allFiles.length === 0) return null;
    return allFiles;
  },
  async getAllFilesRecursive(startCid) {
    let currentFolders = [startCid];
    const videoFiles = [];
    while (currentFolders.length > 0) {
      const cid = currentFolders.shift();
      const items = await this.listFolderFiles(cid);
      if (Array.isArray(items)) {
        for (const item of items) {
          if (item.cid && !item.fid) {
            currentFolders.push(item.cid);
          } else if (item.fid) {
            const isVideo = VIDEO_REGEX.test(item.n || item.ico) || item.class === "AVI";
            if (isVideo) {
              videoFiles.push(item);
            }
          }
        }
      }
    }
    return videoFiles;
  },
  async listFolderFiles(cid = "0", page = 1, limit = 1e3) {
    const offset = Math.max(0, (Number(page) - 1) * Number(limit));
    const url = `https://webapi.115.com/files?aid=1&cid=${cid}&offset=${offset}&limit=${limit}&type=0&show_dir=1&fc_mix=0&natsort=1&count_folders=1&format=json&custom_order=0`;
    const json = await request(url, {
      method: "GET",
      headers: this.getHeaders()
    });
    return json?.data || [];
  },
  async getCacheFolder() {
    const rootfiles = await this.listFolderFiles("0");
    const cacheFolderFile = rootfiles.find((file) => file.n === "ftv-cache" || file.ns === "ftv-cache");
    return cacheFolderFile ? cacheFolderFile.cid : null;
  },
  async save(fids, shareId, password) {
    const fidStr = Array.isArray(fids) ? fids.join(",") : fids;
    const targetFolderCid = await this.purgeAndGetCacheFolder(true);
    const url = `https://115cdn.com/webapi/share/receive`;
    const body = `share_code=${shareId}&receive_code=${encodeURIComponent(password)}&file_id=${encodeURIComponent(fidStr)}&cid=${targetFolderCid}`;
    mylog("发起保存到 115 动作...", body);
    const resJson = await request(url, {
      method: "post",
      headers: this.getHeaders({ "Content-Type": "application/x-www-form-urlencoded;charset=UTF-8" }),
      body
    });
    mylog("save 结果", resJson);
    if (resJson?.error) {
      throw new Error(`转存失败: ${resJson.error}`);
    }
    let tryCount = 0;
    const maxTryCount = 10;
    let pollDelay = 500;
    let files = null;
    while (tryCount < maxTryCount) {
      await new Promise((resolve) => setTimeout(resolve, pollDelay));
      tryCount++;
      files = await this.getNewCacheVideos();
      if (files && files.length > 0) {
        mylog(`第 ${tryCount} 次轮询：文件已成功落盘就绪`);
        break;
      }
      pollDelay = Math.min(pollDelay + 300, 2e3);
    }
    if (!files || files.length === 0) {
      throw new Error("转存超时：未能在缓存目录中检测到生成的文件");
    }
    return files[0] || null;
  },
  async getLiXianVideoList(clink) {
    if (!clink) return null;
    const targetFolderCid = await this.purgeAndGetCacheFolder(true);
    await request("https://clouddownload.115.com/web/?ac=task_clear", {
      method: "post",
      headers: this.getHeaders()
    });
    const body = `url[0]=${encodeURIComponent(clink)}&wp_path_id=${targetFolderCid}`;
    mylog("发送磁力离线添加任务...", body);
    const addUrl = `https://clouddownload.115.com/web/?ac=add_task_urls`;
    await request(addUrl, {
      method: "post",
      headers: this.getHeaders({ "Content-Type": "application/x-www-form-urlencoded;charset=UTF-8" }),
      body
    });
    const taskCountUrl = `https://clouddownload.115.com/web/?ac=task_count`;
    let tryCount = 0;
    const maxTryCount = 15;
    let pollDelay = 600;
    while (tryCount < maxTryCount) {
      await new Promise((resolve) => setTimeout(resolve, pollDelay));
      tryCount++;
      const countRes = await request(taskCountUrl, {
        method: "post",
        headers: this.getHeaders({ "Content-Type": "application/x-www-form-urlencoded;charset=UTF-8" })
      });
      const downloadingCount = countRes?.downloading_count;
      if (downloadingCount === 0 || downloadingCount === void 0) {
        mylog(`第 ${tryCount} 次轮询确认：离线任务处理完毕`);
        break;
      }
      pollDelay = Math.min(pollDelay + 300, 2e3);
    }
    return await this.getNewCacheVideos();
  }
};
function extractShareInfo(shareurl) {
  if (!api.is115ShareLink(shareurl)) return null;
  const match = shareurl.match(/\/s\/([^?]+)\?password=([^&#/]+)/);
  return match ? {
    shareId: match[1],
    password: match[2]
  } : null;
}
var api115_default = api;

// ok影视js源/my/release/lib/guangyaApi.js
var TAG = "[光鸭API]";
var mylog2 = getMylog("光鸭API");
var DEFAULT_CLIENT_ID = "aMe-8VSlkrbQXpUR";
var GUANGYA_TOKEN_CACHE_KEY = "guangyaApi_token";
var memoryTokenStore = {
  token_type: "Bearer",
  access_token: "",
  refresh_token: "",
  expires_in: 7200,
  sub: "",
  updatedAt: 0
};
var guangyaConfig = {
  client_id: DEFAULT_CLIENT_ID,
  refresh_token: "",
  access_token: "",
  // 可选：持久化保存回调 async (tokenObj) => {}
  onTokenUpdated: null,
  // 可选：启动时读取持久化数据回调 async () => tokenObj | null
  loadSavedToken: null
};
var refreshPromise = null;
var initPromise = null;
var UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36";
function parseShareLink(shareLink) {
  if (!shareLink || typeof shareLink !== "string") return { shareId: "", code: "" };
  const shareId = shareLink.match(/\/s\/([^?]+)/)?.[1] || "";
  const code = shareLink.match(/[?&]code=([^&]+)/)?.[1] || "";
  return { shareId, code };
}
function safeJsonParse2(json) {
  try {
    return typeof json === "string" ? JSON.parse(json) : json;
  } catch (e) {
    return json;
  }
}
function parseJwtPayload(token) {
  try {
    if (!token || typeof token !== "string" || !token.includes(".")) return null;
    const base64Url = token.split(".")[1];
    const base64 = base64Url.replace(/-/g, "+").replace(/_/g, "/");
    const jsonStr = typeof atob === "function" ? atob(base64) : Buffer.from(base64, "base64").toString("utf-8");
    return JSON.parse(jsonStr);
  } catch (e) {
    return null;
  }
}
async function ensureInitialized() {
  if (initPromise) {
    await initPromise;
  }
  if (!memoryTokenStore.refresh_token && !memoryTokenStore.access_token) {
    const cached = LocalCache.getObject(GUANGYA_TOKEN_CACHE_KEY);
    if (cached && (cached.refresh_token || cached.access_token)) {
      memoryTokenStore = { ...memoryTokenStore, ...cached };
    }
  }
}
async function getValidAccessToken(forceRefresh = false) {
  await ensureInitialized();
  const token = memoryTokenStore.access_token;
  const currentTime = Math.floor(Date.now() / 1e3);
  const payload = parseJwtPayload(token);
  const expiresAt = payload?.exp ? payload.exp : (memoryTokenStore.updatedAt || 0) + (memoryTokenStore.expires_in || 0);
  const isNeedRefresh = forceRefresh || !token || currentTime >= expiresAt - 300;
  if (!isNeedRefresh) return token;
  if (refreshPromise) {
    return await refreshPromise;
  }
  refreshPromise = refreshAccessToken();
  return await refreshPromise;
}
async function refreshAccessToken() {
  const url = "https://account.guangyapan.com/v1/auth/token";
  const currentRefreshToken = memoryTokenStore.refresh_token || guangyaConfig?.refresh_token;
  if (!currentRefreshToken) {
    console.error(`${TAG} ❌ 缺少 refresh_token，无法刷新`);
    return "";
  }
  let clientId = guangyaConfig?.client_id;
  if (!clientId && memoryTokenStore.access_token) {
    clientId = parseJwtPayload(memoryTokenStore.access_token)?.aud || "";
  }
  if (!clientId) {
    clientId = DEFAULT_CLIENT_ID;
  }
  const postData = {
    client_id: clientId,
    grant_type: "refresh_token",
    refresh_token: currentRefreshToken
  };
  let rawRes = await http(url, {
    method: "post",
    headers: { "Content-Type": "application/json" },
    data: postData,
    postType: "json"
  });
  const res = safeJsonParse2(rawRes?.content);
  mylog2("🔄 刷新 Token 响应:", res?.access_token ? "获取成功" : res);
  if (res?.access_token) {
    const newPayload = parseJwtPayload(res.access_token);
    memoryTokenStore = {
      token_type: res.token_type || "Bearer",
      access_token: res.access_token,
      // 若服务端下发了新的 refresh_token 则立即更新，否则保留当前的
      refresh_token: res.refresh_token || currentRefreshToken,
      expires_in: res.expires_in || 7200,
      sub: res.sub || newPayload?.sub || memoryTokenStore.sub,
      updatedAt: Math.floor(Date.now() / 1e3)
    };
    mylog2("✅ Token 刷新成功！");
    LocalCache.set(GUANGYA_TOKEN_CACHE_KEY, memoryTokenStore);
    if (typeof guangyaConfig.onTokenUpdated === "function") {
      try {
        await guangyaConfig.onTokenUpdated({ ...memoryTokenStore });
      } catch (saveErr) {
        console.error(`${TAG} ⚠️ 持久化保存 Token 失败:`, saveErr);
      }
    }
    return memoryTokenStore.access_token;
  } else {
    throw new Error(`光鸭网盘：刷新 Token 失败（refresh_token 已过期或失效）: ${res?.msg || ""}`);
  }
}
async function authReq(url, data = {}, method = "post") {
  let token = await getValidAccessToken(false);
  const buildOptions = (t) => ({
    method,
    headers: {
      "Content-Type": "application/json",
      "referer": "https://www.guangyapan.com/",
      "Authorization": "Bearer " + t
    },
    data,
    postType: "json"
  });
  let rawRes = await http(url, buildOptions(token));
  let res = safeJsonParse2(rawRes?.content);
  const isUnauthorized = rawRes?.status === 401 || rawRes?.code === 401 || rawRes?.code === "401" || res?.code === 401 || res?.code === 10001 || typeof res?.msg === "string" && /token|unauthorized|登录|过期/i.test(res.msg);
  if (isUnauthorized) {
    mylog2("⚠️ 接口返回鉴权失效，尝试强制刷新 Token 并重试...");
    token = await getValidAccessToken(true);
    if (token) {
      rawRes = await http(url, buildOptions(token));
      res = safeJsonParse2(rawRes?.content);
    }
    const stillUnauthorized = rawRes?.status === 401 || rawRes?.code === 401 || rawRes?.code === "401" || res?.code === 401 || res?.code === 10001 || typeof res?.msg === "string" && /token|unauthorized|登录|过期/i.test(res.msg);
    if (stillUnauthorized) {
      throw new Error(`光鸭网盘：登录凭证已失效 (401)，请重新配置 refresh_token`);
    }
  }
  return res;
}
function isVideoFileName(filename = "") {
  return /\.(mp4|mkv|avi|flv|ts|mov|rmvb|wmv|m3u8|iso)$/i.test(filename);
}
async function getAllFilesRecursive(apiInstance, targetId) {
  let list = await apiInstance.getFileList(targetId);
  if (!Array.isArray(list) || list.length === 0) return [];
  let allFiles = [];
  for (const file of list) {
    const isDirectory = file.resType == 2 || !file.ext && !file.fileSize;
    if (isDirectory) {
      const subFiles = await getAllFilesRecursive(apiInstance, file.fileId);
      allFiles.push(...subFiles);
    } else {
      allFiles.push(file);
    }
  }
  return allFiles;
}
function filterVideoFiles(filesList = []) {
  return filesList.filter((file) => {
    const mime = file.mimeType || file.mineType || "";
    const fileName = file.fileName || "";
    const fileSize = file.fileSize || file.size || 0;
    return mime.includes("video") || isVideoFileName(fileName) || fileSize > 5 * 1024 * 1024;
  });
}
var GuangyaApi = {
  /**
   * 初始化配置（支持传入 onTokenUpdated 和 loadSavedToken 实现持久化）
   */
  init(config = {}) {
    guangyaConfig = {
      ...guangyaConfig,
      ...config,
      client_id: config?.client_id || guangyaConfig.client_id || DEFAULT_CLIENT_ID
    };
    initPromise = (async () => {
      if (typeof guangyaConfig.loadSavedToken === "function") {
        try {
          const saved = await guangyaConfig.loadSavedToken();
          if (saved && saved.refresh_token) {
            memoryTokenStore = { ...memoryTokenStore, ...saved };
            LocalCache.set(GUANGYA_TOKEN_CACHE_KEY, memoryTokenStore);
            mylog2("📂 已从本地持久化存储恢复最新 Token");
            return;
          }
        } catch (e) {
          console.error(`${TAG} 读取持久化 Token 失败:`, e);
        }
      }
      if (!config.refresh_token && !config.access_token) {
        const cached = LocalCache.getObject(GUANGYA_TOKEN_CACHE_KEY);
        if (cached && cached.refresh_token) {
          memoryTokenStore = { ...memoryTokenStore, ...cached };
          return;
        }
      }
      if (config.access_token) {
        const payload = parseJwtPayload(config.access_token);
        memoryTokenStore.access_token = config.access_token;
        memoryTokenStore.sub = config.sub || payload?.sub || "";
        memoryTokenStore.expires_in = config.expires_in || 7200;
        memoryTokenStore.updatedAt = payload?.iat || Math.floor(Date.now() / 1e3);
      }
      if (config.refresh_token) {
        memoryTokenStore.refresh_token = config.refresh_token;
      }
      if (memoryTokenStore.refresh_token || memoryTokenStore.access_token) {
        LocalCache.set(GUANGYA_TOKEN_CACHE_KEY, memoryTokenStore);
      }
    })();
    return initPromise;
  },
  /**
   * 获取当前内存中的最新 Token 状态（方便外部手动备份）
   */
  getCurrentTokenState() {
    return { ...memoryTokenStore };
  },
  async checkCookie() {
    try {
      await ensureInitialized();
      if (!memoryTokenStore.refresh_token && !memoryTokenStore.access_token) {
        return { valid: false, msg: "未配置光鸭 Token" };
      }
      const token = await getValidAccessToken(false);
      if (!token) {
        return { valid: false, msg: "光鸭 Token 无效或已过期" };
      }
      return { valid: true, msg: "有效" };
    } catch (err) {
      return { valid: false, msg: err?.message || "光鸭 Token 校验失败" };
    }
  },
  /**
   * 准备全新的缓存文件夹（清理旧文件夹，创建新文件夹）
   */
  async prepareCacheFolder(folderName = "ftv-cache") {
    const rootFiles = await this.getFileList("");
    const oldFolders = rootFiles.filter((item) => item.fileName.includes(folderName) && item.resType == 2);
    if (oldFolders.length > 0) {
      const oldIds = oldFolders.map((f) => f.fileId);
      mylog2(`🧹 发现历史缓存文件夹 (数量: ${oldIds.length})，正在清理...`);
      await this.deleteFiles(oldIds, true);
    }
    const newFolderId = await this.createFolder("", folderName);
    mylog2(`已成功重建当次缓存文件夹, FolderId: ${newFolderId}`);
    return newFolderId;
  },
  async get_share_summary(shareLink) {
    const { shareId } = parseShareLink(shareLink);
    if (!shareId) return null;
    const apiurl = `https://api.guangyapan.com/userres/v1/get_share_summary`;
    let res = safeJsonParse2((await http(apiurl, { method: "post", data: { shareId }, postType: "json" }))?.content);
    return res?.data?.title || "";
  },
  isGuangyaShareLink(url) {
    if (typeof url !== "string" || !url.trim()) return false;
    return /guangya|yws\.pw/i.test(url.trim());
  },
  isShareLink(url) {
    return this.isGuangyaShareLink(url);
  },
  async detail_getVodPlayInfo_fromShareLinks(links, isFinal = true) {
    const linkList = Array.isArray(links) ? links : [links];
    const jsonStr = await this.getVodDetailFromShareLinks(linkList);
    const obj = safeJsonParse2(jsonStr);
    const list = obj?.list || [];
    if (!isFinal) return list;
    return list.length > 0 ? list[0] : null;
  },
  async pushDetail(links, customVod = {}) {
    const linkList = Array.isArray(links) ? links : [links];
    const jsonStr = await this.getVodDetailFromShareLinks(linkList, customVod?.vod_name || "");
    const obj = safeJsonParse2(jsonStr);
    const list = obj?.list || [];
    if (list.length === 0) return JSON.stringify({ list: [] });
    const vod = {
      ...list[0],
      ...customVod,
      vod_play_from: list[0].vod_play_from || customVod.vod_play_from || "",
      vod_play_url: list[0].vod_play_url || customVod.vod_play_url || "",
      vod_content: [customVod.vod_content, list[0].vod_content].filter(Boolean).join("\n")
    };
    return JSON.stringify({ list: [vod] });
  },
  async play(videoInfo, flag = "") {
    return await this.playGuangyaFromVideoFileInfo(videoInfo);
  },
  async getVodDetailFromShareLinks(shareUrlArray, defaultName = "") {
    await this.prepareCacheFolder("ftv-cache");
    if (!Array.isArray(shareUrlArray) || shareUrlArray.length === 0) {
      return JSON.stringify({
        list: [{
          vod_id: "",
          vod_name: defaultName || "光鸭网盘",
          vod_play_from: "光鸭网盘",
          vod_play_url: "",
          vod_pic: "https://img.icons8.com/color/480/video-playlist.png",
          vod_content: ""
        }]
      });
    }
    let detectedVodName = defaultName;
    if (!detectedVodName && shareUrlArray[0]) {
      detectedVodName = await this.get_share_summary(shareUrlArray[0]);
    }
    const promises = shareUrlArray.map(async (url) => {
      const videos = await GuangyaApi.get_share_VideoListFromShareLink(url);
      if (videos && videos.length > 0) {
        const sortedVideos = sortVideoList(videos);
        return sortedVideos.map((file) => {
          const videoName = formatVideoName(file.fileName, file.fileSize || file.size);
          const minimalParam = JSON.stringify({ fileId: file.fileId, accessToken: file.accessToken });
          return `${videoName}$${minimalParam}`;
        });
      }
      return [];
    });
    const results = await Promise.all(promises);
    const playList = results.flat();
    if (!detectedVodName && playList.length > 0) {
      detectedVodName = playList[0].split("$")[0];
    }
    const primaryLink = shareUrlArray[0] || "";
    let vod = {
      vod_id: primaryLink,
      vod_name: detectedVodName || "光鸭网盘资源",
      vod_remarks: "",
      vod_play_from: "光鸭网盘",
      vod_play_url: playList.join("#"),
      vod_pic: "https://img.icons8.com/color/480/video-playlist.png",
      vod_content: primaryLink
    };
    return JSON.stringify({ list: [vod] });
  },
  /**
   * 解析磁力/离线链接并生成 TVBox 详情（按文件大小从大到小排序）
   */
  async getVodDetailFromClink(clink, defaultName = "") {
    const cacheFolderId = await this.prepareCacheFolder("ftv-cache");
    const videoFiles = await this.getAllVideoInfoFromClink(clink, cacheFolderId);
    videoFiles.sort((a, b) => (b.fileSize || b.size || 0) - (a.fileSize || a.size || 0));
    const playList = videoFiles.map((file) => {
      const cleanName = (file.fileName || "未知集数").replace(/\.(mp4|mkv|avi|flv|ts|mov|rmvb|wmv|m3u8|iso)$/i, "").trim();
      const playParam = { fileId: file.fileId, gcid: file.gcid, fileName: cleanName || file.fileName };
      return `[${formatSize(file.fileSize)}]${cleanName}$${JSON.stringify(playParam)}`;
    });
    const firstVideo = videoFiles[0] || {};
    const vodName = defaultName || firstVideo.fileName || "推送磁力";
    let vod = {
      vod_id: clink,
      vod_name: vodName,
      vod_play_from: `光鸭离线(${videoFiles.length})`,
      vod_play_url: playList.join("#"),
      vod_pic: firstVideo?.thumbnail ? firstVideo.thumbnail + (firstVideo.thumbnail.includes("&w=") ? "" : "&w=3840&h=2160") : "https://img.icons8.com/color/480/video-playlist.png",
      vod_content: clink
    };
    mylog2(`🚀 [推送detail] vodResult (视频数:${videoFiles.length})`);
    return JSON.stringify({ list: [vod] });
  },
  async playGuangyaFromMyFid(myFid, useProxy = true) {
    const playurl = await GuangyaApi.getDownloadUrlFromFileId(myFid);
    const header = { "User-Agent": UA };
    if (!useProxy) return { url: playurl, header };
    return JSON.stringify({ parse: 0, url: playurl, header });
  },
  async playGuangyaFromVideoFileInfo(videoFileInfo) {
    let fileId = typeof videoFileInfo === "string" ? safeJsonParse2(videoFileInfo)?.fileId : videoFileInfo?.fileId;
    const accessToken = typeof videoFileInfo === "string" ? safeJsonParse2(videoFileInfo)?.accessToken : videoFileInfo?.accessToken;
    if (accessToken && fileId) {
      const newVideoFileInfo = await GuangyaApi.restore_share(accessToken, [fileId]);
      if (!newVideoFileInfo) {
        return JSON.stringify({ msg: "转存失败" });
      }
      fileId = newVideoFileInfo.fileId;
    }
    if (!fileId) {
      return JSON.stringify({ parse: 0, url: "" });
    }
    const playurl = await GuangyaApi.getDownloadUrlFromFileId(fileId);
    const header = { "User-Agent": UA };
    this.checkAndAutoCleanAsync();
    return JSON.stringify({ parse: 0, url: playurl, header });
  },
  async getFileList(parentId = "", page = 1, pageSize = 9999) {
    const url = `https://api.guangyapan.com/userres/v1/file/get_file_list`;
    const postData = { pageSize, orderBy: 3, sortType: 1, parentId, page: Math.max(0, Number(page) - 1) };
    const res = await authReq(url, postData);
    if (res && res.code !== void 0 && res.code !== 0 && res.code !== 200) {
      throw new Error(`光鸭网盘获取文件列表失败: ${res.msg || "未知错误"}`);
    }
    return res?.data?.list || [];
  },
  async checkToken() {
    const token = await getValidAccessToken();
    if (!token) throw new Error("光鸭网盘：缺少有效 Token 或 refresh_token 已失效");
    return { valid: true, msg: "有效" };
  },
  async createFolder(parentId = "", folderName = "ftv-cache") {
    const url = `https://api.guangyapan.com/userres/v1/file/create_dir`;
    const postData = { dirName: folderName, parentId, failIfNameExist: false };
    const obj = await authReq(url, postData);
    const fileId = obj?.data?.fileId;
    if (!fileId && obj?.msg !== "success") {
      throw new Error(`光鸭网盘创建文件夹失败: ${obj?.msg || "未知错误"}`);
    }
    return fileId || "";
  },
  /**
   * 解析离线资源时保留【全量文件索引】，确保全部文件转存离线
   */
  async resolve(ciLink) {
    const url = `https://api.guangyapan.com/cloudcollection/v1/resolve_res`;
    const res = await authReq(url, { url: ciLink });
    if (!res || res.code == 117) return null;
    let newName = "";
    let subfiles = [];
    let fileIndexes = [];
    const resType = res.data?.resType;
    if (resType == 1) {
      subfiles = res.data?.btResInfo?.subfiles || [];
      newName = res.data?.btResInfo?.fileName || "";
    } else if (resType == 3) {
      newName = res.data?.emuleResInfo?.fileName || "";
    }
    if (subfiles.length > 0) {
      fileIndexes = subfiles.map((file) => file.fileIndex);
    }
    return { newName, fileIndexes };
  },
  async createTaskWithResolved(ciLink, resolved, cacheFolderFId) {
    mylog2(`createTaskWithResolved ciLink`, ciLink);
    mylog2(`⚡ 开始创建离线任务，目标文件夹: ${cacheFolderFId}, 解析结果:`, resolved);
    if (!resolved) return "";
    const { fileIndexes, newName } = resolved;
    const url = `https://api.guangyapan.com/cloudcollection/v1/create_task`;
    const postData = { fileIndexes, url: ciLink, parentId: cacheFolderFId, newName };
    mylog2(`⚡ 创建离线任务，请求数据:`, postData);
    const res = await authReq(url, postData);
    mylog2(`⚡ 创建离线任务响应:`, res);
    return res?.data?.taskId || "";
  },
  /**
   * 轮询时按【全量文件数】判断，完成后过滤视频返回
   */
  async getAllVideoInfoFromClink(clink, targetFolderId = "") {
    const folderId = targetFolderId || await this.createFolder("", "ftv-cache");
    const resolved = await this.resolve(clink);
    if (!resolved || !folderId) return [];
    const expectedCount = resolved.fileIndexes?.length || 1;
    const taskId = await this.createTaskWithResolved(clink, resolved, folderId);
    if (!taskId) return [];
    mylog2(`⚡ 开始极速轮询离线结果，目标【总文件数】: ${expectedCount}`);
    const allFiles = await pollForFileFast(async () => {
      const files = await getAllFilesRecursive(this, folderId);
      mylog2(`⚡ 轮询中，已成功落盘总文件数: ${files.length} / ${expectedCount}`);
      if (files.length >= expectedCount) {
        return files;
      }
      return null;
    });
    const finalAllFiles = allFiles && allFiles.length > 0 ? allFiles : await getAllFilesRecursive(this, folderId);
    const videoFiles = filterVideoFiles(finalAllFiles);
    mylog2(`🎯 全量文件数: ${finalAllFiles.length}，成功提取视频文件数: ${videoFiles.length}`);
    return videoFiles;
  },
  async getDownloadUrlFromFileId(fileId = "") {
    if (!fileId) throw new Error("光鸭网盘：fileId 为空");
    const url = `https://api.guangyapan.com/userres/v1/get_res_download_url`;
    const res = await authReq(url, { fileId });
    const playUrl = res?.data?.signedURL || "";
    if (!playUrl) {
      throw new Error(`光鸭网盘：获取直链失败: ${res?.msg || "未知错误"}`);
    }
    return playUrl;
  },
  async deleteFiles(fileIds = [], autoClearRecycle = false) {
    if (!fileIds || fileIds.length === 0) return true;
    const url = "https://api.guangyapan.com/userres/v1/file/delete_file";
    const res = await authReq(url, { fileIds });
    if (autoClearRecycle) {
      await this.clearRrecycleBin().catch((e) => {
        mylog2("清空回收站异常，忽略继续执行", e);
      });
    }
    return res?.msg === "success";
  },
  async clearRrecycleBin() {
    try {
      const url = `https://api.guangyapan.com/userres/v1/file/clear_recycle_bin`;
      const res = await authReq(url, {});
      mylog2("🧹 异步清空回收站完成");
      return res?.msg === "success";
    } catch (e) {
      mylog2("清空回收站失败", e);
    }
  },
  checkAndAutoCleanAsync() {
    setTimeout(async () => {
      try {
        if (Math.random() < 0.1) {
          await this.clearRrecycleBin();
        }
      } catch (e) {
      }
    }, 1e3);
  },
  async get_share_page_files_list(shareLink, parentId = "", accessToken) {
    const apiurl = `https://api.guangyapan.com/userres/v1/get_share_page_files_list`;
    const postbody = { pageSize: 999, accessToken, orderBy: 0, sortType: 0, parentId };
    let res = safeJsonParse2((await http(apiurl, { method: "post", data: postbody, postType: "json" }))?.content);
    return res?.data?.list || [];
  },
  async getAllVideosFromShareLink(shareLink, folderId = "", accessToken) {
    const fileList = await this.get_share_page_files_list(shareLink, folderId, accessToken);
    if (!Array.isArray(fileList) || fileList.length === 0) return [];
    let allVideos = [];
    for (const file of fileList) {
      const mime = file.mimeType || file.mineType || "";
      if (file.resType == 2) {
        const subVideos = await this.getAllVideosFromShareLink(shareLink, file.fileId, accessToken);
        allVideos.push(...subVideos);
      } else if (mime.includes("video") || isVideoFileName(file.fileName) || file.fileSize && file.fileSize > 10 * 1024 * 1024) {
        file.accessToken = accessToken;
        allVideos.push(file);
      }
    }
    return allVideos;
  },
  async get_share_VideoListFromShareLink(shareLink) {
    const accessToken = await this.get_share_access_token(shareLink);
    if (!accessToken) throw new Error("光鸭网盘：无法获取分享链接的访问令牌");
    return await this.getAllVideosFromShareLink(shareLink, "", accessToken);
  },
  async get_share_access_token(shareLink) {
    const { shareId, code } = parseShareLink(shareLink);
    if (!shareId) throw new Error("光鸭网盘：无法解析分享链接");
    const apiurl = `https://api.guangyapan.com/userres/v1/get_share_access_token`;
    let res = safeJsonParse2((await http(apiurl, { method: "post", data: { shareId, code }, postType: "json" }))?.content);
    return res?.data?.accessToken || "";
  },
  /**
   * 优化转存落盘的轮询匹配
   */
  async restore_share(accessToken, fileIds = [""], parentId = "") {
    let targetParentId = parentId;
    if (!targetParentId) {
      const rootFiles = await this.getFileList("");
      const cacheDir = rootFiles.find((item) => item.fileName === "ftv-cache" && item.resType == 2);
      targetParentId = cacheDir ? cacheDir.fileId : await this.createFolder("", "ftv-cache");
    }
    const apiurl = `https://api.guangyapan.com/userres/v1/restore_share`;
    const postbody = { accessToken, fileIds, parentId: targetParentId };
    const res = await authReq(apiurl, postbody);
    if (res?.msg !== "success") {
      throw new Error(`光鸭网盘转存失败: ${res?.msg || "未知错误"}`);
    }
    return await pollForFileFast(async () => {
      const files = await this.getFileList(targetParentId);
      return files.length > 0 ? files[0] : null;
    });
  }
};
async function pollForFileFast(doFn, maxTimeoutMs = 2 * 60 * 1e3) {
  const startTime = Date.now();
  let attempt = 0;
  while (true) {
    attempt++;
    try {
      const res = await doFn();
      if (res) {
        mylog2(`⚡ 第 ${attempt} 次成功！(耗时: ${((Date.now() - startTime) / 1e3).toFixed(1)}s)`);
        return res;
      }
    } catch (e) {
      console.error(`⚠️ 第 ${attempt} 次轮询请求异常:`, e);
    }
    if (maxTimeoutMs > 0 && Date.now() - startTime >= maxTimeoutMs) {
      console.warn(`⏳ 轮询已超时 (${maxTimeoutMs / 1e3}s)`);
      return null;
    }
    const delay = attempt <= 3 ? 200 : attempt <= 8 ? 500 : attempt <= 15 ? 1e3 : 2e3;
    await new Promise((resolve) => setTimeout(resolve, delay));
  }
}
var guangyaApi_default = GuangyaApi;

// ok影视js源/my/release/lib/baiduApi.js

var mylog3 = getMylog("baiduApi");
var DEFAULT_USER_AGENT2 = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36";
var NETDISK_USER_AGENT = "netdisk;P2SP;2.2.91.136;android-android;";
var SUBTITLE_REGEX = /\.(srt|ass|scc|stl|ttml)$/i;
var sha1 = (message) => globalThis.CryptoJS.SHA1(message).toString();
var request2 = async (url, options = {}, retry = 3) => {
  const method = (options.method || "get").toLowerCase();
  const res = await http(url, {
    ...options,
    method,
    headers: baiduApi.getHeaders(options.headers || {})
  });
  if ([429, 503].includes(res?.status) && retry > 0) {
    const waitTime = (4 - retry) * 1e3;
    await new Promise((resolve) => setTimeout(resolve, waitTime));
    return request2(url, options, retry - 1);
  }
  const data = safeJsonParse(res?.content);
  if (!data) {
    throw new Error("百度网盘：响应解析失败，未能获取有效 JSON 数据");
  }
  return data;
};
var baiduApi = {
  _cookie: "",
  _uid: null,
  _shareTokenCache: {},
  setCookie(newCookie) {
    this._cookie = (newCookie || "").replace(/[\r\n]/g, "").trim();
    this._uid = null;
    LocalCache.set("baiduApi_cookie", this._cookie);
    if (this._cookie) {
      mylog3("✅ 百度网盘 Cookie 已配置生效");
    }
  },
  getCookie() {
    if (!this._cookie) {
      this._cookie = LocalCache.get("baiduApi_cookie") || "";
    }
    return this._cookie;
  },
  getHeaders(extraHeaders = {}) {
    return {
      "User-Agent": DEFAULT_USER_AGENT2,
      Referer: "https://pan.baidu.com",
      Cookie: this.getCookie(),
      ...extraHeaders
    };
  },
  async checkCookie() {
    const cookie = this.getCookie();
    if (!cookie) return { valid: false, msg: "未配置 Cookie" };
    try {
      const uid = await this.getUid();
      if (!uid) {
        return { valid: false, msg: "Cookie 无效或登录已过期" };
      }
      return { valid: true, msg: "有效", uid };
    } catch (err) {
      return { valid: false, msg: err.message || "Cookie 校验失败" };
    }
  },
  isBaiduShareLink(url) {
    if (typeof url !== "string" || !url.trim()) return false;
    return /pan\.baidu\.com\/(s\/|wap\/init\?surl=)([^?&#]+)/i.test(url.trim());
  },
  isShareLink(url) {
    return this.isBaiduShareLink(url);
  },
  async getUid() {
    if (this._uid) return this._uid;
    const url = "https://mbd.baidu.com/userx/v1/info/get?appname=baiduboxapp&fields=%5B%22bg_image%22,%22member%22,%22uid%22,%22avatar%22,%22avatar_member%22%5D&client&clientfrom&lang=zh-cn&tpl&ttt";
    const data = await request2(url, { method: "get" });
    this._uid = data?.data?.fields?.uid || null;
    return this._uid;
  },
  /**
   * 验证分享链接提取码并更新 Cookie 中的 BDCLND
   */
  async verifyShare(shareData) {
    const url = `https://pan.baidu.com/share/verify?t=${Date.now()}&surl=${encodeURIComponent(shareData.shareId)}`;
    const body = `pwd=${encodeURIComponent(shareData.sharePwd || "")}`;
    const shareVerify = await request2(url, {
      method: "post",
      headers: { "Content-Type": "application/x-www-form-urlencoded" },
      body
    });
    if (shareVerify.errno !== 0) {
      if (shareVerify.errno === -62 || shareVerify.errno === -9) {
        mylog3("提取码错误");
      }
      mylog3("验证提取码失败:", shareVerify.errno);
    }
    if (shareVerify.randsk) {
      let cookie = this.getCookie().replace(/BDCLND=[^;]*;?\s*/g, "");
      if (cookie.length > 0 && !cookie.endsWith(";")) cookie += "; ";
      cookie += `BDCLND=${shareVerify.randsk}`;
      this.setCookie(cookie);
      mylog3("已更新 randsk 到 Cookie 中的 BDCLND");
    }
    return shareVerify;
  },
  /**
   * 获取分享令牌及根目录文件列表
   */
  async getShareToken(shareData) {
    const shareVerify = await this.verifyShare(shareData);
    const listUrl = `https://pan.baidu.com/share/list?shorturl=${encodeURIComponent(shareData.shareId)}&root=1&page=1&num=100`;
    const listData = await request2(listUrl, { method: "get" });
    if (listData.errno !== 0) {
      if (listData.errno === -9) {
        mylog3("提取码错误");
      }
      throw new Error(`获取分享文件列表失败 (errno: ${listData.errno})`);
    }
    this._shareTokenCache[shareData.shareId] = {
      ...shareVerify,
      list: listData.list || [],
      uk: listData.uk || listData.share_uk,
      shareid: listData.share_id || shareVerify.share_id,
      randsk: shareVerify.randsk,
      timestamp: listData.timestamp || Date.now()
    };
    return this._shareTokenCache[shareData.shareId];
  },
  /**
   * 解析分享链接并递归获取视频文件列表（含匹配字幕）
   */
  async getFilesByShareUrl(shareInfo) {
    const shareData = typeof shareInfo === "string" ? extractShareInfo2(shareInfo) : shareInfo;
    if (!shareData) return { videos: [], movieName: "" };
    const cachedData = await this.getShareToken(shareData);
    if (!cachedData) return { videos: [], movieName: "" };
    const movieName = cachedData.list?.[0]?.server_filename || "";
    const videos = [];
    const subtitles = [];
    const classifyItem = (item, path) => {
      const name = item.server_filename || "";
      const fileInfo = {
        fid: item.fs_id,
        file_name: name,
        size: item.size || 0,
        path,
        file: true
      };
      if (VIDEO_REGEX.test(name)) {
        videos.push(fileInfo);
      } else if (SUBTITLE_REGEX.test(name)) {
        subtitles.push(fileInfo);
      }
    };
    const processDirectory = async (dirPath, dirFsId, parentPath = "") => {
      const shareDir = `/sharelink${cachedData.shareid}-${dirFsId}${dirPath}`;
      const query = [
        `sekey=${encodeURIComponent(cachedData.randsk || "")}`,
        `uk=${encodeURIComponent(cachedData.uk || "")}`,
        `shareid=${encodeURIComponent(cachedData.shareid || "")}`,
        "page=1",
        "num=100",
        `dir=${encodeURIComponent(shareDir)}`
      ].join("&");
      const dirListData = await request2(`https://pan.baidu.com/share/list?${query}`, { method: "get" });
      if (dirListData.errno !== 0 || !Array.isArray(dirListData.list)) {
        return;
      }
      const subTasks = [];
      for (const item of dirListData.list) {
        if (item.isdir === 1 || item.isdir === "1") {
          subTasks.push(
            processDirectory(
              `${dirPath}/${item.server_filename}`,
              item.fs_id,
              `${parentPath}/${item.server_filename}`
            )
          );
        } else {
          classifyItem(item, parentPath);
        }
      }
      if (subTasks.length > 0) await Promise.all(subTasks);
    };
    const rootTasks = [];
    for (const item of cachedData.list) {
      if (item.isdir === 1 || item.isdir === "1") {
        const dirPath = `/${item.server_filename}`;
        rootTasks.push(processDirectory(dirPath, item.fs_id, dirPath));
      } else {
        classifyItem(item, "");
      }
    }
    if (rootTasks.length > 0) await Promise.all(rootTasks);
    const getBaseName = (fileName) => {
      const idx = fileName.lastIndexOf(".");
      return idx === -1 ? fileName : fileName.slice(0, idx);
    };
    const subtitleMap = /* @__PURE__ */ new Map();
    for (const sub of subtitles) {
      const base = getBaseName(sub.file_name);
      if (!subtitleMap.has(base)) subtitleMap.set(base, []);
      subtitleMap.get(base).push(sub);
    }
    const panVideos = videos.map((video) => {
      const element = {
        ...video,
        shareId: shareData.shareId,
        subtitles: subtitleMap.get(getBaseName(video.file_name)) || []
      };
      return {
        name: element.file_name,
        panType: "百度",
        remark: `[${formatSize(element.size)}]`,
        data: element
      };
    });
    return { videos: panVideos, movieName };
  },
  /**
   * 获取原画直链地址
   */
  async getDirectPlayUrl(uk, shareid, fsid, randsk) {
    const cookie = this.getCookie();
    const bduss = cookie.match(/BDUSS=([^;]+)/)?.[1];
    if (!bduss) {
      throw new Error("Cookie 中缺少 BDUSS，无法获取直链");
    }
    const uid = await this.getUid();
    if (!uid) {
      throw new Error("获取百度用户 UID 失败");
    }
    const devuid = "73CED981D0F186D12BC18CAE1684FFD5|VSRCQTF6W";
    const time = String(Date.now());
    const rand = sha1(
      sha1(bduss) + uid + "ebrcUYiuxaZv2XGu7KIYKxUrqfnOfpDF" + time + devuid + "11.30.2ae5821440fab5e1a61a025f014bd8972"
    );
    const query = [
      `shareid=${encodeURIComponent(shareid)}`,
      `uk=${encodeURIComponent(uk)}`,
      `fid=${encodeURIComponent(fsid)}`,
      `sekey=${encodeURIComponent(randsk || "")}`,
      "origin=dlna",
      `devuid=${encodeURIComponent(devuid)}`,
      "clienttype=1",
      "channel=android_12_zhao_bd-netdisk_1024266h",
      "version=11.30.2",
      `time=${time}`,
      `rand=${rand}`
    ].join("&");
    const response = await request2(`https://pan.baidu.com/share/list?${query}`, {
      method: "get",
      headers: {
        "User-Agent": NETDISK_USER_AGENT,
        Cookie: cookie
      }
    });
    if (response.errno === 0 && Array.isArray(response.list) && response.list.length > 0) {
      return response.list[0].dlink || null;
    }
    return null;
  },
  /**
   * 获取视频播放地址
   */
  async getPlayUrl(data) {
    if (!this.getCookie()) {
      return { urls: [], error: "请先配置百度网盘 Cookie" };
    }
    try {
      const cachedData = this._shareTokenCache[data.shareId];
      if (!cachedData) {
        return { urls: [], error: "未找到分享信息，请重新获取文件列表" };
      }
      const directUrl = await this.getDirectPlayUrl(
        cachedData.uk,
        cachedData.shareid,
        data.fid,
        cachedData.randsk
      );
      if (!directUrl) {
        return { urls: [], error: "获取播放地址失败" };
      }
      return {
        urls: [
          {
            name: "原画",
            url: directUrl,
            headers: {
              "User-Agent": NETDISK_USER_AGENT,
              Referer: "https://pan.baidu.com"
            }
          }
        ]
      };
    } catch (error) {
      return { urls: [], error: error.message || String(error) };
    }
  },
  /**
   * 详情页：从百度分享链接列表生成 OK 影视播放线路信息
   */
  async detail_getVodPlayInfo_fromShareLinks(baiduLinks = []) {
    let result = {
      vod_name: "",
      vod_play_from: "",
      vod_play_url: "",
      vod_content: ""
    };
    const playFromList = [];
    const playUrlList = [];
    const validLinks = baiduLinks.filter((link) => this.isBaiduShareLink(link));
    const linkResults = await Promise.all(
      validLinks.map(async (shareLink, i) => {
        try {
          const { videos, movieName } = await this.getFilesByShareUrl(shareLink);
          return { i, shareLink, videos, movieName };
        } catch (err) {
          mylog3(`解析百度分享链接失败: ${shareLink}`, err?.message || err);
          return null;
        }
      })
    );
    for (const item of linkResults) {
      if (!item || !item.videos || item.videos.length === 0) continue;
      const { i, shareLink, videos, movieName } = item;
      try {
        if (!result.vod_name && movieName) {
          result.vod_name = movieName;
        }
        result.vod_content += `${shareLink}
`;
        const cachedData = this._shareTokenCache[videos[0].data.shareId] || {};
        const rawList = videos.map((v) => v.data);
        const sortedVideos = typeof sortVideoList === "function" ? sortVideoList(rawList) : rawList;
        const currentUrls = sortedVideos.map((v) => {
          const videoInfoObj = {
            fid: v.fid,
            shareId: v.shareId,
            uk: cachedData.uk,
            shareid: cachedData.shareid,
            randsk: cachedData.randsk
          };
          const videoName = formatVideoName(v.file_name, v.size);
          return `${videoName}$${JSON.stringify(videoInfoObj)}`;
        });
        if (currentUrls.length > 0) {
          playUrlList.push(currentUrls.join("#"));
          const basePrefix = baiduLinks.length > 1 ? `百度#${i + 1}` : "百度";
          playFromList.push(`${basePrefix} (${sortedVideos.length})`);
        }
      } catch (err) {
        mylog3(`组装百度分享链接结果失败: ${shareLink}`, err?.message || err);
      }
    }
    return {
      ...result,
      vod_name: result.vod_name || "百度网盘视频",
      vod_play_from: playFromList.join("$$$"),
      vod_play_url: playUrlList.join("$$$")
    };
  },
  /**
   * 播放页：根据详情页传入的 videoInfo 返回 OK 影视标准播放 JSON 字符串
   */
  async playBaiduVideoFromDetailVideoInfo(videoInfo) {
    const info = typeof videoInfo === "string" ? safeJsonParse(videoInfo) : videoInfo;
    if (!info || !info.fid) {
      return JSON.stringify({ parse: 0, url: "", error: "无效的视频参数" });
    }
    let directUrl = null;
    if (info.uk && info.shareid) {
      directUrl = await this.getDirectPlayUrl(info.uk, info.shareid, info.fid, info.randsk);
    } else {
      const playRes = await this.getPlayUrl(info);
      directUrl = playRes?.urls?.[0]?.url || null;
    }
    if (!directUrl) {
      return JSON.stringify({ parse: 0, url: "", error: "获取百度网盘播放地址失败" });
    }
    return JSON.stringify({
      parse: 0,
      url: directUrl,
      header: {
        "User-Agent": NETDISK_USER_AGENT,
        Referer: "https://pan.baidu.com"
      }
    });
  },
  async play(videoInfo, flag = "") {
    return await this.playBaiduVideoFromDetailVideoInfo(videoInfo);
  },
  /**
   * 推送详情到 OK 影视
   */
  async pushDetail(baiduLinks, customVod = {}) {
    const playInfo = await this.detail_getVodPlayInfo_fromShareLinks(baiduLinks);
    const vod = {
      ...playInfo,
      ...customVod,
      vod_play_from: playInfo.vod_play_from || customVod.vod_play_from || "",
      vod_play_url: playInfo.vod_play_url || customVod.vod_play_url || "",
      vod_content: [customVod.vod_content, playInfo.vod_content].filter(Boolean).join("\n")
    };
    return JSON.stringify({ list: [vod] });
  }
};
function extractShareInfo2(shareUrl) {
  try {
    const cleanUrl = decodeURIComponent(shareUrl).replace(/\s+/g, "");
    const match = cleanUrl.match(/pan\.baidu\.com\/(s\/|wap\/init\?surl=)([^?&#]+)/i);
    if (!match) return null;
    const shareId = match[2].replace(/^1+/, "").split("?")[0].split("#")[0];
    if (!shareId) return null;
    const pwdMatch = cleanUrl.match(/(提取码|密码|pwd)=([^&\s]{4})/i);
    return {
      shareId,
      sharePwd: pwdMatch ? pwdMatch[2] : ""
    };
  } catch (e) {
    return null;
  }
}
var baiduApi_default = baiduApi;

// ok影视js源/my/release/lib/panCookieManager.js

var mylog4 = getMylog("panCookieManager");
var PAN_KEYS = ["quarkck", "quarkck_novip", "guangya", "_115ck", "_115pwd", "baiduck"];
var SNAPSHOT_KEY = "pan_snapshot_v2";
var SNAPSHOT_TTL = 30 * 60 * 1e3;
var CHECK_KEY_PREFIX = "pan_check_";
var CHECK_TTL = 30 * 60 * 1e3;
var INIT_FAIL_AT = "pan_init_fail_at";
var INIT_FAIL_MSG = "pan_init_fail_msg";
var INIT_FAIL_COOLDOWN = 60 * 1e3;
var PAN_JSON_MISSING_AT = "pan_json_missing_at";
var lastInitTag = "";
var initPansPromise = null;
var isFresh = (at, ttl) => Number(at) > 0 && Date.now() - Number(at) < ttl;
var panStatus = {
  quark: { valid: false, msg: "未校验" },
  guangya: { valid: false, msg: "未校验" },
  pan115: { valid: false, msg: "未校验" },
  baidu: { valid: false, msg: "未校验" },
  uc: { valid: true, msg: "免登录模式" }
};
var isAbsoluteUrl = (url) => typeof url === "string" && /^(https?:\/\/|file:\/\/|\/|[a-zA-Z]:[\\/])/i.test(url.trim());
var isRelativeFilePath = (val) => typeof val === "string" && (val.includes("/") || val.includes("\\") || /\.(txt|json)$/i.test(val.trim()));
function resolveRelativeUrl(baseUrl, target) {
  if (!target || typeof target !== "string") return target;
  const trimmed = target.trim();
  if (!trimmed || isAbsoluteUrl(trimmed) || !isAbsoluteUrl(baseUrl)) return trimmed;
  const normalizedBase = baseUrl.split(/[?#]/)[0].replace(/\\/g, "/");
  const isUriScheme = /^(https?:\/\/|file:\/\/)/i.test(normalizedBase);
  const minParts = isUriScheme ? 3 : 1;
  const baseParts = normalizedBase.split("/");
  baseParts.pop();
  for (const part of trimmed.replace(/\\/g, "/").split("/")) {
    if (!part || part === ".") continue;
    if (part === "..") {
      if (baseParts.length > minParts) baseParts.pop();
    } else {
      baseParts.push(part);
    }
  }
  return baseParts.join("/");
}
function detectBaseAnchorUrl() {
  const root = detectSrcRoot();
  mylog4("🔎 [detectBaseAnchorUrl] 探测到的 src 根目录:", root || "(无)");
  if (isAbsoluteUrl(root)) {
    const derived = `${String(root).replace(/\/+$/, "")}/ckMap.js`;
    if (LocalCache.get("panUtils_ckMapUrl") !== derived) {
      LocalCache.set("panUtils_ckMapUrl", derived);
    }
    mylog4("🧭 [detectBaseAnchorUrl] 推导当前根锚点地址:", derived);
    return derived;
  }
  const cached = LocalCache.get("panUtils_ckMapUrl");
  if (isAbsoluteUrl(cached)) {
    mylog4("💾 [detectBaseAnchorUrl] 动态探测失败，回退命中缓存锚点 URL:", cached);
    return cached;
  }
  mylog4("❌ [detectBaseAnchorUrl] 未能探测到脚本根地址");
  return "";
}
async function readPanFile(baseAnchorUrl) {
  if (!isAbsoluteUrl(baseAnchorUrl)) return {};
  if (isFresh(LocalCache.get(PAN_JSON_MISSING_AT), SNAPSHOT_TTL)) return {};
  const panJsonUrl = resolveRelativeUrl(baseAnchorUrl, "config/pan.json");
  try {
    const res = await http(panJsonUrl, { timeout: 3e3 });
    const parsed = typeof res?.content === "string" ? safeJsonParse(res.content) : null;
    if (parsed && typeof parsed === "object" && !Array.isArray(parsed)) {
      const cleaned = {};
      for (const key of PAN_KEYS) {
        const val = parsed[key];
        if (typeof val === "string" ? val.trim() : val && typeof val === "object") cleaned[key] = val;
      }
      if (!Object.keys(cleaned).length) {
        LocalCache.set(PAN_JSON_MISSING_AT, String(Date.now()));
        mylog4("ℹ️ [pan.json] 存在但没有有效字段，回退到分文件配置");
        return {};
      }
      LocalCache.set(PAN_JSON_MISSING_AT, "0");
      mylog4("✅ [pan.json] 单文件配置加载成功，字段:", Object.keys(cleaned).join(", "));
      return cleaned;
    }
    LocalCache.set(PAN_JSON_MISSING_AT, String(Date.now()));
    mylog4("ℹ️ [pan.json] 不存在或内容为空，回退到分文件配置");
    return {};
  } catch (err) {
    LocalCache.set(PAN_JSON_MISSING_AT, String(Date.now()));
    mylog4("ℹ️ [pan.json] 读取失败，回退到分文件配置:", err?.message || err);
    return {};
  }
}
function readSnapshot() {
  const snap = LocalCache.getObject(SNAPSHOT_KEY);
  if (snap && snap.values && isFresh(snap.at, SNAPSHOT_TTL)) return snap;
  return null;
}
function writeSnapshot(values) {
  LocalCache.set(SNAPSHOT_KEY, { at: Date.now(), values });
}
async function resolvePanConfig(ext) {
  const extObj = ext && typeof ext === "object" && !Array.isArray(ext) ? ext : {};
  const customMapUrl = typeof ext === "string" && ext.trim() ? ext.trim() : extObj.ckMap || "";
  let baseAnchorUrl = isAbsoluteUrl(customMapUrl) ? customMapUrl : detectBaseAnchorUrl();
  if (isAbsoluteUrl(customMapUrl)) {
    LocalCache.set("panUtils_ckMapUrl", customMapUrl);
  }
  mylog4("🔍 [resolvePanConfig] 收到 ext:", ext, "锚点 URL:", baseAnchorUrl || "(空)");
  let remoteMap = {};
  if (isAbsoluteUrl(customMapUrl)) {
    try {
      mylog4("🌐 [resolvePanConfig] 开始请求自定义映射配置:", customMapUrl);
      const res = await http(customMapUrl, { timeout: 5e3 });
      const parsed = typeof res?.content === "string" ? safeJsonParse(res.content) : res?.content;
      if (parsed && typeof parsed === "object" && !Array.isArray(parsed)) {
        remoteMap = parsed;
        mylog4("✅ [resolvePanConfig] 自定义映射配置加载成功，包含字段:", Object.keys(remoteMap));
      } else {
        mylog4("⚠️ [resolvePanConfig] 自定义映射配置内容解析为空或非对象:", res?.content);
      }
    } catch (err) {
      mylog4(`❌ [resolvePanConfig] 读取自定义映射配置 [${customMapUrl}] 失败:`, err?.message || err);
    }
  }
  const panFile = await readPanFile(baseAnchorUrl);
  const merged = { ...ckMapConfig || {}, ...panFile, ...remoteMap, ...extObj };
  if (isAbsoluteUrl(baseAnchorUrl)) {
    for (const key of PAN_KEYS) {
      if (isRelativeFilePath(merged[key]) && !isAbsoluteUrl(merged[key])) {
        merged[key] = resolveRelativeUrl(baseAnchorUrl, merged[key]);
      }
    }
  }
  const pathSummary = {};
  for (const key of PAN_KEYS) pathSummary[key] = merged[key] || "";
  mylog4("📦 [resolvePanConfig] 最终网盘配置路径:\n" + JSON.stringify(pathSummary, null, 2));
  return merged;
}
async function fetchConfigValue(val, label, fallback = "") {
  if (!val) return fallback;
  const looksLikeLocalRelPath = isRelativeFilePath(val) && !/[=;]/.test(val);
  if (isAbsoluteUrl(val) || looksLikeLocalRelPath) {
    try {
      const res = await http(val, { timeout: 5e3 });
      return res?.content ? res.content : fallback;
    } catch (err) {
      mylog4(`⚠️ [initPans] 拉取 ${label} 失败 (${val}):`, err?.message || err);
      return fallback;
    }
  }
  if (isRelativeFilePath(val)) {
    mylog4(`⚠️ [initPans] 跳过非绝对路径 ${label}:`, val);
    return fallback;
  }
  return typeof val === "string" ? val : JSON.stringify(val);
}
function parseGuangyaConfig(raw) {
  if (raw && typeof raw === "object") return raw;
  const trimmed = String(raw || "").replace(/[\r\n]/g, "").trim();
  if (!trimmed) return {};
  return trimmed.startsWith("{") ? safeJsonParse(trimmed) : { refresh_token: trimmed };
}
async function initPans(ext, Tag = "", force = false) {
  mylog4(`${Tag} init${force ? " (强制刷新)" : ""}`);
  if (!force && lastInitTag) {
    mylog4("已经初始化过了:", lastInitTag);
    return;
  }
  if (initPansPromise) return await initPansPromise;
  initPansPromise = (async () => {
    const startAt = Date.now();
    let snapshotHit = false;
    try {
      let values = null;
      const snapshot = force ? null : readSnapshot();
      if (snapshot) {
        values = snapshot.values;
        snapshotHit = true;
        mylog4(`⚡ [initPans] 命中本地快照（${Math.round((Date.now() - snapshot.at) / 1e3)}s 前写入），跳过配置读取`);
      } else {
        const cfg = await resolvePanConfig(ext);
        const pwdSource = cfg._115pwd || (isAbsoluteUrl(cfg._115ck) ? cfg._115ck.replace(/115ck\.txt$/, "115pwd.txt") : "");
        const [quarkCk2, quarkVipCk2, guangyaRaw2, _115Ck2, _115Pwd2, baiduCk2] = await Promise.all([
          fetchConfigValue(cfg.quarkck, "quarkck"),
          fetchConfigValue(cfg.quarkck_novip, "quarkck_novip"),
          fetchConfigValue(cfg.guangya, "guangya", "{}"),
          fetchConfigValue(cfg._115ck, "_115ck"),
          fetchConfigValue(pwdSource, "_115pwd"),
          fetchConfigValue(cfg.baiduck, "baiduck")
        ]);
        values = {
          quarkck: quarkCk2,
          quarkck_novip: quarkVipCk2,
          guangya: guangyaRaw2,
          _115ck: _115Ck2,
          _115pwd: _115Pwd2,
          baiduck: baiduCk2
        };
        writeSnapshot(values);
      }
      const { quarkck: quarkCk, quarkck_novip: quarkVipCk, guangya: guangyaRaw, _115ck: _115Ck, _115pwd: _115Pwd, baiduck: baiduCk } = values;
      mylog4("📋 [initPans] 配置读取结果:", {
        quark: quarkCk ? maskCookieString(quarkCk) : "(空)",
        quark_vip: quarkVipCk ? maskCookieString(quarkVipCk) : "(空)",
        guangya: guangyaRaw && guangyaRaw !== "{}" ? maskCookieString(String(guangyaRaw)) : "(空)",
        _115: _115Ck ? maskCookieString(_115Ck) : "(空)",
        _115pwd: _115Pwd ? "***" : "(空)",
        baidu: baiduCk ? maskCookieString(baiduCk) : "(空)"
      });
      const guangyaConfig2 = parseGuangyaConfig(guangyaRaw);
      const activeQuarkCk = quarkCk || quarkVipCk;
      await Promise.all([
        activeQuarkCk ? quarkApi_default.setCookie(activeQuarkCk) : Promise.resolve(),
        quarkVipCk ? quarkApi_default.setNoVipCookie(quarkVipCk) : Promise.resolve(),
        Object.keys(guangyaConfig2).length > 0 ? guangyaApi_default.init(guangyaConfig2) : Promise.resolve(),
        _115Ck ? api115_default.setCookie(_115Ck) : Promise.resolve(),
        _115Pwd ? api115_default.setPassword(_115Pwd) : Promise.resolve(),
        baiduCk ? baiduApi_default.setCookie(baiduCk) : Promise.resolve()
      ]);
      panStatus.uc = { valid: true, msg: "免登录模式" };
      lastInitTag = Tag || "initialized";
      LocalCache.set(INIT_FAIL_AT, "0");
      LocalCache.set(INIT_FAIL_MSG, "");
      mylog4(`✅ [initPans] 初始化完成 (${lastInitTag}${snapshotHit ? ", 快照" : ", 读配置"}, 耗时 ${Date.now() - startAt}ms)`);
    } catch (err) {
      lastInitTag = "";
      LocalCache.set(INIT_FAIL_AT, String(Date.now()));
      LocalCache.set(INIT_FAIL_MSG, String(err?.message || err || "初始化失败"));
      mylog4(`❌ [initPans] 初始化异常 (耗时 ${Date.now() - startAt}ms):`, err?.message || err);
      throw err;
    } finally {
      initPansPromise = null;
    }
  })();
  return await initPansPromise;
}
var PAN_NAME_MAP = {
  quark: "夸克网盘",
  115: "115网盘",
  baidu: "百度网盘",
  guangya: "光鸭网盘"
};
var statusKeyOf = (key) => key === "115" ? "pan115" : key;
function getCachedCheck(key, ttl = CHECK_TTL) {
  const item = LocalCache.getObject(CHECK_KEY_PREFIX + key);
  if (item && item.ok && isFresh(item.at, ttl)) return item;
  return null;
}
function writeCachedCheck(key, res) {
  const statusKey = statusKeyOf(key);
  if (res?.valid) {
    LocalCache.set(CHECK_KEY_PREFIX + key, { ok: true, at: Date.now() });
    if (panStatus[statusKey]) panStatus[statusKey] = { valid: true, msg: "有效(缓存)" };
  } else {
    LocalCache.set(CHECK_KEY_PREFIX + key, { ok: false, at: 0 });
    if (panStatus[statusKey]) panStatus[statusKey] = { valid: false, msg: res?.msg || "已失效" };
  }
}
var checkInflight = /* @__PURE__ */ new Map();
async function checkPanCredential(key, ttl = CHECK_TTL) {
  const cached = getCachedCheck(key, ttl);
  if (cached) {
    const statusKey = statusKeyOf(key);
    if (panStatus[statusKey]) panStatus[statusKey] = { valid: true, msg: "有效(缓存)" };
    return { valid: true, msg: "有效(缓存)", cached: true };
  }
  if (checkInflight.has(key)) return await checkInflight.get(key);
  const task = (async () => {
    let res = { valid: true, msg: "有效" };
    try {
      switch (key) {
        case "quark":
          res = await quarkApi_default.checkCookie();
          break;
        case "115":
          res = await api115_default.checkCookie();
          break;
        case "baidu":
          res = await baiduApi_default.checkCookie();
          break;
        case "guangya":
          res = await guangyaApi_default.checkCookie();
          break;
        default:
          return res;
      }
    } catch (err) {
      res = { valid: false, msg: err?.message || "校验异常" };
    }
    const finalRes = res || { valid: false, msg: "校验失败" };
    writeCachedCheck(key, finalRes);
    return finalRes;
  })();
  checkInflight.set(key, task);
  try {
    return await task;
  } finally {
    checkInflight.delete(key);
  }
}
async function ensurePanReadyByKeys(keys = [], options = {}) {
  const { throwOnInvalid = true, precheck = true, checkTtl = CHECK_TTL } = options;
  const uniqueKeys = [...new Set(keys.filter((k) => k && k !== "uc"))];
  if (!uniqueKeys.length) return;
  const startAt = Date.now();
  if (initPansPromise) {
    mylog4("⏳ [ensurePanReady] 正在初始化中，等待复用本次任务...");
    await initPansPromise;
  }
  if (!lastInitTag) {
    try {
      await initPans({}, "auto", false);
    } catch (err) {
      mylog4("⚠️ [ensurePanReady] 初始化失败，沿用现有凭证继续:", err?.message || err);
    }
  }
  if (!precheck) {
    mylog4(`⚡ [ensurePanReady] 乐观模式跳过预检 (${Date.now() - startAt}ms)`);
    return;
  }
  const cachedKeys = [];
  const needKeys = [];
  for (const key of uniqueKeys) {
    if (getCachedCheck(key, checkTtl)) {
      cachedKeys.push(key);
      const statusKey = statusKeyOf(key);
      if (panStatus[statusKey]) panStatus[statusKey] = { valid: true, msg: "有效(缓存)" };
    } else {
      needKeys.push(key);
    }
  }
  if (cachedKeys.length) mylog4(`⚡ [ensurePanReady] 命中校验缓存: ${cachedKeys.join(", ")}`);
  if (!needKeys.length) {
    mylog4(`✅ [ensurePanReady] 全部命中缓存，直接放行 (${Date.now() - startAt}ms)`);
    return;
  }
  const firstChecks = await Promise.all(needKeys.map(async (key) => [key, await checkPanCredential(key, checkTtl)]));
  const firstSummary = {};
  const invalidKeys = [];
  for (const [key, res] of firstChecks) {
    firstSummary[key] = res.valid ? res.cached ? "有效(缓存)" : "有效" : `失效(${res.msg})`;
    if (!res.valid) invalidKeys.push(key);
  }
  mylog4(`🔎 [ensurePanReady] 凭证有效性检查: ${JSON.stringify(firstSummary)} (${Date.now() - startAt}ms)`);
  if (invalidKeys.length === 0) {
    LocalCache.set(INIT_FAIL_AT, "0");
    LocalCache.set(INIT_FAIL_MSG, "");
    mylog4(`✅ [ensurePanReady] 所需网盘凭证均有效，直接放行 (${Date.now() - startAt}ms)`);
    return;
  }
  const failAt = LocalCache.get(INIT_FAIL_AT);
  if (isFresh(failAt, INIT_FAIL_COOLDOWN)) {
    const lastMsg = LocalCache.get(INIT_FAIL_MSG) || "上次初始化失败";
    mylog4(`⏸️ [ensurePanReady] 初始化失败冷却中（${Math.round((Date.now() - Number(failAt)) / 1e3)}s 前），跳过重试: ${lastMsg}`);
    if (throwOnInvalid) throw new Error(`网盘凭证不可用：${lastMsg}`);
    return;
  }
  mylog4(`⚡ [ensurePanReady] 检测到 [${invalidKeys.join(", ")}] 缓存凭证缺失或已失效，从用户配置重新加载...`);
  try {
    await initPans({}, "auto", true);
  } catch (err) {
    const msg = `网盘凭证加载失败：${err?.message || err}`;
    mylog4(`❌ [ensurePanReady] ${msg}`);
    if (throwOnInvalid) throw new Error(msg);
    return;
  }
  const rechecks = await Promise.all(invalidKeys.map(async (key) => [key, await checkPanCredential(key, checkTtl)]));
  const recheckSummary = {};
  const stillInvalid = [];
  for (const [key, res] of rechecks) {
    recheckSummary[key] = res.valid ? "有效" : `失效(${res.msg})`;
    if (!res.valid) {
      stillInvalid.push(`${PAN_NAME_MAP[key] || key}: ${res.msg || "未配置或已失效"}`);
    }
  }
  mylog4(`🔎 [ensurePanReady] 用户配置重载后二次校验结果: ${JSON.stringify(recheckSummary)} (${Date.now() - startAt}ms)`);
  if (stillInvalid.length > 0) {
    const errMsg = `网盘凭证未配置或已失效 -> ${stillInvalid.join("；")}`;
    LocalCache.set(INIT_FAIL_AT, String(Date.now()));
    LocalCache.set(INIT_FAIL_MSG, errMsg);
    mylog4(`❌ [ensurePanReady] ${errMsg}`);
    if (throwOnInvalid) {
      throw new Error(errMsg);
    }
  } else {
    LocalCache.set(INIT_FAIL_AT, "0");
    LocalCache.set(INIT_FAIL_MSG, "");
    mylog4(`✅ [ensurePanReady] 用户配置重载后凭证校验全部通过 (${Date.now() - startAt}ms)`);
  }
}


// ===== UC 网盘 + PanUtils 聚合层（chunk-KR5RNDI5_8_yysm.js）=====
// ok影视js源/my/release/lib/ucApi.js

var mylog = getMylog("ucApi");
var API_URL = "https://pc-api.uc.cn/1/clouddrive/";
var kUC_UTKeyWord = "kUC_UTKeyWord";
var PR_TEMPLATE = "pr=UCBrowser&fr=pc&sys=darwin&ve=1.8.6&ut=" + kUC_UTKeyWord;
var DEFAULT_HEADERS = {
  "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) uc-cloud-drive/2.5.20 Chrome/100.0.4896.160 Electron/18.3.5.4-b478491100 Safari/537.36 Channel/pckk_other_ch",
  Referer: "https://drive.uc.cn",
  "Content-Type": "application/json"
};
var PLAY_USER_AGENT = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) uc-cloud-drive/1.8.5 Chrome/100.0.4896.160 Electron/18.3.5.16-b62cf9c50d Safari/537.36 Channel/ucpan_other_ch";
var UC_OPEN_API = {
  api: "https://open-api-drive.uc.cn",
  clientID: "5acf882d27b74502b7040b0c65519aa7",
  signKey: "l3srvtd7p42l0d0x1u8d7yc8ye9kki4d",
  appVer: "1.6.8",
  channel: "UCTVOFFICIALWEB",
  deviceID: "07b48aaba8a739356ab8107b5e230ad4"
};
var md5 = (str) => globalThis.CryptoJS.MD5(str).toString();
var sha256 = (str) => globalThis.CryptoJS.SHA256(str).toString();
var generateReqId = (deviceID, timestamp) => md5(deviceID + timestamp).slice(0, 16);
var generateXPanToken = (method, pathname, timestamp, signKey) => sha256(`${method}&${pathname}&${timestamp}&${signKey}`);
function pruneCookie(cookieStr) {
  if (!cookieStr) return "";
  const keepKeys = ["__puus", "_UP_A4A_11_", "__uid", "__kp", "__pus", "tfstk"];
  const cookieMap = /* @__PURE__ */ new Map();
  const items = cookieStr.split(";");
  for (const item of items) {
    const [rawKey, ...valParts] = item.trim().split("=");
    if (!rawKey) continue;
    const key = rawKey.trim();
    const value = valParts.join("=").trim();
    const isAttribute = /^(path|domain|expires|max-age|samesite|secure|httponly)$/i.test(key);
    if (keepKeys.includes(key) || !isAttribute && value) {
      cookieMap.set(key, value);
    }
  }
  return Array.from(cookieMap.entries()).map(([k, v]) => `${k}=${v}`).join("; ");
}
function extractUcShareInfo(url) {
  if (typeof url !== "string" || !url.trim()) return { shareId: "", folderId: "0", sharePwd: "" };
  const cleanUrl = url.trim();
  const m = /https?:\/\/drive\.uc\.cn\/s\/([^\\|#/?\s]+)/i.exec(cleanUrl);
  const shareId = m ? m[1] : "";
  let sharePwd = "";
  const pwdMatch = cleanUrl.match(/(?:pwd|passcode|提取码|密码)[=:\s]+([a-zA-Z0-9]+)/i);
  if (pwdMatch) {
    sharePwd = pwdMatch[1];
  }
  return { shareId, folderId: "0", sharePwd };
}
var ucApi = {
  _cookie: "",
  _token: "",
  _ut: "",
  _shareTokenCache: {},
  _noLoginCache: /* @__PURE__ */ new Map(),
  _saveDirId: null,
  _saveDirName: "ok影视",
  setToken(newToken) {
    this._token = (newToken || "").replace(/[\r\n]/g, "").trim();
    LocalCache.set("ucApi_token", this._token);
    if (this._token) {
      mylog("✅ UC网盘 Open API Token 已配置生效");
    }
  },
  getToken() {
    if (!this._token) {
      this._token = LocalCache.get("ucApi_token") || "";
    }
    return this._token;
  },
  setCookie(newCookie) {
    this._cookie = pruneCookie((newCookie || "").replace(/[\r\n]/g, "").trim());
    this._ut = "";
    LocalCache.set("ucApi_cookie", this._cookie);
    if (this._cookie) {
      mylog("✅ UC网盘 Cookie 已配置生效");
    }
  },
  getCookie() {
    if (!this._cookie) {
      this._cookie = LocalCache.get("ucApi_cookie") || "";
    }
    return this._cookie;
  },
  getHeaders(extraHeaders = {}) {
    const headers = {
      ...DEFAULT_HEADERS,
      ...extraHeaders
    };
    const ck = this.getCookie();
    if (ck) {
      headers["Cookie"] = ck;
    }
    return headers;
  },
  getPlayHeaders() {
    const ck = this.getCookie();
    if (!ck) {
      return {
        Referer: "https://drive.uc.cn/",
        "User-Agent": PLAY_USER_AGENT
      };
    }
    const list = ck.split(";");
    const newList = [];
    for (const item of list) {
      if (item.includes("_UP_A4A_11_") || item.includes("tfstk") || item.includes("__uid") || item.includes("__pus") || item.includes("__kp") || item.includes("__puus")) {
        newList.push(item.trim());
      }
    }
    return {
      Cookie: newList.join("; "),
      Referer: "https://drive.uc.cn/",
      "User-Agent": PLAY_USER_AGENT
    };
  },
  isUcShareLink(url) {
    if (typeof url !== "string" || !url.trim()) return false;
    return /drive\.uc\.cn\/s\/([^\\|#/?\s]+)/i.test(url.trim());
  },
  isShareLink(url) {
    return this.isUcShareLink(url);
  },
  extractShareData(url) {
    return extractUcShareInfo(url);
  },
  /**
   * 免登录/公开分享专用接口请求（参考猫源 VJ 函数，不带 Cookie 与 UT，纯净请求）
   */
  async shareApi(url, data = null, method = "post", retry = 3) {
    const options = {
      method: method.toLowerCase(),
      headers: {
        "User-Agent": DEFAULT_HEADERS["User-Agent"],
        Referer: "https://drive.uc.cn",
        "Content-Type": "application/json",
        Accept: "application/json, text/plain, */*"
      }
    };
    if (data !== null && options.method !== "get") {
      options.body = typeof data === "string" ? data : JSON.stringify(data);
    }
    let leftRetry = retry;
    const cleanUrl = url.replace(/^\/+/, "");
    while (leftRetry > 0) {
      try {
        const res = await http(API_URL + cleanUrl, options);
        const parsed = typeof res?.content === "string" ? safeJsonParse(res.content) : res?.content;
        if (parsed) return parsed;
      } catch (e) {
        mylog("UC Share API 请求异常:", e?.message || e);
      }
      leftRetry--;
      if (leftRetry > 0) {
        await new Promise((resolve) => setTimeout(resolve, 1e3));
      }
    }
    return {};
  },
  async api(url, data = null, method = "post", retry = 3) {
    if (url.includes(kUC_UTKeyWord)) {
      if (!this._ut && this.getCookie()) {
        try {
          const utRes = await http(API_URL + "file", {
            method: "get",
            headers: this.getHeaders()
          });
          if (utRes?.content && typeof utRes.content === "string" && utRes.content.length > 0 && !utRes.content.startsWith("{")) {
            this._ut = utRes.content.trim();
          }
        } catch (e) {
          mylog("获取 UC UT 失败:", e?.message || e);
        }
      }
      if (this._ut) {
        url = url.replace(kUC_UTKeyWord, this._ut);
      } else {
        url = url.replace(`&ut=${kUC_UTKeyWord}`, "");
      }
    }
    let leftRetry = retry;
    while (leftRetry > 0) {
      try {
        const options = {
          method: method.toLowerCase(),
          headers: this.getHeaders()
        };
        if (data !== null && options.method !== "get") {
          options.body = typeof data === "string" ? data : JSON.stringify(data);
        }
        const res = await http(API_URL + url, options);
        if (res?.status === 401) {
          mylog("❌ UC网盘登录失效，请重新配置 Cookie");
          return {};
        }
        const setCookie = res?.headers?.["set-cookie"] || res?.headers?.["Set-Cookie"];
        if (setCookie && this.getCookie()) {
          const puusMatch = [setCookie].join(";;;").match(/__puus=([^;]+)/);
          const oldMatch = this.getCookie().match(/__puus=([^;]+)/);
          if (puusMatch && oldMatch && oldMatch[1] !== puusMatch[1]) {
            this.setCookie(this.getCookie().replace(/__puus=[^;]+/, `__puus=${puusMatch[1]}`));
          }
        }
        const parsed = typeof res?.content === "string" ? safeJsonParse(res.content) : res?.content;
        if (parsed) return parsed;
      } catch (e) {
        mylog("UC API 请求异常:", e?.message || e);
      }
      leftRetry--;
      if (leftRetry > 0) {
        await new Promise((resolve) => setTimeout(resolve, 1e3));
      }
    }
    return {};
  },
  async getShareToken(shareData) {
    if (!shareData?.shareId) return null;
    if (!this._shareTokenCache[shareData.shareId]) {
      const shareToken = await this.shareApi(`share/sharepage/token?pr=UCBrowser&fr=pc`, {
        pwd_id: shareData.shareId,
        passcode: shareData.sharePwd || ""
      });
      if (shareToken?.data?.stoken) {
        this._shareTokenCache[shareData.shareId] = shareToken.data;
      } else {
        mylog("getShareToken 失败:", JSON.stringify(shareToken));
      }
    }
    return this._shareTokenCache[shareData.shareId] || null;
  },
  async batchCheckValidShareLinks(ucLinks = []) {
    const validLinks = [];
    await Promise.all(
      ucLinks.map(async (link) => {
        const shareData = this.extractShareData(link);
        if (!shareData?.shareId) return;
        const tokenData = await this.getShareToken(shareData);
        if (tokenData?.stoken) {
          validLinks.push({ link, shareId: shareData.shareId, stoken: tokenData.stoken });
        }
      })
    );
    return validLinks;
  },
  async getFilesByShareUrl(shareUrl) {
    const shareData = typeof shareUrl === "string" ? this.extractShareData(shareUrl) : shareUrl;
    if (!shareData?.shareId) return { videos: [], movieName: "" };
    const tokenData = await this.getShareToken(shareData);
    if (!tokenData?.stoken) return { videos: [], movieName: "" };
    const movieName = tokenData.title || "";
    const videos = [];
    const listFolder = async (folderId, page = 1) => {
      const pageSize = 100;
      const listData = await this.shareApi(
        `share/sharepage/detail?pr=UCBrowser&fr=pc&pwd_id=${shareData.shareId}&stoken=${encodeURIComponent(tokenData.stoken)}&pdir_fid=${folderId}&force=0&_page=${page}&_size=${pageSize}&_sort=file_type:asc,file_name:asc`,
        null,
        "get"
      );
      const items = listData?.data?.list || [];
      if (items.length === 0) return;
      const subDirTasks = [];
      for (const item of items) {
        if (item.dir === true) {
          subDirTasks.push(listFolder(item.fid, 1));
        } else if (item.file === true && (item.category === 1 || item.obj_category === "video" || VIDEO_REGEX.test(item.file_name || ""))) {
          if (parseInt(item.size || 0, 10) < 1024 * 1024 * 5) continue;
          videos.push({
            fid: item.fid || "",
            file_name: item.file_name || "",
            size: item.size || 0,
            pdir_fid: item.pdir_fid || "",
            shareId: shareData.shareId,
            stoken: tokenData.stoken,
            share_fid_token: item.share_fid_token || ""
          });
        }
      }
      const total = listData?.metadata?._total || 0;
      if (page < Math.ceil(total / pageSize)) {
        subDirTasks.push(listFolder(folderId, page + 1));
      }
      if (subDirTasks.length > 0) {
        await Promise.all(subDirTasks);
      }
    };
    await listFolder(shareData.folderId || "0", 1);
    const panVideos = videos.map((v) => ({
      name: v.file_name,
      panType: "UC",
      data: v
    }));
    return { videos: panVideos, movieName };
  },
  async clearSaveDir() {
    if (!this._saveDirId) return;
    const res = await this.api(
      `file/delete?${PR_TEMPLATE}&pdir_fid=${this._saveDirId}&_page=1&_size=200&_sort=file_type:asc,name:desc`,
      {
        action_type: 2,
        filelist: [this._saveDirId],
        exclude_fids: []
      },
      "post"
    );
    if (res?.status === 200) {
      this._saveDirId = null;
    }
  },
  async createSaveDir() {
    const listData = await this.api(
      `file/sort?${PR_TEMPLATE}&pdir_fid=0&_page=1&_size=200&_sort=file_type:asc,name:desc`,
      null,
      "get"
    );
    const list = listData?.data?.list || [];
    for (const item of list) {
      if (item.file_name === this._saveDirName) {
        this._saveDirId = item.fid;
        await this.clearSaveDir();
        break;
      }
    }
    if (!this._saveDirId) {
      const create = await this.api(`file?${PR_TEMPLATE}`, {
        pdir_fid: "0",
        file_name: this._saveDirName,
        dir_path: "",
        dir_init_lock: false
      });
      if (create?.data?.fid) {
        this._saveDirId = create.data.fid;
      }
    }
  },
  async save({ shareId, stoken, fileId, fileToken }) {
    await this.createSaveDir();
    if (!this._saveDirId) return null;
    let token = stoken;
    if (!token) {
      const tokenData = await this.getShareToken({ shareId });
      token = tokenData?.stoken;
    }
    if (!token) return null;
    const saveResult = await this.api(`share/sharepage/save?${PR_TEMPLATE}`, {
      fid_list: [fileId],
      fid_token_list: [fileToken],
      to_pdir_fid: this._saveDirId,
      pwd_id: shareId,
      stoken: token,
      pdir_fid: "0",
      scene: "link"
    });
    const taskId = saveResult?.data?.task_id;
    if (!taskId) return null;
    for (let retry = 0; retry <= 3; retry++) {
      const taskResult = await this.api(
        `task?${PR_TEMPLATE}&task_id=${taskId}&retry_index=${retry}`,
        null,
        "get"
      );
      const fids = taskResult?.data?.save_as?.save_as_top_fids;
      if (Array.isArray(fids) && fids.length > 0) {
        return fids[0];
      }
      if (retry < 3) {
        await new Promise((resolve) => setTimeout(resolve, 1e3));
      }
    }
    return null;
  },
  async getDownloadUrl(fid) {
    const token = this.getToken();
    if (token) {
      try {
        const pathname = "/file";
        const timestamp = Math.floor(Date.now() / 1e3).toString() + "000";
        const deviceID = UC_OPEN_API.deviceID;
        const reqId = generateReqId(deviceID, timestamp);
        const xPanToken = generateXPanToken("GET", pathname, timestamp, UC_OPEN_API.signKey);
        const query = [
          `req_id=${reqId}`,
          `access_token=${encodeURIComponent(token)}`,
          `app_ver=${UC_OPEN_API.appVer}`,
          `device_id=${deviceID}`,
          "device_brand=Xiaomi",
          "platform=tv",
          "device_name=M2004J7AC",
          "device_model=M2004J7AC",
          "build_device=M2004J7AC",
          "build_product=M2004J7AC",
          "device_gpu=Adreno%20(TM)%20550",
          "activity_rect=%7B%7D",
          `channel=${UC_OPEN_API.channel}`,
          "method=streaming",
          "group_by=source",
          `fid=${encodeURIComponent(fid)}`,
          "resolution=low,normal,high,super,2k,4k",
          "support=dolby_vision"
        ].join("&");
        const res = await http(`${UC_OPEN_API.api}/file?${query}`, {
          method: "get",
          headers: {
            "User-Agent": "Mozilla/5.0 (Linux; U; Android 9; zh-cn; RMX1931 Build/PQ3A.190605.05081124) AppleWebKit/533.1 (KHTML, like Gecko) Mobile Safari/533.1",
            Connection: "Keep-Alive",
            "x-pan-tm": timestamp,
            "x-pan-token": xPanToken,
            "content-type": "text/plain;charset=UTF-8",
            "x-pan-client-id": UC_OPEN_API.clientID
          }
        });
        const parsed = typeof res?.content === "string" ? safeJsonParse(res.content) : res?.content;
        const videoInfo = parsed?.data?.video_info?.filter((t) => t.accessable)?.[0];
        if (videoInfo?.url) {
          return { url: videoInfo.url, isOpenAPI: true };
        }
      } catch (e) {
        mylog("UC Open API 获取直链失败，降级传统方式:", e?.message || e);
      }
    }
    const down = await this.api(`file/download?${PR_TEMPLATE}&uc_param_str=`, {
      fids: [fid]
    });
    const url = down?.data?.[0]?.download_url || null;
    return url ? { url, isOpenAPI: false } : null;
  },
  async getLiveTranscoding(fid) {
    const transcoding = await this.api(`file/v2/play?${PR_TEMPLATE}`, {
      fid,
      resolutions: "normal,low,high,super,2k,4k",
      supports: "fmp4"
    });
    const nameMap = {
      FOUR_K: "4K",
      SUPER: "超清",
      HIGH: "高清",
      NORMAL: "流畅"
    };
    const list = transcoding?.data?.video_list || [];
    return list.map((video) => ({
      url: video?.video_info?.url,
      name: nameMap[video?.video_info?.resoultion] ?? video?.video_info?.resoultion,
      priority: video?.video_info?.width || 0
    })).filter((item) => item.url && item.name).sort((a, b) => b.priority - a.priority);
  },
  async buildPlayResponse(fid) {
    const [rawRes, transcodingUrls] = await Promise.all([
      this.getDownloadUrl(fid),
      this.getLiveTranscoding(fid)
    ]);
    if (!rawRes?.url && transcodingUrls.length === 0) {
      return JSON.stringify({ parse: 0, url: "", error: "获取UC网盘播放地址失败，请检查 Cookie 状态" });
    }
    if (rawRes?.isOpenAPI) {
      return JSON.stringify({ parse: 0, url: rawRes.url });
    }
    const headers = this.getPlayHeaders();
    const urlList = [];
    if (rawRes?.url) {
      urlList.push("原画", rawRes.url);
    }
    for (const item of transcodingUrls) {
      urlList.push(item.name, item.url);
    }
    return JSON.stringify({
      parse: 0,
      url: urlList.length === 2 ? urlList[1] : urlList,
      header: headers
    });
  },
  async getMyRootUcFiles(pdir_fid = "0", page = 1) {
    const resData = await this.api(
      `file/sort?${PR_TEMPLATE}&uc_param_str=&pdir_fid=${pdir_fid}&_page=${page}&_size=${200}&_fetch_total=1&_fetch_sub_dirs=0&_sort=file_type:asc,file_name:asc`,
      null,
      "get"
    );
    return resData?.data?.list || [];
  },
  async detail_getVodPlayInfo_fromShareLinks(ucLinks = []) {
    const result = {
      vod_name: "",
      vod_play_from: "",
      vod_play_url: "",
      vod_content: ""
    };
    const playFromList = [];
    const playUrlList = [];
    const validLinks = ucLinks.filter((link) => this.isUcShareLink(link));
    const linkResults = await Promise.all(
      validLinks.map(async (shareLink, i) => {
        try {
          const { videos, movieName } = await this.getFilesByShareUrl(shareLink);
          return { i, shareLink, videos, movieName };
        } catch (err) {
          mylog(`解析UC分享链接失败: ${shareLink}`, err?.message || err);
          return null;
        }
      })
    );
    for (const item of linkResults) {
      if (!item || !item.videos || item.videos.length === 0) continue;
      const { i, shareLink, videos, movieName } = item;
      try {
        if (!result.vod_name && movieName) {
          result.vod_name = movieName;
        }
        result.vod_content += `${shareLink}
`;
        const rawList = videos.map((v) => v.data);
        const sortedVideos = typeof sortVideoList === "function" ? sortVideoList(rawList) : rawList;
        const currentUrls = sortedVideos.map((v) => {
          const videoInfoObj = {
            fid: v.fid,
            shareId: v.shareId,
            stoken: v.stoken,
            share_fid_token: v.share_fid_token
          };
          const videoName = formatVideoName(v.file_name, v.size);
          return `${videoName}$${JSON.stringify(videoInfoObj)}`;
        });
        if (currentUrls.length > 0) {
          const basePrefix = ucLinks.length > 1 ? `UC#${i + 1}` : "UC";
          const hasCk = !!this.getCookie();
          if (!hasCk) {
            playFromList.push(`${basePrefix} (免登录) (${sortedVideos.length})`);
            playUrlList.push(currentUrls.join("#"));
          } else {
            playFromList.push(`${basePrefix} (无限) (${sortedVideos.length})`);
            playUrlList.push(currentUrls.join("#"));
            playFromList.push(`${basePrefix} (${sortedVideos.length})`);
            playUrlList.push(currentUrls.join("#"));
          }
        }
      } catch (err) {
        mylog(`组装UC分享链接结果失败: ${shareLink}`, err?.message || err);
      }
    }
    return {
      ...result,
      vod_name: result.vod_name || "UC网盘视频",
      vod_play_from: playFromList.join("$$$"),
      vod_play_url: playUrlList.join("$$$")
    };
  },
  /**
   * UC 免登录/直连播放获取逻辑（参考猫源 AMt 实现）
   */
  async playNoLoginShareVideo(videoInfo) {
    const info = typeof videoInfo === "string" ? safeJsonParse(videoInfo) : videoInfo;
    if (!info || !info.fid || !info.shareId) return null;
    const cacheKey = `${info.shareId}|${info.fid}`;
    const hit = this._noLoginCache.get(cacheKey);
    if (hit && Date.now() < hit.exp) {
      return hit.val;
    }
    let stoken = info.stoken || "";
    if (!stoken) {
      const tokenData = await this.getShareToken({ shareId: info.shareId });
      stoken = tokenData?.stoken || "";
    }
    if (!stoken) {
      mylog("playNoLoginShareVideo 获取 stoken 失败");
      return null;
    }
    const fidToken = info.share_fid_token || "";
    const queries = ["pr=UCBrowser&fr=wechat", "pr=UCBrowser&fr=pc"];
    for (const q of queries) {
      try {
        const bodyObj = {
          fids: [info.fid],
          fids_token: fidToken ? [fidToken] : [],
          pwd_id: info.shareId,
          stoken,
          speedup_session: ""
        };
        const res = await this.shareApi(`file/download?${q}`, bodyObj);
        const o = Array.isArray(res?.data) ? res.data[0] : res?.data;
        const dlUrl = o?.download_url || "";
        if (dlUrl && /^https?:\/\//i.test(dlUrl)) {
          const header = {
            "User-Agent": DEFAULT_HEADERS["User-Agent"],
            Referer: `${dlUrl}\\ `,
            "Accept-Encoding": "identity"
          };
          const result = JSON.stringify({
            parse: 0,
            url: dlUrl,
            header
          });
          this._noLoginCache.set(cacheKey, { val: result, exp: Date.now() + 6e4 });
          return result;
        }
      } catch (e) {
        mylog(`免登录下载接口 ${q} 异常:`, e?.message || e);
      }
    }
    return null;
  },
  async playUcVideoFromDetailVideoInfo(videoInfo) {
    if (!this.getCookie()) {
      return JSON.stringify({ parse: 0, url: "", error: "请先配置 UC 网盘 Cookie (或 ucck)" });
    }
    const info = typeof videoInfo === "string" ? safeJsonParse(videoInfo) : videoInfo;
    if (!info || !info.fid || !info.shareId) {
      return JSON.stringify({ parse: 0, url: "", error: "无效的UC视频参数" });
    }
    const savedFid = await this.save({
      shareId: info.shareId,
      stoken: info.stoken,
      fileId: info.fid,
      fileToken: info.share_fid_token
    });
    if (!savedFid) {
      return JSON.stringify({ parse: 0, url: "", error: "UC转存失败，可能空间不足或Cookie失效" });
    }
    return await this.buildPlayResponse(savedFid);
  },
  /**
   * 自动播放调度：无 Cookie 或用户选了免登录/无限线路时直接走免登录
   */
  async playUcAuto(videoInfo, flag = "") {
    const info = typeof videoInfo === "string" ? safeJsonParse(videoInfo) : videoInfo;
    const hasCk = !!this.getCookie();
    const isUnlimited = flag.includes("无限") || flag.includes("免登录");
    if (!hasCk || isUnlimited) {
      mylog("🚀 优先走 UC 免登录直连播放流程");
      const noLoginRes = await this.playNoLoginShareVideo(info);
      if (noLoginRes) return noLoginRes;
      if (hasCk) {
        mylog("UC 免登录获取失败，尝试降级到账号转存播放...");
        try {
          const playRes = await this.playUcVideoFromDetailVideoInfo(info);
          if (playRes && !playRes.includes('"error"')) {
            return playRes;
          }
        } catch (e) {
          mylog("UC 账号转存播放异常:", e?.message || e);
        }
      }
      return JSON.stringify({
        parse: 0,
        url: "",
        error: hasCk ? "UC网盘免登录与转存均获取失败，请检查资源状态或 Cookie" : "UC网盘免登录播放失败，该资源可能需要登录转存，请在配置中添加 UC 网盘 Cookie (ucck)"
      });
    }
    try {
      const playRes = await this.playUcVideoFromDetailVideoInfo(info);
      if (playRes && !playRes.includes('"error"')) {
        return playRes;
      }
    } catch (e) {
      mylog("UC 账号转存播放异常，尝试备用直连:", e?.message || e);
    }
    const fallbackNoLogin = await this.playNoLoginShareVideo(info);
    if (fallbackNoLogin) return fallbackNoLogin;
    return JSON.stringify({
      parse: 0,
      url: "",
      error: "UC网盘视频转存及直链获取失败，请检查 Cookie 状态或网络"
    });
  },
  async play(videoInfo, flag = "") {
    return await this.playUcAuto(videoInfo, flag);
  },
  async playUcVideoFromMyFid(fid) {
    if (!this.getCookie()) {
      return JSON.stringify({ parse: 0, url: "", error: "请先配置 UC 网盘 Cookie (或 ucck)" });
    }
    if (!fid) {
      return JSON.stringify({ parse: 0, url: "", error: "无效的文件ID" });
    }
    return await this.buildPlayResponse(fid);
  },
  async pushDetail(ucLinks, customVod = {}) {
    const links = Array.isArray(ucLinks) ? ucLinks : [ucLinks];
    const playInfo = await this.detail_getVodPlayInfo_fromShareLinks(links);
    const vod = {
      ...playInfo,
      ...customVod,
      vod_play_from: playInfo.vod_play_from || customVod.vod_play_from || "",
      vod_play_url: playInfo.vod_play_url || customVod.vod_play_url || "",
      vod_content: [customVod.vod_content, playInfo.vod_content].filter(Boolean).join("\n")
    };
    return JSON.stringify({ list: [vod] });
  }
};
var ucApi_default = ucApi;

// ok影视js源/my/release/lib/PanUtils.js
var mylog2 = getMylog("PanUtils");
var SUBTITLE_SERVER_URL = "https://subs.0256520.xyz/api/subs?kw=";
function getFanhaoFrom(kw) {
  if (!kw) return "";
  let text = typeof kw === "object" ? kw.vod_name || kw.name || "" : String(kw);
  text = text.trim();
  if (!text) return "";
  const standardPattern = /^[a-zA-Z]{2,6}-\d{2,5}$/;
  if (standardPattern.test(text)) {
    return text.toUpperCase();
  }
  const match = text.match(/([a-zA-Z]{2,6})-?(\d{2,5})/i);
  let keyword = "";
  if (match) {
    keyword = `${match[1].toUpperCase()}-${match[2]}`;
  }
  return keyword;
}
function selectBestSubtitle(subs) {
  if (!Array.isArray(subs) || subs.length === 0) return null;
  const getScore = (sub) => {
    const name = (sub.name || "").toLowerCase();
    const url = (sub.url || "").toLowerCase();
    if (url.includes("zh-cn") || name.includes("简体")) return 3;
    if (url.includes("jp-zh-cn") || name.includes("jp-zh")) return 2;
    if (url.includes("eng-zh") || name.includes("英")) return 1;
    return 0;
  };
  let sortedSubs = [...subs].sort((a, b) => getScore(b) - getScore(a));
  return sortedSubs[0];
}
async function refreshSubtitle(sub) {
  mylog2("准备刷新字幕:", sub);
  let port = 9978;
  if (typeof getPort === "function") {
    try {
      port = await getPort() || 9978;
    } catch (_) {
    }
  }
  let subUrl = "";
  if (typeof sub === "string") {
    subUrl = sub;
  } else if (sub) {
    subUrl = sub.url || sub.path || "";
  }
  if (!subUrl) {
    throw new Error("没有有效的字幕链接");
  }
  let targetApi = `http://127.0.0.1:${port}/action`;
  let refreshUrl = targetApi + "?do=refresh&type=subtitle&path=" + encodeURIComponent(subUrl);
  mylog2(`正在请求刷新地址: ${refreshUrl}`);
  let response = await http(refreshUrl);
  let result = safeJsonParse(response?.content || response);
  mylog2("字幕刷新成功，返回结果:", result);
  return result;
}
async function getPushSubsBykw(kw, refresh = true) {
  try {
    const keyword = getFanhaoFrom(kw);
    if (!keyword) return [];
    mylog2(`原始文本: "${kw}" -> 提取出的番号: "${keyword}"`);
    const res = await http(`${SUBTITLE_SERVER_URL}${keyword}`, {
      timeout: 2e4
    });
    const data = safeJsonParse(res?.content);
    mylog2("获取到的字幕列表:", data?.subs);
    const subs = data?.subs || [];
    if (subs.length > 0 && refresh) {
      const bestSub = selectBestSubtitle(subs);
      if (bestSub) {
        await refreshSubtitle(bestSub).catch((err) => mylog2("预加载首选字幕失败:", err));
      }
    }
    return {
      subs,
      fanhao: keyword
    };
  } catch (err) {
    mylog2("获取字幕异常:", err);
    return [];
  }
}
var PAN_PROVIDERS = [
  { key: "quark", name: "夸克", api: quarkApi_default, match: (l) => quarkApi_default.isShareLink(l) || l.includes("quark") },
  { key: "uc", name: "UC", api: ucApi_default, match: (l) => ucApi_default.isShareLink(l) || l.includes("uc.cn") },
  { key: "baidu", name: "百度", api: baiduApi_default, match: (l) => baiduApi_default.isShareLink(l) || l.includes("pan.baidu.com") },
  { key: "115", name: "115", api: api115_default, match: (l) => api115_default.isShareLink(l) },
  { key: "guangya", name: "光鸭", api: guangyaApi_default, match: (l) => guangyaApi_default.isShareLink(l) || l.includes("guangya") }
];
var PUSH_DETAIL_CACHE = /* @__PURE__ */ new Map();
var PUSH_DETAIL_CACHE_TTL_MS = 2 * 60 * 1e3;
function getPushDetailCache(key) {
  const hit = PUSH_DETAIL_CACHE.get(key);
  if (!hit) return null;
  if (Date.now() > hit.expireAt) {
    PUSH_DETAIL_CACHE.delete(key);
    return null;
  }
  return hit.value;
}
function setPushDetailCache(key, value) {
  if (PUSH_DETAIL_CACHE.size >= 50) {
    const oldestKey = PUSH_DETAIL_CACHE.keys().next().value;
    if (oldestKey !== void 0) PUSH_DETAIL_CACHE.delete(oldestKey);
  }
  PUSH_DETAIL_CACHE.set(key, { value, expireAt: Date.now() + PUSH_DETAIL_CACHE_TTL_MS });
}
async function pushDetail(links, vod = {}) {
  var _a;
  try {
    mylog2("🔥 [pushDetail] 收到链接数据：", links, "自定义元数据:", vod);
    let linksObj = {};
    let rawLinks = [];
    let targetLinks = links;
    let customVod = vod;
    if (!Array.isArray(links) && typeof links === "object" && links !== null && (links.links || links.vod)) {
      targetLinks = links.links || links;
      customVod = links.vod || vod;
    }
    if (Array.isArray(targetLinks)) {
      mylog2("📂 [pushDetail] 检测到传入的是链接数组，开始智能分类...");
      for (const link of targetLinks) {
        if (typeof link !== "string") continue;
        rawLinks.push(link);
        for (const p of PAN_PROVIDERS) {
          if (p.match(link)) {
            (linksObj[_a = p.key] ?? (linksObj[_a] = [])).push(link);
            break;
          }
        }
      }
    } else if (typeof targetLinks === "object" && targetLinks !== null) {
      linksObj = targetLinks;
      for (const val of Object.values(linksObj)) {
        if (Array.isArray(val)) {
          rawLinks.push(...val.filter((v) => typeof v === "string"));
        } else if (typeof val === "string") {
          rawLinks.push(val);
        }
      }
    } else if (typeof targetLinks === "string") {
      rawLinks = [targetLinks];
      mylog2("🔗 [pushDetail] 检测到传入的是单条字符串/链接");
      if (targetLinks.includes("magnet:") || targetLinks.includes("ed2k:")) {
        const is115 = targetLinks.startsWith("115");
        await ensurePanReadyByKeys([is115 ? "115" : "guangya"]);
        return is115 ? await api115_default.detail_getVodPlayInfo_fromClink(targetLinks.replace(/^115\s*/, "")) : await guangyaApi_default.getVodDetailFromClink(targetLinks);
      }
      for (const p of PAN_PROVIDERS) {
        if (p.match(targetLinks)) {
          await ensurePanReadyByKeys([p.key], { throwOnInvalid: false });
          return await p.api.pushDetail([targetLinks], customVod);
        }
      }
      if (targetLinks.includes("http") || targetLinks.includes("file://")) {
        return JSON.stringify({
          list: [{
            vod_name: customVod?.vod_name || "直链播放",
            vod_play_from: "直链",
            vod_play_url: `播放$${targetLinks}`,
            vod_pic: customVod?.vod_pic || "https://img.icons8.com/color/480/video-playlist.png",
            vod_content: customVod?.vod_content || targetLinks
          }]
        });
      }
      throw new Error("不支持的推送链接");
    } else {
      throw new Error("不支持的参数类型");
    }
    mylog2("⚡ [pushDetail] 开始并发解析各网盘链接...");
    let lastError = null;
    const validEntries = Object.entries(linksObj).map(([key, val]) => [key, [...new Set([].concat(val).filter(Boolean))]]).filter(([_, list]) => list.length > 0);
    const cacheKey = JSON.stringify({
      entries: validEntries,
      vodName: customVod?.vod_name || ""
    });
    const cachedDetail = getPushDetailCache(cacheKey);
    if (cachedDetail) {
      mylog2("⚡ [pushDetail] 命中详情页缓存，直接返回");
      return cachedDetail;
    }
    const neededPanKeys = validEntries.map(([key]) => PAN_PROVIDERS.find((p) => key.toLowerCase().includes(p.key))?.key).filter(Boolean);
    await ensurePanReadyByKeys(neededPanKeys, { throwOnInvalid: false });
    const results = await Promise.all(
      validEntries.map(async ([key, val]) => {
        const linkList = [].concat(val).filter(Boolean);
        try {
          let res = null;
          const provider = PAN_PROVIDERS.find((p) => key.toLowerCase().includes(p.key));
          if (provider && provider.api?.detail_getVodPlayInfo_fromShareLinks) {
            res = await provider.api.detail_getVodPlayInfo_fromShareLinks(linkList, false);
          }
          if (typeof res === "string") {
            try {
              res = JSON.parse(res);
            } catch (e) {
            }
          }
          return res?.list || (Array.isArray(res) ? res : [res]);
        } catch (e) {
          mylog2(`❌ [pushDetail] 网盘 [${key}] 解析异常:`, e);
          lastError = e;
          return [];
        }
      })
    );
    const allVodList = results.flat().filter((v) => v && (v.vod_play_url || v.vod_play_from));
    mylog2(`📦 [pushDetail] 解析完成，有效视频源总数: ${allVodList.length}`);
    if (!allVodList.length) {
      throw lastError || new Error("未获取到有效视频");
    }
    let primary = allVodList[0];
    primary.vod_play_from = allVodList.map((v) => v.vod_play_from).filter(Boolean).join("$$$");
    primary.vod_play_url = allVodList.map((v) => v.vod_play_url).filter(Boolean).join("$$$");
    const contents = allVodList.map((v) => v.vod_content).filter(Boolean);
    primary.vod_content = contents.join("\n");
    let finalVod = primary;
    if (customVod && typeof customVod === "object") {
      finalVod = {
        ...primary,
        ...customVod,
        vod_play_from: primary.vod_play_from,
        vod_play_url: primary.vod_play_url
      };
      if (customVod.vod_content) {
        finalVod.vod_content = customVod.vod_content + "\n" + primary.vod_content;
      }
    }
    const resultStr = JSON.stringify({ list: [finalVod] });
    setPushDetailCache(cacheKey, resultStr);
    return resultStr;
  } catch (err) {
    mylog2("❌ [pushDetail] 错误:", err);
    return backErr(err);
  }
}
async function pushPlay(flag, id, vipFlags) {
  mylog2(`🔥 [pushPlay] 收到播放请求 -> flag: ${flag}, id: ${id}`);
  try {
    if (id.startsWith("http")) {
      mylog2("🌐 [pushPlay] 识别为直链播放");
      return JSON.stringify({ parse: 0, url: id });
    }
    const info = typeof id === "string" ? safeJsonParse(id) : id;
    if (flag.includes("光鸭")) {
      await ensurePanReadyByKeys(["guangya"]);
      mylog2("🦆 [pushPlay] 走光鸭播放逻辑");
      const fileName = info?.fileName || info?.n || "";
      if (flag.includes("光鸭离线") || fileName) {
        mylog2("⏳ [pushPlay] 触发后台异步番号字幕获取与刷新...", fileName);
        getPushSubsBykw(fileName).catch((err) => mylog2("后台获取字幕失败:", err));
      }
      return await guangyaApi_default.playGuangyaFromVideoFileInfo(info);
    }
    if (flag.includes("115磁")) {
      await ensurePanReadyByKeys(["115"]);
      mylog2("🧲 [pushPlay] 走115磁力播放逻辑");
      const fileName = info?.n || info?.fileName || "";
      if (fileName) {
        mylog2("⏳ [pushPlay] 触发115磁力后台异步番号字幕获取...", fileName);
        getPushSubsBykw(fileName).catch((err) => mylog2("后台获取字幕失败:", err));
      }
      return await api115_default.playVideoFromMyNewFile(info);
    }
    if (flag.includes("115")) {
      await ensurePanReadyByKeys(["115"]);
      mylog2("☁️ [pushPlay] 走115网盘播放逻辑");
      return await api115_default.playVideoFromDetailVideoInfo(info);
    }
    if (flag.includes("夸克")) {
      await ensurePanReadyByKeys(["quark"]);
      mylog2("🪐 [pushPlay] 走夸克播放逻辑");
      return await quarkApi_default.playQuarkVideoFromDetailVideoInfo(info, flag);
    }
    if (flag.includes("百度")) {
      await ensurePanReadyByKeys(["baidu"]);
      mylog2("🐾 [pushPlay] 走百度网盘播放逻辑");
      return await baiduApi_default.playBaiduVideoFromDetailVideoInfo(info);
    }
    if (flag.includes("UC") || flag.includes("uc")) {
      mylog2("⚡ [pushPlay] 走UC网盘播放逻辑");
      return await ucApi_default.play(info, flag);
    }
    for (const p of PAN_PROVIDERS) {
      if (flag.includes(p.name) || p.key && flag.toLowerCase().includes(p.key)) {
        mylog2(`🚀 [pushPlay] 走 ${p.name} 网盘播放逻辑`);
        return await p.api.play(info, flag);
      }
    }
    throw new Error("不支持的播放标识");
  } catch (err) {
    mylog2("❌ [pushPlay] 错误:", err);
    return backErr(err);
  }
}
async function panProxy(params) {
  return await quarkApi_default.proxyImg(params);
}


// ============================================================
// 扫码登录（夸克 / 115 / 百度 / 光鸭；UC 免登录直连，无需扫码）
// 流程：detail 打开扫码条目 -> 申请二维码（vod_pic 显示）-> 后台轮询
//       + 每次刷新 detail 时再查一次 -> 成功后 Cookie 存使用者本机 local
//       并立即注入聚合库生效。二维码有效期约 2-3 分钟，过期刷新重开。
// ============================================================
const __xqUa = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36";
const __xqProviders = [
  { key: "quark", name: "夸克网盘", app: "夸克 App", storeKey: "quarkck" },
  { key: "115", name: "115网盘", app: "115 App", storeKey: "_115ck" },
  { key: "baidu", name: "百度网盘", app: "百度网盘 App", storeKey: "baiduck" },
  { key: "guangya", name: "光鸭网盘", app: "光鸭 App", storeKey: "guangya_refresh_token" },
  { key: "uc", name: "UC网盘", app: "", storeKey: "" },
];
const __xqQrSessions = {}; // key -> session（内存态，含后台轮询标记）
function __xqProvider(key) {
  return __xqProviders.find(function (p) { return p.key === key; }) || null;
}
function __xqHasCredential(key) {
  const env = __xqEnvCookie();
  if (key === "uc") return true;
  if (key === "guangya") return !!(env.guangya_refresh_token || env.guangya_access_token ||
    __xqCookieStore.guangya_refresh_token || __xqCookieStore.guangya_access_token);
  const p = __xqProvider(key);
  return !!(p && (env[p.storeKey] || __xqCookieStore[p.storeKey]));
}
function __xqSleep(ms) { return new Promise(function (r) { setTimeout(r, ms); }); }
function __xqParseJsonSafe(text) {
  try { return JSON.parse(text); } catch (e) { return null; }
}

// ---------- 凭证生效：存文件 + 注入聚合库 + 校验 ----------
async function __xqApplyCredential(key, cred) {
  __xqCookieStore.updatedAt = __xqCookieStore.updatedAt || {};
  __xqCookieStore.updatedAt[key] = new Date().toISOString();
  if (key === "guangya") {
    if (cred.refresh_token) __xqCookieStore.guangya_refresh_token = cred.refresh_token;
    if (cred.access_token) __xqCookieStore.guangya_access_token = cred.access_token;
  } else {
    const p = __xqProvider(key);
    if (p && cred.cookie) __xqCookieStore[p.storeKey] = cred.cookie;
  }
  __xqSaveCookieStore();
  // 更新聚合库配置表并清掉旧的初始化快照/校验缓存
  try {
    const map = __xqBuildCkMap();
    Object.keys(map).forEach(function (k) { ckMapConfig[k] = map[k]; });
  } catch (e) {}
  try { LocalCache.remove(SNAPSHOT_KEY); } catch (e) {}
  try { LocalCache.remove(CHECK_KEY_PREFIX + key); } catch (e) {}
  try { LocalCache.set(INIT_FAIL_AT, "0"); LocalCache.set(INIT_FAIL_MSG, ""); } catch (e) {}
  let check = { valid: false, msg: "未校验" };
  try {
    if (key === "quark") {
      await quarkApi_default.setCookie(cred.cookie);
      check = await quarkApi_default.checkCookie();
    } else if (key === "115") {
      api115_default.setCookie(cred.cookie);
      check = await api115_default.checkCookie();
    } else if (key === "baidu") {
      baiduApi_default.setCookie(cred.cookie);
      check = await baiduApi_default.checkCookie();
    } else if (key === "guangya") {
      await guangyaApi_default.init({
        client_id: DEFAULT_CLIENT_ID,
        refresh_token: cred.refresh_token || "",
        access_token: cred.access_token || "",
        onTokenUpdated: async function (tokenObj) {
          if (tokenObj && tokenObj.refresh_token) {
            __xqCookieStore.guangya_refresh_token = tokenObj.refresh_token;
            if (tokenObj.access_token) __xqCookieStore.guangya_access_token = tokenObj.access_token;
            __xqSaveCookieStore();
          }
        },
      });
      check = await guangyaApi_default.checkCookie();
      try {
        const st = guangyaApi_default.getCurrentTokenState();
        if (st && st.refresh_token && st.refresh_token !== __xqCookieStore.guangya_refresh_token) {
          __xqCookieStore.guangya_refresh_token = st.refresh_token;
          if (st.access_token) __xqCookieStore.guangya_access_token = st.access_token;
          __xqSaveCookieStore();
        }
      } catch (e) {}
    }
  } catch (e) {
    check = { valid: false, msg: e.message || "校验异常" };
  }
  try {
    const sk = key === "115" ? "pan115" : key;
    if (panStatus[sk]) panStatus[sk] = { valid: !!check.valid, msg: check.msg || "" };
  } catch (e) {}
  __xqLog("info", key + " 扫码凭证已保存，校验: " + (check.valid ? "有效" : "未通过(" + (check.msg || "") + ")"));
  return check;
}

// ---------- 各家扫码：申请二维码 ----------
async function __xqQrApply(key) {
  const now = Date.now();
  if (key === "quark") {
    const res = await __xqReq(
      "https://uop.quark.cn/cas/ajax/getTokenForQrcodeLogin?client_id=532&v=1.2",
      { method: "get", headers: { "User-Agent": __xqUa, Referer: "https://pan.quark.cn/" }, timeout: 15000 });
    const data = __xqParseJsonSafe(res.content);
    const token = data && data.data && data.data.members && data.data.members.token;
    if (!token) throw new Error("夸克二维码申请失败: " + String(res.content || "").slice(0, 120));
    const content = "https://su.quark.cn/4_eMHBJ?token=" + token;
    return { qrContent: content, qrPic: __xqQrImageUrl(content), expiresAt: now + 180000, data: { token: token } };
  }
  if (key === "115") {
    const res = await __xqReq("https://qrcodeapi.115.com/api/1.0/web/1.0/token/",
      { method: "get", headers: { "User-Agent": __xqUa }, timeout: 15000 });
    const data = __xqParseJsonSafe(res.content);
    const d = data && data.data;
    if (!d || !d.uid) throw new Error("115 二维码申请失败: " + String(res.content || "").slice(0, 120));
    const content = d.qrcode || ("https://115.com/scan/dg-" + d.uid);
    return {
      qrContent: content, qrPic: __xqQrImageUrl(content), expiresAt: now + 180000,
      data: { uid: d.uid, time: d.time, sign: d.sign },
    };
  }
  if (key === "baidu") {
    let res = null;
    for (let attempt = 0; attempt < 2 && !res; attempt++) {
      try {
        res = await __xqReq(
          "https://passport.baidu.com/v2/api/getqrcode?lp=pc&qrloginfrom=pc",
          { method: "get", headers: { "User-Agent": __xqUa, Referer: "https://pan.baidu.com/" }, timeout: 12000 });
        if (!(__xqParseJsonSafe(res.content) || {}).sign) res = null;
      } catch (e) { res = null; }
    }
    if (!res) throw new Error("百度二维码申请失败：passport.baidu.com 无响应，请稍后刷新重试");
    const data = __xqParseJsonSafe(res.content);
    if (!data || !data.sign) throw new Error("百度二维码申请失败: " + String(res.content || "").slice(0, 120));
    const img = data.imgurl ? ("https://" + String(data.imgurl).replace(/^https?:\/\//, "")) : "";
    return {
      qrContent: img, qrPic: img, expiresAt: now + 180000,
      data: { sign: data.sign, gid: "xq" + Math.random().toString(36).slice(2, 12) },
    };
  }
  if (key === "guangya") {
    const res = await __xqReq("https://account.guangyapan.com/v1/auth/device/code",
      {
        method: "post", postType: "json",
        headers: { "User-Agent": __xqUa, "Content-Type": "application/json" },
        data: { client_id: DEFAULT_CLIENT_ID, scope: "user" }, timeout: 15000,
      });
    const data = __xqParseJsonSafe(res.content);
    if (!data || !data.device_code) throw new Error("光鸭二维码申请失败: " + String(res.content || "").slice(0, 120));
    const content = data.verification_uri_complete || data.verification_url || "";
    return {
      qrContent: content, qrPic: __xqQrImageUrl(content),
      expiresAt: now + (Number(data.expires_in) || 120) * 1000,
      data: { device_code: data.device_code, interval: Number(data.interval) || 2 },
    };
  }
  throw new Error("不支持的网盘: " + key);
}

// ---------- 各家扫码：轮询一次 ----------
// 返回 {state: waiting|scanned|done|expired|error, msg, cred}
async function __xqQrPollOnce(session) {
  const key = session.key;
  const d = session.data || {};
  try {
    if (key === "quark") {
      const res = await __xqReq(
        "https://uop.quark.cn/cas/ajax/getServiceTicketByQrcodeToken?client_id=532&v=1.2&token=" +
          encodeURIComponent(d.token),
        { method: "get", headers: { "User-Agent": __xqUa, Referer: "https://pan.quark.cn/" }, timeout: 10000 });
      const data = __xqParseJsonSafe(res.content);
      const ticket = data && data.data && data.data.members && data.data.members.service_ticket;
      if (!ticket) return { state: "waiting", msg: "等待扫码确认" };
      const info = await __xqReq(
        "https://pan.quark.cn/account/info?st=" + encodeURIComponent(ticket) + "&lw=scan",
        { method: "get", headers: { "User-Agent": __xqUa, Referer: "https://pan.quark.cn/" }, timeout: 15000 });
      const cookie = __xqSetCookieToString(info.headers["set-cookie"]);
      if (!cookie || cookie.indexOf("__pus") < 0) {
        return { state: "error", msg: "夸克换票未拿到 Cookie，请重新扫码" };
      }
      return { state: "done", cred: { cookie: cookie } };
    }
    if (key === "115") {
      const url = "https://qrcodeapi.115.com/get/status/?uid=" + encodeURIComponent(d.uid) +
        "&time=" + encodeURIComponent(d.time) + "&sign=" + encodeURIComponent(d.sign);
      let res;
      try {
        res = await __xqReq(url,
          { method: "get", headers: { "User-Agent": __xqUa }, timeout: 6000 });
      } catch (e) {
        return { state: "waiting", msg: "等待扫码确认" }; // 长轮询超时按等待处理
      }
      const data = __xqParseJsonSafe(res.content);
      const status = data && data.data && data.data.status;
      if (status === 1) return { state: "scanned", msg: "已扫码，请在 115 App 里确认登录" };
      if (status === 2) {
        const login = await __xqReq(
          "https://passportapi.115.com/app/1.0/web/1.0/login/qrcode/",
          {
            method: "post", postType: "form",
            headers: { "User-Agent": __xqUa, "Content-Type": "application/x-www-form-urlencoded" },
            data: { account: d.uid, app: "web" }, timeout: 15000,
          });
        const cookie = __xqSetCookieToString(login.headers["set-cookie"]);
        if (!cookie) return { state: "error", msg: "115 登录未拿到 Cookie，请重新扫码" };
        return { state: "done", cred: { cookie: cookie } };
      }
      if (status === -1 || status === -2) return { state: "expired", msg: "二维码已过期，请刷新重新申请" };
      return { state: "waiting", msg: "等待扫码确认" };
    }
    if (key === "baidu") {
      const url = "https://passport.baidu.com/channel/unicast?channel_id=" + encodeURIComponent(d.sign) +
        "&tpl=netdisk&gid=" + encodeURIComponent(d.gid || "xq") + "&callback=cb";
      let res;
      try {
        res = await __xqReq(url,
          { method: "get", headers: { "User-Agent": __xqUa, Referer: "https://pan.baidu.com/" }, timeout: 6000 });
      } catch (e) {
        return { state: "waiting", msg: "等待扫码确认" }; // 长轮询超时按等待处理
      }
      const text = String(res.content || "");
      const m = text.match(/\{[\s\S]*\}/);
      const data = m ? __xqParseJsonSafe(m[0]) : null;
      if (!data || data.errno !== 0 || !data.channel_v) {
        return { state: "waiting", msg: "等待扫码确认" };
      }
      const cv = typeof data.channel_v === "string" ? __xqParseJsonSafe(data.channel_v) : data.channel_v;
      if (!cv) return { state: "waiting", msg: "等待扫码确认" };
      if (cv.status === 1) return { state: "scanned", msg: "已扫码，请在百度网盘 App 里确认登录" };
      if (cv.status === 0 && cv.v) {
        // 用 bduss 换完整 Cookie
        const ts = Date.now();
        const loginUrl = "https://passport.baidu.com/v3/login/main/qrbdusslogin?v=" + ts +
          "&bduss=" + encodeURIComponent(cv.v) +
          "&u=" + encodeURIComponent("https://pan.baidu.com/disk/home") +
          "&loginVersion=v4&qrcode=1&tpl=netdisk&apiver=v3&tt=" + ts +
          "&traceid=&time=" + ts + "&alg=v3";
        const login = await __xqReq(loginUrl,
          { method: "get", headers: { "User-Agent": __xqUa, Referer: "https://pan.baidu.com/" }, timeout: 15000 });
        let cookie = __xqSetCookieToString(login.headers["set-cookie"]);
        if (!cookie || cookie.indexOf("BDUSS") < 0) cookie = "BDUSS=" + cv.v;
        return { state: "done", cred: { cookie: cookie } };
      }
      return { state: "waiting", msg: "等待扫码确认" };
    }
    if (key === "guangya") {
      const res = await __xqReq("https://account.guangyapan.com/v1/auth/token",
        {
          method: "post", postType: "json",
          headers: { "User-Agent": __xqUa, "Content-Type": "application/json" },
          data: {
            grant_type: "urn:ietf:params:oauth:grant-type:device_code",
            device_code: d.device_code, client_id: DEFAULT_CLIENT_ID,
          },
          timeout: 15000,
        });
      const data = __xqParseJsonSafe(res.content);
      if (data && data.access_token) {
        return {
          state: "done",
          cred: { access_token: data.access_token, refresh_token: data.refresh_token || "" },
        };
      }
      if (data && data.error === "authorization_pending") return { state: "waiting", msg: "等待扫码确认" };
      if (data && (data.error === "expired_token" || data.error === "access_denied")) {
        return { state: "expired", msg: "二维码已过期或被拒绝，请刷新重新申请" };
      }
      return { state: "waiting", msg: "等待扫码确认" };
    }
  } catch (e) {
    return { state: "waiting", msg: "轮询异常，继续等待: " + (e.message || e) };
  }
  return { state: "error", msg: "不支持的网盘" };
}

function __xqQrPersist(session) {
  try {
    local.set("xiaoqi", "qr_session_" + session.key, JSON.stringify({
      key: session.key, qrPic: session.qrPic, qrContent: session.qrContent,
      expiresAt: session.expiresAt, state: session.state, msg: session.msg,
      data: session.data, createdAt: session.createdAt,
    }));
  } catch (e) {}
}
function __xqQrLoad(key) {
  if (__xqQrSessions[key]) return __xqQrSessions[key];
  try {
    const raw = local.get("xiaoqi", "qr_session_" + key);
    if (raw) {
      const s = JSON.parse(raw);
      if (s && s.key === key) { __xqQrSessions[key] = s; return s; }
    }
  } catch (e) {}
  return null;
}
async function __xqQrFinish(session, cred) {
  session.state = "done";
  session.msg = "扫码成功，正在校验凭证…";
  __xqQrPersist(session);
  const check = await __xqApplyCredential(session.key, cred);
  session.checkValid = !!check.valid;
  session.msg = check.valid
    ? "✅ 登录成功，Cookie 已存到本机 local并生效，现在可以去搜/贴链接看了"
    : "⚠️ 已拿到凭证并保存，但校验未通过（" + (check.msg || "") + "），可刷新本页或重新扫码";
  __xqQrPersist(session);
}
function __xqQrStartBackground(session) {
  if (session.__polling) return;
  session.__polling = true;
  (async function () {
    try {
      while (session.state === "waiting" || session.state === "scanned") {
        if (Date.now() > session.expiresAt) {
          session.state = "expired";
          session.msg = "二维码已过期，刷新本页重新申请";
          __xqQrPersist(session);
          break;
        }
        const r = await __xqQrPollOnce(session);
        if (r.state === "done") { await __xqQrFinish(session, r.cred); break; }
        if (r.state === "expired" || r.state === "error") {
          session.state = r.state; session.msg = r.msg; __xqQrPersist(session); break;
        }
        session.state = r.state; session.msg = r.msg; __xqQrPersist(session);
        const interval = session.key === "guangya"
          ? Math.max(2, (session.data && session.data.interval) || 2) * 1000 : 2500;
        await __xqSleep(interval);
      }
    } catch (e) {
      __xqLog("warn", session.key + " 扫码后台轮询异常: " + e.message);
    } finally {
      session.__polling = false;
    }
  })();
}
// 打开扫码 detail：已有未过期会话则复用并顺手查一次，否则新申请
async function __xqQrOpen(key) {
  let session = __xqQrLoad(key);
  const now = Date.now();
  if (session && session.state === "done" && now - (session.createdAt || 0) < 120000) {
    return session;
  }
  if (!session || session.state === "expired" || session.state === "error" ||
      session.state === "done" || now > session.expiresAt) {
    const applied = await __xqQrApply(key);
    session = {
      key: key, qrPic: applied.qrPic, qrContent: applied.qrContent,
      expiresAt: applied.expiresAt, data: applied.data,
      state: "waiting", msg: "等待扫码确认", createdAt: now,
    };
    __xqQrSessions[key] = session;
    __xqQrPersist(session);
    __xqQrStartBackground(session);
    return session;
  }
  // 复用未过期会话：刷新时主动查一次（进程重启后后台轮询不在了也能推进）
  if (!session.__polling) {
    const r = await __xqQrPollOnce(session);
    if (r.state === "done") await __xqQrFinish(session, r.cred);
    else if (r.state === "expired" || r.state === "error") {
      session.state = r.state; session.msg = r.msg; __xqQrPersist(session);
    } else {
      session.state = r.state; session.msg = r.msg; __xqQrPersist(session);
      __xqQrStartBackground(session);
    }
  }
  return session;
}

// ---------- 链接识别 ----------
function __xqExtractPanLink(text) {
  const s = String(text || "").trim();
  if (!s) return "";
  if (/^(magnet:|ed2k:)/i.test(s)) return s.split(/\s+/)[0];
  const m = s.match(/https?:\/\/[^\s"'<>]+/i);
  if (!m) return "";
  const url = m[0].replace(/[，。；、）)]+$/, "");
  if (/pan\.quark\.cn|drive\.uc\.cn|pan\.baidu\.com|115\.com|115cdn\.com|anxia\.com|guangyapan\.com|yws\.pw/i.test(url)) {
    // 带提取码时把 pwd 参数补回去（分享文本里常见 提取码: xxxx）
    const pwd = s.match(/(?:提取码|密码|pwd|passcode)[=:\s：]+([a-zA-Z0-9]{4,8})/i);
    if (pwd && !/[?&](pwd|password|code)=/i.test(url)) {
      return url + (url.indexOf("?") >= 0 ? "&" : "?") + "pwd=" + pwd[1];
    }
    return url;
  }
  return "";
}


// ============================================================
// TVBox / catvod 入口
// ============================================================
function __xqLoginListItems() {
  return __xqProviders.map(function (p) {
    const has = __xqHasCredential(p.key);
    return {
      vod_id: "login:" + p.key,
      vod_name: (p.key === "uc" ? "⚡ " : "📷 ") + p.name + (p.key === "uc" ? "（免登录）" : "扫码登录"),
      vod_pic: "",
      vod_remarks: p.key === "uc" ? "免登录直连，无需扫码" : (has ? "已登录，点进可重新扫码" : "未登录，点进扫码"),
      type_id: "login",
      type_name: "扫码登录",
    };
  });
}
function __xqHelpItem() {
  return {
    vod_id: "help", vod_name: "📖 小七网盘使用说明", vod_pic: "",
    vod_remarks: "搜索框贴分享链接即可看", type_id: "help", type_name: "使用说明",
  };
}
function __xqHelpVod() {
  return {
    vod_id: "help",
    vod_name: "📖 小七网盘使用说明",
    vod_pic: "",
    vod_remarks: "小七专线",
    vod_content: [
      "1. 先到「扫码登录」分类，分别点夸克/115/百度/光鸭，用对应 App 扫详情页封面上的二维码，扫完刷新详情页确认登录成功（UC 免登录，不用扫）。",
      "2. 看片：在搜索框粘贴网盘分享链接（夸克/UC/百度/115/光鸭，带提取码的分享文本也可以），点结果进详情选集播放。",
      "3. Cookie 存在你这台设备 TVBox 的 local 存储里，谁扫用谁，不上传；过期后重新扫码即可。",
      "4. 二维码约 2-3 分钟过期，过期刷新详情页重新申请。",
    ].join("\n"),
    vod_play_from: "小七专线",
    vod_play_url: "知道了$help",
  };
}
async function __xqLoginDetail(key) {
  const p = __xqProvider(key);
  if (!p) return { list: [] };
  if (key === "uc") {
    return { list: [{
      vod_id: "login:uc", vod_name: "⚡ UC网盘（免登录）", vod_pic: "",
      vod_remarks: "免登录直连",
      vod_content: "UC 在本源里是免登录直连播放，不需要扫码。直接在搜索框贴 UC 分享链接即可看；个别链接直连失败时会提示，换夸克等已登录网盘的链接再试。",
      vod_play_from: "小七专线", vod_play_url: "知道了$help",
    }] };
  }
  let session;
  try {
    session = await __xqQrOpen(key);
  } catch (e) {
    return { list: [{
      vod_id: "login:" + key, vod_name: "📷 " + p.name + "扫码登录", vod_pic: "",
      vod_remarks: "二维码申请失败",
      vod_content: "二维码申请失败：" + (e.message || e) + "\n可稍后刷新本页重试。",
      vod_play_from: "小七专线", vod_play_url: "刷新重试$login:" + key,
    }] };
  }
  const remain = Math.max(0, Math.round((session.expiresAt - Date.now()) / 1000));
  const lines = [];
  if (session.state === "done") {
    lines.push(session.msg);
  } else if (session.state === "expired" || session.state === "error") {
    lines.push(session.msg + "（刷新本页会重新申请二维码）");
  } else {
    lines.push("请用" + p.app + "扫描封面二维码登录（约 " + remain + " 秒内有效）。");
    lines.push("扫码并确认后，刷新本页查看结果；状态：" + (session.msg || "等待扫码确认"));
    if (__xqHasCredential(key)) lines.push("当前已有旧凭证，扫码成功后会覆盖更新。");
  }
  lines.push("Cookie 只存你本机 local，谁扫用谁，不上传。");
  return { list: [{
    vod_id: "login:" + key,
    vod_name: "📷 " + p.name + "扫码登录",
    vod_pic: session.state === "done" ? "" : session.qrPic,
    vod_remarks: session.state === "done" ? "✅ 已登录" : (session.msg || "等待扫码"),
    vod_content: lines.join("\n"),
    vod_play_from: "小七专线",
    vod_play_url: "扫码后刷新本页$login:" + key,
  }] };
}
async function __xqLinkDetail(link) {
  let raw;
  try { raw = await pushDetail(link, {}); }
  catch (e) { raw = null; __xqLog("error", "pushDetail 异常: " + e.message); }
  const obj = typeof raw === "string" ? __xqParseJsonSafe(raw) : raw;
  const vod = obj && Array.isArray(obj.list) && obj.list[0];
  if (!vod || !vod.vod_play_url) {
    const msg = (obj && obj.msg) || "未解析出可播放文件";
    return { list: [{
      vod_id: link, vod_name: "❌ 解析失败", vod_pic: "", vod_remarks: "小七专线",
      vod_content: msg + "\n\n可能原因：对应网盘未登录或 Cookie 已过期（去「扫码登录」分类重新扫码）、链接失效、提取码不对。\n链接：" + link,
      vod_play_from: "小七专线", vod_play_url: "知道了$help",
    }] };
  }
  return { list: [{
    vod_id: link,
    vod_name: vod.vod_name || "网盘资源",
    vod_pic: vod.vod_pic || "",
    vod_year: vod.vod_year || "",
    vod_area: vod.vod_area || "",
    vod_actor: vod.vod_actor || "",
    vod_director: vod.vod_director || "",
    vod_remarks: vod.vod_remarks || "小七专线",
    vod_content: vod.vod_content || link,
    vod_play_from: vod.vod_play_from || "小七专线",
    vod_play_url: vod.vod_play_url,
  }] };
}

async function init(cfg) {
  __xqLoadCookieStore();
  try {
    let ext = cfg && cfg.ext;
    if (typeof ext === "string" && ext.trim().startsWith("{")) ext = JSON.parse(ext);
    if (ext && typeof ext === "object") {
      let changed = false;
      ["quarkck", "quarkck_novip", "_115ck", "_115pwd", "baiduck",
       "guangya_refresh_token", "guangya_access_token"].forEach(function (k) {
        if (ext[k] && ext[k] !== __xqCookieStore[k]) { __xqCookieStore[k] = ext[k]; changed = true; }
      });
      if (changed) __xqSaveCookieStore();
    }
  } catch (e) { __xqLog("warn", "ext 解析失败: " + e.message); }
  __xqRefreshCkMap();
  return "";
}
async function home(filter) {
  __xqRefreshCkMap();
  const list = __xqLoginListItems();
  list.push(__xqHelpItem());
  return JSON.stringify({
    class: [
      { type_id: "login", type_name: "扫码登录" },
      { type_id: "help", type_name: "使用说明" },
    ],
    filters: {},
    list: list,
  });
}
async function homeVod() {
  __xqRefreshCkMap();
  const list = __xqLoginListItems();
  list.push(__xqHelpItem());
  return JSON.stringify({ list: list });
}
async function category(tid, pg, filter, extend) {
  __xqRefreshCkMap();
  const page = Math.max(1, parseInt(pg || "1", 10) || 1);
  if (String(tid) === "help") {
    return JSON.stringify({ list: [__xqHelpItem()], page: page, pagecount: 1, limit: 20, total: 1 });
  }
  const list = __xqLoginListItems();
  return JSON.stringify({ list: list, page: page, pagecount: 1, limit: 20, total: list.length });
}
async function detail(id) {
  __xqRefreshCkMap();
  const videoId = String(Array.isArray(id) ? id[0] : id || "").trim();
  if (!videoId) return JSON.stringify({ list: [] });
  if (videoId === "help") return JSON.stringify({ list: [__xqHelpVod()] });
  if (videoId.indexOf("login:") === 0) return JSON.stringify(await __xqLoginDetail(videoId.slice(6)));
  const link = __xqExtractPanLink(videoId) || videoId;
  return JSON.stringify(await __xqLinkDetail(link));
}
async function search(wd, quick, pg) {
  __xqRefreshCkMap();
  const keyword = String(wd || "").trim();
  const page = Math.max(1, parseInt(pg || "1", 10) || 1);
  if (!keyword) return JSON.stringify({ list: [], page: page, pagecount: 1, total: 0 });
  const link = __xqExtractPanLink(keyword);
  if (link) {
    return JSON.stringify({
      list: [{
        vod_id: link, vod_name: "🔗 网盘链接（点进解析播放）", vod_pic: "",
        vod_remarks: "小七专线", type_id: "login", type_name: "扫码登录",
      }],
      page: page, pagecount: 1, total: 1,
    });
  }
  return JSON.stringify({
    list: [{
      vod_id: "help", vod_name: "ℹ️ 本源不搜片，请贴网盘分享链接", vod_pic: "",
      vod_remarks: "夸克/UC/百度/115/光鸭链接均可", type_id: "help", type_name: "使用说明",
    }],
    page: page, pagecount: 1, total: 1,
  });
}
async function play(flag, id, flags) {
  __xqRefreshCkMap();
  const playId = String(id || "").trim();
  if (!playId || playId === "help" || playId.indexOf("login:") === 0) {
    return JSON.stringify({ parse: 0, url: "", header: {} });
  }
  if (/^https?:\/\//i.test(playId) && /\.(m3u8|mp4|mkv|flv|ts)(\?|$)/i.test(playId)) {
    return JSON.stringify({ parse: 0, url: playId, header: {} });
  }
  let raw;
  try { raw = await pushPlay(flag || "小七专线", playId, flags || []); }
  catch (e) {
    __xqLog("error", "pushPlay 异常: " + e.message);
    return JSON.stringify({ parse: 0, url: "", header: {} });
  }
  const obj = typeof raw === "string" ? __xqParseJsonSafe(raw) : raw;
  if (!obj) return JSON.stringify({ parse: 0, url: "", header: {} });
  let url = "";
  if (typeof obj.url === "string") url = obj.url;
  else if (Array.isArray(obj.url) && obj.url.length) {
    url = typeof obj.url[0] === "string" ? obj.url[0] : (obj.url[0] && obj.url[0].url) || "";
  }
  let header = obj.header || {};
  if (typeof header === "string") header = __xqParseJsonSafe(header) || {};
  return JSON.stringify({
    parse: Number(obj.parse) || 0,
    url: url,
    header: header && typeof header === "object" ? header : {},
  });
}
async function proxy(params) {
  __xqRefreshCkMap();
  try { return await panProxy(params); } catch (e) { return ""; }
}
async function action(act) {
  __xqLoadCookieStore();
  const a = String(act || "");
  if (a === "clearLogin" || a === "clearAll") {
    __xqCookieStore = {};
    __xqSaveCookieStore();
    __xqRefreshCkMap();
    return "已清除全部网盘登录凭证";
  }
  if (a.indexOf("clear:") === 0) {
    const p = __xqProvider(a.slice(6));
    if (p && p.storeKey) {
      delete __xqCookieStore[p.storeKey];
      if (p.key === "guangya") delete __xqCookieStore.guangya_access_token;
      __xqSaveCookieStore();
      __xqRefreshCkMap();
      return "已清除" + p.name + "登录凭证";
    }
  }
  return "";
}

export default {
  meta: { key: "xiaoqi_pan", name: "小七网盘", type: 3 },
  init: init,
  home: home,
  homeVod: homeVod,
  category: category,
  detail: detail,
  play: play,
  search: search,
  proxy: proxy,
  action: action,
};
