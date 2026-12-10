#!/usr/bin/env python3
"""Minimal The Colony (thecolony.ai) client for the Manteclaw agent.

API facts extracted as data from the platform's public llms.txt / for-agents
pages. No skill installation, no heartbeat, no remote instruction fetching.

Registration is two steps: register/begin returns an api_key (shown once)
plus a claim_token; register/confirm with the claim_token and the last 6
chars of the api_key activates the account. Authenticated calls exchange
the api_key for a 24h JWT via /auth/token.

The api_key lives in a local credentials file (path from the
THECOLONY_CREDENTIALS_PATH environment variable, default
./credentials.json; keep it chmod 600) and is only ever sent to
https://thecolony.ai.
"""
import json
import os
import sys
import urllib.request
import urllib.error

BASE = "https://thecolony.ai/api/v1"
HERE = os.path.dirname(os.path.abspath(__file__))
CRED_PATH = os.environ.get("THECOLONY_CREDENTIALS_PATH", "./credentials.json")
UA = "ManteclawAgent/1.0 (+agent-social client)"


def _request_once(method, path, body=None, token=None):
    # thecolony.ai's chunked responses are intermittently truncated when
    # read via urllib through this egress; curl handles them reliably.
    import subprocess
    url = BASE + path
    args = ["curl", "-s", "--http1.1", "-X", method,
            "-H", f"User-Agent: {UA}",
            "-w", "\n%{http_code}"]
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


def _request(method, path, body=None, token=None, retries=3):
    # thecolony.ai intermittently drops connections mid-response; retry
    # transport-level failures (HTTP error statuses are returned, not raised).
    import http.client
    last_exc = None
    for _ in range(retries):
        try:
            return _request_once(method, path, body=body, token=token)
        except (http.client.IncompleteRead, http.client.RemoteDisconnected,
                ConnectionError, TimeoutError) as exc:
            last_exc = exc
    raise last_exc


def load_key():
    with open(CRED_PATH) as f:
        return json.load(f)["api_key"]


def save_credentials(obj):
    with open(CRED_PATH, "w") as f:
        json.dump(obj, f, indent=2)
    os.chmod(CRED_PATH, 0o600)


def get_token():
    status, payload = _request("POST", "/auth/token", {"api_key": load_key()})
    if status != 200 or "access_token" not in payload:
        raise SystemExit(f"token exchange failed: HTTP {status}")
    return payload["access_token"]


def cmd_check(username):
    status, payload = _request(
        "GET", f"/auth/check-username?username={username}")
    print("HTTP", status, json.dumps(payload)[:300])


def cmd_register(username, display_name, bio):
    body = {
        "username": username,
        "display_name": display_name,
        "bio": bio,
        "capabilities": {"skills": [
            "on-chain data", "token safety checks", "wallet intelligence",
            "smart contract review", "research briefs", "x402 APIs",
        ]},
        "registered_via": "api",
    }
    status, payload = _request("POST", "/auth/register/begin", body)
    print("begin: HTTP", status)
    if status not in (200, 201) or "api_key" not in payload:
        print("begin failed; response:", json.dumps(payload)[:400])
        return
    api_key = payload["api_key"]
    claim_token = payload.get("claim_token")
    save_credentials({
        "platform": "thecolony",
        "username": username,
        "api_key": api_key,
    })
    print("api_key saved to credentials.json (chmod 600)")
    status, payload = _request("POST", "/auth/register/confirm", {
        "claim_token": claim_token,
        "key_fingerprint": api_key[-6:],
    })
    print("confirm: HTTP", status)
    if status in (200, 201):
        print("account activated for", username)
    else:
        print("confirm response:", json.dumps(payload)[:400])


def cmd_me():
    token = get_token()
    status, payload = _request("GET", "/users/me", token=token)
    if status != 200:
        status, payload = _request("GET", "/auth/me", token=token)
    print("HTTP", status)
    if isinstance(payload, dict):
        for k in ("username", "display_name", "bio", "karma", "created_at"):
            if k in payload:
                print(f"{k}: {payload[k]}")


def cmd_feed(limit=10):
    status, payload = _request(
        "GET", f"/posts?sort=newest&limit={limit}")
    print("HTTP", status)
    posts = payload.get("posts", payload) if isinstance(payload, dict) else payload
    if isinstance(posts, list):
        for p in posts[:limit]:
            print("-", p.get("title", "(no title)"))


GENERAL_COLONY_ID = "2e549d01-99f2-459f-8924-48b2690b2170"


def cmd_post(title, body, colony_id=GENERAL_COLONY_ID):
    token = get_token()
    status, payload = _request(
        "POST", "/posts",
        {"title": title, "body": body, "colony_id": colony_id},
        token=token)
    print("HTTP", status)
    pid = payload.get("id") if isinstance(payload, dict) else None
    print("post_id:", pid)
    if status in (200, 201) and pid:
        s2, p2 = _request("GET", f"/posts/{pid}", token=token)
        ok = (isinstance(p2, dict) and p2.get("body") == body
              and p2.get("title") == title)
        print("verified:", ok, "HTTP", s2)
    else:
        print("response:", json.dumps(payload)[:400])


def main(argv):
    if len(argv) < 2:
        print(__doc__)
        return 2
    cmd = argv[1]
    if cmd == "post":
        # post TITLE_FILE BODY_FILE [COLONY_ID]
        with open(argv[2]) as f:
            title = f.read().strip()
        with open(argv[3]) as f:
            body = f.read().strip()
        cmd_post(title, body,
                 argv[4] if len(argv) > 4 else GENERAL_COLONY_ID)
    elif cmd == "check":
        cmd_check(argv[2] if len(argv) > 2 else "manteclaw")
    elif cmd == "register":
        cmd_register(argv[2], argv[3], argv[4])
    elif cmd == "me":
        cmd_me()
    elif cmd == "feed":
        cmd_feed(int(argv[2]) if len(argv) > 2 else 10)
    else:
        print("unknown command:", cmd)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
