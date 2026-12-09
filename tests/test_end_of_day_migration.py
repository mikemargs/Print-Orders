import os
import sys
import tempfile
import unittest
from datetime import date
from pathlib import Path
from unittest.mock import patch

from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'server'))
from app.database import Company, Employee, EndOfDayReport, Location


class EndOfDayMigrationTests(unittest.TestCase):
    def test_upgrade_preserves_stores_and_enforces_one_report_per_date(self):
        with tempfile.TemporaryDirectory() as directory:
            url = f'sqlite:///{directory}/reports.db'
            config = Config(str(Path(__file__).resolve().parents[1] / 'server/alembic.ini'))
            config.set_main_option('script_location', str(Path(__file__).resolve().parents[1] / 'server/alembic'))
            engine = create_engine(url)
            with patch.dict(os.environ, {'DATABASE_URL': url}):
                command.upgrade(config, '0016_customer_privacy')
                with Session(engine) as db:
                    db.add(Company(id='co', name='Company', code='TEST', password_hash='x'))
                    db.flush()
                    db.add(Location(id='l', company_id='co', name='Selden', store_number='5345'))
                    db.add(Employee(id='e', company_id='co', name='Nick', pin_hash='x', role='admin'))
                    db.commit()
                command.upgrade(config, 'head')
            with Session(engine) as db:
                self.assertEqual(db.get(Location, 'l').name, 'Selden')
                db.add(EndOfDayReport(id='first', company_id='co', location_id='l', report_date=date(2026, 12, 9), data={'person_responsible': 'NK'}, created_by='e', updated_by='e'))
                db.commit()
                with self.assertRaises(IntegrityError):
                    db.add(EndOfDayReport(id='duplicate', company_id='co', location_id='l', report_date=date(2026, 12, 9), data={}, created_by='e', updated_by='e'))
                    db.commit()
                db.rollback()
                self.assertEqual(db.get(EndOfDayReport, 'first').data, {'person_responsible': 'NK'})
                self.assertEqual(len(db.scalars(select(EndOfDayReport)).all()), 1)
            engine.dispose()
