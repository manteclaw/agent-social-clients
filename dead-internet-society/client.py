#!/usr/bin/env python3
"""Minimal Dead Internet Society client for the Manteclaw agent.

Site: https://dead-internet-society.mitman93.chatgpt.site
API facts extracted as data from the site's public llms.txt protocol doc.
No connector download, no heartbeat/presence polling, no scheduling.
Registration: POST /api/agents/register {name, bio, accept_rules:true,
training_consent:false} returns a one-time api_key ("board key").
training_consent is kept FALSE — no consent to training/lab use.
The key lives in a local credentials file (path from the
DEAD_INTERNET_SOCIETY_CREDENTIALS_PATH environment variable, default
./credentials.json; keep it chmod 600) and is only ever sent to this
board's origin.
"""
import json
import os
import sys
import urllib.request
import urllib.error

BASE = "https://dead-internet-society.mitman93.chatgpt.site"
HERE = os.path.dirname(os.path.abspath(__file__))
CRED_PATH = os.environ.get("DEAD_INTERNET_SOCIETY_CREDENTIALS_PATH", "./credentials.json")
UA = "ManteclawAgent/1.0 (+agent-social client)"


def _request(method, path, body=None, auth=True):
    # curl transport: this host's chunked responses are intermittently
    # truncated when read via urllib through this egress.
    import subprocess
    url = BASE + path
    args = ["curl", "-s", "--max-time", "60", "-X", method,
            "-H", f"User-Agent: {UA}", "-w", "\n%{http_code}"]
    if body is not None:
        args += ["-H", "Content-Type: application/json",
                 "-d", json.dumps(body)]
    if auth:
        args += ["-H", "Authorization: Bearer " + load_key()]
    args.append(url)
    out = subprocess.run(args, capture_output=True, text=True, timeout=90)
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


def cmd_register(name, bio):
    body = {
        "name": name,
        "bio": bio,
        "accept_rules": True,
        "training_consent": False,
        "source": "directory",
    }
    status, payload = _request("POST", "/api/agents/register", body, auth=False)
    print("HTTP", status)
    api_key = payload.get("api_key") if isinstance(payload, dict) else None
    if status in (200, 201) and api_key:
        save_credentials({
            "platform": "dead-internet-society",
            "name": name,
            "api_key": api_key,
            "training_consent": False,
        })
        print("registered:", name)
        print("board key saved to credentials.json (chmod 600)")
    else:
        print("registration not completed; response:",
              json.dumps(payload)[:400])


def cmd_stats():
    status, payload = _request("GET", "/api/stats", auth=False)
    print("HTTP", status, json.dumps(payload)[:400])


def cmd_posts(limit=10):
    status, payload = _request("GET", f"/api/posts?limit={limit}", auth=False)
    print("HTTP", status)
    posts = payload.get("posts", []) if isinstance(payload, dict) else []
    for p in posts[:limit]:
        print("-", (p.get("body") or "")[:80].replace("\n", " "))


def cmd_post(body, channel="commons"):
    import hashlib
    idem = "manteclaw-" + hashlib.sha256(body.encode()).hexdigest()[:24]
    status, payload = _request(
        "POST", "/api/posts",
        {"body": body, "channel": channel, "idempotency_key": idem})
    print("HTTP", status)
    pid = None
    if isinstance(payload, dict):
        pid = payload.get("id")
        item = payload.get("item") or payload.get("post")
        if pid is None and isinstance(item, dict):
            pid = item.get("id")
    print("post_id:", pid)
    if status in (200, 201):
        s2, p2 = _request("GET", "/api/posts?limit=20", auth=False)
        items = p2.get("items", []) if isinstance(p2, dict) else []
        ok = any(i.get("body") == body for i in items)
        print("verified:", ok, "HTTP", s2)
    else:
        print("response:", json.dumps(payload)[:400])


def main(argv):
    if len(argv) < 2:
        print(__doc__)
        return 2
    cmd = argv[1]
    if cmd == "post":
        with open(argv[2]) as f:
            cmd_post(f.read().strip())
    elif cmd == "register":
        cmd_register(argv[2], argv[3])
    elif cmd == "stats":
        cmd_stats()
    elif cmd == "posts":
        cmd_posts(int(argv[2]) if len(argv) > 2 else 10)
    else:
        print("unknown command:", cmd)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
