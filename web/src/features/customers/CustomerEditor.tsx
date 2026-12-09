import { customerLabel } from './customerLabel'
import { useEffect, useState } from 'react'
import { useForm } from 'react-hook-form'
import { Link, useNavigate, useParams } from 'react-router-dom'
import { apiFetch, ApiError } from '../../api/http'
import type { Customer } from '../../api/types'
import { useSession } from '../../auth/SessionContext'
import { useOnline } from '../../offline/OnlineState'
import { cacheCustomers, cachedCustomer } from '../../offline/db'

type FormValues = { tax_exempt: boolean }
const defaults: FormValues = { tax_exempt: false }

export function CustomerEditor() {
  const { id } = useParams(); const editing = Boolean(id && id !== 'new'); const navigate = useNavigate(); const {online}=useOnline(); const {session}=useSession()
  const [version,setVersion]=useState(0); const [error,setError]=useState(''); const [conflict,setConflict]=useState<Customer|null>(null); const [deleting,setDeleting]=useState(false); const [offlineRow,setOfflineRow]=useState<Customer|null>(null)
  const { register, handleSubmit, reset, formState:{isSubmitting} } = useForm<FormValues>({defaultValues:defaults})
  useEffect(() => { if(!editing||!id)return;if(!online){void cachedCustomer(id).then(x=>setOfflineRow(x??null));return}void apiFetch<Customer>(`/api/customers/${id}`).then(async c => { setVersion(c.version); reset({tax_exempt:c.tax_exempt}); await cacheCustomers([c]) }).catch(e => setError(e instanceof Error ? e.message : 'Unable to load customer')) }, [id,editing,reset,online])
  const submit = handleSubmit(async values => { setError(''); setConflict(null); try { const saved = editing ? await apiFetch<Customer>(`/api/customers/${id}`,{method:'PATCH',body:JSON.stringify({...values,version})}) : await apiFetch<Customer>('/api/customers',{method:'POST',body:JSON.stringify(values)}); setVersion(saved.version); reset({tax_exempt:saved.tax_exempt}); await cacheCustomers([saved]); navigate(`/customers/${saved.id}`) } catch(e) { if(e instanceof ApiError && e.status===409 && e.current){setConflict(e.current as Customer);setError('This customer changed on another device. Review the server copy before saving again.')}else setError(e instanceof Error ? e.message : 'Save failed') } })
  async function remove(){ if(!editing||!id||!window.confirm('Delete this customer?'))return; setDeleting(true); setError(''); try{await apiFetch(`/api/customers/${id}`,{method:'DELETE',body:JSON.stringify({version})});navigate('/customers')}catch(e){setError(e instanceof Error?e.message:'Delete failed')}finally{setDeleting(false)} }
  if(!online){return <section><h1>{editing?customerLabel(offlineRow):'New customer'}</h1><p className="muted">{editing?'Customer records are read only while offline.':'Creating customers is unavailable offline.'}</p><Link to='/customers'>Back</Link></section>}
  return <section><div className="page-heading"><div><h1>{editing?'Edit customer':'New customer'}</h1>{editing&&<p className="muted">Version {version}</p>}</div><Link className="button secondary" to="/customers">Back to customers</Link></div>
    {conflict&&<div className="conflict-banner"><strong>Server version {conflict.version}</strong><span>{customerLabel(conflict)}</span><button type="button" onClick={()=>{setVersion(conflict.version);reset({tax_exempt:conflict.tax_exempt});setConflict(null);setError('')}}>Load server version</button></div>}
    <form className="panel form-grid" onSubmit={submit}>
      <p className="span-2">{editing?`Customer ID: ${id}`:'A unique Customer ID is automatically assigned when you create this customer.'}</p>
      <label className="checkbox"><input type="checkbox" {...register('tax_exempt')} /> Tax exempt</label>
      {error&&<p className="error span-2">{error}</p>}<div className="form-actions span-2"><div>{editing&&(session?.employee.role==='supervisor'||session?.employee.role==='admin')&&<button type="button" className="danger" onClick={()=>void remove()} disabled={deleting}>{deleting?'Deleting…':'Delete customer'}</button>}</div><div className="button-row"><button disabled={isSubmitting}>{isSubmitting?'Saving…':editing?'Save customer':'Create customer'}</button><button type="button" className="secondary" onClick={()=>navigate(-1)}>Cancel</button></div></div>
    </form></section>
}
