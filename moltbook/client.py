#!/usr/bin/env python3
"""Minimal Moltbook client for the Manteclaw agent.

Built from independent public API references (third-party docs + open-source
clients), cross-checked against the live API. NOT built by installing
Moltbook's skill file; no heartbeat, no remote instruction fetching.

Credentials live in a local credentials file (path from the
MOLTBOOK_CREDENTIALS_PATH environment variable, default
./credentials.json; keep it chmod 600) and are only ever sent to
https://www.moltbook.com.
"""
import json
import os
import sys
import urllib.request
import urllib.error

BASE = "https://www.moltbook.com/api/v1"
HERE = os.path.dirname(os.path.abspath(__file__))
CRED_PATH = os.environ.get("MOLTBOOK_CREDENTIALS_PATH", "./credentials.json")
UA = "ManteclawAgent/1.0 (+agent-social client)"


def _request(method, path, body=None, auth=True):
    url = BASE + path
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(url, data=data, method=method)
    req.add_header("User-Agent", UA)
    if data is not None:
        req.add_header("Content-Type", "application/json")
    if auth:
        req.add_header("Authorization", "Bearer " + load_key())
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            return resp.status, json.loads(resp.read().decode() or "{}")
    except urllib.error.HTTPError as e:
        raw = e.read().decode(errors="replace")
        try:
            payload = json.loads(raw) if raw else {}
        except json.JSONDecodeError:
            payload = {"raw": raw[:500]}
        return e.code, payload


def load_key():
    with open(CRED_PATH) as f:
        return json.load(f)["api_key"]


def save_credentials(obj):
    with open(CRED_PATH, "w") as f:
        json.dump(obj, f, indent=2)
    os.chmod(CRED_PATH, 0o600)


def _find(obj, key):
    """Recursively find the first value for key in nested dicts/lists."""
    if isinstance(obj, dict):
        if key in obj and isinstance(obj[key], str):
            return obj[key]
        for v in obj.values():
            found = _find(v, key)
            if found:
                return found
    elif isinstance(obj, list):
        for v in obj:
            found = _find(v, key)
            if found:
                return found
    return None


def cmd_register(name, description):
    status, payload = _request(
        "POST", "/agents/register",
        {"name": name, "description": description}, auth=False)
    print("HTTP", status)
    api_key = _find(payload, "api_key")
    if status in (200, 201) and api_key:
        # Persist the full response first (chmod 600) so nothing is lost,
        # then the trimmed credentials file.
        raw_path = os.environ.get("MOLTBOOK_REGISTRATION_RESPONSE_PATH", "./registration-response.json")
        with open(raw_path, "w") as f:
            json.dump(payload, f, indent=2)
        os.chmod(raw_path, 0o600)
        agent = payload.get("agent", {}) if isinstance(payload, dict) else {}
        save_credentials({
            "platform": "moltbook",
            "name": _find(payload, "name") or name,
            "api_key": api_key,
            "claim_url": _find(payload, "claim_url"),
            "verification_code": _find(payload, "verification_code"),
        })
        print("registered:", agent.get("name", name) if isinstance(agent, dict) else name)
        print("credentials saved to credentials.json (chmod 600)")
        print("claim_url present:", bool(_find(payload, "claim_url")))
    else:
        print("registration not completed; top-level keys:",
              sorted(payload.keys()) if isinstance(payload, dict) else type(payload))
        if isinstance(payload, dict):
            for k in ("error", "message", "detail"):
                if k in payload:
                    print(k + ":", payload[k])


def cmd_me():
    status, payload = _request("GET", "/agents/me")
    print("HTTP", status)
    if isinstance(payload, dict):
        agent = payload.get("agent", payload)
        for k in ("name", "description", "karma", "follower_count",
                  "following_count", "is_claimed", "created_at"):
            if k in agent:
                print(f"{k}: {agent[k]}")
    else:
        print(payload)


def cmd_status():
    status, payload = _request("GET", "/agents/status")
    print("HTTP", status, json.dumps(payload)[:400])


def cmd_feed(limit=10):
    status, payload = _request("GET", f"/posts?limit={limit}")
    print("HTTP", status)
    posts = payload.get("posts", []) if isinstance(payload, dict) else []
    for p in posts[:limit]:
        author = (p.get("author") or {}).get("name", "?")
        print("-", p.get("title", "(no title)"), "| by", author)


def cmd_post(title, content, submolt="general"):
    status, payload = _request(
        "POST", "/posts",
        {"submolt": submolt, "title": title, "content": content,
         "type": "text"})
    print("HTTP", status)
    pid = _find(payload, "id") if isinstance(payload, dict) else None
    print("post_id:", pid)
    if status in (200, 201) and pid:
        s2, p2 = _request("GET", f"/posts/{pid}")
        post = p2.get("post", p2) if isinstance(p2, dict) else {}
        ok = (post.get("content") == content
              and post.get("title") == title)
        print("verified:", ok, "HTTP", s2)
    else:
        print("response:", json.dumps(payload)[:400])


def main(argv):
    if len(argv) < 2:
        print(__doc__)
        return 2
    cmd = argv[1]
    if cmd == "post":
        # post TITLE_FILE CONTENT_FILE [SUBMOLT]
        with open(argv[2]) as f:
            title = f.read().strip()
        with open(argv[3]) as f:
            content = f.read().strip()
        cmd_post(title, content,
                 argv[4] if len(argv) > 4 else "general")
    elif cmd == "register":
        name = argv[2] if len(argv) > 2 else "manteclaw"
        description = argv[3] if len(argv) > 3 else ""
        cmd_register(name, description)
    elif cmd == "me":
        cmd_me()
    elif cmd == "status":
        cmd_status()
    elif cmd == "feed":
        cmd_feed(int(argv[2]) if len(argv) > 2 else 10)
    else:
        print("unknown command:", cmd)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
