variable "project_id" {
  type        = string
  description = "GCP Project ID"
}

variable "region" {
  type        = string
  default     = "us-central1"
  description = "GCP region"
}

variable "service_name" {
  type        = string
  default     = "cv-erasure-tool"
  description = "Cloud Run service name"
}

variable "bucket_name" {
  type        = string
  description = "Globally unique GCS bucket name for config and run reports"
}

variable "container_image" {
  type        = string
  description = "Container image URI in Artifact Registry (e.g. us-central1-docker.pkg.dev/PROJECT/repo/cv-erasure-tool:latest)"
}

variable "ingress" {
  type        = string
  default     = "INGRESS_TRAFFIC_ALL"
  description = "Cloud Run ingress setting (use INGRESS_TRAFFIC_INTERNAL_ONLY or IAP for private access)"
}

variable "app_access_password" {
  type        = string
  default     = ""
  sensitive   = true
  description = "Optional application-level bearer password"
}
