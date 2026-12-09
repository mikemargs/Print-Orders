import { useMutation, useQueryClient } from '@tanstack/react-query'
import { apiFetch } from '../../api/http'
import type { WorkOrder } from '../../api/types'
import { useSession } from '../../auth/SessionContext'
import { useOnline } from '../../offline/OnlineState'
import { cacheOrders } from '../../offline/db'

export function CompleteOrderButton({ order, onCompleted }: { order: WorkOrder; onCompleted?: (order: WorkOrder) => void }) {
  const { session } = useSession()
  const { online } = useOnline()
  const client = useQueryClient()
  const canWrite = session?.employee.role === 'admin' || session?.location.id === order.location_id
  const mutation = useMutation({
    mutationFn: () => apiFetch<WorkOrder>(`/api/orders/${order.id}`, {
      method: 'PATCH', body: JSON.stringify({ version: order.version, status: 'Completed' }),
    }),
    retry: false,
    onSuccess: async saved => {
      onCompleted?.(saved)
      await cacheOrders([saved])
      await Promise.all(['orders', 'customer-profile-counts', 'customer-profile-orders', 'ticket-order'].map(key => client.invalidateQueries({ queryKey: [key] })))
    },
  })
  if (order.is_deleted || ['Completed', 'Cancelled'].includes(order.status)) return null
  return <div>
    <button type='button' disabled={!online || !canWrite || mutation.isPending}
      title={!canWrite ? 'Switch to this store to complete the order' : undefined}
      onClick={() => { if (online && canWrite && !mutation.isPending) mutation.mutate() }}>
      {mutation.isPending ? 'Completing…' : 'Mark as Completed'}
    </button>
    {mutation.error && <p role='alert' className='error'>{mutation.error.message} Refresh the order before trying again.</p>}
  </div>
}
