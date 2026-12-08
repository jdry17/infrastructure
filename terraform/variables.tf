variable "do_token" {
  type      = string
  sensitive = true
}

variable "region" {
  type    = string
  default = "lon1"
}

variable "spaces_access_id" {
  type    = string
}

variable "spaces_secret_key" {
  type    = string
}

# --- TigerData / Timescale ---

variable "timescale_project_id" {
  type      = string
  sensitive = true
}

variable "timescale_access_key" {
  type      = string
  sensitive = true
}

variable "timescale_secret_key" {
  type      = string
  sensitive = true
}

variable "timescale_region" {
  type    = string
  default = "eu-west-2"
}

variable "timescale_milli_cpu" {
  description = "CPU allocation in milli-CPUs (500 = 0.5 vCPU, 1000 = 1 vCPU, 2000 = 2 vCPU, etc.)"
  type        = number
  default     = 1000
}

variable "timescale_memory_gb" {
  description = "Memory allocation in GB"
  type        = number
  default     = 4
}

variable "timescale_ha_replicas" {
  description = "Number of HA replicas (0, 1, or 2)"
  type        = number
  default     = 0
}
variable "timescale_connection_pooler" {
  description = "Enable connection pooler (PgBouncer) — adds $0.03/hour"
  type        = bool
  default     = true
}