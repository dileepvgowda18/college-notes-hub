# Legacy Account-Linking Security Review

**Review date:** 2026-11-10  
**Scope:** `backend/app.py`, `backend/auth/decorators.py`, `backend/auth/supabase_jwt.py`, and `backend/tests/test_legacy_account_linking.py`  
**Method:** Independent, read-only review. No files or database records were changed during the audit. No SQL, deployment, or live Supabase access was performed.

## Findings

| # | Severity | Area | Finding | Recommendation |
|---|---|---|---|---|
| 1 | HIGH | Supabase Admin transport | The verifier permits an `http` Supabase URL, and the account-linking Admin request sends the backend service-role key to the configured URL. If production is configured with HTTP, the key can be exposed in transit. See `backend/auth/supabase_jwt.py` and `backend/app.py` (Admin lookup). | Require HTTPS for non-local Supabase URLs before sending privileged credentials. Add a configuration test that rejects HTTP production URLs. |
| 2 | MEDIUM | Rate limiting | The attempt counter is held in process memory. Limits are not shared by multiple workers and reset on process restart, permitting attempts to be distributed across workers or restarted instances. | Use shared, atomic rate limiting (for example, a managed Redis-compatible store or a trusted edge/WAF limit) and test multi-worker behavior. |
| 3 | MEDIUM | Test coverage | The endpoint tests mock JWT verification and use fake database connections. They cover key response cases and cleanup behavior, but do not validate real JWT signature/claim enforcement or PostgreSQL row-lock/unique-conflict behavior under actual concurrent transactions. | Keep these fast unit tests and add isolated integration tests for the verifier and concurrent database constraints before production rollout. |

## Checks

| Check | Result | Assessment |
|---|---|---|
| JWT signature, issuer, audience, expiry, algorithm, and subject | PASS | The JWT verifier is configured to restrict algorithms to ES256 and validate issuer, audience, expiration, and UUID subject. The JWT-only decorator invokes that verifier and attaches its verified claims. The endpoint’s token behavior is mocked in unit tests. |
| Auth Admin identity and credential location | PASS / HIGH | The Admin lookup uses the verified JWT subject and the backend-configured service-role key. The key must remain server-side; the HIGH finding above concerns transport when the configured URL is HTTP. |
| Confirmed email and current Supabase email | PASS | The endpoint checks the Auth Admin user’s current email and confirmation timestamp, rather than treating a JWT email claim as confirmation evidence. It requires the normalized Supabase email to match the legacy account email. |
| Legacy identity matching | PASS | The legacy email is normalized and used to locate the existing account; the Auth UUID comes from the verified JWT subject, not the request. |
| Password and mapping-conflict handling | PASS | The legacy password is verified against the stored password hash. The legacy row is locked, an existing mapping is not reassigned, and the mapping update is conditional and returns the updated row. Unique mapping conflicts are handled without exposing database details. |
| Rollback and connection cleanup | PASS | Database failures and conflict paths roll back, and the connection is closed in a `finally` block. Unit tests exercise cleanup using mocked connections. |
| Rate-limit bypass and deployment scope | MEDIUM | The limit is process-local and therefore bypassable across workers or restarts. Whether forwarded IP headers can affect the client address depends on the deployed proxy configuration; confirm that only trusted proxies can supply forwarded addresses and that the application does not trust arbitrary client-provided forwarding headers. |
| Sensitive values in responses or logs | PASS, with test limitation | Reviewed error responses are generic and do not expose caught exception details, passwords, hashes, or access tokens. The test suite checks that selected secrets are absent from responses; it does not establish a production logging policy for every hosting layer. |
| Security-critical tests | MEDIUM | The tests cover success, wrong/unknown legacy credentials, email mismatch/unconfirmed status, existing mappings, conflicts, database errors, rate limits, and cleanup. Since JWT and database operations are mocked, these tests are not evidence of real cryptographic or concurrent-transaction behavior. |

## Production risks and next step

The immediate next implementation step is to enforce HTTPS for the Supabase Admin API destination, with a narrowly defined local-development exception if required. Then move rate limiting to shared storage or a trusted edge service and add integration tests for real JWT verification and database concurrency. Before rollout, validate the deployed Supabase Auth Admin response shape and the trusted-proxy configuration. This review does not certify the repository or endpoint as production-ready.
