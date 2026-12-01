variable "subscription_id" {
  description = "Azure subscription ID. This is an identifier, not a credential."
  type        = string
}

variable "location" {
  description = "Azure region permitted by the subscription's student policy."
  type        = string
}

variable "name_prefix" {
  description = "Short lowercase prefix used to name project resources."
  type        = string
  default     = "hotel-cicd"

  validation {
    condition     = can(regex("^[a-z][a-z0-9-]{1,14}$", var.name_prefix))
    error_message = "Use 2-15 lowercase letters, digits, or hyphens; start with a letter."
  }
}

variable "container_image" {
  description = "Existing ACR image URL, including tag; required when enable_container_app is true."
  type        = string
  default     = ""
}

variable "terraform_admin_ip" {
  description = "Public IPv4 address allowed to reach Key Vault during Terraform applies (without CIDR)."
  type        = string
  default     = ""

  validation {
    condition     = var.terraform_admin_ip == "" || can(cidrhost("${var.terraform_admin_ip}/32", 0))
    error_message = "terraform_admin_ip must be a public IPv4 address without a CIDR suffix, or an empty string."
  }
}

variable "enable_container_app" {
  description = "Create the app after the first apply has created ACR and an image has been pushed."
  type        = bool
  default     = false
}

variable "postgres_version" {
  description = "PostgreSQL Flexible Server major version."
  type        = string
  default     = "16"
}

variable "postgres_sku_name" {
  description = "Smallest server SKU available in the selected region and subscription."
  type        = string
  default     = "B_Standard_B1ms"
}

variable "tags" {
  description = "Tags applied to Azure resources."
  type        = map(string)
  default = {
    project     = "hotel-cicd-cloud"
    environment = "student"
    managed_by  = "terraform"
  }
}
