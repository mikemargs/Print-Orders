import { fireEvent, render, screen } from '@testing-library/react'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { MemoryRouter, Route, Routes } from 'react-router-dom'
import { expect, it, vi } from 'vitest'
import { apiFetch } from '../../api/http'
import { useSession } from '../../auth/SessionContext'
import { useOnline } from '../../offline/OnlineState'
import { issueSession } from '../issues/testFixtures'
import { CustomerEditor } from './CustomerEditor'

vi.mock('../../api/http',async original=>({...await original<typeof import('../../api/http')>(),apiFetch:vi.fn()}))
vi.mock('../../auth/SessionContext',()=>({useSession:vi.fn()}))
vi.mock('../../offline/OnlineState',()=>({useOnline:vi.fn()}))
vi.mock('../../offline/db',()=>({cacheCustomers:vi.fn(),cachedCustomer:vi.fn()}))

it('creates a customer without any personal data entry or user-supplied ID',async()=>{
  vi.mocked(useSession).mockReturnValue({session:issueSession,loading:false,refresh:vi.fn(),setSession:vi.fn(),switchLocation:vi.fn(),logout:vi.fn()})
  vi.mocked(useOnline).mockReturnValue({online:true,lastSyncAt:''})
  vi.mocked(apiFetch).mockImplementation(async(_url,options)=>{
    expect(options?.method).toBe('POST')
    expect(JSON.parse(String(options?.body))).toEqual({tax_exempt:false})
    return {id:'server-assigned-id',version:1,tax_exempt:false,is_deleted:false,updated_at:'',updated_by:'e'}
  })
  render(<QueryClientProvider client={new QueryClient()}><MemoryRouter initialEntries={['/customers/new']}><Routes><Route path='/customers/new' element={<CustomerEditor/>}/><Route path='/customers/:id' element={<p>Customer created</p>}/></Routes></MemoryRouter></QueryClientProvider>)
  expect(screen.queryAllByRole('textbox')).toHaveLength(0)
  expect(screen.getByText(/automatically assigned/i)).toBeInTheDocument()
  fireEvent.click(screen.getByRole('button',{name:'Create customer'}))
  expect(await screen.findByText('Customer created')).toBeInTheDocument()
})
