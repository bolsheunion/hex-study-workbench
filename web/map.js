import {saveSoon} from "./workspace.js";
import {$, $$, act, api, btn, esc, icon, mapTo, modal, noteFor, num, parts, refresh, s,
        safe, splitKey, toast, ui, where} from "./shared.js";

// Axial coordinates. Omit shared edges, then follow the one remaining perimeter.
// Radius 2 covers 19 cells. Radius 1 covers 7. Each region is one focusable path.
const vectors = [[1,0],[0,1],[-1,1],[-1,0],[0,-1],[1,-1]];
const center = (q,r,u)=>[Math.sqrt(3)*u*(q+r/2), 1.5*u*r];
const vertex = (q,r,u,i)=>{
  const [x,y] = center(q,r,u);
  const a = (i*60-30)*Math.PI/180;
  return [(x+u*Math.cos(a)).toFixed(2),(y+u*Math.sin(a)).toFixed(2)]
    .map(v=>Number(v)).join(",");
};
function outline(radius,u) {
  const edges = new Map();
  const inside = (q,r)=>Math.max(Math.abs(q),Math.abs(r),Math.abs(q+r))<=radius;
  for (let q=-radius;q<=radius;q++) for (let r=-radius;r<=radius;r++) {
    if (!inside(q,r)) continue;
    vectors.forEach(([a,b],i)=>{
      if (!inside(q+a,r+b)) edges.set(vertex(q,r,u,i),vertex(q,r,u,i+1));
    });
  }
  let next = edges.keys().next().value;
  const path = [];
  while (edges.has(next)) {
    path.push(next);
    const curr = next;
    next = edges.get(curr);
    edges.delete(curr);
  }
  return "M"+path.join("L")+"Z";
}
const slots = [[4,5,0,1,2,3],[0],[3,0],[4,0,2],[4,5,1,2],[4,5,0,2,3],[4,5,0,1,2,3]];
function lines(label, max) {
  const chars = Array.from(label.trim());
  if (chars.length<=max) return [label.trim()];
  if (chars.length>max*2) return [chars.slice(0,max).join(""),chars.slice(max,max*2-1).join("")+"…"];
  const mid = Math.ceil(chars.length/2);
  return [chars.slice(0,mid).join(""),chars.slice(mid).join("")];
}
function region({key, label, radius, u, x, y, desc, level, active, hub, n, action}) {
  const shape = outline(radius,u);
  const font = radius===2 ? 30 : radius===1 ? (hub?29:21) : 21;
  const words = lines(label, radius===2?8:radius===1?6:5);
  const delta = words.length>1 ? font*0.55 : 0;
  const infoY = (radius===2 ? 41 : radius===1?32:30) + delta;
  const prefix = hub ? ["","章","节","知识点"][s.view.depth] : num(n);
  const up = radius===2 ? -45 : radius===1?-32:-30;
  return `<g class="region l${level} ${hub?"hub":""} ${active?"selected":""}"
    transform="translate(${x},${y})" role="button" tabindex="0" data-do="${action}" data-val="${key}"
    aria-label="${esc(label+"，"+desc)}"><title>${esc(label+" · "+desc)}</title>
    <path class="tile" d="${shape}"/>
    <text class="tile-no" y="${up-delta}">${hub ? "第 "+num(n)+" "+prefix : prefix}</text>
    <g class="tile-name">${words.map((w,i)=>`<text font-size="${font}" y="${6-delta+i*font*1.1}">${esc(w)}</text>`).join("")}</g>
    <text class="tile-desc" y="${infoY}">${esc(desc)}</text>
  </g>`;
}
function board(root, list, depth, from) {
  const d = parts(root);
  const hub = [null,d.chapter,d.topic,d.point][depth];
  const group = list.slice(from,from+6);
  const u = depth===1?35:76;
  const radius = depth===1?2:1;
  const distance = depth===1?4:2;
  const all=where(root), shown=all.filter(k=>s.stats[k].level>=3).length;
  const subtitle=[null, list.length+" 节 · "+all.length+" 个知识点",list.length+" 个知识点",list.length+" 项细目"][depth];
  const cells = group.map((item,i)=>{
    const [q,r] = vectors[slots[group.length][i]];
    const [x,y]=center(q*distance,r*distance,u);
    const key = root+"."+(from+i);
    const subset = where(key), clear = subset.filter(k=>s.stats[k].level>=3).length;
    const level = depth===1 ? Math.floor(subset.reduce((t,k)=>t+s.stats[k].level,0)/subset.length)
      : depth===2 ? s.stats[key].level : noteFor(key).confidence;
    const desc = depth===1 ? (clear?clear+" / "+subset.length+" 已解释":subset.length+" 个知识点")
      : depth===2 ? s.stats[key].label : ["未回忆","有疑问","能复述"][level];
    return region({key,label:item.title,desc,level,active:key===s.view.key,n:i+from,
      x,y,radius:radius-1,u,action:depth===1?"jump":"pick"});
  }).join("");
  return `<svg class="honey ${s.clear?"clear":""}" viewBox="-362 -323 724 646" role="group" aria-label="${esc(hub.title)}的知识地图">
    <g class="orbit" aria-hidden="true"><circle r="298"/><circle r="313"/>
      ${Array.from({length:72},(_,i)=>`<path d="M0 -${i%3?309:303}V-313" transform="rotate(${i*5})"/>`).join("")}</g>
    ${cells}${region({key:root,label:hub.title,radius,u,x:0,y:0,hub:true,
      desc:subtitle,level:shown===all.length?5:0,n:[0,d.a,d.b,d.c][depth],action:"hub"})}
  </svg>`;
}
function browse(root, title, desc, children) {
  const depth=s.view.depth;
  const n = children.length;
  const keys=where(root);
  const solved=keys.filter(k=>s.stats[k].level>=3).length;
  return `<div class="kicker">${["","本章导读","本节导读","第四级细目"][depth]}<span>${solved} / ${keys.length} 能独立解释</span></div>
    <h1>${esc(title)}</h1><p class="lead">${esc(desc)}</p>
    <div class="line-title"><h3>${["","本章目录","本节知识点","术语与步骤"][depth]}</h3><small>共 ${n} 项</small></div>
    <div class="rows directory">${children.map((x,i)=>{
      const key=root+"."+i;
      const info=depth===1?x.points.length+" 个知识点":depth===2?s.stats[key].label:
        ["未回忆","有疑问","能复述"][noteFor(key).confidence];
      return `<button data-do="${depth===1?"jump":"pick"}" data-val="${key}"><span class="index">${num(i)}</span>
        <strong>${esc(x.title)}</strong><small>${esc(info)}</small>${icon("right",15)}</button>`;
    }).join("")}</div>
    <div class="row spread">${btn("practiceKey",depth===1?"从本章出题":"从本节出题",root,"primary","pen")}
    ${btn("nav","复习台账","records","plain","ledger")}</div>`;
}
function refs(point) {
  return `<section class="sources"><h3>资料与图例</h3><div class="row">
    ${point.refs.map(ref=>btn("source",s.course.sources[ref-1].label,String(ref),"ref","file")).join("")}
    ${point.refs.length>1?btn("source","并排对照",point.refs.join(","),"soft","stack"):""}</div></section>`;
}
function memo(key,term=false) {
  const m=noteFor(key);
  return `<div class="memory" data-key="${key}"><div class="line-title"><h3>我的复述</h3><small id="noteStatus">仅存本机</small></div>
    <textarea maxlength="8000" id="memo" placeholder="${term?"这个词是什么意思？":"我的解释和仍有疑问的地方…"}">${esc(m.note)}</textarea>
    <div class="row">${[term?"仍有疑问":"已接触",term?"能复述":"能辨析"].map((x,i)=>
      btn("rate",x,String(i+1),m.confidence===i+1?"chip chosen":"chip")).join("")}
      ${btn("rate","清除自评","0","plain small")}</div></div>`;
}
function lesson(key,point) {
  const stats = s.stats[key];
  const related = Object.entries(s.points).filter(([k,x])=>k!==key &&
    (point.links.includes(x.title)||x.links.includes(point.title)||
    point.terms.some(t=>x.terms.some(m=>m.title===t.title)))).slice(0,8);
  const block = (title,body)=>body ? `<h3>${title}</h3><p class="pre">${esc(body)}</p>` : "";
  return `<div class="kicker">知识点 · ${stats.label}<span>题库主考 ${stats.main} 次 · 关联 ${stats.related} 次</span></div>
    <h1>${esc(point.title)}</h1><p class="lead pre">${esc(point.explanation)}</p>
    <div class="row">${btn("practiceKey","围绕本点出题",key,"primary","pen")}
      ${btn("fine","展开细目 · "+point.terms.length,key,"outline","stack")}</div>
    ${point.formula?`<div class="equation pre">${esc(point.formula)}</div>`:""}
    ${block("符号与含义",point.symbols)}${block("推导与机制",point.derivation)}
    ${block("应用情境",point.example)}${block("适用条件与边界",point.limits)}
    ${refs(point)}
    ${related.length ? `<h3>联想</h3><div class="row">${related.map(([k,x])=>btn("jump",x.title,k,"chip")).join("")}</div>`:""}
    <div class="recall"><span>回忆题</span><p>${esc(point.question)}</p>
      <details><summary>参考思路</summary><p class="pre">${esc(point.answer)}</p></details></div>
    ${memo(key)}`;
}
function detail(key,point,term) {
  return `<div class="kicker">第四级 · ${esc(point.title)}</div><h1>${esc(term.title)}</h1>
    <details class="definition" open><summary>释义</summary><p class="lead pre">${esc(term.definition)}</p></details>
    <div class="row">${btn("practiceKey","围绕此项出题",key,"primary","pen")}
    ${btn("jump","返回讲义",splitKey(key,3),"outline","book")}</div>${memo(key,true)}${refs(point)}`;
}
let saveTimer, saving=Promise.resolve();
export function saveNotes() {
  clearTimeout(saveTimer);
  const box=$(".memory");
  if (!box) return saving;
  const key=box.dataset.key;
  const note=$("#memo").value;
  if (note===noteFor(key).note && !box.dataset.dirty) return saving;
  const confidence=Number(box.dataset.rating??noteFor(key).confidence);
  const cid=s.cid;
  saving=saving.catch(()=>{}).then(async()=>{
    const m=await api("memo",{key,cid,note,confidence});
    if(s.cid===cid) s.memory[key]=m;
    if(box.isConnected && $("#memo").value===note) {
      delete box.dataset.dirty;
      $("#noteStatus").textContent="已保存";
    }
  });
  return saving;
}
act.rate = async val=>{
  const box=$(".memory");
  box.dataset.rating=val;
  box.dataset.dirty=1;
  await saveNotes();
  await refresh();
  if(!box.isConnected || s.view.page!=="map")return;
  const scroll=$(".reader").scrollTop;
  renderMap();
  $(".reader").scrollTop=scroll;
  toast("自评和复述已保存。");
};
act.source = async value=>{
  const pages = value.split(",").map(Number);
  modal("资料与图例",`<div class="compare">${pages.map(i=>{
    const page=s.course.sources[i-1];
    return `<article><h3>${esc(page.label)}</h3><div id="fig${i}"></div>
      <p class="pre">${esc(page.text||"该页没有提取到文字。")}</p></article>`;
  }).join("")}</div>`,true);
  for(const page of pages) {
    const {images} = await api("figures",{page});
    const target=$("#fig"+page);
    if (target) target.innerHTML=images.map(url=>`<img src="${esc(url)}" loading="lazy" alt="第 ${page} 页图例">`).join("");
  }
};
act.hub = key=>{
  if(s.view.key!==key || s.view.depth===1) return ui.go({page:"map",key,depth:s.view.depth});
  if(s.view.depth===3) return mapTo(key,2);
  return mapTo(splitKey(key,1),1);
};
act.pick = key=>mapTo(key,s.view.depth);
act.fine = key=>mapTo(key,3);
act.clear = ()=>{
  s.clear=!s.clear;
  saveSoon();
  $(".honey").classList.toggle("clear",s.clear);
  $("#clarity").textContent=s.clear?"显示记忆程度":"全部看清";
};
act.more = val=>ui.go({...s.view, key:splitKey(s.view.key,s.view.depth), from:Number(val)},true);
act.zoom = val=>{
  const svg=$(".honey"), scale=val==="0"?1:Math.min(2.2,Math.max(0.7,Number(svg.dataset.zoom||1)+Number(val)));
  svg.dataset.zoom=scale;
  saveSoon();
  svg.setAttribute("viewBox",[-362/scale,-323/scale,724/scale,646/scale].join(" "));
};
act.toc = () => modal("课程目录",`<div class="rows">${s.course.chapters.map((ch,i)=>
  `<button data-do="chapter" data-val="${i}"><span class="index">${num(i)}</span><strong>${esc(ch.title)}</strong>
  <small>${ch.topics.length} 节</small>${icon("right")}</button>`).join("")}</div>`);
export function renderMap() {
  const {depth,key} = s.view;
  const {chapter,topic,point,term,a,b}=parts(key);
  const root=splitKey(key,depth);
  const list=depth===1?chapter.topics:depth===2?topic.points:point.terms;
  const from=s.view.from ?? Math.floor((Number(key.split(".")[depth])||0)/6)*6;
  const title=depth===1?chapter:depth===2?topic:point;
  const side=term?detail(key,point,term):point&&depth===2?lesson(key,point):
    browse(root,title.title,title.summary||title.explanation,list);
  $("#stage").innerHTML=`<div class="mapbar">
    ${btn("back","","","outline square","back","返回上一页")}
    <button data-do="toc" class="toc">${icon("book")} 目录 ${icon("down",14)}</button>
    <div class="crumbs">${btn("chapter","第 "+num(a)+" 章　"+chapter.title,String(a),"plain")}
    ${topic?icon("right",14)+btn("jump",topic.title,[a,b].join("."),"plain"):""}
    ${point?icon("right",14)+btn("jump",point.title,splitKey(key,3),"plain"):""}</div>
    <div class="chapter-tabs">${s.course.chapters.length<=5?s.course.chapters.map((ch,i)=>
      btn("chapter",num(i)+"  "+ch.title,String(i),"chip"+(a===i?" chosen":""))).join(""):""}</div></div>
    <div class="workspace"><section class="board">
      <div class="board-head"><span><i></i> ${["","章节全景","本节知识点","细目回忆"][depth]} <b>${depth}–${depth+1} 级</b></span>
      <button data-do="clear">${icon("eye",16)} <span id="clarity">${s.clear?"显示记忆程度":"全部看清"}</span></button></div>
      <div class="field">${board(root,list,depth,from)}</div>
      ${list.length>6?`<div class="pager">${btn("more","上一组",String(from===0?Math.floor((list.length-1)/6)*6:from-6),"glass")}
        <span>${from/6+1} / ${Math.ceil(list.length/6)}</span>${btn("more","下一组",String(from+6>=list.length?0:from+6),"glass")}</div>`:""}
      <div class="board-foot"><button data-do="rules" class="legend">待探索 <i></i><i></i><i></i><i></i><i></i> 能迁移</button>
      <div class="zoom">${btn("zoom","","-0.2","plain square","minus","缩小")}
        ${btn("zoom","","0","plain square","fit","适应窗口")}${btn("zoom","","0.2","plain square","plus","放大")}</div></div>
    </section><aside class="reader sheet">${side}</aside></div>`;
  for (const g of $$(".region")) g.onkeydown=e=>{
    if (e.key==="Enter" || e.key===" ") {
      e.preventDefault(); safe(()=>act[g.dataset.do](g.dataset.val));
    }
  };
  if ($("#memo")) $("#memo").oninput=()=>{
    $(".memory").dataset.dirty=1;
    $("#noteStatus").textContent="保存中…";
    clearTimeout(saveTimer);
    saveTimer=setTimeout(()=>safe(saveNotes),400);
  };
}
