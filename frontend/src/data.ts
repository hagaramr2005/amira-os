import {useEffect,useState} from 'react'

export type Workspace = {id:string;name:string;at:string;rows:number;invoices:number;catalog:boolean}
export type Health = {mode:'demo'|'real'|'file'|'pos'|'clean';operator_tools:boolean;pos:boolean;base_mode:'demo'|'real'|'file'|'pos'|'clean';file:Workspace|null; source:boolean; target:boolean; ollama:boolean; session:string}
export type Point = {label:string; value:number}
export type Metrics = {
 unassigned:Record<'manual'|'unlinked',{value:number;count:number}>;file_mode:boolean;catalog_provided:boolean;revenue:number;count:number;average:number;trend:Point[];products:Point[];reps:Point[];
 branches:Point[];categories:Point[];mapped:number;unresolved:number;line_count:number;pending:number;
 collected:number;refunds:number;recorded_paid:number;discrepancy:number;net_collected:number;
 clean_mode:boolean;cost_covered_lines:number;stock_covered_products:number;catalog_size:number;
 line_sales:number;line_cost:number;gross_margin:number|null;price_outliers:number;
 customers:number;repeat_customers:number;segments:Point[];retention_eligible:number;retained:number;
 rfm:{label:string;recency:number;frequency:number;spend:number}[];product_costs:Point[];
 price_details:{id:number;name:string;historical:number;catalog:number}[];discrepancies:Point[];discrepancy_count:number;
 source:string;quality:Record<QualityKey,Amount>;quality_labels:Record<QualityKey,string>
 ranking_excluded:{products:Amount;categories:Amount}
 reconciliation:{discount?:number;shipping?:number;unresolved?:number;invoice_total:number;line_total:number;difference:number;known_categories:number;known_count:number;line_count:number}
}
export type Amount={value:number;count:number}
export type QualityKey='category_missing'|'category_provisional'|'manual'|'unlinked'|'unlinked_pending'|'unlinked_other'
export const SOURCE_LABELS:Record<string,string>={clean:'نسخة AMIRA OS المنضّفة',postgres:'فواتير PostgreSQL التاريخية',demo:'بيانات اصطناعية تجريبية',file:'ملف مبيعات مستورد',pos:'عمليات POS الجديدة'}
export type BriefAction={id:string;tone:'urgent'|'watch'|'info';title:string;detail:string;rows:{label:string;value:string}[];href:string;cta:string;source:string;basis?:string}
export type Brief={period:string|null;happened:{text:string;href:string;source:string}[];actions:BriefAction[];more_actions:number;pos:boolean;historical:boolean;operator_tools:boolean}
export type Link={label:string;href:string}
export type Answer={mode:'ollama'|'summary'|'unsupported';model:string|null;question:string|null;label:string|null;answer:string;title?:string;period:string|null
 figures:{label:string;value:string}[];rows:{text:string}[];sources:{id:string;label:string}[];limits:string[];links:Link[];actions:Link[];suggestions?:{id:string;label:string}[]}
let session=''
const workspaceId=localStorage.getItem('amira-file-workspace')??''
export function openWorkspace(key:string, page:string){
 if(key)localStorage.setItem('amira-file-workspace',key)
 else localStorage.removeItem('amira-file-workspace')
 history.replaceState(null,'','#'+page)
 location.reload()
}
export class ApiError extends Error {
 constructor(readonly status:number,readonly detail:unknown){super(String(status))}
}
function requestHeaders(body=false):Record<string,string>{
 return {...(workspaceId?{'x-amira-workspace':workspaceId}:{}),...(body?{'content-type':'application/json','x-amira-session':session}:{})}
}
export function reportUrl(id:string,kind:'report'|'normalized'='report'){
 const suffix=workspaceId?'?workspace='+encodeURIComponent(workspaceId):''
 return '/api/jobs/'+encodeURIComponent(id)+'/'+kind+'.csv'+suffix
}
export async function api<T>(path:string,body?:unknown,signal?:AbortSignal):Promise<T>{
 const response=await fetch('/api'+path,{signal,headers:requestHeaders(body!==undefined),...(body===undefined?{}:{
  method:'POST',body:JSON.stringify(body)
 })})
 if(!response.ok){
  if(path==='/health'&&response.status===404&&workspaceId){openWorkspace('','imports')}
  const problem=await response.json().catch(()=>null) as {detail?:unknown}|null
  throw new ApiError(response.status,problem?.detail)
 }
 const data=await response.json() as T
 if(path==='/health') session=(data as Health).session
 return data
}
export function useApi<T>(path:string,refresh=0,interval=0){
 const [result,set]=useState<{path:string;refresh:number;data?:T;error?:string}>({path,refresh})
 useEffect(()=>{
  if(!path)return
  const abort=new AbortController()
  let timer:number|undefined
  async function load(){
   try{
    const data=await api<T>(path,undefined,abort.signal)
    if(!abort.signal.aborted) set({path,refresh,data})
   }catch{
    if(!abort.signal.aborted) set({path,refresh,error:'تعذّر الاتصال بالخدمة. حاول مرة أخرى.'})
   }finally{
    if(interval&&!abort.signal.aborted) timer=window.setTimeout(load,interval)
   }
  }
  void load()
  return()=>{abort.abort();window.clearTimeout(timer)}
 },[path,refresh,interval])
 return result.path===path&&result.refresh===refresh?result:{path,refresh}
}
export const number=(value:number)=>new Intl.NumberFormat('ar-EG',{maximumFractionDigits:1}).format(value)
export const money=(value:number)=>new Intl.NumberFormat('ar-EG',{style:'currency',currency:'EGP',minimumFractionDigits:0,maximumFractionDigits:Math.abs(value)>=1000?0:2}).format(value)

/** Hash routes carry optional params: `#cycle?focus=low&item=box`. */
export function hashRoute(hash=location.hash){
 const [page,query='']=hash.slice(1).split('?')
 return {page,params:new URLSearchParams(query)}
}
export function useHashParams(){
 const [,tick]=useState(0)
 useEffect(()=>{const update=()=>tick(n=>n+1);window.addEventListener('hashchange',update);return()=>window.removeEventListener('hashchange',update)},[])
 return hashRoute().params
}
/** Replace only the query part of the current hash, so a drill-down can be reloaded or shared. */
export function setHashParams(values:Record<string,string|undefined>){
 const {page,params}=hashRoute()
 for(const [key,value] of Object.entries(values)){if(value)params.set(key,value);else params.delete(key)}
 const query=params.toString()
 history.replaceState(null,'','#'+page+(query?'?'+query:''))
}
/** State that survives leaving a screen and coming back (search text, filters, page). Per tab, never sent anywhere. */
export function useSticky<T>(key:string,initial:T):[T,(value:T)=>void]{
 const [value,set]=useState<T>(()=>{
  try{const saved=sessionStorage.getItem('amira:'+key);if(saved!==null)return JSON.parse(saved) as T}catch{/* storage may be blocked */}
  return initial
 })
 return [value,next=>{set(next);try{sessionStorage.setItem('amira:'+key,JSON.stringify(next))}catch{/* ignore */}}]
}
export const SOURCE_TONE=(id:string)=>'src-'+id
