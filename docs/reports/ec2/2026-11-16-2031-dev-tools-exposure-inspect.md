# Dev DB inspector exposure check (inspect only, nothing changed)
Branch people-slice-1; report-only commit.

- Mounted: NO. App process (uvicorn pid 10): ENVIRONMENT=production, ALLOW_TENANT_RESOLUTION_SHORTCUTS not set (config default False). settings.allows_tenant_resolution_shortcuts()=False; route table has 0 /tools routes.
- Passwords: TOOLS_DEV_PASSWORD not set, TOOLS_DEV_SECRET not set (code default would apply only if router were mounted).
- Probes: /api/v1/tools/ping returns 401 (demo host) / 400 (apex), but the identical 401 comes back for /api/v1/nonexistent_zzz, so it is the generic tenant/auth middleware, not the tools router.
- Reachable from internet: NO router to reach. nginx /api/ proxies everything to the API (no block on /tools), so protection rests only on the router not being mounted.
- Logs (docker, since 2026-11-16 00:00 UTC only): 5 nginx / 20 API hits to /api/v1/tools, all my probes today 20:30-20:31 (source 18.208.59.254 = this server, 172.29.0.1 = docker gateway). 0 hits to /tools/diagnostics. No outside access in the available window; older logs not retained (stdout only).
- Notes: port 8000 is not published to host (curl localhost:8000 refused; tested in-container instead). /etc/hosts maps demo.truckerp.me to 127.0.0.1; local CA bundle lacks LE intermediate (used -k / --resolve to public IP).
- Disk: 9.7G free.

Recommendation / decisions:
1. Keep ENVIRONMENT=production and never set ALLOW_TENANT_RESOLUTION_SHORTCUTS there; add an nginx `location /api/v1/tools { return 404; }` as defense in depth?
2. Remove DEFAULT_PASSWORD from dev_tools_auth.py (fail closed if TOOLS_DEV_PASSWORD unset)?
3. Log retention: logs before 2026-11-16 are gone; enable persistent nginx access logs if history matters?
