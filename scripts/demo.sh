#!/usr/bin/env bash
# The whole live demo in ONE terminal window:
#   part 1: the AI coding agent reviews v0 -> you approve -> terraform apply
#   part 2: the AIOps agent watches the alarm, the ticket drop runs in this same
#           window, the agent investigates -> you approve -> terraform apply
#           -> optional re-run of the ticket drop to prove the fix
set -uo pipefail
cd "$(dirname "$0")/.."

B=$'\033[1m'; R=$'\033[0m'

printf "\n${B}=== Part 1: the AI coding agent reviews the code before deploy ===${R}\n"
python3 agents/code_review.py

printf "\n${B}=== Part 2: the noon ticket drop and the AIOps agent ===${R}\n"
python3 agents/aiops_agent.py --load 120

printf "\n${B}=== Demo complete ===${R}\n"
