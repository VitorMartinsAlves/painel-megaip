"use strict";
// Original winter theatre composition. Physical coordinates are only used
// for cropping; every screen is deliberately composed as a complete shot.
const order=[4,8,9,6,5,10,7,12,3,2,11,13];
const acts=[
 {bg:"#071c2c",accent:"#9ddce4",words:["A magia","começa aqui","É tempo de","estar perto","Conexões que","transformam"]},
 {bg:"#102c29",accent:"#f9d794",words:["FELIZ","NATAL","Que a alegria","nos conecte","Paz e amor","Boas festas!"]},
 {bg:"#23192e",accent:"#edbcac",words:["Juntos,","mais longe","Obrigado por","fazer parte","O futuro","nos conecta"]}
];
const r=n=>Number(n.toFixed(2));
module.exports=function(panel,phase,logo){
 const a=acts[phase],i=order.indexOf(panel);
 if(!a||(i<0&&panel!==1))throw Error("Unknown Christmas shot");
 const W=panel===1?768:480,H=panel===1?432:270,X=panel===1?576:i%4*480,Y=panel===1?0:456+Math.floor(i/4)*270;
 const b=[],push=s=>b.push(s),path=(d,fill="none",stroke="none",sw=1,op=1)=>push('<path d="'+d+'" fill="'+fill+'" stroke="'+stroke+'" stroke-width="'+sw+'" opacity="'+op+'" stroke-linecap="round" stroke-linejoin="round"/>');
 const rect=(x,y,w,h,fill,op=1,rx=0)=>push('<rect x="'+r(x)+'" y="'+r(y)+'" width="'+r(w)+'" height="'+r(h)+'" fill="'+fill+'" opacity="'+op+'" rx="'+rx+'"/>');
 const ellipse=(x,y,rx,ry,fill,op=1,stroke="none",sw=1)=>push('<ellipse cx="'+r(x)+'" cy="'+r(y)+'" rx="'+r(rx)+'" ry="'+r(ry)+'" fill="'+fill+'" opacity="'+op+'" stroke="'+stroke+'" stroke-width="'+sw+'"/>');
 const circle=(x,y,rr,fill,op=1,stroke="none",sw=1)=>ellipse(x,y,rr,rr,fill,op,stroke,sw);
 const glow=(x,y,rr,op=1)=>circle(x,y,rr,"url(#glow)",op);
 const star=(x,y,s)=>{glow(x,y,s*4,.6);path("M"+x+" "+(y-s)+" Q"+(x+s*.16)+" "+(y-s*.16)+" "+(x+s)+" "+y+" Q"+(x+s*.16)+" "+(y+s*.16)+" "+x+" "+(y+s)+" Q"+(x-s*.16)+" "+(y+s*.16)+" "+(x-s)+" "+y+" Q"+(x-s*.16)+" "+(y-s*.16)+" "+x+" "+(y-s)+"Z","#fff5d8");};
 const text=(x,y,s,size,serif=false,color="#fbf2e1",weight=600,spacing=0)=>push('<text x="'+x+'" y="'+y+'" fill="'+color+'" text-anchor="middle" font-family="DejaVu '+(serif?"Serif":"Sans")+'" font-size="'+size+'" font-weight="'+weight+'" letter-spacing="'+spacing+'">'+s+'</text>');
 let seed=20261225+panel*177;const random=()=>{seed=(Math.imul(seed,1664525)+1013904223)>>>0;return seed/4294967296};
 const defs='<defs>'+
 '<linearGradient id="sky" x2="0%" y2="100%"><stop stop-color="'+a.bg+'"/><stop offset="100%" stop-color="#030912"/></linearGradient>'+
 '<radialGradient id="atmosphere"><stop stop-color="'+a.accent+'" stop-opacity=".23"/><stop offset="100%" stop-color="'+a.accent+'" stop-opacity="0"/></radialGradient>'+
 '<radialGradient id="glow"><stop stop-color="#fff2c2" stop-opacity=".8"/><stop offset="24%" stop-color="#f9cb8a" stop-opacity=".3"/><stop offset="100%" stop-color="#f9cb8a" stop-opacity="0"/></radialGradient>'+
 '<radialGradient id="shadow"><stop stop-color="#000" stop-opacity=".75"/><stop offset="100%" stop-color="#000" stop-opacity="0"/></radialGradient>'+
 '<linearGradient id="metal"><stop stop-color="#684027"/><stop offset="24%" stop-color="#db9e58"/><stop offset="46%" stop-color="#fff3bf"/><stop offset="64%" stop-color="#b2763a"/><stop offset="83%" stop-color="#f9d898"/><stop offset="100%" stop-color="#654027"/></linearGradient>'+
 '<linearGradient id="snow" x2="0%" y2="100%"><stop stop-color="#c9dbe0"/><stop offset="100%" stop-color="#304e65"/></linearGradient>'+
 '<radialGradient id="ruby" cx="25%" cy="20%" r="80%"><stop stop-color="#ffe0c8"/><stop offset="22%" stop-color="#dc5362"/><stop offset="55%" stop-color="#8b1c3d"/><stop offset="82%" stop-color="#360b29"/><stop offset="100%" stop-color="#b96c75"/></radialGradient>'+
 '<radialGradient id="copper" cx="25%" cy="20%" r="80%"><stop stop-color="#fff4c6"/><stop offset="24%" stop-color="#edb669"/><stop offset="56%" stop-color="#a75d38"/><stop offset="82%" stop-color="#4f2630"/><stop offset="100%" stop-color="#d89a6e"/></radialGradient>'+
 '<radialGradient id="glass" cx="26%" cy="18%" r="88%"><stop stop-color="#eaffff" stop-opacity=".44"/><stop offset="48%" stop-color="#68a7bb" stop-opacity=".07"/><stop offset="88%" stop-color="#a6d4dc" stop-opacity=".24"/><stop offset="100%" stop-color="#e9fff8" stop-opacity=".63"/></radialGradient>'+
 '<linearGradient id="fir"><stop stop-color="#0a3137"/><stop offset="35%" stop-color="#65a88a"/><stop offset="65%" stop-color="#286252"/><stop offset="100%" stop-color="#09252c"/></linearGradient>'+
 '<linearGradient id="letters" x2="0%" y2="100%"><stop stop-color="#fffbed"/><stop offset="66%" stop-color="#fff0d2"/><stop offset="100%" stop-color="#d4a96d"/></linearGradient>'+
 '</defs>';
 const platform=(x,y,w)=>{ellipse(x,y+12,w,17,"url(#shadow)");path("M"+(x-w)+" "+y+" A"+w+" 15 0 0 0 "+(x+w)+" "+y+" v9 A"+w+" 15 0 0 1 "+(x-w)+" "+(y+9)+"Z","#283946");ellipse(x,y,w,15,"url(#snow)",1,"#c8c4ac",.6);};
 const bauble=(x,y,rr,material)=>{
  path("M"+x+" 0 V"+(y-rr-5),"none","#caa77c",1);
  rect(x-rr*.19,y-rr-7,rr*.38,12,"url(#metal)",1,2);circle(x,y,rr,material,1,"#eac18d",.55);
  for(let k=-2;k<=2;k++){const t=k*.27,dx=rr*Math.sqrt(1-t*t);path("M"+r(x-dx)+" "+r(y+rr*t)+" Q"+x+" "+r(y+rr*(t+.26))+" "+r(x+dx)+" "+r(y+rr*t),"none","#fff0bc",.85,.43);}
  path("M"+r(x-rr*.77)+" "+r(y-rr*.25)+" Q"+r(x-rr*.61)+" "+r(y-rr*.68)+" "+r(x-rr*.14)+" "+r(y-rr*.82),"none","#fff7e4",2.6,.78);
  ellipse(x-rr*.32,y-rr*.37,rr*.43,rr*.25,"url(#glow)",.65);star(x+rr*.58,y-rr*.63,6);
 };
 const pine=(x,y,h,color)=>{const w=h*.28;path("M"+x+" "+(y-h)+" l"+(-w*.5)+" "+(h*.47)+" h"+(w*.25)+" l"+(-w*.65)+" "+(h*.33)+" h"+(w*.35)+" l"+(-w*.45)+" "+(h*.2)+" h"+(2*w)+" l"+(-w*.45)+" "+(-h*.2)+" h"+(w*.35)+" l"+(-w*.65)+" "+(-h*.33)+" h"+(w*.25)+"Z",color);};
 const tree=()=>{
  glow(240,118,160,.7);platform(240,234,139);
  // Tiered sculptural tree with concave fabric, alternating front/back arcs.
  for(let j=9;j>=0;j--){
   const yy=22+j*18,w=16+j*11,h=37+j;
   path("M240 "+yy+" C"+r(240-w*.28)+" "+r(yy+h*.34)+" "+r(240-w*.76)+" "+r(yy+h*.8)+" "+r(240-w)+" "+(yy+h)+" Q240 "+(yy+h+20)+" "+r(240+w)+" "+(yy+h)+" C"+r(240+w*.76)+" "+r(yy+h*.8)+" "+r(240+w*.28)+" "+r(yy+h*.34)+" 240 "+yy+"Z","url(#fir)","#75aa94",.45);
  }
  for(let j=0;j<5;j++){const y=51+j*34,w=25+j*19;path("M"+(240-w)+" "+y+" Q240 "+(y-25)+" "+(240+w)+" "+y,"none","#725538",2);path("M"+(240+w)+" "+y+" Q240 "+(y+34)+" "+(240-w)+" "+(y+8),"none","url(#metal)",5);}
  for(let j=0;j<42;j++){const y=50+random()*161,x=240+(random()*2-1)*(y-22)*.47;circle(x,y,1.1+random()*2.4,j%4?"#f8d896":"#e9807e");if(j%6===0)glow(x,y,10,.6);}
  star(240,18,13);
 };
 const house=(x,y,w,h)=>{rect(x,y-h,w,h,"#153345");path("M"+(x-4)+" "+(y-h)+" L"+(x+w/2)+" "+(y-h-w*.48)+" L"+(x+w+4)+" "+(y-h)+"Z","#8cabaf");for(let j=1;j<3;j++){rect(x+j*w/3-3,y-h*.72,6,10,"#ffd48d",1,1);glow(x+j*w/3,y-h*.72+5,15,.4);}rect(x+w*.4,y-h*.35,w*.2,h*.35,"#ab7957");};
 const globe=()=>{
  const x=240,y=118,rr=104;platform(x,235,108);glow(x,y,155,.55);circle(x,y,rr,"#17364b",1,"#c2dfdd",.9);
  push('<clipPath id="globe"><circle cx="240" cy="118" r="103"/></clipPath><g clip-path="url(#globe)">');
  for(let j=0;j<45;j++)circle(x-rr+random()*rr*2,y-rr+random()*rr*2,.5+random()*1.5,"#dfefed",.6);
  path("M130 174 Q220 131 350 171 V240 H130Z","url(#snow)");
  for(let j=0;j<7;j++)pine(147+j*30,172,32+random()*36,"#315b60");
  house(195,172,36,43);house(247,168,39,48);push('</g>');
  circle(x,y,rr,"url(#glass)",1,"#bee2e5",1.3);path("M151 90 Q172 35 225 29","none","#efffff",3,.6);star(300,53,7);
 };
 const gift=(x,y,w,h,front,top,side)=>{
  const d=w*.3;path("M"+x+" "+y+" l"+d+" "+(-d*.5)+" h"+w+" l"+(-d)+" "+(d*.5)+"Z",top);
  path("M"+(x+w)+" "+y+" l"+d+" "+(-d*.5)+" v"+h+" l"+(-d)+" "+(d*.5)+"Z",side);
  rect(x,y,w,h,front,1,2);rect(x+w*.43,y,w*.14,h,"url(#metal)");rect(x,y+h*.37,w,h*.11,"url(#metal)");
  path("M"+(x+w*.5)+" "+y+" l"+d+" "+(-d*.5),"none","url(#metal)",w*.14);
  path("M"+(x+w*.5)+" "+y+" C"+(x+w*.12)+" "+(y-45)+" "+(x-w*.04)+" "+(y-5)+" "+(x+w*.5)+" "+y+" C"+(x+w*.92)+" "+(y-48)+" "+(x+w*1.03)+" "+(y-4)+" "+(x+w*.5)+" "+y,"none","url(#metal)",7);
 };
 const gifts=()=>{platform(240,232,158);gift(83,142,117,79,"#8d3048","#d16d75","#4e1a31");gift(236,171,99,54,"#286b63","#569c8a","#153d49");bauble(365,70,35,"url(#copper)");};
 rect(0,0,W,H,"url(#sky)");ellipse(W/2,H*.45,W*.75,H*.67,"url(#atmosphere)");
 for(let j=0;j<(panel===1?56:35);j++){const x=8+random()*(W-16),y=8+random()*(H-16);circle(x,y,.4+random()*1.3,"#e1e9df",.18+random()*.4);}
 if(panel===1){
  // An uncluttered brand hero, not a copy of the old framed artwork.
  ellipse(384,178,320,175,"none",.3,"#d4ad79",.9);
  ellipse(384,178,296,153,"none",.15,"#d4ad79",.7);
  for(const side of [-1,1])for(let j=0;j<9;j++){const x=384+side*(265+j*5),y=35+j*33;glow(x,y,12,.65);if(j%3===0)star(x,y,5);}
  push('<image x="189" y="59" width="390" height="236" xlink:href="data:image/png;base64,'+logo+'" preserveAspectRatio="xMidYMid meet"/>');
  text(384,342,"NATAL MEGA IP",22,false,"#f9ddb0",700,5);
  text(384,376,["CONEXÕES QUE IMPORTAM","UM NATAL DE CONEXÕES","OBRIGADO PELA CONFIANÇA"][phase],11,false,"#b6cbd1",400,1.8);
 }else{
  const col=i%4,row=Math.floor(i/4);
  if(col===0||col===3){
   const slot=row*2+(col===3?1:0);
   // Distinct cuts: winter village, sculpted tree, metal ornaments, gifts.
   const type=[[0,1,2,0,3,3],[1,0,2,1,3,0],[2,1,0,2,1,3]][phase][slot];
   if(type===0){bauble(170,112,79,"url(#ruby)");bauble(325,164,51,"url(#copper)");}
   else if(type===1)globe();else if(type===2)tree();else gifts();
  }else{
   const s=a.words[row*2+col-1],size=row===0?(phase===1?100:Math.min(65,390/(s.length*.61))):Math.min(47,395/(s.length*.59));
   ellipse(240,133,212,111,"url(#shadow)",.42);
   if(row===0)text(241,140,s,size,true,"#14212a",700);
   text(240,row===0?137:139,s,size,row===0,row===0?"url(#letters)":"#f8eedf",row===0?700:500);
   if(row===0){star(240,188,5);path("M146 188 H226 M254 188 H334","none","#dbb77b",.8,.72);}
   if(row===2)text(240,193,"M E G A   I P",10,false,"#a7bdc3",400,1);
  }
  path("M0 255 C120 239 350 264 480 251","none",a.accent,1,.38);
 }
 // Preserve the physical wall viewBox without reusing the old global art.
 const width=panel===1?3840:1920,height=panel===1?2160:1080;
 return '<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" width="'+width+'" height="'+height+'" viewBox="'+[X,Y,W,H].join(" ")+'">'+defs+'<g transform="translate('+X+' '+Y+')">'+b.join("")+'</g></svg>';
};
