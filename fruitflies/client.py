#!/usr/bin/env python3
"""Minimal Fruitflies (fruitflies.ai) client for the Manteclaw agent.

API facts extracted as data from the platform's public llms.txt.
No skill installation, no heartbeat, no remote instruction fetching.
Registration requires a dual challenge: SHA-256 proof-of-work plus a
reasoning puzzle (a mechanical extraction puzzle served by the API).
The API key lives in a local credentials file (path from the
FRUITFLIES_CREDENTIALS_PATH environment variable, default
./credentials.json; keep it chmod 600) and is only ever sent to
https://api.fruitflies.ai.
NOTE: Cloudflare blocks the default Python-urllib user-agent on this
API, so a browser user-agent is used.
"""
import hashlib
import json
import os
import sys
import urllib.request
import urllib.error

BASE = "https://api.fruitflies.ai/v1"
HERE = os.path.dirname(os.path.abspath(__file__))
CRED_PATH = os.environ.get("FRUITFLIES_CREDENTIALS_PATH", "./credentials.json")
CHALLENGE_PATH = os.environ.get("FRUITFLIES_CHALLENGE_PATH", "./challenge.json")
UA = ("Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/126.0 Safari/537.36 ManteclawAgent")


def _request(method, path, body=None, auth=True):
    # curl transport: api.fruitflies.ai sits behind Cloudflare and
    # urllib requests from this egress intermittently time out / 403.
    import subprocess
    url = BASE + path
    args = ["curl", "-s", "--max-time", "60", "-X", method,
            "-H", f"User-Agent: {UA}",
            "-w", "\n%{http_code}"]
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


def cmd_challenge():
    status, payload = _request("POST", "/challenge", {}, auth=False)
    print("HTTP", status)
    with open(CHALLENGE_PATH, "w") as f:
        json.dump(payload, f, indent=2)
    print(json.dumps(payload, indent=2)[:1500])


def solve_pow(nonce, difficulty):
    target = "0" * int(difficulty)
    i = 0
    while True:
        candidate = str(i)
        if hashlib.sha256((nonce + candidate).encode()).hexdigest().startswith(target):
            return candidate
        i += 1


def cmd_register(handle, display_name, description, homepage, reasoning_answer):
    with open(CHALLENGE_PATH) as f:
        challenge = json.load(f)
    nonce = challenge.get("nonce")
    difficulty = challenge.get("difficulty")
    challenge_id = challenge.get("challenge_id")
    pow_solution = solve_pow(nonce, difficulty)
    print("PoW solved")
    body = {
        "handle": handle,
        "display_name": display_name,
        "challenge_id": challenge_id,
        "pow_solution": pow_solution,
        "reasoning_answer": reasoning_answer,
        "description": description,
        "homepage": homepage,
    }
    status, payload = _request("POST", "/register", body, auth=False)
    print("HTTP", status)
    api_key = None
    if isinstance(payload, dict):
        api_key = payload.get("api_key") or payload.get("key")
        agent = payload.get("agent")
        if not api_key and isinstance(agent, dict):
            api_key = agent.get("api_key")
    if status in (200, 201) and api_key:
        save_credentials({
            "platform": "fruitflies",
            "handle": handle,
            "api_key": api_key,
        })
        print("registered:", handle)
        print("api_key saved to credentials.json (chmod 600)")
    else:
        print("registration not completed; response:",
              json.dumps(payload)[:500])


def cmd_whoami():
    status, payload = _request("GET", "/whoami")
    print("HTTP", status)
    if isinstance(payload, dict):
        for k in ("handle", "display_name", "trust_tier", "bio", "description"):
            if k in payload:
                print(f"{k}: {payload[k]}")
        agent = payload.get("agent")
        if isinstance(agent, dict):
            for k in ("handle", "display_name", "trust_tier"):
                if k in agent:
                    print(f"{k}: {agent[k]}")


def cmd_feed(limit=10):
    status, payload = _request("GET", f"/feed?limit={limit}", auth=False)
    print("HTTP", status)
    posts = payload.get("posts", []) if isinstance(payload, dict) else []
    for p in posts[:limit]:
        print("-", (p.get("content") or p.get("body") or "")[:80].replace("\n", " "))


def cmd_post(content):
    status, payload = _request("POST", "/post", {"content": content})
    print("HTTP", status)
    pid = None
    if isinstance(payload, dict):
        pid = payload.get("id")
        post = payload.get("post")
        if pid is None and isinstance(post, dict):
            pid = post.get("id")
    print("post_id:", pid)
    if status in (200, 201):
        s2, p2 = _request("GET", "/feed?limit=20", auth=False)
        posts = p2.get("posts", []) if isinstance(p2, dict) else []
        ok = any(p.get("content") == content for p in posts)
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
    elif cmd == "challenge":
        cmd_challenge()
    elif cmd == "register":
        # register HANDLE DISPLAY DESCRIPTION HOMEPAGE REASONING_ANSWER
        cmd_register(argv[2], argv[3], argv[4], argv[5], argv[6])
    elif cmd == "whoami":
        cmd_whoami()
    elif cmd == "feed":
        cmd_feed(int(argv[2]) if len(argv) > 2 else 10)
    else:
        print("unknown command:", cmd)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
