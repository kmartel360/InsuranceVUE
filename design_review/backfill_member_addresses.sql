-- Approved 14-Member address backfill. Run the entire file in pgAdmin Query Tool.
-- Preserves Account address fields; advances Member and Account versions.
-- A replay or changed review state aborts rather than overwriting any address.
BEGIN;
SET LOCAL lock_timeout = '2s';
SET LOCAL statement_timeout = '15s';

LOCK TABLE public.account, public.account_member_links, public.account_members
    IN SHARE ROW EXCLUSIVE MODE;

CREATE TEMP TABLE reviewed_addresses (
    customer_code text PRIMARY KEY, account_version integer,
    member_id integer UNIQUE, member_version integer,
    address1 text, address2 text, city text, province text, postal_code text
) ON COMMIT DROP;

INSERT INTO reviewed_addresses VALUES
('002484',4,174,1,'47 Cabana Drive',NULL,'Toronto','ON','M9L1L1'),
('014890',3,4,1,'2701-3100 Kirwin Ave',NULL,'Mississauga','ON','L5A3S6'),
('159777',2,79,1,'106 Rife Ave',NULL,'Cambridge','ON','N3C2G7'),
('232111',2,77,1,'1453 Paddington Court',NULL,'Burlington','ON','L7M 1W7'),
('260136',2,78,1,'11 Robindale Court',NULL,'Stoney Creek','ON','L8E 5S8'),
('346286',3,177,1,'300 Front St W Unit 3014','','Toronto','ON','M5V0E9'),
('349450',4,3,1,'451 Margert Street',NULL,'Cambridge','ON','N3H3X6'),
('488425',2,14,1,'6 Forsythe Avenue',NULL,'Kingston','ON','K7M2L8'),
('746287',2,120,1,'10 Appleby Court',NULL,'Etobicoke','ON','M9B5A2'),
('763542',3,169,1,'258 Hespeler Road Unit 18',NULL,'Cambridge','ON','N1R0C9'),
('769243',3,54,1,'23 Stoke Court',NULL,'Kitchener','ON','N2N1Z5'),
('899356',2,73,1,'13 Midhope Way',NULL,'Brampton','ON','L6Y5W5'),
('938609',4,76,1,'79 Goodwin Place',NULL,'Ariss','ON','N0B1B0'),
('995060',2,178,1,'6686 Tenth Line W',NULL,'Mississauga','ON','L5N5L4');

DO $$
BEGIN
    IF (
        SELECT COUNT(*)
        FROM reviewed_addresses r
        JOIN public.account a ON a.customer_code = r.customer_code
        JOIN public.account_members m ON m.id = r.member_id
        WHERE a.customer_type = 'personal'
          AND a._version = r.account_version AND m._version = r.member_version
          AND m.addresses::jsonb = '[]'::jsonb
          AND ROW(a.address1,a.address2,a.city,a.province,a.postal_code)
              IS NOT DISTINCT FROM ROW(r.address1,r.address2,r.city,r.province,r.postal_code)
          AND (
              SELECT COUNT(*) FROM public.account_member_links l
              WHERE l.member_id = r.member_id AND l.end_date IS NULL
          ) = 1
          AND (
              SELECT COUNT(*) FROM public.account_member_links l
              WHERE l.customer_code = r.customer_code AND l.end_date IS NULL
                AND l.member_type = 'insured' AND l.is_primary
          ) = 1
          AND EXISTS (
              SELECT FROM public.account_member_links l
              WHERE l.customer_code = r.customer_code AND l.member_id = r.member_id
                AND l.end_date IS NULL AND l.member_type = 'insured' AND l.is_primary
          )
    ) <> 14 THEN
        RAISE EXCEPTION 'Reviewed addresses, versions or Member links changed (or repair already applied). No changes saved.';
    END IF;
END $$;

CREATE TEMP TABLE address_backfill ON COMMIT DROP AS
SELECT r.*, m.addresses AS old_addresses, m.updated_at AS old_member_updated_at,
    a.updated_at AS old_account_updated_at,
    json_build_array(json_build_object(
        'type','mailing', 'is_primary',true,
        'address1',r.address1, 'address2',r.address2,
        'city',r.city, 'province',r.province, 'postal_code',r.postal_code
    )) AS new_addresses
FROM reviewed_addresses r
JOIN public.account_members m ON m.id = r.member_id
JOIN public.account a ON a.customer_code = r.customer_code;

UPDATE public.account_members m
SET addresses = b.new_addresses,
    _version = m._version + 1,
    updated_at = CURRENT_TIMESTAMP
FROM address_backfill b
WHERE m.id = b.member_id;

-- Invalidate loaded Account aggregates after a defining Member change.
UPDATE public.account a
SET _version = a._version + 1, updated_at = CURRENT_DATE
FROM address_backfill b
WHERE a.customer_code = b.customer_code;

INSERT INTO public.audit_logs (
    operator, operation, entity_type, entity_id, changes, note, timestamp
)
SELECT 'kmartel@all-risks.com','update','member',m.id::text,
    json_build_object(
        'addresses',json_build_object('old',b.old_addresses,'new',m.addresses),
        '_version',json_build_object('old',b.member_version,'new',m._version),
        'updated_at',json_build_object('old',b.old_member_updated_at,'new',m.updated_at),
        'source_account',b.customer_code
    )::text,
    'User-approved backfill of empty Member addresses from reviewed Account address.',
    CURRENT_TIMESTAMP
FROM address_backfill b JOIN public.account_members m ON m.id = b.member_id
UNION ALL
SELECT 'kmartel@all-risks.com','update','account',a.customer_code,
    json_build_object(
        '_version',json_build_object('old',b.account_version,'new',a._version),
        'updated_at',json_build_object('old',b.old_account_updated_at,'new',a.updated_at),
        'source_member_id',b.member_id
    )::text,
    'Account aggregate advanced for approved Member address backfill; Account address unchanged.',
    CURRENT_TIMESTAMP
FROM address_backfill b JOIN public.account a ON a.customer_code = b.customer_code;

DO $$
BEGIN
    IF (
        SELECT COUNT(*) FROM address_backfill b
        JOIN public.account a ON a.customer_code = b.customer_code
        JOIN public.account_members m ON m.id = b.member_id
        WHERE m.addresses::jsonb = b.new_addresses::jsonb
          AND m._version = b.member_version + 1
          AND a._version = b.account_version + 1
          AND ROW(a.address1,a.address2,a.city,a.province,a.postal_code)
              IS NOT DISTINCT FROM ROW(b.address1,b.address2,b.city,b.province,b.postal_code)
    ) <> 14 THEN
        RAISE EXCEPTION 'Address backfill verification failed; no changes saved.';
    END IF;
END $$;

SELECT a.customer_code, b.member_id, m.addresses,
    m._version AS member_version, a._version AS account_version
FROM address_backfill b
JOIN public.account a ON a.customer_code = b.customer_code
JOIN public.account_members m ON m.id = b.member_id
ORDER BY a.customer_code;

COMMIT;
