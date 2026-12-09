import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'server'))
from app.database import Base, Location, WorkOrder


class CustomerPrivacyMigrationTests(unittest.TestCase):
    def test_upgrade_erases_details_and_snapshots_preserving_ids_and_order_links(self):
        with tempfile.TemporaryDirectory() as directory:
            url = f'sqlite:///{directory}/migration.db'
            engine = create_engine(url)
            Base.metadata.create_all(engine)
            with engine.begin() as db:
                db.execute(text("INSERT INTO companies (id,name,code,password_hash,active,default_tax_rate,default_order_priority,default_delivery_method,settings_version,created_at) VALUES ('co','Test','TEST','x',1,0,'Normal','Pickup',1,CURRENT_TIMESTAMP)"))
                for customer_id, deleted in [('old', 0), ('deleted', 1)]:
                    db.execute(text("INSERT INTO customers (id,company_id,version,is_deleted,company,first_name,last_name,phone,email,address1,address2,city,state,postal_code,notes,tax_exempt,updated_by,updated_at) VALUES (:id,'co',4,:deleted,'Private company','Pat','Private','555-1234','private@example.com','Private street','','Private city','NY','11782','Private note',1,'e',CURRENT_TIMESTAMP)"), {'id': customer_id, 'deleted': deleted})
                db.execute(text("INSERT INTO sync_events (company_id,entity_type,entity_id,change_type,payload,created_at) VALUES ('co','customer','old','upsert',:payload,CURRENT_TIMESTAMP)"), {'payload': json.dumps({'id': 'old', 'company': 'Private company', 'phone': '555-1234', 'notes': 'Private note', 'version': 4})})
                db.execute(text("INSERT INTO processed_operations (row_id,operation_id,company_id,result,created_at) VALUES ('r','op','co',:result,CURRENT_TIMESTAMP)"), {'result': json.dumps({'entity_type': 'customer', 'server': {'id': 'old', 'email': 'private@example.com'}, 'status': 'applied'})})
            with Session(engine) as db:
                db.add(Location(id='store', company_id='co', name='Sayville', store_number='5127'))
                db.flush()
                db.add(WorkOrder(id='order', company_id='co', customer_id='old', location_id='store', order_number='WO-1', customer_notes='Private order note', production_notes='Print duplex'))
                db.commit()
            config = Config(str(Path(__file__).resolve().parents[1] / 'server/alembic.ini'))
            config.set_main_option('script_location', str(Path(__file__).resolve().parents[1] / 'server/alembic'))
            with patch.dict(os.environ, {'DATABASE_URL': url}):
                command.stamp(config, '0015_work_order_payment')
                command.upgrade(config, '0016_customer_privacy')
            with engine.connect() as db:
                for field in ('company', 'first_name', 'last_name', 'phone', 'email', 'address1', 'address2', 'city', 'state', 'postal_code', 'notes'):
                    self.assertEqual(db.execute(text(f'SELECT {field} FROM customers WHERE id=\'old\'')).scalar_one(), '', field)
                rows = db.execute(text('SELECT id,company,phone,email,notes,version,tax_exempt FROM customers ORDER BY id')).mappings().all()
                self.assertEqual([row['id'] for row in rows], ['deleted', 'old'])
                order = db.execute(text("SELECT customer_id,customer_notes,production_notes FROM work_orders WHERE id='order'")).one()
                self.assertEqual(tuple(order), ('old', '', 'Print duplex'))
                for row in rows:
                    self.assertEqual((row['company'], row['phone'], row['email'], row['notes']), ('', '', '', ''))
                    self.assertEqual(row['version'], 4)
                    self.assertEqual(row['tax_exempt'], 1)
                for table, column in [('sync_events', 'payload'), ('processed_operations', 'result')]:
                    stored = db.execute(text(f'SELECT {column} FROM {table}')).scalar_one()
                    self.assertNotIn('Private', stored)
                    self.assertNotIn('private@example.com', stored)
                    self.assertIn('old', stored)
            with self.assertRaises(IntegrityError), engine.begin() as db:
                db.execute(text("UPDATE customers SET phone='555-9999' WHERE id='old'"))
            with self.assertRaises(IntegrityError), engine.begin() as db:
                db.execute(text("UPDATE work_orders SET customer_notes='Private note' WHERE id='order'"))
            engine.dispose()
