"use strict";
const $=id=>document.getElementById(id);
const names=["Janeiro","Fevereiro","Março","Abril","Maio","Junho","Julho","Agosto","Setembro","Outubro","Novembro","Dezembro"];
const panels=[4,8,9,6,5,10,7,12,3,2,11,13];
const keys=["installed","cancelled","additional"];
let token="",version=0,revision=null,dirty=false,busy=false,reauth=false,ixc=null,checkingIXC=false;
let campaign=null,backupPending=null,campaignOptions=null,scheduleDirty=false;
const drafts=new Set();
const fmt=n=>n===null?"—":n.toLocaleString("pt-BR");
async function api(path,method="GET",data){
 const controller=new AbortController(),timer=setTimeout(()=>controller.abort(),12000);
 try{
  const r=await fetch(path,{method,cache:"no-store",signal:controller.signal,headers:{"Content-Type":"application/json","X-CSRF-Token":token},...(data===undefined?{}:{body:JSON.stringify(data)})});
  if(!r.ok){let body={};try{body=await r.json()}catch{}const err=Error(body.error||"Falha na comunicação ("+r.status+").");err.status=r.status;throw err;}
  return await r.json();
 }finally{clearTimeout(timer)}
}
function setBusy(value){
 busy=value;
 for(const el of document.querySelectorAll("#state-form input,#state-form select,#login-form input,#login-form button,#state-form button,#reload,#logout,#ixc-mode,#ixc-save,#ixc-test,#ixc-sync,#campaign-duration,#campaign-start,#campaign-stop,#campaign-scene,#campaign-from,#campaign-to,#campaign-interval,#campaign-seconds,#campaign-enabled,#campaign-save,#backup-file,#backup-mode,#backup-validate,#backup-import"))el.disabled=value;
 applyIXCControls();applyBackupControls();
}
function error(e){$("error").textContent=e.message||String(e)}
function number(el){return el.value===""?null:el.valueAsNumber}
function saldo(i){
 const vals=keys.map(k=>number($(k+i)));
 $("balance"+i).textContent=fmt(vals[0]===null?null:vals[0]-(vals[1]??0)-(vals[2]??0));
}
function panelControls(p){
 const wrap=document.createElement("div");wrap.className="panel-controls";
 const state=document.createElement("span");state.id="publication"+p;state.className="publication-status";wrap.append(state);
 for(const [label,visible] of [["Publicar",true],["Ocultar (?)",false]]){
  const b=document.createElement("button");b.type="button";b.textContent=label;b.className=visible?"primary":"hide-panel";b.onclick=()=>publishPanel(p,visible);wrap.append(b);
 }
 return wrap;
}
function build(){
 $("panel-one-controls").append(panelControls(1));
 for(const id of ["compare1","compare2"])names.forEach((n,i)=>$(id).add(new Option(n,i+1)));
 names.forEach((n,i)=>{
  const tr=document.createElement("tr"),name=document.createElement("td");
  name.textContent=n;const small=document.createElement("small");small.textContent="Tela "+panels[i];name.append(small);tr.append(name);
  keys.forEach(k=>{const td=document.createElement("td"),input=document.createElement("input");input.type="number";input.min=0;input.max=100000000;input.step=1;input.id=k+i;input.placeholder="—";input.setAttribute("aria-label",n+" "+({installed:"instalações",cancelled:"cancelamentos",additional:"cancelamentos adicionais"}[k]));input.addEventListener("input",()=>saldo(i));td.append(input);tr.append(td)});
  const td=document.createElement("td");td.id="balance"+i;td.className="saldo";tr.append(td);const actions=document.createElement("td");actions.append(panelControls(panels[i]));tr.append(actions);$("months").append(tr);
 });
 [1,...panels].forEach((p,i)=>{const b=document.createElement("button");b.type="button";b.textContent=i===0?"Painel 01 — Consolidado":names[i-1];const s=document.createElement("small");s.textContent=i===0?"3840 × 2160":"Tela "+p+" · 1080p";b.append(s);b.onclick=()=>{document.querySelectorAll("#wall button").forEach(x=>x.classList.toggle("active",x===b));$("preview").src="/display/"+p;$("open-preview").href="/display/"+p;$("preview-title").textContent="Painel "+String(p).padStart(2,"0")+" — "+(i===0?"Consolidado":names[i-1]);};$("wall").append(b);if(i===0)b.classList.add("active")});
}
function loadFields(s,preserve=false){
 if(!preserve)drafts.clear();
 version=s.version;revision=s.revision??null;const d=s.data;
 if(!drafts.has(1)){
  for(const k of ["year","goal","slogan","footer"])$(k).value=d[k]??"";
  $("compare1").value=d.compare[0];$("compare2").value=d.compare[1];
 }
 d.months.forEach((m,i)=>{if(!drafts.has(panels[i])){keys.forEach(k=>$(k+i).value=m[k]??"");saldo(i)}});
 for(const p of [1,...panels]){
  const visible=d.published?.[String(p)]!==false;
  const el=$("publication"+p);el.textContent=visible?"Publicado":"Oculto";el.classList.toggle("is-hidden",!visible);
 }
 $("updated").textContent=s.updated?"Última publicação: "+new Date(s.updated).toLocaleString("pt-BR")+" · versão "+version:"Nenhuma publicação";
 dirty=drafts.size>0;
}
async function editor(){
 await refreshIXC(true);await refreshCampaign(true);await refreshBackupStatus();loadFields(await api("/api/state"));$("login").hidden=true;$("editor").hidden=false;$("logout").hidden=false;
}
async function recoverAuth(){
 reauth=true;$("login").hidden=false;$("editor").hidden=true;$("logout").hidden=true;
 $("error").textContent="Sessão expirada. Entre novamente; seu rascunho foi preservado nesta aba.";
}
$("login-form").onsubmit=async e=>{
 e.preventDefault();if(busy)return;const password=$("password").value;setBusy(true);$("error").textContent="";
 try{
  const current=await api("/api/session");token=current.csrf;
  const s=await api("/api/login","POST",{password});token=s.csrf;$("password").value="";
  if(reauth){reauth=false;$("login").hidden=true;$("editor").hidden=false;$("logout").hidden=false;$("status").textContent="Sessão recuperada. Revise e publique novamente.";}
  else await editor();
 }catch(e){error(e)}finally{setBusy(false)}
};
$("state-form").oninput=e=>{
 const match=e.target.id.match(/^(installed|cancelled|additional)(\d+)$/);
 drafts.add(match?panels[Number(match[2])]:1);dirty=true;
 $("status").textContent="Alterações não publicadas.";
};
$("state-form").onsubmit=e=>e.preventDefault();
async function publishPanel(p,visible){
 if(busy||checkingIXC)return;
 const body={revision,published:visible};
 if(visible&&p===1){
  for(const k of ["year","goal","slogan","footer","compare1","compare2"])if(!$(k).reportValidity())return;
  body.settings={year:number($("year")),goal:number($("goal")),slogan:$("slogan").value,footer:$("footer").value,compare:[Number($("compare1").value),Number($("compare2").value)]};
 }else if(visible&&ixc?.mode!=="ixc"){
  const i=panels.indexOf(p);
  for(const k of keys)if(!$(k+i).reportValidity())return;
  body.month=Object.fromEntries(keys.map(k=>[k,number($(k+i))]));
 }
 $("error").textContent="";setBusy(true);
 try{
  const s=await api("/api/panels/"+p,"PUT",body);
  if(visible)drafts.delete(p);
  loadFields(s,true);
  $("status").textContent="Painel "+String(p).padStart(2,"0")+(visible?" publicado.":" oculto. Valores preservados.")+(dirty?" Há outros rascunhos não publicados.":"");
 }catch(e){if(e.status===401||e.status===403)await recoverAuth();else error(e)}finally{setBusy(false)}
}
$("reload").onclick=async()=>{if(busy||dirty&&!confirm("Descartar alterações não publicadas?"))return;setBusy(true);try{await editor();$("status").textContent="Dados recarregados.";$("error").textContent=""}catch(e){error(e)}finally{setBusy(false)}};
$("logout").onclick=async()=>{if(busy||dirty&&!confirm("Descartar alterações não publicadas?"))return;setBusy(true);try{await api("/api/logout","POST",{});dirty=false;location.reload()}catch(e){error(e)}finally{setBusy(false)}};
window.addEventListener("beforeunload",e=>{if(dirty){e.preventDefault();e.returnValue=""}});
function applyIXCControls(){
 const automatic=ixc?.mode==="ixc";
 $("year").disabled=busy||automatic;
 for(const el of document.querySelectorAll("#months input"))el.disabled=busy||automatic;
 $("ixc-save").disabled=busy||!ixc||$("ixc-mode").value===ixc.mode||($("ixc-mode").value==="ixc"&&!ixc.configured);
 $("ixc-test").disabled=busy||!ixc?.configured||ixc.running;
 $("ixc-sync").disabled=busy||!automatic||!ixc?.configured||ixc.running;
}
async function refreshIXC(reset=false){
 const previous=ixc?.mode, selection=$("ixc-mode").value;
 ixc=await api("/api/ixc/settings");
 if(reset||previous!==ixc.mode||!previous)$("ixc-mode").value=ixc.mode;
 else $("ixc-mode").value=selection;
 const auto=ixc.mode==="ixc";
 const last=ixc.last_success?" · Última sincronização: "+new Date(ixc.last_success).toLocaleString("pt-BR"):"";
 $("ixc-status").textContent=(auto?"Automático · intervalo de "+ixc.interval_minutes+" min":"Manual · nenhuma consulta automática")+(ixc.running?" · Consultando…":"")+last+(ixc.last_error?" · "+ixc.last_error:"");
 $("ixc-help").textContent=!ixc.configured?"Para ativar, configure IXC_URL e IXC_TOKEN no .env do servidor e reinicie o serviço. O modo manual continua disponível.":auto?"Instalações = ativações contratuais; cancelamentos = todos os contratos cancelados. A categoria adicional fica vazia. Meta, slogan e comparação continuam manuais. Ao voltar ao modo manual, os números manuais anteriores serão restaurados.":"O modo manual preserva suas entradas. A integração usa datas contratuais do IXC; confirme os critérios comerciais antes de ativar.";
 applyIXCControls();
}
$("ixc-mode").onchange=applyIXCControls;
$("ixc-save").onclick=async()=>{
 if(busy||!ixc)return;
 const mode=$("ixc-mode").value;
 if(dirty&&!confirm("Descartar alterações não publicadas?"))return;
 if(mode==="ixc"&&!confirm("Ativar contagem por datas contratuais? Todos os cancelamentos serão agrupados e os adicionais ficarão vazios após a primeira sincronização. Seus números manuais serão preservados."))return;
 if(mode==="manual"&&!confirm("Voltar ao modo manual e restaurar os números manuais anteriores?"))return;
 setBusy(true);$("error").textContent="";
 try{await api("/api/ixc/settings","PUT",{mode});await editor();$("ixc-message").textContent="Modo atualizado."}
 catch(e){if(e.status===401||e.status===403)await recoverAuth();else error(e)}
 finally{setBusy(false)}
};
$("ixc-test").onclick=async()=>{
 if(busy)return;setBusy(true);$("error").textContent="";
 try{await api("/api/ixc/test","POST",{});$("ixc-message").textContent="Conexão e consulta de ativações confirmadas."}
 catch(e){if(e.status===401||e.status===403)await recoverAuth();else error(e)}
 finally{setBusy(false)}
};
$("ixc-sync").onclick=async()=>{
 if(busy)return;setBusy(true);$("error").textContent="";
 try{await api("/api/ixc/sync","POST",{});$("ixc-message").textContent="Sincronização solicitada."}
 catch(e){if(e.status===401||e.status===403)await recoverAuth();else error(e)}
 finally{setBusy(false)}
};
function applyBackupControls(){
 const file=$("backup-file").files[0];
 $("backup-mode").disabled=busy||!file||!file.name.toLowerCase().endsWith(".json");
 $("backup-validate").disabled=busy||!file;
 $("backup-import").disabled=busy||!backupPending;
}
function clearBackupPreview(){
 backupPending=null;$("backup-preview").hidden=true;$("backup-message").textContent="";applyBackupControls();
}
$("backup-file").onchange=clearBackupPreview;
$("backup-mode").onchange=clearBackupPreview;
async function refreshBackupStatus(){
 const s=await api("/api/backup/status");
 $("backup-recovery").hidden=!s.recovery_available;
 $("backup-recovery-info").textContent=s.recovery_available?"Última cópia de segurança: "+new Date(s.recovery_at).toLocaleString("pt-BR"):"Uma cópia dos dados atuais é guardada automaticamente antes de importar.";
}
function showBackupPreview(s){
 const d=s.data;
 const count=Object.values(d.published??{}).filter(v=>v===false).length;
 $("backup-summary").textContent="Ano "+d.year+" · Meta "+fmt(d.goal)+" · Fonte após importar: "+(s.mode==="ixc"?"Automático — IXC":"Manual")+" · "+count+" painel(is) oculto(s) · Painel 01 "+(d.published?.["1"]===false?"oculto":"visível")+". Slogan: "+d.slogan+" · Rodapé: "+d.footer+" · Comparação: "+d.compare.map(i=>names[i-1]).join(" / ");
 const tbody=$("backup-months");tbody.replaceChildren();
 d.months.forEach((m,i)=>{
  const tr=document.createElement("tr");
  for(const value of [names[i],fmt(m.installed),fmt(m.cancelled),fmt(m.additional),d.published?.[String(panels[i])]===false?"Oculto":"Visível"]){
   const td=document.createElement("td");td.textContent=value;tr.append(td);
  }
  tbody.append(tr);
 });
 $("backup-preview").hidden=false;
}
$("backup-validate").onclick=async()=>{
 if(busy)return;
 const file=$("backup-file").files[0];if(!file)return;
 clearBackupPreview();setBusy(true);
 try{
  if(file.size>16384)throw Error("Arquivo acima de 16 KB.");
  const ext=file.name.split(".").pop().toLowerCase();
  if(!["json","csv"].includes(ext))throw Error("Selecione um arquivo JSON ou CSV.");
  const mode=$("backup-mode").value;
  const body={format:ext,content:await file.text(),restore_ixc:mode==="ixc",use_manual_snapshot:mode==="manual"};
  const s=await api("/api/backup/preview","POST",body);
  backupPending={body:{...body,revision:s.revision,fingerprint:s.fingerprint},mode:s.mode};
  showBackupPreview(s);$("backup-message").textContent="Arquivo válido. Nenhum dado foi alterado.";
 }catch(e){if(e.status===401||e.status===403)await recoverAuth();else $("backup-message").textContent=e.message}
 finally{setBusy(false)}
};
$("backup-import").onclick=async()=>{
 if(busy||!backupPending)return;
 if(!confirm("Substituir os indicadores publicados e aplicar as configurações do arquivo? Uma cópia dos dados anteriores será guardada. "+(dirty?"Os rascunhos desta aba serão descartados. ":"")+(backupPending.mode==="ixc"?"O IXC poderá atualizar os números após a importação.":"O modo manual será utilizado.")))return;
 const pending=backupPending;setBusy(true);
 try{
  const s=await api("/api/backup/import","POST",pending.body);
  loadFields(s);clearBackupPreview();$("backup-file").value="";
  $("backup-message").textContent="Importação concluída. Os telões receberão os novos dados.";
  $("backup-recovery").hidden=false;
  try{await refreshIXC(true);await refreshBackupStatus()}catch(e){$("backup-message").textContent+=" Recarregue a página para atualizar o status.";}
 }catch(e){
  if(e.status===401||e.status===403)await recoverAuth();
  else{if(e.status===409)clearBackupPreview();$("backup-message").textContent=e.message;}
 }finally{setBusy(false)}
};
function localDate(seconds){
 const d=new Date(seconds*1000);return new Date(d.getTime()-d.getTimezoneOffset()*60000).toISOString().slice(0,16);
}
function updateCampaignPreview(){
 const url="/campaign-preview?scene="+encodeURIComponent($("campaign-scene").value);
 if($("campaign-preview").getAttribute("src")!==url)$("campaign-preview").src=url;
 $("campaign-preview-link").href=url;
}
function showCampaign(){
 const active=campaign&&campaign.kind!=="indicators"&&campaign.ends_at>Date.now()/1000;
 const name=campaignOptions?.catalog.find(c=>c.id===campaign?.kind)?.title??campaign?.kind;
 $("campaign-status").textContent=active?name+" · "+(campaign.mode==="scheduled"?"programação":"manual")+" até "+new Date(campaign.ends_at*1000).toLocaleTimeString("pt-BR"):"Modo indicadores.";
 const s=campaignOptions?.schedule;
 if(s){const now=Date.now()/1000;let next=Math.max(s.start_at,s.start_at+Math.ceil((now-s.start_at)/s.interval_seconds)*s.interval_seconds);$("campaign-schedule-status").textContent=!s.enabled?"Programação desativada.":next>=s.end_at?"Programação encerrada.":"Programação ativa · próxima exibição: "+new Date(next*1000).toLocaleString("pt-BR");}
}
async function refreshCampaign(reset=false){
 campaign=await api("/api/campaign");campaignOptions=await api("/api/campaign/schedule");
 if(reset||!scheduleDirty){
  const s=campaignOptions.schedule,sel=$("campaign-scene");sel.replaceChildren(...campaignOptions.catalog.map(c=>new Option(c.title,c.id)));
  sel.value=s.scene_id;$("campaign-from").value=localDate(s.start_at);$("campaign-to").value=localDate(s.end_at);
  $("campaign-interval").value=s.interval_seconds/60;$("campaign-seconds").value=s.duration_seconds;$("campaign-enabled").checked=s.enabled;updateCampaignPreview();scheduleDirty=false;
 }
 showCampaign();
}
for(const id of ["campaign-scene","campaign-from","campaign-to","campaign-interval","campaign-seconds","campaign-enabled"]){
 $(id).onchange=()=>{scheduleDirty=true;if(id==="campaign-scene")updateCampaignPreview();};
}
$("campaign-save").onclick=async()=>{
 if(busy||checkingIXC)return;
 const body={scene_id:$("campaign-scene").value,enabled:$("campaign-enabled").checked,start_at:Math.floor(new Date($("campaign-from").value).getTime()/1000),end_at:Math.floor(new Date($("campaign-to").value).getTime()/1000),interval_seconds:Number($("campaign-interval").value)*60,duration_seconds:Number($("campaign-seconds").value)};
 setBusy(true);$("error").textContent="";
 try{await api("/api/campaign/schedule","PUT",body);await refreshCampaign(true)}
 catch(e){if(e.status===401||e.status===403)await recoverAuth();else error(e)}
 finally{setBusy(false)}
};
async function changeCampaign(kind){
 if(busy||checkingIXC)return;
 if(kind!=="indicators"&&!confirm("Exibir a campanha nas 13 telas agora?"))return;
 if(kind==="indicators"&&!confirm("Voltar aos indicadores e desativar a programação automática?"))return;
 setBusy(true);$("error").textContent="";
 try{await api("/api/campaign","PUT",{kind,duration_minutes:Number($("campaign-duration").value)});await refreshCampaign(kind==="indicators")}
 catch(e){if(e.status===401||e.status===403)await recoverAuth();else error(e)}
 finally{setBusy(false)}
}
$("campaign-start").onclick=()=>changeCampaign($("campaign-scene").value);
$("campaign-stop").onclick=()=>changeCampaign("indicators");
setInterval(async()=>{
 if(busy||checkingIXC||$("editor").hidden)return;
 checkingIXC=true;
 try{
  await refreshIXC();
  await refreshCampaign();
  if(!busy&&!dirty){
   const s=await api("/api/state");
   if(!busy&&!dirty&&s.revision!==revision)loadFields(s);
  }
 }catch(e){if(e.status===401||e.status===403)await recoverAuth();}
 finally{checkingIXC=false;}
},5000);
build();applyBackupControls();
(async()=>{try{const s=await api("/api/session");token=s.csrf;if(s.admin)await editor();else $("login").hidden=false}catch(e){$("login").hidden=false;error(e)}})();
