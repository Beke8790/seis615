---
name: skill_backend
description: Implement Café application APIs with AWS Lambda and API Gateway.
---
# skill_backend
1. Inspect the actual PHP app and produce an endpoint/functionality inventory.
2. Map each capability to an API contract and Lambda handler.
3. Implement input validation, authorization, idempotency, error handling, structured logs, and tests.
4. Use IAM execution roles for DynamoDB; never embed AWS credentials.
5. Add authentication/authorization (e.g. Cognito authorizer) before production exposure.
6. Test menu reads, order creation, order retrieval, order history, and error paths.
7. Preserve business rules and order semantics from the existing PHP app.
8. Do not claim parity until every existing feature has a mapped test.
