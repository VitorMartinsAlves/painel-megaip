"use strict";
// A single advertising canvas, cut at the physical screen coordinates.
// Rendering is done only at build time, in each panel's native resolution.
const ORDER=[4,8,9,6,5,10,7,12,3,2,11,13];
const COPY=[
 ["Que a magia do Natal","conecte você","ao que importa.","BOAS FESTAS"],
 ["Que a alegria","nos aproxime","e ilumine o futuro.","FELIZ NATAL"],
 ["Obrigado por","fazer parte","da nossa história.","MEGA IP CONNECT"]
];
const n=v=>Number(v.toFixed(2));
module.exports=function(panel,phase,logo){
 const i=ORDER.indexOf(panel),top=panel===1,c=COPY[phase];
 if(!c||(!top&&i<0))throw Error("Unknown Christmas shot");
 const bounds=top?[576,0,768,432]:[i%4*480,456+Math.floor(i/4)*270,480,270];
 const a=[],add=s=>a.push(s);
 const path=(d,fill="none",stroke="none",w=1,op=1)=>add('<path d="'+d+'" fill="'+fill+'" stroke="'+stroke+'" stroke-width="'+w+'" opacity="'+op+'" stroke-linecap="round" stroke-linejoin="round"/>');
 const ellipse=(x,y,rx,ry,fill,op=1,stroke="none",w=1)=>add('<ellipse cx="'+n(x)+'" cy="'+n(y)+'" rx="'+n(rx)+'" ry="'+n(ry)+'" fill="'+fill+'" opacity="'+op+'" stroke="'+stroke+'" stroke-width="'+w+'"/>');
 const dot=(x,y,rr,fill,op=1)=>ellipse(x,y,rr,rr,fill,op);
 const rect=(x,y,w,h,fill,rx=0)=>add('<rect x="'+x+'" y="'+y+'" width="'+w+'" height="'+h+'" rx="'+rx+'" fill="'+fill+'"/>');
 const txt=(x,y,s,size,opts={})=>add('<text x="'+x+'" y="'+y+'" fill="'+(opts.fill||"#fff7ed")+'" font-family="DejaVu '+(opts.serif?"Serif":"Sans")+'" font-size="'+size+'" font-weight="'+(opts.weight||700)+'" font-style="'+(opts.italic?"italic":"normal")+'" text-anchor="middle" letter-spacing="'+(opts.spacing||0)+'">'+s+'</text>');
 let seed=72125;const rnd=()=>{seed=(Math.imul(seed,1664525)+1013904223)>>>0;return seed/4294967296};
 const defs='<defs>'+
 '<radialGradient id="red"><stop stop-color="#db2423"/><stop offset="48%" stop-color="#ac0719"/><stop offset="100%" stop-color="#490410"/></radialGradient>'+
 '<radialGradient id="ivory"><stop stop-color="#fffdf0"/><stop offset="68%" stop-color="#fff1d4"/><stop offset="100%" stop-color="#fbd6a9" stop-opacity="0"/></radialGradient>'+
 '<radialGradient id="light"><stop stop-color="#fff8d7" stop-opacity=".95"/><stop offset="18%" stop-color="#ffd588" stop-opacity=".6"/><stop offset="100%" stop-color="#ff9b32" stop-opacity="0"/></radialGradient>'+
 '<radialGradient id="ruby" cx="27%" cy="20%" r="85%"><stop stop-color="#ffddd0"/><stop offset="17%" stop-color="#ff6f63"/><stop offset="40%" stop-color="#cb1931"/><stop offset="75%" stop-color="#72051c"/><stop offset="93%" stop-color="#390417"/><stop offset="100%" stop-color="#c14638"/></radialGradient>'+
 '<radialGradient id="goldBall" cx="27%" cy="20%" r="85%"><stop stop-color="#fffde8"/><stop offset="22%" stop-color="#ffd273"/><stop offset="55%" stop-color="#b67823"/><stop offset="88%" stop-color="#623112"/><stop offset="100%" stop-color="#e1af55"/></radialGradient>'+
 '<linearGradient id="gold" x2="0%" y2="100%"><stop stop-color="#fff7d0"/><stop offset="23%" stop-color="#f8cf73"/><stop offset="48%" stop-color="#a96c24"/><stop offset="61%" stop-color="#ffe7a1"/><stop offset="84%" stop-color="#d59c43"/><stop offset="100%" stop-color="#714016"/></linearGradient>'+
 '<linearGradient id="goldText" x2="0%" y2="100%"><stop stop-color="#fff6ce"/><stop offset="42%" stop-color="#f7cd6b"/><stop offset="70%" stop-color="#c58b32"/><stop offset="100%" stop-color="#ffde8e"/></linearGradient>'+
 '<linearGradient id="gift" x2="100%" y2="100%"><stop stop-color="#d83b40"/><stop offset="100%" stop-color="#72061c"/></linearGradient>'+
 '<linearGradient id="snow" x2="0%" y2="100%"><stop stop-color="#fff8eb"/><stop offset="100%" stop-color="#d9bcb1"/></linearGradient>'+
 '<radialGradient id="shadow"><stop stop-color="#24000a" stop-opacity=".8"/><stop offset="100%" stop-color="#24000a" stop-opacity="0"/></radialGradient></defs>';
 const glow=(x,y,s,op=1)=>dot(x,y,s,"url(#light)",op);
 const flare=(x,y,s)=>{glow(x,y,s*4,.8);path("M"+x+" "+(y-s)+" Q"+(x+s*.12)+" "+(y-s*.12)+" "+(x+s)+" "+y+" Q"+(x+s*.12)+" "+(y+s*.12)+" "+x+" "+(y+s)+" Q"+(x-s*.12)+" "+(y+s*.12)+" "+(x-s)+" "+y+" Q"+(x-s*.12)+" "+(y-s*.12)+" "+x+" "+(y-s)+"Z","#fff8dc");};
 function branch(x,y,len,ang){
  add('<g transform="translate('+x+' '+y+') rotate('+ang+')">');
  path("M0 0 Q"+(len*.5)+" -7 "+len+" 0","none","#3f3923",5);
  for(let j=0;j<Math.floor(len/3);j++){
   const t=j/(len/3),px=t*len,py=-7*Math.sin(t*Math.PI),l=(15+30*Math.sin(t*Math.PI))*(.75+rnd()*.5);
   for(const sign of [-1,1]){
    const dx=12+rnd()*15,dy=sign*l;
    path("M"+n(px)+" "+n(py)+" Q"+n(px+dx*.55)+" "+n(py+dy*.3)+" "+n(px+dx)+" "+n(py+dy),"none",["#123a24","#24572c","#47763d","#769054"][Math.floor(rnd()*4)],.7+rnd()*.9,.94);
    if(j%7===0)path("M"+n(px+dx*.75)+" "+n(py+dy*.72)+" l"+n(dx*.25)+" "+n(dy*.28),"none","#f1e8d5",1.2,.65);
   }
  }
  for(let j=1;j<5;j++){const x=len*j/5,y=j%2?15:-13;glow(x,y,17,.8);dot(x,y,2.4,"#fff3c9");}
  add('</g>');
 }
 function bauble(x,y,r,kind=0){
  const id="clip"+Math.round(x)+"_"+Math.round(y);
  path("M"+x+" "+(y-r-160)+" V"+(y-r-5),"none","#e0b16a",1.6,.7);
  rect(x-r*.16,y-r-9,r*.32,15,"url(#gold)",3);
  ellipse(x,y+r*.94,r*.9,r*.18,"url(#shadow)");
  dot(x,y,r,kind?"url(#goldBall)":"url(#ruby)");
  add('<clipPath id="'+id+'"><circle cx="'+x+'" cy="'+y+'" r="'+r+'"/></clipPath><g clip-path="url(#'+id+')">');
  if(!kind){
   for(let j=-3;j<=3;j++){
    const k=j*r*.43;
    const d="M"+(x-r*1.6)+" "+(y+k+r*.95)+" C"+(x-r*.48)+" "+(y+k+r*.85)+" "+(x+r*.49)+" "+(y+k-r*.85)+" "+(x+r*1.6)+" "+(y+k-r*.95);
    path(d,"none","#5d290d",r*.092,.85);path(d,"none","url(#gold)",r*.071);path(d,"none","#ffe8a2",r*.012,.85);
   }
  }
  for(let j=0;j<Math.floor(r*3);j++){const u=x+(rnd()*2-1)*r,v=y+(rnd()*2-1)*r;dot(u,v,.3+rnd()*1.1,"#fff0ba",.12+rnd()*.34);}
  path("M"+n(x-r*.75)+" "+n(y-r*.32)+" Q"+n(x-r*.59)+" "+n(y-r*.74)+" "+n(x-r*.17)+" "+n(y-r*.83),"none","#fff8e8",r*.025,.73);
  ellipse(x-r*.35,y-r*.43,r*.31,r*.19,"url(#light)",.56);
  add('</g>');flare(x+r*.56,y-r*.55,r*.05);
 }
 function gift(x,y,w,h){
  const d=w*.22;
  ellipse(x+w*.6,y+h+6,w*.8,25,"url(#shadow)");
  path("M"+x+" "+y+" l"+d+" "+(-d*.5)+" h"+w+" l"+(-d)+" "+(d*.5)+"Z","#d65b58");
  path("M"+(x+w)+" "+y+" l"+d+" "+(-d*.5)+" v"+h+" l"+(-d)+" "+(d*.5)+"Z","#790b20");
  rect(x,y,w,h,"url(#gift)",2);
  for(let j=0;j<220;j++)dot(x+rnd()*w,y+rnd()*h,.35+rnd(), "#ffc8ad",.11+rnd()*.18);
  rect(x+w*.43,y,w*.14,h,"url(#gold)");
  rect(x,y+h*.36,w,h*.12,"url(#gold)");
  const cx=x+w*.5;
  path("M"+cx+" "+y+" C"+(cx-w*.72)+" "+(y-110)+" "+(cx-w*.8)+" "+(y-14)+" "+cx+" "+y+" C"+(cx+w*.72)+" "+(y-110)+" "+(cx+w*.8)+" "+(y-14)+" "+cx+" "+y,"url(#gold)","#ae752d",1.4);
  path("M"+cx+" "+y+" Q"+(cx-w*.2)+" "+(y+40)+" "+(cx-w*.45)+" "+(y+85)+" L"+(cx-w*.25)+" "+(y+72)+" Q"+cx+" "+(y+31)+" "+cx+" "+y+" Q"+(cx+w*.2)+" "+(y+40)+" "+(cx+w*.45)+" "+(y+85)+" L"+(cx+w*.25)+" "+(y+72)+" Q"+cx+" "+(y+31)+" "+cx+" "+y,"url(#gold)");
  ellipse(cx,y,12,9,"url(#gold)");flare(cx,y,7);
 }
 function candy(x,y){
  const d="M"+x+" "+(y+190)+" V"+(y+55)+" C"+x+" "+(y-12)+" "+(x+95)+" "+(y-12)+" "+(x+95)+" "+(y+48);
  path(d,"none","#690e20",33);path(d,"none","#fff1dc",27);
  add('<path d="'+d+'" fill="none" stroke="#c82231" stroke-width="27" stroke-dasharray="16 22"/>');
  path("M"+(x-8)+" "+(y+180)+" V"+(y+60),"none","#fff",3,.4);
 }
 function background(x,y,w,h){
  rect(x,y,w,h,"url(#red)");
  for(let j=0;j<95;j++){const xx=x+rnd()*w,yy=y+rnd()*h,s=2+rnd()*20;glow(xx,yy,s,.08+rnd()*.24);}
  for(let j=0;j<120;j++)dot(x+rnd()*w,y+rnd()*h,.3+rnd()*1.5,"#fff0c7",.12+rnd()*.55);
 }
 if(top){
  background(576,0,768,432);
  ellipse(960,192,295,170,"url(#ivory)");
  for(let j=0;j<5;j++){branch(575,8+j*12,150+j*22,12+j*10);branch(1345,8+j*12,150+j*22,168-j*10);}
  bauble(670,141,38);bauble(1251,103,25,1);
  path("M576 390 C710 310 746 455 960 390 S1210 325 1344 380","none","url(#gold)",15);
  pushLogo();
  function pushLogo(){add('<image x="730" y="51" width="460" height="278" xlink:href="data:image/png;base64,'+logo+'" preserveAspectRatio="xMidYMid meet"/>');}
  txt(960,361,c[3],19,{spacing:3,fill:"#fff0ce"});
  flare(697,363,8);flare(1234,363,8);
 }else{
  background(0,456,1920,810);
  // Foliage, snow, ornaments and ribbons are one uninterrupted mural.
  for(let j=0;j<9;j++){
   branch(-20+j*30,454+j*5,230+j*13,12+j*8);
   branch(1940-j*30,454+j*5,230+j*13,168-j*8);
  }
  bauble(245,831,205);bauble(384,1101,68,1);
  candy(1711,815);gift(1508,990,275,206);
  for(let j=0;j<6;j++){branch(-10,1160+j*8,150+j*17,-22+j*9);branch(1930,1160+j*8,150+j*17,202-j*9);}
  path("M0 1232 Q100 1192 232 1221 T480 1230 T720 1229 T960 1238 T1200 1228 T1440 1232 T1680 1219 T1920 1232 V1266 H0Z","url(#snow)");
  for(let j=0;j<400;j++){const x=rnd()*1920,y=1190+rnd()*76;dot(x,y,.35+rnd()*1.8,"#fff8ef",.18+rnd()*.55);}
  // Keep every word clear of the actual vertical/horizontal bezels.
  // Each column carries a complete word; together they read as a headline.
  txt(720,635,"Feliz",139,{serif:true,italic:true,fill:"#5e1018"});
  txt(720,630,"Feliz",139,{serif:true,italic:true});
  txt(1200,635,"Natal",119,{serif:true,fill:"#5e1018"});
  txt(1200,630,"Natal",119,{serif:true,fill:"url(#goldText)"});
  path("M520 677 Q720 641 920 677 M1000 677 Q1200 641 1400 677","none","url(#gold)",3);
  flare(720,677,7);flare(1200,677,7);
  const phrases=phase===0?[["Que a magia","do Natal"],["conecte você","ao que importa."]]:phase===1?[["Que a alegria","nos aproxime"],["e ilumine","o futuro."]]:[["Obrigado por","fazer parte"],["da nossa","história."]];
  for(let col=0;col<2;col++){
   const x=720+col*480;
   txt(x,837,phrases[col][0],46,{weight:600});
   txt(x,903,phrases[col][1],48,{fill:"#ffe4a7"});
   txt(x,1125,col===0?"Mega IP":"Connect",56,{weight:600,fill:"#fff5dd"});
   path("M"+(x-116)+" 1150 H"+(x+116),"none","url(#gold)",1.8);
   flare(x,1150,5);
  }
  for(const [x,y,s] of [[104,600,6],[399,719,9],[550,489,7],[1370,712,7],[1600,574,8],[1790,965,8],[489,1163,7]])flare(x,y,s);
 }
 return '<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" width="'+(top?3840:1920)+'" height="'+(top?2160:1080)+'" viewBox="'+bounds.join(" ")+'">'+defs+a.join("")+'</svg>';
};
