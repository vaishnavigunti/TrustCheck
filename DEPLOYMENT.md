# TrustCheck Deployment Guide

## Production setup

| Component | Provider | Configuration |
| --- | --- | --- |
| [Frontend](https://frontend-henna-delta-35.vercel.app) | Vercel | GitHub `main`, root `frontend` |
| [API health](https://trustcheck-api-production.up.railway.app/health) | Railway | GitHub `main`, root `/backend`, config `/backend/railway.json` |
| Database | Supabase | PostgreSQL session pooler on port 5432 |

## Environment variables

### Frontend (Vercel)

```dotenv
NEXT_PUBLIC_API_URL=https://trustcheck-api-production.up.railway.app
```

The production API URL is also set in [`frontend/vercel.json`](frontend/vercel.json). Update it for a different deployment.

### Backend (Railway)

Use the Supabase session pooler connection details. The app uses `postgresql+asyncpg` for requests and `postgresql` for Alembic migrations. Replace the placeholders with the project’s pooler user, URL-encoded database password, and host. Keep the database URLs and secret key in Railway’s environment variables.

```dotenv
DATABASE_URL=postgresql+asyncpg://POOLER_USER:ENCODED_PASSWORD@POOLER_HOST:5432/postgres?ssl=require
DATABASE_URL_SYNC=postgresql://POOLER_USER:ENCODED_PASSWORD@POOLER_HOST:5432/postgres?sslmode=require
SECRET_KEY=YOUR_RANDOM_SECRET
CORS_ORIGINS=https://frontend-henna-delta-35.vercel.app
APP_ENV=production
DEBUG=false
LOG_LEVEL=INFO
```

Generate a unique secret key with `python -c "import secrets; print(secrets.token_urlsafe(48))"`. Use a comma-separated list in `CORS_ORIGINS` if you have multiple frontend domains.

## Deploy from GitHub

1. Confirm that the Supabase project is active and configure the database URLs in Railway.
2. Connect the Railway API service to `vaishnavigunti/TrustCheck` on `main`. Set the root to `/backend` and the config file to `/backend/railway.json`. The startup command runs `alembic upgrade head` before starting Uvicorn.
3. Connect the Vercel frontend to the same repository. Set the production branch to `main`, the root to `frontend`, and the API URL to the Railway service.
4. Confirm that the Railway [health endpoint](https://trustcheck-api-production.up.railway.app/health) returns HTTP 200 and the Vercel [sign-in page](https://frontend-henna-delta-35.vercel.app/login) opens.

## Post-deployment verification

1. Register and sign in with a test account.
2. Submit a synthetic recruitment email that asks for an upfront fee. Check that TrustCheck flags the payment request.
3. Generate and download the PDF report.

## Troubleshooting

### Browser requests fail

Set `CORS_ORIGINS` in Railway to the exact Vercel origin, including `https://`.

### Database connection fails

Check that the Supabase project is active and that both database URLs use its current session pooler host, port, and username. A paused Supabase project can cause Railway migrations to fail during startup. Resume the project and retry the backend deployment after Supabase reports it is online.

### Report storage

Generated PDFs are written to Railway’s temporary filesystem. Previously generated files can become unavailable after a redeploy. Verification records and report metadata are stored in Supabase. Durable PDF downloads require persistent file storage.

## Monitoring

- Railway dashboard for CPU, memory, and API logs
- Vercel dashboard for deployment status and frontend errors
- Supabase dashboard for PostgreSQL metrics and project status

The backend emits structured JSON logs in production. Monitor failed sign-ins, rate-limit events, blocked requests to internal hosts, and unhandled exceptions.

## Production security checklist

- [ ] Set `APP_ENV=production` and `DEBUG=false` on the backend.
- [ ] Set a unique, randomly generated `SECRET_KEY`.
- [ ] List only your frontend origins in `CORS_ORIGINS`.
- [ ] Serve the frontend and backend over HTTPS and use TLS for PostgreSQL connections.
- [ ] Verify that `alembic upgrade head` completed against production.
- [ ] Keep `.env`, database files, and uploads out of Git. Rotate exposed credentials.
- [ ] Confirm that `/docs` and `/redoc` are disabled in production.

### Account email features planned

Account email confirmation and forgotten-password resets require an outbound email provider. TrustCheck’s received-message analysis uses submitted content and needs no outbound email service.
