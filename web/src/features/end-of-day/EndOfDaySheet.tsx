import type { DayColumn, DayTotals, EndOfDayData, Money, ReportStore, TaskField } from '../../api/endOfDay'

const cmsRows = [
  ['ups_ground', 'Total UPS Ground Shipments'], ['ups_air', 'Total UPS AIR Shipments'],
  ['ups_three_day', 'Total 3 Day Shipments'], ['ups_dropoffs', 'Total UPS Drop Offs'],
  ['amazon_consolidated', 'Total Amazon Shipments Consolidated'], ['high_values', 'High Values'],
  ['post_office', 'Post Office Shipments'],
] as const
const packageRows = [
  ['ups', 'UPS Packages Received'], ['amazon', 'Amazon Packages Received'],
  ['post_office', 'Post Office Packages Received'], ['fed_ex', 'Fed Ex Packages Received'],
  ['other', 'Other'],
] as const
const tasks: { key: TaskField; label: string }[] = [
  { key: 'garbage_removal', label: 'Garbage Removal' },
  { key: 'sanitize_counters', label: 'Clean/Sanitize Counters' },
  { key: 'air_tracking_am', label: 'Air Tracking (AM)/Air Tracking (PM)' },
  { key: 'access_point_returns', label: 'Return Access Point Packages' },
  { key: 'clean_floors', label: 'Clean Floors (Sweep/Vacuum/Mop)' },
  { key: 'amazon_bags', label: 'Refill Amazon 360 Bags @ Registers' },
  { key: 'rfid_printers', label: 'Clean RFID Printers' }, { key: 'retail_rack', label: 'Restock Retail Rack' },
]
const days: { key: DayColumn; label: string }[] = [{ key: 'mon_fri', label: 'Mon-Fri' }, { key: 'sat', label: 'Sat' }, { key: 'sun', label: 'Sun' }]

function sumRegisterAmounts(values: Money[]): Money {
  const amounts = values.filter(amount => amount !== null)
  // Add integer cents to keep decimal amounts exact within the register limits.
  return amounts.length ? (amounts.reduce((sum, amount) => sum + Math.round(Number(amount) * 100), 0) / 100).toFixed(2) : null
}

function NumberInput({ label, value, onChange, money = false, readOnly = false, calculationHint }: { label: string; value: number | Money; onChange?: (value: string) => void; money?: boolean; readOnly?: boolean; calculationHint?: string }) {
  return <input aria-label={label} type='number' min='0' max={money ? '999999999.99' : '1000000000'} step={money ? '0.01' : '1'}
    inputMode={money ? 'decimal' : 'numeric'} value={value ?? ''} readOnly={readOnly}
    title={readOnly ? calculationHint ?? 'Automatically calculated from the three register amounts' : undefined}
    onChange={event => onChange?.(event.target.value)} />
}

function TextInput({ label, value, onChange, maxLength }: { label: string; value: string; onChange: (value: string) => void; maxLength: number }) {
  return <><input className='eod-text-input' aria-label={label} maxLength={maxLength} value={value} onChange={event => onChange(event.target.value)} />
    <span className='eod-print-value'>{value || '\u00a0'}</span></>
}

function CountTable({ title, rows, values, onChange, totalLabel, excludedTotalKeys = [], totalHint }: {
  title: string; rows: readonly (readonly [string, string])[]; values: Record<string, DayTotals>;
  onChange: (key: string, day: DayColumn, value: number | null) => void; totalLabel?: string;
  excludedTotalKeys?: readonly string[]; totalHint?: string
}) {
  return <table className='eod-count-table'>
    <colgroup><col className='eod-count-label' /><col className='eod-weekday' /><col /><col /></colgroup>
    <thead><tr><th rowSpan={2}>{title}</th><th colSpan={3}><u>Totals</u></th></tr><tr>{days.map(day => <th key={day.key}>{day.label}</th>)}</tr></thead>
    <tbody>{rows.map(([key, label]) => <tr key={key}><th scope='row' className={key === 'amazon_consolidated' ? 'eod-bold' : undefined}>{label}</th>
      {days.map(day => <td key={day.key} className={`eod-day-${day.key}`}><NumberInput label={`${label} — ${day.label}`} value={values[key]?.[day.key] ?? null} onChange={value => onChange(key, day.key, value === '' ? null : Number(value))} /></td>)}
    </tr>)}</tbody>
    {totalLabel && <tfoot><tr className='eod-totals-row'><th scope='row'>{totalLabel}</th>{days.map(day => {
      const amounts = rows.filter(([key]) => !excludedTotalKeys.includes(key)).map(([key]) => values[key]?.[day.key] ?? null).filter(value => value !== null)
      return <td key={day.key} className={`eod-day-${day.key}`}><NumberInput label={`${totalLabel} — ${day.label}`}
        value={amounts.length ? amounts.reduce((sum, amount) => sum + amount, 0) : null} readOnly
        calculationHint={totalHint ?? 'Automatically calculated from all entries in this column'} /></td>
    })}</tr></tfoot>}
  </table>
}

export function EndOfDaySheet({ data, store, date, onChange, disabled }: {
  data: EndOfDayData; store: ReportStore; date: string; onChange: (data: EndOfDayData) => void; disabled: boolean
}) {
  const dateValue = new Date(`${date}T12:00:00Z`)
  const weekday = new Intl.DateTimeFormat('en-US', { weekday: 'long', timeZone: 'UTC' }).format(dateValue)
  const dateLabel = new Intl.DateTimeFormat('en-US', { month: '2-digit', day: '2-digit', year: 'numeric', timeZone: 'UTC' }).format(dateValue)
  function counts(section: 'cms' | 'packages', key: string, day: DayColumn, value: number | null) {
    const values = data[section] as Record<string, DayTotals>
    onChange({ ...data, [section]: { ...values, [key]: { ...values[key], [day]: value } } })
  }
  function money(section: 'deposit' | 'sales', key: string, value: string) {
    const next = { ...data, [section]: { ...data[section], [key]: value === '' ? null : value } }
    if (section === 'sales') {
      const { register_1, register_2, register_3 } = next.sales
      next.sales.final_total = sumRegisterAmounts([register_1, register_2, register_3])
    }
    onChange(next)
  }
  function deposit(index: number, key: 'cash' | 'checks', value: string) {
    const registers = data.register_deposits.map((row, position) => position === index ? { ...row, [key]: value === '' ? null : value } : row)
    const cash = sumRegisterAmounts(registers.map(row => row.cash))
    onChange({ ...data, register_deposits: registers, deposit: key === 'cash' ? { ...data.deposit, cash } : data.deposit })
  }
  const columns = <colgroup><col className='eod-side-label' /><col /></colgroup>
  return <div className='eod-report-scroll'><div className='eod-sheet-frame'>
    <fieldset className='eod-sheet' data-store-number={store.store_number} disabled={disabled} aria-label={`${store.name} End of Day report for ${date}`}>
      <div className='eod-left'>
        <CountTable title='CMS End Of Day Report' rows={cmsRows} values={data.cms} totalLabel='Total for UPS Pickup'
          excludedTotalKeys={['high_values', 'post_office']} totalHint='Excludes High Values and Post Office Shipments'
          onChange={(...args) => counts('cms', ...args)} />
        <CountTable title='Packages Received' rows={packageRows} values={data.packages} onChange={(...args) => counts('packages', ...args)} />
        <table className='eod-narrow'><colgroup><col className='eod-task-label' /><col /><col /></colgroup>
          <thead><tr><th>Every Day Tasks</th><th colSpan={2}>Initial</th></tr></thead>
          <tbody>{tasks.map(task => <tr key={task.key}><th scope='row'>{task.label}</th>
            {task.key === 'air_tracking_am' ? <>
              <td><TextInput label='Air Tracking AM initials' maxLength={20} value={data.tasks.air_tracking_am} onChange={value => onChange({ ...data, tasks: { ...data.tasks, air_tracking_am: value } })} /></td>
              <td><TextInput label='Air Tracking PM initials' maxLength={20} value={data.tasks.air_tracking_pm} onChange={value => onChange({ ...data, tasks: { ...data.tasks, air_tracking_pm: value } })} /></td>
            </> : <td colSpan={2}><TextInput label={`${task.label} initials`} maxLength={20} value={data.tasks[task.key]} onChange={value => onChange({ ...data, tasks: { ...data.tasks, [task.key]: value } })} /></td>}
          </tr>)}</tbody>
        </table>
        <table className='eod-narrow'><colgroup><col className='eod-task-label' /><col /></colgroup>
          <thead><tr><th colSpan={2}>Supplies Needed</th></tr></thead>
          <tbody>{data.supplies.map((supply, index) => <tr key={index}>{(['item', 'quantity'] as const).map(key => <td key={key}>
            <TextInput label={`Supplies Needed ${key} ${index + 1}`} maxLength={key === 'item' ? 200 : 120} value={supply[key]} onChange={value => onChange({ ...data, supplies: data.supplies.map((line, position) => position === index ? { ...line, [key]: value } : line) })} />
          </td>)}</tr>)}</tbody>
        </table>
      </div>
      <div className='eod-right'>
        <div className='eod-store-heading'>{store.name.toUpperCase()}</div>
        <div className='eod-date-heading'><span><b>Day</b> {weekday}</span><span><b>Date</b> {dateLabel}</span></div>
        <div className='eod-email-note'>*SCAN AND EMAIL THIS SHEET TO BOB @<br />OWNER5127@THEUPSSTORE.COM</div>
        <div className='eod-registers'>{data.register_deposits.map((register, index) => <table key={index}>
          {columns}
          {index === 0 && <thead><tr><th>POS End of Day Totals</th><th>Totals</th></tr></thead>}
          <tbody>{(['cash', 'checks'] as const).map(key => {
            const label = `Register ${index + 1} Total Deposit ${key === 'cash' ? 'Cash' : 'Checks'}`
            return <tr key={key}><th scope='row'>{label}</th><td><NumberInput label={label} value={register[key]} money onChange={value => deposit(index, key, value)} /></td></tr>
          })}</tbody>
        </table>)}</div>
        <table className='eod-deposit'>{columns}<thead><tr><th>Deposit</th><th>Total</th></tr></thead>
          <tbody>{([['cash', 'Total Cash Deposit'], ['checks', 'Total Check Deposit'], ['total', 'Deposit Total']] as const).map(([key, label]) => <tr key={key}><th scope='row'>{label}</th><td><NumberInput label={label} value={data.deposit[key]} money readOnly={key === 'cash'} onChange={value => money('deposit', key, value)} /></td></tr>)}</tbody>
        </table>
        <table className='eod-responsible'>{columns}<tbody><tr><th scope='row'>Person Responsible for Deposit</th><td><TextInput label='Person Responsible for Deposit' maxLength={120} value={data.person_responsible} onChange={value => onChange({ ...data, person_responsible: value })} /></td></tr></tbody></table>
        <table className='eod-additional'>{columns}<thead><tr><th colSpan={2}>Additional Items</th></tr></thead>
          <tbody>{([['cash_bags', 'Cash Bag Count'], ['coin_bags', 'Coin Bag Count'], ['stamp_books', 'Flag Books of Stamps Count'], ['mailbox_notices', 'Mailbox Notices Printed']] as const).map(([key, label]) => <tr key={key}><th scope='row' className={key === 'stamp_books' ? 'eod-bold' : undefined}>{label}</th><td><NumberInput label={label} value={data.additional[key]} onChange={value => onChange({ ...data, additional: { ...data.additional, [key]: value === '' ? null : Number(value) } })} /></td></tr>)}</tbody>
        </table>
        <table className='eod-sales'>{columns}<thead><tr><th colSpan={2}>Sales Totals</th></tr></thead>
          <tbody>{([['register_1', 'Register 1'], ['register_2', 'Register 2'], ['register_3', 'Register 3'], ['final_total', 'Final Total']] as const).map(([key, label]) => <tr key={key}><th scope='row'>{label}</th><td><NumberInput label={`${label} sales total`} value={data.sales[key]} money readOnly={key === 'final_total'} onChange={value => money('sales', key, value)} /></td></tr>)}</tbody>
        </table>
      </div>
    </fieldset>
  </div></div>
}
