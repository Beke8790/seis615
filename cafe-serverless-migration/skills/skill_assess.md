---
name: skill_assess
description: Inventory the existing Café app, database, and AWS resources without changing them.
---

# skill_assess

## Purpose
Produce a reviewed, evidence-backed inventory of source and target resources before migration changes. This skill is **read-only**.

## Preconditions
- Confirm AWS identity and region before any inspection: `aws sts get-caller-identity` and expected region `us-east-1`.
- Use least-privilege read-only access. Do **not** modify resources, secrets, data, or routing.
- Never expose secret values, connection strings, tokens, or PII in outputs.

## Inspection checklist
1. **Identity/region**: STS account, ARN, region.
2. **Infrastructure**: CloudFormation stacks, EC2 instances, ALBs/target groups/listeners, RDS instances, VPCs/subnets/route tables/IGW/NAT, security groups.
3. **Serverless target**: S3 buckets, Lambda functions, API Gateway REST APIs/stages, DynamoDB tables/GSIs/PITR/SSE, CloudFront distributions/OAC, WAF WebACLs, Cognito user pools/clients/groups/authorizers.
4. **Identity/secrets/IAM**: IAM roles/policies relevant to app, Secrets Manager secret names only, KMS key refs as evidenced.
5. **Observability/security**: CloudWatch log groups/retention, API Gateway access logs/metrics, CloudTrail management-event coverage, WAF attachment.
6. **Application/database**: repository files/PHP dependencies where accessible; MariaDB schema (tables, columns, PK/FK, indexes, views, triggers, procedures); read/write/query patterns; file uploads, sessions, auth, payment integrations, scheduled tasks.
7. **Blockers**: record anything inaccessible, unapproved, or requiring account-level change.
8. External blocker assessment and remediation
- Identify checks that cannot be completed through local workspace or existing read-only permissions.
- Classify each blocker as EXTERNAL_BLOCKER and identify its remediation type: ACCOUNT_LEVEL_CHANGE, LIVE_AWS_ACCESS, IAM_PERMISSION, or HUMAN_APPROVAL.
- Record the exact AWS CLI/Boto3 remediation or verification commands.
- Do not attempt account-level changes, modify deployed resources, or execute remediation without explicit authorization.
Mandatory external checks:
Area	Required remediation / validation
API Gateway logging	Configure account-level CloudWatch Logs role ARN using aws apigateway update-account; verify with aws apigateway get-account and aws apigateway get-stage.
Cognito authentication	Capture deployed UserPoolId and UserPoolClientId from CloudFormation outputs; verify configuration via AWS APIs/CloudFormation (no live customer/admin authentication tests required).
CloudWatch	Audit log group retention, sensitive-data redaction, and logging configuration using live AWS APIs.
CloudTrail	Verify trail status, management-event coverage, and event selectors using live AWS APIs.
IAM	Inspect complete attached and inline IAM policies, trust relationships, and effective permissions.
VPC networking	Capture and validate actual VPC, subnet, route-table, NAT Gateway, and Internet Gateway IDs and associations.


## Evidence rules
- Every row must include concrete evidence (CLI command + date, console/API evidence reference, or local artifact path).
- If live evidence is unavailable, mark **NOT VERIFIED** and include exact remediation command/check.
- Do not mark **VERIFIED** based on assumption, template intent alone, or stale prior state without current evidence.
- Use **PARTIALLY VERIFIED** when some properties are verified but key properties remain unconfirmed.
- Use **NOT VERIFIED (BLOCKED)** when an external prerequisite prevents verification/remediation (e.g., account-level IAM/service role prerequisite).
- External blockers must never be reported as successful or verified based on CloudFormation templates or local configuration alone.
- Record EXTERNAL_BLOCKER in the blocker register while retaining NOT VERIFIED (BLOCKED) as the inventory resource status.
- Include the missing permission, account-level prerequisite, remediation command, responsible party, and required post-remediation evidence.
- Re-run only the affected validation checks after access or prerequisites become available.
## Output contract
Write `reports/infrastructure_inventory.csv` with schema:

| Column | Description |
|---|---|
| Resource | Human-readable resource name |
| Type | AWS/resource type |
| Identifier | ID/ARN/name; include deployed ID when known |
| Status | VERIFIED, PARTIALLY VERIFIED, NOT VERIFIED, NOT VERIFIED (BLOCKED), EXISTING (legacy only if evidence supports) |
| Region | AWS region or `local-disk` / `global` |
| Evidence | Specific commands/artifacts and date |
| Notes | Scope, remediation, blockers, do-not-modify warnings |

Add a companion report: reports/external_blockers.csv.

Schema:
| Column | Description |
|---|---|
| Blocker | Description of external dependency |
| Resource | Affected AWS | resource
| Blocker | Type | EXTERNAL_BLOCKER
| Remediation | Type | Account change, IAM permission, live access, approval
| Remediation | Command | Exact CLI/Boto3 command
| Required | Permission	IAM action or prerequisite
| Status | OPEN, READY, REMEDIATED, VERIFIED
| Evidence | Execution output or validation reference
| Owner | Agent, AWS administrator, or human approver

## Agent behavior:
1. Inventory all resources using read-only inspection.
2. Separate workspace-remediable issues from external blockers.
3. Generate remediation commands without executing privileged changes.
4. Record blockers in external_blockers.csv and affected resources in infrastructure_inventory.csv.
5. When approved live AWS access becomes available, execute authorized remediation and verification steps.
6. Re-run affected assessments and update evidence and statuses in place.
7. Never report overall assessment as fully verified while mandatory external blockers remain unresolved.

## Minimum capture fields by resource type
- **Cognito**: UserPoolId, UserPoolClientId, groups, authorizers, app client settings; capture from CloudFormation outputs or live describe calls.
- **API Gateway stage**: throttling, metricsEnabled, accessLogSettings, logging level; if access logs blocked, record account-level prerequisite.
- **CloudFront/WAF**: distribution ID, OAC, HTTPS policy, WebACL ARN/association.
- **DynamoDB**: table status, billing mode, SSE, PITR, GSIs.
- **VPC/network**: VPC, subnet IDs/AZs, route table IDs, IGW/NAT IDs, SG rules summary.
- **CloudWatch/CloudTrail**: log group existence, retention, redaction policy; CloudTrail trail/event selector management coverage.

## Completion criteria
- All discovered resources reviewed and recorded.
- Every row has status + evidence + notes.
- No secrets/PII exposed.
- A blocker list is included in notes or companion report, with remediation owner/type (live AWS query, account-level config, approval, or code/template change).
- Inventory is safe to re-run: re-inspect, update statuses/evidence in place, do not duplicate rows for unchanged resources.
- All external dependencies are explicitly classified and documented.
- Every external blocker has a remediation command, required permission, owner, and verification requirement.
- Unresolved external blockers remain OPEN and cannot be silently treated as successful.
- Final assessment reports distinguish WORKSPACE VERIFIED, EXTERNAL BLOCKERS OPEN, and FULLY VERIFIED.
- The skill remains read-only unless a separately authorized remediation workflow is invoked.