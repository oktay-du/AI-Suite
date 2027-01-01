"""Local sequence viewer. No recomputation, model calls, or generated video files."""

import json
from pathlib import Path
from urllib.parse import quote

import gradio as gr
from suite_image_finish import LABELS

BODY = """
<section class="seq" hidden>
  <div class="seq-controls">
    <button type="button" data-go="first">Original</button>
    <div class="seq-meta"><strong></strong><span></span></div>
    <button type="button" data-go="last">Finished</button>
  </div>
  <div class="seq-screen"><img alt=""><img alt=""></div>
  <div class="seq-nav">
    <button type="button" aria-label="Previous step" data-go="prev">‹</button>
    <input aria-label="Step" type="range" min="0" value="0" step="1">
    <button type="button" aria-label="Next step" data-go="next">›</button>
    <a target="_blank" rel="noopener">PNG ↗</a>
  </div>
  <div class="seq-list"></div>
</section>
"""
CSS = """
.seq{background:#10151e;color:#f6f8ff;border:1px solid #343d4b;border-radius:14px;padding:12px;min-width:0;font:14px/1.4 system-ui,sans-serif}
.seq[hidden]{display:none}
.seq-controls,.seq-nav{display:flex;align-items:center;justify-content:space-between;gap:8px}
.seq button,.seq a{background:#222c3c;color:#ecf2ff;border:1px solid #394961;border-radius:9px;padding:8px 14px;font:inherit;font-weight:600;cursor:pointer;white-space:nowrap;text-decoration:none}
.seq button:hover,.seq a:hover{background:#364866}
.seq button[aria-pressed=true]{background:#9cd9fa;color:#0c1c30;border-color:#9cd9fa}
.seq button:focus-visible,.seq a:focus-visible{outline:2px solid #ffce80}
.seq-meta{text-align:center;min-width:0;overflow-wrap:anywhere}
.seq-meta strong,.seq-meta span{display:block;color:inherit}
.seq-meta span{font-size:12px;color:#b4c6de;font-variant-numeric:tabular-nums}
.seq-screen{position:relative;background:#080b10;overflow:hidden;border-radius:9px;margin:12px 0;max-height:66vh;width:100%;aspect-ratio:16/9}
.seq-screen img{position:absolute;inset:0;width:100%;height:100%;object-fit:contain;opacity:0;display:block}
.seq-nav input{min-width:0;flex:1;accent-color:#9cd9fa;cursor:pointer}
.seq-list{margin-top:10px;display:flex;gap:6px;overflow:auto;padding:2px 0 7px;scrollbar-width:thin}
.seq-list button{font-size:12px;font-weight:500;padding:6px 10px}
@media(max-width:520px){.seq{padding:7px}.seq button,.seq a{padding:7px 9px}.seq-meta{font-size:12px}.seq-controls{flex-wrap:wrap}.seq-meta{order:-1;width:100%}}
"""
JS = r"""
function mount(el,frames) {
 const box=el.querySelector('.seq');
 if(!box) return;
 if(box.stopSequence) box.stopSequence();
 box.hidden=!frames.length;
 if(!frames.length) return;
 const q=s=>box.querySelector(s), range=q('input'), list=q('.seq-list');
 const first=q('[data-go="first"]'), last=q('[data-go="last"]');
 const end=frames.length-1;
 let at=0, token=0, active=null;
 const screen=q('.seq-screen');
 let [back,front]=screen.querySelectorAll('img');
 screen.style.aspectRatio=frames[0].w+' / '+frames[0].h;
 range.max=end;
 list.replaceChildren();
 function stop(){
   token++;
   if(active){active.cancel();active=null}
   front.style.opacity='0';
 }
 box.stopSequence=stop;
 function label(i) {
   at=i;
   const f=frames[i];
   q('strong').textContent=f.title;
   q('.seq-meta span').textContent=(i+1)+' / '+frames.length+'   ·   '+f.w+' × '+f.h;
   range.value=i;
   q('a').href=f.url;
   first.setAttribute('aria-pressed',String(i===0));
   last.setAttribute('aria-pressed',String(i===end));
   for(const [j,b] of Array.from(list.children).entries()) b.setAttribute('aria-pressed',String(i===j));
   const b=list.children[i];
   list.scrollLeft=b.offsetLeft-list.children[0].offsetLeft-(list.clientWidth-b.offsetWidth)/2;
 }
 function jump(i) {
   stop();
   back.src=frames[i].url;
   back.alt=frames[i].title;
   back.style.opacity='1';
   back.style.zIndex='1';
   front.style.zIndex='2';
   label(i);
 }
 async function play(goal) {
   stop();
   if(!end) return;
   if(matchMedia('(prefers-reduced-motion: reduce)').matches){jump(goal);return}
   if(goal===at) jump(goal===end?0:end);
   const step=goal>at?1:-1, ms=3000/Math.abs(goal-at), key=token;
   while(at!==goal && key===token && box.isConnected){
     const i=at+step;
     front.src=frames[i].url;
     front.alt=frames[i].title;
     try{await front.decode()}catch{
       if(key===token) q('.seq-meta span').textContent='Image could not be loaded · '+(i+1);
       return;
     }
     if(key!==token || !box.isConnected)return;
     active=front.animate([{opacity:0},{opacity:1}],{duration:ms,easing:'ease-in-out',fill:'forwards'});
     try{await active.finished}catch{return}
     if(key!==token)return;
     front.style.opacity='1';back.style.opacity='0';
     active.cancel();active=null;
     [back,front]=[front,back];
     back.style.zIndex='1';front.style.zIndex='2';
     label(i);
   }
 }
 frames.forEach((f,i)=>{
   const b=document.createElement('button');
   b.type='button'; b.textContent=String(i+1).padStart(2,'0')+'  '+f.title;
   b.onclick=()=>jump(i);list.append(b);
 });
 range.oninput=()=>jump(Number(range.value));
 first.onclick=()=>play(0);last.onclick=()=>play(end);
 q('[data-go="prev"]').onclick=()=>jump(Math.max(0,at-1));
 q('[data-go="next"]').onclick=()=>jump(Math.min(end,at+1));
 jump(0);
}
"""


def component():
    return gr.HTML(
        value="",
        html_template=BODY,
        css_template=CSS,
        js_on_load=JS
        + """
const refresh=()=>mount(element,JSON.parse(decodeURIComponent(props.value||'[]')));
watch('value',refresh);
refresh();
""",
        elem_id="finish-sequence",
        apply_default_css=False,
    )


def frames(data, local=False):
    rows = []
    if not data:
        return rows
    for row in data["stages"]:
        if row.get("status") != "done" or not row.get("image"):
            continue
        file = Path(row["image"])
        url = (
            quote(file.name)
            if local
            else "/gradio_api/file=" + quote(file.as_posix(), safe="/:")
        )
        w, h = row["output_size"]
        n = row["name"]
        title = LABELS.get(n, row.get("base", "Input"))
        if n.startswith("downsample_"):
            title = "Lanczos ↓ " + n[-1]
        if n == "repixel_fine_detail_1x":
            title = "RePixel 1× · Fine Detail"
        rows.append(dict(title=title, w=w, h=h, url=url))
    return rows


def payload(data):
    return quote(json.dumps(frames(data)), safe="") if data else ""


def export(folder):
    import html

    folder = Path(folder)
    log = json.loads((folder / "results.json").read_text("utf-8-sig"))
    stages = log["stages"]
    for s in stages:
        s["image"] = s.get("file")
        s["base"] = "Original"
    items = frames(log, True)
    thumbs = "".join(
        '<a href="'
        + r["url"]
        + '"><img loading="lazy" src="'
        + r["url"]
        + '" alt=""><b>'
        + f"{i:02} · "
        + html.escape(r["title"])
        + "</b><span>"
        + str(r["w"])
        + " × "
        + str(r["h"])
        + "</span></a>"
        for i, r in enumerate(items, 1)
    )
    page = (
        """<!doctype html><html lang="en"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>AI Suite · Image sequence</title>
<style>
*{box-sizing:border-box}
body{margin:0;background:#090d14;color:#eef4ff;font:15px/1.5 system-ui,sans-serif}
main{width:min(1080px,96%);margin:28px auto}h1{font-size:clamp(21px,4vw,32px);margin:0}
p{color:#b6c1d2;margin:5px 0 18px}
.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(270px,100%),1fr));gap:12px;margin-top:20px}
.grid a{background:#161e2b;color:#e0edff;text-decoration:none;overflow:hidden;border-radius:10px;border:1px solid #263348}
.grid a:hover{border-color:#9cd9fa}.grid img{display:block;width:100%;aspect-ratio:16/9;object-fit:contain}
.grid b,.grid span{display:block;margin:8px 12px;font-size:14px}.grid span{color:#afc1d8;font-size:12px}
"""
        + CSS
        + """</style><main><h1>Image sequence · Filter preview</h1>
<p>Use Finished to play forward and Original to go back. Drag the slider to pause at any stage. Select a thumbnail to open the PNG.</p>
"""
        + BODY
        + '<div class="grid">'
        + thumbs
        + "</div></main><script>"
        + JS
        + "mount(document,"
        + json.dumps(items).replace("<", r"\u003c")
        + ");</script></html>"
    )
    (folder / "Sequence.html").write_text(page, encoding="utf8")
