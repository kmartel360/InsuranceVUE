-- User-approved one-off historical correction, not a general history bypass.
-- 490: statement month 2025-11. Remove migration artifacts 796 and 984.
-- 640 and 644 were handled by the user and are deliberately untouched.
-- Run the ENTIRE file in pgAdmin Query Tool. Includes COMMIT.
BEGIN;
SET LOCAL lock_timeout = '2s';
SET LOCAL statement_timeout = '15s';

LOCK TABLE public.policy, public.policy_term, public.policy_transactions,
    public.commission_allocations, public.commission_calculations,
    public.billing_ledger, public.statement_items, public.auto_change_log,
    public.home_policy_change_log, public.commercial_coverage_change_log
    IN SHARE ROW EXCLUSIVE MODE;

DO $$
BEGIN
    IF (
        SELECT COUNT(*) FROM public.policy_term p
        JOIN (VALUES (340,59,758),(172,62,569),(64,279,742)) v(term_id,identity_id,current_id)
            ON p.id=v.term_id AND p.policy_id=v.identity_id
        JOIN public.policy i ON i.id=p.policy_id
        WHERE p._version=1 AND p.policy_status='renewed' AND p.is_active IS FALSE
          AND i.current_term_id=v.current_id
    ) <> 3 THEN
        RAISE EXCEPTION 'Historical term versions or current-term pointers changed. Recheck.';
    END IF;
    IF NOT EXISTS (
        SELECT FROM public.policy_transactions
        WHERE id=490 AND policy_id=340 AND transaction_type='NBS'
          AND statement_month IS NULL AND premium=283.00
          AND gross_commission=56.60 AND actual_commission=36.79
          AND status='confirmed' AND reconciled IS FALSE AND deleted_at IS NULL
    ) OR (
        SELECT COUNT(*) FROM public.policy_transactions
        WHERE ((id=796 AND policy_id=172 AND start_date=DATE '2026-01-03'
                    AND gross_commission IS NULL AND statement_month IS NULL)
            OR (id=984 AND policy_id=64 AND start_date=DATE '2025-12-07'
                    AND gross_commission=0 AND statement_month='2025-12'))
          AND transaction_type='REI' AND premium IS NULL AND actual_commission=0
          AND status='confirmed' AND reconciled IS FALSE AND deleted_at IS NULL
    ) <> 2 THEN
        RAISE EXCEPTION 'Reviewed transaction state changed or repair already applied.';
    END IF;
    IF EXISTS (
        SELECT FROM public.policy_transactions
        WHERE policy_id IN (64,172,340)
          AND (reconciled OR status='paid')
    ) OR EXISTS (
        SELECT FROM public.statement_items
        WHERE policy_id IN (64,172,340) OR policy_event_id IN (490,796,984)
    ) OR EXISTS (
        SELECT FROM public.auto_change_log WHERE linked_policy_event_id IN (490,796,984)
    ) OR EXISTS (
        SELECT FROM public.home_policy_change_log WHERE linked_policy_event_id IN (490,796,984)
    ) OR EXISTS (
        SELECT FROM public.commercial_coverage_change_log WHERE linked_policy_event_id IN (490,796,984)
    ) THEN
        RAISE EXCEPTION 'Protected financial or coverage dependencies exist.';
    END IF;
    -- The only reviewed ledger row is the zero earned accrual for 796.
    IF (SELECT COUNT(*) FROM public.billing_ledger WHERE policy_id IN (64,172,340)) <> 1
        OR NOT EXISTS (
            SELECT FROM public.billing_ledger
            WHERE id=95 AND policy_id=172 AND policy_event_id=796
              AND entry_type='COMMISSION_EARNED' AND amount=0 AND reconciled IS FALSE
        ) THEN
        RAISE EXCEPTION 'Ledger dependency scope changed.';
    END IF;
    IF (SELECT COUNT(*) FROM public.commission_allocations WHERE transaction_id IN (796,984)) <> 6
        OR EXISTS (
            SELECT FROM public.commission_allocations
            WHERE transaction_id IN (796,984) AND amount IS DISTINCT FROM 0
        ) OR (SELECT COUNT(*) FROM public.commission_calculations WHERE policy_event_id IN (796,984)) <> 1
        OR NOT EXISTS (
            SELECT FROM public.commission_calculations
            WHERE id=2828 AND policy_id=172 AND policy_event_id=796
              AND premium=0 AND total_commission=0 AND brokerage_amount=0
              AND branch_amount=0 AND user_amount=0
        ) THEN
        RAISE EXCEPTION 'Zero-allocation or legacy calculation scope changed.';
    END IF;
    -- Removing these REIs must not undo any cancellation or financial effect.
    IF (SELECT ARRAY_AGG(id ORDER BY id) FROM public.policy_transactions WHERE policy_id=64)
            IS DISTINCT FROM ARRAY[120,984]
        OR (SELECT ARRAY_AGG(id ORDER BY id) FROM public.policy_transactions WHERE policy_id=172)
            IS DISTINCT FROM ARRAY[278,279,796]
        OR EXISTS (
            SELECT FROM public.policy_transactions
            WHERE policy_id IN (64,172)
              AND (deleted_at IS NOT NULL OR transaction_type NOT IN ('NBS','PCH','REI'))
        ) THEN
        RAISE EXCEPTION 'Term lifecycle history changed; removal needs another review.';
    END IF;
END $$;

CREATE TEMP TABLE reviewed_transaction_before ON COMMIT DROP AS
SELECT t.id, to_jsonb(t) AS transaction,
    COALESCE((SELECT jsonb_agg(to_jsonb(a) ORDER BY a.id)
        FROM public.commission_allocations a WHERE a.transaction_id=t.id),'[]'::jsonb) AS allocations,
    COALESCE((SELECT jsonb_agg(to_jsonb(b) ORDER BY b.id)
        FROM public.billing_ledger b WHERE b.policy_event_id=t.id),'[]'::jsonb) AS ledger,
    COALESCE((SELECT jsonb_agg(to_jsonb(c) ORDER BY c.id)
        FROM public.commission_calculations c WHERE c.policy_event_id=t.id),'[]'::jsonb) AS legacy_calculations
FROM public.policy_transactions t WHERE t.id IN (490,796,984);

CREATE TEMP TABLE reviewed_term_before ON COMMIT DROP AS
SELECT id, to_jsonb(p) AS before FROM public.policy_term p WHERE id IN (64,172,340);

UPDATE public.policy_transactions
SET statement_month='2025-11', updated_at=CURRENT_TIMESTAMP
WHERE id=490;

DELETE FROM public.billing_ledger WHERE id=95;
DELETE FROM public.commission_calculations WHERE id=2828;
DELETE FROM public.commission_allocations WHERE transaction_id IN (796,984);
DELETE FROM public.policy_transactions WHERE id IN (796,984);

-- Rebuild the same effective-date/ID-ordered cache as the application.
-- Monetary/lifecycle projections are unchanged: removed REIs have NULL premium,
-- zero agent commission and no cancellation to reverse.
UPDATE public.policy_term p
SET _version=p._version+1, updated_at=CURRENT_DATE,
    events_json=json_build_object(
        'events',COALESCE((
            SELECT json_agg(json_build_object(
                'id',t.id, 'policy_number',t.policy_number,
                'transaction_type',t.transaction_type, 'status',t.status,
                'start_date',t.start_date, 'expiry_date',t.expiry_date,
                'transaction_date',t.transaction_date, 'premium',t.premium,
                'commission_rate',t.commission_rate, 'actual_commission',t.actual_commission,
                'statement_month',t.statement_month, 'line_of_business_id',t.line_of_business_id,
                'insurance_company_id',t.insurance_company_id, 'notes',t.notes
            ) ORDER BY t.start_date NULLS FIRST,t.id)
            FROM public.policy_transactions t WHERE t.policy_id=p.id AND t.deleted_at IS NULL
        ),'[]'::json),
        'is_active',p.is_active, 'latest_premium',COALESCE(p.latest_premium,0)
    )
WHERE p.id IN (64,172,340);

INSERT INTO public.audit_logs (operator,operation,entity_type,entity_id,changes,note,timestamp)
SELECT 'kmartel@all-risks.com',
    CASE WHEN b.id=490 THEN 'update' ELSE 'delete' END,
    'policy_transaction',b.id::text,
    jsonb_build_object(
        'before',to_jsonb(b)-'id',
        'after',(SELECT to_jsonb(t) FROM public.policy_transactions t WHERE t.id=b.id)
    )::text,
    'User-approved historical month correction / removal of reviewed REI migration artifacts.',
    CURRENT_TIMESTAMP
FROM reviewed_transaction_before b
UNION ALL
SELECT 'kmartel@all-risks.com','update','policy_term',p.id::text,
    jsonb_build_object('before',b.before,'after',to_jsonb(p))::text,
    'Historical transaction repair: refresh cached history and advance aggregate version; current renewal unchanged.',
    CURRENT_TIMESTAMP
FROM public.policy_term p JOIN reviewed_term_before b USING(id);

DO $$
BEGIN
    IF EXISTS (SELECT FROM public.policy_transactions WHERE id IN (796,984))
        OR NOT EXISTS (SELECT FROM public.policy_transactions WHERE id=490 AND statement_month='2025-11')
        OR EXISTS (
            SELECT FROM public.policy_term p JOIN reviewed_term_before b USING(id)
            WHERE p._version<>(b.before->>'_version')::integer+1
               OR (to_jsonb(p)-ARRAY['_version','updated_at','events_json'])
                   IS DISTINCT FROM (b.before-ARRAY['_version','updated_at','events_json'])
        ) THEN
        RAISE EXCEPTION 'Post-repair verification failed; transaction must roll back.';
    END IF;
END $$;

SELECT id,policy_id,transaction_type,statement_month
FROM public.policy_transactions WHERE id IN (490,640,644,796,984) ORDER BY id;
COMMIT;
