"use strict";
const assert=require("node:assert/strict"),vm=require("node:vm"),fs=require("node:fs");
function element(tag){return {tag,attrs:{},children:[],textContent:"",setAttribute(k,v){this.attrs[k]=String(v)},append(...nodes){this.children.push(...nodes)},replaceChildren(...nodes){this.children=nodes}}}
const context=vm.createContext({document:{getElementById:()=>element("div"),createElementNS:(_,tag)=>element(tag)},location:{pathname:"/display/1"},localStorage:{getItem:()=>null},console});
const script=fs.readFileSync("static/display.js","utf8");
vm.runInContext(script.slice(0,script.indexOf("let signature=null;")),context);
const run=src=>vm.runInContext(src,context);
run('var sample={goal:14400,compare:[11,10],slogan:"EU SOU MEGA, SOU MEGA IP",footer:"12 -11, 12 -11, 12 -11",months:Array.from({length:12},()=>({installed:null,cancelled:null,additional:null}))};sample.months[10]={installed:600,cancelled:57,additional:0};sample.months[9]={installed:7398,cancelled:1821,additional:null};');
function walk(node){return [node,...node.children.flatMap(walk)]}
let frame=run("consolidated(sample)"),nodes=walk(frame);
const textNodes=nodes.filter(n=>n.tag==="text");
const textValues=textNodes.map(n=>n.textContent);
for(const value of ["CANCEL. 11","INST. 11","CANC. NOVEMBRO","INSTALADAS OUTUBRO","FALTA","6.402","7.998","1.878","7.398"])assert.ok(textValues.includes(value),value);
assert.equal(nodes.filter(n=>n.tag==="circle"&&n.attrs["stroke-dasharray"]).length,5);
assert.equal(nodes.filter(n=>n.tag==="tspan"&&n.attrs.fill==="#15963e").length,2);
assert.equal(nodes.filter(n=>n.tag==="tspan"&&n.attrs.fill==="#19c779").length,3);
assert.equal(nodes.filter(n=>n.tag==="path").length,7);
assert.ok(!textValues.includes("META BRUTA"));
const colors=nodes.filter(n=>n.tag==="circle"&&n.attrs["stroke-dasharray"]).map(n=>n.attrs.stroke);
assert.deepEqual(colors,["#1aa63b","#fe5759","#1aa63b","#ff182f","#dbd9dc"]);
assert.ok(!nodes.some(n=>["#ff007f","#ff83c7","#00e642","#00dfed"].includes(n.attrs.fill)||["#ff007f","#ff83c7","#00e642","#00dfed"].includes(n.attrs.stroke)));
const footer=textNodes.find(n=>n.attrs["clip-path"]==="url(#consolidated-footer)");
const clip=nodes.find(n=>n.tag==="clipPath"&&n.attrs.id==="consolidated-footer").children[0].attrs;
const rocket=nodes.find(n=>n.tag==="g"&&n.attrs.transform.startsWith("translate(1450"));
assert.ok(footer&&rocket&&Number(clip.x)+Number(clip.width)<1450);
assert.ok(!footer.attrs.textLength);
assert.equal(textNodes.find(n=>n.textContent==="INSTALADAS").attrs.x,"1817");
run("sample.footer='9'.repeat(100)");
const longFooter=walk(run("consolidated(sample)")).find(n=>n.tag==="text"&&n.attrs["clip-path"]==="url(#consolidated-footer)");
assert.ok(Number(longFooter.attrs["font-size"])<110);
assert.ok(!longFooter.attrs.textLength);
assert.equal(run("annualMetrics(sample).remaining"),6402);
run("sample.goal=7998");
assert.equal(run("annualMetrics(sample).remaining"),0);
nodes=walk(run("consolidated(sample)"));
assert.equal(nodes.filter(n=>n.tag==="circle"&&n.attrs["stroke-dasharray"]).length,4);
run("sample.goal=null");
assert.equal(run("annualMetrics(sample).remaining"),null);
nodes=walk(run("consolidated(sample)"));
assert.equal(nodes.filter(n=>n.tag==="circle"&&n.attrs["stroke-dasharray"]).length,2);
run('sample.months[6]={installed:1055,cancelled:184,additional:323}');
const july=walk(run("monthly(sample,6)"));
const monthArt=july.find(n=>n.tag==="g"&&n.attrs["data-artwork"]==="title");
const numberArt=july.find(n=>n.tag==="g"&&n.attrs["data-artwork"]==="number");
assert.equal(monthArt.attrs["aria-label"],"JULHO");
assert.equal(numberArt.attrs["aria-label"],"1.055");
assert.equal(numberArt.children.length,5);
assert.ok(!numberArt.children.some(n=>n.tag==="text"));
for(const value of ["0","639","1.055","100.000.000"]){
 const layout=run("monthlyArtworkLayout("+JSON.stringify(value)+",'number')");
 assert.ok(layout.x>=280-1e-6&&layout.x+layout.advance*layout.scale<=1680+1e-6);
 assert.ok(layout.y+layout.scale<=970);
}
for(let i=0;i<12;i++)assert.doesNotThrow(()=>run("monthly({...sample,months:sample.months.map(()=>({installed:123,cancelled:0,additional:null}))},"+i+")"));
console.log("Consolidated and monthly artwork checks passed");

run('sample.published={"1":false,"7":false}');
for(const id of [1,7]) assert.equal(JSON.stringify(run("panelFrame(sample,{7:7},"+id+")")),JSON.stringify(run("emptyMonthly()")));
run('sample.published["7"]=true');
assert.ok(walk(run("panelFrame(sample,{7:7},7)")).some(n=>n.attrs["aria-label"]==="1.055"));

// The physical wall is not the Windows desktop layout.
assert.equal(JSON.stringify(run("campaignBounds(1)")),"[576,0,768,432]");
assert.equal(JSON.stringify(run("campaignBounds(4)")),"[0,456,480,270]");
assert.equal(JSON.stringify(run("campaignBounds(13)")),"[1440,996,480,270]");
assert.equal(run("campaignActive({kind:'christmas',started_at:100,ends_at:160},159)"),true);
assert.equal(run("campaignActive({kind:'christmas',started_at:100,ends_at:160},160)"),false);
const wall=walk(run("campaignFrame(0,6)"));
assert.equal(wall.find(n=>n.tag==="clipPath").children.length,13);
assert.ok(wall.some(n=>n.tag==="image"));
assert.ok(wall.some(n=>n.textContent==="FELIZ"));
assert.ok(wall.some(n=>n.textContent==="NATAL"));
assert.notEqual(JSON.stringify(run("campaignFrame(0,1)")),JSON.stringify(run("campaignFrame(0,2)")));
for(let p=1;p<=13;p++)assert.doesNotThrow(()=>run("campaignFrame("+p+",6)"));
console.log("Christmas wall tests passed");

const christmas=JSON.parse(fs.readFileSync("campaigns/christmas.json","utf8")).scene;
run("var dynamicScene="+JSON.stringify(christmas));
const dynamic=walk(run("dynamicFrame(0,dynamicScene,10)"));
assert.ok(dynamic.some(n=>n.tag==="image"));
assert.ok(dynamic.some(n=>n.textContent==="FELIZ"));
assert.ok(dynamic.some(n=>n.textContent==="NATAL"));
assert.ok(dynamic.filter(n=>n.tag==="polygon").length>20);
assert.ok(dynamic.some(n=>n.tag==="radialGradient"));
assert.ok(dynamic.some(n=>n.tag==="image"&&n.attrs.href==="data:image/png;base64,"+run("monthlyLogo")));
assert.ok(walk(run("dynamicFrame(0,dynamicScene,3)")).some(n=>n.textContent==="Um Natal"));
assert.ok(walk(run("dynamicFrame(0,dynamicScene,23)")).some(n=>n.textContent==="obrigado!"));
assert.notEqual(JSON.stringify(run("dynamicFrame(0,dynamicScene,2)")),JSON.stringify(run("dynamicFrame(0,dynamicScene,3)")));
for(let p=1;p<=13;p++)assert.doesNotThrow(()=>run("dynamicFrame("+p+",dynamicScene,6)"));
console.log("Declarative scene checks passed");

const christmasArt=require("../tools/christmas_art");
const logo=run("monthlyLogo"),plates=[];
for(let phase=0;phase<3;phase++){
 for(let p=1;p<=13;p++){
  const svg=christmasArt(p,phase,logo);
  assert.equal(svg,christmasArt(p,phase,logo),"deterministic plates");
  assert.ok(svg.includes('viewBox="'+JSON.parse(JSON.stringify(run("campaignBounds("+p+")"))).join(" ")+'"'));
  assert.ok(svg.includes(p===1?'width="3840" height="2160"':'width="1920" height="1080"'));
  assert.equal(svg.includes("data:image/png;base64,"+logo),p===1);
  assert.ok(svg.includes('id="red"')&&svg.includes('id="goldText"'));
  assert.ok(!/NaN|Infinity|<filter|<animate|<script/.test(svg));
  assert.ok(svg.length<1500000,"bounded SVG source");
  if(p===4)plates.push(svg);
 }
}
assert.equal(new Set(plates).size,3);
assert.ok(plates[1].includes(">Feliz</text>")&&plates[1].includes(">Natal</text>"));
for(let phase=0;phase<3;phase++){
 const left=christmasArt(4,phase,logo),right=christmasArt(6,phase,logo);
 assert.equal(left.slice(left.indexOf("<defs>")),right.slice(right.indexOf("<defs>")),"one continuous wall canvas");
}
console.log("Cinematic Christmas plate checks passed");
