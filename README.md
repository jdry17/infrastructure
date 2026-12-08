### Setup

After cloning, run this once to activate git hooks (prevents committing decrypted vault files):

```
./scripts/setup-hooks.sh
```

### Manually running jobs

You can find some job templates in scratch/k8s/jobs/.

Pasting these into kubernetes dashboard, and then making necessary modifications, is generally the easiest way
to run them.

**To re-compute a node from scratch, just run -n NODE_PATH without the --resume flag!**

### Helm diff

You must install helm diff for changes to the loader chart (as opposed to values file) to be identified if you don't 
upgrade chart version after making change.

This is how to install helm: 

```
curl -fsSL -o get_helm.sh https://raw.githubusercontent.com/helm/helm/main/scripts/get-helm-3
chmod 700 get_helm.sh
./get_helm.sh
```

### Loaders 

Loader values files mustn't specify oneOff: true. That will only ever be set to true in the load_data script
when it runs helm template to generate a job on the fly. That job is created completely outside of the scope of
helm.. no helm release is created for it, etc. This keeps helm releases to a minimum.

The reason we include "now" time in job name if oneOff is true is so that a new job will always be created if
someone runs load_data.


### How to run playbook

```
cd ansible
ansible-playbook main.yml

ansible-playbook datasets.yml -e @env/dev/vault.yml -e @env/dev/vars.yml

ansible-playbook k8s/main.yml -e @env/prod/vault.yml -e @env/prod/vars.yml
```

### Terraform

terraform folder is just for managing prod

It's normal for terraform plan/ apply to detect changes in kubeconfig every so often.

cd terraform

terraform plan -var-file=./envs/prod/terraform.tfvars

terraform apply -var-file=./envs/prod/terraform.tfvars

### Port Forwarding

k port-forward -n main service/arctic-rest-service 8000:8000

http://localhost:8000/read
{
    "data": {
        "library": "test",
        "symbol": "test"
    },
    "orient": "split",
    "date_format": "epoch",
    "date_unit": "s"
}

## Proxies: socks5 vs socks5h

Use `socks5h://` for python http clients (requests etc.) - the proxy resolves hostnames.
With `socks5://` they resolve DNS locally, leaking lookups and getting local-geo results.

Use `socks5://` for selenium/chrome - chrome always resolves hostnames through a socks5
proxy anyway, and doesn't recognise the `socks5h` scheme. Chrome also can't authenticate
to a socks5 proxy, which is why selenium loaders go via gost (`gost-service.main:11080`)
rather than the upstream proxy directly.

## Postgres

To set up local postgres, run:

docker run -d \
  --name postgres18 \
  -e POSTGRES_PASSWORD=yourpassword \
  -e POSTGRES_USER=youruser \
  -e POSTGRES_DB=yourdb \
  -p 5432:5432 \
  -v /your/local/path:/var/lib/postgresql/data \
  postgres:18

You can check what permissions a user has access to by running the below.
It only shows rows for the logged in user, unless run as superuser.

*Note that doadmin is owner of all tables, so they have full privileges 
regardless of grants.*

```
SELECT table_schema, table_name, grantee, privilege_type
FROM information_schema.role_table_grants WHERE grantee = '<username>';
```

## Alembic

WE ONLY USE ALEMBIC FOR MANAGING TABLES/ SCHEMAS. WE DO NOT USE IT FOR USER/ ROLE CREATION.

# prod

```
DATABASE_URL="postgresql+psycopg2://<user>:<pass>@<host>:<port>/main" alembic -c alembic/alembic.ini.prod upgrade head
```

Migrations should be generated based on dev database using autogenerate, and then applied to prod.

## Kubernetes dashboard
To access k8s dashboard install the helm chart using digital ocean marketplace, then:

k -n kubernetes-dashboard port-forward svc/kubernetes-dashboard-kong-proxy 8443:443
k get secret admin-user -n kubernetes-dashboard -o jsonpath={".data.token"} | base64 -d

## Screenshots

To sync screenshots from spaces to local, use:

```
rclone sync prod:orthogonalresearch/screenshots /mnt/sda2/orthogonalresearch/screenshots
```

## Logcli

kubectl port-forward svc/loki 3100:3100 -n loki
export LOKI_ADDR=http://localhost:3100

Get all label values for pod label:
logcli label pod

## Prometheus

Metrics (pods, nodes, disk, memory) come from kube-prometheus-stack in the monitoring
namespace. Logs are unaffected - fluentd still ships to loki, and the two only meet as
separate datasources in grafana.

To reach the prometheus UI directly (target health, TSDB stats, ad-hoc PromQL):

```
kubectl port-forward svc/kube-prometheus-stack-prometheus 9090:9090 -n monitoring
```

Dashboards are not imported by hand. The chart emits the kubernetes-mixin dashboards as
configmaps labelled `grafana_dashboard: "1"`, and grafana's sidecar loads them - so they
stay matched to the recording rules they query. Anything imported through the grafana UI
instead lives only on the PVC and is lost on a rebuild.

Note the chart's CRDs are applied by a pre-upgrade hook job (`crds.upgradeJob`), because
helm itself never updates CRDs after first install. If CRD changes ever appear not to
apply, check that job ran rather than assuming the playbook covered it.

## Alerting

All alert rules live in `alerts/` at the repo root - see `alerts/README.md`. Grafana's
own alerting is not used: prometheus and the loki ruler evaluate the rules, and
alertmanager does the routing and renders the teams card.

```
alerts/prometheus/*.yml  ->  prometheus  ->\
                                            alertmanager  ->  teams
alerts/loki/*.yml        ->  loki ruler  ->/
```

The loki ruler reads rule files from disk rather than the k8s api, so the playbook packs
`alerts/loki/*.yml` into the `loki-rules` configmap and the loki chart's rules sidecar
unpacks it into `/rules/fake` inside loki-0 ("fake" being the tenant id loki uses when
`auth_enabled` is false).

To reach the alertmanager UI (firing alerts, silences):

```
kubectl port-forward svc/kube-prometheus-stack-alertmanager 9093:9093 -n monitoring
```

### Removing the metrics + alerting stack

```
rm ansible/k8s/helm/values/kube-prometheus-stack.yml.j2
rm -r alerts/
```

then drop the blocks marked `kube-prometheus-stack` in `k8s/main.yml` (helm repo, chart
entry, alert rule tasks, `alerts_dir` var) and `helm/values/grafana.yml.j2` (prometheus
datasource, dashboards sidecar), and the `rulerConfig` / `sidecar.rules` blocks in
`helm/values/loki.yml.j2`.

Note this leaves you with no alerting at all - the grafana alerting that used to live in
`manifests/monitoring/grafana-alerting.yml.j2` was removed when alertmanager took over.

Helm leaves CRDs and PVCs behind on uninstall, so to remove them fully:

```
helm uninstall kube-prometheus-stack -n monitoring

# the chart's CRDs carry no labels, so select them by api group. Nothing else
# on this cluster uses monitoring.coreos.com, but note deleting a CRD deletes
# every object of that type with it
kubectl get crd -o name | grep monitoring.coreos.com | xargs kubectl delete

kubectl get pvc -n monitoring | grep prometheus   # then delete by name
```
