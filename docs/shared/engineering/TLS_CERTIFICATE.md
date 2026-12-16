# TLS certificate (truckerp.me and *.truckerp.me)

Let's Encrypt wildcard, lineage `truckerp.me`, volume `trucking_erp_letsencrypt`, renewed by the `truckerp-certbot` container
(DNS-01 via IONOS, every 12 h). nginx serves `live/truckerp.me/fullchain.pem`.

## Rule
`fullchain.pem` must equal `cert.pem` + `chain.pem` (certbot's own output). Do not trim it: clients without the new ISRG
"Root YE" then reject the site, and certbot skips the whole lineage ("fullchain does not match cert + chain").

## Correction, 2026-12-16 (owner approved)
- Found: `fullchain5.pem` had been cut to leaf + YE1 on 2026-11-01 06:02 UTC (no record why). Outside clients failed with
  "unable to get local issuer certificate"; automatic renewal was skipping the lineage.
- Fix: rewrote `fullchain5.pem` as `cert5.pem` + `chain5.pem` (4 certificates), `nginx -t`, graceful `nginx -s reload`. No reissue.
- Verified: openssl and curl on the public IP and an outside fetch pass for truckerp.me, demo and zayan;
  `certbot renew --dry-run --cert-name truckerp.me` succeeded.

## Rollback (only while the live certificate is still number 5)
```bash
B=/home/admin/backups/tls_before_chainfix_20261216T054308Z
docker exec -i truckerp-certbot sh -c 'tar -xOf - ./archive/truckerp.me/fullchain5.pem > /etc/letsencrypt/archive/truckerp.me/fullchain5.pem' < $B/letsencrypt.tar
docker exec truckerp-nginx nginx -t && docker exec truckerp-nginx nginx -s reload
```
Rolling back also stops automatic renewal again. The backup holds private keys: keep it readable by the owner only.

## Checks
```bash
docker exec truckerp-certbot certbot renew --dry-run --cert-name truckerp.me --no-random-sleep-on-renew
echo | openssl s_client -connect <public-ip>:443 -servername demo.truckerp.me -verify_return_error
```

## Open
- **nginx does not reload by itself after a renewal.** It keeps the old certificate until reloaded or redeployed.
  Next renewal is due about 2026-12-31; the current certificate expires 2027-01-30.
- The unused lineage `truckerp.me-0001` is expired and logs a renewal failure every run; it does not affect the live one.
