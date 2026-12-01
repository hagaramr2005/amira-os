import {useEffect,useState} from 'react'
import {api, ApiError, hashRoute, money, number, useApi, useSticky, type Point} from './data'
import {Bars, Card, Empty, ErrorBox, Header, Loading} from './ui'

type Summary={source:string|null;products:number;unavailable:number;sales:number;refunds:number;receipt_count:number;shift_open:boolean;expected_cash:number|null;trend:Point[]}
type Item={id:string;sku:string;name:string;stock:number}
type Adjustment={id:number;name:string;previous:number;counted:number;reason:string}
const cash=(n:number)=>money(n/100)

export function OperatingSummary(){
 const {data,error}=useApi<Summary>('/pos/summary',0,8000)
 if(error)return <ErrorBox>تعذّر قراءة قاعدة التشغيل المحلية.</ErrorBox>
 if(!data)return <Loading/>
 return <Card title="التشغيل الحالي" sub="مؤشرات اليوم بتوقيت القاهرة من قاعدة نقطة البيع">
 {!data.source?<><p>تقدري تراجعي تاريخ المبيعات الآن. لسه الكتالوج ورصيد التشغيل غير محمّلين في نقطة البيع.</p><a className="secondary" href="#pos">فتح نقطة البيع</a></>:<>
 {data.source==='demo'&&<p>الأرقام التالية من مخزون التشغيل التجريبي.</p>}
 <div className="stat-strip">
 <div><span>مبيعات اليوم</span><b>{cash(data.sales)}</b></div>
 <div><span>مرتجعات اليوم</span><b>{cash(data.refunds)}</b></div>
 <div><span>صافي بيع اليوم</span><b>{cash(data.sales-data.refunds)}</b></div>
 <div><span>إيصالات اليوم</span><b>{number(data.receipt_count)}</b></div>
 <div><span>حالة الوردية</span><b>{data.shift_open?'مفتوحة':'مقفلة'}</b></div>
 <div><span>نقد الوردية المتوقع</span><b>{data.expected_cash===null?'—':cash(data.expected_cash)}</b></div>
 <div><span>أصناف أقل من وحدة متاحة</span><b>{number(data.unavailable)} / {number(data.products)}</b></div>
 </div>
 <div className="inline"><a href="#pos" className="secondary">نقطة البيع</a><a href="#inventory" className="secondary">المخزون التشغيلي</a></div>
 <h3>صافي البيع في آخر ٧ أيام</h3><Bars rows={data.trend}/>
 </>}</Card>
}

export function Inventory(){
 const [refresh,bump]=useState(0),[query,search]=useSticky('inventory-query',''),[lowOnly,setLowOnly]=useSticky('inventory-low',false),[selected,select]=useState<Item>()
 useEffect(()=>{const q=hashRoute().params.get('q');if(q)search(q)},[])
 const [quantity,setQuantity]=useState(''),[reason,setReason]=useState(''),[busy,working]=useState(false),[error,fail]=useState('')
 const {data,error:fetchError}=useApi<{items:Item[];adjustments:Adjustment[]}>('/pos/inventory',refresh)
 async function save(){
  if(!selected||busy)return
  working(true);fail('')
  try{await api('/pos/inventory/count',{id:selected.id,expected:selected.stock,counted:Math.round(Number(quantity)*1000),reason});select(undefined);bump(n=>n+1)}
  catch(e){fail(e instanceof ApiError&&e.detail==='stock_changed'?'الرصيد اتغير أثناء الجرد. اختاري الصنف من جديد بعد التحديث.':'تعذّر حفظ الجرد. راجعي الكمية والسبب.');bump(n=>n+1)}
  finally{working(false)}
 }
 const filtered=data?.items.filter(row=>(row.name+' '+row.sku).toLowerCase().includes(query.toLowerCase().trim())&&(!lowOnly||row.stock<1000))??[]
 return <><Header section="عمليات المتجر" title="المخزون التشغيلي" description="راجعي الرصيد الفعلي وسجّلي فرق الجرد مع السبب في سجل الحركات."/>
 {fetchError?<ErrorBox retry={()=>bump(n=>n+1)}/>:!data?<Loading/>:!data.items.length?<Card><Empty>حمّلي الكتالوج المعتمد من التيرمنال عشان تظهر الأصناف هنا.</Empty></Card>:<>
 <Card title="أرصدة الأصناف"><div className="filters inside"><label>بحث بالاسم أو الكود <input value={query} onChange={e=>search(e.currentTarget.value)}/></label>
 <label className="check"><input type="checkbox" checked={lowOnly} onChange={e=>setLowOnly(e.target.checked)}/> الأقل من وحدة متاحة فقط</label>{(query||lowOnly)&&<button type="button" onClick={()=>{search('');setLowOnly(false)}}>مسح الفلاتر</button>}</div>
 <p>{number(filtered.length)} نتيجة. تظهر أول ٥٠ نتيجة.</p>{!filtered.length&&<Empty>مفيش أصناف مطابقة.</Empty>}
 <ul className="records">{filtered.slice(0,50).map(row=><li key={row.id}><b>{row.name} · <bdi>{row.sku}</bdi></b><span className={'badge '+(row.stock<1000?'warn':'good')}>{row.stock<1000?'أقل من وحدة للبيع':'متاح'} · {number(row.stock/1000)}</span><a className="secondary" href={'#cycle?focus=low&item='+encodeURIComponent(row.id)}>جهّزي توريد</a><button onClick={()=>{select(row);setQuantity(String(row.stock/1000));setReason('');fail('')}}>سجّلي الجرد</button></li>)}</ul></Card>
 {selected&&<Card title={selected.name}><form className="inline" onSubmit={e=>{e.preventDefault();void save()}}><label>الرصيد المعدود <input required type="number" min="0" max="100000000" step=".001" value={quantity} onChange={e=>setQuantity(e.currentTarget.value)}/></label>
 <label>سبب التعديل <input required minLength={3} maxLength={160} value={reason} onChange={e=>setReason(e.currentTarget.value)}/></label>
 <button className="primary" disabled={busy}>حفظ الجرد</button><button type="button" onClick={()=>{select(undefined);fail('')}}>إلغاء</button></form>
 {error&&<ErrorBox>{error}</ErrorBox>}</Card>}
 <Card title="آخر تسويات الجرد">{!data.adjustments.length?<Empty/>:<ul className="records">{data.adjustments.map(row=><li key={row.id}><b>{row.name}</b><span>من {number(row.previous/1000)} إلى {number(row.counted/1000)} · {row.reason}</span></li>)}</ul>}</Card>
 </>}</>
}
