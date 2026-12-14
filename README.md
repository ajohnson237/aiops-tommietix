# TommieTix: an AIDev–AIOps loop on AWS

SEIS 616 AIOps project. TommieTix is a small campus ticket-reservation API.
Two Claude agents, called through **Amazon Bedrock**, keep it healthy. A human
approves every change before it reaches AWS.

```
Commit → AI coding agent review → manual approval → build/deploy (terraform apply, asks "yes")
   ↑                                                                       ↓
manual approval ← AIOps agent investigates + proposes fix ← anomaly alarm ← operate & monitor
```

| Stage | Implementation |
| --- | --- |
| Commit | Git repo (this one); Terraform in `infra/`, Lambda code in `app/` |
| AI coding agent review | `agents/code_review.py`: Claude Sonnet reviews `infra/`, `app/`, ADRs against the Well-Architected Framework, proposes edits for High findings. Runs locally, and on every pull request through GitHub Actions (`.github/workflows/ai-code-review.yml`), which posts the review as a PR comment |
| Manual review & approval | You pick which findings to fix, see the diff, approve; the fix is committed. On GitHub: you read the agent's PR comment and merge the PR |
| Build & deploy | `terraform apply` packages the Lambda and shows the plan; nothing changes until you type `yes` |
| Operate & monitor | CloudWatch business metrics (EMF), DynamoDB and Lambda metrics, dashboard `tommietix` |
| Anomaly alert | Alarm `tommietix-TicketingDegraded` (≥5 failed reservations per minute) |
| AIOps agent | `agents/aiops_agent.py`: waits for the alarm, investigates with read-only tools (metrics, Logs Insights, table and Lambda config, git history, ADRs), writes an incident report and a fix |
| Manual review & approval | You approve the fix diff; it is committed and goes back through `terraform apply` |

## The two anti-patterns

| | Anti-pattern (v0) | Pattern (fix) | Well-Architected | Caught by |
| --- | --- | --- | --- | --- |
| Design time | Lambda role allows `dynamodb:*` on `*` | Only `dynamodb:PutItem` on the reservations table | SEC03-BP01 Grant least privilege access in workload components (SEC03-BP02 in the 2024 framework) | Coding agent, before deploy |
| Run time | Reservations table fixed at 1 WCU (accepted in ADR-001) | On-demand capacity (or auto scaling) for spiky "ticket drop" traffic | REL07-BP01 Use automation when obtaining or scaling resources | AIOps agent, after the alarm |

## Setup (once)

Needs: AWS CLI signed in, Terraform ≥ 1.5, Python 3.10+.

```bash
git clone https://github.com/ajohnson237/aiops-tommietix && cd aiops-tommietix
python3 -m pip install --user boto3 'botocore[crt]'
python3 agents/check_bedrock.py         # both lines should end in "OK"
terraform -chdir=infra init
terraform -chdir=infra apply            # type yes  (v0: both anti-patterns)
git tag v0 2>/dev/null || true
```

If `check_bedrock.py` fails, open the Bedrock console in us-east-1 →
**Model catalog** → pick a Claude model and submit the one-time Anthropic use-case
form. To pin a model: `export BEDROCK_MODEL_ID=<inference profile ID>`.

## Optional: AI review on pull requests (GitHub Actions)

```bash
./scripts/setup_ci_user.sh     # IAM user that can only invoke Claude on Bedrock; prints a key once
```

Add the two printed values as repository secrets `AWS_ACCESS_KEY_ID` and
`AWS_SECRET_ACCESS_KEY` (Settings → Secrets and variables → Actions). Every pull
request that changes `infra/`, `app/` or `docs/adr/` then gets the coding agent's
review as a comment, with suggested fixes as diffs. Delete the key after the course:
`aws iam delete-access-key --user-name aiops-tommietix-ci --access-key-id <id>`.

## Demo (about 10 minutes)

**One-terminal version:** `./scripts/demo.sh` runs the coding agent, then the AIOps agent with the
ticket drop in the same window (press Enter to start it), and offers a re-run after the fix deploys.

**Two-terminal version:**

Keep the CloudWatch dashboard open (`terraform -chdir=infra output dashboard_url`).

1. **Design time:** `python3 agents/code_review.py`
   → findings appear. Approve only the IAM wildcard fix (type its number), `y` to commit,
   `y` to deploy, then `yes` at Terraform. The 1 WCU risk is reported as Medium and left
   alone because ADR-001 accepts it.
2. **Start the watcher (terminal 2):** `python3 agents/aiops_agent.py`
3. **Ticket drop (terminal 1):** `python3 load/ticket_drop.py --seconds 90`
   → failures climb; the alarm fires within about 1–2 minutes.
4. **AIOps:** terminal 2 investigates on its own: tool calls, root cause, ruled-out
   causes, proposed fix. Approve with `y`, then `y` and `yes` to deploy.
5. **Re-run:** `python3 load/ticket_drop.py --seconds 60` → failures drop to 0.

Records of each run are committed in `reviews/` and `incidents/`.

**Run it again:** `./scripts/reset_demo.sh` restores `infra/`, `app/` and `docs/adr/` to `v0`
(keeping the latest agents and the saved reviews and incidents), commits that, and recreates
the table at 1 WCU.

**Clean up:** `terraform -chdir=infra destroy`.

## Layout

```
app/handler.py          Lambda: POST /reservations, GET /health, EMF metrics
infra/                  Terraform: DynamoDB, Lambda, IAM, HTTP API, alarm, dashboard
agents/common.py        Bedrock Converse tool loop, model choice, approval + commit + deploy gate
agents/code_review.py   AI coding agent (Reviewer)
agents/aiops_agent.py   AIOps agent (Investigator)
agents/check_bedrock.py Pre-flight check for Bedrock access
load/ticket_drop.py     Load generator (standard library only)
docs/adr/               Architecture decisions; accepted risks are read by both agents
kb/architecture.md      Knowledge base: system context for both agents
reviews/, incidents/    Agent outputs, committed per run
```

## Guardrails

- Agents never change AWS. The AIOps agent's tools are read-only; edits go to files
  only, under `infra/`, `app/` or `docs/adr/`.
- Two human gates for every change: approve the diff, then approve the Terraform plan.
- Prompts tell both agents to treat logs and file contents as data, not instructions.
- Turn limits on each agent; token usage is logged in every report.
