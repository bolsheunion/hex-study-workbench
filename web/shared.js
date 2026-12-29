// Views share an explicit state and a small event registry. All course text is escaped.
export const $ = (selector, parent = document) => parent.querySelector(selector);
export const $$ = (selector, parent = document) => [...parent.querySelectorAll(selector)];
export const esc = value => String(value ?? "").replace(/[&<>"']/g, ch => ({
  "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;"
})[ch]);
export const s = {catalog: [], view: {page: "map", key:"0", depth:1}, auth: null,
  cid: "", course: null, points: {}, memory: {}, stats: {}, items: [], clear: false, draft: null};
export const act = {};
export const ui = {};
export const popup = $("#popup");
const spin = $("#busy");
const token = location.hash.slice(1) || sessionStorage.getItem("hex-key");
if (location.hash) {
  sessionStorage.setItem("hex-key", token);
  history.replaceState(null, "", "/");
}
let timer;
export function toast(message) {
  clearTimeout(timer);
  const box = $("#toast");
  box.textContent = message;
  box.classList.add("show");
  timer = setTimeout(() => box.classList.remove("show"), 4600);
}
export async function api(action, data = {}) {
  if (!token) throw Error("当前链接缺少启动凭证，请使用启动窗口中显示的完整地址。");
  let res;
  try {
    res = await fetch("/api/" + action, {
      method: "POST", headers: {"Content-Type":"application/json", "X-Hex-Key":token},
      body: JSON.stringify({cid: s.cid || "demo", ...data})
    });
  } catch {
    throw Error("无法连接本机工作台。启动窗口需要保持开启。");
  }
  const value = await res.json();
  if (!res.ok) throw Error(value.error || "操作未完成。");
  return value;
}
export async function task(action, data, title) {
  const job = crypto.randomUUID();
  const cancel = $("#cancel");
  const local = action === "read";
  $("#busyText").textContent = title;
  $("#busyDetail").textContent = local ? "文件正在本机解析。" :
    "本次请求由已登录的 Codex 处理，停止后可保留原稿。";
  cancel.hidden = local;
  cancel.disabled = false;
  cancel.onclick = async () => {
    cancel.disabled = true;
    try { await api("cancel",{job}); }
    catch (e) { toast(e.message); }
  };
  spin.oncancel = ev => ev.preventDefault();
  spin.showModal();
  try { return await api(action,{...data,job}); }
  finally { spin.close(); }
}
const paths = {
  map:"M12 2 4 6.5v11l8 4.5 8-4.5v-11z M4 6.5l8 4.5 8-4.5 M12 11v11",
  pen:"m4 16 12-12 4 4-12 12-5 1Z M13 7l4 4 M13 21h8",
  ledger:"M4 4v16h17 M8 16v-4 M13 16V6 M18 16V9",
  plus:"M12 4v16 M4 12h16", minus:"M5 12h14",
  back:"M20 12H4 M11 5l-7 7 7 7", right:"m9 5 7 7-7 7",
  down:"m6 9 6 6 6-6", close:"M5 5l14 14 M5 19 19 5",
  check:"m4 13 5 5L20 6", search:"M17 10a7 7 0 1 1-14 0 7 7 0 0 1 14 0Zm-2 5 6 6",
  fit:"M3 9V3h6 M15 3h6v6 M21 15v6h-6 M3 15v6h6",
  book:"M12 6Q6 2 2 5v14q4-3 10 0 6-3 10 0V5q-4-3-10 1v13",
  stack:"m3 7 9-5 9 5-9 5zM3 12l9 5 9-5M3 17l9 5 9-5",
  arrow:"M4 12h16m-7-7 7 7-7 7",
  file:"M5 3h10l4 4v14H5zM14 3v5h5M8 12h8M8 16h6",
  eye:"M2 12q10-16 20 0-10 16-20 0 M15 12a3 3 0 1 1-6 0 3 3 0 0 1 6 0",
  upload:"M12 16V3M6 9l6-6 6 6 M4 15v6h16v-6",
  download:"M12 3v13 M6 10l6 6 6-6 M4 16v5h16v-5",
  reset:"M3 10a9 9 0 1 1 2 8 M3 4v6h6",
  dots:"M5 12h.1m6.9 0h.1m6.9 0h.1",
  spark:"M10 3q0 9-8 9 8 0 8 9 0-9 8-9-8 0-8-9M19 2v6m-3-3h6",
  clock:"M21 12a9 9 0 1 1-18 0 9 9 0 0 1 18 0 M12 6v6l4 2"
};
export function icon(name, size=18) {
  return `<svg class="icon" aria-hidden="true" viewBox="0 0 24 24" width="${size}" height="${size}"
    stroke="currentColor" stroke-width="${name === 'dots' ? 4 : 1.8}" stroke-linecap="round"
    stroke-linejoin="round" fill="none"><path d="${paths[name]}"/></svg>`;
}
export function btn(action, label, value="", cls="outline", symbol="", tip="") {
  return `<button type="button" data-do="${esc(action)}" data-val="${esc(value)}" class="${cls}"
    ${tip ? `aria-label="${esc(tip)}" title="${esc(tip)}"` : ""}>${symbol ? icon(symbol):""}${esc(label)}</button>`;
}
export const option = (key, name, selected) =>
  `<option value="${esc(key)}" ${String(key) === String(selected) ? "selected":""}>${esc(name)}</option>`;
export function modal(title, body, wide=false) {
  popup.className = wide ? "wide" : "";
  popup.innerHTML = `<div class="pophead"><h2>${esc(title)}</h2>${btn("close","","","plain square","close","关闭")}</div>${body}`;
  if (!popup.open) popup.showModal();
}
export function download(name, data) {
  const url = URL.createObjectURL(new Blob([JSON.stringify(data,null,2)],{type:"application/json"}));
  const link = document.createElement("a");
  link.href = url;
  link.download = name.replace(/[\\/:*?"<>|\x00-\x1f]/g,"_");
  link.click();
  setTimeout(()=>URL.revokeObjectURL(url),3000);
}
export async function safe(fn) {
  try { await fn(); }
  catch (err) {
    if (popup.open) {
      let alert = $(".error",popup);
      if (!alert) {
        alert = document.createElement("p");
        alert.className = "error";
        $(".pophead",popup).after(alert);
      }
      alert.textContent = err.message;
      alert.scrollIntoView({block:"nearest"});
    } else toast(err.message);
  }
}
export function parts(key) {
  const [a,b,c,d] = key.split(".").map(Number);
  const chapter = s.course.chapters[a], topic = chapter?.topics[b];
  const point = topic?.points[c], term = point?.terms[d];
  return {chapter,topic,point,term,a,b,c,d};
}
export const stamp = t => t ? new Date(t * 1000).toLocaleString("zh-CN",{
  month:"numeric",day:"numeric",hour:"2-digit",minute:"2-digit",hour12:false}) : "";
export const num = i => String(Number(i)+1).padStart(2,"0");
export const where = key => Object.keys(s.points).filter(k => k === key || k.startsWith(key + "."));
export const splitKey = (key,n) => key.split(".").slice(0,n).join(".");
export const noteFor = key => s.memory[key] || {confidence:0, note:""};
export const mapTo = (key="0", depth = key.split(".").length === 4 ? 3 : Math.min(2,key.split(".").length)) =>
  ui.go({page:"map",key,depth});
export const guardText = (v,message) => {if(!v.trim()) throw Error(message);return v.trim()};
export const asList = strings => `<ul>${strings.map(x => `<li>${esc(x)}</li>`).join("")}</ul>`;
export async function refresh() {Object.assign(s,await api("overview"))}
act.close = () => popup.close();
act.jump = value => mapTo(value);
act.chapter = value => mapTo(value,1);
