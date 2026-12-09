# Customer privacy, retired Mailboxes, and order completion

## Customer identity

The existing customer primary key is now the visible Customer ID. New browser
records receive a server-generated UUID; it is immutable, unique, and searchable.
Existing IDs are retained, so work orders, issues, tasks and shipping links survive.
The directory and all selectors, profiles, printed tickets, and staff notification
customer labels use that ID. Tax-exemption status remains an operational setting.

## Irreversible migration

The normal Render startup runs Alembic before starting the updated app. Migration
`0016_customer_privacy` clears names, business names, phones, emails, addresses and
notes for every customer, including deleted customers. It also clears work-order
customer notes, customer data in sync events and processed-operation responses,
and forwarding addresses/notes in the retired Mailboxes table. IDs, versions,
order relationships, production notes and payment records are retained.

Legacy columns remain empty for schema compatibility. Database check constraints
prevent storing customer details or work-order customer notes in those columns.
The browser API rejects the removed inputs. The legacy sync service rejects
nonempty customer details rather than restoring them from an old desktop client.
Mailbox routes, screens, navigation, dashboard queues and profile integrations are
removed; historical technical rows have no active application endpoint.

The data erasure has no reverse migration. Fix a failed release by moving forward;
rolling back application code cannot recover erased information. Deployment will
apply the erasure automatically; publishing a pull request does not alter live data.

## Devices and historical copies

The updated PWA upgrades IndexedDB and clears old customer/order caches. Have each
store device load the current release while online. The current cache also strips
removed fields if an older response reaches it. Devices that never load the update,
standalone desktop databases, downloads/exports, existing backups and delivered
emails cannot be erased remotely by this migration. Handle those separately under
the organization's retention policy. Unstructured issue communications, production
notes, filenames and artwork are not automatically inspected or rewritten; review
those separately if personal information was entered there.

## Completion

Mark as Completed uses a version-checked status-only update. It is available for
saved open orders from the list and detail page, with a save-and-complete action
for new orders. It preserves prices, deposit and payment status, refreshes pending
and summary views, and respects store permissions. Offline completion is disabled.
Completed and cancelled orders do not offer the action. Conflicts show an error
and require reviewing current data rather than silently overwriting a newer order.
