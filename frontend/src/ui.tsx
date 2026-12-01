import {useEffect,useId,useRef,useState,type ReactNode} from 'react'
import {ArrowUpLeft,BarChart3,Cloud,Inbox,X} from 'lucide-react'
import {number,money,type Point} from './data'

export function Dialog({title,close,children,wide=false}:{title:string;close:()=>void;children:ReactNode;wide?:boolean}){
 const element=useRef<HTMLDialogElement>(null)
 useEffect(()=>{element.current?.showModal()},[])
 return <dialog ref={element} className={wide?'wide':undefined} onCancel={close} aria-label={title}><header><h2>{title}</h2><button className="icon-btn" onClick={close} aria-label="إغلاق"><X size={20}/></button></header>{children}</dialog>
}
/** Explicit confirmation before anything that records a purchase, a receipt or a stock change. */
export function Confirm({title,confirmLabel,busy=false,onConfirm,close,children}:{title:string;confirmLabel:string;busy?:boolean;onConfirm:()=>void;close:()=>void;children:ReactNode}){
 return <Dialog title={title} close={close}>{children}
  <div className="confirm-actions"><button className="primary" disabled={busy} onClick={onConfirm}>{confirmLabel}</button><button type="button" disabled={busy} onClick={close}>رجوع بدون حفظ</button></div></Dialog>
}
export function Header({section,title,description,extra}:{section:string;title:string;description:string;extra?:ReactNode}){
 return <header className="page-title"><div><div className="eyebrow">{section}</div><h1>{title}</h1><p>{description}</p></div>{extra}</header>
}
export function Card({title,children,sub,className=''}:{title?:string;children:ReactNode;sub?:string;className?:string}){
 return <section className={'card '+className}>{title&&<header className="card-title"><h2>{title}</h2>{sub&&<p>{sub}</p>}</header>}{children}</section>
}
export function Loading(){return <div className="card skeleton" role="status"><span>جارٍ تحميل البيانات…</span><i/><i/><i/></div>}
export function Empty({children='لا توجد بيانات في هذا النطاق.'}:{children?:ReactNode}){return <div className="empty"><Inbox size={24}/><p>{children}</p></div>}
export function ErrorBox({retry,children='تعذّر إكمال العملية. حاول مجددًا.'}:{retry?:()=>void;children?:ReactNode}){
 return <div className="error" role="alert">{children} {retry&&<button onClick={retry}>إعادة المحاولة</button>}</div>
}
export function Count({value,format=number}:{value:number;format?:(n:number)=>string}){
 const [shown,set]=useState(value);const previous=useRef(0)
 useEffect(()=>{
  if(window.matchMedia('(prefers-reduced-motion: reduce)').matches){set(value);previous.current=value;return}
  let frame=0;const start=performance.now(), from=previous.current
  function step(now:number){
   const t=Math.min(1,(now-start)/460)
   const n=from+(value-from)*(1-(1-t)**3)
   set(n);previous.current=n
   if(t<1)frame=requestAnimationFrame(step)
  }
  frame=requestAnimationFrame(step)
  return()=>cancelAnimationFrame(frame)
 },[value])
 return <span>{format(shown)}</span>
}
export function Bars({rows,format=money,onPick,pickLabel='افتحي البنود'}:{rows:Point[];format?:(value:number)=>string;onPick?:(label:string)=>void;pickLabel?:string}){
 const [active,select]=useState<string>()
 const scale=Math.max(1,...rows.map(p=>Math.abs(p.value)))
 return rows.length?<div className="bars">{rows.map(row=><button key={row.label} className={active===row.label?'bar active':'bar'}
  type="button" onClick={()=>onPick?onPick(row.label):select(active===row.label?undefined:row.label)} aria-pressed={onPick?undefined:active===row.label} title={onPick?pickLabel+': '+row.label:undefined}>
  <span>{row.label}</span><b>{format(row.value)}</b><span className="track"><i style={{width:Math.abs(row.value)/scale*100+'%'}}/></span>
 </button>)}</div>:<Empty/>
}
export function Trend({rows,format=money,title='إجمالي المبيعات حسب اليوم',onPick}:{rows:Point[];format?:(value:number)=>string;title?:string;onPick?:(label:string)=>void}){
 const id=useId();const [active,select]=useState<number|null>(null)
 if(!rows.length)return <Empty/>
 const max=Math.max(1,...rows.map(p=>p.value)), min=Math.min(0,...rows.map(p=>p.value))
 const coords=rows.map((p,i)=>[24+i*(632/Math.max(1,rows.length-1)),165-(p.value-min)*143/(max-min)])
 const line=coords.map(([x,y])=>x+','+y).join(' ')
 const focused=active===null?undefined:rows[active]
 return <div className="chart">
 <div className="chart-label"><BarChart3 size={15}/>{focused?focused.label+' · '+format(focused.value):title}</div>
 <svg viewBox="0 0 680 190" onPointerMove={e=>{const r=e.currentTarget.getBoundingClientRect();const x=(e.clientX-r.left)/r.width*680;select(Math.max(0,Math.min(rows.length-1,Math.round((x-24)/632*(rows.length-1)))))}} role="img" aria-label={title}>
  <defs><linearGradient id={id} x2="0" y2="1"><stop stopColor="#79caf4" stopOpacity=".47"/><stop offset="1" stopColor="#79caf4" stopOpacity=".04"/></linearGradient></defs>
  {[25,60,95,130,165].map(y=><path key={y} d={'M 24 '+y+' H 656'} stroke="#dbeaf5" strokeDasharray="4 5"/>)}
  <polygon points={'24,165 '+line+' '+coords.at(-1)?.[0]+',165'} fill={'url(#'+id+')'}/>
  <polyline points={line} fill="none" stroke="#2875a8" strokeWidth="3" strokeLinejoin="round"/>
  {active!==null&&coords[active]&&<circle cx={coords[active][0]} cy={coords[active][1]} r="5" fill="#2875a8"/>}
 </svg>
 <label className="scrub">استكشف التاريخ <input type="range" min="0" max={rows.length-1} value={Math.min(active??0,rows.length-1)} onChange={e=>select(+e.target.value)}/></label>
 <div className="chart-dates" dir="ltr"><span>{rows[0].label}</span><span>{rows.at(-1)?.label}</span></div>
 {onPick&&focused&&<button type="button" className="secondary" onClick={()=>onPick(focused.label)}>افتحي بنود يوم {focused.label}</button>}
 </div>
}
export function Atmosphere({variant='clouds'}:{variant?:'clouds'|'constellation'|'grid'}){
 return <div className={'atmosphere '+variant} aria-hidden="true">
 {variant==='clouds'&&<><Cloud className="cloud cloud-one"/><Cloud className="cloud cloud-two"/><Cloud className="cloud cloud-three"/></>}
 {variant==='constellation'&&<svg className="constellation-map" viewBox="0 0 600 220"><path d="M10 145L105 88 195 145 298 48 385 97 536 36 580 140 460 173 385 97 195 145 85 200"/>
 {[[10,145],[105,88],[195,145],[298,48],[385,97],[536,36],[580,140],[460,173],[85,200]].map(([x,y])=><circle key={x} cx={x} cy={y} r="4"/>)}</svg>}
 {variant==='grid'&&<div className="simulation-panels"><i/><i/><i/></div>}
 {variant==='clouds'&&Array.from({length:9},(_,i)=><i className={i%3===0?"particle star":"particle"} key={i} style={{left:(i*23%96+2)+'%',top:(i*17%90+8)+'%',animationDelay:-i*1.5+'s'}}/>)}
 </div>
}
export function depth(e:React.PointerEvent<HTMLElement>){
  if(window.matchMedia('(prefers-reduced-motion: reduce)').matches)return
  const r=e.currentTarget.getBoundingClientRect()
  e.currentTarget.style.setProperty('--depth-x',((e.clientX-r.left-r.width/2)/60)+'px')
  e.currentTarget.style.setProperty('--depth-y',((e.clientY-r.top-r.height/2)/60)+'px')
}
export function Welcome({enter}:{enter:()=>void}){
 return <main className="welcome" onPointerMove={depth}><Atmosphere/>
  <div className="welcome-content">
   <img className="welcome-logo" src="/logo.png" alt="أميرة السبوع، DO2ROM GROUP"/>
   <div className="eyebrow brand-word" dir="ltr">AMIRA OS <span>·</span> DO2ROM GROUP</div>
   <h1>أميرة السبوع<br/><em>من البيع للقرار</em></h1>
   <p>من فواتير البيع إلى قرارات التسعير. افهم أداء أميرة السبوع، راجع جودة البيانات، وقارن قراراتك قبل تنفيذها.</p>
   <button className="primary enter" onClick={enter}>الدخول إلى AMIRA OS <ArrowUpLeft size={20}/></button>
  </div>
  <div className="welcome-orbit" aria-hidden="true">
   <div className="orbit-ring orbit-ring-outer"/><div className="orbit-ring orbit-ring-inner"/>
   <div className="orbit-core"><Cloud size={103} strokeWidth={.9}/></div>
   <div className="orbit-chip orbit-sales"><BarChart3 size={22}/> المبيعات</div>
   <div className="orbit-chip orbit-quality"><Inbox size={22}/> جودة البيانات</div>
   <div className="orbit-chip orbit-scenarios">مختبر السيناريوهات</div>
  </div>
 </main>
}
