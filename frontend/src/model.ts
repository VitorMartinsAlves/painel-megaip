export type Profile='1080p'|'900p'|'720p';
export const profiles:Profile[]=['1080p','900p','720p'];
export type Quality=Profile|'';
export type Variant={status:'queued'|'processing'|'ready'|'error';sha256?:string|null;size?:number|null;duration?:number|null;width?:number|null;height?:number|null;error?:string|null;conversion?:{phase:string;percent:number|null;eta_seconds:number|null}};
export type Media={id:string;title:string;kind:'image'|'video';purpose:'normal'|'commercial';status:'queued'|'processing'|'ready'|'error';duration:number;size:number;sha256:string;enabled:boolean;thumbnail?:boolean;error?:string;standard_checked?:number;standard_1080?:number;width?:number|null;height?:number|null;variants?:Partial<Record<Profile,Variant>>;conversion?:{phase:string;percent:number|null;eta_seconds:number|null}};
export type Clip={id:string;title:string;profile?:Profile;width?:number;height?:number;started_at:number;ends_at:number;loop?:boolean;loop_anchor?:number};
export type Manifest={active:Clip|null;next:Clip|null};
export type Output={id:string;name:string;width:number;height:number};
export type UpdateOutcome={result:'applied'|'rolled-back'|'not-applied'|'rollback-error';target:string;at:number;error?:string|null};
export type UpdateReport={state:string;reason?:string|null;last_check?:number|null;next_check?:number|null;target?:string|null;error?:string|null;last_result?:string|null;last_reason?:string|null;last_error?:string|null;outcome?:UpdateOutcome|null};
export type VideoPerformance={profile?:Profile|null;width?:number|null;height?:number|null;expected_fps?:number|null;fps?:number;frames?:number;skipped?:number;submit_mean_ms?:number|null;submit_max_ms?:number|null};
export type Device={id:string;name:string;hostname:string;kind:'wall'|'standalone';site:string;approved:boolean;online:boolean;last_seen:number;outputs:Output[];player_version:number;player_sha256?:string|null;updater?:UpdateReport|null;reports:Record<string,{state:string;media:string|null;performance?:VideoPerformance}>;effective:Record<string,Manifest|null>};
export type WallMode="legacy"|"indicators"|"mixed"|"media";
export type Rule={wall_mode?:WallMode;target:string;normal:string[];ads:string[];normal_profiles?:Record<string,Profile>;ads_profiles?:Record<string,Profile>;interval_seconds:number;include_common:boolean|number;anchor:number};
export type Fleet={devices:Device[];rules:Rule[];available_player_sha256?:string|null};
export const shortBuild=(sha?:string|null)=>sha?sha.slice(0,12):'Não informada';
export function versionState(d:Device,available?:string|null,connected=true):{label:string;tone:string}{
 if(!connected)return {label:'Sem confirmação do servidor',tone:'warn'};
 if(!d.online)return {label:'Offline · última versão conhecida',tone:'neutral'};
 if(!available)return {label:'Versão do servidor indisponível',tone:'warn'};
 if(!d.player_sha256)return {label:'Versão não informada',tone:'warn'};
 return d.player_sha256===available?{label:'Atualizado',tone:'good'}:{label:'Atualização disponível',tone:'warn'};
}
export type Library={items:Media[];settings:{enabled:boolean;interval_seconds:number};playback:Manifest};
export type Month={installed:number|null;cancelled:number|null;additional:number|null};
export type Indicators={year:number;goal:number|null;slogan:string;footer:string;compare:number[];months:Month[];published?:Record<string,boolean>};
export type Snapshot={version:number;revision:string;data:Indicators;commercials?:Manifest};
export type IXC={mode:'manual'|'ixc';configured:boolean;running:boolean;interval_minutes:number;last_success:string|null;last_error:string|null};
export type Destination={key:string;name:string;detail:string;device?:Device;output?:Output};
export const months=['Janeiro','Fevereiro','Março','Abril','Maio','Junho','Julho','Agosto','Setembro','Outubro','Novembro','Dezembro'];
export const panels=[4,8,9,6,5,10,7,12,3,2,11,13];
export const duration=(s:number)=>!Number.isFinite(s)?'—':s>=60?Math.floor(s/60)+' min '+Math.floor(s%60)+' s':Math.floor(s)+' s';
export const fmt=(n:number|null|undefined)=>n==null?'—':n.toLocaleString('pt-BR');
export const mediaURL=(m:Media)=>'/api/commercials/media/'+m.id+'/'+m.sha256;
export function destinations(fleet:Fleet):Destination[]{
 const list:Destination[]=[{key:'wall-default',name:'Telão principal',detail:'13 painéis · sala comercial'},{key:'common',name:'Todas as telas',detail:'Programação compartilhada'}];
 for(const site of [...new Set(fleet.devices.map(d=>d.site).filter(Boolean))].sort())list.push({key:'site:'+site,name:site,detail:'Grupo de telas'});
 for(const d of fleet.devices.filter(x=>x.approved)){
  list.push({key:d.id,name:d.name,detail:d.kind==='wall'?'Videowall · 13 painéis':d.outputs.length+' tela(s)',device:d});
  if(d.kind==='standalone')for(const o of d.outputs)if(d.outputs.length>1||fleet.rules.some(r=>r.target===d.id+'/'+o.id))list.push({key:d.id+'/'+o.id,name:d.name+' · '+o.name,detail:o.width+' × '+o.height,device:d,output:o});
 }
 return list;
}
export function inheritedRule(fleet:Fleet,key:string):Rule|undefined{
 const d=fleet.devices.find(d=>d.id===key.split('/')[0]);
 const candidates=key==='wall-default'?[key]:[key,...(key.includes('/')&&d?[d.id]:[]),...(d?.kind==='wall'?['wall-default']:[]),...(d?.site?['site:'+d.site]:[]),'common'];
 return candidates.map(k=>fleet.rules.find(r=>r.target===k)).find(Boolean);
}
export function wallModeLabel(rule?:Rule):string{
 if(rule?.wall_mode==='media')return 'Só vídeos e imagens';
 if(rule?.wall_mode==='mixed')return 'Indicadores + mídias';
 if(rule?.wall_mode==='indicators')return 'Só indicadores';
 return rule?.ads.length||rule?.include_common?'Indicadores + comerciais':'Indicadores / rotação anterior';
}
export function playerState(d:Device,o:string,items:Media[]):{label:string;tone:string}{
 if(!d.approved)return {label:'Aguardando aprovação',tone:'warn'};
 if(!d.online)return {label:'Desconectado',tone:'bad'};
 const r=d.reports?.[o],m=d.effective?.[o],title=items.find(x=>x.id===r?.media)?.title;
 if(d.kind==='wall'&&d.player_version<4)return {label:'Player antigo · atualize o EXE antes de usar playlists',tone:'warn'};
 if(d.kind==='wall'&&!r)return {label:m?.active?'Publicado: '+m.active.title+' · sem confirmação física':'Conectado · indicadores / programação',tone:'neutral'};
 if(d.player_version<3)return {label:'Atualização do player necessária',tone:'warn'};
 const names:Record<string,string>={playing:'Reproduzindo',downloading:'Baixando mídia',starting:'Iniciando',waiting:'Aguardando horário','no-program':'Sem programação',idle:'Aguardando',finished:'Finalizando','cache-error':'Falha no download','launch-error':'Falha ao iniciar','invalid-media':'Mídia incompatível',watchdog:'Vídeo sem avanço',interrupted:'Interrompido'};
 const good=r?.state==='playing'&&!!m?.active&&m.active.id===r.media;
 if(r?.state==='playing'&&!good)return {label:'Aguardando confirmação do conteúdo publicado'+(title?' · anterior: '+title:''),tone:'warn'};
 return {label:(r?names[r.state]||r.state:'Aguardando confirmação')+(title?' · '+title:''),tone:good?'good':r?.state.includes('error')||r?.state.startsWith('exit-')||r?.state==='watchdog'||r?.state==='invalid-media'?'bad':'warn'};
}
export function previewURL(d:Device,o?:Output,panel=0){return d.kind==='wall'?'/display/'+panel+'?device='+d.id:o?'/fleet-display/'+d.id+'/'+o.id:'';}

export const qualityName=(m:Media|undefined,p:Quality)=>p|| (m?.standard_1080?'1080p':'Original');
export const variantStatus=(m:Media,p:Profile)=>m.variants?.[p]?.status||'missing';
export const defaultsFor=(m:Media):Quality=>!m.standard_1080&&m.variants?.['1080p']?.status==='ready'?'1080p':'';
