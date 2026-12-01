# Deployment

Deploy the Next.js frontend to Vercel and run the FastAPI scanner as a persistent container service. The scanner starts asynchronous jobs after returning HTTP 202; it is not configured for a serverless request lifecycle.

## Frontend on Vercel

Import the GitHub repository and select `frontend` as the Root Directory. Use the Next.js framework preset, `npm ci` for installation, and `npm run build` for the build command.

Set `NEXT_PUBLIC_API_BASE_URL` to the backend's public HTTPS URL, without a trailing slash. This value is embedded at build time; redeploy the frontend if it changes. Do not put database credentials or Gemini keys in frontend variables.

## Backend container

Build from the backend directory:

```sh
docker build -t sitescan-backend backend
```

The container includes Python dependencies, Chromium, its Linux dependencies, and axe-core. It runs as a non-root user with Chromium sandboxing enabled. The hosting environment must support Chromium's sandbox; verify a rendered accessibility scan after deployment. A successful `/health` response alone does not verify browser support.

Configure these runtime variables in the hosting dashboard:

| Variable | Value |
| --- | --- |
| `DATABASE_URL` | The persistent PostgreSQL connection URL supplied by the database host |
| `FRONTEND_ORIGIN` | The exact Vercel production origin, such as `https://your-project.vercel.app`, without a trailing slash |
| `GEMINI_API_KEY` | Optional, backend only |
| `GEMINI_MODEL` | Optional; see the root environment template |
| `RESEND_API_KEY` | Optional, backend only; enables alert emails |
| `NOTIFICATION_FROM_EMAIL` | Sender for alert emails, such as `Site Scan <alerts@your-domain.com>` |
| `MAX_CONCURRENT_SCANS` | Defaults to 1 in the container to reduce Chromium memory use |
| `PORT` | Assigned by the host; defaults to 8000 |

Use `/health` for the health check. Run one worker and one backend replica: jobs and concurrency limits are currently in memory, and startup marks interrupted jobs failed. Multiple replicas require a shared job queue before scaling. Use PostgreSQL for hosted storage; local SQLite files can disappear on ephemeral hosting.

## Verify before sharing

Open the Vercel URL from another device. Submit a scan and confirm that it completes, reports rendered accessibility results, and displays the page summaries. Reopen its history entry and export the report. Restart the backend and confirm completed reports remain available. Test AI explanations separately if a Gemini key is configured.

Clerk sign-in is required. Set NEXT_PUBLIC_CLERK_PUBLISHABLE_KEY in Vercel, and CLERK_ISSUER_URL plus CLERK_AUTHORIZED_PARTIES in Render. Reports are restricted to the verified account. Legacy unowned reports remain stored but are not visible in account histories. See the README account setup instructions.

## Free hosting

Use Vercel Hobby for the frontend, Render Free for the backend, and Neon Free for PostgreSQL. Keep paid upgrades disabled. Render Free sleeps after inactivity and shares monthly free instance hours across the workspace. Its free PostgreSQL service expires after 30 days, so use Neon for this deployment. Chromium must be validated on Render before calling the deployment complete.

Scheduled scans run inside the backend process, so they cannot start while Render Free is asleep. Due times are stored in the database and overdue scans start as soon as the service wakes. To keep them close to schedule, have an external uptime service request `/health` more often than every 15 minutes. That keeps the instance awake and uses free instance hours continuously.

## Deployment status

Frontend: https://site-scan-liard.vercel.app/

Backend: https://site-scan-api.onrender.com

The project uses Vercel, Render Free, Neon PostgreSQL, and Clerk. Vercel deploys frontend commits automatically. Deploy the latest backend commit in Render after backend or database-schema changes. A green frontend deployment does not update the backend API. Preference column migrations run at backend startup.
