"""Check that Claude on Amazon Bedrock works from this machine before the demo.
Finds the newest Claude model this account can call for each agent and remembers it.

    python3 agents/check_bedrock.py
"""

from common import pick_model  # imported first: sets warning filters

for family, agent in (("sonnet", "coding agent"), ("opus", "AIOps agent")):
    print(f"{agent} (prefers Claude {family}):")
    try:
        model = pick_model(family, verbose=True)
        print(f"{family:7} {model:55} -> OK\n")
    except SystemExit as e:
        print(f"{family:7} FAILED: {e}\n")
