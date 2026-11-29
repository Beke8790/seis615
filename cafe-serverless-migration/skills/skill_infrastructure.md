---
name: skill_infrastructure
description: Preview and deploy the serverless AWS infrastructure using SAM/CloudFormation.
---
# skill_infrastructure
1. Verify AWS identity, region, stack, quotas, and required permissions.
2. Inspect existing resources; do not adopt or mutate unrelated resources.
3. Run `sam validate` and `sam build`.
4. Create a CloudFormation change set and present resource additions, modifications, and replacements.
5. Require explicit user approval before executing the change set.
6. After deployment, inspect each resource: API, Lambda, DynamoDB, S3, CloudFront, bucket policy, encryption, PITR, IAM.
7. Never delete legacy resources. Record evidence and status for each resource.
