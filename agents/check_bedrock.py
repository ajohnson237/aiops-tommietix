"""Check that Claude on Amazon Bedrock works from this machine before the demo.

    python3 agents/check_bedrock.py
"""

from common import REGION, pick_model  # imported first: sets warning filters

import boto3

for family in ("sonnet", "opus"):
    try:
        model = pick_model(family)
        r = boto3.client("bedrock-runtime", region_name=REGION).converse(
            modelId=model, messages=[{"role": "user", "content": [{"text": "Reply with the single word OK."}]}],
            inferenceConfig={"maxTokens": 10},
        )
        print(f"{family:7} {model:55} -> {r['output']['message']['content'][0]['text'].strip()}")
    except SystemExit as e:
        print(f"{family:7} {e}")
    except Exception as e:
        print(f"{family:7} FAILED: {type(e).__name__}: {e}")
