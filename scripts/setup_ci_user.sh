#!/usr/bin/env bash
# Creates an IAM user that can ONLY call Claude on Amazon Bedrock, for the
# GitHub Actions review workflow, and prints its access key once.
# Paste the two values into GitHub: repo Settings -> Secrets and variables ->
# Actions -> New repository secret (AWS_ACCESS_KEY_ID, AWS_SECRET_ACCESS_KEY).
set -euo pipefail
cd "$(dirname "$0")/.."

USER_NAME="aiops-tommietix-ci"

aws iam get-user --user-name "$USER_NAME" >/dev/null 2>&1 || aws iam create-user --user-name "$USER_NAME" >/dev/null
aws iam put-user-policy --user-name "$USER_NAME" --policy-name bedrock-invoke-claude \
  --policy-document file://ci/bedrock-invoke-policy.json

echo "User $USER_NAME has the Bedrock-only policy. Creating an access key..."
aws iam create-access-key --user-name "$USER_NAME" \
  --query 'AccessKey.[AccessKeyId,SecretAccessKey]' --output text |
  awk '{print "\nAWS_ACCESS_KEY_ID     = " $1 "\nAWS_SECRET_ACCESS_KEY = " $2 "\n\nAdd both as repository secrets in GitHub now. The secret is not shown again."}'
