import {useEffect,useState} from 'react';
import {Plus,ArrowUp,ArrowDown,Trash2,Search,Check,Clock,Globe,Save,ChartNoAxesCombined,Film,Repeat,Shuffle,ArrowRight} from 'lucide-react';
import {api} from './api';
import {destinations,inheritedRule,playerState,duration,type Fleet,type Library,type Rule,type Manifest,type WallMode,type Profile,type Quality,type Media,profiles,qualityName,variantStatus,defaultsFor} from './model';
import {Head,MediaTile,Modal,Empty,Preview,Status,type Action} from './ui';
import {Legacy} from './Library';
import {DestinationPicker} from './DestinationPicker';

const MAX_PLAYLIST=200;
type Draft={normal:string[];ads:string[];normal_profiles:Record<string,Profile>;ads_profiles:Record<string,Profile>;interval_seconds:number;include_common:boolean;wall_mode:WallMode};
function draft(r:Rule|undefined,wall:boolean):Draft {
 const mode=wall?(r?.wall_mode==='legacy'||!r?.wall_mode?(r?.ads.length||r?.include_common?'legacy':'indicators'):r.wall_mode):'legacy';
 return {normal:wall&&(!r?.wall_mode||r.wall_mode==='legacy')?[]:[...(r?.normal||[])],ads:[...(r?.ads||[])],normal_profiles:{...r?.normal_profiles},ads_profiles:{...r?.ads_profiles},interval_seconds:r?.interval_seconds||900,include_common:!!r?.include_common,wall_mode:mode};
}
function QualitySelect({item,value,change,disabled=false}:{item:Media;value:Quality;change:(q:Quality)=>void;disabled?:boolean}){
 return <label className="quality-select"><span>Qualidade</span><select aria-label={'Qualidade de '+item.title} value={value==='1080p'&&item.standard_1080?'':value} disabled={disabled} onChange={e=>change(e.target.value as Quality)}>
 <option value="">{item.standard_1080?'1080p · Alta qualidade (padrão)':'Original · manter arquivo atual'}</option>
 {profiles.filter(p=>p!=='1080p'||!item.standard_1080).map(p=>{const v=item.variants?.[p],ready=v?.status==='ready';return <option key={p} value={p} disabled={!ready}>{p} · {p==='1080p'?'Alta qualidade':p==='900p'?'Equilibrado':'Desempenho'}{ready?(v?.width&&v?.height?' · '+v.width+'×'+v.height:''):' · '+(v?.status==='error'?'falhou':v?.status==='queued'||v?.status==='processing'?'convertendo':'indisponível')}</option>})}
 </select></label>
}
const modes=[
 {key:'indicators',title:'Só indicadores',description:'Vendas e cancelamentos o tempo todo.',Icon:ChartNoAxesCombined},
 {key:'mixed',title:'Indicadores e vídeos',description:'Alterne os indicadores com vídeos e imagens.',Icon:Shuffle},
 {key:'media',title:'Só vídeos e imagens',description:'Um ou vários vídeos e imagens em repetição.',Icon:Film}
] as const;
export function Schedule({fleet,library,target,setTarget,action,busy,onDirty,toLibrary,wallPlayback,canOpenLibrary}:{canOpenLibrary:boolean;fleet:Fleet;library:Library;target:string;setTarget:(key:string)=>void;action:Action;busy:boolean;onDirty:(v:boolean)=>void;toLibrary:()=>void;wallPlayback?:Manifest}){
 const choices=destinations(fleet),available=choices.some(d=>d.key===target);
 const dest=choices.find(d=>d.key===target)||choices[0],own=fleet.rules.find(r=>r.target===dest.key),fixedWall=dest.key==='wall-default';
 const device=dest.device,wall=fixedWall||device?.kind==='wall';
 const legacyRule:Rule={target:'legacy',normal:[],ads:library.settings.enabled?library.items.filter(m=>m.enabled&&m.status==='ready'&&m.purpose==='commercial'&&m.duration<=120).map(m=>m.id):[],interval_seconds:library.settings.interval_seconds,include_common:false,anchor:0};
 const rule=inheritedRule(fleet,dest.key)||(fixedWall?legacyRule:undefined);
 const signature=JSON.stringify(rule||null);
 const initial=draft(rule,wall);
 const [value,setValue]=useState<Draft>(initial),[dirty,setDirty]=useState(false),[picker,setPicker]=useState<'normal'|'ads'|null>(null),[search,setSearch]=useState(''),[checked,setChecked]=useState<string[]>([]),[pickerProfiles,setPickerProfiles]=useState<Record<string,Quality>>({}),[output,setOutput]=useState('');
 useEffect(()=>{setValue(draft(rule,wall));setDirty(false);onDirty(false);setOutput('');setPicker(null)},[dest.key]);
 useEffect(()=>{if(!dirty)setValue(draft(rule,wall))},[signature,dirty]);
 useEffect(()=>()=>onDirty(false),[]);
 const change=(v:Draft)=>{setValue(v);setDirty(true);onDirty(true)};
 const choose=(k:string)=>{if(k===target)return;if(!dirty||confirm('Descartar alterações ainda não publicadas?')){setDirty(false);onDirty(false);setTarget(k)}};
 const o=dest.output||device?.outputs.find(o=>o.id===output)||device?.outputs[0];
 const media=(id:string)=>library.items.find(m=>m.id===id);
 const commonRule=fleet.rules.find(r=>r.target==='common'),commonAds=commonRule?.ads||[];
 const profileOf=(kind:'normal'|'ads',id:string):Quality=>value[kind+'_profiles' as 'normal_profiles'|'ads_profiles'][id]||'';
 const updateProfile=(kind:'normal'|'ads',id:string,p:Quality)=>{const k=kind+'_profiles' as 'normal_profiles'|'ads_profiles',map={...value[k]};if(p)map[id]=p;else delete map[id];change({...value,[k]:map})};
 const legacy=value.wall_mode==='legacy';
 const wallPlaylist=wall&&!legacy&&value.wall_mode!=='indicators';
 const selectMode=(mode:WallMode)=>{
  if(mode===value.wall_mode)return;
  const normal=legacy&&!value.normal.length?[...new Set([...(value.include_common?commonAds:[]),...value.ads])].filter(id=>media(id)?.status==='ready'):value.normal;
  change({...value,wall_mode:mode,normal,normal_profiles:legacy&&!value.normal.length?{...value.ads_profiles,...(value.include_common?commonRule?.ads_profiles:{})}:value.normal_profiles,interval_seconds:mode==='legacy'?Math.max(180,value.interval_seconds):value.interval_seconds});
 };
 const list=(kind:'normal'|'ads')=><div className="track">
  {!value[kind].length&&<div className="playlist-empty"><Film size={24}/><div><strong>{wallPlaylist?'Adicione à playlist':'Nenhuma mídia selecionada'}</strong><small>Escolha arquivos já disponíveis na biblioteca.</small></div></div>}
  {value[kind].map((id,i)=><div className="track-row quality-track" key={id}><span className="order">{i+1}</span>{media(id)?<div className="grow quality-track-media"><MediaTile compact item={media(id)!}/><QualitySelect item={media(id)!} value={profileOf(kind,id)} change={p=>updateProfile(kind,id,p)} disabled={busy}/></div>:<span className="grow field-error">Mídia removida da biblioteca</span>}<div className="actions">{[-1,1].map(n=><button key={n} className="icon" aria-label={n<0?'Mover para cima':'Mover para baixo'} disabled={busy||i+n<0||i+n>=value[kind].length} onClick={()=>{const a=[...value[kind]];[a[i],a[i+n]]=[a[i+n],a[i]];change({...value,[kind]:a})}}>{n<0?<ArrowUp size={16}/>:<ArrowDown size={16}/>}</button>)}<button className="icon danger" disabled={busy} aria-label={'Remover '+(media(id)?.title||'mídia')} onClick={()=>change({...value,[kind]:value[kind].filter(x=>x!==id)})}><Trash2 size={16}/></button></div></div>)}
  <button className={wallPlaylist?'add-media':''} disabled={busy||value[kind].length>=MAX_PLAYLIST} onClick={()=>{setPicker(kind);setSearch('');setChecked([]);setPickerProfiles({})}}><Plus size={16}/> {wallPlaylist?'Adicionar vídeos e imagens':kind==='normal'?'Adicionar conteúdo':'Adicionar comercial'}</button>
 </div>;
 const totalDuration=value.normal.reduce((sum,id)=>sum+(media(id)?.variants?.[profileOf("normal",id) as Profile]?.duration||media(id)?.duration||0),0);
 const mixed=value.wall_mode==='mixed';
 const intervalValid=!wall||legacy||mixed?Number.isInteger(value.interval_seconds)&&value.interval_seconds>=(wall&&mixed?10:180)&&value.interval_seconds<=14400:true;
 const publishedNormal=wall?(wallPlaylist?value.normal:[]):value.normal;
 const publishedAds=wall&&!legacy?[]:value.ads;
 const missing=([["normal",publishedNormal],["ads",publishedAds]] as const).some(([kind,ids])=>ids.some(id=>{const m=media(id),p=profileOf(kind,id);return m?.status!=="ready"||!!p&&m.variants?.[p]?.status!=="ready"}));
 const chosenProfiles=(kind:"normal"|"ads",ids:string[])=>Object.fromEntries(ids.flatMap(id=>profileOf(kind,id)?[[id,profileOf(kind,id)]]:[]));
 const canPublish=available&&intervalValid&&!missing&&(!wallPlaylist||publishedNormal.length>0);
 const publish=async()=>{
  if(!canPublish)return;
  if((dest.key==='common'||dest.key.startsWith('site:'))&&!confirm('Publicar para todos os destinos que herdam esta programação?'))return;
  const payload={target:dest.key,wall_mode:wall?value.wall_mode:'legacy',normal:publishedNormal,ads:publishedAds,normal_profiles:chosenProfiles("normal",publishedNormal),ads_profiles:chosenProfiles("ads",publishedAds),interval_seconds:wall&&!legacy&&!mixed?900:value.interval_seconds,include_common:(!wall||legacy)&&dest.key!=='common'&&value.include_common};
  if(await action(()=>api('/api/fleet/rules','PUT',payload),'Programação publicada. Confira o estado do player.')){setDirty(false);onDirty(false)}
 };
 const overridden=device&&!dest.output?device.outputs.filter(o=>fleet.rules.some(r=>r.target===device.id+'/'+o.id)):[];
 const wallOverrides=fixedWall?fleet.devices.filter(d=>d.kind==='wall'&&d.approved&&fleet.rules.some(r=>r.target===d.id)):[];
 const effective=fixedWall?wallPlayback:device?.effective?.[wall?'wall':o?.id||''];
 const state=device?playerState(device,wall?'wall':o?.id||'',library.items):null;
 const wallPlayers=wall?(fixedWall?fleet.devices.filter(d=>d.kind==='wall'&&d.approved&&!fleet.rules.some(r=>r.target===d.id)):device?[device]:[]):[];
 const choicesMedia=library.items.filter(m=>m.status==='ready'&&picker&&!value[picker].includes(m.id)&&(picker==='normal'||m.purpose==='commercial'&&m.duration<=120)&&m.title.toLowerCase().includes(search.toLowerCase()));
 const oldModeAvailable=initial.wall_mode==='legacy'&&wall;
 return <>
  <Head title="Programação" description="Escolha onde e o que exibir.">{canOpenLibrary&&<button onClick={toLibrary}>Abrir biblioteca</button>}</Head>
  <DestinationPicker choices={choices} target={target} choose={choose} fleet={fleet} disabled={busy}/>
  <div className="destination-summary"><strong>Programando: {dest.name}</strong><Status tone={own?'good':'neutral'}>{own?'Regra própria':fixedWall?'Configuração anterior':rule?'Herdada':'Sem regra'}</Status></div>
  {wallOverrides.length>0&&<div className="notice"><span>Estes telões têm programação própria e não herdam a do telão principal: {wallOverrides.map(d=><button key={d.id} className="quiet" onClick={()=>choose(d.id)}>{d.name}</button>)}</span></div>}
  {!available&&<p className="field-error">O destino não está mais disponível. Selecione outro antes de publicar.</p>}
  {overridden.length>0&&<div className="notice"><span>Há {overridden.length} tela(s) com programação própria neste computador. As regras específicas prevalecem sobre esta programação.</span></div>}
  {dest.key==="common"&&<p className="hint">A regra comum vale para dispositivos cadastrados sem regra mais específica. No telão principal, a programação é independente.</p>}
  <div className="schedule-layout">
   <div className="stack">
    {wall&&<section className="card wall-mode-card">
     <div className="section-title"><div><h2>O que exibir neste telão?</h2><p>Escolha o tipo de programação.</p></div></div>
     <div className="wall-mode-options" role="group" aria-label="Tipo de programação do telão">
      {modes.map(({key,title,description,Icon})=><button key={key} aria-pressed={value.wall_mode===key} className={'wall-mode-option '+(value.wall_mode===key?'selected':'')} disabled={busy} onClick={()=>selectMode(key)}><span className="symbol"><Icon size={22}/></span><span><strong>{title}</strong><small>{description}</small></span><span className="mode-mark">{value.wall_mode===key&&<Check size={16}/>}</span></button>)}
     </div>
     {oldModeAvailable&&<button className={'quiet legacy-mode '+(legacy?'selected':'')} aria-pressed={legacy} disabled={busy} onClick={()=>selectMode('legacy')}>Manter programação anterior (comerciais por intervalo){legacy&&<Check size={16}/>}</button>}
    </section>}
    {wall&&!legacy&&value.wall_mode==='indicators'&&<section className="card indicator-mode"><ChartNoAxesCombined size={24}/><div><h2>Indicadores em tempo integral</h2><p>Nenhum vídeo ou comercial interromperá a exibição.</p></div></section>}
    {wallPlaylist&&<section className="card playlist-card">
     <div className="between"><div><h2>Playlist do telão</h2><p>Os arquivos tocam na ordem abaixo e a sequência se repete.</p></div><Status><Repeat size={14}/> Loop</Status></div>
     {mixed&&<div className="indicator-slot"><ChartNoAxesCombined size={21}/><label>Duração dos indicadores entre cada mídia <div className="duration-input"><input aria-label="Duração dos indicadores em segundos" type="number" min={10} max={14400} step={1} value={Number.isNaN(value.interval_seconds)?'':value.interval_seconds} onChange={e=>change({...value,interval_seconds:e.target.valueAsNumber})}/> segundos <small>{duration(value.interval_seconds)}</small></div></label></div>}
     {list('normal')}
     <div className="playlist-summary"><span>{value.normal.length} {value.normal.length===1?'mídia':'mídias'}</span><span><Clock size={16}/> Ciclo: {duration(totalDuration+(mixed&&intervalValid?value.normal.length*value.interval_seconds:0))}</span></div>
     {!!value.normal.length&&<div className="sequence-example"><span>{mixed?'Indicadores':'Mídia 1'}</span><ArrowRight size={14}/><span>{mixed?'Mídia 1':value.normal.length>1?'Próxima mídia':'Mídia 1'}</span><ArrowRight size={14}/><span>{mixed?'Indicadores':value.normal.length>1?'…':'Repete'}</span><Repeat size={15}/></div>}
     <p className="hint">Durante as mídias, os 12 painéis inferiores formam uma única imagem e o painel superior mostra a logo.</p>
     {wallPlayers.some(d=>d.player_version<4)&&<div className="notice error">O player Windows está desatualizado. Aguarde a atualização automática ou substitua o executável pelo arquivo do servidor antes de publicar.</div>}
    </section>}
    {!wall&&<section className="card"><div className="section-title"><div><h2>Conteúdo padrão</h2><p>O que fica na tela no dia a dia.</p></div></div>{list('normal')}</section>}
    {(!wall||legacy)&&<section className="card"><div className="section-title"><div><h2>Comerciais por intervalo</h2><p>{wall?'Interrompem os indicadores. A programação anterior permanece compatível.':'Vídeos que interrompem o conteúdo padrão.'}</p></div></div>{dest.key!=='common'&&<label className="check"><input type="checkbox" checked={value.include_common} onChange={e=>change({...value,include_common:e.target.checked})}/><Globe size={17}/> Incluir comerciais comuns ({commonAds.length})</label>}{list('ads')}<label className="interval"><Clock size={16}/> Exibir um comercial a cada <input type="number" min={3} max={240} value={value.interval_seconds/60} onChange={e=>change({...value,interval_seconds:Number(e.target.value)*60})}/> minutos</label></section>}
    <div className="card publish-bar"><div><strong>{dirty?'Alterações não publicadas':own?'Programação publicada':'Programação herdada ou vazia'}</strong><small>Destino: {dest.name}</small>{wallPlaylist&&!publishedNormal.length&&<small className="field-error">Adicione pelo menos uma mídia.</small>}{missing&&<small className="field-error">Remova os arquivos indisponíveis antes de publicar.</small>}{!intervalValid&&<small className="field-error">Informe uma duração válida.</small>}</div><button className="primary" disabled={busy||!canPublish} onClick={publish}><Save size={17}/> Publicar programação</button>{own&&<button className="quiet" disabled={busy} onClick={async()=>{if(confirm('Remover regra própria e voltar a herdar a programação?')&&await action(()=>api('/api/fleet/rules','DELETE',{target:dest.key}),'Regra removida.')){setDirty(false);onDirty(false)}}}>{fixedWall?"Restaurar rotação anterior":"Voltar à regra herdada"}</button>}</div>
   </div>
   <aside className="card preview-card"><h2>O que está na tela</h2>{fixedWall?<><Status tone="neutral">Programação publicada no servidor</Status>{wallPlayers.map(d=>{const status=playerState(d,"wall",library.items);return <div key={d.id}><small>{d.name} · protocolo {d.player_version}</small><Status tone={status.tone}>{status.label}</Status></div>})}<dl><dt>Publicado agora</dt><dd>{effective?.active?.title||"Indicadores comerciais"}{effective?.active?.profile&&<small>{effective.active.profile} · 24 FPS</small>}</dd><dt>Próxima mídia</dt><dd>{effective?.next?.title||"Nenhuma programada"}</dd></dl><Preview legacy/></>:device&&state?<><Status tone={state.tone}>{state.label}</Status><dl><dt>Publicado agora</dt><dd>{effective?.active?.title||'Indicadores / aguardando conteúdo'}{effective?.active?.profile&&<small>{effective.active.profile} · 24 FPS</small>}</dd><dt>Próximo conteúdo previsto</dt><dd>{effective?.next?.title||'—'}</dd></dl>{device.kind==='standalone'&&!dest.output&&device.outputs.length>1&&<label>Monitor<select value={o?.id} onChange={e=>setOutput(e.target.value)}>{device.outputs.map(o=><option key={o.id} value={o.id}>{o.name}</option>)}</select></label>}<Preview device={device} output={o}/></>:<Empty title="Programação compartilhada">Selecione um dispositivo para visualizar a programação publicada e a confirmação do player.</Empty>}</aside>
  </div>
  {fixedWall&&!own&&<Legacy data={library} action={action} busy={busy}/>}
  {picker&&<Modal title={picker==='normal'?'Adicionar vídeos e imagens':'Adicionar comerciais'} close={()=>setPicker(null)}>
   <label className="search"><Search size={16}/><input aria-label="Buscar na biblioteca" placeholder="Buscar na biblioteca" value={search} onChange={e=>setSearch(e.target.value)}/></label>
   {!!choicesMedia.length&&<div className="between"><small>{checked.length} selecionado(s)</small><button className="quiet" onClick={()=>setChecked(prev=>[...new Set([...prev,...choicesMedia.map(m=>m.id)])].slice(0,MAX_PLAYLIST-value[picker].length))}>Selecionar todos os resultados</button></div>}
   <div className="picker-list">{choicesMedia.map(m=><div className="quality-picker" key={m.id}><button aria-pressed={checked.includes(m.id)} className={'picker-item '+(checked.includes(m.id)?'selected':'')} onClick={()=>setChecked(a=>a.includes(m.id)?a.filter(i=>i!==m.id):[...a,m.id])}><MediaTile compact item={m}/>{checked.includes(m.id)?<Check size={20}/>:<Plus size={20}/>}</button>{checked.includes(m.id)&&<QualitySelect item={m} value={pickerProfiles[m.id]??defaultsFor(m)} change={p=>setPickerProfiles(a=>({...a,[m.id]:p}))}/>}</div>)}</div>
   {!choicesMedia.length&&<Empty title="Nenhuma mídia disponível">Envie os arquivos na biblioteca e aguarde a conversão, ou altere a busca.</Empty>}
   <button className="primary full" disabled={!checked.length||value[picker].length+checked.length>MAX_PLAYLIST} onClick={()=>{const key=picker+"_profiles" as "normal_profiles"|"ads_profiles",map={...value[key]};for(const id of checked){const m=media(id),p=pickerProfiles[id]??(m?defaultsFor(m):"");if(p)map[id]=p;else delete map[id]}change({...value,[picker]:[...value[picker],...checked],[key]:map});setPicker(null)}}>Adicionar {checked.length} selecionado(s)</button>
  </Modal>}
 </>
}

export function ScheduleReadOnly({fleet,library,target,setTarget,wallPlayback}:{fleet:Fleet;library:Library;target:string;setTarget:(key:string)=>void;wallPlayback?:Manifest}){
 const choices=destinations(fleet),dest=choices.find(d=>d.key===target)||choices[0],rule=inheritedRule(fleet,dest.key);
 const wall=dest.key==='wall-default'||dest.device?.kind==='wall',output=dest.output||dest.device?.outputs[0];
 const effective=dest.key==='wall-default'?wallPlayback:dest.device?.effective?.[wall?'wall':output?.id||''];
 const items=(ids:string[])=>ids.map(id=>library.items.find(m=>m.id===id)).filter(Boolean);
 return <><Head title="Programação" description="Consulte o conteúdo publicado em cada destino."><Status>Somente consulta</Status></Head><DestinationPicker choices={choices} target={dest.key} choose={setTarget} fleet={fleet} disabled={false}/><div className="schedule-layout"><section className="card stack"><h2>{dest.name}</h2><p>{wall?(rule?.wall_mode==='media'?'Só vídeos e imagens':rule?.wall_mode==='mixed'?'Indicadores + mídias':'Indicadores / comerciais'):'Conteúdo padrão'}</p><h3>Conteúdo padrão</h3>{items(rule?.normal||[]).map(m=><div key={m!.id}><MediaTile item={m!}/><small>{qualityName(m,rule?.normal_profiles?.[m!.id]||"")}</small></div>)}{!rule?.normal.length&&<p className="hint">Nenhuma mídia na lista padrão.</p>}<h3>Comerciais</h3>{items(rule?.ads||(!rule&&dest.key==='wall-default'&&library.settings.enabled?library.items.filter(m=>m.enabled&&m.purpose==='commercial'&&m.status==='ready').map(m=>m.id):[])).map(m=><div key={m!.id}><MediaTile item={m!}/><small>{qualityName(m,rule?.ads_profiles?.[m!.id]||"")}</small></div>)}{rule&&<p>Intervalo: {duration(rule.interval_seconds)}</p>}</section><aside className="card stack"><h2>Publicado agora</h2><p>{effective?.active?.title||'Indicadores / aguardando conteúdo'}{effective?.active?.profile&&<small>{effective.active.profile} · 24 FPS</small>}</p><Preview device={dest.device} output={output} legacy={dest.key==='wall-default'}/></aside></div></>
}
