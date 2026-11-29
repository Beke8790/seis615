import argparse
import json
import os
import time
from decimal import Decimal

import boto3
from botocore.exceptions import ClientError


def to_ddb(value):
    if isinstance(value, float):
        return Decimal(str(value))
    if isinstance(value, dict):
        return {k: to_ddb(v) for k, v in value.items()}
    if isinstance(value, list):
        return [to_ddb(v) for v in value]
    return value


def load_checkpoint(path):
    if not path or not os.path.exists(path):
        return {"completed_lines": []}
    with open(path, encoding="utf-8") as handle:
        return json.load(handle)


def save_checkpoint(path, checkpoint):
    if not path:
        return
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as handle:
        json.dump(checkpoint, handle, indent=2)
    os.replace(tmp, path)


def append_reject(path, record):
    if not path:
        return
    with open(path, "a", encoding="utf-8") as handle:
        handle.write(json.dumps(record, default=str) + "\n")


def put_with_retry(table, item, max_retries, base_delay):
    attempt = 0
    while True:
        attempt += 1
        try:
            table.put_item(
                Item=item,
                ConditionExpression="attribute_not_exists(PK) AND attribute_not_exists(SK)",
            )
            return "loaded"
        except ClientError as exc:
            code = exc.response.get("Error", {}).get("Code", "")
            if code == "ConditionalCheckFailedException":
                return "duplicate"
            retryable = code in {
                "ProvisionedThroughputExceededException",
                "ThrottlingException",
                "RequestLimitExceeded",
                "InternalServerError",
                "ServiceUnavailable",
            }
            if retryable and attempt <= max_retries:
                time.sleep(base_delay * (2 ** (attempt - 1)))
                continue
            raise


def main():
    parser = argparse.ArgumentParser(
        description="Preview/load reviewed DynamoDB JSONL items. READ-ONLY preview by default; --execute required for writes."
    )
    parser.add_argument("--file", required=True, help="JSONL file containing final DynamoDB item shapes.")
    parser.add_argument("--table", required=True)
    parser.add_argument("--region", default="us-east-1")
    parser.add_argument("--profile")
    parser.add_argument("--execute", action="store_true", help="Perform DynamoDB writes. Requires explicit approval.")
    parser.add_argument("--checkpoint", help="Checkpoint JSON file for resumable runs.")
    parser.add_argument("--rejects", help="JSONL file for rejected/failed records.")
    parser.add_argument("--max-retries", type=int, default=5)
    parser.add_argument("--retry-base-delay", type=float, default=0.5)
    args = parser.parse_args()

    session = boto3.Session(profile_name=args.profile, region_name=args.region)
    table = session.resource("dynamodb").Table(args.table)
    checkpoint = load_checkpoint(args.checkpoint)
    completed = set(checkpoint.get("completed_lines", []))

    summary = {
        "file": args.file,
        "table": args.table,
        "region": args.region,
        "execute": args.execute,
        "total_lines": 0,
        "validated": 0,
        "loaded": 0,
        "duplicates": 0,
        "skipped_checkpoint": 0,
        "rejected": 0,
    }

    with open(args.file, encoding="utf-8") as source:
        for line_number, line in enumerate(source, 1):
            if not line.strip():
                continue
            summary["total_lines"] += 1
            if line_number in completed:
                summary["skipped_checkpoint"] += 1
                continue
            try:
                item = to_ddb(json.loads(line, parse_float=Decimal))
                if "PK" not in item or "SK" not in item:
                    raise ValueError("each item must include PK and SK")
                if args.execute:
                    result = put_with_retry(table, item, args.max_retries, args.retry_base_delay)
                    summary[result] += 1
                else:
                    summary["validated"] += 1
                    print(f"PREVIEW line {line_number}: PK={item['PK']} SK={item['SK']}")
                completed.add(line_number)
                checkpoint["completed_lines"] = sorted(completed)
                save_checkpoint(args.checkpoint, checkpoint)
            except Exception as exc:
                summary["rejected"] += 1
                append_reject(
                    args.rejects,
                    {
                        "line_number": line_number,
                        "error": str(exc),
                        "pk": locals().get("item", {}).get("PK") if isinstance(locals().get("item"), dict) else None,
                        "sk": locals().get("item", {}).get("SK") if isinstance(locals().get("item"), dict) else None,
                    },
                )

    print(json.dumps(summary, indent=2))
    if not args.execute:
        print("PREVIEW ONLY. No DynamoDB writes performed. Add --execute only after explicit approval.")


if __name__ == "__main__":
    main()