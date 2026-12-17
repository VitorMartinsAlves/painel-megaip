let csrf='';
export class ApiError extends Error{constructor(message:string,public status:number){super(message)}}
export function setCSRF(token:string){csrf=token}
export async function api<T=unknown>(path:string,method='GET',data?:unknown):Promise<T>{
 const r=await fetch(path,{method,cache:'no-store',signal:AbortSignal.timeout(20000),headers:{'Content-Type':'application/json','X-CSRF-Token':csrf},...(data===undefined?{}:{body:JSON.stringify(data)})});
 const body=await r.json().catch(()=>({}));
 if(!r.ok)throw new ApiError(body.error||'Não foi possível concluir a operação ('+r.status+').',r.status);
 return body as T;
}
export function upload(file:File,purpose:string,progress:(n:number)=>void):Promise<void>{
 return new Promise((resolve,reject)=>{
  const x=new XMLHttpRequest();x.open('POST','/api/commercials');x.timeout=900000;x.setRequestHeader('X-CSRF-Token',csrf);
  x.upload.onprogress=e=>{if(e.lengthComputable)progress(e.loaded/e.total)};
  x.onload=()=>{if(x.status>=200&&x.status<300)resolve();else{let msg='Falha no envio ('+x.status+').';try{msg=JSON.parse(x.responseText).error||msg}catch{}reject(new Error(msg))}};
  x.onerror=x.ontimeout=()=>reject(new Error('Conexão interrompida durante o envio.'));
  const form=new FormData();form.append('video',file);form.append('purpose',purpose);x.send(form);
 });
}
