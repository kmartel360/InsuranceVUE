"""
Automated regression tests for the Member/Account global-identity refactor.

Covers the backend routes added/changed while making AccountMember a GLOBAL
identity (linkable to multiple accounts via AccountMemberLink) instead of a
single account-scoped record:

  GET    /api/members/search                 — cross-account member search
  GET    /api/members/<id>                    — full member profile (accounts + policy roles)
  POST   /api/clients/<code>/members          — link existing member OR create+link new
  DELETE /api/clients/<code>/members/<id>     — soft-delete the link (never the member)

Also regression-tests the original bug this refactor fixed: linking an
existing member to a second account must NOT create a duplicate
AccountMember row.

IMPORTANT — this app has no SQLite support (models rely on Postgres-only
features like JSON column casts and partial unique indexes), so these tests
run against a dedicated, disposable Postgres database — `insurance_db_test`
— on the SAME local Postgres server as the dev DB, never against the real
`insurance_db`. Provision it once (only needed the first time):

    CREATE DATABASE insurance_db_test OWNER insurance_user;

Run directly:
    .\\.venv\\Scripts\\python.exe -m unittest "test scripts/testing/test_member_account_refactor.py" -v
"""
import os
import sys
from datetime import date, datetime, timedelta
import unittest

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..')))

# Force the dedicated disposable test database BEFORE importing app/create_app,
# so nothing here can ever bind an engine to the real dev database.
_TEST_DB_URL = os.getenv(
    'TEST_DATABASE_URL',
    'postgresql://insurance_user:adminadmin@localhost:6552/insurance_db_test',
)
if 'insurance_db_test' not in _TEST_DB_URL and '/test' not in _TEST_DB_URL:
    raise RuntimeError(
        'Refusing to run: TEST_DATABASE_URL does not look like a disposable '
        'test database. These tests must never point at the real dev DB.'
    )
os.environ['DATABASE_URL'] = _TEST_DB_URL

from app import create_app
from app.auth import generate_token
from app.extensions import db
import models


class TestMemberAccountRefactor(unittest.TestCase):
    """Test cases for the global Member/AccountMemberLink API surface.

    Runs against the dedicated `insurance_db_test` Postgres database — safe
    to wipe/recreate at will, never the real dev database.
    """

    @classmethod
    def setUpClass(cls):
        cls.app = create_app()
        cls.app.config['TESTING'] = True
        cls.client = cls.app.test_client()
        cls.app_context = cls.app.app_context()
        cls.app_context.push()

        # Safety net: refuse to run against anything that isn't the disposable
        # test DB, even if config/env resolution changed underneath us.
        actual_url = cls.app.config['SQLALCHEMY_DATABASE_URI']
        if 'insurance_db_test' not in actual_url:
            raise RuntimeError(
                f'Refusing to run: bound to unexpected database {actual_url!r} '
                '(expected insurance_db_test).'
            )

        # Reset the disposable test DB at the Postgres schema level (db.drop_all()
        # fails on this schema's unnamed circular FK constraints — see tearDownClass).
        from sqlalchemy import text
        db.session.execute(text('DROP SCHEMA public CASCADE; CREATE SCHEMA public;'))
        db.session.commit()
        db.create_all()

        # A user is required to satisfy the global JWT auth middleware.
        cls.user = models.User(
            email='member-tests@test.com',
            username='member_tests',
            password='hashed_password',
            is_admin=True,
            active=True,
        )
        db.session.add(cls.user)
        db.session.commit()

        cls.token = generate_token(cls.user)
        cls.headers = {
            'Authorization': f'Bearer {cls.token}',
            'Content-Type': 'application/json',
        }

    @classmethod
    def tearDownClass(cls):
        # Some FK constraints in this schema are unnamed, which makes
        # SQLAlchemy's dependency-sorted db.drop_all() fail with a
        # CircularDependencyError. Since this is the disposable test DB,
        # wipe it at the Postgres schema level instead (safe here only
        # because we asserted above that we're bound to insurance_db_test).
        from sqlalchemy import text
        db.session.execute(text('DROP SCHEMA public CASCADE; CREATE SCHEMA public;'))
        db.session.commit()
        db.session.remove()
        cls.app_context.pop()

    def setUp(self):
        self._created_member_ids = []
        self._created_policy_ids = []
        # Fresh pair of personal accounts for every test.
        self.code_a = self._make_client('111111')
        self.code_b = self._make_client('222222')

    def tearDown(self):
        db.session.rollback()
        # Scoped-by-id cleanup only — never an unfiltered `Model.query.delete()`,
        # which would attempt to wipe every row in the table (dangerous if this
        # ever accidentally pointed at a non-empty database).
        for policy_id in self._created_policy_ids:
            models.PolicyDriver.query.filter_by(policy_id=policy_id).delete()
            models.PolicyInsured.query.filter_by(policy_id=policy_id).delete()
            models.Policy.query.filter_by(id=policy_id).delete()
        models.AccountMemberLink.query.filter(
            models.AccountMemberLink.customer_code.in_([self.code_a, self.code_b])
        ).delete(synchronize_session=False)
        for member_id in self._created_member_ids:
            models.AccountMember.query.filter_by(id=member_id).delete()
        models.Client.query.filter(
            models.Client.customer_code.in_([self.code_a, self.code_b])
        ).delete(synchronize_session=False)
        db.session.commit()

    # ── Helpers ──────────────────────────────────────────────────────────

    def _make_client(self, customer_code, customer_type='personal', name='Placeholder'):
        c = models.Client(customer_code=customer_code, customer_type=customer_type, name=name)
        db.session.add(c)
        db.session.commit()
        return customer_code

    def _make_member(self, first_name, last_name, member_type='insured', dob=None):
        m = models.AccountMember(
            member_type=member_type,
            first_name=first_name,
            last_name=last_name,
            dob=dob,
        )
        db.session.add(m)
        db.session.commit()
        self._created_member_ids.append(m.id)
        return m

    def _link(self, customer_code, member, member_type='insured', is_primary=True, end_date=None):
        link = models.AccountMemberLink(
            customer_code=customer_code,
            member_id=member.id,
            member_type=member_type,
            is_primary=is_primary,
            end_date=end_date,
        )
        db.session.add(link)
        db.session.commit()
        return link

    # ── GET /api/members/search ──────────────────────────────────────────

    def test_search_requires_min_two_chars(self):
        resp = self.client.get('/api/members/search?q=a', headers=self.headers)
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.get_json()['data'], [])

    def test_search_finds_member_by_name_with_accounts(self):
        m = self._make_member('Jane', 'Doe')
        self._link(self.code_a, m, member_type='insured', is_primary=True)

        resp = self.client.get('/api/members/search?q=Jane', headers=self.headers)
        self.assertEqual(resp.status_code, 200)
        data = resp.get_json()['data']
        self.assertEqual(len(data), 1)
        self.assertEqual(data[0]['first_name'], 'Jane')
        self.assertEqual(len(data[0]['accounts']), 1)
        self.assertEqual(data[0]['accounts'][0]['customer_code'], self.code_a)
        self.assertEqual(data[0]['accounts'][0]['member_type'], 'insured')

    def test_search_excludes_ended_links_from_accounts_list(self):
        m = self._make_member('Ended', 'Link')
        self._link(self.code_a, m, end_date=date(2020, 1, 1))  # historical, not active

        resp = self.client.get('/api/members/search?q=Ended', headers=self.headers)
        data = resp.get_json()['data']
        self.assertEqual(len(data), 1)
        self.assertEqual(data[0]['accounts'], [])  # search only shows ACTIVE links

    def test_search_member_with_no_accounts_at_all(self):
        self._make_member('Orphan', 'Member')  # never linked to anything

        resp = self.client.get('/api/members/search?q=Orphan', headers=self.headers)
        data = resp.get_json()['data']
        self.assertEqual(len(data), 1)
        self.assertEqual(data[0]['accounts'], [])

    def test_search_type_filter_only_returns_matching_active_link_type(self):
        insured = self._make_member('Filter', 'Insured')
        self._link(self.code_a, insured, member_type='insured')
        contact = self._make_member('Filter', 'Contact')
        self._link(self.code_a, contact, member_type='contact', is_primary=False)

        resp = self.client.get('/api/members/search?q=Filter&type=contact', headers=self.headers)
        data = resp.get_json()['data']
        names = {(d['first_name'], d['last_name']) for d in data}
        self.assertIn(('Filter', 'Contact'), names)
        self.assertNotIn(('Filter', 'Insured'), names)

    def test_search_finds_member_linked_to_multiple_accounts(self):
        m = self._make_member('Multi', 'Account')
        self._link(self.code_a, m, member_type='insured', is_primary=True)
        self._link(self.code_b, m, member_type='contact', is_primary=False)

        resp = self.client.get('/api/members/search?q=Multi', headers=self.headers)
        data = resp.get_json()['data']
        self.assertEqual(len(data), 1)
        codes = {a['customer_code'] for a in data[0]['accounts']}
        self.assertEqual(codes, {self.code_a, self.code_b})

    # ── GET /api/members/<id> ────────────────────────────────────────────

    def test_member_detail_404_for_missing_member(self):
        resp = self.client.get('/api/members/999999', headers=self.headers)
        self.assertEqual(resp.status_code, 404)

    def test_member_detail_includes_ended_links_and_policy_roles(self):
        m = self._make_member('Full', 'Profile', dob=date(1990, 5, 1))
        self._link(self.code_a, m, member_type='insured', is_primary=True)
        self._link(self.code_b, m, member_type='contact', is_primary=False, end_date=date(2021, 6, 1))

        policy = models.Policy(
            client_customer_code=self.code_a,
            policy_number='POL-001',
            start_date=date(2024, 1, 1),
        )
        db.session.add(policy)
        db.session.flush()
        db.session.add(models.PolicyInsured(policy_id=policy.id, member_id=m.id, role='named_insured'))
        db.session.add(models.PolicyDriver(policy_id=policy.id, member_id=m.id, role='principal'))
        db.session.commit()
        self._created_policy_ids.append(policy.id)

        resp = self.client.get(f'/api/members/{m.id}', headers=self.headers)
        self.assertEqual(resp.status_code, 200)
        data = resp.get_json()['data']

        # Both accounts present, including the ended one, with end_date surfaced.
        self.assertEqual(len(data['accounts']), 2)
        ended = next(a for a in data['accounts'] if a['customer_code'] == self.code_b)
        self.assertEqual(ended['end_date'], '2021-06-01')
        active = next(a for a in data['accounts'] if a['customer_code'] == self.code_a)
        self.assertIsNone(active['end_date'])

        # Both insured and driver roles reported for the same policy.
        role_types = {r['role_type'] for r in data['policy_roles']}
        self.assertEqual(role_types, {'insured', 'driver'})
        for r in data['policy_roles']:
            self.assertEqual(r['policy_number'], 'POL-001')

    # ── POST /api/clients/<code>/members — the core "duplicate member" regression ──

    def test_link_existing_member_to_second_account_does_not_duplicate(self):
        """The bug this refactor fixed: linking an existing member to another
        account must reuse the same AccountMember row, not clone one."""
        m = self._make_member('Shared', 'Person')
        self._link(self.code_a, m, member_type='insured', is_primary=True)

        before_count = models.AccountMember.query.count()

        resp = self.client.post(
            f'/api/clients/{self.code_b}/members',
            headers=self.headers,
            json={'member_id': m.id, 'member_type': 'contact', 'is_primary': False},
        )
        self.assertEqual(resp.status_code, 201)

        after_count = models.AccountMember.query.count()
        self.assertEqual(before_count, after_count, "linking an existing member must not create a new AccountMember row")
        self._created_member_ids.append(resp.get_json()['data']['id'])

        links = models.AccountMemberLink.query.filter_by(member_id=m.id).all()
        self.assertEqual(len(links), 2)
        self.assertEqual({l.customer_code for l in links}, {self.code_a, self.code_b})

    def test_link_existing_member_already_linked_returns_409(self):
        m = self._make_member('Dup', 'Link')
        self._link(self.code_a, m, member_type='insured', is_primary=True)

        resp = self.client.post(
            f'/api/clients/{self.code_a}/members',
            headers=self.headers,
            json={'member_id': m.id, 'member_type': 'insured', 'is_primary': False},
        )
        self.assertEqual(resp.status_code, 409)
        self.assertFalse(resp.get_json()['success'])

    def test_relink_reactivates_ended_link_instead_of_duplicating(self):
        m = self._make_member('Rejoin', 'Household')
        old_link = self._link(self.code_a, m, member_type='contact', is_primary=False, end_date=date(2022, 1, 1))

        resp = self.client.post(
            f'/api/clients/{self.code_a}/members',
            headers=self.headers,
            json={'member_id': m.id, 'member_type': 'contact', 'is_primary': False},
        )
        self.assertEqual(resp.status_code, 201)

        links = models.AccountMemberLink.query.filter_by(
            customer_code=self.code_a, member_id=m.id
        ).all()
        self.assertEqual(len(links), 1, "reactivating an ended link must not insert a second row")
        self.assertEqual(links[0].id, old_link.id)
        self.assertIsNone(links[0].end_date)

    def test_create_brand_new_member_creates_exactly_one_member_and_link(self):
        before_members = models.AccountMember.query.count()
        before_links = models.AccountMemberLink.query.count()

        resp = self.client.post(
            f'/api/clients/{self.code_a}/members',
            headers=self.headers,
            json={
                'member_type': 'insured',
                'is_primary': True,
                'first_name': 'Brand',
                'last_name': 'New',
            },
        )
        self.assertEqual(resp.status_code, 201)
        self.assertEqual(models.AccountMember.query.count(), before_members + 1)
        self.assertEqual(models.AccountMemberLink.query.count(), before_links + 1)
        self._created_member_ids.append(resp.get_json()['data']['id'])

    # ── DELETE /api/clients/<code>/members/<id> — soft-delete regression ────

    def test_delete_member_soft_deletes_link_only(self):
        m = self._make_member('Remove', 'Me')
        link = self._link(self.code_a, m, member_type='contact', is_primary=False)

        resp = self.client.delete(
            f'/api/clients/{self.code_a}/members/{m.id}', headers=self.headers
        )
        self.assertEqual(resp.status_code, 204)

        db.session.refresh(link)
        self.assertIsNotNone(link.end_date, "delete must set end_date, not remove the link row")
        # The global Member record must survive (it may still be linked elsewhere).
        self.assertIsNotNone(models.AccountMember.query.get(m.id))

    # ── Auth guard sanity (unrelated to this refactor, but cheap to confirm) ──

    def test_search_requires_authentication(self):
        resp = self.client.get('/api/members/search?q=Jane')
        self.assertEqual(resp.status_code, 401)


if __name__ == '__main__':
    unittest.main()
