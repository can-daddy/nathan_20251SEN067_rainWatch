

MERGE INTO officer o
USING (
    -- Generate a District Disaster Officer per district
    SELECT
        district_name || ' District Officer (Demo)' AS full_name,
        'district.' || LOWER(district_name) || '@rainwatch.rw' AS email,
        'District Disaster Officer' AS role_name,
        district_id
    FROM district
    UNION ALL
    -- Generate a Sector Officer per district
    SELECT
        district_name || ' Sector Officer (Demo)' AS full_name,
        'sector.' || LOWER(district_name) || '@rainwatch.rw' AS email,
        'Sector Officer' AS role_name,
        district_id
    FROM district
) src
ON (o.email = src.email)
WHEN NOT MATCHED THEN
    INSERT (full_name, email, role_name, district_id)
    VALUES (src.full_name, src.email, src.role_name, src.district_id);

COMMIT;

-- Verify all seeded officers grouped by district and role
SELECT officer_id, full_name, role_name, district_id
FROM officer
ORDER BY district_id NULLS LAST, role_name;