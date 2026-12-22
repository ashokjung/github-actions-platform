# Example Helm chart: campaign-api

Used by `templates/java/full-pipeline.yml` through `deploy-helm.yml`.
The image is always referenced by digest (`image.digest`), which the
docker-build workflow outputs. `helm template . --set image.digest=sha256:...`
to preview locally.
