#!/usr/bin/env bash
# One-time: submit the Anthropic first-time-use (use case) form for this AWS
# account and accept the model agreements for the two models the agents use.
# Review the form values below before running.
set -uo pipefail
REGION=us-east-1

FORM=$(cat <<'EOF'
{
  "companyName": "Arnav Johnson (University of St. Thomas graduate student)",
  "companyWebsite": "https://github.com/ajohnson237",
  "intendedUsers": "0",
  "industryOption": "Education",
  "otherIndustryOption": "",
  "useCases": "Graduate course project (SEIS 616, AIOps): two AI agents in a personal test AWS account. One reviews Terraform code against the AWS Well-Architected Framework; the other investigates CloudWatch alarms and proposes fixes. Low volume, for learning and a class demo."
}
EOF
)

echo "Submitting the Anthropic use case form..."
aws bedrock put-use-case-for-model-access --region "$REGION" \
  --form-data "$(printf '%s' "$FORM" | base64 | tr -d '\n')" \
  && echo "  ✓ form submitted" || echo "  ✗ form submission failed (see error above)"

for MODEL in anthropic.claude-sonnet-4-6 anthropic.claude-opus-4-6-v1; do
  echo "Model agreement for $MODEL..."
  TOKEN=$(aws bedrock list-foundation-model-agreement-offers --region "$REGION" --model-id "$MODEL" \
            --query 'offers[0].offerToken' --output text 2>/dev/null)
  if [ -n "$TOKEN" ] && [ "$TOKEN" != "None" ]; then
    aws bedrock create-foundation-model-agreement --region "$REGION" --model-id "$MODEL" --offer-token "$TOKEN" >/dev/null 2>&1 \
      && echo "  ✓ agreement created" || echo "  (agreement already exists or not needed)"
  else
    echo "  (no offer listed; may not be needed)"
  fi
  aws bedrock get-foundation-model-availability --region "$REGION" --model-id "$MODEL" \
    --query '{agreement:agreementAvailability.status,authorization:authorizationStatus,entitlement:entitlementAvailability}' --output json 2>/dev/null || true
done

echo
echo "Wait a few minutes (up to 15), then run:"
echo "  rm -f .bedrock-models.json && python3 agents/check_bedrock.py"
