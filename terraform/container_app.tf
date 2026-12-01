resource "azurerm_container_app" "hotel" {
  count                        = var.enable_container_app ? 1 : 0
  name                         = "ca-${var.name_prefix}"
  container_app_environment_id = azurerm_container_app_environment.main.id
  resource_group_name          = azurerm_resource_group.main.name
  revision_mode                = "Multiple"
  tags                         = var.tags

  identity {
    type         = "UserAssigned"
    identity_ids = [azurerm_user_assigned_identity.app.id]
  }

  registry {
    server   = azurerm_container_registry.main.login_server
    identity = azurerm_user_assigned_identity.app.id
  }

  secret {
    name                = "database-password"
    key_vault_secret_id = azurerm_key_vault_secret.database_password.versionless_id
    identity            = azurerm_user_assigned_identity.app.id
  }

  ingress {
    external_enabled           = true
    allow_insecure_connections = false
    target_port                = 5000

    traffic_weight {
      percentage      = 100
      revision_suffix = "bootstrap"
    }
  }

  template {
    min_replicas    = 0
    max_replicas    = 2
    revision_suffix = "bootstrap"

    container {
      name   = "hotel"
      image  = var.container_image
      cpu    = 0.25
      memory = "0.5Gi"

      env {
        name  = "DB_HOST"
        value = azurerm_postgresql_flexible_server.main.fqdn
      }
      env {
        name  = "DB_PORT"
        value = "5432"
      }
      env {
        name  = "DB_NAME"
        value = azurerm_postgresql_flexible_server_database.main.name
      }
      env {
        name  = "DB_USER"
        value = azurerm_postgresql_flexible_server.main.administrator_login
      }
      env {
        name        = "DB_PASSWORD"
        secret_name = "database-password"
      }
      env {
        name  = "DB_SSLMODE"
        value = "require"
      }
      env {
        name  = "DB_AUTO_INIT_SCHEMA"
        value = "true"
      }
      env {
        name  = "METRICS_ENABLED"
        value = "false"
      }

      liveness_probe {
        transport               = "HTTP"
        port                    = 5000
        path                    = "/health"
        initial_delay           = 20
        interval_seconds        = 30
        timeout                 = 5
        failure_count_threshold = 3
      }
      readiness_probe {
        transport               = "HTTP"
        port                    = 5000
        path                    = "/health"
        initial_delay           = 5
        interval_seconds        = 10
        timeout                 = 5
        failure_count_threshold = 3
      }
    }
  }

  lifecycle {
    # CI/CD owns release revisions and traffic after the bootstrap deployment.
    ignore_changes = [
      ingress[0].traffic_weight,
      template[0].container[0].image,
      template[0].revision_suffix,
    ]

    precondition {
      condition     = trimspace(var.container_image) != ""
      error_message = "Set container_image to an image already pushed to this ACR before enabling the Container App."
    }
  }

  depends_on = [
    azurerm_role_assignment.app_acr_pull,
    azurerm_role_assignment.app_key_vault_read,
  ]
}
