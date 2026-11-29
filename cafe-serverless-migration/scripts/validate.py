import argparse
import boto3


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--stack-name", default="cafe-serverless-dev")
    parser.add_argument("--region", default="us-east-1")
    parser.add_argument("--profile")
    args = parser.parse_args()

    session = boto3.Session(profile_name=args.profile, region_name=args.region)
    cf = session.client("cloudformation")
    ddb = session.client("dynamodb")
    stack = cf.describe_stacks(StackName=args.stack_name)["Stacks"][0]
    print(f"Stack status: {stack['StackStatus']}")
    outputs = {o["OutputKey"]: o["OutputValue"] for o in stack.get("Outputs", [])}
    for key, value in outputs.items():
        print(f"{key}: {value}")

    table_name = outputs.get("DynamoDBTableName")
    if table_name:
        desc = ddb.describe_table(TableName=table_name)["Table"]
        print(f"DynamoDB status: {desc['TableStatus']}")
        print(f"Billing mode: {desc.get('BillingModeSummary', {}).get('BillingMode', 'PROVISIONED/unknown')}")
        print(f"PITR: {ddb.describe_continuous_backups(TableName=table_name)['ContinuousBackupsDescription']['PointInTimeRecoveryDescription']['PointInTimeRecoveryStatus']}")
    print("NOTE: This validates infrastructure existence, not application correctness or migrated data integrity.")


if __name__ == "__main__":
    main()
