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
// Brand artwork derived from the supplied Mega IP reference/logo. Static, no network dependencies.
const monthlyLogo="iVBORw0KGgoAAAANSUhEUgAAAMMAAAB2AgMAAAAIFs//AAAADFBMVEUAAAAAyBz///8AAADMcfcfAAAAAXRSTlMAQObYZgAABKBJREFUeNrtmDGL3EYUx38zJ8FxaVRoXV8VjsVFykCKTMBFIM0Qdo98hnyK/RLpU5rdJciFIZCAJ5B8A2MfuLleMpGLGIPEKsWMtBpJo9UH8DQn7c1f8/7vvfnPmwefx9Ihgv+JNQCHhYht/yU3FxHbwXtznEc4c0KQMWKlJlbtQcQli9yosvbpauCIAICrJ4/uSfqATdDZq8k14h9nIvflg/0bzTiptd36Ih4zH5h05urc4X64CgEOD72Xt2tAvvERPsCLMvDuDoR1V+erdA5AZYBkxHySghtFx721Kv76eg4A+S08eTxbJXQ1D6BozXKIDSszC6AxjoL0UyAIgNIFTwLECvhqHkAFKIcQuu7WzsKJZbrcFZvmb0drFIeBWYmNR8qLNgWPE1u4it2nKktdgjpqgAxyEFt9QaQkHFIMoMgN8YZpJgowCEASCYUCksoQ67Gi2ZFYIpbHs87SMIAIqEEZJHX1DwaKWYB1veORGlUqGgOafF6kjWMe/5FAwc0v5Obn5+v9fsd+v4P1/tc2C8seHUnxw39QGZK0Mlg9vIE1csfNzs579WcXQ5CkZVKQIZTovnQL7K7dw3BI+Ovb15XbtS73d0zPru2cQr9XGUKBJ9G3ANcTTpbwql3i1lPWXcC9Ej6oDKEaM/XNaR4cIKVI3C+n+x0f793DNKIBVGOWrdDaHFs3THpzGHTpQpktPs8tQjXj02cWEVMQ8uhk3pNghr/fs59bwxq1bAkiQDhPBYls+5klgYhyoZ9aTexo3C32VXN5Xu3xUJX3jf0DrHcfkXtOE0oqQSyhUXbKKHuqveOisBuQ3uF5mjs83MwIkovED/1N2A/a4yVk4tbouerTDZx+ks9DAazCifFmdtd2zv10sTYuAelVio8XsrbdtWZhHiZup0aXo9HL3CHz3TyNelQt3beZeLOfpFGGtt0pFD+zXHF6EtWqKCM6jwEaSJJxsf845YTURVr6p4Npg3+aMKqN22q77PrUFiyLmaetmC9FCNUAGpBd5sYasUV8p9CalWKlWG164SucNsouX5KIyO4zmwcq6a+hG0PcvJy0Kjlrx1mVYgrQxVlF24I2g6hEQAMV1EXLQjeGmPSLxFujmJYo66gCdMkLWm0Py6C1SVWGmKROS5A9Dfac2X/RTYbQ8PKb1FXIF0KxobBliM58Xw2Na8vYDZVBKBoa8RQkTReQwU2gO9KqjCQFwQv92q2RtKZrKKEG0d3mtlQZ8TMFVPpfa5Xx7KldodLdWvOMWAuAuDGFW0MAlDV1fzuaEog4GISmAgzvt3ZyrAe3/InDuY6ooypujudKZh4AEDUxR8ujDkb9fGOyhUJ+1hKhwgDlXyNbpQ6aFatONdyNyZ0f8XzTBGG6G5P0dDvc1njabQbpjt50HkBSmX7XIL9tr9I+6e97CfybV8mU/rVzrnHiEFU/ubvAeYDjoBY1o77EoHGSD6vXoud6a9Fm3ALwr4bW5tblwzaIl6jiYjNmeJ++6jUFAiP/fVwh+9RCpdKw7/N2vQzQ68m8u5vvdE1coye6aVO7Wcx0r6Z7DiKYSqEOgpjOv3xpBfV5zI3/AUM2aw/cHpWNAAAAAElFTkSuQmCC", monthlyLogoWhite="iVBORw0KGgoAAAANSUhEUgAAAMMAAAB2AgMAAAAIFs//AAAADFBMVEUAAAD///////8AAAA4fh26AAAAAXRSTlMAQObYZgAABKBJREFUeNrtmDGL3EYUx38zJ8FxaVRoXV8VjsVFykCKTMBFIM0Qdo98hnyK/RLpU5rdJciFIZCAJ5B8A2MfuLleMpGLGIPEKsWMtBpJo9UH8DQn7c1f8/7vvfnPmwefx9Ihgv+JNQCHhYht/yU3FxHbwXtznEc4c0KQMWKlJlbtQcQli9yosvbpauCIAICrJ4/uSfqATdDZq8k14h9nIvflg/0bzTiptd36Ih4zH5h05urc4X64CgEOD72Xt2tAvvERPsCLMvDuDoR1V+erdA5AZYBkxHySghtFx721Kv76eg4A+S08eTxbJXQ1D6BozXKIDSszC6AxjoL0UyAIgNIFTwLECvhqHkAFKIcQuu7WzsKJZbrcFZvmb0drFIeBWYmNR8qLNgWPE1u4it2nKktdgjpqgAxyEFt9QaQkHFIMoMgN8YZpJgowCEASCYUCksoQ67Gi2ZFYIpbHs87SMIAIqEEZJHX1DwaKWYB1veORGlUqGgOafF6kjWMe/5FAwc0v5Obn5+v9fsd+v4P1/tc2C8seHUnxw39QGZK0Mlg9vIE1csfNzs579WcXQ5CkZVKQIZTovnQL7K7dw3BI+Ovb15XbtS73d0zPru2cQr9XGUKBJ9G3ANcTTpbwql3i1lPWXcC9Ej6oDKEaM/XNaR4cIKVI3C+n+x0f793DNKIBVGOWrdDaHFs3THpzGHTpQpktPs8tQjXj02cWEVMQ8uhk3pNghr/fs59bwxq1bAkiQDhPBYls+5klgYhyoZ9aTexo3C32VXN5Xu3xUJX3jf0DrHcfkXtOE0oqQSyhUXbKKHuqveOisBuQ3uF5mjs83MwIkovED/1N2A/a4yVk4tbouerTDZx+ks9DAazCifFmdtd2zv10sTYuAelVio8XsrbdtWZhHiZup0aXo9HL3CHz3TyNelQt3beZeLOfpFGGtt0pFD+zXHF6EtWqKCM6jwEaSJJxsf845YTURVr6p4Npg3+aMKqN22q77PrUFiyLmaetmC9FCNUAGpBd5sYasUV8p9CalWKlWG164SucNsouX5KIyO4zmwcq6a+hG0PcvJy0Kjlrx1mVYgrQxVlF24I2g6hEQAMV1EXLQjeGmPSLxFujmJYo66gCdMkLWm0Py6C1SVWGmKROS5A9Dfac2X/RTYbQ8PKb1FXIF0KxobBliM58Xw2Na8vYDZVBKBoa8RQkTReQwU2gO9KqjCQFwQv92q2RtKZrKKEG0d3mtlQZ8TMFVPpfa5Xx7KldodLdWvOMWAuAuDGFW0MAlDV1fzuaEog4GISmAgzvt3ZyrAe3/InDuY6ooypujudKZh4AEDUxR8ujDkb9fGOyhUJ+1hKhwgDlXyNbpQ6aFatONdyNyZ0f8XzTBGG6G5P0dDvc1njabQbpjt50HkBSmX7XIL9tr9I+6e97CfybV8mU/rVzrnHiEFU/ubvAeYDjoBY1o77EoHGSD6vXoud6a9Fm3ALwr4bW5tblwzaIl6jiYjNmeJ++6jUFAiP/fVwh+9RCpdKw7/N2vQzQ68m8u5vvdE1coye6aVO7Wcx0r6Z7DiKYSqEOgpjOv3xpBfV5zI3/AUM2aw/cHpWNAAAAAElFTkSuQmCC";
const questionPath="M 999 80 C 840 70 720 179 686 307 C 679 330 680 351 687 360 C 711 369 850 395 892 382 C 902 377 897 365 903 340 C 913 305 943 274 976 272 C 1032 266 1060 311 1059 351 C 1061 413 1023 448 951 518 C 897 576 875 647 875 722 C 875 744 1041 745 1041 727 C 1041 655 1080 605 1135 550 C 1212 474 1260 416 1257 350 C 1259 205 1135 86 999 80 Z M 952 805 C 1015 805 1063 847 1063 902 C 1063 958 1014 999 952 999 C 891 999 843 959 843 902 C 843 847 890 805 952 805 Z";
const rocketPaths=[["#101010","M 283 16 C 274 4 256 9 235 13 C 187 20 157 44 122 85 C 77 80 47 108 23 137 C 15 149 28 157 41 150 C 54 143 64 140 74 140 L 74 154 C 49 164 28 183 17 202 L 34 198 C 16 220 7 243 6 265 C 19 272 44 263 61 253 L 58 266 C 83 255 106 237 120 206 L 135 209 C 132 224 121 241 118 247 C 115 257 125 263 134 257 C 170 233 193 203 195 167 C 247 132 278 82 287 34 C 289 26 287 20 283 16 Z"],["#ff1929","M 115 93 C 79 88 48 118 28 145 C 50 136 64 132 81 133 Z M 186 173 C 184 210 153 239 126 253 C 140 229 142 215 142 203 Z M 100 124 L 154 183 L 131 200 L 127 200 L 81 148 Z M 206 29 C 235 19 272 10 279 24 C 281 40 271 70 259 91 Z"],["#ffdb3e","M 86 158 C 67 162 48 174 32 188 L 57 188 C 31 207 15 234 13 261 C 36 264 60 245 77 230 L 71 251 C 94 234 110 217 117 193 Z"],["#ffffff","M 90 164 L 62 177 L 79 182 C 52 201 32 227 26 250 C 50 244 73 219 92 206 L 88 225 C 101 214 111 202 113 190 Z M 203 31 C 168 45 143 74 101 120 L 157 183 C 204 153 239 126 258 94 Z M 268 25 C 254 22 238 28 227 32 C 223 37 231 38 238 35 L 267 29 Z"],["#101010","M 187 71 C 203 71 217 84 217 100 C 217 116 204 129 188 129 C 172 129 159 116 159 100 C 159 84 172 71 187 71 Z M 153 119 C 160 119 165 124 165 131 C 165 138 160 142 153 142 C 146 142 142 138 142 131 C 142 124 147 119 153 119 Z M 90 155 L 104 141 L 106 144 L 92 158 Z M 102 169 L 118 153 L 120 156 L 104 172 Z M 113 181 L 129 167 L 131 170 L 115 184 Z M 119 190 L 136 181 L 138 184 L 121 193 Z"],["#21dc7b","M 188 74 C 202 74 214 86 214 100 C 214 115 202 126 188 126 C 173 126 162 115 162 100 C 162 86 173 74 188 74 Z M 153 122 C 158 122 162 126 162 131 C 162 136 158 139 153 139 C 148 139 145 136 145 131 C 145 126 148 122 153 122 Z"],["#ffffff","M 174 89 C 180 77 194 76 204 86 C 208 92 205 94 201 91 C 192 84 182 85 176 91 Z"]];
const monthlyRed="#ff1929", monthlyYellow="#fec430";
function logoImage(s,x,y,w,h,white){
 const img=node("image",{x,y,width:w,height:h,href:"data:image/png;base64,"+(white?monthlyLogoWhite:monthlyLogo)});
 s.append(img);
}
function rocket(s){
 const group=node("g",{transform:"translate(1528 220)"});
 rocketPaths.forEach(([fill,d])=>group.append(node("path",{fill,d})));
 s.append(group);
}
function emptyMonthly(){
 const s=svg();rect(s,0,0,1920,1080,"#000");
 s.append(node("path",{d:questionPath,fill:monthlyRed}));
 logoImage(s,58,913,205,124,false);
 return s;
}
function monthlyHeader(m){
 const c=cancel(m),bal=m.installed-(c??0);
 return "Inst. "+fmt(m.installed)+" - Canc. "+fmt(m.cancelled)+(m.additional===null?"":" + Canc. "+fmt(m.additional)+" = "+fmt(c))+" / Resultado "+fmt(bal);
}
function heavy(s,x,y,content,size,width,max){
 const v=String(content),attrs={x,y,fill:"#fff","font-size":size,"font-weight":900,"font-family":"Arial Black, Arial, Helvetica, sans-serif","text-anchor":"middle"};
 if(width)Object.assign(attrs,{textLength:Math.min(width,max),lengthAdjust:"spacingAndGlyphs"});
 s.append(node("text",attrs,v));
}
function monthly(d,i){
 const m=d.months[i],installed=m.installed;
 if(installed===null||installed===undefined)return emptyMonthly();
 const s=svg();rect(s,0,0,1920,1080,monthlyRed);
 rect(s,0,0,1920,153,monthlyYellow);
 text(s,960,77,monthlyHeader(m),72,"#000",700,"middle",1830);
 heavy(s,945,410,names[i],198,Math.min(names[i].length*143,1400),1400);
 const value=fmt(installed);
 heavy(s,945,969,value,650,Math.min(value.length*422,1470),1470);
 rocket(s);
 logoImage(s,78,925,198,120,true);
 return s;
}
// Reference layout: two monthly segments, three annual segments and two central counters.
// Palette sampled from the original reference screenshot (not the photographed TV).
const chartGreen="#1aa63b", chartRed="#ff182f", chartLightRed="#fe5759", chartGray="#dbd9dc", chartWhite="#ffffff", sloganGreen="#15963e", footerGreen="#19c779";
function donut(s,x,y,r,items){
 const total=items.reduce((a,v)=>a+(v.value??0),0),circ=2*Math.PI*r;
 s.append(node("circle",{cx:x,cy:y,r,fill:"none",stroke:"#303530","stroke-width":116}));
 let offset=0;
 if(total>0)for(const item of items){
  const len=(item.value??0)/total*circ;
  if(len>0)s.append(node("circle",{cx:x,cy:y,r,fill:"none",stroke:item.color,"stroke-width":116,"stroke-dasharray":len+" "+(circ-len),"stroke-dashoffset":-offset,transform:"rotate(-90 "+x+" "+y+")"}));
  offset+=len;
 }
}
function totalKnown(values){const known=values.filter(v=>v!==null);return known.length?known.reduce((a,b)=>a+b,0):null}
function annualMetrics(d){
 const installed=totalKnown(d.months.map(m=>m.installed)),cancelled=totalKnown(d.months.map(cancel));
 return {installed,cancelled,remaining:d.goal===null||installed===null?null:Math.max(0,d.goal-installed)};
}
// Use the real font metrics; never stretch the glyphs to fill an estimated width.
const chartMeasure=typeof document.createElement==="function"?document.createElement("canvas").getContext("2d"):null;
function measureChart(value,size,weight){
 if(!chartMeasure)return value.length*size*.65;
 chartMeasure.font=weight+" "+size+"px Arial, Helvetica, sans-serif";
 return chartMeasure.measureText(value).width;
}
function chartClip(s,id,x,y,w,h){
 const clip=node("clipPath",{id,clipPathUnits:"userSpaceOnUse"});
 clip.append(node("rect",{x,y,width:w,height:h}));s.append(clip);
}
function boundedText(s,x,y,value,size,weight,max,fill=chartWhite){
 value=String(value);
 const measured=measureChart(value,size,weight);
 if(measured>max)size*=max/measured;
 s.append(node("text",{x,y,fill,"font-size":size,"font-weight":weight,"text-anchor":"middle","dominant-baseline":"middle"},value));
}
function coloredLine(s,parts,x,y,size,max,clipId,boldHighlight=false){
 const weight=part=>boldHighlight&&part[1]!=="#fff"?700:400;
 const measured=parts.reduce((sum,part)=>sum+measureChart(part[0],size,weight(part)),0);
 if(measured>max)size*=max/measured;
 const el=node("text",{x,y,fill:"#fff","font-size":size,"font-weight":400,"text-anchor":"middle","dominant-baseline":"middle","xml:space":"preserve","clip-path":"url(#"+clipId+")"});
 for(const part of parts)el.append(node("tspan",{fill:part[1],"font-weight":weight(part)},part[0]));
 s.append(el);
}
function highlight(value,pattern,color){
 const pieces=[];let start=0;
 for(const match of value.matchAll(pattern)){
  const idx=match.index+match[0].length-match[1].length;
  if(idx>start)pieces.push([value.slice(start,idx),"#fff"]);
  pieces.push([match[1],color]);start=idx+match[1].length;
 }
 if(start<value.length)pieces.push([value.slice(start),"#fff"]);
 return pieces;
}
function chartLabel(s,x,y,label,value,width=210,size=25){
 boundedText(s,x,y,label,size,700,width);
 boundedText(s,x,y+29,fmt(value),size+3,700,width);
}
function indicator(s,y,label,value,color){
 boundedText(s,895,y,label,42,400,470);
 rect(s,717,y+27,356,69,color,34.5);
 boundedText(s,895,y+61.5,fmt(value),62,700,326);
}
function consolidated(d){
 const s=svg();rect(s,0,0,1920,1080,"#000");
 chartClip(s,"consolidated-slogan",55,15,1810,105);
 chartClip(s,"consolidated-footer",270,855,1160,145);
 coloredLine(s,highlight(d.slogan,/\b(MEGA(?:\s+IP)?)\b/gi,sloganGreen),960,65,58,1800,"consolidated-slogan",true);
 const [a,b]=d.compare.map(n=>d.months[n-1]);
 const [na,nb]=d.compare.map(n=>names[n-1].toUpperCase());
 const code=String(d.compare[0]).padStart(2,"0");
 const cancelledMonth=cancel(a);
 const monthly=[{value:a.installed,color:chartGreen},{value:cancelledMonth,color:chartLightRed}];
 donut(s,384,526,175,monthly.every(m=>m.value!==null)?monthly:[]);
 chartLabel(s,310,246,"CANCEL. "+code,cancelledMonth,245,27);
 chartLabel(s,460,785,"INST. "+code,a.installed,240,27);
 indicator(s,390,"CANC. "+na,cancelledMonth,chartRed);
 indicator(s,527,"INSTALADAS "+nb,b.installed,chartGreen);
 const {installed,cancelled,remaining}=annualMetrics(d);
 const annual=[{value:installed,color:chartGreen},{value:cancelled,color:chartRed},{value:remaining,color:chartGray}];
 donut(s,1487,517,176,annual.every(m=>m.value!==null)?annual:[]);
 chartLabel(s,1817,498,"INSTALADAS",installed,172,23);
 chartLabel(s,1405,774,"CANC.",cancelled,210,24);
 chartLabel(s,1220,415,"FALTA",remaining,76,23);
 coloredLine(s,highlight(d.footer,/-\s*(\d+)/g,footerGreen),850,920,110,1120,"consolidated-footer");
 const group=node("g",{transform:"translate(1450 838) scale(.61)"});
 rocketPaths.forEach(([fill,d])=>group.append(node("path",{fill:fill==="#ff1929"?"#21dc7b":fill==="#21dc7b"?chartRed:fill,d})));
 s.append(group);
 return s;
}
let signature=null;
if(panel!==1)screen.replaceChildren(emptyMonthly());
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
