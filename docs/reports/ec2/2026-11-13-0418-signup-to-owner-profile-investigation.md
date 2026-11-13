# Investigation: which signup fields reach the owner's profile (read-only; no code/data changes) — branch people-slice-1
Companies: liveaae740 (498, signed up 11-12, BEFORE owner-address feature) and demo (561, 11-13, after it; real data, read-only). Commit: this report only.
Columns (tenant DB): people 55 cols, tenant_users 14. Filled by signup: people = tenant_id, first_name, last_name, email, status, employee_number, platform_user_id, user_id (auto), street_address/city/region/postal_code/country (new flow only), created/updated_at; tenant_users = tenant_id, email_norm, password_hash, person_id, status/workspace_status/workspace_role=TENANT_ADMIN, session_version, theme (defaults). Never touched: all other 40 people cols (phone, mobile/home/work, DOB, sex, height, middle_name, emergency_*, tax_id_*, nationality, notes, zip_code, hire/termination dates, driver/equipment/compliance/history cols); tenant_users reset-token cols.
Matrix (Y filled / MISSING / n/a):          platform_owner_profiles | platform_tenants | people | tenant_users
- first name                                 Y | n/a | Y | n/a
- last name                                  Y | n/a | Y | n/a
- email                                      Y (+verified_at) | n/a | Y (contact) | Y (email_norm, login)
- phone                                      Y (+E.164) | n/a | MISSING (phone NULL; demo has it only in mobile_phone, typed later in People) | n/a
- company name                               n/a (by design) | Y (name) | n/a | n/a
- slug                                       n/a | Y | n/a | n/a
- owner address (5 cols)                     Y new flow; liveaae740 blank (pre-feature) | n/a | Y new flow; liveaae740 blank | n/a
- employee number                            n/a | n/a | Y (300) | n/a
- password                                   n/a (by design) | n/a | n/a | Y (bcrypt; platform copy cleared in tenant-auth mode)
Also: platform_tenants.owner_person_user_id set (Y); platform_tenants.country_code = '' on demo (CA on liveaae740): set only if company-setup saved a country; people.middle_name/zip_code unused by signup.
Other People-form fields signup leaves empty: phone rows (mobile/home/work; legacy phone), DOB, sex, height, middle name, emergency contact (name/relationship/phone), tax id, nationality, notes. None enforced for an owner: only first/last name (NOT NULL) and user_id are required in the DB; the People PATCH also keeps names non-blank. Owner phone and DOB are not required today (phone is business-wise expected: it is NOT NULL on the platform side).
People->platform sync (SYNCED_FIELDS): first_name, last_name, phone(->E.164), street_address->address_street, city->address_city, region->address_region, postal_code->address_postal_code, country->address_country. Email never pushed. Gap: the People form edits mobile/home/work phones, but only `people.phone` syncs, so a phone typed in the form (demo: mobile_phone=6472419696) never reaches the platform.
Findings needing a decision: 1) verify-otp should also write people.phone (or mobile_phone) for the owner; 2) which People phone column feeds the platform phone (mobile_phone vs phone); 3) backfill liveaae740/lived39286 owner address/phone (they have none); 4) demo platform name is now "11036696 canada Inc" (was "11036696" earlier) - FYI.
