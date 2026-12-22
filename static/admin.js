"use strict";
const $=id=>document.getElementById(id);
const names=["Janeiro","Fevereiro","Março","Abril","Maio","Junho","Julho","Agosto","Setembro","Outubro","Novembro","Dezembro"];
const panels=[4,8,9,6,5,10,7,12,3,2,11,13];
const keys=["installed","cancelled","additional"];
let token="",version=0,revision=null,dirty=false,busy=false,reauth=false,ixc=null,checkingIXC=false;
let campaign=null,backupPending=null,campaignOptions=null,scheduleDirty=false;
const drafts=new Set();
let pageId="indicators",selectedPanel=0,publishedData=null;
const pageNames={fleet:"Telas e programação",indicators:"Resultados mensais",consolidated:"Consolidado",screens:"Prévia ao vivo",campaigns:"Biblioteca de mídias",integration:"Integração IXC",backup:"Importar e exportar",diagnostics:"Diagnóstico dos telões"};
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
// A preview is disposable. Recreate its browsing context rather than
// navigating an existing iframe, which adds entries to joint session history.
function setPreview(id,url=null){
 const old=$(id);
 if(old.getAttribute("src")===url)return;
 const frame=old.cloneNode(false);
 if(url===null)frame.removeAttribute("src");else frame.setAttribute("src",url);
 old.replaceWith(frame);
}
function renderRoute(focus=false){
 const key=location.hash.slice(1);
 const next=Object.prototype.hasOwnProperty.call(pageNames,key)?key:"indicators";
 const changed=next!==pageId;pageId=next;
 for(const el of document.querySelectorAll("[data-page]"))el.hidden=el.dataset.page!==pageId;
 for(const el of document.querySelectorAll("[data-nav]")){if(el.dataset.nav===pageId)el.setAttribute("aria-current","page");else el.removeAttribute("aria-current");}
 $("breadcrumb-current").textContent=pageNames[pageId];
 $("status").textContent=changed?"":$("status").textContent;
 document.title="Mega IP | "+pageNames[pageId];
 setPreview("preview",pageId==="screens"&&!$("editor").hidden&&$("live-destination").value==="legacy"?"/display/"+selectedPanel:null);
 $("preview").classList.toggle("wall-full",selectedPanel===0);
 updateCampaignPreview();
 if(typeof FleetUI!=="undefined")FleetUI.route();
 if(pageId==="diagnostics"&&!$("editor").hidden)refreshDiagnostics();
 if(focus&&changed&&!$("editor").hidden){window.scrollTo(0,0);$("page-title-"+pageId).focus({preventScroll:true});}
}
window.addEventListener("hashchange",()=>renderRoute(true));
let diagnosticsBusy=false;
async function refreshDiagnostics(){
 if(diagnosticsBusy||$("editor").hidden||pageId!=="diagnostics")return;
 diagnosticsBusy=true;
 try{
  const data=await api("/api/player/diagnostics");
  if(pageId!=="diagnostics"||$("editor").hidden)return;
  const root=$("diagnostics-clients");root.replaceChildren();
  $("diagnostics-status").textContent=data.clients.length?data.clients.length+" player(s) com relatório recebido.":"Nenhuma telemetria recebida. Verifique se o player atualizado está rodando.";
  for(const [i,entry] of data.clients.entries()){
   const r=entry.report,card=document.createElement("article");card.className="diagnostics-card";
   const heading=document.createElement("h3");heading.textContent="Player "+(i+1)+" · "+(entry.fresh?"Relatório recente":"Sem atualização recente");card.append(heading);
   const status=document.createElement("p");status.textContent="Recebido há "+entry.age_seconds+" s · "+({offline:"Sem acesso ao servidor",protected:"Proteção de memória",transition:"Transição",campaign:"Campanha",indicators:"Indicadores"}[r.mode]||r.mode);card.append(status);
   const grid=document.createElement("div");grid.className="metrics diagnostics-metrics";
   const metrics=[["Telas detectadas",r.connected+" / "+r.configured],["CPU do processo",fmt(r.cpu_percent)+"%"],["RAM do processo",fmt(r.ram_mb)+" MB"],["RAM disponível",r.available_mb<0?"—":fmt(r.available_mb)+" MB"],["Quadros/s submetidos",r.renderer==="dcomp-shared"?fmt(r.batch_fps):"—"],["Tempo médio por lote",fmt(r.mean_ms)+" ms"],["Maior tempo por lote",fmt(r.max_ms)+" ms"],["Preparação da cena",fmt(r.decode_ms)+" ms"],["Pixels ativos",fmt(r.pixels)],["Renderizador",({"gdi-bitblt":"GDI nativo","gdi-plus":"GDI+","mixed":"GDI / GDI+","idle":"Sem atividade","dcomp-shared":"DirectComposition compartilhado"}[r.renderer]||r.renderer)],["Quadros enviados",r.video_frames??"—"],["Submissões descartadas",r.video_skipped??"—"],["Último resultado do vídeo",({"idle":"Aguardando","starting":"Preparando","playing":"Reproduzindo","finished":"Encerrado","interrupted":"Interrompido","watchdog":"Sem avanço","launch-error":"Falha ao iniciar"}[r.video_status]||r.video_status||"—")],["Direct3D 11 (adaptador padrão)",({available:"Disponível",unavailable:"Indisponível",unknown:"Não verificado"}[r.d3d11]||"—")]];
   for(const [label,value] of metrics){const box=document.createElement("div");box.className="metric";const title=document.createElement("span"),number=document.createElement("strong");title.textContent=label;number.textContent=value;box.append(title,number);grid.append(box);}
   card.append(grid);
   const missing=Array.from({length:13},(_,j)=>j+1).filter(p=>!r.panels.includes(p));
   const note=document.createElement("p");note.className="hint";note.textContent=(missing.length?"Painéis não detectados: "+missing.join(", ")+". ":"Todos os 13 painéis mapeados detectados. ")+(r.low_memory?"Campanhas suspensas por memória insuficiente.":"")+" Quadros submetidos e descartes são do renderer, não medição física de cada monitor.";card.append(note);root.append(card);
  }
 }catch(e){if(pageId==="diagnostics")$("diagnostics-status").textContent="Não foi possível consultar a telemetria: "+e.message;}
 finally{diagnosticsBusy=false;}
}
$("diagnostics-refresh").onclick=refreshDiagnostics;
setInterval(refreshDiagnostics,10000);
function refreshDraftUI(){
 const count=drafts.size,monthly=count-(drafts.has(1)?1:0);
 $("draft-banner").hidden=count===0&&!scheduleDirty;
 $("draft-count").textContent=(count?(count===1?"1 painel com rascunho":count+" painéis com rascunhos"):"")+(scheduleDirty?(count?" · ":"")+"Programação não salva":"");
 $("nav-schedule-draft").hidden=!scheduleDirty;
 for(const [id,n] of [["indicators",monthly],["consolidated",drafts.has(1)?1:0]]){const el=$("nav-draft-"+id);el.hidden=!n;el.textContent=n;}
 for(const p of [1,...panels]){
  const el=$("publication"+p);const visible=publishedData?.published?.[String(p)]!==false;
  el.textContent=(visible?"Publicado":"Oculto")+(drafts.has(p)?" · Rascunho":"");el.classList.toggle("is-hidden",!visible);el.classList.toggle("has-draft",drafts.has(p));
 }
 applyMonthFilter();
}
function applyMonthFilter(){
 const filter=$("month-filter").value;let shown=0;
 [...$("months").rows].forEach((row,i)=>{const p=panels[i],visible=publishedData?.published?.[String(p)]!==false;const match=filter==="all"||filter==="draft"&&drafts.has(p)||filter==="visible"&&visible||filter==="hidden"&&!visible;row.hidden=!match;if(match)shown++;});
 $("month-empty").hidden=shown!==0;
}
$("month-filter").onchange=applyMonthFilter;
function updateMetrics(d){
 const sum=k=>{const v=d.months.map(m=>m[k]).filter(n=>n!==null&&n!==undefined);return v.length?v.reduce((a,b)=>a+b,0):null};
 const installed=sum("installed"),cancelled=sum("cancelled"),additional=sum("additional");
 $("metric-installed").textContent=fmt(installed);$("metric-cancelled").textContent=fmt(cancelled===null&&additional===null?null:(cancelled??0)+(additional??0));
 const known=d.months.filter(m=>m.installed!==null);const balance=known.length?known.reduce((n,m)=>n+m.installed-(m.cancelled??0)-(m.additional??0),0):null;
 $("metric-balance").textContent=fmt(balance);$("metric-year").textContent="Ano "+d.year;
 $("metric-visible").textContent=[1,...panels].filter(p=>d.published?.[String(p)]!==false).length+" / 13";
 for(const b of document.querySelectorAll("#wall button")){const p=Number(b.dataset.panel),visible=d.published?.[String(p)]!==false;b.classList.toggle("screen-hidden",!visible);b.querySelector("small").textContent=(p===1?"4K":"Tela "+p+" · 1080p")+" · "+(visible?"Publicado":"Oculto");}
}
function error(e){$("error").textContent=e.message||String(e)}
function number(el){return el.value===""?null:el.valueAsNumber}
function saldo(i){
 const vals=keys.map(k=>number($(k+i)));
 const value=vals[0]===null?null:vals[0]-(vals[1]??0)-(vals[2]??0);const el=$("balance"+i);el.textContent=fmt(value);el.classList.toggle("negative",value!==null&&value<0);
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
 [1,...panels].forEach((p,i)=>{
  const b=document.createElement("button");b.type="button";b.dataset.panel=p;b.textContent=i===0?"Painel 01 — Consolidado":names[i-1];
  const s=document.createElement("small");s.textContent=i===0?"3840 × 2160":"Tela "+p+" · 1080p";b.append(s);
  b.onclick=()=>selectLivePanel(p);$("wall").append(b);b.setAttribute("aria-pressed","false");
  $("commercial-view").add(new Option("Painel "+String(p).padStart(2,"0")+(p===1?" — Logo":""),String(p)));
 });
 $("preview-all").onclick=()=>selectLivePanel(0);
 selectLivePanel(0);

}
function selectLivePanel(p){
 selectedPanel=p;
 $("preview-all").setAttribute("aria-pressed",String(p===0));
 $("preview-all").classList.toggle("primary",p===0);
 document.querySelectorAll("#wall button").forEach(x=>{const active=Number(x.dataset.panel)===p;x.classList.toggle("active",active);x.setAttribute("aria-pressed",String(active));});
 if(pageId==="screens"&&!$("editor").hidden)setPreview("preview","/display/"+p);
 $("preview").classList.toggle("wall-full",p===0);
 $("open-preview").href="/display/"+p;
 $("preview-title").textContent=p===0?"Videowall completo · 13 telas":"Painel "+String(p).padStart(2,"0")+" — "+(p===1?"Consolidado":names[panels.indexOf(p)]);
}
function loadFields(s,preserve=false){
 if(!preserve)drafts.clear();
 version=s.version;revision=s.revision??null;const d=s.data;publishedData=d;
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
 dirty=drafts.size>0;updateMetrics(d);refreshDraftUI();
}
async function editor(){
 await refreshIXC(true);await refreshCampaign(true);await refreshBackupStatus();loadFields(await api("/api/state"));$("login").hidden=true;$("editor").hidden=false;$("logout").hidden=false;renderRoute();
}
async function recoverAuth(){
 reauth=true;setPreview("preview");clearCommercialPreview();$("login").hidden=false;$("editor").hidden=true;$("logout").hidden=true;
 $("error").textContent="Sessão expirada. Entre novamente; seu rascunho foi preservado nesta aba.";
}
$("login-form").onsubmit=async e=>{
 e.preventDefault();if(busy)return;const password=$("password").value;setBusy(true);$("error").textContent="";
 try{
  const current=await api("/api/session");token=current.csrf;
  const s=await api("/api/login","POST",{username:$("username").value,password});token=s.csrf;$("password").value="";
  if(!s.admin){if(location.pathname!=="/admin")location.replace("/admin");else $("error").textContent="Contas de equipe precisam da interface moderna. Solicite ao TI a instalação do frontend.";return;}
  if(reauth){reauth=false;$("login").hidden=true;$("editor").hidden=false;$("logout").hidden=false;$("status").textContent="Sessão recuperada. Revise e publique novamente.";renderRoute();}
  else await editor();
 }catch(e){error(e)}finally{setBusy(false)}
};
$("state-form").oninput=e=>{
 if(e.target.id==="month-filter")return;
 const match=e.target.id.match(/^(installed|cancelled|additional)(\d+)$/);
 drafts.add(match?panels[Number(match[2])]:1);dirty=true;refreshDraftUI();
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
$("reload").onclick=async()=>{if(busy||(dirty||scheduleDirty)&&!confirm("Descartar alterações não publicadas?"))return;setBusy(true);try{await editor();$("status").textContent="Dados recarregados.";$("error").textContent=""}catch(e){error(e)}finally{setBusy(false)}};
$("logout").onclick=async()=>{if(busy||(dirty||scheduleDirty)&&!confirm("Descartar alterações não publicadas?"))return;setBusy(true);try{await api("/api/logout","POST",{});dirty=false;scheduleDirty=false;location.reload()}catch(e){error(e)}finally{setBusy(false)}};
window.addEventListener("beforeunload",e=>{if(dirty||scheduleDirty){e.preventDefault();e.returnValue=""}});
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
 const auto=ixc.mode==="ixc";$("source-pill").textContent=auto?"Fonte: IXC automático":"Fonte: manual";
 const last=ixc.last_success?" · Última sincronização: "+new Date(ixc.last_success).toLocaleString("pt-BR"):"";
 $("ixc-status").textContent=(auto?"Automático · intervalo de "+ixc.interval_minutes+" min":"Manual · nenhuma consulta automática")+(ixc.running?" · Consultando…":"")+last+(ixc.last_error?" · "+ixc.last_error:"");
 $("ixc-help").textContent=!ixc.configured?"Para ativar, configure IXC_URL e IXC_TOKEN no .env do servidor e reinicie o serviço. O modo manual continua disponível.":auto?"Instalações = ativações contratuais; cancelamentos = todos os contratos cancelados. A categoria adicional fica vazia. Meta, slogan e comparação continuam manuais. Ao voltar ao modo manual, os números manuais anteriores serão restaurados.":"O modo manual preserva suas entradas. A integração usa datas contratuais do IXC; confirme os critérios comerciais antes de ativar.";
 applyIXCControls();
}
$("ixc-mode").onchange=applyIXCControls;
$("ixc-save").onclick=async()=>{
 if(busy||!ixc)return;
 const mode=$("ixc-mode").value;
 if((dirty||scheduleDirty)&&!confirm("Descartar alterações não publicadas?"))return;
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
let selectedCommercial=null,librarySignature="",uploading=false;
const mediaURL=item=>"/api/commercials/media/"+encodeURIComponent(item.id)+"/"+encodeURIComponent(item.sha256);
function clearCommercialPreview(){
 const v=$("campaign-preview");v.pause();v.removeAttribute("src");v.load();$("commercial-stage").classList.add("preview-empty");updateCommercialControls();
}
const previewVideo=$("campaign-preview");
function clockLabel(s){s=Math.floor(Number.isFinite(s)?s:0);return Math.floor(s/60)+":"+String(s%60).padStart(2,"0");}
function updateCommercialControls(){
 const v=previewVideo,ready=!!v.getAttribute("src")&&Number.isFinite(v.duration)&&v.duration>0;
 $("commercial-play").disabled=!ready;$("commercial-seek").disabled=!ready;
 $("commercial-play").textContent=v.paused?"Reproduzir":"Pausar";
 $("commercial-seek").max=ready?v.duration:0;$("commercial-seek").value=ready?v.currentTime:0;
 $("commercial-time").textContent=clockLabel(v.currentTime)+" / "+clockLabel(v.duration);
}
function mountCommercialPreview(){
 const id=Number($("commercial-view").value),root=$("commercial-stage"),v=previewVideo;
 const wasPlaying=!v.paused;
 root.replaceChildren(WallView.mount(v,id,true));root.classList.toggle("preview-empty",!v.getAttribute("src"));
 // Logo-only mode retains a single attached video so controls and selection
 // remain usable without creating a new decoder or fetching again.
 if(id===1){v.hidden=true;root.append(v);}else v.hidden=false;
 if(wasPlaying&&v.paused)v.play().catch(()=>{});
 updateCommercialControls();
}
$("commercial-view").onchange=mountCommercialPreview;
$("commercial-play").onclick=()=>{if(previewVideo.paused)previewVideo.play().catch(()=>{});else previewVideo.pause();};
$("commercial-seek").oninput=()=>{if(Number.isFinite(previewVideo.duration))previewVideo.currentTime=Number($("commercial-seek").value);};
for(const event of ["loadedmetadata","durationchange","timeupdate","play","pause","ended","emptied"])previewVideo.addEventListener(event,updateCommercialControls);
previewVideo.addEventListener("error",()=>{if(!previewVideo.hasAttribute("src"))return;updateCommercialControls();$("commercial-preview-title").textContent="Não foi possível reproduzir neste navegador. Verifique se ele suporta vídeo H.264 ou abra a página no Chrome/Edge.";});
mountCommercialPreview();
function updateCampaignPreview(){
 const item=campaignOptions?.items.find(i=>i.id===selectedCommercial&&i.status==="ready");
 const v=$("campaign-preview");
 if(pageId!=="campaigns"||$("editor").hidden||!item){if(v.hasAttribute("src"))clearCommercialPreview();return;}
 const url=mediaURL(item);
 if(v.getAttribute("src")!==url){v.src=url;v.load();updateCommercialControls();}
 $("commercial-stage").classList.remove("preview-empty");if(!v.error)$("commercial-preview-title").textContent=item.title;
}
function showCampaign(){
 const active=campaignOptions?.playback.active,next=campaignOptions?.playback.next;
 $("campaign-status").textContent=active?"Exibição: "+active.title:"Modo indicadores";
 $("campaign-schedule-status").textContent=next?"Próximo: "+next.title+" · "+new Date(next.started_at*1000).toLocaleString("pt-BR"):campaignOptions?.settings.enabled?"Nenhum vídeo habilitado.":"Programação desativada.";
}
function updateConversionProgress(items){
 for(const item of items){
  const root=document.getElementById("conversion-"+item.id);
  if(!root)continue;
  const p=root.querySelector("progress"),text=root.querySelector(".conversion-percent"),eta=root.querySelector(".conversion-eta"),c=item.conversion;
  const known=Number.isFinite(c?.percent);
  if(known)p.value=Math.max(0,Math.min(99,c.percent));else p.removeAttribute("value");
  text.textContent=known?Math.floor(c.percent)+"%":"Preparando…";
  const stale=Number.isFinite(c?.updated_at)&&Date.now()/1000-c.updated_at>15;
  if(c?.phase==="finalizing")eta.textContent="Finalizando e verificando arquivo…";
  else if(stale)eta.textContent="Aguardando atualização do conversor…";
  else if(Number.isFinite(c?.eta_seconds)){
   const s=Math.max(1,Math.ceil(c.eta_seconds)),m=Math.floor(s/60),h=Math.floor(m/60);
   eta.textContent="Restam aproximadamente "+(h?h+" h "+m%60+" min":m?m+" min "+s%60+" s":s+" s");
  }else eta.textContent="Calculando tempo restante…";
 }
}
function renderLibrary(){
 const items=campaignOptions.items, signature=JSON.stringify(items.map(({conversion,...item})=>item));
 if(signature===librarySignature){updateConversionProgress(items);return;}
 librarySignature=signature;
 const root=$("commercial-list");root.replaceChildren();
 if(!items.length){selectedCommercial=null;clearCommercialPreview();$("commercial-preview-title").textContent="Nenhum vídeo selecionado.";const p=document.createElement("p");p.className="commercial-empty";p.textContent="Nenhum comercial enviado. Selecione um ou mais vídeos para começar.";root.append(p);return;}
 function button(label,action,disabled=false){const b=document.createElement("button");b.type="button";b.textContent=label;b.disabled=disabled;b.onclick=action;return b;}
 items.forEach((item,index)=>{
  const card=document.createElement("article");card.className="commercial-item";
  const title=document.createElement("strong");title.textContent=item.title;
  const meta=document.createElement("p");meta.className="hint";
  const ready=item.status==="ready",normal=item.purpose==="normal";
  meta.textContent=(normal?"Programação normal · ":"Comercial · ")+({ready:normal?"Pronto para atribuir":item.enabled?"Na programação":"Pronto · desabilitado",queued:"Na fila",processing:"Convertendo…",error:"Falha na conversão"}[item.status]||item.status)+(ready?" · "+item.duration+" s · "+(item.size/1048576).toFixed(1)+" MB":"");
  card.append(title,meta);
  if(item.status==="processing"){
   const box=document.createElement("div");box.className="conversion-progress";box.id="conversion-"+item.id;
   const bar=document.createElement("progress");bar.max=100;bar.setAttribute("aria-label","Conversão de "+item.title);
   const labels=document.createElement("div");labels.className="conversion-labels";
   const percent=document.createElement("strong");percent.className="conversion-percent";
   const eta=document.createElement("span");eta.className="conversion-eta";labels.append(percent,eta);box.append(bar,labels);card.append(box);
  }else if(item.status==="queued"){
   const queue=document.createElement("p");queue.className="hint";queue.textContent="Aguardando a conversão anterior terminar.";card.append(queue);
  }
  if(item.error){const p=document.createElement("p");p.textContent=item.error;card.append(p);}
  const actions=document.createElement("div");actions.className="commercial-actions";
  const enable=button(item.enabled?"Desabilitar":"Habilitar",()=>commercialAction("/api/commercials/"+item.id,"PUT",{enabled:!item.enabled}),!ready);
  if(!normal)actions.append(enable);
  actions.append(button("Prévia",()=>{selectedCommercial=item.id;updateCampaignPreview();},!ready),
   button("Exibir agora",()=>{if(confirm("Exibir este comercial nas 12 telas inferiores e a logo no painel 01?"))commercialAction("/api/commercials/play","POST",{id:item.id});},!ready||normal),
   button("↑",()=>commercialAction("/api/commercials/"+item.id,"PUT",{move:-1}),index===0),
   button("↓",()=>commercialAction("/api/commercials/"+item.id,"PUT",{move:1}),index===items.length-1),
   button("Renomear",()=>{const name=prompt("Nome do comercial",item.title);if(name?.trim())commercialAction("/api/commercials/"+item.id,"PUT",{title:name.trim()});}),
   button("Excluir",()=>{if(confirm("Excluir "+item.title+"?"))commercialAction("/api/commercials/"+item.id,"DELETE");},["queued","processing"].includes(item.status)));
  card.append(actions);root.append(card);
 });
 updateConversionProgress(items);
 if(!items.some(i=>i.id===selectedCommercial)){selectedCommercial=null;clearCommercialPreview();$("commercial-preview-title").textContent="Nenhum vídeo selecionado.";}
}
async function refreshCampaign(reset=false){
 campaignOptions=await api("/api/commercials");
 if(reset||!scheduleDirty){
  $("campaign-interval").value=campaignOptions.settings.interval_seconds/60;
  $("campaign-enabled").checked=campaignOptions.settings.enabled;
  scheduleDirty=false;refreshDraftUI();
 }
 renderLibrary();showCampaign();updateCampaignPreview();
}
async function commercialAction(path,method,data){
 if(uploading||busy||checkingIXC)return;
 setBusy(true);
 try{await api(path,method,data);await refreshCampaign(path.endsWith("/stop")||path.endsWith("/settings"));$("commercial-message").textContent="Alteração salva.";}
 catch(e){if(e.status===401||e.status===403)await recoverAuth();else $("commercial-message").textContent=e.message;}
 finally{setBusy(false);}
}
for(const id of ["campaign-interval","campaign-enabled"])$(id).oninput=()=>{scheduleDirty=true;refreshDraftUI();};
$("campaign-save").onclick=()=>commercialAction("/api/commercials/settings","PUT",{enabled:$("campaign-enabled").checked,interval_seconds:Number($("campaign-interval").value)*60});
$("campaign-stop").onclick=()=>{if(confirm("Voltar aos indicadores e desativar a programação?"))commercialAction("/api/commercials/stop","POST",{});};
function sendVideo(file,progress,purpose){
 return new Promise((resolve,reject)=>{
  const xhr=new XMLHttpRequest(),body=new FormData();body.append("video",file);body.append("purpose",purpose);
  xhr.open("POST","/api/commercials");xhr.setRequestHeader("X-CSRF-Token",token);xhr.timeout=15*60*1000;
  xhr.upload.onprogress=e=>{if(e.lengthComputable)progress(e.loaded/e.total);};
  xhr.onload=()=>{if(xhr.status===202)resolve();else{let msg="Falha no envio ("+xhr.status+").";try{msg=JSON.parse(xhr.responseText).error||msg}catch{}reject(Error(msg));}};
  xhr.onerror=xhr.ontimeout=()=>reject(Error("Conexão interrompida durante o envio."));
  xhr.send(body);
 });
}
$("commercial-upload").onclick=async()=>{
 if(uploading||busy)return;
 const input=$("commercial-files"),files=Array.from(input.files),p=$("commercial-progress"),message=$("commercial-message");
 if(!files.length){message.textContent="Selecione pelo menos um vídeo.";return;}
 uploading=true;input.disabled=$("commercial-upload").disabled=true;p.hidden=false;p.value=0;
 const errors=[],purpose=$("commercial-purpose").value;
 $("commercial-purpose").disabled=true;
 try{for(let i=0;i<files.length;i++){
  const file=files[i];message.textContent="Enviando "+(i+1)+" de "+files.length+": "+file.name;
  try{if(file.size>512*1048576)throw Error("Limite de 512 MB.");await sendVideo(file,f=>p.value=100*(i+f)/files.length,purpose);}
  catch(e){errors.push(file.name+": "+e.message);}
  p.value=100*(i+1)/files.length;
 }
 await refreshCampaign();message.textContent=errors.length?errors.join(" · "):purpose==="normal"?"Envio concluído. Após a conversão, atribua a mídia em Dispositivos e telas → Programação normal.":"Envio concluído. Após a conversão, atribua os comerciais ao destino desejado.";
 input.value="";
 }catch(e){message.textContent=e.message;}
 finally{uploading=false;input.disabled=$("commercial-upload").disabled=$("commercial-purpose").disabled=false;p.hidden=true;}
};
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
build();applyBackupControls();renderRoute();
(async()=>{try{const s=await api("/api/session");token=s.csrf;if(s.admin)await editor();else if(s.authenticated&&location.pathname!=="/admin")location.replace("/admin");else {$("login").hidden=false;if(s.authenticated)$("error").textContent="Contas de equipe precisam da interface moderna."}}catch(e){$("login").hidden=false;error(e)}})();
