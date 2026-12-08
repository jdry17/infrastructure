output "kubernetes_cluster_name" {
  description = "Name of the DigitalOcean Kubernetes cluster"
  value       = digitalocean_kubernetes_cluster.this.name
}

output "kubernetes_endpoint" {
  description = "Kubernetes API server endpoint"
  value       = digitalocean_kubernetes_cluster.this.endpoint
}

output "kubeconfig" {
  description = "Raw kubeconfig for kubectl access"
  value       = digitalocean_kubernetes_cluster.this.kube_config[0].raw_config
  sensitive   = true
}

output "timescale_host" {
  description = "Timescale service hostname"
  value       = timescale_service.this.hostname
}

output "timescale_port" {
  description = "Timescale service port"
  value       = timescale_service.this.port
}

output "timescale_username" {
  description = "Timescale service username"
  value       = timescale_service.this.username
}

output "timescale_password" {
  description = "Timescale service password (auto-generated)"
  value       = timescale_service.this.password
  sensitive   = true
}

output "spaces_bucket_name" {
  description = "DigitalOcean Spaces bucket name"
  value       = digitalocean_spaces_bucket.this.name
}

output "spaces_region" {
  description = "Spaces region"
  value       = digitalocean_spaces_bucket.this.region
}

output "spaces_endpoint" {
  description = "S3-compatible endpoint for Spaces"
  value       = "https://${digitalocean_spaces_bucket.this.region}.digitaloceanspaces.com"
}
