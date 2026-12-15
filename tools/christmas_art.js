"use strict";
const ORDER=[4,8,9,6,5,10,7,12,3,2,11,13];
module.exports=function(panel,phase,logo){
 const i=ORDER.indexOf(panel),top=panel===1;
 if((!top&&i<0)||phase<0||phase>2)throw Error("Unknown Christmas shot");
 const box=top?[576,0,768,432]:[i%4*480,456+Math.floor(i/4)*270,480,270];
 const image=top?'<image x="730" y="51" width="460" height="278" xlink:href="data:image/png;base64,'+logo+'"/>':'';
 return '<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" width="'+(top?3840:1920)+'" height="'+(top?2160:1080)+'" viewBox="'+box.join(" ")+'">'+image+'</svg>';
};
