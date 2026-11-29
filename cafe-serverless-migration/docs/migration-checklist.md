# MariaDB-to-DynamoDB migration checklist

- [ ] Capture source backup and prove it can be restored.
- [ ] Inspect schema, keys, constraints, triggers, procedures, and views.
- [ ] Inventory PHP SQL statements and business rules.
- [ ] Define DynamoDB access patterns and item design.
- [ ] Document source-to-target mappings and transformations.
- [ ] Define consistent export point / write-freeze or CDC strategy.
- [ ] Run a rehearsal against a non-production target.
- [ ] Reconcile row counts and transformed entity counts.
- [ ] Reconcile order IDs, customer history, item quantities, and monetary totals.
- [ ] Verify duplicate handling and rerun behavior.
- [ ] Obtain business acceptance.
- [ ] Approve production cutover separately.
- [ ] Retain source database until rollback window closes.
