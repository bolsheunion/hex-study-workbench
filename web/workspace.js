// Small, course-local bookmarks. Question text, user answers and notes have their own records.
import {$, $$, act, api, btn, popup, s, safe, toast, ui} from "./shared.js";

let delayed, writes = Promise.resolve();
const pages = ["map","practice","records","library"];
const slot = v => v.page+":"+(v.id || v.key || "")+":"+(v.depth || "");
const columns = [".reader",".checklist","#exercises",".source-list","#memo","#answer","#chat","#request"];
function currentView() {
  const v=s.view;
  if(v.page==="practice") return v.id ? {page:v.page,id:v.id} : {page:v.page};
  return {...v};
}
export function remember() {
  if(!s.cid||!s.tabs||!s.course||!pages.includes(s.view.page)) return;
  const tabs=s.tabs, view=currentView(), key=slot(view);
  tabs[view.page]=view;
  tabs.last=view.page;
  tabs.clear=s.clear;
  if(s.plan) tabs.plan=s.plan;
  const offsets=columns.map(selector=>$(selector)?.scrollTop||0);
  const folds=$$("#stage details").slice(0,120).map(el=>el.open);
  const pos=tabs.positions??={};
  delete pos[key];
  pos[key]={y:window.scrollY,offsets,folds,zoom:Number($(".honey")?.dataset.zoom||1)};
  if(Object.keys(pos).length>36) delete pos[Object.keys(pos)[0]];
}
export function saveTabs() {
  clearTimeout(delayed);
  if(!s.cid||!s.tabs) return writes;
  remember();
  const cid=s.cid, tabs=structuredClone(s.tabs);
  writes=writes.catch(()=>{}).then(()=>api("save-tabs",{cid,tabs}));
  return writes;
}
export function saveSoon() {
  clearTimeout(delayed);
  delayed=setTimeout(()=>safe(saveTabs),500);
}
export function restoreScroll() {
  const p=s.tabs.positions?.[slot(s.view)];
  if(p) {
    if($(".honey") && p.zoom>0 && p.zoom!==1) act.zoom(String(p.zoom-1));
    $$("#stage details").forEach((el,i)=>{if(i<p.folds?.length) el.open=p.folds[i]});
    columns.forEach((sel,i)=>{const el=$(sel);if(el) el.scrollTop=Number(p.offsets?.[i])||0});
  }
  window.scrollTo(0,Number(p?.y)||0);
}
export function tab(page) {
  if(!pages.includes(page)) return;
  const j=s.job;
  // A second exercise can be open when the first one finishes.
  if(j && j.cid===s.cid && page!==s.view.page && page===destination(j).page &&
     (page==="library"|| (s.tabs.practice?.id||"")===j.item)) return act.job();
  if(page===s.view.page) {
    if(page==="practice" && s.view.id) return act.practiceHome();
    return;
  }
  return ui.go(s.tabs[page] || (page==="map"?{page,key:"0",depth:1}:{page}));
}

const labels={question:"出题",review:"批阅",follow:"答疑",appeal:"复核",chapter:"建课"};
export const running=j=>["starting","running","stopping","saving"].includes(j?.state);
const destination=j=>j.op==="chapter" ? {page:"library"} :
  {page:"practice",id:j.result || j.item || undefined};
function owns(j) {
  if(!j||!s.course||s.cid!==j.cid) return false;
  if(j.op==="chapter") return s.view.page==="library";
  return s.view.page==="practice" && (s.view.id||"")===(j.item||"");
}
export function frozen() {
  const j=s.job;
  return running(j) && (j.op==="chapter" ? s.view.page==="library" : owns(j));
}
function caption(j) {
  const op=labels[j.op]||"处理";
  if(j.state==="starting") return "正在提交";
  if(j.state==="running") return op+"中 "+j.elapsed+"s";
  if(j.state==="stopping") return "正在停止";
  if(j.state==="saving") return "正在保存";
  return op+({done:"完成",cancelled:"已取消",failed:"未完成"}[j.state]||"中");
}
export function taskBadge() {
  const el=$("#jobBox"), j=s.job;
  if(!el) return;
  const button=$(".status");
  if(button)button.hidden=!!j;
  el.hidden=!j;
  for(const b of $$('[data-do="nav"]')) {
    if(j && s.cid===j.cid && b.dataset.val===destination(j).page)
      b.dataset.task=running(j)?"busy":j.state==="done"?"ready":"error";
    else delete b.dataset.task;
  }
  if(j) {
    const state=running(j)?"busy":j.state==="done"?"ready":"error";
    el.dataset.state=state;
    const label=caption(j);
    if(el.dataset.render!==j.job+j.state){
      el.dataset.render=j.job+j.state;
      el.innerHTML=btn("job",label,"","job-link","",label+" · 查看任务")+
        (j.state==="running"?btn("cancelTask","","","job-cancel","close","取消当前任务"):"");
    } else {
      const link=$(".job-link",el);
      link.textContent=label;
      link.title=label+" · 查看任务";
    }
  }
  // Lock only the record being evaluated. Other drafts remain editable.
  const lock=frozen();
  const section=s.view.page==="library"?$("#stage .split"):
    s.view.page==="practice"?(s.view.id?$("#stage .split"):$("#stage .split>section")):null;
  if(section) section.inert=lock;
  const remove=$('[data-do="removeCourse"]');
  if(remove)remove.disabled=running(j)&&s.cid===j.cid;
  for(const b of $$('#stage [data-do="generate"],#stage [data-do="submit"],#stage [data-do="follow"],#stage [data-do="appeal"],#stage [data-do="build"],#stage [data-do="variant"]')){
    b.disabled=running(j);
    b.title=running(j)?"另一项任务正在处理，右上角可查看进度。":"";
  }
}
let pollTimer, observing=false;
async function acknowledge(job){
  if(s.job?.job!==job.job) return;
  s.job=null;taskBadge();
  await api("task-seen",{job:job.job});
}
function notify(j){
  toast((j.error||caption(j))+" · 顶部可回到"+(j.op==="chapter"?"课程草稿":"练习室"));
}
async function complete(job, initial=false) {
  const same=()=>s.job?.job===job.job;
  if(job.state==="done"&&job.op==="chapter"){
    const {draft}=await api("get-draft");
    if(same()) s.draft=draft;
  } else if(job.state==="done"&&s.cid===job.cid) {
    const data=await api("overview",{cid:job.cid});
    if(same()&&s.cid===job.cid) {
      // A note being typed while grading may be newer than the server snapshot.
      s.items=data.items;s.stats=data.stats;
    }
  }
  if(!same()) return;
  s.job=job;taskBadge();
  if(!initial&&owns(job)&&!popup.open) {
    if(job.error){toast(job.error);await acknowledge(job);return}
    return act.job();
  }
  notify(job);
}
async function follow(){
  clearTimeout(pollTimer);
  if(!running(s.job)||s.job.state==="starting"||observing) return;
  observing=true;
  try {
    const job=await api("task-state");
    if(!job.job) {s.job=null;taskBadge();return}
    if(running(job)){s.job=job;taskBadge()}
    else await complete(job);
  } catch(e) {
    toast("正在重新查询任务状态。"+e.message);
  } finally {
    observing=false;
    if(running(s.job))pollTimer=setTimeout(follow,850);
  }
}
export async function connectTasks() {
  const job=await api("task-state");
  if(job.job)s.job=job;
}
export function resumeTasks(){
  taskBadge();
  if(running(s.job))return follow();
  if(s.job) return safe(()=>complete(s.job,true));
}
export async function startTask(op,data) {
  if(running(s.job))throw Error("已有一项 Codex 请求，右上角可返回。");
  const cid=s.cid, job=crypto.randomUUID();
  s.job={op,cid,job,item:data.id||data.parent||"",elapsed:0,state:"starting"};
  taskBadge();
  try{
    await saveTabs();
    s.job=await api("task-start",{op,job,cid,...data});
    taskBadge();
    toast(caption(s.job)+"，可以继续看地图或写其他题。");
    return follow();
  }catch(e){
    s.job=null;taskBadge();
    // A lost start response is not a reason to send the same work twice.
    await connectTasks();
    if(!s.job) throw e;
    resumeTasks();
    if(s.job?.job!==job) throw e;
  }
}
act.cancelTask=async()=>{
  const j=s.job;
  if(j?.state!=="running")return;
  await api("cancel",{job:j.job});
  await follow();
};
act.job=async()=>{
  const j=s.job;
  if(!j) return;
  const view=destination(j);
  if(s.cid!==j.cid) await ui.open(j.cid,view);
  else if(!owns(j)||(j.result&&j.result!==j.item)) await ui.go(view);
  else if(!running(j)) await ui.paint();
  if(running(j)){taskBadge();return}
  if(j.error)toast(j.error);
  else if(j.op==="chapter"&&s.view.page==="library"&&s.draft?.chapters[j.chapter]&&!popup.open)
    act.previewChapter(j.chapter);
  else if(s.cid===j.cid && s.view.id===j.result) {
    const target=j.op==="follow"?$("#talk p:last-child"):$("#feedback");
    target?.scrollIntoView({block:"nearest"});
  }
  await acknowledge(j);
};
export function seenOnOpen() {
  const j=s.job;
  if(!j||running(j)||j.op==="chapter"||popup.open||j.cid!==s.cid)return;
  if(s.view.page==="practice" && s.view.id && s.view.id===j.result && s.q?.id===j.result)
    safe(()=>acknowledge(j));
}
