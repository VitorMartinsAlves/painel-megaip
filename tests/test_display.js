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
assert.equal(nodes.filter(n=>n.tag==="tspan"&&n.attrs.fill==="#00e642").length,2);
assert.equal(nodes.filter(n=>n.tag==="tspan"&&n.attrs.fill==="#00dfed").length,3);
assert.equal(nodes.filter(n=>n.tag==="path").length,7);
assert.ok(!textValues.includes("META BRUTA"));
assert.equal(run("annualMetrics(sample).remaining"),6402);
run("sample.goal=7998");
assert.equal(run("annualMetrics(sample).remaining"),0);
nodes=walk(run("consolidated(sample)"));
assert.equal(nodes.filter(n=>n.tag==="circle"&&n.attrs["stroke-dasharray"]).length,4);
run("sample.goal=null");
assert.equal(run("annualMetrics(sample).remaining"),null);
nodes=walk(run("consolidated(sample)"));
assert.equal(nodes.filter(n=>n.tag==="circle"&&n.attrs["stroke-dasharray"]).length,2);
console.log("Consolidated reference renderer checks passed");
