"""Save one End of Day report per company, store, and date."""

import sqlalchemy as sa
from alembic import op

revision = '0017_end_of_day_reports'
down_revision = '0016_customer_privacy'
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        'end_of_day_reports',
        sa.Column('id', sa.String(36), primary_key=True),
        sa.Column('company_id', sa.String(36), sa.ForeignKey('companies.id'), nullable=False),
        sa.Column('location_id', sa.String(36), sa.ForeignKey('locations.id'), nullable=False),
        sa.Column('report_date', sa.Date(), nullable=False),
        sa.Column('data', sa.JSON(), nullable=False),
        sa.Column('version', sa.Integer(), nullable=False, server_default='1'),
        sa.Column('created_by', sa.String(36), sa.ForeignKey('employees.id'), nullable=False),
        sa.Column('updated_by', sa.String(36), sa.ForeignKey('employees.id'), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint('company_id', 'location_id', 'report_date', name='uq_eod_company_store_date'),
    )
    op.create_index('ix_end_of_day_reports_company_id', 'end_of_day_reports', ['company_id'])
    op.create_index('ix_end_of_day_reports_location_id', 'end_of_day_reports', ['location_id'])
    op.create_index('ix_eod_company_date', 'end_of_day_reports', ['company_id', 'report_date'])


def downgrade():
    op.drop_table('end_of_day_reports')
