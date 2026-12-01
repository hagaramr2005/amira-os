import {useState} from 'react'
import {money,useApi} from './data'
import {Atmosphere,Card,Trend,Empty,ErrorBox,Header,Loading} from './ui'
import {Assistant,StoreBrief} from './brief'

type Command={operations:{trend:{label:string;value:number}[];source:string|null;products:number;sales:number;refunds:number;shift_open:boolean;expected_cash:number|null;unavailable:number};open_orders:number;replenishment_count:number;attention:{id:string;name:string;suggested:number;lead_shortfall:number}[]}
type Evaluation={sample_size:number;top1:{precision:number|null;recall:number|null;tp:number;fp:number;fn:number};top3_recall:number;categories:Record<string,number>;examples:{label:string;expected:number|null;predicted:number|null;candidate_ids:number[];flags:string[];category:string}[]}
const number=(value:number)=>value.toLocaleString('ar-EG')
const percent=(value:number|null)=>value===null?'—':value.toLocaleString('ar-EG',{style:'percent',maximumFractionDigits:1})
const labels:Record<string,string>={correct:'متوافق مع المرجع',unexpected_suggestion:'اقتراح في حالة تحتاج الامتناع',target_not_retrieved:'الصنف الصحيح خارج المرشحين',wrong_top_rank:'الصنف الصحيح لم يتصدر'}
export function CommandCenter({review=true,brief=false}:{review?:boolean;brief?:boolean}){
 const [refresh,reload]=useState(0)
 const {data,error}=useApi<Command>('/pos/command',refresh)
 const {data:metrics}=useApi<{pending:number}>(review?'/dashboard':'',refresh)
 return <>
 <div className="living-hero"><Atmosphere variant="constellation"/><Header section="عمليات المتجر" title="مركز قيادة العمليات" description="المبيعات اليوم، المخزون اللي يحتاج متابعة، والتوريدات المفتوحة."/><a className="secondary" href="#pos">افتحي نقطة البيع</a></div>
 {brief&&<><StoreBrief start="" end=""/><Assistant start="" end=""/></>}
 {error?<ErrorBox retry={()=>reload(n=>n+1)}/>:!data?<Loading/>:<>
 <div className="command-grid">
 <Card title="صافي مبيعات اليوم" className="command-sales"><h2>{money((data.operations.sales-data.operations.refunds)/100)}</h2><p>{data.operations.shift_open?'الوردية مفتوحة':'الوردية مقفولة'}{data.operations.expected_cash!==null&&' · النقد المتوقع '+money(data.operations.expected_cash/100)}</p><a href="#pos">افتحي نقطة البيع</a></Card>
 <Card title="المخزون والجرد" className="command-stock"><h2>{number(data.operations.unavailable)} صنف بدون وحدة قابلة للبيع</h2><p>{number(data.operations.products)} صنف في الكتالوج التشغيلي</p><a href="#inventory">راجعي الجرد</a></Card>
 <Card title="التوريد"><h2>{number(data.open_orders)} طلب مفتوح</h2><p>{number(data.replenishment_count)} صنف له كمية مقترحة بالافتراضات الافتراضية</p><a href="#cycle">راجعي الطلبات والتوصيات</a></Card>
 <Card title="الأولوية حسب فجوة المخزون" className="command-alerts">{!data.attention.length?<Empty>{data.operations.source?'مفيش تنبيهات حسب الحركة المسجلة والافتراضات الافتراضية.':'جهّزي الكتالوج التشغيلي أولًا.'}</Empty>:<ul className="records">{data.attention.map(item=><li key={item.id}><b>{item.name}</b><span>فجوة {number(item.lead_shortfall)} · مقترح {number(item.suggested)}</span></li>)}</ul>}<a href="#cycle">راجعي تفاصيل الحساب</a></Card>
 <Card title="صافي المبيعات · آخر ٧ أيام" className="command-trend"><Trend rows={data.operations.trend} title="صافي مبيعات نقطة البيع"/></Card>
 {review&&<Card title="قرارات المطابقة"><h2>{metrics?number(metrics.pending)+' بانتظار المراجعة':'جارٍ تحميل طابور المراجعة'}</h2><a href="#matching">افتحي مراجعة المطابقات</a></Card>}
 </div>
 </>}
 </>
}
export function EvaluationLab(){
 const [refresh,reload]=useState(0)
 const {data,error}=useApi<Evaluation>('/evaluation',refresh)
 const [category,setCategory]=useState('all')
 return <>
 <Header section="مختبر البيانات" title="مختبر تقييم المطابقة" description="حالات عربية اصطناعية بتصنيفات مرجعية، تُختبر باستخدام نفس قواعد الترشيح في المعالجة."/>
 {error?<ErrorBox retry={()=>reload(n=>n+1)}/>:!data?<Loading/>:<>
 <div className="two-grid">
 <Card title="أول مرشح"><p>الدقة {percent(data.top1.precision)} · الاسترجاع {percent(data.top1.recall)}</p><p>{number(data.sample_size)} مثال · {number(data.top1.tp)} صحيح · {number(data.top1.fp)} اقتراح خاطئ · {number(data.top1.fn)} هدف فائت</p></Card>
 <Card title="استرجاع أول ثلاثة مرشحين"><h2>{percent(data.top3_recall)}</h2><p>قياس للترشيح الحتمي على العينة الاصطناعية. تقييم Ollama اختياري من التيرمنال.</p></Card>
 </div>
 <Card title="فئات النتائج"><ul className="records">{Object.entries(data.categories).map(([key,value])=><li key={key}><b>{labels[key]}</b><span>{number(value)}</span></li>)}</ul></Card>
 <Card title="نتائج الحالات"><label>فئة النتيجة <select value={category} onChange={e=>setCategory(e.target.value)}><option value="all">كل الحالات</option>{Object.keys(data.categories).map(key=><option key={key} value={key}>{labels[key]}</option>)}</select></label><div className="supply-table"><table><thead><tr><th>الاسم</th><th>الهدف</th><th>المرشح الأول</th><th>النتيجة</th></tr></thead><tbody>{data.examples.filter(item=>category==='all'||item.category===category).map((item,i)=><tr key={i}><td>{item.label||'اسم فارغ'}</td><td>{item.expected??'امتناع'}</td><td>{item.predicted??'امتناع'}</td><td>{labels[item.category]}</td></tr>)}</tbody></table></div></Card>
 </>}
 </>
}
