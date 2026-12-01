# Hotel CI/CD & Cloud Deployment

Chennai Heritage Resort is a fictional premium heritage hotel website and YUVA Cloud Computing Internship project. The responsive Flask/Jinja2 application accepts booking enquiries and contact messages and stores them in PostgreSQL. A booking enquiry is not a confirmed reservation.

## Problem statement and objectives

The project demonstrates how to deliver a small web application consistently from local development through automated checks and a cloud-ready deployment design. Its objectives are to preserve application and database behavior, automate linting/testing/security scanning, package the app as a production container, provide an Azure Terraform blueprint, and collect useful local service and application metrics.

## Technology stack

Python 3.10, Flask, PostgreSQL 16, Docker Compose, Gunicorn, GitHub Actions, Ruff, Trivy, Terraform, Azure Container Apps, Azure Container Registry, Azure Database for PostgreSQL Flexible Server, Azure Key Vault, Log Analytics, Prometheus, and Grafana.

## Architecture

Locally, Compose runs the Flask/Gunicorn application and PostgreSQL with persistent storage; optional Prometheus/Grafana services collect application and container metrics. The Azure target uses a private VNet-connected PostgreSQL Flexible Server, Key Vault, ACR, a managed-identity-backed Container App, and Log Analytics. See the [architecture diagram](./docs/architecture.md).

## Database configuration

The app reads `DB_HOST`, `DB_PORT`, `DB_NAME`, `DB_USER`, `DB_PASSWORD`, and `DB_SSLMODE` from the environment. Native local development uses `localhost`; the Compose app uses the `postgres` service name; Azure uses the private server FQDN and TLS. Set local values in `.env` copied from `.env.example`; never commit `.env`. PostgreSQL records live in the `postgres_data` named volume. The Azure demo uses an opt-in, idempotent schema bootstrap; it does not drop existing tables or data.

## Native local development

Copy `.env.example` to `.env` and set a private `DB_PASSWORD`. Start only PostgreSQL in Compose, then run Flask from the Python environment. The local app reads `DB_HOST=localhost`.

```bash
test -f .env || cp .env.example .env
# Edit .env and replace DB_PASSWORD=change_me with a local password.
docker compose up -d postgres

python3.10 -m venv .venv
source .venv/bin/activate
pip install -r app/requirements.txt
python -m app.app
```

On Windows PowerShell, create `.env` only if it does not already exist with `if (-not (Test-Path .env)) { Copy-Item .env.example .env }`, then edit it and activate with `.venv\Scripts\Activate.ps1`. Open <http://127.0.0.1:5000>. To collect app metrics in this local mode, keep `METRICS_ENABLED=true`.

Stop only the database with `docker compose stop postgres`; its named data volume is retained.

## Run the application with Docker Compose

The multi-stage `Dockerfile` builds the Flask app with Gunicorn and runs it as a non-root user. Compose connects it to PostgreSQL using the internal hostname `postgres`. The existing PostgreSQL service and `postgres_data` volume are retained; starting the app does not initialize or replace the database volume.

Build and start the application alongside the existing database:

```bash
test -f .env || cp .env.example .env
docker compose up -d --build app
docker compose ps
curl -i http://127.0.0.1:5000/
```

Open <http://127.0.0.1:5000>, then submit test enquiries from `/booking` and `/contact`. Check recent records with the SQL commands below. Route tests can be run with `python -m unittest discover -s tests -v`.

To confirm records survive container restarts:

```bash
docker compose restart postgres app
docker compose ps
```

Run the record queries again afterward. Restarting containers keeps data in the existing named volume. Do not run `docker compose down -v` or remove the `postgres_data` volume.

## Pages

- `/` — resort overview, availability form, featured rooms and experiences
- `/rooms` — four room categories with sample nightly prices
- `/about` — resort story, design and hospitality approach
- `/experiences` — dining, wellness, culture and pool
- `/contact` — contact details, persisted contact form and location placeholder
- `/booking` — stay enquiry form

Booking submissions are checked for required fields, email and phone format, date order and availability, guest count, and a valid room category. Valid stay enquiries are stored in `booking_enquiries`; they do not confirm a reservation. Contact submissions are validated and stored in `contact_messages`. A success confirmation is shown only when the database insert succeeds.

## Test and verify

Install development dependencies and run all route tests and Ruff:

```bash
python -m pip install -r app/requirements-dev.txt
ruff check app tests
python -m unittest discover -s tests -v
```

## Continuous integration

GitHub Actions runs the CI workflow on pushes to `main` and pull requests targeting `main`. It installs Python 3.10 dependencies from `app/requirements-dev.txt`, runs Ruff and the unittest suite, scans the repository filesystem with Trivy (HIGH/CRITICAL findings fail the job), and builds the Docker image without starting Compose or connecting to PostgreSQL. The separate Azure deployment workflow is gated on a successful `main` CI run. A workflow being present in this repository does not mean it has run or passed on GitHub.

To run the same Python checks locally:

```bash
python -m pip install -r app/requirements-dev.txt
ruff check app tests
python -m unittest discover -s tests -v
docker build --tag chennai-heritage-resort:ci .
```

With PostgreSQL running and Flask open, submit a valid booking from `/booking` and a valid message from `/contact`. Then verify the inserted records:

```bash
docker compose exec postgres psql -U hotel_user -d hotel_db -c \
  "SELECT id, guest_name, email, check_in, check_out, guests, room_type, created_at FROM booking_enquiries ORDER BY id DESC LIMIT 5;"
docker compose exec postgres psql -U hotel_user -d hotel_db -c \
  "SELECT id, name, email, message, created_at FROM contact_messages ORDER BY id DESC LIMIT 5;"
```

The SQL initialization script runs when PostgreSQL first creates its data volume. For an already initialized database, apply the non-destructive `CREATE TABLE IF NOT EXISTS` script explicitly:

```bash
docker compose exec -T postgres psql -U hotel_user -d hotel_db < database/init.sql
```

To confirm persistence, restart the service and run the queries again:

```bash
docker compose restart postgres
docker compose ps
```

The named `postgres_data` volume preserves records across container restarts. Do not run `docker compose down -v` if you want to keep that data.

## Project layout

- `app/app.py` creates the Flask app and provides database-aware health and optional Prometheus metrics endpoints.
- `app/routes.py` holds the routes and reusable room data.
- `app/db.py` provides PostgreSQL connection and parameterized insert helpers.
- `database/init.sql` creates the enquiry tables and data-integrity constraints without dropping existing data.
- `Dockerfile` builds a small multi-stage Flask/Gunicorn image.
- `.dockerignore` excludes local environment files and development-only content from the image build context.
- `docker-compose.yml` runs Flask and PostgreSQL while retaining the persistent named volume.
- `monitoring/` contains Prometheus scrape configuration and provisioned Grafana datasource/dashboard.
- `terraform/` contains the Azure infrastructure configuration and a credential-free tfvars example.
- `.github/workflows/` contains CI and the OIDC-based Azure deployment workflow.
- `docs/` contains architecture, deployment, and operations runbooks.
- `app/templates/` contains the shared layout and page templates.
- `app/static/css/style.css` contains the responsive visual system.
- `app/static/js/main.js` handles the mobile menu and date validation.
- `app/static/images/` contains the downloaded photography.

## Monitoring

Start the app, database, Prometheus, cAdvisor, node-exporter, and Grafana with the monitoring Compose profile:

```bash
docker compose --profile monitoring up -d --build
docker compose --profile monitoring ps
```

Open Grafana at <http://127.0.0.1:3000> and Prometheus at <http://127.0.0.1:9090>. Grafana login defaults are `admin` / `change_me_monitoring`; replace the password in `.env` before exposing or sharing the host. The provisioned dashboard includes request rate, p95 latency, 5xx rate, and container CPU/memory. Prometheus stores seven days of local metrics in a named volume. The `/metrics` endpoint is enabled for local Compose monitoring; the Azure Terraform app configuration disables it by default. This is local monitoring only; no Azure monitoring stack has been deployed.

## Azure infrastructure and deployment

Terraform in [`terraform/`](./terraform/) defines a VNet, delegated subnets and private DNS, ACR, Container Apps environment/app, private PostgreSQL Flexible Server, IP-restricted Key Vault with a private endpoint, and Log Analytics. Azure resources are **not deployed** by this project session. Choose a region and database SKU allowed by the Azure for Students subscription, review estimated costs, then follow [`docs/deployment.md`](./docs/deployment.md). The first Terraform apply creates the registry and base infrastructure; push an initial app image, then enable the Container App in the second apply.

The GitHub deployment workflow uses Azure OIDC, builds and pushes the CI-verified commit, creates a new Container Apps revision, checks `/health` on that revision, and shifts traffic only after success. Configure the GitHub repository variables and Azure federated identity before enabling it. For manual blue-green rollback, see [`docs/runbook.md`](./docs/runbook.md). Do not add Azure client secrets or database passwords to the repository.

## Security practices and limitations

- Database access uses parameterized SQL, server-side form validation, and environment-based configuration.
- The production image runs as a non-root user; the Docker build is multi-stage.
- PostgreSQL is private in the Azure blueprint; secrets are referenced from Key Vault using a user-assigned managed identity.
- The Azure demo bootstrap uses PostgreSQL's generated administrator credential to initialize the existing idempotent schema. Before production, replace this with a one-time migration job and a dedicated least-privilege application role.
- Git ignores `.env*`, Terraform state/plans, and local environments. Keep Terraform state in a protected remote backend before real use; local state contains generated secrets.
- The demo is not a booking/payment system: enquiries are not reservations, and payment, email delivery, authentication, backups/restore tests, and production-grade alerting are outside scope.
- Student region policy, quotas, credits, and resource availability vary. Terraform must be reviewed and explicitly applied by the project owner. CI/CD and Azure execution status must be verified from actual GitHub/Azure runs.

### Future improvements

- Replace the Azure demo's administrator database login with a one-time migration job and least-privilege app role.
- Add reservation confirmation, email delivery, authentication, and a reviewed payment integration.
- Configure and test PostgreSQL backups/restores, production alerts, and Azure-native application metrics.
- Store Terraform state in a protected remote backend and add policy/cost checks to infrastructure review.

See [`docs/architecture.md`](./docs/architecture.md), [`docs/deployment.md`](./docs/deployment.md), and [`docs/runbook.md`](./docs/runbook.md) for diagrams and operational details.

## Image sources and licensing

Photography is downloaded from the Unsplash image CDN and stored locally in `app/static/images/` so the pages do not rely on the image CDN at runtime. Unsplash's license permits free use, including commercial use, without required attribution; retain this source record and verify the current license before production use: <https://unsplash.com/license>.

| Local image | Unsplash image source |
| --- | --- |
| `hero-resort.jpg` | <https://images.unsplash.com/photo-1571896349842-33c89424de2d> |
| `deluxe-room.jpg` | <https://images.unsplash.com/photo-1611892440504-42a792e24d32> |
| `heritage-suite.jpg` | <https://images.unsplash.com/photo-1600607687939-ce8a6c25118c> |
| `garden-view.jpg` | <https://images.unsplash.com/photo-1540541338287-41700207dee6> |
| `royal-suite.jpg` | <https://images.unsplash.com/photo-1578683010236-d716f9a3f461> |
| `dining.jpg` | <https://images.unsplash.com/photo-1517248135467-4c7edcad34c4> |
| `spa.jpg` | <https://images.unsplash.com/photo-1540555700478-4be289fbecef> |
| `heritage-architecture.jpg` | <https://images.unsplash.com/photo-1542314831-068cd1dbfeeb> |

Image and photographer metadata are not included in the CDN image URL. The Unsplash photo IDs above identify the downloaded source assets; attribution is not required by the Unsplash License, though photographer attribution is encouraged where the original photo page can be identified.