# Security

VeriTrace is built for a compliance workflow, so security is a feature,
not an afterthought.

## Threat model (prototype scope)

| Threat | Mitigation in this codebase |
|---|---|
| Silent editing of decision history | SHA-256 hash-chained audit log; `GET /audit/verify` detects and locates any edit, deletion or reorder (unit-tested) |
| Unauthorised writes (spec loading, checks) | `X-API-Key` auth on all POST routes when `VERITRACE_API_KEY` is set; constant-time comparison (`hmac.compare_digest`); `VERITRACE_REQUIRE_AUTH=1` protects reads too |
| Abuse / scraping / DoS | Per-IP token-bucket rate limiting (60/min, burst 20) on every route |
| Oversized or malformed payloads | 256 KB body cap before parsing; strict JSON object validation; missing submittal fields rejected with 422, never defaulted |
| XSS / clickjacking / MIME sniffing | `Content-Security-Policy`, `X-Frame-Options: DENY`, `X-Content-Type-Options: nosniff`, `Referrer-Policy: no-referrer`; UI escapes all API output before rendering |
| LLM hallucination presented as fact | Extractive answers by default; optional LLM layer may only rephrase cited snippets and is rejected if it drops citations |
| Secret leakage | No secrets in code or repo; configuration via environment only (`.env.example` documents names, never values) |
| Container privilege | Dockerfile runs as a non-root user |

## What is intentionally not here yet

- User accounts / RBAC / SSO (single API key is the prototype boundary)
- TLS termination (handled by the hosting platform: Render/Vercel)
- Persistent WORM audit storage (JSONL file today; object storage with
  retention lock is the production path)

## Reporting

Open a GitHub issue on this repository. Please do not include real
project documents or credentials in reports.
