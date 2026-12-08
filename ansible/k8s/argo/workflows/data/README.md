# Data loader workflows

One `CronWorkflow` per data source, plus `base.yml`, which holds the `azalea`
`WorkflowTemplate` that actually runs `ds load`. A cron never defines a container:
it is a DAG of named **jobs**, each templateRef'ing `azalea` with that job's
arguments.

```yaml
templates:
  - name: main
    dag:
      tasks:
        - {name: mentions, template: mentions}
        - name: sentiment
          template: sentiment
          dependencies: [mentions]

  - name: mentions                     # addressable on its own
    steps:
      - - name: load
          templateRef: {name: azalea, template: main}
          arguments:
            parameters:
              - {name: dataset, value: "reddit/mentions"}
              ...
```

## Why `labels` is the only workflow parameter

Every cron declares exactly one parameter:

```yaml
arguments:
  parameters:
    - {name: labels, value: ""}
```

The reasoning is about what a workflow *is*. Jobs live in the same workflow
because they load the same **entities** — reddit/mentions and reddit/sentiment
cover the same subreddits and terms; social-blade's three platforms cover the
same topics; ciq's prices and splits cover the same securities. If two loads had
nothing to do with each other they would not be chained in the first place.

So the set of entities is a property of the *workflow*, not of any one job, and
that is exactly what `labels` selects. Restricting a run to a few topics means
restricting all of it, which is why one workflow-level parameter is the right
shape — and why per-job names like `mentions-labels` would be the wrong one.
They would imply the jobs could sensibly disagree about which entities they are
for, and a workflow whose jobs disagree about that is really two workflows.

The corollary is the split of responsibilities:

| | defined where | why |
|---|---|---|
| **what** entities to load | `labels`, on the workflow | shared by every job, overridable per run |
| **which window** to load | inline in each job | genuinely per-job |
| everything else (variables, resources, deadlines) | inline in each job | genuinely per-job |

Times stay inline because jobs legitimately differ: reddit/mentions walks from
2010 a month at a time, while reddit/sentiment uses sentinel `1900-01-01` /
`2100-01-01` because its loader decides what is unscored rather than relying on
spans. Pinning those to a shared parameter would force unrelated jobs to move
together. Entities are the opposite — they should move together, so they are
shared and overridable in one place.

## Running one job

Each cron's header carries a copy-pasteable command. The general form:

```
argo submit --from cronworkflow/reddit -n main --entrypoint mentions -p labels=topic_id=23
```

That runs with **exactly** the arguments the schedule uses — same times, same
variables, same resources — restricted to the keys the label matches. `labels`
is optional; omit it to run the job over everything.

Two things to know:

- `--entrypoint` overrides which template runs, so it skips the DAG and therefore
  skips dependencies. `--entrypoint sentiment` runs sentiment alone, without
  mentions first.
- `google-trends` is the one cron whose `labels` is not empty by default — it
  carries the filter its schedule has always used, so pass `labels=""` for an
  unfiltered run.

## Gotchas when editing

A `templateRef` pulls in the referenced **template only**. It does not inherit
the referenced workflow's spec-level fields, and `{{workflow.parameters.X}}`
inside it resolves against the *calling* workflow. In practice:

- Volumes must be declared on the template, not the workflow spec, or the pod
  fails with `volume 'pytrade-config' not found in workflow spec`.
- `volumeClaimTemplates` cannot be reached at all, which is why `azalea`'s
  scratch disk is an `ephemeral` volume declared in its `podSpecPatch`.
- A parameter a job references must be declared on the cron, even if every run
  passes it explicitly — otherwise the *scheduled* run has nothing to resolve
  against and errors.
- `parameters[].value` must be a string. `argo lint` accepts an unquoted `0.75`
  or `2017-01-01`; the API server rejects it. `kubectl apply --dry-run=server`
  is the check that catches it.

Ansible templates these files with `<% %>` as the jinja variable delimiters (see
the "Apply Argo workflows" task in `k8s/main.yml`), so argo's own `{{...}}` needs
no escaping.
