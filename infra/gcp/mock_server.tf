resource "google_cloud_run_v2_service" "mock_server" {
  name     = "${var.service_name}-mock"
  location = var.region
  ingress  = "INGRESS_TRAFFIC_ALL"

  template {
    scaling {
      min_instance_count = 0
      max_instance_count = 1
    }

    containers {
      image   = var.container_image
      command = ["sh", "-c", "uvicorn mock_server.server:app --host 0.0.0.0 --port $${PORT:-8080}"]

      ports {
        container_port = 8080
      }

      resources {
        limits = {
          cpu    = "1"
          memory = "512Mi"
        }
      }
    }
  }
}

# Allow cv-erasure-tool (which has no GCP OIDC injector) to call the demo mock server directly
resource "google_cloud_run_v2_service_iam_member" "mock_public" {
  name     = google_cloud_run_v2_service.mock_server.name
  location = google_cloud_run_v2_service.mock_server.location
  role     = "roles/run.invoker"
  member   = "allUsers"
}

output "mock_server_url" {
  value = google_cloud_run_v2_service.mock_server.uri
}
