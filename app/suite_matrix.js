// Mounted once per live Gradio document. Existing controls and handlers stay in place.
if (document.getElementById("mx-nav")) return;
const style=document.createElement("style");
style.textContent=sheet;
document.head.appendChild(style);
const $ = s => document.querySelector(s);
const list = document.querySelector('[role=tablist]');
if (!list) return;
const tabs = [...list.querySelectorAll('[role=tab]')];
list.parentElement.classList.add("mx-original-tabs");
const node = (tag,id) => {
  const el = document.createElement(tag);
  el.id=id;document.body.insertBefore(el,document.body.firstChild);return el;
};
const canvas=node("canvas","matrix-rain");
canvas.setAttribute("aria-hidden","true");
const main=node("main","mx-main"), top=node("header","mx-top"), nav=node("nav","mx-nav");
nav.setAttribute("aria-label","Workspaces");
const icons={
 home:"M3 10l9-7 9 7v10h-7v-6h-4v6H3z",chat:"M4 4h16v13H9l-5 4zM8 9h8M8 13h5",
 image:"M3 4h18v16H3zM3 17l6-6 5 5 3-3 4 4M14 8h2v2h-2z",
 film:"M3 5h18v14H3zM9 9l6 3-6 3z",eye:"M2 12Q12 -3 22 12Q12 27 2 12ZM9 12a3 3 0 1 0 6 0 3 3 0 1 0-6 0",
 apps:"M3 3h7v7H3zM14 3h7v7h-7zM3 14h7v7H3zM14 14h7v7h-7z",
 cpu:"M5 5h14v14H5zM9 9h6v6H9zM9 2v3m6-3v3M9 19v3m6-3v3M2 9h3m-3 6h3m14-6h3m-3 6h3",
 pulse:"M2 12h5l3-8 4 16 3-8h5",jobs:"M3 6l2 2 3-4M3 13l2 2 3-4M11 6h10m-10 7h10M3 20h18",
 history:"M3 5v6h6M3 10a9 9 0 1 1 2 8M12 7v6l4 2",
 help:"M3 12a9 9 0 1 0 18 0 9 9 0 1 0-18 0M9 9a3 3 0 1 1 4 3q-1 0-1 2m0 3h.1",
 settings:"M3 7h4m4 0h10M3 17h10m4 0h4M7 5h4v4H7zm6 10h4v4h-4z",
 arrow:"M5 12h14m-6-6 6 6-6 6", back:"M19 12H5m6-6-6 6 6 6",menu:"M3 5h18M3 12h18M3 19h18",
 close:"M5 5l14 14M5 19L19 5", box:"M3 5h7l2 3h9v12H3z",
 shield:"M12 2l8 3v6q0 7-8 11-8-4-8-11V5zM8 11l3 3 5-5"
};
const icon=key=>'<svg aria-hidden="true" viewBox="0 0 24 24"><path d="'+icons[key]+'"/></svg>';
const areas = {
 home:["Overview","home","Choose a workspace or check your local services."],
 chat:["Jarvis","chat","Chat with local models and delegate tasks to Astra.",1],
 image:["Image studio","image","Plan, generate and edit images.",2],
 film:["Video & audio","film","Prepare clips, create audio and transcribe recordings.",3],
 eye:["Analysis","eye","Examine images, documents and other inputs.",4],
 apps:["Programs","apps","Check and control connected applications.",6],
 cpu:["Models & routing","cpu","Choose a mode, unload models and check resources.",0],
 jobs:["Jobs","jobs","Plan workflows and manage recurring jobs.",5],
 history:["History","history","Search the local archive and open entries.",8],
 pulse:["Diagnostics","pulse","Check system health and request support.",7],
 help:["Help","help","Find features and keyboard shortcuts."],
 settings:["Settings","settings","Manage appearance, local preferences and updates."]
};
if(options.portable) {
 for(const k of ["image","film","eye","apps","jobs","cpu"])delete areas[k];
 areas.chat[3]=0;areas.chat[2]="Chat with the local CPU model.";
 areas.history[3]=1;areas.pulse[3]=2;
}
const prefs={general:"General",presentation:"Appearance",accessibility:"Accessibility",ai:"AI & models",interfaces:"Interfaces",privacy:"Privacy",update:"Update",about:"About"};
// Common pages and the original Suite panels share one navigation surface.
const nativeIndex=label=>tabs.findIndex(tab=>tab.textContent.trim()===label);
const embedded=options.portable ? {} : {ai:nativeIndex("Start"),interfaces:nativeIndex("Programs")};
const specific={};
function addPage(key,title,tab){
 const index=nativeIndex(tab);
 if(index<0)return;
 specific[key]=title;
 embedded[key]=index;
}
addPage("suite","Language & image catalog","Settings");
const labels={...prefs,...specific};
const entry=(id)=>'<button data-go="'+id+'">'+icon(areas[id][1])+areas[id][0]+'</button>';
const group=(title,ids)=>'<div class="mx-section">'+title+'</div>'+ids.filter(id=>areas[id]).map(entry).join("");
nav.innerHTML='<div class="mx-logo"><i>'+icon("pulse")+'</i>AI Suite<button aria-label="Close menu" id="mx-hide">'+icon("close")+'</button></div>'+entry("home")+
 group("Tools",["chat","image","film","eye","apps","cpu"])+group("Organization",["jobs","history"])+
 group("System",["pulse","help","settings"])+'<div class="mx-foot"><i></i> Local session</div>';
top.innerHTML='<button id="mx-toggle" aria-label="Menu" aria-controls="mx-nav" aria-expanded="false">'+icon("menu")+'</button><span id="mx-path"></span><button id="mx-back">'+icon("back")+'Back</button><button id="mx-exit">Exit</button>';
main.innerHTML='<div class="mx-kicker"><span>Local session</span> &nbsp; · &nbsp; V'+options.version+'</div><h1 tabindex="-1" id="mx-heading"></h1><p id="mx-description"></p><div id="mx-content"></div>';
const dialog=node("dialog","mx-dialog");
dialog.setAttribute("aria-labelledby","mx-confirm-title");
dialog.innerHTML='<h2 id="mx-confirm-title">Close the interface?</h2><p>Save your work and finish running jobs first. Model servers will keep running.</p><div><button id="mx-cancel" autofocus>Cancel</button> <button id="mx-confirm">Exit</button></div>';
const body=document.body;
const motion=matchMedia("(prefers-reduced-motion: reduce)"),contrast=matchMedia("(forced-colors: active)"),strong=matchMedia("(prefers-contrast: more)");
const prefKey="suite.desktop.v1."+(options.portable?"cpu":"full");
const viewDefaults={rain:true,motion:false,contrast:false,scale:100};
const pref={...viewDefaults,start:"home",language:"en"};
function stored(){
 const raw=localStorage.getItem(prefKey);
 const values=raw===null?{}:JSON.parse(raw);
 if(!values||typeof values!=="object"||Array.isArray(values))throw Error("Invalid preferences");
 return values;
}
try{
 const values=stored();
 for(const k of Object.keys(pref))if(Object.hasOwn(values,k))pref[k]=values[k];
}catch{}
if(![100,125,150,200].includes(pref.scale))pref.scale=100;
if(!Object.hasOwn(areas,pref.start))pref.start="home";
const content=$("#mx-content");
let timer,frame=0,cols=[],paused=0;
const ctx=canvas.getContext("2d"),glyphs="01AB23CD45EF67<>89*+";
function draw(){
 if(!ctx)return;
 const w=innerWidth,h=innerHeight,ratio=Math.min(devicePixelRatio||1,2);
 if(canvas.width!==Math.round(w*ratio)||canvas.height!==Math.round(h*ratio)){
   canvas.width=Math.round(w*ratio);canvas.height=Math.round(h*ratio);
 }
 ctx.setTransform(ratio,0,0,ratio,0,0);ctx.clearRect(0,0,w,h);
 ctx.font="bold 13px Consolas, monospace";ctx.textAlign="center";
 for(let i=0;i<Math.floor(w/22);i++){
   let c=cols[i]??={n:10+Math.floor(Math.random()*12),offset:Math.floor(Math.random()*45),v:0.42+Math.random()*.55};
   let d=Math.floor(frame*c.v)+c.offset, period=c.n+25;
   for(let r=0;r<Math.floor(h/18);r++){
     let age=((d-r)%period+period)%period;
     if(age>=c.n)continue;
     ctx.fillStyle=age?"#19e875":"#a3ffd0";ctx.globalAlpha=age?.54*(1-age/c.n):.83;
     let id=(i*2897+r*3989+Math.floor((d-r)/period)*2371)>>>0;
     ctx.fillText(glyphs[(id^(id>>>5))%glyphs.length],i*22+11,r*18+14);
   }
 }
}
function apply(){
 clearInterval(timer);
 body.classList.toggle("mx-large",pref.scale>=150);
 body.classList.toggle("mx-contrast",!!pref.contrast||strong.matches||contrast.matches);
 body.classList.toggle("mx-reduced",!!pref.motion||motion.matches);
 body.style.setProperty("--mx-scale",pref.scale/100);
 canvas.hidden=!pref.rain||document.hidden||body.classList.contains("mx-contrast");
 if(canvas.hidden)return;
 draw();
 if(!pref.motion&&!motion.matches)timer=setInterval(()=>{
   if(performance.now()<paused)return;
   const t=performance.now();frame++;draw();if(performance.now()-t>36)paused=t+2500;
 },100);
}
for(const q of [motion,strong,contrast])q.addEventListener("change",apply);
document.addEventListener("visibilitychange",apply);
addEventListener("resize",()=>{if(!canvas.hidden)draw()});
// Only translate known UI copy. Never rewrite form values, messages, code or model responses.
const supported=["en","de","tr","ar"];
let locale="en";
const t=source=>Object.hasOwn(options.messages,source) ? options.messages[source][locale]??source : source;
const originals=new WeakMap();
const safeCopy="button, label, .label, .label-wrap, .info, .info-text, .mx-field span, .mx-field [role=option], .mx-copy, #mx-updates, .upload-text";
const forbidden="pre,code,textarea,[contenteditable=true],.chatbot,.message,.mx-original-tabs";
function translateText(node, native){
 const parent=node.parentElement;
 if(!parent||!node.data.trim())return;
 if(native&&(!parent.closest(safeCopy)||parent.closest(forbidden)))return;
 let record=originals.get(node);
 if(!record||record.rendered!==node.data)record={source:node.data};
 const key=record.source.trim();
 const value=t(key);
 if(value===key&&!originals.has(node))return;
 record.rendered=record.source.replace(key,()=>value);
 originals.set(node,record);
 if(node.data!==record.rendered)node.data=record.rendered;
}
function translate(root,native=false){
 if(root.nodeType===3){translateText(root,native);return}
 if(root.nodeType!==1)return;
 const walker=document.createTreeWalker(root,NodeFilter.SHOW_TEXT);
 while(walker.nextNode())translateText(walker.currentNode,native);
 for(const el of [root,...root.querySelectorAll("[aria-label],[placeholder],[title]")]){
  for(const name of ["aria-label","placeholder","title"]){
   const attr=el.getAttributeNode(name);
   if(!attr)continue;
   let record=originals.get(attr);
   if(!record||record.rendered!==attr.value)record={source:attr.value};
   record.rendered=t(record.source);
   originals.set(attr,record);
   if(attr.value!==record.rendered)attr.value=record.rendered;
  }
 }
}
function setLanguage(requested){
 const code=supported.includes(requested)?requested:"en";
 locale=code;
 document.documentElement.lang=code;
 document.documentElement.dir=code==="ar"?"rtl":"ltr";
 const app=$("gradio-app");
 app.lang=code;
 app.dir=document.documentElement.dir;
 for(const section of [main,nav,top,dialog])translate(section);
 translate(app,true);
 if(page)updateTitle();
 const notice=$("#mx-fallback");
 if(notice)notice.hidden=requested!=="fa";
}
// Gradio mounts tabs lazily. Watch only changes, never traverse the full page on every response.
const observer=new MutationObserver(records=>{
 for(const r of records){
  if(r.target.parentElement?.closest(".chatbot,pre,code,textarea,[contenteditable=true]"))continue;
  if(r.type==="characterData")translateText(r.target,true);
  else for(const node of r.addedNodes)translate(node,true);
 }
});
observer.observe($("gradio-app"),{subtree:true,childList:true,characterData:true});
document.addEventListener("suite-language",event=>{
 options.language=event.detail;
 setLanguage(options.language);
});
function updateTitle(){
 const [id,section]=page.split("/");
 const name=t(areas[id][0]);
 $("#mx-path").textContent=[t("Workspace"),name,...(section?[t(labels[section])]:[])].join("  /  ");
 document.title="AI Suite · "+name;
}

const card=id=>'<button class="mx-card" data-go="'+id+'"><span>'+icon(areas[id][1])+icon("arrow")+'</span><b>'+areas[id][0]+'</b><small>'+areas[id][2]+'</small></button>';
const panel=(title,text)=>'<section class="mx-panel"><h2>'+title+'</h2>'+text+'</section>';
const jump=(id,label)=>'<button class="mx-action" data-go="'+id+'">'+label+icon("arrow")+'</button>';
const toggle=(key,label,desc)=>'<label class="mx-setting"><span><b>'+label+'</b><small>'+desc+'</small></span><input type="checkbox" role="switch" data-pref="'+key+'" '+(pref[key]?'checked':'')+'></label>';
const select=(key,label,items)=>'<label class="mx-setting"><b>'+label+'</b><select data-pref="'+key+'">'+items.map(([k,v])=>'<option value="'+k+'" '+(k==pref[key]?'selected':'')+'>'+v+'</option>').join("")+'</select></label>';
function settings(s){
 const row=pages=>Object.keys(pages).map(k=>'<button data-go="settings/'+k+'" '+(k===s?'aria-current="page"':'')+'>'+pages[k]+'</button>').join("");
 const buttons=row(prefs)+(Object.keys(specific).length?
   '<div class="mx-specific"><span>AI Suite</span>'+row(specific)+'</div>':"");
 let text={
  general:(options.portable?select("language","Interface language",[["en","English"],["de","Deutsch"],["tr","Türkçe"],["ar","العربية"]]):jump("settings/suite","Interface language"))+select("start","Start page",Object.entries(areas).map(([k,v])=>[k,v[0]]))+'<p>Applies the next time you open this profile.</p>',
  presentation:toggle("rain","Matrix effect","Green characters move vertically across the background.")+'<p>Appearance is saved in this browser on this device.</p>',
  accessibility:toggle("motion","Reduce motion","Pause the falling characters.")+toggle("contrast","High contrast","Opaque panels without falling characters.")+select("scale","Text size",[100,125,150,200].map(x=>[x,x+" %"]))+'<p>System settings for contrast and reduced motion take precedence.</p>',
  ai:options.portable?'<p>The CPU profile uses the local chat model.</p>'+jump("pulse","System status"):
     '<p>Manage the mode, active models and resources here.</p>',
  interfaces:'<p>The interface runs locally. API and MCP have separate access rules. Programs only start on request.</p>'+(options.portable?jump("pulse","System status"):""),
  privacy:'<p>Appearance and start page are stored in this browser. Resetting the Matrix effect, motion, contrast and text size preserves your start page and Suite settings.</p><button id="mx-reset">Reset view</button><div id="mx-choice" hidden><p>Reset these four display options?</p><button id="mx-keep">Cancel</button> <button id="mx-restore">Reset</button></div>',
  about:'<p>AI Suite · '+options.version+' · '+'<span>'+(options.portable?'CPU profile':'Local WebUI')+'</span>'+'</p><p>Private edition. The updater has its own version number.</p>'
 };
 return '<nav aria-label="Settings sections" class="mx-prefs">'+buttons+'</nav>'+(s==="suite"?'<p id="mx-fallback" hidden>Persian is saved as a preference. Missing translations use English.</p>':"")+(s==="update"||s==="suite"?"":panel(labels[s],text[s]))+'<div role="status" id="mx-saved"></div>';
}
const historyStack=[];
let page="", internal=false;
function drawer(on){
 body.classList.toggle("mx-open",on);
 $("#mx-toggle").setAttribute("aria-expanded",String(on));
 if(on)$("#mx-hide").focus();
}
function change(route,remember=true,focus=true){
 if(route==="settings")route="settings/general";
 const [id,s]=route.split("/"),item=areas[id];
 if(!item)return;
 if(remember && page && page!==route)historyStack.push([page,scrollY]);
 page=route;
 drawer(false);
 nav.querySelectorAll("[data-go]").forEach(el=>el.dataset.go===id?el.setAttribute("aria-current","page"):el.removeAttribute("aria-current"));
 $("#mx-heading").textContent=id==="home"?"AI Suite":item[0];
 $("#mx-description").textContent=id==="home"&&options.portable?"Local CPU profile for chat, archives and system status.":item[2];

 $("#mx-back").disabled=!historyStack.length;
 updateTitle();
 const idx=id==="settings"&&embedded[s]>=0?embedded[s]:item[3];
 const isUpdate=s==="update";
 body.dataset.mxView=isUpdate?"updates":idx!==undefined?"tool":"page";
 if(idx!==undefined&&tabs[idx]?.getAttribute("aria-selected")!=="true"){
   internal=true;tabs[idx].click();internal=false;
 }
 const ids=Object.keys(areas).filter(k=>!["home","help","settings"].includes(k));
 if(id==="home"){
   const quick=options.portable?["chat","history","pulse"]:["chat","image","film","eye","apps","cpu","jobs","history","pulse"];
   const parts=options.portable?[["Profile","CPU"],["Runtime","Local"],["Version",options.version]]:[["Assistant","Jarvis & Astra"],["Model runtime","OMP / LU"],["Connection","Local"]];
   content.innerHTML='<div class="mx-band">'+parts.map(([a,b])=>'<div><small>'+a+'</small><strong>'+b+'</strong></div>').join("")+'</div><h2>Workspaces</h2><div class="mx-grid">'+quick.map(card).join("")+'</div>';
 }else if(id==="settings")content.innerHTML=settings(s);
 else if(id==="help")content.innerHTML=panel("Feature directory",'<label>Find a feature<input type="search" id="mx-filter" placeholder="e.g. models"></label><div id="mx-matches">'+[...ids,"settings"].map(k=>jump(k,areas[k][0])).join("")+'</div><p role="status" id="mx-count"></p>')+panel("Keyboard","<p>Alt + S · <span>Overview</span> &nbsp; Alt + C · Jarvis &nbsp; "+(options.portable?"":"Alt + P · <span>Programs</span>")+"<br>Escape closes the menu or dialog.</p>");
 else content.replaceChildren();
 translate(main);
 if($("#mx-fallback"))$("#mx-fallback").hidden=options.language!=="fa";
 if(focus)$("#mx-heading").focus({preventScroll:true});
 window.scrollTo(0,0);
}
function back(){
 if(dialog.open){dialog.close();return}
 if(body.classList.contains("mx-open")){drawer(false);$("#mx-toggle").focus();return}
 const last=historyStack.pop();
 if(last){change(last[0],false);window.scrollTo(0,last[1])}
}
for(const part of [nav,main]){
 part.addEventListener("click",ev=>{
  const button=ev.target.closest("[data-go]");
  if(button)change(button.dataset.go);
 });
}
$("#mx-toggle").onclick=()=>drawer(true);
$("#mx-hide").onclick=()=>{drawer(false);$("#mx-toggle").focus()};
$("#mx-back").onclick=back;
$("#mx-exit").onclick=()=>dialog.showModal();
$("#mx-cancel").onclick=()=>dialog.close();
$("#mx-confirm").onclick=()=>{
 if(options.desktop)$("#mx-close-session")?.click();
 dialog.close();
 window.close();
 if(!window.closed){
  $("#mx-confirm-title").textContent="Close tab";
  dialog.querySelector("p").textContent=options.desktop?"Shutdown requested. Close this tab.":"Close this browser tab. The separate local server will keep running.";
  $("#mx-confirm").hidden=true;$("#mx-cancel").textContent="Got it";translate(dialog);dialog.showModal();
 }
};
function save(changes){
 Object.assign(pref,changes);
 apply();
 try{localStorage.setItem(prefKey,JSON.stringify({...stored(),...changes}));$("#mx-saved").textContent=t("Saved locally.")}
 catch{$("#mx-saved").textContent=t("Browser storage unavailable. Applies to this session only.")}
}
main.addEventListener("change",e=>{
 const k=e.target.dataset.pref;
 if(!k)return;
 if(k==="language"&&options.portable)setLanguage(e.target.value);
 save({[k]:e.target.type==="checkbox"?e.target.checked:k==="scale"?Number(e.target.value):e.target.value});
});
main.addEventListener("click",e=>{
 const id=e.target.id;
 if(!["mx-reset","mx-keep","mx-restore"].includes(id))return;
 const ask=id==="mx-reset";
 $("#mx-choice").hidden=!ask;
 $("#mx-reset").hidden=ask;
 if(id==="mx-restore")save(viewDefaults);
 $(ask?"#mx-keep":"#mx-reset").focus();
});
let filterTimer;
main.addEventListener("input",e=>{
 if(e.target.id!=="mx-filter")return;
 clearTimeout(filterTimer);
 const input=e.target;
 const update=()=>{
 if(!input.isConnected || input!==$("#mx-filter"))return;
 const q=e.target.value.toLocaleLowerCase(locale);
 let count=0;
 for(const b of document.querySelectorAll("#mx-matches button")){
   b.hidden=!areas[b.dataset.go].slice(0,3).map(t).join(" ").toLocaleLowerCase(locale).includes(q);
   if(!b.hidden)count++;
 }
 $("#mx-count").textContent=count+" "+t("matches");
 };
 if(!input.value)update();else filterTimer=setTimeout(update,100);
});
document.addEventListener("keydown",e=>{
 if(dialog.open)return;
 if(e.key==="Escape"&&body.classList.contains("mx-open")){back();return}
 if(!e.altKey||e.ctrlKey||e.shiftKey||e.repeat||e.target.closest("textarea,input,select,[contenteditable=true]"))return;
 const id={s:"home",c:"chat",p:"apps",ArrowLeft:"back"}[e.key]||{s:"home",c:"chat",p:"apps"}[e.key.toLowerCase()];
 if(id&&(id==="back"||areas[id])){e.preventDefault();e.stopImmediatePropagation();id==="back"?back():change(id)}
},true);
list.addEventListener("click",ev=>{
 if(internal)return;
 const idx=tabs.indexOf(ev.target.closest("[role=tab]"));
 if(idx<0)return;
 const key=Object.keys(areas).find(k=>areas[k][3]===idx);
 const extra=Object.keys(specific).find(k=>embedded[k]===idx);
 if(key||extra)queueMicrotask(()=>change(key||"settings/"+extra));
});
$("#mx-result")?.setAttribute("role","status");
body.classList.add("matrix-dark");
setLanguage(options.portable?pref.language:options.language);
apply();
change(pref.start,false,false);
