"use strict";
const names=["Janeiro","Fevereiro","Março","Abril","Maio","Junho","Julho","Agosto","Setembro","Outubro","Novembro","Dezembro"];
const panel=Number(location.pathname.split("/").pop());
const NS="http://www.w3.org/2000/svg";
const screen=document.getElementById("screen");
const offline=document.getElementById("offline");
const fmt=n=>n===null?"—":n.toLocaleString("pt-BR");
const cancel=m=>m.cancelled===null&&m.additional===null?null:(m.cancelled??0)+(m.additional??0);
function node(tag,attrs={},content){const e=document.createElementNS(NS,tag);for(const [k,v] of Object.entries(attrs))e.setAttribute(k,v);if(content!==undefined)e.textContent=content;return e}
function svg(){return node("svg",{viewBox:"0 0 1920 1080",role:"img","aria-label":"Painel Mega IP "+panel,preserveAspectRatio:"xMidYMid meet"})}
function rect(s,x,y,w,h,fill,rx=0){s.append(node("rect",{x,y,width:w,height:h,fill,rx}))}
function text(s,x,y,content,size,fill="#fff",weight=400,anchor="middle",limit=0){
 const v=String(content);const attrs={x,y,fill,"font-size":size,"font-weight":weight,"text-anchor":anchor,"dominant-baseline":"middle"};
 if(limit&&v.length*size*.56>limit){attrs.textLength=limit;attrs.lengthAdjust="spacingAndGlyphs"}
 s.append(node("text",attrs,v));
}
function brand(s,x,y,color="#fff"){text(s,x,y,"MEGA IP",40,color,800,"start")}
function monthly(d,i){
 const s=svg(),m=d.months[i],installed=m.installed, c=cancel(m),bal=installed===null?null:installed-(c??0);
 rect(s,0,0,1920,1080,installed===null?"#101411":"#e51c36");
 rect(s,0,0,1920,108,"#f8d34b");
 text(s,960,54,"INST. "+fmt(installed)+"   |   CANC. "+fmt(m.cancelled)+"   |   ADIC. "+fmt(m.additional)+"   |   SALDO "+fmt(bal),48,"#1c211a",700,"middle",1800);
 text(s,960,250,names[i].toUpperCase(),124,"#fff",800,"middle",1700);
 text(s,960,555,fmt(installed),installed===null?300:420,installed===null?"#39dc7c":"#fff",900,"middle",1700);
 text(s,960,825,installed===null?"AGUARDANDO RESULTADO":"INSTALAÇÕES",70,"#fff",700);
 brand(s,68,1005);text(s,1850,1005,d.year,40,"#fff",700,"end");
 return s;
}
function donut(s,x,y,r,items){
 const total=items.reduce((a,v)=>a+(v.value??0),0),circ=2*Math.PI*r;
 s.append(node("circle",{cx:x,cy:y,r,fill:"none",stroke:"#303530","stroke-width":95}));
 let offset=0;
 if(total>0)for(const item of items){const len=(item.value??0)/total*circ;if(len>0)s.append(node("circle",{cx:x,cy:y,r,fill:"none",stroke:item.color,"stroke-width":95,"stroke-dasharray":len+" "+(circ-len),"stroke-dashoffset":-offset,transform:"rotate(-90 "+x+" "+y+")"}));offset+=len}
}
function totalKnown(values){const known=values.filter(v=>v!==null);return known.length?known.reduce((a,b)=>a+b,0):null}
function consolidated(d){
 const s=svg();rect(s,0,0,1920,1080,"#050706");
 text(s,960,90,d.slogan,54,"#fff",700,"middle",1800);
 text(s,960,160,"INDICADORES COMERCIAIS  •  "+d.year,29,"#39dc7c",700);
 const [a,b]=d.compare.map(n=>d.months[n-1]), [na,nb]=d.compare.map(n=>names[n-1].toUpperCase());
 const rows=[{label:"INST. "+na,value:a.installed,color:"#20da75"},{label:"CANC. "+na,value:cancel(a),color:"#ff304f"},{label:"INST. "+nb,value:b.installed,color:"#169f41"},{label:"CANC. "+nb,value:cancel(b),color:"#ff6470"}];
 text(s,355,244,"COMPARATIVO MENSAL",36,"#fff",700);
 donut(s,355,485,180,rows);
 text(s,355,485,"2 MESES",40,"#fff",700);
 rows.forEach((item,i)=>{const y=285+i*132;text(s,960,y,item.label,37,"#fff",600,"middle",500);rect(s,740,y+35,440,74,item.color,37);text(s,960,y+72,fmt(item.value),60,"#fff",800)});
 rows.forEach((item,i)=>{const y=750+46*i;rect(s,120,y-12,25,25,item.color,5);text(s,165,y,item.label,26,"#fff",600,"start",280);text(s,595,y,fmt(item.value),32,"#fff",700,"end")});
 const installed=totalKnown(d.months.map(m=>m.installed)),cancelled=totalKnown(d.months.map(cancel));
 const remaining=d.goal===null||installed===null?null:Math.max(0,d.goal-installed);
 const annual=[{label:"INSTALAÇÕES",value:installed,color:"#169f41"},{label:"CANCELAMENTOS",value:cancelled,color:"#ff304f"},{label:"FALTA PARA META",value:remaining,color:"#d2d6d2"}];
 text(s,1565,244,"ACUMULADO ANUAL",36,"#fff",700);
 donut(s,1565,485,180,d.goal!==null&&installed!==null?[annual[0],annual[2]]:[]);
 text(s,1565,465,d.goal===null?"SEM META":fmt(d.goal),49,"#fff",800,"middle",260);
 text(s,1565,520,"META BRUTA",27,"#b9c8bc",600);
 annual.forEach((item,i)=>{const y=750+i*53;rect(s,1300,y-12,25,25,item.color,5);text(s,1345,y,item.label,27,"#fff",600,"start",305);text(s,1810,y,fmt(item.value),36,"#fff",700,"end")});
 text(s,960,1000,d.footer,64,"#39dc7c",700,"middle",1400);brand(s,48,1035,"#39dc7c");
 return s;
}
let signature=null;
try{
 const saved=JSON.parse(localStorage.getItem("megaip-display-state")||"null");
 if(saved&&saved.data&&(panel===1||saved.mapping[panel])){
  screen.replaceChildren(panel===1?consolidated(saved.data):monthly(saved.data,saved.mapping[panel]-1));offline.hidden=false;
 }
}catch{}
async function refresh(){
 const controller=new AbortController(),timer=setTimeout(()=>controller.abort(),5000);
 try{
  const response=await fetch("/api/state",{cache:"no-store",signal:controller.signal});
  if(!response.ok)throw Error("Servidor indisponível");
  const state=await response.json();
  const next=JSON.stringify([state.data,state.mapping]);
  if(next!==signature){
   const d=state.data;
   if(panel!==1&&!state.mapping[panel])throw Error("Tela inválida");
   screen.replaceChildren(panel===1?consolidated(d):monthly(d,state.mapping[panel]-1));signature=next;
   try{localStorage.setItem("megaip-display-state",JSON.stringify(state))}catch{}
  }
  offline.hidden=true;
 }catch{offline.hidden=false}finally{clearTimeout(timer);setTimeout(refresh,3000)}
}
refresh();
