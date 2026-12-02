variable "region" {
  type    = string
  default = "us-east-1"
}

variable "service_name" {
  type    = string
  default = "cv-erasure-tool"
}

variable "bucket_name" {
  type        = string
  description = "Globally unique S3 bucket name"
}

variable "container_image" {
  type        = string
  description = "ECR container image URI"
}

variable "app_access_password" {
  type      = string
  default   = ""
  sensitive = true
}
