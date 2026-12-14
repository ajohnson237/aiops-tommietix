#!/usr/bin/env bash
# One-time setup + deploy of TommieTix v0 from your Mac.
#   ./scripts/deploy.sh
# Checks tools and AWS login, installs boto3 if needed, tests Claude on Bedrock,
# then runs terraform init + apply (Terraform asks you to type "yes").
set -uo pipefail
cd "$(dirname "$0")/.."

ok()   { printf "  \033[32m✓\033[0m %s\n" "$1"; }
fail() { printf "  \033[31m✗ %s\033[0m\n" "$1"; exit 1; }
step() { printf "\n\033[1m%s\033[0m\n" "$1"; }

step "1/5  Checking tools"
command -v aws >/dev/null       && ok "AWS CLI $(aws --version 2>&1 | cut -d' ' -f1)" || fail "AWS CLI not found. Install: brew install awscli"
command -v terraform >/dev/null && ok "$(terraform version | head -1)"                || fail "Terraform not found. Install: brew tap hashicorp/tap && brew install hashicorp/tap/terraform"
command -v python3 >/dev/null   && ok "$(python3 --version)"                          || fail "python3 not found"
command -v git >/dev/null       && ok "$(git --version)"                              || fail "git not found"

step "2/5  Checking AWS login"
ACCOUNT=$(aws sts get-caller-identity --query Account --output text 2>/dev/null) \
  && ok "Signed in to AWS account $ACCOUNT" \
  || fail "AWS CLI is not signed in. Run: aws configure   (or aws sso login)"
export AWS_REGION=us-east-1 AWS_DEFAULT_REGION=us-east-1
ok "Region us-east-1"

step "3/5  Python library boto3 (with CRT, needed for 'aws login' credentials)"
if python3 -c "import boto3, awscrt" 2>/dev/null; then
  ok "boto3 + awscrt already installed"
else
  python3 -m pip install --user -q "boto3" "botocore[crt]" 2>/dev/null \
    || python3 -m pip install --user --break-system-packages -q "boto3" "botocore[crt]" \
    || fail "Could not install. Try: python3 -m pip install --user boto3 'botocore[crt]'"
  python3 -c "import boto3, awscrt" && ok "boto3 + awscrt installed" || fail "boto3/awscrt still not importable"
fi

step "4/5  Testing Claude on Amazon Bedrock"
OUT=$(python3 agents/check_bedrock.py 2>&1); echo "$OUT" | sed 's/^/  /'
if [ "$(echo "$OUT" | grep -c -- '-> OK')" -lt 2 ]; then
  cat <<'EOF'

  Bedrock is not ready. Usual fix (takes a few minutes, once per account):
    AWS console -> Amazon Bedrock (region us-east-1) -> Model catalog ->
    open a Claude model -> submit the Anthropic use-case form if asked.
  Then run ./scripts/deploy.sh again. (Deploying anyway is fine; the agents need this later.)
EOF
  read -r -p "  Continue with the deploy now? [y/N] " ans
  [ "$ans" = "y" ] || exit 1
fi

step "5/5  Deploying TommieTix v0 with Terraform"
terraform -chdir=infra init -input=false >/dev/null && ok "terraform init" || { terraform -chdir=infra init; fail "terraform init failed"; }
terraform -chdir=infra apply || fail "terraform apply did not complete"

git rev-parse -q --verify refs/tags/v0 >/dev/null || git tag v0
ok "Tagged this commit as v0 (starting point for ./scripts/reset_demo.sh)"

URL=$(terraform -chdir=infra output -raw api_url)
printf "\n  Health check: "; curl -s "$URL/health"; echo
step "Done"
echo "  API:       $URL"
echo "  Dashboard: $(terraform -chdir=infra output -raw dashboard_url)"
cat <<'EOF'

  Next (rehearsal):
    1. python3 agents/code_review.py        # approve the IAM fix, then deploy
    2. python3 agents/aiops_agent.py        # in a 2nd terminal; waits for the alarm
    3. python3 load/ticket_drop.py          # in the 1st terminal
EOF
