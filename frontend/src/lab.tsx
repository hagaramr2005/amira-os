import {useEffect,useState} from 'react'
import {FlaskConical} from 'lucide-react'
import {api,money,number,useApi,type Metrics,type Point} from './data'
import {Atmosphere,Bars,Card,Empty,ErrorBox,Header,Loading,Trend} from './ui'

type Input={demand:number;price:number;growth:number}
type Outcome={revenue:number;units:number;delta:number;unit_price:number;stock_gap:number|null}
type Result={baseline:number;available:number|null;a:Outcome;b:Outcome}
type Forecast={mae:number|null;baseline:number|null;lower:number|null;upper:number|null;alerts:Point[];holdout:number;series:Point[]}

function Twin(){
 const [a,setA]=useState<Input>({demand:0,price:0,growth:0})
 const [b,setB]=useState<Input>({demand:20,price:5,growth:0})
 const [result,setResult]=useState<Result>(),[error,setError]=useState(false),[refresh,retry]=useState(0)
 useEffect(()=>{
  const abort=new AbortController()
  const timer=setTimeout(()=>{
   void api<Result>('/twin',{a,b},abort.signal).then(r=>{if(!abort.signal.aborted){setError(false);setResult(r)}})
    .catch(()=>{if(!abort.signal.aborted)setError(true)})
  },150)
  return()=>{clearTimeout(timer);abort.abort()}
 },[a,b,refresh])
 const options:[keyof Input,string][]=[['demand','تغيّر الطلب'],['price','تغيّر السعر'],['growth','نمو إضافي']]
 return <div className="twin-workspace"><section className="studio-hero twin-hero"><Atmosphere variant="grid"/><Header section="مختبر السيناريوهات" title="التوأم الرقمي" description="عدّل الطلب والسعر وقارن تأثيرهما على المبيعات والمخزون ضمن افتراضات معلنة."/><span className="badge"><FlaskConical size={16}/> محاكاة افتراضية</span></section>
 <div className="twin-layout">
 {error?<ErrorBox retry={()=>retry(refresh+1)}/>:!result?<Loading/>:<Card title="أثر السيناريوهات على قيمة البيع" className="twin-stage">
 <div className="twin-outcomes" aria-label="مقارنة نتائج السيناريوهات">
 <div><span>السيناريو أ</span><strong>{money(result.a.revenue)}</strong><small>{result.a.stock_gap===null?'المخزون غير متاح':number(result.a.stock_gap)+' وحدة فجوة مخزون'}</small></div>
 <div><span>السيناريو ب</span><strong>{money(result.b.revenue)}</strong><small>{result.b.stock_gap===null?'المخزون غير متاح':number(result.b.stock_gap)+' وحدة فجوة مخزون'}</small></div>
 </div><Bars rows={[{label:'الأساس التاريخي',value:result.baseline},{label:'السيناريو أ',value:result.a.revenue},{label:'السيناريو ب',value:result.b.revenue}]}/></Card>}
 <div className="twin-controls">{([{title:'السيناريو أ',v:a,set:setA,out:result?.a},{title:'السيناريو ب',v:b,set:setB,out:result?.b}]).map(s=><Card key={s.title} title={s.title}>
 {options.map(([key,label])=><label className="slider" key={key}><span>{label}</span><b dir="ltr">{number(s.v[key])}%</b><input type="range" min="-60" max="100" value={s.v[key]} onChange={e=>s.set({...s.v,[key]:Number(e.target.value)})}/></label>)}
 {s.out&&<><strong className="metric">{money(s.out.revenue)}</strong><p>التغيّر عن الأساس {money(s.out.delta)} · الوحدات {number(s.out.units)} · سعر الوحدة {money(s.out.unit_price)}</p><p>{s.out.stock_gap===null?'المخزون غير متاح':'فجوة المخزون التقديرية: '+number(s.out.stock_gap)+' وحدة'}</p></>}
 </Card>)}</div>
 </div>
 <Card title="كيف تُحسب النتيجة؟"><p>الوحدات التاريخية × معامل الطلب × معامل النمو. متوسط سعر الوحدة التاريخي × معامل السعر. قيمة البيع = الوحدات المفترضة × السعر المفترض.</p><p>تُقارَن الوحدات بالمخزون المتاح الحالي إجمالاً. اختلاف فئات المنتجات والفترة قد يحدّ من جدوى المقارنة. الإيراد المعروض غير مقيّد بالمخزون.</p></Card>
 </div>
}
function ForecastView(){
 const [measure,setMeasure]=useState<'sales'|'units'>('sales')
 const [refresh,retry]=useState(0)
 const f=useApi<Forecast>('/forecast?measure='+measure,refresh)
 const format=measure==='units'?number:money
 return <><Header section="تحليلات الأعمال" title="التوقعات والشذوذ" description="خط أساس يومي بسيط يُراجَع على سبعة أيام خارج عينة التدريب."/>
 <div className="segmented" role="group" aria-label="نوع السلسلة"><button aria-pressed={measure==='sales'} onClick={()=>setMeasure('sales')}>قيمة المبيعات</button><button aria-pressed={measure==='units'} onClick={()=>setMeasure('units')}>الوحدات المبيعة</button></div>
 {f.error?<ErrorBox retry={()=>retry(refresh+1)}/>:!f.data?<Loading/>:<>
 <div className="three-grid"><Card title="خط أساس اليوم التالي"><strong className="metric">{f.data.baseline===null?'بيانات غير كافية':format(f.data.baseline)}</strong></Card>
 <Card title="متوسط الخطأ المطلق"><strong className="metric">{f.data.mae===null?'بيانات غير كافية':format(f.data.mae)}</strong></Card>
 <Card title="حدود إنذار التحقق"><strong>{f.data.lower===null||f.data.upper===null?'بيانات غير كافية':format(f.data.lower)+' – '+format(f.data.upper)}</strong></Card></div>
 <Card title="السلسلة التاريخية"><Trend rows={f.data.series} format={format} title={measure==='units'?'الوحدات المبيعة حسب اليوم':'إجمالي المبيعات حسب اليوم'}/></Card>
 <Card title="أيام تحقق خارج حدود الإنذار" sub="الحدود هي متوسط التدريب ± ضعفي الانحراف المعياري. لا تمثّل مجال ثقة احتماليًا."><Bars rows={f.data.alerts} format={format}/></Card></>}
 </>
}
export default function Lab({page}:{page:'twin'|'pricing'|'customers'|'treasury'|'forecast'}){
 if(page==='twin')return <Twin/>
 if(page==='forecast')return <ForecastView/>
 return <Business page={page}/>
}
function Business({page}:{page:'pricing'|'customers'|'treasury'}){
 const {data:m,error}=useApi<Metrics>('/dashboard')
 const meta={pricing:['التسعير والربحية','افهم الفرق بين تكلفة بنود البيع وقيمتها المسجلة.'],customers:['ولاء العملاء','راقب تكرار الشراء عبر مجموعات مجمّعة دون عرض بيانات تعريفية.'],treasury:['تسوية الخزينة','قارن إجمالي المدفوع المسجل في الفواتير بإيصالات التحصيل.']}[page]
 let summary: [string,string][]=[]
 if(m?.file_mode&&page!=='pricing')return <><Header section="تحليلات الأعمال" title={meta[0]} description={meta[1]}/><Card><Empty>هذه الشاشة تحتاج حقول العملاء أو المدفوعات من PostgreSQL. تقدري تراجعي المبيعات والفواتير من الملف المستورد.</Empty></Card></>
 if(m&&!m.file_mode&&page==='pricing')summary=[['قيمة البنود',money(m.line_sales)],['تكلفة البنود',money(m.line_cost)],['هامش البنود',m.gross_margin===null?'غير متاح':number(m.gross_margin)+'%'],['فروق سعر تتجاوز ٤٠٪',number(m.price_outliers)]]
 if(m?.clean_mode&&page==='pricing')summary=[['قيمة البنود',money(m.line_sales)],['تغطية تكلفة البيع التاريخية',number(m.cost_covered_lines)+' / '+number(m.line_count)+' بند'],['هامش البنود',m.gross_margin===null?'قيد التحقق':number(m.gross_margin)+'%'],['فروق سعر تتجاوز ٤٠٪',number(m.price_outliers)]]
 if(m?.file_mode&&page==='pricing')summary=[['قيمة البنود',money(m.line_sales)],['فروق الأسعار',m.catalog_provided?number(m.price_outliers):'دليل المنتجات غير مرفق']]
 if(m&&page==='customers')summary=[['عملاء ضمن النطاق',number(m.customers)],['عملاء اشتروا أكثر من مرة',number(m.repeat_customers)],['نسبة تكرار الشراء',number(m.customers?100*m.repeat_customers/m.customers:0)+'%']]
 if(m&&page==='treasury')summary=[['إيصالات التحصيل',money(m.collected)],['المرتجعات',money(m.refunds)],['صافي التحصيل',money(m.net_collected)],['المدفوع في الفواتير',money(m.recorded_paid)],['فرق التسوية',money(m.discrepancy)]]
 return <><Header section="تحليلات الأعمال" title={meta[0]} description={meta[1]}/>
 {error?<ErrorBox/>:!m?<Loading/>:<><div className="kpis">{summary.map(([label,value])=><Card key={label} title={label}><strong className="metric">{value}</strong></Card>)}</div>
 {page==='pricing'&&<><div className="two-grid">{!m.file_mode&&(!m.clean_mode||m.cost_covered_lines>0)&&<Card title="تكلفة البنود حسب المنتج"><Bars rows={m.product_costs}/></Card>}<Card title="سعر اليوم مقابل البيع التاريخي" sub="يُستخدم السعر الحالي كإشارة للمراجعة فقط.">
 {m.file_mode&&!m.catalog_provided?<Empty>ارفقي دليل المنتجات عند الاستيراد لإجراء مقارنة الأسعار.</Empty>:m.price_details.length?<ul className="records">{m.price_details.map(p=><li key={p.id}><b>{p.name}</b><span>{money(p.historical)} ← {money(p.catalog)}</span></li>)}</ul>:<Empty>لا توجد فروق تتجاوز حد التنبيه.</Empty>}
 <a href="#twin" className="secondary">اختبار تغيّر السعر</a></Card></div></>}
 {page==='customers'&&<><div className="two-grid"><Card title="شرائح تكرار الشراء" sub="حداثة الشراء مقاسة إلى آخر يوم بيع في البيانات."><Bars rows={m.segments} format={number}/></Card><Card title="الاحتفاظ خلال آخر ٣٠ يومًا"><strong className="metric">{m.retention_eligible?number(100*m.retained/m.retention_eligible)+'%':'بيانات غير كافية'}</strong><p>{number(m.retained)} من {number(m.retention_eligible)} عميلًا اشتروا قبل بداية الفترة وعادوا خلالها.</p></Card></div>
 <Card title="متوسطات الحداثة والتكرار والإنفاق"><div className="table-scroll"><table><thead><tr><th>الشريحة</th><th>أيام منذ آخر شراء</th><th>عدد الفواتير</th><th>الإنفاق</th></tr></thead><tbody>{m.rfm.map(r=><tr key={r.label}><td>{r.label}</td><td>{number(r.recency)}</td><td>{number(r.frequency)}</td><td>{money(r.spend)}</td></tr>)}</tbody></table></div></Card></>}
 {page==='treasury'&&<Card title="قراءة فرق التسوية"><Bars rows={m.discrepancies}/><p>عدد الفواتير ذات الفروق: {number(m.discrepancy_count)}</p><p>فرق التسوية = إجمالي المدفوع المسجل في الفواتير − مجموع إيصالات التحصيل. صافي التحصيل يطرح المرتجعات من الإيصالات. المؤشرات مرتبطة بالفواتير غير المسودة وغير الملغاة.</p></Card>}
 </>}
 </>
}
