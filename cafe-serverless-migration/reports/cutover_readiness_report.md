# Café Serverless Migration - Cutover Readiness Report

**Date:** 2026-11-29  
**Environment:** dev / us-east-1  
**Stack:** `cafe-serverless-dev` (CREATE_COMPLETE)  
**AWS Account:** 507861383653  
**Caller (validation):** arn:aws:iam::507861383653:user/cloudadmin  

## Decision

**NOT READY FOR PRODUCTION CUTOVER.**  
No production cutover was executed. Existing EC2/RDS infrastructure must be preserved.

## Scope Performed

- Inspected deployed CloudFormation stack, API Gateway, Lambda, DynamoDB, S3, CloudFront, IAM, and logging configuration.
- Ran functional API tests against the deployed dev API.
- Reviewed security configuration against authentication, authorization, encryption, network exposure, logging, and least-privilege expectations.
- Assessed database migration/reconciliation readiness.
- Generated required CSV reports in `cafe-serverless-migration/reports/`.

## Evidence Artifacts

| Artifact | Path | Result |
|---|---|---|
| Infrastructure inventory | `reports/infrastructure_inventory.csv` | Complete for deployed serverless stack; legacy EC2/RDS not inventoried in workspace |
| API test results | `reports/api_test_results.csv` | 10 PASS / 1 PARTIAL / 3 FAIL / 1 NOT VERIFIED |
| Security validation | `reports/security_validation.csv` | Critical auth/authz gaps; several production hardening gaps |
| Migration reconciliation | `reports/migration_reconciliation.csv` | NOT VERIFIED - no source MariaDB/schema/export available |
| Serverless migration validation | `reports/serverless_migration_validation.csv` | Blocked by security and data reconciliation |
| Cutover approval record | `reports/cutover_approval_record.md` | NOT APPROVED |

## Key Findings

### Passed / In Place

- Stack `cafe-serverless-dev` is `CREATE_COMPLETE`; core serverless resources exist and are active.
- DynamoDB `cafe-dev`: `ACTIVE`, `PAY_PER_REQUEST`, PITR `ENABLED`, SSE `ENABLED` (KMS).
- S3 frontend bucket: public access blocked, versioning enabled, SSE-S3 AES256, bucket policy restricted to CloudFront OAC distribution.
- CloudFront: deployed, `redirect-to-https`, OAC configured, default root object `index.html`.
- Lambda: `python3.14`, arm64, 256MB, 15s timeout, role scoped to `cafe-dev` table/indexes plus basic execution logging.
- Basic API routes respond: `/health` 200, `/menu` 200, create/get/list orders 201/200 with test data.

### Critical Blockers (Must Resolve Before Cutover)

1. **No authentication on API** - API Gateway has no authorizers; `/orders` endpoints are publicly invokable without credentials.  
2. **No authorization/ownership enforcement** - Lambda accepts arbitrary `customerId` and exposes order data without identity checks.  
3. **Database reconciliation not performed** - source `cafe_db` MariaDB schema/data/export not available in workspace; counts, totals, history, constraints, and referential integrity cannot be reconciled.  
4. **Real application parity not verified** - existing Café PHP flows, schema, and query patterns were not available; starter is not a verified conversion.  
5. **No explicit cutover approval** - cutover requires written approval naming environment, date/time, change window, approver, and rollback plan.

### High/Medium Risks

- No WAF attached to CloudFront/API.
- CloudFront uses default certificate with `MinimumProtocolVersion TLSv1`; use ACM/custom domain and modern TLS policy for production.
- API stage has `metricsEnabled=false`, `dataTraceEnabled=false`, `accessLogSettings=null`.
- Lambda execution role uses `AWSLambdaBasicExecutionRole` (`logs:*` on `*`); tighten to log-group scoped permissions.
- CORS is `AllowOrigin '*'`; restrict to frontend origin.
- API responses expose internal DynamoDB keys (`PK`, `SK`, `GSI*`).
- Lambda rejects UTF-8 BOM JSON bodies with parser error detail; improve input handling.
- Performance/load/concurrency/throttling tests not executed.
- Monitoring/alarms/runbooks/rollback triggers not verified.

## Database Reconciliation Status

**NOT VERIFIED / BLOCKED.** No read-only source MariaDB export, schema, constraints, triggers, procedures, PHP query inventory, or approved mapping was available. Do not perform bulk import or cutover without:

- Approved read-only source extraction.
- Documented source-to-target mapping and transformation rules.
- Rehearsal migration in non-production target.
- Row/entity count reconciliation, order total reconciliation, customer history spot checks, duplicate/idempotency checks.
- Business acceptance and cutover delta/write-freeze plan.

## Functional Validation Summary

| Test | Result |
|---|---|
| GET /health | PASS |
| GET /menu | PASS (empty starter data) |
| POST /orders | PASS (test data) |
| GET /orders/{orderId} | PASS |
| GET /orders?customerId=... | PASS |
| Missing customerId validation | PASS |
| Nonexistent order | PASS (404) |
| UTF-8 BOM JSON body | FAIL (400 parser error) |
| Unauthenticated POST /orders | FAIL (should require auth) |
| Unauthenticated GET /orders | FAIL (should require auth) |
| Cross-customer authorization | FAIL (no ownership enforcement) |
| Real Café end-to-end parity | NOT VERIFIED |

## Security Validation Summary

- **Authentication:** FAIL - no authorizer/Cognito.
- **Authorization:** FAIL - no identity/ownership checks.
- **S3 public access:** PASS.
- **S3/CloudFront private origin:** PASS.
- **Encryption at rest:** PASS (S3 AES256, DynamoDB KMS SSE, PITR enabled).
- **HTTPS redirect:** PASS; TLS minimum policy needs hardening.
- **WAF/edge protection:** FAIL/Not configured.
- **Audit logging/metrics:** FAIL/Partial.
- **Least privilege:** PARTIAL - DynamoDB scoped to table/index; logs permission broad.

## Required Actions Before Any Cutover Consideration

1. Implement authentication (Cognito User Pool/JWT authorizer) and authorization/ownership checks for order/customer endpoints.
2. Restrict CORS to the CloudFront/frontend origin; remove internal key exposure from API responses.
3. Add WAF, API access logging, CloudWatch metrics/alarms, and log retention/redaction policy.
4. Harden TLS/certificate configuration for production domain.
5. Obtain/verify actual `cafe_db` schema, PHP query patterns, and approved read-only export.
6. Complete DynamoDB mapping review, rehearsal migration, and reconciliation (counts, totals, history, duplicates, idempotency).
7. Run end-to-end functional parity tests, security tests, and performance/load tests.
8. Prepare rollback plan, write-freeze/CDC delta plan, smoke tests, and monitoring criteria.
9. Obtain explicit written cutover approval. Do **not** delete/modify legacy EC2/RDS during migration.

## Validation Notes

- A test order was created during API validation: `orderId=8d9698a4-4999-4af3-a7ba-d7d7037d6dc0`, `customerId=test-acceptance-001`, in `cafe-dev` (us-east-1). Remove/ignore per data hygiene policy.
- This report validates the deployed dev serverless starter and identifies readiness gaps; it does **not** authorize production cutover.