---
name: skill_orchestrator
description: Coordinates a safe, parallel migration of the Café application to AWS serverless infrastructure.
---

# skill_orchestrator

## Objective
Coordinate assessment, serverless infrastructure deployment, database design/migration, backend,
frontend, validation, and cutover. Target: CloudFront + private S3 + API Gateway + Lambda + DynamoDB.

## Known context
- AWS region: us-east-1.
- Existing app: PHP Café application; known files include index.php, processOrder.php, menu.php,
  orderHistory.php, serverInfo.php, getAppParameters.php.
- Existing database: cafe_db on MariaDB.
- Existing EC2/RDS infrastructure is the source environment and must remain intact during parallel migration.
- Historical local repository path supplied by user: C:\Users\lesib\source\seis615\cafe-app\.
  Confirm it exists in the execution environment; do not assume the agent can access the user's Windows disk.

## Execution order
1. Invoke skill_assess. Produce inventory and identify unknowns.
2. Invoke skill_infrastructure. Preview CloudFormation changes; require approval before execution.
3. Invoke skill_database. Obtain actual schema, constraints, sample data, query patterns, and approved export.
   Do not create a final DynamoDB schema from table names alone.
4. Invoke skill_backend. Implement and test Lambda routes against documented API contracts.
5. Invoke skill_frontend. Deploy static assets and configure the actual API URL.
6. Invoke skill_validation. Run functional, security, data reconciliation.
7. Invoke skill_cutover only after all critical tests pass and the user explicitly approves.

## Guardrails
- Idempotent: inspect first; reuse compliant resources; create only missing resources.
- Never delete, replace, stop, overwrite, or mutate existing EC2/RDS resources.
- No production data writes, bulk import, DNS changes, or traffic cutover without explicit approval.
- Do not expose credentials, connection strings, or personal/customer data in logs or reports.
- Do not claim success based only on CloudFormation stack status; verify resource configuration and app behavior.
- Stop downstream phases on critical failures.
- Record EXISTING / CREATED / REUSED / FAILED / NOT VERIFIED with evidence.

## Deliverables
- infrastructure_inventory.csv
- dynamodb_access_patterns.md
- dynamodb_mapping_spec.md
- migration_reconciliation.csv
- api_test_results.csv
- security_validation.csv
- serverless_migration_validation.csv
- cutover_approval_record.md

## Execution Status (validated 2026-11-29)

| Phase | Skill | Status | Evidence | Blockers / Notes |
|---|---|---|---|---|
| 1 | skill_assess | COMPLETED (reviewed; some gaps remain) | `reports/infrastructure_inventory.csv` | Reviewed/fixed 2026-11-29: API GW stage/access logs verified; Lambda log group `/aws/lambda/cafe-api-dev` verified; Cognito IDs captured (us-east-1_6NLUsy49f / 29btgrp1cqu4b77e6bcrrlcgbr). Remaining: RDS schema PARTIALLY VERIFIED (scoped; SSM connectivity rechecked); CloudTrail/IAM PARTIALLY VERIFIED (no trails in us-east-1, key role inspected); legacy VPC ID-level route/NAT/IGW audit notes remain. |
| 2 | skill_infrastructure | COMPLETED | `reports/serverless_migration_validation.csv` (VAL-001–010,012; VAL-011 removed) | Stack healthy; CloudFront/S3 private+OAC+HTTPS; WAF attached; API access logging configured (verified 2026-11-29); DynamoDB/Lambda/IAM validated per CSV. |
| 3 | skill_database | COMPLETED (scoped) | `reports/migration_reconciliation.csv`, `_archive/dynamodb_access_patterns.md`, `_archive/dynamodb_mapping_spec.md` | 2/9/2/2 source rows reconciled; business-owner acceptance recorded for migrated scope; cutover delta/final freeze reconciliation NOT VERIFIED |
| 4 | skill_backend | COMPLETED | `reports/api_test_results.csv`, `reports/serverless_migration_validation.csv` VAL-004–006 | Core endpoints PASS (health/menu/orders/create/retrieve/history/idempotency, admin unauth 401); invalid-payload checks expanded (API-008 PARTIAL coverage); legacy public ordering/history preserved by design. |
| 5 | skill_frontend | COMPLETED | `reports/serverless_migration_validation.csv` VAL-010, `reports/api_test_results.csv` API-009–011 | VAL-010 automated PASS; HTTP/content smoke verified (API-009–011) for home/menu/history pages and assets; deeper browser interaction/layout not exercised in this session. |
| 6 | skill_validation | COMPLETED (validation executed; critical blockers remain) | `reports/security_validation.csv`, `reports/serverless_migration_validation.csv`, `reports/api_test_results.csv` | SEC-006 (API access logging) now PASS (2026-11-29). Remaining blockers: SEC-012/013/014 gaps, no load/perf tests (VAL-011 removed), monitoring/alarms/runbooks and rollback drill not done, cutover not approved. |
| 7 | skill_cutover | APPROVED (2026-11-29) | `reports/cutover_approval_record.md` | Approved by Lesi B. (Admin) 2026-11-29 (change window noted). Caveats recorded in approval (DB delta/final freeze pending; some validation/rollback/monitoring gaps). Do not terminate/delete legacy EC2/RDS. |

## Completion Assessment

- **Orchestrator spec:** Complete (objective, context, execution order, guardrails, deliverables defined).
- **Migration execution:** **Not fully complete.** Phases 1-6 have executed artifacts/evidence, but critical validation/cutover gates are not satisfied.
- **Deliverable locations:** Most deliverables are in `reports/`. `dynamodb_access_patterns.md` and `dynamodb_mapping_spec.md` currently reside in `_archive/`; treat them as the authoritative database design artifacts unless superseded.
- **Cutover gate:** Approved 2026-11-29 (recorded in `reports/cutover_approval_record.md`) with noted caveats (DB cutover delta/final freeze pending; some validation/rollback/monitoring gaps). Proceed per approved change window and skill_cutover steps; do not terminate/delete legacy EC2/RDS.
