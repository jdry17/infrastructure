# to resize default node pool without destroying cluster, I followed the steps here:
# https://github.com/digitalocean/terraform-provider-digitalocean/issues/424#issuecomment-1440089977
# terraform import -var-file=./envs/prod/terraform.tfvars digitalocean_kubernetes_cluster.this {cluster-id}

resource "digitalocean_kubernetes_cluster" "this" {
  name    = "main"
  region  = var.region
  version = "1.34.1-do.1"

  # default node pool must be specified
  node_pool {
    name       = "main"
    size       = "s-4vcpu-8gb"
    node_count = 1
  }
}