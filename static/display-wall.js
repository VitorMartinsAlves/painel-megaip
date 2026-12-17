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
 const now=Date.now()/1000+offset,a=state?.commercials?.active,k=a?a.id+":"+a.started_at:"";
 if(!a||now<a.started_at||now>=a.ends_at||k===failed){stop();return;}
 if(key!==k){
  stop();key=k;const v=document.createElement("video");video=v;
  v.muted=true;v.playsInline=true;v.controls=false;v.preload="auto";v.disablePictureInPicture=true;v.disableRemotePlayback=true;
  lastFrame=Date.now();lastTime=-1;
  const fail=()=>{if(video===v){failed=k;stop();}};
  v.onerror=v.onended=fail;
  v.onloadeddata=()=>{if(video!==v)return;try{v.currentTime=Math.min(Math.max(0,v.duration-.1),Math.max(0,Date.now()/1000+offset-a.started_at));v.play().then(()=>{if(video===v){overlay.replaceChildren(WallView.mount(v,0,true));overlay.hidden=false;lastFrame=Date.now();}}).catch(fail);}catch{fail();}};
  v.src="/api/commercials/media/"+encodeURIComponent(a.id)+"/"+encodeURIComponent(a.sha256);
 }else if(video){
  if(video.currentTime>lastTime+.01){lastTime=video.currentTime;lastFrame=Date.now();}
  if(Date.now()-lastFrame>8000){failed=k;stop();}
 }
}
async function poll(){
 try{const r=await fetch("/api/state"+query,{cache:"no-store",signal:AbortSignal.timeout(5000)});if(!r.ok)throw Error();state=await r.json();const server=Date.parse(r.headers.get("Date")||"");if(Number.isFinite(server))offset=server/1000-Date.now()/1000;}
 catch{state=null;}
 finally{tick();setTimeout(poll,3000);}
}
setInterval(tick,250);poll();
