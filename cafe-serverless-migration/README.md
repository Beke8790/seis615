# Café Serverless Migration Starter

Target: CloudFront + private S3 frontend + API Gateway REST API + Python Lambda + DynamoDB.
Region default: `us-east-1`.

This is a deployable **starter scaffold**, not a verified conversion of the existing Café application.
The existing PHP source and MariaDB schema were not available in this workspace. The API contract,
DynamoDB access patterns, and relational-to-NoSQL mapping must be reconciled against the actual
`cafe-app` repository and `cafe_db` schema before production cutover.

## Safety principles
- Deploy alongside existing EC2/RDS resources; do not modify or delete them.
- `scripts/deploy.py` defaults to a change-set preview. Use `--execute` only after review.
- Data migration is a separate, explicit operation. No source database writes are performed.
- Cutover skill requires explicit human approval.
- The API scaffold has no end-user authentication. Do not expose customer/order operations
  publicly in production until Cognito or another authorizer and authorization checks are added.

## Prerequisites
- AWS CLI configured for the intended account/profile.
- AWS SAM CLI installed.
- Python 3.11+ locally (Lambda runtime is Python 3.13).
- Node/browser not required for the starter frontend.

## Deploy
From this directory:

```powershell
python -m pip install -r scripts/requirements.txt
python scripts/deploy.py --stack-name cafe-serverless-dev --region us-east-1
```

Review the CloudFormation change set. To execute it:

```powershell
python scripts/deploy.py --stack-name cafe-serverless-dev --region us-east-1 --execute
```

The deploy helper runs `sam build` and `sam deploy`. After deployment, upload the frontend:

```powershell
aws s3 sync frontend/ s3://YOUR_FRONTEND_BUCKET/ --delete
```

Do not use `--delete` against a bucket containing user-managed files. The bucket created by this
stack is intended only for generated frontend assets.

## Validate
```powershell
python scripts/validate.py --stack-name cafe-serverless-dev --region us-east-1
```

## API routes
- `GET /health`
- `GET /menu`
- `POST /orders`
- `GET /orders?customerId=...`
- `GET /orders/{orderId}`

Example order body:
```json
{
  "customerId": "customer-123",
  "items": [
    {"productId": "coffee-001", "name": "Coffee", "quantity": 2, "unitPrice": 3.50}
  ]
}
```

## DynamoDB design (single table)
- `PK=MENU`, `SK=PRODUCT#<productId>` for menu items.
- `PK=CUSTOMER#<customerId>`, `SK=ORDER#<createdAt>#<orderId>` for customer order history.
- `PK=ORDER#<orderId>`, `SK=METADATA` for direct order lookup.
- GSI1: `GSI1PK=ORDER#<orderId>`, `GSI1SK=METADATA` for direct lookup.
- GSI2: `GSI2PK=CUSTOMER#<customerId>`, `GSI2SK=ORDER#<createdAt>#<orderId>` for customer history.

This model is an initial hypothesis. Confirm all real application query patterns first. DynamoDB design
must be driven by access patterns, not copied mechanically from normalized SQL tables.

## MariaDB migration
`scripts/migrate_data.py` is a controlled CSV/JSONL-to-DynamoDB loader. It does not connect to or
extract from MariaDB. First export source records using an approved read-only process, transform
them to the documented DynamoDB item shape, review the mapping, and then run the loader with
`--execute`. Never assume that one SQL row maps directly to one DynamoDB item without analyzing
joins, constraints, stored procedures, and transaction semantics.

## Rollback
Keep the existing EC2/RDS application running until the serverless app passes functional,
data-integrity, security, performance, and business acceptance tests. DNS/API cutover is a
separate approved operation. Do not delete the legacy stack as part of this project.
