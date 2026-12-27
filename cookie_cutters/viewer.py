"""Interactive 3D fit animation (self-contained HTML, three.js) built from the exact STL meshes."""
from __future__ import annotations

import base64
import html
import json
from pathlib import Path

import numpy as np
import trimesh

from .fit import COLLISION_MM3, FitResult

ASSET = Path(__file__).parent / "assets" / "three.min.js"


def _pack(mesh: trimesh.Trimesh) -> dict:
    v = np.asarray(mesh.vertices, dtype=np.float32)
    f = np.asarray(mesh.faces, dtype=np.uint32)
    return {"v": base64.b64encode(v.tobytes()).decode(), "f": base64.b64encode(f.tobytes()).decode()}


def write_fit_html(out: Path, name: str, res: FitResult, cutter: trimesh.Trimesh, stamp: trimesh.Trimesh) -> None:
    """out: html path. three.min.js is copied next to it as assets/three.min.js (shared by all pages)."""
    assets = out.parent.parent / "assets"
    assets.mkdir(exist_ok=True)
    (assets / "three.min.js").write_bytes(ASSET.read_bytes())
    data = {
        "cutter": _pack(cutter), "stamp": _pack(stamp),
        "steps": [{"h": s.h, "gap": s.gap, "hit": s.overlap > COLLISION_MM3} for s in res.steps],
        "dough": res.dough, "bounds": [float(x) for x in cutter.bounds.ravel()],
        "summary": res.summary, "ok": res.ok,
    }
    out.write_text(PAGE.replace("__NAME__", html.escape(name)).replace("__DATA__", json.dumps(data)), encoding="utf-8")


PAGE = r"""<!doctype html><meta charset="utf-8"><title>Fit test - __NAME__</title>
<style>
 html,body{margin:0;height:100%;background:#15171c;color:#e8e8e8;font-family:-apple-system,Helvetica,sans-serif;overflow:hidden}
 canvas{display:block}
 #hud{position:fixed;left:14px;top:12px;font-size:14px;line-height:1.5;pointer-events:none}
 #verdict{font-size:20px;font-weight:600;padding:4px 10px;border-radius:6px;display:inline-block}
 .ok{background:#1e6b3a}.bad{background:#a52a2a}
 #bar{position:fixed;left:0;right:0;bottom:0;padding:12px 16px;background:#0e1014cc;display:flex;gap:14px;align-items:center;flex-wrap:wrap}
 #bar input[type=range]{flex:1;min-width:240px} button{background:#2d3340;color:#fff;border:1px solid #4a5163;border-radius:6px;padding:6px 12px;cursor:pointer}
 label{font-size:13px;user-select:none}
</style>
<div id="hud"><div id="verdict"></div><div id="read"></div>
<div style="opacity:.7;font-size:12px">drag = rotate, wheel = zoom, shift+drag = pan. Red stamp = collision.</div></div>
<div id="bar"><button id="play">Replay</button><input id="sl" type="range" min="0" value="0" step="1">
<label><input type="checkbox" id="cut" checked> cross-section</label>
<label><input type="checkbox" id="doughc" checked> dough</label><span id="hs"></span></div>
<script src="../assets/three.min.js"></script>
<script>
const D = __DATA__;
const b64 = (s, T) => { const bin = atob(s), u = new Uint8Array(bin.length); for (let i=0;i<bin.length;i++) u[i]=bin.charCodeAt(i); return new T(u.buffer); };
const geo = m => { const g = new THREE.BufferGeometry(); g.setAttribute('position', new THREE.BufferAttribute(b64(m.v, Float32Array),3));
  g.setIndex(new THREE.BufferAttribute(b64(m.f, Uint32Array),1)); g.computeVertexNormals(); return g; };
const R = new THREE.WebGLRenderer({antialias:true}); R.setSize(innerWidth, innerHeight); R.setPixelRatio(devicePixelRatio);
R.localClippingEnabled = true; document.body.appendChild(R.domElement);
const S = new THREE.Scene(); S.background = new THREE.Color(0x15171c);
S.add(new THREE.HemisphereLight(0xffffff, 0x333344, 0.9)); const dl = new THREE.DirectionalLight(0xffffff, 0.8); dl.position.set(60,-80,120); S.add(dl);
const clip = new THREE.Plane(new THREE.Vector3(0,-1,0), 0);   // keeps y <= cut, hides the front half
const mat = (c, o=1) => new THREE.MeshStandardMaterial({color:c, side:THREE.DoubleSide, roughness:.55, metalness:.05, transparent:o<1, opacity:o, clippingPlanes:[clip]});
const cutter = new THREE.Mesh(geo(D.cutter), mat(0xd9d9d9)); S.add(cutter);
const stampMat = mat(0x3b82f6); const stamp = new THREE.Mesh(geo(D.stamp), stampMat); S.add(stamp);
const [x0,y0,z0,x1,y1,z1] = D.bounds, cx=(x0+x1)/2, cy=(y0+y1)/2, span=Math.max(x1-x0,y1-y0);
clip.constant = cy;
const dough = new THREE.Mesh(new THREE.BoxGeometry(span+20, span+20, D.dough), new THREE.MeshStandardMaterial({color:0xe8be82, transparent:true, opacity:.28, depthWrite:false, clippingPlanes:[clip]}));
dough.position.set(cx, cy, D.dough/2); S.add(dough);
const cam = new THREE.PerspectiveCamera(40, innerWidth/innerHeight, 1, 2000); cam.up.set(0,0,1);
let az=-0.9, el=0.55, dist=span*2.1, tgt=new THREE.Vector3(cx,cy,12);
const place = () => { cam.position.set(tgt.x+dist*Math.cos(el)*Math.sin(az), tgt.y-dist*Math.cos(el)*Math.cos(az), tgt.z+dist*Math.sin(el)); cam.lookAt(tgt); };
let drag=null; R.domElement.addEventListener('pointerdown', e=>{drag={x:e.clientX,y:e.clientY,pan:e.shiftKey}; R.domElement.setPointerCapture(e.pointerId);});
addEventListener('pointerup', ()=>drag=null);
addEventListener('pointermove', e=>{ if(!drag) return; const dx=e.clientX-drag.x, dy=e.clientY-drag.y; drag.x=e.clientX; drag.y=e.clientY;
  if(drag.pan){ const k=dist*0.0016, r=new THREE.Vector3().setFromMatrixColumn(cam.matrix,0), u=new THREE.Vector3().setFromMatrixColumn(cam.matrix,1); tgt.addScaledVector(r,-dx*k).addScaledVector(u,dy*k); }
  else { az-=dx*0.006; el=Math.max(-1.5,Math.min(1.5,el+dy*0.006)); } place(); });
addEventListener('wheel', e=>{ dist*=Math.exp(e.deltaY*0.001); place(); }, {passive:true});
addEventListener('resize', ()=>{ R.setSize(innerWidth, innerHeight); cam.aspect=innerWidth/innerHeight; cam.updateProjectionMatrix(); });
const sl=document.getElementById('sl'), V=document.getElementById('verdict'), Rd=document.getElementById('read'), HS=document.getElementById('hs');
sl.max = D.steps.length-1; V.textContent = D.summary; V.className = D.ok ? 'ok' : 'bad';
function setStep(i){ const s=D.steps[i]; stamp.position.z = s.h; stampMat.color.set(s.hit?0xe53935:0x3b82f6); sl.value=i;
  Rd.innerHTML = `step ${i+1}/${D.steps.length} &nbsp; gap to cutter: <b>${s.hit?'0 (COLLISION)':s.gap>=5?'> 5':s.gap.toFixed(2)} mm</b> &nbsp; plate face ${s.h.toFixed(1)} mm above the cutting edge`;
  HS.textContent = s.hit ? 'COLLISION' : ''; }
let playing=false, t0=0, idx=0;
function play(){ playing=true; idx=0; t0=performance.now(); }
document.getElementById('play').onclick = play; sl.oninput = ()=>{ playing=false; setStep(+sl.value); };
document.getElementById('cut').onchange = e=>{ clip.constant = e.target.checked ? cy : 1e6; };
document.getElementById('doughc').onchange = e=>{ dough.visible = e.target.checked; };
(function loop(now){ requestAnimationFrame(loop);
  if(playing){ idx=Math.min(D.steps.length-1, Math.floor((now-t0)/90)); setStep(idx); if(idx>=D.steps.length-1) playing=false; }
  R.render(S, cam); })(0);
place(); if(location.hash==='#end'){ el=0.25; place(); setStep(D.steps.length-1); } else { setStep(0); play(); }
</script>
"""
