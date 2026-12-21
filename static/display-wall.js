"use strict";
const params=new URLSearchParams(location.search),id=params.get("device"),query=id&&/^[0-9a-f]{32}$/.test(id)?"?wall_device="+encodeURIComponent(id):"";
for(const frame of document.querySelectorAll("iframe")){
 const url=new URL(frame.getAttribute("src"),location.origin);
 url.searchParams.set("wall_host","1");if(query)url.searchParams.set("device",id);
 frame.src=url.pathname+url.search;
}
const overlay=document.getElementById("shared-commercial");
let state=null,video=null,key="",failed="",offset=0,lastFrame=0,lastTime=-1;
function stop(){
 if(video){const old=video;video=null;old.onloadeddata=old.onerror=old.onended=null;old.pause();old.removeAttribute("src");old.load();}
 key="";overlay.hidden=true;overlay.replaceChildren();
}
function tick(){
 const now=Date.now()/1000+offset,a=WallView.currentClip(state?.commercials,now),k=WallView.clipKey(a);
 if(!a||k===failed){stop();return;}
 if(key!==k){
  stop();key=k;const v=document.createElement("video");video=v;
  v.muted=true;v.loop=!!a.loop;v.playsInline=true;v.controls=false;v.preload="auto";v.disablePictureInPicture=true;v.disableRemotePlayback=true;
  lastFrame=Date.now();lastTime=-1;
  const fail=()=>{if(video===v){failed=k;stop();}};
  v.onerror=fail;v.onended=()=>{if(!a.loop)fail();};
  v.onloadeddata=()=>{if(video!==v)return;try{v.currentTime=WallView.position(a,Date.now()/1000+offset,v.duration);v.play().then(()=>{if(video===v){overlay.replaceChildren(WallView.mount(v,0,true));overlay.hidden=false;lastFrame=Date.now();}}).catch(fail);}catch{fail();}};
  v.src="/api/commercials/media/"+encodeURIComponent(a.id)+"/"+encodeURIComponent(a.sha256);
 }else if(video){
  if(Math.abs(video.currentTime-lastTime)>.01){lastTime=video.currentTime;lastFrame=Date.now();}
  if(Date.now()-lastFrame>8000){failed=k;stop();}
 }
}
async function poll(){
 try{const r=await fetch("/api/state"+query,{cache:"no-store",signal:AbortSignal.timeout(5000)});if(!r.ok)throw Error();state=await r.json();const server=Date.parse(r.headers.get("Date")||"");if(Number.isFinite(server))offset=server/1000-Date.now()/1000;}
 catch{state=null;}
 finally{tick();setTimeout(poll,3000);}
}
setInterval(tick,250);poll();
