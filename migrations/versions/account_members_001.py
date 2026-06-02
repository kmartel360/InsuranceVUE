"""Introduce account_members, policy_insureds, member_relationship_types; retire client_contacts and google_contact_clients

Revision ID: account_members_001
Revises: client_contacts_gc_link_001
Create Date: 2026-06-02
"""
from alembic import op
import sqlalchemy as sa
from datetime import datetime

revision = 'account_members_001'
down_revision = 'client_contacts_gc_link_001'
branch_labels = None
depends_on = None


def upgrade():
    # ── 1. member_relationship_types ────────────────────────────────────────
    op.create_table(
        'member_relationship_types',
        sa.Column('id',          sa.Integer,      nullable=False),
        sa.Column('code',        sa.String(64),   nullable=False),
        sa.Column('label',       sa.String(128),  nullable=False),
        sa.Column('member_type', sa.String(16),   nullable=False),
        sa.Column('is_active',   sa.Boolean(),    nullable=False, server_default='true'),
        sa.Column('sort_order',  sa.Integer(),    nullable=False, server_default='0'),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('code', name='uq_mrt_code'),
    )

    # Seed default relationship types
    op.execute("""
        INSERT INTO member_relationship_types (code, label, member_type, is_active, sort_order) VALUES
        ('primary',     'Primary Insured',        'insured', true,  10),
        ('spouse',      'Spouse / Partner',        'insured', true,  20),
        ('dependent',   'Dependent',               'insured', true,  30),
        ('owner',       'Owner / Principal',       'contact', true,  10),
        ('director',    'Director',                'contact', true,  20),
        ('accountant',  'Accountant / Comptroller','contact', true,  30),
        ('employee',    'Employee',                'contact', true,  40),
        ('other',       'Other',                   'both',    true,  99)
    """)

    # ── 2. account_members ──────────────────────────────────────────────────
    op.create_table(
        'account_members',
        sa.Column('id',                sa.Integer,       nullable=False),
        sa.Column('customer_code',     sa.String(6),     nullable=False),
        sa.Column('member_type',       sa.String(16),    nullable=False),
        sa.Column('relationship',      sa.String(64),    nullable=True),
        sa.Column('first_name',        sa.String(64),    nullable=False),
        sa.Column('last_name',         sa.String(64),    nullable=True),
        sa.Column('dob',               sa.Date(),        nullable=True),
        sa.Column('phones',            sa.JSON(),        nullable=True),
        sa.Column('emails',            sa.JSON(),        nullable=True),
        sa.Column('is_primary',        sa.Boolean(),     nullable=False, server_default='false'),
        sa.Column('notes',             sa.Text(),        nullable=True),
        sa.Column('google_contact_id', sa.Integer(),     nullable=True),
        sa.Column('created_at',        sa.DateTime(),    nullable=False, server_default=sa.func.now()),
        sa.Column('updated_at',        sa.DateTime(),    nullable=False, server_default=sa.func.now()),
        sa.ForeignKeyConstraint(['customer_code'],     ['client.customer_code'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['google_contact_id'], ['google_contact.id'],    ondelete='SET NULL'),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index('ix_account_members_customer_code', 'account_members', ['customer_code'])
    op.create_index('ix_account_members_google_contact_id', 'account_members', ['google_contact_id'])

    # ── 3. policy_insureds ──────────────────────────────────────────────────
    op.create_table(
        'policy_insureds',
        sa.Column('id',        sa.Integer(),   nullable=False),
        sa.Column('policy_id', sa.Integer(),   nullable=False),
        sa.Column('member_id', sa.Integer(),   nullable=False),
        sa.Column('role',      sa.String(32),  nullable=False, server_default='named_insured'),
        sa.ForeignKeyConstraint(['policy_id'], ['policy.id'],          ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['member_id'], ['account_members.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('policy_id', 'member_id', name='uq_policy_insured'),
    )
    op.create_index('ix_policy_insureds_policy_id', 'policy_insureds', ['policy_id'])
    op.create_index('ix_policy_insureds_member_id', 'policy_insureds', ['member_id'])

    # ── 4. Add matched_member_id to google_contact ──────────────────────────
    op.add_column('google_contact',
        sa.Column('matched_member_id', sa.Integer(), nullable=True)
    )
    op.create_foreign_key(
        'fk_google_contact_matched_member',
        'google_contact', 'account_members',
        ['matched_member_id'], ['id'],
        ondelete='SET NULL',
    )
    op.create_index('ix_google_contact_matched_member_id', 'google_contact', ['matched_member_id'])

    # ── 5. Drop FK constraints on matched_client_id and best_candidate_id ──
    # (keep the columns as plain strings for backward-compat display)
    with op.batch_alter_table('google_contact') as batch_op:
        # Drop the FK constraints by their inferred names
        try:
            batch_op.drop_constraint('google_contact_matched_client_id_fkey', type_='foreignkey')
        except Exception:
            pass  # may differ by Postgres version or not exist
        try:
            batch_op.drop_constraint('google_contact_best_candidate_id_fkey', type_='foreignkey')
        except Exception:
            pass

    # ── 6. Data migration ────────────────────────────────────────────────────
    conn = op.get_bind()

    # 6a. Personal clients: first_name → primary insured member
    #     first_name_2 → spouse member
    rows = conn.execute(sa.text("""
        SELECT customer_code, customer_type, first_name, last_name,
               first_name_2, last_name_2
        FROM client
        WHERE first_name IS NOT NULL AND first_name != ''
    """)).fetchall()

    for row in rows:
        ctype = row[1] or 'personal'
        mtype = 'insured' if ctype == 'personal' else 'contact'

        # Primary member from first_name/last_name
        conn.execute(sa.text("""
            INSERT INTO account_members
              (customer_code, member_type, relationship, first_name, last_name,
               phones, emails, is_primary, created_at, updated_at)
            VALUES
              (:code, :mtype, 'primary', :fn, :ln,
               '[]'::jsonb, '[]'::jsonb, true, now(), now())
        """), {
            'code':  row[0],
            'mtype': mtype,
            'fn':    row[2] or '',
            'ln':    row[3],
        })

        # Spouse from first_name_2/last_name_2 (personal only)
        if ctype == 'personal' and row[4] and row[4].strip():
            conn.execute(sa.text("""
                INSERT INTO account_members
                  (customer_code, member_type, relationship, first_name, last_name,
                   phones, emails, is_primary, created_at, updated_at)
                VALUES
                  (:code, 'insured', 'spouse', :fn2, :ln2,
                   '[]'::jsonb, '[]'::jsonb, false, now(), now())
            """), {
                'code': row[0],
                'fn2':  row[4] or '',
                'ln2':  row[5],
            })

    # 6b. ClientContacts → AccountMember
    cc_rows = conn.execute(sa.text("""
        SELECT cc.id, cc.customer_code, cc.first_name, cc.last_name,
               cc.role, cc.phone, cc.email, cc.is_primary, cc.notes,
               cc.google_contact_id, c.customer_type
        FROM client_contacts cc
        JOIN client c ON c.customer_code = cc.customer_code
    """)).fetchall()

    for cc in cc_rows:
        ctype = cc[10] or 'personal'
        mtype = 'contact' if ctype == 'commercial' else 'insured'
        # Map old free-text role to closest enum code
        role_raw = (cc[4] or '').lower()
        if 'owner' in role_raw or 'principal' in role_raw:
            rel = 'owner'
        elif 'director' in role_raw:
            rel = 'director'
        elif 'account' in role_raw or 'comptroll' in role_raw:
            rel = 'accountant'
        elif 'employee' in role_raw:
            rel = 'employee'
        elif 'spouse' in role_raw or 'partner' in role_raw:
            rel = 'spouse'
        else:
            rel = 'other'

        phone_val = cc[5]
        email_val = cc[6]
        phones_json = f'[{{"type":"main","number":"{phone_val}"}}]' if phone_val else '[]'
        emails_json = f'[{{"type":"main","email":"{email_val}"}}]' if email_val else '[]'

        conn.execute(sa.text("""
            INSERT INTO account_members
              (customer_code, member_type, relationship, first_name, last_name,
               phones, emails, is_primary, notes, google_contact_id, created_at, updated_at)
            VALUES
              (:code, :mtype, :rel, :fn, :ln,
               CAST(:phones AS jsonb), CAST(:emails AS jsonb), :primary, :notes, :gc_id, now(), now())
        """), {
            'code':    cc[1],
            'mtype':   mtype,
            'rel':     rel,
            'fn':      cc[2] or '',
            'ln':      cc[3],
            'phones':  phones_json,
            'emails':  emails_json,
            'primary': bool(cc[7]),
            'notes':   cc[8],
            'gc_id':   cc[9],
        })

    # 6c. PolicyInsured: link every policy to all insured members of its account
    #     (migration default — users can trim later)
    conn.execute(sa.text("""
        INSERT INTO policy_insureds (policy_id, member_id, role)
        SELECT p.id, am.id, 'named_insured'
        FROM policy p
        JOIN account_members am ON am.customer_code = p.client_customer_code
            AND am.member_type = 'insured'
        ON CONFLICT (policy_id, member_id) DO NOTHING
    """))

    # 6d. GoogleContact approved matches → AccountMember.google_contact_id + matched_member_id
    gc_rows = conn.execute(sa.text("""
        SELECT gc.id, gc.matched_client_id
        FROM google_contact gc
        WHERE gc.match_status = 'approved' AND gc.matched_client_id IS NOT NULL
    """)).fetchall()

    for gc in gc_rows:
        # Find the primary insured member for the matched client
        member = conn.execute(sa.text("""
            SELECT id FROM account_members
            WHERE customer_code = :code AND is_primary = true
            ORDER BY id LIMIT 1
        """), {'code': gc[1]}).fetchone()

        if member:
            # Set AccountMember.google_contact_id
            conn.execute(sa.text("""
                UPDATE account_members SET google_contact_id = :gc_id
                WHERE id = :m_id AND google_contact_id IS NULL
            """), {'gc_id': gc[0], 'm_id': member[0]})
            # Set GoogleContact.matched_member_id
            conn.execute(sa.text("""
                UPDATE google_contact SET matched_member_id = :m_id
                WHERE id = :gc_id
            """), {'m_id': member[0], 'gc_id': gc[0]})

    # ── 7. Drop google_contact_clients table ────────────────────────────────
    op.drop_table('google_contact_clients')


def downgrade():
    # Re-create google_contact_clients
    op.create_table(
        'google_contact_clients',
        sa.Column('id',                sa.Integer(),   nullable=False),
        sa.Column('google_contact_id', sa.Integer(),   nullable=False),
        sa.Column('customer_code',     sa.String(6),   nullable=False),
        sa.Column('label',             sa.String(64),  nullable=True),
        sa.Column('created_at',        sa.DateTime(),  nullable=False),
        sa.ForeignKeyConstraint(['google_contact_id'], ['google_contact.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['customer_code'],     ['client.customer_code'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('google_contact_id', 'customer_code', name='uq_gc_client_link'),
    )

    # Remove matched_member_id from google_contact
    op.drop_index('ix_google_contact_matched_member_id', table_name='google_contact')
    op.drop_constraint('fk_google_contact_matched_member', 'google_contact', type_='foreignkey')
    op.drop_column('google_contact', 'matched_member_id')

    # Restore FK constraints on matched_client_id and best_candidate_id
    op.create_foreign_key(
        'google_contact_matched_client_id_fkey',
        'google_contact', 'client',
        ['matched_client_id'], ['customer_code'],
        ondelete='SET NULL',
    )
    op.create_foreign_key(
        'google_contact_best_candidate_id_fkey',
        'google_contact', 'client',
        ['best_candidate_id'], ['customer_code'],
        ondelete='SET NULL',
    )

    op.drop_index('ix_policy_insureds_member_id', table_name='policy_insureds')
    op.drop_index('ix_policy_insureds_policy_id', table_name='policy_insureds')
    op.drop_table('policy_insureds')

    op.drop_index('ix_account_members_google_contact_id', table_name='account_members')
    op.drop_index('ix_account_members_customer_code', table_name='account_members')
    op.drop_table('account_members')

    op.drop_table('member_relationship_types')
