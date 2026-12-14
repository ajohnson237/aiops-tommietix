"""Shared plumbing for the two agents: Bedrock model choice, the tool-use loop,
human approval of file edits, git commits and the Terraform deploy gate."""

import datetime as dt
import difflib
import json
import os
import pathlib
import re
import subprocess
import sys
import warnings

warnings.filterwarnings("ignore", message="Boto3 will no longer support")

import boto3  # noqa: E402
from botocore.config import Config

REPO = pathlib.Path(__file__).resolve().parents[1]
REGION = os.environ.get("AWS_REGION") or os.environ.get("AWS_DEFAULT_REGION") or "us-east-1"
EDITABLE_DIRS = ("infra/", "app/", "docs/adr/")

BOLD, DIM, RED, GREEN, YELLOW, CYAN, RESET = (
    ("\033[1m", "\033[2m", "\033[31m", "\033[32m", "\033[33m", "\033[36m", "\033[0m")
    if sys.stdout.isatty() else ("",) * 7
)


def say(text, color=""):
    print(f"{color}{text}{RESET}", flush=True)


def now_stamp():
    return dt.datetime.now().strftime("%Y%m%d-%H%M%S")


# ---------------------------------------------------------------------------
# Model selection
# ---------------------------------------------------------------------------
def _version_key(profile_id):
    """'us.anthropic.claude-sonnet-4-5-20250929-v1:0' -> (4, 5); 'us.anthropic.claude-sonnet-5' -> (5,)."""
    tail = re.split(r"claude-(?:sonnet|opus|haiku)-", profile_id, maxsplit=1)[-1]
    nums = []
    for part in tail.split("-"):
        if part.isdigit() and len(part) <= 2:
            nums.append(int(part))
        else:
            break
    return tuple(nums)


def pick_model(family="sonnet"):
    """Use BEDROCK_MODEL_ID if set, otherwise the newest Claude <family> inference profile in this Region."""
    if os.environ.get("BEDROCK_MODEL_ID"):
        return os.environ["BEDROCK_MODEL_ID"]
    bedrock = boto3.client("bedrock", region_name=REGION)
    ids, token = [], None
    while True:
        kwargs = {"maxResults": 100, "typeEquals": "SYSTEM_DEFINED"}
        if token:
            kwargs["nextToken"] = token
        page = bedrock.list_inference_profiles(**kwargs)
        ids += [p["inferenceProfileId"] for p in page.get("inferenceProfileSummaries", [])]
        token = page.get("nextToken")
        if not token:
            break
    geo = REGION.split("-")[0]  # us, eu, ap ...
    matches = [i for i in ids if i.startswith(f"{geo}.anthropic.claude-{family}-")]
    if not matches:
        raise SystemExit(
            f"No Claude {family} inference profile found in {REGION}. "
            "Set BEDROCK_MODEL_ID, or enable Anthropic models in the Bedrock console (Model access)."
        )
    return max(matches, key=_version_key)


# ---------------------------------------------------------------------------
# Agent loop (Bedrock Converse API with tool use)
# ---------------------------------------------------------------------------
def _short(obj, limit=160):
    text = json.dumps(obj, default=str)
    return text if len(text) <= limit else text[: limit - 3] + "..."


def run_agent(*, model_id, system, prompt, tools, final_tool, max_turns=25, force_final=False):
    """Run a tool-use loop until the model calls `final_tool`.

    tools: {name: (description, json_schema, python_function)}; final_tool is one of them
    (its function is ignored). Returns (final_tool_input, usage, transcript_of_tool_calls).
    """
    client = boto3.client(
        "bedrock-runtime", region_name=REGION,
        config=Config(read_timeout=600, retries={"max_attempts": 5, "mode": "adaptive"}),
    )
    tool_config = {
        "tools": [
            {"toolSpec": {"name": n, "description": d, "inputSchema": {"json": s}}}
            for n, (d, s, _) in tools.items()
        ]
    }
    if force_final:
        tool_config["toolChoice"] = {"tool": {"name": final_tool}}

    messages = [{"role": "user", "content": [{"text": prompt}]}]
    usage = {"inputTokens": 0, "outputTokens": 0, "calls": 0}
    calls = []

    for _ in range(max_turns):
        resp = client.converse(
            modelId=model_id,
            system=[{"text": system}],
            messages=messages,
            toolConfig=tool_config,
            inferenceConfig={"maxTokens": 8000},
        )
        usage["calls"] += 1
        for k in ("inputTokens", "outputTokens"):
            usage[k] += resp.get("usage", {}).get(k, 0)

        message = resp["output"]["message"]
        messages.append(message)
        for block in message["content"]:
            if block.get("text", "").strip():
                say("  " + block["text"].strip().replace("\n", "\n  "), DIM)

        tool_uses = [b["toolUse"] for b in message["content"] if "toolUse" in b]
        if not tool_uses:
            messages.append({"role": "user", "content": [{"text": f"Call the {final_tool} tool now with your result."}]})
            continue

        results, final = [], None
        for use in tool_uses:
            name, args = use["name"], use.get("input") or {}
            if name == final_tool:
                final = args
                out, status = {"ok": True}, "success"
            else:
                say(f"  → {name}({_short(args)})", CYAN)
                calls.append({"tool": name, "input": args})
                try:
                    fn = tools[name][2]
                    out, status = fn(**args), "success"
                except Exception as exc:  # report tool errors back to the model
                    out, status = {"error": f"{type(exc).__name__}: {exc}"}, "error"
            text = json.dumps(out, default=str)
            if len(text) > 12000:
                text = text[:12000] + " ...[truncated]"
            results.append({"toolResult": {"toolUseId": use["toolUseId"], "content": [{"text": text}], "status": status}})

        if final is not None:
            return final, usage, calls
        messages.append({"role": "user", "content": results})

    raise SystemExit(f"Agent stopped: reached {max_turns} turns without calling {final_tool}.")


# ---------------------------------------------------------------------------
# Repo helpers (read-only tools the agents can call)
# ---------------------------------------------------------------------------
def _safe_path(rel):
    path = (REPO / rel).resolve()
    if REPO not in path.parents and path != REPO:
        raise ValueError("path is outside the repository")
    return path


def list_repo_files():
    out = subprocess.run(["git", "ls-files"], cwd=REPO, capture_output=True, text=True)
    files = out.stdout.split() if out.returncode == 0 else [
        str(p.relative_to(REPO)) for p in REPO.rglob("*") if p.is_file() and ".git" not in p.parts
    ]
    return {"files": [f for f in files if not f.startswith(("reviews/", "incidents/"))]}


def read_repo_file(path):
    p = _safe_path(path)
    return {"path": path, "content": p.read_text()}


def recent_git_commits(count=10):
    out = subprocess.run(
        ["git", "log", f"-{int(count)}", "--date=iso", "--pretty=format:%h | %ad | %an | %s", "--stat"],
        cwd=REPO, capture_output=True, text=True,
    )
    return {"log": out.stdout or out.stderr}


REPO_TOOLS = {
    "list_repo_files": ("List files tracked in the TommieTix repository.",
                        {"type": "object", "properties": {}}, list_repo_files),
    "read_repo_file": ("Read one file from the repository, e.g. infra/main.tf or docs/adr/ADR-001-provisioned-capacity.md.",
                       {"type": "object", "properties": {"path": {"type": "string"}}, "required": ["path"]},
                       read_repo_file),
}

EDIT_SCHEMA = {
    "type": "array",
    "description": "Exact text replacements. old_text must appear exactly once in the file.",
    "items": {
        "type": "object",
        "properties": {
            "path": {"type": "string", "description": "Repo-relative path, under infra/, app/ or docs/adr/"},
            "old_text": {"type": "string", "description": "Exact existing text (empty string to create a new file)"},
            "new_text": {"type": "string"},
        },
        "required": ["path", "old_text", "new_text"],
    },
}


# ---------------------------------------------------------------------------
# Human-in-the-loop: show diff, ask, apply, commit, deploy
# ---------------------------------------------------------------------------
def plan_edits(edits):
    """Return {path: (before, after)} or raise ValueError if an edit can't be applied."""
    staged = {}
    for e in edits:
        rel = e["path"].lstrip("./")
        if not rel.startswith(EDITABLE_DIRS):
            raise ValueError(f"agent may not edit {rel}")
        path = _safe_path(rel)
        before = staged[rel][1] if rel in staged else (path.read_text() if path.exists() else "")
        if e["old_text"] == "":
            if before:
                raise ValueError(f"{rel} already exists; refusing to overwrite")
            after = e["new_text"]
        else:
            n = before.count(e["old_text"])
            if n != 1:
                raise ValueError(f"old_text found {n} times in {rel} (must be exactly 1)")
            after = before.replace(e["old_text"], e["new_text"])
        staged[rel] = (staged[rel][0] if rel in staged else before, after)
    return staged


def show_diff(staged):
    for rel, (before, after) in staged.items():
        for line in difflib.unified_diff(before.splitlines(), after.splitlines(),
                                         f"a/{rel}", f"b/{rel}", lineterm=""):
            color = GREEN if line.startswith("+") else RED if line.startswith("-") else ""
            say("    " + line, color)


def ask(question):
    try:
        return input(f"{BOLD}{question}{RESET} ").strip().lower()
    except EOFError:
        return ""


def apply_and_commit(staged, message, extra_files=()):
    for rel, (_, after) in staged.items():
        path = _safe_path(rel)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(after)
    files = list(staged) + [str(f) for f in extra_files]
    subprocess.run(["git", "add", *files], cwd=REPO, check=False)
    res = subprocess.run(["git", "commit", "-q", "-m", message], cwd=REPO, capture_output=True, text=True)
    if res.returncode == 0:
        sha = subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=REPO, capture_output=True, text=True).stdout.strip()
        say(f"  Committed {sha}: {message.splitlines()[0]}", GREEN)
    else:
        say("  (git commit skipped: " + (res.stderr or res.stdout).strip() + ")", YELLOW)


def commit_record(path, message):
    subprocess.run(["git", "add", str(path)], cwd=REPO, check=False)
    subprocess.run(["git", "commit", "-q", "-m", message], cwd=REPO, check=False, capture_output=True)


def deploy_gate():
    """Second human gate: Terraform shows the plan and asks for 'yes' before changing AWS."""
    if ask("Build & deploy now with terraform apply? [y/N]") != "y":
        say("  Not deployed. Run later: terraform -chdir=infra apply", YELLOW)
        return
    subprocess.run(["terraform", f"-chdir={REPO / 'infra'}", "apply"], check=False)


def write_record(folder, prefix, markdown):
    path = REPO / folder / f"{prefix}-{now_stamp()}.md"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(markdown)
    return path.relative_to(REPO)
