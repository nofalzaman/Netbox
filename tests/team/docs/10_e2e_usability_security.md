# 10 - Browser end-to-end, usability/accessibility and defensive security (Phase 6)
Code: `e2e/` (Playwright Test + @axe-core/playwright, TypeScript). **Fresh run on 28 November 2026: all 47 tests passed, with zero skipped, unexpected or flaky results.** TypeScript also passed. See `../evidence/live-20261128/playwright-final-report/` and the [verification tracker](12_verification_and_evidence.md) for raw results and failed-attempt history.
## 1. UI facts verified against the live app (HTTP probe `scripts/ui_probe.py`)
| Item | Verified value |
|---|---|
| Login form | `#id_username`, `#id_password`, button "Sign In"; success toast "Logged in as <user>" |
| Rack form | `#id_name`, `#id_u_height` (HTML min=0, no max), site via `?site=<id>`; buttons "Create" (`_create`) and "Create & Add Another" (`_addanother`); required also: width (19) and starting unit (1) have defaults |
| Rack success | toast "Created rack <name>" |
| Rack errors | height 101: "Ensure this value is less than or equal to 100."; height 0: "Ensure this value is greater than or equal to 1."; empty name: native browser required block |
| Device form | FK fields prefilled by query string (`site, rack, role, device_type, face, name`); Position is a TomSelect fed by `/api/dcim/racks/{id}/elevation/` offering U1..U12.5 (24 half-unit slots) |
| Device success | toast "Created device <name>" |
| Device errors | U12 or occupied: "U12 is already occupied or does not have sufficient space to accommodate this device type: Server-2U (2.0U)"; no face: "Must specify rack face when defining rack position."; 1.25: "Ensure that there are no more than 1 decimal place. Position must be in increments of 0.5 rack units." (UI-unreachable) |
| Rack edit error | shrink: "Rack must be at least 12.0U tall to house currently installed devices." |
| Auditor | `/dcim/racks/add/`, `/dcim/devices/add/`, `*/edit/` -> HTTP 403 "You do not have permission to access this page."; rack detail 200 without Edit/Delete; technician sees Edit and Delete |
| Anonymous | `/dcim/racks/` -> 302 `/login/?next=/dcim/racks/` |
| Admin screens | `/users/users/`: technician 403, sqe_admin 200 |
The real Chromium run verified TomSelect selectors, edit toasts and keyboard focus order. Token API helpers now exclude inherited browser session cookies to avoid unintended CSRF authentication. Edit/Delete are buttons. Clearing a rack normalizes the UI placement; inconsistent raw API writes remain rejected by API_X_015. UC2-EXC3 suppresses the face-change event and verifies position U10 remains selected before submitting the intentionally inconsistent form, eliminating a race with the UI's normal dependent-field clearing.
## 2. Run it (Aoun; ~10 minutes)
    cd tests/team/e2e && npm install && npx playwright install chromium
    # NetBox running (scripts/start.sh), data seeded (scripts/seed.py)
    npx playwright test                       # all 47 tests (44 + 3 login setups) -> report/index.html, results/results.json
    npx playwright show-report report         # screenshot the report for evidence
    A11Y_TAG=before npx playwright test tests/a11y_axe.spec.ts      # axe JSON -> results/axe_before_*.json
    LH_TAG=before npm run lh                  # Lighthouse a11y/best-practices/SEO -> results/lh_before_*.{json,html}
    node a11y_summary.mjs before              # merged issue table (an issue found by both tools counted once)
    # security: Docker needed
    ./zap/run_zap_passive.sh
After the first run send me `results/` and any failing test names; I fix selectors and write the before/after accessibility fix (Section 3 asks to fix one screen and re-run both tools).
## 3. Test inventory
| Spec | Tests | Covers |
|---|---|---|
| uc1_create_rack | 8 | UC-1 main, limits 1/100, add-another, height 101/0, empty name, auditor 403 |
| uc2_mount_device | 7 | UC-2 main U10, U11, U1, rear face, U12, stale-form conflict, no face |
| uc3_relocate_unmount | 7 | UC-3 move, overlap-own-units, unmount, unrack, stale conflict, rack removed, auditor 403 |
| uc4_resize_audit | 8 | UC-4 grow, exact minimum, shrink rejected, height 0, auditor view/filter/device/403 |
| usability | 2 | WF1: rejected value -> actionable error -> correction succeeds; WF2: keyboard-only focus order and Enter submit |
| access_matrix | 9 checks (10 rows) | role x action decisions with evidence JSON |
| a11y_axe | 3 | axe scan of rack-add, device-add, rack-detail |
Every UC test asserts the shown result (toast or error) AND the postcondition through the REST API (stored values, no unwanted records).
## 4. Defensive security - evidence gathered so far (passive, local synthetic data)
### 4.1 Attack surface (routes and data)
UI: `/login/`, `/dcim/racks/add|edit|<id>/`, `/dcim/devices/add|edit|<id>/`; API: `/api/dcim/racks/`, `/api/dcim/devices/`, `/api/dcim/racks/{id}/elevation/`. Data: rack (name, site, u_height), device (name, type, role, rack, position, face), user sessions, API tokens, CSRF tokens.
### 4.2 Access matrix - see docs/01 section 4; automated by `tests/access_matrix.spec.ts` (9 checks over 3 roles + anonymous, allowed and denied cases). API-level equivalents already pass in `test_API_X_017/018` (auditor 403, no token denied) and the UI probe above (auditor 403, anonymous redirect, technician 403 on user admin).
### 4.3 Security controls reviewed (passive inspection + source)
| Control | Observation (live) | Source / configuration | Assessment |
|---|---|---|---|
| Session cookie attributes | `sessionid`: HttpOnly, SameSite=Lax, Path=/, Max-Age 1209600 (14 days); **no Secure flag** | `settings.py:221` `SESSION_COOKIE_SECURE = getattr(configuration, 'SESSION_COOKIE_SECURE', False)` | OK for HTTPS-fronted production if the option is enabled; default is not Secure -> must be set when deployed. Finding F-1 (low) |
| CSRF cookie | `csrftoken`: HttpOnly, SameSite=Lax, Max-Age 1 year | `settings.py:109-110` `CSRF_COOKIE_HTTPONLY = True`, `CSRF_COOKIE_SECURE` default False | Same as above |
| Security headers on /login/ | present: X-Content-Type-Options nosniff, X-Frame-Options SAMEORIGIN, Referrer-Policy same-origin, Cross-Origin-Opener-Policy same-origin; **absent: Content-Security-Policy, Strict-Transport-Security** | `settings.py:212-215` `SECURE_HSTS_SECONDS` default 0 | Finding F-2 (low-medium): no CSP/HSTS by default; add at reverse proxy |
| Role checks | auditor gets 403 on add/edit pages and API writes; anonymous redirected | object permissions in `users.ObjectPermission` (seeded) | Verified controls; no findings |
| Authentication required | `LOGIN_REQUIRED = True` default | `settings.py:168` | Verified |
(ZAP passive scan adds the automated alert list in `results/zap_alerts.json`; record its alerts and map each to the controls above.)
### 4.4 Dependency audit (pip-audit 2.10.1, `requirements.txt` of the baseline, 92 packages; raw JSON `docs/pip_audit_baseline.json`)
| Package / version | Advisory | Affected component | Evidence | Likely impact here | Recommended correction |
|---|---|---|---|---|---|
| social-auth-core 5.2.0 | CVE-2026-115910 / GHSA-h2r5-x5m7-3935 | generic OpenID Connect backend (`OpenIdConnectAuth`) | OIDC `nonce` stored in the shared Association table instead of the session; `validate_claims` only checks it exists and is not expired (pip-audit description) | Low for this test setup: only reachable if OIDC single sign-on (REMOTE_AUTH / social auth) is enabled; our instance uses local accounts | Upgrade to social-auth-core >= 6.2.0 (and confirm compatibility with social-auth-app-django 6.1.0); until then do not enable OIDC |
Everything else: no known vulnerabilities in the 91 other packages at audit time (2026-11-26).
### 4.5 Findings summary (feeds the risk register R4/R10)
F-1 cookies not Secure by default (low), F-2 no CSP/HSTS by default (low-medium), F-3 social-auth-core advisory (low here). No finding against the role checks (verified controls count for credit per the brief).
