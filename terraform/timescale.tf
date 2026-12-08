resource "timescale_service" "this" {
  name        = "main"
  region_code = var.timescale_region
  milli_cpu   = var.timescale_milli_cpu
  memory_gb   = var.timescale_memory_gb

  ha_replicas               = var.timescale_ha_replicas
  connection_pooler_enabled = var.timescale_connection_pooler

  timeouts = {
    create = "30m"
  }
}