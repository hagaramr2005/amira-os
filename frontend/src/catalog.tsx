import {useState} from 'react'
import {Search} from 'lucide-react'
import {money,number,useApi,useSticky} from './data'
import {Card,Dialog,Empty,ErrorBox,Header,Loading} from './ui'

type Entry={id:number;name?:string;display_name?:string;reporting_label?:string;related_match?:boolean;sku?:string;category?:string;sale_price?:number;cost_price?:number|null;cost_status?:string;original_name?:string;available_stock?:number|null;mappings?:number;number?:string;day?:string;total?:number;status?:string;sales_person_id?:number}
type Invoice={number:string;paid:number|null;subtotal?:number;discount?:number;shipping?:number;branch:string|null;lines:{id:number;product_name:string;display_name:string;quantity:number;line_total:number;canonical:string|null;manual_product:boolean}[]}
function ProductHistory({id}:{id:number}){
 const {data,error}=useApi<{applied:{id:number;run_id:string;reviewed?:string;evidence?:string}[];total:number}>('/products/'+id)
 return error?<ErrorBox/>:!data?<Loading/>:<>
 <h3>الروابط المرجعية المعتمدة</h3>
 {data.total?<ul className="records">{data.applied.map(row=><li key={row.id}><b>بند {number(row.id)}</b><span>{row.reviewed?new Date(row.reviewed).toLocaleDateString('ar-EG')+' · ':''}{row.evidence??row.run_id}</span></li>)}</ul>:<Empty>لا توجد روابط معتمدة لهذا المنتج.</Empty>}
 </>
}
function InvoiceDetails({id}:{id:number}){
 const {data,error}=useApi<Invoice>('/invoices/'+id)
 return error?<ErrorBox/>:!data?<Loading/>:<>
 <p>الفرع: {data.branch??'غير محدد'} · المدفوع: {data.paid===null?'غير متاح في ملف المبيعات':money(data.paid)}</p>
 {data.subtotal!==undefined&&<p>مجموع البنود المسجّل: {money(data.subtotal)} · الخصم: {money(data.discount??0)} · الشحن: {money(data.shipping??0)}</p>}
 <div className="table-scroll"><table><thead><tr><th>بند الفاتورة</th><th>الكمية</th><th>القيمة</th><th>الربط</th></tr></thead><tbody>{data.lines.map(l=><tr key={l.id}><td>{l.display_name||l.product_name||'اسم مفقود'}{l.display_name&&l.display_name!==l.product_name&&<small className="original-name">الاسم الأصلي: {l.product_name}</small>}</td><td>{number(l.quantity)}</td><td>{money(l.line_total)}</td><td>{l.canonical||(l.manual_product?'يدوي':'غير مرتبط')}</td></tr>)}</tbody></table></div>
 {!data.lines.length&&<Empty/>}</>
}
export default function Catalog({kind,imported,catalogProvided}:{kind:'products'|'invoices';imported:boolean;catalogProvided:boolean}){
 const product=kind==='products'
 // Search, filters and page survive opening a detail, following a link out and coming back.
 const [query,setQuery]=useSticky(kind+'-query',''),[search,submit]=useSticky(kind+'-search',''),[category,filter]=useSticky(kind+'-category',''),[sort,order]=useSticky(kind+'-sort','name')
 const [page,setPage]=useSticky(kind+'-page',1),[selected,select]=useState<Entry>(),[refresh,retry]=useState(0)
 const reset=()=>{setQuery('');submit('');filter('');setPage(1)}
 const filtered=Boolean(search||category)
 const params=new URLSearchParams({q:search,page:String(page),...product&&{sort,category}})
 const {data,error}=useApi<{rows:Entry[];total:number;categories?:string[]}>('/'+kind+'?'+params,refresh)
 return <><Header section="عمليات المتجر" title={product?'دليل المنتجات':'الفواتير والمبيعات'} description={product?'راجع الأسعار والفئات والروابط المعتمدة.':'تصفح المستندات وبنود البيع من المصدر المصرّح.'}/>
 <Card>
 <form className="filters inside" onSubmit={e=>{e.preventDefault();submit(query.trim());setPage(1)}}><Search size={18}/>
 <input value={query} onChange={e=>setQuery(e.target.value)} aria-label="عبارة البحث" placeholder={product?'اسم المنتج أو الرمز':'رقم الفاتورة'} maxLength={100}/>
 <button className="secondary">بحث</button>{filtered&&<button type="button" onClick={reset}>مسح الفلاتر</button>}{product&&<><select aria-label="الفئة" value={category} onChange={e=>{filter(e.target.value);setPage(1)}}><option value="">كل الفئات</option>{data?.categories?.map(c=><option key={c}>{c}</option>)}</select>
 <select aria-label="الترتيب" value={sort} onChange={e=>{order(e.target.value);setPage(1)}}><option value="name">الاسم</option><option value="price">السعر</option><option value="sku">الرمز</option></select></>}
 </form>
 {error?<ErrorBox retry={()=>retry(refresh+1)}/>:!data?<Loading/>:!data.rows.length?<Empty>{filtered?'مفيش نتائج بالبحث أو الفلتر ده.':'لا توجد بيانات في هذا النطاق.'}{filtered&&<> <button type="button" onClick={reset}>امسحي الفلاتر</button></>}</Empty>:<div className="table-scroll"><table><thead><tr>{(product?['المنتج','الرمز','الفئة','السعر','روابط معتمدة']:['رقم الفاتورة','التاريخ','الحالة','الإجمالي','مسؤول المبيعات']).map(t=><th key={t}>{t}</th>)}</tr></thead>
 <tbody>{data.rows.map(r=><tr key={r.id}><td><button className="text-btn" onClick={()=>select(r)}>{r.display_name||r.name||r.number||'اسم مفقود'}</button>{r.related_match&&<small className="original-name">اسم قريب</small>}</td>
 <td dir="ltr">{r.sku||r.day}</td><td>{r.category||({'IMPORTED':'مستوردة','DELIVERED':'تم التسليم','CANCELLED':'ملغاة','NEW':'جديدة','CONFIRMED':'مؤكدة','PREPARING':'قيد التجهيز','READY':'جاهزة'}[r.status??'']??'غير مصنف')}</td><td>{product&&imported&&!catalogProvided?'غير متاح':money(Number(r.sale_price??r.total))}</td><td>{number(r.mappings??r.sales_person_id??0)}</td></tr>)}</tbody></table></div>}
 <div className="pagination"><button disabled={page===1} onClick={()=>setPage(page-1)}>السابق</button><span>صفحة {number(page)} · {number(data?.total??0)} نتيجة</span><button disabled={!data||data.total<=page*20} onClick={()=>setPage(page+1)}>التالي</button></div>
 </Card>
 {selected&&<Dialog close={()=>select(undefined)} title={selected.display_name||selected.name||selected.number||'التفاصيل'}>{product?<><dl className="details">{((selected.original_name&&selected.original_name!==selected.name)||(selected.display_name&&selected.display_name!==selected.name))&&<><dt>الاسم الأصلي</dt><dd>{selected.original_name??selected.name}</dd></>}<dt>رمز المنتج</dt><dd>{selected.sku}</dd><dt>الفئة</dt><dd>{selected.category||'غير مصنف'}</dd><dt>سعر البيع</dt><dd>{imported&&!catalogProvided?'غير متاح':money(Number(selected.sale_price))}</dd><dt>التكلفة</dt><dd>{selected.cost_status==='قيد التحقق'?selected.cost_status:imported?'غير متاح':money(Number(selected.cost_price))}</dd>{selected.available_stock!==undefined&&<><dt>المخزون</dt><dd>{selected.available_stock===null?'الرصيد غير متاح':number(selected.available_stock)}</dd></>}<dt>جودة بطاقة المنتج</dt><dd>{!selected.name||!selected.category?'بيانات ناقصة':'الاسم والفئة متوفران'}</dd></dl>
 <div className="inline"><a className="secondary" href={'#insights?drill=product&value='+encodeURIComponent(selected.reporting_label||selected.display_name||selected.name||'')}>بنود مبيعات الصنف</a></div><ProductHistory id={selected.id}/></>:<InvoiceDetails id={selected.id}/>}</Dialog>}
 </>
}
