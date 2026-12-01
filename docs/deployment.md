# Deployment guide

## 1. Local Python deployment

Prerequisites: Python 3.10 and Docker Compose.

```bash
test -f .env || cp .env.example .env
# Set DB_PASSWORD to a private local value in .env.
docker compose up -d postgres
python3.10 -m venv .venv
source .venv/bin/activate
python -m pip install -r app/requirements.txt
python -m app.app
```

Open <http://127.0.0.1:5000>. In this mode, the application connects to PostgreSQL at `localhost`; Compose's published database port is used. On PowerShell, create the env file only if absent with `if (-not (Test-Path .env)) { Copy-Item .env.example .env }` and activate `.venv\Scripts\Activate.ps1`.

## 2. Docker Compose deployment

The default Compose deployment builds the multi-stage Gunicorn image and starts the app with PostgreSQL. The app uses the internal service hostname `postgres`, and the named `postgres_data` volume remains persistent.

```bash
test -f .env || cp .env.example .env
# Set DB_PASSWORD to a private local value in .env.
docker compose up -d --build
docker compose ps
curl --fail http://127.0.0.1:5000/health
```

To also start local monitoring, replace the `up` command with:

```bash
docker compose --profile monitoring up -d --build
```

Open Grafana at <http://127.0.0.1:3000> and Prometheus at <http://127.0.0.1:9090>. Set `GRAFANA_ADMIN_PASSWORD` in `.env` to a private local password before using it. Services bind to loopback; do not expose this development stack to an untrusted network.

## 3. Terraform preparation and Azure Student region selection

**Terraform apply creates billable Azure resources. Review the plan, quotas, and estimated costs, and get explicit owner approval before applying. No apply is performed by this project setup.**

1. Install Terraform 1.6+ and Azure CLI, then authenticate and select the intended subscription:

   ```bash
   az login
   az account set --subscription "<your-subscription-id>"
   az account show --query "{name:name,id:id,tenantId:tenantId}" --output table
   ```

2. Discover region names, then confirm the chosen location is permitted by your Azure for Students subscription and that each required SKU/service is available there:

   ```bash
   az account list-locations --query "[].{Name:name,DisplayName:displayName}" --output table
   ```

   This list is not proof that a region is allowed by subscription policy or has quota. Check Azure Portal subscription policies/usage, available Container Apps and PostgreSQL SKUs, and credit/cost limits. Set `location` in `terraform.tfvars` to the exact allowed region name; adjust `postgres_sku_name` if the default is unavailable.

3. Configure the ignored local variables file and Key Vault operator IP allowlist:

   ```bash
   test -f terraform/terraform.tfvars || cp terraform/terraform.tfvars.example terraform/terraform.tfvars
   ```

   Edit `subscription_id`, `location`, and `terraform_admin_ip` (your current public IPv4 address without `/32`). Key Vault's public endpoint is default-deny and only allows this IP for Terraform data-plane secret writes; the app uses the private endpoint. If your IP changes, update the value before the next apply. Do not commit `terraform.tfvars`.

4. Format, initialize, validate, and inspect a plan. `init` downloads providers; `plan` is not a deployment:

   ```bash
   cd terraform
   terraform fmt -recursive
   terraform init
   terraform validate
   terraform plan -var-file=terraform.tfvars
   ```

   Before a real deployment, configure a protected remote Terraform backend with encryption, locking, access control, and recovery. Local Terraform state contains the generated PostgreSQL password and must be treated as sensitive. The `.gitignore` excludes local state but is not a substitute for secure state storage.

5. After review and approval, create base resources and ACR without the app (`enable_container_app = false`):

   ```bash
   terraform apply -var-file=terraform.tfvars
   ```

   This creates billable resources including PostgreSQL, ACR, Container Apps environment, Key Vault, and Log Analytics. Use `terraform output container_registry_name` and `terraform output container_registry_login_server` to get registry values. For a cost-constrained student subscription, stop if the estimated cost or required quota is not acceptable.

6. Build and push an initial app image. The Terraform identity used locally needs `AcrPush` on the ACR for this bootstrap step:

   ```bash
   cd ..
   REGISTRY="$(cd terraform && terraform output -raw container_registry_login_server)"
   ACR_NAME="$(cd terraform && terraform output -raw container_registry_name)"
   IMAGE="${REGISTRY}/hotel-app:bootstrap"
   az acr login --name "$ACR_NAME"
   docker build --pull --tag "$IMAGE" .
   docker push "$IMAGE"
   ```

   Set `enable_container_app = true` and `container_image` to the pushed image URL in `terraform.tfvars`, then return to `terraform/`, review another plan, and apply only with owner approval. The App reads its database administrator password from Key Vault. With `DB_AUTO_INIT_SCHEMA=true`, its first database health check executes the existing idempotent `database/init.sql` file and then checks connectivity. The script creates missing tables but does not drop or reset existing tables/data. The Terraform operator needs the appropriate Azure resource and Key Vault RBAC permissions. This internship bootstrap uses the database administrator login for app inserts; replace it with a one-time migration job and a dedicated least-privilege app role before production.

   The identity used for the bootstrap image push also needs `AcrPush` scoped to this ACR; grant it through an Azure administrator rather than broadening its subscription role.

## 4. GitHub Actions Azure deployment configuration

The separate deployment workflow runs only after a successful CI workflow for `main` from the same repository. It uses `azure/login@v2` with GitHub OIDC; no Azure client secret is needed or accepted by the workflow.

Configure an Azure app/service principal with a federated credential:

- Issuer: `https://token.actions.githubusercontent.com`
- Subject: `repo:<OWNER>/<REPOSITORY>:environment:production`
- Audience: `api://AzureADTokenExchange`

Grant that deployment identity `AcrPush` on the ACR and permission to update the specific Container App and its revision traffic (scope access to that app where supported). Do not grant subscription-wide Owner. In GitHub, create a `production` environment and configure these repository/environment **variables**:

| Variable | Value |
| --- | --- |
| `AZURE_CLIENT_ID` | OIDC application's client ID |
| `AZURE_TENANT_ID` | Azure tenant ID |
| `AZURE_SUBSCRIPTION_ID` | Target subscription ID |
| `AZURE_ACR_NAME` | Registry name, without `.azurecr.io` |
| `AZURE_RESOURCE_GROUP` | Terraform resource group output |
| `AZURE_CONTAINER_APP_NAME` | Terraform app name output |

Protect the `production` environment with reviewers/branch restrictions as appropriate. Push to `main` only after CI passes. The deployment workflow builds the tested commit again, pushes a SHA-tagged image, creates a new revision, probes its HTTPS `/health`, and shifts traffic after the probe succeeds. GitHub's workflow run and Azure revision state must be checked to determine actual deployment status.

## 5. Blue-green release and rollback

Terraform sets Container Apps to multiple-revision mode. The deployment workflow keeps the last ready revision available at 0% traffic while probing the candidate, then assigns 100% to the candidate. A failed command or health check attempts to restore 100% traffic to the prior ready revision. If automatic rollback itself fails, use the commands in [`runbook.md`](./runbook.md).

For a manual canary, use `az containerapp ingress traffic set` with a percentage for the candidate and the remainder for the previous revision, observe health and logs, then complete the shift. Preserve the prior revision until the release is verified. Container App rollback changes traffic only; it does not revert database schema/data changes.
