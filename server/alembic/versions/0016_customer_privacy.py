"""Erase customer personal details and prevent their reintroduction.

Customer primary keys remain the permanent, automatically assigned customer IDs.
Legacy columns stay empty for schema compatibility; the database rejects personal
data in them even from an outdated client. Erased data cannot be reconstructed.
"""

import sqlalchemy as sa
from alembic import op

revision = '0016_customer_privacy'
down_revision = '0015_work_order_payment'
branch_labels = None
depends_on = None

PERSONAL_FIELDS = (
    'company', 'first_name', 'last_name', 'phone', 'email', 'address1',
    'address2', 'city', 'state', 'postal_code', 'notes',
)


def scrub(value):
    if isinstance(value, dict):
        return {key: scrub(item) for key, item in value.items() if key not in (*PERSONAL_FIELDS, 'customer_notes')}
    if isinstance(value, list):
        return [scrub(item) for item in value]
    return value


def upgrade():
    connection = op.get_bind()
    customers = sa.table('customers', *(sa.column(field, sa.Text()) for field in PERSONAL_FIELDS))
    connection.execute(customers.update().values(**dict.fromkeys(PERSONAL_FIELDS, '')))
    orders = sa.table('work_orders', sa.column('customer_notes'))
    connection.execute(orders.update().values(customer_notes=''))
    with op.batch_alter_table('work_orders') as batch:
        batch.create_check_constraint('ck_orders_no_customer_notes', "customer_notes = ''")
    # Old sync events and retry responses contain customer snapshots too.
    for table_name, key_name, payload_name in (
        ('sync_events', 'sequence', 'payload'),
        ('processed_operations', 'row_id', 'result'),
    ):
        table = sa.table(table_name, sa.column(key_name), sa.column(payload_name, sa.JSON()))
        rows = connection.execute(sa.select(table.c[key_name], table.c[payload_name]))
        for key, payload in rows:
            cleaned = scrub(payload)
            if isinstance(cleaned, dict) and cleaned.get('entity_type') == 'customer':
                cleaned['message'] = ''
            if cleaned != payload:
                connection.execute(table.update().where(table.c[key_name] == key).values({payload_name: cleaned}))
    # The retired Mailboxes section also held customer forwarding details.
    mailboxes = sa.table('mailboxes', sa.column('forwarding_address'), sa.column('notes'))
    connection.execute(mailboxes.update().values(forwarding_address='', notes=''))
    with op.batch_alter_table('customers') as batch:
        batch.create_check_constraint('ck_customers_no_personal_details', ' AND '.join(f"{field} = ''" for field in PERSONAL_FIELDS))


def downgrade():
    raise RuntimeError('Customer personal-data erasure is irreversible. Deploy a forward migration instead.')
