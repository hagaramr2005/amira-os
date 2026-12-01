import {useState} from 'react'
import {OperatingSummary} from './operations'
import {Activity,ArrowUpLeft,CalendarDays,CircleDollarSign,Receipt,ShoppingBag,Sparkles} from 'lucide-react'
import {money,number,setHashParams,useApi,useHashParams,type Metrics} from './data'
import {Assistant,DrillDialog,QualityPanel,StoreBrief} from './brief'
import {Atmosphere,Bars,Card,Count,Empty,ErrorBox,Header,Loading,Trend} from './ui'

export default function Overview({details,connected=false,operatorTools=true}:{details:boolean;connected?:boolean;operatorTools?:boolean}){
 const [start,setStart]=useState(''),[end,setEnd]=useState(''),[range,setRange]=useState(''),[refresh,retry]=useState(0)
 const {data:m,error}=useApi<Metrics>('/dashboard'+range,refresh)
 const applied=new URLSearchParams(range)
 const [from,to]=[applied.get('start')??'',applied.get('end')??'']
 // `#insights?drill=unlinked_pending` opens the lines behind a number; the dialog is part of the address.
 const params=useHashParams()
 const drill=params.get('drill')?{kind:params.get('drill')!,value:params.get('value')??''}:undefined
 const [, force]=useState(0)
 const openDrill=(kind:string,value='')=>{setHashParams({drill:kind,value:value||undefined});force(n=>n+1)}
 const closeDrill=()=>{setHashParams({drill:undefined,value:undefined});force(n=>n+1)}
 const filters=<form className="filters" onSubmit={e=>{e.preventDefault();setRange('?'+new URLSearchParams({...start&&{start},...end&&{end}}))}}>
  <CalendarDays size={17}/><label>من<input aria-label="من تاريخ" type="date" value={start} onChange={e=>setStart(e.target.value)}/></label>
  <label>إلى<input aria-label="إلى تاريخ" type="date" min={start||undefined} value={end} onChange={e=>setEnd(e.target.value)}/></label>
  <button className="secondary">تطبيق</button>{range&&<button type="button" onClick={()=>{setRange('');setStart('');setEnd('')}}>مسح</button>}
 </form>
 return <>
 {!details&&<div className="dashboard-depth" aria-hidden="true"/>}
 <Header section={details?'ذكاء الأعمال':'مركز القيادة'} title={details?'تحليلات الأعمال':'لوحة القيادة'} description="تابع أداء المبيعات وجودة بيانات المتجر في مكان واحد."/>
 {!details&&<StoreBrief start={from} end={to}/>}
 {!details&&<Assistant start={from} end={to}/>}
 {connected&&!details&&<OperatingSummary/>}
 {!details&&<h2 className="section-title">أرقام الفواتير</h2>}
 {filters}
 {error?<ErrorBox retry={()=>retry(refresh+1)}/>:!m?<Loading/>:<>
 {!details&&<div className="kpis">
 {([{label:'إجمالي المبيعات',value:m.revenue,icon:CircleDollarSign,format:money,tone:'blue'},
 {label:'عدد الفواتير',value:m.count,icon:Receipt,format:number,tone:'pink'},
 {label:'متوسط الفاتورة',value:m.average,icon:ShoppingBag,format:money,tone:'violet'},
 {label:'قيمة بنود خارج ترتيب المنتجات',value:m.ranking_excluded.products.value,icon:Activity,format:money,tone:'mint',drill:'excluded'}] as {label:string;value:number;icon:typeof Activity;format:(n:number)=>string;tone:string;drill?:string}[]).map(k=><Card key={k.label} className={'kpi '+k.tone}><div className="tile-icon"><k.icon size={21}/></div><div><p>{k.label}</p><strong><Count value={k.value} format={k.format}/></strong>{k.drill&&k.value>0&&<button type="button" className="text-btn" onClick={()=>openDrill(k.drill!)}>افتحي البنود</button>}</div></Card>)}
 </div>}
 <div className="dashboard-grid">
  <Card title="اتجاه المبيعات" sub="إجمالي الفواتير غير الملغاة وغير المسودة. اختاري يوم وافتحي بنوده."><Trend rows={m.trend} onPick={day=>openDrill('day',day)}/></Card>
  <Card title="المنتجات الأعلى مبيعًا" sub="الأصناف المعروفة بحسب قيمة بنود الفواتير. اضغطي على صنف لفتح بنوده."><Bars rows={m.products.slice(0,5)} onPick={label=>openDrill('product',label)}/>
  {m.ranking_excluded.products.count>0&&<p className="rank-note">خارج الترتيب: <button type="button" className="text-btn" onClick={()=>openDrill('excluded')}>{money(m.ranking_excluded.products.value)} · {number(m.ranking_excluded.products.count)} بند</button> ({[m.quality.manual.count&&'يدوي: '+number(m.quality.manual.count),m.quality.unlinked.count&&'بدون رابط: '+number(m.quality.unlinked.count)].filter(Boolean).join('، ')}). محسوبة في إجمالي المبيعات.</p>}
  </Card>
 </div>
 {!details&&operatorTools&&<section className="quality-banner"><Atmosphere variant="constellation"/><div className="tile-icon"><Sparkles size={22}/></div>
 <div><h2>جودة البيانات</h2><p>{number(m.pending)} اقتراحًا بانتظار المراجعة · {number(m.mapped)} بندًا مربوطًا بعد الاعتماد</p></div>
 <a className="secondary" href="#quality">افتح مركز الجودة <ArrowUpLeft size={16}/></a></section>}
 {!details&&!m.file_mode&&<Card className="finance-strip"><div><p>إيصالات التحصيل</p><b>{money(m.collected)}</b></div><div><p>المرتجعات</p><b>{money(m.refunds)}</b></div><div><p>صافي التحصيل</p><b>{money(m.net_collected)}</b></div><a className="secondary" href="#treasury">تفاصيل التسوية <ArrowUpLeft size={15}/></a></Card>}
 <div className="three-grid">
 <Card title="حسب فئة المنتج" sub="الأصناف اللي ليها فئة معتمدة فقط">{m.categories.length?<Bars rows={m.categories} onPick={label=>openDrill('category',label)}/>:<Empty>مفيش فئات معتمدة لحد دلوقتي، فالبنود كلها «بدون فئة»{m.quality.category_provisional.count>0&&<> ({number(m.quality.category_provisional.count)} بند ليه اقتراح فئة مبدئي لسه ما اتعتمدش)</>}. القيمة محسوبة في إجمالي المبيعات.</Empty>}
 {m.ranking_excluded.categories.count>0&&<p className="rank-note">خارج ترتيب الفئات: {money(m.ranking_excluded.categories.value)} · {number(m.ranking_excluded.categories.count)} بند (منها {number(m.quality.category_missing.count)} منتج بدون فئة). <a href="#insights">شوفي التفاصيل في التحليلات</a></p>}</Card>
 {!m.file_mode&&<Card title="حسب مسؤول المبيعات" sub="معرّفات داخلية"><Bars rows={m.reps}/></Card>}
 {!m.file_mode&&<Card title="حسب الفرع"><Bars rows={m.branches}/></Card>}
 </div>
 {m.clean_mode&&<Card title="تغطية المخزون"><p>{number(m.stock_covered_products)} من {number(m.catalog_size)} صنف برصيد موثّق. {m.stock_covered_products<m.catalog_size&&'الرصيد غير متاح للأصناف الباقية. توصيات التوريد تحتاج رصيدًا موثّقًا.'}</p></Card>}
 {details&&<QualityPanel m={m} open={openDrill}/>}
 {drill&&<DrillDialog key={drill.kind+drill.value} kind={drill.kind} value={drill.value} start={from} end={to} close={closeDrill}/>}
 </>}
 </>
}
