import {$, $$, act, api, btn, download, esc, icon, modal, option, parts, popup, refresh,
        s, safe, splitKey, stamp, toast, ui, where} from "./shared.js";
import {startTask, saveSoon, frozen, taskBadge, running} from "./workspace.js";

const grades={pass:"通过",partial:"待补充",revise:"待订正",void:"题目作废"};
const aids={hint:"提示",solution:"参考解",cards:"解题篮",follow:"追问"};
const levels=["基础理解","作业水平","期末难度","综合拔高","自定难度"];
const kinds=["简答推理","辨析改错","定量计算","情境分析","按文字要求"];
const labels={all:"全课范围",chapter:"按章",gap:"待补漏",due:"到期复习",custom:"跨章勾选",term:"指定细目"};
const listOf=o=>Object.entries(o).map(([k,v])=>option(k,v,s.plan.mode)).join("");
const opts=(a,x)=>a.map(k=>option(k,k,x)).join("");
function selectedCards() {
  return $$('.card[aria-pressed="true"]').map(el=>el.dataset.val);
}
let timer, writes=Promise.resolve();

act.planFrom=(keys,term=null)=>{
  const j=s.job;
  if(running(j)&&j.cid===s.cid&&j.op==="question"&&!j.item) return act.job();
  s.plan={...(s.plan||makePlan()),mode:term!=null?"term":"custom",keys:[...keys],term,search:""};
  return ui.go({page:"practice"});
};
act.practiceKey=key=>{
  const focus=key.split(".").length===4;
  return act.planFrom(where(splitKey(key,3)),focus?parts(key).d:null);
};
act.openItem=id=>ui.go({page:"practice",id});
act.practiceHome=()=>ui.go({page:"practice"});
function makePlan() {
  return {mode:"chapter",chapter:"0",keys:[],difficulty:levels[1],kind:kinds[0],instructions:"",term:null};
}
function scope() {
  const p=s.plan;
  if(p.mode==="chapter") return where(p.chapter);
  if(p.mode==="custom") return p.keys;
  if(p.mode==="term") return p.keys.slice(0,1);
  return Object.keys(s.points).filter(k=>p.mode==="all"||s.stats[k][p.mode]);
}
function choose() {
  const p=s.plan, keys=scope();
  const selected=new Set(p.keys);
  const names={...labels};
  if (p.term==null) delete names.term;
  $("#scope").innerHTML=`<label>考查范围<select id="mode">${listOf(names)}</select></label>
    ${p.mode==="chapter"?`<label>章节<select id="chapter">${s.course.chapters.map((c,i)=>
      option(i,c.title,p.chapter)).join("")}</select></label>`:""}
    ${p.mode==="term"?`<p class="scope-name">${esc(s.points[keys[0]].terms[p.term].title)}</p>`:""}
    ${p.mode==="custom"?`<div class="row"><input id="searchCheck" placeholder="筛选知识点">
      ${btn("toggleRange","切换筛选项","","plain small")}</div>
      <div class="checklist">${Object.entries(s.points).map(([key,pt])=>{
        const {topic,chapter}=parts(key);
        return `<label class="inline"><input class="checkScope" type="checkbox" value="${key}" ${selected.has(key)?"checked":""}>
          <span>${esc(pt.title)} <small>${esc(chapter.title+" / "+topic.title)}</small></span></label>`;
      }).join("")}</div>`:""}
    <small id="scopeCount"></small>`;
  $("#mode").onchange=e=>{p.mode=e.target.value;choose()};
  if($("#chapter")) $("#chapter").onchange=e=>{p.chapter=e.target.value;choose()};
  const count=()=>{
    const n=scope().length;
    $("#scopeCount").textContent=n?`已选 ${n} 点${n>16?" · 本次随机抽取 16 个候选":""} · 每题主考 1 点，最多关联 2 点`:"范围为空，可更换范围或勾选知识点。";
  };
  if($("#searchCheck")){
    const update=()=>{
      p.keys=$$(".checkScope:checked").map(el=>el.value);
      p.term=null;
      saveSoon();
      const item=$('#mode option[value="term"]');
      if(item) item.remove();
      count();
    };
    const search=$("#searchCheck");
    search.value=p.search||"";
    search.oninput=()=>{
      p.search=search.value;
      const query=p.search.trim().toLowerCase();
      for(const label of $$(".checklist label")) label.hidden=!label.textContent.toLowerCase().includes(query);
    };
    search.oninput();
    act.toggleRange=()=>{
      const visible=$$(".checkScope").filter(el=>!el.parentElement.hidden);
      const desired=visible.some(el=>!el.checked);
      visible.forEach(el=>{el.checked=desired});update();
    };
    for(const el of $$(".checkScope")) el.onchange=update;
  }
  count();
}
function historyList(filter="all") {
  const items=s.items.filter(x=>filter==="all"||(filter==="bank"&&x.bank)||
    (filter==="gaps"&&["待补充","待订正"].includes(x.status)));
  $("#exercises").innerHTML=items.map((x,i)=>
    `<button data-do="openItem" data-val="${x.id}" class="item">
      <div class="row spread"><span class="tag ${["待订正","待补充"].includes(x.status)?"warn":""}">${x.status}</span>
      <small>${x.bank?"原题库":"现场题"} · ${esc(x.difficulty)} · ${stamp(x.changed)}</small></div>
      <span>${esc(x.stem)}</span></button>`).join("")||'<p class="empty">这个范围还没有题目。</p>';
}
function drawPlan() {
  const p=s.plan;
  $("#stage").innerHTML=`<section class="pagewrap">
    <div class="pagehead"><div><div class="eyebrow">PRACTICE · ${esc(s.course.title)}</div>
      <h1>练习室</h1></div>${btn("bank","管理原题库","","outline","stack")}</div>
    <div class="split"><section class="sheet pad">
      <h2>现场出一道题</h2><div id="scope"></div>
      <div class="pair"><label>难度<select id="difficulty">${opts(levels,p.difficulty)}</select></label>
      <label>题型<select id="kind">${opts(kinds,p.kind)}</select></label></div>
      <label>补充要求<textarea maxlength="1500" id="request" rows="4" placeholder="例如，给出两组数据，需要判断能否直接比较，题干不透露要用的公式。">${esc(p.instructions)}</textarea></label>
      <p class="fineprint">Codex 会收到候选知识点的讲义文字、题型、难度和补充要求。原页和自评笔记留在本机。</p>
      ${btn("generate","用 Codex 出题","","primary full","spark")}
    </section><aside class="sheet pad"><div class="line-title"><h2>我的题目</h2>
      <select aria-label="筛选题目" id="itemFilter"><option value="all">全部题目</option><option value="bank">原题库</option>
      <option value="gaps">待订正</option></select></div><div id="exercises"></div></aside></div></section>`;
  choose();
  $("#itemFilter").value=p.filter||"all";
  historyList(p.filter);
  $("#difficulty").onchange=e=>{p.difficulty=e.target.value};
  $("#kind").onchange=e=>{p.kind=e.target.value};
  $("#request").oninput=e=>{p.instructions=e.target.value};
  $("#itemFilter").onchange=e=>historyList(p.filter=e.target.value);
  $(".pagewrap").addEventListener("input",saveSoon);
  taskBadge();
}
act.bank=()=>{
  modal("原题库",`<p>每题的第一个编号是主考点，其余为关联点。原题库的出现次数会显示在讲义和复习台账中，现场出题不参与统计。</p>
    <p>导入文件为 JSON 数组，每项含题干、提示、参考解和 1–3 个考点编号。重复题干会自动跳过。</p>
    <div class="row">${btn("exampleBank","题库模板","","outline","download")}${btn("pointIndex","本课编号表","","outline","download")}
    ${btn("loadBank","导入原题","","primary","upload")}</div><input id="loadBank" type="file" accept=".json" hidden>`);
  $("#loadBank").onchange=e=>safe(async()=>{
    const file=e.target.files[0];e.target.value="";
    if(!file) return;
    if(file.size>16*1024*1024) throw Error("题库文件超过 16 MiB。");
    const {added}=await api("bank",{items:JSON.parse(await file.text())});
    await refresh();popup.close();drawPlan();toast("新增 "+added+" 道原题。");
  });
};
act.exampleBank=()=>download("bank-template.json",[{stem:"输入题干",hint:"输入一条提示",solution:"输入审核过的参考解",targets:[Object.keys(s.points)[0]]}]);
act.pointIndex=()=>download("point-index.json",Object.keys(s.points).map(id=>{
  const {chapter,topic,point}=parts(id);return {id,chapter:chapter.title,topic:topic.title,title:point.title};
}));
act.loadBank=()=>$("#loadBank").click();
act.generate=async()=>{
  const p=s.plan;
  if(!scope().length) throw Error("考查范围为空。");
  if((p.difficulty===levels[4]||p.kind===kinds[4])&&!p.instructions.trim()) throw Error("请填写自定要求。");
  return startTask("question",{scope:scope().slice(),difficulty:p.difficulty,kind:p.kind,
    instructions:p.instructions,term:p.mode==="term"?p.term:null});
};
function displayReview(r) {
  return `<h3><span class="tag ${r.verdict==="pass"?"":"warn"}">${grades[r.verdict]}</span></h3>
    ${r.quote?`<blockquote>${esc(r.quote)}</blockquote>`:""}
    <p class="pre">${esc(r.feedback)}</p><p class="pre"><b>下一步　</b>${esc(r.nextStep)}</p>`;
}
function historyEntry(item,i) {
  const latest=(item.appeals.at(-1)||item).review;
  return `<article class="attempt">
    <div class="line-title"><b>第 ${i+1} 次作答 · ${item.independent?"独立":"辅助或订正"}</b><small>${stamp(item.time)}</small></div>
    <p class="pre original">${esc(item.answer)}</p>
    ${item.appeals.length?`<details><summary>查看初判及复核过程</summary>${displayReview(item.review)}
      ${item.appeals.map(x=>`<h3>复核 · ${stamp(x.time)}</h3><p>${esc(x.note)}</p>${displayReview(x.review)}
      <p>${esc(x.reason)}</p><details><summary>复核前的参考解</summary><p class="pre">${esc(x.oldSolution)}</p></details>`).join("")}
      </details><p>${esc(item.appeals.at(-1).reason)}</p>`:""}
    ${displayReview(latest)}</article>`;
}
function cards(q) {
  if(!q.cards) return "";
  const marked=new Set(q.picked);
  return `<section class="basket"><h3>可能用到什么？</h3><p class="muted">词块混有干扰项。选卡只保存在本机，不参与批阅。</p>
   <div class="tiles">${q.cards.map(k=>
     `<button class="card" data-do="toggleCard" data-val="${k}" aria-pressed="${marked.has(k)}">${esc(s.points[k].title)}</button>`).join("")}</div>
   <p id="picked">${esc([...marked].map(k=>s.points[k].title).join(" · ")||"尚未选择")}</p></section>`;
}
function drawItem() {
  const q=s.q;
  const aux=q.aids.length?q.aids.map(a=>aids[a]).join("、"):"无";
  $("#stage").innerHTML=`<section class="pagewrap">
    <div class="pagehead"><div class="row">${btn("back","","","outline square","back","返回上一页")}
      <div><div class="eyebrow">${q.bank?"原题库":"现场题"} · ${esc(q.difficulty)}</div>
      <h1>${esc(q.kind)}${q.void?" · 题目已作废":""}</h1></div></div>
      <div class="row">${q.parent?btn("openItem","回到原题",q.parent):""}${btn("practiceHome","我的题目")}</div></div>
    <div class="split"><div class="sheet pad">
     <p class="stem pre">${esc(q.stem)}</p>
     ${q.void?'<p class="error">本题已退出掌握度计算，可以申请复核或另做变式。</p>':
       `<label>${q.log.length?"订正思路":"我的解题思路"}<textarea id="answer" rows="8" maxlength="12000" placeholder="判断条件、采用的关系、关键推理和结论…">${esc(q.draft)}</textarea></label>
       <div class="row spread"><small id="answerStatus">原稿保存在本机</small>
       ${btn("submit",q.log.length?"交给 Codex 复批":"交给 Codex 批阅","","primary","pen")}</div>
       <p class="fineprint">批阅只发送题干、参考解和本次手打思路。首次作答前查看解题篮、提示、参考解或追问会记录为辅助作答。</p>`}
      ${q.log.length?`<div id="feedback"><h2>批阅与订正</h2>
        ${q.log.map(historyEntry).reverse().join("")}</div>`:""}
      ${q.targets?`<div class="row">${q.targets.map(k=>btn("jump",s.points[k].title,k,"chip","book")).join("")}</div>`:""}
    </div><aside class="sheet pad">
      <h2>提示与答疑</h2>
      <div class="row">${btn("assist","解题篮","cards","outline","map")}
      ${btn("assist","一条提示","hint","outline","spark")}
      ${btn("assist","查看解答","solution","outline","book")}</div>
      <small>本题曾使用的辅助　${esc(aux)}</small>
      ${q.hint?`<p class="callout pre">${esc(q.hint)}</p>`:""}${cards(q)}
      ${q.solution?`<h3>参考解</h3><p class="pre">${esc(q.solution)}</p>`:""}
      <div id="talk">${q.talk.map(t=>`<p class="original pre">${esc(t.question)}</p>
          <p class="pre">${esc(t.reply)}</p>`).join("")}</div>
      <label>追问或复核理由<textarea rows="4" id="chat" maxlength="3000" placeholder="例如，只指出我第一步错在什么条件。">${esc(q.chatDraft)}</textarea></label>
      <div class="row">${btn("follow","追问 Codex","","soft","spark")}
      ${q.log.length?btn("appeal","复核最近一次判定","","outline","reset"):""}</div>
      <p class="fineprint">追问附带当前草稿、最近两次作答和五轮对话。复核会重新检查题面、参考解和最近一次原答，保留原判。</p>
      ${btn("variant","针对本题出变式","","outline full","pen")}
    </aside></div></section>`;
  for(const el of $$("#answer,#chat")) el.oninput=()=>{
    if($("#answerStatus")) $("#answerStatus").textContent="保存中…";
    clearTimeout(timer);
    timer=setTimeout(()=>safe(saveAnswer),450);
  };
}
export function saveAnswer() {
  clearTimeout(timer);
  if(!s.q||!$("#chat")||s.q.id!==s.view.id) return writes;
  const q=s.q, draft=$("#answer")?.value??q.draft,chatDraft=$("#chat").value;
  const cid=s.cid, picked=selectedCards();
  writes=writes.catch(()=>{}).then(async()=>{
    if(draft.trim()!==q.draft||chatDraft.trim()!==q.chatDraft||picked.join()!==(q.picked||[]).join()) {
      const out=await api("draft",{cid,id:q.id,rev:q.rev,draft,chatDraft,picked});
      Object.assign(q,out);
    }
    if(s.q===q && $("#answerStatus")) $("#answerStatus").textContent="原稿已保存";
  });
  return writes;
}
act.toggleCard=(_,el)=>{
  el.setAttribute("aria-pressed",String(el.getAttribute("aria-pressed")!=="true"));
  $("#picked").textContent=selectedCards().map(k=>s.points[k].title).join(" · ")||"尚未选择";
  $("#chat").oninput();
};
async function submitAction(action, aid) {
  const q=s.q,cid=s.cid;
  if(!q||frozen())return;
  await saveAnswer();
  if(s.q!==q||s.view.id!==q.id||s.cid!==cid) return;
  const data={id:q.id,rev:q.rev,aid};
  if(action==="review"&&!q.draft) throw Error("批阅需要你写下自己的思路。");
  if(action==="follow"&&!q.chatDraft) throw Error("请填写要追问的内容。");
  if(action==="question") return startTask(action,{parent:q.id});
  if(action!=="assist") return startTask(action,data);
  const result=await api(action,data);
  if(s.q!==q||s.view.id!==q.id||s.cid!==cid) return;
  s.q=result;
  await refresh();
  if(s.q===result&&s.view.id===q.id&&s.cid===cid) {drawItem();taskBadge()}
}
act.assist=aid=>submitAction("assist",aid);
act.submit=()=>submitAction("review");
act.follow=()=>submitAction("follow");
act.appeal=()=>submitAction("appeal");
act.variant=()=>submitAction("question");
export async function renderPractice() {
  const view=s.view;
  if(!view.id) {
    s.q=null;
    s.plan??=makePlan();
    drawPlan();
    await refresh();
    if(s.view===view) {historyList($("#itemFilter").value);taskBadge()}
    return;
  }
  $("#stage").innerHTML='<p class="splash">正在恢复题目…</p>';
  const q=await api("item",{id:view.id});
  if(s.view!==view) return;
  s.q=q;
  drawItem();
}
