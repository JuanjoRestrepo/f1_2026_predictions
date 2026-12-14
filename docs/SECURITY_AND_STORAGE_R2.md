# Security, Storage Isolation & Least-Privilege Runbook

**Production Dashboard URL:** [https://f1-2026-predictions-beta.vercel.app/](https://f1-2026-predictions-beta.vercel.app/)

## 1. Storage Architecture: Supabase S3 Bucket Isolation (or Cloudflare R2)

Both `cloud_cache.py` and `dashboard_publish.py` resolve credentials in this order:
1. `F1_S3_*` (`F1_S3_ENDPOINT_URL`, `F1_S3_ACCESS_KEY`, `F1_S3_SECRET_KEY`, `F1_S3_BUCKET_NAME`, `F1_S3_REGION=auto`)
2. Fallback: `SUPABASE_S3_*`

### Active Production Bucket Separation (Supabase Storage)
- **`f1-dashboard` (Public read-only bucket):** Configured via `F1_S3_BUCKET_NAME=f1-dashboard` and served to Vercel `prebuild` via `F1_DASHBOARD_DATA_BASE_URL` (`https://<project>.supabase.co/storage/v1/object/public/f1-dashboard/dashboard/2026`). Contains only sanitized JSON/CSV/MD artifacts validated by `artifact_schemas.py`.
- **`f1-cache` (Strictly private bucket):** Configured via `SUPABASE_S3_BUCKET_NAME=f1-cache`. Holds `fastf1_cache.zip` and is never exposed over public HTTP.

### Optional Future Cutover to Cloudflare R2 (Zero Egress)
1. In Cloudflare Dashboard → **R2 Object Storage**, create bucket `f1-2026-prod` (enable public access only via a Worker/Bucket policy restricted to `GET /dashboard/*`, or use two separate buckets).
2. Create an R2 API Token with **Object Read & Write** scoped strictly to that bucket.
3. Update secrets in Databricks (`f1_secrets`), GitHub Secrets, and Vercel (`F1_DASHBOARD_DATA_BASE_URL`):
   ```bash
   databricks secrets put-secret f1_secrets F1_S3_ENDPOINT_URL
   databricks secrets put-secret f1_secrets F1_S3_ACCESS_KEY
   databricks secrets put-secret f1_secrets F1_S3_SECRET_KEY
   databricks secrets put-secret f1_secrets F1_S3_BUCKET_NAME
   databricks secrets put-secret f1_secrets F1_S3_REGION # "auto"
   ```

---

## 2. Databricks Least-Privilege Service Principal (CI/CD)

Instead of using a personal admin account for GitHub Actions (`validate-bundle` / deploys):
1. In Databricks Account Console → **User management → Service principals**, create `sp-f1-2026-cicd`.
2. Grant `sp-f1-2026-cicd`:
   - `USE CATALOG` and `USE SCHEMA` on `main.f1_2026_prod` / `main.f1_2026_staging` (not workspace admin).
   - `CAN MANAGE` on the 4 project jobs and the Medallion pipeline.
3. Generate an OAuth M2M secret for `sp-f1-2026-cicd` and set `DATABRICKS_CLIENT_ID` + `DATABRICKS_CLIENT_SECRET` in GitHub Repository Secrets.

---

## 3. 90-Day Secret Rotation Checklist

| Secret | Scope | Rotation Interval |
|---|---|---|
| `F1_S3_ACCESS_KEY` / `F1_S3_SECRET_KEY` (or `SUPABASE_S3_*`) | Databricks `f1_secrets`, `.env` | Every 90 days (run `scripts/rotate_supabase_s3_keys.py` or R2 token rotation) |
| `DATABRICKS_CLIENT_SECRET` | GitHub Secrets | Every 90 days |
| `F1_GEMINI_API_KEY` | Databricks `f1_secrets` | Every 90 days |
| `F1_GMAIL_APP_PASSWORD` | Databricks `f1_secrets` | Every 180 days |
| `NEXT_PUBLIC_SENTRY_DSN` | Vercel Env Vars | Public DSN (non-secret), rotate only if abused |

---

## 4. GitHub Repository Security Posture

The repository is public, so GitHub-provided security features are free. Keep this
table in sync with **Settings → Code security** after any change.

| Control | State | Where it runs |
|---|---|---|
| Secret scanning (alerts) | Enabled | Repository settings |
| Secret scanning push protection | Enabled | Blocks a push that contains a detected secret |
| Secret scanning non-provider patterns | Unavailable (needs GitHub Secret Protection) | Not a blocker: provider patterns cover cloud keys and tokens |
| Secret scanning validity checks | Unavailable (needs GitHub Secret Protection) | Verified manually during rotation |
| Dependabot alerts | Enabled | Repository settings |
| Dependabot security updates | Enabled | Opens fix PRs for vulnerable dependencies |
| CodeQL (`security-extended`, `security-and-quality`) | Enabled for Python | `.github/workflows/codeql.yml` |
| Bandit (`src/ scripts/ -ll`) + Gitleaks | Blocking CI checks | `.github/workflows/ci.yml` → `Security` |
| `pip-audit --skip-editable` | Advisory (`continue-on-error` for unfixed upstream `orjson`) | `.github/workflows/ci.yml` → `Security` |
| `pnpm audit --audit-level=high` + `--frozen-lockfile` | Blocking CI checks | `.github/workflows/ci.yml` → `Dashboard E2E` |
| Trivy container scan (`CRITICAL,HIGH`, `@v0.36.0`) | Blocking on release tags (`linux/amd64`) | `.github/workflows/docker.yml` |
| `NEXT_PUBLIC_F1_*` secret guard | Fails the job | `.github/workflows/ci.yml` → `Security` |
| Private vulnerability reporting | Enabled | [`SECURITY.md`](../SECURITY.md) |
| Branch protection | PR + linear history required | `Master Protection & CI Gates` ruleset |

Manual checks that a human must do (they need the GitHub UI or admin token):

1. **Secret Scanning alerts** — <https://github.com/JuanjoRestrepo/f1_2026_predictions/security/secret-scanning>
   must be empty. Any hit is a rotation, not a dismissal.
2. **Dependabot alerts** — triage to zero. A `semver-major` npm bump is deliberately
   ignored by `dependabot.yml`; open a migration PR instead of forcing it.
3. **Code scanning** — <https://github.com/JuanjoRestrepo/f1_2026_predictions/security/code-scanning>
   should have no open high/critical result.
4. **Actions supply chain** — `databricks/setup-cli` is pinned to a release tag
   (never `@main`); the rest are maintained by Dependabot.
5. **Databricks `prod` bundle sync** — CI (`ci.yml`) only runs `databricks bundle validate`
   (never auto-deploys). After any release touching `src/`, `pyproject.toml`, or
   `resources/*.yml` — and before switching `schedule_pause_status` to `UNPAUSED`
   for 2027 — run `.github/workflows/deploy_databricks_bundle.yml` (`workflow_dispatch`,
   OAuth M2M Service Principal `sp-f1-2026-cicd`) or `databricks bundle deploy -t prod`
   per [`docs/RUNBOOK_RACE_WEEKEND.md §1.1`](RUNBOOK_RACE_WEEKEND.md#11-mandatory-bundle-deploy-gate-post-release--pre-2027).

### Dependency Risk & MLflow 3.18 Migration Status (updated 2026-12-13)

Both Dependabot alerts previously deferred for the MLflow 3.18 migration are now **resolved**:
- **`mlflow` (`3.15.1 → 3.18.1`)**: Resolved in `v7.2.0` (`mlflow>=3.18.0` across `pyproject.toml`, `resources/jobs.yml`, and `resources/manual_jobs.yml`). `mlflow_utils.py` migrated `mlflow.sklearn.log_model` to the canonical MLflow 3 `name="model"` LoggedModel parameter.
- **`cryptography` (`49.0.0 → 50.0.2`)**: Unlocked by MLflow 3.18.1 and upgraded, closing the remaining high advisory (**0 open Dependabot alerts** across Python and Node).
- **`pip-audit` status (`orjson 3.13.0`)**: Upgraded `orjson` to `3.13.0`. `mlflow` and `cryptography` report **0 CVEs** in `pip-audit`; `pip-audit --skip-editable` remains advisory (`continue-on-error: true`) only while transitive `orjson 3.13.0` awaits upstream fixes for `PYSEC-2026-4403..4406` (no Fix Versions published yet).

Test the secret-scanning path once a quarter with a throwaway repository, not with a
real key in this repo.
