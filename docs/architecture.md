# Architecture

## Application and local runtime

The Chennai Heritage Resort site is a Python 3.10 Flask application serving Jinja templates and static assets. Booking and contact submissions are validated in the application and inserted into PostgreSQL with parameterized statements. They are enquiries, not confirmed reservations.

The multi-stage Dockerfile installs runtime packages in a builder stage and copies only the installed packages, application, and idempotent schema SQL into the runtime image. Gunicorn listens on port 5000 as an unprivileged user. Docker Compose keeps PostgreSQL data in the existing `postgres_data` named volume; PostgreSQL health gates application startup, and the application health endpoint checks database connectivity.

```mermaid
flowchart LR
    Visitor[Visitor browser] -->|HTTP/HTTPS| Flask[Flask + Gunicorn<br/>port 5000]
    Flask -->|parameterized SQL| Postgres[(PostgreSQL 16)]
    Postgres --> Volume[(postgres_data<br/>persistent volume)]
    Init[database/init.sql<br/>CREATE TABLE IF NOT EXISTS] -. first database initialization .-> Postgres

    subgraph Local Docker Compose
        Flask
        Postgres
        Prom[Prometheus]
        Grafana[Grafana]
        Node[node-exporter]
        CAdvisor[cAdvisor]
        Flask -->|/metrics| Prom
        Node --> Prom
        CAdvisor --> Prom
        Prom --> Grafana
    end
```

The monitoring services are opt-in via the `monitoring` Compose profile. Grafana and Prometheus bind to loopback by default. cAdvisor needs host-level read access to collect container metrics; enable this profile only on a machine you control.

## Azure target architecture

Terraform describes a separate Azure deployment. The Container Apps environment is integrated with a VNet subnet; PostgreSQL Flexible Server uses a delegated private subnet and private DNS. Key Vault has a private endpoint and private DNS zone; its public endpoint is IP-restricted for the Terraform operator to create/update the database secret. The Container App uses a user-assigned managed identity for ACR pulls and Key Vault secret reads. Its first database health check optionally runs the existing `CREATE TABLE IF NOT EXISTS` SQL to bootstrap an empty Azure database. Log Analytics receives Container Apps environment logs.

```mermaid
flowchart TB
    GitHub[GitHub source] --> CI[GitHub Actions CI<br/>Ruff, tests, Trivy, Docker build]
    CI -->|successful main run| CD[GitHub Actions CD<br/>Azure OIDC]
    CD -->|AcrPush| ACR[Azure Container Registry]
    CD -->|new revision + traffic shift| ACA[Azure Container App<br/>HTTPS ingress, port 5000]

    Visitor[Visitor browser] -->|HTTPS| ACA
    subgraph Azure Resource Group and VNet
        subgraph Container Apps Environment
            ACA
        end
        UAI[User-assigned managed identity] -->|AcrPull| ACR
        UAI -->|Key Vault Secrets User| KV[Azure Key Vault<br/>private endpoint]
        ACA -->|private DNS + TLS PostgreSQL| PG[(PostgreSQL Flexible Server<br/>private delegated subnet)]
        ACA --> Logs[Log Analytics workspace]
        KV -->|database password reference| ACA
    end
    DNS[Private DNS zones] --> PG
    DNS --> KV

    subgraph Optional local-only monitoring profile
        AppMetrics[Flask /metrics]
        Prometheus[Prometheus]
        Grafana[Grafana dashboard]
        CAdvisor[cAdvisor]
        NodeExporter[node-exporter]
        AppMetrics --> Prometheus
        CAdvisor --> Prometheus
        NodeExporter --> Prometheus
        Prometheus --> Grafana
    end
```

CI is configured to run for pushes and pull requests targeting `main`; CD listens for a successful CI workflow run from the same repository's `main` branch. CD builds and pushes that exact commit, deploys a new Container Apps revision, verifies its revision FQDN `/health` endpoint, then shifts traffic. Failed health checks restore traffic to the previously ready revision. OIDC and resource access must be configured by the repository/Azure owner before this workflow can deploy.

The Prometheus/Grafana stack is a local Compose profile, not an Azure deployment. The demo currently gives the Azure application the generated database administrator credential so it can initialize its schema; production should use a separate migration job and dedicated database role. No cloud resources, GitHub workflow executions, or production health checks are implied by these configuration files.
