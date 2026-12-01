import {useEffect,useRef,useState} from 'react'
import {api,ApiError,money,number,setHashParams,useApi,useHashParams,useSticky} from './data'
import {Card,Confirm,Empty,ErrorBox,Header,Loading} from './ui'

type Item={id:string;sku:string;name:string;stock:number;sold:number;returned:number;incoming:number;cover:number|null;suggested:number;daily_demand:number;target:number;lead_shortfall:number}
type Order={id:number;product_id?:string;supplier:string;name:string;ordered:number;received:number;unit_cost:number;cancelled:string|null}
type Cycle={lead_days:number;review_days:number;safety_units:number;gross:number;refunds:number;items:Item[];orders:Order[];deliveries:{id:number;order_id:number;quantity:number;created:string}[]}
type Pending={kind:'order';item:Item;supplier:string;quantity:number;cost:number}|{kind:'receive';order:Order;quantity:number;stock?:number}|{kind:'cancel';order:Order}
const needsOrder=(item:Item)=>item.suggested>0||item.lead_shortfall>0
const errors:Record<string,string>={quantity_exceeds_order:'الكمية أكبر من المتبقي أو الطلب مقفول. الصفحة اتحدّثت.',purchase_closed:'الطلب مقفول بالفعل.',product_not_found:'الصنف مش موجود في الكتالوج التشغيلي.',request_conflict:'العملية دي اتسجلت قبل كده بقيم مختلفة. حدّثي الصفحة وراجعي.'}

export default function Cycle(){
 const [refresh,reload]=useState(0),[busy,setBusy]=useState(false),[error,fail]=useState(''),[message,notify]=useState('')
 const [product,select]=useState(''),[supplier,setSupplier]=useState(''),[quantity,setQuantity]=useState('1'),[cost,setCost]=useState('')
 const [deliveries,setDeliveries]=useState<Record<number,string>>({}),[search,setSearch]=useSticky('cycle-search','')
 const [onlyNeeds,setOnlyNeeds]=useSticky('cycle-needs',false),[pending,ask]=useState<Pending>()
 const retry=useRef<{signature:string;key:string}|null>(null)
 const [lead,setLead]=useState('7'),[safety,setSafety]=useState('0')
 const [policy,setPolicy]=useState({lead:7,safety:0})
 const params=useHashParams()
 const {data,error:loadError}=useApi<Cycle>('/pos/cycle?lead_days='+policy.lead+'&safety_units='+policy.safety,refresh)
 const applied=useRef('')
 // Links from the dashboard and the assistant: `#cycle?focus=low` filters to items that need ordering,
 // `&item=<id>` also prepares the order form for that item, `focus=orders` jumps to the open orders.
 useEffect(()=>{
  const key=params.toString()
  if(!data||applied.current===key)return
  applied.current=key
  const focus=params.get('focus'),item=data.items.find(i=>i.id===params.get('item'))
  if(focus==='low')setOnlyNeeds(true)
  if(item){setSearch('');plan(item)}
  if(focus==='orders')document.getElementById('open-orders')?.scrollIntoView({block:'start'})
 // eslint-disable-next-line react-hooks/exhaustive-deps
 },[data,params.toString()])
 async function submit(path:string,body:Record<string,unknown>,success:string,done?:()=>void){
  if(busy)return
  const signature=JSON.stringify([path,body])
  if(retry.current?.signature!==signature)retry.current={signature,key:crypto.randomUUID()}
  setBusy(true);fail('');notify('')
  try{
   await api(path,{...body,request_key:retry.current.key})
   retry.current=null;done?.();notify(success);reload(n=>n+1);ask(undefined)
  }catch(e){
   ask(undefined)
   fail(e instanceof ApiError&&typeof e.detail==='string'&&errors[e.detail]?errors[e.detail]:'تعذّر تنفيذ العملية. ممكن تكون ما اتسجلتش. راجعي الطلبات تحت وحاولي تاني.')
   reload(n=>n+1)
  }finally{setBusy(false)}
 }
 function plan(item:Item){
  select(item.id);setQuantity(String(item.suggested||item.lead_shortfall||1))
  setTimeout(()=>{document.getElementById('purchase-form')?.scrollIntoView({block:'center'});document.getElementById('purchase-supplier')?.focus()},0)
 }
 const items=data?.items??[]
 const visible=items.filter(item=>(!onlyNeeds||needsOrder(item))&&(item.name+' '+item.sku).toLowerCase().includes(search.toLowerCase().trim())).sort((a,b)=>b.lead_shortfall-a.lead_shortfall||b.suggested-a.suggested||a.stock-b.stock)
 const chosen=items.find(i=>i.id===product)
 const clearFilters=()=>{setSearch('');setOnlyNeeds(false);setHashParams({focus:undefined,item:undefined})}
 return <>
 <Header section="عمليات المتجر" title="دورة المخزون والمشتريات" description="التوصية ← طلب التوريد ← الاستلام ← تحديث الرصيد. كل تسجيل بيطلب تأكيدك قبل ما يتنفّذ."/>
 <div className="inline"><a href="#inventory">المخزون والجرد</a><a href="#pos">نقطة البيع والمرتجعات</a><a href="#dashboard">لوحة القيادة</a></div>
 {message&&<p role="status" className="success">{message}</p>}{error&&<ErrorBox>{error}</ErrorBox>}
 <Card title="افتراضات التوريد">
 <form className="inline" onSubmit={e=>{e.preventDefault();setPolicy({lead:Number(lead),safety:Number(safety)})}}>
 <label>مدة توريد المورد بالأيام <input type="number" required min="0" max="365" value={lead} onChange={e=>setLead(e.target.value)}/></label>
 <label>مخزون أمان للصنف بالوحدات <input type="number" required min="0" max="100000" value={safety} onChange={e=>setSafety(e.target.value)}/></label>
 <button type="submit">احسبي التوصيات</button>
 </form>
 </Card>
 {loadError?<ErrorBox retry={()=>reload(n=>n+1)}/>:!data?<Loading/>:<>
 <Card title="مبيعات نقطة البيع · آخر ٣٠ يوم مكتمل">
 <p>المبيعات <b>{money(data.gross/100)}</b> · المرتجعات <b>{money(data.refunds/100)}</b> · الصافي <b>{money((data.gross-data.refunds)/100)}</b></p>
 <p>الأرقام من نقطة البيع التشغيلية. تحليل البنود يحسب استهلاك مكوّنات الباقات ويراعي الكميات المرتجعة.</p>
 </Card>
 <Card title="أصناف تحتاج متابعة">
 <p>نحسب هدف المخزون من متوسط الحركة الصافية خلال مدة التوريد ({number(data.lead_days)} يوم) وأسبوع المراجعة، زائد مخزون الأمان ({number(data.safety_units)} وحدة). نخصم الرصيد والوارد المفتوح. فجوة التوريد تفترض أن الوارد لم يصل بعد.</p>
 <div className="filters inside"><label>بحث بالاسم أو الكود <input value={search} onChange={e=>setSearch(e.target.value)}/></label>
 <label className="check"><input type="checkbox" checked={onlyNeeds} onChange={e=>setOnlyNeeds(e.target.checked)}/> المحتاج توريد فقط ({number(items.filter(needsOrder).length)})</label>
 {(search||onlyNeeds)&&<button type="button" onClick={clearFilters}>مسح الفلاتر</button>}</div>
 {!items.length?<Empty>استوردي كتالوج التشغيل أو حمّلي الكتالوج التجريبي من نقطة البيع.</Empty>:!visible.length?<Empty>{onlyNeeds&&!search?'مفيش أصناف محتاجة توريد حسب حركة آخر ٣٠ يوم والافتراضات الحالية.':'مفيش أصناف مطابقة للبحث.'} <button type="button" onClick={clearFilters}>اعرضي كل الأصناف</button></Empty>:<div className="supply-table"><table>
 <thead><tr>{['الصنف','بيع','مرتجع','رصيد','في الطريق','تغطية بالأيام','كمية مقترحة','إجراء'].map(label=><th key={label}>{label}</th>)}</tr></thead>
 <tbody>{visible.map(item=><tr key={item.id} className={item.id===product?'selected':needsOrder(item)?'needs':undefined}><td className="wrap">{item.name} <small dir="ltr">{item.sku}</small></td><td>{number(item.sold)}</td><td>{number(item.returned)}</td><td>{number(item.stock/1000)}</td><td>{number(item.incoming)}</td><td>{item.cover===null?'—':number(item.cover)}</td><td><details><summary>{number(item.suggested)} وحدة</summary><small>المتوسط اليومي {number(Math.round(item.daily_demand*100)/100)} · الهدف {number(item.target)} · الفجوة قبل وصول الوارد {number(item.lead_shortfall)}</small></details></td><td><button disabled={busy} onClick={()=>plan(item)}>جهّزي طلب</button></td></tr>)}</tbody>
 </table></div>}
 </Card>
 <Card title="طلب توريد لصنف"><div id="purchase-form"/>
 <form className="inline" onSubmit={e=>{e.preventDefault();if(chosen)ask({kind:'order',item:chosen,supplier:supplier.trim(),quantity:Number(quantity),cost:Math.round(Number(cost)*100)})}}>
 <label>المورد <input id="purchase-supplier" required maxLength={120} value={supplier} onChange={e=>setSupplier(e.target.value)}/></label>
 <label>الصنف <select required value={product} onChange={e=>select(e.target.value)}><option value="">اختاري صنف</option>{items.map(item=><option key={item.id} value={item.id}>{item.name} · {item.sku}</option>)}</select></label>
 <label>الكمية <input required type="number" min="1" max="100000" value={quantity} onChange={e=>setQuantity(e.target.value)}/></label>
 <label>تكلفة الوحدة بالجنيه <input required type="number" min="0" max="1000000" step=".01" value={cost} onChange={e=>setCost(e.target.value)}/></label>
 <button className="primary" disabled={busy||!items.length||!chosen}>راجعي وسجّلي الطلب</button>
 </form>
 {chosen&&needsOrder(chosen)&&<p className="hint">المقترح للصنف ده {number(chosen.suggested)} وحدة. الرصيد {number(chosen.stock/1000)} والوارد المفتوح {number(chosen.incoming)}.</p>}
 </Card>
 <Card title="طلبات التوريد والاستلام"><div id="open-orders"/>
 {!data.orders.length?<Empty>لسه مفيش طلبات توريد.</Empty>:<ul className="records">{data.orders.map(order=>{
  const remaining=order.ordered-order.received
  const entry=Number(deliveries[order.id]??remaining)
  return <li key={order.id}><div><b>طلب {number(order.id)} · {order.name}</b><p>{order.supplier} · استلمنا {number(order.received)} من {number(order.ordered)} · قيمة المستلم {money(order.received*order.unit_cost/100)}</p></div>
  {order.cancelled?<span>المتبقي ملغي</span>:remaining===0?<span>مكتمل</span>:<form className="inline" onSubmit={e=>{e.preventDefault();ask({kind:'receive',order,quantity:entry,stock:items.find(i=>i.name===order.name)?.stock})}}>
  <label>كمية الاستلام <input type="number" min="1" max={remaining} required value={deliveries[order.id]??String(remaining)} onChange={e=>setDeliveries({...deliveries,[order.id]:e.target.value})}/></label>
  <button disabled={busy}>راجعي وسجّلي الاستلام</button><button type="button" disabled={busy} onClick={()=>ask({kind:'cancel',order})}>إلغاء المتبقي</button>
  </form>}</li>
 })}</ul>}
 </Card>
 <Card title="آخر دفعات الاستلام">{!data.deliveries.length?<Empty>لسه مفيش دفعات استلام.</Empty>:<ul className="records">{data.deliveries.map(entry=><li key={entry.id}><b>طلب {number(entry.order_id)} · {number(entry.quantity)} وحدة</b><time dir="ltr">{entry.created} UTC</time></li>)}</ul>}</Card>
 </>}
 {pending?.kind==='order'&&<Confirm title="تأكيد تسجيل طلب توريد" confirmLabel="أكّدي تسجيل الطلب" busy={busy} close={()=>ask(undefined)}
  onConfirm={()=>void submit('/pos/purchases',{product_id:pending.item.id,supplier:pending.supplier,ordered:pending.quantity,unit_cost:pending.cost},'تم تسجيل طلب التوريد. لما البضاعة توصل سجّلي الاستلام من «طلبات التوريد والاستلام».',()=>{setQuantity('1');setCost('')})}>
  <dl className="details"><dt>الصنف</dt><dd>{pending.item.name} <small dir="ltr">{pending.item.sku}</small></dd><dt>المورد</dt><dd>{pending.supplier}</dd><dt>الكمية</dt><dd>{number(pending.quantity)} وحدة</dd><dt>تكلفة الوحدة</dt><dd>{money(pending.cost/100)}</dd><dt>إجمالي الطلب</dt><dd>{money(pending.quantity*pending.cost/100)}</dd></dl>
  <p>التسجيل ده بيحفظ الطلب في النظام بس. ما بيبعتش رسالة للمورد ولا بيغيّر الرصيد قبل الاستلام.</p></Confirm>}
 {pending?.kind==='receive'&&<Confirm title="تأكيد تسجيل استلام" confirmLabel="أكّدي الاستلام وحدّثي الرصيد" busy={busy} close={()=>ask(undefined)}
  onConfirm={()=>void submit('/pos/purchases/'+pending.order.id+'/receive',{quantity:pending.quantity},`تم استلام ${number(pending.quantity)} وحدة من ${pending.order.name}.${pending.stock===undefined?'':' الرصيد بقى '+number(pending.stock/1000+pending.quantity)+'.'}`,()=>setDeliveries(values=>Object.fromEntries(Object.entries(values).filter(([id])=>Number(id)!==pending.order.id))))}>
  <dl className="details"><dt>الطلب</dt><dd>{number(pending.order.id)} · {pending.order.name}</dd><dt>المورد</dt><dd>{pending.order.supplier}</dd><dt>كمية الاستلام</dt><dd>{number(pending.quantity)} من المتبقي {number(pending.order.ordered-pending.order.received)}</dd>
  {pending.stock!==undefined&&<><dt>الرصيد</dt><dd>من {number(pending.stock/1000)} إلى {number(pending.stock/1000+pending.quantity)}</dd></>}</dl>
  <p>الرصيد بيزيد فورًا ويبقى متاح للبيع في نقطة البيع، والدفعة بتتسجل في سجل الاستلام.</p></Confirm>}
 {pending?.kind==='cancel'&&<Confirm title="تأكيد إلغاء المتبقي" confirmLabel="أكّدي الإلغاء" busy={busy} close={()=>ask(undefined)}
  onConfirm={()=>void submit('/pos/purchases/'+pending.order.id+'/cancel',{},'تم إلغاء المتبقي من الطلب.')}>
  <p>هيتلغي المتبقي {number(pending.order.ordered-pending.order.received)} وحدة من طلب {number(pending.order.id)} ({pending.order.name}). الدفعات اللي اتسجلت قبل كده بتفضل زي ما هي.</p></Confirm>}
 </>
}
