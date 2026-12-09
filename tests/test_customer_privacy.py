import unittest
from uuid import UUID

import test_assets_routes
from app.auth_context import AuthContext
from app.database import Customer
from app.services.common import Invalid
from app.services.records import create_or_update_customer


class CustomerPrivacyTests(unittest.TestCase):
    setUp = test_assets_routes.AssetRouteTests.setUp
    tearDown = test_assets_routes.AssetRouteTests.tearDown
    login = test_assets_routes.AssetRouteTests.login

    def test_customer_creation_assigns_unique_immutable_ids_without_personal_fields(self):
        rows = []
        for _ in range(2):
            response = self.client.post('/api/customers', json={}, headers=self.headers)
            self.assertEqual(response.status_code, 201, response.text)
            row = response.json()
            self.assertEqual(str(UUID(row['id'])), row['id'])
            self.assertEqual(set(row), {'id', 'version', 'is_deleted', 'tax_exempt', 'updated_at', 'updated_by'})
            rows.append(row)
        self.assertNotEqual(rows[0]['id'], rows[1]['id'])
        changed = self.client.patch(f"/api/customers/{rows[0]['id']}", json={'version': 1, 'tax_exempt': True}, headers=self.headers)
        self.assertEqual(changed.status_code, 200, changed.text)
        self.assertEqual(changed.json()['id'], rows[0]['id'])
        reassigned = self.client.patch(f"/api/customers/{rows[0]['id']}", json={'version': 2, 'id': rows[1]['id']}, headers=self.headers)
        self.assertEqual(reassigned.status_code, 422, reassigned.text)
        self.assertEqual([row["id"] for row in self.client.get(f"/api/customers?search={rows[0]['id']}").json()["customers"]], [rows[0]["id"]])

    def test_personal_fields_cannot_be_submitted_or_restored_by_legacy_sync(self):
        for field in ('company', 'first_name', 'last_name', 'phone', 'email', 'address1', 'address2', 'city', 'state', 'postal_code', 'notes'):
            with self.subTest(field=field):
                response = self.client.post('/api/customers', json={field: 'Private'}, headers=self.headers)
                self.assertEqual(response.status_code, 422, response.text)
                with self.Session() as db, self.assertRaises(Invalid):
                    create_or_update_customer(db, AuthContext('co', 's', 'supervisor', 'l1', 1), 'legacy', 0, {field: 'Private'})

    def test_legacy_customer_details_are_never_exposed_in_api_or_summary(self):
        with self.Session() as db:
            db.add(Customer(id='old-customer', company_id='co', company='Private business', phone='555-1234', notes='Private note'))
            db.commit()
        response = self.client.get('/api/customers/old-customer')
        self.assertEqual(response.status_code, 200)
        self.assertNotIn('Private', response.text)
        self.assertNotIn('phone', response.json())
        summary = self.client.get('/api/customers/old-customer/summary')
        self.assertEqual(summary.status_code, 200, summary.text)
        self.assertNotIn('active_mailboxes', summary.json())

    def test_retired_mailbox_endpoints_are_unavailable(self):
        for method, path in [('GET', '/api/mailboxes'), ('GET', '/api/mailboxes/summary'), ('GET', '/api/mailboxes/options'), ('POST', '/api/mailboxes'), ('PATCH', '/api/mailboxes/old'), ('DELETE', '/api/mailboxes/old')]:
            with self.subTest(method=method, path=path):
                response = self.client.request(method, path, headers=self.headers, json={})
                self.assertIn(response.status_code, (404, 405), response.text)
