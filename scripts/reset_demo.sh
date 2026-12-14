#!/usr/bin/env bash
# Put the INFRASTRUCTURE back to the starting (v0) state for a fresh demo run,
# keeping the latest agent code and the saved reviews/incidents.
#   - infra/, app/ and docs/adr/ are restored from the v0 tag (files added since are removed)
#   - the change is committed, so the history shows the reset
#   - the DynamoDB table is recreated, so it starts at 1 WCU again with no
#     capacity-mode switch history
set -euo pipefail
cd "$(dirname "$0")/.."

git rev-parse -q --verify refs/tags/v0 >/dev/null || { echo "No v0 tag found."; exit 1; }

for f in $(git diff --name-only --diff-filter=A v0 HEAD -- infra app docs/adr); do
  git rm -q "$f"
done
git checkout v0 -- infra app docs/adr
if git diff --cached --quiet; then
  echo "Infrastructure code already matches v0."
else
  git commit -q -m "Reset demo: restore v0 infrastructure (IAM wildcard + 1 WCU table)"
  echo "Committed the reset of infra/, app/, docs/adr/ to v0."
fi

echo "Recreating the reservations table at 1 WCU and reverting the IAM policy (type yes)..."
terraform -chdir=infra apply -replace=aws_dynamodb_table.reservations
