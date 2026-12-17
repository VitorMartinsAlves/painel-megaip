"use strict";
const {chromium}=require("playwright");
const {spawn,execFileSync}=require("node:child_process");
const fs=require("node:fs"),os=require("node:os"),path=require("node:path"),assert=require("node:assert/strict");
(async()=>{
 const dir=fs.mkdtempSync(path.join(os.tmpdir(),"megaip-react-")),url="http://127.0.0.1:18974";
 const server=spawn("python",["-c","from app import create_app; create_app("+JSON.stringify(dir)+",'test-admin-password').run(host='127.0.0.1',port=18974,use_reloader=False)"],{stdio:["ignore","ignore","inherit"]});
 let browser;
 try{
  for(let i=0;i<100;i++){try{if((await fetch(url+"/healthz")).ok)break}catch{}await new Promise(r=>setTimeout(r,100))}
  browser=await chromium.launch({channel:"chrome",headless:true});
  const page=await browser.newPage({viewport:{width:1440,height:900}}),errors=[];
  page.on("pageerror",e=>errors.push(e.message));
  await page.goto(url+"/admin");await page.getByLabel("Senha").fill("test-admin-password");await page.getByRole("button",{name:"Entrar",exact:true}).click();
  await page.getByRole("heading",{name:"Visão geral",exact:true}).waitFor();
  const id="a".repeat(32),out="c".repeat(32);
  const payload={id,secret:"b".repeat(64),hostname:"CORREDOR",kind:"standalone",outputs:[{id:out,name:"DISPLAY1",width:1080,height:1920}]};
  assert.ok((await page.request.post(url+"/api/fleet/checkin",{data:payload})).ok());
  await page.getByRole("link",{name:"Telas",exact:true}).click();
  await page.getByRole("button",{name:"Atualizar",exact:true}).click();
  await page.getByRole("button",{name:"Aprovar",exact:true}).click();
  await page.getByLabel("Nome da tela ou computador").fill("TV do Corredor");await page.getByRole("button",{name:"Aprovar dispositivo"}).click();
  await page.getByRole("heading",{name:"TV do Corredor"}).waitFor();
  await page.getByRole("link",{name:"Biblioteca",exact:true}).click();
  const clip=path.join(dir,"RH.mp4");
  execFileSync("ffmpeg",["-v","error","-f","lavfi","-i","testsrc2=size=180x320:rate=24","-t","3","-threads","1","-c:v","libx264","-pix_fmt","yuv420p",clip]);
  await page.getByRole("button",{name:"Adicionar mídia"}).click();
  await page.locator('input[type="file"]').setInputFiles(clip);
  await page.getByRole("button",{name:"Enviar 1 arquivo(s)"}).click();
  await page.getByText("Disponível",{exact:true}).waitFor({timeout:40000});
  await page.getByRole("link",{name:"Telas",exact:true}).click();
  await page.getByRole("button",{name:"Editar programação"}).click();
  await page.getByRole("heading",{name:"Programação",exact:true}).waitFor();
  await page.getByRole("button",{name:"Adicionar conteúdo",exact:true}).click();
  await page.getByRole("button",{name:/RH.*Conteúdo padrão/}).click();
  await page.getByRole("button",{name:"Adicionar 1 selecionado(s)"}).click();
  await page.getByRole("button",{name:"Publicar programação"}).click();
  await page.getByText("Programação publicada. Confira o estado do player.").waitFor();
  const saved=await page.request.get(url+"/api/fleet").then(r=>r.json());
  assert.equal(saved.rules.find(r=>r.target===id).normal.length,1);
  await page.locator('iframe[title="Prévia publicada"]').waitFor();
  assert.equal(await page.locator('iframe[title="Prévia publicada"]').getAttribute("src"),"/fleet-display/"+id+"/"+out);
  await page.frameLocator('iframe[title="Prévia publicada"]').locator("video:not([hidden])").waitFor({timeout:35000});
  await page.getByRole("link",{name:"Prévia ao vivo",exact:true}).click();
  await page.locator('iframe[title="Prévia publicada"]').waitFor();
  await page.getByRole("link",{name:"Resultados mensais",exact:true}).click();
  await page.getByLabel("Janeiro Instalações").fill("896");
  await page.getByRole("button",{name:"Publicar",exact:true}).first().click();
  await page.getByText("Painel publicado.",{exact:true}).waitFor();
  assert.equal((await page.request.get(url+"/api/state").then(r=>r.json())).data.months[0].installed,896);
  for(const label of ["Consolidado","Configurações","Diagnóstico","Backup"]){await page.getByRole("link",{name:label,exact:true}).click();await page.getByRole("heading",{level:1}).waitFor();}
  await page.setViewportSize({width:390,height:844});
  assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1),"Mobile overflow");
  assert.deepEqual(errors,[]);
  console.log("React admin: registration, upload, publication, preview, IXC navigation and responsive layout passed.");
 }finally{if(browser)await browser.close();server.kill();fs.rmSync(dir,{recursive:true,force:true})}
})().catch(e=>{console.error(e);process.exitCode=1});
