import { act, fireEvent, render, screen, waitFor, within } from '@testing-library/react'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { MemoryRouter } from 'react-router-dom'
import { beforeEach, expect, it, vi } from 'vitest'
import { ApiError, apiFetch } from '../../api/http'
import type { InventoryItemRecord } from '../../api/types'
import { useSession } from '../../auth/SessionContext'
import { useOnline } from '../../offline/OnlineState'
import { issueSession } from '../issues/testFixtures'
import { AssetsPage } from './AssetsPage'

vi.mock('../../api/http', async importOriginal => ({
  ...await importOriginal<typeof import('../../api/http')>(), apiFetch: vi.fn(),
}))
vi.mock('../../auth/SessionContext', () => ({ useSession: vi.fn() }))
vi.mock('../../offline/OnlineState', () => ({ useOnline: vi.fn() }))

const item: InventoryItemRecord = {
  id: 'paper', location_id: 'l2', catalog_product_id: 'catalog-paper',
  name: '24 lb paper', sku: 'PAPER-24', category: 'Paper', unit: 'ream',
  quantity: 10, reorder_point: 3, target_stock: 12, cost_per_unit: 6.5,
  vendor: '', vendor_sku: '', notes: '', active: true, version: 3,
  created_by: 'e', updated_by: 'e', created_at: '2026-12-09T12:00:00Z',
  updated_at: '2026-12-09T12:00:00Z', low_stock: false, out_of_stock: false,
  stock_value: 65, store: { id: 'l2', name: 'Selden', store_number: '5345' },
}
let items: InventoryItemRecord[]
let performDelete: () => Promise<unknown>

function setRole(role: 'admin' | 'supervisor' | 'employee') {
  vi.mocked(useSession).mockReturnValue({
    session: { ...issueSession, employee: { ...issueSession.employee, role } },
    loading: false, refresh: vi.fn(), setSession: vi.fn(), switchLocation: vi.fn(), logout: vi.fn(),
  })
}

beforeEach(() => {
  vi.clearAllMocks()
  items = [item]
  performDelete = async () => { items = []; return '' }
  setRole('admin')
  vi.mocked(useOnline).mockReturnValue({ online: true, lastSyncAt: '' })
  vi.mocked(apiFetch).mockImplementation(async (path, options) => {
    if (options?.method === 'DELETE') return performDelete()
    if (path.startsWith('/api/inventory?')) return { items, total: items.length }
    if (path === '/api/inventory/summary') return { active_items: items.length, low_stock: 0, out_of_stock: 0, stock_value: items.length * 65, stores: [] }
    if (path.endsWith('/history')) return { adjustments: [] }
    if (path.startsWith('/api/catalog')) return { products: [], total: 0 }
    if (path.startsWith('/api/equipment/summary')) return { active_assets: 0, needs_attention: 0, out_of_service: 0, service_overdue: 0, service_due_30: 0, stores: [] }
    if (path.startsWith('/api/equipment?')) return { equipment: [], total: 0 }
    throw new Error(`Unexpected API request: ${path}`)
  })
})

function showPage() {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false }, mutations: { retry: false } } })
  const page = () => <QueryClientProvider client={client}><MemoryRouter><AssetsPage /></MemoryRouter></QueryClientProvider>
  return { client, page, ...render(page()) }
}

async function openDelete() {
  fireEvent.click(await screen.findByRole('button', { name: `Delete ${item.name}` }))
  return screen.getByRole('dialog', { name: 'Permanently delete inventory item?' })
}

it.each(['employee', 'supervisor'] as const)('hides permanent deletion from %s users', async role => {
  setRole(role)
  showPage()
  await screen.findByText(item.name)
  expect(screen.queryByRole('button', { name: `Delete ${item.name}` })).not.toBeInTheDocument()
})

it('requires the exact item name, cancels safely, and resets confirmation on reopening', async () => {
  showPage()
  const dialog = await openDelete()
  expect(dialog).toHaveTextContent('Selden #5345')
  expect(dialog).toHaveTextContent('10 ream')
  expect(dialog).toHaveTextContent('stock adjustment history')
  const submit = within(dialog).getByRole('button', { name: 'Permanently delete' })
  expect(submit).toBeDisabled()
  fireEvent.change(within(dialog).getByLabelText('Type the item name to confirm'), { target: { value: 'wrong item' } })
  expect(submit).toBeDisabled()
  fireEvent.change(within(dialog).getByLabelText('Type the item name to confirm'), { target: { value: item.name } })
  expect(submit).toBeEnabled()
  fireEvent.click(within(dialog).getByRole('button', { name: 'Cancel' }))
  expect(screen.queryByRole('dialog')).not.toBeInTheDocument()
  expect(apiFetch).not.toHaveBeenCalledWith(expect.anything(), expect.objectContaining({ method: 'DELETE' }))
  const reopened = await openDelete()
  expect(within(reopened).getByRole('button', { name: 'Permanently delete' })).toBeDisabled()
})

it('permanently deletes a cross-store item and refreshes the list, summary, and open history', async () => {
  const { client } = showPage()
  await screen.findByText(item.name)
  fireEvent.click(screen.getByRole('button', { name: 'History' }))
  await screen.findByText('Inventory History')
  const dialog = await openDelete()
  fireEvent.change(within(dialog).getByLabelText('Type the item name to confirm'), { target: { value: item.name } })
  fireEvent.click(within(dialog).getByRole('button', { name: 'Permanently delete' }))
  await waitFor(() => expect(screen.queryByRole('dialog')).not.toBeInTheDocument())
  expect(apiFetch).toHaveBeenCalledWith('/api/inventory/paper?version=3', { method: 'DELETE' })
  expect(screen.queryByText(item.name)).not.toBeInTheDocument()
  expect(screen.queryByText('Inventory History')).not.toBeInTheDocument()
  expect(client.getQueryData(['inventory-summary'])).toMatchObject({ active_items: 0, stock_value: 0 })
})

it('allows admins to delete inactive inventory', async () => {
  items = [{ ...item, active: false }]
  showPage()
  expect(await openDelete()).toBeInTheDocument()
})

it('prevents duplicate submissions while deletion is pending', async () => {
  let complete!: () => void
  performDelete = () => new Promise(resolve => { complete = () => { items = []; resolve('') } })
  showPage()
  const dialog = await openDelete()
  fireEvent.change(within(dialog).getByLabelText('Type the item name to confirm'), { target: { value: item.name } })
  fireEvent.click(within(dialog).getByRole('button', { name: 'Permanently delete' }))
  expect(await within(dialog).findByRole('button', { name: 'Deleting…' })).toBeDisabled()
  expect(within(dialog).getByRole('button', { name: 'Cancel' })).toBeDisabled()
  expect(vi.mocked(apiFetch).mock.calls.filter(([, options]) => options?.method === 'DELETE')).toHaveLength(1)
  await act(async () => complete())
})

it('keeps a stale item safe and requires reviewing it again after a conflict', async () => {
  performDelete = async () => { throw new ApiError('This inventory item changed on another device. Reload before deleting.', 409) }
  const { client } = showPage()
  const dialog = await openDelete()
  fireEvent.change(within(dialog).getByLabelText('Type the item name to confirm'), { target: { value: item.name } })
  fireEvent.click(within(dialog).getByRole('button', { name: 'Permanently delete' }))
  expect(await within(dialog).findByRole('alert')).toHaveTextContent('changed on another device')
  expect(within(dialog).getByRole('button', { name: 'Permanently delete' })).toBeDisabled()
  expect(client.getQueryData(['inventory-summary'])).toMatchObject({ active_items: 1 })
})

it('disables deletion if the connection goes offline after confirmation opens', async () => {
  const { rerender, page } = showPage()
  const dialog = await openDelete()
  fireEvent.change(within(dialog).getByLabelText('Type the item name to confirm'), { target: { value: item.name } })
  vi.mocked(useOnline).mockReturnValue({ online: false, lastSyncAt: '' })
  rerender(page())
  expect(screen.getByRole('button', { name: 'Permanently delete' })).toBeDisabled()
  expect(apiFetch).not.toHaveBeenCalledWith(expect.anything(), expect.objectContaining({ method: 'DELETE' }))
})
