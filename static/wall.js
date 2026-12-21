"use strict";
// One live/preview video surface. Physical geometry matches WallLayout.h.
const WallView=(()=>{
 const order=[4,8,9,6,5,10,7,12,3,2,11,13];
 function bounds(id){
  const i=order.indexOf(id);
  if(i<0)throw Error("Painel de vídeo inválido");
  return [i%4*480,Math.floor(i/4)*270,480,270];
 }
 function crop(id,w,h){
  const [x,y,pw,ph]=id===0?[0,0,1920,810]:bounds(id),scale=Math.max(1920/w,810/h);
  return {width:w*scale/pw*100,height:h*scale/ph*100,left:((1920-w*scale)/2-x)/pw*100,top:((810-h*scale)/2-y)/ph*100};
 }
 function logo(){
  const el=document.createElement("div");el.className="wall-logo";
  const img=document.createElement("img");img.src="/static/commercial-logo.svg";img.alt="Mega IP Connect";el.append(img);return el;
 }
 function box(className){const el=document.createElement("div");el.className=className;return el;}
 function label(id){const el=box("wall-label");el.textContent=String(id).padStart(2,"0");return el;}
 function grid(frame){
  const root=box("wall-grid-lines");root.setAttribute("aria-hidden","true");
  for(const id of order){const cell=box("wall-grid-cell");cell.append(label(id));root.append(cell);}frame.append(root);
 }
 function mount(video,id,showLabels=true){
  const root=box(id===0?"wall-stage":"wall-single");
  const tile=box("wall-video-region");
  if(id===0){const top=box("wall-top");top.append(logo());if(showLabels)top.append(label(1));root.append(top);}
  if(id===1){root.append(logo());return root;}
  root.append(tile);tile.append(video);
  video.classList.add("wall-video");
  video.controls=false;
  const resize=()=>{
   if(!video.videoWidth||!video.videoHeight)return;
   const t=crop(id,video.videoWidth,video.videoHeight);
   for(const k of ["width","height","left","top"])video.style[k]=t[k]+"%";
  };
  video.onresize=resize;resize();
  if(id===0&&showLabels)grid(tile);
  return root;
 }
 function indicators(render){
  const root=box("wall-stage"),top=box("wall-top"),lower=box("wall-indicators");
  top.append(render(1),label(1));root.append(top,lower);
  for(const id of order){const cell=box("wall-indicator");cell.append(render(id),label(id));lower.append(cell);}
  return root;
 }
 // Promote the published next clip at its boundary, without waiting for the poll.
 function currentClip(manifest,now){
  let a=manifest?.active,n=manifest?.next;
  if(manifest?.queue){
   const active=[a,n,...manifest.queue].filter(c=>c&&now>=c.started_at&&now<c.ends_at);
   return active.sort((x,y)=>y.started_at-x.started_at)[0]||null;
  }
  if(n&&now>=n.started_at&&now<n.ends_at&&(!a||n.started_at>=a.started_at))a=n;
  return a&&now>=a.started_at&&(now<a.ends_at||a.loop&&now<a.ends_at+8)?a:null;
 }
 function clipKey(a){return a?a.id+(a.loop?":loop:"+(a.loop_anchor||0):":"+a.started_at):"";}
 function position(a,now,duration){
  const elapsed=Math.max(0,now-a.started_at);
  return Number.isFinite(duration)&&duration>0?(a.loop?elapsed%duration:Math.min(Math.max(0,duration-.1),elapsed)):0;
 }
 return {order,bounds,crop,mount,logo,indicators,currentClip,clipKey,position};
})();
