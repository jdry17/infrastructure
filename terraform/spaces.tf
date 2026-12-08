resource "digitalocean_spaces_bucket" "this" {
  name   = "orthogonalresearch"
  region = var.region
  acl    = "private"
}