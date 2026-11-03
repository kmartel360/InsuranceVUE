-- DBA-reviewed cleanup of exactly nine confirmed migration-error Accounts.
-- DEFAULT: REHEARSAL ONLY (ROLLBACK at end). No physical files are removed.
-- Run against an isolated restored copy first. Use a short maintenance window.
BEGIN;
SET LOCAL lock_timeout = '2s';
SET LOCAL statement_timeout = '15s';

-- Prevent dependency changes during the guard checks and deletion.
LOCK TABLE
    public.account, public.account_member_links, public.policy,
    public.policy_term, public.policy_transactions, public.policy_insureds,
    public.auto_policy, public.auto_driver, public.auto_vehicle,
    public.auto_change_log, public.home_policy,
    public.commercial_policy_coverage, public.billing_ledger,
    public.commission_calculations, public.statement_items,
    public.client_activities, public.client_document, public.documents,
    public.document_generation_log, public.referral, public.google_contact,
    public.google_contact_clients, public.home_policy_change_log,
    public.commercial_coverage_change_log
IN SHARE ROW EXCLUSIVE MODE;

CREATE TEMP TABLE cleanup_accounts (
    code varchar(6) PRIMARY KEY,
    version integer NOT NULL,
    link_id integer NOT NULL
) ON COMMIT DROP;
INSERT INTO cleanup_accounts VALUES
    ('188015', 2, 235), ('261689', 1, 5), ('425641', 1, 1),
    ('467391', 2, 11), ('509969', 2, 314), ('688675', 2, 6),
    ('842254', 2, 14), ('868903', 6, 289), ('888887', 3, 275);

DO $$
BEGIN
    IF (SELECT count(*) FROM public.account a JOIN cleanup_accounts c
        ON a.customer_code = c.code AND a._version = c.version) <> 9 THEN
        RAISE EXCEPTION 'Account missing/version changed. Refresh and review the cleanup.';
    END IF;
    IF (SELECT count(*) FROM public.account_member_links
        WHERE customer_code IN (SELECT code FROM cleanup_accounts)) <> 9
       OR (SELECT count(*) FROM public.account_member_links l JOIN cleanup_accounts c
           ON l.id = c.link_id AND l.customer_code = c.code) <> 9 THEN
        RAISE EXCEPTION 'Member link scope changed.';
    END IF;
    IF (SELECT count(*) FROM public.policy WHERE client_customer_code IN
        (SELECT code FROM cleanup_accounts)) <> 1
       OR NOT EXISTS (SELECT FROM public.policy WHERE id = 358
           AND client_customer_code = '868903' AND current_term_id = 643)
       OR (SELECT count(*) FROM public.policy_term WHERE policy_id = 358
           OR client_customer_code IN (SELECT code FROM cleanup_accounts)) <> 1
       OR NOT EXISTS (SELECT FROM public.policy_term WHERE id = 643
           AND policy_id = 358 AND client_customer_code = '868903'
           AND policy_status = 'pending' AND issued_at IS NULL
           AND auto_policy_id = 64 AND home_policy_id IS NULL) THEN
        RAISE EXCEPTION 'Quote/identity changed or additional terms exist.';
    END IF;
    IF EXISTS (SELECT FROM public.policy_transactions WHERE policy_id = 643
        OR client_customer_code IN (SELECT code FROM cleanup_accounts))
       OR EXISTS (SELECT FROM public.billing_ledger WHERE policy_id = 643)
       OR EXISTS (SELECT FROM public.commission_calculations WHERE policy_id = 643)
       OR EXISTS (SELECT FROM public.statement_items WHERE policy_id = 643) THEN
        RAISE EXCEPTION 'Financial history exists. Do not delete.';
    END IF;
    IF (SELECT count(*) FROM public.policy_insureds WHERE policy_id = 643) <> 1
       OR NOT EXISTS (SELECT FROM public.policy_insureds WHERE policy_id = 643
           AND member_id = 295) THEN
        RAISE EXCEPTION 'Insured selection changed.';
    END IF;
    IF (SELECT count(*) FROM public.auto_policy WHERE linked_policy_id = 643
        OR client_customer_code IN (SELECT code FROM cleanup_accounts)) <> 1
       OR NOT EXISTS (SELECT FROM public.auto_policy WHERE id = 64
           AND linked_policy_id = 643 AND client_customer_code = '868903')
       OR EXISTS (SELECT FROM public.policy_term WHERE auto_policy_id = 64 AND id <> 643)
       OR EXISTS (SELECT FROM public.auto_driver WHERE auto_policy_id = 64)
       OR EXISTS (SELECT FROM public.auto_vehicle WHERE auto_policy_id = 64)
       OR EXISTS (SELECT FROM public.auto_change_log WHERE auto_policy_id = 64)
       OR EXISTS (SELECT FROM public.home_policy WHERE linked_policy_id = 643
           OR client_customer_code IN (SELECT code FROM cleanup_accounts))
       OR EXISTS (SELECT FROM public.commercial_policy_coverage WHERE policy_id = 643
           OR client_customer_code IN (SELECT code FROM cleanup_accounts)) THEN
        RAISE EXCEPTION 'Coverage attachments changed. Review before deleting.';
    END IF;
    IF (SELECT count(*) FROM public.client_activities WHERE client_customer_code IN
        (SELECT code FROM cleanup_accounts) OR related_policy_id = 643) <> 4
       OR (SELECT count(*) FROM public.client_activities WHERE
           (id IN (20,21,22) AND client_customer_code = '842254')
           OR (id = 541 AND client_customer_code = '868903')) <> 4
       OR (SELECT count(*) FROM public.documents WHERE client_customer_code IN
           (SELECT code FROM cleanup_accounts) OR policy_id = 643) <> 3
       OR (SELECT count(*) FROM public.documents WHERE id IN (37,38,39)
           AND client_customer_code = '842254' AND policy_id IS NULL) <> 3 THEN
        RAISE EXCEPTION 'Document/activity scope changed.';
    END IF;
    IF EXISTS (SELECT FROM public.client_document WHERE policy_id = 643
        OR client_customer_code IN (SELECT code FROM cleanup_accounts))
       OR EXISTS (SELECT FROM public.document_generation_log
           WHERE client_customer_code IN (SELECT code FROM cleanup_accounts)
              OR document_id IN (37,38,39))
       OR EXISTS (SELECT FROM public.referral WHERE
           referrer_customer_code IN (SELECT code FROM cleanup_accounts)
           OR converted_customer_code IN (SELECT code FROM cleanup_accounts))
       OR EXISTS (SELECT FROM public.google_contact_clients WHERE customer_code IN
           (SELECT code FROM cleanup_accounts))
       OR EXISTS (SELECT FROM public.google_contact WHERE
           best_candidate_id IN (SELECT code FROM cleanup_accounts))
       OR (SELECT count(*) FROM public.google_contact WHERE matched_client_id IN
           (SELECT code FROM cleanup_accounts)) <> 1
       OR NOT EXISTS (SELECT FROM public.google_contact WHERE id = 403
           AND matched_client_id = '467391') THEN
        RAISE EXCEPTION 'Additional reference/Google scope changed.';
    END IF;
    IF EXISTS (SELECT FROM public.client_activities WHERE related_document_id IN (37,38,39)
        AND id NOT IN (20,21,22,541))
       OR EXISTS (SELECT FROM public.auto_change_log WHERE change_document_id IN (37,38,39))
       OR EXISTS (SELECT FROM public.home_policy_change_log WHERE change_document_id IN (37,38,39))
       OR EXISTS (SELECT FROM public.commercial_coverage_change_log WHERE change_document_id IN (37,38,39))
       OR EXISTS (SELECT FROM public.policy WHERE current_term_id = 643 AND id <> 358) THEN
        RAISE EXCEPTION 'External records use the quote or documents.';
    END IF;
END $$;

-- Preserve complete database before-states, including document storage paths.
-- These audit records are private customer data; do not export to source control.
INSERT INTO public.audit_logs (
    operator, operation, entity_type, entity_id, changes, note, timestamp
)
SELECT session_user, 'migration_cleanup', kind, record_id,
       json_build_object('before', before_state)::text,
       'User-approved migration-error cleanup; preserve global Members and Google contacts.',
       CURRENT_TIMESTAMP
FROM (
    SELECT 'account' AS kind, a.customer_code AS record_id, to_jsonb(a) AS before_state
    FROM public.account a JOIN cleanup_accounts c ON c.code = a.customer_code
    UNION ALL
    SELECT 'account_member_link', l.id::text, to_jsonb(l)
    FROM public.account_member_links l WHERE customer_code IN (SELECT code FROM cleanup_accounts)
    UNION ALL
    SELECT 'client_activity', a.id::text, to_jsonb(a) FROM public.client_activities a WHERE id IN (20,21,22,541)
    UNION ALL
    SELECT 'document', d.id::text, to_jsonb(d) FROM public.documents d WHERE id IN (37,38,39)
    UNION ALL
    SELECT 'policy_identity', p.id::text, to_jsonb(p) FROM public.policy p WHERE id = 358
    UNION ALL
    SELECT 'policy_term', p.id::text, to_jsonb(p) FROM public.policy_term p WHERE id = 643
    UNION ALL
    SELECT 'policy_insured', p.id::text, to_jsonb(p) FROM public.policy_insureds p WHERE policy_id = 643
    UNION ALL
    SELECT 'auto_policy', p.id::text, to_jsonb(p) FROM public.auto_policy p WHERE id = 64
    UNION ALL
    SELECT 'google_contact', g.id::text, to_jsonb(g) FROM public.google_contact g WHERE id = 403
) AS snapshots;

-- Preserve Google Member/company matches; clear only the invalid Account match.
UPDATE public.google_contact
SET matched_client_id = NULL,
    match_status = CASE
        WHEN matched_member_id IS NULL AND matched_insurance_company_id IS NULL
            THEN 'pending'
        ELSE match_status
    END,
    updated_at = CURRENT_TIMESTAMP
WHERE id = 403 AND matched_client_id = '467391';

DELETE FROM public.client_activities WHERE id IN (20,21,22,541);
DELETE FROM public.documents WHERE id IN (37,38,39);
DELETE FROM public.policy_insureds WHERE policy_id = 643;
UPDATE public.policy SET current_term_id = NULL WHERE id = 358;
UPDATE public.policy_term SET auto_policy_id = NULL WHERE id = 643;
DELETE FROM public.auto_policy WHERE id = 64;
DELETE FROM public.policy_term WHERE id = 643;
DELETE FROM public.policy WHERE id = 358;
DELETE FROM public.account_member_links WHERE customer_code IN (SELECT code FROM cleanup_accounts);
DELETE FROM public.account WHERE customer_code IN (SELECT code FROM cleanup_accounts);

SELECT count(*) AS remaining_target_accounts
FROM public.account WHERE customer_code IN (SELECT code FROM cleanup_accounts);

-- REHEARSAL DEFAULT: all database changes above are rolled back.
-- After successful rehearsal and explicit production approval, replace with COMMIT.
ROLLBACK;
