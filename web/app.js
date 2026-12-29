import {$, $$, act, api, btn, esc, icon, mapTo, modal, option, parts, popup, s,
        safe, stamp, toast, ui} from "./shared.js";
import {renderMap, saveNotes} from "./map.js";
import {renderLibrary, saveImport} from "./library.js";
import {renderPractice, saveAnswer} from "./practice.js";
import {tab, saveTabs, saveSoon, restoreScroll, taskBadge, connectTasks, running,
        resumeTasks, seenOnOpen} from "./workspace.js";

const pages = {map:"知识地图", practice:"练习室", records:"复习台账", library:"我的课程"};
const symbols = {map:"map",practice:"pen",records:"ledger"};
let navIndex = 0;

function header() {
  $("#top").innerHTML = `<button class="brand" data-do="home" aria-label="知识工作台">
    <img src="/logo.svg" width="36" height="36" alt=""><b>Hex Study</b></button>
    <div class="picker"><select aria-label="切换课程" id="picker">${s.catalog.map(x=>
      option(x.id, x.title+(x.id==="demo"?" · 示例":""), s.cid)).join("")}</select>${icon("down",16)}</div>
    <nav>${Object.keys(symbols).map(page=>btn("nav",pages[page],page,
      page===s.view.page?"tab active":"tab",symbols[page])).join("")}</nav>
    <div class="tools">${btn("find","","","plain square","search","搜索课程  /")}
      <div id="jobBox" hidden></div>
      <button data-do="connection" class="status" title="Codex 连接与数据说明">
        <i class="lamp ${s.auth?.ok?"online":""}"></i>Codex</button>
      ${btn("nav","课程","library",s.view.page==="library"?"primary":"outline","plus")}
      ${btn("menu","","","plain square","dots","工作台菜单")}</div>`;
  $("#picker").onchange = e => safe(()=>ui.open(e.target.value));
  taskBadge();
}
async function setView(view) {
  view=s.view={...view};
  header();
  document.title = s.course.title+" · "+pages[view.page]+" - Hex Study";
  $("#stage").className = view.page;
  const paint=({map:renderMap,practice:renderPractice,records:renderRecords,library:renderLibrary})[view.page];
  const drawing=paint();
  taskBadge();
  if(drawing) await drawing;
  if(s.view!==view)return;
  restoreScroll();taskBadge();seenOnOpen();saveSoon();
}
ui.paint = () => setView(s.view);
ui.flush = async () => {
  if (s.view.page==="practice") await saveAnswer();
  if (s.view.page==="map") await saveNotes();
  if (s.view.page==="library") await saveImport();
  await saveTabs();
};
ui.go = async (view, replace=false) => {
  await ui.flush();
  if (popup.open) popup.close();
  if (!replace) navIndex++;
  history[replace?"replaceState":"pushState"]({cid:s.cid,view,index:navIndex},"","/");
  return setView(view);
};
ui.open = async (cid, view=null, mode="push") => {
  if (s.course && mode!=="removed") await ui.flush();
  const control = await api("catalog");
  s.catalog = control.catalog;
  s.features = control.features;
  const target = s.catalog.find(c=>c.id===(cid||control.current))?.id || "demo";
  if (target!==cid) view = null;
  Object.assign(s,await api("open",{cid:target}));
  s.cid = target;
  s.points = {};
  s.course.chapters.forEach((ch,i)=>ch.topics.forEach((topic,j)=>topic.points.forEach((p,k)=>{
    s.points[[i,j,k].join(".")] = p;
  })));
  s.q = null;
  s.plan = s.tabs.plan||null;
  s.clear=!!s.tabs.clear;
  if (popup.open) popup.close();
  view ||= (mode==="replace" && s.tabs[s.tabs.last]) || s.tabs.map || {page:"map",key:"0",depth:1};
  if (mode!=="history") {
    if (mode==="push") navIndex++;
    history[mode==="push"?"pushState":"replaceState"]({cid:target,view,index:navIndex},"","/");
  }
  return setView(view);
};
window.addEventListener("popstate", e=>safe(async()=>{
  if (!e.state || !s.course) return;
  if (popup.open) popup.close();
  navIndex = e.state.index;
  if (e.state.cid!==s.cid) return ui.open(e.state.cid,e.state.view,"history");
  await ui.flush();
  return setView(e.state.view);
}));
document.addEventListener("scroll",e=>{
  if(s.cid && (e.target===document || e.target.closest?.("#stage")))saveSoon();
},true);
act.nav = tab;
act.home = () => mapTo("0");
act.back = () => navIndex>0 ? history.back() : mapTo("0");
act.menu = () => modal("工作台",`<div class="menu-list">
  ${btn("nav","导入、导出与管理课程","library","soft","stack")}
  ${btn("connection","Codex 连接与数据说明","","soft","spark")}
  ${btn("shutdown","保存并退出工作台","","outline","close")}</div>
  <p class="muted">Hex Study 1.1 · MITNC-1.1<br>学习记录保存在本机的 HexStudy 目录。</p>`);
act.shutdown = async () => {
  await ui.flush();
  if (running(s.job) &&
     !confirm("退出会停止未完成的 Codex 任务。已保存的草稿会保留。确认退出吗？"))return;
  await api("quit");
  s.cid="";
  popup.close();
  sessionStorage.removeItem("hex-key");
  $("#top").remove();
  $("#stage").innerHTML = '<p class="splash">工作台已关闭。下次启动时可继续学习。</p>';
};
async function probe() {
  s.auth = await api("status");
  header();
}
act.connection = async () => {
  modal("Codex 连接",`<p id="probe">正在检查本机登录状态…</p>
    <h3>本机操作</h3><p>读课件、预览原图、记笔记、查看原题和复习台账均在本机完成。登录状态由 Codex CLI 管理。</p>
    <h3>发送给 Codex 的内容</h3>
    <p>建课发送所选页的文字、编号、标题和要求。页图需要单独勾选。现场出题发送候选知识点和出题要求，变式还包含原题和最近反馈。</p>
    <p>批阅发送题干、参考解和本次原答。追问和复核还会附上相关草稿或对话。选卡记录只保存在本机。请求会消耗当前账户的额度。</p>
    <h3>首次接入</h3><p>安装 Codex CLI 并运行 <code>codex login</code>。本应用没有密钥输入框。授课资料需要具备相应使用权限。</p>
    ${btn("connection","重新检测","","primary","reset")}`);
  await probe();
  if ($("#probe")) $("#probe").textContent = (s.auth.ok?"已连接 · ":"")+s.auth.message;
};
act.find = () => {
  modal("搜索本课程",`<input id="query" placeholder="知识点、讲义、细目或笔记" maxlength="80">
    <div id="hits" class="rows"></div>`);
  const search = $("#query");
  search.focus();
  const docs = Object.entries(s.points).map(([key,p])=>{
    const {chapter,topic} = parts(key);
    const notes = [s.memory[key]?.note,...p.terms.map((_,i)=>s.memory[key+"."+i]?.note)];
    return {key,title:p.title,desc:chapter.title+" / "+topic.title,
      body:[chapter.title,topic.title,p.title,p.explanation,p.formula,p.symbols,
        p.derivation,p.example,p.limits,...p.terms.flatMap(t=>[t.title,t.definition]),...notes].join(" ").toLowerCase()};
  });
  search.oninput = () => {
    const q = search.value.trim().toLowerCase();
    const found = docs.filter(d=>d.body.includes(q)).sort((a,b)=>
      Number(b.title.toLowerCase().includes(q))-Number(a.title.toLowerCase().includes(q)));
    $("#hits").innerHTML = found.length ? found.slice(0,80).map(d=>
      `<button data-do="jump" data-val="${d.key}"><span>${esc(d.title)}<small>${esc(d.desc)}</small></span>${icon("right")}</button>`
    ).join("") : '<p class="muted">没有找到相应知识点。</p>';
  };
  search.oninput();
};

function renderRecords() {
  const keys = Object.keys(s.points);
  const groups = [
    ["all","全部",()=>true], ["surprise","确信却失误",x=>x.surprise],
    ["gap","待补漏",x=>x.gap], ["due","到期复习",x=>x.due],
    ["untested","尚未测验",x=>!x.tries], ["pass","能独立解释",x=>x.level>=3]
  ];
  const filter = s.view.filter || "all";
  const list = keys.filter(k=>groups.find(g=>g[0]===filter)[2](s.stats[k]));
  list.sort((a,b)=>Number(s.stats[b].gap)-Number(s.stats[a].gap) ||
    s.stats[b].main-s.stats[a].main || s.stats[a].level-s.stats[b].level);
  $("#stage").innerHTML = `<section class="pagewrap">
    <div class="pagehead"><div><div class="eyebrow">REVIEW · ${esc(s.course.title)}</div>
      <h1>复习台账</h1></div><div class="row">${btn("rules","记录规则")}
      ${list.length ? btn("practiceList","从本组出题",filter,"primary","pen"):""}</div></div>
    <div class="filters">${groups.map(([k,title,match])=>btn("filter",title+"  "+keys.filter(x=>match(s.stats[x])).length,k,
      "chip"+(k===filter?" chosen":""))).join("")}</div>
    <section class="sheet record-table">
    <div class="rec-line rec-head"><span>知识点</span><span>掌握程度</span><span>原题主考 / 关联</span><span>已批阅</span><span>下次复习</span></div>
    ${list.map(k=>{
      const x=s.stats[k], {chapter,topic,point}=parts(k);
      return `<button class="rec-line" data-do="jump" data-val="${k}">
        <span>${esc(point.title)} <small>${esc(chapter.title)} / ${esc(topic.title)}</small></span>
        <span><b class="tag ${x.gap?"warn":""}">${x.gap?"待补漏 · ":""}${x.label}</b></span>
        <span>${x.main} / ${x.related}</span><span>${x.tries} 次</span>
        <span>${x.due?"已到期":stamp(x.next)||"尚未测验"}</span></button>`;
    }).join("")||'<p class="empty">这组暂无记录。</p>'}</section>
    <p class="muted">主考次数和关联次数来自导入的原题库。一次批阅只更新主考点。选择知识点可返回讲义。</p></section>`;
  act.practiceList = () => act.planFrom(list);
}
act.filter = filter=>ui.go({page:"records",filter},true);
act.rules = () => modal("掌握程度与复习",`<p>自评最高记录为能辨析。阅读讲义和第四级细目各自独立。</p>
  <p>首次作答前使用解题篮、提示、参考解或追问会留下辅助标记。订正保留在原题里。辅助作答和同题订正不能产生独立通过记录。</p>
  <p>独立正确一次为能解释。相隔至少 24 小时再次独立正确为隔日复现。第三次相隔至少 24 小时、且使用不同题号时为换题迁移。</p>
  <p>失误会中断连续记录。主考点进入待补漏，独立通过新题后移出。作废题的全部记录退出计算，复核以最后判定为准。</p>
  <p>已接触的错题立即提醒。能辨析和能解释的间隔为 1 天，隔日复现为 3 天，换题迁移为 7 天。等级是复习线索，题号不同也可能考查相似情境。</p>`);

document.addEventListener("click",e=>{
  const el=e.target.closest("[data-do]");
  if (!el || el.disabled || !act[el.dataset.do]) return;
  safe(()=>act[el.dataset.do](el.dataset.val ?? "",el));
});
document.addEventListener("keydown",e=>{
  if (e.key==="/" && !e.altKey && !e.ctrlKey && !e.metaKey &&
      !e.target.closest("input,textarea,select,dialog") && s.course) {
    e.preventDefault();
    act.find();
  }
});
popup.addEventListener("click",e=>{
  if(e.target===popup && !e.target.closest("[data-do]")){
    const box = popup.getBoundingClientRect();
    if(e.clientX<box.left||e.clientX>box.right||e.clientY<box.top||e.clientY>box.bottom) popup.close();
  }
});
async function start() {
  try {
    const old=history.state;
    if (old?.index) navIndex=old.index;
    await connectTasks();
    await ui.open(old?.cid||null,old?.view||null,"replace");
    resumeTasks();
    await probe();
  } catch(e) {
    $("#stage").innerHTML=`<p class="splash">${esc(e.message)}</p>`;
  }
}
start();
