"use strict";
// Use exactly the same declarative scene renderer as the browser. No browser,
// CSS animation engine, or JavaScript runs on the Windows wall for these plates.
const fs=require("node:fs"),vm=require("node:vm"),path=require("node:path");
function el(tag){return {tag,attrs:{},children:[],textContent:"",setAttribute(k,v){this.attrs[k]=String(v)},append(...nodes){this.children.push(...nodes)},replaceChildren(...nodes){this.children=nodes}}}
const ctx=vm.createContext({document:{getElementById:()=>el("div"),createElementNS:(_,tag)=>el(tag)},location:{pathname:"/display/1"},console});
const christmasArt=require("./christmas_art");
const source=fs.readFileSync("static/display.js","utf8");
vm.runInContext(source.slice(0,source.indexOf("let signature=null;")),ctx);
const escape=s=>String(s).replace(/&/g,"&amp;").replace(/</g,"&lt;").replace(/>/g,"&gt;").replace(/"/g,"&quot;");
function serialize(n){
 const attrs={...n.attrs};
 if(n.tag==="svg"){attrs.xmlns="http://www.w3.org/2000/svg";attrs["xmlns:xlink"]="http://www.w3.org/1999/xlink";}
 if(n.tag==="image"&&attrs.href){attrs["xlink:href"]=attrs.href==="/static/megaip-campaign.svg"? "data:image/svg+xml;base64,"+fs.readFileSync("static/megaip-campaign.svg").toString("base64"):attrs.href;delete attrs.href}
 // CairoSVG does not implement SVG textLength. Use a conservative font size
 // for the explicitly constrained text and align to its centre.
 if(n.tag==="text"){
  if(attrs.textLength){attrs["font-size"]=Math.min(Number(attrs["font-size"]),Number(attrs.textLength)/Math.max(1,n.textContent.length*.62));delete attrs.textLength;delete attrs.lengthAdjust;}
  attrs["font-family"]=attrs["font-family"]?.includes("Georgia")?"DejaVu Serif":"DejaVu Sans";
 }
 return "<"+n.tag+Object.entries(attrs).map(([k,v])=>" "+k+'="'+escape(v)+'"').join("")+">"+escape(n.textContent)+n.children.map(serialize).join("")+"</"+n.tag+">";
}
const out=process.argv[2]||"/tmp/campaign-svg";fs.mkdirSync(out,{recursive:true});
const index=[];
// Use the same source SVG as the browser fallback.
fs.copyFileSync("static/megaip-campaign.svg",path.join(out,"brand.svg"));
for(const name of fs.readdirSync("campaigns").filter(s=>s.endsWith(".json")).sort()){
 const obj=JSON.parse(fs.readFileSync(path.join("campaigns",name),"utf8")),scene=obj.scene;
 if(!/^[a-z0-9-]{1,40}$/.test(obj.id)||!Number.isInteger(scene.loop_seconds))throw Error("Invalid campaign");
 // Stage boundaries are author-defined text starts. All 13 images come
 // from precisely the same sample time. Non-text effects become plate art.
 const starts=[...new Set([0,...scene.layers.filter(l=>l.type==="text"&&l.from!==undefined).map(l=>l.from)])].sort((a,b)=>a-b);
 if(starts.length>8||starts.some((v,i)=>!Number.isInteger(v)||v<0||v>=scene.loop_seconds||(i&&v-starts[i-1]<2)))throw Error("Too many or too short campaign shots");
 ctx.scene=scene;
 for(let i=0;i<starts.length;i++){
  const sample=(starts[i]+(starts[i+1]??scene.loop_seconds))/2;
  for(let p=1;p<=13;p++){
   ctx.panelId=p;ctx.sample=sample;
   const svg=vm.runInContext("dynamicFrame(panelId,scene,sample)",ctx);
   svg.attrs.width=p===1?3840:1920;svg.attrs.height=p===1?2160:1080;
   const plate=obj.id==="christmas"?christmasArt(p,i):serialize(svg);
   fs.writeFileSync(path.join(out,obj.id+"-"+i+"-"+p+".svg"),plate);
  }
 }
 index.push({id:obj.id,loop:scene.loop_seconds,starts});
}
fs.writeFileSync(path.join(out,"index.json"),JSON.stringify(index));
