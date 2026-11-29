import argparse
import shutil
import subprocess
import sys
import boto3


def run(command):
    print("+", " ".join(command))
    subprocess.run(command, check=True)


def main():
    parser = argparse.ArgumentParser(description="Preview or deploy Café serverless SAM stack.")
    parser.add_argument("--stack-name", default="cafe-serverless-dev")
    parser.add_argument("--region", default="us-east-1")
    parser.add_argument("--profile")
    parser.add_argument("--execute", action="store_true", help="Execute deployment after review.")
    args = parser.parse_args()

    sam = shutil.which('sam')
    if not sam:
        raise SystemExit("AWS SAM CLI not found. Install it before deploying.")

    session = boto3.Session(profile_name=args.profile, region_name=args.region)
    sts = session.client("sts")
    identity = sts.get_caller_identity()
    print(f"AWS account: {identity['Account']}")
    print(f"Caller ARN: {identity['Arn']}")
    print(f"Region: {args.region}")
    print(f"Stack: {args.stack_name}")
    print("Existing EC2/RDS resources will not be modified by this template.")

    run([sam, "build", "--template-file", "template.yaml"])
    command = [
        sam, "deploy",
        "--stack-name", args.stack_name,
        "--region", args.region,
        "--resolve-s3",
        "--capabilities", "CAPABILITY_IAM",
        "--no-fail-on-empty-changeset",
        "--parameter-overrides", "Environment=dev",
    ]
    if not args.execute:
        command.append("--no-execute-changeset")
        print("PREVIEW ONLY: a CloudFormation change set will be created, not executed.")
    else:
        print("EXECUTION REQUESTED: review the change set and confirm the target account/region.")
    run(command)


if __name__ == "__main__":
    main()
