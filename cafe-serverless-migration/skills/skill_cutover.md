---
name: skill_cutover
description: Perform approved Café serverless traffic cutover with rollback readiness.
---
# skill_cutover
1. Require written approval naming environment, date/time, change window, and approver.
2. Confirm all critical validation checks pass and database reconciliation is accepted.
3. Confirm rollback plan and legacy EC2/RDS availability.
4. Freeze or coordinate writes as defined in the approved migration plan; prevent divergent writes.
5. Perform only the approved DNS/API routing change.
6. Run smoke tests and monitor CloudWatch/API metrics.
7. If acceptance criteria fail, execute the approved rollback.
8. Never terminate or delete EC2/RDS resources. Decommissioning is a separate approval and workflow.
