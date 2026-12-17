"use strict";
const id=new URLSearchParams(location.search).get("device");
if(id&&/^[0-9a-f]{32}$/.test(id))for(const frame of document.querySelectorAll("iframe"))frame.src=frame.getAttribute("src")+"?device="+encodeURIComponent(id);
