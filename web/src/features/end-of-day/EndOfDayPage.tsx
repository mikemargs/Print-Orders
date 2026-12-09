import { useEffect, useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useSearchParams } from 'react-router-dom'
import { emptyEndOfDay, getEndOfDay, listEndOfDays, saveEndOfDay, type EndOfDayData, type EndOfDayReport, type ReportLookup } from '../../api/endOfDay'
import { ApiError } from '../../api/http'
import { useSession } from '../../auth/SessionContext'
import { useOnline } from '../../offline/OnlineState'
import { displayTime, storeDate } from '../issues/time'
import { EndOfDaySheet } from './EndOfDaySheet'
import './end-of-day.css'

function ReportEditor({ source, locationId, date, canWrite, online, onDirty, onSaved, onPending }: {
  source: ReportLookup; locationId: string; date: string; canWrite: boolean; online: boolean;
  onDirty: (dirty: boolean) => void; onSaved: (report: EndOfDayReport) => void; onPending: (pending: boolean) => void
}) {
  const [data, setData] = useState<EndOfDayData>(() => source.report?.data ?? emptyEndOfDay())
  const [saved, setSaved] = useState(source.report)
  const [dirty, setDirty] = useState(false)
  const [notice, setNotice] = useState('')
  const mutation = useMutation({
    mutationFn: () => saveEndOfDay(locationId, date, saved?.version ?? 0, data),
    retry: false,
    onSuccess: report => accept(report, 'Report saved.'),
    onSettled: () => onPending(false),
  })
  const conflict = mutation.error instanceof ApiError && mutation.error.status === 409
    ? mutation.error.current as EndOfDayReport | null | undefined : undefined
  function accept(report: EndOfDayReport, message: string) {
    setData(report.data); setSaved(report); setDirty(false); onDirty(false)
    setNotice(message); onSaved(report)
  }
  function change(next: EndOfDayData) {
    setData(next); setDirty(true); onDirty(true); setNotice('')
  }
  return <form onSubmit={event => {
    event.preventDefault()
    if (online && canWrite && !mutation.isPending && !mutation.error && (!saved || dirty)) { onPending(true); mutation.mutate() }
  }}>
    <div className='eod-report-actions eod-controls'>
      <div className='button-row'>
        <button disabled={!online || !canWrite || mutation.isPending || Boolean(conflict) || Boolean(saved && !dirty)}>{mutation.isPending ? 'Saving…' : 'Save report'}</button>
        <button type='button' className='secondary' disabled={!saved || dirty || mutation.isPending} onClick={() => window.print()}>Print report</button>
      </div>
      <div>{notice && <p role='status'>{notice}</p>}{dirty ? <span className='muted'>Unsaved changes</span> : saved ? <span className='muted'>Saved by {saved.updated_by_name || 'staff'} · {displayTime(saved.updated_at, source.store.timezone)}</span> : <span className='muted'>Not saved yet</span>}</div>
    </div>
    {!canWrite && <p className='notice eod-controls'>{source.store.active ? `Switch to ${source.store.name} to edit this report.` : 'Reports for inactive stores are read only.'}</p>}
    {!online && <p className='offline-banner eod-controls'>Reconnect to save or load reports. Unsaved entries on this screen are kept until you leave.</p>}
    {mutation.error && <div className='error eod-controls' role='alert'>
      <p>{mutation.error.message} Your entries are still on this screen.</p>
      {conflict && <p>Loading the saved version will replace your unsaved entries.</p>}
      {conflict ? <button type='button' className='secondary' onClick={() => { accept(conflict, 'Saved version loaded.'); mutation.reset() }}>Load saved version</button>
        : <button type='button' className='secondary' onClick={() => mutation.reset()}>Keep editing</button>}
    </div>}
    <p className='eod-mobile-hint eod-controls'>Scroll sideways to view the full report.</p>
    <EndOfDaySheet data={data} store={source.store} date={date} disabled={!online || !canWrite || mutation.isPending} onChange={change} />
  </form>
}

export function EndOfDayPage() {
  const { session } = useSession()
  const { online } = useOnline()
  const [params, setParams] = useSearchParams()
  const client = useQueryClient()
  const [initialStore] = useState(() => session?.location.id || '')
  const locationId = params.get('location_id') || initialStore
  const knownStore = session?.locations.find(store => store.id === locationId)
  const timezone = knownStore?.timezone || 'America/New_York'
  const [initialDate] = useState(() => storeDate(timezone))
  const date = params.get('date') || initialDate
  const [dirty, setDirty] = useState(false)
  const [saving, setSaving] = useState(false)
  const [allStores, setAllStores] = useState(false)
  const [offset, setOffset] = useState(0)
  const [from, setFrom] = useState('')
  const [through, setThrough] = useState('')
  const lookup = useQuery({
    queryKey: ['end-of-day', session?.company.id, locationId, date],
    queryFn: () => getEndOfDay(locationId, date), enabled: online && Boolean(locationId),
    refetchOnWindowFocus: false, refetchOnReconnect: false,
  })
  const history = useQuery({
    queryKey: ['end-of-day-history', session?.company.id, allStores ? '' : locationId, from, through, offset],
    queryFn: () => listEndOfDays({ location_id: allStores ? '' : locationId, date_from: from, date_to: through, offset }),
    enabled: online && Boolean(locationId),
  })
  useEffect(() => {
    if (!dirty) return
    const warn = (event: BeforeUnloadEvent) => { event.preventDefault(); event.returnValue = '' }
    window.addEventListener('beforeunload', warn)
    return () => window.removeEventListener('beforeunload', warn)
  }, [dirty])
  function choose(nextStore: string, nextDate: string) {
    if (saving) return
    if ((nextStore === locationId && nextDate === date) || !nextDate) return
    if (dirty && !window.confirm('Discard unsaved entries and open another report?')) return
    const updated = new URLSearchParams(params)
    updated.set('location_id', nextStore); updated.set('date', nextDate)
    setDirty(false); setOffset(0); setParams(updated)
  }
  function accepted(report: EndOfDayReport) {
    client.setQueryData(['end-of-day', session?.company.id, locationId, date], { report, store: report.store })
    void client.invalidateQueries({ queryKey: ['end-of-day-history'] })
  }
  const store = lookup.data?.store || knownStore
  const canWrite = Boolean(store?.active && (session?.employee.role === 'admin' || session?.location.id === locationId))
  return <section className='eod-page'>
    <div className='page-heading eod-controls'><div><h1>End of Day</h1><p className='muted'>Fill in the closing sheet, save it for this store and date, and reopen previous days below.</p></div></div>
    <div className='toolbar eod-selectors eod-controls'>
      <label>Report store<select value={locationId} disabled={saving || !online} onChange={event => choose(event.target.value, date)}>
        {!knownStore && store && <option value={store.id}>{store.name} #{store.store_number}</option>}
        {session?.locations.map(location => <option key={location.id} value={location.id}>{location.name} #{location.store_number}</option>)}
      </select></label>
      <label>Report date<input type='date' value={date} disabled={saving || !online} onChange={event => choose(locationId, event.target.value)} /></label>
      <button type='button' className='secondary' disabled={saving || !online} onClick={() => choose(locationId, storeDate(timezone))}>Today</button>
    </div>
    {lookup.data ? <ReportEditor key={`${locationId}:${date}`} source={lookup.data} locationId={locationId} date={date}
      online={online} canWrite={canWrite} onDirty={setDirty} onSaved={accepted} onPending={setSaving} />
      : lookup.error ? <p role='alert' className='error'>Unable to load this report: {lookup.error.message}</p>
        : <p>{online ? 'Loading report…' : 'End of Day reports require an internet connection.'}</p>}
    <div className='panel eod-history eod-controls'>
      <div className='section-heading'><h2>Saved reports</h2><span>{history.data?.total ?? 0} reports</span></div>
      <div className='toolbar eod-history-filters'>
        <label>History from<input type='date' value={from} onChange={event => { setFrom(event.target.value); setOffset(0) }} /></label>
        <label>History through<input type='date' value={through} onChange={event => { setThrough(event.target.value); setOffset(0) }} /></label>
        <label className='checkbox'><input type='checkbox' checked={allStores} onChange={event => { setAllStores(event.target.checked); setOffset(0) }} />Show reports from all stores</label>
      </div>
      {!online ? <p className='muted'>Reconnect to browse saved reports.</p> : history.error ? <p role='alert' className='error'>{history.error.message}</p>
        : history.isLoading ? <p>Loading saved reports…</p> : history.data?.reports.length ? <div className='table-wrap'><table>
          <thead><tr><th>Date</th><th>Store</th><th>Saved by</th><th>Last saved</th><th>Report</th></tr></thead>
          <tbody>{history.data.reports.map(report => <tr key={report.id}>
            <td>{report.report_date}</td><td>{report.store.name} #{report.store.store_number}</td><td>{report.updated_by_name || '—'}</td>
            <td>{displayTime(report.updated_at, report.store.timezone)}</td><td><button type='button' className='small-button secondary'
              disabled={saving} aria-label={`Open report ${report.report_date} ${report.store.name} #${report.store.store_number}`} onClick={() => choose(report.location_id, report.report_date)}>Open</button></td>
          </tr>)}</tbody>
        </table></div> : <p className='empty-state'>No saved reports for this store and date range.</p>}
      <div className='button-row eod-history-pagination'>
        <button type='button' className='secondary' disabled={!online || history.isFetching || offset === 0} onClick={() => setOffset(Math.max(0, offset - 30))}>Previous reports</button>
        <span>Page {Math.floor(offset / 30) + 1}</span>
        <button type='button' className='secondary' disabled={!online || history.isFetching || offset + 30 >= (history.data?.total ?? 0)} onClick={() => setOffset(offset + 30)}>Next reports</button>
      </div>
    </div>
  </section>
}
