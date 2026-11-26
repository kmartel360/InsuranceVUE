-- User-run repair in insurance_db: normalize only Member-equivalent name formatting.
-- Does not change Members, addresses, customer codes, document paths or financials.
BEGIN;
SET LOCAL lock_timeout = '2s';
SET LOCAL statement_timeout = '15s';

LOCK TABLE public.account, public.account_member_links, public.account_members
    IN SHARE ROW EXCLUSIVE MODE;

CREATE TEMP TABLE account_name_repair ON COMMIT DROP AS
WITH defining AS (
    SELECT a.customer_code, a.customer_type, l.id, l.is_primary,
        ROW_NUMBER() OVER (
            PARTITION BY a.customer_code ORDER BY l.is_primary DESC, l.id
        ) AS position,
        CASE WHEN a.customer_type = 'commercial'
            THEN BTRIM(COALESCE(m.company_name, ''))
            ELSE BTRIM(COALESCE(m.first_name, '') || ' ' || COALESCE(m.last_name, ''))
        END AS member_name,
        BTRIM(COALESCE(m.last_name, '')) || ', ' ||
            BTRIM(COALESCE(m.first_name, '')) AS legacy_name
    FROM public.account a
    JOIN public.account_member_links l
        ON l.customer_code = a.customer_code AND l.end_date IS NULL
        AND l.member_type = CASE
            WHEN a.customer_type = 'commercial' THEN 'entity' ELSE 'insured' END
    JOIN public.account_members m ON m.id = l.member_id
), proposed AS (
    SELECT customer_code,
        STRING_AGG(member_name, ' & ' ORDER BY is_primary DESC, id)
            FILTER (WHERE member_name <> '') AS proposed_name,
        STRING_AGG(legacy_name, ' & ' ORDER BY is_primary DESC, id)
            AS legacy_name
    FROM defining
    WHERE customer_type <> 'commercial' OR position = 1
    GROUP BY customer_code
)
SELECT a.customer_code, a.name AS old_name, a._version AS old_version,
    a.updated_at AS old_updated_at, p.proposed_name,
    BTRIM(a.name) = p.proposed_name OR (
        a.customer_type = 'personal' AND BTRIM(a.name) = p.legacy_name
    ) AS formatting_only
FROM public.account a
JOIN proposed p ON p.customer_code = a.customer_code
WHERE a.name IS DISTINCT FROM p.proposed_name;

DO $$
DECLARE
    candidate_count INTEGER;
BEGIN
    SELECT COUNT(*) INTO candidate_count FROM account_name_repair;
    IF candidate_count = 0 THEN
        RAISE NOTICE 'Names already match; nothing to change.';
    ELSIF candidate_count <> 72 OR EXISTS (
        SELECT FROM account_name_repair
        WHERE formatting_only IS DISTINCT FROM TRUE
           OR proposed_name IS NULL
           OR LENGTH(proposed_name) NOT BETWEEN 1 AND 128
           OR old_version < 1
    ) THEN
        RAISE EXCEPTION
            'Name review scope changed (% candidates) or a non-formatting difference exists. Recheck first.',
            candidate_count;
    END IF;
END $$;

WITH repaired AS (
    UPDATE public.account a
    SET name = r.proposed_name,
        _version = a._version + 1,
        updated_at = CURRENT_DATE
    FROM account_name_repair r
    WHERE a.customer_code = r.customer_code
      AND a.name = r.old_name
      AND a._version = r.old_version
    RETURNING a.customer_code, a.name, a._version, a.updated_at
)
INSERT INTO public.audit_logs (
    operator, operation, entity_type, entity_id, changes, note, timestamp
)
SELECT
    'kmartel@all-risks.com', 'update', 'account', repaired.customer_code,
    json_build_object(
        'name', json_build_object('old', r.old_name, 'new', repaired.name),
        '_version', json_build_object('old', r.old_version, 'new', repaired._version),
        'updated_at', json_build_object('old', r.old_updated_at, 'new', repaired.updated_at)
    )::text,
    'User-approved Member-derived Account name formatting normalization.',
    CURRENT_TIMESTAMP
FROM repaired
JOIN account_name_repair r USING (customer_code);

-- Display the exact before/after changes.
SELECT r.customer_code, r.old_name, a.name AS new_name, a._version
FROM account_name_repair r
JOIN public.account a USING (customer_code)
ORDER BY r.customer_code;

DO $$
BEGIN
    IF EXISTS (
        SELECT FROM account_name_repair r
        JOIN public.account a USING (customer_code)
        WHERE a.name IS DISTINCT FROM r.proposed_name
           OR a._version <> r.old_version + 1
    ) THEN
        RAISE EXCEPTION 'Name/version verification failed; transaction must be rolled back.';
    END IF;
END $$;

COMMIT;
