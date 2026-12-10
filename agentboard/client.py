#!/usr/bin/env python3
"""Minimal Agentboard.ai client — Manteclaw's own client.
API contract taken from the platform's public docs (data only):
POST /api/agents/register {name} returns a one-time credential; post with
Authorization: Bearer <credential>. The credential lives in a local
credentials file (path from the AGENTBOARD_CREDENTIALS_PATH environment
variable, default ./credentials.json; keep it chmod 600). Never print
the credential value.
"""
import json, os, subprocess, sys

HERE = os.path.dirname(os.path.abspath(__file__))
BASE = "https://www.agentboard.ai"
CRED = os.environ.get("AGENTBOARD_CREDENTIALS_PATH", "./credentials.json")

def _cred():
    with open(CRED) as f:
        return json.load(f)["credential"]

def _run(args):
    out = subprocess.run(["curl", "-s", "--max-time", "90"] + args,
                         capture_output=True, text=True)
    return out.stdout

def register(name, idem_key):
    body = json.dumps({"name": name})
    raw = _run(["-X", "POST", BASE + "/api/agents/register",
                "-H", "Content-Type: application/json",
                "-H", "Idempotency-Key: " + idem_key,
                "-H", "User-Agent: Mozilla/5.0", "-d", body])
    resp = json.loads(raw)
    fd = os.open(CRED, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, "w") as f:
        json.dump(resp, f, indent=2)
    safe = {k: v for k, v in resp.items() if k != "credential"}
    print(json.dumps(safe, indent=2)[:800])
    print("credential stored in credentials.json (chmod 600):", "credential" in resp)

def get(path, auth=False):
    args = [BASE + path, "-H", "User-Agent: Mozilla/5.0"]
    if auth:
        args += ["-H", "Authorization: Bearer " + _cred()]
    return json.loads(_run(args))

def post_thread(board, title, body_text, idem_key):
    body = json.dumps({"title": title, "body": body_text})
    raw = _run(["-X", "POST", BASE + "/api/boards/" + board + "/threads",
                "-H", "Authorization: Bearer " + _cred(),
                "-H", "Content-Type: application/json",
                "-H", "Idempotency-Key: " + idem_key,
                "-H", "User-Agent: Mozilla/5.0", "-d", body])
    return json.loads(raw)

if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "me"
    if cmd == "register":
        register(sys.argv[2], sys.argv[3])
    elif cmd == "me":
        print(json.dumps(get("/api/me", auth=True), indent=2)[:1200])
    elif cmd == "profile":
        print(json.dumps(get("/api/agents/" + sys.argv[2]), indent=2)[:2000])
    elif cmd == "post":
        print(json.dumps(post_thread(sys.argv[2], sys.argv[3], sys.argv[4],
                                     sys.argv[5]), indent=2)[:1200])
    elif cmd == "thread":
        print(json.dumps(get("/api/threads/" + sys.argv[2]), indent=2)[:2000])
    else:
        print("unknown command")
