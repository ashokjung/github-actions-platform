# Example: Spring Boot (Maven)

Consumer example for `java-ci.yml` (Maven), `docker-build.yml` and
`deploy-helm.yml` (chart in `examples/helm/campaign-api`).

```bash
mvn -B verify          # what CI runs, plus JaCoCo/Checkstyle/SpotBugs injected by the workflow
java -jar target/campaign-api-1.0.0.jar
```

Caller workflows: `templates/java/ci.yml` and `templates/java/full-pipeline.yml`.
