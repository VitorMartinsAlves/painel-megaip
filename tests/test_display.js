"use strict";
const assert=require("node:assert/strict"),vm=require("node:vm"),fs=require("node:fs");
function element(tag){return {tag,attrs:{},children:[],textContent:"",setAttribute(k,v){this.attrs[k]=String(v)},append(...nodes){this.children.push(...nodes)},replaceChildren(...nodes){this.children=nodes}}}
const context=vm.createContext({document:{getElementById:()=>element("div"),createElementNS:(_,tag)=>element(tag)},location:{pathname:"/display/1"},localStorage:{getItem:()=>null},console});
const script=fs.readFileSync("static/display.js","utf8");
vm.runInContext(fs.readFileSync("static/wall.js","utf8"),context);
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


const bounds=id=>Array.from(run("commercialBounds("+id+")"));
assert.throws(()=>bounds(1));
assert.deepEqual(bounds(4),[0,0,480,270]);
assert.deepEqual(bounds(13),[1440,540,480,270]);
for(const [w,h] of [[1920,1080],[1080,1080],[1920,540]]){
 const tile=id=>run("commercialTile("+id+","+w+","+h+")");
 const a=tile(4),b=tile(8);
 assert.ok(Math.abs((100-a.left)/a.width-(-b.left)/b.width)<1e-9);
 for(let id=2;id<=13;id++){
  const t=tile(id);
  assert.ok(t.left<=1e-6&&t.top<=1e-6&&t.left+t.width>=100-1e-6&&t.top+t.height>=100-1e-6);
 }
}
console.log("Physical wall geometry and shared crop boundaries passed");

// Wall previews promote the next item at boundaries and retain one looping video.
run('var loopClip={id:"a",started_at:100,ends_at:110,loop:true,loop_anchor:100};var nextClip={id:"a",started_at:110,ends_at:120,loop:true,loop_anchor:100};var sequence={active:loopClip,next:nextClip};');
assert.equal(run("WallView.clipKey(WallView.currentClip(sequence,109))"),"a:loop:100");
assert.equal(run("WallView.clipKey(WallView.currentClip(sequence,111))"),"a:loop:100");
assert.equal(run("WallView.currentClip({active:loopClip,next:null},112).id"),"a");
assert.equal(run("WallView.currentClip({active:loopClip,next:null},119)"),null);
assert.equal(run("WallView.position(loopClip,115,10)"),5);
assert.equal(run('WallView.currentClip({active:{id:"a",started_at:100,ends_at:110},next:{id:"b",started_at:120,ends_at:130}},115)'),null);
console.log("Wall playlist preview timing and loop continuity passed");
assert.equal(run('WallView.currentClip({active:{id:"a",started_at:100,ends_at:103},next:{id:"b",started_at:103,ends_at:106},queue:[{id:"c",started_at:106,ends_at:109}]},107).id'),"c");
