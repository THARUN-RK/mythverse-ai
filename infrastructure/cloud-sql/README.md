# Cloud SQL PostgreSQL Notes (Phase 6)

Target Engine: **PostgreSQL 16** (`asia-south1`, instance `mythverse-pg`).

## Running Alembic Migrations Against Cloud SQL
1. Start the Cloud SQL Auth Proxy locally (never expose port `5432` directly to `0.0.0.0/0`):
   ```bash
   cloud-sql-proxy "graceful-flag-f4cnq:asia-south1:mythverse-pg" --port=5432
   ```
2. Export `DATABASE_URL` pointing to the proxy and apply migrations cleanly:
   ```bash
   cd backend
   DATABASE_URL="postgresql+psycopg://mythverse:<DB_PASSWORD>@127.0.0.1:5432/mythverse_db" \
     .venv/bin/alembic upgrade head
   ```
3. On Cloud Run (`mythverse-api`, `mythverse-worker`, `mythverse-ffmpeg-job`), mount `--add-cloudsql-instances` and pass the Unix socket DSN via Secret Manager:
   `postgresql+psycopg://mythverse:<DB_PASSWORD>@/mythverse_db?host=/cloudsql/graceful-flag-f4cnq:asia-south1:mythverse-pg`
