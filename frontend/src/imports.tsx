import {useState,type FormEvent} from 'react'
import {Database,Download,FileSpreadsheet,Upload} from 'lucide-react'
import {ApiError,api,number,openWorkspace,useApi,type Health,type Workspace} from './data'
import {Card,Empty,ErrorBox,Header,Loading} from './ui'

const fields:Record<string,string>={invoice_number:'رقم الفاتورة',invoice_date:'تاريخ الفاتورة (YYYY-MM-DD)',product_name:'اسم المنتج',quantity:'الكمية',unit_price:'سعر الوحدة',line_total:'قيمة البند',sku:'رمز المنتج',catalog_price:'سعر الدليل',manual:'علامة البند اليدوي'}
function friendly(error:unknown){
 if(!(error instanceof ApiError)||typeof error.detail!=='object'||!error.detail)return 'تعذّر رفع الملف. تأكدي من الاتصال بالتطبيق وحاولي مرة أخرى.'
 const {code,line,field,sheet}=error.detail as {code?:string;line?:number;field?:string;sheet?:string}
 const messages:Record<string,string>={
  invalid_value:'القيمة غير صالحة',missing_column:'عمود مطلوب غير موجود',unexpected_column:'فيه أعمدة خارج القالب. استخدمي رؤوس الأعمدة الموجودة في القالب واحذفي الأعمدة الزائدة.',
  date_conflict:'نفس رقم الفاتورة ظهر بتواريخ مختلفة',invalid_row:'عدد الأعمدة في الصف غير صحيح أو قيمة أطول من الحد المسموح',invalid_csv:'صيغة CSV غير صالحة',
  invalid_header:'رؤوس الأعمدة مكررة',invalid_or_duplicate_sku:'رمز المنتج فارغ أو مكرر في الدليل',too_many_rows:'عدد الصفوف تجاوز الحد المسموح',
  too_many_products:'الحد الأقصى ثلاثة آلاف منتج لكل ملف',empty_file:'الملف لا يحتوي على بيانات',file_too_large:'حجم الطلب أكبر من ٥ ميجابايت',
  workspace_limit:'وصلت مساحة العمل إلى الحد الأقصى وهو ٢٠ استيرادًا'
 }
 const fieldText=field?' · '+(fields[field]??field)+' ('+field+')':''
 return (sheet?(sheet==='catalog'?'دليل المنتجات: ':'ملف المبيعات: '):'')+(line?'السطر '+number(line)+' · ':'')+(messages[code??'']??'تعذّر قبول الملف')+fieldText
}
async function csvText(file:File){
 return new TextDecoder('utf-8',{fatal:true}).decode(await file.arrayBuffer())
}
export default function Imports({health}:{health:Health}){
 const [sales,setSales]=useState<File>(),[catalog,setCatalog]=useState<File>(),[busy,setBusy]=useState(false),[error,setError]=useState('')
 const [refresh,retry]=useState(0)
 const entries=useApi<Workspace[]>('/imports',refresh)
 async function upload(event:FormEvent){
  event.preventDefault()
  if(!sales||busy)return
  setError('')
  if(sales.size+(catalog?.size??0)>5_000_000){setError('حجم الملفين معًا أكبر من ٥ ميجابايت.');return}
  setBusy(true)
  try{
   const payload={name:sales.name,sales:await csvText(sales),...(catalog?{catalog:await csvText(catalog)}:{})}
   const result=await api<{workspace:Workspace;job:string}>('/imports',payload)
   openWorkspace(result.workspace.id,'quality')
  }catch(problem){
   setError(problem instanceof TypeError?'احفظي الملف من Excel بصيغة CSV UTF-8 ثم أعيدي اختياره.':friendly(problem))
  }finally{setBusy(false)}
 }
 const home=health.base_mode==='real'?'العودة إلى PostgreSQL':health.base_mode==='demo'?'العودة إلى العرض التجريبي':'مساحة الاستيراد'
 return <>
 <Header section="مصادر البيانات" title="استيراد البيانات" description="ارفعي ملف المبيعات، ويبدأ فحص الجودة تلقائيًا بعد التحقق من الأعمدة."/>
 <div className="two-grid import-grid">
  <Card title="ملف جديد" sub="CSV UTF-8 من Excel أو نظام المبيعات. صف واحد لكل بند فاتورة.">
   <form className="import-form" onSubmit={upload}>
    <label><span><FileSpreadsheet size={18}/> ملف المبيعات</span><input type="file" accept=".csv,text/csv" required onChange={e=>setSales(e.currentTarget.files?.[0])}/></label>
    <label><span><Database size={18}/> دليل المنتجات <small>اختياري</small></span><input type="file" accept=".csv,text/csv" onChange={e=>setCatalog(e.currentTarget.files?.[0])}/></label>
    <p>دليل المنتجات يتيح فحص المطابقات ومقارنة سعر الفاتورة بسعر الدليل. كل ملف له نتائجه وسجل مراجعته.</p>
    <button type="submit" className="primary" disabled={!sales||busy}><Upload size={18}/>{busy?'جارٍ التحقق والرفع…':'ارفع وافحص تلقائيًا'}</button>
    {busy&&<p role="status">جارٍ التحقق من الملف، وبعدها هيفتح تقرير الفحص.</p>}
    {error&&<ErrorBox>{error}</ErrorBox>}
   </form>
  </Card>
  <Card title="حضّري الملف">
   <ol className="import-steps"><li>نزّلي القالب واستبدلي صفوف المثال ببياناتك.</li><li>سيبي أسماء الأعمدة زي ما هي، واحفظي الملف بصيغة CSV UTF-8. اكتبي التاريخ مثل <bdi>2026-11-25</bdi>.</li><li>اختاري الملف واضغطي «ارفع وافحص تلقائيًا».</li></ol>
   <div className="inline"><a className="secondary" href="/amira-sales-template.csv" download><Download size={16}/> قالب المبيعات</a><a className="secondary" href="/amira-catalog-template.csv" download><Download size={16}/> قالب دليل المنتجات</a></div>
   <p className="import-hint">الحد الأقصى ٢٠٬٠٠٠ بند لكل ملف و٣٬٠٠٠ منتج. إجمالي قيمة الفاتورة في هذا الوضع هو مجموع بنودها بالجنيه المصري.</p>
  </Card>
 </div>
 <Card title="الملفات السابقة">
  {health.file&&<button className="secondary" onClick={()=>openWorkspace('',health.base_mode==='file'?'imports':'dashboard')}>{home}</button>}
  {entries.error?<ErrorBox retry={()=>retry(refresh+1)}/>:!entries.data?<Loading/>:!entries.data.length?<Empty>الملفات المقبولة ستظهر هنا.</Empty>:<ul className="records import-history">{entries.data.map(file=><li key={file.id}>
   <div><b><bdi>{file.name}</bdi></b><small>{number(file.rows)} بند · {number(file.invoices)} فاتورة · {new Date(file.at).toLocaleDateString('ar-EG')}</small></div>
   <button onClick={()=>openWorkspace(file.id,'quality')} className="secondary">{file.id===health.file?.id?'افتح التقرير الحالي':'افتح الملف'}</button>
  </li>)}</ul>}
 </Card>
 </>
}
