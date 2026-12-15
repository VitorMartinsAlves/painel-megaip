"use strict";
const names=["Janeiro","Fevereiro","Março","Abril","Maio","Junho","Julho","Agosto","Setembro","Outubro","Novembro","Dezembro"];
const panel=location.pathname==="/campaign-preview"?0:Number(location.pathname.split("/").pop());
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
// Fixed artwork from Inter Black (Inter Project Authors, OFL-1.1), with custom numeral 1 and period.
// Outlines, not font binaries. The native renderer uses the same paths.
const monthlyTitles=["Janeiro","Fevereiro","Março","Abril","Maio","JUNHO","JULHO","Agosto","Setembro","Outubro","Novembro","Dezembro"];
const monthlyGlyphs={"0":[71,"M 36 1 C 56 1 68 -13 68 -36 C 68 -60 56 -74 36 -74 C 15 -74 3 -60 3 -36 C 3 -13 15 1 36 1 Z M 36 -15 C 28 -15 24 -23 24 -36 C 24 -50 28 -58 36 -58 C 43 -58 47 -50 47 -36 C 47 -23 43 -15 36 -15 Z"],"1":[61,"M 4 -61 L 29 -73 L 43 -73 L 43 -16 L 58 -16 L 58 0 L 4 0 L 4 -16 L 20 -16 L 20 -49 L 4 -49 Z"],"2":[65,"M 5 0 L 61 0 L 61 -16 L 32 -16 L 39 -22 C 56 -36 60 -43 60 -51 C 60 -65 49 -74 31 -74 C 14 -74 3 -64 3 -49 L 22 -49 C 22 -55 26 -58 31 -58 C 37 -58 41 -55 41 -50 C 41 -44 37 -41 32 -37 L 5 -14 Z"],"3":[67,"M 33 1 C 51 1 63 -8 63 -21 C 63 -30 58 -36 46 -37 L 46 -38 C 55 -39 61 -44 61 -53 C 61 -65 50 -74 33 -74 C 17 -74 5 -64 5 -51 L 24 -51 C 24 -55 28 -58 33 -58 C 38 -58 42 -56 42 -51 C 42 -47 38 -44 32 -44 L 24 -44 L 24 -30 L 32 -30 C 38 -30 43 -27 43 -23 C 43 -18 39 -15 33 -15 C 28 -15 24 -18 24 -22 L 4 -22 C 4 -9 16 1 33 1 Z"],"4":[70,"M 4 -11 L 39 -11 L 39 0 L 58 0 L 58 -11 L 67 -11 L 67 -27 L 58 -27 L 58 -73 L 33 -73 L 4 -27 Z M 40 -27 L 24 -27 L 39 -52 L 40 -52 Z"],"5":[65,"M 32 1 C 50 1 61 -10 61 -25 C 61 -39 52 -49 39 -49 C 31 -49 25 -45 23 -41 L 24 -57 L 57 -57 L 57 -73 L 8 -73 L 5 -33 L 22 -29 C 24 -33 28 -35 32 -35 C 38 -35 42 -31 42 -24 C 42 -18 38 -14 32 -14 C 27 -14 22 -17 22 -22 L 3 -22 C 3 -9 15 1 32 1 Z"],"6":[67,"M 35 1 C 52 1 64 -9 64 -25 C 64 -38 55 -48 42 -48 C 34 -48 26 -44 23 -37 C 23 -49 27 -57 35 -57 C 39 -57 43 -55 44 -51 L 63 -51 C 62 -63 51 -74 35 -74 C 16 -74 3 -59 3 -36 C 3 -9 18 1 35 1 Z M 35 -14 C 29 -14 25 -18 25 -24 C 25 -30 29 -35 35 -35 C 41 -35 45 -30 45 -24 C 45 -18 41 -14 35 -14 Z"],"7":[59,"M 8 0 L 28 0 L 57 -57 L 57 -73 L 3 -73 L 3 -57 L 36 -57 Z"],"8":[68,"M 34 1 C 52 1 64 -8 64 -20 C 64 -29 57 -36 48 -37 L 48 -38 C 56 -39 62 -46 62 -54 C 62 -65 50 -74 34 -74 C 18 -74 6 -65 6 -54 C 6 -46 12 -39 20 -38 L 20 -37 C 11 -36 3 -29 3 -20 C 3 -8 16 1 34 1 Z M 34 -13 C 28 -13 24 -16 24 -21 C 24 -27 28 -30 34 -30 C 40 -30 44 -26 44 -21 C 44 -16 40 -13 34 -13 Z M 34 -44 C 29 -44 25 -47 25 -52 C 25 -56 29 -59 34 -59 C 39 -59 42 -56 42 -52 C 42 -47 39 -44 34 -44 Z"],"9":[67,"M 32 1 C 51 1 64 -14 64 -37 C 64 -64 50 -74 33 -74 C 15 -74 3 -63 3 -48 C 3 -34 12 -25 25 -25 C 34 -25 41 -29 44 -35 C 44 -24 41 -16 32 -16 C 28 -16 25 -18 24 -22 L 4 -22 C 6 -9 16 1 32 1 Z M 33 -38 C 27 -38 23 -42 23 -48 C 23 -54 27 -59 33 -59 C 39 -59 43 -54 43 -48 C 43 -42 39 -38 33 -38 Z"],".":[29,"M 5 -16 L 21 -16 L 21 0 L 5 0 Z"],"A":[79,"M 2 0 L 24 0 L 28 -14 L 51 -14 L 55 0 L 77 0 L 53 -73 L 26 -73 Z M 33 -29 C 35 -38 37 -47 39 -57 C 41 -47 44 -38 46 -29 Z"],"D":[72,"M 33 0 C 55 0 69 -14 69 -36 C 69 -59 55 -73 32 -73 L 5 -73 L 5 0 Z M 24 -17 L 24 -56 L 31 -56 C 43 -56 49 -52 49 -36 C 49 -21 43 -17 32 -17 Z"],"F":[58,"M 5 0 L 24 0 L 24 -25 L 53 -25 L 53 -40 L 24 -40 L 24 -57 L 56 -57 L 56 -73 L 5 -73 Z"],"H":[75,"M 5 0 L 24 0 L 24 -29 L 51 -29 L 51 0 L 70 0 L 70 -73 L 51 -73 L 51 -45 L 24 -45 L 24 -73 L 5 -73 Z"],"J":[60,"M 29 1 C 45 1 55 -8 55 -23 L 55 -73 L 35 -73 L 35 -22 C 35 -17 33 -14 29 -14 C 24 -14 22 -17 22 -22 L 22 -27 L 2 -27 L 2 -23 C 2 -8 12 1 29 1 Z"],"L":[57,"M 5 0 L 54 0 L 54 -16 L 24 -16 L 24 -73 L 5 -73 Z"],"M":[96,"M 5 0 L 25 0 L 25 -28 C 25 -33 24 -46 24 -56 C 26 -45 29 -34 31 -28 L 40 0 L 56 0 L 65 -28 C 66 -34 69 -46 72 -57 C 72 -47 71 -34 71 -28 L 71 0 L 91 0 L 91 -73 L 60 -73 L 53 -50 C 52 -45 50 -33 48 -24 C 46 -33 44 -45 42 -50 L 36 -73 L 5 -73 Z"],"N":[77,"M 5 0 L 25 0 L 25 -27 C 25 -31 24 -39 24 -48 C 27 -40 30 -34 35 -27 L 51 0 L 72 0 L 72 -73 L 52 -73 L 52 -46 C 52 -41 53 -32 53 -24 C 50 -33 47 -38 44 -44 L 26 -73 L 5 -73 Z"],"O":[78,"M 39 1 C 59 1 74 -12 74 -36 C 74 -61 59 -74 39 -74 C 19 -74 3 -61 3 -36 C 3 -12 19 1 39 1 Z M 39 -16 C 29 -16 24 -23 24 -36 C 24 -49 29 -57 39 -57 C 49 -57 54 -49 54 -36 C 54 -23 49 -16 39 -16 Z"],"S":[67,"M 34 1 C 53 1 64 -7 64 -21 C 64 -33 57 -40 41 -44 L 35 -45 C 28 -46 25 -48 25 -52 C 25 -55 28 -58 34 -58 C 40 -58 44 -55 44 -50 L 63 -50 C 63 -64 52 -74 34 -74 C 17 -74 5 -64 5 -51 C 5 -39 13 -33 25 -30 L 33 -29 C 41 -27 44 -25 44 -21 C 44 -18 40 -15 34 -15 C 26 -15 22 -19 22 -26 L 3 -26 C 3 -7 15 1 34 1 Z"],"U":[72,"M 36 1 C 55 1 67 -10 67 -26 L 67 -73 L 48 -73 L 48 -28 C 48 -21 43 -16 36 -16 C 29 -16 24 -21 24 -28 L 24 -73 L 5 -73 L 5 -26 C 5 -10 17 1 36 1 Z"],"a":[60,"M 20 1 C 27 1 33 -2 36 -8 L 36 0 L 55 0 L 55 -37 C 55 -47 45 -55 29 -55 C 14 -55 6 -48 4 -39 L 22 -37 C 22 -40 25 -42 29 -42 C 33 -42 35 -40 35 -37 C 35 -34 32 -33 22 -32 C 11 -32 2 -27 2 -15 C 2 -4 10 1 20 1 Z M 27 -12 C 23 -12 21 -13 21 -16 C 21 -19 23 -21 27 -22 C 31 -22 33 -23 35 -24 L 35 -19 C 35 -14 31 -12 27 -12 Z"],"b":[65,"M 40 1 C 52 1 62 -8 62 -27 C 62 -47 51 -55 40 -55 C 32 -55 27 -51 25 -45 L 25 -73 L 5 -73 L 5 0 L 24 0 L 24 -9 L 25 -9 C 27 -3 32 1 40 1 Z M 33 -14 C 27 -14 24 -19 24 -27 C 24 -35 27 -40 33 -40 C 38 -40 41 -35 41 -27 C 41 -19 38 -14 33 -14 Z"],"e":[61,"M 31 1 C 45 1 54 -5 57 -15 L 40 -18 C 39 -15 36 -13 32 -13 C 26 -13 23 -16 22 -23 L 58 -23 L 58 -27 C 58 -45 47 -55 31 -55 C 14 -55 3 -44 3 -27 C 3 -9 14 1 31 1 Z M 22 -33 C 23 -39 26 -42 31 -42 C 36 -42 39 -39 39 -33 Z"],"g":[65,"M 31 22 C 48 22 60 13 60 -2 L 60 -55 L 40 -55 L 40 -45 C 38 -51 32 -55 24 -55 C 14 -55 3 -47 3 -27 C 3 -8 13 -1 25 -1 C 32 -1 37 -4 39 -9 L 40 -9 L 40 0 C 40 6 37 8 31 8 C 26 8 23 7 22 4 L 5 6 C 6 16 16 22 31 22 Z M 32 -15 C 26 -15 23 -19 23 -27 C 23 -35 26 -40 32 -40 C 37 -40 40 -35 40 -27 C 40 -19 37 -15 32 -15 Z"],"i":[30,"M 5 0 L 25 0 L 25 -55 L 5 -55 Z M 15 -60 C 20 -60 24 -64 24 -69 C 24 -74 20 -78 15 -78 C 9 -78 5 -74 5 -69 C 5 -64 9 -60 15 -60 Z"],"l":[30,"M 25 -73 L 5 -73 L 5 0 L 25 0 Z"],"m":[94,"M 5 0 L 25 0 L 25 -32 C 25 -37 27 -39 31 -39 C 35 -39 38 -37 38 -32 L 38 0 L 57 0 L 57 -32 C 57 -37 59 -39 63 -39 C 67 -39 70 -37 70 -32 L 70 0 L 89 0 L 89 -37 C 89 -48 82 -55 72 -55 C 65 -55 57 -52 54 -42 C 51 -52 47 -55 40 -55 C 33 -55 27 -52 24 -43 L 23 -55 L 5 -55 Z"],"n":[65,"M 25 -31 C 25 -36 28 -39 33 -39 C 37 -39 40 -36 40 -31 L 40 0 L 60 0 L 60 -35 C 60 -47 52 -55 41 -55 C 32 -55 26 -50 24 -42 L 23 -55 L 5 -55 L 5 0 L 25 0 Z"],"o":[62,"M 31 1 C 49 1 59 -10 59 -27 C 59 -44 49 -55 31 -55 C 13 -55 3 -44 3 -27 C 3 -10 13 1 31 1 Z M 31 -14 C 26 -14 23 -19 23 -27 C 23 -36 26 -41 31 -41 C 36 -41 39 -36 39 -27 C 39 -19 36 -14 31 -14 Z"],"r":[43,"M 5 0 L 25 0 L 25 -28 C 25 -35 29 -39 35 -39 C 37 -39 40 -38 42 -38 L 42 -54 C 40 -55 39 -55 37 -55 C 31 -55 27 -52 25 -44 L 24 -44 L 24 -55 L 5 -55 Z"],"s":[59,"M 29 1 C 45 1 56 -6 56 -18 C 56 -26 51 -31 40 -33 L 29 -35 C 24 -35 23 -37 23 -39 C 23 -41 26 -42 29 -42 C 33 -42 36 -41 37 -37 L 54 -40 C 53 -49 43 -55 29 -55 C 13 -55 4 -49 4 -38 C 4 -29 9 -23 20 -21 L 30 -20 C 34 -19 36 -18 36 -16 C 36 -13 34 -12 30 -12 C 25 -12 22 -15 21 -19 L 3 -16 C 4 -6 15 1 29 1 Z"],"t":[40,"M 37 -55 L 28 -55 L 28 -68 L 8 -68 L 8 -55 L 1 -55 L 1 -40 L 8 -40 L 8 -16 C 8 -5 14 1 26 1 C 30 1 34 0 38 -1 L 36 -15 C 35 -15 32 -14 31 -14 C 29 -14 28 -15 28 -18 L 28 -40 L 37 -40 Z"],"u":[65,"M 24 1 C 33 1 39 -5 41 -12 L 42 0 L 60 0 L 60 -55 L 40 -55 L 40 -24 C 40 -19 37 -15 32 -15 C 27 -15 25 -19 25 -24 L 25 -55 L 5 -55 L 5 -20 C 5 -8 12 1 24 1 Z"],"v":[63,"M 20 0 L 43 0 L 63 -55 L 42 -55 L 35 -30 C 34 -25 33 -20 32 -14 C 31 -20 30 -25 28 -30 L 21 -55 L 1 -55 Z"],"z":[59,"M 6 0 L 53 0 L 53 -15 L 31 -15 L 53 -43 L 53 -55 L 6 -55 L 6 -40 L 29 -40 L 6 -11 Z"],"ç":[60,"M 24 20 L 32 20 C 40 20 44 18 44 12 C 44 7 40 4 34 4 L 34 1 C 48 0 56 -8 57 -20 L 39 -23 C 39 -17 36 -14 32 -14 C 26 -14 23 -18 23 -27 C 23 -36 26 -41 32 -41 C 36 -41 38 -38 39 -32 L 57 -35 C 56 -47 46 -55 31 -55 C 13 -55 3 -44 3 -27 C 3 -12 12 -1 27 1 L 26 8 L 31 8 C 34 8 35 9 35 11 C 35 13 34 14 31 14 L 24 14 Z"]};
function monthlyArtworkLayout(value,kind){
 const letters=Array.from(value);
 const advance=letters.reduce((sum,ch)=>sum+monthlyGlyphs[ch][0],0);
 const title=kind==="title";
 const scale=Math.min(title?2.32:6.08,(title?1160:1400)/advance);
 return {advance,scale,x:(title?960:980)-advance*scale/2,y:title?405:740+36.5*scale};
}
function monthlyArtwork(s,value,kind){
 const layout=monthlyArtworkLayout(value,kind);
 const g=node("g",{"data-artwork":kind,"aria-label":value,transform:"translate("+layout.x+" "+layout.y+") scale("+layout.scale+")",fill:"#fff","fill-rule":"nonzero"});
 let x=0;
 for(const ch of value){
  const [advance,path]=monthlyGlyphs[ch];
  g.append(node("path",{d:path,transform:"translate("+x+" 0)"}));
  x+=advance;
 }
 s.append(g);
}
function monthly(d,i){
 const m=d.months[i],installed=m.installed;
 if(installed===null||installed===undefined)return emptyMonthly();
 const s=svg();rect(s,0,0,1920,1080,monthlyRed);
 rect(s,0,0,1920,153,monthlyYellow);
 text(s,960,77,monthlyHeader(m),72,"#000",700,"middle",1830);
 monthlyArtwork(s,monthlyTitles[i],"title");
 monthlyArtwork(s,fmt(installed),"number");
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
function panelFrame(d,mapping,id){
 if(d.published?.[String(id)]===false)return emptyMonthly();
 return id===1?consolidated(d):monthly(d,mapping[id]-1);
}
// The physical wall is intentionally unrelated to the Windows desktop topology.
const physicalPanels=[4,8,9,6,5,10,7,12,3,2,11,13];
function campaignBounds(id){
 if(id===0)return [0,0,1920,1266];
 if(id===1)return [576,0,768,432];
 const i=physicalPanels.indexOf(id);
 if(i<0)throw Error("Painel inválido");
 return [i%4*480,456+Math.floor(i/4)*270,480,270];
}
function campaignActive(c,now=Date.now()/1000){
 return (c?.scene?.version===1||c?.kind==="christmas")&&c.started_at>0&&c.ends_at>c.started_at&&c.ends_at-c.started_at<=3600&&now>=c.started_at&&now<c.ends_at;
}
function campaignFrame(id,seconds){
 const t=((seconds%24)+24)%24;
 const s=node("svg",{viewBox:campaignBounds(id).join(" "),role:"img","aria-label":"Campanha de Natal Mega IP",preserveAspectRatio:"xMidYMid meet"});
 const defs=node("defs"),gradient=node("linearGradient",{id:"christmas-bg",x1:"0",y1:"0",x2:"0",y2:"1"});
 gradient.append(node("stop",{offset:"0%","stop-color":"#06170f"}),node("stop",{offset:"100%","stop-color":"#0e633c"}));defs.append(gradient);
 const mask=node("clipPath",{id:"physical-wall"});
 [1,...physicalPanels].forEach(p=>{const [x,y,w,h]=campaignBounds(p);mask.append(node("rect",{x,y,width:w,height:h}))});
 defs.append(mask);s.append(defs);
 const scene=node("g",id===0?{"clip-path":"url(#physical-wall)"}:{});s.append(scene);
 rect(scene,0,0,1920,1266,"url(#christmas-bg)");
 for(let j=0;j<3;j++){const dy=22*Math.sin(t*Math.PI/6+j);scene.append(node("path",{d:"M -120 "+(1160+j*26+dy)+" C 580 "+(880+j*42)+" 1300 "+(1400-j*40)+" 2040 "+(1040+j*30+dy),fill:"none",stroke:"#6effb2","stroke-width":3+j*2,opacity:(35+j*12)/255}))}
 for(let i=0;i<76;i++){const x=(i*137.507+28*Math.sin(t*Math.PI/12+i)+1920)%1920,y=(i*83.7+t*(i%3+1)*52.75)%1266;scene.append(node("circle",{cx:x,cy:y,r:1.5+i%4,fill:"#fff3cb",opacity:(105+i%4*38)/255}))}
 const w=445+8*Math.sin(t*Math.PI/6),h=w*118/195;
 logoImage(scene,960-w/2,183-h/2,w,h,true);
 text(scene,960,354,"CONECTANDO PESSOAS",30,"#e8cd83",700,"middle",690);
 text(scene,480,591,"FELIZ",156,"#fff",700,"middle",850);
 text(scene,1440,591,"NATAL",156,"#fff",700,"middle",850);
 scene.append(node("line",{x1:110,y1:679,x2:1810,y2:679,stroke:"#e7c76e","stroke-width":3}));
 const phase=t%12,greeting=node("g",{opacity:Math.min(1,Math.min(phase,12-phase)/.8)});scene.append(greeting);
 text(greeting,480,850,t<12?"Que a união nos conecte":"Obrigado por fazer parte",53,"#fff1cf",700,"middle",860);
 text(greeting,1440,850,t<12?"a um novo ano de conquistas":"da nossa história!",53,"#fff1cf",700,"middle",860);
 text(scene,960,1045,"MEGA IP CONNECT",53,"#fff",700,"middle",1400);
 text(scene,960,1120,"Boas festas • Boas conexões",40,"#e8cd83",400,"middle",1460);
 for(let i=0;i<4;i++){const x=i%2===0?100:1820,y=i<2?500:986,r=23+5*Math.sin(t*Math.PI/3+i);const points=Array.from({length:8},(_,j)=>{const a=j*Math.PI/4-Math.PI/2,rr=j%2===0?r:r*.26;return (x+rr*Math.cos(a))+","+(y+rr*Math.sin(a))}).join(" ");scene.append(node("polygon",{points,fill:"#f5d583"}))}
 return s;
}
function dynamicFrame(id,scene,seconds){
 if(!scene||scene.version!==1)return campaignFrame(id,seconds);
 const t=((seconds%scene.loop_seconds)+scene.loop_seconds)%scene.loop_seconds;
 const s=node("svg",{viewBox:campaignBounds(id).join(" "),role:"img","aria-label":"Campanha Mega IP",preserveAspectRatio:"xMidYMid meet"});
 const defs=node("defs"),mask=node("clipPath",{id:"physical-wall"});
 [1,...physicalPanels].forEach(p=>{const [x,y,w,h]=campaignBounds(p);mask.append(node("rect",{x,y,width:w,height:h}))});
 defs.append(mask);s.append(defs);
 const g=node("g",id===0?{"clip-path":"url(#physical-wall)"}:{});s.append(g);
 rect(g,0,0,1920,1266,"#041b12");
 scene.layers.forEach((l,i)=>{
  const cycles=Math.max(1,Math.round(scene.loop_seconds/Math.max(.5,l.speed||0)));
  const pulse=l.motion==="pulse"?1+(l.amount||0)*Math.sin(2*Math.PI*t/scene.loop_seconds*cycles):1;
  const start=l.from??0,end=l.until??scene.loop_seconds,fade=l.fade??0;
  if(t<start||t>=end)return;
  let alpha=fade?Math.min(1,Math.min(t-start,end-t)/fade):1;alpha=alpha*alpha*(3-2*alpha)*(l.opacity??1);
  if(alpha<=0)return;
  const sway=l.motion==="sway"?(l.amount||0)*100*Math.sin(2*Math.PI*t/scene.loop_seconds*cycles):0;
  const target=node("g",{opacity:alpha});g.append(target);
  switch(l.type){
   case "gradient":{const id="scene-gradient-"+i,gradient=node("linearGradient",{id,x1:"0",y1:"0",x2:"0",y2:"1"});gradient.append(node("stop",{offset:"0%","stop-color":l.color}),node("stop",{offset:"100%","stop-color":l.color2}));defs.append(gradient);rect(target,0,0,1920,1266,"url(#"+id+")");break}
   case "rect":rect(target,l.x,l.y,l.w,l.h,l.color);break;
   case "ellipse":target.append(node("ellipse",{cx:l.x+l.w/2,cy:l.y+l.h/2,rx:l.w*pulse/2,ry:l.h*pulse/2,fill:l.color}));break;
   case "polygon":target.append(node("polygon",{points:l.points.reduce((a,v,i)=>a+(i%2?",":i?" ":"")+v,""),fill:l.color}));break;
   case "text":{text(target,l.x,l.y+sway,l.text,l.size*pulse,l.color,700,"middle",l.w);if(l.font==="serif")target.children[target.children.length-1].setAttribute("font-family","Georgia,serif");break}
   case "logo":logoImage(target,l.x-l.w*pulse/2,l.y-l.h*pulse/2+sway,l.w*pulse,l.h*pulse,l.variant!=="brand");break;
   case "glow":{const id="scene-glow-"+i,gradient=node("radialGradient",{id});gradient.append(node("stop",{offset:"0%","stop-color":l.color}),node("stop",{offset:"100%","stop-color":l.color,"stop-opacity":0}));defs.append(gradient);target.append(node("ellipse",{cx:l.x,cy:l.y+sway,rx:l.w*pulse/2,ry:l.h*pulse/2,fill:"url(#"+id+")"}));break}
   case "ribbon":{const p=l.points;target.append(node("path",{d:"M "+p[0]+" "+(p[1]+sway)+" C "+p[2]+" "+(p[3]+sway)+" "+p[4]+" "+(p[5]-sway)+" "+p[6]+" "+(p[7]+sway),fill:"none",stroke:l.color,"stroke-width":l.size,"stroke-linecap":"round"}));break}
   case "snow":for(let i=0;i<l.count;i++){const turns=Math.max(1,Math.round(Math.max(1,l.speed||0)*scene.loop_seconds/1266))+(i%2),x=(i*137.507+22*Math.sin(t*2*Math.PI/scene.loop_seconds+i)+1920)%1920,y=(i*83.7+t/scene.loop_seconds*1266*turns)%1266,r=l.size*(.35+(i%4)*.22);target.append(node("circle",{cx:x,cy:y,r,fill:l.color,opacity:(95+i%4*40)/255}))}break;
   case "star":target.append(node("polygon",{points:Array.from({length:8},(_,j)=>{const a=j*Math.PI/4-Math.PI/2,r=l.size*pulse*(j%2===0?1:.25);return (l.x+r*Math.cos(a))+","+(l.y+r*Math.sin(a))}).join(" "),fill:l.color}));break;
  }
 });
 return s;
}
let signature=null;
let lastState=null,connected=false,showingCampaign=false,transition=0,lastTick=Date.now(),rendered=null,previewScene=null,previewMedia=null,previewPhase=-1,previewEpoch=Date.now();
function normalFrame(){
 if(lastState?.data)screen.replaceChildren(panelFrame(lastState.data,lastState.mapping,panel));
 else if(panel!==1)screen.replaceChildren(emptyMonthly());
}
function previewGameMotion(){
 const svg=node("svg",{viewBox:"0 0 1920 1266",class:"campaign-preview-motion","aria-hidden":"true"});
 const defs=node("defs"),clip=node("clipPath",{id:"game-preview-motion-bands"});
 for(const p of [1,...physicalPanels]){
   const [x,y,w,h]=campaignBounds(p),sky=p===1||y===456,band=sky?h*.07:h/32;
   clip.append(node("rect",{x,y:sky?y:y+h-band,width:w,height:band}));
 }
 defs.append(clip);
 for(const [id,color,alpha] of [["preview-aurora","#3af7b8",.24],["preview-mist","#8fc2ff",.22],["preview-snow","#eef8ff",.88]]){
   const g=node("radialGradient",{id});
   g.append(node("stop",{offset:"0%","stop-color":color,"stop-opacity":alpha}),node("stop",{offset:"100%","stop-color":color,"stop-opacity":0}));
   defs.append(g);
 }
 svg.append(defs);
 const masked=node("g",{"clip-path":"url(#game-preview-motion-bands)"});
 for(let depth=0;depth<3;depth++){
   const layer=node("g",{class:"campaign-depth-"+depth});
   for(const row of [0,456,726,996]){
     if(depth<2&&row!==0&&row!==456)continue;
     const height=row===0?432:270,band=depth<2||row===0||row===456?height*.07:height/32;
     const top=row===0||row===456?row:row+height-band;
     for(let i=0;i<(depth===0?8:depth===1?13:62);i++){
       const x=((i*137.507764+depth*91.7)*(depth===2?2.31:4.13))%1920;
       const y=top+(.12+.76*((i*.618033988)%1))*band;
       const rx=depth===0?80:depth===1?53:1.5+(i%4)*.35;
       layer.append(node("ellipse",{cx:x,cy:y,rx,ry:depth<2?band*.3:rx,fill:"url(#preview-"+["aurora","mist","snow"][depth]+")"}));
     }
   }
   masked.append(layer);
 }
 svg.append(masked);
 return svg;
}
function animateCampaign(){
 const now=Date.now()/1000,dt=Math.min(.25,Math.max(0,now-lastTick/1000));lastTick=Date.now();
 if(panel===0){
  if(document.hidden)return;
  if(previewMedia){
   const elapsed=(Date.now()-previewEpoch)/1000%previewMedia.loop_seconds;
   let phase=0;for(let i=1;i<previewMedia.starts.length;i++)if(previewMedia.starts[i]<=elapsed)phase=i;
   if(phase!==previewPhase){
    previewPhase=phase;
    const img=document.createElement("img"),requested=phase;
    img.alt="Prévia da campanha nos 13 telões";img.className="campaign-preview-frame";
    img.onload=()=>{
      if(requested!==previewPhase)return;
      const old=screen.querySelector(".campaign-preview-frame.current");
      if(!old)screen.replaceChildren();
      img.style.opacity=old?"0":"1";img.classList.add("current");screen.append(img);
      if((new URLSearchParams(location.search).get("scene")||"christmas")==="christmas"&&!screen.querySelector(".campaign-preview-motion"))screen.append(previewGameMotion());
      if(old){old.classList.remove("current");requestAnimationFrame(()=>requestAnimationFrame(()=>{img.style.opacity="1";}));setTimeout(()=>old.remove(),1500);}
    };
    img.onerror=()=>{if(requested===previewPhase)previewPhase=-1;};
    img.src="/api/campaign/media-preview/"+previewMedia.sha256+"/"+phase;
   }
  }else if(previewScene)screen.replaceChildren(dynamicFrame(0,previewScene,now));return;
 }
 const active=connected&&campaignActive(lastState?.campaign);
 if(active)rendered=lastState.campaign;
 transition=Math.max(0,Math.min(1,transition+(active?1:-1)*dt/2));
 if(transition>=.5&&rendered){screen.replaceChildren(dynamicFrame(panel,rendered.scene,now-rendered.started_at));showingCampaign=true;}
 else if(showingCampaign){showingCampaign=false;normalFrame();}
 screen.style.opacity=String(transition<=.5?1-transition*2:transition*2-1);
}
if(panel===0){
 const id=new URLSearchParams(location.search).get("scene")||"christmas";
 fetch("/api/state",{cache:"no-store"}).then(r=>r.ok?r.json():null).then(s=>{if(s?.campaign_media?.[id]){previewMedia=s.campaign_media[id];previewEpoch=Date.now();animateCampaign()}}).catch(()=>{});
 fetch("/api/campaign/scenes/"+encodeURIComponent(id),{cache:"no-store"}).then(r=>{if(!r.ok)throw Error("Campanha indisponível");return r.json()}).then(d=>{previewScene=d.scene;animateCampaign()}).catch(()=>{screen.textContent="Campanha indisponível"});
 setInterval(animateCampaign,125);
}else{
 if(panel!==1)screen.replaceChildren(emptyMonthly());
 try{const saved=JSON.parse(localStorage.getItem("megaip-display-state")||"null");if(saved&&saved.data&&(panel===1||saved.mapping[panel])){lastState=saved;normalFrame();offline.hidden=false}}catch{}
 setInterval(animateCampaign,125);
 async function refresh(){
  const controller=new AbortController(),timer=setTimeout(()=>controller.abort(),5000);
  try{
   const response=await fetch("/api/state",{cache:"no-store",signal:controller.signal});if(!response.ok)throw Error("Servidor indisponível");
   const state=await response.json();if(panel!==1&&!state.mapping[panel])throw Error("Tela inválida");
   const next=JSON.stringify([state.data,state.mapping,state.campaign]);
   lastState=state;connected=true;
   if(next!==signature){signature=next;if(!showingCampaign)normalFrame();try{localStorage.setItem("megaip-display-state",JSON.stringify(state))}catch{}}
   animateCampaign();offline.hidden=true;
  }catch{connected=false;animateCampaign();offline.hidden=false}finally{clearTimeout(timer);setTimeout(refresh,3000)}
 }
 refresh();
}
