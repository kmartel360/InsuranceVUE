-- User-approved removal of eight default-only Account addresses.
-- Run the entire file in pgAdmin Query Tool. Members and Policies are untouched.
BEGIN;
SET LOCAL lock_timeout = '2s';
SET LOCAL statement_timeout = '15s';

CREATE TEMP TABLE province_clear_targets (
    customer_code text PRIMARY KEY, expected_version integer
) ON COMMIT DROP;
INSERT INTO province_clear_targets VALUES
('128348',2), ('284769',1), ('300033',2), ('318810',1),
('368298',1), ('453328',2), ('505584',3), ('973715',1);

SELECT a.customer_code
FROM public.account a JOIN province_clear_targets t USING (customer_code)
ORDER BY a.customer_code
FOR UPDATE OF a;

DO $$
BEGIN
    IF (
        SELECT COUNT(*) FROM public.account a
        JOIN province_clear_targets t USING (customer_code)
        WHERE a._version = t.expected_version
          AND a.province = 'ON'
          AND a.address1 IS NULL AND a.city IS NULL AND a.postal_code IS NULL
          AND (a.address2 IS NULL OR a.address2 = '')
    ) <> 8 THEN
        RAISE EXCEPTION 'Reviewed state changed or already repaired. No changes saved.';
    END IF;
END $$;

CREATE TEMP TABLE province_clear_before ON COMMIT DROP AS
SELECT a.customer_code, a._version, a.updated_at,
    json_build_object(
        'address1',a.address1, 'address2',a.address2, 'city',a.city,
        'province',a.province, 'postal_code',a.postal_code
    ) AS address
FROM public.account a JOIN province_clear_targets t USING (customer_code);

WITH changed AS (
    UPDATE public.account a
    SET address1 = NULL, address2 = NULL, city = NULL,
        province = NULL, postal_code = NULL,
        _version = a._version + 1, updated_at = CURRENT_DATE
    FROM province_clear_before b
    WHERE a.customer_code = b.customer_code
    RETURNING a.*
)
INSERT INTO public.audit_logs (
    operator, operation, entity_type, entity_id, changes, note, timestamp
)
SELECT 'kmartel@all-risks.com','update','account',a.customer_code,
    json_build_object(
        'address',json_build_object(
            'old',b.address,
            'new',json_build_object(
                'address1',a.address1, 'address2',a.address2, 'city',a.city,
                'province',a.province, 'postal_code',a.postal_code
            )
        ),
        '_version',json_build_object('old',b._version,'new',a._version),
        'updated_at',json_build_object('old',b.updated_at,'new',a.updated_at)
    )::text,
    'User-approved removal of default ON-only Account address.',
    CURRENT_TIMESTAMP
FROM changed a JOIN province_clear_before b USING (customer_code);

DO $$
BEGIN
    IF (
        SELECT COUNT(*) FROM public.account a
        JOIN province_clear_targets t USING (customer_code)
        WHERE a._version = t.expected_version + 1
          AND a.address1 IS NULL AND a.address2 IS NULL AND a.city IS NULL
          AND a.province IS NULL AND a.postal_code IS NULL
    ) <> 8 THEN
        RAISE EXCEPTION 'Address clearing verification failed; no changes saved.';
    END IF;
END $$;

SELECT a.customer_code, a.name, a.province, a._version
FROM public.account a JOIN province_clear_targets t USING (customer_code)
ORDER BY a.customer_code;

COMMIT;
