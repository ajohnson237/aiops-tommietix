#!/usr/bin/env bash
# Put the system back to the starting (v0) state for a fresh demo run.
# Creates a new branch from the v0 tag and recreates the DynamoDB table so it
# starts provisioned at 1 WCU again. Previous runs stay in their own branches.
set -euo pipefail
cd "$(dirname "$0")/.."

branch="demo-$(date +%m%d-%H%M)"
git checkout -q -b "$branch" v0
echo "On branch $branch (from v0)"
terraform -chdir=infra apply -replace=aws_dynamodb_table.reservations
