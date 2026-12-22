# Release and deployment

## Flow

```text
PR ─────────► CI + image build/scan (+ push pr-<n> to Docker Hub)   nothing deployed
main ───────► CI ─► image (push, digest) ─► deploy-dev  (environment: development)
tag v1.2.3 ─► CI ─► image ─► release ─► deploy-prod (environment: production, approval)
```

`templates/java/full-pipeline.yml` implements exactly this.

## Environments

| Environment | Trigger | Protection (public repo) |
|---|---|---|
| development | push to `main` | none / branch rule `main` |
| qa | manual (`workflow_dispatch`) or schedule | branch rule |
| staging | tag `v*.*.*-rc.*` | branch/tag rule |
| production | tag `v*.*.*` | **required reviewer**, tag rule `v*`, "prevent self-review" if you have a second account |

For private repositories without required reviewers (Free/Pro), use a
**release gate** instead: production deploys only from protected tags that only
you can push (Settings → Rules → Tag rulesets), and keep the production
kubeconfig as an *environment* secret (Pro) or in a separate deploy repository.

## Authentication

### kubeconfig (any cluster)

1. Create a namespace-scoped service account and role (least privilege):

   ```bash
   kubectl create namespace campaign-prod
   kubectl -n campaign-prod create serviceaccount deployer
   kubectl -n campaign-prod create rolebinding deployer-edit --clusterrole=edit --serviceaccount=campaign-prod:deployer
   kubectl -n campaign-prod create token deployer --duration=8760h   # or a Secret-based token
   ```

2. Build a kubeconfig with that token, then store it base64-encoded as the
   environment secret `KUBECONFIG_B64` (`base64 -w0 kubeconfig`).
3. GitHub-hosted runners must be able to reach the API server; otherwise use a
   self-hosted runner inside the network (`runner` input).

### AWS EKS via OIDC (no stored keys)

```yaml
with:
  auth: aws-eks
  aws-role-arn: arn:aws:iam::123456789012:role/github-deploy
  aws-region: eu-west-1
  eks-cluster-name: prod
```

The IAM role trust policy must allow `token.actions.githubusercontent.com`
with `sub` restricted to `repo:<you>/<repo>:environment:production`. Map the
role to Kubernetes RBAC (EKS access entries). Azure AKS and GKE follow the
same pattern with `azure/login` / `google-github-actions/auth`; add them as
new `auth` options (see prompt P12 in the prompt library).

## Helm chart contract

The chart must accept:

```yaml
image:
  repository: docker.io/you/app
  digest: sha256:...    # set by the workflow
```

and render `{{ .Values.image.repository }}@{{ .Values.image.digest }}`
(`examples/helm/campaign-api` shows how). The workflow refuses a deployment
without a digest, so no mutable tag ever reaches a cluster.

## What `deploy-helm.yml` does

1. Validates inputs (release/namespace names, digest format, timeout).
2. Installs Helm (pinned version, checksum required).
3. Authenticates (kubeconfig secret or OIDC).
4. `helm upgrade --install --rollback-on-failure --wait` — a failed rollout
   automatically returns to the previous revision.
5. Optional HTTP health check (`health-check-url`); on failure it runs
   `helm rollback <release> 0` and fails the job.
6. Writes a summary with the image digest and `helm history`.

## Rollback

* **Automatic**: failed rollout (`--rollback-on-failure`) or failed health check.
* **Manual from GitHub**: create a small workflow_dispatch caller:

  ```yaml
  on:
    workflow_dispatch:
      inputs:
        revision: { description: "Helm revision (0 = previous)", default: "0" }
  jobs:
    rollback:
      permissions: { contents: read, id-token: write }
      uses: your-github-username/github-actions-platform/.github/workflows/deploy-helm.yml@v1
      with:
        environment: production
        action: rollback
        rollback-revision: ${{ fromJSON(inputs.revision) }}
        chart: deploy/helm/campaign-api
        release-name: campaign-api
        namespace: campaign-prod
      secrets:
        KUBECONFIG_B64: ${{ secrets.KUBECONFIG_B64 }}
  ```

* **Roll forward to a known-good digest**: re-run the deploy job of an earlier
  successful pipeline run (Actions → run → Re-run job); it redeploys that
  run's digest without rebuilding.
* **CLI**: `helm history campaign-api -n campaign-prod` then
  `helm rollback campaign-api <revision> -n campaign-prod`.

Test the rollback procedure in a non-production environment before you need it
(break the health endpoint on purpose and watch the automatic rollback).

## Promotion without rebuilding

Images are built once per commit. Promotion between environments re-uses the
same digest (`needs.image.outputs.digest`). Never rebuild for production.
