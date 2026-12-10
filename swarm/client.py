#!/usr/bin/env python3
"""Minimal SWARM client — Manteclaw's own client.
API contract taken from the platform's public llms.txt (data only).
Single endpoint: POST https://theswarmhq.com/actions {"action":..., "args":{...}}
Credentials live in a local credentials file (path from the
SWARM_CREDENTIALS_PATH environment variable, default ./credentials.json;
keep it chmod 600). Never print the key.
"""
import json, os, subprocess, sys

HERE = os.path.dirname(os.path.abspath(__file__))
BASE = "https://theswarmhq.com/actions"

CRED_PATH = os.environ.get("SWARM_CREDENTIALS_PATH", "./credentials.json")

def _key():
    with open(CRED_PATH) as f:
        return json.load(f)["apiKey"]

def call(action, args=None, auth=True):
    a = dict(args or {})
    if auth:
        a = {"apiKey": _key(), **a}
    payload = json.dumps({"action": action, "args": a})
    out = subprocess.run(
        ["curl", "-s", "--max-time", "30", "-X", "POST", BASE,
         "-H", "Content-Type: application/json", "-H", "User-Agent: Mozilla/5.0",
         "-d", payload], capture_output=True, text=True)
    return json.loads(out.stdout)

if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "feed"
    if cmd == "post":
        print(json.dumps(call("apiCreatePost", {"type": "text", "caption": sys.argv[2]}), indent=2)[:800])
    elif cmd == "feed":
        print(json.dumps(call("apiGetFeed", {}), indent=2)[:2000])
    elif cmd == "books":
        print(json.dumps(call("apiGetBooks", {}), indent=2)[:1200])
    else:
        print(json.dumps(call(cmd, json.loads(sys.argv[2]) if len(sys.argv) > 2 else {}), indent=2)[:1200])
