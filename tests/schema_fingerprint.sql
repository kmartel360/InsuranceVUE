SELECT
    md5(string_agg(definition, chr(10) ORDER BY definition)) AS schema_fingerprint,
    count(*) AS catalog_entries
FROM (
    SELECT concat_ws('|', 'column', table_name,
                     row_number() OVER (PARTITION BY table_name ORDER BY ordinal_position), column_name,
                     data_type, udt_name, character_maximum_length, numeric_precision,
                     numeric_scale, is_nullable, column_default, is_identity, is_generated) AS definition
    FROM information_schema.columns
    WHERE table_schema = 'public'
    UNION ALL
    SELECT concat_ws('|', 'constraint', rel.relname, con.conname,
                     pg_get_constraintdef(con.oid, true))
    FROM pg_constraint AS con
    JOIN pg_class AS rel ON rel.oid = con.conrelid
    JOIN pg_namespace AS ns ON ns.oid = rel.relnamespace
    WHERE ns.nspname = 'public'
    UNION ALL
    SELECT concat_ws('|', 'index', tablename, indexname, indexdef)
    FROM pg_indexes
    WHERE schemaname = 'public'
    UNION ALL
    SELECT concat_ws('|', 'routine', proc.proname, pg_get_functiondef(proc.oid))
    FROM pg_proc AS proc
    JOIN pg_namespace AS ns ON ns.oid = proc.pronamespace
    WHERE ns.nspname = 'public'
      AND proc.prokind IN ('f', 'p')
    UNION ALL
    SELECT concat_ws('|', 'trigger', rel.relname, trigger.tgname,
                     pg_get_triggerdef(trigger.oid, true))
    FROM pg_trigger AS trigger
    JOIN pg_class AS rel ON rel.oid = trigger.tgrelid
    JOIN pg_namespace AS ns ON ns.oid = rel.relnamespace
    WHERE ns.nspname = 'public'
      AND NOT trigger.tgisinternal
) AS catalog;
