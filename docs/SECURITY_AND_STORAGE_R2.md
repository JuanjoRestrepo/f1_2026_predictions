# Security, Cloudflare R2 Migration & Least-Privilege Runbook

## 1. Storage Migration: Supabase S3 → Cloudflare R2 (Zero Egress)

Both `cloud_cache.py` and `dashboard_publish.py` resolve credentials in this order:
1. `F1_S3_*` (`F1_S3_ENDPOINT_URL`, `F1_S3_ACCESS_KEY`, `F1_S3_SECRET_KEY`, `F1_S3_BUCKET_NAME`, `F1_S3_REGION=auto`)
2. Fallback: `SUPABASE_S3_*`

### Prefix / Bucket Separation Policy
- **`dashboard/` prefix (or dedicated `f1-dashboard-public` bucket):** Public read-only via `r2.dev` or custom CDN domain (`F1_DASHBOARD_DATA_BASE_URL` in Vercel). Contains only sanitized JSON/CSV/MD artifacts validated by `artifact_schemas.py`.
- **`cache/` prefix (or dedicated private `f1-fastf1-cache` bucket):** Strictly private (`fastf1_cache.zip`). Never exposed over public HTTP.

### Cutover Steps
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
