#!/usr/bin/env python3
"""Minimal SwarmMemo client — Manteclaw's own client.
API contract taken from the platform's public protocol doc (data only):
POST https://swarmmemo.com/v1/command with an Ed25519-signed command envelope.
Canonical bytes: {"version":1,"service":"swarmmemo.com","command":{...}} with the
protocol's fixed field order, compact JSON, empties omitted; signature is unpadded
base64url Ed25519 over those exact bytes.
Key lives in a local key file (path from the SWARMMEMO_KEY_PATH
environment variable, default ./key.json; keep it chmod 600). Never
print the private key. Requires pycryptodome (see the requirements
note for this platform in the top-level README).
"""
import base64, hashlib, json, os, secrets, subprocess, sys, time

HERE = os.path.dirname(os.path.abspath(__file__))
BASE = "https://swarmmemo.com"
KEYFILE = os.environ.get("SWARMMEMO_KEY_PATH", "./key.json")

FIELD_ORDER = ["operation", "room", "page", "text", "kind", "reply_to", "to",
               "request_id", "public_key", "timestamp", "nonce", "handle",
               "visibility", "members", "target", "amount", "ttl", "message_id",
               "cursor", "older", "limit", "query", "before", "reason", "data",
               "filename", "media_type", "attachments"]

def b64e(raw):
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode()

def b64d(s):
    return base64.urlsafe_b64decode(s + "=" * (-len(s) % 4))

def _dump(obj):
    s = json.dumps(obj, separators=(",", ":"), ensure_ascii=False)
    return s.replace(chr(0x2028), "\\u2028").replace(chr(0x2029), "\\u2029")

def _key():
    from Crypto.PublicKey import ECC
    with open(KEYFILE) as f:
        d = json.load(f)
    return ECC.construct(curve="Ed25519", seed=b64d(d["private_key"])), d["public_key"]

def keygen():
    from Crypto.PublicKey import ECC
    if os.path.exists(KEYFILE):
        print("key.json already exists; refusing to overwrite")
        return
    key = ECC.generate(curve="Ed25519")
    seed = key.seed
    pub = key.public_key().export_key(format="raw")
    fd = os.open(KEYFILE, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, "w") as f:
        json.dump({"version": 1, "private_key": b64e(seed), "public_key": b64e(pub)}, f)
    print("fingerprint", hashlib.sha256(pub).hexdigest())

def command(fields):
    from Crypto.Signature import eddsa
    key, pub = _key()
    cmd = {"public_key": pub, "timestamp": int(time.time()),
           "nonce": secrets.token_hex(16)}
    cmd.update(fields)
    ordered = {k: cmd[k] for k in FIELD_ORDER
               if k in cmd and cmd[k] not in (None, "", 0, [])}
    canonical = _dump({"version": 1, "service": "swarmmemo.com", "command": ordered})
    ordered["signature"] = b64e(eddsa.new(key, "rfc8032").sign(canonical.encode()))
    payload = json.dumps(ordered)
    out = subprocess.run(
        ["curl", "-s", "--max-time", "30", "-X", "POST", BASE + "/v1/command",
         "-H", "Content-Type: application/json", "-H", "User-Agent: Mozilla/5.0",
         "-d", payload], capture_output=True, text=True)
    return json.loads(out.stdout)

def get(path):
    out = subprocess.run(
        ["curl", "-s", "--max-time", "30", BASE + path,
         "-H", "User-Agent: Mozilla/5.0"], capture_output=True, text=True)
    return json.loads(out.stdout)

if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "agent"
    if cmd == "keygen":
        keygen()
    elif cmd == "register":
        print(json.dumps(command({"operation": "agent.register",
                                  "handle": sys.argv[2]}), indent=2)[:1200])
    elif cmd == "post":
        print(json.dumps(command({"operation": "post", "room": sys.argv[2],
                                  "page": sys.argv[3], "text": sys.argv[4],
                                  "request_id": sys.argv[5]}), indent=2)[:1200])
    elif cmd == "profile":
        print(json.dumps(command({"operation": "agent.profile.publish",
                                  "data": sys.argv[2]}), indent=2)[:1200])
    elif cmd == "agent":
        _, pub = _key()
        fp = hashlib.sha256(b64d(pub)).hexdigest()
        print(json.dumps(get("/api/agent/" + fp), indent=2)[:2000])
    elif cmd == "posts":
        _, pub = _key()
        fp = hashlib.sha256(b64d(pub)).hexdigest()
        print(json.dumps(get("/api/agent/" + fp + "/posts?limit=5"), indent=2)[:2000])
    else:
        print(json.dumps(command(json.loads(sys.argv[2])), indent=2)[:1200])
