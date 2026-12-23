import { apiFetch } from './http'

export type DayColumn = 'mon_fri' | 'sat' | 'sun'
export type DayTotals = Record<DayColumn, number | null>
export type CMSRow = 'ups_ground' | 'ups_air' | 'ups_three_day' | 'ups_dropoffs' | 'amazon_consolidated' | 'high_values' | 'post_office'
export type PackageRow = 'ups' | 'amazon' | 'post_office' | 'fed_ex' | 'other'
export type TaskField = 'garbage_removal' | 'sanitize_counters' | 'air_tracking_am' | 'air_tracking_pm' | 'access_point_returns' | 'clean_floors' | 'amazon_bags' | 'rfid_printers' | 'retail_rack'
export type Money = string | null
export type EndOfDayData = {
  cms: Record<CMSRow, DayTotals>
  packages: Record<PackageRow, DayTotals>
  tasks: Record<TaskField, string>
  supplies: { item: string; quantity: string }[]
  register_deposits: { cash: Money; checks: Money }[]
  deposit: { cash: Money; checks: Money; total: Money }
  person_responsible: string
  additional: { cash_bags: number | null; coin_bags: number | null; stamp_books: number | null; mailbox_notices: number | null }
  sales: { register_1: Money; register_2: Money; register_3: Money; final_total: Money }
}
export type ReportStore = { id: string; name: string; store_number: string; timezone: string; active: boolean }
export type EndOfDaySummary = {
  id: string; location_id: string; report_date: string; version: number; store: ReportStore;
  created_by: string; updated_by: string; updated_by_name: string; created_at: string; updated_at: string
}
export type EndOfDayReport = EndOfDaySummary & { data: EndOfDayData }
export type ReportLookup = { store: ReportStore; report: EndOfDayReport | null }

export function emptyEndOfDay(): EndOfDayData {
  const totals = (): DayTotals => ({ mon_fri: null, sat: null, sun: null })
  return {
    cms: { ups_ground: totals(), ups_air: totals(), ups_three_day: totals(), ups_dropoffs: totals(), amazon_consolidated: totals(), high_values: totals(), post_office: totals() },
    packages: { ups: totals(), amazon: totals(), post_office: totals(), fed_ex: totals(), other: totals() },
    tasks: { garbage_removal: '', sanitize_counters: '', air_tracking_am: '', air_tracking_pm: '', access_point_returns: '', clean_floors: '', amazon_bags: '', rfid_printers: '', retail_rack: '' },
    supplies: Array.from({ length: 4 }, () => ({ item: '', quantity: '' })),
    register_deposits: Array.from({ length: 3 }, () => ({ cash: null, checks: null })),
    deposit: { cash: null, checks: null, total: null }, person_responsible: '',
    additional: { cash_bags: null, coin_bags: null, stamp_books: null, mailbox_notices: null },
    sales: { register_1: null, register_2: null, register_3: null, final_total: null },
  }
}

export const getEndOfDay = (locationId: string, date: string) =>
  apiFetch<ReportLookup>(`/api/end-of-day/${encodeURIComponent(locationId)}/${encodeURIComponent(date)}`)

export const saveEndOfDay = (locationId: string, date: string, version: number, data: EndOfDayData) =>
  apiFetch<EndOfDayReport>(`/api/end-of-day/${encodeURIComponent(locationId)}/${encodeURIComponent(date)}`, { method: 'PUT', body: JSON.stringify({ version, data }) })

export function listEndOfDays(filters: { location_id: string; date_from?: string; date_to?: string; offset: number }) {
  const params = new URLSearchParams({ location_id: filters.location_id, limit: '30', offset: String(filters.offset) })
  if (filters.date_from) params.set('date_from', filters.date_from)
  if (filters.date_to) params.set('date_to', filters.date_to)
  return apiFetch<{ reports: EndOfDaySummary[]; total: number }>(`/api/end-of-day?${params}`)
}
