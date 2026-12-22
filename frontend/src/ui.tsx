import {useEffect,useRef,useState,type ReactNode} from 'react';
import {AlertCircle,CheckCircle2,Film,Image,Monitor,Smartphone,LayoutGrid,ExternalLink,X} from 'lucide-react';
import {duration,mediaURL,previewURL,versionState,shortBuild,type Device,type Output,type Media,months,panels} from './model';
export type Action=(work:()=>Promise<unknown>,message:string)=>Promise<boolean>;
export function Status({tone='neutral',children}:{tone?:string;children:ReactNode}){return <span className={'status '+tone}><i/>{children}</span>}
export function PlayerVersion({device,available,connected=true}:{device:Device;available?:string|null;connected?:boolean}){
 const status=versionState(device,available,connected);
 return <div className="player-version"><div><small>{device.online&&connected?'Versão instalada':'Última versão informada'}</small><code title={device.player_sha256||undefined}>{shortBuild(device.player_sha256)}</code></div><Status tone={status.tone}>{status.label}</Status></div>
}
export function Empty({title,children}:{title:string;children?:ReactNode}){return <div className="empty"><Monitor size={28}/><strong>{title}</strong>{children&&<p>{children}</p>}</div>}
export function Head({title,description,children}:{title:string;description:string;children?:ReactNode}){return <header className="page-head"><div><h1>{title}</h1><p>{description}</p></div><div className="actions">{children}</div></header>}
export function ScreenIcon({d,o}:{d?:Device;o?:Output}){const Icon=d?.kind==='wall'?LayoutGrid:o&&o.height>o.width?Smartphone:Monitor;return <Icon size={22}/>}
export function Modal({title,close,children}:{title:string;close:()=>void;children:ReactNode}){
 const ref=useRef<HTMLDialogElement>(null);useEffect(()=>{ref.current?.showModal()},[]);
 return <dialog ref={ref} onCancel={e=>{e.preventDefault();close()}}><div className="modal-head"><h2>{title}</h2><button className="icon" aria-label="Fechar" onClick={close}><X/></button></div>{children}</dialog>
}
export function MediaTile({item,compact=false}:{item:Media;compact?:boolean}){
 return <div className={'media-tile '+(compact?'compact':'')}><div className="media-icon">{item.thumbnail?<img loading="lazy" alt="" src={'/api/commercials/thumbnail/'+item.id+'/'+item.sha256}/>:item.kind==='image'?<Image/>:<Film/>}</div><div className="grow"><strong>{item.title}</strong><small>{item.purpose==='normal'?'Conteúdo padrão':'Comercial'}{item.duration?' · '+duration(item.duration):''}</small>{item.status==='processing'&&<><progress max={100} value={item.conversion?.percent??undefined}/><small>{item.conversion?.percent!=null?item.conversion.percent+'% · ':''}{item.conversion?.phase==='finalizing'?'Finalizando':item.conversion?.eta_seconds!=null?'Restam ~ '+duration(item.conversion.eta_seconds):'Calculando tempo restante'}</small></>}</div></div>
}
export function MediaPreview({item,close}:{item:Media;close:()=>void}){return <Modal title={item.title} close={close}><video className="asset-preview" src={mediaURL(item)} controls autoPlay muted playsInline/><p className="hint">Prévia local. Não altera a programação de nenhuma tela.</p></Modal>}
export function Preview({device,output,legacy=false}:{device?:Device;output?:Output;legacy?:boolean}){
 const [panel,setPanel]=useState(0);const [enabled,setEnabled]=useState(true);
 useEffect(()=>{setPanel(0);setEnabled(true)},[device?.id,output?.id,legacy]);
 const wall=legacy||device?.kind==='wall',url=legacy?'/display/'+panel:device?previewURL(device,output,panel):'';
 if(!url)return <Empty title="Escolha uma tela">A prévia aparece aqui sem capturar o computador.</Empty>;
 return <div className="preview"><div className="between"><div><strong>Conteúdo publicado</strong><small>Prévia do servidor · não é captura física</small></div><a className="text-link" href={url} target="_blank" rel="noreferrer"><ExternalLink size={15}/> Abrir</a></div>{wall&&<div className="panel-tabs"><button className={panel===0?'selected':''} onClick={()=>setPanel(0)}>Todos</button>{[1,...panels].map((p,i)=><button title={i===0?'Consolidado':months[i-1]} className={panel===p?'selected':''} onClick={()=>setPanel(p)} key={p}>{String(p).padStart(2,'0')}</button>)}</div>}<div className={'preview-stage '+(wall&&panel===0?'wall':output&&output.height>output.width?'portrait':'')}>{enabled?<iframe title="Prévia publicada" key={url} src={url} allow="autoplay"/>:<Empty title="Prévia pausada"/>}</div><button className="quiet" onClick={()=>setEnabled(x=>!x)}>{enabled?'Pausar prévia':'Mostrar prévia'}</button></div>
}
export function Notice({error,children}:{error?:boolean;children:ReactNode}){return <div className={'notice '+(error?'error':'')} role={error?'alert':'status'}>{error?<AlertCircle size={18}/>:<CheckCircle2 size={18}/>}<span>{children}</span></div>}
