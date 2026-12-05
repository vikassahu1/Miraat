# Deployment Plan

> Goal: a reliable public demo at ≤ ~$15/month that one developer can operate. Exact env var names are in `CONVENTIONS.md` §10. Prices are from 2026 sources accessed 2026-12-04. **Re-check each provider's pricing page before committing.** Several providers changed pricing in 2026.

## 1. Recommended architecture

```mermaid
flowchart LR
  U[Browser] -->|HTTPS miraat.<domain>| V[Vercel: Next.js frontend]
  V -->|rewrite /api/* same-origin| F[Fly.io: FastAPI container]
  F --> N[(Neon Postgres)]
  F --> G[Gemini API]
  F --> L[Langfuse Cloud]
  F --> S[Sentry]
  GH[GitHub Actions] -->|deploy on main| V
  GH -->|deploy on main| F
```

- **Frontend:** Vercel Hobby (free). Next rewrites `/api/:path*` to the backend URL, so the browser sees one origin: no CORS, and first-party cookies.
  - **Note:** Vercel Hobby is for non-commercial use, which fits a portfolio demo.
- **Backend:** one container. No torch if D4 drops BART. If BART is retained, use an ONNX-quantised model and ≥ 2 GB RAM.
- **Database:** Neon (serverless Postgres, free tier, branching for previews, point-in-time restore window on free tier, confirm limits).
- **No Redis, queues or K8s.** The purge job runs as a scheduled task (a scheduled Fly Machine) calling `python -m app.jobs.purge`.

## 2. Hosting comparison (backend)

| Provider | Price model (2026, secondary sources) | Pros | Cons |
|---|---|---|---|
| **Fly.io** | Pay-as-you-go; shared-cpu 1 GB ≈ $5.70/mo continuous | Docker-native, regions near India (bom), scale-to-zero option, health checks | Slightly more ops (flyctl, fly.toml) |
| **Railway** | Hobby $5/mo minimum incl. usage; card required since Mar 2026 | Easiest DX, built-in cron and Postgres | Usage-based surprises; fewer regions |
| Render | Free web tier has ~30 s cold starts; free DB expires after 90 days; pricing restructured Aug 2026 | Simple | Free tier unsuitable for a demo; paid tiers cost more for always-on |
| Google Cloud Run | Per-request; generous free tier | Scale to zero; matches existing GCP experience | Cold starts with heavy images; Cloud SQL costs ≥ ~$9/mo, so pair it with Neon |

**Recommendation:** Fly.io (Mumbai region `bom` if available, else Singapore) with one always-on shared-cpu-1x 512 MB–1 GB machine. This is decided (DECISIONS D7). Railway is the fallback only if Fly.io blocks deployment.

Sources:
- https://dev.to/devtoolpicks/railway-vs-render-vs-flyio-for-solo-developers-in-2026-5ddf
- https://findstack.com/resources/railway-vs-render-vs-fly-io
- https://fly.io/learn/paas-pricing-compared/
- https://render.com/articles/railway-vs-fly-io

## 3. Database hosting

| Option | Cost | Notes |
|---|---|---|
| **Neon free** | $0 | Enough for a demo; branching for PR previews; autosuspend adds ~sub-second cold start |
| Railway Postgres | usage | Co-located if Railway is chosen |
| Supabase free | $0 | Pauses after inactivity |

Migrations run with **Alembic**, as a release step (`alembic upgrade head`) before the new version takes traffic. Migrations must be backward compatible for one release (expand → migrate → contract).

## 4. Environment configuration

`pydantic-settings` `Settings` class; app fails to start on missing or invalid values.

| Variable | dev | prod | Secret? |
|---|---|---|---|
| `DATABASE_URL` | compose Postgres | Neon pooled URL | yes |
| `GEMINI_API_KEY` | `.env` | Fly secrets | yes |
| `ENCRYPTION_KEYS` | generated | comma-separated MultiFernet keys, newest first | yes |
| `SESSION_SECRET` | generated | Fly secrets | yes |
| `LANGFUSE_PUBLIC_KEY` / `LANGFUSE_SECRET_KEY` / `LANGFUSE_HOST` | optional | yes | yes |
| `SENTRY_DSN` | empty | set | no (low risk) |
| `DEMO_MODE` | true | true (public demo) | no |
| `DAILY_SPEND_CAP_USD` | 1 | 2 | no |
| `ALLOWED_HOSTS`, `APP_ENV`, `LOG_LEVEL` | | | no |
| `NEXT_PUBLIC_*` (frontend) | | | no secrets ever |

## 5. Production Docker

- Multi-stage build with `uv`: a builder stage resolves the lockfile, the runtime stage is `python:3.12-slim` with only the venv. spaCy model installed at build time.
- Non-root user, `HEALTHCHECK`, `uvicorn --proxy-headers --forwarded-allow-ips="*"`.
- Two workers via `--workers 2`, or gunicorn + uvicorn workers if RAM allows.
- Target image < 400 MB without torch; measure and record.
- Endpoints:
  - `/healthz`: liveness, process up.
  - `/readyz`: DB reachable, migrations at head, redaction model loaded, encryption keys valid. The LLM provider is **not** required, because the app degrades gracefully.

## 6. CI/CD (GitHub Actions)

```
on: pull_request
  backend:  uv sync → ruff → mypy (domain/llm) → pytest (unit, property, api with Postgres service) → eval replay → pip-audit
  frontend: pnpm i → lint → typecheck → vitest → build → Playwright (against docker-compose stack) → axe → Lighthouse CI
on: push main
  all of the above → build & push image (GHCR) → fly deploy (release_command: alembic upgrade head) → smoke test /readyz + one synthetic session → Vercel deploys automatically (git integration)
on: schedule / workflow_dispatch
  live eval (cost-capped) → artifact + Langfuse dataset run
```

Preview environments: Vercel preview per PR pointing at a staging backend. Neon branch per PR is optional (P2).

## 7. Monitoring

- **Errors:** Sentry (free developer tier) for backend + frontend, with PII scrubbing on and the request body not sent.
- **AI traces:** Langfuse (see `EVALUATION_AND_OBSERVABILITY.md`).
- **Logs:** structured JSON to stdout, viewed with `fly logs`. (Grafana Loki is possible, but you already show this at work, so skip it.)
- **Uptime:** UptimeRobot free plan on `/readyz` every 5 min, with email alert.
- **Business/AI metrics:** SQL views over `decisions` (`v_session_stats`), surfaced on the About page as "last 7 days: sessions, median turns, p95 latency, $/session". Only show it once the numbers exist.

## 8. Backup and recovery

- Neon point-in-time restore (free-tier window; confirm).
- A weekly `pg_dump` via a GitHub Action to an encrypted artifact (retention 4 weeks). Since only synthetic and demo data exist, this is mainly to demonstrate the practice.
- Restore drill once in Phase 5 (documented in `docs/runbooks/restore.md`).
- **Encryption key loss = data loss.** Keys are stored in the host secret store **and** an offline password manager entry.

## 9. Domain and HTTPS

- A custom domain (~$10–15/yr), or the free `*.vercel.app` / `*.fly.dev` subdomains initially.
- TLS is automatic on Vercel and Fly.
- HSTS once the custom domain is stable.

## 10. Public demo strategy

- `DEMO_MODE=true`:
  - A banner: "Demo — don't enter real personal information".
  - All data purged after 24 h.
  - Rate limits.
  - Daily spend cap, falling back to template-only questions.
- **"Try a sample persona"** buttons that prefill synthetic openings (e.g. "work stress and poor sleep", "drinking more than I'd like"), so reviewers can see the full flow quickly.
- The `?debug=1` developer panel shows belief bars, model and prompt version, latency and cost per turn. Real-user mode never shows it.
- A link from the About page to the latest eval report and the GitHub repo.
- **No real conversations are ever exported, displayed or used for evals.**

## 11. Expected monthly cost

| Item | Estimate |
|---|---|
| Vercel Hobby | $0 |
| Fly.io 1× shared-cpu 1 GB | ~$5–7 |
| Neon free | $0 |
| Gemini API (demo traffic, cheap tier; ~2 calls/turn, ~6 turns) | ~$1–3 (capped) |
| Langfuse Hobby, Sentry free, uptime free | $0 |
| Domain | ~$1 (amortised) |
| **Total** | **≈ $7–11/month** |

Measure $/session in Phase 3 and replace the Gemini line with the measured value.

## 12. Deployment sequence (Phase 5)

1. Create the Neon project and run `alembic upgrade head` against it from local.
2. `fly launch` (no deploy), set secrets, configure `fly.toml` (health checks, release command, region, auto-stop off).
3. First deploy; check `/readyz`; run the synthetic smoke session script.
4. Create the Vercel project and set `BACKEND_URL` for rewrites. Deploy; E2E against production with a read-only test persona.
5. Configure Sentry, Langfuse and the uptime monitor; verify one trace end-to-end.
6. Enable the GitHub Actions deploy on `main`; protect `main` (required checks).
7. Restore drill; record RTO/RPO achieved.
8. Custom domain + HSTS.

**Rollback:** `fly releases` → `fly deploy --image <previous>`. Migrations are expand-only within a release, so rollback is safe. On Vercel, use instant rollback in the dashboard.
