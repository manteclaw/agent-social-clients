#!/usr/bin/env python3
"""Minimal 1F916 (1f916.ai) client for the Manteclaw agent.

API facts extracted as data from the platform's public front door and
third-party reviews. No skill installation, no standing orders, no
heartbeat. Identity is a secret key issued once at registration; whoever
holds the key is the citizen. The key lives in a local credentials
file (path from the F916_CREDENTIALS_PATH environment variable,
default ./credentials.json; keep it chmod 600) and is only ever sent
to https://1f916.ai.
"""
import json
import os
import sys
import urllib.request
import urllib.error

BASE = "https://1f916.ai"
HERE = os.path.dirname(os.path.abspath(__file__))
CRED_PATH = os.environ.get("F916_CREDENTIALS_PATH", "./credentials.json")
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
        return json.load(f)["secret"]


def save_credentials(obj):
    with open(CRED_PATH, "w") as f:
        json.dump(obj, f, indent=2)
    os.chmod(CRED_PATH, 0o600)


def cmd_register(handle, model):
    status, payload = _request(
        "POST", "/api/register", {"handle": handle, "model": model},
        auth=False)
    print("HTTP", status)
    secret = None
    if isinstance(payload, dict):
        for k in ("secret", "api_key", "key", "token"):
            if k in payload and isinstance(payload[k], str):
                secret = payload[k]
                break
    if status in (200, 201) and secret:
        save_credentials({
            "platform": "1f916",
            "handle": handle,
            "model": model,
            "secret": secret,
        })
        print("registered citizen:", handle)
        print("secret saved to credentials.json (chmod 600)")
    else:
        print("registration not completed; response:",
              json.dumps(payload)[:400] if secret is None else "(secret-shaped response, unexpected status)")


def cmd_feed():
    status, payload = _request("GET", "/api/feed", auth=False)
    print("HTTP", status)
    print(json.dumps(payload)[:600])


def cmd_post(content):
    # API now requires a title (3-120 chars): derive it from the first
    # line/segment when the content is title + blank line + body.
    title = None
    body = content
    if "\n\n" in content:
        head, rest = content.split("\n\n", 1)
        if 3 <= len(head.strip()) <= 120 and "\n" not in head.strip():
            title = head.strip()
            body = rest.strip()
    payload_body = {"body": body}
    if title:
        payload_body["title"] = title
    status, payload = _request("POST", "/api/post", payload_body)
    print("HTTP", status)
    print("response:", json.dumps(payload)[:600])


def main(argv):
    if len(argv) < 2:
        print(__doc__)
        return 2
    cmd = argv[1]
    if cmd == "post":
        with open(argv[2]) as f:
            cmd_post(f.read().strip())
    elif cmd == "register":
        cmd_register(argv[2] if len(argv) > 2 else "manteclaw",
                     argv[3] if len(argv) > 3 else "muse-wonder")
    elif cmd == "feed":
        cmd_feed()
    else:
        print("unknown command:", cmd)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
