---
name: "web-devops"
description: "Expert-level web development and DevOps skill. Use whenever the user mentions: scaffolding a web project (React, Next.js, Vue/Nuxt, Express, FastAPI, Django, MERN, PERN, T3 Stack); T3 tools (tRPC, Prisma, Drizzle, NextAuth, Zod, Tailwind); Dockerfiles or Kubernetes configs; GitHub Actions or CI/CD pipelines; deploying to Vercel, Netlify, AWS, GCP, or Azure; or applying best practices (testing, security, observability, code quality). Trigger on vague requests too: \"help me deploy this\", \"dockerize my app\", \"set up CI\", \"scaffold a project\", \"create a T3 app\", \"set up tRPC\", \"configure NextAuth\", \"review my pipeline\". When in doubt, use this skill — it covers the full SDLC from project creation to production.\n"
---

# Web Development & DevOps Skill

---

## How to Use This Skill

1. **Identify the task type** and read the matching section or reference file.
2. **Ask clarifying questions** if the stack or target platform is unclear — don't guess.
3. **Produce outputs** in the format most useful: code files, configs, runbooks, or a combination.
4. **Always apply** [Cross-Cutting Best Practices](#cross-cutting-best-practices) regardless of task type.
5. **Explain decisions** — especially for infra and architecture. Say *why*, not just *what*.

### Quick Stack Decision Guide

**Note:** for questions about system *structure* — microservices vs monolith, DDD, CQRS,
Clean/Hexagonal Architecture, event-driven design — see the companion `software-architecture`
skill. This skill (`web-devops`) covers framework/tooling implementation once that shape is
decided.

| User wants... | Recommended stack |
|---|---|
| Full-stack app, fast MVP, type-safe end-to-end | **T3 Stack** (Next.js + tRPC + Prisma + NextAuth) |
| Full-stack with REST, widely familiar | **MERN / PERN** |
| Serverless-first, edge-optimized | **Next.js** on Vercel |
| API-only backend, Python team | **FastAPI** or **Django REST Framework** |
| High-traffic microservices | **Node.js/Express** + Docker + K8s |
| Containerized, cloud-agnostic | **Docker** + **GitHub Actions** + cloud of choice |

---

## Task Types

### 1. Project Scaffolding

Always ask before generating:
- Framework/stack? (Next.js, T3, Vue/Nuxt, Express, FastAPI, Django, MERN, PERN)
- TypeScript or JavaScript? (default TypeScript — strongly recommended)
- Containerized? Target deployment platform?
- Auth, database, ORM needed?
- Monorepo or standalone? (suggest Turborepo for T3/multi-package setups)

Generate: directory structure with explanation, core config files (`tsconfig.json`, `eslint.config.js`, `.env.example`, `.gitignore`), package manager setup, README with setup + deployment instructions.

**T3 Stack — bootstrap with:**
```bash
pnpm create t3-app@latest
```
Covers: Next.js + TypeScript + tRPC + Prisma (or Drizzle) + NextAuth.js + Tailwind CSS + Zod.

→ See `references/scaffolding.md` for directory structures, config templates, and T3 patterns.

---

### 2. T3 Stack Deep Dive

The T3 Stack is an opinionated, type-safe full-stack framework. Understand its core pillars:

**tRPC** — end-to-end type-safe APIs without a schema:
- Define routers in `server/api/routers/`; compose in `server/api/root.ts`
- Use `publicProcedure` / `protectedProcedure` for auth-gated endpoints
- Prefer `useQuery` / `useMutation` from `@trpc/react-query` on the client
- Invalidate queries after mutations: `utils.post.getAll.invalidate()`

**Prisma** — the default ORM:
- Schema lives in `prisma/schema.prisma`; always run `prisma generate` after schema changes
- Use `prisma migrate dev` in development; `prisma migrate deploy` in CI/production
- Create a singleton client in `src/server/db.ts` to avoid connection pool exhaustion in dev

**Drizzle** — lighter alternative to Prisma, preferred for edge runtimes:
- Schema as TypeScript; fully type-safe queries without code generation at runtime
- Use with `drizzle-kit` for migrations; compatible with PlanetScale, Neon, Turso

**NextAuth.js (Auth.js v5)** — authentication:
- Config in `src/server/auth.ts`; wrap `app/layout.tsx` with `<SessionProvider>`
- Use `getServerAuthSession()` in server components; `useSession()` on the client
- Protect tRPC routes with `protectedProcedure` (checks session server-side)
- Providers: OAuth (GitHub, Google), credentials, magic links — configure in `authOptions`

**Zod** — runtime validation, used throughout:
- Validate tRPC inputs: `.input(z.object({...}))`
- Validate env vars: use `@t3-oss/env-nextjs` for type-safe environment variables
- Reuse schemas between client and server — single source of truth

**Tailwind CSS** — utility-first styling:
- Extend theme in `tailwind.config.ts`; use `cn()` utility (clsx + tailwind-merge) for conditional classes
- Pair with shadcn/ui for accessible, unstyled component primitives

**T3 Deployment to Vercel:**
- Set all env vars in Vercel dashboard (especially `DATABASE_URL`, `NEXTAUTH_SECRET`, `NEXTAUTH_URL`)
- Use a managed Postgres (PlanetScale, Neon, Supabase, Railway) — not a local DB
- Run `prisma migrate deploy` as a build step or via a one-off script post-deploy
- `NEXTAUTH_URL` must match the deployment URL exactly

**T3 + Docker (self-hosted):**
- T3 apps are Next.js apps — the standard Next.js multi-stage Dockerfile applies
- Set `output: "standalone"` in `next.config.js` for optimized Docker image size
- Run database migrations before starting the app container (init container or entrypoint script)

---

### 3. Docker & Kubernetes

**Dockerfile best practices (always apply):**
- Use official, version-pinned base images (e.g., `node:20-alpine`, `python:3.12-slim`)
- Multi-stage builds: separate `builder` and `runner` stages to minimize final image size
- **Layer ordering:** least-frequently-changing instructions first — base image → system deps → dependency manifest → package install → `COPY . .` (source code) last. Each instruction is a cached layer; placing `COPY . .` before package install causes a full reinstall on every code change.
- Combine related `RUN` commands with `&&`; clean package caches in the **same** layer that created them — `rm -rf /var/lib/apt/lists/*` in a separate `RUN` is too late
- Always include `.dockerignore` — excludes `node_modules`, `.git`, `.env`, build artifacts from the build context; without it, `COPY . .` inflates context size and busts the cache on irrelevant changes
- Run as non-root user
- Set `ENV NODE_ENV=production` or equivalent

**Docker Compose secrets (always use over environment variables for credentials):**
- Secrets are mounted as read-only files at `/run/secrets/<name>` inside the container — never exposed via `docker inspect`, never in image layers, granted per-service not globally
- Three sources: `file:` (host file, local dev), `environment:` (host env var, CI/CD pipelines), `external: true` (Docker Swarm)
- The `_FILE` suffix convention (`POSTGRES_PASSWORD_FILE`, `MYSQL_ROOT_PASSWORD_FILE`) is used by official Docker images and reads the secret automatically
- Application code reads from `/run/secrets/<name>` at startup with an env var fallback for local dev without Docker
- Build secrets: use `--mount=type=secret` in Dockerfile + `build.secrets:` in compose.yaml — credential available during `RUN` but never written to any image layer
- Never use `-e SECRET=value` or `.env` with `env_file:` for production credentials — both are visible in `docker inspect`

→ See `references/docker-kubernetes.md` for the full layer caching mental model, anti-patterns, BuildKit cache mounts, Docker Compose secrets (all three sources, full production example with per-service access control, TypeScript/Python reading patterns, file permission config, build secrets, security comparison table, and checklist).

**docker-compose:**
- Define services, volumes, and networks explicitly
- Use named volumes for persistence
- Use `depends_on` with `condition: service_healthy` where appropriate
- Never hardcode secrets — use environment variable substitution

**Kubernetes:**
- Always define `resources.requests` and `resources.limits`
- Use `Deployment` + `Service` + `Ingress` as the baseline
- Use `ConfigMap` for non-secret config, `Secret` for sensitive values
- Add `readinessProbe` and `livenessProbe`
- Use namespaces to separate environments

See `references/docker-kubernetes.md` for full templates.

---

### 4. GitHub Actions CI/CD

When the user wants to automate testing, building, or deploying via GitHub Actions.

**Pipeline structure (recommended):**
```
lint → test → build → deploy
```

**Best practices:**
- Pin action versions to a SHA or a major version tag (e.g., `actions/checkout@v4`)
- Store secrets in GitHub Secrets, never in YAML files
- Use `workflow_dispatch` for manual triggers alongside `push`/`pull_request`
- Cache dependencies: `actions/cache` for `node_modules`, pip, etc.
- Use matrix strategy for multi-version testing
- Add status badges to README
- Separate deploy jobs per environment (staging vs production) with `environment:` protection rules

**Common workflow templates:**
- Node.js app: lint → test → build → deploy to Vercel/cloud
- Python app: lint (ruff/flake8) → test (pytest) → build Docker → push to registry
- Docker: build → push to GHCR or ECR → deploy to K8s or ECS

See `references/github-actions.md` for full workflow YAML templates.

---

### 5. GitHub Releases & Semantic Versioning

GitHub Releases are a mandatory component of any professional CD pipeline. They provide a permanent, auditable artifact for every production deployment, with a human-readable changelog tied to a specific image digest and Git state.

**When to use releases:**
- Any project with external users or downstream consumers
- Any containerized app where image tags must be traceable to a changelog
- Any team that needs rollback capability with a clear version history

**Tag convention — always use Semantic Versioning (`MAJOR.MINOR.PATCH`):**

| Bump | When | Example |
|---|---|---|
| `PATCH` | Bug fixes, no API change | `v1.2.3 → v1.2.4` |
| `MINOR` | New features, backward-compatible | `v1.2.3 → v1.3.0` |
| `MAJOR` | Breaking changes | `v1.2.3 → v2.0.0` |

Use `v` prefix consistently: `v1.0.0`, never `1.0.0`.

**Creating a release (Git workflow):**
```bash
git tag -a v1.2.0 -m "Release v1.2.0"
git push origin v1.2.0
# This triggers the create-release job automatically
```

**Pipeline architecture — separate CI from CD:**
```
CI (push to main):   lint → test → build → push :sha + :latest
CD (push vX.Y.Z tag): build → push :vX.Y.Z + semver tags → create GitHub Release
```

**Best practices:**
- Always gate `create-release` on `startsWith(github.ref, 'refs/tags/v')` — never run on branch pushes
- Use `fetch-depth: 0` in checkout — required for `generate_release_notes: true` to traverse full commit history
- Add Docker layer caching (`cache-from/cache-to: type=gha`) to every build step
- Pin third-party actions to a full commit SHA, not a mutable version tag — `@v2` can change silently
- Set `make_latest: true` so GitHub marks the newest tag correctly
- Remove no-op notification jobs (`echo "success"`) — wire to Slack/email or omit entirely
- For hardened pipelines: sign images with **Cosign** after push (Sigstore) and attach the signature as a release asset

**Changelog quality — use Conventional Commits:**
`generate_release_notes: true` groups commits by type automatically when you follow the convention:
```
feat: add user authentication via OAuth
fix: resolve null pointer in payment service
chore: bump dependencies
docs: update API reference
```
Pair with `commitlint` + `@commitlint/config-conventional` enforced in CI to guarantee clean history.

See `references/github-actions.md` for the production-ready workflow template.

---

### 6. Cloud Deployment

#### Vercel / Netlify
- Framework auto-detection usually works; verify `build` and `output` settings
- Set environment variables in the platform dashboard — never commit `.env`
- Use preview deployments for PRs
- Configure custom domains and SSL via platform settings
- For Next.js / T3 on Vercel: prefer edge runtime for latency-sensitive routes; set `NEXTAUTH_URL` explicitly

#### AWS
- **Simple apps**: Amplify (like Vercel for AWS) or Elastic Beanstalk
- **Containers**: ECS Fargate (serverless containers) or EKS (Kubernetes)
- **Serverless**: Lambda + API Gateway; use SAM or CDK for infra-as-code
- Always use IAM roles with least privilege; never use root credentials
- Store secrets in AWS Secrets Manager or Parameter Store

#### GCP
- **Apps**: Cloud Run (best for containerized apps — serverless, scales to zero)
- **Kubernetes**: GKE Autopilot for managed K8s
- Use Workload Identity for GKE → GCP service auth (no service account key files)

#### Azure
- **Apps**: Azure App Service or Container Apps
- **Kubernetes**: AKS
- Use Managed Identity instead of connection strings where possible

#### Managed Databases (essential for T3 / full-stack apps)
| Provider | Best for | Notes |
|---|---|---|
| **Neon** | Serverless Postgres | Scales to zero, great for Vercel |
| **PlanetScale** | MySQL, high scale | Branching workflow, Drizzle-friendly |
| **Supabase** | Postgres + auth + storage | Self-hostable, includes Row Level Security |
| **Railway** | Simple Postgres/MySQL | Easiest setup for small projects |
| **Turso** | SQLite at edge | Drizzle-native, ultra-low latency reads |

---

## Cross-Cutting Best Practices

### Security

Security has two mandatory layers: infrastructure and application. Both must be addressed.

**Infrastructure (always apply):**
- Never commit secrets — use `.env` locally, secret managers in production (Doppler, AWS Secrets Manager, Infisical)
- Validate env vars at startup: `@t3-oss/env-nextjs` (T3), `pydantic-settings` (Python)
- Set security headers: CSP, HSTS, X-Frame-Options — `helmet` (Node.js), `next-safe` (Next.js)
- Enforce HTTPS everywhere; redirect HTTP → HTTPS
**Active CVEs (check `references/security.md` Section 13 for full mitigations):**
- **Next.js CVE-2025-29927** (CVSS 9.1, actively exploited): middleware auth bypass via `x-middleware-subrequest` header — upgrade to 15.2.3+; strip header at proxy if upgrade not feasible; never rely on middleware alone for authorization
- **React 19 CVE-2025-55184/55183**: DoS + source code exposure in RSC — upgrade to React ≥19.3.0
- **NGINX Rift CVE-2026-42945** (CVSS 9.2, actively exploited, PoC public): 18-year-old heap overflow in `ngx_http_rewrite_module` — upgrade to NGINX ≥1.30.1 immediately; replace unnamed captures with named captures if patching is delayed; verify ASLR is enabled
- **GitHub Actions `pull_request_target` "Pwn Request"** (Grafana 2025/2026, TanStack CVE-2026-45321): never combine `pull_request_target` with `checkout` of fork code — secrets are exposed to the attacker; use `pull_request` for all workflows that run code
- **VS Code extension supply chain** (Nx Console / GitHub breach May 2026, TeamPCP): disable `extensions.autoUpdate` on all developer machines; audit installed extensions; auto-updates on a 2.2M-install extension were live 11 minutes — enough to compromise thousands of machines
- Dependency scanning: `pnpm audit`, `pip-audit`, Dependabot / Renovate; integrate Socket, Snyk, or Aikido for PR-level supply chain monitoring
- **MFA:** always track MFA state server-side; issue the full session token only after server-side OTP validation; use a short-lived `MFA_PENDING` intermediate token between password check and OTP check; enforce MFA for all auth paths including OAuth/password-reset; rate-limit OTP endpoints strictly (≤5 attempts per user per 15 min); encrypt TOTP secrets at rest; hash recovery codes; use `otpauth` library (not `speakeasy` — unmaintained)
- **Supply chain attack defense:** installing (not just importing) a compromised package is enough to execute malicious code — `preinstall`/`postinstall` scripts run automatically on `npm install`, `yarn install`, and `bun install`; **migrate to pnpm v11** (scripts blocked + 1-day cooldown by default, zero config); for pnpm v10 add `minimumReleaseAge: "1440"` manually; for npm use `ignore-scripts=true`; for yarn use `enableScripts: false`; for bun use `trustedDependencies` allowlist; always commit lockfiles and install with `--frozen-lockfile` in CI
- Enable a WAF in production (Cloudflare, AWS WAF, GCP Cloud Armor)
- Never log sensitive values; rotate secrets regularly; add `SECURITY.md` to every project

**Application (always apply — full depth in `references/security.md`):**
- Hash passwords with **Argon2id** (bcrypt cost ≥ 12 only for legacy systems) — never MD5/SHA-1/SHA-256, never reversible encryption
- Password policy per NIST SP 800-63B-4: minimum 15 characters (8 with MFA), accept at least 64, check against a breached/common-password blocklist, **no composition rules and no forced periodic rotation**; use `zxcvbn` only as a UI strength meter
- Store session tokens in **httpOnly + Secure + SameSite cookies** — never `localStorage`
- Invalidate sessions **server-side** on logout — clearing the cookie alone is insufficient
- JWT: access token expiry ≤ 1h; refresh tokens rotated on every use with reuse detection
- Enforce **RBAC server-side** on every sensitive route — never rely on frontend guards
- Apply **rate limiting** on all API endpoints and WebSocket connections; stricter limits on auth routes
- Use **IP whitelisting** for admin routes; Redis-backed dynamic IP banning for abuse
- Validate and sanitize all input server-side — Zod (TS), Pydantic (Python)
- Use parameterized queries / ORMs — never interpolate raw SQL strings
- Return **generic error messages** to clients — never expose stack traces, ORM errors, or internal paths
- Implement a **backup strategy** (3-2-1 rule); encrypt backups; test restores on a schedule

→ See `references/security.md` for full implementations, code patterns, and the pre-launch security checklist.
→ See `references/security-web.md` for a strict nonce-based CSP in Next.js (`proxy.ts`), Prisma raw-query rules and Playwright security tests (headers, cookies, BOLA, rate limits).

### Testing
- **Unit tests**: Vitest (T3/Vite-based), Jest (Node.js), pytest (Python)
- **Integration tests**: Supertest (Express), pytest + httpx (FastAPI), tRPC caller (T3 — test procedures directly without HTTP)
- **E2E tests**: Playwright (strongly preferred) or Cypress
- Aim for ≥80% coverage on business logic; don't chase 100% on boilerplate
- Run tests in CI on every PR; block merges on test failure
- For T3: mock the tRPC caller in unit tests; use `createCaller` from `appRouter`

### Observability
- **Logging**: Structured JSON logs; use `winston`/`pino` (Node) or `structlog` (Python)
- **Metrics**: Expose `/health` and `/metrics` endpoints; integrate with Prometheus/Grafana or cloud-native tooling
- **Tracing**: OpenTelemetry for distributed tracing (compatible with Vercel, Datadog, Honeycomb)
- **Error tracking**: Sentry (easy to add, works across all stacks including T3/Next.js)
- **Uptime monitoring**: at least one external ping (Better Uptime, UptimeRobot, Checkly)
- **Real User Monitoring**: Vercel Analytics or PostHog for product-level insights

### GitHub Security Hardening

Beyond CI/CD pipeline conventions, GitHub repositories require specific hardening at the
workflow, organization, and tooling level:

- **OIDC for cloud auth** — replace all static AWS/GCP/Azure credentials stored as Secrets
  with short-lived tokens issued per workflow run via OpenID Connect; eliminates the
  credential-theft risk documented in GhostAction (Sep 2025) and TanStack (May 2026)
- **GITHUB_TOKEN minimal permissions** — declare `permissions:` at workflow and job level;
  never use `permissions: write-all`
- **Pin actions to full SHA** — `actions/checkout@v4` is mutable; pin to commit SHA and
  keep pins updated via Renovate or Dependabot `github-actions` updates
- **Script injection prevention** — never interpolate `${{ github.event.* }}` directly
  into `run:` commands; pass context values via `env:` variables instead
- **GHAS Secret Protection** — enable push protection to block secrets before they reach
  the remote; custom patterns for organization-specific credential formats
- **GHAS Code Security (CodeQL)** — semantic vulnerability analysis on push and PR;
  Copilot Autofix for automated remediation suggestions
- **Environment protection rules** — require human approval before production deployments
  with environment-scoped secrets revealed only after approval

- **Repository governance and GHAS products** — GHAS 2025 split (Secret Protection vs Code Security), GitHub Security Lab (CodeQL bounty program, variants analysis), CodeQL custom queries, Private Vulnerability Reporting, `SECURITY.md` authoring, Security Advisories, branch protection and rulesets, CODEOWNERS, 2FA enforcement, GPG/SSH commit signing, Dependabot full configuration, Audit Log and SIEM streaming, OpenSSF Scorecard
- **GitHub Advanced Security for Azure DevOps (GHAzDO)** — brings GHAS scanning (secret scanning, dependency scanning, CodeQL) to Azure Repos; available for Azure DevOps Services only (not Server), Git repos only; pipeline tasks `AdvancedSecurity-Codeql-Init@1`, `AdvancedSecurity-Dependency-Scanning@1`, `AdvancedSecurity-Codeql-Analyze@1`; PR status checks (`AdvancedSecurity/NewHighAndCritical`); key differences vs GitHub GHAS

→ See `references/github-security.md` for CI/CD pipeline hardening (OIDC, GITHUB_TOKEN, SHA pinning, script injection, CodeQL workflow, org baseline, CI/CD checklist).
→ See `references/github-repository-security.md` for GHAS products (2025 split), GitHub Security Lab, CodeQL in depth, Copilot Autofix, Security Campaigns, SECURITY.md, Private Vulnerability Reporting, branch protection, commit signing, Dependabot config, Audit Log, OpenSSF Scorecard, full repository checklist, and GHAzDO (Azure DevOps integration with full pipeline YAML, PR status checks, differences vs GitHub GHAS).

### Code Quality & Version Control

**Code quality tooling:**
- Linting: ESLint with `@t3-oss/eslint-config` (T3), `eslint-config-airbnb` or `@antfu/eslint-config` (general); Ruff (Python)
- Formatting: Prettier (JS/TS), Ruff format (Python) — auto-format on save and in CI
- Type safety: TypeScript strict mode everywhere (TS 7 native compiler + `@typescript/typescript6` for tooling until 7.1; see `references/scaffolding.md`); **pnpm is the only package manager** (never npm/yarn in new projects); Python type hints + `mypy` or `pyright`
- Pre-commit hooks: `husky` + `lint-staged` (JS/TS), `pre-commit` framework (Python)
- PR reviews: enforce via branch protection rules; require at least 1 approval; require CI to pass

**Version control discipline (full depth in `references/git-versioning.md`):**
- Branching strategy: **GitHub Flow** for most projects (feature branches → PR → squash merge → `main`); Git Flow for versioned SDK/library releases; trunk-based for large teams with feature flags
- Branch naming: `<type>/<ticket-id>-<short-description>` — e.g., `feature/AUTH-42-oauth-github`
- **Conventional Commits** on every commit: `<type>[scope]: <description>` — types: `feat`, `fix`, `refactor`, `chore`, `docs`, `test`, `ci`, `perf`; `!` suffix or `BREAKING CHANGE:` footer for major bumps
- Commit messages: imperative mood, 72-char subject limit, body explains *what* and *why*
- Enforce commit format with `commitlint` + `@commitlint/config-conventional` — both locally (husky hook) and in CI
- **Never** push directly to `main` — always via Pull Request; never use vague messages (`wip`, `fix`, `update`)
- PR titles follow Conventional Commits format — they become the squash commit message
- Interactive rebase to clean up local history before a PR is opened; `git revert` (not `reset`) on shared branches
- **Automated versioning:** `semantic-release` (fully automated, commit-driven) or `release-please` (PR-based, more control); `changesets` for monorepos
- Annotated tags for all releases: `git tag -a v1.2.0 -m "..."` — lightweight tags only for personal local reference
- Repository governance: `CODEOWNERS`, PR description templates, issue templates, branch protection rules enforced for all contributors including admins

→ See `references/git-versioning.md` for full specification, toolchain configs, PR templates, and automated versioning workflows.

### Environment Management
- Always have at least: `development`, `staging`, `production`
- Use `.env.example` committed to repo; `.env` in `.gitignore`
- For T3: use `@t3-oss/env-nextjs` — validates env vars at build time, throws on missing values
- Load env vars at runtime, not build time, where possible
- Use a secret manager in production (AWS Secrets Manager, GCP Secret Manager, Doppler, Infisical)

### Performance
- Use React Server Components (RSC) for data-fetching in Next.js / T3 — avoid waterfalls
- Co-locate database queries with server components; avoid N+1 with `include`/`select` in Prisma
- Cache aggressively: Next.js `fetch` cache, React Query stale-while-revalidate, Redis for hot data
- Use `next/image` for optimized images; `next/font` for zero-layout-shift fonts
- Bundle analysis: `@next/bundle-analyzer` or `vite-bundle-visualizer`

---

## Output Format Guide

| Task | Primary Output |
|---|---|
| Project scaffold | Directory tree + key files as code blocks |
| T3 Stack setup | `create-t3-app` command + env vars + DB migration steps |
| Dockerfile | Single file with inline comments explaining each decision |
| K8s manifests | One YAML per resource, or kustomize layout |
| GitHub Actions | `.github/workflows/*.yml` file(s) |
| Git / commit workflow | Branch strategy recommendation + commit message templates + toolchain config |
| GitHub Release pipeline | Corrected workflow YAML + tag convention + changelog strategy |
| Code review | Inline suggestions + summary of issues by category |
| Best practices audit | Checklist with ✅/❌ + prioritized recommendations |
| Debugging help | Hypothesis → steps to verify → fix |

Always explain *why* a choice was made, not just *what* to do — especially for infra and architecture decisions.

---

## Reference Files

- `references/github-repository-security.md` — GHAS products (2025 split: Secret Protection
  vs Code Security), GitHub Security Lab (mission, CodeQL bounty program, variants analysis),
  CodeQL in depth (semantic analysis, default vs advanced setup, Copilot Autofix, Security
  Campaigns), SECURITY.md template, Private Vulnerability Reporting, Security Advisories,
  branch protection and rulesets, CODEOWNERS, account security (2FA, GPG/SSH signing, PAT
  hygiene), Dependabot full configuration (cooldown, grouping), Audit Log and SIEM streaming,
  OpenSSF Scorecard, repository security checklist; **GHAzDO** (GitHub Advanced Security for
  Azure DevOps — Azure DevOps Services only, Git repos only, Secret Protection + Code Security
  products, pipeline YAML tasks, PR status checks, key differences vs GitHub GHAS, GHAzDO checklist)
- `references/github-security.md` — OIDC for cloud auth (AWS/GCP/Azure, eliminates static
  credentials), GITHUB_TOKEN minimal permissions, SHA pinning with Renovate/Dependabot,
  script injection prevention, GHAS Secret Protection (push protection, custom patterns),
  GHAS Code Security (CodeQL workflow, Copilot Autofix, dependency review), environment
  protection rules, organization-level security baseline, complete GitHub security checklist
- `references/git-versioning.md` — complete version control discipline: branching strategies (GitHub Flow, Git Flow, trunk-based), Conventional Commits full specification, commit message rules, branch naming, full toolchain setup (commitlint + husky + lint-staged), semantic versioning in depth, tagging and GPG signing, automated versioning (semantic-release, release-please, changesets), pull request conventions and templates, interactive rebase, repository governance (CODEOWNERS, branch protection, issue templates)
- `references/security.md` — full application security: **active CVEs (Next.js CVE-2025-29927, React RSC, NGINX Rift CVE-2026-42945, GitHub Actions Pwn Request, VS Code extension attacks)**, supply chain attack defense, MFA implementation, password hashing, JWT/refresh tokens, session management, RBAC, rate limiting, IP controls, WAF, generic error handling, backup strategy, pre-launch checklist
- `references/scaffolding.md` — directory structures for all stacks including T3, Next.js, Express, FastAPI, MERN; essential config file templates
- `references/docker-kubernetes.md` — Dockerfile templates (Node.js, Python), docker-compose, Kubernetes manifests
- `references/github-actions.md` — CI/CD workflow YAMLs for Node.js, Python, Docker, ECS, GitHub Releases, multi-environment deploys
