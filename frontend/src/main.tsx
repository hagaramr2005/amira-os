import {lazy,Suspense,useEffect,useRef,useState} from 'react'
import {createRoot} from 'react-dom/client'
import {Activity,BarChart3,Boxes,ChartNoAxesCombined,ChevronLeft,ClipboardCheck,FlaskConical,FileUp,Gauge,House,Menu,Receipt,Settings,ShieldCheck,Sparkles,Users,Wallet,X} from 'lucide-react'
import {WorkspaceSearch} from './workspaces'
import {hashRoute,useApi,type Health} from './data'
import {Welcome,Loading,ErrorBox,depth} from './ui'
import '@fontsource/ibm-plex-sans-arabic/arabic-400.css'
import '@fontsource/ibm-plex-sans-arabic/arabic-600.css'
import '@fontsource/ibm-plex-sans-arabic/arabic-700.css'
import './style.css'

const Overview=lazy(()=>import('./overview'))
const Catalog=lazy(()=>import('./catalog'))
const Studio=lazy(()=>import('./studio'))
const Lab=lazy(()=>import('./lab'))
const Imports=lazy(()=>import('./imports'))
const Pos=lazy(()=>import('./pos'))
const Command=lazy(()=>import('./intelligence').then(m=>({default:m.CommandCenter})))
const Evaluation=lazy(()=>import('./intelligence').then(m=>({default:m.EvaluationLab})))
const Cycle=lazy(()=>import('./cycle'))
const Inventory=lazy(()=>import('./operations').then(m=>({default:m.Inventory})))
const groups=[
 {label:'نظرة عامة',items:[['dashboard','لوحة القيادة',Gauge],['insights','تحليلات الأعمال',BarChart3],['command','مركز قيادة العمليات',Activity]]},
 {label:'عمليات المتجر',items:[['pos','نقطة البيع',Receipt],['inventory','المخزون التشغيلي',Boxes],['cycle','المخزون والمشتريات',ClipboardCheck],['products','دليل المنتجات',Boxes],['invoices','الفواتير والمبيعات',Receipt],['pricing','التسعير والربحية',ChartNoAxesCombined],['customers','ولاء العملاء',Users],['treasury','تسوية الخزينة',Wallet]]},
 {label:'مختبر البيانات',items:[['imports','استيراد البيانات',FileUp],['quality','جودة البيانات',Activity],['evaluation','مختبر تقييم المطابقة',ClipboardCheck],['matching','مراجعة المطابقات',Sparkles],['twin','التوأم الرقمي',FlaskConical],['forecast','التوقعات والشذوذ',ChartNoAxesCombined],['audit','سجل التدقيق',ClipboardCheck]]},
 {label:'النظام',items:[['system','حالة النظام',Settings]]}
] as const
const routes=groups.flatMap(g=>g.items.map(i=>i[0]))
const operatorRoutes=['imports','quality','matching','evaluation','audit','system']
const current=():typeof routes[number]|''=>routes.find(r=>r===hashRoute().page)??''

function App(){
 const [page,navigate]=useState(current),[open,drawer]=useState(false),[collapsed,collapse]=useState(false)
 const [refresh,setRefresh]=useState(0),[message,toast]=useState('')
 const health=useApi<Health>('/health',refresh,12000)
 const activeJob=useApi<{status:string}[]>(page&&health.data?.operator_tools?'/jobs':'',0,2200).data?.[0]?.status==='running'
 const menuButton=useRef<HTMLButtonElement>(null)
 const sidebar=useRef<HTMLElement>(null)
 useEffect(()=>{
  if(open) sidebar.current?.querySelector<HTMLElement>('a[aria-current="page"]')?.focus()
 },[open])
 function closeDrawer(){drawer(false);menuButton.current?.focus()}
 useEffect(()=>{
  function update(){navigate(current());drawer(false);window.scrollTo(0,0)}
  window.addEventListener('hashchange',update)
  return()=>window.removeEventListener('hashchange',update)
 },[])
 useEffect(()=>{
  if(!message)return
  const timer=setTimeout(()=>toast(''),4000)
  return()=>clearTimeout(timer)
 },[message])
 if(health.data?.base_mode==='pos')return <div className="pos-shell" dir="rtl"><header className="topbar"><div><img src="/logo.png" width="38" height="38" alt="أميرة السبوع"/><b>AMIRA POS · تجريبي</b><a href="#pos">نقطة البيع</a><a href="#inventory">الجرد</a><a href="#cycle">المخزون والمشتريات</a><a href="#command">مركز القيادة</a><a href="#evaluation">مختبر التقييم</a></div></header><main className="content page"><Suspense fallback={<Loading/>}>{page==='command'?<Command review={false} brief/>:page==='evaluation'?<Evaluation/>:page==='cycle'?<Cycle/>:page==='inventory'?<Inventory/>:<Pos/>}</Suspense></main></div>
 if(!page)return <Welcome enter={()=>{location.hash=health.data?.mode==='file'&&!health.data.file?'imports':'dashboard'}}/>
 const ready=health.data
 const available=(id:string)=>(!operatorRoutes.includes(id)||ready?.operator_tools)
  &&(!['pos','inventory','cycle','command'].includes(id)||ready?.pos)
 const searchLinks=groups.flatMap(group=>group.items.filter(([id])=>available(id)).map(([id,label])=>({id,label,group:group.label})))
 const dock=ready?.pos?['dashboard','pos','cycle','insights','command']:['dashboard','insights','quality','evaluation','twin']
 return <div className={'shell '+(collapsed?'collapsed':'')}>
 <a className="skip" href="#main-content" onClick={e=>{e.preventDefault();document.querySelector<HTMLElement>('main')?.focus()}}>انتقل إلى المحتوى</a>
 {open&&<button className="scrim" aria-label="إغلاق القائمة" onClick={closeDrawer}/>}
 <aside className={'sidebar '+(open?'open':'')} id="navigation" ref={sidebar} onKeyDown={e=>{if(e.key==='Escape')closeDrawer()}}>
  <a href="#" className="brand"><img src="/logo.png" alt="أميرة السبوع"/><span><b dir="ltr">AMIRA OS</b><small>أميرة السبوع</small></span></a>
  <nav aria-label="التنقل الرئيسي">{groups.map(g=><div className="nav-group" key={g.label}><p>{g.label}</p>{g.items.filter(([id])=>available(id)).map(([id,label,Icon])=><a key={id} href={'#'+id} title={label} aria-current={page===id?'page':undefined}><Icon size={17}/><span>{label}</span>{id==='quality'&&activeJob&&<i className="job-dot" role="status" aria-label="معالجة جارية"/>}</a>)}</div>)}</nav>
  <div className="sidebar-footer"><button onClick={()=>collapse(!collapsed)} aria-label="تبديل حجم القائمة" className="desktop-only"><ChevronLeft size={18}/><span>{collapsed?'توسيع القائمة':'طي القائمة'}</span></button><a href="#" title="صفحة الترحيب"><House size={16}/><span>صفحة الترحيب</span></a></div>
 </aside>
 <div className="workspace">
  <header className="topbar"><div><button ref={menuButton} className="mobile-only icon-btn" aria-label={open?'إغلاق القائمة':'فتح القائمة'} aria-expanded={open} aria-controls="navigation" onClick={()=>drawer(!open)}>{open?<X/>:<Menu/>}</button><WorkspaceSearch links={searchLinks}/></div><div><span className={'mode '+(ready?.mode==='real'||ready?.file?'real':'')}><i/>{ready?.mode==='clean'?'بيانات فعلية · النسخة المنضّفة':ready?.mode==='demo'?'وضع تجريبي · بيانات اصطناعية':ready?.mode==='real'?'وضع محلي · بيانات فعلية':ready?.file?'ملف مستورد · '+ready.file.name:ready?.mode==='file'?'مساحة عمل الملفات':'جارٍ التحقق من الوضع'}</span>{ready?.operator_tools&&<a className="icon-btn" href="#system" aria-label="حالة النظام"><ShieldCheck size={18}/></a>}</div></header>
  <main id="main-content" className="content" tabIndex={-1} onPointerMove={page==='dashboard'?depth:undefined}>
  {health.error?<ErrorBox retry={()=>setRefresh(n=>n+1)}/>:!ready?<Loading/>:
  <Suspense fallback={<Loading/>}><div className="page" key={page}>
  {!available(page)?<ErrorBox>المساحة دي مخصصة للتجهيز. <a href="#dashboard">لوحة المبيعات</a></ErrorBox>:page==='pos'||page==='inventory'||page==='cycle'||page==='command'?!ready.pos?<ErrorBox>نقطة البيع والمخزون مش متاحين في وضع الملفات. شغّلي START_AMIRA_POSTGRES.cmd أو START_AMIRA_POS.cmd.</ErrorBox>:page==='pos'?<div className="pos-integrated"><Pos allowDemo={ready.mode!=='real'}/></div>:page==='command'?<Command review={ready.operator_tools}/>:page==='cycle'?<Cycle/>:<Inventory/>:page==='evaluation'?<Evaluation/>:page==='imports'?<Imports health={ready}/>:ready.mode==='file'&&!ready.file?<ErrorBox>ارفعي ملف المبيعات أولًا. <a href="#imports">افتحي استيراد البيانات</a></ErrorBox>:page==='dashboard'||page==='insights'?<Overview details={page==='insights'} connected={ready.pos} operatorTools={ready.operator_tools}/>:page==='products'||page==='invoices'?<Catalog kind={page} imported={Boolean(ready.file)} catalogProvided={ready.file?.catalog??true}/>:
   page==='quality'||page==='matching'||page==='audit'||page==='system'?<Studio page={page} health={ready} toast={toast}/>:<Lab page={page}/>}
  </div></Suspense>}
  </main>
 <nav className="living-dock" aria-label="اختصارات مساحات العمل">{groups.map(group=>group.items).flat().filter(([id])=>dock.includes(id)).sort((a,b)=>dock.indexOf(a[0])-dock.indexOf(b[0])).map(([id,label,Icon])=><a key={id} href={'#'+id} aria-current={page===id?'page':undefined}><Icon size={19}/><span>{label}</span></a>)}</nav>
 </div><div className="toast-region" role="status">{message&&<div className="toast">{message}</div>}</div></div>
}
createRoot(document.getElementById('root')!).render(<App/>)
