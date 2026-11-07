-- tenant_demo (tenant_id=53): A2 survivor merge for mkaamir@gmail.com duplicates → people.id=1
-- Run once. Review output; COMMIT only after verification.
-- Survivor: person 1 (platform_user_id + tenant_users link)
-- See ../CHECKPOINT_2_DATA_REPAIR.md

BEGIN;

-- 1) Operational drivers → survivor
UPDATE drivers
SET person_id = 1
WHERE tenant_id = 53 AND person_id IN (3, 36);

-- 2) One driver_profile on survivor (keep licence with latest expiry: person 3)
UPDATE driver_profiles
SET person_id = 1
WHERE tenant_id = 53 AND id = 2;

DELETE FROM driver_profiles
WHERE tenant_id = 53 AND person_id IN (2, 36);

-- 3) One driver_person_extension on survivor (already on person 1; drop duplicate on person 3)
DELETE FROM driver_person_extensions
WHERE tenant_id = 53 AND person_id = 3;

-- 4) Roles: DRIVER on survivor; move DISPATCHER from 35; deactivate losers
INSERT INTO person_roles (tenant_id, person_id, role_code, is_primary, is_active)
SELECT 53, 1, 'DRIVER', false, true
WHERE NOT EXISTS (
    SELECT 1 FROM person_roles
    WHERE tenant_id = 53 AND person_id = 1 AND upper(role_code) = 'DRIVER' AND is_active
);

UPDATE person_roles
SET person_id = 1, is_primary = false
WHERE tenant_id = 53 AND person_id = 35 AND upper(role_code) = 'DISPATCHER';

UPDATE person_roles
SET is_active = false
WHERE tenant_id = 53 AND person_id IN (2, 3, 35, 36);

-- 5) Applications → survivor
UPDATE person_applications
SET person_id = 1
WHERE tenant_id = 53 AND person_id IN (2, 3, 35, 36);

-- 6) Disable duplicate people; clear email so only survivor holds the address
UPDATE people
SET status = 'DISABLED',
    email = NULL,
    updated_at = now()
WHERE tenant_id = 53 AND id IN (2, 3, 35, 36);

-- Verify no duplicate normalized email
-- SELECT lower(btrim(email)), count(*) FROM people WHERE tenant_id=53 AND coalesce(btrim(email),'')<>'' GROUP BY 1 HAVING count(*)>1;

COMMIT;
