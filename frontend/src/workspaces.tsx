import {useEffect,useRef,useState} from 'react'
import {ArrowUpLeft,Search} from 'lucide-react'

type Link={id:string; label:string; group:string}
export function WorkspaceSearch({links}:{links:Link[]}){
 const dialog=useRef<HTMLDialogElement>(null)
 const input=useRef<HTMLInputElement>(null)
 const [query,setQuery]=useState('')
 function open(){setQuery('');if(!dialog.current?.open)dialog.current?.showModal();input.current?.focus()}
 useEffect(()=>{
  function hotkey(e:KeyboardEvent){if((e.ctrlKey||e.metaKey)&&e.key.toLowerCase()==='k'){e.preventDefault();open()}}
  window.addEventListener('keydown',hotkey)
  return()=>window.removeEventListener('keydown',hotkey)
 },[])
 const matches=links.filter(link=>(link.label+' '+link.group+' '+link.id).toLowerCase().includes(query.trim().toLowerCase()))
 return <>
 <button className="workspace-search" onClick={open}><Search size={17}/> <span>ابحثي عن مساحة</span> <kbd dir="ltr">Ctrl K</kbd></button>
 <dialog ref={dialog} className="workspace-palette" aria-labelledby="workspace-search-title">
 <form method="dialog" className="palette-head"><h2 id="workspace-search-title">انتقلي إلى مساحة عمل</h2><button aria-label="إغلاق البحث">×</button></form>
 <label>بحث <input ref={input} value={query} onChange={e=>setQuery(e.target.value)} onKeyDown={e=>{if(e.key==='Enter'&&matches[0]){location.hash=matches[0].id;dialog.current?.close()}}}/></label>
 <ul>{matches.map(link=><li key={link.id}><a href={'#'+link.id} onClick={()=>dialog.current?.close()}><span>{link.label}<small>{link.group}</small></span><ArrowUpLeft size={16}/></a></li>)}</ul>
 {!matches.length&&<p role="status">مفيش مساحة مطابقة.</p>}
 </dialog>
 </>
}
