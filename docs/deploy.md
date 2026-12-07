# Deploy to Railway

The project's infrastructure is described in `.railway/railway.ts` (Railway's
infrastructure-as-code format). Nothing is created until you apply it.

| Service | What it runs | Reachable from |
| --- | --- | --- |
| db | `pgvector/pgvector:pg16` with a volume | private network only |
| api | `Dockerfile`, FastAPI on port 8000 | public (generate a domain) |
| seller | `Dockerfile`, seller agent (A2A) on port 9001 | private network only |
| dashboard | `dashboard/Dockerfile`, Next.js on port 3000 | public (generate a domain) |

Before each API deploy Railway runs `data_room.migrate`, `workflow.migrate` and
`data_room.seed`. All three are safe to run again.

## Steps

1. Install the Railway CLI (5.42.1 or newer) and log in: `railway login`.
2. In the repo: `railway init` (new project) or `railway link` (existing one).
3. Preview: `railway config plan`. This only reads; it changes nothing.
4. Apply: `railway config apply`. This creates the services and the volume, which
   is when Railway starts charging.
5. In the Railway dashboard, set the secrets on the services:
   - api: `API_SECRET` and `WEBHOOK_SECRET` (long random strings)
   - seller: `GROQ_API_KEY`
6. Generate a public domain for `api` (port 8000) and `dashboard` (port 3000) in each
   service's Settings, Networking.
7. Create a sign-in token: `railway ssh --service api` then
   `python -m api.auth anna seller_cfo`.

## Asking a question in the deployed system

The seller agent has no public address, on purpose: only services inside the project
can reach it. To send a question through the buyer agent, run it inside the API
container, which is on the same private network:

```bash
railway ssh --service api
BUYER_MODEL=groq/openai/gpt-oss-120b GROQ_API_KEY=... \
  python -m buyer_agent.agent "What was revenue in FY2025?"
```

`SELLER_URL` is already set on the api service to the seller's private address.

## Not verified

The config type-checks against the `railway` SDK, and both images were built and
started locally (health check, agent card, dashboard login page). `railway config
plan` needs a logged-in CLI, so the plan itself has not been run yet.
