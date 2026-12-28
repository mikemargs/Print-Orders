import unittest

import test_assets_routes
from app.auth_context import AuthContext
from app.database import Company, Employee, EndOfDayReport, Location
from app.web_sessions import create_employee_session


class EndOfDayRouteTests(unittest.TestCase):
    setUp = test_assets_routes.AssetRouteTests.setUp
    tearDown = test_assets_routes.AssetRouteTests.tearDown
    login = test_assets_routes.AssetRouteTests.login

    def body(self, version=0):
        return {'version': version, 'data': {
            'cms': {'ups_ground': {'mon_fri': 12, 'sat': 0, 'sun': None}},
            'packages': {'ups': {'mon_fri': 4}},
            'tasks': {'garbage_removal': 'NK', 'air_tracking_am': 'AB', 'air_tracking_pm': 'CD'},
            'supplies': [{'item': 'Tape', 'quantity': '2 cases'}, {}, {}, {}],
            'register_deposits': [{'cash': '125.25', 'checks': None}, {}, {}],
            'deposit': {'cash': '125.25', 'checks': '0.00', 'total': '125.25'},
            'person_responsible': 'Nick', 'additional': {'cash_bags': 2},
            'sales': {'register_1': '350.00', 'final_total': '350.00'},
        }}

    def test_save_reload_and_list_daily_reports_without_losing_blanks(self):
        path = '/api/end-of-day/l1/2026-12-09'
        empty = self.client.get(path)
        self.assertEqual(empty.status_code, 200, empty.text)
        self.assertIsNone(empty.json()['report'])
        response = self.client.put(path, json=self.body(), headers=self.headers)
        self.assertEqual(response.status_code, 201, response.text)
        saved = response.json()
        self.assertEqual(saved['report_date'], '2026-12-09')
        self.assertEqual(saved['version'], 1)
        self.assertEqual(saved['updated_by_name'], 'Supervisor')
        self.assertEqual(saved['data']['cms']['ups_ground'], {'mon_fri': 12, 'sat': 0, 'sun': None})
        self.assertEqual(saved['data']['register_deposits'][0]['cash'], '125.25')
        self.assertIsNone(saved['data']['register_deposits'][0]['checks'])
        self.assertEqual(saved['data']['tasks']['air_tracking_pm'], 'CD')
        self.assertEqual(len(saved['data']['supplies']), 4)
        self.assertEqual(self.client.get(path).json()['report']['data'], saved['data'])
        self.assertTrue(self.client.get(path).json()['report']['updated_at'].endswith('+00:00'))
        second = self.client.put('/api/end-of-day/l1/2026-12-10', json=self.body(), headers=self.headers)
        self.assertEqual(second.status_code, 201, second.text)
        history = self.client.get('/api/end-of-day?location_id=l1&limit=1').json()
        self.assertEqual(history['total'], 2)
        self.assertEqual(history['reports'][0]['report_date'], '2026-12-10')
        self.assertNotIn('data', history['reports'][0])
        older = self.client.get('/api/end-of-day?location_id=l1&limit=1&offset=1').json()
        self.assertEqual(older['reports'][0]['id'], saved['id'])
        filtered = self.client.get('/api/end-of-day?date_from=2026-12-09&date_to=2026-12-09').json()
        self.assertEqual(filtered['total'], 1)

    def test_other_package_counts_save_reopen_update_and_validate(self):
        path = '/api/end-of-day/l1/2026-12-09'
        for invalid in (-1, 1.5, True, 1_000_000_001):
            body = self.body()
            body['data']['packages']['other'] = {'mon_fri': invalid}
            self.assertEqual(self.client.put(path, json=body, headers=self.headers).status_code, 422)
        body = self.body()
        body['data']['packages']['other'] = {'mon_fri': 7, 'sat': 0}
        created = self.client.put(path, json=body, headers=self.headers)
        self.assertEqual(created.status_code, 201, created.text)
        expected = {'mon_fri': 7, 'sat': 0, 'sun': None}
        self.assertEqual(created.json()['data']['packages']['other'], expected)
        self.assertEqual(self.client.get(path).json()['report']['data']['packages']['other'], expected)
        body['version'] = 1
        body['data']['packages']['other'] = {'mon_fri': None, 'sun': 3}
        updated = self.client.put(path, json=body, headers=self.headers)
        self.assertEqual(updated.status_code, 200, updated.text)
        self.assertEqual(self.client.get(path).json()['report']['data']['packages']['other'], {'mon_fri': None, 'sat': None, 'sun': 3})

    def test_older_reports_get_blank_other_counts_without_rewriting_the_archive(self):
        path = '/api/end-of-day/l1/2026-12-09'
        created = self.client.put(path, json=self.body(), headers=self.headers)
        self.assertEqual(created.status_code, 201, created.text)
        report_id = created.json()['id']
        with self.Session() as db:
            row = db.get(EndOfDayReport, report_id)
            packages = {key: value for key, value in row.data['packages'].items() if key != 'other'}
            row.data = {**row.data, 'packages': packages, 'deposit': {**row.data['deposit'], 'cash': '42.00'}}
            db.commit()
        reopened = self.client.get(path).json()['report']
        self.assertEqual(reopened['data']['packages']['other'], {'mon_fri': None, 'sat': None, 'sun': None})
        self.assertEqual(reopened['data']['deposit']['cash'], '42.00')
        self.assertEqual(reopened['version'], 1)
        with self.Session() as db:
            self.assertNotIn('other', db.get(EndOfDayReport, report_id).data['packages'])

    def test_cash_deposit_is_calculated_and_saved_from_all_three_registers(self):
        path = '/api/end-of-day/l1/2026-12-09'
        cases = [
            (['0.10', '0.20', '0.03'], '999.00', '0.33', '36.33'),
            (['100.25', None, '5.00'], None, '105.25', '141.25'),
            ([None, '0', None], None, '0.00', '36.00'),
            ([None, None, None], '999.00', None, '36.00'),
            (['999999999.99'] * 3, '2999999999.97', '2999999999.97', '3000000035.97'),
        ]
        for version, (amounts, supplied_total, expected, expected_total) in enumerate(cases):
            with self.subTest(amounts=amounts):
                body = self.body(version)
                body['data']['register_deposits'] = [{'cash': cash, 'checks': '12.00'} for cash in amounts]
                body['data']['deposit'] = {'cash': supplied_total, 'checks': '36.00', 'total': '500.00'}
                response = self.client.put(path, json=body, headers=self.headers)
                self.assertEqual(response.status_code, 201 if version == 0 else 200, response.text)
                deposit = {'cash': expected, 'checks': '36.00', 'total': expected_total}
                self.assertEqual(response.json()['data']['deposit'], deposit)
                self.assertEqual(self.client.get(path).json()['report']['data']['deposit'], deposit)

    def test_check_and_combined_deposit_totals_are_calculated_and_saved(self):
        path = '/api/end-of-day/l1/2026-12-09'
        cases = [
            (['0.10', '0.20', None], ['0.01', '0.02', '0.03'], {'cash': '0.30', 'checks': '0.06', 'total': '0.36'}),
            ([None] * 3, [None, '25.75', None], {'cash': None, 'checks': '25.75', 'total': '25.75'}),
            (['12.50', None, None], [None] * 3, {'cash': '12.50', 'checks': None, 'total': '12.50'}),
            ([None] * 3, [None, '0', None], {'cash': None, 'checks': '0.00', 'total': '0.00'}),
            ([None] * 3, [None] * 3, {'cash': None, 'checks': None, 'total': None}),
            (['999999999.99'] * 3, ['999999999.99'] * 3, {'cash': '2999999999.97', 'checks': '2999999999.97', 'total': '5999999999.94'}),
        ]
        for version, (cash, checks, expected) in enumerate(cases):
            with self.subTest(version=version):
                body = self.body(version)
                body['data']['register_deposits'] = [{'cash': cash[index], 'checks': checks[index]} for index in range(3)]
                body['data']['deposit'] = expected if version == 5 else {'cash': '999.00', 'checks': '999.00', 'total': '999.00'}
                response = self.client.put(path, json=body, headers=self.headers)
                self.assertEqual(response.status_code, 201 if version == 0 else 200, response.text)
                self.assertEqual(response.json()['data']['deposit'], expected)
                self.assertEqual(self.client.get(path).json()['report']['data']['deposit'], expected)

    def test_final_sales_total_is_calculated_and_saved_from_all_three_registers(self):
        path = '/api/end-of-day/l1/2026-12-09'
        cases = [
            (['0.10', '0.20', '0.03'], '999.00', '0.33'),
            (['350.25', '25.50', '100.00'], None, '475.75'),
            ([None, None, '5.00'], None, '5.00'),
            ([None, '0', None], None, '0.00'),
            ([None, None, None], '999.00', None),
            (['999999999.99'] * 3, '2999999999.97', '2999999999.97'),
        ]
        for version, (amounts, supplied_total, expected) in enumerate(cases):
            with self.subTest(amounts=amounts):
                body = self.body(version)
                body['data']['sales'] = {f'register_{index}': amount for index, amount in enumerate(amounts, 1)}
                body['data']['sales']['final_total'] = supplied_total
                response = self.client.put(path, json=body, headers=self.headers)
                self.assertEqual(response.status_code, 201 if version == 0 else 200, response.text)
                self.assertEqual(response.json()['data']['sales']['final_total'], expected)
                saved = self.client.get(path).json()['report']['data']
                self.assertEqual(saved['sales']['final_total'], expected)
                self.assertEqual(saved['deposit']['cash'], '125.25')

    def test_duplicate_and_stale_saves_require_review(self):
        path = '/api/end-of-day/l1/2026-12-09'
        original = self.client.put(path, json=self.body(), headers=self.headers)
        self.assertEqual(original.status_code, 201, original.text)
        duplicate = self.client.put(path, json=self.body(), headers=self.headers)
        self.assertEqual(duplicate.status_code, 409, duplicate.text)
        self.assertEqual(duplicate.json()['current']['id'], original.json()['id'])
        changed = self.body(1)
        changed['data']['person_responsible'] = 'Updated staff'
        updated = self.client.put(path, json=changed, headers=self.headers)
        self.assertEqual(updated.status_code, 200, updated.text)
        self.assertEqual(updated.json()['version'], 2)
        stale = self.client.put(path, json=self.body(1), headers=self.headers)
        self.assertEqual(stale.status_code, 409, stale.text)
        self.assertEqual(stale.json()['current']['data']['person_responsible'], 'Updated staff')
        self.assertEqual(self.client.get('/api/end-of-day').json()['total'], 1)

    def test_employee_store_permissions_and_admin_cross_store(self):
        self.login('e', 'employee', 'l1')
        own = self.client.put('/api/end-of-day/l1/2026-12-09', json=self.body(), headers=self.headers)
        self.assertEqual(own.status_code, 201, own.text)
        denied = self.client.put('/api/end-of-day/l2/2026-12-09', json=self.body(), headers=self.headers)
        self.assertEqual(denied.status_code, 403, denied.text)
        self.login('a', 'admin', 'l1')
        other = self.client.put('/api/end-of-day/l2/2026-12-09', json=self.body(), headers=self.headers)
        self.assertEqual(other.status_code, 201, other.text)
        self.assertEqual(self.client.get('/api/end-of-day').json()['total'], 2)

    def test_authentication_csrf_and_company_boundaries(self):
        path = '/api/end-of-day/l1/2026-12-09'
        self.assertEqual(self.client.put(path, json=self.body()).status_code, 403)
        self.assertEqual(self.client.put(path, json=self.body(), headers={'X-CSRF-Token': 'wrong'}).status_code, 403)
        self.client.cookies.clear()
        self.assertEqual(self.client.get('/api/end-of-day').status_code, 401)
        self.login('a', 'admin', 'l1')
        self.assertEqual(self.client.put(path, json=self.body(), headers=self.headers).status_code, 201)
        with self.Session() as db:
            db.add(Company(id='other', name='Other', code='OTHER', password_hash='x'))
            db.flush()
            db.add(Location(id='foreign-store', company_id='other', name='Other', store_number='9'))
            db.add(Employee(id='foreign-admin', company_id='other', name='Other', role='admin', pin_hash='x', auth_version=1))
            db.commit()
        token, csrf = create_employee_session(AuthContext('other', 'foreign-admin', 'admin', 'foreign-store', 1))
        self.client.cookies.set('pom_session', token)
        self.assertEqual(self.client.get('/api/end-of-day').json()['total'], 0)
        self.assertEqual(self.client.get(path).status_code, 404)
        self.assertEqual(self.client.put(path, json=self.body(), headers={'X-CSRF-Token': csrf}).status_code, 404)

    def test_invalid_dates_values_and_unexpected_fields_are_rejected(self):
        path = '/api/end-of-day/l1/2026-12-09'
        self.assertEqual(self.client.put('/api/end-of-day/l1/2026-02-30', json=self.body(), headers=self.headers).status_code, 422)
        for value in (-1, 1.5, True):
            body = self.body()
            body['data']['cms']['ups_ground']['mon_fri'] = value
            self.assertEqual(self.client.put(path, json=body, headers=self.headers).status_code, 422)
        for key in ('cash', 'checks'):
            for value in ('-1.00', '1.001', 'NaN', '1000000000.00'):
                body = self.body()
                body['data']['register_deposits'][0][key] = value
                self.assertEqual(self.client.put(path, json=body, headers=self.headers).status_code, 422)
        body = self.body()
        body['data']['unrecognized'] = 'no'
        self.assertEqual(self.client.put(path, json=body, headers=self.headers).status_code, 422)
        self.assertEqual(self.client.get('/api/end-of-day?date_from=2026-12-10&date_to=2026-12-01').status_code, 400)

    def test_inactive_store_reports_remain_readable_but_cannot_be_changed(self):
        self.login('a', 'admin', 'l1')
        path = '/api/end-of-day/l2/2026-12-09'
        self.assertEqual(self.client.put(path, json=self.body(), headers=self.headers).status_code, 201)
        with self.Session() as db:
            db.get(Location, 'l2').active = False
            db.commit()
        self.assertEqual(self.client.get(path).status_code, 200)
        self.assertEqual(self.client.get('/api/end-of-day').json()['total'], 1)
        self.assertEqual(self.client.put(path, json=self.body(1), headers=self.headers).status_code, 403)
