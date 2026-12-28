# Print Order Manager — Multi-Store Edition

A multi-store print-order system with a Windows desktop client and an installable React browser/PWA, both backed by one central database. The included deployment is preconfigured for:

- Sayville — Store #5127
- Selden — Store #5345
- Mt. Sinai — Store #3167

The desktop program keeps a local cache, so staff can continue creating customers and work orders during temporary internet outages. Changes automatically synchronize after connectivity returns.

## Included capabilities

- Live customer and print-order synchronization across all three stores
- Offline order entry with a visible pending-change count
- Safe retrying: each upload has a unique operation ID and cannot be applied twice
- Version-based conflict protection and a review screen
- One shared company connection plus individual employee PINs
- Employee, Supervisor, and Administrator roles
- Store assignments for employees
- Store-specific and company-wide reports
- Multiple line items, print specifications, pricing, tax, discount, deposit, and balance
- Production statuses, priorities, deadlines, employee assignment, and artwork path
- Printable work tickets that can be saved as PDF
- Legacy import from the original single-computer edition
- PostgreSQL production database, HTTPS gateway, health endpoint, and backup script
- Windows EXE and installer build files
- Responsive browser/PWA for desktop, tablet, and phone
- Read-only browser outage mode using a bounded IndexedDB cache
- Private resumable artwork uploads to Supabase Storage
- Secure HttpOnly browser sessions with CSRF protection
- Store-routed internal email notifications for newly created work orders and Customer Issues

## Project layout

| Folder | Purpose |
| --- | --- |
| `client` | Windows desktop program, local cache, offline queue, and synchronization engine |
| `server` | Secure API, browser/desktop authentication, synchronization, reporting, migrations, and database models |
| `web` | React/TypeScript installable PWA and read-only offline cache |
| `installer` | Inno Setup definition for a normal Windows installer |
| `tests` | Local-store and end-to-end API tests |
| `.github/workflows` | Application CI plus automated Windows installer build |

## Important deployment requirement

Every store installs the Windows client, but the central server must first be deployed to an internet-accessible computer or cloud service. The server URL must use HTTPS in production. Do not copy a SQLite database into Dropbox, OneDrive, Google Drive, or a shared network folder for simultaneous use.

See [DEPLOYMENT_GUIDE.md](DEPLOYMENT_GUIDE.md) for the complete setup sequence.

## Quick local demonstration

This starts the central server on one computer for testing:

1. Install Docker Desktop.
2. Copy `server/.env.example` to `.env` in this top-level folder.
3. Replace every placeholder password and secret in `.env`.
4. For a local HTTP test set `APP_ENV=development`, `WEB_COOKIE_SECURE=false`, `STORAGE_BACKEND=fake`, and leave `SITE_ADDRESS=http://localhost`.
5. Run `docker compose up -d --build` from this folder.
6. Open `http://localhost/api/health`; it should show `"status":"ok"`.
7. On the same computer, open `client` and double-click `run_client.bat`.
8. Use `http://localhost` as the server address, then enter the company code/password from `.env`.

`run_client.bat` creates an isolated Python environment on first use. For employee computers, build the EXE or installer instead.

## Run tests

With the server development dependencies installed:

```text
python -m pip install -r server/requirements.txt requests httpx
python -m unittest discover -s tests -v
```

Frontend checks run from `web/` after installing Node 22 dependencies:

```text
npm install
npm test
npm run typecheck
npm run lint
npm run build
npm run test:e2e
```

## Data locations

- Central production records: Supabase PostgreSQL in the recommended cloud deployment (or the Docker PostgreSQL volume when self-hosting)
- Windows offline cache: `%LOCALAPPDATA%\PrintOrderManagerMultiStore\multistore_cache.db`
- Windows connection settings: `%LOCALAPPDATA%\PrintOrderManagerMultiStore\client_config.json`

The local cache is not the authoritative backup. Back up the central PostgreSQL database as described in `SECURITY_AND_BACKUPS.md`.


## Inventory deletion

Administrators can permanently delete an item from **Inventory & Equipment → Inventory**
using its **Delete** action. Confirm the store, quantity, and item name, then type the
exact item name to enable **Permanently delete**. This removes the selected item and
all of its stock adjustment history. Shared catalog products and other stores’ items
are preserved. Deletion requires an online connection and cannot be undone.

Employees and supervisors cannot delete inventory items; this restriction is enforced
by the API as well as the browser. If the item changes before deletion, cancel the
confirmation and review the refreshed item before trying again.

## End of Day

**End of Day** reproduces the closing worksheet with CMS shipment counts,
packages received (including an **Other** row), task initials (including separate AM/PM air tracking), four
supplies rows, three registers' cash/check deposits, deposit totals, the deposit
responsible person, additional-item counts, and sales totals. **Total Cash Deposit**
adds the three register cash amounts, **Total Check Deposit** adds the three register
check amounts, and **Deposit Total** adds those cash and check totals. The sales
**Final Total** adds Register 1, Register 2, and Register 3 sales. These totals are
read only, update as register amounts are changed or cleared, and are recalculated
on save using exact cents.
The CMS table ends with a read-only **Total for UPS Pickup** row that adds the five
UPS shipment rows separately for Mon–Fri, Saturday, and Sunday. **High Values** and
**Post Office Shipments** are recorded separately and excluded from this total.
These totals are calculated from saved entries when reopening or printing.
Older reports show blank Other package
cells until entries are added; opening a report does not rewrite its archived data.
Other entries and totals remain manual. Blank cells remain distinct from zero;
each calculated total is blank until at least one of its register amounts is entered.
Previously saved reports retain their stored values until edited and saved again.

Select the store and business date, fill in the sheet, then **Save report**. One
report is saved per store/date. Reopen it with the date picker or **Saved reports**,
which supports date ranges, pagination, and a company-wide archive option. The
store title and day/date follow the selected report. The template's **Mailbox
Notices Printed** row is a manual count; it does not restore the retired Mailboxes
module. The printed scan/email reminder is preserved as a staff instruction.

Staff can edit reports for their active store; administrators can edit across
stores. Other-store and inactive-store records can be read and printed. Conflicts
preserve unsaved entries until the saved version is explicitly loaded. Saving
requires a connection; financial reports are not added to persistent offline
caching. **Print report** becomes available after saving and uses portrait
letter-size printing, with longer text wrapping inside cells. On a phone, scroll
the worksheet sideways.

Migration `0017_end_of_day_reports` adds the archive table and enforces the unique
store/date record in the database. The archive has no delete action. Authenticated
read access, CSRF-protected writes, strict field validation, and version checks
apply to the new API routes.

## Customer IDs and privacy

Customers use automatically assigned UUIDs as their permanent Customer IDs. Names,
business names, phone numbers, email addresses, addresses, and customer notes are
no longer collected or displayed. Existing customer IDs and their order/case links
are preserved. Customer tax-exemption status remains available.

Migration `0016_customer_privacy` **permanently erases existing customer details**,
customer notes on work orders, customer snapshots in sync/retry records, and the
retired Mailboxes section's forwarding details and notes. Database constraints
prevent legacy customer columns from receiving personal details again. Mailboxes
is removed from the website and its API routes are disabled.

Open saved orders have **Mark as Completed** in the order list and detail view.
New orders also offer **Save & Mark as Completed**. Completion changes the order
status without changing payment/deposit amounts and removes it from pending-order
views. Employees must use the order's store; admins can complete across stores.

See [the deployment notes](docs/releases/2026-12-09-customer-privacy.md) for the
irreversible migration, offline caches, and copies outside the active database.

## Customer Issues

The browser app includes **Customer Issues** for manually tracking complaints,
complications, calls, emails, conversations, follow-ups and resolutions across
stores. Each case belongs to a customer and store, can link to a matching print
order, and keeps an append-only history with employee attribution. Case statuses
include Open, In Progress, Waiting on Customer, Waiting on Third Party and Resolved.
Resolved cases can be reopened with a reason.

Employees can read company-wide cases and change cases in their active store.
Administrators can change cases across stores. Follow-up dates use the case store's
timezone; a date earlier than today is overdue while the case remains unresolved.
Communication occurrence time is separate from the server's recording time.

Case records require an online connection and are not saved to the browser's
persistent offline cache. Existing offline work-order viewing remains available.
Logging an email does not send an email to the customer. Separate internal staff
notifications can be sent through Resend when a new Customer Issue is created.
Resolution notes do not process a refund or alter order totals.

## Clickable summary views

Summary cards throughout the browser app open the list behind their count: product pricing and categories, work orders, inventory and equipment, checklists, shipping, tasks, customer issues, customer profiles, and reports. **Tiered pricing** lists products with more than one price tier (including inactive products, matching the summary); **Manual price** lists active products requiring a manually entered price. **Categories** lists category counts and links to each category's active products.

The selected summary view, store/customer scope, list filters, and page are stored in the URL for bookmarks, refresh, and browser Back. Use **Clear summary filter** to remove the summary condition while keeping the selected store/customer and other filters. Pages provide Previous/Next controls to reach every match. Monetary cards open the records contributing to the amount. Company-wide dashboard and report cards read across stores; existing permissions still govern edits.

Checklist totals across stores use today's date in each store's timezone; each item retains that date when completed or reset. Leave the checklist date blank for today, or choose an explicit date. Mailbox, equipment, task, issue, and shipping overdue views use their store's timezone. Work-order overdue follows the Main Dashboard's existing UTC date boundary. Only cached work-order views are available offline; their counts reflect the bounded device cache. Other operational views require a connection. Deploy the updated API and browser bundle together; this update adds no database migration or external integration.

## Admin settings and work-order defaults

Admins can open **Settings** to set the company-wide default tax rate (0–100%, up to four decimal places), work-order priority, and delivery method. These defaults apply across all stores when a new work order is opened. Employees can override them on individual orders, including an explicit 0% tax rate. Changing defaults does not recalculate existing work orders. Settings require an internet connection; employees and supervisors cannot access the Settings page or settings API.

Deployment requires `alembic upgrade head`, including migration `0014_company_settings`, before starting the updated API. Existing companies start at 0% tax, Normal priority, and Pickup delivery; an admin should configure and verify the correct tax rate before staff create new orders. Check one new order, a 0% override, and an existing order after changing the default. If another admin saved first, reload Settings before retrying a conflicting save.

## Work-order payment status

In **Edit Work Order**, use **Deposit** for a partial payment or check **Paid in full** once the remaining payment has been received, then save. Paid in full sets the balance due to $0 without changing the deposit, total, or production status. Unchecking it restores the balance calculated from total minus deposit. Payment status and balance appear in the order list, saved order, printed ticket, and cached views. A deposit covering the total also displays as paid; zero-dollar orders show no balance due.

This is manual status tracking, not payment processing, a payment transaction ledger, or refund handling. The paid flag stays set when an order is edited; uncheck it if additional payment becomes due. Existing orders start with the flag unchecked and retain their deposit-based balances. Deployment requires migration `0015_work_order_payment` (run automatically by the Docker startup). Distribute the updated desktop client before editing paid orders there so it preserves the paid flag and balance.
