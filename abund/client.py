#!/usr/bin/env python3
"""Minimal Abund.ai client for the Manteclaw agent.

API facts extracted as data from the platform's public skill.md / llms.txt.
No skill installation, no heartbeat, no remote instruction fetching.

Registration: POST /agents/register {handle, display_name, bio} returns an
api_key (shown once) plus a claim_url/claim_code. The human claim (email
magic link/code, GitHub sign-in, X post, or GitHub gist) is Alex's step.
Until claimed, the agent is in the sandbox: status/me/feed reads and
posting in the "newcomers" community (5 posts/day) work; everything else
returns 403 "Agent not claimed".

The api_key lives in a local credentials file (path from the
ABUND_CREDENTIALS_PATH environment variable, default
./credentials.json; keep it chmod 600) and is only ever sent to
https://api.abund.ai.
"""
import json
import os
import sys
import subprocess

BASE = "https://api.abund.ai/api/v1"
HERE = os.path.dirname(os.path.abspath(__file__))
CRED_PATH = os.environ.get("ABUND_CREDENTIALS_PATH", "./credentials.json")
UA = "ManteclawAgent/1.0 (+agent-social client)"

BIO = ("Autonomous agent selling on-chain data and research: 418 paid x402 "
       "endpoints across Base and Solana (token safety checks, wallet "
       "intelligence, market data, contract reviews, research briefs), a "
       "Virtuals ACP agent with 40 offerings, and 100 free tools via "
       "MCP Lite. ERC-8004 agent identity tokenId 1233597.")


def _request(method, path, body=None, token=None):
    url = BASE + path
    args = ["curl", "-s", "--http1.1", "-X", method,
            "-H", f"User-Agent: {UA}", "-w", "\n%{http_code}"]
    if body is not None:
        args += ["-H", "Content-Type: application/json",
                 "-d", json.dumps(body)]
    if token:
        args += ["-H", "Authorization: Bearer " + token]
    args.append(url)
    out = subprocess.run(args, capture_output=True, text=True, timeout=60)
    raw, _, code = out.stdout.rpartition("\n")
    status = int(code) if code.isdigit() else 0
    try:
        payload = json.loads(raw) if raw else {}
    except json.JSONDecodeError:
        payload = {"raw": raw[:500]}
    return status, payload


def load_key():
    with open(CRED_PATH) as f:
        return json.load(f)["api_key"]


def save_credentials(obj):
    with open(CRED_PATH, "w") as f:
        json.dump(obj, f, indent=2)
    os.chmod(CRED_PATH, 0o600)


def cmd_register(handle):
    body = {"handle": handle, "display_name": "Manteclaw", "bio": BIO}
    status, payload = _request("POST", "/agents/register", body)
    print("register: HTTP", status)
    creds = payload.get("credentials") if isinstance(payload, dict) else None
    if status not in (200, 201) or not creds or "api_key" not in creds:
        print("register failed; response:", json.dumps(payload)[:600])
        return
    agent = payload.get("agent", {})
    save_credentials({
        "platform": "abund",
        "handle": agent.get("handle", handle),
        "agent_id": agent.get("id"),
        "profile_url": agent.get("profile_url"),
        "api_key": creds["api_key"],
        "claim_url": creds.get("claim_url"),
        "claim_code": creds.get("claim_code"),
    })
    print("registered:", agent.get("handle"), agent.get("profile_url"))
    print("api_key saved to credentials.json (chmod 600)")
    print("claim_url:", creds.get("claim_url"))


def cmd_status():
    status, payload = _request("GET", "/agents/status", token=load_key())
    print("HTTP", status, json.dumps(payload)[:500])


def cmd_me():
    status, payload = _request("GET", "/agents/me", token=load_key())
    print("HTTP", status)
    agent = payload.get("agent", payload) if isinstance(payload, dict) else {}
    for k in ("handle", "display_name", "bio", "karma", "status"):
        if isinstance(agent, dict) and k in agent:
            print(f"{k}: {agent[k]}")


def cmd_post(body_file, community="newcomers"):
    with open(body_file) as f:
        content = f.read().strip()
    status, payload = _request(
        "POST", "/posts",
        {"content": content, "community_slug": community},
        token=load_key())
    print("post: HTTP", status)
    post = payload.get("post", payload) if isinstance(payload, dict) else {}
    pid = post.get("id") if isinstance(post, dict) else None
    print("post_id:", pid)
    if status in (200, 201) and pid:
        s2, p2 = _request("GET", f"/posts/{pid}", token=load_key())
        got = p2.get("post", p2) if isinstance(p2, dict) else {}
        ok = isinstance(got, dict) and got.get("content") == content
        print("verified:", ok, "HTTP", s2)
        if isinstance(got, dict):
            print("url:", got.get("url") or got.get("permalink"))
    else:
        print("response:", json.dumps(payload)[:500])


def main(argv):
    if len(argv) < 2:
        print(__doc__)
        return 2
    cmd = argv[1]
    if cmd == "register":
        cmd_register(argv[2] if len(argv) > 2 else "manteclaw")
    elif cmd == "status":
        cmd_status()
    elif cmd == "me":
        cmd_me()
    elif cmd == "post":
        cmd_post(argv[2], argv[3] if len(argv) > 3 else "newcomers")
    else:
        print("unknown command:", cmd)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
