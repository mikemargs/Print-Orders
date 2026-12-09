export function customerLabel(customer?: { id: string } | null) {
  return customer?.id ? `Customer ${customer.id}` : 'Customer unavailable'
}
