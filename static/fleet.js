"use strict";
const FleetUI=(()=>{
 let data=null,items=[],target="common",normal=[],ads=[],dirty=false,loading=false,previewOutput="",liveTarget="legacy";
 const root=$("fleet-devices"),select=$("fleet-target"),message=$("fleet-message");
 function node(tag,value,cls){const el=document.createElement(tag);if(value!=null)el.textContent=value;if(cls)el.className=cls;return el;}
 function button(label,fn){const b=node("button",label);b.type="button";b.onclick=fn;return b;}
 function tell(s){message.textContent=s;}
 const stateNames={"no-program":"Sem programação","waiting":"Aguardando início","downloading":"Baixando mídia","starting":"Iniciando vídeo","playing":"Reproduzindo","finished":"Finalizando","interrupted":"Interrompido","watchdog":"Sem avanço do vídeo","launch-error":"Falha ao iniciar","cache-error":"Falha no download","invalid-media":"Mídia incompatível","idle":"Aguardando","unknown":"Sem diagnóstico"};
 function effective(d,o){return d.effective?.[o]||null;}
 function describe(d,o){
  const m=effective(d,o),r=d.reports?.[o],title=m?.active?.title||m?.next?.title;
  if(!d.online)return "Offline · última conexão não recente";
  if(!d.approved)return "Aguardando aprovação";
  if(d.kind==="wall")return title?"Publicado: "+title:"Indicadores / programação legada";
  if(d.player_version<3)return (title?"Publicado: "+title+" · ":"")+"Player antigo, aguardando atualização";
  const media=items.find(x=>x.id===r?.media)?.title;
  return (r?stateNames[r.state]||r.state:"Aguardando confirmação do player")+(media?" · "+media:title?" · previsto: "+title:"");
 }
 function previewURL(d,o){return d.kind==="wall"?"/display/0?device="+d.id:"/fleet-display/"+d.id+"/"+o;}
 function targetDevice(){return data?.devices.find(d=>d.id===target.split("/")[0]&&d.approved);}
 function preview(){
  const d=targetDevice(),wrap=$("fleet-preview-wrap"),pick=$("fleet-preview-picker"),open=$("fleet-preview-open");
  if(!d||pageId!=="fleet"||$("editor").hidden){
   setPreview("fleet-preview");wrap.hidden=pick.hidden=open.hidden=true;$("fleet-player-state").textContent="Selecione um dispositivo ou tela individual.";$("fleet-preview-info").textContent="A prévia mostra somente a programação publicada.";return;
  }
  const o=d.kind==="wall"?null:d.outputs.find(x=>x.id===(target.split("/")[1]||previewOutput))||d.outputs[0];
  if(d.kind!=="wall"&&!o){setPreview("fleet-preview");wrap.hidden=pick.hidden=open.hidden=true;return;}
  const key=o?.id||"wall",url=previewURL(d,key);
  const selector=$("fleet-preview-output");
  if(d.kind!=="wall"&&d.outputs.length>1&&!target.includes("/")){
   pick.hidden=false;selector.replaceChildren(...d.outputs.map(x=>new Option(x.name+" · "+x.width+"×"+x.height,x.id)));selector.value=key;
  }else pick.hidden=true;
  wrap.hidden=open.hidden=false;open.href=url;wrap.classList.toggle("portrait",!!o&&o.height>o.width);
  $("fleet-preview-info").textContent=d.name+(o?" · "+o.width+" × "+o.height:" · Videowall");
  $("fleet-player-state").textContent=describe(d,key);wrap.classList.toggle("wall-view",d.kind==="wall");setPreview("fleet-preview",url);
 }
 $("fleet-preview-output").onchange=()=>{previewOutput=$("fleet-preview-output").value;preview();};
 function liveOptions(){
  const sel=$("live-destination"),old=sel.value||liveTarget;sel.replaceChildren(new Option("Videowall padrão","legacy"));
  for(const d of data.devices.filter(d=>d.approved)){
   if(d.kind==="wall")sel.add(new Option(d.name+" · Videowall",d.id+"/wall"));
   else for(const o of d.outputs)sel.add(new Option(d.name+" · "+o.width+"×"+o.height,d.id+"/"+o.id));
  }
  sel.value=[...sel.options].some(x=>x.value===old)?old:"legacy";liveTarget=sel.value;livePreview();
 }
 function livePreview(){
  const sel=$("live-destination"),key=sel.value;liveTarget=key;
  const d=data?.devices.find(x=>x.id===key.split("/")[0]),o=d?.outputs.find(x=>x.id===key.split("/")[1]);
  const legacy=key==="legacy"||!d;
  $("live-wall-layout").hidden=!legacy;$("live-single").hidden=legacy;
  if(pageId!=="screens"||$("editor").hidden){setPreview("live-single-frame");return;}
  setPreview("preview",legacy?"/display/"+selectedPanel:null);
  if(legacy){setPreview("live-single-frame");return;}
  const url=previewURL(d,o?.id||"wall");
  $("live-single-title").textContent=d.name+(o?" · "+o.width+" × "+o.height:" · Videowall");
  $("live-single-open").href=url;$("live-single").classList.toggle("portrait",!!o&&o.height>o.width);
  $("live-single").classList.toggle("wall-view",d.kind==="wall");setPreview("live-single-frame",url);
 }
 $("live-destination").onchange=livePreview;
 function renderDevices(){
  $("fleet-online").textContent=data.devices.filter(d=>d.online).length;
  $("fleet-pending").textContent=data.devices.filter(d=>!d.approved).length;
  $("fleet-outputs").textContent=data.devices.reduce((n,d)=>n+d.outputs.length,0);
  root.replaceChildren();
  if(!data.devices.length){root.append(node("p","Nenhum player registrado. Instale o executável em um PC e aguarde a primeira conexão.","hint"));return;}
  for(const d of data.devices){
   const card=node("article",null,"fleet-device"),header=node("div",null,"fleet-device-header"),title=node("div");
   title.append(node("strong",d.name),node("p",d.hostname+" · "+(d.kind==="wall"?"Videowall":"Telas independentes"),"hint"));
   header.append(title,node("span",!d.approved?"Pendente":d.online?"Online":"Offline","fleet-status "+(!d.approved?"pending":d.online?"online":"offline")));
   card.append(header);
   const meta=node("div",null,"fleet-screen-list");
   for(const o of d.outputs){
    const row=node("div",null,"fleet-screen");
    row.append(node("span",o.height>o.width?"▯":"▭","fleet-screen-icon"),node("span",o.name+" · "+o.width+" × "+o.height+(o.height>o.width?" · Vertical":" · Horizontal")));
    if(d.approved&&d.kind==="standalone"){row.append(button("Programar e ver prévia",()=>choose(d.id+"/"+o.id,true)));const status=node("small",describe(d,o.id),"fleet-output-status");row.append(status);}
    meta.append(row);
   }
   card.append(meta);
   const form=node("div",null,"fleet-device-edit"),name=node("input"),site=node("input");
   name.value=d.name;name.maxLength=100;name.setAttribute("aria-label","Nome do dispositivo");site.value=d.site;site.maxLength=60;site.placeholder="Local / grupo";site.setAttribute("aria-label","Local ou grupo");
   async function save(approved){try{await api("/api/fleet/devices/"+d.id,"PUT",{name:name.value,site:site.value,approved});await refresh(true);}catch(e){tell(e.message);}}
   form.append(name,site,button("Salvar nome e local",()=>save(d.approved)),button(d.approved?"Bloquear":"Aprovar",()=>{if(!d.approved||confirm("Bloquear este player para programação central?"))save(!d.approved);}));
   if(d.approved){form.append(button("Programar dispositivo",()=>choose(d.id,true)));if(d.kind==="wall"){const link=node("a","Prévia do videowall");link.href="/display/0?device="+d.id;link.target="_blank";link.rel="noopener";form.append(link);}}
   card.append(form);root.append(card);
  }
 }
 function targets(){
  select.replaceChildren(new Option("Todos os dispositivos aprovados","common"));
  for(const site of [...new Set(data.devices.map(d=>d.site).filter(Boolean))].sort())select.add(new Option("Grupo · "+site,"site:"+site));
  for(const d of data.devices.filter(d=>d.approved)){
   select.add(new Option(d.name+" · "+(d.kind==="wall"?"Videowall":"Todas as telas"),d.id));
   if(d.kind==="standalone")for(const o of d.outputs)select.add(new Option("    "+d.name+" / "+o.name+" ("+o.width+"×"+o.height+")",d.id+"/"+o.id));
  }
  if(!Array.from(select.options).some(o=>o.value===target))target="common";
  select.value=target;
 }
 function renderTrack(kind,list){
  const box=$("fleet-"+kind);box.replaceChildren();
  if(!list.length)box.append(node("p","Nenhuma mídia selecionada.","hint"));
  list.forEach((id,i)=>{
   const item=items.find(x=>x.id===id),row=node("div",null,"fleet-track-row");
   row.append(node("span",(i+1)+". "+(item?item.title:"Mídia removida"),"fleet-track-title"));
   const move=delta=>{const j=i+delta;if(j<0||j>=list.length)return;[list[i],list[j]]=[list[j],list[i]];dirty=true;renderTracks();};
   row.append(button("↑",()=>move(-1)),button("↓",()=>move(1)),button("Remover",()=>{list.splice(i,1);dirty=true;renderTracks();}));
   box.append(row);
  });
 }
 function renderTracks(){renderTrack("normal",normal);renderTrack("ads",ads);}
 function loadRule(){
  const rule=data.rules.find(r=>r.target===target);
  const d=targetDevice(),inherited=!rule&&target!=="common"?(target.includes("/")&&data.rules.find(r=>r.target===d?.id)||d?.site&&data.rules.find(r=>r.target==="site:"+d.site)||data.rules.find(r=>r.target==="common")):null;
  const effectiveRule=rule||inherited;
  normal=effectiveRule?[...effectiveRule.normal]:[];ads=effectiveRule?[...effectiveRule.ads]:[];
  $("fleet-interval").value=effectiveRule?effectiveRule.interval_seconds/60:15;
  $("fleet-common-ads").checked=rule?!!rule.include_common:target!=="common";$("fleet-common-ads").disabled=target==="common";
  $("fleet-inheritance").textContent=rule?"Regra própria publicada.":inherited?"Programação herdada de "+inherited.target.split("/")[0]+". Publicar cria uma regra própria.":"Sem programação própria ou herdada.";
  $("fleet-inherit").disabled=!rule;
  dirty=false;renderTracks();preview();
 }
 function choose(value,scroll=false){
  if(dirty&&!confirm("Descartar alterações não publicadas?")){select.value=target;return;}
  target=value;previewOutput="";select.value=value;loadRule();if(scroll)$("fleet-scheduler").scrollIntoView({behavior:"smooth",block:"start"});
 }
 function add(list){
  const available=items.filter(x=>x.status==="ready"&&!list.includes(x.id)&&(list===normal||x.purpose!=="normal"&&x.duration<=120));
  if(!available.length){tell("Envie novas mídias na biblioteca ou aguarde a conversão.");return;}
  const box=node("div",null,"fleet-picker"),picker=node("select");
  picker.setAttribute("aria-label","Escolha a mídia");for(const item of available)picker.add(new Option(item.title+" · "+item.duration+" s",item.id));
  box.append(picker,button("Adicionar",()=>{list.push(picker.value);dirty=true;box.remove();renderTracks();}),button("Cancelar",()=>box.remove()));
  const id=list===normal?"fleet-normal":"fleet-ads";$(id).append(box);picker.focus();
 }
 async function refresh(force=false){
  if(loading||$("editor").hidden||!["fleet","screens"].includes(pageId))return;
  loading=true;
  try{const [d,l]=await Promise.all([api("/api/fleet"),api("/api/commercials")]);data=d;items=l.items;liveOptions();if(pageId==="fleet"){if(!root.contains(document.activeElement)||force)renderDevices();targets();if(!dirty||force)loadRule();else preview();}}
  catch(e){tell(e.message);}finally{loading=false;}
 }
 select.onchange=()=>choose(select.value);
 $("fleet-refresh").onclick=()=>refresh();
 $("fleet-add-normal").onclick=()=>add(normal);
 $("fleet-add-ads").onclick=()=>add(ads);
 $("fleet-interval").oninput=$("fleet-common-ads").oninput=()=>{dirty=true;};
 $("fleet-save").onclick=async()=>{try{
  await api("/api/fleet/rules","PUT",{target,normal,ads,include_common:target!=="common"&&$("fleet-common-ads").checked,interval_seconds:Number($("fleet-interval").value)*60});
  dirty=false;await refresh(true);tell("Programação publicada. A prévia acompanha o conteúdo do servidor; confira a confirmação do player ao lado.");
 }catch(e){tell(e.message);}};
 $("fleet-inherit").onclick=async()=>{if(!confirm("Remover esta regra e voltar a herdar a programação?"))return;try{await api("/api/fleet/rules","DELETE",{target});dirty=false;await refresh(true);tell("Regra removida.");}catch(e){tell(e.message);}};
 window.addEventListener("beforeunload",e=>{if(dirty){e.preventDefault();e.returnValue="";}});
 function route(){preview();livePreview();if(["fleet","screens"].includes(pageId)&&!$("editor").hidden)refresh();}
 setInterval(()=>{if(["fleet","screens"].includes(pageId))refresh();},5000);
 route();
 return {route};
})();
