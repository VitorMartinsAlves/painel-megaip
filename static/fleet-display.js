"use strict";
const v=document.getElementById("media"),brand=document.getElementById("brand"),status=document.getElementById("status");
const [, ,device,output]=location.pathname.split("/");
let manifest=null,key="",failed="",connected=false,offset=0;
const clock=()=>Date.now()/1000+offset;
function stop(){if(key){key="";v.pause();v.removeAttribute("src");v.load();}v.hidden=true;brand.hidden=false;}
function tick(){
 const now=clock();
 let item=manifest?.active,next=manifest?.next;
 if(next&&now>=next.started_at&&now<next.ends_at&&(!item||next.started_at>=item.started_at))item=next;
 if(!connected||!item||now<item.started_at||now>=item.ends_at){stop();return;}
 const id=item.id+(item.loop?":loop":":"+item.started_at);
 const position=()=>Math.max(0,clock()-item.started_at);
 if(id===failed){stop();return;}if(failed&&id!==failed){failed="";status.hidden=true;}
 if(key!==id){
  stop();key=id;v.controls=false;v.muted=true;v.loop=!!item.loop;
  v.onloadeddata=()=>{if(key!==id)return;const elapsed=position();v.currentTime=Number.isFinite(v.duration)&&v.duration>0?(item.loop?elapsed%v.duration:Math.min(Math.max(0,v.duration-.1),elapsed)):0;v.play().then(()=>{if(key===id){v.hidden=false;brand.hidden=true;}}).catch(()=>{failed=id;stop();});};
  v.onerror=()=>{if(key===id){failed=id;stop();status.textContent="Falha ao reproduzir a mídia";status.hidden=false;}};
  v.preload="auto";v.src="/api/commercials/media/"+encodeURIComponent(item.id)+"/"+encodeURIComponent(item.sha256);v.load();
 }else if(!item.loop&&v.readyState>=2&&!v.seeking&&!v.paused&&Math.abs(v.currentTime-(now-item.started_at))>1.25){v.currentTime=Math.max(0,now-item.started_at);}
}
async function poll(){
 const c=new AbortController(),timer=setTimeout(()=>c.abort(),5000);
 try{const r=await fetch("/api/fleet/preview/"+encodeURIComponent(device)+"/"+encodeURIComponent(output),{cache:"no-store",signal:c.signal});if(!r.ok)throw Error("offline");const data=await r.json();manifest=data.manifest;if(Number.isFinite(data.server_time))offset=data.server_time-Date.now()/1000;connected=true;if(!failed)status.hidden=true;}
 catch{connected=false;status.hidden=false;}
 finally{clearTimeout(timer);tick();setTimeout(poll,3000);}
}
setInterval(tick,500);poll();
