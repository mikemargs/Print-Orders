import { useEffect, useRef, useState } from 'react'
import { ApiError } from '../../api/http'
import type { InventoryItemRecord } from '../../api/types'

export function InventoryDeleteDialog({ item, online, pending, error, onCancel, onDelete }: {
  item: InventoryItemRecord
  online: boolean
  pending: boolean
  error: Error | null
  onCancel: () => void
  onDelete: () => void
}) {
  const dialog = useRef<HTMLDialogElement>(null)
  const cancelButton = useRef<HTMLButtonElement>(null)
  const [confirmation, setConfirmation] = useState('')
  const needsReview = error instanceof ApiError && [404, 409].includes(error.status)
  const canDelete = online && !pending && !needsReview && confirmation === item.name

  useEffect(() => {
    const element = dialog.current!
    const previousFocus = document.activeElement
    // The open fallback also supports environments without native dialog APIs.
    if (element.showModal) element.showModal()
    else element.setAttribute('open', '')
    cancelButton.current?.focus()
    return () => {
      element.close?.()
      if (previousFocus instanceof HTMLElement && previousFocus.isConnected) previousFocus.focus()
    }
  }, [])

  return <dialog ref={dialog} className='inventory-delete-dialog' aria-labelledby='inventory-delete-title'
    aria-describedby='inventory-delete-warning' onCancel={event => { event.preventDefault(); if (!pending) onCancel() }}>
    <form className='form-stack' onSubmit={event => { event.preventDefault(); if (canDelete) onDelete() }}>
      <h2 id='inventory-delete-title'>Permanently delete inventory item?</h2>
      <p><strong>{item.name}</strong><br />{item.store ? `${item.store.name} #${item.store.store_number}` : 'Selected store'}
        {item.sku && <> · SKU: {item.sku}</>}<br />Current stock: {item.quantity} {item.unit}</p>
      <p id='inventory-delete-warning'>This permanently removes this item and all of its stock adjustment history from this store. This cannot be undone. Shared catalog products and other stores’ inventory will be kept.</p>
      <label>Type the item name to confirm
        <input value={confirmation} onChange={event => setConfirmation(event.target.value)} autoComplete='off' disabled={pending} />
      </label>
      {!online && <p className='error'>Reconnect to delete this item.</p>}
      {error && <p role='alert' className='error'>{error.message}{needsReview && ' Cancel and review the refreshed inventory before trying again.'}</p>}
      <div className='form-actions'>
        <button ref={cancelButton} type='button' className='secondary' disabled={pending} onClick={onCancel}>Cancel</button>
        <button className='danger-button' disabled={!canDelete}>{pending ? 'Deleting…' : 'Permanently delete'}</button>
      </div>
    </form>
  </dialog>
}
