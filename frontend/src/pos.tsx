import {useEffect,useRef,useState} from 'react'
import {Box,CircleAlert,PackageCheck,Receipt,ShoppingCart} from 'lucide-react'
import {api,ApiError,money,number,setHashParams,useApi,useHashParams} from './data'
import {PosDayDialog} from './brief'
import {Card,Empty,ErrorBox,Header,Loading} from './ui'

type Product={id:string;sku:string;name:string;price:number;available:number;bundle:boolean}
type Sale={id:number;method:'cash'|'card';total:number;created:string;refunded:string|null;lines:{name:string;quantity:number;price:number}[]}
type State={products:Product[];shift:{id:number;expected:number}|null;receipts:Sale[];source:string|null}
const egp=(p:number)=>money(p/100)
const messages:Record<string,string>={insufficient_stock:'الرصيد اتغير وبقى مش كافي لأحد الأصناف. الأرقام اتحدّثت، راجعي المتاح تحت كل صنف في السلة.',shift_required:'افتحي وردية الأول.',sku_exists:'رمز الصنف مستخدم بالفعل.',already_initialized:'مساحة التشغيل فيها بيانات بالفعل.',request_conflict:'تعذّر إعادة المحاولة بهذه السلة.'}
type Notice={text:string;fix?:{label:string;href:string}}

export default function Pos({allowDemo=true}:{allowDemo?:boolean}){
 const [refresh,update]=useState(0),[busy,working]=useState(false),[error,fail]=useState('')
 const [cart,setCart]=useState<Record<string,number>>({}),[q,search]=useState(''),[cash,setCash]=useState('0')
 const [method,setMethod]=useState<'cash'|'card'>('cash'),[paymentKey,setPaymentKey]=useState('')
 const [receipt,setReceipt]=useState<Sale>(),[closed,setClosed]=useState<{expected:number;counted:number;difference:number}>()
 const [recipe,setRecipe]=useState<Record<string,number>>({}),[sku,setSku]=useState(''),[name,setName]=useState(''),[price,setPrice]=useState('0')
 const [notice,setNotice]=useState<Notice>()
 const searchField=useRef<HTMLInputElement>(null)
 const params=useHashParams(),[,force]=useState(0)
 const showToday=params.get('drill')==='today'
 const {data,error:loadError}=useApi<State>('/pos',refresh)
 // Focus the search box as soon as the register is ready, so a barcode scanner or the keyboard can start right away.
 useEffect(()=>{if(data?.shift)searchField.current?.focus()},[Boolean(data?.shift)])
 async function action<T>(path:string,body:unknown,done?:(value:T)=>void){
  if(busy)return
  fail('');working(true)
  try{const result=await api<T>('/pos'+path,body);done?.(result);update(n=>n+1)}
  catch(e){
   fail(e instanceof ApiError&&typeof e.detail==='string'?(messages[e.detail]??'العملية لم تكتمل. راجعي المدخلات.'): 'تعذّر الاتصال. تقدري تعيدي المحاولة بنفس السلة.')
   if(e instanceof ApiError)update(n=>n+1)
  }
  finally{working(false)}
 }
 if(loadError)return <ErrorBox retry={()=>update(refresh+1)}/>
 if(!data)return <Loading/>
 const lines=data.products.flatMap(p=>cart[p.id]?[{id:p.id,quantity:cart[p.id],product:p}]:[])
 const total=lines.reduce((sum,line)=>sum+line.quantity*line.product.price,0)
 const over=lines.filter(line=>line.quantity>line.product.available)
 const change=(id:string,value:number)=>{setPaymentKey('');setNotice(undefined);setCart({...cart,[id]:Math.max(0,Math.min(100000,Math.floor(value||0)))})}
 const cents=(value:string)=>Math.round(Number(value)*100)
 const needle=q.toLowerCase().trim()
 const products=data.products.filter(p=>(p.name+' '+p.sku).toLowerCase().includes(needle))
 const fixFor=(p:Product):Notice['fix']=>p.bundle?{label:'راجعي مكوّنات الباقة في المخزون',href:'#inventory'}:{label:'راجعي التوريد لهذا الصنف',href:'#cycle?focus=low&item='+encodeURIComponent(p.id)}
 function addFromSearch(){
  if(!needle||busy)return
  // An exact SKU wins over a partial name match, so a scanned code never picks a neighbour.
  const target=products.find(p=>p.sku.toLowerCase()===needle)??products.find(p=>(cart[p.id]??0)<p.available)??products[0]
  if(!target){setNotice({text:`مفيش صنف اسمه أو كوده «${q.trim()}».`});return}
  const inCart=cart[target.id]??0
  if(inCart>=target.available){
   setNotice({text:target.available<=0?`«${target.name}» مفيش منه متاح دلوقتي (الرصيد ${number(target.available)}).`:`«${target.name}» المتاح ${number(target.available)} وكلهم في السلة.`,fix:fixFor(target)})
   return
  }
  change(target.id,inCart+1);search('');searchField.current?.focus()
 }
 function confirmSale(){
  if(busy||!lines.length||!data!.shift||over.length)return
  const request_key=paymentKey||crypto.randomUUID();setPaymentKey(request_key)
  void action<Sale>('/checkout',{request_key,method,lines:lines.map(({id,quantity})=>({id,quantity}))},sale=>{setReceipt(sale);setCart({});setPaymentKey('')})
 }
 return <>
 <Header section="عمليات المتجر" title="نقطة البيع" description="افتحي الوردية، ابحثي بالاسم أو الكود، وأكّدي الدفع. الإيصال بيظهر على طول."/>
 <div className="inline"><span className="badge">{data.source==='demo'?'بيانات تجريبية':data.source?'كتالوج مستورد':'المخزون غير مهيأ'}</span>{data.shift&&<span className="badge good">وردية {number(data.shift.id)} مفتوحة · النقد المتوقع {egp(data.shift.expected)}</span>}<a className="secondary" href="#pos?drill=today">إيصالات النهارده</a></div>
 {error&&<ErrorBox>{error}</ErrorBox>}
 {!data.source?<Card title="تهيئة نقطة البيع"><p>استوردي الكتالوج والأرصدة المعتمدة من التيرمنال لتهيئة نقطة البيع.</p>{allowDemo&&<button className="primary" disabled={busy} onClick={()=>void action('/demo',{})}>تحميل المخزون التجريبي</button>}</Card>:<>
 {!data.shift&&<Card title="الخطوة الأولى: افتحي وردية" className="shift-first"><p>مفيش بيع يتسجل من غير وردية برصيد افتتاحي في الدرج.</p>
  <form className="inline" onSubmit={e=>{e.preventDefault();void action<{id:number}>('/shifts',{amount:cents(cash)},()=>setCash('0'))}}>
  <label>رصيد افتتاحي بالجنيه <input type="number" min="0" step=".01" value={cash} required onChange={e=>setCash(e.target.value)}/></label><button className="primary" disabled={busy}>افتحي وردية</button></form></Card>}
 <div className="pos-stage">
 <Card title="الأصناف المتاحة"><label>ابحثي بالاسم أو الكود <input ref={searchField} value={q} aria-describedby="pos-hint" autoComplete="off" onChange={e=>{search(e.target.value);setNotice(undefined)}} onKeyDown={e=>{if(e.key==='Enter'&&(e.ctrlKey||e.metaKey)){e.preventDefault();confirmSale()}else if(e.key==='Enter'){e.preventDefault();addFromSearch()}else if(e.key==='Escape'){search('');setNotice(undefined)}}}/></label>
 <p id="pos-hint" className="hint"><kbd>Enter</kbd> يضيف الصنف للسلة (الكود المطابق الأول) · <kbd>Ctrl</kbd>+<kbd>Enter</kbd> يأكّد البيع · <kbd>Esc</kbd> يمسح البحث</p>
 {notice&&<div className="notice" role="alert"><CircleAlert size={18}/><div><p>{notice.text}</p>{notice.fix&&<a className="secondary" href={notice.fix.href}>{notice.fix.label}</a>}</div></div>}
 {!products.length&&<Empty>مفيش أصناف مطابقة لـ«{q}». جرّبي جزء من الاسم أو الكود.{' '}<button type="button" onClick={()=>search('')}>امسحي البحث</button></Empty>}
 <div className="pos-products">{products.map(p=>{const left=p.available-(cart[p.id]??0);return <button className={'pos-product'+(p.available<=0?' out':'')} key={p.id} disabled={busy} aria-disabled={left<=0} onClick={()=>left>0?change(p.id,(cart[p.id]??0)+1):setNotice({text:p.available<=0?`«${p.name}» مفيش منه متاح دلوقتي.`:`«${p.name}» المتاح ${number(p.available)} وكلهم في السلة.`,fix:fixFor(p)})}>
 {p.bundle?<PackageCheck size={18}/>:<Box size={18}/>}<b>{p.name}</b><small dir="ltr">{p.sku}</small><small>{p.available<=0?'نفد من المتاح':number(p.available)+' متاح'} · {egp(p.price)}</small>
 </button>})}</div></Card>
 <Card title="سلة البيع" className="pos-cart">{!lines.length?<Empty>اختاري صنفًا أو باقة.</Empty>:<ul className="records cart-lines">{lines.map(line=>{const bad=line.quantity>line.product.available;return <li key={line.id} className={bad?'bad':undefined}><div><b>{line.product.name}</b><small>{egp(line.product.price)} للقطعة</small>
  {bad&&<p className="stock-warning" role="alert">المتاح {number(line.product.available)} بس. <button type="button" onClick={()=>change(line.id,line.product.available)}>خلّيها {number(line.product.available)}</button> <a href={fixFor(line.product)!.href}>{fixFor(line.product)!.label}</a></p>}</div>
  <div className="qty"><button disabled={busy} aria-label={'إنقاص '+line.product.name} onClick={()=>change(line.id,line.quantity-1)}>−</button>
  <input type="number" min="0" max="100000" inputMode="numeric" aria-label={'كمية '+line.product.name} value={line.quantity} onChange={e=>change(line.id,Number(e.target.value))}/>
  <button disabled={busy} aria-label={'زيادة '+line.product.name} onClick={()=>change(line.id,line.quantity+1)}>+</button></div></li>})}</ul>}
 <p><strong>الإجمالي {egp(total)}</strong></p><div className="inline"><label>الدفع <select disabled={busy} value={method} onChange={e=>{setPaymentKey('');setMethod(e.target.value as 'cash'|'card')}}><option value="cash">نقدي</option><option value="card">بطاقة خارجية</option></select></label>
 <button className="primary" disabled={busy||!lines.length||!data.shift||over.length>0} onClick={confirmSale}><ShoppingCart size={17}/> تأكيد البيع</button></div>
 {!data.shift&&<p>افتحي وردية عشان تقدري تسجلي المبيعات.</p>}{over.length>0&&<p className="stock-warning">فيه {number(over.length)} صنف كميته أكبر من المتاح. صلّحيها عشان يتفعّل التأكيد.</p>}</Card>
 </div>
 {data.shift&&<Card title="قفل الوردية"><form className="inline" onSubmit={e=>{e.preventDefault();if(window.confirm('تأكيد قفل الوردية بالنقد المعدود؟'))void action<{expected:number;counted:number;difference:number}>('/shifts/close',{amount:cents(cash)},result=>{setClosed(result);setCash('0')})}}>
 <label>النقد المعدود بالجنيه <input type="number" min="0" step=".01" value={cash} required onChange={e=>setCash(e.target.value)}/></label><button className="primary" disabled={busy}>اقفلي الوردية</button></form>
 {closed&&<p>المتوقع {egp(closed.expected)} · المعدود {egp(closed.counted)} · الفرق {egp(closed.difference)}</p>}</Card>}
 {!data.shift&&closed&&<Card title="آخر قفل وردية"><p>المتوقع {egp(closed.expected)} · المعدود {egp(closed.counted)} · الفرق {egp(closed.difference)}</p></Card>}
 <Card title="آخر الإيصالات">{!data.receipts.length?<Empty>لسه مفيش مبيعات.</Empty>:<ul className="records">{data.receipts.map(sale=><li key={sale.id}><b>إيصال {number(sale.id)} · {egp(sale.total)}</b><span>{sale.refunded?'مرتجع':sale.method==='cash'?'نقدي':'بطاقة خارجية'}</span><button onClick={()=>setReceipt(sale)}>فتح الإيصال</button></li>)}</ul>}</Card>
 <details className="card"><summary>إنشاء باقة من أصناف المخزون</summary>
 <form className="import-form" onSubmit={e=>{e.preventDefault();void action('/bundles',{sku,name,price:cents(price),components:Object.entries(recipe).filter(([,quantity])=>quantity>0).map(([id,quantity])=>({id,quantity}))},()=>{setSku('');setName('');setPrice('0');setRecipe({})})}}>
 <div className="inline"><label>رمز الباقة <input required value={sku} onChange={e=>setSku(e.target.value)}/></label><label>اسم الباقة <input required value={name} onChange={e=>setName(e.target.value)}/></label><label>السعر <input required type="number" min="0" step=".01" value={price} onChange={e=>setPrice(e.target.value)}/></label></div>
 <div className="pos-products">{data.products.filter(p=>!p.bundle).map(p=><label key={p.id}>{p.name} <input type="number" min="0" max="1000" value={recipe[p.id]??0} onChange={e=>setRecipe({...recipe,[p.id]:Number(e.target.value)})}/></label>)}</div>
 <button className="primary" disabled={busy||!Object.values(recipe).some(n=>n>0)}>حفظ الباقة</button></form></details>
 </>}
 {receipt&&<div className="pos-receipt"><Card title={'إيصال '+number(receipt.id)}><p>{receipt.refunded?'مرتجع بالكامل':receipt.method==='cash'?'مدفوع نقدًا':'بطاقة خارجية'}</p>
 <ul className="records">{receipt.lines.map((line,i)=><li key={i}><b>{line.name}</b><span>× {number(line.quantity)} · {egp(line.price*line.quantity)}</span></li>)}</ul><p>الإجمالي {egp(receipt.total)}</p>
 <div className="inline"><button className="primary" autoFocus onClick={()=>{setReceipt(undefined);setTimeout(()=>searchField.current?.focus(),0)}}>بيع جديد</button><button onClick={()=>window.print()}><Receipt size={16}/> اطبعي الإيصال</button>
 {!receipt.refunded&&data.shift&&<button disabled={busy} onClick={()=>{if(window.confirm('تأكيد مرتجع الإيصال بالكامل؟'))void action<Sale>('/receipts/'+receipt.id+'/refund',{},setReceipt)}}>مرتجع كامل</button>}</div></Card></div>}
 {showToday&&<PosDayDialog close={()=>{setHashParams({drill:undefined});force(n=>n+1)}}/>}
 </>
}
