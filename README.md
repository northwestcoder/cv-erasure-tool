# Commvault Data Access Manager — PII Discovery & Erasure Tool (`cv-erasure-tool`)

Modernized multi-cloud web application upgraded from `northwestcoder/satori-eraser-tool` to discover PII across multiple datastores using **Commvault Data Access Manager** (formerly Satori) and generate audit-ready JSON reports.

## Architecture

- **Backend (`backend/`)**: Python FastAPI with Server-Sent Events (SSE) for real-time discovery progress, unified cloud bucket storage (`gcs`, `s3`, `azure`, `local`), and read-only `SELECT *` database connectors (`POSTGRESQL`, `REDSHIFT`, `COCKROACHDB`, `MYSQL`, `MARIA_DB`, `MSSQL`, `SNOWFLAKE`, `ATHENA`, and `MOCK_*`).
- **Frontend (`frontend/`)**: React + TypeScript (Vite) UI styled after Commvault documentation CSS with the Commvault logo in the upper left.
  - **Single-Field PII Search**: Email, SSN, Birthdate, Address, and First + Last Name. Entering text in one field greys out the others.
  - **Dry Run**: Simulated run (no live DB queries) saved to `runs/dry/<YYYY-MM-DD>/<run_id>.json`.
  - **Live Run**: Executes `SELECT *` discovery across matching `HOST.DB.SCHEMA.LOCATION` targets and saves reports to `runs/live/<YYYY-MM-DD>/<run_id>.json`.
  - **Connection Settings**: View and edit `config/connections.json` directly in the configured cloud bucket.
- **Mock Server (`mock_server/`)**: Standalone FastAPI + SQLite server emulating Commvault DAM APIs and 4 sample datastores (`MOCK_POSTGRESQL`, `MOCK_SNOWFLAKE`, `MOCK_MYSQL`, `MOCK_REDSHIFT`).
- **Multi-Cloud Infrastructure (`infra/`)**: Terraform modules for **GCP** (Cloud Run `0..1` + GCS), **AWS** (App Runner + S3), and **Azure** (Container Apps `0..1` + Blob Storage).

---

## Bucket Storage Layout

All configuration and run reports are stored as JSON in your configured cloud bucket (or `./data` locally):

```text
<bucket>/
├── config/
│   └── connections.json
└── runs/
    ├── dry/<YYYY-MM-DD>/<run_id>.json
    └── live/<YYYY-MM-DD>/<run_id>.json
```

---

## Quick Start (Local Demo with Mock Server)

1. Build the frontend:
   ```bash
   cd frontend && npm install && npm run build && cd ..
   ```
2. Create a Python virtual environment and install dependencies:
   ```bash
   python3 -m venv .venv && source .venv/bin/activate
   pip install -r backend/requirements.txt
   ```
3. Start the mock server (port `8001`):
   ```bash
   uvicorn mock_server.server:app --port 8001
   ```
4. Start the web app (port `8080`):
   ```bash
   uvicorn backend.app.main:app --port 8080
   ```
5. Open `http://localhost:8080` and search for `janedoe@somedomain.com` in **Dry Run** or **Live Run** mode.

Or run both with Docker Compose:
```bash
docker compose up --build
```

---

## Multi-Cloud Deployment

Build the single multi-stage container image (`Dockerfile`) and deploy to your target cloud using the Terraform modules in `infra/`.

### Environment Variables

| Variable | Description | Values |
| :--- | :--- | :--- |
| `STORAGE_BACKEND` | Storage adapter | `local` (default), `gcs`, `s3`, `azure` |
| `STORAGE_BUCKET` | Bucket / container name | Required for `gcs`, `s3`, `azure` |
| `LOCAL_STORAGE_DIR` | Local directory path | Default `./data` (when `STORAGE_BACKEND=local`) |
| `AWS_REGION` | AWS region for S3 | e.g. `us-east-1` |
| `AZURE_STORAGE_CONNECTION_STRING` or `AZURE_STORAGE_ACCOUNT_URL` | Azure Blob auth | Required when `STORAGE_BACKEND=azure` |
| `APP_ACCESS_PASSWORD` | Optional bearer token gate | Leave empty when using cloud IAM / IAP |

### 1. Google Cloud Platform (GCP — Cloud Run `0..1` + GCS)

1. Enable APIs and create an Artifact Registry repository:
   ```bash
   gcloud services enable run.googleapis.com artifactregistry.googleapis.com cloudbuild.googleapis.com storage.googleapis.com
   gcloud artifacts repositories create cv-erasure-tool --repository-format=docker --location=us-central1
   ```
2. Build and push the image:
   ```bash
   gcloud builds submit --tag us-central1-docker.pkg.dev/<PROJECT_ID>/cv-erasure-tool/cv-erasure-tool:latest
   ```
3. Deploy with Terraform (`infra/gcp/`):
   ```bash
   cd infra/gcp
   terraform init
   terraform apply \
     -var="project_id=<PROJECT_ID>" \
     -var="bucket_name=<UNIQUE_GCS_BUCKET>" \
     -var="container_image=us-central1-docker.pkg.dev/<PROJECT_ID>/cv-erasure-tool/cv-erasure-tool:latest"
   ```
   - `infra/gcp/main.tf` provisions Cloud Run (`min=0, max=1`), a GCS bucket with versioning, and a dedicated service account (`roles/storage.objectAdmin`).
   - `infra/gcp/mock_server.tf` optionally deploys `cv-erasure-tool-mock` for demo testing.
   - **Access Control**: Enable **Identity-Aware Proxy (IAP)** on `cv-erasure-tool` only (leave `cv-erasure-tool-mock` without IAP so server-to-server calls succeed).

### 2. Amazon Web Services (AWS — App Runner + S3)

1. Create an ECR repository, build, and push the image:
   ```bash
   aws ecr create-repository --repository-name cv-erasure-tool --region us-east-1
   aws ecr get-login-password --region us-east-1 | docker login --username AWS --password-stdin <ACCOUNT_ID>.dkr.ecr.us-east-1.amazonaws.com
   docker build -t <ACCOUNT_ID>.dkr.ecr.us-east-1.amazonaws.com/cv-erasure-tool:latest .
   docker push <ACCOUNT_ID>.dkr.ecr.us-east-1.amazonaws.com/cv-erasure-tool:latest
   ```
2. Deploy with Terraform (`infra/aws/`):
   ```bash
   cd infra/aws
   terraform init
   terraform apply \
     -var="bucket_name=<UNIQUE_S3_BUCKET>" \
     -var="container_image=<ACCOUNT_ID>.dkr.ecr.us-east-1.amazonaws.com/cv-erasure-tool:latest"
   ```
   - Provisions an encrypted, private S3 bucket, an App Runner instance IAM role scoped to that bucket, and an App Runner service (`max_size = 1`).
   - **Access Control**: Set `app_access_password` or restrict ingress via AWS VPC / ALB + Cognito / OIDC.

### 3. Microsoft Azure (Azure Container Apps `0..1` + Blob Storage)

1. Push the image to Azure Container Registry (ACR) or GitHub Container Registry (GHCR):
   ```bash
   az acr create --resource-group cv-erasure-tool-rg --name <ACR_NAME> --sku Basic
   az acr build --registry <ACR_NAME> --image cv-erasure-tool:latest .
   ```
2. Deploy with Terraform (`infra/azure/`):
   ```bash
   cd infra/azure
   terraform init
   terraform apply \
     -var="storage_account_name=<UNIQUE_STORAGE_ACCOUNT>" \
     -var="container_image=<ACR_NAME>.azurecr.io/cv-erasure-tool:latest"
   ```
   - Provisions an Azure Storage Account + private Blob container and an Azure Container App (`min_replicas = 0, max_replicas = 1`).
   - **Access Control**: Enable Azure Container Apps built-in Microsoft Entra ID (Azure AD) authentication or set `app_access_password`.

---

## Running Tests

```bash
PYTHONPATH=. .venv/bin/pytest -v backend/tests/test_app.py
```
