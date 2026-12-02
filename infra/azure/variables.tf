variable "resource_group_name" {
  type    = string
  default = "cv-erasure-tool-rg"
}

variable "location" {
  type    = string
  default = "eastus"
}

variable "service_name" {
  type    = string
  default = "cv-erasure-tool"
}

variable "storage_account_name" {
  type        = string
  description = "Globally unique Azure Storage Account name (lowercase alphanumeric, 3-24 chars)"
}

variable "container_name" {
  type    = string
  default = "cv-erasure-data"
}

variable "container_image" {
  type        = string
  description = "Container image URI (e.g. ACR or GHCR)"
}

variable "app_access_password" {
  type      = string
  default   = ""
  sensitive = true
}
