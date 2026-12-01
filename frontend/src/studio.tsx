import {useState} from 'react'
import {Activity,ArrowUpLeft,Check,Download,Play,ShieldCheck,Sparkles} from 'lucide-react'
import {api,reportUrl,number,useApi,type Health,type Metrics} from './data'
import {Atmosphere,Card,Dialog,Empty,ErrorBox,Header,Loading} from './ui'
import {CatalogGroups} from './catalog-groups'

type NameVariant={score?:number;match_type?:'normalized_equal'|'spelling_candidate';kind:'catalog'|'linked';original:string;reference:string;reference_id:number;normalized:string;ai:{status:string;reason?:string;assessment?:string;model?:string}}
type Job={name_variant_count?:number;name_variants?:NameVariant[];issue_counts?:Record<string,number>;candidate_count?:number;checkpoints?:{scanned:number;issues:number;at:string}[];catalog_duplicates?:number;id:string;status:string;stage:string;scanned:number;total:number;issues:number;manual:number;missing:number;candidates:number;ai_validated:number;ai_calls:number;ollama?:boolean;error?:string;dry_run:boolean;started:string;issue_samples:{id:number;file_line?:number;flags:string[]}[]}
type Candidate={id:number;name:string;normalized:string;score:number}
type Review={id:number;invoice_id:number;original:string;normalized:string;state:string;chosen?:number;note?:string;proposal_key:string;candidates:Candidate[];ai:{status:string;reason?:string;assessment?:string;model?:string;candidate_id?:number}}
type Audit={entry:number;chosen:number|null;decision:string;note:string;actor:string;at:string;run_id:string;source_key:string}
const names:Record<string,string>={catalog_approve:'توحيد تقارير معتمد',catalog_reject:'اقتراح توحيد مرفوض',catalog_revoke:'إلغاء توحيد التقارير',snapshot:'قراءة المصدر',profiling:'فحص البيانات',matching:'توليد المرشحين',local_assessment:'تقييم محلي',checkpoint:'حفظ نقطة الاستئناف',completed:'مكتملة',failed:'تعذّرت',running:'قيد المعالجة',pending:'بانتظار القرار',approved:'معتمدة',rejected:'مرفوضة',manual:'بند يدوي',possible_duplicate:'بند مكرر محتمل',missing_link:'رابط مفقود',invalid_product:'مرجع منتج غير صالح',missing_name:'اسم مفقود',format:'تنسيق غير موحّد',invalid_invoice:'مرجع فاتورة غير صالح',numeric:'قيمة عددية غير صالحة',price_outlier:'فرق سعر كبير',unavailable:'Ollama غير متاح',budget:'تجاوز حد استدعاءات هذه الدفعة',invalid:'الاستجابة غير صالحة',plausible:'مطابقة محتملة',uncertain:'غير مؤكدة',different:'منتج مختلف',interrupted:'توقف التطبيق أثناء التشغيل',source_changed:'تغيّر المصدر. ابدأ جولة جديدة.',processing_error:'تعذّرت قراءة البيانات أو معالجتها.'}
const label=(key:string)=>names[key]??key

export default function Studio({page,health,toast}:{page:'quality'|'matching'|'audit'|'system';health:Health;toast:(s:string)=>void}){
 if(page==='matching')return <><Matching toast={toast}/><CatalogGroups/></>
 if(page==='audit')return <AuditView/>
 if(page==='system')return <><Header section="النظام" title="حالة النظام" description="حالة مصدر البيانات ومخزن النتائج ومحرك النموذج المحلي."/>
 <div className="three-grid">{[['المصدر',health.source],['مخزن المعالجة',health.target],['Ollama والنموذج',health.ollama]].map(([title,ok])=><Card key={String(title)} title={String(title)}><span className={'badge '+(ok?'good':'warn')}>{ok?'متصل وجاهز':'غير متاح'}</span></Card>)}</div>
 <Card title="وضع التشغيل"><p>{health.mode==='demo'?'عرض اصطناعي مع مخزن SQLite محلي.':health.mode==='file'?'مساحة ملفات محلية مع نتائج مستقلة لكل ملف.':'PostgreSQL محلي ومخزن نتائج مستقل.'} عند غياب Ollama تُعرض نتائج المطابقة الحتمية وحالة النموذج بوضوح.</p><a href="#quality" className="text-btn">عرض جولات المعالجة</a></Card></>
 return <Quality health={health} toast={toast}/>
}
function Quality({health,toast}:{health:Health;toast:(s:string)=>void}){
 const [refresh,retry]=useState(0),[dry,dryRun]=useState(false),[busy,working]=useState(false),[problem,setProblem]=useState(false)
 const runs=useApi<Job[]>('/jobs',refresh,1100)
 const {data:m}=useApi<Metrics>('/dashboard',refresh,3500)
 const job=runs.data?.[0]
 async function launch(resume?:string){
  working(true);setProblem(false)
  try{await api(resume?'/jobs/'+resume+'/resume':'/jobs',resume?{}:{dry_run:dry});retry(n=>n+1);toast('أُرسلت مهمة المعالجة')}
  catch{setProblem(true)}finally{working(false)}
 }
 return <>
 <section className="studio-hero intelligence-hero"><Atmosphere variant="constellation"/><Header section="مختبر البيانات" title="مركز جودة البيانات" description="راجعي بنود الفواتير وروابط المنتجات. الفحص للقراءة فقط، وأي اقتراح مطابقة يحتاج قرارك."/>
 <div className="inline"><button className="primary" disabled={busy||job?.status==='running'||!health.source||!health.target} onClick={()=>void launch()}><Play size={17}/> افحص بياناتي</button>
 <label className="check"><input type="checkbox" checked={dry} onChange={e=>dryRun(e.target.checked)}/> تقرير فقط، بدون اقتراحات للمراجعة</label><span className={'badge '+(health.ollama?'good':'warn')}>{health.ollama?'Ollama جاهز':'Ollama غير متاح'}</span></div></section>
 <nav className="intelligence-journey" aria-label="مراحل جودة البيانات">
 <a href="#quality" aria-current="page"><Activity size={20}/><span>فحص البنود<small>{job?number(job.scanned)+' بند مفحوص':'لم تبدأ جولة'}</small></span></a>
 <a href="#matching"><Sparkles size={20}/><span>المطابقات<small>{m?number(m.pending)+' بانتظار القرار':'عرض طابور المراجعة'}</small></span></a>
 <a href="#evaluation"><Check size={20}/><span>مختبر التقييم<small>عينة اصطناعية</small></span></a>
 <a href="#audit"><ShieldCheck size={20}/><span>سجل التدقيق<small>قرارات المراجعة</small></span></a>
 </nav>
 {problem&&<ErrorBox>تعذّر تشغيل الجولة. تحقق من الاتصال وحالة الجولة الحالية.</ErrorBox>}
 {m&&<div className="three-grid"><Card title="الروابط غير المحسومة"><strong className="metric">{number(m.unresolved)}</strong></Card><Card title="تم ربطها بعد المراجعة"><strong className="metric">{number(m.mapped)}</strong></Card><Card title="بانتظار المراجعة"><strong className="metric">{number(m.pending)}</strong></Card></div>}
 {runs.error?<ErrorBox retry={()=>retry(refresh+1)}/>:!runs.data?<Loading/>:!job?<Card title="سجل التشغيل"><Empty>لم تُشغّل أي جولة بعد.</Empty></Card>:<>
 <Card title="الجولة الأخيرة" sub={job.id}>
 <div className="inline"><Activity size={18}/><b>{label(job.stage)}</b><span className="badge">{label(job.status)}</span>{job.dry_run&&<span className="badge">تقرير فقط</span>}</div>
 <progress aria-label="تقدم الصفوف المعالجة" value={job.scanned} max={Math.max(1,job.total)}/>
 {job.status==='completed'&&<div className="quality-summary"><strong>تم فحص {number(job.scanned)} بند. {number(job.issues)} بند عليها ملاحظات.</strong>
 <p>{job.candidates===0&&!job.name_variant_count?'الفحص لم يجد مرشحين للربط أو صيغ أسماء للمراجعة.':job.ai_calls===0?'اكتشف الفحص حالات للمراجعة. لم يُرسل أي منها إلى Ollama في هذه الجولة.':'أُرسلت '+number(job.ai_calls)+' حالة إلى Ollama، وكانت '+number(job.ai_validated)+' تقييمات صالحة.'}</p>
 {job.issue_counts&&Object.keys(job.issue_counts).length>0&&<div className="inline">{Object.entries(job.issue_counts).sort((a,b)=>b[1]-a[1]).map(([flag,count])=><span className="badge" key={flag}>{label(flag)} · {number(count)}</span>)}</div>}
 <div className="inline">{(job.issue_counts?.price_outlier??0)>0&&<a className="secondary" href="#pricing">عرض فروق الأسعار <ArrowUpLeft size={16}/></a>}
 {job.candidates>0&&!job.dry_run&&<a className="secondary" href="#matching">مراجعة الاقتراحات <ArrowUpLeft size={16}/></a>}
 <a className="secondary" href={reportUrl(job.id)} download><Download size={16}/> تنزيل تقرير الفحص CSV</a>
 {job.name_variants&&<a className="secondary" href={reportUrl(job.id,'normalized')} download><Download size={16}/> تنزيل الأسماء بعد التطبيع</a>}</div></div>}
 <details className="quality-details"><summary>إحصاءات الجولة</summary><div className="stat-strip">{[['الصفوف المفحوصة',job.scanned],['إجمالي الصفوف',job.total],['بنود بها مشاكل',job.issues],['قيم أو روابط مفقودة',job.missing],['بنود يدوية',job.manual],['اقتراحات',job.candidates],['المنتجات المرشحة',job.candidate_count??0],['تقييمات Ollama صالحة',job.ai_validated],['بنود أُرسلت للتقييم',job.ai_calls],['أسماء متكررة في الدليل',job.catalog_duplicates??0]].map(([text,value])=><div key={text}><span>{text}</span><b>{number(Number(value))}</b></div>)}</div></details>
 {job.error&&<ErrorBox>{label(job.error)} {job.error!=='source_changed'&&<button disabled={busy} onClick={()=>void launch(job.id)}>استئناف</button>}</ErrorBox>}
 </Card>
 {Boolean(job.name_variant_count)&&<Card title="صيغ أسماء المنتجات المتشابهة" sub={'اكتُشفت '+number(job.name_variant_count??0)+' حالة تلقائيًا. النتيجة دليل للمراجعة، والأسعار وروابط الفواتير تظل كما هي.'}>
 <ul className="records">{job.name_variants?.map((v,i)=><li key={i}><div><b>{v.original} ← {v.reference}</b><p>صيغة المقارنة: {v.normalized}</p>{v.match_type==='spelling_candidate'&&<span className="badge warn">مرشح للمراجعة · تشابه {number(v.score??0)}٪</span>}<small>{v.kind==='catalog'?'منتجان في الدليل':'اسم في الفاتورة واسم المنتج المرتبط'}</small>
 {v.ai.status==='validated'?<p>{v.ai.model} · {label(v.ai.assessment??'')} · {v.ai.reason}</p>:<small>{label(v.ai.status)}</small>}</div></li>)}</ul></Card>}
 <details className="card quality-details"><summary>معلومات التشغيل ونقاط الاستئناف</summary>{Boolean(job.checkpoints?.length)&&<Card title="نقاط الحفظ الفعلية" sub="آخر ١٢ دفعة حتى لو انتهى التشغيل قبل دورة التحديث التالية."><ul className="records">{job.checkpoints?.map(c=><li key={c.scanned}><b>{number(c.scanned)} صفًا</b><span>{number(c.issues)} مشكلة · {new Date(c.at).toLocaleTimeString('ar-EG')}</span></li>)}</ul></Card>}
 <div className="two-grid"><Card title="عينة من نتائج الفحص">{job.issue_samples.length?<ul className="records">{job.issue_samples.map(i=><li key={i.id}><b>{i.file_line?'سطر الملف '+number(i.file_line):'بند '+number(i.id)}</b><span>{i.flags.map(label).join(' · ')}</span></li>)}</ul>:<Empty/>}</Card>
 <Card title="الجولات السابقة"><ul className="records">{runs.data.map(r=><li key={r.id}><b dir="ltr">{r.id}</b><span>{label(r.status)} · {number(r.issues)} مشكلة · {number(r.candidates)} اقتراح</span></li>)}</ul></Card></div></details>
 </>}
 </>
}
function Matching({toast}:{toast:(s:string)=>void}){
 const [refresh,retry]=useState(0),[page,setPage]=useState(1),[review,select]=useState<Review>(),[candidate,choose]=useState<number>(),[note,setNote]=useState(''),[busy,working]=useState(false),[failure,fail]=useState(false)
 const {data,error}=useApi<{rows:Review[];total:number}>('/reviews?page='+page,refresh)
 async function decision(action:'approve'|'reject'){
  if(!review)return
  working(true);fail(false)
  try{
   await api('/reviews/'+review.id,{action,candidate_id:action==='approve'?candidate:null,note,proposal_key:review.proposal_key})
   select(undefined);retry(n=>n+1);toast(action==='approve'?'تم اعتماد الرابط وتسجيل القرار':'تم رفض الاقتراح وتسجيل القرار')
  }catch{fail(true)}finally{working(false)}
 }
 return <><section className="studio-hero intelligence-hero"><Atmosphere variant="constellation"/><Header section="مختبر البيانات" title="مراجعة المطابقات" description="قارن الاسم الأصلي بالمنتجات المرشحة، ثم قرّر ما يُعتمد في التحليلات."/></section>
 {error?<ErrorBox retry={()=>retry(refresh+1)}/>:!data?<Loading/>:!data.rows.length?<Card><Empty>لا توجد مطابقات تحتاج قرارك حاليًا. <a href="#quality">ارجعي إلى تقرير الفحص</a>.</Empty></Card>:<>
 <div className="two-grid">{data.rows.map(r=><Card key={r.id} title={r.original||'اسم مفقود'} sub={'بند '+number(r.id)+' · فاتورة '+number(r.invoice_id)}>
 <div className="inline"><span className={'badge '+(r.state==='approved'?'good':'')}>{label(r.state)}</span><span className="badge">{number(r.candidates.length)} مرشح</span></div>
 <p>المرشح الأعلى تشابهًا: <b>{r.candidates[0]?.name}</b></p>
 {r.note&&<p>سبب القرار: {r.note}</p>}
 <button className="secondary" onClick={()=>{select(r);choose(undefined);setNote('');fail(false)}}><Sparkles size={16}/> عرض الأدلة</button>
 </Card>)}</div>
 <div className="pagination"><button disabled={page===1} onClick={()=>setPage(page-1)}>السابق</button><span>صفحة {number(page)}</span><button disabled={data.total<=page*15} onClick={()=>setPage(page+1)}>التالي</button></div>
 </>}
 {review&&<Dialog close={()=>{if(!busy)select(undefined)}} title={review.original}>
 <p>النص الموحّد: <b>{review.normalized}</b></p>
 <fieldset className="candidates"><legend>تشابه حتمي بين النصوص من ٠ إلى ١٠٠</legend>{review.candidates.map(c=><label key={c.id}><input type="radio" name="candidate" checked={candidate===c.id||review.chosen===c.id} disabled={review.state!=='pending'} onChange={()=>choose(c.id)}/><span><b>{c.name}</b><small>{c.normalized}</small></span><strong>{number(c.score)}%</strong><meter min={0} max={100} value={c.score} aria-label={'تشابه '+c.name}/></label>)}</fieldset>
 <Card title="تقييم النموذج المحلي"><p>{review.ai.status==='validated'?label(review.ai.assessment??'')+' · '+review.ai.model+(review.ai.candidate_id?' · '+(review.candidates.find(c=>c.id===review.ai.candidate_id)?.name??''):''):label(review.ai.status)}</p>{review.ai.reason&&<p>{review.ai.reason}</p>}</Card>
 {review.state==='pending'?<><label className="note">سبب القرار<textarea value={note} onChange={e=>setNote(e.target.value)} maxLength={240} rows={2}/></label>
 <div className="inline"><button className="primary" disabled={busy||candidate===undefined||note.trim().length<3} onClick={()=>void decision('approve')}><Check size={17}/> اعتماد الربط</button><button className="danger" disabled={busy||note.trim().length<3} onClick={()=>void decision('reject')}>رفض الاقتراح</button></div></>:<p>{label(review.state)} · {review.note}</p>}
 {failure&&<ErrorBox>تغيّر الاقتراح أو تعذّر حفظ القرار. أغلق النافذة وأعد المحاولة.</ErrorBox>}
 </Dialog>}
 </>
}
function AuditView(){
 const [refresh,retry]=useState(0)
 const {data,error}=useApi<Audit[]>('/audit',refresh)
 return <><Header section="الحوكمة" title="سجل التدقيق" description="أحدث قرارات المراجعة مع توثيق الجولة ومعرّف البند وبصمة المصدر."/>
 <Card title="قرارات المراجعة">{error?<ErrorBox retry={()=>retry(refresh+1)}/>:!data?<Loading/>:!data.length?<Empty/>:<ul className="records">{data.map((a,i)=><li key={a.at+i}><ShieldCheck size={19}/><div><b>{label(a.decision)} · {a.run_id==='catalog'?'صنف':'بند'} {number(a.entry)} {a.chosen!==null&&'← منتج '+number(a.chosen)}</b><p>{a.note}</p><small>{new Date(a.at).toLocaleString('ar-EG')} · المشغّل المحلي · {a.run_id}</small><code title={a.source_key}>{a.source_key.slice(0,16)}</code></div></li>)}</ul>}</Card></>
}
