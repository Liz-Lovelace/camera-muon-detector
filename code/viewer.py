#!/usr/bin/env python3
"""Build a self-contained interactive viewer for a batch's composite.

Open the resulting viewer.html in a browser. You can pan/zoom the hyper-
exposure (max-projection) stack; clicking near a feature looks up which
capture frame it came from (we logged every hit's source frame in the
catalog -- no binary search needed), shows its coordinates (copyable for
further analysis), and renders a zoomed crop of that *actual source frame*.

Usage: python3 viewer.py BATCH_DIR   (needs hits.json + stack_max_boost.jpg)
"""
import sys, os, json
from PIL import Image

def build(batch_dir):
    cat = json.load(open(os.path.join(batch_dir, "hits.json")))
    hits = []
    for f in sorted(cat):
        for h in cat[f]["hits"]:
            hits.append(dict(x=h["cx"], y=h["cy"], f=f, peak=h["peak"],
                             npix=h["npix"], aniso=h.get("aniso", 1.0),
                             length=h.get("length", 0), edge=h.get("edge", 0)))
    comp = "stack_max_boost.jpg"
    if not os.path.exists(os.path.join(batch_dir, comp)):
        comp = "stack_max.jpg"
    W, H = Image.open(os.path.join(batch_dir, comp)).size
    data = json.dumps(dict(composite=comp, W=W, H=H, hits=hits))
    html = TEMPLATE.replace("/*DATA*/", data)
    out = os.path.join(batch_dir, "viewer.html")
    open(out, "w").write(html)
    print(f"{len(hits)} hits indexed. Open in a browser:")
    print("  " + os.path.abspath(out))

TEMPLATE = r"""<!doctype html><html><head><meta charset="utf-8">
<title>Muon composite viewer</title>
<style>
 html,body{margin:0;height:100%;background:#000;color:#ddd;font:14px system-ui,sans-serif;overflow:hidden}
 #wrap{display:flex;height:100%}
 #view{flex:1;position:relative}
 canvas{display:block;cursor:crosshair}
 #side{width:300px;background:#15151a;padding:14px;box-sizing:border-box;overflow:auto;border-left:1px solid #333}
 #side h2{font-size:15px;margin:0 0 8px;color:#fff}
 #cropc{width:272px;height:272px;background:#000;border:1px solid #333;image-rendering:pixelated}
 .kv{margin:6px 0} .kv b{color:#8fd0ff}
 input#copytxt{width:100%;box-sizing:border-box;background:#000;color:#9f9;border:1px solid #444;padding:6px;font-family:monospace}
 button{background:#2a4;border:0;color:#fff;padding:7px 10px;border-radius:5px;cursor:pointer;margin-top:6px}
 #hud{position:absolute;top:8px;left:8px;background:#000a;padding:6px 10px;border-radius:6px;font-size:12px}
 label{font-size:12px;color:#aaa}
 .hint{color:#888;font-size:12px;line-height:1.5}
 .streak{color:#ff9} .nearlist div{padding:2px 0;cursor:pointer;border-bottom:1px solid #222;font-size:12px}
 .nearlist div:hover{color:#8fd0ff}
</style></head><body>
<div id=wrap>
 <div id=view>
  <canvas id=cv></canvas>
  <div id=hud>scroll=zoom · drag=pan · click=identify ·
    <label><input type=checkbox id=mk> markers</label> ·
    <label><input type=checkbox id=stk> streaks only</label></div>
 </div>
 <div id=side>
  <h2>Source frame</h2>
  <canvas id=cropc width=272 height=272></canvas>
  <div id=info class=hint>Click a bright feature in the composite to identify
   which capture it came from.</div>
  <div class=kv><input id=copytxt readonly placeholder="filename x y"></div>
  <button id=copybtn>Copy "name x y"</button>
  <h2 style="margin-top:16px">Others near click</h2>
  <div id=near class=nearlist></div>
 </div>
</div>
<script>
const DATA = /*DATA*/;
const cv=document.getElementById('cv'), ctx=cv.getContext('2d');
const cropc=document.getElementById('cropc'), cctx=cropc.getContext('2d');
const img=new Image(); img.src=DATA.composite;
const frameImg=new Image(); let frameReady=false, curHit=null;
let scale=1, ox=0, oy=0;   // image->screen: sx = x*scale+ox
function resize(){ cv.width=cv.parentElement.clientWidth; cv.height=cv.parentElement.clientHeight; draw(); }
window.addEventListener('resize',resize);
function fit(){ scale=Math.min(cv.width/DATA.W, cv.height/DATA.H); ox=(cv.width-DATA.W*scale)/2; oy=(cv.height-DATA.H*scale)/2; }
img.onload=()=>{ resize(); fit(); draw(); };
function draw(){
  ctx.setTransform(1,0,0,1,0,0); ctx.fillStyle='#000'; ctx.fillRect(0,0,cv.width,cv.height);
  ctx.setTransform(scale,0,0,scale,ox,oy);
  ctx.imageSmoothingEnabled=false; ctx.drawImage(img,0,0);
  if(document.getElementById('mk').checked){
    const so=document.getElementById('stk').checked;
    ctx.lineWidth=1.5/scale;
    for(const h of DATA.hits){
      const isS = h.aniso>=2 && h.npix>=4 && h.edge>=12;
      if(so && !isS) continue;
      ctx.strokeStyle = isS ? '#ff5' : '#5af';
      ctx.beginPath(); ctx.arc(h.x,h.y,7/scale,0,7); ctx.stroke();
    }
  }
  if(curHit){ ctx.strokeStyle='#f33'; ctx.lineWidth=2/scale;
    ctx.beginPath(); ctx.arc(curHit.x,curHit.y,12/scale,0,7); ctx.stroke(); }
}
// pan/zoom
let drag=false, moved=false, lx=0, ly=0;
cv.addEventListener('mousedown',e=>{drag=true;moved=false;lx=e.clientX;ly=e.clientY;});
window.addEventListener('mouseup',()=>{drag=false;});
window.addEventListener('mousemove',e=>{ if(!drag)return; const dx=e.clientX-lx, dy=e.clientY-ly;
  if(Math.abs(dx)+Math.abs(dy)>3)moved=true; ox+=dx; oy+=dy; lx=e.clientX; ly=e.clientY; draw(); });
cv.addEventListener('wheel',e=>{ e.preventDefault();
  const r=cv.getBoundingClientRect(), mx=e.clientX-r.left, my=e.clientY-r.top;
  const ix=(mx-ox)/scale, iy=(my-oy)/scale, f=e.deltaY<0?1.2:1/1.2;
  scale*=f; ox=mx-ix*scale; oy=my-iy*scale; draw(); },{passive:false});
// click -> identify
cv.addEventListener('click',e=>{ if(moved)return;
  const r=cv.getBoundingClientRect(); const ix=(e.clientX-r.left-ox)/scale, iy=(e.clientY-r.top-oy)/scale;
  const near=DATA.hits.map(h=>({h,d:Math.hypot(h.x-ix,h.y-iy)})).sort((a,b)=>a.d-b.d).slice(0,8);
  if(!near.length||near[0].d> (40/scale+25)) { return; }
  select(near[0].h);
  const nd=document.getElementById('near'); nd.innerHTML='';
  near.slice(1).forEach(o=>{ const d=document.createElement('div');
    const s=o.h.aniso>=2&&o.h.npix>=4&&o.h.edge>=12;
    d.innerHTML=(s?'<span class=streak>▮</span> ':'· ')+`(${o.h.x|0},${o.h.y|0}) `+o.h.f.replace('muon_','').replace('.jpg','')+` Δ${o.d.toFixed(0)}px`;
    d.onclick=()=>select(o.h); nd.appendChild(d); });
});
function select(h){ curHit=h; draw();
  const isS=h.aniso>=2&&h.npix>=4&&h.edge>=12;
  document.getElementById('info').innerHTML=
    `<div class=kv><b>frame:</b> ${h.f}</div>`+
    `<div class=kv><b>x,y:</b> ${h.x.toFixed(1)}, ${h.y.toFixed(1)}</div>`+
    `<div class=kv><b>peak:</b> ${h.peak} &nbsp; <b>npix:</b> ${h.npix}</div>`+
    `<div class=kv><b>aniso:</b> ${h.aniso} &nbsp; <b>len:</b> ~${h.length}px &nbsp; <b>edge:</b> ${h.edge}</div>`+
    `<div class=kv>${isS?'<span class=streak>★ streak-like</span>':'compact / dot'}</div>`;
  document.getElementById('copytxt').value = `${h.f} ${h.x.toFixed(1)} ${h.y.toFixed(1)}`;
  frameReady=false; frameImg.src=h.f;
}
frameImg.onload=()=>{ frameReady=true; drawCrop(); };
function drawCrop(){ if(!frameReady||!curHit)return; const R=40, S=cropc.width/(2*R);
  cctx.fillStyle='#000'; cctx.fillRect(0,0,cropc.width,cropc.height);
  cctx.imageSmoothingEnabled=false;
  cctx.drawImage(frameImg, curHit.x-R, curHit.y-R, 2*R, 2*R, 0,0, cropc.width, cropc.height);
  cctx.strokeStyle='#f33'; cctx.lineWidth=1;
  cctx.beginPath(); cctx.arc(cropc.width/2,cropc.height/2,10,0,7); cctx.stroke();
}
document.getElementById('mk').onchange=draw;
document.getElementById('stk').onchange=draw;
document.getElementById('copybtn').onclick=()=>{ const t=document.getElementById('copytxt');
  t.select(); try{navigator.clipboard.writeText(t.value);}catch(e){document.execCommand('copy');}
  const b=document.getElementById('copybtn'); b.textContent='Copied!'; setTimeout(()=>b.textContent='Copy "name x y"',900); };
</script></body></html>"""

if __name__ == "__main__":
    build(sys.argv[1] if len(sys.argv) > 1 else "captures")
