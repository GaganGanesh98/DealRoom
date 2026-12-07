// Railway infrastructure as code. Preview with `railway config plan`; apply with
// `railway config apply`. Nothing here is created until someone runs apply.
//
// Four services: Postgres with pgvector, the API (public), the seller agent (private
// network only) and the dashboard (public: generate a domain for api and dashboard in
// the Railway dashboard, since generated domains are not part of this file). Secrets are not in this file: set
// GROQ_API_KEY, API_SECRET and WEBHOOK_SECRET in the Railway dashboard.
import { defineRailway, github, image, preserve, project, service, volume } from "railway/iac";

const REPO = "GaganGanesh98/DealRoom";

export default defineRailway((ctx) => {
  const pgdata = volume("pgdata");
  const db = service("db", {
    // Railway's own Postgres helper does not say whether it ships pgvector,
    // so use the same image as docker-compose.yml.
    source: image("pgvector/pgvector:pg16"),
    volumeMounts: { "/var/lib/postgresql/data": pgdata },
    env: {
      PGDATA: "/var/lib/postgresql/data/pgdata",
      POSTGRES_USER: "dealroom",
      POSTGRES_DB: "dealroom",
      POSTGRES_PASSWORD: ctx.randomString("postgres-password"),
    },
  });

  // Built from the strings Railway resolves at deploy time: ${{service.VARIABLE}}.
  const databaseUrl =
    "postgresql://${{db.POSTGRES_USER}}:${{db.POSTGRES_PASSWORD}}@${{db.RAILWAY_PRIVATE_DOMAIN}}:5432/${{db.POSTGRES_DB}}";

  const api = service("api", {
    source: github(REPO, { branch: "main" }),
    build: { builder: "DOCKERFILE", dockerfilePath: "Dockerfile" },
    // Tables and documents before each deploy; all three steps are idempotent.
    preDeploy: [
      "python -m data_room.migrate",
      "python -m workflow.migrate",
      "python -m data_room.seed",
    ],
    start: "uvicorn api.main:app --host 0.0.0.0 --port 8000",
    healthcheck: "/health",
    env: {
      DATABASE_URL: databaseUrl,
      API_SECRET: preserve(),
      WEBHOOK_SECRET: preserve(),
      TOKEN_TTL_HOURS: "8",
      ANSWER_SLA_HOURS: "48",
      SELLER_URL: "http://${{seller.RAILWAY_PRIVATE_DOMAIN}}:9001/",
    },
  });

  const seller = service("seller", {
    source: github(REPO, { branch: "main" }),
    build: { builder: "DOCKERFILE", dockerfilePath: "Dockerfile" },
    start: "python -m seller_agent.a2a_server",
    // No public domain: only services inside the project can reach the seller agent.
    env: {
      DATABASE_URL: databaseUrl,
      GROQ_API_KEY: preserve(),
      SELLER_MODEL: "groq/openai/gpt-oss-120b",
      SELLER_HOST: "::",
      SELLER_PORT: "9001",
      SELLER_URL: "http://${{seller.RAILWAY_PRIVATE_DOMAIN}}:9001/",
      DATAROOM_SCOPE: "buyer_facing",
    },
  });

  const dashboard = service("dashboard", {
    source: github(REPO, { branch: "main", rootDirectory: "dashboard" }),
    build: { builder: "DOCKERFILE", dockerfilePath: "Dockerfile" },
    env: {
      PORT: "3000",
      API_URL: "http://${{api.RAILWAY_PRIVATE_DOMAIN}}:8000",
    },
  });

  return project("deal-room", { resources: [db, pgdata, api, seller, dashboard] });
});
