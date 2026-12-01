output "resource_group_name" {
  description = "Resource group containing the project resources."
  value       = azurerm_resource_group.main.name
}

output "container_registry_name" {
  description = "ACR name; use az acr login --name with this value."
  value       = azurerm_container_registry.main.name
}

output "container_registry_login_server" {
  description = "ACR login server for image tags."
  value       = azurerm_container_registry.main.login_server
}

output "postgres_private_fqdn" {
  description = "Private PostgreSQL DNS name; reachable only from the VNet."
  value       = azurerm_postgresql_flexible_server.main.fqdn
}

output "container_app_name" {
  description = "Container App name, or null until enable_container_app is true."
  value       = var.enable_container_app ? azurerm_container_app.hotel[0].name : null
}

output "container_app_environment_name" {
  description = "Container Apps environment name."
  value       = azurerm_container_app_environment.main.name
}

output "container_app_url" {
  description = "Public HTTPS URL, or null until the Container App is created."
  value       = var.enable_container_app ? "https://${azurerm_container_app.hotel[0].ingress[0].fqdn}" : null
}

output "key_vault_name" {
  description = "Key Vault name; secret values are not output."
  value       = azurerm_key_vault.main.name
}
