---
name: skill_database
description: Design, extract, transform, load, and reconcile Café MariaDB data to DynamoDB with verified access patterns and owner-approved gates.
---

# skill_database

## Purpose
Produce a verified, reusable DynamoDB migration package for the Café application. This skill combines access-pattern analysis, source-to-target mapping, ETL preview/load, reconciliation, and approval gates.

## Inputs (required)
- Approved read-only access to source MariaDB `cafe_db` (or approved sanitized export).
- PHP/application source for query patterns (`menu.php`, `processOrder.php`, `orderHistory.php`, config files).
- Target stack outputs: DynamoDB table name, region, IAM permissions.
- Owner decisions: identity model (Cognito customer+admin), legacy-order attribution, reconciliation tolerances.

## Hard gates (stop if missing)
- **No target writes** without explicit owner approval: "Approve DynamoDB load --execute to <table> in <region> using <file>".
- **No secret/PII exposure** in chat, logs, or committed artifacts.
- **No legacy mutation**: source MariaDB/EC2 remain unchanged.
- **No cutover** until reconciliation accepted by business owner and final delta/freeze reconciled.

## Reusable workflow

### 1) Read-only source verification
Collect and record evidence (sanitized). Preferred: SSM Run Command on an authorized private-network host; secrets retrieved on-instance only.

```sql
-- READ ONLY
SELECT VERSION(), DATABASE();
SHOW TABLES;
SHOW CREATE TABLE product_group\G
SHOW CREATE TABLE product\G
SHOW CREATE TABLE `order`\G
SHOW CREATE TABLE order_item\G
SELECT TABLE_NAME,COLUMN_NAME,ORDINAL_POSITION,COLUMN_TYPE,IS_NULLABLE,COLUMN_KEY,COLUMN_DEFAULT,EXTRA
FROM information_schema.COLUMNS WHERE TABLE_SCHEMA=DATABASE() ORDER BY TABLE_NAME,ORDINAL_POSITION;
SELECT TABLE_NAME,CONSTRAINT_NAME,COLUMN_NAME,REFERENCED_TABLE_NAME,REFERENCED_COLUMN_NAME
FROM information_schema.KEY_COLUMN_USAGE WHERE TABLE_SCHEMA=DATABASE() AND REFERENCED_TABLE_NAME IS NOT NULL;
SELECT COUNT(*) FROM product_group;
SELECT COUNT(*) FROM product;
SELECT COUNT(*) FROM `order`;
SELECT COUNT(*) FROM order_item;
SELECT MIN(order_date_time),MAX(order_date_time),MIN(amount),MAX(amount),SUM(amount) FROM `order`;
SELECT SUM(amount),MIN(quantity),MAX(quantity),AVG(quantity) FROM order_item;
-- orphan checks + order total vs item sum mismatch checks
SHOW TRIGGERS; SHOW PROCEDURE STATUS WHERE Db=DATABASE(); SHOW FUNCTION STATUS WHERE Db=DATABASE();
```

**Pass criteria:** schema, row counts, constraints, nullability, orphans, total mismatches, triggers/procs/views captured with evidence.

### 2) Access-pattern analysis (from code + verified DB)
Document observed legacy patterns and target patterns. Do not finalize on table names alone.

| ID | Actor | Action | Legacy evidence | Target (Cognito customer+admin) | DDB pattern |
|---|---|---|---|---|---|
| L-01/TP-01 | Public | List menu by category | `menu.php` join product+product_group | Public read-only `GET /menu` | `PK=MENU, SK begins_with(PRODUCT#)` |
| L-02/TP-02 | Customer | Create order | `processOrder.php` inserts order+order_item; no identity | Customer JWT sub; idempotency key | TransactWrite: ORDER metadata + CUSTOMER index + idempotency marker |
| L-03/TP-03 | Customer/Admin | Get order | confirmation flow | Owner or admin only | GetItem/GSI1 + object-level authZ |
| L-04/TP-04/05 | Any/Admin | Order history | `orderHistory.php` shows all orders | Customer own history; admin global | GSI2 customer history; GSI3/admin date index (change-set if needed) |
| L-05 | Runtime | Config/secrets | `getAppParameters.php` Secrets Manager/IMDS | server-side only | no secrets in DDB/frontend |

**Design constraints:** 400KB item limit; GSI eventual consistency; no SQL joins/aggregates; fixed-scale money (DECIMAL(10,2)); ISO8601 UTC timestamps; UUID/ULID for new orders; preserve `sourceOrderNumber`; idempotent conditional writes.

### 3) Source-to-target mapping (every table/column)

| Source table.column | Type/null/key | Target attr | Transform | Validation |
|---|---|---|---|---|
| product_group.product_group_number | int PK | `productGroupNumber` | direct | required |
| product_group.product_group_name | varchar | `productGroupName` | denormalize into product | required |
| product.id | int PK AI | `sourceProductId`, `productId`, `SK=PRODUCT#<id>` | string normalize | unique |
| product.product_name/description/price/product_group/image_url | as live DDL | `name`,`description`,`price`,`productGroupNumber`,`imageUrl` | fixed-scale price; join group | non-empty, 2dp |
| order.order_number | int PK AI | `sourceOrderNumber` | preserve; new UUIDv5/ULID `orderId` | unique |
| order.order_date_time | timestamp | `createdAt` ISO8601 UTC | normalize TZ | parseable |
| order.amount | decimal(10,2) | `total` | fixed-scale | equals sum(items.lineTotal) |
| order_item.order_number/order_item_number | PK/FK | parent linkage / `items[].lineNumber` | group by order | unique in order |
| order_item.product_id | nullable FK | `items[].sourceProductId/productId/name/unitPrice` | snapshot; null/orphan check | FK/orphan report |
| order_item.quantity/amount | int/decimal | `items[].quantity/lineTotal` | fixed-scale | >0, reconcile |

**Target keys:** Product `PK=MENU,SK=PRODUCT#<id>`. Order `PK=ORDER#<id>,SK=METADATA,GSI1PK/GSI1SK=ORDER#<id>/METADATA,GSI2PK=CUSTOMER#<id|LEGACY>,GSI2SK=ORDER#<ts>#<id>`. Customer index `PK=CUSTOMER#<id>,SK=ORDER#<ts>#<id>` (override PK/SK after spread).

**Legacy attribution (owner-approved rule):** historical orders with no customer identity migrate as `CUSTOMER#LEGACY`, `customerType=LEGACY`, `attributionStatus=APPROVED_BY_USER` (or approved equivalent), `migrated=true`, no fabricated customer ownership.

### 4) Repeatable ETL preview/load

Artifacts:
- `reports/source_export_readonly_<date>.jsonl` — sanitized read-only extract.
- `scripts/build_etl_preview.py` — deterministic transform (UUIDv5 namespace, fixed-scale money, embedded items).
- `reports/etl_preview_items.jsonl` — DDB JSONL preview.
- `reports/etl_preview_summary.json` — counts and notes.
- `scripts/migrate_data.py` — preview default; `--execute` only with explicit approval; checkpoint/reject/retry/conditional put.

Commands:
```powershell
# Preview-only transform
python scripts/build_etl_preview.py --source reports/source_export_readonly_<date>.jsonl --out reports/etl_preview_items.jsonl --summary-out reports/etl_preview_summary.json

# Preview-only load validation (NO WRITES)
python scripts/migrate_data.py --file reports/etl_preview_items.jsonl --table cafe-dev --region us-east-1

# Approved load only after explicit owner approval
python scripts/migrate_data.py --file reports/etl_preview_items.jsonl --table cafe-dev --region us-east-1 --execute --checkpoint reports/etl_load_checkpoint.json --rejects reports/etl_load_rejects.jsonl
```

**ETL pass criteria:** deterministic output; source counts match transformed counts; totals/line sums reconcile; no rejects; duplicates handled idempotently; checkpoint written.

### 5) Reconciliation & acceptance
Update `reports/migration_reconciliation.csv` with: entity, source count, target count, match, method, status, evidence, blocker/notes.

Minimum checks:
- source vs target counts per entity
- order.amount == sum(order_item.amount) source and target
- FK/orphan checks
- representative record spot-checks
- pre-existing non-migration items identified (do not delete without approval)
- duplicate/idempotency rerun evidence
- final cutover-delta/write-freeze plan

**Status taxonomy:** `NOT VERIFIED | PREVIEW VERIFIED | VERIFIED | APPROVED | NOT MIGRATED | FAILED`.

## Completion checklist (skill_database PASS)

- [ ] Approved read-only live DB verification completed; evidence recorded (no secrets/PII).
- [ ] Access patterns documented from code + live/query evidence; gaps listed.
- [ ] All source tables/columns/FKs mapped; transforms and validations documented.
- [ ] Legacy attribution/identity decisions owner-approved.
- [ ] ETL preview generated and validated (no writes).
- [ ] Load executed only with explicit approval; checkpoint/reject summary clean.
- [ ] Target reconciliation verified (counts, totals, integrity, samples).
- [ ] Business-owner acceptance of reconciliation/tolerances recorded.
- [ ] Cutover delta/final freeze reconciliation plan documented (separate from this acceptance).

## Observed execution record (Café, 2026-11-28, us-east-1)

| Item | Status | Evidence |
|---|---|---|
| Live read-only DB verification | PASS | SSM authorized on `i-03c4c03d36f2748a7`: cmds `8ec78a91...`, `93158074...`, `b4e807bc...`; MariaDB 10.6.25 cafe_db; 2/9/2/2 rows; no orphans/mismatches; no triggers/procs/views |
| Access patterns + mapping | PASS (documented in this skill) | Access patterns and source-to-target mapping are documented in this skill (sections “Access-pattern analysis…” and “Source-to-target mapping…”). |
| ETL preview | PASS | `reports/source_export_readonly_2026-11-28.jsonl`, `reports/etl_preview_items.jsonl`, summary 13 items, migrate preview 13/13 validated 0 loaded |
| Approved load | PASS | User-approved `--execute`; `loaded=13 duplicates=0 rejected=0`; checkpoint/reject logs |
| Target reconciliation | PASS (scoped snapshot) | DDB scan Count=14 (13 migrated + 1 pre-existing test order `ORDER#8d9698a4...` noted); MENU=9; order totals/samples match |
| Business-owner reconciliation acceptance | PASS (scoped) | User chat approval 2026-11-28 recorded in `reports/migration_reconciliation.csv` and `reports/cutover_approval_record.md` |
| Cutover delta/final freeze | NOT VERIFIED | Separate cutover gate; no cutover performed |

**skill_database status:** PASS for scoped migration/reconciliation; cutover remains blocked pending separate validation/security/approval gates.