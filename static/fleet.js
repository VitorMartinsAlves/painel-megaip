"use strict";
const FleetUI=(()=>{
 let data=null,items=[],target="common",normal=[],ads=[],dirty=false,loading=false;
 const root=$("fleet-devices"),select=$("fleet-target"),message=$("fleet-message");
 function node(tag,value,cls){const el=document.createElement(tag);if(value!=null)el.textContent=value;if(cls)el.className=cls;return el;}
 function button(label,fn){const b=node("button",label);b.type="button";b.onclick=fn;return b;}
 function tell(s){message.textContent=s;}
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
    if(d.approved&&d.kind==="standalone"){const link=node("a","Prévia");link.href="/fleet-display/"+d.id+"/"+o.id;link.target="_blank";link.rel="noopener";row.append(button("Programar",()=>choose(d.id+"/"+o.id)),link);}
    meta.append(row);
   }
   card.append(meta);
   const form=node("div",null,"fleet-device-edit"),name=node("input"),site=node("input");
   name.value=d.name;name.maxLength=100;name.setAttribute("aria-label","Nome do dispositivo");site.value=d.site;site.maxLength=60;site.placeholder="Local / grupo";site.setAttribute("aria-label","Local ou grupo");
   async function save(approved){try{await api("/api/fleet/devices/"+d.id,"PUT",{name:name.value,site:site.value,approved});await refresh(true);}catch(e){tell(e.message);}}
   form.append(name,site,button("Salvar nome e local",()=>save(d.approved)),button(d.approved?"Bloquear":"Aprovar",()=>{if(!d.approved||confirm("Bloquear este player para programação central?"))save(!d.approved);}));
   if(d.approved){form.append(button("Programar dispositivo",()=>choose(d.id)));if(d.kind==="wall"){const link=node("a","Prévia do videowall");link.href="/display/0?device="+d.id;link.target="_blank";link.rel="noopener";form.append(link);}}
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
  normal=rule?[...rule.normal]:[];ads=rule?[...rule.ads]:[];
  $("fleet-interval").value=rule?rule.interval_seconds/60:15;
  $("fleet-common-ads").checked=rule?!!rule.include_common:target!=="common";$("fleet-common-ads").disabled=target==="common";
  $("fleet-inheritance").textContent=rule?"Regra própria publicada.":"Sem regra própria. Herda a programação do dispositivo, grupo ou comum; sem nenhuma regra, mantém o comportamento anterior.";
  $("fleet-inherit").disabled=!rule;
  dirty=false;renderTracks();
 }
 function choose(value){
  if(dirty&&!confirm("Descartar alterações não publicadas?")){select.value=target;return;}
  target=value;select.value=value;loadRule();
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
  if(loading||$("editor").hidden||pageId!=="fleet")return;
  loading=true;
  try{const [d,l]=await Promise.all([api("/api/fleet"),api("/api/commercials")]);data=d;items=l.items;renderDevices();targets();if(!dirty||force)loadRule();}
  catch(e){tell(e.message);}finally{loading=false;}
 }
 select.onchange=()=>choose(select.value);
 $("fleet-refresh").onclick=()=>refresh();
 $("fleet-add-normal").onclick=()=>add(normal);
 $("fleet-add-ads").onclick=()=>add(ads);
 $("fleet-interval").oninput=$("fleet-common-ads").oninput=()=>{dirty=true;};
 $("fleet-save").onclick=async()=>{try{
  await api("/api/fleet/rules","PUT",{target,normal,ads,include_common:target!=="common"&&$("fleet-common-ads").checked,interval_seconds:Number($("fleet-interval").value)*60});
  dirty=false;await refresh(true);tell("Programação publicada. Os players recebem a nova regra na próxima conexão.");
 }catch(e){tell(e.message);}};
 $("fleet-inherit").onclick=async()=>{if(!confirm("Remover esta regra e voltar a herdar a programação?"))return;try{await api("/api/fleet/rules","DELETE",{target});dirty=false;await refresh(true);tell("Regra removida.");}catch(e){tell(e.message);}};
 window.addEventListener("beforeunload",e=>{if(dirty){e.preventDefault();e.returnValue="";}});
 function route(){if(pageId==="fleet"&&!$("editor").hidden)refresh();}
 setInterval(()=>{if(pageId==="fleet"&&!dirty&&!root.contains(document.activeElement))refresh();},10000);
 route();
 return {route};
})();
