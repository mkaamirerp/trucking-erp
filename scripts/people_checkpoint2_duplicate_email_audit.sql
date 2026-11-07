-- Checkpoint 2 — read-only People duplicate email audit (run on tenant DB)
SELECT tenant_id,
       lower(btrim(email)) AS normalized_email,
       array_agg(id ORDER BY id) AS person_ids,
       count(*) AS row_count
FROM people
WHERE coalesce(btrim(email), '') <> ''
GROUP BY tenant_id, lower(btrim(email))
HAVING count(*) > 1
ORDER BY tenant_id, normalized_email;
