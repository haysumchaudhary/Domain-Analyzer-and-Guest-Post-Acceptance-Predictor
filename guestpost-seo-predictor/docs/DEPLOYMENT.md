# Deployment & Operations Runbook — GuestPostIQ (Unified Vercel Stack)

## 1. Unified Vercel Production Topology
GuestPostIQ deploys as a **single unified Vercel project** from `web/` (no Render, Railway, or Streamlit required):

```text
Browser (HTTPS)
   └──> Vercel Edge (Next.js App Router, web/app + web/components)
           └──> /api/* rewrite (web/vercel.json)
                   └──> Vercel Python Serverless Function (web/api/index.py -> FastAPI)
                           ├──> Scikit-learn .joblib Pipelines (web/api/model_files/)
                           └──> Neon / Supabase PostgreSQL (DATABASE_URL) or /tmp/guestpost.db fallback
```

## 2. Deploy Live on Vercel
1. Push this repository to GitHub.
2. Open [vercel.com/new](https://vercel.com/new) and import the repository.
3. Configure **Project Settings**:
   - **Framework Preset:** Next.js
   - **Root Directory:** `web`
   - **Build Command:** `npm run build`
   - **Install Command:** `npm install`
   - **Production Branch:** `main`
4. **Environment Variables:**
   - Leave `NEXT_PUBLIC_API_URL` unset (or set to `/api`) so the front end calls `/api/*`, which `web/vercel.json` routes to `web/api/index.py`.
   - *(Recommended for persistent production DB)* Set `DATABASE_URL=postgresql+psycopg2://user:pass@host/dbname?sslmode=require` (Neon or Supabase). Without `DATABASE_URL`, `web/api/database.py` safely falls back to `/tmp/guestpost.db`.
5. Click **Deploy**.

## 3. Verification Commands (Against Live URL)
```bash
# 1. Health check (Python Serverless FastAPI)
curl https://<your-project>.vercel.app/api/health

# 2. Metadata
curl https://<your-project>.vercel.app/api/metadata

# 3. Live prediction
curl -X POST https://<your-project>.vercel.app/api/predict \
  -H "Content-Type: application/json" \
  -d '{"title":"7 Proven Vector Database Frameworks for RAG Latency Optimization","body_text":"## Indexing Tradeoffs\n\nIn our 2025 benchmark of vector database deployments, teams implementing RAG latency optimization reduced retrieval latency by 34% according to the Stanford AI Index.","niche":"Technology & AI","target_keyword":"vector database","internal_links":3,"external_authority_links":4,"promotional_backlinks":1,"has_author_bio":true,"meta_description_present":true}'

# 4. Telemetry & PSI Drift
curl https://<your-project>.vercel.app/api/stats
curl https://<your-project>.vercel.app/api/drift
```

## 4. Rollback & Incident Runbook
- **Vercel Instant Rollback:** Vercel Dashboard → *Deployments* → select previous green deployment → *Promote to Production* (< 30 seconds).
- **Failure Scenarios:**
  1. *SQLite resets across cold starts on Vercel:* Expected when `DATABASE_URL` is unset (`/tmp` is ephemeral per serverless instance). Add Neon/Supabase `DATABASE_URL` in Vercel Environment Variables for persistent storage.
  2. *`404` on `/api/predict`:* Verify Root Directory is set to `web` and `web/vercel.json` contains the `/api/(.*)` → `/api/index.py` rewrite.
  3. *`NEXT_PUBLIC_API_URL` change had no effect:* `NEXT_PUBLIC_*` variables are baked at build time; trigger a Vercel redeploy.
