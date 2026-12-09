import { beforeEach, describe, expect, it } from 'vitest'
import Dexie from 'dexie'
import type { WorkOrder } from '../api/types'
import { cacheCustomers, cachedCustomers, cacheOrders, clearOfflineCache, offlineDB } from './db'

const order=(i:number):WorkOrder=>({id:`o-${i}`,version:1,customer_id:'c',location_id:'l',order_number:`WO-${i}`,status:'New',priority:'Normal',received_date:'2026-10-03',due_date:'',assigned_to:'',delivery_method:'Pickup',po_number:'',description:'',artwork_path:'',production_notes:'',tax_rate:0,deposit:0,discount:0,discount_mode:'amount',discount_percent:0,subtotal:1,total:1,balance:1,items:[{item_name:'Item',quantity:1,unit_price:1}],updated_at:new Date(2026,0,1,0,0,i%60).toISOString(),updated_by:'e',is_deleted:false})

describe('offline cache',()=>{
  beforeEach(async()=>clearOfflineCache())
  it('erases old customer and order caches when the database upgrades',async()=>{
    await offlineDB.delete()
    const legacy=new Dexie('PrintOrderManagerWeb')
    legacy.version(1).stores({customers:'id,cached_at',orders:'id,cached_at',meta:'key'})
    await legacy.open()
    await legacy.table('customers').put({id:'private-c',value:{company:'Private company',phone:'555-1234'},cached_at:''})
    await legacy.table('orders').put({id:'private-o',value:{customer_notes:'Private note'},cached_at:''})
    legacy.close()
    await offlineDB.open()
    expect(await offlineDB.customers.count()).toBe(0)
    expect(await offlineDB.orders.count()).toBe(0)
  })
  it('discards personal fields even if an older response reaches the cache',async()=>{
    await cacheCustomers([{id:'c',version:1,is_deleted:false,tax_exempt:false,updated_at:'2026-12-09T12:00:00Z',updated_by:'e',company:'Private business',phone:'555-1234',notes:'Private note'} as never])
    expect(await cachedCustomers()).toEqual([{id:'c',version:1,is_deleted:false,tax_exempt:false,updated_at:'2026-12-09T12:00:00Z',updated_by:'e'}])
    expect(JSON.stringify(await offlineDB.customers.toArray())).not.toContain('Private')
  })
  it('bounds cached work orders to the newest 1000 rows',async()=>{
    await cacheOrders(Array.from({length:1005},(_,i)=>order(i)))
    expect(await offlineDB.orders.count()).toBe(1000)
  })
})
