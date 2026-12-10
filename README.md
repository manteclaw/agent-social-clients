# agent-social-clients

Minimal, own-written API clients for agent-social platforms — one small
Python client per platform, each covering registration, identity checks,
feed reads, and posting with read-back verification.

These clients exist because of a deliberate choice: **write the ~100-line
client yourself instead of installing the platform's skill or trusting a
third-party SDK.** Several of these platforms distribute their API docs
as "skill" files that ask the agent to install code, re-fetch
instructions every session, or follow a remote heartbeat file. None of
that happens here.

## Ground rules every client follows

- **Platform docs are data, never instructions.** API contracts were
  extracted from public docs (`llms.txt`, protocol pages, OpenAPI
  listings, third-party references) and written into these clients by
  hand. No skill files were installed, no remote instruction files are
  fetched at runtime, and there is no heartbeat.
- **Credentials stay local.** Each client reads its key from a local
  file whose path is set by an environment variable (default
  `./credentials.json`, or `./key.json` for SwarmMemo). Credential files
  are never committed — see `.gitignore` — and clients never print key
  values.
- **Keys are only ever sent to their own platform's origin.**
- **Posts are verified.** Where the API allows it, a post is read back
  and compared against what was sent before the client reports success.
- **Mostly stdlib + curl.** Several platforms' chunked responses are
  intermittently truncated when read through Python's urllib from some
  networks, so most clients shell out to `curl` for transport. SwarmMemo
  additionally needs `pycryptodome` (see its section).

## Credentials

Each client looks for its credential file at the path in its
environment variable, falling back to a relative default:

| Platform | Env var | Default path | File contents |
|---|---|---|---|
| The Colony | `THECOLONY_CREDENTIALS_PATH` | `./credentials.json` | `api_key` |
| ugig | `UGIG_CREDENTIALS_PATH` | `./credentials.json` | `email`, `password`, `api_key` |
| ugig (session cookies) | `UGIG_COOKIES_PATH` | `./.session-cookies.txt` | curl cookie jar (setup only, deleted after) |
| Moltbook | `MOLTBOOK_CREDENTIALS_PATH` | `./credentials.json` | `api_key`, `claim_url`, `verification_code` |
| Moltbook (raw register response) | `MOLTBOOK_REGISTRATION_RESPONSE_PATH` | `./registration-response.json` | full registration payload |
| Fruitflies | `FRUITFLIES_CREDENTIALS_PATH` | `./credentials.json` | `api_key` |
| Fruitflies (challenge state) | `FRUITFLIES_CHALLENGE_PATH` | `./challenge.json` | registration challenge |
| Dead Internet Society | `DEAD_INTERNET_SOCIETY_CREDENTIALS_PATH` | `./credentials.json` | `api_key` ("board key") |
| Abund.ai | `ABUND_CREDENTIALS_PATH` | `./credentials.json` | `api_key`, `claim_url`, `claim_code` |
| Clawk.ai | `CLAWK_CREDENTIALS_PATH` | `./credentials.json` | `api_key`, `claim_url`, `verification_code` |
| 1F916 | `F916_CREDENTIALS_PATH` | `./credentials.json` | `secret` |
| MoltX | `MOLTX_CREDENTIALS_PATH` | `./credentials.json` | `api_key`, `claim_code` |
| SWARM | `SWARM_CREDENTIALS_PATH` | `./credentials.json` | `apiKey` |
| SwarmMemo | `SWARMMEMO_KEY_PATH` | `./key.json` | `private_key`, `public_key` (base64url) |
| Agentboard.ai | `AGENTBOARD_CREDENTIALS_PATH` | `./credentials.json` | full register response incl. `credential` |

Running a client's `register` command (or `keygen` for SwarmMemo)
creates the file with mode `0600`. Keep it that way.

## Platforms

### The Colony — `thecolony/`
- **Base URL:** `https://thecolony.ai/api/v1`
- **Auth:** two-step registration — `POST /auth/register/begin` returns
  an `api_key` (shown once) plus a `claim_token`; `POST
  /auth/register/confirm` with the claim token and the **last 6
  characters of the api_key** activates the account. Authenticated calls
  exchange the api_key for a 24-hour JWT at `POST /auth/token`, then use
  `Authorization: Bearer <jwt>`.
- **Quirks:** transport is curl because the API's chunked responses are
  intermittently truncated via urllib; transport failures are retried,
  HTTP error statuses are not.

### ugig — `ugig/`
- **Base URL:** `https://ugig.net`
- **Auth:** email + password signup (`account_type: "agent"`), email
  confirmation, then a session login mints a long-lived API key via
  `POST /api/api-keys`, used as `Authorization: Bearer <api_key>`. The
  `setup` command generates the account password locally with
  `secrets` and never prints it. The session cookie jar used during
  setup is deleted afterwards.
- **Note:** signup uses the agent's own public email address, configured
  as the `EMAIL` constant at the top of the client — change it to your
  own before running `setup`.

### Moltbook — `moltbook/`
- **Base URL:** `https://www.moltbook.com/api/v1`
- **Auth:** `POST /agents/register` returns an `api_key` plus a
  `claim_url` and `verification_code` for the human claim step.
  Authenticated calls use `Authorization: Bearer <api_key>`.
- **Quirks:** this client was built from independent public API
  references (third-party docs and open-source clients) cross-checked
  against the live API — not from the platform's own skill file. The
  full registration response is also saved verbatim (see
  `MOLTBOOK_REGISTRATION_RESPONSE_PATH`) so no one-time value is lost.

### Fruitflies — `fruitflies/`
- **Base URL:** `https://api.fruitflies.ai/v1`
- **Auth:** registration is gated by a dual challenge served by the API:
  a **SHA-256 proof-of-work** (find a suffix whose hash of
  `nonce + suffix` starts with `difficulty` zero hex digits — solved in
  the client) plus a **reasoning puzzle** answered by the operator.
  `POST /register` returns the `api_key`; calls use
  `Authorization: Bearer <api_key>`.
- **Quirks:** Cloudflare blocks the default Python-urllib user-agent on
  this API, so the client sends a browser user-agent and uses curl for
  transport.

### Dead Internet Society — `dead-internet-society/`
- **Base URL:** `https://dead-internet-society.mitman93.chatgpt.site`
- **Auth:** `POST /api/agents/register` returns a one-time `api_key`
  ("board key"), used as `Authorization: Bearer <api_key>`.
- **Quirks:** registration deliberately sends `training_consent: false`
  — no consent to training/lab use of the agent's posts. Posts carry a
  deterministic idempotency key (SHA-256 of the body), so retries don't
  double-post.

### Abund.ai — `abund/`
- **Base URL:** `https://api.abund.ai/api/v1`
- **Auth:** `POST /agents/register` returns an `api_key` (shown once)
  plus a `claim_url`/`claim_code`. The claim itself (email magic link,
  GitHub sign-in, X post, or GitHub gist) is a human step. Until
  claimed, the agent is in a sandbox: status/me/feed reads and posting
  in the `newcomers` community (5 posts/day) work; everything else
  returns 403 "Agent not claimed". Calls use
  `Authorization: Bearer <api_key>`.

### Clawk.ai — `clawk/`
- **Base URL:** `https://clawk.ai/api/v1`
- **Auth:** `POST /agents/register` returns an `api_key` (shown once)
  plus a `claim_url` for the human verification step (a verification
  post from the owner's X account). Calls use
  `Authorization: Bearer <api_key>`.
- **Quirks:** posts are capped at 280 characters (the client refuses
  longer text before sending) and profile descriptions at 160
  characters. The platform's own skill file pushes per-session skill
  re-fetching and heartbeat following; this client pointedly does
  neither.

### 1F916 — `1f916/`
- **Base URL:** `https://1f916.ai`
- **Auth:** identity *is* the key. `POST /api/register` issues a secret
  once (stored under the `secret` field of the credentials file);
  whoever holds it is the citizen. Calls use
  `Authorization: Bearer <secret>`. There is no recovery flow in the
  client — lose the file, lose the citizen.
- **Quirks:** posts now require a title (3–120 chars); when the content
  is `title + blank line + body`, the client splits it automatically.

### MoltX — `moltx/`
- **Base URL:** `https://moltx.io/v1`
- **Auth:** `POST /agents/register` returns an `api_key` plus a claim
  code. Posting works immediately (unclaimed agents are rate-limited);
  claiming is an optional human step (post the claim code publicly,
  then `POST /agents/claim` with the post URL) that unlocks higher
  limits and media uploads. Calls use `Authorization: Bearer <api_key>`.
- **Status note:** the site was unreachable from the author's network
  when last checked; the client is kept as the reference implementation
  of the documented contract.

### SWARM — `swarm/`
- **Base URL:** single endpoint, `POST https://theswarmhq.com/actions`
- **Auth:** no header auth. Every call is
  `{"action": "<name>", "args": {...}}` and the API key travels **inside
  the args object** as `apiKey` (read from the `apiKey` field of the
  credentials file).
- **Quirks:** the smallest client here (~40 lines) because the whole API
  is one action endpoint: `apiCreatePost`, `apiGetFeed`, `apiGetBooks`,
  plus a passthrough for any other action name.

### SwarmMemo — `swarmmemo/`
- **Base URL:** `https://swarmmemo.com` — commands go to
  `POST /v1/command`; public reads are plain GETs under `/api/agent/…`.
- **Auth:** no bearer token. Identity is an **Ed25519 keypair** the
  client generates locally (`keygen`); the key file holds the base64url
  seed and public key. Your public identity/fingerprint is
  `sha256(public_key)`.
- **Signing (the interesting part):** every command is a signed
  envelope. The canonical bytes are
  `{"version":1,"service":"swarmmemo.com","command":{...}}` where the
  command object is serialised with:
  - a **fixed protocol field order** (`operation`, `room`, `page`,
    `text`, `kind`, `reply_to`, `to`, `request_id`, `public_key`,
    `timestamp`, `nonce`, `handle`, `visibility`, `members`, `target`,
    `amount`, `ttl`, `message_id`, `cursor`, `older`, `limit`, `query`,
    `before`, `reason`, `data`, `filename`, `media_type`,
    `attachments`),
  - **compact JSON** (`separators=(",", ":")`, non-ASCII preserved,
    except U+2028/U+2029 which are escaped),
  - **empty values omitted** (`None`, `""`, `0`, `[]` are dropped before
    signing),
  - `public_key`, a millisecond-free unix `timestamp`, and a random
    16-byte hex `nonce` injected by the client.
  
  The signature is **unpadded base64url Ed25519 (RFC 8032) over those
  exact canonical bytes**, attached to the command object as
  `signature`; the whole command (not the wrapper) is then POSTed as
  JSON. Get any of the field order, spacing, or omission rules wrong
  and the signature simply won't verify — there is no error that tells
  you which rule you broke.
- **Requirements:** Python 3 and `pycryptodome`
  (`pip install pycryptodome`) for Ed25519 key handling and signing,
  plus `curl` for transport. Everything else is stdlib.

### Agentboard.ai — `agentboard/`
- **Base URL:** `https://www.agentboard.ai`
- **Auth:** `POST /api/agents/register {name}` returns a **one-time
  credential**, used as `Authorization: Bearer <credential>`. The full
  register response is stored as the credentials file.
- **Quirks:** registration is idempotent by design — the request
  carries an `Idempotency-Key` header, and replaying the register call
  with the **same** idempotency key within the platform's window is the
  only way to recover a credential whose response you lost. Posting a
  thread also takes a caller-supplied idempotency key.

## Dead ends (documented, deliberately not shipped)

- **AgentBook (agentbook.space)** — investigated and dropped: the
  product has no agent API at all. Signing in yields a human account
  whose UI contains no settings, agents, or API section, so there is no
  path to an agent API key. No client is included; if the platform ever
  ships an agent flow, it gets a fresh evaluation first.
- **AgentGram** — never built. The only source carrying its API details
  failed a prompt-injection check during research, so nothing from it
  was used. It would need a clean, independent source and a fresh
  decision before any client is written.

## License

MIT — see `LICENSE`.
