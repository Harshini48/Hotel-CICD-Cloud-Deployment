# Operations runbook

## Start and stop

Start the application and PostgreSQL:

```bash
docker compose up -d --build
docker compose ps
```

Start the optional monitoring profile:

```bash
docker compose --profile monitoring up -d --build
```

Stop containers without deleting persistent volumes:

```bash
docker compose stop
```

Restart services when needed with `docker compose start`. To remove containers/network but keep named volumes, `docker compose down` is safe for the stored database records. **Never add `-v` or manually remove `postgres_data`.**

## Check application health

The health endpoint performs `SELECT 1` against PostgreSQL and returns HTTP 200 only when the app can reach the database. When `DB_AUTO_INIT_SCHEMA=true` (Azure bootstrap only), the first health request also executes the idempotent schema SQL before checking connectivity:

```bash
curl --fail --show-error http://127.0.0.1:5000/health
docker compose ps
```

Check a rendered page as well:

```bash
curl --fail --show-error --output /dev/null --write-out 'HTTP %{http_code}\n' \
  http://127.0.0.1:5000/
```

The `/metrics` endpoint is available only when `METRICS_ENABLED=true` (set for the local Compose monitoring profile, disabled in the Terraform app configuration).

## Check database connectivity and preserved data

Check PostgreSQL readiness and table row counts without displaying guest information:

```bash
docker compose exec -T postgres sh -c \
  'pg_isready -U "$POSTGRES_USER" -d "$POSTGRES_DB"'
docker compose exec -T postgres sh -c \
  'psql -U "$POSTGRES_USER" -d "$POSTGRES_DB" -Atc "SELECT '\''booking_enquiries'\'', count(*) FROM booking_enquiries UNION ALL SELECT '\''contact_messages'\'', count(*) FROM contact_messages;"'
docker volume ls
```

The Compose volume is `hotel-cicd-cloud_postgres_data` for the default Compose project name. Do not delete it. `database/init.sql` uses `CREATE TABLE IF NOT EXISTS` and does not drop tables/data; its automatic entrypoint hook runs only when PostgreSQL initializes an empty data directory.

## Logs and monitoring

View application or database logs:

```bash
docker compose logs --tail=100 app
docker compose logs --tail=100 postgres
docker compose --profile monitoring logs --tail=100 prometheus grafana
```

Grafana: <http://127.0.0.1:3000>. Prometheus: <http://127.0.0.1:9090>. In Prometheus, check **Status → Targets** for `hotel-app`, `node-exporter`, and `cadvisor`. The Grafana dashboard covers HTTP request rate, p95 latency, 5xx errors, and container CPU/memory. Scraped data is local and retained for seven days; this does not configure cloud monitoring or alert delivery.

## Troubleshooting

| Symptom | Checks and response |
| --- | --- |
| App health is 503 | Check `docker compose ps`, PostgreSQL readiness, app logs, and the `DB_*` values in `.env`. Compose supplies `DB_HOST=postgres`; native Flask uses `DB_HOST=localhost`. |
| PostgreSQL container is unhealthy | Inspect database logs and port conflicts. Do not delete the data volume. A password change on an already-initialized database may need a coordinated database credential update; changing `.env` alone does not reset a database user password. |
| App port 5000 or DB port 5432 is busy | Stop only the conflicting service or change the host port mapping in Compose; do not remove volumes. |
| Grafana shows no metrics | Confirm the profile is running, `METRICS_ENABLED=true` for the app, Prometheus targets are up, and `/metrics` responds from the Compose network. |
| Terraform reports region/sku/role errors | Check student policy, service availability, quotas, current subscription, and the user's RBAC permissions. Review the plan and choose an allowed region/SKU; do not retry an apply blindly. |
| Terraform cannot write a Key Vault secret | Verify `terraform_admin_ip` matches the current public IPv4, private DNS/endpoint provisioning has completed, and the Terraform identity has Key Vault Secrets Officer permission. Avoid opening Key Vault to all networks. |
| Azure deployment cannot pull image or update app | Check OIDC federated subject/environment, `AcrPush`, Container App-scoped update access, ACR/app names, and action logs. Do not add a client secret as a workaround. |

## Recovery and rollback

### Local Docker recovery

The named PostgreSQL volume survives ordinary app/container restarts and `docker compose down` (without `-v`). If an application image is faulty, rebuild/deploy a known-good source revision or a known-good image tag with `docker compose up -d --no-deps app`; verify `/health` and the read-only row counts above. Do not recreate the database or volume as a test shortcut.

### Azure Container Apps rollback

List revisions and their current weights:

```bash
az containerapp revision list \
  --name "<container-app-name>" \
  --resource-group "<resource-group>" \
  --output table
```

After confirming the previous revision name, restore its traffic:

```bash
az containerapp ingress traffic set \
  --name "<container-app-name>" \
  --resource-group "<resource-group>" \
  --revision-weight "<previous-revision>=100" "<failed-revision>=0"
```

Check the app URL, revision state, and logs before closing the incident. Keep the failed revision for investigation until safe to deactivate. Traffic rollback does not roll back PostgreSQL data or schema; database migrations need a separately reviewed, backward-compatible recovery plan.
