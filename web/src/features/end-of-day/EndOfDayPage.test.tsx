import { act, fireEvent, render, screen, waitFor } from '@testing-library/react'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { MemoryRouter } from 'react-router-dom'
import { afterEach, beforeEach, expect, it, vi } from 'vitest'
import App from '../../App'
import { ApiError, apiFetch } from '../../api/http'
import { useSession } from '../../auth/SessionContext'
import { useOnline } from '../../offline/OnlineState'
import { issueSession } from '../issues/testFixtures'

vi.mock('../../api/http',async original=>({...await original<typeof import('../../api/http')>(),apiFetch:vi.fn()}))
vi.mock('../../auth/SessionContext',()=>({useSession:vi.fn()}))
vi.mock('../../offline/OnlineState',()=>({useOnline:vi.fn()}))
vi.mock('../dashboard/DashboardPage',()=>({DashboardPage:()=>null}))

const store={id:'l2',name:'Selden',store_number:'5345',timezone:'America/New_York',active:true}
const blankData=()=>({
  cms:Object.fromEntries(['ups_ground','ups_air','ups_three_day','ups_dropoffs','amazon_consolidated','high_values','post_office'].map(key=>[key,{mon_fri:null,sat:null,sun:null}])),
  packages:Object.fromEntries(['ups','amazon','post_office','fed_ex','other'].map(key=>[key,{mon_fri:null,sat:null,sun:null}])),
  tasks:{garbage_removal:'',sanitize_counters:'',air_tracking_am:'',air_tracking_pm:'',access_point_returns:'',clean_floors:'',amazon_bags:'',rfid_printers:'',retail_rack:''},
  supplies:Array.from({length:4},()=>({item:'',quantity:''})),
  register_deposits:Array.from({length:3},()=>({cash:null,checks:null})),
  deposit:{cash:null,checks:null,total:null},person_responsible:'',
  additional:{cash_bags:null,coin_bags:null,stamp_books:null,mailbox_notices:null},
  sales:{register_1:null,register_2:null,register_3:null,final_total:null},
})
const record=(date='2026-12-09')=>({id:`report-${date}`,location_id:'l2',report_date:date,version:1,data:blankData(),store,created_by:'e',updated_by:'e',updated_by_name:'Nick',created_at:'2026-12-09T20:00:00Z',updated_at:'2026-12-09T20:00:00Z'})
let reports:ReturnType<typeof record>[]
let saveError:Error|null
afterEach(()=>vi.useRealTimers())
beforeEach(()=>{
  vi.clearAllMocks()
  reports=[];saveError=null
  vi.mocked(useSession).mockReturnValue({session:issueSession,loading:false,refresh:vi.fn(),setSession:vi.fn(),switchLocation:vi.fn(),logout:vi.fn()})
  vi.mocked(useOnline).mockReturnValue({online:true,lastSyncAt:''})
  vi.mocked(apiFetch).mockImplementation(async(path,options)=>{
    if(path.startsWith('/api/end-of-day?'))return {reports:reports.map(row=>Object.fromEntries(Object.entries(row).filter(([key])=>key!=='data'))),total:reports.length}
    if(path.startsWith('/api/end-of-day/l2/')){
      const date=path.split('/').pop()!
      const previous=reports.find(row=>row.report_date===date)
      if(options?.method==='PUT'){
        if(saveError)throw saveError
        const body=JSON.parse(String(options.body))
        const saved={...record(date),data:body.data,version:(previous?.version??0)+1}
        reports=[saved,...reports.filter(row=>row.report_date!==date)]
        return saved
      }
      return {report:previous??null,store}
    }
    throw new Error(path)
  })
})
function mount(path='/end-of-day?location_id=l2&date=2026-12-09'){
  const client=new QueryClient({defaultOptions:{queries:{retry:false},mutations:{retry:false}}})
  const page=()=> <QueryClientProvider client={client}><MemoryRouter initialEntries={[path]}><App/></MemoryRouter></QueryClientProvider>
  return {page,...render(page())}
}

it('opens the section with the reference rows and saves blank cells separately from zero',async()=>{
  mount()
  expect(await screen.findByRole('link',{name:'End of Day'})).toBeInTheDocument()
  const ground=await screen.findByLabelText('Total UPS Ground Shipments — Mon-Fri')
  expect(ground).toHaveValue(null)
  for(const text of ['CMS End Of Day Report','Packages Received','Every Day Tasks','Supplies Needed','POS End of Day Totals','Additional Items','Sales Totals'])expect(screen.getByText(text)).toBeInTheDocument()
  fireEvent.change(ground,{target:{value:'12'}})
  fireEvent.change(screen.getByLabelText('Total UPS Ground Shipments — Sat'),{target:{value:'0'}})
  fireEvent.change(screen.getByLabelText('Register 1 Total Deposit Cash'),{target:{value:'125.25'}})
  fireEvent.change(screen.getByLabelText('Air Tracking AM initials'),{target:{value:'NK'}})
  fireEvent.change(screen.getByLabelText('Supplies Needed item 1'),{target:{value:'Tape'}})
  fireEvent.click(screen.getByRole('button',{name:'Save report'}))
  expect(await screen.findByRole('status')).toHaveTextContent('Report saved')
  expect(reports[0].data.cms.ups_ground).toEqual({mon_fri:12,sat:0,sun:null})
  expect(reports[0].data.register_deposits[0].cash).toBe('125.25')
  expect(screen.getByRole('button',{name:'Print report'})).toBeEnabled()
  expect(screen.getByRole('button',{name:'Open report 2026-12-09 Selden #5345'})).toBeInTheDocument()
})

it('adds only UPS pickup rows into the named column totals and ignores High Values and Post Office Shipments',async()=>{
  mount()
  const weekday=await screen.findByLabelText('Total for UPS Pickup — Mon-Fri')
  const saturday=screen.getByLabelText('Total for UPS Pickup — Sat')
  const sunday=screen.getByLabelText('Total for UPS Pickup — Sun')
  expect(screen.getByRole('rowheader',{name:'Total for UPS Pickup'})).toBeInTheDocument()
  for(const total of [weekday,saturday,sunday]){
    expect(total).toHaveProperty('readOnly',true)
    expect(total).toHaveValue(null)
  }
  const labels=['Total UPS Ground Shipments','Total UPS AIR Shipments','Total 3 Day Shipments','Total UPS Drop Offs','Total Amazon Shipments Consolidated','High Values','Post Office Shipments']
  for(const [index,label] of labels.entries()){
    fireEvent.change(screen.getByLabelText(`${label} — Mon-Fri`),{target:{value:String(index+1)}})
    fireEvent.change(screen.getByLabelText(`${label} — Sat`),{target:{value:String((index+1)*2)}})
  }
  fireEvent.change(screen.getByLabelText('High Values — Sun'),{target:{value:'17'}})
  fireEvent.change(screen.getByLabelText('Post Office Shipments — Sun'),{target:{value:'19'}})
  expect(weekday).toHaveValue(15)
  expect(saturday).toHaveValue(30)
  expect(sunday).toHaveValue(null)
  fireEvent.change(screen.getByLabelText('Total UPS Ground Shipments — Sun'),{target:{value:'0'}})
  expect(sunday).toHaveValue(0)
  fireEvent.change(screen.getByLabelText('High Values — Mon-Fri'),{target:{value:'600'}})
  fireEvent.change(screen.getByLabelText('Post Office Shipments — Mon-Fri'),{target:{value:''}})
  expect(weekday).toHaveValue(15)
  fireEvent.change(screen.getByLabelText('Total UPS Ground Shipments — Mon-Fri'),{target:{value:'10'}})
  expect(weekday).toHaveValue(24)
  fireEvent.change(screen.getByLabelText('Total UPS AIR Shipments — Mon-Fri'),{target:{value:''}})
  expect(weekday).toHaveValue(22)
  for(const label of labels)fireEvent.change(screen.getByLabelText(`${label} — Mon-Fri`),{target:{value:''}})
  expect(weekday).toHaveValue(null)
  expect(saturday).toHaveValue(30)
})

it('saves and reopens Other package counts with CMS column totals',async()=>{
  const view=mount()
  const other=await screen.findByLabelText('Other — Mon-Fri')
  fireEvent.change(other,{target:{value:'5'}})
  fireEvent.change(screen.getByLabelText('Other — Sat'),{target:{value:'0'}})
  fireEvent.change(screen.getByLabelText('Total UPS Ground Shipments — Mon-Fri'),{target:{value:'7'}})
  fireEvent.change(screen.getByLabelText('Total UPS AIR Shipments — Mon-Fri'),{target:{value:'3'}})
  fireEvent.change(screen.getByLabelText('High Values — Mon-Fri'),{target:{value:'25'}})
  fireEvent.change(screen.getByLabelText('Post Office Shipments — Mon-Fri'),{target:{value:'50'}})
  fireEvent.click(screen.getByRole('button',{name:'Save report'}))
  await screen.findByRole('status')
  expect(reports[0].data.packages.other).toEqual({mon_fri:5,sat:0,sun:null})
  view.unmount()
  mount()
  expect(await screen.findByLabelText('Other — Mon-Fri')).toHaveValue(5)
  expect(screen.getByLabelText('Other — Sat')).toHaveValue(0)
  expect(screen.getByLabelText('Other — Sun')).toHaveValue(null)
  expect(screen.getByLabelText('Total for UPS Pickup — Mon-Fri')).toHaveValue(10)
  expect(screen.getByLabelText('High Values — Mon-Fri')).toHaveValue(25)
  expect(screen.getByLabelText('Post Office Shipments — Mon-Fri')).toHaveValue(50)
})

it('automatically adds register cash with exact cents and updates when amounts are changed or cleared',async()=>{
  mount()
  const total=await screen.findByLabelText('Total Cash Deposit')
  expect(total).toHaveProperty('readOnly',true)
  expect(total).toHaveValue(null)
  const cash=(register:number)=>screen.getByLabelText(`Register ${register} Total Deposit Cash`)
  fireEvent.change(cash(1),{target:{value:'0.10'}})
  fireEvent.change(cash(2),{target:{value:'0.20'}})
  fireEvent.change(cash(3),{target:{value:'0.03'}})
  expect(total).toHaveValue(0.33)
  fireEvent.change(cash(2),{target:{value:'1.29'}})
  expect(total).toHaveValue(1.42)
  fireEvent.change(cash(1),{target:{value:''}})
  expect(total).toHaveValue(1.32)
  fireEvent.change(cash(3),{target:{value:'0'}})
  fireEvent.change(cash(2),{target:{value:''}})
  expect(total).toHaveValue(0)
  fireEvent.change(cash(3),{target:{value:''}})
  expect(total).toHaveValue(null)
})

it('updates check and combined deposit totals with exact cents, cleared amounts, and explicit zeros',async()=>{
  mount()
  const checks=await screen.findByLabelText('Total Check Deposit')
  const total=screen.getByLabelText('Deposit Total')
  for(const field of [checks,total]){
    expect(field).toHaveProperty('readOnly',true)
    expect(field).toHaveValue(null)
  }
  const registerChecks=(index:number)=>screen.getByLabelText(`Register ${index} Total Deposit Checks`)
  for(const [index,value] of ['0.10','0.20','0.03'].entries()){
    fireEvent.change(registerChecks(index+1),{target:{value}})
  }
  expect(checks).toHaveValue(0.33)
  expect(total).toHaveValue(0.33)
  const cash=screen.getByLabelText('Register 2 Total Deposit Cash')
  fireEvent.change(cash,{target:{value:'1.29'}})
  expect(total).toHaveValue(1.62)
  fireEvent.change(registerChecks(1),{target:{value:'0.01'}})
  expect(checks).toHaveValue(0.24)
  expect(total).toHaveValue(1.53)
  fireEvent.change(registerChecks(2),{target:{value:''}})
  expect(checks).toHaveValue(0.04)
  expect(total).toHaveValue(1.33)
  for(const index of [1,3])fireEvent.change(registerChecks(index),{target:{value:''}})
  expect(checks).toHaveValue(null)
  expect(total).toHaveValue(1.29)
  fireEvent.change(cash,{target:{value:''}})
  expect(total).toHaveValue(null)
  fireEvent.change(registerChecks(3),{target:{value:'0'}})
  expect(checks).toHaveValue(0)
  expect(total).toHaveValue(0)
})

it('saves and reopens all calculated deposit totals from the register amounts',async()=>{
  const view=mount()
  await screen.findByLabelText('Total Cash Deposit')
  for(const [index,value] of ['100.25','10.00','5.00'].entries()){
    fireEvent.change(screen.getByLabelText(`Register ${index+1} Total Deposit Cash`),{target:{value}})
  }
  for(const [index,value] of ['20.10','4.20','1.45'].entries()){
    fireEvent.change(screen.getByLabelText(`Register ${index+1} Total Deposit Checks`),{target:{value}})
  }
  fireEvent.click(screen.getByRole('button',{name:'Save report'}))
  await screen.findByRole('status')
  expect(reports[0].data.deposit).toEqual({cash:'115.25',checks:'25.75',total:'141.00'})
  view.unmount()
  mount()
  expect(await screen.findByLabelText('Total Cash Deposit')).toHaveValue(115.25)
  expect(screen.getByLabelText('Total Check Deposit')).toHaveValue(25.75)
  expect(screen.getByLabelText('Deposit Total')).toHaveValue(141)
})

it('automatically adds register sales and updates exact cents when amounts change or are cleared',async()=>{
  mount()
  const total=await screen.findByLabelText('Final Total sales total')
  expect(total).toHaveProperty('readOnly',true)
  expect(total).toHaveValue(null)
  const sales=(register:number)=>screen.getByLabelText(`Register ${register} sales total`)
  fireEvent.change(sales(1),{target:{value:'0.10'}})
  fireEvent.change(sales(2),{target:{value:'0.20'}})
  fireEvent.change(sales(3),{target:{value:'0.03'}})
  expect(total).toHaveValue(0.33)
  fireEvent.change(sales(2),{target:{value:'1.29'}})
  expect(total).toHaveValue(1.42)
  fireEvent.change(sales(1),{target:{value:''}})
  expect(total).toHaveValue(1.32)
  fireEvent.change(sales(3),{target:{value:'0'}})
  fireEvent.change(sales(2),{target:{value:''}})
  expect(total).toHaveValue(0)
  fireEvent.change(sales(3),{target:{value:''}})
  expect(total).toHaveValue(null)
})

it('saves and reopens the combined sales total separately from cash deposits',async()=>{
  const view=mount()
  await screen.findByLabelText('Final Total sales total')
  fireEvent.change(screen.getByLabelText('Register 1 Total Deposit Cash'),{target:{value:'10.00'}})
  for(const [index,value] of ['350.25','25.50','100.00'].entries()){
    fireEvent.change(screen.getByLabelText(`Register ${index+1} sales total`),{target:{value}})
  }
  fireEvent.click(screen.getByRole('button',{name:'Save report'}))
  await screen.findByRole('status')
  expect(reports[0].data.sales).toEqual({register_1:'350.25',register_2:'25.50',register_3:'100.00',final_total:'475.75'})
  expect(reports[0].data.deposit.cash).toBe('10.00')
  view.unmount()
  mount()
  expect(await screen.findByLabelText('Final Total sales total')).toHaveValue(475.75)
})

it('preserves an unsaved report on conflict until the saved version is explicitly loaded',async()=>{
  reports=[record()]
  const latest={...record(),version:2,data:{...blankData(),person_responsible:'Updated staff'}}
  saveError=new ApiError('This report changed on another device',409,latest)
  mount()
  const input=await screen.findByLabelText('Person Responsible for Deposit')
  fireEvent.change(input,{target:{value:'My unsaved entry'}})
  fireEvent.click(screen.getByRole('button',{name:'Save report'}))
  expect(await screen.findByRole('alert')).toHaveTextContent('changed on another device')
  expect(input).toHaveValue('My unsaved entry')
  fireEvent.click(screen.getByRole('button',{name:'Load saved version'}))
  expect(input).toHaveValue('Updated staff')
})

it('keeps entries while offline and disables saving',async()=>{
  const {rerender,page}=mount()
  const input=await screen.findByLabelText('Person Responsible for Deposit')
  fireEvent.change(input,{target:{value:'NK'}})
  vi.mocked(useOnline).mockReturnValue({online:false,lastSyncAt:''})
  rerender(page())
  expect(input).toHaveValue('NK')
  expect(screen.getByRole('button',{name:'Save report'})).toBeDisabled()
  expect(input).toBeDisabled()
})

it('keeps the selected business date when a closing report is saved after midnight',async()=>{
  vi.useFakeTimers({toFake:['Date']})
  vi.setSystemTime(new Date('2026-12-10T04:59:00Z'))
  const {page,rerender}=mount('/end-of-day?location_id=l2')
  const input=await screen.findByLabelText('Person Responsible for Deposit')
  fireEvent.change(input,{target:{value:'Closing staff'}})
  vi.setSystemTime(new Date('2026-12-10T05:01:00Z'))
  rerender(page())
  expect(screen.getByLabelText('Report date')).toHaveValue('2026-12-09')
  expect(input).toHaveValue('Closing staff')
  fireEvent.click(screen.getByRole('button',{name:'Save report'}))
  await screen.findByRole('status')
  expect(reports[0].report_date).toBe('2026-12-09')
})

it('keeps the report date and store fixed until a pending save finishes',async()=>{
  const original=vi.mocked(apiFetch).getMockImplementation()!
  let finish!:(value:ReturnType<typeof record>)=>void
  vi.mocked(apiFetch).mockImplementation((path,options)=>options?.method==='PUT'?new Promise(resolve=>{finish=resolve}):original(path,options))
  mount()
  await screen.findByLabelText('Person Responsible for Deposit')
  fireEvent.click(screen.getByRole('button',{name:'Save report'}))
  expect(await screen.findByRole('button',{name:'Saving…'})).toBeDisabled()
  expect(screen.getByLabelText('Report date')).toBeDisabled()
  expect(screen.getByLabelText('Report store')).toBeDisabled()
  await act(async()=>finish(record()))
  expect(screen.getByLabelText('Report date')).toBeEnabled()
})

it('allows other-store reading but requires staff to switch stores before editing',async()=>{
  vi.mocked(useSession).mockReturnValue({session:{...issueSession,employee:{...issueSession.employee,role:'employee'}},loading:false,refresh:vi.fn(),setSession:vi.fn(),switchLocation:vi.fn(),logout:vi.fn()})
  reports=[record()]
  mount()
  expect(await screen.findByLabelText('Person Responsible for Deposit')).toBeDisabled()
  expect(screen.getByRole('button',{name:'Save report'})).toBeDisabled()
  expect(screen.getByRole('button',{name:'Print report'})).toBeEnabled()
})

it('opens historical reports and guards unsaved entries when the date changes',async()=>{
  const old=record('2026-12-08');old.data.person_responsible='Prior day staff'
  reports=[old]
  const confirm=vi.spyOn(window,'confirm').mockReturnValue(false)
  mount()
  const input=await screen.findByLabelText('Person Responsible for Deposit')
  fireEvent.change(input,{target:{value:'Unsaved'}})
  fireEvent.click(screen.getByRole('button',{name:'Open report 2026-12-08 Selden #5345'}))
  expect(input).toHaveValue('Unsaved')
  confirm.mockReturnValue(true)
  fireEvent.click(screen.getByRole('button',{name:'Open report 2026-12-08 Selden #5345'}))
  await waitFor(()=>expect(screen.getByLabelText('Person Responsible for Deposit')).toHaveValue('Prior day staff'))
  confirm.mockRestore()
})
