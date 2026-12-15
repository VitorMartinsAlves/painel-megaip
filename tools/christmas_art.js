"use strict";
// Procedural artwork rendered on the build host, not the display computer.
// The exact stored Mega IP artwork is used as an image, without recoloring.
const E=s=>String(s).replace(/&/g,"&amp;").replace(/</g,"&lt;").replace(/>/g,"&gt;").replace(/"/g,"&quot;");
const f=n=>Number(n.toFixed(2));
const P=[4,8,9,6,5,10,7,12,3,2,11,13];
const bounds=p=>p===1?[576,0,768,432]:[(P.indexOf(p)%4)*480,456+Math.floor(P.indexOf(p)/4)*270,480,270];
function art(panel,act,logo){
 let a=[];
 const push=s=>a.push(s),circle=(x,y,r,fill,op=1)=>push('<circle cx="'+f(x)+'" cy="'+f(y)+'" r="'+f(r)+'" fill="'+fill+'" opacity="'+op+'"/>');
 const rect=(x,y,w,h,fill,rx=0)=>push('<rect x="'+f(x)+'" y="'+f(y)+'" width="'+f(w)+'" height="'+f(h)+'" rx="'+rx+'" fill="'+fill+'"/>');
 const line=(x,y,x2,y2,stroke,w,op=1)=>push('<path d="M'+f(x)+' '+f(y)+'L'+f(x2)+' '+f(y2)+'" fill="none" stroke="'+stroke+'" stroke-width="'+w+'" opacity="'+op+'" stroke-linecap="round"/>');
 const path=(d,fill="none",stroke="none",w=1,op=1)=>push('<path d="'+d+'" fill="'+fill+'" stroke="'+stroke+'" stroke-width="'+w+'" opacity="'+op+'" stroke-linecap="round" stroke-linejoin="round"/>');
 const glow=(x,y,r,op=1)=>circle(x,y,r,"url(#light)",op);
 const text=(x,y,value,size,opts={})=>{
   const {color="url(#goldText)",serif=true,spacing=0,weight=700,opacity=1}=opts;
   const family=serif?"DejaVu Serif":"DejaVu Sans";
   // Every line is contained in one physical panel, with space for bezels.
   const est=value.length*size*(serif?.62:.60)+Math.max(0,value.length-1)*spacing;
   const scale=Math.min(1,424/Math.max(1,est));
   push('<text x="'+x+'" y="'+y+'" fill="'+color+'" opacity="'+opacity+'" text-anchor="middle" font-family="'+family+'" font-size="'+f(size*scale)+'" font-weight="'+weight+'" letter-spacing="'+spacing+'">'+E(value)+'</text>');
 };
 let seed=314159; // fixed stars and foliage across all cuts; no visual popping
 const random=()=>{seed=(Math.imul(seed,1664525)+1013904223)>>>0;return seed/4294967296};
 const star=(x,y,r,op=1)=>{
   glow(x,y,r*3.2,op*.5);
   path("M"+f(x)+" "+f(y-r)+" Q"+f(x+r*.13)+" "+f(y-r*.13)+" "+f(x+r)+" "+f(y)+" Q"+f(x+r*.13)+" "+f(y+r*.13)+" "+f(x)+" "+f(y+r)+" Q"+f(x-r*.13)+" "+f(y+r*.13)+" "+f(x-r)+" "+f(y)+" Q"+f(x-r*.13)+" "+f(y-r*.13)+" "+f(x)+" "+f(y-r)+"Z","#fff3cb","none",1,op);
 };
 const ornament=(x,y,r,red=false)=>{
   line(x,y-r-64,x,y-r,"#c8a45d",1.2,.8);
   rect(x-r*.23,y-r-5,r*.46,8,"url(#metal)",2);
   glow(x,y,r*2.2,.23);
   circle(x,y,r,red?"url(#redBall)":"url(#metal)");
   path("M"+f(x-r*.77)+" "+f(y-r*.14)+" Q"+f(x-r*.58)+" "+f(y-r*.75)+" "+f(x-r*.04)+" "+f(y-r*.78),"none","#fff6dc",2.6,.75);
   path("M"+f(x-r*.9)+" "+f(y+r*.28)+" Q"+f(x)+" "+f(y+r*.62)+" "+f(x+r*.9)+" "+f(y+r*.28),"none","#fff0b8",1.3,.46);
   star(x+r*.62,y-r*.52,r*.18,.9);
 };
 const branch=(x,y,dx,dy,scale=1)=>{
   line(x,y,x+dx,y+dy,"#4d7355",2.2*scale,.85);
   const length=Math.sqrt(dx*dx+dy*dy),nx=-dy/length,ny=dx/length;
   for(let j=1;j<18;j++){
    const t=j/19,bx=x+dx*t,by=y+dy*t;
    for(const side of [-1,1]){
     const len=(10+random()*18)*(1-t*.6)*scale;
     const ex=bx+nx*side*len-dx/length*len*.45,ey=by+ny*side*len-dy/length*len*.45;
     line(bx,by,ex,ey,["#164f37","#237b4e","#43815a","#6b9b66"][Math.floor(random()*4)],.9+random()*.55,.85);
    }
   }
 };
 const jewel=(x,y,r,kind=0)=>{
   // A shaded sphere, two reflected softboxes, engraved meridians and a metal cap.
   const color=["url(#ruby)","url(#goldSphere)","url(#emerald)"][kind];
   push('<ellipse cx="'+x+'" cy="'+f(y+r*1.19)+'" rx="'+f(r*.85)+'" ry="'+f(r*.12)+'" fill="url(#shadow)"/>');
   line(x,y-r-115,x,y-r-8,"#d6b576",1.4,.78);
   rect(x-r*.19,y-r-8,r*.38,12,"url(#metal)",3);
   circle(x,y,r,color);
   circle(x-r*.33,y-r*.37,r*.52,"url(#reflection)",.78);
   path("M"+f(x-r*.88)+" "+f(y-r*.12)+" Q"+x+" "+f(y+r*.6)+" "+f(x+r*.88)+" "+f(y-r*.12),"none","#f5d68c",1.6,.63);
   path("M"+f(x-r*.83)+" "+f(y+r*.25)+" Q"+x+" "+f(y+r*.84)+" "+f(x+r*.83)+" "+f(y+r*.25),"none","#f5d68c",1.1,.45);
   path("M"+x+" "+f(y-r*.93)+" C"+f(x-r*.57)+" "+f(y-r*.55)+" "+f(x-r*.57)+" "+f(y+r*.55)+" "+x+" "+f(y+r*.93),"none","#ffe1a3",1.1,.38);
   path("M"+f(x-r*.73)+" "+f(y-r*.28)+" Q"+f(x-r*.64)+" "+f(y-r*.65)+" "+f(x-r*.21)+" "+f(y-r*.8),"none","#fff4d5",3,.82);
   star(x+r*.57,y-r*.62,8,.85);
 };
 const pedestal=(x,y,w)=>{
   push('<ellipse cx="'+x+'" cy="'+(y+23)+'" rx="'+w+'" ry="27" fill="url(#shadow)"/>');
   path("M"+(x-w)+" "+y+" A"+w+" 24 0 0 0 "+(x+w)+" "+y+" L"+(x+w)+" "+(y+14)+" A"+w+" 24 0 0 1 "+(x-w)+" "+(y+14)+"Z","url(#plinthSide)");
   push('<ellipse cx="'+x+'" cy="'+y+'" rx="'+w+'" ry="24" fill="url(#plinthTop)" stroke="#bf9957" stroke-width="1.2"/>');
   push('<ellipse cx="'+x+'" cy="'+y+'" rx="'+(w-10)+'" ry="19" fill="none" stroke="#f1d291" stroke-opacity=".35"/>');
 };
 const sculptedTree=(x,y)=>{
   glow(x,y+97,210,.55);
   pedestal(x,y+185,122);
   // Back-to-front tapered, curved, shaded tiers: the light is painted, not calculated by the player.
   for(let j=8;j>=0;j--){
     const yy=y+7+j*17,w=15+j*12,h=37+j*1.6;
     const d="M"+x+" "+yy+" C"+f(x-w*.26)+" "+f(yy+h*.38)+" "+f(x-w*.82)+" "+f(yy+h*.75)+" "+f(x-w)+" "+f(yy+h)+" Q"+x+" "+f(yy+h+20)+" "+f(x+w)+" "+f(yy+h)+" C"+f(x+w*.82)+" "+f(yy+h*.75)+" "+f(x+w*.26)+" "+f(yy+h*.38)+" "+x+" "+yy+"Z";
     path(d,"url(#treeFacet)","#164f40",.7);
     path("M"+f(x-w)+" "+f(yy+h)+" Q"+x+" "+f(yy+h+20)+" "+f(x+w)+" "+f(yy+h),"none","#a1c69a",1.4,.44);
   }
   // A helix alternates illuminated front arcs and dark back arcs.
   for(let j=0;j<5;j++){
     const yy=y+27+j*28,w=24+j*18;
     path("M"+(x+w)+" "+(yy+9)+" Q"+x+" "+(yy-19)+" "+(x-w)+" "+(yy+6),"none","#71552a",2,.67);
     path("M"+(x-w)+" "+(yy+6)+" Q"+(x-8)+" "+(yy+38)+" "+(x+w)+" "+(yy+9),"none","#8e5c27",5,.85);
     path("M"+(x-w)+" "+(yy+5)+" Q"+(x-8)+" "+(yy+34)+" "+(x+w)+" "+(yy+8),"none","#f8d68d",2.3,.95);
   }
   for(let i=0;i<34;i++){
     const yy=y+29+random()*147,w=(yy-y)*.53,xx=x+(random()*2-1)*w,r=2+random()*4;
     circle(xx,yy,r,i%4===0?"url(#ruby)":"url(#goldSphere)");
     if(i%3===0)glow(xx,yy,10,.65);
   }
   const pts=Array.from({length:10},(_,i)=>{const angle=-Math.PI/2+i*Math.PI/5,r=i%2?7:18;return f(x+Math.cos(angle)*r)+","+f(y+Math.sin(angle)*r-2)}).join(" ");
   glow(x,y,50,.75);push('<polygon points="'+pts+'" fill="url(#metal)" stroke="#ffedbb" stroke-width=".8"/>');
 };
 const tree=(x,y)=>{
   // Dense branches, layered light, and a thin ribbon instead of flat triangles.
   glow(x,y+102,210,.34);
   line(x,y+105,x,y+186,"#966742",8,.85);
   for(let j=0;j<9;j++){
     const yy=y+12+j*18,w=18+j*11.5;
     for(let k=0;k<4;k++){
       const off=k*3.4;
       branch(x,yy+off,-w*(.72+k*.09),18+k*2,.76);
       branch(x,yy+off,w*(.72+k*.09),18+k*2,.76);
     }
   }
   path("M"+(x-18)+" "+(y+22)+" C"+(x+105)+" "+(y+47)+" "+(x-90)+" "+(y+80)+" "+(x+56)+" "+(y+100)+" S"+(x-101)+" "+(y+132)+" "+(x+100)+" "+(y+164),"none","#ffe3a1",1.8,.9);
   for(let i=0;i<24;i++){
    const yy=y+22+random()*150,w=(yy-y)*.57,xx=x+(random()*2-1)*w;
    circle(xx,yy,2+random()*2,i%4===0?"url(#redBall)":"url(#metal)");
    if(i%3===0)glow(xx,yy,12,.6);
   }
   star(x,y-3,14);
   path("M"+(x-118)+" "+(y+192)+" Q"+x+" "+(y+178)+" "+(x+118)+" "+(y+192),"none","#c4a165",1,.65);
 };
 const gift=(x,y,w,h,red=false)=>{
   const depth=w*.22;
   path("M"+x+" "+y+"L"+(x+depth)+" "+(y-depth*.55)+"L"+(x+w+depth)+" "+(y-depth*.55)+"L"+(x+w)+" "+y+"Z",red?"#a7323c":"#487955");
   path("M"+(x+w)+" "+y+"L"+(x+w+depth)+" "+(y-depth*.55)+"L"+(x+w+depth)+" "+(y+h-depth*.55)+"L"+(x+w)+" "+(y+h)+"Z",red?"#581522":"#173e29");
   rect(x,y,w,h,red?"url(#redGift)":"url(#greenGift)",2);
   rect(x+w*.44,y,w*.13,h,"url(#metal)");
   rect(x,y+h*.36,w,h*.13,"url(#metal)");
   path("M"+(x+w*.5)+" "+y+" C"+(x+w*.13)+" "+(y-38)+" "+(x+w*.08)+" "+(y-3)+" "+(x+w*.5)+" "+y+" C"+(x+w*.9)+" "+(y-42)+" "+(x+w*.98)+" "+(y-3)+" "+(x+w*.5)+" "+y,"none","#f2cd7c",5,.96);
   star(x+w*.5,y,6,.8);
 };
 const defs='<defs>'+
 '<radialGradient id="ruby" cx=".28" cy=".20" r=".83"><stop stop-color="#ffddce"/><stop offset=".20" stop-color="#d94749"/><stop offset=".48" stop-color="#8c142d"/><stop offset=".82" stop-color="#3d071c"/><stop offset="1" stop-color="#b44c53"/></radialGradient>'+
 '<radialGradient id="goldSphere" cx=".27" cy=".18" r=".86"><stop stop-color="#fffde2"/><stop offset=".24" stop-color="#f3cb70"/><stop offset=".53" stop-color="#a76c24"/><stop offset=".84" stop-color="#503017"/><stop offset="1" stop-color="#d6a54b"/></radialGradient>'+
 '<radialGradient id="emerald" cx=".27" cy=".18" r=".86"><stop stop-color="#c1f2c0"/><stop offset=".27" stop-color="#46956b"/><stop offset=".64" stop-color="#0c493d"/><stop offset=".86" stop-color="#03231f"/><stop offset="1" stop-color="#3d8866"/></radialGradient>'+
 '<radialGradient id="reflection"><stop stop-color="#fffdf0" stop-opacity=".63"/><stop offset="1" stop-color="#fffdf0" stop-opacity="0"/></radialGradient>'+
 '<radialGradient id="shadow"><stop stop-color="#000" stop-opacity=".68"/><stop offset="1" stop-color="#000" stop-opacity="0"/></radialGradient>'+
 '<linearGradient id="treeFacet"><stop stop-color="#052820"/><stop offset=".22" stop-color="#236a48"/><stop offset=".43" stop-color="#6caa75"/><stop offset=".64" stop-color="#205a43"/><stop offset=".86" stop-color="#07382e"/><stop offset="1" stop-color="#0b241e"/></linearGradient>'+
 '<linearGradient id="plinthTop" x2="0" y2="1"><stop stop-color="#52664a"/><stop offset="1" stop-color="#152c24"/></linearGradient>'+
 '<linearGradient id="plinthSide"><stop stop-color="#0a1713"/><stop offset=".4" stop-color="#8c6b3d"/><stop offset=".7" stop-color="#473926"/><stop offset="1" stop-color="#0a1713"/></linearGradient>'+
 '<radialGradient id="halo"><stop stop-color="#d4ae67" stop-opacity=".25"/><stop offset=".65" stop-color="#937236" stop-opacity=".08"/><stop offset="1" stop-color="#937236" stop-opacity="0"/></radialGradient>'+
 '<linearGradient id="mountain" x2="0" y2="1"><stop stop-color="#235b50"/><stop offset="1" stop-color="#061f1a"/></linearGradient>'+
 '<linearGradient id="bg" x1="0" y1="0" x2="1" y2="1"><stop stop-color="#020a09"/><stop offset=".52" stop-color="#0b3125"/><stop offset="1" stop-color="#020d0b"/></linearGradient>'+
 '<radialGradient id="forest"><stop stop-color="#377e4c" stop-opacity=".48"/><stop offset=".5" stop-color="#105034" stop-opacity=".25"/><stop offset="1" stop-color="#03140d" stop-opacity="0"/></radialGradient>'+
 '<radialGradient id="light"><stop stop-color="#ffe4a4" stop-opacity=".78"/><stop offset=".16" stop-color="#efb858" stop-opacity=".37"/><stop offset="1" stop-color="#ad7022" stop-opacity="0"/></radialGradient>'+
 '<linearGradient id="metal" x1="0" y1="0" x2="1" y2="1"><stop stop-color="#6d4319"/><stop offset=".24" stop-color="#d7a54a"/><stop offset=".45" stop-color="#fff2b8"/><stop offset=".63" stop-color="#b47b2b"/><stop offset=".84" stop-color="#f4d28a"/><stop offset="1" stop-color="#745123"/></linearGradient>'+
 '<linearGradient id="goldText" x1="0" y1="0" x2="0" y2="1"><stop stop-color="#fff7d8"/><stop offset=".35" stop-color="#ffe8a7"/><stop offset="1" stop-color="#cf9950"/></linearGradient>'+
 '<radialGradient id="redBall" cx=".32" cy=".24"><stop stop-color="#ffb29a"/><stop offset=".35" stop-color="#ae3642"/><stop offset="1" stop-color="#440b17"/></radialGradient>'+
 '<linearGradient id="redGift" x1="0" y1="0" x2="1" y2="1"><stop stop-color="#b33c4b"/><stop offset="1" stop-color="#551626"/></linearGradient>'+
 '<linearGradient id="greenGift" x1="0" y1="0" x2="1" y2="1"><stop stop-color="#48845e"/><stop offset="1" stop-color="#173e29"/></linearGradient>'+
 '</defs>';
 rect(0,0,1920,1266,"url(#bg)");
 push('<ellipse cx="960" cy="870" rx="900" ry="640" fill="url(#forest)"/>');
 push('<ellipse cx="960" cy="200" rx="475" ry="280" fill="url(#forest)"/>');
 // Atmospheric depth: distant mountain silhouettes, illuminated horizon and scattered bokeh.
 for(let row=0;row<3;row++){
   const base=775+row*205;
   path("M0 "+(base+50)+" L0 "+base+" Q130 "+(base-78)+" 280 "+(base-26)+" T550 "+(base-24)+" T830 "+(base-38)+" T1100 "+(base-15)+" T1440 "+(base-68)+" T1920 "+(base-7)+" L1920 "+(base+135)+" L0 "+(base+135)+"Z","url(#mountain)","none",1,.32+row*.09);
 }
 for(let i=0;i<42;i++){
   const x=random()*1920,y=450+random()*810,r=8+random()*34;
   circle(x,y,r,"url(#halo)",.36+random()*.34);
 }
 // Continuous, subtle star field and luminous sweeping lines behind the text.
 for(let i=0;i<210;i++){let x=random()*1920,y=random()*1266,r=.5+random()*2.8;circle(x,y,r,i%4===0?"#f0c77d":"#f5f0dc",.12+random()*.43);if(i%23===0)glow(x,y,22+random()*30,.2);}
 for(let i=0;i<4;i++){
   path("M-100 "+(650+i*18)+" C420 "+(355+i*33)+" 1180 "+(1050-i*42)+" 2020 "+(552+i*26),"none","#d3ae66",i===1?1.7:.6,.15+i*.065);
   path("M-120 "+(1185+i*10)+" C430 "+(1390-i*32)+" 1430 "+(880+i*39)+" 2050 "+(1115+i*20),"none","#e9c580",i===1?1.8:.6,.16+i*.055);
 }
 // Top screen: brand art and a restrained frame, separate from the lower wall.
 rect(602,18,716,396,"#071a13",18);
 glow(960,204,330,.52);
 for(let j=0;j<3;j++)push('<ellipse cx="960" cy="204" rx="'+(325-j*20)+'" ry="'+(176-j*12)+'" fill="none" stroke="#b99552" stroke-width="'+(j===0?1.5:.7)+'" stroke-opacity="'+(.22+j*.08)+'"/>');
 push('<rect x="602" y="18" width="716" height="396" rx="18" fill="url(#forest)" stroke="#a98543" stroke-width="1.5"/>');
 push('<rect x="612" y="28" width="696" height="376" rx="13" fill="none" stroke="#d2ad66" stroke-opacity=".38"/>');
 for(const x of [636,1284]){
   branch(x,40,x<960?118:-118,38,1);branch(x,40,x<960?56:-56,104,.85);
   ornament(x,143,20);
 }
 // Exact logo asset; use its original aspect ratio 195:118.
 push('<image x="699" y="45" width="522" height="316" xlink:href="data:image/png;base64,'+logo+'" preserveAspectRatio="xMidYMid meet"/>');
 text(960,385,act===2?"OBRIGADO PELA CONFIANÇA":"CONEXÕES QUE ILUMINAM",18,{serif:false,spacing:2.2});
 // Main wall decorations keep each physical row useful at viewing distance.
 for(const x of [60,1860]){
   const sign=x<960?1:-1;
   for(let i=0;i<6;i++){branch(x-sign*35,462+i*9,sign*(185-i*14),70+i*7,.92);branch(x-sign*35,462+i*9,sign*(52+i*7),130-i*9,.75);}
 }
 // Three camera-like cuts, with the same visual anchors and different foreground sculptures.
 const palettes=[[0,1],[1,2],[2,0]];
 const [left,right]=palettes[act]||palettes[1];
 jewel(155,577,act===0?88:71,left);jewel(328,608,act===0?52:62,right);
 jewel(1592,608,act===0?52:62,left);jewel(1765,577,act===0?88:71,right);
 for(const x of [240,1680]){
   glow(x,858,177,.32);
   if(act===0){tree(x,758);pedestal(x,950,116);}
   else {sculptedTree(x,758);}
 }
 for(const x of [84,1836]){star(x,764,11,.8);star(x,950,10,.75);}
 glow(220,1170,154,.45);glow(1700,1170,154,.45);
 for(const x of [240,1680])pedestal(x,1210,158);
 gift(82,1102,act===2?135:115,100,true);gift(232,1131,116,80,false);
 gift(1538,1131,116,80,false);gift(1695,1102,act===2?135:115,100,true);
 jewel(193,1070,32,1);jewel(1727,1070,32,1);
 for(const x of [34,1886])for(let i=0;i<5;i++)branch(x,1245-i*7,(x<960?1:-1)*(130-i*12),-20-i*4,.75);
 // Center cells use a single, readable hierarchy and three distinct acts.
 const acts=[
  [["A MAGIA","DO NATAL"],["começa com","boas conexões"],["Juntos,","vamos mais longe"]],
  [["FELIZ","NATAL"],["Que a alegria","nos aproxime"],["Paz, saúde","e boas festas!"]],
  [["MUITO","OBRIGADO"],["Por fazer parte","da nossa história"],["Conte com","a Mega IP"]]
 ];
 const words=acts[act]||acts[1];
 for(let col=0;col<2;col++){
   const x=720+480*col;
   // Embossed lettering and nested Art Deco frames respect the actual bezels.
   for(const cy of [591,861,1131]){
     push('<rect x="'+(x-213)+'" y="'+(cy-110)+'" width="426" height="220" rx="18" fill="url(#halo)" stroke="#c5a262" stroke-opacity=".28"/>');
     for(const side of [-1,1]){
       path("M"+(x+side*196)+" "+(cy-92)+" l"+(-side*25)+" 0 m"+(side*25)+" 0 v25","none","#d9b977",1.3,.68);
       path("M"+(x+side*196)+" "+(cy+92)+" l"+(-side*25)+" 0 m"+(side*25)+" 0 v-25","none","#d9b977",1.3,.68);
     }
   }
   glow(x,595,190,.18);
   text(x+2,616,words[0][col],act===1?126:86,{spacing:1,color:"#21160d"});
   text(x,612,words[0][col],act===1?126:86,{spacing:1});
   line(x-152,651,x+152,651,"#d3ad66",1.1,.72);
   star(x,651,9,.9);
   text(x,870,words[1][col],54,{color:"#fff3d8",weight:700});
   text(x,1133,words[2][col],51,{color:"url(#goldText)"});
   line(x-108,1171,x+108,1171,"#a98b52",.9,.65);
 }
 for(const [x,y] of [[492,480],[1428,480],[492,747],[1428,747],[492,1003],[1428,1003]])star(x,y,7,.8);
 // Fibre-optic rails aligned with the native player's bounded motion strip on every screen.
 for(const [left,top,w,h] of [bounds(1),...P.map(bounds)]){
   const yy=top+h-h/64;
   line(left+18,yy,left+w-18,yy,"#927044",.9,.65);
   for(let j=1;j<8;j++)circle(left+w*j/8,yy,1.25,"#f5d69b",.54);
 }
 const [x,y,w,h]=bounds(panel);
 const width=panel===1?3840:1920,height=panel===1?2160:1080;
 return '<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" viewBox="'+[x,y,w,h].join(" ")+'" width="'+width+'" height="'+height+'">'+defs+a.join("")+'</svg>';
}
module.exports=art;
