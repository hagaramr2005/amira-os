import {useState} from 'react'
import {Dialog} from './ui'
import {ArrowUpLeft,Bot,CircleCheck,Info,Send,TriangleAlert} from 'lucide-react'
import {api,money,number,SOURCE_LABELS,useApi,type Answer,type Brief,type Metrics,type QualityKey} from './data'
import {Card,Empty,ErrorBox,Loading} from './ui'

type Line={id:number;invoice:string;day:string;name:string;canonical:string|null;quantity:number;line_total:number;status:string}
type Lines={label:string;period:{start:string|null;end:string|null};source:{id:string;label:string};count:number;total:number;page:number;page_size:number;rows:Line[]}
type Day={day:string;source:{id:string;label:string};count:number;gross:number;refunds:number;net:number;rows:{id:number;created:string;method:string;total:number;refunded:boolean;lines:{name:string;quantity:number;price:number}[]}[]}
export const periodText=(start:string,end:string)=>start&&end?`من ${start} إلى ${end}`:start?`من ${start}`:end?`حتى ${end}`:'كل الفواتير المتاحة'
const explain:Record<string,string>={
 category_missing:'المنتج مربوط بالفاتورة لكن مالوش فئة في الكتالوج. القيمة داخلة في إجمالي المبيعات وفي ترتيب المنتجات، وخارج ترتيب الفئات لحد ما الفئة تتحدد.',
 category_provisional:'جزء من «منتجات بدون فئة» ليه اقتراح فئة مبدئي من الاسم. الاقتراح لسه ما اتعتمدش فمش بيتحسب في الفئات.',
 manual:'بند اتسجل يدوي وقت البيع من غير منتج. قيمته داخلة في إجمالي المبيعات وخارج ترتيب المنتجات والفئات.',
 unlinked:'بند مالوش رابط منتج في الفاتورة الأصلية (مش يدوي). داخل في الإجمالي وخارج الترتيب لحد ما الرابط يتعتمد.',
 unlinked_pending:'بند بدون رابط وله اقتراح ربط لسه قيد المراجعة. الاقتراح مش بيأثر على التقارير قبل اعتماده.',
 unlinked_other:'بند بدون رابط ومفيش له اقتراح ربط لحد دلوقتي.',
 excluded:'بنود يدوية أو بدون رابط منتج. محسوبة في الإجمالي، لكن مش داخلة في ترتيب أعلى المنتجات.',
 all:'كل بنود الفواتير غير الملغاة وغير المسودة في الفترة. مجموعها هو «إجمالي البنود» في التسوية.'}
const tones={urgent:TriangleAlert,watch:Info,info:CircleCheck}
const toneName={urgent:'يحتاج تدخل',watch:'للمتابعة',info:'للعلم'}

/** The numbers behind a figure: same date filters, with the source named. */
export function DrillDialog({kind,value,start,end,close}:{kind:string;value:string;start:string;end:string;close:()=>void}){
 const [page,setPage]=useState(1)
 const query=new URLSearchParams({kind,value,page:String(page),...start&&{start},...end&&{end}})
 const {data,error}=useApi<Lines>('/report/lines?'+query)
 const pages=data?Math.max(1,Math.ceil(data.count/data.page_size)):1
 return <Dialog wide close={close} title={data?.label??'البنود وراء الرقم'}>
 {error?<ErrorBox>تعذّر تحميل البنود. جرّبي تاني.</ErrorBox>:!data?<Loading/>:<>
 <div className="drill-meta"><span className={'badge src-'+data.source.id}>المصدر: {data.source.label}</span><span className="badge">الفترة: {periodText(data.period.start??'',data.period.end??'')}</span>
 <b>{number(data.count)} بند · {money(data.total)}</b></div>
 {explain[kind]&&<p className="drill-note">{explain[kind]}</p>}
 {!data.rows.length?<Empty>مفيش بنود في الفترة دي بالفلاتر المختارة.</Empty>:<div className="table-scroll"><table><thead><tr><th>البند</th><th>الفاتورة</th><th>التاريخ</th><th>الكمية</th><th>القيمة</th><th>حالة التصنيف</th></tr></thead>
 <tbody>{data.rows.map(row=><tr key={row.id}><td className="wrap">{row.name||'اسم مفقود'}{row.canonical&&row.canonical!==row.name&&<small className="original-name">الصنف المرجعي: {row.canonical}</small>}</td><td dir="ltr">{row.invoice}</td><td dir="ltr">{row.day}</td><td>{number(row.quantity)}</td><td>{money(row.line_total)}</td><td className="wrap"><span className={'badge '+(row.status==='مصنّف ومربوط'?'good':'warn')}>{row.status}</span></td></tr>)}</tbody></table></div>}
 <div className="pagination"><button disabled={page===1} onClick={()=>setPage(page-1)}>السابق</button><span>صفحة {number(page)} من {number(pages)}</span><button disabled={page>=pages} onClick={()=>setPage(page+1)}>التالي</button></div></>}
 </Dialog>
}

export function PosDayDialog({close}:{close:()=>void}){
 const {data,error}=useApi<Day>('/pos/receipts')
 return <Dialog wide close={close} title="إيصالات النهارده">
 {error?<ErrorBox>تعذّر تحميل الإيصالات.</ErrorBox>:!data?<Loading/>:<>
 <div className="drill-meta"><span className="badge src-pos">المصدر: {data.source.label}</span><span className="badge">اليوم: {data.day}</span><b>{number(data.count)} إيصال · صافي {money(data.net/100)}</b></div>
 {!data.rows.length?<Empty>لسه مفيش إيصالات النهارده.</Empty>:<ul className="records">{data.rows.map(r=><li key={r.id}><div><b>إيصال {number(r.id)} · {money(r.total/100)}</b><p>{r.lines.map(l=>`${l.name} × ${number(l.quantity)}`).join('، ')}</p></div><span className={'badge '+(r.refunded?'warn':'')}>{r.refunded?'مرتجع':r.method==='cash'?'نقدي':'بطاقة خارجية'}</span></li>)}</ul>}</>}
 </Dialog>
}

export function StoreBrief({start,end}:{start:string;end:string}){
 const range=new URLSearchParams({...start&&{start},...end&&{end}}).toString()
 const [refresh,retry]=useState(0)
 const {data,error}=useApi<Brief>('/brief'+(range?'?'+range:''),refresh,30000)
 return <section className="brief" aria-labelledby="brief-title">
 <header><div><div className="eyebrow">{new Date().getHours()<12?'صباح الخير':'مساء الخير'}</div><h2 id="brief-title">إيه اللي حصل النهارده؟ وإيه أهم حاجة أعملها؟</h2></div></header>
 {error?<ErrorBox retry={()=>retry(n=>n+1)}>تعذّر تحميل ملخص المتجر.</ErrorBox>:!data?<Loading/>:<div className="brief-grid">
 <Card title="اللي حصل" className="brief-happened">{!data.happened.length?<Empty>مفيش مصدر مبيعات مفعّل. افتحي نقطة البيع أو حمّلي بيانات الفواتير.</Empty>:
  <ul>{data.happened.map(item=><li key={item.text}><a href={item.href}>{item.text}<ArrowUpLeft size={14}/></a><small>{SOURCE_LABELS[item.source]}</small></li>)}</ul>}</Card>
 <div className="brief-actions" aria-label="أهم الإجراءات">{!data.actions.length?<Card className="action calm"><CircleCheck size={22}/><div><h3>مفيش حاجة مستعجلة</h3><p>الأرصدة والطلبات والبنود تحت السيطرة حسب البيانات الحالية.</p></div></Card>:
  data.actions.map((action,index)=>{const Icon=tones[action.tone];return <article key={action.id} className={'card action '+action.tone}>
  <header><span className="rank">{number(index+1)}</span><Icon size={18}/><span className="tone">{toneName[action.tone]}</span></header>
  <h3>{action.title}</h3><p>{action.detail}</p>
  {action.rows.length>0&&<ul className="mini">{action.rows.map(row=><li key={row.label}><span>{row.label}</span><b>{row.value}</b></li>)}</ul>}
  <footer><a className="primary" href={action.href}>{action.cta} <ArrowUpLeft size={16}/></a><small>{SOURCE_LABELS[action.source]}</small></footer>
  </article>})}
  {data.more_actions>0&&<p className="more">وفيه {number(data.more_actions)} إجراءات تانية أقل أولوية.</p>}</div>
 </div>}
 </section>
}

export function Assistant({start,end}:{start:string;end:string}){
 const [questions]=useState(()=>[{id:'restock',label:'إيه اللي محتاج توريد؟'},{id:'top_products',label:'إيه أكتر منتجات باعت في الفترة؟'},{id:'review_items',label:'ليه فيه أصناف قيد المراجعة؟'},{id:'today',label:'إيه اللي حصل النهارده؟'}])
 const [text,setText]=useState(''),[busy,setBusy]=useState(false),[answer,setAnswer]=useState<Answer>(),[failed,fail]=useState(false)
 async function ask(intent?:string,question=''){
  if(busy)return
  setBusy(true);fail(false)
  try{setAnswer(await api<Answer>('/assistant',{...intent?{intent}:{question},...start&&{start},...end&&{end}}))}
  catch{fail(true)}
  finally{setBusy(false)}
 }
 return <Card title="مساعد المتجر" sub="بيجاوب من أرقام النظام نفسها. مفيش حاجة بتتغير من غير ما تأكدي." className="assistant">
 <div className="chips" role="group" aria-label="أسئلة جاهزة">{questions.map(q=><button key={q.id} type="button" disabled={busy} onClick={()=>{setText(q.label);void ask(q.id)}}><Bot size={15}/>{q.label}</button>)}</div>
 <form className="ask" onSubmit={e=>{e.preventDefault();if(text.trim())void ask(undefined,text.trim())}}>
 <label>اسألي عن التوريد أو المبيعات أو المراجعة<input value={text} maxLength={300} onChange={e=>setText(e.target.value)} placeholder="مثال: إيه اللي محتاج توريد؟"/></label>
 <button className="primary" disabled={busy||!text.trim()}><Send size={16}/> اسألي</button></form>
 <div aria-live="polite">{busy&&<p className="muted">بجمع الأرقام…</p>}{failed&&<ErrorBox>تعذّر الوصول للمساعد. باقي النظام شغال عادي.</ErrorBox>}
 {answer&&!busy&&<div className={'answer '+answer.mode}>
  <p className="answer-text">{answer.answer}</p>
  {answer.mode==='unsupported'&&<div className="chips">{answer.suggestions?.map(s=><button key={s.id} type="button" onClick={()=>{setText(s.label);void ask(s.id)}}>{s.label}</button>)}</div>}
  {answer.mode!=='unsupported'&&<>
  <p className="answer-meta"><span className="badge">{answer.mode==='ollama'?'صياغة Ollama المحلي ('+answer.model+')':'ملخص مبني على بيانات النظام · Ollama مقفول أو غير متاح'}</span>{answer.period&&<span className="badge">الفترة: {answer.period}</span>}{answer.sources.map(s=><span key={s.id} className={'badge src-'+s.id}>المصدر: {s.label}</span>)}</p>
  {answer.figures.length>0&&<dl className="figures">{answer.figures.map(f=><div key={f.label}><dt>{f.label}</dt><dd>{f.value}</dd></div>)}</dl>}
  {answer.rows.length>0&&<ul className="evidence">{answer.rows.map((r,i)=><li key={i}>{r.text}</li>)}</ul>}
  {answer.limits.length>0&&<ul className="limits">{answer.limits.map(l=><li key={l}>{l}</li>)}</ul>}
  <div className="inline">{[...answer.links,...answer.actions].map(l=><a key={l.href+l.label} className="secondary" href={l.href}>{l.label} <ArrowUpLeft size={15}/></a>)}</div></>}
 </div>}</div></Card>
}

const qualityRows:{key:QualityKey|'excluded';label:string;nested?:boolean}[]=[
 {key:'category_missing',label:'منتج بدون فئة'},{key:'category_provisional',label:'منها: فئة مقترحة (مبدئية)',nested:true},
 {key:'manual',label:'بند يدوي'},{key:'unlinked',label:'بند بدون رابط منتج'},{key:'unlinked_pending',label:'منها: قيد المراجعة',nested:true},{key:'unlinked_other',label:'منها: بدون اقتراح',nested:true}]

/** Where the report totals come from, what is left out of the rankings and how many lines are affected. */
export function QualityPanel({m,open}:{m:Metrics;open:(kind:string,value?:string)=>void}){
 const r=m.reconciliation,ex=m.ranking_excluded
 return <Card title="إيه اللي مأثر على أرقام التقرير؟" sub={'المصدر: '+(SOURCE_LABELS[m.source]??m.source)+'. كل رقم تحت بيفتح البنود اللي وراه.'} className="quality-panel">
 <div className="table-scroll"><table className="quality-table"><thead><tr><th>الحالة</th><th>عدد البنود</th><th>القيمة</th><th>التفاصيل</th></tr></thead><tbody>
 {qualityRows.map(row=>{const q=m.quality[row.key as QualityKey];return <tr key={row.key} className={row.nested?'nested':undefined}>
  <td>{row.label}</td><td>{number(q.count)}</td><td>{money(q.value)}</td>
  <td>{q.count?<button type="button" className="text-btn" onClick={()=>open(row.key)}>افتحي البنود</button>:'—'}</td></tr>})}
 </tbody></table></div>
 <dl className="reconcile">
  <div><dt>إجمالي الفواتير</dt><dd>{money(r.invoice_total)}</dd></div>
  <div><dt>إجمالي البنود ({number(r.line_count)} بند)</dt><dd><button type="button" className="text-btn" onClick={()=>open('all')}>{money(r.line_total)}</button></dd></div>
  <div className={!m.clean_mode&&r.difference?'warn-text':''}><dt>الفرق (الفواتير − البنود)</dt><dd>{r.difference<0?'− ':''}{money(Math.abs(r.difference))}</dd></div>
  {m.clean_mode&&<><div><dt>الخصم المسجّل</dt><dd>{money(r.discount??0)}</dd></div><div><dt>الشحن المسجّل</dt><dd>{money(r.shipping??0)}</dd></div><div className={r.unresolved?'warn-text':''}><dt>فرق الفواتير بعد التسوية</dt><dd>{money(r.unresolved??0)}</dd></div></>}
  <div><dt>خارج ترتيب المنتجات</dt><dd><button type="button" className="text-btn" onClick={()=>open('excluded')} disabled={!ex.products.count}>{money(ex.products.value)} · {number(ex.products.count)} بند</button></dd></div>
  <div><dt>خارج ترتيب الفئات</dt><dd>{money(ex.categories.value)} · {number(ex.categories.count)} بند</dd></div>
 </dl>
 <p className="drill-note">{m.clean_mode?'تسوية الفواتير = إجمالي الفواتير − (إجمالي البنود − الخصم + الشحن). المرتجعات ضمن صافي التحصيل.':'فرق الفواتير يقارن الإجمالي المسجّل بمجموع البنود.'} القيم المستبعدة من الترتيب بتفضل داخل الإجمالي.</p>
 </Card>
}
