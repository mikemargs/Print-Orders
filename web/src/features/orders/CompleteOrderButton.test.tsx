import { fireEvent, render, screen } from '@testing-library/react'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { beforeEach, expect, it, vi } from 'vitest'
import { apiFetch } from '../../api/http'
import type { WorkOrder } from '../../api/types'
import { useOnline } from '../../offline/OnlineState'
import { useSession } from '../../auth/SessionContext'
import { issueSession } from '../issues/testFixtures'
import { CompleteOrderButton } from './CompleteOrderButton'

vi.mock('../../api/http',()=>({apiFetch:vi.fn()}))
vi.mock('../../auth/SessionContext',()=>({useSession:vi.fn()}))
vi.mock('../../offline/OnlineState',()=>({useOnline:vi.fn()}))
vi.mock('../../offline/db',()=>({cacheOrders:vi.fn()}))
const order: WorkOrder={id:'o',version:4,customer_id:'c',location_id:'l',order_number:'WO-1',status:'New',priority:'Normal',received_date:'2026-12-09',due_date:'',assigned_to:'',delivery_method:'Pickup',po_number:'',description:'Poster',artwork_path:'',production_notes:'',tax_rate:0,deposit:4,discount:0,discount_mode:'amount',discount_percent:0,subtotal:10,total:10,balance:6,items:[],updated_at:'',updated_by:'e',is_deleted:false}
beforeEach(()=>{
  vi.clearAllMocks()
  vi.mocked(useOnline).mockReturnValue({online:true,lastSyncAt:''})
  vi.mocked(useSession).mockReturnValue({session:issueSession,loading:false,refresh:vi.fn(),setSession:vi.fn(),switchLocation:vi.fn(),logout:vi.fn()})
})
function mount(row=order){return render(<QueryClientProvider client={new QueryClient()}><CompleteOrderButton order={row}/></QueryClientProvider>)}

it.each(['Completed','Cancelled'])('offers no completion action for %s orders',status=>{
  mount({...order,status})
  expect(screen.queryByRole('button',{name:'Mark as Completed'})).not.toBeInTheDocument()
})
it('prevents offline completion',()=>{
  vi.mocked(useOnline).mockReturnValue({online:false,lastSyncAt:''})
  mount()
  fireEvent.click(screen.getByRole('button',{name:'Mark as Completed'}))
  expect(screen.getByRole('button',{name:'Mark as Completed'})).toBeDisabled()
  expect(apiFetch).not.toHaveBeenCalled()
})
it('requires employees to switch to the order store',()=>{
  vi.mocked(useSession).mockReturnValue({session:{...issueSession,employee:{...issueSession.employee,role:'employee'},location:{...issueSession.location,id:'other'}},loading:false,refresh:vi.fn(),setSession:vi.fn(),switchLocation:vi.fn(),logout:vi.fn()})
  mount()
  expect(screen.getByRole('button',{name:'Mark as Completed'})).toBeDisabled()
})
it('reports a version conflict without showing completion',async()=>{
  vi.mocked(apiFetch).mockRejectedValue(new Error('This order changed on another device'))
  mount()
  fireEvent.click(screen.getByRole('button',{name:'Mark as Completed'}))
  expect(await screen.findByRole('alert')).toHaveTextContent('changed on another device')
  expect(screen.getByRole('button',{name:'Mark as Completed'})).toBeEnabled()
})
