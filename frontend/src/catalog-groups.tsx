import {useState} from 'react'
import {api, ApiError, money, number, useApi} from './data'
import {Card, Empty, ErrorBox, Loading} from './ui'

type Product = {id:number; name:string; sku:string; sale_price:number; category:string|null}
type Action = 'approve'|'reject'|'revoke'
type Pair = {source:number;target:number;key:string;score:number;source_product:Product;target_product:Product;decision:{action:Action;note:string}|null}
const status = {approve:'معتمد',reject:'مرفوض',revoke:'ملغي'}

export function CatalogGroups(){
 const [version,refresh]=useState(0), [selected,select]=useState<string>(), [note,setNote]=useState('')
 const [busy,setBusy]=useState(false), [message,notify]=useState(''), [problem,fail]=useState('')
 const {data,error}=useApi<Pair[]>('/catalog-groups',version)
 async function decide(row:Pair,action:Action){
  if(busy)return
  setBusy(true);fail('');notify('')
  try{
   await api('/catalog-groups',{source:row.source,target:row.target,key:row.key,action,note})
   select(undefined);setNote('');notify('تم تسجيل القرار. التحليلات تستخدم الروابط المعتمدة.');refresh(n=>n+1)
  }catch(e){
   fail(e instanceof ApiError&&e.detail==='overlapping_group'?'فيه اعتماد متداخل. الغي الربط الأول قبل تغيير المجموعة.':'تعذّر حفظ القرار. حدّثي القائمة وراجعي بيانات الصنف.')
  }finally{setBusy(false)}
 }
 return <Card title="توحيد أصناف الكتالوج للتقارير">
 <p>اعتمدي الربط بعد التأكد من مواصفات الصنف. ممكن تعتمدي أكتر من صنف تحت نفس الاسم المرجعي. كل قرار بيتسجل في سجل التدقيق.</p>
 {message&&<p role="status">{message} <a href="#insights">افتحي تحليلات الأعمال</a></p>}
 {problem&&<ErrorBox>{problem}</ErrorBox>}
 {error?<ErrorBox retry={()=>refresh(n=>n+1)}/>:!data?<Loading/>:!data.length?<Empty>مفيش أسماء قريبة للمراجعة.</Empty>:<div className="table-scroll"><table>
 <thead><tr><th>الصنف المقترح</th><th>الاسم المرجعي للتقارير</th><th>التشابه</th><th>القرار</th></tr></thead>
 <tbody>{data.map(row=><tr key={row.key}>{[row.source_product,row.target_product].map(p=><td key={p.id}><b>{p.name}</b><small className="original-name"><bdi>{p.sku}</bdi> · {p.category||'غير مصنف'} · {money(p.sale_price)}</small></td>)}
 <td>{number(row.score??0)}٪</td><td><button onClick={()=>{select(row.key);setNote('');fail('')}}>{row.decision?status[row.decision.action]:'راجعي الربط'}</button>
 {selected===row.key&&<div><label>سبب القرار <input value={note} onChange={e=>setNote(e.target.value)} maxLength={500}/></label>
 <div className="inline">{(row.decision?.action==='approve'?(['revoke'] as const):(['approve','reject'] as const)).map(action=><button key={action} disabled={busy||note.trim().length<3} onClick={()=>void decide(row,action)}>{action==='approve'?'اعتمدي للتقارير':action==='reject'?'ارفُضي الرابط':'الغي الاعتماد'}</button>)}</div></div>}</td></tr>)}</tbody>
 </table></div>}
 </Card>
}
