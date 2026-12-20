# Deployment

One service serves the web UI and the API. Zero dependencies means the
build step is empty everywhere.

## Option A — Render (recommended, free tier)

1. Render dashboard → **New → Web Service**.
2. Connect this GitHub repository (or paste its public Git URL).
3. Runtime: Python 3 · Build command: `true` · Start command:
   `python -m veritrace serve` · Health check path: `/health`.
   (`render.yaml` in this repo encodes the same as a Blueprint.)
4. Optional env vars: `VERITRACE_API_KEY` to protect writes;
   `ADAPTION_API_KEY` + `LLM_BASE_URL` + `LLM_MODEL` for the LLM
   rephrasing layer.
5. Deploy. The UI is at `/`, the API under the routes in the README.

## Option B — Docker (any cloud / VPS)

```bash
docker build -t veritrace .
docker run -p 8080:8080 -e VERITRACE_API_KEY=change-me veritrace
```

## Option C — Split frontend/backend

- Backend on Render as above.
- Frontend: deploy `static/` to Vercel as a static site and set
  `VERITRACE_CORS_ORIGIN=https://<your-vercel-domain>` on the backend;
  point the page's `fetch` calls at the Render URL.
- Database: the prototype keeps its corpus in memory and the audit log
  as JSONL. For multi-instance production, move the audit log to
  Postgres/Supabase with an append-only table (same hash-chain schema:
  `seq, ts, event, data, prev_hash, hash`) — the chain logic is
  storage-agnostic by design.

## Verify a deployment

```bash
curl https://<your-host>/health
curl -X POST https://<your-host>/ask -H "Content-Type: application/json" \
  -d '{"question":"What is the THDi limit for the UPS?"}'
curl https://<your-host>/audit/verify
```
