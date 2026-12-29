import {$, $$, act, api, btn, download, esc, guardText, icon, modal, option, popup,
        s, safe, readFile, toast, ui} from "./shared.js";
import {startTask, frozen} from "./workspace.js";

const emptyDraft=()=>({title:"",heading:"",instructions:"",selection:"",pages:[],chapters:[]});
let timer, dirty=false, save=Promise.resolve();
function queue() {
  dirty=true;
  clearTimeout(timer);
  timer=setTimeout(()=>safe(saveImport),550);
  if($("#importStatus")) $("#importStatus").textContent="本机草稿 · 保存中";
}
export function saveImport() {
  clearTimeout(timer);
  if (!s.draft || !dirty) return save;
  dirty=false;
  const snapshot=structuredClone(s.draft);
  save=save.catch(()=>{}).then(async()=>{
    try {
      await api("set-draft",{draft:snapshot});
      if($("#importStatus")) $("#importStatus").textContent="本机草稿 · 已保存";
    } catch(e) {dirty=true; throw e;}
  });
  return save;
}
function selection(str, total) {
  if(!str.trim()) return [];
  const list=new Set();
  for(const part of str.replace(/，/g,",").split(",")) {
    const range=part.trim().match(/^(\d+)(?:\s*[-–]\s*(\d+))?$/);
    if(!range) throw Error("页号格式示例为 1-3,5,8。");
    const a=Number(range[1]),b=Number(range[2]||a);
    if(a<1||b>total||a>b) throw Error("资料页码超出范围。");
    for(let ref=a;ref<=b;ref++) list.add(ref);
  }
  return Array.from(list).sort((a,b)=>a-b);
}
function pageStats() {
  const d=s.draft;
  let ids=[];
  try {
    ids=selection(d.selection,d.pages.length);
    const chars=ids.reduce((n,i)=>n+d.pages[i-1].text.length,0);
    const images=ids.reduce((n,i)=>n+d.pages[i-1].images.length,0);
    $("#size").textContent=`${ids.length} 页 · ${chars} 字符 · ${images} 张图`;
    $("#sendImages").disabled=!images;
    if(!images) $("#sendImages").checked=false;
  } catch(e) {$("#size").textContent=e.message}
  for(const el of $$(".page-check")) el.checked=ids.includes(Number(el.value));
}
function blockLabel(k,heading) {
  return `<div class="line-title"><h2><span class="step">${k}</span>${heading}</h2></div>`;
}
function draw() {
  const d=s.draft;
  const pages=d.pages.map((p,i)=>`<div class="file-row">
      <input class="page-check" type="checkbox" value="${i+1}" aria-label="选择资料 ${i+1}">
      <button data-do="inspect" data-val="${i}"><b>${i+1}</b>
        <span>${esc(p.label)}<small>${esc(p.text.slice(0,65)||"未提取到文字")}</small></span>
        <small>${p.text.length} 字${p.images.length?" · "+p.images.length+" 图":""}</small>${icon("right",15)}</button></div>`).join("");
  $("#stage").innerHTML=`<section class="pagewrap">
    <div class="pagehead"><div><div class="eyebrow">COURSES · LOCAL LIBRARY</div>
      <h1>我的课程</h1></div><div class="row">
      ${btn("importCourse","导入课程包","","outline","upload")}
      ${btn("exportCourse","导出当前课","","outline","download")}</div></div>
    <div class="catalog">${s.catalog.map(c=>
      `<button data-do="openCourse" data-val="${esc(c.id)}" class="chip ${c.id===s.cid?"chosen":""}">
        ${icon("book",16)} ${esc(c.title)}${c.id==="demo"?" · 示例":""}</button>`).join("")}
      ${s.cid!=="demo"?btn("removeCourse","移除当前课","","plain danger"):""}</div>
    <div class="split"><div class="sheet pad">
      ${blockLabel(1,"导入自己的材料")}
      <label>课程名称<input data-field="title" maxlength="100" value="${esc(d.title)}" placeholder="例如 大学物理 · 波动"></label>
      <div class="drop" id="drop"><b>${icon("upload",21)} 选择或拖入课件</b>
        <p>MD、TXT、PPTX、DOCX${s.features.pdf?"、PDF":""} · 每份最多 32 MiB</p>
        <div class="row">${btn("files","选择文件","","primary")}${btn("paste","粘贴文字")}
          ${btn("sample","试用测距讲义","","plain")}</div>
        <label class="inline"><input id="extract" type="checkbox" ${s.features.figures?"checked":"disabled"}>本机提取 PDF 页图或 PPTX 位图</label></div>
      <input type="file" id="files" multiple hidden accept=".txt,.md,.pdf,.pptx,.docx">
      <input type="file" id="json" hidden accept=".json">
      <small>${s.features.pdf?"版面复杂的课件可先转为 PDF。DOCX 仅读正文。":
        "启用 PDF 与图片需要先安装 README 中的可选组件。PPTX 和 DOCX 的正文可以直接导入。"}</small>
      <p class="error" id="warnings" hidden></p>
      ${d.pages.length?`<div class="line-title"><h3>资料页 · ${d.pages.length}</h3>
       ${btn("allPages","全选 / 取消","","plain small")}</div><div class="source-list">${pages}</div>
       <small>点击页名可以查看、编辑原文或移除图片。文件名只用于本机索引。</small>`:""}
      ${blockLabel(2,"按原目录生成一章")}
      <div class="pair"><label>资料编号<input maxlength="2600" data-field="selection" placeholder="1-3,5" value="${esc(d.selection)}"></label>
        <label>章节名称<input maxlength="100" data-field="heading" placeholder="可留空" value="${esc(d.heading)}"></label></div>
      <label>给 Codex 的要求<textarea maxlength="1500" data-field="instructions" placeholder="保留讲义顺序，补足变量定义与推导，例题用国际单位。">${esc(d.instructions)}</textarea></label>
      <div class="row spread"><label class="inline"><input id="sendImages" type="checkbox">本次附上所选页图</label><small id="size"></small></div>
      <p class="fineprint">点击生成会将所选页文字、编号、课程与章节名称、要求和勾选的图发给 Codex。单次最多 80 页、24,000 字符、10 张图。发送前请核对个人信息与使用权限。</p>
      ${btn("build","用 Codex 生成本章","","primary","spark")}
    </div><aside class="sheet pad">
      <div class="row spread"><small id="importStatus">本机课程草稿</small>${btn("clearImport","清空草稿","","plain small")}</div>
      ${blockLabel(3,"核对章节并加入课程")}
      <p class="muted">每次生成追加一章。后续章节可继续添加文件或改选资料编号。核对讲义、顺序与引用后即可安装。</p>
      ${d.chapters.length?d.chapters.map((ch,i)=>`<article class="built"><b>${i+1}　${esc(ch.title)}</b>
        <p>${esc(ch.summary)}</p><small>${esc(ch.topics.map(t=>t.title).join(" · "))}</small>
        <div class="row">${btn("previewChapter","核对讲义",i,"outline small")}
        ${i?btn("moveChapter","上移",i,"plain small"):""}
        ${btn("dropChapter","移除",i,"plain small danger")}</div></article>`).join("")
        :'<div class="empty"><b>这里会显示生成的讲义</b><p>用“试用测距讲义”可从一份三段式材料开始。</p></div>'}
      ${d.chapters.length?btn("install","加入我的课程","","primary full","check"):""}
      <h3>资料去向</h3><p class="muted">课程包包含讲义、被引用的原文及图例。答题记录、题库和私人笔记单独保存在本机。分享课程包前需要核查资料授权。</p>
      ${btn("connection","Codex 与数据说明","","plain","spark")}
    </aside></div></section>`;
  for(const f of $$("[data-field]")) f.oninput=()=>{
    d[f.dataset.field]=f.value;
    queue();
    if(f.dataset.field==="selection") pageStats();
  };
  for(const el of $$(".page-check")) el.onchange=()=>{
    d.selection=$$(".page-check:checked").map(e=>e.value).join(",");
    $('[data-field="selection"]').value=d.selection;
    queue();pageStats();
  };
  $("#files").onchange=e=>safe(()=>addFiles([...e.target.files]));
  $("#json").onchange=e=>safe(async()=>{
    const file=e.target.files[0]; e.target.value="";
    if(!file) return;
    if(file.size>64*1024*1024) throw Error("文件超过 64 MiB。");
    const course=JSON.parse(await file.text());
    const result=await api("install",{course});
    await ui.open(result.cid);
  });
  $("#drop").ondragover=e=>{e.preventDefault();$("#drop").classList.add("drag")};
  $("#drop").ondragleave=()=>$("#drop").classList.remove("drag");
  $("#drop").ondrop=e=>{
    e.preventDefault();$("#drop").classList.remove("drag");
    if(!frozen())safe(()=>addFiles([...e.dataTransfer.files]));
  };
  pageStats();
}
export async function renderLibrary() {
  if(!s.draft) {
    $("#stage").innerHTML='<p class="splash">正在读取本机草稿…</p>';
    const {draft}=await api("get-draft");
    s.draft=draft||emptyDraft();
  }
  if(s.view.page==="library") draw();
}
function asBase64(file) {
  return new Promise((resolve,reject)=>{
    const reader=new FileReader();
    reader.onload=()=>resolve(String(reader.result).split(",")[1]);
    reader.onerror=()=>reject(Error("文件读取失败。"));
    reader.readAsDataURL(file);
  });
}
async function addFiles(files) {
  const warnings=new Set();
  const d=s.draft, start=d.pages.length;
  const collect=$("#extract").checked;
  for(const f of files) {
    try {
      if(f.size>32*1024*1024) throw Error("文件大于 32 MiB。");
      const out=await readFile({file:await asBase64(f),name:f.name,figures:collect});
      if(d.pages.length+out.pages.length>600) throw Error("一份草稿最多容纳 600 页。");
      const old=d.pages.length;
      d.pages.push(...out.pages);
      if(new Blob([JSON.stringify(d)]).size>48*1024*1024) {
        d.pages.length=old;
        throw Error("草稿超过 48 MiB，可拆分课程或去掉原图。");
      }
      if(!d.title) d.title=f.name.replace(/\.[^.]+$/,"").slice(0,100);
      out.warnings.forEach(x=>warnings.add(x));
    } catch(e) {warnings.add(f.name+" · "+e.message)}
  }
  if(d.pages.length>start) {
    d.selection=start+1===d.pages.length?String(start+1):(start+1)+"-"+d.pages.length;
    queue();
  }
  draw();
  if(warnings.size) {
    $("#warnings").hidden=false;$("#warnings").textContent=[...warnings].join("\n");
  }
  await saveImport();
}
act.files=()=>$("#files").click();
act.importCourse=()=>$("#json").click();
act.openCourse=cid=>ui.open(cid);
act.exportCourse=async()=>download(s.course.title+".hex.json",await api("export"));
act.allPages=()=>{
  s.draft.selection=$$(".page-check:checked").length===s.draft.pages.length?"":"1-"+s.draft.pages.length;
  $('[data-field="selection"]').value=s.draft.selection;
  queue();pageStats();
};
act.sample=async()=>{
  const res=await fetch("/echoes.md");
  if(!res.ok) throw Error("示例材料未安装。");
  await addFiles([new File([await res.text()],"回声与测距.md")]);
};
act.paste=()=>modal("粘贴课程资料",`<label>材料名<input id="srcName" maxlength="80" value="课堂笔记"></label>
  <label>文字或 Markdown<textarea id="srcText" rows="12" maxlength="300000"></textarea></label>
  ${btn("addText","保存在本机","","primary","plus")}`);
act.addText=async()=>{
  const content=guardText($("#srcText").value,"需要粘贴课程文字。");
  const name=($("#srcName").value.trim()||"笔记")+".md";
  popup.close();await addFiles([new File([content],name)]);
};
act.inspect=v=>{
  const p=s.draft.pages[Number(v)];
  modal("资料 "+(Number(v)+1)+" · "+p.label,`<div class="previews">
    ${p.images.map((src,i)=>`<label><img alt="图 ${i+1}" src="${esc(src)}"><input class="keep" type="checkbox" checked> 保留图 ${i+1}</label>`).join("")}
    </div><label>文字摘录<textarea id="pageBody" maxlength="24000" rows="10">${esc(p.text)}</textarea></label>
    <p class="muted">原文件不受影响。已生成的讲义不会随摘录自动更新。</p>
    ${btn("savePage","保存摘录",v,"primary")}`, true);
};
act.savePage=async v=>{
  const p=s.draft.pages[Number(v)];
  p.text=$("#pageBody").value.trim();
  const checks=$$(".keep");
  p.images=p.images.filter((_,i)=>checks[i].checked);
  queue();await saveImport();popup.close();draw();
};
act.build=async()=>{
  const d=s.draft;
  guardText(d.title,"需要课程名称。");
  const ids=selection(d.selection,d.pages.length);
  if(!ids.length) throw Error("请指定用于本章的资料页。");
  const sendImages=$("#sendImages").checked;
  const sources=ids.map(id=>({id,text:d.pages[id-1].text,images:sendImages?d.pages[id-1].images:[]}));
  await saveImport();
  if(s.draft!==d || s.view.page!=="library")return;
  return startTask("chapter",{title:d.title,heading:d.heading,instructions:d.instructions,sources,sendImages});
};
act.previewChapter=v=>{
  const c=s.draft.chapters[Number(v)];
  modal(c.title,`<p>${esc(c.summary)}</p>${c.topics.map(t=>`<h2>${esc(t.title)}</h2><p>${esc(t.summary)}</p>
   ${t.points.map(p=>`<details class="built"><summary>${esc(p.title)} · 资料 ${p.refs.join("、")}</summary>
     ${[p.explanation,p.formula,p.symbols,p.derivation,p.example,p.limits,p.question,p.answer].filter(Boolean).map(x=>`<p class="pre">${esc(x)}</p>`).join("")}
     ${p.terms.map(t=>`<p><b>${esc(t.title)}</b>　${esc(t.definition)}</p>`).join("")}
     ${p.refs.map(i=>`<details><summary>${esc(s.draft.pages[i-1].label)}</summary>
       <p class="pre">${esc(s.draft.pages[i-1].text)}</p></details>`).join("")}</details>`).join("")}`).join("")}
    <details><summary>编辑本章 JSON</summary><textarea rows="16" id="patchChapter">${esc(JSON.stringify(c,null,2))}</textarea>
    ${btn("patch","校验并保存",v,"outline")}</details><div class="row">${btn("close","完成核对","","primary","check")}</div>`,true);
};
act.patch=async v=>{
  const draft=structuredClone(s.draft);
  draft.chapters[Number(v)]=JSON.parse($("#patchChapter").value);
  await api("set-draft",{draft});
  s.draft=draft;popup.close();draw();
};
act.moveChapter=v=>{
  const n=Number(v), list=s.draft.chapters;
  [list[n-1],list[n]]=[list[n],list[n-1]];
  queue();draw();
};
act.dropChapter=v=>modal("移除草稿中的这一章？",`<p>${esc(s.draft.chapters[Number(v)].title)} 的原资料仍然保留。</p>
  ${btn("dropConfirmed","移除这一章",v,"danger outline")}`);
act.dropConfirmed=v=>{s.draft.chapters.splice(Number(v),1);queue();popup.close();draw()};
act.install=async()=>{
  await saveImport();
  const d=s.draft;
  const chapters=structuredClone(d.chapters), refs=new Set();
  const each=fn=>chapters.forEach(ch=>ch.topics.forEach(t=>t.points.forEach(fn)));
  each(p=>p.refs.forEach(k=>refs.add(k)));
  const ordered=[...refs].sort((a,b)=>a-b);
  each(p=>{p.refs=p.refs.map(k=>ordered.indexOf(k)+1)});
  const course={format:"hex-study/v1",title:guardText(d.title,"需要课程名。"),chapters,
    sources:ordered.map(k=>d.pages[k-1])};
  const result=await api("install",{course});
  await api("set-draft",{draft:null});
  s.draft=emptyDraft();
  await ui.open(result.cid);
  toast("课程已保存在本机。");
};
act.clearImport=()=>modal("清空当前建课草稿？",`<p>未加入课程的讲义和暂存摘录会一起清空。已安装的课程不受影响。</p>${btn("clearConfirmed","清空草稿","","outline danger")}`);
act.clearConfirmed=async()=>{
  await saveImport();await api("set-draft",{draft:null});s.draft=emptyDraft();popup.close();draw();
};
act.removeCourse=()=>modal("移除当前课程？",`<p>本机这门课的讲义、原页、答题记录和笔记将一起删除。课程包不包含答题记录。此操作无法撤销。</p>
  <label>输入课程名确认　${esc(s.course.title)}<input id="removeName" autocomplete="off"></label>
  ${btn("removeConfirmed","删除当前课程及记录","","outline danger")}`);
act.removeConfirmed=async()=>{
  if($("#removeName").value!==s.course.title) throw Error("课程名不匹配。");
  await ui.flush();
  await api("remove",{title:s.course.title});
  if(s.job?.cid===s.cid) {
    await api("task-seen",{job:s.job.job});
    s.job=null;
  }
  await ui.open("demo",null,"removed");
};
